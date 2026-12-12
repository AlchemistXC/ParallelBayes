# 原生 Windows 第一阶段续跑

**当前停点为 90 项开发完成、24 项资格未启动。** 本轮先增加 9 项开发，最多再执行 24 项资格，累计 123 项后停下复核。使用[可复制的 Windows Codex 提示词](CODEX-PROMPT.md)。[边界修订](../../docs/prospective-first-use-v2.1/GRID-01.md)记录了新增系数、选择规则和预算。

## 启动与暂停

首次检出使用公开仓库。保留原来的 `D:\PB21\v21` 和原报告目录。若已有续跑记录，跳过检出步骤，按同一身份恢复。禁止在原目录更新代码或重跑旧入口。

~~~powershell
git clone --branch codex/first-use-v21-windows --single-branch https://github.com/AlchemistXC/ParallelBayes.git D:\PB21\v21-grid1
Set-Location D:\PB21\v21-grid1
git status -sb
git rev-parse HEAD
git ls-remote --exit-code --heads origin refs/heads/codex/first-use-v21-windows
~~~

首次启动核对本地与远端 SHA 一致。逐条执行并检查退出码。原 Python 与 Rscript 不在默认位置时，用已核对的绝对路径传入 -Python 和 -Rscript。原 R 库路径由脚本临时设置。命令只在原生 Windows 11 工作站上实际调度。

~~~powershell
.\handoff\prospective-first-use-v2.1\continue-grid.ps1 -PlanOnly
~~~

核对 33 个唯一新任务，包含 9 项追加和 24 项有条件的资格，后续调用数为零。原协议清单和样本始终从本机读取。核对通过后执行

~~~powershell
.\handoff\prospective-first-use-v2.1\continue-grid.ps1
~~~

在第二个 PowerShell 窗口执行下列命令可请求在任务边界暂停。等正在执行的任务完成。保留标记直至明确决定恢复。

~~~powershell
New-Item -ItemType File -Path D:\PB21\stage1-grid1\PAUSE
~~~

决定恢复后仅将新建的空暂停标记移到结果树外留存，保持同一提交、依赖、输入和结果路径，重复原续跑命令。成功回执仅复用。进程中断且没有完整回执时，先确认原作业已退出，再按新编号保留历史并重试。存在失败回执、原件差异、非预期文件或选择停点时保留证据，等候复核。原检出的暂停标记始终保留。

## 结果和独立复核

结果写入 D:\PB21\stage1-grid1。original 目录是原 90 项的逐字节副本，boundary 保存三份停点材料，runs 只含追加与资格。完成时核对 REVIEW.md、summary.json 和 SHA256.json，并在本机自动生成并验证 D:\PB21\stage1-grid1-private.zip。中断包和已有包均不能覆盖。原始结果与私有包只通过私下渠道传递。

在同一源码版本的 Mac 上，先对照 Windows 报出的 ZIP SHA-256，校验包，再将其解压到全新目录。解压应保留 original/.writer 等隐藏文件。使用含 NumPy、SciPy、PyTorch 的 Python 3.12 和已安装 posterior、jsonlite 的本机 Rscript。报告路径须在解压目录外且尚不存在。

~~~sh
shasum -a 256 "$PRIVATE_ZIP"
"$PY" -B scripts/first_use_v21/grid_return.py "$PRIVATE_ZIP"
# 校验成功并在独立目录解压后继续
"$PY" -B scripts/first_use_v21/grid_return.py "$PRIVATE_ZIP" --check-root "$EXTRACTED"
"$PY" -B scripts/first_use_v21/grid_recheck.py --root "$EXTRACTED" --output "$NEW_REPORT" --rscript "$RS"
~~~

复核重新计算 99 项的选择、16 组资格配对和机时估计，并用原始数组逐项重放 123 条四链轨迹及 R 诊断。复核不会新增采样。后续 10,456 项一直保持待审。

[原 114 项启动与归档说明](https://github.com/AlchemistXC/ParallelBayes/blob/b93860977f7ada72cb7ab0460e83c50fa971505f/handoff/prospective-first-use-v2.1/README.md)仅用于核对历史。旧 start.ps1、pack_return.py 和 recheck.py 的整批入口要求原始 114 项，不能用于此次续跑。
