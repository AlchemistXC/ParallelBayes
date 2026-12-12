# 原生 Windows 第一阶段

先读 [v2.1 决策稿](../../docs/prospective-first-use-v2.1/DECISIONS.md) 和 [机时表](../../docs/prospective-first-use-v2.1/TIME.md)。实验身份为 `prospective-first-use-v2.1/stage1`。这套入口只包含 90 次调参和 24 次提前资格。阶段结束需复核实测价格和存储，后续 10,456 次调用未获得本入口的放行。

## 启动

离线包用 Git for Windows 和原生 64 位 PowerShell。先核对提供的 ZIP SHA-256，在短路径本地 SSD 解压。目录内的 `source.bundle` 是单分支 Git 包，`release.json` 记录源提交、分支以及 bundle 的 SHA-256。不要在 v1 检出上覆盖解压。遇到已存在的结果目录，先判断是否为同一运行。

~~~powershell
Set-Location D:\PB21
.\run.ps1 -PlanOnly
.\run.ps1
~~~

第一条启动器指令只克隆和核对元数据，不导入采样后端。第二条在同一提交运行预检与任务。默认独立检出为 `D:\PB21\v21`，结果在其 `output\first-use-v21-stage1`。可通过 `-Workspace` 和 `-Output` 指定其他全新短路径，复跑时保持不变。已有干净 v2.1 开发检出的用户直接从项目根目录执行下列命令。

~~~powershell
$py = 'D:\workspace\ParallelBayes\.venv-win-torch\Scripts\python.exe'
$rs = 'D:\Tools\R-4.6.1\bin\Rscript.exe'
.\handoff\prospective-first-use-v2.1\start.ps1 -Python $py -Rscript $rs -PlanOnly
.\handoff\prospective-first-use-v2.1\start.ps1 -Python $py -Rscript $rs
~~~

要求原生 Windows 11 x64、9800X3D、单张可见 RTX 5080、Python 3.12、PyTorch CUDA、NumPy、SciPy、psutil、nvidia-smi、Rscript、posterior 和 jsonlite。本阶段不需要 Pyro 或编译器。脚本只在当前进程设置单线程变量。请保持独占环境。需要至少 8 GiB 可用工作区，属于第一阶段保护设置。回传包另需约一份证据树的空间。运行和打包均无网络依赖。

## 自动运行的具体内容

- 母进程确认 Git 工作树干净，将代码、机器、Python/R 版本、驱动和计划绑定至本次身份。首次生成 11 份实际 NPZ。每份保存固定数据、起点、噪声、对数均匀数和方向，按原始字节复核。候选与设备共享实际数组。
- 新 worker 在原生 Windows Job 中挂起创建，先赋予资源限制再开始。进程组提交量最多为物理内存的 60% 与 16 GiB 中较小者，CUDA 缓存分配器限显存的 80%。主机可用内存或工作盘低于 2 GiB 时停止该 Job。轮询 RSS 与内核提交峰值分别报告。单次求解设迭代保护，不设全局时间限制。
- 调参仅使用 G8、G128 和分层开发代理。选定步长前，调参和提前资格均不会读取正式样本。每项在独立进程中执行四链，丢弃 512 步、保留 1024 步。先通过 R 传输与诊断、独立 NumPy 递推、接受事件和拒绝自环核验，再计算每维平方跳距。完整保存不可定义的诊断。步长网格需复核时停在 `selection.json`。
- 24 次提前资格构成 8 个三臂块。每块对两条窗口轨迹和顺序轨迹做路径核对。16 份同输入对照用于核对数值一致性。实际机时用含审计的工作进程墙钟重新定价。首阶段没有额外探测或自动选择执行，规则和分析函数仅以合成测试验证。
- 预定 114 项全部成功后生成 `summary.json`、`REVIEW.md` 和 `SHA256.json`。在同一目录重复启动会逐项验证已有记录。脚本不会启动后续校准、W1、正式比较、ODE 或参考链。

## 暂停、恢复与异常

在另一个 PowerShell 窗口执行下列命令，请在当前工作进程结束后等待主控制器输出 PAUSED。

~~~powershell
$run = 'D:\PB21\v21\output\first-use-v21-stage1'
New-Item -ItemType File -Path (Join-Path $run 'PAUSE')
~~~

决定恢复后，将该空标记移动到结果目录之外以保留暂停记录，再用完全相同的指令启动。外层 `receipt.json` 是每次尝试的提交点。已验证的成功结果只读复用，掉电等造成的半写尝试在确认原 Job 已不存在后按新编号保留并同输入重做。已记录的失败、配对异常、缺失文件、环境或身份改变均停止，禁止通过编辑回执强行续跑。只有明确的停点记录才可判断状态，进程退出码为零也可能只是响应暂停。

## 回传

从新检出根目录运行。使用本机 Python，指定一个全新的 ZIP 路径。打包与校验只读原始结果，拒绝半写包、覆盖目标和结果树内的目的地。

~~~powershell
Set-Location D:\PB21\v21
$py = 'D:\workspace\ParallelBayes\.venv-win-torch\Scripts\python.exe'
& $py -B scripts\first_use_v21\pack_return.py D:\PB21\stage1-private.zip --root output\first-use-v21-stage1
& $py -B scripts\first_use_v21\pack_return.py D:\PB21\stage1-private.zip
~~~

记录打印的 SHA-256，私下传给 Mac。先单独核对 ZIP 哈希并验证归档，再解压到独立目录。以下命令从同一提交的 Mac 根目录执行，Python 3.12 环境需包含 NumPy、SciPy、PyTorch。R 需含 posterior 和 jsonlite。

~~~sh
"$PY" -B scripts/first_use_v21/pack_return.py "$PRIVATE_ZIP"
"$PY" -B scripts/first_use_v21/recheck.py --root "$EXTRACTED" --output "$NEW_REPORT" --rscript "$RS"
~~~

复核内容包括 114 个任务身份、预定步长选择、已存随机数组与轨迹、R 二进制往返和诊断重建、原始文件哈希及首阶段停点。原始 NPZ、样本、身份文件和私有包均不加入 Git。
