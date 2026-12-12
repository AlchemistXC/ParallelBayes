# Windows 资格任务状态快照

2026-12-13 已按原账本整理主资格、开发校准、长链 NUTS 与技术核验的逐项耗时。ODE 停在第 5 份 CPU/MALA 窗口 8 封口处，下一轮 12 条轨迹的缩减提案尚未执行。[进度、实验耗时与修改建议](WINDOWS-EXPERIMENT-TIMES.md)

`scripts/prospective_plan/qualification_progress.py` 按原计划读取 31 批的 880 个任务。每项含原目标、预算、重复、设备、核及执行方式。它分别标记账本终态、原生 Job 中正在运行的任务、已有目录但无账本终态的尝试和未开始项。读取仅使用完整 JSONL 行。未封口的行单列，未知费用留空。原生任务判定读取已核实所属 Job 的成员与命令；未查询 Job 时状态明确标为未观察。此工具只读，完整逐文件检查仍使用 `reconcile_qualification_batches.py` 和 `audit_qualification.py`。累计调用时间仅计账本内各 worker 已知墙钟，排队、开发校准和独立审计另有回执。

2026-11-23 03:08 日本时间保存了原生快照 `output/qualification-progress-native-02/status.json`。SHA-256 `5722e0dbb9a7f62b6910b64ce35a664bb8667fbd2f2de6d5bdd8e5d920b1352c`。46 完成、0 失败、1 项实际运行、833 项未开始。第 2 批 Job 有五个活动进程，正在执行 CPU/MALA W64，第一份四链高斯输入。读取时 46 项账本调用的已知墙钟合计 386.47 秒。D 盘可用空间 1,366,636,916,736 字节。快照时正式留出调用为 0。

便携回归 70 通过、0 失败、0 跳过，XML SHA-256 `666ec3df13e52f8675ac8cf853c8b581b5f5b7a5bf751bf15177719576d5cdd0`。首次测试的模拟目录达到 Windows 路径长度限制，保留失败 XML 与日志后，改用第 2 批的目录夹具，在新目录通过。原生任务路径和原始结果未因测试变更。

在原生 Windows PowerShell 上保存一份新快照：

```powershell
& $pbPython -B scripts/prospective_plan/qualification_progress.py --evidence-output output --snapshot <新快照路径> --observe-native-jobs
```

移交后只读文件时省略 `--observe-native-jobs`。该模式无法确认 Windows 进程存活或结束。

`qualification_closeout.py` 在原生进程静止后，以同一共享锁读取 31 批账本及独立回放，重核全部账本成员 SHA-256。它单列第 4 步、性能剖析和三份最长链预测复核，并保存失败与未有终态的项目。实际共享锁竞争测试退出码 1，未创建对账输出，原命令及 stderr SHA-256 在 `output/qualification-closeout-guard-evidence-01/receipt.json`。源提交 `51612dd69d0e14ceacc84a00a63ccc5e6ffad54e` 的收尾控制器 PID 17016 已核实在等待，启动回执 `output/qualification-closeout-launch-01.json`。便携回归 75 通过、0 失败、0 跳过，XML SHA-256 `d240dd33eb1ea65a6817c6988b60c0c8a3d3077147cd36f428cf6ba9e73711ff`。

2026-11-23 03:16 JST 第 2 批 38 完成、0 失败、1 运行、25 未开始。全量为 70 完成、0 失败、1 运行、809 未开始。正式留出调用为 0。快照 `output/qualification-progress-native-06/status.json` 记录原生 Job 与当时任务状态。资格科学签发与容量回执仍按原研究门槛核查。

03:23 JST 读取活跃 Job 时恰逢 worker 已写终态、父进程继续登记下一任务。对账采样现在在 Job 与目录观察前后比对原账本字节，若同时追加则重新观察，连续变化保留稳定性标记。全部原账本和任务资产逐字节保持原样。相关回归 5 通过，XML SHA-256 `cb149e529e7188f887d39faec6d8a97d3f5ecdac7c2efe3e254d7aad762d765a`。

03:40 JST 第 3 批开发校准的 CPU 组合各完成 60 个完整调用及 9 个探测。原生 Job 随后运行 CUDA RWM，观测时已有 15 个完整调用及 2 个探测完成。保留的 W32 终态与实际结果哈希一致，包含 `cuda:0`、float64、1,536 步独立路径核验及接受事件零失配。回执 `output/gaussian-corner-03-cuda-start-observation-01.json`，SHA-256 `0a49213fac4fdc4027c96c767d2e2e8a74f9323f0ce4d0fd4fc257748f5ba3a1`。开发校准单计，同一观测的资格账本为 96 完成、784 未开始。

03:56 JST 第 3 批 `d=128,m=256` 校准已经完成 240 个完整调用和 36 个探测，0 失败。固定执行源码为 `157f224290da0a34d6e7e9cc19c19d51dabe36ca`。原生采集 Job 退出 0，实际查询时已不存在，原生墙钟 1,660.79 秒。关闭回执 `output/gaussian-corner-03-calibration-acquisition-closed-01.json`，SHA-256 `dddd7cb78961e7a1a6976a64cea3df39667b883348c8fb2bb0abcfe51ba72298`。独立全路径重放另用 37.41 秒、退出 0、Job 无活动成员。`output/gaussian-corner-03-calibration-01/audit.json` 的 SHA-256 为 `15db4eb73f45a2f1f69a339b40fc44314ae503a5359ce3817b7c9cc25c630816`。

资格调用前的实际预检为 27 通过、0 失败、0 跳过。JUnit `output/gaussian-corner-03-execution-01/tests.xml` 的 SHA-256 `1a2403ec49d87ed17a8aee594f1d6bacdf868eb72bf9ae7b3de1ef701dbf1080`。32 项资格派发的预检锁定输入 `ddd2e9c9cb1586c324efc8195e30f7b917b86e72091e6f1f10757965c5b6ff0a`，该预检新增调用为 0。03:57 JST 原生资格 Job 已启动。正式留出采样为 0。

04:01 JST 第 3 批 32 完成、0 失败、0 未启动。独立回放检查每链 1,536 步，接受事件及拒绝自环零失配，最大归一化路径误差为 0.023452。资格及回放 Job 的退出码均为 0，实际查询均已不存在。原账本 SHA-256 `316adac49fed4d7f668745ec691e2eb59c47ea6e3c1b423b3b7c7eca99b9f91d`，独立回放 SHA-256 `02f15aacc13e7106825a46ace589c225b289e11ae8d0adbfed143feb9023094b`。闭合回执 `output/corner-three-qualification-closure-evidence-01/receipt.json` 的 SHA-256 为 `421720ae893a895e2156cd5cb3d1fec40f28313170fc24e91c75f84f36e2c3b1`。原资格框架现为 128 完成、752 未启动。另计的 4,096 步辅助校准已由原生 Job 启动，观察时结束 24 个开发调用。正式留出采样 0 次。

`output/qualification-runtime-observation-01.json` 保存了 18 项启动登记的实机核对，SHA-256 `edf65de5fba291c2e74a735c870ada7d8c0d1bc5c8f996ca12c617aaa4260d5c`。12 个活动控制器均匹配登记的 PID、创建时间和命令。存在的执行检出逐一匹配其固定提交。记录覆盖当前原生辅助 Job、后续执行控制器及等待的诊断和回传控制器。未发现正式留出派发。

20:19 JST 再次读取 Windows 进程。ODE、最长预算、性能剖析、对账、R 重建以及两个私有回传控制器共七个存活，均匹配 PID、创建时间、命令和启动脚本哈希。已存在的四个固定执行检出逐一核对了 HEAD，后继等待关系与启动脚本一致。正式采样驱动的原生查询结果为 0。回执 `output/qualification-controller-chain-observation-03.json` 的 SHA-256 为 `e60330564768c0055cecf9a7085ce7d1554f57cabf995a774278d137a38be515`。

2026-11-27 05:40 JST，再次按 PID、创建时间、命令行和启动器哈希核对到八个原生控制器，含正在执行的 ODE、最长预算、性能剖析、对账、R 重建、两个回传控制器及资格签发控制器。四个已存在的冻结检出均干净，HEAD 与启动登记一致。05:41 JST 账本仍为 576 项完成、304 项未开始，正式留出调用为 0。原生观察回执 `output/qualification-controller-chain-observation-04.json`，SHA-256 `88ce476016bf6faa3a117a5b0529b18bbb9bcadd4ef07ef1703c6c066de2f5c2`。

2026-11-26 18:46 JST 保存全量快照 `output/qualification-progress-native-09/status.json`，SHA-256 `c2b6836f1747b41abf51c1974795664b50ecf3aeb6decd3586659ffa87f4e364`。第 1–16 批共 576 项完成，包括 384 项四角、144 项中间条件及 48 项分层代理。余下 160 项 ODE 1,024 步、72 项 ODE 4,096 步及 72 项最长预算均未开始。正式留出调用为 0。已完成资格调用的账本 worker 墙钟合计 10,809.346 秒，开发校准、独立审计及调度时间另计。这份快照读取账本和原生 Job 状态，逐资产哈希仍由收尾流程核对。未计入资格分母的 ODE 开发校准正在同一共享主机上运行，原生 Job 与日志回执见 Windows 实测容量账。

2026-11-28 14:17 JST，从用户中断的 CPU/MALA 窗口 32 恢复开发校准。已有资格账本保持 576 完成、304 未开始，正式留出调用为 0。新 Job 已确认实际运行，原尝试及日志已保全。恢复方式、冻结哈希及原生观察见 [Windows ODE 资格验证](WINDOWS-ODE-QUALIFICATION.md)。

