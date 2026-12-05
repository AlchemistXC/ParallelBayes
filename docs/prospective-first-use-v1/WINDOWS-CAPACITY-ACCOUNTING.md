# Windows 实测容量账

2026-12-05 17:00 JST，第 5 份常规 ODE CPU/MALA 窗口 8 进入完整轨迹。保全 128 条原生 Job 观察，进程集合轮询 RSS 峰为 942,620,672 字节，D 卷当时可用 1,304,371,064,832 字节。资源回执 `output/ode-proxy-w32-recovery-01/calibration-5-w8-full-resource-01/receipt.json` 的 SHA-256 为 `d1b3a0c6a40d85e6f53b6f7d3876703fc8bff7c7226a2d276d44d8385b988d8c`。

从原件逐项复核 106 个已封存终态。92 次完整调用记录工作进程墙钟 844,422.632 秒，14 次预测记录 13,294.539 秒，两类合计 238.255 小时。第 5 份预测、顺序基线及窗口 4 已封存的工作进程耗时为 16,433.789 秒。窗口 8、附加审计和外层 Job 耗时另计，当前均未定。费用回执 `output/ode-proxy-w32-recovery-01/calibration-5-w8-entry-cost-01.json` 的 SHA-256 为 `df5c608fac8faf62f179db90814532de2340c91f689b36f8f1cfacd1a87c104a`。

原容量工具复算结果为 `pending`。输入 `calibration-5-w8-capacity-input-01.json` 的 SHA-256 为 `98b785d0eef61ada4728fc7d13ef460bdad3589b23c6f76c4fc47220d38355e6`，评估 `calibration-5-w8-capacity-assessment-01.json` 的 SHA-256 为 `f933034fff9320e0467d2668a7f04b2b6078ffdb3edbd008cc2823de03ad8316`。完整保守用量和确认额度仍待核验。正式留出采样为 0。

2026-12-05 13:30 JST，第 5 份常规 ODE CPU/MALA 窗口 4 已进入完整轨迹。保全 128 条原生 Job 观察，进程集合的轮询 RSS 峰为 1,142,198,272 字节，D 卷当时可用 1,304,816,488,448 字节。资源回执 `output/ode-proxy-w32-recovery-01/calibration-5-w4-full-resource-01/receipt.json` SHA-256 为 `446f2fed6e331c484fc1f98e09746347832a651ef3310e431e1f3e486f3444f5`。该窗口仍在运行，显存与最终耗时字段保持空值。

重新逐份核对 105 个已封口终态。91 次完整调用记录 832,187.557 秒，14 次独立预测记录 13,294.539 秒，工作进程墙钟合计 234.856 小时。第 5 份已封口预测与基线合计 4,198.714 秒。在途窗口、中断前尝试、外层 Job、独立审计及后续配置费用另计，当前均未定。费用回执 `output/ode-proxy-w32-recovery-01/calibration-5-w4-entry-cost-01.json` SHA-256 为 `ee6e0ec91564582fb2b563ae2058e16aa68a2a1b8e6a446d4042b52a6d27c4ca`。

按既定工具以这两份物理观测更新容量证据，评估仍为 `pending`。完整保守用量、确认额度、Mac 接收和长期归档容积待核验。输入 `calibration-5-w4-capacity-input-01.json` SHA-256 为 `752140ce3caaf6fcaa058f9e6cd98a36171b275f857bc39aa34abb7dd59feee1`，评估 `calibration-5-w4-capacity-assessment-01.json` SHA-256 为 `81d9b3b5f3eaf48abb2d7b938a9896c629abed187e7c52d0d827c1abe7d0c23d`。正式留出采样为 0。

2026-12-01 07:43 JST，第二份 CPU/MALA 开发校准窗口 16 的原生 Job 有 5 个活动进程。已封口的 75 次完整校准和 11 次预测，分别记录 worker 墙钟 549,910.960 秒和 8,009.808 秒，合计 154.978 小时。窗口 16、原中断尝试以及独立审计的 worker 或审计费用继续单列为未知。最近 128 条完整 Job 观察的进程集合 RSS 轮询峰为 949,174,272 字节，内核原始峰值 commit 计数为 1,546,907,648 字节。D 卷当时可用 1,311,726,501,888 字节。这些是当前 CPU 任务的观察，不能代替完整工作盘、单任务 RAM/VRAM 或额度核验。

