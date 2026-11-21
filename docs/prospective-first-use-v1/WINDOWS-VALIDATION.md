# Windows 前瞻研究预检与开发回传

2026-11-22，日本时间。起始交接提交 `2e8935ed91933c61fade3ee0f6471165d422f052`，本机独立分支 `codex/prospective-first-use-windows-validation`。原生 Windows 11 26200、Ryzen 7 9800X3D、RTX 5080、D 卷 WD_BLACK SN770 NVMe SSD。决议 SHA-256 为 `d06b87eede5799713e0a84469d7f8d06d2c377e82105a62a9899170997f548a8`。原环境锚点仍为 `9eac03fe67122aa893ffd9b849896b83bdaf93bf`，初始检查工作树干净。没有生成正式科学协议或冻结留出采样。

| 核验 | 实际结果 | 交接包内位置 |
|---|---|---|
| 框架与依赖 | 4 个预检子命令退出 0。Python 3.12.14 x64、torch 2.13.0+cu130、驱动 616.56、Pyro 1.9.2、R 4.6.1 / posterior 1.7.0。RTX 5080 实跑 FP64、grad、JVP、vmap、Cholesky 和独立对照。RAM 33,346,146,304 B，torch 报告设备内存 17,066,033,152 B。R 启动 locale 警告保留。 | `output/preflight-01/`、`output/preflight-command-01/` |
| 高斯静态与开发路径 | 每设备 8 个静态条件与 8 次三步路径。使用 8、128 维的开发输入。 | `output/components-01/`、`output/self-transition-recheck-01/` |
| 合成常规 ODE | 每设备 4 条一链三步路径。原执行器的 quasi-DEER 结果在两个设备上各发现 1 次拒绝状态末位漂移。使用原文件复测修复，独立回放通过。 | 上述两目录，以及 `output/followup-01/replay.json` 的初次失败 |
| 独立接收回放 | 修复后复核 24 个固定路径，72 次拒绝，接受事件与拒绝自转移均 0 失配。最大绝对路径误差 `2.468025783741723e-13`。 | `output/self-transition-recheck-01/replay.json` |
| 后端回归 | 修复提交在 CPU、CUDA 各 63 通过、0 失败、0 跳过。初版另外 16 项便携、账本及 ODE 非有限隔离检查通过，含 6 个 ODE 故障夹具。 | `output/self-transition-recheck-01/backend-*.xml`、`output/followup-01/tests.xml` |
| 四进程 NUTS | 1 次合成短跑，四个独立 worker 全部完成，每链 32 预热、24 保留。R 重新读取出 24 × 4 × 132，132 行诊断，传输字节一致。 | `output/components-01/nuts-synthetic-smoke/`、`output/followup-01/nuts-r-diagnostics/` |
| 开发短探测 | CPU/CUDA × RWM/MALA 共 4 个辅助探测，每个含顺序和五窗口的六次 64 步短执行。四个探测全部通过原短路径核验。 | `output/followup-01/development-probe-*/` |
| CUDA 编译 | 原 torch 环境的单转移尝试报 `TritonMissing`。隔离候选 venv 使用原 torch 包和独立 `triton-windows==3.7.1.post27`，MSVC、全图、禁用错误回落。指定高斯 `(128,256)` 的单个 MALA 映射完成冷态与同进程复用，配对 eager 的路径和事件通过。 | `output/followup-01/cuda-inductor-map/`、`output/compile-candidate-01/`、`output/cuda-feasibility-01/` |
| CUDA eager 剖分 | 预定高斯单映射与代理 JVP 捕获了 CPU/CUDA 算子事件。ODE 的全映射和 JVP 追踪触发 8 GiB 集合 RSS 护栏。下一次使用同一实际输入分别测完整映射和 JVP 的同步时间，只捕获一个 RHS 的算子事件。该检查完成且与 SciPy 独立路径和接受事件一致。 | `output/cuda-feasibility-01/`，含首次失败的 Job 观察与有界重做 |
| 分批和账本 | 880 项、31 个预定资格批次。首块 32 项。实际资格账本无尝试，因此 0 完成、0 失败、880 未启动。 | `output/followup-01/batch-order.json`、`output/qualification-accounting-01/` |

