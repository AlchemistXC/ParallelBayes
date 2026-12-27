# 12 月 27 日停点的单次接续

本说明适用于 Windows 原旅行队列在第 2,214 个工作进程读取 Inductor 模板时停止的现场。用户已授权对 cold-g128-1024-01-cuda-mala-sequential-inductor 使用同一输入重试一次。冻结前最多还要执行 71 个标签，分别为 23 组技术三联和 2 项 NUTS 资格。其余 8,128 个正式标签继续封存。

## 给 Windows Codex 的执行提示词

~~~text
请在原生 Windows 11 x64 上实际执行 ParallelBayes v2.1 单次 UTF-8 恢复并监督至冻结前停点。首步查询 D 盘，首次启动至少 1,028 GiB，空间不足、读盘失败或有 PAUSE 就停止并保留现场。用原有 9800X3D、RTX 5080、Python、R 和工作目录。不得用 WSL 或容器，不安装或升级包，不编辑代码或现有证据。每个命令都核对退出码。

在 D:\PB21\v21-travel 核实 origin、分支 codex/first-use-v21-windows 和工作树干净。旧版必须为 df3973519a434520c0ecb0738bb5218777920d12 或已位于交接指定的新版本。无活动控制器、监督进程和实验 Job 才允许更新。git fetch origin codex/first-use-v21-windows，核对 FETCH_HEAD 与交接消息指定的完整 SHA 完全一致，只可 git merge --ff-only 指定 SHA。禁止重置、清理、切换分支或另建实验副本。阅读本文件和 AGENTS.md。

先检查新旧结果和日志。新目录、私有分包和重放回执均不存在时，设置 $sha 为交接指定的 40 位提交号，按顺序调用下列命令。先验证计划，确认复核 2,215 项，唯一重试 1 项，原未启动 70 项，最多 25 个进程，正式启动为零。只允许一次后台启动。
$entry = '.\handoff\prospective-first-use-v2.1\travel.ps1'
& $entry -Utf8Recovery -StorageOnly
& $entry -Utf8Recovery -PlanOnly
& $entry -Utf8Recovery -ExpectedCommit $sha -Detached

如果已经有新目录，先检查日志、Job 和只读状态。运行中仅监控。已封存且分包齐全时，若仅重放未完成可用 -Utf8Recovery -ExpectedCommit $sha -RecheckOnly -Detached。已核实的干净中断可用 -Utf8Recovery -ExpectedCommit $sha -Resume -Detached。发现第二次尝试未完成或失败、回执异常、资源保护、数值核验失败或未知问题时保留证据停止报告。不得对原目录直接 -Resume，不得第三次尝试，禁止删除 PAUSE。全天连续运行，不设总超时。

核实后台启动、首次重试回执和第 86 批，然后持续检查到终态。出现明确的编译能力不支持时，只按程序既有分类记录冷态不可用和相应两项未启动，不替换成 eager。封存和独立 NumPy/R 重放后核查 exit.json 及所有 Job，中文汇报任务分母、两次尝试、数值核验、机时、储存、日志、报告、分包和重放 SHA-256。即使成功也在协议冻结前停止。禁止启动正式留出、真实 W1、ODE 或参考链，不上传原始资料、不提交或推送。
~~~

## 现场证据和时钟

旧目录 D:\PB21\phase2-travel 与 phase2-travel-stop-review 保持只读。入口从原始回执核对模板、GBK 字节 0x94、偏移 618、退出码、费用和任务输入。只有独立子进程的模板内容及默认编码与预期一致才拷贝。Windows 原始 42,978 个文件的 SHA-256 按出现次数核对，程序从本机目录自行枚举路径。交接中独立给出的校验锚点是 STOP-zh.md 的 SHA-256，其余校验值来自现场文件。

按原有空间规则，扣除独立工作副本后的剩余可用量应至少等于 700 GiB 与（未来占用峰值加待打包字节）除以 0.8 两者的较大值。按报告的 1,127.79 GiB 和旧单价，工作副本含复核文件及元数据的估计上限约 129.89 GiB。现场按实测值检查，准入后每次派发前再复查。

新根目录 D:\PB21\phase2-travel-utf8 包含原始身份和回执、stop-review、stop-files.json、recovery.json。全部 85 批和第 86 批的原 eager 三联沿用原身份。复制后校验成功，才会以新身份执行接续。原失败保留在 attempt-001，重试写入 attempt-002。新 Inductor 进程及其子进程继承 PYTHONUTF8=1，每次使用独立缓存。首次失败耗时归入第 86 批及此后累计费用，results.csv 中单列 previous_failure_seconds_once。无论重试结果如何，预定标签总数维持 2,286。报告、分包或日志生成不增加实验分母。

## 查看和暂停

~~~powershell
& 'D:\workspace\ParallelBayes\.venv-win-torch\Scripts\python.exe' -B scripts\first_use_v21\travel.py --status --utf8-recovery
~~~

手动暂停可在 D:\PB21 建立 PAUSE 空文件，等待当前工作进程自然退出。D:\PB21\phase2-travel-utf8-logs 的各会话分别记录启动、进程、日志和退出码。最终核对新树内 REVIEW-zh.md、results.csv、summary.json、SHA256.json、树外 phase2-travel-utf8-private\index.json 及所有 ZIP 分包、phase2-travel-utf8-recheck.json。跨机只读重放使用原 travel.py --recheck 命令并加 --utf8-recovery。原始检查见[停点核算记录](../../docs/prospective-first-use-v2.1/TRAVEL-STOP-20261227.md)。

## 发布前检查

原 Windows 提交 df3973519a434520c0ecb0738bb5218777920d12 的 35 个 Python 模块按原身份算法复算，摘要为 d7546d1ea3c443772be349ebcbbbf8df91e2be22f9e5040258b6e5840833a0b6。Mac 环境为 arm64、Python 3.12.14、PyTorch 2.13.0、NumPy 2.2.6、PowerShell 7.5.4。以下测试中 252 项通过，失败和跳过均为零，18 条既有 torch.jit.script 弃用警告。使用模拟 Job 和合成回执，Mac 未执行原生 Windows 采样或 CUDA 编译。另在完整模拟队列上验证了原账本、复制、恢复、篡改阻断及只读重放的费用计算。

~~~sh
python -B -m pytest -p no:cacheprovider -q tests/first_use_v21/
pwsh -NoProfile -File handoff/prospective-first-use-v2.1/travel.ps1 -Python "$PY" -Utf8Recovery -PlanOnly
~~~

| 文件 | SHA-256 |
|---|---|
| travel.ps1 | 939443c0a6f817c7504469380093289ca0660a369ce90737cdc36341875e97e3 |
| travel.py | 50b0ec6884e373874c8f31c6bd29d33d175060057c22549ff0f813f65bf8a8e7 |
| travel_utf8.py | f7879ed6308ad8cb79d9a9e8b87a51d6fea4de5b2fb9e8426d436977dc403198 |
| travel_template.py | 11f9a3d2925038e5bac8c33284c0465be1a25ef6a171f4b9ac8c76591eadaba1 |
| travel_store.py | 9bcd26b63627d3f6abcf409a74f1e3552eb31ee85c649123c8b9427c1dc219ea |
