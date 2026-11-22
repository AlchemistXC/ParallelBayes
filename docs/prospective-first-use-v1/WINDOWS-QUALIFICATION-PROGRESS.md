# Windows 资格任务状态快照

`scripts/prospective_plan/qualification_progress.py` 按原计划读取 31 批的 880 个任务。每项含原目标、预算、重复、设备、核及执行方式。它分别标记账本终态、原生 Job 中正在运行的任务、已有目录但无账本终态的尝试和未开始项。读取仅使用完整 JSONL 行。未封口的行单列，未知费用留空。原生任务判定读取已核实所属 Job 的成员与命令；未查询 Job 时状态明确标为未观察。此工具只读，完整逐文件检查仍使用 `reconcile_qualification_batches.py` 和 `audit_qualification.py`。累计调用时间仅计账本内各 worker 已知墙钟，排队、开发校准和独立审计另有回执。

2026-11-23 03:08 日本时间保存了原生快照 `output/qualification-progress-native-02/status.json`。SHA-256 `5722e0dbb9a7f62b6910b64ce35a664bb8667fbd2f2de6d5bdd8e5d920b1352c`。46 完成、0 失败、1 项实际运行、833 项未开始。第 2 批 Job 有五个活动进程，正在执行 CPU/MALA W64，第一份四链高斯输入。读取时 46 项账本调用的已知墙钟合计 386.47 秒。D 盘可用空间 1,366,636,916,736 字节。快照时正式留出调用为 0。

便携回归 70 通过、0 失败、0 跳过，XML SHA-256 `666ec3df13e52f8675ac8cf853c8b581b5f5b7a5bf751bf15177719576d5cdd0`。首次测试的模拟目录达到 Windows 路径长度限制，保留失败 XML 与日志后，改用第 2 批的目录夹具，在新目录通过。原生任务路径和原始结果未因测试变更。

在原生 Windows PowerShell 上保存一份新快照：

```powershell
& $pbPython -B scripts/prospective_plan/qualification_progress.py --evidence-output output --snapshot <新快照路径> --observe-native-jobs
```

移交后只读文件时省略 `--observe-native-jobs`。该模式无法确认 Windows 进程存活或结束。

`qualification_closeout.py` 在原生进程静止后，以同一共享锁读取 31 批账本及独立回放，重核全部账本成员 SHA-256。它单列第 4 步、性能剖析和三份最长链预测复核，并保存失败与未有终态的项目。实际共享锁竞争测试退出码 1，未创建对账输出，原命令及 stderr SHA-256 在 `output/qualification-closeout-guard-evidence-01/receipt.json`。源提交 `51612dd69d0e14ceacc84a00a63ccc5e6ffad54e` 的收尾控制器 PID 17016 已核实在等待，启动回执 `output/qualification-closeout-launch-01.json`。便携回归 75 通过、0 失败、0 跳过，XML SHA-256 `d240dd33eb1ea65a6817c6988b60c0c8a3d3077147cd36f428cf6ba9e73711ff`。

2026-11-23 03:16 JST 第 2 批 38 完成、0 失败、1 运行、25 未开始。全量为 70 完成、0 失败、1 运行、809 未开始。正式留出调用为 0。快照 `output/qualification-progress-native-06/status.json` 记录原生 Job 与当时任务状态。资格科学签发与容量回执仍按原研究门槛核查。

03:23 JST 读取活跃 Job 时恰逢 worker 已写终态、父进程继续登记下一任务。对账采样现在在 Job 与目录观察前后比对原账本字节，若同时追加则重新观察，连续变化保留稳定性标记。全部原账本和任务资产逐字节保持原样。相关回归 5 通过，XML SHA-256 `cb149e529e7188f887d39faec6d8a97d3f5ecdac7c2efe3e254d7aad762d765a`。

03:40 JST 第 3 批开发校准的 CPU 组合各完成 60 个完整调用及 9 个探测。原生 Job 随后运行 CUDA RWM，观测时已有 15 个完整调用及 2 个探测完成。保留的 W32 终态与实际结果哈希一致，包含 `cuda:0`、float64、1,536 步独立路径核验及接受事件零失配。回执 `output/gaussian-corner-03-cuda-start-observation-01.json`，SHA-256 `0a49213fac4fdc4027c96c767d2e2e8a74f9323f0ce4d0fd4fc257748f5ba3a1`。开发校准单计，同一观测的资格账本为 96 完成、784 未开始。

## 搬移后重建 R 诊断

对一批已经关闭的资格结果，先用 `replay_early_gaussian.py` 做独立路径与接受事件回放。随后用接收机实际的 Rscript 和 posterior 库重算保留样本诊断。以下示例为第 2 批，两个分析输出路径均须新建。

```sh
python -B scripts/prospective_plan/replay_early_gaussian.py \
  /reception/output/gaussian-corner-02-results-01 /analysis/batch-02-paths.json
python -B scripts/prospective_plan/replay_qualification_diagnostics.py --batch 2 \
  --evidence /reception/output/gaussian-corner-02-results-01 \
  --output /analysis/batch-02-r --rscript /path/to/Rscript --r-library /path/to/R-library
```

诊断入口核对原账本、二进制大小与 SHA-256、保留轨迹坐标和 iteration × chain × variable 次序。只在输出目录下暂存一个任务的传输文件和 R 往返二进制，保存重建的诊断、命令与日志。均值、标准差、Rhat、bulk/tail ESS 和 MCSE 的容差为 `1e-9 + 1e-8 * abs(original)`，未定义值以 `null` 对比。原采样失败、缺少账本终态、R 执行失败、诊断偏差和证据缺口各有状态。此入口调用现有 `posterior_diagnostics.R`，采样器调用数为 0。

真实首两批各一项存档传输核验保存在 `output/qualification-r-diagnostics-tests-01`，传输回执 SHA-256 `6ef87507bfd614a081d00c6354e874ac026df0c8c2eeee3cc5e6fa984521273c`。当前便携回归为 5 通过、0 失败、0 跳过，`output/qualification-r-diagnostics-tests-02/tests.xml` 的 SHA-256 `b390754a55ad5cd1333aae44d2d4db936028b20b66c99c7120989e352f792503`。接收端重算仍需实际执行。
