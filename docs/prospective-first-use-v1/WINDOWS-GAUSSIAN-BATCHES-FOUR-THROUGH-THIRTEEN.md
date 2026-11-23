# Windows 高斯资格第 4 至 13 块

已使用干净提交 `dd6ad4da6c8dc838dbc38d2158a310a0eb025a94` 制备并独立复验第 4 至 13 块的 20 份四链输入。四角余下四块各 64 项，中间条件六块各 24 项，共 400 项。输入文件逻辑大小为 523,881,162 字节，位于 `output/gaussian-batches-04-13-inputs-01`。十个冻结哈希、20 条命令、退出码及一致的准备和复验输出保存在 `output/gaussian-batches-04-13-input-evidence-01`。固定输入准备未调用采样器。

控制器执行源码为 `69db6088a10f69ef088a711e816069e8cf31a16a`。等前序原生进程退出后，它复核第 3 块的 Job 终态、32 项任务和完整独立回放，再逐块核对原生校准、只读放行、实际执行及独立回放。最低成本校准复用第 4 步验收材料。第 4 块新增 128 维、65,536 行、1024 步的校准。中间两个成本各在 256 与 4096 步获得独立校准，在首个 4096 步批次之前使用三个实际 256 步输入封存逐工作流的预算预测。每个实测命令使用同一项目科学锁。已完成阶段的显式恢复仅核对原始命令、终态、日志与实时 Job 状态。发生失败或输出不完整时保留目录。

`output/gaussian-batches-04-13-controller-tests-02/tests.xml` 为 50 通过、0 失败、0 跳过，另有 18 条 torch JIT 弃用警告。测试 XML SHA-256 `a581eb4f305f88d4d80e473a0417a40235eb63fcd0530c83ebb2bf986874600f`。覆盖原资格分母、预算顺序、进程身份拒绝、复用校准与既有阶段零重算的接口。

控制器启动回执在 `output/gaussian-batches-04-13-launch-01.json`。2026-11-23 02:26 JST 已核对 PowerShell PID 22120、真实性能入口的前序 Job 以及处于等待的 Python 控制器。`output/gaussian-batches-04-13-campaign-01/intent.json` 已绑定固定源码和各输入封存，尚无第 4 至 13 块的资格调用。正式留出调用为 0。

05:39 JST，Logistic 开发校准以及 CPU/CUDA ODE 短路径已实际关闭。控制器从固定提交 `69db6088a10f69ef088a711e816069e8cf31a16a` 开始第 4 批所需的 `d=128,m=65,536,n=1,024` 开发校准。观测时同一原生 Job 正在执行 CPU RWM，已记录两个完整调用。原生启动观测 `output/gaussian-batches-04-13-high-calibration-observation-01.json` 的 SHA-256 为 `73e369b966350ef49463e306449833a2ab22c05e496de9a62159d0345c39f200`。该条件的资格主任务和正式留出调用均未启动。

从首份开发输入读取了原生 CPU RWM 顺序与 W32 的配对回执。实际 tape、接受数组哈希一致，独立核对覆盖每链 1,536 步，接受事件与拒绝自环均零失配。顺序和 W32 的 worker 墙钟分别为 11.065 和 13.640 秒，前向调用分别为 6,144 和 17,416 次。结果仅描述这一份开发输入。同一回执分列目标准备、采样、R 交付和余下的 worker 墙钟，并记录实际 Job 的瞬时采样 RSS。`output/gaussian-batches-04-13-high-paired-cost-observation-01.json` 的 SHA-256 为 `92164f26ec44ceef6e68af557804af81b19b3b6dac7ae7a17a5bcf1521588ede`。

05:54 JST CPU RWM 分组完成 60 个完整调用、9 个探测、0 失败。逐项终态审计覆盖全部 60 个工作流的丢弃段及保留段，接受事件和拒绝自环均零失配。分组记录的嵌套 worker 墙钟合计 854.945 秒，完整校准及外层 Job 仍在运行，CPU MALA 已接续。观测 `output/gaussian-batches-04-13-high-cpu-rwm-closed-01.json` 的 SHA-256 为 `db3cc51428cdaf8a8d6b44f88eadddb716dc62c493af7de8aa40b31ea32c4e04`。

CPU MALA 首份开发输入的顺序与 W32 均已完成。同一实际输入的接受数组逐字节一致，独立回放覆盖每链 1,536 步，接受事件和拒绝自环零失配。两臂 worker 墙钟为 29.505 和 228.899 秒，前向次数为 6,144 和 48,512，JVP 为 0 和 23,168。该配对只覆盖一份开发输入。回执 `output/gaussian-batches-04-13-high-cpu-mala-paired-observation-01.json` 的 SHA-256 为 `b40ddf76bb7b69427bc080124b256f2395b9a12817b427e05c0f43aa81988c54`。

06:09 JST CPU MALA 的三份拟合数据和六个工作流终态均已核对。三份实际 tape 的 SHA-256 与生成的 `fit.json` 一致，九份校准输入清单中的 tape SHA-256 独立。原生 Job 已进入第一份校准输入。当时整个高成本开发校准共完成 67 个完整调用、10 个探测，未记录失败终态。拟合封口证据 `output/gaussian-batches-04-13-high-cpu-mala-fit-closed-01.json` 的 SHA-256 为 `5d25c88af33411f9ac1433c73dffc0960e7674b079cccba8852e065e3a4cf2cf`。

