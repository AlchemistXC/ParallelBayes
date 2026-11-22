# Windows 第二个高斯资格批次输入

第二块来自 `qualification_batches.py` 的原 880 项计划。条件为 `gaussian_d8_m65536`，每份分四链、丢弃 512 步、保留 1024 步。两份独立实际输入分别配给四种设备与核组合及每组合八种执行方式，共 64 项。高斯固定充分统计量、原坐标、RWM 步长 0.01 和 MALA 步长 0.001 沿用首块。两份输入的初始化、探测与主采样各使用独立的随机流。

2026-11-23 日本时间，源提交 `e8efc341dac9356b7c6464bb9715000d9f6627b2` 在原生 Windows Python 3.12 环境中准备了两份输入。程序在写入前逐文件核对已完成首块的 32 项账本，并检查独立回放的任务身份、完整步数、接受事件与拒绝自转移。计划 SHA-256 为 `4ead7747921737b56f5c6692a9f853b8e8c71dcd2e1df9a4e24c6f48672ee7f1`。首块账本 SHA-256 为 `a3b0f0585ab80d95a935f61ec33b305965e3c4d1437ca6dc559e9668f6dd4842`。

## 原件与核验

- 输入目录为 `D:/workspace/ParallelBayes/pfu/output/gaussian-corner-02-inputs-01`。共 10 文件、11,194,990 字节。`FROZEN.json` 的 SHA-256 为 `497b4e9732dc2f328196c854a72cc2fe3d504c5b14dcfcf78bcf886d4831d237`。
- 主随机数组文件的 SHA-256 依次为 `b71c85a5974935d659284bfe69154c9b7378ff4d7c1ac9f9a47e285fd9b22a1a` 和 `905062df33b371224ae6251c14df7633e59528763324225ed55a93cad83a2df7`。
- 命令、日志与逐文件清单位于 `D:/workspace/ParallelBayes/pfu/output/gaussian-corner-02-evidence-01`。使用首块解包副本完成只读核验，10 个原文件的 SHA-256 前后一致。两份输入的固定充分统计量最大误差为 `7.22e-15`。
- `tests/prospective_plan` 共 15 通过、0 失败、0 跳过。新测试覆盖 64 项任务归属、首块接受事件失配拒绝、现有输入不可覆盖、篡改拒绝和只读核验不调用随机数生成器。测试命令与 JUnit 保存在 `D:/workspace/ParallelBayes/pfu/output/gaussian-corner-02-tests-01`。

在对应源码检出根目录中，从原件或接收副本读取首块路径和第二块输入目录：

```sh
python -B scripts/prospective_plan/prepare_gaussian_corner_two.py verify \
  --first-block /reception/output/step4-early-batches-01/first_block \
  --prior-replay /reception/output/step4-early-batches-01/first-block-replay.json \
  --bundle /reception/gaussian-corner-02-inputs-01
```

## 执行与后续对账

65,536 行实测校准使用固定源码 `4db68d067a6cb7cac50b4a688106ac8b71bcf75c` 和独立开发随机流。原生控制器和原始输出在 `D:/workspace/ParallelBayes/pfu/output/gaussian-corner-02-calibration-01`。256 行条件的校准继续只用于其已有范围。

第二块执行器固定为 `e3eb680f8321ebcdb69464e1bef4f58320c24684`。它要求原生 Job、通过原始校准回放、相同 Python/R 安装和两份输入校验。执行控制器 `gaussian-corner-02-execution-launch-01.json` 等待预检终态，只有成功且旧 Jobs 已静止才派发 64 项。失败原样保留。本文更新时资格任务与正式留出调用均未启动。

跨批对账使用 `scripts/prospective_plan/reconcile_qualification_batches.py`。它读取各批账本、验证原始成员、按计划核对任务身份并将路径改写为共同接收根下的相对路径。失败与后续尝试都保留。该工具不启动采样，也不签发统计资格。Windows 已在首块解包副本上实测，得到 880 计划、32 已尝试、848 未启动，原账本 SHA-256 未变。回执位于 `D:/workspace/ParallelBayes/pfu/output/qualification-reconcile-first-01`，合并账本 SHA-256 为 `ab0645b7939e13e60cfec04dbf1387f3cfef5400a2e935e2521f101686697f81`。

首块 Windows 回传和单独的 Mac 验收范围见 [第 4 步报告](WINDOWS-STEP4.md)。
