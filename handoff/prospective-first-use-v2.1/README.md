# 原生 Windows 第一阶段 · CUDA 初始化故障恢复

**当前停点为 105 项完成、1 项初始化失败、17 项未启动。** 最新入口为 `continue-grid.ps1 -CudaRecovery`。使用[可复制提示词](CODEX-PROMPT.md)，按[恢复方案](../../docs/prospective-first-use-v2.1/CUDA-01.md)操作。原有 [90 项停点的启动说明](https://github.com/AlchemistXC/ParallelBayes/blob/d029c384b3d13f29b89542de9c4c4e018ce4fe25/handoff/prospective-first-use-v2.1/README.md)仅用于历史核对。

## 启动与暂停

保留原检出、两个停点及报告。仅首次在新目录检出。原生 64 位 Windows PowerShell 在每条命令成功后再执行下一条。已有恢复结果时先核对身份，始终固定原提交和原环境。

~~~powershell
git clone --branch codex/first-use-v21-windows --single-branch https://github.com/AlchemistXC/ParallelBayes.git D:\PB21\v21-cuda1
Set-Location D:\PB21\v21-cuda1
git status -sb
git rev-parse HEAD
git ls-remote --exit-code --heads origin refs/heads/codex/first-use-v21-windows
.\handoff\prospective-first-use-v2.1\continue-grid.ps1 -CudaRecovery -PlanOnly
~~~

首次启动核对本地和远端 SHA。原 Python 与 Rscript 路径不同于默认值时，核实后使用相同的 `-Python` 和 `-Rscript` 绝对路径。两次均带 `-CudaRecovery`。清单只含 18 个任务，顺序为 G64 CUDA、分层 CPU、分层 CUDA 各 6 项。首项是 G64 CUDA RWM W64。

~~~powershell
.\handoff\prospective-first-use-v2.1\continue-grid.ps1 -CudaRecovery
~~~

在另一窗口按需请求暂停，等待当前任务结束。

~~~powershell
New-Item -ItemType File -Path D:\PB21\stage1-cuda1\PAUSE
~~~

确定恢复后仅将本次新建的暂停标记移到结果树外留存，再用同一条命令继续。脚本复用已核验的完成回执。未封存的中断须确认进程退出，原尝试完整保留。若已有未封存的结果文件或已记录的新失败，保存现场交回审查。

## 原始证据和独立复核

新目录 `D:\PB21\stage1-cuda1` 中的 `prior` 完整复制第一轮网格结果，`stop` 存放第二次停点报告与清单。保留原任务的失败回执，新身份下的重试写入 `runs`，二者路径不同。禁止在旧目录重试。完成后复核 123 项成功与 1 项失败的分母、16 个配对、未封存尝试和更新预算。脚本创建并校验本地 `D:\PB21\stage1-cuda1-private.zip`，既有包只核验，不覆盖。后续 10,456 项继续待审。

私下回传后，Mac 使用与新执行提交相同的检出。Python 3.12 环境应含 NumPy、SciPy 和 PyTorch，可信 Rscript 环境应含 posterior 和 jsonlite。先核对 ZIP 的 SHA-256 和包内文件，成功后解压到全新目录，保留所有隐藏文件。新复核报告路径必须位于解压目录外。

~~~sh
shasum -a 256 "$PRIVATE_ZIP"
"$PY" -B scripts/first_use_v21/grid_return.py "$PRIVATE_ZIP"
# 验证成功并独立解压后执行
"$PY" -B scripts/first_use_v21/grid_return.py "$PRIVATE_ZIP" --check-root "$EXTRACTED"
"$PY" -B scripts/first_use_v21/cuda_resume.py --recheck --output "$EXTRACTED" --report "$NEW_REPORT" --rscript "$RS"
~~~

复核时按原始数组重放全部 123 项，重算 99 项开发选择、资格配对、R 诊断和机时。失败的初始化没有路径，单列其日志、身份与成本。
