# ParallelBayes v2.1 · 冻结前连续运行

**12 月 27 日的编码故障现场请直接使用[单次接续提示词](UTF8-RECOVERY.md)。** 以下为原始队列说明。该现场只使用 `-Utf8Recovery` 入口，原目录保持只读。

使用[复制提示词](CODEX-PROMPT.md)和[任务表](../../docs/prospective-first-use-v2.1/TRAVEL.md)。上一批 [middle16 交接](https://github.com/AlchemistXC/ParallelBayes/blob/f8ba82b231613186cbe23e6f95d188be999a95b3/handoff/prospective-first-use-v2.1/README.md)已完成，历史入口不再派发。

## 首次启动

使用原生 Windows 11、64 位 PowerShell 和本机 Python。克隆前先检查 D 盘可用空间至少 1,028 GiB。三棵源树必须保留在 D:\PB21，目录名为 stage1-cuda1、phase2-priority26、phase2-middle16。新检出固定为 D:\PB21\v21-travel。新输出位于 D:\PB21\phase2-travel。不要覆盖任何树、归档或日志。

在清洁检出根目录，将 `$sha` 设为交接消息提供的 40 位提交号，先核对远端分支和本地 HEAD。每个命令分别核对成功再继续。

~~~powershell
$entry = '.\handoff\prospective-first-use-v2.1\travel.ps1'
& $entry -StorageOnly
& $entry -PlanOnly
& $entry -ExpectedCommit $sha -Detached
~~~

默认全天运行，本次旅行不传 `-Daytime`。程序在当前用户会话中启动独立 PowerShell，运行期间临时请求系统保持唤醒，显示器仍可休眠。使用 Win+L 锁屏即可。避免注销、重启、切断电源和同时占用 CPU 或 GPU。该请求无法阻止系统更新重启、显式休眠或断电。启动器不修改电源计划，不创建开机启动项，不依赖聊天持续在线。若系统或会话退出，需重新核对后恢复。

启动器沿用 D:\workspace\ParallelBayes\.venv-win-torch\Scripts\python.exe、D:\Tools\R-4.6.1\bin\Rscript.exe 和 D:/Tools/R-library-4.6。运行时核对历史 Python、PyTorch、驱动、显卡、R 库、代码清单和 SHA。仅当原环境未安装 pyro-ppl 且尚未锁定身份时，允许按照 `scripts/first_use_v21/travel_pyro.txt` 从 PyPI 下载五个固定 SHA-256 的纯 Python wheel 到全新私有目录。仅为 NUTS 预检与计算加载，不改旧虚拟环境。已经安装其他版本或下载、导入、校验失败时保留现场。不得自动升级 PyTorch、CUDA、驱动或操作系统，不为编译覆盖改用 WSL。

## 实时检查和暂停

启动器给出每次独立的日志目录 D:\PB21\phase2-travel-logs\<会话编号>。launch、child、start、run-N、recheck-N 和 exit 的 JSON 回执分开写入，stdout.log 和 stderr.log 保存详细信息。子进程已启动不能证明实验完成。只读查看进度可以运行以下命令。

~~~powershell
& 'D:\workspace\ParallelBayes\.venv-win-torch\Scripts\python.exe' -B scripts\first_use_v21\travel.py --status
~~~

需要手动暂停时，在新输出目录内建立空文件，等待本项自然结束。若输出尚未建立，可在 D:\PB21 建立同名标志。不得由控制器移走标志。

~~~powershell
New-Item -Path 'D:\PB21\phase2-travel\PAUSE' -ItemType File
~~~

## 自动恢复范围

- 临时文件共享或锁冲突返回 75 时，启动器等待 30、60 秒，最多自动恢复两次。每次先核对磁盘、暂停、检出、环境和历史身份。其他退出码保持原义。发现原任务的失败回执必须停止，不能将它当成暂时锁冲突。
- 从同版本同配置恢复时，逐项核验既有回执、输入、配对、批次和费用。成功项直接复用。只有上次未提交、进程 Job 已确认消失、无结果、无疑似已交付文件及错误日志的中断，才可为相同输入新增一次独立尝试。原件和未知耗时保留。已封存树仅复核，缺失的已发布归档不可重建替换。仅在分包索引尚未发布时允许以新暂存文件重建未完成的包。
- 对校验失败、显存或主存异常、存储不足、非有限数值、配对不符、网格边界、超过总预算、进程归属不清或退出码缺失，保留证据并停止。禁止自动改代码、阈值、步长、设备、留出范围及分母。单价偏离按协议标记。明确不支持的编译能力单独核算，允许后续独立对照继续。
- 若需再次接手，先看最后一次 exit.json、错误日志、--status 和 Windows Job。仍在运行时不要启动第二个控制器。确认属于明确可恢复中断后在同一检出运行 `& $entry -ExpectedCommit $sha -Resume -Detached`。主动暂停标志由用户决定何时解除。若仅外部重放或报告中断，完整 SHA256.json 和私有分包均已存在时用 `& $entry -ExpectedCommit $sha -RecheckOnly -Detached`，不调用采样器。

## 结束及交付

正常到达冻结前停点时核对 92 个批次、2,238 个工作进程回执和 2,286 个预定任务的分母。24 组技术对照每组由一个工作进程执行冷、热和剖析三项，故进程数不同于任务数。各批次按累计进程数命名，前三个里程碑为 batch-0024、batch-0030 和 batch-0042。全部成功时研究累计 2,451 项，尚余 8,128 项正式任务。若有不支持的编译，逐项列明未完成原因。

检查 D:\PB21\phase2-travel 的 REVIEW-zh.md、results.csv、summary.json、wells-selection.json、policy-lock.json、SHA256.json，以及树外 phase2-travel-private\index.json 和全部 ZIP 分包、phase2-travel-recheck.json。完结需同时看到运行和重放均成功、exit.json 为 0、Job 已退出。完整重放可以按下列方式在另一个本机目录复核，路径由收件方提供，分包目录与解包树并列。

~~~sh
"$PY" -B scripts/first_use_v21/travel.py --recheck --source "$FIRST" --previous "$PRIOR" --middle "$MIDDLE" --output "$NEW" --rscript "$RS" --report "$REPORT"
~~~

私有材料留在本机，只回报状态、异常、实测费用和 SHA-256，不上传任何私有文件。不得启动正式任务、真实 W1、ODE 或参考链。
