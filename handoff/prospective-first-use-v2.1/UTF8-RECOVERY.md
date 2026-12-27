# 12 月 27 日停点的单次接续

本说明适用于 Windows 原旅行队列在第 2,214 个工作进程读取 Inductor 模板时停止的现场。用户已授权对 cold-g128-1024-01-cuda-mala-sequential-inductor 使用同一输入重试一次。冻结前最多还要执行 71 个标签，分别为 23 组技术三联和 2 项 NUTS 资格。其余 8,128 个正式标签继续封存。

## 给 Windows Codex 的执行提示词

~~~text
请在原生 Windows 11 x64 上实际执行 ParallelBayes v2.1 单次 UTF-8 恢复并监督至冻结前停点。首步查询 D 盘，首次启动至少 1,028 GiB，空间不足、读盘失败或有 PAUSE 就停止并保留现场。用原有 9800X3D、RTX 5080、Python、R 和工作目录。不得用 WSL 或容器，不安装或升级包，不编辑代码或现有证据。每个命令都核对退出码。

在 D:\PB21\v21-travel 核实 origin、分支 codex/first-use-v21-windows 和工作树干净。本次更新前的检出必须为 8b23f1b21f15a6867eb6132361d7f299e54d0421 或已位于交接指定的新版本。无活动控制器、监督进程和实验 Job 才允许更新。git fetch origin codex/first-use-v21-windows，核对 FETCH_HEAD 与交接消息指定的完整 SHA 完全一致，只可 git merge --ff-only 指定 SHA。禁止重置、清理、切换分支或另建实验副本。阅读本文件和 AGENTS.md。

先检查新旧结果和日志。保留上次停止的监督日志和现场报告。若仅有 phase2-travel-utf8-logs 且监督进程已退出，phase2-travel-utf8 结果目录、私有分包和重放回执均不存在，按首次启动处理，不加 -Resume。此时，设置 $sha 为交接指定的 40 位提交号，按顺序调用下列命令。先验证计划，确认 phase2-travel 42,964 个文件（含 .writer）、phase2-travel-logs 14 个文件、original_writer_included 为 true，复核 2,215 项，唯一重试 1 项，原未启动 70 项，最多 25 个进程，正式启动为零。只允许一次后台启动。
$entry = '.\handoff\prospective-first-use-v2.1\travel.ps1'
& $entry -Utf8Recovery -StorageOnly
& $entry -Utf8Recovery -PlanOnly
& $entry -Utf8Recovery -ExpectedCommit $sha -Detached

如果已经有新目录，先检查日志、Job 和只读状态。运行中仅监控。已封存且分包齐全时，若仅重放未完成可用 -Utf8Recovery -ExpectedCommit $sha -RecheckOnly -Detached。已核实的干净中断可用 -Utf8Recovery -ExpectedCommit $sha -Resume -Detached。发现第二次尝试未完成或失败、回执异常、资源保护、数值核验失败或未知问题时保留证据停止报告。不得对原目录直接 -Resume，不得第三次尝试，禁止删除 PAUSE。全天连续运行，不设总超时。

核实后台启动、首次重试回执和第 86 批，然后持续检查到终态。出现明确的编译能力不支持时，只按程序既有分类记录冷态不可用和相应两项未启动，不替换成 eager。封存和独立 NumPy/R 重放后核查 exit.json 及所有 Job，中文汇报任务分母、两次尝试、数值核验、机时、储存、日志、报告、分包和重放 SHA-256。即使成功也在协议冻结前停止。禁止启动正式留出、真实 W1、ODE 或参考链，不上传原始资料、不提交或推送。
~~~

## 两个原始目录和锁文件

2026 年 12 月 27 日 16:52:35（日本时间），8b23f1b 版在核对清单时停止。原版只枚举结果目录，并在数量不符时排除了 .writer。现场报告的 42,978 个文件包括两棵目录。该次监督墙钟 135.993 秒单列，新增采样和重试均为零。现场报告 phase2-travel-utf8-intake-review-20261227\STOP-zh.md 的用户报告摘要为 90249d75db5a2c39b1e626c28c998dcc4d6e5a6098eaf201e3d4458dc1aaad04。保留该次诊断材料和 phase2-travel-utf8-logs，二者不属于原始清单。

| 原始目录 | 文件数 | 独立副本中的位置 |
|---|---:|---|
| phase2-travel | 42,964 | 42,963 个常规文件保留原相对路径，旧锁文件另存 stop-original/phase2-travel/.writer |
| phase2-travel-logs | 14 | stop-original/phase2-travel-logs 下保留相对路径 |

