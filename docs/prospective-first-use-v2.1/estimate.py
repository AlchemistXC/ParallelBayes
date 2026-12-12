"""Deterministic v2.1 budget; only a full, audited native precheck can update the forecasts."""

import csv
import hashlib
import importlib.util
import itertools
import math
import statistics
from collections import defaultdict
from pathlib import Path

DOC = Path(__file__).resolve().parent
ROOT = DOC.parents[1]
spec = importlib.util.spec_from_file_location(
    "prices_v2", DOC.parent / "prospective-first-use-v2" / "estimate.py"
)
old = importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
WELLS = ROOT / "execution/windows-compact/formal-results/W1/costs.csv"
MATCH = tuple(
    itertools.product(("g64", "logistic_check"), old.DEVICES, old.KERNELS, ("sequential", "w32", "w64"))
)


def sources():
    q, c, commands, _ = old.load_evidence(ROOT / old.FOLDER)
    s, o, t = old.measured_costs(q, c, commands)
    w = {}
    with WELLS.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            device, kernel, method = row["workflow"].split("-")
            if row["phase"] == "research_execution" and row["budget"] == "1024" and kernel != "nuts":
                w[device, kernel, method == "sequential"] = float(row["mean_all_planned_seconds"])
    assert len(w) == 8
    return s, o, t, c, w


def price(s, o, model, n, device, kernel, arm, stress):
    def unit(key, budget):
        return s[key, budget, device, kernel, arm]

    if model == old.LOGISTIC:
        base = unit(model, 1024)
    else:
        d, m = model
        wd = old.interpolate(d, 8, 128, stress)
        wm = old.interpolate(m, 256, 65536, stress)
        base = sum(
            x * y * unit(f"gaussian_d{dim}_m{rows}", 1024)
            for dim, x in ((8, 1 - wd), (128, wd))
            for rows, y in ((256, 1 - wm), (65536, wm))
        )
    if n != 1024:
        ratios = [
            unit(key, n) / (0.8 * unit(key, 256) + 0.2 * unit(key, 4096))
            for key in ("gaussian_d8_m2048", "gaussian_d128_m16384")
        ]
        base *= max(ratios) if stress else statistics.mean(ratios)
    # Stress tests: replace the old flat 1.5 factor for direct wide windows.
    if stress and arm != "sequential":
        base *= 3 if arm in ("w32", "w64") else 1.5
    return base + o["L" if model == old.LOGISTIC else "G"]


def ledger(data, stress=False, uplift=None):
    s, o, elapsed, c, w = data
    result = defaultdict(lambda: [0, 0.0])

    def add(group, count, seconds, key=None):
        factor = (uplift or {}).get(key, 1.0)
        result[group][0] += count
        result[group][1] += seconds * factor * count / 3600

    def transfer(model, dev, k, arm):
        proxy = "logistic_check" if model == old.LOGISTIC else "g64"
        return proxy, dev, k, arm

    def block(group, models, budgets, arms, nrep, devices=old.DEVICES):
        for m, n, dev, k, arm in itertools.product(models, budgets, devices, old.KERNELS, arms):
            add(group, nrep, price(s, o, m, n, dev, k, arm, stress), transfer(m, dev, k, arm))

    block("首阶段步长开发", [(8, 256), (128, 256), old.LOGISTIC], [1024], ["sequential"], 15, ["cpu"])
    block("首阶段提前资格", [(64, 65536), old.LOGISTIC], [1024], ["sequential", "w32", "w64"], 1)
    for row in c:
        if row["group"] != "development" or row["status"] != "completed" or row["retained"] != "1024":
            continue
        m, arm = row["model"], row["arm"]
        multiplier = 1
        if stress and arm != "sequential":
            multiplier = 3 if arm in ("w32", "w64") else 1.5
        add(
            "高斯和分层拟合与校准",
            1,
            multiplier * float(row["worker_seconds"]) + o["L" if m == old.LOGISTIC else "G"],
            transfer(m, row["device"], row["kernel"], arm),
        )
    corners = list(itertools.product((8, 128), (256, 65536)))
    block("其他预算拟合", corners, [256, 4096], ["sequential", "w32"], 3)
    block("其他预算拟合", [old.LOGISTIC], [4096], ["sequential", "w32"], 3)
    group = "高斯和分层其余 MH 资格"
    high = [(64, 65536), old.LOGISTIC]
    block(group, [(16, 256)], [1024], old.ALL_ARMS, 2)
    block(group, high, [1024], old.ALL_ARMS, 1)
    block(group, high, [1024], ["w4", "w8", "w16", "first_use", "short_race"], 1)
    block(group, [(16, 256), (64, 65536)], [256, 4096], old.SIDE_ARMS, 2)
    block(group, [old.LOGISTIC], [4096], old.SIDE_ARMS, 2)
    block("正式高斯 1024", [(32, m) for m in old.COSTS], [1024], old.ALL_ARMS, 32)
    for n in (256, 4096):
        block(f"正式高斯 {n}", [(32, 256), (32, 65536)], [n], old.SIDE_ARMS, 32)
    block("正式分层 1024", [old.LOGISTIC], [1024], old.ALL_ARMS, 32)
    block("正式分层 4096", [old.LOGISTIC], [4096], old.SIDE_ARMS, 32)
    for dev, k in itertools.product(old.DEVICES, old.KERNELS):
        seq, win = w[dev, k, True], w[dev, k, False]
        if dev == "cpu":
            add("W1 代理步长开发", 15, seq)

        # Old research prices already include audit. Only a timing proxy, never a v2.1 result.
        def wells(arm):
            return (seq if arm in ("sequential", "first_use", "short_race", "probe_only") else win) * (
                1 if not stress or arm == "sequential" else 3 if arm in ("w32", "w64") else 1.5
            )

        for arm in ("sequential", "w32"):
            add("W1 代理拟合与校准", 3, wells(arm))
        for arm in (*old.ALL_ARMS[:6], "probe_only"):
            add("W1 代理拟合与校准", 9, wells(arm))
        for arm in old.ALL_ARMS:
            add("W1 代理资格", 2, wells(arm))
            add("正式 W1 1024", 32, wells(arm))
    legacy = old.estimate(s, o, elapsed, c, stress)
    for key in ("NUTS 接口资格", "正式 NUTS 两预算", "编译对照与剖析"):
        result[key] = legacy[key]
    formal = sum(n for k, (n, _) in result.items() if k.startswith("正式"))
    if (sum(n for n, _ in result.values()), formal) != (10570, 8128):
        raise ValueError("v2.1 inventory changed")
    return dict(result)