14:22 JST，启动最长预算和 profiler 恢复队列，适配器提交 `1f03b5d3dd27e4be96bad5b050e133c21ed6a4ef`。两阶段沿用原冻结意图、执行检出、输入路径与共享锁；旧控制器启动记录仍保留。队列已用原生进程核对 ODE 恢复驱动的 PID、创建时间及命令，并等待该驱动实际退出。最长预算须先核对 ODE 第 25 批的资格和独立回放 Job 终态；profiler 另须核对最长预算正常退出及第 31 批终态。实际等待回执 `output/qualification-successors-recovery-01/ode-wait.json`，SHA-256 `d1d8c4998b27d5a53431217c69bf54f16dad950793c32cf1a809e2e11cb429e3`，观察时两阶段均未派发。两项新夹具与两项原收尾回归共 4 通过、0 失败、0 跳过，JUnit `output/q-successor-fixture-02.xml`，SHA-256 `9812578ddd779f2583a732b4fab38c9e0230e60b2044c51e8346865511cec0d9`。首次收集的括号语法错误留在 `output/q-successor-fixture-01.xml`。收尾、全量 R 重建、回传与资格签发仍待后继结果。

14:26 JST 完成第 57 包后的中断与恢复增量，位置为主工作区 `output/prospective-ode-w32-recovery-return-01`。包含 33 个成员、一个 11,568,785 字节的数据块，块 SHA-256 `cdb607a981db4186f58e163ca129102c5fa2753b44511f9bdb4eecf1e28673ae`，总清单 SHA-256 `d371a835494da106df4afdd68a90821194f566e66180bf84fb268593451748ef`。Windows 独立目录逐件验收并核对新旧工作命令及同批输入校验和，重复接收新增 0 字节。Mac 接收独立待办。原 Job 的 6,813,378,166 字节观察流留在 Windows 原件目录，由最终静止状态的 `ode-recovery` 增量规划回传。该清单变更的 6 项回归通过，JUnit SHA-256 `99f371a2b661ea19486b6dde7f04813398db2de88698e044bd87e72d2feabe69`。新窗口仍在计算，路径终态尚未产生。

14:30 JST 启动收尾续接控制器，源码提交 `fce7675a1960f756fe1e164a832cad330a740f79`。已核对它实际等待最长预算与 profiler 的原生队列 PID 30744，接续控制器 PID 31032。主工作区 `output/prospective-qualification-closeout-recovery-01/science-wait.json` 的 SHA-256 为 `6611c1c69d0be8b58050c13b17e5d2580f12771e6478e44c0e8a61f2b7cbcd1f`。流程在核实两个阶段的实际退出码、最后一批资格、独立回放及 profiler 审计 Job 终态后，才按原入口对账、导出第二角、重建 R 诊断、建立有界回传清单并调用资格签发检查。实际观察时收尾尚未启动。收尾、回传和受管续接回归 8 通过、0 失败、0 跳过，`output/q-closeout-fixture-01.xml` SHA-256 `111352a430ea276185fb19253fb9b97c90df738aa48f32605b4949bece2883e0`。资格签发须等待实际科学结果，容量签发须另核四项保守用量及已确认额度。

18:21 JST，CPU/MALA 窗口 32 已越过上次用户中断时的求解记录位置。实际仍属于恢复的原生 Windows Job。新旧工作命令、冻结源和输入绑定相同。除逐波计时外，原日志全部 916 个完整求解组与恢复日志逐项一致，涉及 234,853 次细化评估；观察到 4 个新增求解组。当前尝试尚无终态，全路径和接受事件仍须等独立核验。回执 `output/ode-proxy-w32-recovery-01/interruption-prefix-crossing-01.json` 的 SHA-256 为 `166f2fa6a5481219c99124ced80fe7e2ea0ea6a7672e942c6dc416b04c6ce5e1`。正式留出采样为 0。

22:03 JST，恢复后的常规 ODE、1,024 保留步、CPU/MALA 第一份拟合窗口 32 封口通过。四链各 1,536 步经独立 SciPy DOP853 路径核验，接受事件与拒绝自环均零失配，最大归一化误差 0.04646。两臂原生轨迹直接比对的接受事件零失配，各有 15 次拒绝。窗口 32 的已知 worker 墙钟为 27,892.515 秒，同实际输入顺序基线为 2,430.106 秒，单配对观察到约 11.48 倍耗时。原中断成本和独立审计成本单列。终态 SHA-256 `5913a849ee107ccda93414ad779fe96a6ff24aeb698cb9fb284755890879179a`。22:04 JST 已确认同一 Windows Job 启动第二份顺序拟合；同次复查原有 70 个封口终态哈希一致。配对签证 `output/ode-proxy-w32-recovery-01/fit-1-w32-closed-01.json` 的 SHA-256 为 `79501159c0a931336364ba5e56b667e42cdc3fabe950c5813473e7e2de5171b5`。本次是开发校准，资格任务 576/880，正式留出调用为 0。

2026-11-30 00:38 JST 恢复看护。暂停期间，同一原生 Job 完成第二份窗口 32、第三份顺序与窗口 32、第一份开发校准的顺序和窗口 4、8，另完成基线前预测。已核对六个完整终态及一个预测终态的资产哈希、三份拟合实际随机流，以及第一份预测先落盘再启动基线的顺序。四个可直接配对的窗口比较均零接受事件失配。原生 Job 当前运行第一份 CPU/MALA 校准窗口 16。核验回执 `output/ode-proxy-w32-recovery-01/closed-post-pause-20261130-01.json`，SHA-256 `daaa4ab0a2c04f074c54850edd47342cf2bb7241b7f55644bec9e09f749f26a1`。960 次完整校准中 69 已完成、1 原生活跃、890 未启动，144 次预测中 10 已完成、134 未启动。资格账本 576 已完成、304 未启动，涉及 160 项 1,024 步 ODE、72 项 4,096 步 ODE 和 72 项最长预算。24 次 profiler 尚未开始，正式留出调用为 0。

09:26 JST，常规 ODE、1,024 保留步、CPU/MALA 第一份开发校准的窗口 32 封口通过。四链各 1,536 步的独立 SciPy DOP853 审计接受事件与拒绝自环均零失配，窗口和同输入顺序基线各有 12 次拒绝。窗口已知 worker 墙钟为 21,956.924 秒，顺序基线为 2,389.458 秒，单配对约为 9.19 倍耗时。独立审计费用单列。原生 Job 接续相同输入的窗口 64，09:27 JST 的校准对账为 71 完成、1 原生活跃、888 未启动，144 次预测中 10 完成。窗口 32 封口回执 `output/ode-proxy-w32-recovery-01/calibration-1-w32-closed-01.json` 的 SHA-256 为 `af61f06d9d3a5685ee4d819ae6173b4f2ec5d044648c51d3dd9cef324cea5dd9`。新原生对账回执 `output/ode-proxy-w32-recovery-01/calibration-1-w64-native-start-01.json` 的 SHA-256 为 `748c7a9f3164ec0e3f5781662b713729092eb45bce4a37690f8b834635014c63`。资格验证保持 576/880，正式留出调用为 0。

17:14 JST，第一份常规 ODE、1,024 保留步、CPU/MALA 开发校准的顺序基线和全部五个窗口均封口。每条路径四链各 1,536 步，独立审计和同实际输入比较的接受事件均零失配，独立审计的拒绝自环也零失配，各保留 12 次拒绝。窗口 64 已知 worker 墙钟 27,988.302 秒，约为顺序基线的 11.71 倍，五个配对的 worker 墙钟比为 4.45、6.20、7.71、9.19、11.71。该输入六次完整调用合计 96,215.670 秒，基线前预测另记 1,659.015 秒，独立审计费用保持未定。同一实际输入支撑一次配对观察。六臂回执 `output/ode-proxy-w32-recovery-01/calibration-1-five-windows-closed-01.json` 的 SHA-256 为 `7cdbc8a53f7d7467298b5bfbdeac5d6085b5b7865217213b3f20fc0a3768fc0b`。同一原生 Job 已开始第二份基线前预测。17:15 JST 校准为 72/960 完成、888 未启动，预测 10/144 完成、1 原生活跃、133 未启动。原生对账 `calibration-2-prediction-native-start-01.json` 的 SHA-256 为 `c96bd0eaa505b7833a4f60b2ce219cb8167a3efd4d486483b64f8d437c527fa4`。资格验证保持 576/880，正式留出调用 0。

17:42 JST，CPU/MALA 的第二份开发校准预测封口，五个窗口的预测在顺序基线启动前已落盘，实际 probe 和 tape 均区别于第一份输入。预测记录的 worker 墙钟为 1,655.122 秒，回执 SHA-256 `ae2c6c6e39794e9bf6f035cac822e2dcadb0c432d458ba5352880a3aaabbed4c`。18:24 JST，同一输入的顺序基线经独立 SciPy DOP853 审计完成，四链各 1,536 步的接受事件与拒绝自环均零失配，保留 8 次拒绝，最大归一化误差 0.003372。已知 worker 墙钟 2,428.226 秒。同一原生 Job 已开始窗口 4。校准对账为 73/960 次完整调用完成、1 原生活跃、886 未启动，11/144 次预测完成。基线回执 `output/ode-proxy-w32-recovery-01/calibration-2-sequential-closed-01.json` 的 SHA-256 为 `a830406fe0fb8115907ae51f7374caea3b41f1d93f261ac67d4111f05b0cff88`，窗口 4 启动对账的 SHA-256 为 `9d669cb3dfb340dd12368574d379de4ea210137187ddcd620d081af515999996`。资格验证保持 576/880，正式留出调用 0。

