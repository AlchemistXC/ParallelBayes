# 合成 ODE Windows 资格输入

输入生成提交 `21aa4246112f615b09dc6447a82ed2a3c9dae7af`。原生 Windows 上已生成并使用第二条独立命令复验 `output/ode-proxy-inputs-01`。其中 19 份输入覆盖原台账的 256 个 ODE 工作流。1024 步为常规与快动力学各五份，4096 步各三份，16384 步为快动力学三份。原台账和批次顺序未修改。每份有独立的合成观测、四链初值、64 步探测数组和完整转移数组。开发拟合、校准和资格各用独立地址域。常规速率及快组翻倍率沿用原决议，RWM 步长 0.01、MALA 步长 0.00001 沿用本轮短路径代理检查，封存后不得按结果调参。普通对数坐标代理采用已有的 0.30 对数先验尺度。严格零密度的有界夹具另存于第 4 步原始证据。

输入目录共 77 文件、51,722,497 字节。`FROZEN.json` SHA-256 为 `fca16438bfacbad6c6387abacef8672ca52d3d0d270ee4d4c6da94b91cff7c07`。`output/ode-proxy-input-evidence-01` 保留两条命令、退出码和回执。制备和复验输出一致，SHA-256 为 `f76251598f89608c8ca7ee478b0ce4086fb45b89688c1d02fa312a34833d5df3`。

在原生 Windows Python 检查了固定批次、独立地址、重复验证保持输入字节、文件篡改拒绝、SciPy 参考与短路径、资格对账。`output/ode-proxy-replay-tests-01/tests.xml` 为 6 通过、0 失败、0 跳过，SHA-256 为 `5c0d68fcfe4ab99636cc0339512bdaaba36c45258502e0c461aa7200d2c7322c`。该检查无资格采样或正式留出采样。只读回放入口使用 SciPy DOP853 前向灵敏度、实际随机数组、完整丢弃和保留段、接受事件和拒绝自环标准。原始轨迹缺失或独立参考失败不得成为通过回执。

接收冻结输入后，在源码检出运行 `python -B scripts/prospective_plan/ode_proxy_inputs.py verify <输入目录>`。收到实际原生轨迹后，以原目录运行 `python -B scripts/prospective_plan/ode_proxy_replay.py <单份输入目录> <原始尝试目录> <新回放回执.json> --kernel rwm`，MALA 用 `--kernel mala`。实际长路径、受管理 ODE 资格执行和校准仍待逐批验收，当前文件不足以放行。合成 ODE 资格输入尚需随后续 Mac 回传材料交付。

执行候选 `ae99136a3dfd5d9e1ba8d0a780006121f6d3d5dd` 接入原生 torch 自适应点映射。顺序、Online Picard 与 quasi-DEER 复用同一 ODE 数值要求和 40/80/160/320 次每年细分上限，单次自动微分点批最多 16。域内求解耗尽保存确切位置、已有确认前缀、部分轨迹及尝试证据。策略允许顺序回退时复用同一实际数组，回退时间另记。R 交付数组为 iteration×chain×variable，包含八个对数坐标和 `alpha`、`hare_t20`。保留逐次求解波记录及输入哈希。

原生 CPU 回归 `output/ode-proxy-worker-tests-01/tests.xml` 为 71 通过、0 失败、0 跳过，18 条 torch JIT 弃用警告。SHA-256 为 `8c2ff424672807e8a82def290394cf2319062d1984e5a28558dfe2d96fc96c9d`。覆盖已修改的 torch 入口、受控求解耗尽、部分轨迹隔离、实际数组回退、R 交付维序和输入检查。GPU 和实际自适应求解的验收单列。

原生短路径验收已排队，控制器回执 `output/ode-proxy-worker-native-launch-02.json`，固定源码为上述执行候选。首次控制器读取旧启动回执时遇到 `args`/`argv` 字段差异，已确认退出且未启动任何 Job，日志仍保留。共享锁空闲且前序 Job 确认终止后，按 CPU、CUDA 顺序运行 `validate_ode_qualification_worker.py`。每设备两模型各四条两步四链路径，实际输入、SciPy 对照、接受事件、同步计时、R 往返及 Job 记录保存到 `output/ode-proxy-worker-native-01`。这些短调用不计入 256 项 ODE 资格或正式留出。

2026-11-23 05:38 JST 已闭合原生短路径验收。CPU 与 RTX 5080 各 8 项，共 16 项通过、0 失败、0 跳过。两项 Job 退出码均为 0，实时查询均已不存在。回读核对八组实际输入及接受数组的 CPU/CUDA 一致性，每条路径的原参考接受事件和拒绝自环均零失配，最大归一化路径误差 0.0135862。四份 R 交付各含 10 个变量并保留原往返 SHA-256。执行源 `ae99136a3dfd5d9e1ba8d0a780006121f6d3d5dd` 与后续执行候选 `6e0cb2b31548d22130f10d883075d9d0962431d2` 的八个数值文件逐字节相同。关闭回执 `output/ode-proxy-worker-native-closed-01.json` 的 SHA-256 为 `2883175e07f672d4d1f7e70ea3ad08cb3b5bd37ae079bbce76b82a0807584617`。资格主调用及正式留出采样新增为 0。

