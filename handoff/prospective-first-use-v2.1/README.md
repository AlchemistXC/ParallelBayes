# Windows 第二阶段 · W8 和 W16

本轮只执行 16 项。参见[可复制提示词](CODEX-PROMPT.md)和[实验决策及验收](../../docs/prospective-first-use-v2.1/MIDDLE16.md)。[前批交接说明](https://github.com/AlchemistXC/ParallelBayes/blob/7d13b7bb0c297284b1ad4da3482b7faf1f584626/handoff/prospective-first-use-v2.1/README.md)仅供查阅。

## 启动顺序

原生 Windows 11 x64，逐条检查退出码。第一步在克隆前检查 D 盘，读取失败或不足即停。

~~~powershell
$ErrorActionPreference = 'Stop'
$d = Get-PSDrive -Name D -PSProvider FileSystem
if ($null -eq $d.Free -or $d.Free -lt 1028GB) { throw "STOP: D: free bytes $($d.Free)" }
$d.Free / 1GB
~~~

确认 D:\PB21\stage1-cuda1、D:\PB21\phase2-priority26 两棵原件完整可读。不得更改任何已有原件、检出、回执或 ZIP。仅当新检出、新输出和相应 ZIP、临时包、重放回执均不存在时执行完整分支克隆。已有检出只核对来源和提交。遇到身份冲突立即停止。

~~~powershell
git clone --branch codex/first-use-v21-windows --single-branch https://github.com/AlchemistXC/ParallelBayes.git D:\PB21\v21-middle16
Set-Location D:\PB21\v21-middle16
git remote get-url origin
git status -sb
git rev-parse HEAD
git ls-remote --exit-code --heads origin refs/heads/codex/first-use-v21-windows
~~~

核对交接 SHA，首次启动还须与远端同分支相符。使用上一批环境。启动器默认 D:\workspace\ParallelBayes\.venv-win-torch\Scripts\python.exe、D:\Tools\R-4.6.1\bin\Rscript.exe，进程内使用 D:/Tools/R-library-4.6。对照上一批 identity.json 的 preflight 检查受信任的本机安装。如原路径有别，核实后为计划与执行都提供对应的 -Python 和 -Rscript 绝对路径。

~~~powershell
.\handoff\prospective-first-use-v2.1\middle16.ps1 -StorageOnly
.\handoff\prospective-first-use-v2.1\middle16.ps1 -PlanOnly
~~~

确认总计 16，依次 8、4、4 项，沿用 4 份输入与 8 项顺序参照，只运行两个中间窗口。automatic_release=false。全部通过后启动一次。

~~~powershell
.\handoff\prospective-first-use-v2.1\middle16.ps1
~~~

保持工作站独占。若需日志，写入 D:\PB21\phase2-middle16-console.log 等树外新文件，不覆盖既有日志。注意原 R 区域设置警告，保留完整输出。监控至结束，不设置实验总超时。启动器核对环境，执行显存预检，按批验证并封存，在成功时自动重放 NumPy 路径及 R 诊断，随后退出。

## 停止、恢复与交付

主动暂停时，在已建立的 D:\PB21\phase2-middle16 内创建空文件 PAUSE。等待当前任务完成，尊重现有暂停安排。遇暂停或异常保留现场并汇报。不得删除回执、移除暂停标志、重复失败项或绕过控制器。仅在明确中断、原 Job 已退出、无失败回执和 PAUSE、提交与环境一致且无可疑半成品时，才能以同命令恢复。控制器复用已封存的成功项，保留早期未封存尝试。遇到部分归档或完整结果缺回执须停止复核。若已有完整封存，只读核验，禁止重新采样。

核对输出树 D:\PB21\phase2-middle16，树外 D:\PB21\phase2-middle16-private.zip 和 D:\PB21\phase2-middle16-recheck.json。把路径、摘要和实测结果报告给用户，私有材料保留本机。恢复和 Mac 复核须保留两棵历史树。可单独使用下列只读命令，PY、RS、FIRST、PRIOR、NEW、ZIP、REPORT 分别指对应解释器、两棵历史树、已核验解包的新树、私有包与新树外报告路径。

~~~sh
"$PY" -B scripts/first_use_v21/middle.py --verify-zip "$ZIP" --output "$NEW"
"$PY" -B scripts/first_use_v21/middle.py --recheck --source "$FIRST" --previous "$PRIOR" --output "$NEW" --rscript "$RS" --report "$REPORT"
~~~