21:31 JST，第二份 CPU/MALA 开发校准窗口 4 已封口通过。四链各 1,536 步，独立 SciPy DOP853 审计的接受事件与拒绝自环均零失配。窗口与同输入顺序基线各保留 8 次拒绝，直接比较接受事件零失配，对数坐标最大绝对差为 8.216e-15。窗口 worker 墙钟 11,079.949 秒，约为同输入顺序基线的 4.56 倍。原生 Job 已接续窗口 8。窗口 4 回执 `output/ode-proxy-w32-recovery-01/calibration-2-w4-closed-01.json` 的 SHA-256 为 `9acaa06a745f4bb21b48aa954fbee3879b8fa461d822b3c6523022c8ab6190f9`。窗口 8 启动对账 SHA-256 `300b0ed2b1a6932f843159241e6cad078879e857c2dbf0ba30f4bd6fccaf37fc`，记录 74/960 次完整调用完成、1 原生活跃、885 未启动，11/144 次预测完成。资格验证 576/880，正式留出调用 0。

2026-11-30 22:08 JST 按用户要求暂停。第二份 CPU/MALA 校准的窗口 8 未封口，旧原生 Job 已消失，三层派发与收尾进程均已退出。原尝试留有 8 个文件，完整校准 74 次完成、1 次中断，预测 11 次完成，资格 576/880。停止回执 `output/prospective-native-user-stop-20261130-220741/native-stop-verification.json` 的 SHA-256 为 `f83ee18c638851bd7fa8c0f3473ccba940c40be2c9f474ac0a454c2dfd6f2a72`。

2026-12-01 02:12 JST 按用户要求恢复第二份窗口 8。原窗口无可恢复的窗口内检查点，新尝试从该窗口起点执行。原科学检出 `6e0cb2b31548d22130f10d883075d9d0962431d2`、实际输入、原生环境、共享锁和任务命令通过一致性核对。恢复适配器提交 `78e899f4a20292b34c872bb933fdc7cce5d016c2` 独立于科学检出。原中断尝试、旧 Job 与外层启动记录同卷移入 `output/ode-proxy-cal2-w8-interrupted-originals-01`，`preserved.json` SHA-256 为 `497a2d2b5aef59ab0b4606b9b4c71b4a4c98b8a581f6850ae74f91fa5c340f94`。其中旧 Job 观察日志 3,708,156,152 字节，SHA-256 `ce9b9471a01664b16071ec64a1d9c3fd85117fab3c8357088f5f5aa630f0dc44`。恢复后再核对 85 条已封口校准和预测终态，哈希一致。原生恢复回执 `output/ode-proxy-w32-recovery-01/calibration-2-w8-native-resume-20261201-01.json` 的 SHA-256 为 `ee54b328e1f90b2cbdbca7527b6d68c2b4ee8fa563671bff96c050d952b96640`。最长预算、性能剖析和收尾控制器已恢复等待，仍按原资格门槛接续。正式留出采样为 0。

02:51 JST，第二份窗口 8 的恢复尝试已越过原中断位置。逐组比较原始日志全部 578 组完整记录，涉及 46,341 次细化评估。忽略逐波耗时后，全部 578 组一致，另已写入 27 组新记录。原生 Job 当时有 5 个活动进程。回执 `output/ode-proxy-w32-recovery-01/calibration-2-w8-pause-prefix-crossing-20261201-01.json` 的 SHA-256 为 `bf87b5fd20db64ad757e1a320d0a82221da88aad96ba59c17d78641ee78ba3cb`。完整轨迹与接受事件等待独立审计。正式留出采样为 0。

2026-12-01 06:33 JST，CPU/MALA 第二份开发校准的窗口 8 恢复尝试封口。四链各 1,536 步，独立 SciPy DOP853 审计的接受事件和拒绝自环均零失配，最大归一化误差 0.0253543。同实际输入的顺序基线和窗口各保留 8 次拒绝，直接比较接受事件零失配，坐标最大绝对差 5.3834e-10。恢复尝试 worker 墙钟 15,606.050 秒，顺序基线 2,428.226 秒，该配对耗时比 6.43。中断尝试的 worker 墙钟及独立审计成本仍为未知。已核验 16 项终态资产，封口回执 `output/ode-proxy-w32-recovery-01/calibration-2-w8-resumed-closed-20261201-01.json` 的 SHA-256 为 `6bdc5f3c041fd08adff7cd7be07c1ce8acfac747d7c762f7946e1f0a47e82ec0`。

同一原生 Job 接续窗口 16。06:33 JST 对账为完整校准 75/960 完成、1 活跃、884 未启动，预测 11/144 完成、133 未启动。窗口 16 启动回执 `output/ode-proxy-w32-recovery-01/calibration-2-w16-native-start-20261201-01.json` 的 SHA-256 为 `65450f582dc126cc9c95441eda41b094a6fa8e641f53df2dab87deaa3a18ba88`。06:37 JST 原生 Job 有 5 个活动进程，窗口 worker 的 CPU 时间仍在增长。资格验证 576/880，正式留出调用 0。

2026-12-01 11:35 JST，CPU/MALA 第二份开发校准的窗口 16 封口。工作进程 11:33:32 JST 正常退出，退出码 0。四链各 1,536 步，独立 SciPy DOP853 审计的接受事件和拒绝自环均零失配，最大归一化误差 0.0320726。同实际输入的顺序基线和窗口各保留 8 次拒绝，接受事件直接比较零失配，坐标最大绝对差 4.9666e-10。窗口 worker 墙钟 18,000.942 秒，顺序基线 2,428.226 秒，该配对耗时比 7.41。无回退，独立审计费用单列为未知。已逐件核验 16 项终态资产，封口回执 `output/ode-proxy-w32-recovery-01/calibration-2-w16-closed-20261201-01.json`，SHA-256 `be696206c703102f1bddbae03132e1ca24934e157d6d02732d5b5deca8e10e1a`。

原生 Job 接续相同输入的窗口 32。校准对账 `output/ode-proxy-w32-recovery-01/calibration-2-w32-native-start-20261201-02.json` 的 SHA-256 为 `a71548174a109ea2b1c8eb9fdb44d19e05f07399a9e9b77a965ad8919a782a44`。完整校准 76/960 完成、1 活跃、883 未启动，预测 11/144 完成、133 未启动。资格验证 576/880，正式留出采样为 0。

2026-12-01 17:56 JST，CPU/MALA 第二份开发校准的窗口 32 封口。工作进程 17:55:02 JST 正常退出，退出码 0。四链各 1,536 步，独立 SciPy DOP853 审计的接受事件与拒绝自环均零失配，最大归一化误差 0.0360879。窗口和同实际输入顺序基线各保留 8 次拒绝，直接比较接受事件零失配，坐标最大绝对差 5.7838e-10。窗口 worker 墙钟 22,784.904 秒，顺序基线 2,428.226 秒，该配对耗时比 9.38。无回退，独立审计费用单列为未知。已逐件核验 16 项终态资产。回执 `output/ode-proxy-w32-recovery-01/calibration-2-w32-closed-20261201-01.json` 的 SHA-256 为 `65c6dd765f49ddd2215482bc764f6221a7ecdd88678a26902f17071e1bf4ece6`。

同一原生 Job 接续相同输入的窗口 64。校准对账 `output/ode-proxy-w32-recovery-01/calibration-2-w64-native-start-20261201-01.json` 的 SHA-256 为 `58b38bcc4aff1a947c96ab16c043270597d8622bbcb5473b7b88ac21e610fd45`。完整校准 77/960 完成、1 活跃、882 未启动，预测 11/144 完成、133 未启动。资格验证 576/880，正式留出采样为 0。

2026-12-01 20:18 JST，核对 CPU/MALA 前两份开发输入的基线前预测与已封口实测。两份预测均绑定同一已存拟合和各自实际随机数组，预测及预测终态写盘时间均早于对应基线启动。两份预览都选择顺序执行，五个窗口的预测均低于顺序基线。第一份五个窗口和第二份四个已封口窗口，共九个配对的实测速度比也均低于 1。第二份窗口 64 的实测继续留空。两份完整短探测与基线的已知 worker 墙钟分别为 4,048.472 和 4,083.347 秒，独立审计与原中断尝试费用另列为未知。逐窗口预测、实测、接受事件与证据哈希记录于 `output/ode-proxy-w32-recovery-01/cpu-mala-first-two-prediction-reconciliation-01.json`，SHA-256 `ad97b28b3f35f998089f085c501cd28c349a75c06954440f4910aa5564fed0ac`。只有两份开发输入可供这次核对，每个配置的九份完整开发输入校准仍待完成。新增采样和正式留出调用均为 0。

2026-12-01 21:43 JST，按用户请求暂停第二份 CPU/MALA 常规 ODE 校准的窗口 64。旧原生 Job 终态活跃进程数为 0，退出码 `0xE029`，窗口未封口。暂停回执 `output/prospective-native-user-stop-20261201-214340/native-stop-verification.json` 的 SHA-256 为 `a7166561f464defdc14e81aea9448c334beea00a8ad4cbf297f4b46897d6d843`。原部分结果、完整进程观察记录和等待链回执保存在 `output/ode-proxy-cal2-w64-interrupted-originals-01`。保全清单的 SHA-256 为 `1e90b8c3f351a5e593fb3af6c7b4bff05bb49b1f80d0e3ac59d3b6b2e5c6b02f`。旧窗口的 worker 墙钟未定，外层 Job 的观测费用单列。

23:58 JST，使用冻结源码 `6e0cb2b31548d22130f10d883075d9d0962431d2`、既有环境和同一实际数组从窗口 64 起点恢复。恢复适配器提交为 `a57f0762d6c3b4281bb0a3b754e64f0036ef7225`。23:59 JST 原生观察确认旧 Job 已销毁，新 Job `Local\ParallelBayes-f820e14ef1ad4a9fb3da1fe01b5dea77` 拥有窗口 64 的工作进程，新旧尝试的输入绑定及命令一致。77 份完整校准与 11 份预测的终态文件哈希未变，既有 576 项主资格结果沿用，正式留出采样为 0。恢复回执 `output/ode-proxy-w32-recovery-01/calibration-2-w64-native-resume-01.json` 的 SHA-256 为 `b9040b6d23cbe1e534877e3146a2881acdb02e0a1aa77d860e0dae21cf05c7f1`。后续长任务、性能剖面与诊断收尾保持原顺序等待。

