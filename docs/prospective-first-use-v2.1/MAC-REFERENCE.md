# Mac 端参考值与输入核对

2026 年 12 月 13 日，Apple Silicon，macOS 27.2.1。沿用提交 `c08010077577bd47e4e52b95f10ac599577793fd` 中的参考程序、原始数据清单和数值证据。新增[静态核对脚本](../../scripts/first_use_v21/mac_readiness.py)及[回归测试](../../tests/first_use_v21/test_readiness.py)。本次新运行只包括固定点评估、历史区间重建和合成夹具测试。两个模型的正式调用均为零。

## W1 水井数据

- 已匹配固定版 posteriordb 的 8 件上游文件及原求积协议绑定的 8 份源码和清单。核对 3,020 行观测、距离除以 100、截距及斜率的平坦先验。31 个距离同时观测到两种结果，原来的可积性证书仍成立。
- 在原参数空间的 4 个固定点，用独立表达式复算 Bernoulli 对数似然及梯度。最大绝对差分别为 4.55 × 10⁻¹³ 和 3.98 × 10⁻¹³。目标标识为 `1fbe37b8e300f91afb72f1e22faeced36ad153ea5fdf88c008f78ced541ee0cc`。
- 复核 [Gauss 与 Simpson 两套存档结果](../../benchmark/analysis/outputs/w1-reference-enclosure-v1/README.md)的二进制球、有理端点与交集。截距、斜率、两项平方、0 米和 100 米的换井概率、斜率为正的概率共七项均达标。重建的[七函数区间表](../../benchmark/analysis/outputs/w1-reference-enclosure-v1/report/reference-intervals.csv)与存档逐字节相同。本次未重做积分。旧的拟合和损失排序不计入新研究。
- Windows 后续接入真实 W1 时应在原坐标核对同一目标与七个函数。计算坐标变换后须反变换再估计函数值。合成代理与真实 W1 分开登记。斜率为正的概率参考区间严格大于零，若新样本没有观察到该事件，仍报告经验零值及未定义诊断。

## 分层 logistic

候选输入沿用[既有数据、先验、分层初值与传输包](../prospective-first-use-v1/FORMAL-REFERENCE-PREPARATION.md)。独立复核观测生成、包内字节及每链 4 个同层候选，10 条链初值互异。JAX CPU/x64 与 NumPy 解析实现核对全部 10 个起点，密度差的最大误差为 6.82 × 10⁻¹³，梯度最大绝对误差为 1.14 × 10⁻¹³。总体位置、组间尺度及 128 组等权平均概率通过 30 项逐点检查。

合成夹具在第 200 步事务提交前中断，旧检查点保持完整。错链恢复被拒绝，重复恢复新增步数为零。100、300、1,000、2,000 步跨进程恢复与连续执行的逐块轨迹、随机流和诊断字节一致。该夹具预热发散 5 次，保留期发散和最大深度命中均为零。

另外通过十链合成调度、R 诊断、1,000 至 8,000 步逐档续跑及拒绝条件演练，延长测试使用受控的模拟诊断触发条件。常量函数诊断保持未定义。新静态核对的 3 项单元测试及既有参考敏感性的 6 项测试均通过，失败 0、跳过 0。这些检查没有估计正式后验精度。旧的参考启动器仍绑定 v1 的 880 项资格记录，正式参考链需另行绑定 v2.1 的完整资格、容量和冻结证据。

## 本地重放

从工作树根目录执行。令 `OUT` 指向主工作区的 `output`，`RUN` 指向已创建的全新空目录，`RS` 指向可用的 Rscript，`TESTPY` 指向主工作区的 `.venv-completion/bin/python`。本次使用 Python 3.12.14、JAX 0.6.2、BlackJAX 1.2.5、Diffrax 0.7.0、NumPy 2.2.6、SciPy 1.15.3、R 4.6.0 和 posterior 1.7.0，核对参考锁文件的 21 个包版本。测试环境另有 pytest 8.4.2。

~~~sh
PY="$OUT/mac-reference-candidate-v1/venv/bin/python"
CAND="$OUT/prospective-reference-input-candidate-v2"
"$PY" -B -W error::RuntimeWarning scripts/first_use_v21/mac_readiness.py \
  --candidate "$CAND" --archive "$CAND.zip" \
  --wells "$OUT/targeted-followups-v1/w1-portable-rebuild-v1/inputs/external" \
  --output "$RUN/targets-final"
"$PY" -B tests/first_use_v21/test_readiness.py
"$PY" -B tests/prospective_reference/restart.py logistic "$RUN/logistic"
"$PY" -B tests/prospective_reference/test_formal_runner.py "$RS"
"$PY" -B tests/prospective_reference/test_diagnostics_undefined.py "$RS"
"$TESTPY" -B -m pytest -p no:cacheprovider -q tests/prospective_reference/test_reference_sensitivity.py
~~~

首轮点验的 NumPy 矩阵乘法在本机产生运行时警告，已改成逐元素相乘后求和，开启警告即失败后复核通过。参考环境未安装 pytest，参考敏感性测试用独立测试环境执行。两个环境均未改动。

本地证据目录为主工作区的 `output/v21-mac-readiness-01/`。摘要绑定本次原件，含运行路径、时钟或进程信息的回执在新目录重放时会变化。

| 原件或报告 | SHA-256 |
|---|---|
| 静态核对脚本 | `fc6f0fa439d4767e5b9bff2e246bb75f29cadc707a573d163a5363fcb3cceb85` |
| 原 W1 完整证据包 | `c1bf12eb937ba57582647c7eb81cea21d01b6f204e1305d459cdc1175bd368d1` |
| 七函数区间表 | `12153f910b64e4147c8e32a5c945347011556555f9ac0d498b5a5ffab342f925` |
| `targets-final/checks.json` | `92e5f3ac79aef6ebd7bf366fdef8c6798af03491f03445366041c273221d6660` |
| `targets-final/logistic-preflight.json` | `87b0721051f3c00a27a5ab4149383198ed8e2254f5ebbb1f759707c5d0795a0a` |
| `targets-final/logistic-audit.json` | `67e54bf54845d83e7d9c3936213ea2d7b7d17cb54894d3ebbc6ad0ce1deef522` |
| `logistic/receipt.json` | `624710a85d54d3086c123cce7d5ead7b53199c6073c858c82e63422bd19116e4` |
| `formal-runner.json` | `c697ed5c07697ede91b097c2884bb1cb63c721586bff2266cede755eee29e304` |
| `undefined.json` | `8407ebdfd44a2068702320d5dba92342a65473a95aaedc6b216dc9eff26419b3` |
| `spool-scan.json` | `078568f6bc1708402b07464ccf3bea2de07d42edf208426bf11a92f87b323b21` |

## Windows 旧证据接收状态

根据 [Windows 回传索引](../prospective-first-use-v1/timings-20261213/RECEPTION-INDEX.json)，94 包共 97 个块，合计 1,349,488,326 字节。按索引目录名及块名检查项目工作区，跳过 Git 内部目录，不跟随目录符号链接，也不展开压缩包。找到 30 个与旧测试同名的候选文件，匹配大小和 SHA-256 的块为 0 个。尚待用私下传输的原件复核历史 ODE 轨迹。此项与新增 114 次 Windows 开发及提前资格任务分开记录。
