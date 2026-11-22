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