回执 `output/ode-proxy-w32-recovery-01/resource-live-03.json` 的 SHA-256 为 `1e048a73f62802a6433edec79ce7057cabc497f3d74e06331340089e1ecd6a33`。同目录 `resource-live-03-ownership-excerpt.ndjson` 保存原登记字节区间 [388895188, 389437406)，共 542,218 字节，SHA-256 `73e628766a2ebbd48cefbfd46304f9c906950316dedb28c0221c3dadd8131d8f`。容量工具从 `capacity-input-live-03.json` 更新物理观测绑定，`capacity-assessment-live-03.json` 的 SHA-256 为 `5a435a630a2937f7510f9ad0ed47bd14f0afdfed2ade6b31146f3581a0e13155`，状态 `pending`。正式留出采样为 0。

2026-11-30 12:46 JST，CPU/MALA 第一份开发校准窗口 64 的原生 Job 有 5 个活动进程。已封口的 71 次 ODE 完整校准和 10 次预测合计记录 worker 墙钟 138.656 小时，运行中费用和独立审计费用保持未定。最近 128 条完整观察的进程集合轮询 RSS 峰为 914,579,456 字节，Job 原始峰值 commit 计数为 1,560,039,424 字节。D 卷即时可用 1,312,971,706,368 字节。轮询峰值只覆盖观测范围，盘余量只记录物理状态。回执 `output/ode-proxy-w32-recovery-01/resource-live-02.json` 的 SHA-256 为 `ed9ee81f443268eb77435759c0957275a5ee9fc0ea82b0fcc9f863af0935e1fc`。新容量评估 `capacity-assessment-live-02.json` 的 SHA-256 为 `c1abffff63c1e90e4adaf1faaad0e6d2059fcd43b1e773880320586334c9c3ee`，仍为 `pending`。四项完整保守用量与确认额度尚待完成，正式留出采样为 0。

2026-11-28 14:32 JST，恢复后的 CPU/MALA 窗口 32 原生 Job 有 5 个活动进程。从最新 128 条完整登记重算的进程集合轮询 RSS 峰为 942,612,480 字节。D 卷读到 1,318,275,932,160 字节可用。原始字节区间及 SHA-256 见 `output/ode-proxy-w32-recovery-01/resource-live-01.json`（文件 SHA-256 `1137c7ab777fe633720ff21ea1effc1c1489845fb31ed642312b8c576017012e`）。新部分容量评估 `capacity-assessment-live-01.json` 的 SHA-256 为 `dc995c2d199b84542d7c6d6bb41d73ec5901181ad770795a5e592c3332405079`，状态仍为 `pending`。本次只更新实际盘余量观测，四项额度及完整保守用量仍待确认。窗口耗时继续留空。

同轮实际 ODE 校准账本的 960 次完整调用中，61 完成、1 原生活跃、898 未启动；144 次预测中 9 完成、135 未启动。两类已知 worker 费用合计 344,781.037 秒，继续与外层 Job 和独立审计分开计账。回执 `output/ode-proxy-w32-recovery-01/calibration-native-snapshot-01.json`，SHA-256 `942c94b0e5f360491c066e090c2f065477b1d2ee7cb2efee80086ca78819d998`。正式留出调用为 0。

2026-11-27 19:17 JST 再对账常规 ODE、1,024 保留步、CPU RWM 的 60 次完整终态和 9 次独立预测。这组已知实付 worker 墙钟合计 342,350.931 秒（95.097 小时），其中第九份 35,996.452 秒。单列审计、包含其他配置的 Job 总墙钟和后继配置费用保持未定。原费用快照 `output/ode-normal-n1024-cpu-rwm-calibration-cost-snapshot-09-complete.json` 的 SHA-256 为 `bd2bed0bee0c111bacf3d7511786889ad07881c7703666fc335e996020bca26f`。