修复源 `4b17553d1e776478f01596585a39b8c6f115cf71`。quasi-DEER 在接受固定点前，把拒绝坐标设置为最近一次接受的状态或窗口基点。当这一步改变了坐标，额外核对分支和原归一化残差，再决定是否推进。Picard 在核对已确认前缀前做同样的拒绝继承。切换源的前后证据分别保存，未变更目标、提议比、接受规则或容差。额外重算计入前向调用和墙钟。复测读入两份原合成 ODE NPZ，并逐字节留存。历史冻结工作树与实验原件保持可读。

编译候选只用于有限可行性。新 venv 从自己的独立目录加载 Triton，通过 `.pth` 引用已冻结的本机 torch 和其他依赖。PyPI wheel 已用 `f5406230d7dbf6965bc4051fcad27b81c39ba4a4bfde06f494dd7ff4eb325a9e` 核对，原环境不安装包。编译缓存和原 Windows wheel 保留在本机。源码、命令、失败和摘要随交接包，候选 venv 和编译缓存不随 Git 传输。兼容性依据见 [Triton Windows 构建](https://github.com/triton-lang/triton-windows#3-pytorch) 和 [固定 PyPI 版本](https://pypi.org/project/triton-windows/3.7.1.post27/#files)。

高斯编译主程序写完结果后，Job 内只剩 MSVC 的 VCTIP 辅助进程。先通过只读 Job 句柄试停，Windows 返回访问拒绝。复核 PID、创建时间、绝对命令和实时 Job 归属后，仅终止该辅助进程。主命令真实退出码为 0。外层 208.64 秒包含辅助进程等待，保留在命令回执。单映射内部冷态与复用时间独立列于实际回执。ODE 首次追踪的 RSS 实测采样峰超护栏，保留原输出与停止。两目标的剖分来自额外开发调用。CUDA 事件跨度含内核提交间隙，不能当成 GPU 忙碌时间，不能与主机时段相加。

资格仍待首次策略的完整可运行实现和真实开发数据校准。64 步脚本的数据和计时口径适合调试，缺少规定的 W=8/32 探测、窗口微测量替代、独立拟合及校准输入、完整交付时钟和调用前预测持久化。真实和两档代理 ODE 仍缺经过核验的误差控制、确定性重算和后备求解。固定 RK4 及非有限隔离只能支撑本表的已测范围。还需受管的 4096 步四进程 NUTS 和两目标全路径的冷态/缓存编译对照。两个代理共 6 次 NUTS 预检、24 次资格 profiler、24 次技术演练、32 次首块和 880 项资格均未启动。24 次开发短探测内部执行来自同一开发夹具，另记账。

本机下载目录未发现独立转交的 `prospective-reference-input-candidate-v2.zip`。候选 logistic 的 CPU/CUDA 静态与路径检查需用 `input_transfer.py unpack` 核对 `281d00e3ea05071c30ca208f08ac00319ca7e02e01955ae14f6a61d23a0096f4`，再执行交接 README 的四条候选命令。其他合成检查已独立进行。Windows 机时、Mac 接收峰值、长期存储额度尚未确认，正式资源预测与容量回执尚未生成。本轮保留 SSD 观察值，没有以剩余磁盘代替四项预算。最终状态与原生活动记录在包内 `output/return-metadata-01/`。

## Mac 读取

用已核对的源码提交或附带 Git bundle，传输结果 tar、同名 `.tar.sha256` 与验证回执。先运行仓库的 `scripts/verify-windows-return.py`，随后在新目录安全解包。回放只需 Python、NumPy、SciPy，功能检查无需 torch/CUDA，并读取保存的输入和路径。

```sh
python -B scripts/verify-windows-return.py /path/to/windows-native-archive.tar
python -B scripts/prospective_plan/replay_component_paths.py /new/reception/output/self-transition-recheck-01 /new/replay.json
python -B scripts/prospective_plan/audit_qualification.py /new/reception/output/qualification-accounting-01/qualification_ledger.jsonl /new/reception/output/qualification-accounting-01 /new/qualification-accounting.json
```

回放要求 24 条路径的文件校验、所有接受事件、拒绝自转移和原容差都通过。各平台数值误差末位可以不同。若要重新生成 R 短链诊断，`scripts/prospective_plan/nuts_smoke_diagnostics.py` 接收保存的 `output/components-01/nuts-synthetic-smoke`、新输出路径和 `--rscript`。恢复工程首先从 `handoff/prospective-first-use-v1/CODEX-PROMPT.md` 第 4 步补齐执行链，再把 `qualification_batches.py` 的首块接入受管调度。结果包只交接已实际取得的开发和验收证据。
