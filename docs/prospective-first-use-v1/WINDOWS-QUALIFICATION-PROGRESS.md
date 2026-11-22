# Windows 资格任务状态快照

`scripts/prospective_plan/qualification_progress.py` 按原计划读取 31 批的 880 个任务。每项含原目标、预算、重复、设备、核及执行方式。它分别标记账本终态、原生 Job 中正在运行的任务、已有目录但无账本终态的尝试和未开始项。读取仅使用完整 JSONL 行。未封口的行单列，未知费用留空。原生任务判定读取已核实所属 Job 的成员与命令；未查询 Job 时状态明确标为未观察。此工具只读，完整逐文件检查仍使用 `reconcile_qualification_batches.py` 和 `audit_qualification.py`。累计调用时间仅计账本内各 worker 已知墙钟，排队、开发校准和独立审计另有回执。

2026-11-23 03:08 日本时间保存了原生快照 `output/qualification-progress-native-02/status.json`。SHA-256 `5722e0dbb9a7f62b6910b64ce35a664bb8667fbd2f2de6d5bdd8e5d920b1352c`。46 完成、0 失败、1 项实际运行、833 项未开始。第 2 批 Job 有五个活动进程，正在执行 CPU/MALA W64，第一份四链高斯输入。读取时 46 项账本调用的已知墙钟合计 386.47 秒。D 盘可用空间 1,366,636,916,736 字节。快照时正式留出调用为 0。

便携回归 70 通过、0 失败、0 跳过，XML SHA-256 `666ec3df13e52f8675ac8cf853c8b581b5f5b7a5bf751bf15177719576d5cdd0`。首次测试的模拟目录达到 Windows 路径长度限制，保留失败 XML 与日志后，改用第 2 批的目录夹具，在新目录通过。原生任务路径和原始结果未因测试变更。

在原生 Windows PowerShell 上保存一份新快照：

```powershell
& $pbPython -B scripts/prospective_plan/qualification_progress.py --evidence-output output --snapshot <新快照路径> --observe-native-jobs
```

移交后只读文件时省略 `--observe-native-jobs`。该模式无法确认 Windows 进程存活或结束。