06:31 JST，CPU MALA 的首份独立校准输入已完成顺序和五个窗口。实际探测与主 tape 的 SHA-256 各自核对，预测终态在基线启动前落盘，回执 `output/gaussian-batches-04-13-high-cpu-mala-preprobe-observation-01.json` 的 SHA-256 为 `0025d797de1b63617943a67843b36e36308b3417b7ee3ab001075ebe3551db09`。六种方式均通过独立路径核验，接受数组一致，拒绝自环零失配。顺序 worker 墙钟为 28.470 秒，五个窗口为 213.580 至 271.530 秒，每臂均未触发回退。单份输入的预测与实际比值保存在 `output/gaussian-batches-04-13-high-cpu-mala-first-family-closed-01.json`，SHA-256 `266a78a8d1e6dcdb904493c57ab65e6e70db7237529803b7dd7d14aad9a2a871`。观测时原生 Job 已进入第二份输入，整个高成本开发校准累计 73 个完整调用、11 个探测、0 失败。完整校准和独立终审仍待完成。

06:49 JST 第二份 CPU MALA 独立校准的顺序和五个窗口均通过原路径核验，接受事件一致、拒绝自环零失配、无回退。实际第二份 tape 与三份拟合 tape、第一份校准 tape 各自独立。预测在基线前落盘。第二份顺序 worker 墙钟为 29.412 秒，窗口为 214.183 至 270.567 秒，逐项比值和计数见 `output/gaussian-batches-04-13-high-cpu-mala-second-family-closed-01.json`，SHA-256 `04ea40fe945faa999dccaa51055d941d9250027f72adb09414b28750f0bf5cc5`。原生 Job 接续第三份输入，观测时高成本开发校准累计 78 个完整调用和 11 个探测，均完成且无失败终态。

07:12 JST 第三份 CPU MALA 独立校准的顺序和五个窗口全部通过每链 1,536 步路径核验，接受事件及拒绝自环零失配，未使用回退。实际 tape 与前两份校准及三份拟合的 tape 各自独立。预测回执先于顺序基线落盘。顺序 worker 墙钟为 29.240 秒，窗口为 210.090 至 266.868 秒。逐项回执 `output/gaussian-batches-04-13-high-cpu-mala-third-family-closed-01.json` 的 SHA-256 为 `5d2e5676622e446463e2b3e2029c247c47ceb371cff8cd974bdbda43b2b5ed4c`。原生 Job 随后进入第四份输入，实时观测有 5 个活动进程，整个高成本校准已完成 85 个完整调用和 13 个探测，未记录失败终态。

前三份独立 CPU MALA 单输入回执已逐份绑定。18 个工作流全部通过完整路径核验，接受事件和拒绝自环零失配。顺序每份为 6,144 次前向调用；五个窗口在三份输入中为 36,912 至 51,968 次前向调用及 18,432 至 24,576 次 JVP。各窗口相对同输入顺序实现的 worker 墙钟比中位数为 7.28 至 9.20。每臂采样与 worker 余下墙钟、原回执及 tape SHA-256 已列入 `output/gaussian-batches-04-13-high-cpu-mala-three-input-cost-observation-01.json`，SHA-256 `eb67fef07980449f695c63d5da33302a48578737a2211a184245d2c77086b7d9`。这只是预定九份独立校准中的前三份，统计范围限于本机这一 CPU 条件，额外采样为零。

07:33 JST 第四份 CPU MALA 独立校准的六个工作流均已通过。每链核验 1,536 步，接受事件及拒绝自环零失配，六臂均未回退。第四份实际 tape 与前三份校准以及三份拟合 tape 各自不同，预测在基线前封口。顺序 worker 墙钟 29.401 秒，窗口为 213.943 至 273.778 秒。回执 `output/gaussian-batches-04-13-high-cpu-mala-fourth-family-closed-01.json` SHA-256 为 `05672fbd6a22d25d336d7ef9e28604fc310a7155761aaf82b9beac6adc9226a1`。整个高成本校准累计完成 91 个完整调用及 14 个探测，未记录失败。原生 Job 有 5 个活动进程，正在执行第五份校准输入的 W4。

07:55 JST 第五份 CPU MALA 独立校准的顺序和五个窗口均通过每链 1,536 步的核验，实际 tape 与前四份校准及三份拟合各自不同，接受事件和拒绝自环零失配，六臂均无回退。预测终态在顺序基线前落盘。顺序 worker 墙钟 28.661 秒，窗口为 210.339 至 269.757 秒。回执 `output/gaussian-batches-04-13-high-cpu-mala-fifth-family-closed-01.json` 的 SHA-256 为 `2f59a25016d6685e2b96fa14beb80b76bfa9cfd7b9065b7337670e612ba5eaa0`。原生 Job 已进入第六份输入，整个高成本校准累计完成 97 个完整调用及 15 个探测，未记录失败。

同日上午按本机 PID、启动时间及完整命令行核对九个批次与回传控制器，均与原登记一致。观察回执 `output/qualification-controller-chain-observation-02.json` 的 SHA-256 为 `16d93a4d7ab4187d734efaab46d8ba81781813ed9b494a8b32f29f0e10531119`，包含相应子进程命令和前置控制器身份。这次核对未发起采样。

08:14 JST 第六份 CPU MALA 独立校准的顺序和五个窗口均通过每链 1,536 步的核验，实际 tape 与前五份校准及三份拟合各自不同。预测在顺序基线前封口。接受事件和拒绝自环零失配，未触发回退。顺序 worker 墙钟 28.872 秒，五个窗口为 210.373 至 267.272 秒。回执 `output/gaussian-batches-04-13-high-cpu-mala-sixth-family-closed-01.json` 的 SHA-256 为 `fd51ae449a817a672f5fe1d520b63ba880e549e5442131d80b4d110eb3416c9b`。原生 Job 已进入第七份输入的先行探测，整个高成本校准累计完成 102 个完整调用和 15 个探测，未记录失败。

