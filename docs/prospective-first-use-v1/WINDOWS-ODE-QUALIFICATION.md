# 合成 ODE Windows 资格输入

输入生成提交 `21aa4246112f615b09dc6447a82ed2a3c9dae7af`。原生 Windows 上已生成并使用第二条独立命令复验 `output/ode-proxy-inputs-01`。其中 19 份输入覆盖原台账的 256 个 ODE 工作流。1024 步为常规与快动力学各五份，4096 步各三份，16384 步为快动力学三份。原台账和批次顺序未修改。每份有独立的合成观测、四链初值、64 步探测数组和完整转移数组。开发拟合、校准和资格各用独立地址域。常规速率及快组翻倍率沿用原决议，RWM 步长 0.01、MALA 步长 0.00001 沿用本轮短路径代理检查，封存后不得按结果调参。普通对数坐标代理采用已有的 0.30 对数先验尺度。严格零密度的有界夹具另存于第 4 步原始证据。

输入目录共 77 文件、51,722,497 字节。`FROZEN.json` SHA-256 为 `fca16438bfacbad6c6387abacef8672ca52d3d0d270ee4d4c6da94b91cff7c07`。`output/ode-proxy-input-evidence-01` 保留两条命令、退出码和回执。制备和复验输出一致，SHA-256 为 `f76251598f89608c8ca7ee478b0ce4086fb45b89688c1d02fa312a34833d5df3`。

在原生 Windows Python 检查了固定批次、独立地址、重复验证保持输入字节、文件篡改拒绝、SciPy 参考与短路径、资格对账。`output/ode-proxy-replay-tests-01/tests.xml` 为 6 通过、0 失败、0 跳过，SHA-256 为 `5c0d68fcfe4ab99636cc0339512bdaaba36c45258502e0c461aa7200d2c7322c`。该检查无资格采样或正式留出采样。只读回放入口使用 SciPy DOP853 前向灵敏度、实际随机数组、完整丢弃和保留段、接受事件和拒绝自环标准。原始轨迹缺失或独立参考失败不得成为通过回执。

接收冻结输入后，在源码检出运行 `python -B scripts/prospective_plan/ode_proxy_inputs.py verify <输入目录>`。收到实际原生轨迹后，以原目录运行 `python -B scripts/prospective_plan/ode_proxy_replay.py <单份输入目录> <原始尝试目录> <新回放回执.json> --kernel rwm`，MALA 用 `--kernel mala`。实际长路径、受管理 ODE 资格执行和校准仍待逐批验收，当前文件不足以放行。合成 ODE 资格输入尚需随后续 Mac 回传材料交付。