17:22 JST 的工作盘余量为 1,318,792,445,952 字节。资源登记新增 239,726,223 字节，原检查区间哈希不变。最近 128 条记录的进程集合轮询 RSS 峰为 880,066,560 字节。回执 `output/ode-normal-n1024-active-resource-observation-06.json` 的 SHA-256 为 `9a4fdb860544c94d43fd0c5bb2cbb12d0eb8747b0834d539aaef029d253df236`。

2026-11-27 15:50 JST，使用只读脚本 `scripts/prospective_plan/ode_calibration_progress.py` 对原生 ODE 开发校准的全部 16 组对账。960 次完整调用中，59 次完成、1 次原生活跃、900 次未启动。144 次独立预测中，9 次完成、135 次未启动。逐件读取终态并核对其输入清单哈希，共已知 worker 墙钟 327,462.757 秒，运行中及单列审计费用保持未定。原生进程的工作路径、输入、设备、核和窗口均对应第九份窗口 64。脚本读取原生 Job 并记录终态文件哈希，新增采样为 0。回执 `output/ode-calibration-snapshot-observation-02.json` 的 SHA-256 为 `734cc78c9c852fe3552cb465c3a2fb20f9ec65f038ce475a6d3647779c1e6ee5`。

在交付检出运行以下只读入口。每次使用新的快照路径。

~~~powershell
& D:/workspace/ParallelBayes/.venv-win-torch/Scripts/python.exe -B scripts/prospective_plan/ode_calibration_progress.py --campaign output/ode-proxy-qualification-campaign-01 --snapshot output/ode-calibration-snapshot-observation-NEW.json --observe-native-jobs
~~~

原生 Python 的两套进度对账用例共 7 项通过、0 失败、0 跳过。测试与实际 Job 观察分别留证。JUnit `output/ode-calibration-progress-tests-02/tests.xml` 的 SHA-256 为 `5d8ab315f95435b1b9d3478f1387ab5eacf5b8914084a9b38e44f666f4221705`。

2026-11-27 15:08 JST，对账常规 ODE、1,024 保留步、CPU RWM 的 59 次已封存完整调用与 9 次独立预测，已知 worker 墙钟为 327,462.757 秒（90.962 小时）。第九份已封存调用合计 21,108.278 秒，原生 Job 已接续本配置最后一个窗口 64。该在途调用、独立审计与之后配置的费用保持未定。逐输入费用回执 `output/ode-normal-n1024-cpu-rwm-calibration-cost-snapshot-09-w32.json` 的 SHA-256 为 `138f8f069d169fdf8cbdb283296f53c7cce83de8bf72e6dbd6fc4e58501cb005`。

2026-11-27 13:54 JST，核对窗口 32 所在原生 Job 的实时文件末尾为 6,204,302,266 字节，较 10:57 JST 增加 203,289,624 字节。已绑定的旧字节范围哈希不变。最近 128 条完整观察中的进程集合轮询 RSS 峰为 795,627,520 字节，D 卷空闲 1,319,091,978,240 字节。整份运行期日志的最终大小和哈希待 Job 结束后取得。回执 `output/ode-normal-n1024-active-resource-observation-05.json` 的 SHA-256 为 `78b08a22f4c1813ef81fa9f6c4e8dd2a62fb484869c165acdbdd1bcb2373153f`。

2026-11-27 11:00 JST，对账常规 ODE、1,024 保留步、CPU RWM 的 56 次已封存完整调用和 9 次独立预测，已知 worker 墙钟为 311,694.860 秒（86.582 小时）。第九份已封存的预测、顺序基线和窗口 4 合计 5,340.381 秒。10:54 JST 已确认窗口 8 的原生 Job 仍在运行，另有 3 次完整调用未启动。在途调用、独立审计和后续配置费用保持未定。逐输入、终态及审计回执哈希见 `output/ode-normal-n1024-cpu-rwm-calibration-cost-snapshot-09-w4.json`，SHA-256 `c7fa2fe6ad9d91cebb573d334d82100b38894bfdbfffbf69773c7be7f1e93d11`。

