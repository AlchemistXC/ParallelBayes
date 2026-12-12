# v2.1 第一阶段移交前的 Mac 验收

2026 年 12 月 13 日，分支 `codex/first-use-v2-design`。决策初稿 `a9449e9`，修订后的[决策稿](DECISIONS.md)、实现与 Windows 离线包使用提交 `b066e237737a2c2ef2504af53793a6431fd12a8d`。本次追加验收记录，不改变交付软件身份。

## 范围和结果

本机为 Apple M6，32 GiB，macOS 27.2.1。测试使用 Python 3.12.14、NumPy 2.2.6、SciPy 1.15.3、PyTorch 2.13.0 CPU、R 4.6.0、posterior 1.7.0、jsonlite 2.0.0 和 PowerShell 7.5.4。所有采样演练均使用独立的合成测试流。Windows 实际调用、正式输入执行及正式参考链启动均为零。

| 检查 | 结果 |
|---|---|
| 新目录解包、源包校验、离线克隆、连续两次只读启动 | 均通过，均列出相同的 90 次调参和 24 次提前资格。Mac 上实际启动被拒绝 |
| 离线检出的 v2.1 与 Torch 后端测试 | 122 通过，0 失败，0 跳过。18 条 PyTorch JIT 弃用警告 |
| 完整任务清单与[机时表](TIME.md) | 10,570 个唯一标识，首 114 项匹配启动器，机时表逐字节复现 |
| 初版网格合成演练 | 96/96 完成并复核，共 589,824 次转移。高斯与分层的 MALA 均触及网格上界，按规则暂停继续选参 |
| 修订网格合成演练 | 90 次调参、12 次 CPU 提前资格模拟、6 次合成水井代理，共 108/108 通过，失败与回退均为 0 |
| [逐任务独立复核](mac-recheck.json) | 108/108 的 NumPy 全路径、R 往返字节及新进程重算诊断均通过 |
| [同输入路径对照](mac-pairs.json) | G64、分层及水井代理各两核、两个窗口，12/12 与对应顺序轨迹一致。检查了目标、输入及随机数组摘要、逐步接受事件和状态容差 |
| 最终交付计时边界抽查 | G8 顺序 MALA、分层代理 RWM W32、水井代理 RWM W64 共 3/3 交付并独立复核通过 |

修订网格的 663,552 次转移含 338,770 次拒绝。接受事件和拒绝自转移失配均为零，逐坐标误差与允许误差之比最大为 0.027282 以下。高斯指示函数 `z_above_one` 在 61 次演练中的尾部有效样本量不可定义，其中 `t-g128-rwm-2-5` 的 R̂、主体有效样本量和均值 MCSE 亦不可定义。全部原样保留。诊断可重现性与链的收敛性分别评价。

初版上界触发后，用原测试流和独立 NumPy 递推对三个模型、三份输入及四个扩展系数做了 36 次探索。MALA 最终候选为 0.35、0.7、1、1.4、2.2。修订后合成高斯的 RWM 与 MALA 系数分别为 2.4、1.4，分层为 3.2、1.4。以上仅说明演练未再次触发边界复核，Windows 将用独立流重新选择。

第二轮演练期间收紧了拒绝自转移的逐位检查，并将研究用轨迹归档移到常规交付终点之后。上表的 108 次独立复核全部使用交付版检查，另用交付版执行三次计时抽查。Mac 并发演练的时间不用于 Windows 定价。G64 上 MALA 从 W32 到 W64 的求解轮数从 913 降至 629，实测采样时间从约 435 秒增至 478 秒。受同时运行的其他工作影响，这两次观测只用于提示重新定价的必要性。

## 重放方法

在交付提交的检出根目录，将 `PY` 和 `RS` 设为上述测试环境的解释器绝对路径。R 要能加载 posterior 与 jsonlite。本次另设置了 `R_LIBS_USER` 指向工作树下的 `output/r-v21-lib`。将 `OUT` 指向全新空目录。机器相关时钟与个别浮点末位可随环境变化。

~~~sh
PYTHONPATH=r-package/inst/python "$PY" -B -m pytest -p no:cacheprovider -q tests/first_use_v21 tests/windows/test_torch_backend.py
"$PY" -B scripts/first_use_v21/inventory.py "$OUT/inventory.json"
"$PY" -B docs/prospective-first-use-v2.1/estimate.py > "$OUT/time.md"
cmp "$OUT/time.md" docs/prospective-first-use-v2.1/TIME.md
"$PY" -B tests/first_use_v21/rehearse.py --root "$OUT/run" --jobs 3 --rscript "$RS"
"$PY" -B scripts/first_use_v21/recheck.py --rehearsal --root "$OUT/run" --output "$OUT/recheck.json" --rscript "$RS"
~~~

同输入对照在每个模型与核内比对工作目录下 `result.json` 的 `task.input_sha256`、`target_id` 和 `tape_sha256`，再以 `phase1.check_pair` 比较顺序与各窗口的 `path.npz`。首轮旧网格保留在本地 `output/v21-full-mac-01`，第二轮在 `output/v21-full-mac-02`。两轮重用部分测试输入，不可合计为独立重复。

## 交付与后续

| 资产 | SHA-256 |
|---|---|
| ParallelBayes-v2.1-Windows.zip，62,697,575 字节 | `dda1469cfd861d9041e93eca7744003b57c03682fc631b16c6f730b3b8bcf9c2` |
| source.bundle | `f723c9b033ea6dae46df77c82e9f710fa898a1a0bf62e06e9f5c431f488bcfa3` |
| v21-inventory-final.json | `9ef95d4458cb678c5ed7a16a5951e4d3312f132af3bc588ff265b43ced19d85a` |
| v21-full-mac-01-recheck-worker.json | `ce40b07ae0b86b223e806b149af5f038d15b3638d3b632a9ba645a3ef623de80` |
| mac-recheck.json | `49eedd6aa66d6a16d16eef0b92519c956761e9661b33b36835c048abc6edd235` |
| mac-pairs.json | `d0a6c3db2c173c172b6345a241b7bbef2cd51a9b3cfbf21aa16e57e3c04bb765` |

[Mac 参考值和续跑证据](MAC-REFERENCE.md)另列。旧 ODE 私有证据仍缺 97 个块，独立于第一阶段。原生 Windows 的 Job、驱动、CUDA 轨迹、计时及存储须在目标机器验收，按[执行说明](../../handoff/prospective-first-use-v2.1/README.md)和[一键提示词](../../handoff/prospective-first-use-v2.1/CODEX-PROMPT.md)操作。114 项通过后先复核 16 组路径对照、24 项单价及剩余资源，后续 10,456 项保持待审。正式参考和正式主比较依赖新的资格证据与协议冻结。