回传规划器的实际只读清点已核对原高成本校准目录和当时最新的八份拟合、校准、成本及控制器回执。当时校准 Job 仍活跃，完整逐文件封存待任务结束。清点回执 `D:/workspace/ParallelBayes/output/prospective-return-planner-coverage-02/receipt.json` 的 SHA-256 为 `8b1dcd5914dbf1ff644e0e933e74006d1a0e0f1714fdb138339c7a1f4f76742b`。

08:36 JST，第七份 CPU MALA 独立校准完成顺序与五个窗口。每条链核验 1,536 步，接受事件和拒绝自环零失配，六种方式均无回退。实际 tape 与前六份独立校准及三份拟合分别不同。预测先于基线落盘。顺序 worker 墙钟 30.365 秒，窗口为 212.206 至 271.121 秒。回执 `output/gaussian-batches-04-13-high-cpu-mala-seventh-family-closed-01.json` 的 SHA-256 为 `e8700f05726cc658bec95f42c683ef6a1563629a8061183f1be63c00287a65be`。原生 Job 有 5 个活动进程，已进入第八份输入的 W4。高成本校准累计完成 109 个完整调用和 17 个探测，未记录失败。

09:19 JST，最后两份高成本 CPU MALA 校准均完成。第八、九份的顺序和五窗口分别通过每链 1,536 步路径核验，接受事件和拒绝自环零失配，未回退，预测均在基线前封口。

`output/gaussian-batches-04-13-high-cpu-mala-eighth-family-closed-01.json` SHA-256 `094438fe1b1f2b2cf906d15821d7dd3da7955dca5454b6af30465d53a5ee24a1`。

`output/gaussian-batches-04-13-high-cpu-mala-ninth-family-closed-01.json` SHA-256 `afb80b0a2952c2a5873b21c6804df30c048943e1ac97ecc7515a44b02cedc123`。

CPU MALA 分组的 60 个完整调用和 9 个探测全部完成，0 失败。完整调用的嵌套 worker 墙钟合计 12,020.282 秒，探针另计 234.037 秒，均不与外层墙钟相加。九份独立输入上，各窗口相对同输入顺序执行的 worker 墙钟比中位数为 7.28 至 9.26。组汇首次只读检查误比了 tape 文件与实际数组两种哈希；修正后分别核对 NPZ 清单和数组身份，并绑定全部原终态。该修正无采样调用，完整校准的独立重放仍待 CPU/CUDA 各分组结束。

`output/gaussian-batches-04-13-high-cpu-mala-closed-01.json` SHA-256 `2ec363a7a003c511415786d559c980e0a24f0f701fcb12773cee5ac881fec027`。

同一原生 Job 已接续 CUDA RWM。实际 RTX 5080 上的首份拟合输入，顺序和 W32 都以 torch.float64 驻留 cuda:0，配对数组一致，接受和拒绝自环零失配。两臂 worker 墙钟分别为 4.498 和 3.974 秒。单点 nvidia-smi 观测与配对费用同存。

`output/gaussian-batches-04-13-high-cuda-rwm-observation-01.json` SHA-256 `a0020bf264fe5b1137a0853693a1ff46ac857322c96a50fee31264d755dcbab0`。

09:45 JST，RTX 5080 上 CUDA RWM 组完成 60 个完整调用、9 个探测、0 失败。首份开发拟合的 CPU/CUDA、RWM/MALA、顺序/W32 共八个工作流均通过每链 1,536 步的独立审计。同核实际随机数组与接受数组在 CPU/CUDA 间相同，轨迹归档文件哈希存在差异。配对使用 float64，分别保留各臂计时和设备内存。

`output/gaussian-batches-04-13-high-fit-cross-device-observation-01.json` SHA-256 `1a64efdff5f34dcbc3dddb82245444c5212c984b23aabebbc27d7b2d7badf187`。

CUDA MALA 完成前三份拟合的六个调用，以及前两份独立校准各六个调用。前两份的顺序与五窗口均使用 cuda:0 和 torch.float64，独立核验接受事件和拒绝自环零失配，未触发回退。两份实际主 tape 分别与拟合和彼此独立，预测终态均先于基线。两份输入上 W32 的顺序/窗口 worker 墙钟比为 1.166 和 1.174，W64 为 1.484 和 1.492；W4、W8、W16 比值均低于 1。这里计的是两份输入上的执行器调用，首次使用全程费用由资格任务另计。

`output/gaussian-batches-04-13-high-cuda-mala-first-family-closed-01.json` SHA-256 `aa476d65113aa95d8e07f504524771f4e36680a31d18e0605403afb615defe38`。

`output/gaussian-batches-04-13-high-cuda-mala-second-family-closed-01.json` SHA-256 `37f3c6f8230efb98bf996ad61f79a98476b9b9ead6df0aa4a3dabb5598830d68`。

观测时高成本开发校准共完成 199 个完整调用、30 个探测，0 失败。原生 Job 有 5 个活动进程，执行 CUDA MALA 第三份独立输入的 W4。四组合独立终审和第 4 批资格放行仍待完成。

10:03 JST，CUDA MALA 前五份独立校准的 30 组工作流均通过每链 1,536 步的路径核验，接受事件和拒绝自环零失配，未触发回退。第三至第五份的预测先于基线封存。同一原生 Job 已执行第六份顺序基线，整个高成本校准累计 216 个完整调用、33 个探测、0 个失败终态。

`output/gaussian-batches-04-13-high-cuda-mala-third-family-closed-01.json` SHA-256 `f27a1a6b1ac502e2c93155cf30c7a84e18f0b1ff7a4ff128e931932e83cdfd69`。

