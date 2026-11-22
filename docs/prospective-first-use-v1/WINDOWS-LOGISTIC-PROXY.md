# Windows 分层 logistic 代理准备

源码 `87d344a` 封存了原计划第 14、15、16 批的三份合成代理输入。每份使用 128 组二项观测、130 维非中心化对数尺度坐标，绑定四链与 CPU/CUDA × RWM/MALA × 顺序/W32/W64/首次使用共 16 项。每链丢弃 512 步、保留 1,024 步。两种核均沿用此前 logistic 短路径技术检查的固定步长 0.0001，预条件为单位矩阵。此配置用于合成代理资格。开发拟合、开发校准、资格探测和资格主数组各自登记随机域。

原件位于 `D:/workspace/ParallelBayes/pfu/output/logistic-proxy-inputs-01`。封存表 SHA-256 为 `f8da06eb9603ef11b94beed036955852a5604171e1b6fde4ed6554aa2ca9db1c`。13 个文件共 40,121,719 字节，只读核验前后逐字节一致。命令及逐文件 SHA-256 在 `D:/workspace/ParallelBayes/pfu/output/logistic-proxy-input-evidence-01`。

在三份封存输入的 12 个实际起点，用原生 Windows CPU PyTorch float64 对照独立 NumPy 密度、梯度及数值方向导数。最大误差依次为 `2.27e-13`、`5.68e-14`、`1.09e-7`，均通过预定静态门槛。37 项便携测试通过、0 失败、0 跳过，保留 18 条 PyTorch JIT 弃用警告。没有执行计时实验、完整 CPU/CUDA 路径或新增采样。

新的代理 worker 复用现有 PyTorch 非中心化目标、独立 NumPy 参考、首次使用探测和 R/posterior 诊断接口。先持久化决定，再读取主随机数组。用原实际数组核对资格路径及接受事件。代理自身的实测校准、完整 CPU/CUDA 路径和 48 项任务仍待执行。真实候选 ZIP 及正式留出继续留在各自的输入身份。
