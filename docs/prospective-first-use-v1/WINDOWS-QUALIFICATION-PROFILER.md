# Windows 资格性能剖析

输入绑定源码为 `d03af8c0e138e6b8010b08f5d64c62a0a3d57baf`。`output/profiler-qualification-plan-01/plan.json` SHA-256 为 `26384f458745687b7532c9bbc4614531f9299657bba6e53b1b49620effb026b0`。该表从 128 维 256 行高斯与常规合成 ODE 的各前三份资格输入绑定 24 个调用。每份四链输入供顺序和 W32 quasi-DEER MALA 的 eager 与 Inductor 四种配置使用。两次原生只读校验输出一致。无新增独立重复，正式留出调用为 0。

执行入口在原路径中记录选定算子的第二次调用，并对 CUDA 同步。高斯保留实际转移、JVP 与扫描适用区域。自适应 ODE 的 eager 路径仅对原路径内一项 RHS 算子取有限 trace，同时继续保存完整路径、独立数值回放所需数组及 R 输出。Inductor 明确请求整段自适应映射；编译失败和随后可核验的 eager 轨迹分别登记。分析仅在实际编译有图捕获证据、设备事件有效且数值回放通过时接受该 profiler 配置。CPU 与 GPU 事件跨度可能重叠，汇总与普通同步墙钟单列。CPU 或 CUDA 活动缺失不会借另外一类活动填补。[PyTorch profiler 文档](https://docs.pytorch.org/docs/2.15/profiler.html) [PyTorch compile 文档](https://docs.pytorch.org/docs/2.15/generated/torch.compile.html)

`output/profiler-qualification-tests-02/tests.xml` 为 4 通过、0 失败、0 跳过，SHA-256 为 `2780ed7ca471072e3b83085406b22a276e06d3634e16c2f2430672ad9e214163`。实际输入审计 `not-started.json` 确认 24 项未启动。CPU 夹具实际生成并核验了算子 trace，其结果独立于 RTX 5080 性能证据。现有编译候选环境只读导入仍为 torch 2.13.0+cu130 和 Triton 3.7.1。

原生 24 项执行和将其按资格批次放行的控制器仍待完成。待同一输入的资格首次使用决策和原始路径已封存后，才可使用该完整数组做额外剖析。旧单算子证据和本轮剖析的文件身份及分母各自保留。

控制器固定源码 `42f8996ac5cdd08a12e0771dd981b0bbffce407d`。等待前序终止后核对第 3、6、17、19 批的原生 Job 终态与独立回放，才使用对应的原始资格输入。每个剖析调用独占共享科学锁和原生 Job，分别保存输入、退出码、GPU 证据、资源失败、编译回落、完整路径和逐成员哈希。先对每项登记终态或未封存，再读完整帧。正常封存的编译失败继续留在 24 项分母。新接口回归为 66 通过、0 失败、0 跳过，XML SHA-256 为 `f969be710b3d8b9c470bd2d80511628018e1d7e678ff801d96a91fe269393146`。原生 Python、torch 与 Triton 的实际导入和旧编译回执一致。PID 14428 已核实在等待，启动回执 `output/profiler-qualification-launch-01.json`，尚无本计划的剖析调用。