2026-12-02 08:12 JST，第二份常规 ODE CPU/MALA 校准的窗口 64 封口。独立 SciPy DOP853 核验覆盖四链各 1,536 步，接受事件及拒绝自环均零失配，保留 8 次拒绝。同实际输入的顺序基线与窗口接受事件一致，坐标最大绝对差 6.5813e-10。窗口 worker 墙钟 29,497.988 秒，约为顺序基线 2,428.226 秒的 12.15 倍。该输入五个窗口的配对耗时比为 4.56、6.43、7.41、9.38、12.15。中断的窗口尝试及独立审计费用继续标为未定。五窗口封口回执 `output/ode-proxy-w32-recovery-01/calibration-2-w64-closed-20261203-01.json` 的 SHA-256 为 `fd077e16d371600a07b264074156b6d823175d8902e6633c8b42ca5d5acc938e`。

同一 Job 继而启动第 3 份预测。08:29 JST，Job 以 `0x40010004` 退出，原因未核实；该预测未封口。21:05 JST 按用户暂停请求核对真实进程，旧 Job 已不存在，后续控制器均已退出。核验回执 `output/prospective-native-user-stop-20261202-210518/native-stop-verification.json` 的 SHA-256 为 `a5f189f25a8e60825a4376ad2a00b8623a51dd0e4d68e2681881cab051bf2479`。

2026-12-03 00:16 JST，从第 3 份预测起点使用同一实际输入恢复。科学源码仍为 `6e0cb2b31548d22130f10d883075d9d0962431d2`，恢复适配器提交 `639d2b993f1cdae0d83df786fb9b3c9065cfd729`。中断尝试及原 Job 日志保全于 `output/ode-proxy-cal3-prediction-interrupted-originals-01`，保全清单 SHA-256 为 `cb0a83372bda910620e22770641ff5cdc2f8c8a3d3b335237063fd951a82648d`。首次启动被原阶段失败回执拦住，派发数为 0，拒绝原件和旧回执另存 `output/ode-proxy-cal3-prediction-prelaunch-refusal-01`，保全清单 SHA-256 为 `2c4a842a99a14202ee2b2537d04b3cd24de9c705c4df7c2e05e77a0df2e38f42`。复核后新 Job `Local\ParallelBayes-038cedf4389643fb92af1e283552f3d2` 使用同一命令、冻结输入与共享锁，封口 89 项校准和预测结果哈希未变。原生恢复回执 `output/ode-proxy-w32-recovery-01/calibration-3-prediction-native-resume-01.json` 的 SHA-256 为 `1cb845563fed54316ddc892b34747a44023cc3e6fbcdd12ad1a59896830aa867`。主资格验证 576/880，完整 ODE 校准 78/960，预测 11/144。后续控制器已恢复等待。正式留出调用为 0。

2026-12-03 补查 12 月 2 日中断的 Windows System 日志。User32 事件 1074 在 08:29:04.0009 JST 记录 `MoUsoCoreWorker.exe` 请求计划重启，原因码 `0x80020010`。原生 Job 约 0.73 秒后退出，随后系统关机并在 08:29:39.500 JST 启动。现有记录未确认触发该请求的具体更新包。冻结 Python 当前报告 Windows 构建 26300，最初预检为 26200。前后两次内核启动事件均报告 26100.9974，现有证据无法确定用户态构建号何时变化。RTX 5080 的 NVIDIA 驱动 616.56 与首轮预检一致。分析计时时保留该环境观测。可回传回执 `output/ode-proxy-cal3-prediction-interruption-system-evidence-01/shareable-receipt.json` 的 SHA-256 为 `8f0bf8c222a89c16d615e67dcd32089d7a4b0b4280f26ff65e81cffe770e7c03`。

2026-12-03 00:47 JST，第 3 份常规 ODE CPU/MALA 校准的基线前预测通过并封口。恢复前后原中断日志的 344 条完整求解记录数值字段一致，顺序和窗口 8 短探测文件哈希均一致。前缀核验 `output/ode-proxy-w32-recovery-01/calibration-3-prediction-complete-interrupted-prefix-01.json` 的 SHA-256 为 `2a012a30962d6ce3e25ec1a1fd6ad9c3c9b978143149223d0f7c5bb1846a45cf`。新预测 worker 墙钟为 1,840.597 秒，旧中断尝试时间未定。策略在同实际输入的顺序基线启动前选择顺序执行，五个窗口的预测速度比为 0.210、0.171、0.138、0.111、0.089，实测配对仍待执行。预测终态和第 3 份基线意图均绑定原输入。原生 Job 已接续第 3 份顺序基线，观察到两个同命令的受管 Python 进程。封口回执 `output/ode-proxy-w32-recovery-01/calibration-3-prediction-closed-20261203-01.json` 的 SHA-256 为 `acb3e026467e61ce68808c667e6b17ae64f079a9f58b6ba9b41a65f7e46059b6`。主资格验证 576/880，完整 ODE 校准 78/960 完成、1 活跃、881 未启动，预测 12/144 完成。正式留出采样为 0。

2026-12-03 补齐前两份开发输入的预测与实测对账，并加入第 3 份已封口的基线前预测。三份预测均选择顺序执行。前两份各五个窗口共十个同输入配对，实测窗口速度比为 0.0823–0.2245，各输入内五个窗口的预测排序与实测排序一致。十个配对来自两份实际输入。第 3 份顺序基线仍处于原生执行状态，实测比和费用留空。每个配置九份开发输入的校准仍待完成。新回执 `output/ode-proxy-w32-recovery-01/cpu-mala-first-three-prediction-reconciliation-01.json` 的 SHA-256 为 `63770f10307bd8e6b9ed59e31985d76bf70b92deb661852fd95558cb8b51e84b`。新增采样和正式留出采样均为 0。

2026-12-03 01:30 JST，第 3 份常规 ODE CPU/MALA 顺序基线完成。独立 SciPy DOP853 审计核对四链各 1,536 步，接受事件和拒绝自环零失配，保留 17 次拒绝，最大归一化误差 0.003464。只读逐件复核 13 个终态资产，R 往返二进制同哈希，八个路径坐标与 `iteration × chain × variable = 1024 × 4 × 10` 中相应坐标逐值一致。基线 worker 墙钟 2,458.480 秒，先行预测 1,840.597 秒，另计独立审计的墙钟未定。基线回执 `output/ode-proxy-w32-recovery-01/calibration-3-sequential-readonly-closure-01.json` 的 SHA-256 为 `ad49f10931dcc751faa8d0aa5d1ffce4f0eb51c41c2e02687e581e3481e58e46`。同一原生 Job 接续使用原实际数组的窗口 4，实机回执 `calibration-3-w4-native-start-proof-20261203-01.json` 的 SHA-256 为 `d8c9b44d5e4fdf0b9fe750cc348d2a95c0be80c87a2c083c5c2a9f14d7ddcd2a`。完整 ODE 校准 79/960 完成、1 活跃、880 未启动，预测 12/144，主资格验证 576/880。正式留出采样为 0。

2026-12-03 02:00 JST，第 3 份常规 ODE CPU/MALA 窗口 4 在原生 Job 中完成短探测，进入四链各 1,536 步的完整轨迹。顺序、窗口 8 和窗口 32 三份短探测数组的文件哈希，与此前该输入的基线前预测保存件逐一一致。决策文件绑定相同拟合与冻结实际输入，记录策略建议顺序执行，本次按预定校准臂实际跑窗口 4。完整轨迹费用仍未定。首次完整阶段回执 `output/ode-proxy-w32-recovery-01/calibration-3-w4-full-trajectory-start-01.json` 的 SHA-256 为 `8aa70b2db0820da55bab15c53579db553451ef154f77f154ffca1cfe690f62a9`。正式留出采样为 0。

2026-12-03 04:41 JST，第 3 份常规 ODE CPU/MALA 窗口 4 封口。工作进程 04:39 JST 以 0 正常退出；独立 SciPy DOP853 审计覆盖四链各 1,536 步，接受事件及拒绝自环零失配，保留 17 次拒绝。与同实际输入顺序基线直接比较，接受事件零失配、最大绝对坐标差 8.4377e-15。只读复核 16 个终态资产，R 往返和 `1024 × 4 × 10` 数组次序一致。窗口 worker 墙钟 11,356.326 秒，为顺序基线 2,458.480 秒的 4.62 倍，无回退。额外独立审计费用未定。封口回执 `output/ode-proxy-w32-recovery-01/calibration-3-w4-readonly-closure-01.json` 的 SHA-256 为 `3076e24898c51c90390828140d1b0382e8a961ab88e1f5e7995387cacd628e91`。同一原生 Job 以相同冻结输入接续窗口 8，回执 `calibration-3-w8-native-start-proof-20261203-01.json` 的 SHA-256 为 `e5a756ee85f0e5ec21ea67848b4791e2452e50f3b85ffd58295cf16460b65aad`。完整 ODE 校准 80/960 完成、1 活跃、879 未启动，预测 12/144，主资格验证 576/880。正式留出采样为 0。

2026-12-03，将封口的第 3 份基线与窗口 4 按同一实际输入加入预测对账。预先预测的窗口 4 速度比为 0.2097，实测工作进程速度比为 0.2165。该输入的基线前短探测与顺序基线合计已知 worker 墙钟 4,299.077 秒，另计独立审计和原中断费用未定。已知 11 个窗口配对来自三份独立开发输入，前两份各五个窗口全部封口。对账 `output/ode-proxy-w32-recovery-01/cpu-mala-first-three-prediction-reconciliation-02.json` 的 SHA-256 为 `c7cdd16ae48e60624b3902098016960238b5e5320cfe34fa1f997c6e53d93407`。