`output/gaussian-batches-04-13-high-cuda-mala-fourth-family-closed-01.json` SHA-256 `e70f4a1f8ce856257f3e96328497bd0ec2fdf1ff8388f3219add60b080b01279`。

`output/gaussian-batches-04-13-high-cuda-mala-fifth-family-closed-01.json` SHA-256 `2e878d8bdc78e6020d9175f40f9eea1fd14a713c386a838c2b34d7085e279401`。

前五份独立输入的已保存埋点显示，W4 与 W64 的主机标量读取次数中位数分别为 3,864 和 333，采样段中位数为 143.41 和 21.47 秒，worker 墙钟中位数为 154.52 和 32.62 秒。同一组窗口调用的主机标量等待约占采样段中位数比例 89.8% 至 94.3%。这些等待区间可包含之前提交的 GPU 工作，属于采样时间内部，不能相加。W64 的已观测最大 Torch 分配量和保留量分别为 1,365,586,432 和 2,044,723,200 字节，分别绑定到实际结果。此处覆盖设备上的五份开发输入，正式性能剖析和资格执行待后续阶段。

`output/gaussian-batches-04-13-high-cuda-mala-host-wait-observation-01.json` SHA-256 `0e83750075988db779af5ced463c1f874de94665a64f618a9e1f9a8b0b875f64`。

10:32 JST，高成本开发校准与独立完整重放均正常结束，两个已命名原生 Job 经核对均已不存在。CPU/CUDA × RWM/MALA 四个组合各完成 60 个完整调用、9 个探测，累计 240/36、0 失败。独立重放重新核对全部冻结的输入、路径和终态，并等值重建四个校准阈值。第六至第九份 CUDA MALA 各六个工作流的独立回执保存在同级输出目录，接受事件及拒绝自环零失配。独立审计 SHA-256 为 54496e988bc818cadb615152fa129988fb0a3e2d2b84f33365b94ba6ffd5fb80。

校准终态回执 `output/gaussian-batches-04-13-high-calibration-closed-01.json` 的 SHA-256 为 `5de35dc077cef4021b68a48aeb50cc0d474d248fdf4da4fac2b6f9887a0d7e28`。

10:33 JST，第 4 批的只读放行使用相同执行提交，并绑定关闭的校准 Job、原独立审计及 64 个固定任务。输入封存 SHA-256 为 8a1d2c29bb78064789651e04cfa1c354f6bc9325bf76b6bcb383015c93569eed。原生采样入口的 intent 与只读合同一致，主要进程确认属于本批 Job。该批已完成 3 项、正在执行 1 项、60 项未启动。全资格表完成 131 项，正式留出采样为 0。

第 4 批观测回执 `output/gaussian-batches-04-13-batch-four-launch-observation-01.json` 的 SHA-256 为 `c7d95b79655ba70a86a2025ce6079b5cf655c01e5cbf83dfe0acebbae4512454`。

## 第 4 批首份四链输入

四种 CPU/CUDA × RWM/MALA 的 32 个预定调用均已保存独立路径审计，覆盖每链 1,536 步，接受事件和拒绝自环零失配。四组均实际读取同一冻结主 tape，对应的同核 CPU/CUDA 接受数组也逐字节一致。32 个调用各自的 R 交付均核对了 128 个变量及字节往返标识。首次使用档案先于相同组合的顺序基线保存；以被冻结的校准和探针结果复算选择。逐项回执文件名用下表组合对应的设备和核，形如 output/gaussian-batches-04-13-batch-four-cuda-mala-first-pair-observation-01.json。

| 组合 | 首次规则选择 | 探测秒 | 首次调用 worker 墙钟秒 | 直接顺序 worker 墙钟秒 | 回执 SHA-256 |
| --- | --- | ---: | ---: | ---: | --- |
| CPU/RWM | 顺序 | 2.001 | 13.738 | 11.933 | `bbbf7d4ef3d8bf696a5184586bf3dd6d7b8abcde262546f43c11f9c31236eb5f` |
| CPU/MALA | 顺序 | 25.414 | 53.510 | 29.241 | `25ef57b1c137cc69dca786a882c0507491ff4e18d28f433052d905c3d7738bc2` |
| CUDA/RWM | 顺序 | 0.390 | 4.784 | 4.452 | `591cf073eede89bd668a638f7a53b66c9d8a1228487e55008947558e9dbd6077` |
| CUDA/MALA | W64 | 8.085 | 32.700 | 48.097 | `0a067c5f86a3d7da32b2089ca4082215b39c3557de22f1810fa63118928bff11` |

探测属于首次调用的一部分，不能重复计费。上述比较对应一份四链输入。11:03 JST，第 4 批已完成 33 项、1 项正在执行、30 项未启动。全资格表已完成 161 项；正式留出采样为 0。第 4 批完整独立重放待两个输入的全部任务结束。

## 第 4 批完整终态

11:34 JST，本批 64 个资格工作流全部完成，0 失败，原生放行、采样和独立重放 Job 均已核对退出。重放覆盖每链 1,536 步，接受事件与拒绝自环零失配。最大归一化独立路径误差为 0.03172026，8 个首次使用选择均重新构造一致。首份及第二份 CUDA MALA 均选 W64，含各自探测的 worker 墙钟 32.700 和 32.444 秒，对照同输入直接顺序 48.097 和 48.153 秒。其余三组合的两份输入均选顺序，并保留实际探测、成本与不利结果。两份四链输入只作本批描述。

原始台账 SHA-256 `6858cea0da6f20162568550861afee229803f1e7189e3f431d7105c988368eca`，独立重放 SHA-256 `d91e7aee2b88f5edee14159fef4f52724a39192bdffbacd71da56ff236c2ca22`。终态回执 `output/gaussian-batches-04-13-batch-four-closed-01.json` SHA-256 `e9b704f4c1a8214e3f2d7ae2a70c962ff0480b619a09fcf45554695a9ff44655`。