def forecast(measured):
    """measured maps 24 keys to elapsed worker plus independent audit, in seconds."""
    if set(measured) != set(MATCH) or not all(math.isfinite(x) and x > 0 for x in measured.values()):
        raise ValueError("Expected 24 unique, positive native costs")
    data = sources()
    ratios, deviations = {}, []
    for key in MATCH:
        name, dev, k, arm = key
        model = (64, 65536) if name == "g64" else old.LOGISTIC
        baseline = price(*data[:2], model, 1024, dev, k, arm, False)
        ratio = measured[key] / baseline
        ratios[key] = max(1.0, ratio)
        deviations.append(
            dict(
                cell=list(key),
                measured_seconds=measured[key],
                expected_seconds=baseline,
                ratio=ratio,
                review=max(ratio, 1 / ratio) > 1.25,
            )
        )
    remaining, projected = {}, {}
    for stress in (False, True):
        rates = {}
        for model, dev, kernel in itertools.product(("g64", "logistic_check"), old.DEVICES, old.KERNELS):
            for arm in (*old.ALL_ARMS, "probe_only"):
                basis = arm if arm in ("sequential", "w64") else "w32"
                before = 1 if not stress or arm == "sequential" else 3 if arm in ("w32", "w64") else 1.5
                rates[model, dev, kernel, arm] = max(1.0, ratios[model, dev, kernel, basis] / before)
        rows = ledger(data, stress, rates)
        label = "stress" if stress else "base"
        projected[label] = {
            g: max(h, projected.get("base", {}).get(g, 0.0))
            for g, (_, h) in rows.items()
            if not g.startswith("首阶段")
        }
        remaining[label] = sum(projected[label].values())
    return dict(
        remaining_hours=remaining,
        by_module_hours=projected,
        cells=deviations,
        review_count=sum(r["review"] for r in deviations),
        automatic_release=False,
    )


def main():
    data = sources()
    base, high = (ledger(data, f) for f in (False, True))
    print("# v2.1 剩余任务与机时\n")
    print("同一份输入含四条链。常规时钟与独立核验的合计用于排期。两种情景均未包含非计划重试与开发时间。")
    print("\n| Windows 模块 | 调用数 | 基准小时 | 压力小时 |\n|---|---:|---:|---:|")
    for key, (n, h) in base.items():
        print(f"| {key} | {n} | {h:.3f} | {high[key][1]:.3f} |")
    for label, prefix in (("首阶段小计", "首阶段"), ("正式小计", "正式"), ("全部 Windows", "")):
        n = sum(x[0] for k, x in base.items() if k.startswith(prefix))
        hours = [sum(x[1] for k, x in book.items() if k.startswith(prefix)) for book in (base, high)]
        print(f"| **{label}** | **{n}** | **{hours[0]:.2f}** | **{hours[1]:.2f}** |")
    units = 24 + 576 + 8 + 2760 + 6 + 10570
    mac = [
        units * sec / 3600 + 107 * mins / 60 + ref / 60 + other
        for sec, mins, ref, other in ((1.5, 2, 5, 2), (4, 5, 15, 6))
    ]
    print(f"\nMac 常规核对按 {units} 个单位，另计历史 ODE 核对、独立参考和移交汇总。")
    print("\n| 排期 | 基准小时 | 压力小时 |\n|---|---:|---:|")
    print(f"| Mac 预留 | {mac[0]:.2f} | {mac[1]:.2f} |")
    print(f"| 两机完全串行 | {hours[0] + mac[0]:.2f} | {hours[1] + mac[1]:.2f} |")
    print(f"| Windows 按 80% 倒算额度 | {hours[0] / 0.8:.2f} | {hours[1] / 0.8:.2f} |")
    print(
        "\n取自 Windows cca7842 的 7 份记录及 W1 历史核验时钟。原始清单和 W1 成本文件的 SHA-256 分别为"
    )
    print(old.MANIFEST_SHA256, "和", hashlib.sha256(WELLS.read_bytes()).hexdigest(), "。")
    print("\n完整假设与放行条件见 [决策稿](DECISIONS.md)。")


if __name__ == "__main__":
    main()