05:11 JST，第 3 份 CPU/MALA 窗口 8 完成短探测并进入完整轨迹，原生 Job 中实际调用为 quasi-DEER、四链各 1,536 步、窗口 8、原迭代预算。三份短探测数组与同输入原基线前预测保存件逐件同哈希。决策仍给出顺序建议，窗口 8 是预定实测对照。完整阶段回执 `output/ode-proxy-w32-recovery-01/calibration-3-w8-full-trajectory-start-01.json` 的 SHA-256 为 `01ee0671be87e734b8fcb9f37babab195f16233d31f4a0cd894f58326c51722b`。该窗口尚未封口，正式留出采样为 0。

2026-12-03 09:10 JST，第 3 份常规 ODE CPU/MALA 窗口 8 封口。工作进程 09:08 JST 以 0 正常退出。独立 SciPy DOP853 审计覆盖四链各 1,536 步，接受事件及拒绝自环零失配，保留 17 次拒绝。同输入顺序基线直接比较接受事件零失配，最大绝对坐标差 3.6752e-10。R 往返与 `1024 × 4 × 10` 数组次序核验通过。窗口 worker 墙钟 16,029.040 秒，为顺序基线 2,458.480 秒的 6.52 倍。独立审计的额外费用仍未定。封口回执 `output/ode-proxy-w32-recovery-01/calibration-3-w8-readonly-closure-01.json` 的 SHA-256 为 `870ca22fd15630d728e7baf4ebc29a653607c6e54252b9179eed5b1f9681b7bd`。同一原生 Job 接续窗口 16，使用原冻结实际输入。接续回执 `calibration-3-w16-native-start-proof-20261203-01.json` 的 SHA-256 为 `7379a49dfab5e77211582056bcf5ad98254cbb765789c05643d01a6a1bff3639`。完整 ODE 校准 81/960 完成、1 活跃、878 未启动，预测 12/144，主资格验证 576/880。正式留出采样为 0。

2026-12-03 09:40 JST，第 3 份常规 ODE CPU/MALA 窗口 16 完成短探测并启动完整原生轨迹，四链各 1,536 步，迭代上限 2,048。顺序、窗口 8 和窗口 32 的三个短探测数组，与同实际输入的原基线前预测保存件逐件同哈希。决策仍建议顺序执行，窗口 16 是预定实测校准臂。实际输入、拟合和前缀回执 `output/ode-proxy-w32-recovery-01/calibration-3-w16-full-trajectory-start-01.json` 的 SHA-256 为 `2db8b6a4ee1655aa9d802fb50bb089521c48f61c2533c2350e7a2c0ce17e1095`。窗口尚未封口，正式留出采样为 0。

2026-12-03 14:38 JST，第 3 份常规 ODE CPU/MALA 窗口 16 封口。工作进程 14:36:16 JST 以 0 退出，独立 SciPy DOP853 审计随后完成。四链各 1,536 步的接受事件和拒绝自环均零失配，保留 17 次拒绝，最大归一化误差 0.0502763。同输入顺序基线直接比较接受事件零失配，坐标最大绝对差 7.6536e-10。只读复核 16 个终态资产，R 往返和 `1024 × 4 × 10` 数组次序一致。窗口 worker 墙钟 19,560.519 秒，为顺序基线 2,458.480 秒的 7.96 倍。该窗口无回退。独立审计费用仍未定。封口回执 `output/ode-proxy-w32-recovery-01/calibration-3-w16-readonly-closure-01.json` 的 SHA-256 为 `2ffe7bca104d7a053d9f4909ae04842738c487c9d855ef0361c4d11fc6759e4a`。

同一原生 Job 使用原冻结输入接续窗口 32。已核对两个同命令 Python 进程均属于该 Job。接续回执 `output/ode-proxy-w32-recovery-01/calibration-3-w32-native-start-proof-20261203-01.json` 的 SHA-256 为 `13df9c64c4dfa6ef6ceff38b4e760365013f5883069c6e8ff91d0d23d15017af`。完整 ODE 校准 82/960 完成、1 活跃、877 未启动，预测 12/144 完成，主资格验证 576/880。正式留出采样为 0。

2026-12-03 15:08 JST，第 3 份常规 ODE CPU/MALA 窗口 32 完成短探测，在同一原生 Job 内进入四链各 1,536 步的完整轨迹，迭代上限为 2,048。三个短探测数组与该输入原基线前预测保存件逐件同哈希。策略建议仍为顺序执行，窗口 32 是预定校准臂。完整轨迹入口回执 `output/ode-proxy-w32-recovery-01/calibration-3-w32-full-trajectory-start-01.json` 的 SHA-256 为 `db2fb4ef3682595ef3b577f30a2bd74de00b50d8d05d091cea2ffd45a00117ef`。窗口尚未封口，正式留出采样为 0。

同输入预测对账已纳入第 3 份的窗口 8 和 16。按顺序基线除以窗口的 worker 墙钟，两个窗口的实测速度比分别为 0.1534 和 0.1257，基线前预测分别为 0.1709 和 0.1383。当前 13 个窗口配对来自三份开发输入，前两份各五个窗口全部封口。第 3 份窗口 32 和 64 的完成时间仍未定。对账 `output/ode-proxy-w32-recovery-01/cpu-mala-first-three-prediction-reconciliation-03.json` 的 SHA-256 为 `61612abbae4935d37c9189328c723434313090b18243ca6c67a84d2597cd0646`。

窗口 32 完整轨迹执行期间，从原生 Job 观察日志保全 128 个连续样本，并复核已记录的求解日志前缀和决策文件哈希。进程集合的轮询 RSS 峰值为 947,945,472 字节，D 卷当时可用 1,308,635,410,432 字节。Job 内核提交量的高水位覆盖该 Job 的全部既往任务。此窗口在 CPU 上执行，CUDA 显存留空。回执 `output/ode-proxy-w32-recovery-01/calibration-3-w32-full-resource-01/receipt.json` 的 SHA-256 为 `be274a1f8c32a493e9b4c02acb1fe2968f89e1b14188343cbd711d27e55760a0`。

2026-12-03 21:38 JST，第 3 份常规 ODE CPU/MALA 窗口 32 封口。工作进程 21:36:36 JST 以 0 退出，独立 SciPy DOP853 审计随后完成。四链各 1,536 步的接受事件和拒绝自环均零失配，保留 17 次拒绝，最大归一化误差 0.0363873。同实际输入的顺序基线对照接受事件零失配，坐标最大绝对差 6.0342e-10。已核验 16 个终态资产，R 往返与 `1024 × 4 × 10` 次序一致。窗口 worker 墙钟 25,112.571 秒，是顺序基线的 10.21 倍，无回退。独立审计费用仍未定。封口回执 `output/ode-proxy-w32-recovery-01/calibration-3-w32-readonly-closure-01.json` 的 SHA-256 为 `3cc08473c2ca7d336221fd55859b764c533027ce6ff4a06047631c9a2e09b7a9`。

同一原生 Job 接续相同冻结输入的窗口 64，核实两个同命令 Python 进程均属于该 Job。接续回执 `output/ode-proxy-w32-recovery-01/calibration-3-w64-native-start-proof-20261203-01.json` 的 SHA-256 为 `1ecd3aa617ae24df7d7ade702994cc9c9bde9d436296ad57decc17206506a4ca`。完整 ODE 校准 83/960 完成、1 活跃、876 未启动，预测 12/144 完成，主资格验证 576/880，正式留出采样为 0。

第 3 份输入窗口 32 的预先预测速度比为 0.1111，同输入实测为 0.09790。现有 14 个窗口配对来自三份开发输入，其中两份已封口全部五个窗口。第 3 份窗口 64 的实测仍留空。对账 `output/ode-proxy-w32-recovery-01/cpu-mala-first-three-prediction-reconciliation-04.json` 的 SHA-256 为 `8004a62face8b2b207424622208269ca9ded6130302d6234068a6796b506646f`。

2026-12-03 22:14 JST，第 3 份常规 ODE CPU/MALA 窗口 64 完成短探测，同一原生 Job 开始四链各 1,536 步的完整轨迹，迭代上限 2,048。三个短探测数组与该输入基线前预测保存件逐件同哈希。策略仍建议顺序执行，窗口 64 是预定校准臂。完整轨迹入口回执 `output/ode-proxy-w32-recovery-01/calibration-3-w64-full-trajectory-start-01.json` SHA-256 为 `ece2a73689fe845d49ae95ab8d379b3bf05680f951018e9fca999c4c75aa0676`。保全 128 条同一 Job 连续资源观测，进程集合的采样 RSS 峰值为 615,358,464 字节，D 卷当时可用 1,308,058,566,656 字节。资源回执 `output/ode-proxy-w32-recovery-01/calibration-3-w64-full-resource-01/receipt.json` SHA-256 为 `976005da66330cf214e5aeeaade0b2fa062795ec1e80e7b4eaa6eeaa0d999709`。窗口尚未封口，正式留出采样为 0。

2026-12-04 06:38 JST，第 3 份常规 ODE CPU/MALA 窗口 64 封口，至此该输入的顺序基线和五个窗口全部完成。工作进程 06:37:07 JST 以 0 退出，独立 SciPy DOP853 审计随后完成。四链各 1,536 步的接受事件和拒绝自环均零失配，保留 17 次拒绝，最大归一化误差 0.0332484。同输入顺序基线直接比较接受事件零失配，坐标最大绝对差 7.8705e-10。已核验 16 个终态资产，R 往返及 `1024 × 4 × 10` 次序通过，无回退。窗口 worker 墙钟 32,314.371 秒，是同输入顺序基线的 13.14 倍。第 3 份实际输入的顺序与五窗口合计 106,831.307 秒，基线前预测另记 1,840.597 秒。独立审计和原中断尝试的 worker 成本仍未定。只读封口回执 `output/ode-proxy-w32-recovery-01/calibration-3-w64-readonly-closure-01.json` SHA-256 为 `3d457f4e0dddee1c14c1f1ab5b822d04f6988127477317515206b1e89d79aec1`。

