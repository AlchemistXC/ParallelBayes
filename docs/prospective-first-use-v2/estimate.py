"""Read the pinned Windows handoff and print the v2 planning ledger. No sampling."""
import argparse
import csv
import hashlib
import io
import json
import math
import statistics
import subprocess
from collections import defaultdict
from itertools import product
from pathlib import Path

COMMIT = "cca784208ba4e17250e40b10bdcc72d500fa4990"
FOLDER = "docs/prospective-first-use-v1/timings-20261213"
MANIFEST_SHA256 = "e44a9d7855539679febe59d7eb01d6ea76041cda9731aad943a375badb8ec904"
DEVICES = ("cpu", "cuda")
KERNELS = ("rwm", "mala")
ALL_ARMS = ("sequential", "w4", "w8", "w16", "w32", "w64", "first_use", "short_race")
SIDE_ARMS = ("sequential", "w32", "first_use")
LOGISTIC = "logistic_proxy"
COSTS = (256, 2048, 16384, 65536)


def load_evidence(directory):
    def read(name):
        if directory:
            return (directory / name).read_bytes()
        return subprocess.check_output(
            ["git", "show", f"{COMMIT}:{FOLDER}/{name}"], cwd=Path(__file__).parent
        )

    assets = {}
    manifest = read("SHA256SUMS")
    if hashlib.sha256(manifest).hexdigest() != MANIFEST_SHA256:
        raise ValueError("Expected the original Windows receipt from " + COMMIT)
    for line in manifest.decode().splitlines():
        digest, name = line.split()
        content = read(name)
        if hashlib.sha256(content).hexdigest() != digest:
            raise ValueError(f"SHA-256 mismatch for {name}")
        assets[name] = content
    if len(assets) != 7:
        raise ValueError("Expected seven records in the Windows receipt")
    boundary = json.loads(assets["boundary-complete.json"])
    if (boundary["formal_held_out_calls"] or boundary["new_window16_sampling_calls"]
            or not boundary["independent_audit"]["passed"] or boundary["worker_status"] != "completed"):
        raise ValueError("The source is outside the agreed pause boundary")

    def table(name):
        return list(csv.DictReader(io.StringIO(assets[name + ".csv"].decode("utf-8-sig"))))

    return table("qualification"), table("calibration"), table("commands"), json.loads(
        assets["calibration-scope-estimate.json"]
    )["timing_sensitivity"]


def measured_costs(qualification, calibration, commands):
    completed = [r for r in qualification if r["batch"] and r["status"] == "completed"]
    if len(completed) != 576 or len({r["task_id"] for r in completed}) != 576:
        raise ValueError("Expected 576 distinct completed qualification tasks")
    values = defaultdict(list)
    for row in completed:
        key = (row["model"], int(row["retained"]), row["device"], row["kernel"], row["arm"])
        values[key].append(float(row["worker_seconds"]))
    if any(len(sample) != 3 for sample in values.values()):
        raise ValueError("Incomplete qualification cell")
    # Fallback only where the logistic qualification did not include a direct arm.
    for row in calibration:
        if (row["model"] == LOGISTIC and row["status"] == "completed"
                and row["input"].startswith("calibration-") and row["arm"] in ("w4", "w8", "w16")):
            values[LOGISTIC, 1024, row["device"], row["kernel"], row["arm"]].append(
                float(row["worker_seconds"]))
    seconds = {key: statistics.median(sample) for key, sample in values.items()}
    for device, kernel in product(DEVICES, KERNELS):
        seconds[LOGISTIC, 1024, device, kernel, "short_race"] = seconds[
            LOGISTIC, 1024, device, kernel, "first_use"]
    elapsed = {r["command"]: float(r["command_seconds"]) for r in commands
               if r["status"] == "exit_zero" and r["command_seconds"]}
    # Aggregate clocks include worker seconds. Charge only the residual once.
    overhead = {}
    for kind, prefix, batches in (
        ("G", "gaussian-batches-04-13", range(4, 14)),
        ("L", "logistic-proxy-qualification", range(14, 17)),
    ):
        outer = sum(elapsed[f"output/{prefix}-campaign-01/batch-{b:02d}/{stage}"]
                    for b in batches for stage in ("contract", "qualification", "independent-replay"))
        workers = [float(r["worker_seconds"]) for r in completed if int(r["batch"]) in batches]
        overhead[kind] = (outer - sum(workers)) / len(workers)
    return seconds, overhead, elapsed


def interpolate(x, low, high, use_logs):
    if use_logs:
        return math.log(x / low) / math.log(high / low)
    return (x - low) / (high - low)


