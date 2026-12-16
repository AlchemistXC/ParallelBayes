# Windows 第二阶段 · 先做 26 项资格

使用[本次一键提示词](CODEX-PROMPT.md)及[实验与容量说明](../../docs/prospective-first-use-v2.1/PRIORITY26.md)。第一阶段已完成，原始 123 项结果、124 份回执与[旧版交接](https://github.com/AlchemistXC/ParallelBayes/blob/99e4361362caf888be7d8333e32af175f72d5e9b/handoff/prospective-first-use-v2.1/README.md)留作复核。不要调用原调参或 CUDA 恢复入口。

## 操作顺序

原生 Windows 11 x64，在首次克隆前执行第一段。每步检查错误和退出码，条件不符即停止。磁盘门槛取自[全量存储估计](../../docs/prospective-first-use-v2.1/FULL-CAPACITY.md)。

~~~powershell
$ErrorActionPreference = 'Stop'
$d = Get-PSDrive -Name D -PSProvider FileSystem
if ($null -eq $d.Free -or $d.Free -lt 1028GB) { throw "STOP: D: free bytes $($d.Free)" }
$d.Free / 1GB
~~~

仅在新检出和新输出均不存在时克隆。保留全部 Git 祖先以核对第一阶段来源。核对远端 URL、分支、干净工作树、HEAD 与交接提交。首次启动 HEAD 还须与远端分支头相同。

~~~powershell
git clone --branch codex/first-use-v21-windows --single-branch https://github.com/AlchemistXC/ParallelBayes.git D:\PB21\v21-priority26
Set-Location D:\PB21\v21-priority26
git remote get-url origin
git status -sb
git rev-parse HEAD
git ls-remote --exit-code --heads origin refs/heads/codex/first-use-v21-windows
.\handoff\prospective-first-use-v2.1\priority26.ps1 -StorageOnly
.\handoff\prospective-first-use-v2.1\priority26.ps1 -PlanOnly
~~~

原件 D:\PB21\stage1-cuda1 全程只读。沿用 D:\workspace\ParallelBayes\.venv-win-torch\Scripts\python.exe、D:\Tools\R-4.6.1\bin\Rscript.exe 及 D:/Tools/R-library-4.6。若原件 repair.json 的 preflight 路径不同，核实受信任的原安装后在计划和执行命令中显式给出同一组 -Python 和 -Rscript 绝对路径。不要更新环境。核对计划的 26 个唯一 ID、批次 16 / 2 / 8、159744 次新增转移及 automatic_release=false 后执行一次。

~~~powershell
.\handoff\prospective-first-use-v2.1\priority26.ps1
~~~

运行中保持工作站独占，监控至自然退出，保留输出及单独 CUDA 预检记录。需要日志时保存在工作树和原件、新结果树以外。不得增加总超时。控制器核对来源、清单、存储、已提交任务与配对路径，按顺序自动检查第 16、18、26 项。时间与字节偏差标记供复核，硬件、校验、数值或内存异常立即停下。

## 暂停与恢复

需主动暂停时在已存在的输出目录新建空文件 D:\PB21\phase2-priority26\PAUSE，等待当前任务结束，不自动移除标记。若发生异常，保留所有文件和日志，先汇报。不得手工补回执、覆盖封存、重试失败项或另开一份。仅在确认中断、身份和输入相符、原主控与 Job 已退出、无 PAUSE、无失败回执、无可疑半成品后，才可用相同提交、原工作树和相同命令恢复。控制器会核验已完成项，保留未封存的中断尝试。遇到完整结果缺回执、残留 ZIP.partial 或文件冲突须停下复核。

## 完成与回传

所有输出写入 D:\PB21\phase2-priority26。清单 SHA256.json 覆盖树内证据，批次核查见 batch-16.json、batch-18.json、batch-26.json。核对 REVIEW.md、qualification.csv、summary.json、SHA256.json 和同级 phase2-priority26-private.zip 的字节数和 SHA-256。私有包只含新树。原件保留以备配对复核。完成后不启动任何其他任务。报告要求见[提示词](CODEX-PROMPT.md)。
