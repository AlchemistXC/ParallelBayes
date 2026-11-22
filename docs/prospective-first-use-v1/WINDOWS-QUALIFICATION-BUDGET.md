# Windows 资格阶段跨预算成本预测

源提交 `5c61118` 在原生 Windows Python 上从首块解包副本读取 1,024 步的实际终态、原始轨迹回放回执和调用账本。目标为 8 维、256 行高斯，覆盖 CPU/CUDA、RWM/MALA、顺序/首次使用共 8 个工作流。每个工作流只有同一份实际四链输入提供观测，报告呈现描述性外推。30 项便携测试通过，呼叫采样器 0 次。

原预测存于 `D:/workspace/ParallelBayes/pfu/output/qualification-budget-1024-anchor-01/gaussian-d8-m256-to-16384.json`。SHA-256 为 `ea6b6ccb8a15a2266b87a98b1899e3a77ea3d4a48caf9c8e5bfdce68cbc3c001`。首块账本 SHA-256 前后一致，均为 `a3b0f0585ab80d95a935f61ec33b305965e3c4d1437ca6dc559e9668f6dd4842`。命令、退出码和校验回执同目录保存。

## 计时与字节模型

时钟按显式目标准备、增量探测、主采样及实际回退、诊断交付和其余墙钟拆分。其余墙钟包含解释器启动、传输、轨迹写入和未单独计量的部分。采样按包含 512 步丢弃的步数外推。单预算的原预测把未知交付项按原观察值保留，同时给出全随保留步数增长的敏感性情景。取得第二档实测后，诊断及其他交付项采用非负截距和斜率拟合。两个已测锚点的工作流和原始观测必须一致。

字节账分别记录轨迹与失败原件、保留样本的诊断二进制、求解记录、其他产物和共享输入。求解记录的增长按实际执行轮数估计。归档估算使用未压缩成员字节，共享输入单列。压缩包、物理卷峰值、备份余量和容量确认需后续单独核算。

## 只读核验入口

```sh
python -B scripts/prospective_plan/qualification_budget_forecast.py project \
  --batch /reception/output/step4-early-batches-01/first_block /reception/output/step4-early-batches-01/first-block-replay.json \
  --model gaussian_d8_m256 --target 16384 --output /analysis/gaussian-d8-m256-to-16384.json
```

取得同目标同工作流 4,096 步实测后，以新的输出文件和 `--updated-from` 保存更新版。未来用 `compare` 读取 16,384 步实测和两份已封存预测，逐项输出实际值/预测值、绝对对数误差变化，以及机时 1.25 倍、未压缩成员字节 1.10 倍的对称复核。这两档实测、完整归档验证和容量回执仍待执行。现有原预测只覆盖这一种高斯目标，正式留出调用为 0。

## 预算身份与辅助输入

源提交 `936abf6629154a51a9a7be8e116ed3e4ca67134a` 扩展了开发入口和只读审计。每个开发输入、拟合和校准按目标与保留预算绑定。4,096 步中间资格批次还需保存对应目标在三份 256 步输入上取得的预测。未实现最长链 16,384 步的资格执行。原 1,024 步校准从解包材料重建，SHA-256 仍为 `ba89367d0e626e58ad152a4ad2047400393a65e31a9db005e9d6c7030f5422cc`。便携测试 33 通过、0 失败、0 跳过，回执在 `D:/workspace/ParallelBayes/pfu/output/qualification-multi-budget-tests-01`。

同一提交给 8 维、256 行条件封存了一份独立 4,096 步辅助输入，绑定原 1,024→16,384 预测 SHA-256。该输入供 CPU/CUDA × RWM/MALA × 顺序/首次使用共 8 项辅助调用使用。辅助身份不计入 880 项资格计划。封存表 SHA-256 为 `0e0eca017b6b6ff88ab45462ab4ed1294e4d16d272b327520a147b04783a00b6`，6 个文件、2,564,587 字节。只读核验后原预测与输入文件逐字节未变。原件和日志分别位于 `D:/workspace/ParallelBayes/pfu/output/qualification-auxiliary-4096-inputs-01` 与 `D:/workspace/ParallelBayes/pfu/output/qualification-auxiliary-4096-evidence-01`。此次只准备输入，开发校准和辅助调用均未启动。

`9af385f71f2f915ed67e9900c9db3e018e92ef2f` 接入辅助派发和独立回放。原生控制器等待此前任务和实际 Job 退出，再以同一共享锁依次执行 4,096 步开发校准、8 项独立辅助调用、原始轨迹回放和新版本预测。原预测继续封存。失败保留在辅助回执，其他设备与核的独立调用仍可登记。35 项便携测试通过，测试回执在 `D:/workspace/ParallelBayes/pfu/output/qualification-anchor-dispatch-tests-01`。控制器登记在 `D:/workspace/ParallelBayes/pfu/output/qualification-auxiliary-4096-launch-01.json`。记录时控制器仍在等待，未取得 4,096 步实测。

2026-11-23 04:21 JST，原生 4,096 步开发校准已完成 CPU 两核与 CUDA RWM 的各 60 个完整调用及 9 个探测。CUDA MALA 已完成 4 个完整调用，其余校准仍在运行。前两种核各有实际 RTX 5080 的 W32 结果回执，张量为 `cuda:0`、float64。各自的独立核验覆盖每链 4,608 步，接受事件和拒绝自环均零失配。RWM 回执 `output/qualification-auxiliary-4096-cuda-observation-01.json` SHA-256 `a90338e58a3377784b021f8aeeea06fbd67f2242d27f2a5de8b20be27f5f5b2c`。MALA 回执 `output/qualification-auxiliary-4096-cuda-mala-observation-01.json` SHA-256 `dcf9b31d5bf88b0880079fde0d94a87cfab14cad137404440d626ddfb7e6943c`。开发校准之后的八项资格辅助测量、完整再审和 16,384 步更新预测仍未封存。