def cross_check(seconds, calibration):
    print("\n## 计时依据的交叉核对")
    print("\n四种设备与核组合下，顺序、W32、首次策略的中位秒数之和。"
          "中间条件的 1024 步有两条独立估算路径，表内均为估算值。")
    print("\n| 维数 × 行数 | 按预算插值 | 按行数插值 | 按行数对数插值 |")
    print("|---|---:|---:|---:|")
    for d, rows in ((8, 2048), (128, 16384)):
        def total(m, n):
            return sum(seconds[f"gaussian_d{d}_m{m}", n, dev, k, a]
                       for dev, k, a in product(DEVICES, KERNELS, SIDE_ARMS))

        length = 0.8 * total(rows, 256) + 0.2 * total(rows, 4096)
        left, right = total(256, 1024), total(65536, 1024)
        by_rows = [left + (right - left) * interpolate(rows, 256, 65536, flag)
                   for flag in (False, True)]
        print(f"| {d} × {rows} | {length:.2f} | {by_rows[0]:.2f} | {by_rows[1]:.2f} |")

    print("\n常规合成 ODE 的 CPU 校准只按同输入配对，剔除拟合用途的输入，"
          "既往中断另记。各窗口进程已含前置探测，单独的预测调用另计。")
    print("\n| 核 | 窗口 | 配对数 | 顺序耗时 ÷ 窗口耗时的几何均值 | 超过 1.10 的配对数 |")
    print("|---|---|---:|---:|---:|")
    for kernel in KERNELS:
        inputs = defaultdict(dict)
        for row in calibration:
            if (row["group"] == "ode_development" and row["status"] == "completed"
                    and row["model"] == "ode_normal" and row["device"] == "cpu"
                    and row["kernel"] == kernel and row["retained"] == "1024"
                    and row["input"].startswith("calibration-")):
                inputs[row["input"]][row["arm"]] = float(row["worker_seconds"])
        for arm in ALL_ARMS[1:6]:
            ratios = [row["sequential"] / row[arm] for row in inputs.values() if arm in row]
            print(f"| {kernel.upper()} | {arm.upper()} | {len(ratios)} | "
                  f"{statistics.geometric_mean(ratios):.3f} | {sum(x > 1.1 for x in ratios)} |")


