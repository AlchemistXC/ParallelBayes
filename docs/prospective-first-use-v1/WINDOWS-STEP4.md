# Windows 第 4 步与早期资格回传

实测源码记录于 `6f17dc0108b66cab663af8f32960fa637321fb35` 的祖先提交。观测时间 `2026-11-22T15:45:10.336498+00:00` UTC。
原始设计、上一轮归档、私有候选、历史结果和原有冻结 Python 环境保持独立。
本次只使用原生 Windows 11 和实际 Ryzen 7 9800X3D / RTX 5080。正式留出任务启动数为 0。

## 第 4 步

| 校准组合 | 完整交付 | 失败 | 仅探测 | 实测误差分位 |
|---|---:|---:|---:|---:|
| cpu-mala | 60 | 0 | 9 | 1.73994 |
| cpu-rwm | 60 | 0 | 9 | 0.0782215 |
| cuda-mala | 60 | 0 | 9 | 1.51822 |
| cuda-rwm | 60 | 0 | 9 | 0.700137 |

高斯代表条件固定为 d=8、m=256、保留 1024 步及固定核丢弃 512 步。每组合 3 份拟合和 9 份校准使用独立实际输入。
记录冷启动、密度准备、64 步顺序/W8/W32 探测和五窗单轮微测量、同步、采样与 R 交付。
探测进程先持久化预测，随后启动配对基线，五窗实测含独立冷态探测。NumPy 路径审核单计。
未发生其他预算或目标的覆盖验证。固定交付开销仅在 1024 档估计，下一预算需单独识别逐样本费用。
留存初次 NPZ 写入冲突和退出日志，修复后在新目录使用同一分组构造测量。它不计入独立拟合输入数。

CPU ODE 静态与故障验证结果为 `True`。常规、快动力学及两种后备检查的点数见 `cpu-static/receipt.json`。
CPU DOP853 和 RK45 备用尝试使用相同误差标准。域内超限走更大预算和独立后备方法，持续失败进入隔离。
数学零密度的拒绝来自显式限定支持的合成夹具。普通对数坐标代理的参数域保持全实数。
本机 CPU/CUDA ODE 窗口路径应用同一 PyTorch float64 自适应细化规则，分组保留失败与计时。独立 CPU NUTS 用受限预算的前向灵敏度求解。

- logistic 长链 NUTS 3 完成、0 失败或部分保存、0 未启动，3 份从原始保存块重建的 R 联合诊断通过。每组需四个单线程 spawn worker，各 1024 预热、4096 保留步。
- ode 长链 NUTS 3 完成、0 失败或部分保存、0 未启动，3 份从原始保存块重建的 R 联合诊断通过。每组需四个单线程 spawn worker，各 1024 预热、4096 保留步。
- 原 ODE 第三份的部分链和观察文件完整保留。使用逐字节相同的实际输入及原种子从头重放，单列尝试 02，不增加独立重复。

第 4 步实际各命令退出码 `{"calibration-audit": 0, "cpu-static": 0, "nuts-smoke": 0, "nuts-ode-1": 0, "nuts-ode-2": 0, "window-cpu-normal": 0, "window-cpu-fast": 0, "window-cuda-normal": 0, "window-cuda-fast": 0, "compile-gaussian-sequential": 0, "compile-gaussian-quasi_deer": 0, "compile-ode-substep": 0, "nuts-ode-3-attempt-02": 0}`。
复核及后续批次命令退出码 `{"portable-tests": 0, "ode-replay": 0, "compiler-replay": 0, "logistic-1-r-replay": 0, "logistic-2-r-replay": 0, "logistic-3-r-replay": 0, "ode-1-r-replay": 0, "ode-2-r-replay": 0, "ode-3-r-replay": 0, "release": 0, "rehearsal": 0, "rehearsal-replay": 0, "first-block": 0, "first-block-replay": 0}`。
保留编译和 eager 剖分原日志。ODE 编译证据覆盖单个 RK4 子步及其方向导数。整条轨迹以 eager 执行。

## 依次验收的两批

- rehearsal：24 完成、0 失败、0 未登记。账本 SHA-256 `cf72ca131b25cdaa256e5ab265214f44ee44ee2ccf0bdd0ab6339c960fe9e688`。
  从保存输入重放 24 条路径，新增采样调用 0。回执 SHA-256 `ef26d4aec83f157db8124afe7535573cca81b7bc130a31850dbe90eb977eca42`。
- first_block：32 完成、0 失败、0 未登记。账本 SHA-256 `a3b0f0585ab80d95a935f61ec33b305965e3c4d1437ca6dc559e9668f6dd4842`。
  用保存的实际输入独立重放 32 条路径，接受事件和拒绝自转移失配均为 0。原回执与解包后重建回执 SHA-256 一致，均为 `e4d419e52e281aaa6518eea26d36123dabec6f586b1f56523c8d3b65dd28c99b`。新增采样 0 次。
- 整体第 4 步门槛 `True`。首个问题 `None`。缺项 `[]`。
- 880 项资格全集和正式协议各自仍需后续确认。容量额度与候选 ZIP 的独立传输未在本轮签发。

## Mac 独立接收

核对 tar、同名 SHA-256 文本、源码 bundle 和提交。使用仓库内只读验证工具，解包到新目录。
归档源路径的前缀为 `output/`。所有回放命令都使用存档数组，不启动采样。

```sh
python -B scripts/verify-windows-return.py /transfer/archive.tar
python -B scripts/prospective_plan/audit_real_calibration.py /reception/output/step4-calibration-02 /analysis/calibration.json --replay
python -B scripts/prospective_plan/replay_step4_ode.py /reception/output/step4-ode-01 /analysis/ode.json
python -B /reception/output/replay-step4-compilers.py /reception/output/step4-ode-01 /analysis/compilers.json
python -B scripts/prospective_plan/replay_long_nuts.py /reception/output/step4-nuts-01/replicate-1 /analysis/nuts-logistic-1 --model logistic --rscript /path/to/Rscript
```

对于有完整终态的 ODE 长链，同一入口使用 `--model ode`。失败和未执行保持原类别。
两批各自形成闭合回执后，从解包路径运行：

```sh
python -B scripts/prospective_plan/replay_early_gaussian.py /reception/output/step4-early-batches-01/rehearsal /analysis/rehearsal.json
python -B scripts/prospective_plan/replay_early_gaussian.py /reception/output/step4-early-batches-01/first_block /analysis/first-block.json
```

封存后命令和包校验另存相邻回执。Mac 独立接收结果需另行实际验证。
