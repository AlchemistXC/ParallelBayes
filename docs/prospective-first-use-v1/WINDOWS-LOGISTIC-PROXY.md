# Windows 分层 logistic 代理准备

源码 `87d344a` 封存了原计划第 14、15、16 批的三份合成代理输入。每份使用 128 组二项观测、130 维非中心化对数尺度坐标，绑定四链与 CPU/CUDA × RWM/MALA × 顺序/W32/W64/首次使用共 16 项。每链丢弃 512 步、保留 1,024 步。两种核均沿用此前 logistic 短路径技术检查的固定步长 0.0001，预条件为单位矩阵。此配置用于合成代理资格。开发拟合、开发校准、资格探测和资格主数组各自登记随机域。

原件位于 `D:/workspace/ParallelBayes/pfu/output/logistic-proxy-inputs-01`。封存表 SHA-256 为 `f8da06eb9603ef11b94beed036955852a5604171e1b6fde4ed6554aa2ca9db1c`。13 个文件共 40,121,719 字节，只读核验前后逐字节一致。命令及逐文件 SHA-256 在 `D:/workspace/ParallelBayes/pfu/output/logistic-proxy-input-evidence-01`。

在三份封存输入的 12 个实际起点，用原生 Windows CPU PyTorch float64 对照独立 NumPy 密度、梯度及数值方向导数。最大误差依次为 `2.27e-13`、`5.68e-14`、`1.09e-7`，均通过预定静态门槛。37 项便携测试通过、0 失败、0 跳过，保留 18 条 PyTorch JIT 弃用警告。没有执行计时实验、完整 CPU/CUDA 路径或新增采样。

新的代理 worker 复用现有 PyTorch 非中心化目标、独立 NumPy 参考、首次使用探测和 R/posterior 诊断接口。先持久化决定，再读取主随机数组。用原实际数组核对资格路径及接受事件。代理自身的实测校准、完整 CPU/CUDA 路径和 48 项任务仍待执行。真实候选 ZIP 及正式留出继续留在各自的输入身份。

源码 `179d3578dabc2f03be72a2a143013b01bbcaf868` 接入原生开发校准和三个资格批次。校准专用域要求 130 维、128 组，拟合、窗口校准与资格随机数组独立。独立回放校验实际轨迹、接受事件、拒绝自转移、选择回执及 132 个 R 诊断变量的原始运输数组。39 项便携测试通过、0 失败、0 跳过，保留 PyTorch 警告。测试回执位于 `D:/workspace/ParallelBayes/pfu/output/logistic-proxy-dispatch-tests-01`。

本机登记的开发校准控制器为 `D:/workspace/ParallelBayes/pfu/output/logistic-proxy-calibration-launch-01.json`。它等前序原生 Job 静止后使用相同主机锁串行跑 240 项完整开发调用和 36 项独立探测，再重放原始路径。登记时未开始调用。第 14 批须等第 13 批封闭并通过回放，随后第 15、16 批各等自己的前序回执。

2026-11-23 04:48 JST，前序 4,096 步辅助与最长链预测更新已关闭。分层代理开发校准由原生 Job `Local\ParallelBayes-e41b7950d19e46089b03f71e711a760d` 启动。实机观察时 CPU RWM 有 15 个完整调用和 2 个探测完成，未出现失败终态。原始证据在 `output/logistic-proxy-calibration-01`。此开发阶段与第 14 至 16 批资格独立计数，正式留出采样为 0。

实际 CPU RWM W32 的原二进制往返校验一致，R 诊断数组形状为 1,024 × 4 × 132，按 iteration × chain × variable 排列。该路径的独立核验覆盖每链 1,536 步，接受事件和拒绝自环均零失配。回执 `output/logistic-proxy-cpu-calibration-observation-01.json` 的 SHA-256 为 `bcdf917050347ecba42b6139635916df2fb96bf1c86ab0bccf8ea6ec04e22223`。

