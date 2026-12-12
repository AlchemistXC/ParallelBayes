# Windows Codex 一键执行提示词

复制下方整段到原生 Windows 11 的 Codex。离线包解压到 D:\PB21，或放在当前工作区，保持 run.ps1、source.bundle 和 release.json 在同一目录。

~~~text
请直接在本机原生 Windows 11、Ryzen 7 9800X3D、RTX 5080 上执行 ParallelBayes v2.1 第一阶段。仅限新的合成开发和提前资格，完成后停下并汇报。允许执行本地脚本、在新目录创建工作副本和实验文件、核验、按任务边界恢复及在本机打包。保留旧工作区和所有历史原件，禁止重启 v1、ODE、W1 真实数据、正式留出或后续校准，禁止更改预定参数以求通过，禁止对外发送数据。

1. 请先在 D:\PB21、当前工作区或用户下载目录定位我提供的 ParallelBayes-v2.1-Windows.zip 或同一套解压文件。若只有压缩包，使用原生 PowerShell Expand-Archive 解压到全新短路径，不覆盖既有目录。定位包含 run.ps1、release.json、source.bundle 的目录并进入。查验 release.json、Git 源包与文件 SHA-256，检查 run.ps1。用 git bundle list-heads 查看 codex/first-use-v2-design。不要切换或修改旧运行仓库。若我已经提供相同版本的干净开发检出，可直接进入该目录，后续把 .\run.ps1 换为 .\handoff\prospective-first-use-v2.1\start.ps1。

2. 查找既有的 Python 3.12 x64、PyTorch CUDA、NumPy、SciPy、psutil，以及含 posterior 与 jsonlite 的 Rscript。优先使用 D:\workspace\ParallelBayes\.venv-win-torch\Scripts\python.exe 和 D:\Tools\R-4.6.1\bin\Rscript.exe。若路径有变化，只调整传入的绝对路径。不要更改旧环境、驱动、系统策略或电源设置。使用本机 SSD，不用 WSL、虚拟机、容器或同步盘。若已有同一阶段在运行，保留进程并检查状态，禁止启动第二份。

3. 先用 .\run.ps1 -PlanOnly 检查计划。若自动查找不到正确解释器，追加 -Python 和 -Rscript 绝对路径。离线启动器会在本目录下建立独立的 v21 检出。阅读其中的 AGENTS.md、docs\prospective-first-use-v2.1\DECISIONS.md、TIME.md 与 handoff\prospective-first-use-v2.1\README.md。核对提交和环境、11 份输入块、90 次调参及 24 次提前资格。预计本阶段需要约 17 至 37 分钟，实际可能明显更长，禁止设置总运行时限。

4. 在离线包目录执行 .\run.ps1，按需沿用同样的 -Python 和 -Rscript。请给进程充分时间并跟踪到完成或明确停点。只让脚本调度任务。90 次均通过且步长锁定后，自动进行 G64 高成本与独立分层代理的 CPU/CUDA、RWM/MALA、顺序/W32/W64 共 24 次。若选择触及边界复核、运行异常、资源保护、身份冲突、PAUSE 或路径复核失败，立即保留全部文件，报告原因和已完成分母。不要绕过暂停或改动文件。非正常关机后用同一版本、入口、环境和输出目录恢复。无 PAUSE 且只有未封口中断时允许按原始输入重试。已有完整结果仅做校验。

5. 114 次完成后必须停下。默认结果为 v21\output\first-use-v21-stage1。阅读 REVIEW.md、summary.json 和 selection.json，核对 SHA256.json。按 README 使用 pack_return.py 在结果树外创建并核验私有 ZIP。保留所有原件，禁止自动上传或提交原始产物。若已完成且已打包，复核现有包即可。

6. 用中文报告源提交、设备及依赖版本、90/24 两个分母、失败和重试、四个步长系数、16 对路径复核、核验失配、每项实测与预测、超出 1.25 倍的项目、内存和显存峰值、存储及更新后的剩余机时。列出未启动的后续任务、是否需要改预算，以及结果目录、私有 ZIP 和 SHA-256。无论结果如何，禁止自动继续执行后续阶段。
~~~