64 个 worker 墙钟合计 3,656.422 秒，属于外层批次内执行费用。已采样进程集合 RSS 最大 2,091,118,592 字节，CUDA PyTorch 最大实际分配 1,365,586,432 字节、最大保留 2,042,626,048 字节。最低观测到的 D 卷可用空间为 1,350,226,128,896 字节。

资源回执 `output/gaussian-batches-04-13-batch-four-resource-observation-01.json` SHA-256 `d8c8914ebfa289f5010a7f16e52b207d883fdf3e36797e3e4c1bd4f2796b9883`。

第 5 批合同直接绑定本批台账及独立重放哈希，放行 64 个低成本高斯资格任务。新输入封存 SHA-256 为 `ebf17662a4e59a7bbd28ed9e7edf64d9a6a2549c772e45d6c32c81a14e41ad3f`。11:34 JST 原生 Job 已接续，已有 2 项完成且 1 项在运行。正式留出采样为 0。

## 第 5 批完整终态

11:40 JST，低成本高斯第 5 批 64 项全部完成，0 失败。两份固定四链输入各 32 项通过每链 1,536 步的完整重放，接受事件和拒绝自环零失配。路径归一化最大误差 0.03017580，8 个首次使用选择全部可复算。两份输入的 CPU 两核均选顺序，CUDA 两核均选 W64，无回退。CUDA RWM 的直接顺序/首次使用 worker 墙钟比为 1.348、1.337；CUDA MALA 为 1.581、1.557。所有配对及探测费用保存在回执，结果仅描述本批两份输入。

原始台账 SHA-256 `ea0be4d34b3de394d0dbc313124867a7276a93b87e9d3c3de87bb50cfec16204`，独立重放 SHA-256 `6f57ec4252cd24118b23a7e3d68fdf1ac800d4e82a1dc9e872371cb4ac963c9b`。终态 `output/gaussian-batches-04-13-batch-five-closed-01.json` 的 SHA-256 为 `5b17a6a216fdc7f22950cd969ac2c56317b48bfd215836343f27dc378505a269`。

该批 64 个 worker 墙钟合计 316.442 秒，已采样进程集合 RSS 最大 1,610,362,880 字节，CUDA 最大实际分配 73,346,048 字节、最大保留 75,497,472 字节。

资源回执 `output/gaussian-batches-04-13-batch-five-resource-observation-01.json` 的 SHA-256 为 `a986bc743275556b0bf8454b4a6489d2eef459ca1013c6d335f5de87fab6fda9`。

第 6 批只读合同通过，绑定上述台账、重放和 `3323699347a2e04f20e2649d218da050f1523cea2cda644a609f37a5f5475ec7` 输入封存。原生控制器已接续 64 项，核实主要进程 PID 12936 与原生 Job 归属。前五批共完成 256 项，尚有 624 项，正式留出采样为 0。

## 第 6 批完整终态

11:47 JST，128 维、256 行条件的第 6 批 64 项全部完成，0 失败。两份四链输入均通过每链 1,536 步的完整独立重放，接受事件和拒绝自环零失配。路径最大归一化误差 0.02580225，8 个首次使用选择全部可复算。CUDA RWM 对两份输入均选择 W64，直接顺序/首次使用 worker 墙钟比为 1.207 和 1.268，其余三组均选择顺序且计入探测成本。两份输入均未回退。

原台账 SHA-256 `2d6a3e41b930321cadb07435c26ad1330c646bc582943a5ab297af1febe376f3`，独立重放 SHA-256 `eddd330802c5f37898cb43537d1f6a444cbc25476f24244d0de294acfbce53f6`。终态回执 `output/gaussian-batches-04-13-batch-six-closed-01.json` 的 SHA-256 为 `d268ec7032b4e36bfc475e191285bc77d4171abfed8a6adaccd7e467bfd1f693`。

64 个 worker 的嵌套墙钟合计 384.636 秒。已采样进程集合 RSS 最大 1,659,052,032 字节，CUDA 张量最大实际分配 94,976,512 字节，最大保留 100,663,296 字节。

资源回执 `output/gaussian-batches-04-13-batch-six-resource-observation-01.json` 的 SHA-256 为 `fbaa46a6914f77486f4075359bde2961fceac346c25a44ad05202b015d0c0cee`。

第 7 批只读合同绑定第 6 批台账、重放及输入封存 `a17cdf5adb67f87d6ead3576fbb7dfc83548d11fdb7348978b57f9746548af4c`，放行 128 维和 8 维各一份 65,536 行输入，共 64 项。已核对主要进程 PID 19424 的创建时间、命令和原生归属。观测时前六批 320 项完成，正式留出采样为 0。

## 第 7 批完整终态

12:31 JST，第 7 批 64 项全部完成，0 失败。8 维与 128 维条件分别使用一份 65,536 行四链输入。独立重放核验每链 1,536 步，接受事件与拒绝自环零失配，最大归一化路径误差 0.02410372，8 个首次使用选择均重新构造一致。两条件各一份输入的 CUDA MALA 均选 W64，直接顺序/首次使用 worker 墙钟比分别为 2.320 和 1.487。CUDA RWM 在 8 维选 W32，在 128 维选顺序。其余 CPU 组合均选择顺序并计入每次探测；八个首次使用调用均无回退。

原始台账 SHA-256 `e6e3f06daff2489514e154318d1139fd4383b71c3f46a6b97db7e5092c17586f`，独立重放 SHA-256 `863e24af0c7ad496a8cbe6dd1cd57f516e044423b631d1db5331de205e59a775`。终态回执 `output/gaussian-batches-04-13-batch-seven-closed-01.json` 的 SHA-256 为 `0df41c8f34105765dd3e72add2bf5f71084cc694308d1ae36a8e89d27d83068b`。