def estimate(seconds, overhead, elapsed, calibration, stress):
    ledger = defaultdict(lambda: [0, 0.0])

    def add(name, count, total_seconds):
        ledger[name][0] += count
        ledger[name][1] += total_seconds / 3600

    def price(model, budget, device, kernel, arm):
        def cost(name, n):
            return seconds[name, n, device, kernel, arm]

        if model == LOGISTIC:
            base = cost(LOGISTIC, 1024)
        else:
            dimension, rows = model
            wd = interpolate(dimension, 8, 128, stress)
            wm = interpolate(rows, 256, 65536, stress)
            base = sum(dw * mw * cost(f"gaussian_d{d}_m{m}", 1024)
                       for d, dw in ((8, 1-wd), (128, wd))
                       for m, mw in ((256, 1-wm), (65536, wm)))
        if budget != 1024:
            # Estimate length dependence from the two measured same-workload budget contrasts.
            ratios = []
            for anchor in ("gaussian_d8_m2048", "gaussian_d128_m16384"):
                short, long = cost(anchor, 256), cost(anchor, 4096)
                middle = 0.8 * short + 0.2 * long
                ratios.append(cost(anchor, budget) / middle)
            base *= max(ratios) if stress else statistics.mean(ratios)
        if stress and arm != "sequential":
            base *= 1.5
        return base + overhead["L" if model == LOGISTIC else "G"]

    def block(name, models, budgets, arms, repeats, devices=DEVICES):
        for model, budget, device, kernel, arm in product(models, budgets, devices, KERNELS, arms):
            add(name, repeats, repeats * price(model, budget, device, kernel, arm))

    block("步长开发", [(8, 256), (128, 256), LOGISTIC], [1024], ["sequential"], 15, ["cpu"])
    # Re-price all five development cells with the 2026-12-13 worker data.
    for row in calibration:
        if row["group"] != "development" or row["status"] != "completed" or row["retained"] != "1024":
            continue
        kind = "L" if row["model"] == LOGISTIC else "G"
        factor = 1.5 if stress and row["arm"] != "sequential" else 1.
        add("新步长拟合与五窗校准（含 180 次仅探测）", 1,
            factor * float(row["worker_seconds"]) + overhead[kind])
    corners = list(product((8, 128), (256, 65536)))
    block("其他预算的耗时拟合", corners, [256, 4096], ["sequential", "w32"], 3)
    block("其他预算的耗时拟合", [LOGISTIC], [4096], ["sequential", "w32"], 3)
    for group, models, repeats in (
        ("新资格", [(16, 256), (64, 65536)], 2),
        ("正式高斯", [(32, m) for m in COSTS], 32)
    ):
        block(group + " 1024", models, [1024], ALL_ARMS, repeats)
        block(group + " 256", [models[0], models[-1]], [256], SIDE_ARMS, repeats)
        block(group + " 4096", [models[0], models[-1]], [4096], SIDE_ARMS, repeats)
    for group, repeats in (("新资格", 2), ("正式分层", 32)):
        block(group + " 1024", [LOGISTIC], [1024], ALL_ARMS, repeats)
        block(group + " 4096", [LOGISTIC], [4096], SIDE_ARMS, repeats)

    nuts = [elapsed[f"output/step4-nuts-01/replicate-{i}-command"]
            + elapsed[f"output/step4-audits-01/logistic-{i}-r-replay-command"] for i in (1, 2, 3)]
    nuts_price = max(nuts) * 1.5 if stress else statistics.mean(nuts)
    add("NUTS 接口资格", 2, 2 * nuts_price)
    add("正式 NUTS 两预算", 64, 64 * nuts_price)
    # 12 cold compiler calls, 12 fresh compiler traces, 48 other calls.
    for mode in ("sequential", "quasi_deer"):
        cold = elapsed[f"output/step4-ode-01/compile-gaussian-{mode}-command"]
        arm = "sequential" if mode == "sequential" else "w32"
        for model in ((128, 256), LOGISTIC):
            ordinary = price(model, 1024, "cuda", "mala", arm)
            add("编译对照与剖析", 18, 18 * ordinary + 6 * cold * (2 if stress else 1))
    return ledger


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timings", type=Path, help="Offline copy of the pinned timings-20261213 directory")
    args = parser.parse_args()
    q, c, commands, ode = load_evidence(args.timings)
    seconds, overhead, elapsed = measured_costs(q, c, commands)
    central, stress = [estimate(seconds, overhead, elapsed, c, flag) for flag in (False, True)]
    print("# 剩余实验机时明细")
    print(f"\n依据 Windows 提交 [`{COMMIT[:7]}`](https://github.com/AlchemistXC/"
          f"ParallelBayes/tree/{COMMIT}/{FOLDER}) 的 7 份文件，清单 SHA-256 为 `{MANIFEST_SHA256}`。")
    print("\nWindows 每项均按一次调用计数。小时数包含估算的管理与复核开销。")
    print("\n| 模块 | 调用数 | 基准小时 | 压力情景小时 |")
    print("|---|---:|---:|---:|")
    for name, (count, hours) in central.items():
        print(f"| {name} | {count} | {hours:.2f} | {stress[name][1]:.2f} |")
    calls = sum(row[0] for row in central.values())
    formal = sum(row[0] for key, row in central.items() if key.startswith("正式"))
    if (calls, formal) != (9176, 7104):
        raise ValueError(f"Inventory mismatch: {calls} calls, {formal} formal executions")
    total = [sum(row[1] for row in ledger.values()) for ledger in (central, stress)]
    print(f"| **合计** | **{calls}** | **{total[0]:.2f}** | **{total[1]:.2f}** |")
    print(f"\n正式比较 {formal} 次。高斯和分层每次调用的外层增量分别为 "
          f"{overhead['G']:.3f} 秒与 {overhead['L']:.3f} 秒。")
    # Conservative accounting for offline verification; old development calls are not re-run.
    ordinary = 24 + 576 + 8 + 2760 + 6 + calls
    print(f"\nMac 常规核对预算按 {ordinary} 项计，另核对 93 条 ODE 轨迹和 14 份预测。")
    print("\n| 排期项目 | 基准小时 | 压力情景小时 |")
    print("|---|---:|---:|")
    mac = []
    for name, base, high in (
        ("常规核对", ordinary * 1.5 / 3600, ordinary * 4 / 3600),
        ("既有 ODE 核对", 107 * 2 / 60, 107 * 5 / 60),
        ("分层独立参考", 5 / 60, 15 / 60),
        ("移交、校验和汇总预留", 2, 6),
    ):
        mac.append((base, high))
        print(f"| {name} | {base:.2f} | {high:.2f} |")
    mac_total = [sum(column) for column in zip(*mac)]
    print(f"| Mac 合计 | {mac_total[0]:.2f} | {mac_total[1]:.2f} |")
    print(f"| 两机串行合计 | {total[0]+mac_total[0]:.2f} | {total[1]+mac_total[1]:.2f} |")
    print(f"| Windows 按 80% 额度折算 | {total[0]/.8:.2f} | {total[1]/.8:.2f} |")
    print("\n单列可选 ODE 扩展，以下为两种独立排期假设，单位为小时，仅含工作进程。")
    print(f"\n- 前 6 条为 {ode['first_stage_reference_hours']:.2f} 或 "
          f"{ode['first_stage_if_4_3x']:.2f}。")
    print(f"- 全 12 条为 {ode['all_reference_hours']:.2f} 或 {ode['all_if_4_3x']:.2f}。")
    cross_check(seconds, c)
    print("\n估算依据、分母和限制见 [v2 方案](DESIGN.md)。")


if __name__ == "__main__":
    main()
