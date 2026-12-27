# Windows Codex 提示词 · 旅行期间的完整冻结前队列

**12 月 27 日的编码故障现场请直接使用[单次接续提示词](UTF8-RECOVERY.md)。** 以下为原始队列说明。该现场只使用 `-Utf8Recovery` 入口，原目录保持只读。

复制下文前，将 WINDOWS_COMMIT_TO_CHECK 替换为本次交接的 40 位提交号。已有部分结果时按恢复说明处理，禁止重新开始。

~~~text
请在原生 Windows 11 x64、9800X3D、RTX 5080 上实际执行 ParallelBayes v2.1 旅行队列。允许全天连续运行，不按日本时间 21:00 暂停。保留手动 PAUSE 和资源保护，保持工作站独占。不要使用 WSL、容器或虚拟机，不上传原始数据，不提交或推送代码。

第一步在 PowerShell 检查 D 盘，读取失败或可用空间不足 1,028 GiB 就停止，不克隆、不清理。逐条核对命令退出码。以下 $sha 须为交接消息给出的完整提交号。

$ErrorActionPreference = 'Stop'
$d = Get-PSDrive -Name D -PSProvider FileSystem
if ($null -eq $d.Free -or $d.Free -lt 1028GB) { throw "STOP D: free bytes $($d.Free)" }
$d.Free / 1GB
$sha = 'WINDOWS_COMMIT_TO_CHECK'
$repo = 'https://github.com/AlchemistXC/ParallelBayes.git'
$branch = 'codex/first-use-v21-windows'
$dir = 'D:\PB21\v21-travel'

先确认 D:\PB21 下 stage1-cuda1、phase2-priority26、phase2-middle16 三棵历史树完整可读，无 PAUSE。首次执行须确认新检出、新结果 phase2-travel、同名 -private 分包目录及 -recheck.json 均不存在。在以下位置克隆，不要改动任何原有检出或实验目录。
git clone --branch $branch --single-branch $repo $dir

如已存在检出，禁止重复克隆、重置或覆盖。切换到该目录，逐条核对来源、分支、工作树干净、本地 HEAD 及首次启动时远端同分支均与指定 SHA 一致。
Set-Location -LiteralPath $dir
git remote get-url origin
git status -sb
git rev-parse HEAD
git ls-remote --exit-code --heads origin "refs/heads/$branch"

阅读 AGENTS.md、handoff\prospective-first-use-v2.1\README.md 和 docs\prospective-first-use-v2.1\TRAVEL.md。启动前核实没有第二个控制器。全新启动按下列顺序执行，每一步成功才继续。
$entry = '.\handoff\prospective-first-use-v2.1\travel.ps1'
& $entry -StorageOnly
& $entry -PlanOnly

确认总计 2,286 项，开发 1,902 项、MH 资格 310 项、NUTS 资格 2 项、技术对照 72 项。92 批、2,238 个进程，前三批 24、6、12 项。formal=0，automatic_formal_release=false。通过后实际启动一次：
& $entry -ExpectedCommit $sha -Detached

保留独立后台进程。检查输出的日志目录、子进程 PID、start.json 及首个任务回执，主动核验首 42 项的三个批次。当前聊天可结束时也必须保持后台进程。不要设置整个研究的超时。进度可使用以下只读命令查看：
& 'D:\workspace\ParallelBayes\.venv-win-torch\Scripts\python.exe' -B scripts\first_use_v21\travel.py --status

若已有相同版本输出，先检查最新日志、Job 和 --status。仍在运行时只监控，禁止重复启动。只对明确中断且符合 README 规则的情况用同一命令加 -Resume；仅完整封存后的报告或重放异常用 -RecheckOnly。可自行诊断和处理缺少的锁定 Pyro、临时文件锁、可核实中断及未发布分包，遵守控制器重试上限。不得删除旧尝试、改动冻结参数或源码、改设备、调低精度、重试已记录的失败、移除 PAUSE 或绕过预算。遇数据不符、科学门槛异常、内存保护、存储不足、身份漂移等，保存现场停止并报告。

每个阶段如实区分已启动、已完成、失败、不可用、未启动及待核验。自动写入中文报告、结果表、SHA256 清单和私有 ZIP 分包，做独立 NumPy/R 重放，核对最终退出码。以中文报告环境、进度、异常、用时、预算余量、剩余磁盘、证据路径和 SHA-256。即使全部通过也在协议冻结前停止。保留 418.59 小时总额度，禁止启动正式 8,128 项、真实 W1、ODE、参考链或自动揭盲。
~~~