64 个 worker 嵌套墙钟合计 2,581.377 秒。已采样进程集合 RSS 峰值 2,095,112,192 字节，CUDA PyTorch 分配、保留峰值分别为 1,365,586,432 和 2,042,626,048 字节。

资源回执 `output/gaussian-batches-04-13-batch-seven-resource-observation-01.json` 的 SHA-256 为 `80042987d70875c87845660ab56f6471ad7aa65bd223a7a2c002617509ef5e16`。

七批四角资格的 384 项均已结束。后续 496 项资格未启动，正式留出采样为 0。第 8 批前须分别完成 128 维 16,384 行与 8 维 2,048 行的 256 步独立校准。前者在同一冻结源下已启动原生 Job，观测时完成 11 个调用和 1 个探测。这些开发调用单独计数。

中间条件启动回执 `output/gaussian-batches-04-13-intermediate-calibration-observation-01.json` 的 SHA-256 为 `df8ac0877a134a76eca03eeccec097ca92f88f04ec0053b93068811fdb2cca18`。

## 中间条件的 256 步开发校准

13:20 JST，128 维、16,384 行的开发校准四个 CPU/CUDA × RWM/MALA 组合各完成 60 个完整调用和 9 个探测，总计 240/36，0 失败。采集与全路径独立重放的原生 Job 已核对关闭。重放覆盖四个校准组合并逐项重建阈值。

终态回执 `output/gaussian-batches-04-13-mid128-n256-calibration-closed-01.json` 的 SHA-256 为 `cfe524522fcb444d053448235e7547e91eaca7991140e99ae7f739e0f5b14714`，独立审计 SHA-256 为 `ead38b7c717fb5e19bd6da28514742b1248485f9fb9519dc34c2d1346121f1e7`。

同一控制器已接续 8 维、2,048 行的 256 步开发校准。已按原生归属、PID 1836、创建时间及命令确认其主进程。在 8 维校准及其独立重放通过后，第 8 批才可放行。资格台账仍为 384 项完成、496 项未启动，正式留出采样为 0。

13:39 JST，8 维、2,048 行的 256 步开发校准也已完成 240 个完整调用与 36 个探测，0 失败。两个原生 Job 已确认关闭，四组合独立重放和阈值重建通过。回执 `output/gaussian-batches-04-13-mid8-n256-calibration-closed-01.json` 的 SHA-256 为 `91148bea89c3680fea1e692948c7a138e5c21b99a68750006016d281b5fcc872`。第 8 批的 24 项只读合同绑定两组开发审计和第 7 批原始终态，随后才开始资格调用。

## 第 8–10 批完整终态

第 8、9、10 批各 24 项，顺序执行和独立重放均已核对结束。两种中间高斯条件各三份 256 步资格输入，共 72 项、0 失败。每链复核 768 步，接受事件和拒绝自环均零失配。24 个首次使用决定全部用存档重建。终态与资源回执在 output 顶层，文件名以对应英文批次结尾。

| 批次 | 最大归一化路径误差 | worker 墙钟合计秒 | 终态 SHA-256 | 资源 SHA-256 |
| --- | ---: | ---: | --- | --- |
| 8 | 0.01436030 | 135.939 | `a0f9c6990129b8fc11f12b7d9095864d53ad1de9e7004710b1b97475396d3df0` | `cec31e5f3ba6f7275b36178f01d6fff19ed1f2d38142bb7a68f3e5966691d85f` |
| 9 | 0.02402549 | 134.629 | `557ef39ae96b5eed8fbf01d8e670b2af42ec1e47248f94d99b65e7425e88c6c4` | `e68e25cff5893bbdfce9bf836be09cf39f276bc7a073fabff81ccc17964c34fd` |
| 10 | 0.02354130 | 135.443 | `54cd310534439af87432c70acd3a17107ef58448d54149dd9508b083183496dc` | `103f13fdc8fe8dec4e08bec6c6375a6f16a01da58404970b7c80e5aa17ecb8b2` |

13:47 JST，全资格表 456 项完成、424 项未启动。原生驱动已开始第 11 批前的 128 维、16,384 行、4096 步新开发校准，主进程 PID 308 已核对，适用相同共享锁、冻结源与原资源保护。两种长预算校准及短链预测是第 11 批的前置条件。正式留出采样为 0。

## 中间条件的 4096 步开发校准

13:59 JST，128 维、16,384 行条件的 CPU RWM 已完成 60 个完整调用、9 个探测，0 失败。全部 60 个工作流的原独立审计覆盖每链 4,608 步，接受事件和拒绝自环零失配，R 交付回执各有 128 变量。分组核对逐个对应九份独立 tape 的六条实测路径，预测先于基线，并从存档精确重建校准阈值。完整调用嵌套 worker 墙钟合计 687.810 秒，探针 19.261 秒，最大归一化路径误差为 7.2305e-7。

`output/gaussian-batches-04-13-mid128-n4096-cpu-rwm-first-family-closed-01.json` 的 SHA-256 为 `a1673384d7d08240d920bc68f53264fa8a46217a0186a7237a684db3a55f5593`。

`output/gaussian-batches-04-13-mid128-n4096-cpu-rwm-closed-01.json` 的 SHA-256 为 `20a4e46b5ac032501008085a9d34ddba7b1831865f50b387ac8324faf2d14a94`。