用同一份实际四链输入配对 CPU 与 RTX 5080，RWM W32 的轨迹、接受数组和 R 传输二进制 SHA-256 一致，回执 `output/logistic-proxy-paired-calibration-observation-01.json` 的 SHA-256 为 `7c4fdb8f70ca9c9a5d8ddbdeff335f9896fc8efb92e6da4884c86cc24fe21a8f`。同一输入的 MALA W32 两端路径字节不同，实际接受数组一致，分别通过独立参考路径容差，最大归一化误差 0.072011。MALA 配对回执 SHA-256 为 `e67ea026a2f9db8d4d55bc4623415e113332d2b7c461775f41ec0e454c4542e6`，位于 `output/logistic-proxy-mala-paired-calibration-observation-01.json`。各配对使用一个校准输入。

05:35 JST 开发校准与独立全路径审计均已关闭。CPU/CUDA × RWM/MALA 每组合 60 个完整调用、9 个探测、0 失败。两项 Job 退出码均为 0，实际查询均已不存在。采集墙钟 2,794.02 秒，独立审计墙钟 61.85 秒。审计 `output/logistic-proxy-calibration-01/audit.json` 的 SHA-256 为 `4cb26df7752afd4333af42dc82c86a1fa8b250e0575c940d51f413506eb91029`。关闭回执 `output/logistic-proxy-calibration-closed-01.json` 的 SHA-256 为 `0bedc09a4fd40e3679dc495504eeaaa42303e5bea5419399ec56fcc05beed063`。

资格控制器固定源码 `53abc22e55e485252297a396cf2f29d89f97cb4b`，启动回执在 `output/logistic-proxy-qualification-launch-01.json`。02:39 JST 已确认原生 PowerShell PID 21916 和 Python 子进程仍在等待。控制器逐批读取原生终态、先走只读放行，再使用共享科学锁执行 16 项，并独立复建保存路径、接受事件与 R 交付。输入或前序回执变动时保留错误。9 项用例通过，包含错误封存不派发，XML SHA-256 `6de7c5cd09b9dfca18e23ca248c5caabade12da86c104cfb078aa9f36e04cdfd`。尚无本阶段资格输出。

## 48 项资格原始终态

18:26 JST，原生资格控制器退出码 0。第 14–16 批各用一份独立四链输入，各 16 项完成，0 失败。三批采集和独立重放 Job 均核对关闭。48 个完整路径各核验每链 1,536 步，接受事件及拒绝自环零失配，12 个首次使用选择均可从存档重建。每个工作流的 1,024 × 4 × 132 原始 R 交付数组和 132 个变量均从保存路径核对，保留未定义诊断。

| 批次 | R 交付核对 | 路径最大归一化误差 | worker 墙钟合计秒 | 终态 SHA-256 |
| --- | ---: | ---: | ---: | --- |
| 14 | 16 | 0.09251290 | 113.055 | `d41a2e086098828d7405823c4656eeb82f0b9a9ce1a0199760b61972cb98704e` |
| 15 | 16 | 0.06678638 | 107.613 | `f4c2fd5259eb99bfaae64bbc3d6d5ee1c9ba76a9ec754b1098f731c299e70d40` |
| 16 | 16 | 0.07779970 | 110.390 | `0631c7458f9293aa47fbe0d96ec642ef87a16d69070e331a36b74d518a279f1c` |

汇总回执 `output/logistic-proxy-qualification-closed-01.json` 的 SHA-256 为 `ec5423bbd91b1b0998a15ad823bca50d6351874f180b9a6f2e0350ff985dcfd1`。已观察 Job 进程集合 RSS 峰值 1,550,532,608 字节，CUDA PyTorch 最大分配 28,760,576 字节、最大保留 33,554,432 字节。回执绑定三批原台账、独立审计、资源证据和原生阶段关闭，原始轨迹留在各批目录。
