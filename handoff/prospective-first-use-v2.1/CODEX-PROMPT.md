# Windows Codex 续跑提示词

将下方整段复制到 Windows 端。此入口专用于已完成 90 项、尚未执行资格的分层 RWM 边界停点。

~~~text
请在这台原生 Windows 11 x64、Ryzen 7 9800X3D、RTX 5080 上实际执行 ParallelBayes v2.1 的 logistic-rwm-grid-01 续跑，监控至完成或明确停点并用中文报告。允许从 GitHub 公开分支拉取代码，在新目录写入结果、核验、恢复和本机打包。只允许追加 9 项分层 RWM 步长，选择通过后继续原定的 24 项提前资格，最多新增 33 项。不要重跑原 90 项，不启动 v1、ODE、W1、校准、正式留出、参考链或其余 10,456 项。禁止上传原始数据、ZIP 或凭据，禁止推送 Git。

1. 保留 D:\PB21\v21 在 b93860977f7ada72cb7ab0460e83c50fa971505f 的旧检出和 output\first-use-v21-stage1 原件，保留 D:\PB21\stage1-boundary-review 的 report-zh.md、partial-files.json、tuning.csv。以上全部只读。禁止在旧检出 pull、修改 selection.json、清空 review、删除文件或运行 start.ps1。检查是否已有续跑进程或 D:\PB21\stage1-grid1 结果。运行中仅监控，已开始的任务按第 4 条处理，禁止启动第二份。存在 PAUSE 则保留并汇报。

2. 从原生 64 位 PowerShell 使用 Git for Windows。首次启动时若 D:\PB21\v21-grid1 不存在，在该独立路径执行
   git clone --branch codex/first-use-v21-windows --single-branch https://github.com/AlchemistXC/ParallelBayes.git D:\PB21\v21-grid1
   Set-Location D:\PB21\v21-grid1
   若新检出已存在，先核对 origin、当前分支、工作树干净及没有本地独有提交。只在未有任何续跑结果且未启动时允许 git pull --ff-only origin codex/first-use-v21-windows。逐条检查命令返回值。首次启动前核对 git rev-parse HEAD 与 git ls-remote --exit-code --heads origin refs/heads/codex/first-use-v21-windows 一致。记录完整 SHA。阅读 AGENTS.md、docs\prospective-first-use-v2.1\GRID-01.md、handoff\prospective-first-use-v2.1\README.md。不要使用 WSL、虚拟机或容器。保留原环境、系统设置和驱动。

3. 从新检出根目录执行以下两条命令，先检查计划再运行。若原 identity.json 的 executable 或 rscript 路径和默认不同，核实是原本机受信任的可执行文件后，两条命令都显式传同一组 -Python 和 -Rscript 绝对路径。确认 SSD 至少有 8 GiB 空间，R 库 D:/Tools/R-library-4.6 可用。
   .\handoff\prospective-first-use-v2.1\continue-grid.ps1 -PlanOnly
   核对 identity 为 prospective-first-use-v2.1/logistic-rwm-grid-01、original_tuning=90、additional_tuning=9、early_qualification=24、total_new=33、total=123、tasks 有 33 个不同 ID、calibration=formal=ode=0、automatic_release=false。计划检查全部通过后执行
   .\handoff\prospective-first-use-v2.1\continue-grid.ps1
   让脚本自动核对原报告和清单、1,276 个文件、11 份输入、90 份回执、环境、选择和路径。只用原三份输入轮换测 3.6、4.4、4.8。八档合格候选中的首选两侧均有合格档位时才执行 24 项。不要直接调用 worker。跟踪到脚本停止，不设总运行时限。

4. 新结果仅存于 D:\PB21\stage1-grid1。重进时固定该目录 identity.json 记录的提交、环境、输入和输出，禁止拉取更新、换目录重试、删除或编辑证据。有效回执由脚本只读复用。只有明确中断、原任务已退出、无 PAUSE 且原身份及校验一致才用同一脚本恢复未封存任务。边界复核、校验差异、程序失败、资源保护、配对异常、已记录失败或 .partial 归档出现时立即停止并报告，保留现场。若已完成仅核验，不再次采样。禁止修改脚本、放宽阈值或另加候选。

5. 完整停止要求 summary.json 显示 stopped_for_review，90+9+24 共 123 项，16 对配对核对通过，后续零调用，automatic_release=false。脚本成功后自动生成或核对 D:\PB21\stage1-grid1-private.zip，保留在本机。报告源码 SHA、环境、三部分完成/失败/中断/未启动数与机时、八档三份 ESJD 和接受率、选定系数及原因、24 项实测与预测及比值大于 1.25 或小于 0.8 的项目、配对与路径核验、未定义诊断、内存与显存、文件数和字节、剩余机时及 158 小时额度余量、REVIEW.md、summary.json、SHA256.json 和 ZIP 的路径及 SHA-256。若提前停止，仅汇报已核实信息、触发原因和待复核文件。不要把缺失结果填零。确认采样进程退出后停止。
~~~