14:08 JST，CPU MALA 的三份拟合完成。顺序和 W32 的六个调用均通过每链 4,608 步独立路径核验，接受事件和拒绝自环零失配。三份实际 tape 文件哈希逐份核对，并确认不占用九份独立校准清单身份。拟合输入上顺序 worker 墙钟为 25.728–25.779 秒，W32 为 142.787–144.394 秒，顺序 18,432 次前向且无 JVP，W32 为 140,544–141,952 次前向和 68,352–69,376 次 JVP。

`output/gaussian-batches-04-13-mid128-n4096-cpu-mala-fit-closed-01.json` 的 SHA-256 为 `971afea5e5dc4773d8949a4c48105abb869e52c35ca50931db8387dd66d394b3`。

原生 Job 已进入 CPU MALA 第一份独立输入并完成先行探测。该观察时点整个 128 维 4096 步开发校准已结束 66 个完整调用、10 个探测，未记录失败。完整校准和后继预算放行仍待完成。资格表保持 456 项完成、424 项未启动，正式留出调用为 0。

14:33 JST，4096 步 CPU MALA 前两份独立校准各完成顺序和五个窗口，共 12 个完整调用。实际主 tape 与拟合及彼此独立，两次探测均在基线前落盘。每链 4,608 步的独立核验、128 变量 R 交付、接受事件和拒绝自环均已逐项核对，未使用回退。两次顺序 worker 墙钟分别为 26.112 和 25.782 秒，窗口范围分别为 125.580–172.030 和 124.761–172.083 秒。计时限于这两份开发输入。

回执 `output/gaussian-batches-04-13-mid128-n4096-cpu-mala-first-family-closed-01.json` 的 SHA-256 为 `25033a5e73cb8736abfc2a5a3dcc57e80b804875dc2ac9b329e3bb40e7a1570e`。

回执 `output/gaussian-batches-04-13-mid128-n4096-cpu-mala-second-family-closed-01.json` 的 SHA-256 为 `db27d88f70fa927e423078b0b54620fa68da175c6ced8ce159fd75586584d984`。

同一原生 Job 已完成第三份探测，正在执行第三份顺序基线。128 维长预算校准累计 78 个完整调用与 12 个探测，未记录失败。全资格表已完成 456 项，第 11 批仍待前置校准和预测，正式留出为 0。

14:59 JST，4096 步 CPU MALA 第三、四份独立校准通过顺序与五个窗口，共 12 个完整调用。两次预测均先于对应基线封存，各次核验每链 4,608 步、128 个 R 交付变量、实际随机数组、接受事件和拒绝自环。接受与自环零失配，无回退。四份已结束独立输入的主 tape SHA-256 均不同。第三、四份顺序 worker 墙钟分别为 25.763 和 25.670 秒，窗口范围为 124.650–173.271 和 125.382–171.926 秒。

回执 `output/gaussian-batches-04-13-mid128-n4096-cpu-mala-third-family-closed-01.json` 的 SHA-256 为 `e020978a8ce57b967e5f490eb42b4a9514a834d2b5749e95da7c2378a5d52f24`。

回执 `output/gaussian-batches-04-13-mid128-n4096-cpu-mala-fourth-family-closed-01.json` 的 SHA-256 为 `0c25add001fa3d459a7602d1ccde5c7f71623ef33d249a134ca988718551ce35`。

本预算、目标和 CPU 条件的前四份独立输入上，顺序/窗口 worker 墙钟比范围为 0.149–0.208。逐输入的冻结预测与实测继续保留。原生 Job 正在执行第五份 W4，累计 91 个完整调用、14 个探测，未记录失败。正式留出为 0。

16:04 JST，128 维长预算 CPU MALA 开发组合完成 60 个完整调用和 9 个探测，0 失败。第 5 至 9 份独立输入各自的六臂证据另存为同前缀的 family-closed 回执。组汇核对 12 份实际 tape 身份、逐臂独立路径、接受、拒绝自环、R 交付和先行预测，并精确重建阈值。最大归一化路径误差 0.04565232，完整调用和探针的嵌套 worker 墙钟分别为 7,308.369 和 69.923 秒。九份独立输入上窗口的顺序/窗口 worker 墙钟比中位数为 0.149–0.207。

回执 `output/gaussian-batches-04-13-mid128-n4096-cpu-mala-closed-01.json` 的 SHA-256 为 `8b4dba947056fd3a19e088b9861149f2c88dd7c3af23561f9487775389461fc0`。

16:10 JST，CUDA RWM 完成 60 个完整调用和 9 个探测，0 失败，实际张量为 cuda:0、torch.float64。完整调用嵌套 worker 墙钟合计 399.128 秒，探针 19.072 秒。相同 Windows 主机、目标、输入和执行方式的 CPU/CUDA RWM 配对共 60 组，实际随机数组与接受数组均一致，逐臂独立路径核对通过。九份独立输入的同臂 CPU/CUDA 墙钟比按臂描述，顺序中位数 1.335，W32 中位数 1.979。

回执 `output/gaussian-batches-04-13-mid128-n4096-cuda-rwm-closed-01.json` 的 SHA-256 为 `bc1e370465805b3c17ec9ed7a82403ce5511f7a879cb5b1c8380cb207f889148`。

回执 `output/gaussian-batches-04-13-mid128-n4096-cpu-cuda-rwm-paired-observation-01.json` 的 SHA-256 为 `5a9c5e40301db9547f5051a8ad33fc2d1a27fd566de16bf7de6c904a87572dd2`。

16:11 JST，原生 Job 有 5 个活动进程，正在执行 CUDA MALA 第一份拟合输入的 W32。128 维长预算校准累计完成 181 个完整调用和 27 个探测，未记录失败。通过四组合完整独立重放后再接续 8 维校准。资格表 456 项完成、424 项未启动，正式留出调用为 0。