2026-11-27 10:57 JST，同一原生 Job 的日志 EOF 为 6,001,012,642 字节，较 02:31 JST 增加 578,893,704 字节，原回执绑定的字节区间哈希不变。最近 128 条完整观察中，进程集合轮询 RSS 峰为 776,478,720 字节。D 卷空闲 1,319,352,238,080 字节。仍在追加的日志完整哈希和最终大小待 Job 关闭后核对。回执 `output/ode-normal-n1024-active-resource-observation-04.json`，SHA-256 `1c7fad028d64d35b1b56a0bec5be6d9bb99955c9acc6f7bed6fdc4fd99508974`。

2026-11-27 09:07 JST，对账常规 ODE、1,024 保留步、CPU RWM 的 54 次已封存完整调用和 8 次已封存预测，累计实付 worker 墙钟为 306,354.479 秒（85.098 小时）。第八份合计 39,901.590 秒。第九份独立预测正在运行，仍有 6 次完整调用未开始。在途调用、独立审计和后续配置费用保持未定。逐输入及终态哈希见 `output/ode-normal-n1024-cpu-rwm-calibration-cost-snapshot-08.json`，SHA-256 `06aac2547fb2ac32ea36bb6fb07b357d3c2b738990a103c43e9202795322f0aa`。

2026-11-27 04:48 JST，对账常规 ODE、1,024 保留步、CPU RWM 的 53 次已封存完整调用和 8 次已封存独立预测，累计实付 worker 墙钟为 290,871.635 秒（80.798 小时）。第八份迄今封存的调用合计 24,418.747 秒。原生 Job 正在运行该输入的窗口 64，还有 6 次完整调用和第九份独立预测未开始。在途调用、独立审计及后续配置费用保持未定。逐输入和终态哈希见 `output/ode-normal-n1024-cpu-rwm-calibration-cost-snapshot-08-w32.json`，SHA-256 `b1b3f931dd2120fbe9ca4c77f3658671e49130d318a8992aae912d48af18310f`。

2026-11-27 02:31 JST，核对第八份窗口 32 的同一原生 Job。登记日志的已写入长度为 5,422,118,938 字节（约 5.05 GiB），较前次 18:37 JST 观察增加 531,312,354 字节。前次回执绑定的日志区间哈希保持一致。本次 128 条完整观察的 RSS 峰为 772,411,392 字节，Job 的 `PeakJobMemoryUsed` 原计数为 1,453,805,568 字节，D 卷尚余 1,320,223,629,312 字节。全日志哈希和最终用量待 Job 关闭后核对。回执 `output/ode-normal-n1024-active-resource-observation-03.json`，SHA-256 `b1132ac3275d67b6d87b2878914f0a0c14fce78dfd1a1adb57fedffd586fa26c`。

2026-11-27 01:08 JST，对账常规 ODE、1,024 保留步、CPU RWM 的 51 次已封存完整调用和 8 次已封存独立预测，实付 worker 墙钟为 277,650.335 秒（77.125 小时）。第八份目前已封存的预测、基线、窗口 4 和窗口 8 合计 11,197.447 秒。原生 Job 正在运行窗口 16，另有 8 次完整调用及第九份独立预测未开始。在途调用、独立审计和后续配置费用保持未定。逐输入耗时及终态哈希见 `output/ode-normal-n1024-cpu-rwm-calibration-cost-snapshot-08-w8.json`，SHA-256 `aece7e52b9bea6c41f4ad2952f76fa3178d87fe5eee7cc45698a7861c3cfbbfe`。

2026-11-26 21:53 JST，对账常规 ODE、1,024 保留步、CPU RWM 的 48 次已封存完整调用与 7 次已封存独立预测，累计实付 worker 墙钟为 266,452.889 秒（74.015 小时）。其中第七份合计 31,476.701 秒。第八份独立预测已启动，12 次完整调用与第九份独立预测未开始。在途调用、独立审计和后续配置费用保持未定。逐输入及终态哈希见 `output/ode-normal-n1024-cpu-rwm-calibration-cost-snapshot-07.json`，SHA-256 `9d5b589171aea486600a5aaa9a3a7e79afe82eed7ff45225a614c9fb5f782ad0`。

