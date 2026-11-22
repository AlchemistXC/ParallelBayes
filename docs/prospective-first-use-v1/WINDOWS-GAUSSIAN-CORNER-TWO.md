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

## 后续高斯输入

`gaussian_qualification_plan.py` 按原任务身份将 576 项高斯资格任务分为 17 批、30 份共享四链输入。每份输入只绑定同一目标、保留预算和重复下的设备、核、执行方式。第 7 块的两个目标各有独立输入，另外 304 项非高斯任务沿用原计划。便携测试 24 通过、0 失败、0 跳过，日志和 JUnit 位于 `D:/workspace/ParallelBayes/pfu/output/gaussian-later-input-tests-01`。两个固定执行检出未切换。

以源提交 `414a48694edc93847a910473005e6f84ea1b3ae3` 封存第 3 块 `gaussian_d128_m256` 的一份实际输入，对应 32 项资格任务。共 6 个文件、13,435,797 字节，封存表 SHA-256 为 `ddd2e9c9cb1586c324efc8195e30f7b917b86e72091e6f1f10757965c5b6ff0a`。再次核验未更改文件，固定充分统计量最大误差约 `3.96e-14`。其设计矩阵和响应与已存档的 d=128、m=256 CUDA 编译夹具逐位一致。资格初值和实际随机数组独立保存，与该编译夹具不同。

原件在 `D:/workspace/ParallelBayes/pfu/output/gaussian-corner-03-inputs-01`，逐文件清单、分组、命令和几何对照在 `D:/workspace/ParallelBayes/pfu/output/gaussian-corner-03-evidence-01`。在本源提交的检出根目录使用 `python -B scripts/prospective_plan/prepare_gaussian_qualification.py verify --batch 3 --output <inputs>` 只读核验。这里只封存输入，第三块校准和资格采样仍待原有阶段顺序。正式留出调用为 0。
# 第二块增量回传

`export_second_corner.py` 仅在原始校准和独立回放均关闭后允许封存。`--scope calibration` 只读校准原件与已封存的资格输入。`--scope qualification` 另要求 64 项和全部独立路径回执。`--scope attempted` 保存原尝试与失败证据，报告账本未终结项，不签发通过结论。任何模式均须核对所属原生 Job 已终止。实际导出使用原项目共同锁，避免与后续性能采样同时访问实验设备。输出为新 tar、逐成员验证回执、源码 bundle 与校验文件。第一块归档保持原哈希。

增量接口的原生 Windows 便携用例 68 通过、0 失败、0 跳过，XML SHA-256 为 `3a5e1095b4d8c2b2d67531fca99afde6fa82818616318b9fc1d1944028a86ec0`。等待状态拒绝创建归档或元数据。Mac 可从接收目录用 `audit_real_calibration.py --model gaussian_d8_m65536 --replay` 恢复完整校准，资格部分使用 `replay_early_gaussian.py`，并引用前一回传的第一块绑定。

2026-11-23 03:04 日本时间，已确认校准的 240 项完整交付和 36 项短探测均完成，各组合失败 0，四组完整路径独立回放通过。校准与回放的两个原生 Job 均已不存在，退出码为 0。校准回放 SHA-256 `1c7a812e95354fc99234a1c5bf066bbc5de6f55da96cd430fde6e0b83cf7616b`。资格前置测试 19 通过、0 失败、0 跳过，首块读取及只读资格契约原生 Job 均关闭。实际资格 Job `Local\ParallelBayes-9acc0b4ecee8431db36f5a6dad7fc313` 已启动，观察到五个活动进程及 8 项账本完成、0 失败。放行 SHA-256 `55c78f0c63294b6fe58f2a1ba35cef9a25ec131f92ea2fa6db149c6f5b5e5e6d`。详细回执在 `output/corner-two-calibration-closure-evidence-01/receipt.json`。增量原始归档等共享主机静止后生成。正式留出调用为 0。

03:29 JST 确认第 2 块 64 完成、0 失败、0 未运行。64 条独立回放覆盖每链全部 1536 步，接受事件和拒绝自转移失配均为 0，最大归一化坐标误差为 0.0249142，门槛为 1。账本 SHA-256 `819e98a36086a588bd2100062bbd77a58e9511530ee277a36cacce534af2df2b`，回放 SHA-256 `a2355ba0ce8e022b047644ceff1c40cf5a28f68a8c704f135488d4fa238a63c4`。资格 Job 与回放 Job 均已不存在，退出码为 0，外层墙钟分别为 1501.20 秒与 6.73 秒。完整原生终态回执 `output/corner-two-qualification-closure-evidence-01/receipt.json`，SHA-256 `41622d90ca02fab95481ef2bbd552c95ef132497d4d3724ad5500f14db16c2e0`。第 3 块 d=128、m=256 的原生校准已接续，资格累计 96/880，正式留出调用为 0。

03:31 JST 已确认第 3 块实际校准 Job 在运行，CPU/RWM 有 47 项完整调用和 7 项探测。第 2 块原始增量归档控制器 PID 22748 正在等待共享主机空闲，启动回执 `output/corner-two-private-export-launch-01.json`。预定本地私有输出 `output/private-transfer-03-corner-two`。目前该归档尚未生成，Mac 独立接收仍待核验。

第 2 块闭合素材已补充 64 项配对费用和实际首次使用决策。每格只有两份独立输入。`output/corner-two-qualification-closure-evidence-01/paired-costs.json` 保留每一工作流的普通调用墙钟、配对基线和相对比值。首次使用的描述性比值按 CPU/RWM、CPU/MALA、CUDA/RWM、CUDA/MALA 依次为 0.874、0.507、1.283、2.314。相应策略分别在两份输入上均选择顺序、顺序、W32、W64。以首次使用含探测的实际费用计量，独立回放费用另列。此两输入摘要没有区间，正式结论仍待独立证据。报告 SHA-256 `d0a7a875c5f3ce18f4edadfa2c2918d0eb57ba0c2455674847292b8576282951`，同目录保留重建脚本、命令和退出码。