17:06 JST，RTX 5080 的 4096 步 CUDA MALA 完成 60 个完整调用、9 个探测、0 失败。三份拟合的实际主 tape 和顺序/W32 接受事件一一配对。全组独立审计核验每链 4,608 步、接受事件、拒绝自环和 R 往返，阈值精确重建。完整调用嵌套 worker 墙钟合计 3,283.632 秒，探针 44.203 秒。汇总辅助检查初次沿用了 CPU 标签，按原始 CUDA 标签更正后通过，未触发采样。

回执 `output/gaussian-batches-04-13-mid128-n4096-cuda-mala-fit-closed-01.json` 的 SHA-256 为 `7cc8049bfcacdf6f5f396b9e7d9a4bb4461eb9ca929301b8975e4ef55ae486fc`。

回执 `output/gaussian-batches-04-13-mid128-n4096-cuda-mala-closed-01.json` 的 SHA-256 为 `5dd79bfce0d420d0eee3374521cf2ba7e6562a03d84d7f4cb18b5131f685566e`。

使用同一 Windows 主机与固定核的 60 组 CPU/CUDA MALA 共享实测随机数组，接受数组全部一致。对九份独立校准输入，直接顺序的 CPU/CUDA worker 墙钟比中位数为 0.631，同臂 W32 为 4.813。CUDA 窗口的主机标量等待占采样段的中位数比例为 64.6% 至 77.7%，等待可包括此前提交的 GPU 工作。实际最大 Torch 分配 446,751,232 字节、最大保留 616,562,688 字节。各臂用时、主机计数和失败检查保存在配对回执。

回执 `output/gaussian-batches-04-13-mid128-n4096-cpu-cuda-mala-paired-observation-01.json` 的 SHA-256 为 `81c7b86c3ba70104a3338d1070069d7ec213ff50a5ac4c383168ecb30121e54b`。

17:08 JST，128 维、16,384 行的 4096 步四组合校准累计 240 个完整调用与 36 个探测，0 失败。完整独立重放确认输入、路径和校准可复算，审计 SHA-256 为 `be4e6796c3edd95a5b656fbdadff63933fd5603694107cf481ec8ca310ed8802`，采集与重放原生 Job 均已确认关闭。

回执 `output/gaussian-batches-04-13-mid128-n4096-calibration-closed-01.json` 的 SHA-256 为 `c4f22b4a5e1fd6b63be4d86a1585ae890bbd2ca2414aa91f1c2c06bf5ad4e65d`。

同一控制器已进入 8 维、2,048 行的 4096 步开发校准，主进程 PID 6352 经创建时间、命令行和归属核实。第 11 批等待 8 维校准及两种条件的短链预测。全资格表 456 项完成、424 项未启动，正式留出为 0。

17:55 JST，8 维、2,048 行的 4096 步开发校准完成 240 个完整调用与 36 个探测，0 失败。两个原生 Job 已核对关闭，四组合的完整独立重放通过。回执 `output/gaussian-batches-04-13-mid8-n4096-calibration-closed-01.json` 的 SHA-256 为 `b7084bb71cf9ce3dc6331e2562e0ae42ee145893d11385fed530ed3cbc8371d5`。

第 11 批放行核对使用两个分别封存的 256→4096 预测。每个模型的预测读取第 8–10 批三份实际独立输入上的首次使用和顺序执行，共 24 条锚点与 8 个工作流估计。这是冻结的预测分母；用于核验的脚本初次误把 W32 也计入，按原规定修正回原分母后通过。两份预测均在第 11 批采样前完成，门槛同时绑定两个 4096 步校准和冻结输入。回执 `output/gaussian-batches-04-13-batch-eleven-forecast-gate-observation-01.json` 的 SHA-256 为 `9c13a11dd0a7ebd158217010528a99471ff7d5bf0170de2ed7cd62ca4260b078`。

## 第 11–13 批完整终态

第 11、12、13 批各 24 项，合计 72 项全部完成，无失败。每链核验 4,608 步，接受事件和拒绝自环零失配。24 个首次使用选择全部由独立回放复算。三批依次引用前一批的台账和重放，并继续绑定同一份短链预测。

| 批次 | 最大归一化路径误差 | worker 墙钟合计秒 | 终态 SHA-256 | 资源 SHA-256 |
| --- | ---: | ---: | --- | --- |
| 11 | 0.02653403 | 432.236 | `7dede72ca209b9fcb961049e5db894731b08a06a112bbf812a2baa672c8efb36` | `ac6ccc26073d3e804b4f2f221ce72da2ac8876c62981923a272fd7d0cfbf0555` |
| 12 | 0.03219854 | 428.454 | `f1e2ee56b42d225e310e5a2748aadbe03f0e99a8a746f6523217d5bab1e92f16` | `97108d1800d341600c2d0fe1bb20d5de8cce762d00876921075e42ea649b4011` |
| 13 | 0.03983609 | 431.113 | `fdf4292ce17b70cf73ce6784f385ab0a03eccd5c8e5089bf88d6b3e2c265c278` | `c799a8370fa89d4154a07f569aebb95b3f94b0ff2450f416c96cb4fd8335ec71` |

高斯四角 384 项及中间条件 144 项全部完成。第 4–13 批冻结控制器退出码为 0，原生回执 `output/gaussian-batches-04-13-campaign-exit-01.json` SHA-256 `0706035c07b2a6d6a093de02687fbd493a95f8cff5a1eb072f339d5a700aa6c3`。第 14 批分层代理入口已核对绑定第 13 批原台账和独立重放，原生 PID 14504 已按归属、创建时间和命令行核实。18:20 JST，第 14 批已完成 5 项、1 项运行中；全资格表共完成 533 项，正式留出采样为 0。