2026-11-26 18:37 JST，核对同一个 ODE 原生 Job 的可读文件末尾已到 4,890,806,584 字节（约 4.55 GiB），比 01:08 JST 多 1,191,914,669 字节。上次回执绑定的日志区间哈希不变。窗口 64 的 worker 仍属于该 Job，最近 128 条完整观察的 RSS 峰为 806,309,888 字节，Job 的 `PeakJobMemoryUsed` 原计数为 1,453,805,568 字节。D 卷尚余 1,320,142,135,296 字节（约 1.20 TiB）。这是运行中的局部观测，全日志哈希和最终用量待 Job 关闭后核对。回执 `output/ode-normal-n1024-active-resource-observation-02.json`，SHA-256 `f938207398fe7622553579645b690e6931494dbd60fed3140ae37b3a155b99e3`。

2026-11-26 18:19 JST，对账常规 ODE、1,024 保留步、CPU RWM 的 47 次已封存完整调用和 7 次已封存独立预测，累计实付 worker 墙钟为 253,753.808 秒（70.487 小时）。其中第七份输入已封存调用为 18,777.620 秒。原生 Job 已接续第七份窗口 64，该次的费用保持未定，另有 12 次完整调用和 2 次独立预测未启动。独立审计和后续配置费用仍为未定。逐输入、终态哈希和新增审计回执见 `output/ode-normal-n1024-cpu-rwm-calibration-cost-snapshot-07-w32.json`，SHA-256 `d38189607822f01f1a03224b7d0e3811182313bfb0fe208538c4e2e3e5ab019e`。

2026-11-26 12:58 JST，按原终态核对常规 ODE、1,024 保留步、CPU RWM 的 42 次完整调用及 6 次独立预测，已知 worker 墙钟合计 234,976.188 秒（65.271 小时）。第七份的独立预测正在运行，18 次完整调用和 2 次独立预测未启动。独立审计、在途调用及后续配置费用仍为未定。逐输入机时、终态及回执哈希见 `output/ode-normal-n1024-cpu-rwm-calibration-cost-snapshot-06.json`，SHA-256 `b5ae211e6e5eaf30027d6b0900c8c89a45f492b055ede929f4ff0584cc8127da`。

2026-11-26 04:28 JST，对账常规 ODE、1,024 保留步、CPU RWM 的 36 次完整调用与 5 次独立预测探测，实付 worker 墙钟合计 204,889.660 秒（56.914 小时）。第六份输入的独立预测已启动，余下 24 次完整调用和 3 次独立预测未启动。未结束的 worker 费用、独立审计和后续调用保持未定。五份已完成校准的逐输入费用与原回执一致。回执 `output/ode-normal-n1024-cpu-rwm-calibration-cost-snapshot-05.json`，SHA-256 `b4ce2e0bc3561025b3d180128570acab9bca4611c93ab527c15ee40d47b7a520`。

2026-11-26 01:08 JST，常规 ODE、1,024 保留步校准的原生 Job 仍在运行 CPU RWM 窗口 64。按打开文件的 EOF 观测，仍在追加的 Job 原始登记日志已写入 3,698,891,915 字节（约 3.45 GiB）。活跃文件的目录枚举长度曾滞后。只读回执绑定最近 124 条完整登记的字节范围及 SHA-256；该范围的进程集合轮询 RSS 观测峰为 564,105,216 字节，Windows Job 的 `PeakJobMemoryUsed` 原计数为 1,448,181,760 字节，D 卷空闲约 1.20 TiB。该计数与 RSS、显存及实际成功提交峰值各自有不同含义。日志总大小、完整哈希和所有运行期峰值仍待 Job 结束后核对。回执 `output/ode-normal-n1024-active-resource-observation-01.json`，SHA-256 `265c114c009fc9de5ad3393f0e99ed671f3dfd371eb1a2013aa8f8f1a60029ae`。

2026-11-25 21:29 JST 从原终态重新对账常规 ODE、1,024 保留步、CPU RWM 的开发费用。该组已完成 34 次完整调用和 5 次独立预测探测，累计已知 worker 墙钟为 180,010.166 秒（50.003 小时）。本次新增窗口 4、8、16 的终态哈希和耗时均与各自独立审计回执一致。窗口 32 已启动，余下 25 次完整调用和 4 次独立探测未启动。运行中费用、独立审计和后续调用仍为未定；已知墙钟仅适用于该组。回执 `output/ode-normal-n1024-cpu-rwm-calibration-cost-snapshot-04.json`，SHA-256 `47a69279e5e6b9b1c48cc895be5ab0c37fd97e7668a4bf2d8ba26edf1d251c34`。

