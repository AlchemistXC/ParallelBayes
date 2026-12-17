# Windows Codex 一键执行提示词 · 16 项中间窗口

复制以下整段。若交接消息给出了确切提交号，必须同时核对该提交号。

~~~text
请在原生 Windows 11 x64、Ryzen 7 9800X3D、RTX 5080 上，实际执行 ParallelBayes v2.1 第二阶段 W8、W16 的 16 项资格实验。监控到完成或明确停点，然后用中文汇报。禁止 WSL、容器和虚拟机，不上传原始文件、不推送 Git。

1. 第一步用原生 PowerShell 检查 D 盘。
$ErrorActionPreference = 'Stop'
$d = Get-PSDrive -Name D -PSProvider FileSystem
if ($null -eq $d.Free -or $d.Free -lt 1028GB) { throw "STOP: D: free bytes $($d.Free)" }
$d.Free / 1GB
若无法读取或低于 1028 GiB，立即报告实测及缺口，不克隆、不清理、不采样。确认 D:\PB21\stage1-cuda1 和 D:\PB21\phase2-priority26 均完整可读，旧结果、检出、日志、失败回执和 ZIP 一律保留。

2. 若新检出和 D:\PB21\phase2-middle16 及其同名归档、临时包、重放回执均不存在，完整克隆：
git clone --branch codex/first-use-v21-windows --single-branch https://github.com/AlchemistXC/ParallelBayes.git D:\PB21\v21-middle16
Set-Location D:\PB21\v21-middle16
git remote get-url origin
git status -sb
git rev-parse HEAD
git ls-remote --exit-code --heads origin refs/heads/codex/first-use-v21-windows
逐条核对退出码、正确来源、分支、工作树干净和交接 SHA。首次运行必须与远端同分支一致。已有检出只核对原身份，不覆盖。阅读 AGENTS.md、handoff\prospective-first-use-v2.1\README.md 及 docs\prospective-first-use-v2.1\MIDDLE16.md。保持原驱动、Python、CUDA、R 和 R 库配置。

3. 依次运行并核对：
.\handoff\prospective-first-use-v2.1\middle16.ps1 -StorageOnly
.\handoff\prospective-first-use-v2.1\middle16.ps1 -PlanOnly
要求 identity=prospective-first-use-v2.1/phase2-middle16，total_new=16，batches=[8,4,4]，只含 G16、G64 两份输入，CPU、CUDA 各自的 MALA W8 和 W16。四份原始输入、八个顺序参照只读复用。new_transitions=98304，remaining_after=10414，automatic_release=false。若全部通过，直接执行一次：
.\handoff\prospective-first-use-v2.1\middle16.ps1

4. 保留控制台输出到树外新日志，监控主控和所有 Windows Job，检查第 8、12、16 项处的批次回执。418.59 小时是全量机时额度，不设总超时。时间与存储预测偏差按协议标记。尊重现有暂停安排。遇 PAUSE、故障、磁盘不足、身份冲突、路径或数值校验异常，保留现场，停止并汇报。禁止自行放宽阈值、手工调用 worker、重试失败或删除证据。仅按 README 的明确中断恢复规则复用原目录。已有完整封存时仅只读核验。

5. 第 16 项后停止采样。等待脚本完成私有 ZIP 校验和只读 NumPy/R 重放。核对新增 16 对路径、98,304 次转移、本矩阵累计 40 对共 48 项，累计成功 165、剩余 10,414。确认主控和所有任务 Job 都已退出。不得运行第 17 项、重新调参、其他资格、校准、正式留出、W1、NUTS、ODE 或参考链。

6. 用中文汇报提交号、环境、前后磁盘余量、批次成败及中断复用、逐项预测与实测、越线项、各时钟、轮数、分段推进量、接受率、配对与数值核验、未定义诊断、资源峰值及对总预算的影响。按设备、输入比较同一顺序基线及 W4、W8、W16、W32、W64，保留不利结果。给出 D:\PB21\phase2-middle16 下 REVIEW.md、qualification.csv、summary.json、SHA256.json 及树外 phase2-middle16-private.zip、phase2-middle16-recheck.json 的路径、字节数和 SHA-256。提前停止时只报告已核实事实、原始错误和证据位置。保留全部私有材料在本机，等待 Mac 复核。
~~~