旧 .writer 必须为单个 ASCII 字节 0（十六进制 30）。归档内始终保留并校验旧锁文件的内容。新控制器在副本根目录另建运行锁，ZIP 排除这个活动锁。结果树、监督日志和旧锁文件的字节数均计入空间核算。两次启动均使用原来的一次重试授权，仅创建 attempt-002 才会消耗这次机会。

## 现场证据和时钟

旧目录 D:\PB21\phase2-travel、phase2-travel-logs 与 phase2-travel-stop-review 保持只读。入口从原始回执核对模板、GBK 字节 0x94、偏移 618、退出码、费用和任务输入。只有独立子进程的模板内容及默认编码与预期一致才拷贝。程序分别从两个本机目录枚举文件。按根目录、相对路径、SHA-256 和清单中提供的字节数逐项核对。重复、缺失、多出、更名或内容变化均停止。交接中独立给出的校验锚点是 STOP-zh.md 的 SHA-256，其余校验值来自现场文件。

按原有空间规则，扣除独立工作副本后的剩余可用量应至少等于 700 GiB 与（未来占用峰值加待打包字节）除以 0.8 两者的较大值。按报告的 1,127.79 GiB 和旧单价，工作副本含复核文件及元数据的估计上限约 129.89 GiB。现场按实测值检查，准入后每次派发前再复查。

新根目录 D:\PB21\phase2-travel-utf8 包含原始身份和回执、stop-review、stop-files.json、recovery.json。全部 85 批和第 86 批的原 eager 三联沿用原身份。复制后校验成功，才会以新身份执行接续。原失败保留在 attempt-001，重试写入 attempt-002。新 Inductor 进程及其子进程继承 PYTHONUTF8=1，每次使用独立缓存。首次失败耗时归入第 86 批及此后累计费用，results.csv 中单列 previous_failure_seconds_once。无论重试结果如何，预定标签总数维持 2,286。报告、分包或日志生成不增加实验分母。

## 查看和暂停

~~~powershell
& 'D:\workspace\ParallelBayes\.venv-win-torch\Scripts\python.exe' -B scripts\first_use_v21\travel.py --status --utf8-recovery
~~~

手动暂停可在 D:\PB21 建立 PAUSE 空文件，等待当前工作进程自然退出。D:\PB21\phase2-travel-utf8-logs 的各会话分别记录启动、进程、日志和退出码。最终核对新树内 REVIEW-zh.md、results.csv、summary.json、SHA256.json、树外 phase2-travel-utf8-private\index.json 及所有 ZIP 分包、phase2-travel-utf8-recheck.json。跨机只读重放使用原 travel.py --recheck 命令并加 --utf8-recovery。原始检查见[停点核算记录](../../docs/prospective-first-use-v2.1/TRAVEL-STOP-20261227.md)。

## 发布前检查

原 Windows 提交 df3973519a434520c0ecb0738bb5218777920d12 的 35 个 Python 模块按原身份算法复算，摘要为 d7546d1ea3c443772be349ebcbbbf8df91e2be22f9e5040258b6e5840833a0b6。Mac 环境为 arm64、Python 3.12.14、PyTorch 2.13.0、NumPy 2.2.6、PowerShell 7.5.4。以下测试中 271 项通过，失败和跳过均为零，18 条既有 torch.jit.script 弃用警告。使用模拟 Job 和合成回执，Mac 未执行原生 Windows 采样或 CUDA 编译。另在 42,964 + 14 个模拟文件、2,214 个模拟工作进程和 85 批记录上验证了复制、恢复、私有分包、解压核验及篡改阻断。Mac 未取得 Windows 原始清单，原机仍需完成逐路径和语义核验。

~~~sh
python -B -m pytest -p no:cacheprovider -q tests/first_use_v21/
pwsh -NoProfile -File handoff/prospective-first-use-v2.1/travel.ps1 -Python "$PY" -Utf8Recovery -PlanOnly
~~~

| 文件 | SHA-256 |
|---|---|
| travel.ps1 | 1da85947a5da6d674a1775a0c90111c256217a6f54a6a341392040adefe0bedb |
| travel.py | 4960ecd6f9c26e36928d2c22b23a5e78790d37cfe8f58ff43329970d22389b63 |
| travel_utf8.py | fa30c08d689780770d899b5d047b14766095153a132d7f28c2bf305d19654c51 |
| travel_template.py | 11f9a3d2925038e5bac8c33284c0465be1a25ef6a171f4b9ac8c76591eadaba1 |
| travel_store.py | 9bcd26b63627d3f6abcf409a74f1e3552eb31ee85c649123c8b9427c1dc219ea |
| travel_stop.py | d95ed25951b1d767afa4e7decac1972b055ab5f9b04a193ad40c7fbac615e12c |