2026-11-23 03:12 JST 已从本机 Windows 11 读取物理卷、内存、CPU、显示设备和驱动。工作目录在 D 卷，NTFS，总容量 2,000,381,014,016 字节，观测空闲 1,366,619,246,592 字节。RTX 5080 驱动 616.56，设备总显存 16,303 MiB，查询时空闲 14,547 MiB。后者是设备瞬时余量。单任务分配、保留和峰值须从实际运行回执核验。C、D 卷完整数值、机器版本和原命令保存在 `output/prospective-capacity-observation-01/native-observation.json`，SHA-256 `83ba78eecc2c030fa2d73d91e027b7e40f3ed2bb7e4aeef7ddd37e077ef041cc`。

`prospective_capacity.py` 按原协议把 Windows 独占机时、Windows 工作盘、Mac 接收峰值和长期归档分别与已确认额度的 80% 核对。共用同卷的角色另合计实际并存峰值。分别核对单任务 RAM 和 VRAM，分开保存物理观测、实际预算及保守用量的证据哈希。最新回归 **73 通过、0 失败、0 跳过**，XML SHA-256 `7d5d6f52e51f35d7fe147bcc8ad4bc1436ce59d25e37a32da68d735a12b9c9e3`。测试覆盖缺少额度、成员哈希变动、80% 边界和同卷容量不够。

实际待核对报告 `output/prospective-capacity-observation-01/assessment.json` 的 SHA-256 为 `0eb789beb22043db24b007aec73aa6e39026fb7139d177ccb7e392128d89eb03`。正式完整保守用量待资格实测，独占机时额度、确认空间、Mac 接收卷与长期归档卷待收齐。未知值保留空值。现有报告状态为 `pending`，正式 `capacity.json` 尚未签发。资格运行保持原计划，正式留出采样为 0。

从首块 32 项独立回传的原生账本和 Job 日志提取了实测内存。16 项 CUDA 调用的最大已观测分配为 73,345,536 字节，最大保留 75,497,472 字节。首块 770 次轮询中进程集合的样本 RSS 峰为 1,555,173,376 字节。原始 Job commit 字段、硬限额和主卷余量各自记录。首块采样的最大值仅覆盖 d=8、m=256 的四链预算，不能为其他成本或最长链放行。回执位于 `output/qualification-rss-vram-observation-01/receipt.json`，SHA-256 `0e7e153be82247cbd21151fea46783822037a498651e814e7db8748aed73d5a4`。更新后全量便携回归 76 通过、0 失败、0 跳过，XML SHA-256 `8f7cd0adfaaef7d9a429405c3cb049e7bbbd19201e57326a5fc9ba8b44658d5d`。

对已关闭的第 2 块 64 项复用同一只读入口。32 项 CUDA 调用的最高分配 1,281,287,168 字节，最高保留 2,042,626,048 字节。6,850 次真实 Job 轮询的进程集合 RSS 观测峰 2,025,975,808 字节。回执 `output/qualification-rss-vram-observation-02/receipt.json`，SHA-256 `00b3bb62b78eff88bc39c1772c04d3c92cd56240674382dead5337b3b61f145a`。这组观测绑定 d=8、m=65,536、保留 1,024 步的两份原始输入，最长链和其他目标的容量仍待核实。

第 3 块 32 项覆盖 d=128、m=256、保留 1,024 步的一份四链输入。16 项 CUDA 调用的最高已观察分配为 94,976,512 字节，保留 100,663,296 字节。931 次 Job 轮询的进程集合 RSS 观测峰为 1,657,896,960 字节。`output/corner-three-qualification-closure-evidence-01/resources.json` 的 SHA-256 为 `c87a7d81d7ac61bf5a1fade57d50dce776bc56d1ef74f57eb0a7b869d3dfa878`。这些是已完成批次的实际观测，其他形状和容量额度各自待核验。

