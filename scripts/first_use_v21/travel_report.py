"""Read-only progress, and reproducible human-facing tables derived from receipts."""

import csv
import io
import json
import os
import uuid

import phase1 as s


def publish(path, body, write):
    buf = body.encode("utf-8")
    if write and not path.exists():
        temp = path.with_suffix("." + uuid.uuid4().hex + ".tmp")
        with temp.open("xb") as f:
            f.write(buf)
            f.flush()
            os.fsync(f.fileno())
        temp.rename(path)
    if path.read_bytes() != buf:
        raise ValueError("Changed review file: " + path.name)


def status(root):
    """Report a live snapshot without trusting it for dispatch or doing a full archive scan."""
    if not root.is_dir():
        raise FileNotFoundError(root)
    batches = sorted(root.glob("batch-????.json"))
    last = s.read(batches[-1]) if batches else {}
    tasks = s.read(root / "schedule.json") if (root / "schedule.json").is_file() else []
    counts = {
        "completed": 0,
        "unsupported": 0,
        "not_started_due_to_compiler": 0,
        "failed": 0,
    }
    current = None
    for task in tasks:
        path = root / "runs" / task["id"]
        attempts = sorted(path.glob("attempt-*"))
        if not attempts:
            current = {"next": task["id"]}
            break
        item = attempts[-1]
        if not (item / "receipt.json").is_file():
            current = {"unsealed": task["id"], "attempt": item.name}
            break
        receipt = s.read(item / "receipt.json")
        if receipt["status"] != "completed":
            current = {"quarantined": task["id"], "error": receipt.get("error")}
            counts["failed"] += 1
            break
        if task["phase"] == "cold":
            if s.read(item / "work/result.json")["status"] == "unsupported":
                counts["unsupported"] += 1
                counts["not_started_due_to_compiler"] += 2
            else:
                counts["completed"] += 3
        else:
            counts["completed"] += 1
    original = root / "recovery.json"
    if original.is_file():
        counts["original_failure"] = s.read(original)["failure"]
        counts["retry_attempt_exists"] = (
            root / "runs" / counts["original_failure"]["id"] / "attempt-002"
        ).exists()
    return dict(
        snapshot_only=True,
        pause_marker=(root / "PAUSE").exists() or (root.parent / "PAUSE").exists(),
        **counts,
        current=current,
        batches=len(batches),
        last_budget=last.get("budget"),
        sealed=(root / "SHA256.json").is_file(),
        archive_index=(root.with_name(root.name + "-private") / "index.json").is_file(),
        replay_report=(root.with_name(root.name + "-recheck.json")).is_file(),
    )


def render(root, summary, write):
    stream = io.StringIO(newline="")
    cols = [
        "id",
        "outcome",
        "worker_id",
        "worker_seconds_once",
        "base_seconds_per_worker",
        "stress_seconds_per_worker",
        "time_review",
        "storage_review",
        "attempt_bytes",
        "end_to_end_seconds",
        "session_seconds",
        "sample_seconds",
        "audit_seconds",
        "rounds",
        "acceptance_rate",
        "esjd",
        "max_normalized_error",
        "decision",
        "undefined",
    ]
    previous = summary.get("previous_failure")
    if previous:
        cols.extend(
            (
                "previous_failure_seconds_once",
                "previous_failure_elapsed_seconds_info",
                "previous_failure_receipt_sha256",
            )
        )
    table = csv.DictWriter(stream, fieldnames=cols, lineterminator="\n")
    table.writeheader()
    for row in summary["records"]:
        path = root / "runs" / row["id"] / row["attempt"] / "work/result.json"
        result = s.read(path)
        for j, label in enumerate(row["labels"]):
            stage = label.split("-", 1)[0]
            r = result["phases"].get(stage, {}) if len(row["labels"]) > 1 else result
            state = row["status"]
            if j and state == "unsupported":
                state = "not_started"
            d = {k: r.get(k) for k in cols}
            d.update(
                id=label,
                worker_id=row["id"],
                outcome=state,
                max_normalized_error=r.get("audit", {}).get("max_normalized_error"),
                decision=json.dumps(r.get("decision"), sort_keys=True),
                undefined=json.dumps(
                    r.get("delivery", {}).get("undefined"), sort_keys=True
                ),
            )
            if j == 0:
                d.update(
                    worker_seconds_once=row["worker_seconds"],
                    base_seconds_per_worker=row["base_seconds"],
                    stress_seconds_per_worker=row["stress_seconds"],
                    time_review=row["time_review"],
                    storage_review=row["storage_review"],
                    attempt_bytes=row["attempt_bytes"],
                )
            if previous and label == previous["id"]:
                d.update(
                    previous_failure_seconds_once=previous["worker_seconds"],
                    previous_failure_elapsed_seconds_info=previous["elapsed_seconds"],
                    previous_failure_receipt_sha256=previous["receipt_sha256"],
                )
            table.writerow(d)
    publish(root / "results.csv", stream.getvalue(), write)
    b = summary["budget"]
    text = f"""# ParallelBayes v2.1 旅行期间的冻结前实验

已到达采样停点。私有分包及独立重放状态另见树外 index.json 和重放回执。正式留出、真实水井数据、ODE 和参考链均未启动。

| 项目 | 数量 |
|---|---:|
| 预定任务 | {summary["planned"]} |
| 完成 | {summary["completed"]} |
| 无法编译的冷态任务 | {len(summary["unsupported"])} |
| 相应未启动的热态及剖析 | {summary["technical_unstarted"]} |
| 保留的中断尝试 | {summary["interrupted"]} |
| 已核验的新增 MH 配对 | {summary["mh_pairs"]} |
| 时间复核标记（按进程） | {summary["time_review"]} |
| 存储复核标记（按进程） | {summary["storage_review"]} |

results.csv 每行对应一个预定任务，技术对照的三项共用一次工作进程计时，仅在冷态行计入。summary.json 保留实际执行器、诊断和逐进程核验记录。无法编译的任务不计为成功，见对应 work/unsupported.log。树深上限命中数缺测按缺失报告。

累计已知工作进程用时 {b["known_seconds"] / 3600:.3f} 小时。按剩余正式清单和原单价，基准 {b["remaining_base_h"]:.3f} 小时，压力 {b["remaining_stress_h"]:.3f} 小时。计入预留后的需求为 {b["required_h"]:.3f} 小时，额度为 418.59 小时。中断中未能计时的部分另列，编译不可用项未计重做费用。上述值须在协议冻结前重新核算。

提交 `{summary["commit"]}`。本次没有自动放行正式研究。
"""
    if previous:
        retry = next(r for r in summary["records"] if r["id"] == previous["id"])
        text += f"""
## 原始失败与一次授权重试

原提交 {summary["original_commit"]} 的 {previous["id"]} 在读取 Inductor 模板时发生 GBK 解码错误。首次失败退出码为 1，未交付轨迹。工作进程计时 worker_seconds 为 {previous["worker_seconds"]} 秒，预算仅计入这笔费用一次，见 results.csv 的 previous_failure_seconds_once。控制器对该次尝试的计时 elapsed_seconds 为 {previous["elapsed_seconds"]} 秒，已包含工作进程耗时，仅作说明，见 previous_failure_elapsed_seconds_info。原失败回执 SHA-256 为 {previous["receipt_sha256"]}。

用同一输入在隔离的 UTF-8 子进程重试一次，回执为 {retry["attempt"]}，结局为 {retry["status"]}。2,286 个预定标签的分母保持不变。原尝试保存在 attempt-001，停点报告在 stop-review，接续身份见 recovery.json。
"""
    publish(root / "REVIEW-zh.md", text, write)