第 3 份窗口 64 的预先预测速度比为 0.08914，实测为 0.07608。前三份不同开发输入各完成五个配对，共 15 个配对，实测速率比范围为 0.07608–0.22448。三个输入内五个窗口的排序分别与各自预先预测一致。该数量支持三份配对输入的描述，每个配置预定的九份开发输入校准仍待完成。对账 `output/ode-proxy-w32-recovery-01/cpu-mala-first-three-prediction-reconciliation-05.json` SHA-256 为 `8d5d606ffed54159abd8b557cfdca0ba4a06ff53605952a34a1b10929b74575c`。

同一原生 Job 已接续第 4 份基线前预测。已核实按预定开发输入身份生成保存的清单和实际数组，tape 与 probe 均和第 3 份不同，观察当时第 4 份顺序基线未启动。接续回执 `output/ode-proxy-w32-recovery-01/calibration-4-prediction-native-start-proof-20261204-01.json` SHA-256 为 `4d25922f8cea7e29dbc74ed062e4ec59e4b6fb4d79eff433f0d2af50f9991b71`。完整 ODE 校准 84/960 完成、876 未启动。预测 12/144 完成、1 活跃、131 未启动。主资格验证 576/880，正式留出采样为 0。

2026-12-04 07:07 JST，第 4 份常规 ODE CPU/MALA 的基线前预测封口，工作进程以 0 退出。逐件复核 8 个终态资产，实际 probe 和 tape 区别于前三份开发输入与三份拟合输入。策略选择顺序执行，预测窗口 4、8、16、32、64 的速度比分别为 0.2024、0.1689、0.1400、0.1152、0.09450。基线前预测 worker 墙钟 1,688.524 秒。确认决策和预测终态均先于同输入顺序基线的启动时间。原生 Job 已接续顺序基线。封口回执 `output/ode-proxy-w32-recovery-01/calibration-4-prediction-closed-20261204-01.json` 的 SHA-256 为 `4f661f4262c8c06b4eabcc8931a372e9f03022c12766327a3417b25a886bebd4`。完整 ODE 校准 84/960 完成、1 活跃、875 未启动。预测 13/144 完成。主资格验证 576/880，正式留出采样为 0。

2026-12-04 07:48 JST，第 4 份常规 ODE CPU/MALA 顺序基线封口。工作进程 07:46:52 JST 以 0 退出。独立 SciPy DOP853 核验四链各 1,536 步，接受事件和拒绝自环均零失配，保留 14 次拒绝，最大归一化误差 0.002883。R 往返和 `1024 × 4 × 10` 次序核验通过。基线 worker 墙钟 2,391.320 秒，基线前预测另记 1,688.524 秒，独立审计费用仍未定。保全 128 条资源观测，采样进程集合 RSS 峰值为 768,131,072 字节。资源回执 SHA-256 为 `b5ec37935fc880218f1bb862deff1d0965db3916855bcd6ae9e10a33d2132bb0`。封口回执 `output/ode-proxy-w32-recovery-01/calibration-4-sequential-readonly-closure-01.json` SHA-256 为 `a82d513757071ad7231245ad0422d3830b10aee55aca2c85b9dad20d0526f688`。

同一原生 Job 接续使用相同输入的第 4 份窗口 4。已核实两个同命令 Python 进程均属于该 Job。原生接续 `output/ode-proxy-w32-recovery-01/calibration-4-w4-native-start-proof-20261204-01.json` SHA-256 为 `36f7238ebb47484e2dd2cccfc88cd960e48f5e1a155a271f32762ecb3a22e679`。完整 ODE 校准 85/960 完成、1 活跃、874 未启动，基线前预测 13/144 完成，主资格验证 576/880，正式留出采样为 0。

2026-12-04 08:16 JST，第 4 份常规 ODE CPU/MALA 窗口 4 进入完整轨迹，三个短探测数组与对应基线前预测保存件逐件同哈希。实际执行四链各 1,536 步的预定窗口 4，策略仍建议顺序。入口回执 SHA-256 为 `bb05b0d33b7935889e0cdff0ea4fbc1b278903431ecd0056f64f2f5e14201f97`。保存 128 条原生资源观测，采样进程集合 RSS 峰值 911,253,504 字节。资源回执 SHA-256 为 `2db1477c0ab622d6801460339bf1fb203c2bb438772153a2d19ecb2a50623e72`。

10:50 JST，第 4 份窗口 4 封口。工作进程 10:48:46 JST 以 0 退出，独立 SciPy DOP853 核验随后完成。四链各 1,536 步的接受事件和拒绝自环均零失配，保留 14 次拒绝，最大归一化误差 0.002883。同输入顺序基线对照接受事件零失配，最大绝对坐标差 8.2157e-15。逐件复核 16 个终态资产，R 往返和 `1024 × 4 × 10` 次序一致，无回退。窗口 worker 墙钟 10,811.615 秒，为顺序基线的 4.52 倍。实测速度比 0.2212，与预先预测 0.2024 同列保留。独立审计成本未定。封口回执 `output/ode-proxy-w32-recovery-01/calibration-4-w4-readonly-closure-01.json` SHA-256 为 `574e98a39c2197f13ad5762911b39009b1d0e244194109a5c428cae316e700bd`。

同一原生 Job 使用相同冻结输入接续窗口 8，接续回执 SHA-256 为 `bae117e0d479b0106001cdc8ceaed58667acf31d64ebb24a761cf7f7fee415c8`。完整 ODE 校准 86/960 完成、1 活跃、873 未启动，基线前预测 13/144，主资格验证 576/880，正式留出采样为 0。

2026-12-04 11:18 JST，第 4 份常规 ODE CPU/MALA 窗口 8 完成短探测并进入四链各 1,536 步的完整轨迹。三个短探测数组与对应基线前预测保存件逐件同哈希。策略建议顺序执行，窗口 8 是预定实测臂。入口回执 SHA-256 为 `fc3905572d68eb3334e7fedd45ec62d0b7a70e30724bd663fd157f6e855e2b20`。保全 128 条资源观测，采样进程集合 RSS 峰值为 905,814,016 字节。资源回执 SHA-256 为 `c18a2a53cbaef3f992aeb55c49180ba7434b5dbda10ba47734ec012290fd0773`。

15:07 JST，第 4 份窗口 8 封口，工作进程 15:05:31 JST 以 0 退出。独立 SciPy DOP853 审计覆盖四链各 1,536 步，接受事件和拒绝自环均零失配，保留 14 次拒绝，最大归一化误差 0.007395。与同输入顺序基线直接比较接受事件零失配，坐标最大绝对差 1.5087e-10。已核验 16 个终态资产，R 往返和 `1024 × 4 × 10` 次序通过。窗口 worker 墙钟为 15,300.780 秒，约为基线的 6.40 倍，实测速度比 0.1563，预先预测为 0.1689。无回退，独立审计费用未定。封口回执 `output/ode-proxy-w32-recovery-01/calibration-4-w8-readonly-closure-01.json` SHA-256 为 `b573c7d3dffa5395dc5e28547ae0a268d421a9c69488e5d793f06dce6e4262bd`。

同一原生 Job 接续相同冻结输入的窗口 16。两个同命令的原生 Python 进程均属于该 Job。接续回执 SHA-256 为 `1bd6d1ab9ac239b256ed3a6f72e6b95926704c296b4dd3b376d9baab62480a41`。完整 ODE 校准 87/960 完成、1 活跃、872 未启动，基线前预测 13/144 完成，主资格验证 576/880，正式留出采样为 0。

2026-12-04 15:35 JST，第 4 份常规 ODE CPU/MALA 窗口 16 完成短探测并进入完整轨迹，四链各 1,536 步。三个短探测数组与该输入基线前预测保存件逐件同哈希。策略建议顺序执行，窗口 16 是预定实测臂。入口回执 SHA-256 为 `0eba781ae5008e3c7bab1a4dd4dc76c91093ff0d2701e0f54309c577e23d30f7`。已保全 128 条原生资源观测，进程集合的采样 RSS 峰值 907,751,424 字节。资源回执 SHA-256 为 `7e4984bd8e8f5f9024ed0de414ca9709be46c58bb8b83d9e917b7f542fe6d274`。

20:13 JST，第 4 份窗口 16 封口。工作进程 20:11:22 JST 以 0 退出，独立 SciPy DOP853 审计随后完成。四链各 1,536 步的接受事件和拒绝自环均零失配，保留 14 次拒绝，最大归一化误差 0.03165。同输入顺序基线对照接受事件零失配，坐标最大绝对差 5.9867e-10。逐件复核 16 个终态资产，R 往返和 `1024 × 4 × 10` 次序核验通过。窗口 worker 墙钟 18,247.287 秒，为顺序基线的 7.63 倍。实测速度比 0.1311，预先预测为 0.1400。无回退，独立审计费用未定。封口回执 `output/ode-proxy-w32-recovery-01/calibration-4-w16-readonly-closure-01.json` SHA-256 为 `e9e92b4f96b5181e254a70208da4298cdcba6141bcf3b7a64936639c63e74c24`。

同一原生 Job 使用相同冻结输入接续窗口 32。接续回执 SHA-256 为 `dc33409a5a651d3dd422e1f7fad301b68a869dca4984f54d6b48438f13a8c509`。完整 ODE 校准 88/960 完成、1 活跃、871 未启动，基线前预测 13/144 完成，主资格验证 576/880，正式留出采样为 0。

