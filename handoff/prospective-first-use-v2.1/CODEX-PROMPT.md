# Windows Codex 一键执行提示词

在原生 Windows 11 上打开 Codex，复制下方整段即可。首跑从 GitHub 取得研究分支，无需从 Mac 传递安装包。

~~~text
请在本机原生 Windows 11 x64、Ryzen 7 9800X3D、RTX 5080 上实际执行 ParallelBayes v2.1 第一阶段，跟踪到完成或明确停点，最后用中文汇报。仅授权 90 次合成步长开发和 24 次提前资格，共 114 项。允许从指定 GitHub 仓库读取代码，在本机新目录写入结果、核验、按原身份恢复及私下打包。保留所有旧工作区、原件和暂停标记。禁止启动 v1、ODE、真实 W1、后续校准、正式留出、参考链及任何后续批次。不要推送代码或上传实验数据。

1. 检查是否已经有 prospective-first-use-v2.1/stage1 在运行或已有结果。若正在运行，只跟踪这一份。若已有运行身份或尝试记录，先按第 5 步处理，禁止换目录重复实验。首次启动使用 Git for Windows 和原生 64 位 PowerShell，在本地 SSD 独立检出。先用 git ls-remote --exit-code --heads https://github.com/AlchemistXC/ParallelBayes.git refs/heads/codex/first-use-v21-windows 验证访问。私有仓库使用有读取权限的 GitHub 账号和 Git Credential Manager 或已授权的 gh，若需交互登录，请让我在本机完成。不得在 URL、命令、日志或聊天中写凭据。访问失败时保留现场，不要改用旧分支。目录不存在时执行
   git clone --branch codex/first-use-v21-windows --single-branch https://github.com/AlchemistXC/ParallelBayes.git D:\PB21\v21
   Set-Location D:\PB21\v21
   若目录已存在且从未开始实验，仅在确认 origin 是该仓库、当前分支为 codex/first-use-v21-windows、工作树干净且无本地独有提交后，执行 git pull --ff-only origin codex/first-use-v21-windows。不得覆盖已有目录、重置分支或修改历史 Windows 仓库。每条 Git 命令均检查退出码。核对 git rev-parse HEAD 与 git ls-remote --heads origin refs/heads/codex/first-use-v21-windows 返回相同 SHA，运行 git merge-base --is-ancestor bef25ed3fd64c04a6554ab0d3889e1d8082240a0 HEAD 并确认退出码为 0。记录完整 SHA，开始实验后固定这个提交。

2. 阅读新检出的 AGENTS.md、docs\prospective-first-use-v2.1\DECISIONS.md、TIME.md 和 handoff\prospective-first-use-v2.1\README.md，按本次 v2.1 范围操作。使用既有 Python 3.12 x64、PyTorch CUDA、NumPy、SciPy、psutil、nvidia-smi 及含 posterior 和 jsonlite 的 Rscript。优先使用 D:\workspace\ParallelBayes\.venv-win-torch\Scripts\python.exe 与 D:\Tools\R-4.6.1\bin\Rscript.exe。若实际路径不同，给以下两条启动命令传入相同的 -Python 和 -Rscript 绝对路径。不要修改原环境、驱动、电源或系统策略，不使用 WSL、虚拟机或容器。确认本地空闲空间至少 8 GiB，并为结果打包保留额外空间。

3. 从新检出根目录执行只读清单检查
   .\handoff\prospective-first-use-v2.1\start.ps1 -PlanOnly
   核对身份 prospective-first-use-v2.1/stage1、114 个唯一任务、11 组模型与重复编号、tuning=90、early_qualification=24、calibration=formal=ode=0、automatic_release=false。计划检查失败或范围不符就停止。只读检查通过后直接启动
   .\handoff\prospective-first-use-v2.1\start.ps1
   由脚本执行硬件与依赖预检、生成并核验输入。只让它调度，禁止直接运行 worker 或旧版入口。跟踪到脚本停止，不设置总运行时限。17 至 37 分钟仅为排期参考。

4. 90 项合成开发均通过且步长锁定后，由脚本执行高成本 G64 和独立分层代理的 CPU/CUDA、RWM/MALA、顺序/W32/W64 共 24 项。遇到步长边界复核、资源保护、核验失败、身份冲突、已记录失败或 PAUSE 时，保留全部记录，报告各阶段完成、失败、重试、未启动数及停点原因。禁止删改记录、放宽阈值、绕过暂停或擅自补跑。

5. 恢复或复核时使用原目录、原入口、原解释器和原设备环境。核对 output\first-use-v21-stage1\identity.json 中的 commit 与当前 HEAD 一致，禁止 pull 或切换代码。若已完成，直接转第 6 步复核和汇报，不再启动。若有 PAUSE、已记录失败、身份不符或证据缺失，停下汇报。仅在确认旧进程及其 Job 已退出、没有暂停标记或已记录失败、身份一致的意外中断后，才重复第 3 步的原启动命令。由控制器校验已完成项并按原输入恢复，保留先前尝试。

6. 达到 114 项立即停止采样。退出码为零也可能是暂停。只有结果目录 output\first-use-v21-stage1 下的 REVIEW.md、selection.json、summary.json 和 SHA256.json 完整，且 summary.json 中 status=stopped_for_review、completed=114、tuning=90、early_qualification=24、paired_checks=16、automatic_release=false、calibration=formal=ode=0，才按完成处理。核对 114 个任务与计划相符，按 README 使用 pack_return.py 在检出目录外生成并验证 D:\PB21\stage1-private.zip，核对原始 SHA256.json 与包内清单一致。已有包只读复核，禁止覆盖和外传。

7. 用中文报告提交、机器及依赖、90/24 两个分母与所有中断和失败、四个步长系数、16 组配对及数值失配、24 项实测与预测、双向偏差超过 1.25 倍的项目、内存与显存峰值、磁盘用量、更新后的剩余机时和预算判断。附上 REVIEW.md、结果目录、私有包的绝对路径和 SHA-256。资料不全时仅报告已有证据。即使所有检查通过也必须停止，后续 10,456 项保持未启动。
~~~
