# Windows Codex 续跑提示词

适用于已完成 105 项并在首次 CUDA 显存限额初始化处停止的工作站。复制以下整段。

~~~text
请在本机原生 Windows 11 x64、Ryzen 7 9800X3D、RTX 5080 上实际执行 ParallelBayes v2.1 的 cuda-index-01 修复与续跑，监控至完成或明确停点，用中文汇报。只允许复用 105 项、重试一次 q-g64-cuda-rwm-w64 并完成 17 项未启动资格，最多新增 18 项。不要重新调参，不要重跑 CPU 已完成项，不启动校准、正式留出、W1、ODE、参考链及后续 10,456 项。禁止上传原始结果和私有包，禁止推送 Git。

1. 原件只读。保留 D:\PB21\v21、D:\PB21\v21-grid1、D:\PB21\stage1-boundary-review、D:\PB21\stage1-grid1 和 D:\PB21\stage1-grid1-stop-review 的全部内容。原执行提交为 d029c384b3d13f29b89542de9c4c4e018ce4fe25。不得在旧目录拉取、修改或清除回执。检查 D:\PB21\stage1-cuda1 及相关进程。若正在运行仅监控，若有 PAUSE 则保留并汇报。已存在恢复记录时，使用 repair.json 固定的提交、环境和目录，禁止新开另一份或拉取更新。

2. 首次运行用 Git for Windows 和原生 64 位 PowerShell 从公开分支独立检出。仅在新检出目录不存在且未有恢复结果时执行
   git clone --branch codex/first-use-v21-windows --single-branch https://github.com/AlchemistXC/ParallelBayes.git D:\PB21\v21-cuda1
   Set-Location D:\PB21\v21-cuda1
   核对 origin、当前分支、git status -sb 和 git rev-parse HEAD。首次启动核对 HEAD 与 git ls-remote --exit-code --heads origin refs/heads/codex/first-use-v21-windows 相同。已有新检出但无恢复记录时，仅在来源正确、工作树干净且无独有提交时可 git pull --ff-only origin codex/first-use-v21-windows。逐条检查退出码。阅读 AGENTS.md、docs\prospective-first-use-v2.1\CUDA-01.md 和 handoff\prospective-first-use-v2.1\README.md。

3. 保持上次的 Python、CUDA、R、R 库 D:/Tools/R-library-4.6、系统设置与驱动，禁止使用 WSL、虚拟机或容器。检查本地 SSD 余量至少 8 GiB。若上次使用了非默认解释器，核实 D:\PB21\stage1-grid1\identity.json 的 preflight.executable 和 preflight.rscript 为原受信任的本地安装，再把对应的 -Python 和 -Rscript 绝对路径显式传给以下两条命令。两次均须带 -CudaRecovery。

   .\handoff\prospective-first-use-v2.1\continue-grid.ps1 -CudaRecovery -PlanOnly

   要求 identity=prospective-first-use-v2.1/cuda-index-01，reused=105，total_new=18，unstarted=17，首项为 q-g64-cuda-rwm-w64。18 项中 G64 CUDA、分层 CPU 和分层 CUDA 各 6 项。要求 calibration=formal=ode=0，automatic_release=false。通过后直接执行

   .\handoff\prospective-first-use-v2.1\continue-grid.ps1 -CudaRecovery

4. 保留单独进程的显存预检输出。让控制器核对 1,500 个文件、原始停止报告、输入、回执、步长锁、4 对已完成路径及采样前失败栈。只在匹配预定故障时，才允许以同一任务和输入在新版本重试。由控制器按原顺序执行，禁止手工调用 worker、扩大网格、清除失败、改变阈值或绕过核验。监控至结束，不设总时限。新失败、身份冲突、文件不符、证据或资源异常立即停下保留现场。若首步异常文本或清单格式不同，请报告原始异常、清单字段和不符项目，不得在本机放宽条件。仅明确中断且原进程已退出、无 PAUSE、无失败回执、原身份匹配时使用同一命令恢复。

5. 完整停止应有 123 个完成任务、124 份回执（含一次初始化失败）、16 对路径核对和 755,712 次转移。确认 24 个成功单价与原失败耗时分别记录，工作进程总成本计入失败。脚本生成或核对 D:\PB21\stage1-cuda1-private.zip。请汇报新旧提交、实际完成/失败/中断/未启动数量、三类耗时、CUDA 设备与显存峰值、数值核验和未定义诊断、24 个实测与预测单价、超出复核线的项目、更新后的基准与压力总机时、158 小时额度差额、文件大小和 REVIEW.md、summary.json、SHA256.json、ZIP 的路径及 SHA-256。若提前停止，只报可核实的情况和停点。确认全部采样进程退出后停止。
~~~