2026-12-04 20:41 JST，第 4 份常规 ODE CPU/MALA 窗口 32 在同一原生 Job 中完成短探测并进入完整轨迹，四链各 1,536 步，迭代上限 2,048。三个短探测数组与该输入基线前预测保存件逐件同哈希。策略建议顺序执行，窗口 32 是预定实测臂。轨迹入口回执 `output/ode-proxy-w32-recovery-01/calibration-4-w32-full-trajectory-start-01.json` SHA-256 为 `9a0f1c2ec565be9210185e66575d10bf9e433dadff81aeb9797b77b3cbd7cfa3`。保全 128 条原生资源观测，进程集合的轮询 RSS 峰值为 907,444,224 字节，D 卷当时可用 1,306,193,526,784 字节。资源回执 `output/ode-proxy-w32-recovery-01/calibration-4-w32-full-resource-01/receipt.json` SHA-256 为 `33aed94be3a194e6240535a45d1cf4b69963ed654295bf4f9193795a6233070a`。窗口尚未封口，正式留出采样为 0。

2026-12-05 03:18 JST，第 4 份常规 ODE CPU/MALA 窗口 32 封口。工作进程 03:16:54 JST 以 0 退出，独立 SciPy DOP853 审计随后完成。四链各 1,536 步的接受事件和拒绝自环均零失配，保留 14 次拒绝，最大归一化误差 0.02689。与同输入顺序基线直接比较接受事件零失配，坐标最大绝对差 5.6828e-10。已核验 16 个终态资产，R 往返和 `1024 × 4 × 10` 次序通过。窗口 worker 墙钟 25,429.416 秒，为顺序基线的 10.63 倍，实测速度比 0.09404，预先预测为 0.1152。无回退，独立审计费用未定。封口回执 `output/ode-proxy-w32-recovery-01/calibration-4-w32-readonly-closure-01.json` SHA-256 为 `3426051e65dc1e85198da8a774132c0003b94ccc4830209b5f4a616dab969719`。

同一原生 Job 使用相同冻结输入接续窗口 64。已核实两个同命令 Python 进程均由原生 Job 管理。接续回执 `output/ode-proxy-w32-recovery-01/calibration-4-w64-native-start-proof-01.json` SHA-256 为 `fcd13abee5178b8815320109037dc66d2051a02256f2c17855f7c03f8afa4ce1`。完整 ODE 校准 89/960 完成、1 活跃、870 未启动，基线前预测 13/144 完成，主资格验证 576/880，正式留出采样为 0。

2026-12-05 03:52 JST，第 4 份常规 ODE CPU/MALA 窗口 64 在同一原生 Job 中完成短探测并进入四链各 1,536 步的完整轨迹，迭代上限为 2,048。三个短探测数组与该输入基线前预测保存件逐件同哈希。策略仍建议顺序执行，窗口 64 是预定实测臂。入口回执 `output/ode-proxy-w32-recovery-01/calibration-4-w64-full-trajectory-start-01.json` SHA-256 为 `d366e1e7b467d96cf291270c49dc33ef43112f949d8943b788be907e7c8f57be`。保全 128 条同一 Job 的原生资源观测，采样进程集合 RSS 峰值为 752,668,672 字节，D 卷当时可用 1,305,616,367,616 字节。资源回执 `output/ode-proxy-w32-recovery-01/calibration-4-w64-full-resource-01/receipt.json` SHA-256 为 `60a6ed0bdd55c090f320e30cf5c0bb3eee888c2f63db383f79fbbd5991d85fe6`。窗口尚未封口，正式留出采样为 0。

2026-12-05 11:47 JST，第 4 份常规 ODE CPU/MALA 窗口 64 工作进程退出码为 0。11:49 确认独立审计已封存，核对四链各 1,536 步完整路径、实际随机数组、14 个拒绝自环和 R 数组次序 `1024 × 4 × 10`。与同输入顺序基线的接受事件失配为 0，坐标最大绝对差为 `8.223e-10`。工作进程耗时 30,537.934 秒，为顺序基线的 12.770 倍。闭合回执 `output/ode-proxy-w32-recovery-01/calibration-4-w64-readonly-closure-01.json` 的 SHA-256 为 `ca5552fb390fd1db45594b53380e958e5a7b48438dcde768390e4b7ad46e05ca`。

前四份输入各有基线前预测、顺序基线和五个实测窗口。20 个配对的顺序耗时除以窗口耗时为 `0.07608–0.22448`。第 4 份输入窗口 64 的预测比值为 `0.09450`，实测为 `0.07831`，六条完整路径的工作进程耗时合计 102,718.353 秒。这些是开发校准的配对记录。汇总回执 `output/ode-proxy-w32-recovery-01/cpu-mala-first-four-prediction-reconciliation-01.json` 的 SHA-256 为 `ac1b6a498ca1fdf2a109131e6a8dc06893a631379ed34428f622456a4002d881`。

同一 Job 随后启动第 5 份计划输入的 `probe_only`，启动时无该输入的顺序基线登记。已核验第 5 份实际数组与第 4 份不同，两个工作进程均属于原生 Job。接续回执 `output/ode-proxy-w32-recovery-01/calibration-5-prediction-native-start-proof-01.json` 的 SHA-256 为 `d6b946aebf84423ad1de1befbf0967321780173530c2a2f15c48e499eb4ef746`。开发校准完整路径已封存 90/960，短预测已封存 13/144，1 份运行中。主资格台账保持 576/880 已完成，正式留出采样为 0。

2026-12-05 12:18 JST，第 5 份常规 ODE CPU/MALA 预测完成，工作进程墙钟 1,755.610 秒。核验八份终态资产。独立实际输入清单 SHA-256 为 `ae2d884d230ea0329e8199ffdbf52f0a332b329964785ef2632fd40e5675f68f`，与三个拟合输入和前四份校准的 tape/probe 均不同。顺序、窗口 8 和窗口 32 的短探测完成。五个单轮微探测均触及原迭代上限，状态和已付费用保留。策略选择顺序执行，窗口 4、8、16、32、64 的预测速度比分别为 `0.19916、0.16603、0.13847、0.11632、0.09652`。预测决策和终态均先于同输入顺序基线登记。封口回执 `output/ode-proxy-w32-recovery-01/calibration-5-prediction-closed-20261205-01.json` 的 SHA-256 为 `c5d6955058d701e34838e9fed8e43caaa138a471bbd0936516c806a3c3792d0e`。

12:19 JST，已在同一原生 Job 核实第 5 份顺序基线进入四链各 1,536 步的完整轨迹。开发校准完整路径 90/960 完成、1 活跃、869 未启动，基线前预测 14/144 完成、130 未启动。主资格台账 576/880 已完成，正式留出采样为 0。

第 5 份基线运行时保全了 128 条原生 Job 资源记录。更正后的回执为 `output/ode-proxy-w32-recovery-01/calibration-5-sequential-full-resource-02/receipt.json`，SHA-256 为 `c6f726e8f5e130b16c7f7a639048087492481f81b415983c94d94ea224bd945b`。其轮询进程集合 RSS 峰值为 766,865,408 字节，D 卷可用 1,304,912,793,600 字节。原回执对首条求解记录的字节长度取错变量，已原样保全于 `calibration-5-sequential-full-resource-01/receipt.json`，SHA-256 为 `1e8e542295fc32b68a9fa0596a4987260fd5eb397f200660a54602c485d552f8`。两份回执均绑定实际 Job，原求解日志未修改。

2026-12-05 12:59 JST，第 5 份顺序基线工作进程以 0 退出。13:01 独立 SciPy DOP853 路径审计完成。四链各 1,536 步，21 次拒绝均保留原状态，接受事件和拒绝自环失配均为 0。最大归一化误差为 `0.004027`，核对 13 份终态资产及 R 往返，数组次序为 `1024 × 4 × 10`。工作进程墙钟 2,443.104 秒，附加独立审计费用仍未定。回执 `output/ode-proxy-w32-recovery-01/calibration-5-sequential-readonly-closure-01.json` 的 SHA-256 为 `c58133a5393734c71968c8cc88299e584918e2849a1d8cb046735d438882f83b`。

同一原生 Job 已接续第 5 份窗口 4。输入文件及实际数组哈希与顺序基线一致，拟合哈希与基线前预测一致。观察脚本首次误读第 4 份回执，保存拒绝后以正确回执完成核对。拒绝记录 `calibration-5-w4-handoff-observer-refusal-01.json` 的 SHA-256 为 `d276b560655bfd347815ae26b2f427764bc0b808ffe2eb0112b44e202576ba5a`。接续回执 `calibration-5-w4-native-start-proof-01.json` 的 SHA-256 为 `8c36a1ca5f5a99cefe424f199c3a81ff67bda0740a8313b67d6649b889f6f9c8`。13:02 观察到短探测正在计算。完整校准 91/960 封存、1 活跃、868 未启动。基线前预测 14/144 封存。主资格保持 576/880，正式留出采样为 0。

2026-12-05 13:30 JST，第 5 份 CPU/MALA ODE 窗口 4 在同一原生 Job 完成短探测并进入完整轨迹。已读到第 9 次调用，四链各 1,536 步，`quasi_deer` 窗口 4、迭代上限 2,048。该窗口的三份短探测数组与第 5 份基线前预测保存件逐件同哈希。持久化策略仍建议顺序执行，本窗口按计划实测。入口回执 `output/ode-proxy-w32-recovery-01/calibration-5-w4-full-trajectory-start-01.json` SHA-256 为 `50edccd31b1ddff60bf6c2b7da6e5915c791b39f842ac8cbd621e09d7798d11a`，绑定原求解日志最初 1,644,970 字节。窗口尚未封口，主资格维持 576/880，正式留出采样为 0。

2026-12-05 16:25 JST，第 5 份窗口 4 工作进程以 0 退出。16:27 独立 SciPy DOP853 路径审计完成。四链各 1,536 步，21 次拒绝均保留自环，接受事件和拒绝自环失配均为 0。最大归一化误差为 `0.0040272`，核对 16 个终态资产及 R 数组次序 `1024 × 4 × 10`。同输入顺序基线的接受事件失配为 0，坐标最大绝对差为 `8.438e-15`。窗口工作进程墙钟 12,235.075 秒，为顺序基线的 5.008 倍。基线前预测的顺序与窗口耗时比为 `0.199160`，实测为 `0.199680`。附加独立审计费用仍未定。闭合回执 `output/ode-proxy-w32-recovery-01/calibration-5-w4-readonly-closure-01.json` 的 SHA-256 为 `db181153cd0d185114af924693a037396512d377ba5d171ef3745fb202b4746f`。

