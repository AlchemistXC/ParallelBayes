# Windows Codex 一键提示词

复制以下整段。若交接消息提供了精确提交号，同时核对该提交号。

~~~text
请在这台原生 Windows 11 x64、Ryzen 7 9800X3D、RTX 5080 上实际执行 ParallelBayes v2.1 第二阶段首批资格，持续监控至 26 项完成或明确停点，再用中文汇报。仅授权这 26 项。不得使用 WSL、虚拟机或容器，不得上传文件或推送 Git。

1. 第一件事是用原生 PowerShell 执行 $d = Get-PSDrive -Name D -PSProvider FileSystem，记录原始可用字节和 GiB。若读取失败、Free 为空或 $d.Free -lt 1028GB，立即停止，报告实际值和缺口，不克隆、不清理、不采样。检查原件 D:\PB21\stage1-cuda1 可读，保留所有旧检出、原件、回执、报告和 ZIP。

2. 仅在新检出 D:\PB21\v21-priority26 及新输出 D:\PB21\phase2-priority26、同级新 ZIP 和临时包均不存在时执行
git clone --branch codex/first-use-v21-windows --single-branch https://github.com/AlchemistXC/ParallelBayes.git D:\PB21\v21-priority26
Set-Location D:\PB21\v21-priority26
逐条检查退出码。确认来源、分支、工作树干净，首次启动时 git rev-parse HEAD 与 git ls-remote --exit-code --heads origin refs/heads/codex/first-use-v21-windows 相符，并核对交接提交。已有检出时只核对原身份，不拉取覆盖。阅读 AGENTS.md、handoff\prospective-first-use-v2.1\README.md 与 docs\prospective-first-use-v2.1\PRIORITY26.md。

3. 保持第一阶段依赖、驱动和 R 库不变，按 README 核对路径。依次执行
.\handoff\prospective-first-use-v2.1\priority26.ps1 -StorageOnly
.\handoff\prospective-first-use-v2.1\priority26.ps1 -PlanOnly
核对 identity=prospective-first-use-v2.1/phase2-priority26，total_new=26，批次为 16、2、8，复用 6 项仅作配对，新增 20 对，automatic_release=false。仅 G16、G64 的 CPU/CUDA MALA。全部吻合后直接执行
.\handoff\prospective-first-use-v2.1\priority26.ps1

4. 跟踪主控及 Job 到结束，保留 CUDA 预检与批次回执。418.59 小时是全量额度，不设实验总超时。时间和字节偏差依协议标记。遇 PAUSE、失败、身份冲突、磁盘不足或校验异常保留现场并汇报，不放宽阈值、不自行重试或清理。仅按 README 的明确中断恢复条件复用原目录。禁止手工启动 worker。已有完整封存时只核验并汇报。

5. 完成 26 项立即停止，确认主控和所有任务 Job 已退出。预期新增 159744 次转移、20 对新增路径、连同原 4 对共 24 对，本轮 26 项 R 往返一致，累计 149 项完成、10430 项未放行。严禁第 27 项、调参、校准、正式留出、W1、NUTS、ODE、参考链。报告提交号，运行前后 D 盘余量，各批成功、失败、中断、复用和未启动数，逐项实测与预测、纯采样、会话、交付及含审计耗时，求解轮数和分段推进量，路径误差及接受/拒绝失配、未定义诊断、CPU 和显存峰值、时间与字节越线项及对 418.59 小时排期的影响。分别给出 REVIEW.md、qualification.csv、summary.json、SHA256.json 和 D:\PB21\phase2-priority26-private.zip 的本机路径、大小和 SHA-256。若提前停止只报可核验事实、原始错误和证据位置，保持私有材料在本机。
~~~