`calibrate_ode_proxy.py` 接入常规与快 ODE 的两个独立开发预算。`run_ode_qualification.py` 仅接受第 17 至 25 批的 1024/4096 步资格任务，要求匹配各模型、预算和实际原生校准回执。R 接收校验按原轨迹重建采样坐标与 `alpha`，并用独立 SciPy 重算 `hare_t20`。前序高斯首块原始归档用更新后的回放器重建，输出 SHA-256 仍为 `e4d419e52e281aaa6518eea26d36123dabec6f586b1f56523c8d3b65dd28c99b`。全组便携用例 59 通过、0 失败、0 跳过，保留 18 条既有 JIT 警告，XML SHA-256 `66273f93bdcbd3927380aecdb48e21b239a26563fb2158bd506b20c3d485715f`。本轮未启动合成 ODE 校准全路径；16384 步需另行绑定前置预测与实际证据。

执行控制器固定源码 `6e0cb2b31548d22130f10d883075d9d0962431d2`。在第 16 批独立复验之后，先只读检查 16 条原生短路径、真实 Job 终态、R 二进制往返，以及执行候选与短验证的八个数值源文件字节。每个派发预算绑定此证明，按预算校准并复用同一模型预算的已验收校准。第 17 至 25 批计划合计 232 项。61 项便携用例通过，0 失败、0 跳过，XML SHA-256 `7aeba40d0189d650252100e46d802d425f13edbd953b156b7e7c33c5cb2ff221`。实际核对八个数值文件一致。启动回执 `output/ode-proxy-qualification-launch-01.json`，观察到父进程 PID 26348 及 Python 子进程仍在等待。尚无本控制器的采样调用。

18:28 JST，前序第 16 批原始分层代理终态和独立重放均通过。只读门槛 `output/ode-proxy-qualification-campaign-01/native-worker-proof.json` 绑定已核验 16 条短路径以及八个相同数值文件，SHA-256 `9cf9013a8cb071e9deb714c66737378422f8372d1a9cdc46c59798f79450f82f`，只读 Job 已核实关闭。固定源码的常规合成 ODE 1024 步开发校准已启动，核对主进程 PID 29792、创建时间、命令及原生归属。第 17 批的 16 个资格任务等待原定前置校准。全资格表 576 项完成、304 项未启动，正式留出为 0。前序关闭和实际 ODE 启动绑定见 `output/logistic-proxy-qualification-closed-01.json`。

## 首条常规 ODE 完整开发路径

19:09 JST，常规合成 ODE 的 1024 步 CPU RWM 首份顺序拟合已结束。worker 墙钟 2,381.335 秒，内部采样 2,190.690 秒，保存与 R 交付 188.854 秒。独立 SciPy DOP853 路径审计另行执行，核验每链 1,536 步，最大归一化路径差为 0，接受事件和拒绝自环零失配，记录 1,872 个拒绝。

采样的 3,072 个求解组中有 19 组递进到 160 细分预算并通过。R 交付的 256 个求解组中有 7 组同样递进后通过。已核对两次运行中取得的求解日志前缀在原终态中保持字节一致。R 往返二进制、1,024 × 4 × 10 布局、八个保存的对数坐标与 alpha 重建均已核对，hare_t20 已确认有限且为正，其完整独立重算留在后续审计范围。

原终态回执 `output/ode-proxy-normal-n1024-first-run-closed-01.json` 的 SHA-256 为 `692df93e1a32733d1fac1a5c2c27895a8ebfa00ab928ba2f0722122a92f4438c`。原生 Job 已进入同一实际输入的 W32 拟合。首条路径属于开发域。资格台账仍为 576 项完成，首个 ODE 资格批等待开发组，正式留出为 0。

20:14 JST 左右，只读核对了顺序与 W32 拟合的执行源码、启动回执、读取转移数组前的决定及共享输入的全部三个文件。噪声、对数均匀量和方向数组均为 float64，每份覆盖四链各 1,536 步。各数组的 `.npy` 成员哈希及两个尝试的绑定见 `output/ode-proxy-normal-n1024-first-w32-paired-input-01.json`，SHA-256 为 `1354b62151b292dab0f4aef74297611403fffbd4d5689e264aa74b9e1c80c196`。同一原生 Job 的两次已核验求解日志前缀从 37 组增长至 636 组，回执 `output/ode-proxy-normal-n1024-first-w32-progress-observation-01.json` 的 SHA-256 为 `5e5a64c7aeae6ca31a97baedcec3f0d6a4c55d45801683552e211fd5003502d1`。求解组可包含迭代中的候选位置。W32 完整路径、接受事件和终态费用仍待核验。

20:22 JST，同一窗口 32 尝试已写入 774 个采样求解组、198,249 次细化点求值。组内细化依实现逐波执行。已写入的采样求解波合计 4,456.965 秒，约为配对顺序路径完整采样 2,190.690 秒的 2.03 倍。顺序路径采样求解波自身合计 2,189.787 秒，交付的求解波另计。各波时间包含实现内的数值计算及容差判定，且已包含在所属阶段墙钟内。此结果只描述单份开发输入、CPU RWM 和窗口 32 的费用下界。采样继续，最终费用、完整路径及窗口确认步数仍未知。原生 Job、计时范围和两段日志前缀 SHA-256 见 `output/ode-proxy-normal-n1024-w32-cost-prefix-observation-01.json`，SHA-256 `efa7900b5a2f563652d8960e384ef28c1e76771ba44db296cb94cbe0299170ab`。