04:47 JST，低成本高斯 `d=8,m=256` 的 4,096 步开发校准已闭合。实际为 240 个完整调用、36 个探测、0 失败。采集的原生命令墙钟 2,679.62 秒，独立全路径回放另计 67.38 秒，两项均以 0 退出且所查 Job 已不存在。校准审计 `output/qualification-auxiliary-4096-calibration-01/audit.json` 的 SHA-256 为 `2c4d731a571e177711332590f69ecfd9ae69eb1bf3e1caa2da73c1e215ef8d0f`。原生关闭回执 SHA-256 `67cfe95d27bfd32096587d99bbcfb586765853ffe7e4cc8f394f21146b2c374a`。

预定八项 4,096 步辅助测量全部完成。独立复核覆盖每链 4,608 步，最大归一化路径误差 0.0175933，接受事件和拒绝自环均零失配。封存的更新版保留原 1,024 步八条工作流观测并增加实际 4,096 步八条工作流观测。原预测 SHA-256 保持 `ea6b6ccb8a15a2266b87a98b1899e3a77ea3d4a48caf9c8e5bfdce68cbc3c001`。更新版在 `output/qualification-auxiliary-4096-execution-01/gaussian-d8-m256-to-16384-updated.json`，SHA-256 `f161f11021d4222a1a5d95b11910aed3415ab49e4ef6cf9583093ae3f4dd7771`。复核与四项原生终态在 `output/qualification-auxiliary-4096-forecast-closed-01.json`，SHA-256 `faf870071798ecf7b490add3e4f9d2a432b568aeff8a54458c7703cce7235858`。两版预测仍等待与同一组 16,384 步实测比较。资格主框架和正式留出采样均未因这八项辅助测量增加。

后续低成本 1,024 步执行可使用 `--step-four-calibration CAMPAIGN RELEASE OWNED_COMMAND`。该选项已从首块归档解除目录绑定后实测通过，核验原生终态、解释器、Rscript、日志与四份实测校准。原测量源码为 `f65ac3f07b37f5b95b0b18e76d0890809841a4de`，放行回执 SHA-256 为 `98ea4fbad414a4e9ab44c060644a033ee73471b85109157cc3d0c8ffc90b2f78`，新增采样为 0。回执在 `D:/workspace/ParallelBayes/pfu/output/qualification-step-four-reuse-01`。

最长链的 48 项高斯资格任务已从原计划制备并逐批只读复验 6 份四链输入。批次 26、27、29、30 的 32 个文件合计 649,114,574 字节，位于 `output/gaussian-longest-inputs-01`。四批封存 SHA-256、实际字节和八条命令保存在 `output/gaussian-longest-input-evidence-01`，制备源码同为 `6e0cb2b31548d22130f10d883075d9d0962431d2`。原计划的三个快动力学最长链输入已单独封存在 ODE 目录。最长链合计 72 项，仍需匹配实测预测和执行门槛，当前未启动。

最长链入口覆盖第 26 至 31 批的 8、8、8、16、16、16 项。每项冻结 16,384 保留步、512 步丢弃、四链及原始随机数组。`project_longest_policy.py` 要求绑定保留原观测的 1,024 步预测与加入 4,096 步实际证据的更新版。耗时模型外推逐步工作及交付费用，现阶段无经验证的 16,384 步同时预测下界。首次使用按原规则仍做适用的短探测、封存预测和使用顺序策略，保留实付成本。独立回放核对先封存后采样、路径、接受事件、拒绝自环和 ODE 的 R 交付。ODE 求解记录的字节按原始 JSONL 文件计入预测。

最新最长链接口及相关回归 64 通过、0 失败、0 跳过，XML SHA-256 `4d1348996912c73280ee8da39db7af602ee1e16ef048d2f4f431b431a41ecb13`。原始低成本预测仍为 `ea6b6ccb8a15a2266b87a98b1899e3a77ea3d4a48caf9c8e5bfdce68cbc3c001`。用现有只读入口从归档重算八项观测、模型与预测，均同值，回执在 `output/qualification-longest-legacy-anchor-check-01/receipt.json`。本阶段新增采样 0 次，高成本及快动力学的实际预算更新和最长链控制器仍待接通。

固定执行源码 `cd9feea73a8502ff42b7010aae9a6395708580fe` 的最长链控制器已排队。低成本使用已安排的辅助实测更新。高成本使用第 4、7 批的三份 1024 步输入，先写原预测，再准备新的 4096 步辅助输入及八项实测和独立回放。快动力学只读取原第 18、20、22 批的 1024 步材料生成原版，用第 23 至 25 批配对 4096 步材料更新。三份更新及各原预测在任何最长链调用前绑定。完整链后按原决议输出机时 1.25 倍和未压缩字节 1.10 倍的对称复核。65 项测试通过，XML SHA-256 为 `fe627d8650b5bd199b4cceb54d575a6b7a9f53974ca1a836e6add9f23facbcf8`。控制器 PID 27040 的启动与等待回执在 `output/longest-qualification-launch-01.json`，当前无最长链调用。