同一原生 Job 已接续第 5 份窗口 8。输入文件、实际数组及拟合哈希与窗口 4 一致。接续回执 `calibration-5-w8-native-start-proof-01.json` SHA-256 为 `796d4139327e31c0389708b8b8020585cb2fc41c7467f082e7007dde1157e288`。16:27 观察到短探测正在计算。完整校准 92/960 封存、1 活跃、867 未启动。基线前预测 14/144 封存，主资格保持 576/880，正式留出采样为 0。

2026-12-05 17:00 JST，第 5 份 CPU/MALA ODE 窗口 8 已进入同一原生 Job 的完整轨迹。已核对第 9 次调用，四链各 1,536 步，`quasi_deer` 窗口 8，迭代上限 2,048。三份短探测数组与基线前预测的保存件逐件同哈希。持久化策略仍建议顺序执行，窗口 8 按计划实测。入口回执 `output/ode-proxy-w32-recovery-01/calibration-5-w8-full-trajectory-start-01.json` 的 SHA-256 为 `1c0c451a4ed64ab10dc351d809798390f08ecdae6852b0efccde21846573ee82`，覆盖原求解日志最初 1,646,195 字节。窗口仍在运行，完整校准保持 92/960，正式留出采样为 0。

2026-12-05 18:54 JST 按用户请求暂停。原 Windows Job 终态活跃进程为 0，退出码为 `0xE029`。窗口 8 未封存，窗口 16 未启动。暂停回执 `D:/workspace/ParallelBayes/output/prospective-native-user-stop-20261205-185448/native-stop-verification.json` 的 SHA-256 为 `91db36f8d0496ad082468bca1a5179c5c0d0e17a9869a6a612bb19fe1bb487a0`。

2026-12-06 06:10 JST 按用户请求从第 5 份窗口 8 恢复。原尝试的 8 个文件、调度和收尾回执、完整原 Job 观察流均在同卷保全于 `output/ode-proxy-cal5-w8-interrupted-originals-01`。保全清单 SHA-256 为 `ada658ed079af671cd24bf0f40e6837efc02c4584151c6685c46247901d312e2`，4,674,031,762 字节原观察流 SHA-256 为 `7882e42f1777c75d5775fcbfece5142f1458006d14a18433d37735e7e4a25444`。中断点无可续接的轨迹检查点，新 Job 从头重算这一未封存项，沿用清单 SHA-256 `ae2d884d230ea0329e8199ffdbf52f0a332b329964785ef2632fd40e5675f68f` 绑定的实际数组。106 份已封存校准与预测终态全部复核一致，主资格仍为 576/880。原定后续和收尾协调器已恢复等待。新 Job 回执 `calibration-5-w8-resumed-native-start-proof-20261206-01.json` 的 SHA-256 为 `d2a162a25edb71efe44c87c4cd71a22ee1cc5add8bc8e267ae5c0112d96ab8fc`，正式留出采样为 0。

06:12 JST，主资格 576/880（65.45%），ODE 完整校准 92/960（9.58%），基线前预测 14/144（9.72%）。前四份同配置窗口 8 实测工作进程耗时 14,816–16,029 秒。以本份已完成窗口 4 的实际时间和前四份窗口间耗时比换算为 17,030–17,315 秒。两种估法仅用于本窗口的粗略等待时间。按目前两类 ODE 校准的封存平均耗时和全天串行运行机械外推，剩余校准约 2,247 小时，不含未执行的主资格、剖析、独立审计、停机及预算变化。估算回执 `calibration-5-w8-resume-estimate-20261206-01.json` 的 SHA-256 为 `7fbdb1a8bcdeb280fe096f1142c185ce1a0649cce686b1e8961904a65e424e91`。

2026-12-06 06:23 JST，按用户要求为当前第 5 份窗口 8 设置任务边界停点。原 Windows Job 仍运行，原控制器保有完成该窗口和独立审计的职责。窗口 16 的路径只含 `DISPATCH-HOLD.json`，无任务意图、工作目录或终态。用冻结执行函数实测，已有目录缺少终态时会在工作进程创建前明确退出。该退出届时按用户暂停分类。停点回执 `D:/workspace/ParallelBayes/output/prospective-ode-hold-after-cal5-w8-20261206-01/boundary-armed.json` 的 SHA-256 为 `9e6e35d88e4c177e260b3019b162643edd37b5fec1a14af7aa0af0efbb5c83a4`。只读观察已绑定外层原生进程和等待中的两个后续进程。尚未观察到窗口 8 封存。正式留出采样为 0。

资源修订提案仅保留常规与快动力学两种合成 ODE 的 CUDA/RWM、1,024 保留步。每种目标预先指定两份独立四链输入，每份固定执行顺序、窗口 8、窗口 32，共 12 条完整轨迹。每次保留完整独立路径审计、接受事件、自环、失败与成本。两种目标各先做第一份，共 6 条，取得实际成本后再评估第二份。提案将其余未执行的 ODE 组合、剩余 CPU/MALA 窗口、额外拟合和基线前预测列为延期。已有证据保留。每种目标 n=2，结果限逐输入技术比较。原五窗口同时 90% 规则至少需九个可交换的完整输入向量。缩减提案需要独立版本和资格入口，原资格范围及正式留出仍待放行。

同预算常规 CPU/RWM 前两份的三臂已知耗时换算为首批 6 条约 6.8 小时、全 12 条约 13.7 小时。已有原生短测中 CUDA/RWM 对 CPU/RWM 的采样时间比为 3.50–4.28，短测窗口为 2。按 4.3 倍仅作排期情景，首批约 29.1 小时、全部约 58.9 小时，独立审计及归档另计。首批长链设备实测用于更新排期。算账回执 `D:/workspace/ParallelBayes/output/prospective-ode-hold-after-cal5-w8-20261206-01/calibration-scope-estimate.json` SHA-256 为 `897ce68fb8c299828b103c22a5e90187f0b6eba653be7f34aa79a239275fcfbd`。提案新增采样任务为 0。

2026-12-06 10:46 JST，第 5 份窗口 8 工作进程以 0 退出。10:48 确认独立 SciPy DOP853 路径审计已封存。该次工作进程墙钟 16,568.195 秒，为同输入顺序基线的 6.782 倍。四链各 1,536 步，21 次拒绝均保留自环，独立审计及同输入顺序对照的接受事件均零失配，坐标最大绝对差为 `2.189e-10`。R 数组次序为 `1024 × 4 × 10`。闭合回执 `calibration-5-w8-readonly-closure-01.json` 的 SHA-256 为 `122fafd8b2ddee0d5b842d8d84fc8128ca35add4cebeccc08cc660b9ab026415`。

停点按原冻结入口的预期路径生效。窗口 16 目录只含行政标记，实际采样启动为 0。原生 Job 已不存在，最长链与收尾等待进程均已退出。边界回执 `D:/workspace/ParallelBayes/output/prospective-ode-hold-after-cal5-w8-20261206-01/boundary-complete.json` 的 SHA-256 为 `d2cc19578670d2a6b8e725f1418fad92f9e249fa84980ba73b711c7706629715`。完整校准为 93/960，基线前预测为 14/144。通用快照将窗口 16 行政目录列入一个未封存目录，科学状态仍为未执行，因此共有 867 条完整轨迹未执行。主资格保持 576/880，正式留出采样为 0。

恢复窗口已进入四链完整轨迹的回执 SHA-256 为 `b107e6666fa8da3099ce6e2e3a3670061170219fef9e70cc41e952737078d639`。对照原中断及恢复日志的 2,514 个完整求解记录，去除逐轮计时后差异为 0。原中断前缀对照回执 `retained-interruption-prefix-comparison.json` 的 SHA-256 为 `b2ae6d468db7f0e77d568c58ace030ad692997397f0a4d969f1441cc280acc62`。

## 搬移后重建 R 诊断

对一批已经关闭的资格结果，先用 `replay_early_gaussian.py` 做独立路径与接受事件回放。随后用接收机实际的 Rscript 和 posterior 库重算保留样本诊断。以下示例为第 2 批，两个分析输出路径均须新建。

```sh
python -B scripts/prospective_plan/replay_early_gaussian.py \
  /reception/output/gaussian-corner-02-results-01 /analysis/batch-02-paths.json
python -B scripts/prospective_plan/replay_qualification_diagnostics.py --batch 2 \
  --evidence /reception/output/gaussian-corner-02-results-01 \
  --output /analysis/batch-02-r --rscript /path/to/Rscript --r-library /path/to/R-library
```

诊断入口核对原账本、二进制大小与 SHA-256、保留轨迹坐标和 iteration × chain × variable 次序。只在输出目录下暂存一个任务的传输文件和 R 往返二进制，保存重建的诊断、命令与日志。均值、标准差、Rhat、bulk/tail ESS 和 MCSE 的容差为 `1e-9 + 1e-8 * abs(original)`，未定义值以 `null` 对比。原采样失败、缺少账本终态、R 执行失败、诊断偏差和证据缺口各有状态。此入口调用现有 `posterior_diagnostics.R`，采样器调用数为 0。

真实首两批各一项存档传输核验保存在 `output/qualification-r-diagnostics-tests-01`，传输回执 SHA-256 `6ef87507bfd614a081d00c6354e874ac026df0c8c2eeee3cc5e6fa984521273c`。当前便携回归为 5 通过、0 失败、0 跳过，`output/qualification-r-diagnostics-tests-02/tests.xml` 的 SHA-256 `b390754a55ad5cd1333aae44d2d4db936028b20b66c99c7120989e352f792503`。接收端重算仍需实际执行。