前三批已闭合的归档回执中，15 个互不重叠的原生命令实付墙钟合计 12,398.69 秒。其中 3 次成功开发校准共 10,339.47 秒，3 次资格运行共 1,871.68 秒，1 次失败的早期校准尝试 2.97 秒。其余为演练和核验。嵌套 worker 账本耗时单列。三份资格原始结果树的逻辑文件合计 601,123,853 字节，尚不含开发校准原件、归档及其他项目数据。这是已选范围的实测账，不用于推断完整辅助成本或正式研究最终额度。回执 `output/qualification-early-cost-accounting-01/receipt.json` 的 SHA-256 为 `4f5a0dbef082bf214c2f0b37d62c25f4d1f96962938e4ccc97822ac630f57bfa`。同目录有命令、退出码和日志，复算脚本为 `output/reconstruct-early-qualification-costs.py`。

已用只读 ZIP 成员元数据、R 二进制长度和原批次账本核对前三批 128 个完成项。轨迹、接受事件及双份 R 传输数组的实际文件合计 558,693,632 字节。按相同保存形状，880 个资格调用均成功时，这几类命名数组的有效载荷为 11,918,221,312 字节（11.100 GiB）。正式 MH 计划的 25,856 项按同一形状估算为 266,050,732,032 字节（247.779 GiB）。共享输入、求解日志、失败与重试、NUTS、其他对照、归档和接收衍生文件另计，四项容量确认仍待完成。实际回执 `output/qualification-array-storage-observation-01.json` 的 SHA-256 `b342d3f3e07c7ddafacb8927efc52529332d2619ca3ccf328636b163c6852171`。命令、脚本和修正前元数据异常保存在 `output/qualification-array-storage-replay-command-01.json`，SHA-256 `0181e07a83c600a05ce886c8d61745a22bd919c750b8132f35073b4a7c996994`。正式留出采样启动数为 0。

本机 `LongPathsEnabled` 实测为 0。已按 880 项固定输出路径核对 3,521 个路径模板，包含高成本辅助调用的 R 往返文件，最长 232 个 UTF-16 单元。编译器动态缓存路径待实际剖析一并核对。登记在 `output/qualification-path-layout-observation-01.json`，SHA-256 `99e56ef1f5d98cba9590a3f3e19975c9ad3247b6cba5404ea0edcd75afe7985d`。

20:38 JST 核对了第 4–16 批 448 项（CPU 和 CUDA 各 224 项）的台账、原设备结果 JSON 与 13 个已结束的原生 Job。已保存的进程集合 RSS 最高观测为 2,095,112,192 字节，出现于第 7 批。CUDA 最大已观测张量分配 1,365,586,432 字节，分配器保留 2,042,626,048 字节，均出现于第 4 批 `d=128,m=65,536` 的 CUDA MALA 首次使用调用。同期 D 卷空闲 1,328,436,543,488 字节，设备瞬时空闲显存为 14,549 MiB。RSS 使用原轮询观测，CUDA 使用原 worker 的分配器计数，均按其原测量范围读取。ODE 和最长预算未计入这次汇总，正式容量仍待核验。回执 `output/qualification-capacity-partial-observation-02.json` 的 SHA-256 为 `c97ca6f1d84ed798f31d9ae60e79ef32f191502396eff9ec63ac11b625126dea`。

2026-12-03 00:50 JST，从第 3 份 CPU/MALA ODE 顺序基线的实际原生 Job 读取 128 条完整观测。进程集合轮询 RSS 峰为 911,278,080 字节，原 Job commit 计数器为 1,539,276,800 字节。观测时 D 卷空闲 1,309,849,612,288 字节。已封口的 78 份完整校准和 12 份预测共记录 175.01 小时 worker 墙钟，当前基线、中断尝试及另计审计的耗时未定。资源回执 `output/ode-proxy-w32-recovery-01/resource-live-04.json` SHA-256 为 `82d6bae0ee0bff51a80d7067b93d1b2cc1dd7eb937327f3e55ed6eacc2acde93`，原始字节片段 SHA-256 为 `8d2a23dad3d36f67a44e7878d440a0ffb79884c378422bf19807072a30735084`。按原协议复算的 `capacity-assessment-live-04.json` 保持 `pending`，SHA-256 为 `b001f431670cedbfd47dea263b2b2ce2f31fdcc5cc90dcfbd96e928bb7a0d5bc`。
