# Windows 资格证据增量回传

早期完整包继续按各自 SHA-256 和源码 bundle 验证。后续增量可直接从 Windows 原始证据目录选取成员。`compact_transfer.py plan --include` 使用原路径读取文件，生成按文件与按块的 SHA-256。接收目录保持相同的相对路径。发送端每次只生成一个块，接收端验证并写入新目录。已有的完整包和正在运行的冻结检出保持独立。

## Windows 实测

从工作盘选取四份已保存回执，包含首轮归档核验、第 2 批关闭、第 3 批 CUDA 校准观测及 R 重算登记。实际写入并接收 3 块、4 文件、10,664 字节。重复接收第 0 块新增字节 0，发送与接收端的 SHA-256 逐件相同。未创建全量 tar。此项实测覆盖搬移机制和这四份文件，Mac 独立接收和后续大原件仍待执行。

- `D:/workspace/ParallelBayes/output/prospective-transfer-check-01/report.json` 的 SHA-256 为 `cb493d5fc0994b100a56e5eee2fe79f23ca8a776d19e40af26b7f88a3c15c8a5`。同目录保存实际 CLI、退出码、块和接收凭证。
- `output/qualification-increment-transfer-tests-02/tests.xml` 的 SHA-256 为 `fedfd7c9538c8b2dd11fa8b2ca800f991626bd4d6ae4843449c72b1181444aac`。17 个便携用例通过、0 失败、0 跳过，含整目录、增量成员、缺块、损坏、残片恢复与第一次接收后的零写入重放。

## 128 项时点的私有中期增量

`output/private-transfer-02-supplement-02/windows-native-20261122T213440Z.tar` 为 460,800 字节，SHA-256 `0054b7eeafb32afd91c126ac891cf295a6fe5ce4868fa5f9a823bbbf81750e6b`。逐成员验证和独立 Windows 目录安全解包均通过 22 个文件。解包回执 `output/private-transfer-02-supplement-02/extraction-verification.json` 的 SHA-256 为 `45d0d6750154aa5e2581451725aae4b871a87357b07d8561d4029ea4544f50dc`。包内绑定首轮资格原始包、已关闭阶段的回执、资源观测和新增源码。更新的源码 bundle 为 204,783 字节，提交 `0bb6effcac48fef67ebe7094dec8d2ed59654394`，需要先前完整源码 `e2b264f0240d5068ce954386cf0e198b313edeed`，该前置条件经实际 `git bundle verify` 核对。原始轨迹和实际随机数组继续保存在各自原目录，Mac 独立回放仍待原始资产传输。资格该时点为 128 完成、752 未启动，正式留出采样为 0。

## 源目录和范围

增量以 `D:/workspace/ParallelBayes/pfu/output` 为源根，清单及块放在该根外的新目录。为避免改变计时条件，只在所选来源的原生 Job 已关闭且主机共享锁可用时计算完整清单或传输大块。优先纳入每批原始调用、输入封存、运行器与独立核验日志、失败及中断尝试。单独保存依赖锁和源码 bundle。工作树、虚拟环境、账号凭证、候选与私有技能包不在这一合成交付增量内。

| 范围 | 相对于 `output` 的主要根 |
|---|---|
| 第 3 批 | `gaussian-corner-03-inputs-01`、`gaussian-corner-03-evidence-01`、`gaussian-corner-03-calibration-01`、`gaussian-corner-03-execution-01`、`gaussian-corner-03-results-01`、`corner-three-qualification-closure-evidence-01` |
| 第 4 至 13 批 | `gaussian-batches-04-13-inputs-01`、`gaussian-batches-04-13-campaign-01`、`gaussian-batches-04-13-input-evidence-01` |
| 第 14 至 16 批 | `logistic-proxy-inputs-01`、`logistic-proxy-input-evidence-01`、`logistic-proxy-calibration-01`、`logistic-proxy-qualification-campaign-01` |
| 第 17 至 25 批 | `ode-proxy-inputs-01`、`ode-proxy-input-evidence-01`、`ode-proxy-worker-native-01`、`ode-proxy-qualification-campaign-01` |
| 第 26 至 31 批 | `gaussian-longest-inputs-01`、`gaussian-longest-input-evidence-01`、`qualification-budget-1024-anchor-01`、`qualification-auxiliary-4096-inputs-01`、`qualification-auxiliary-4096-calibration-01`、`qualification-auxiliary-4096-execution-01`、`longest-qualification-campaign-01` |
| 剖析、最终对账和诊断 | `compile-candidate-01` 的运行时文本、`profiler-qualification-plan-01`、`profiler-qualification-results-01`、`qualification-closeout-01`、`qualification-r-readback-01` 及其原生 Job 回执 |

先用对应的 `*-launch-*.json`、`*-exit-*.json`、Job 日志和 JUnit 确定实际尝试及路径，补入这些成员。若某项未启动，记录原因和缺失范围。待源静止后逐卷核算待发块与接收制品的实际空间。选择、配额与未发成员应随最终清单交付。

## 全程回传清单

`scripts/prospective_plan/plan_qualification_return.py` 读取原生关闭回执、原合并账本和每批原账本。它先检查同一共享锁和原生 Job，再制备逐组分块清单。第 3 批起每份账本资产必须出现在清单中且字节哈希一致。先前两批的完整包以原校验清单关联。缺失分组资产按原文件名登记。`RETURN-INDEX.json` 绑定该范围、终态计数、源码 bundle、账本哈希和所有分块清单。窗口和采样调用数均不因此增加。

实际 Windows 预检用同一原生共享锁执行。在 4,096 步校准持锁期间，归档入口返回 `HostBusy`、退出码 1，未生成输出目录。同次 `--inventory-only` 只读列举实际工作盘路径。原命令及日志位于 `D:/workspace/ParallelBayes/output/prospective-return-planner-preflight-01`，回执 SHA-256 `02b2402db69201afe64f4ab0009d911faf4dbbf999db2b48e9f119aa5da40a69`。便携回归 20 通过、0 失败、0 跳过，JUnit SHA-256 `036e7503a3d7b6ebff7e7415af4b361e32115ab49e3129e9ecb4341917ab70a1`。实际全量清单仍待原 Job 结束。

在两台机器都按校验和核对源码 bundle 后，Mac 可在新的 `checked-source` 目录导入 `HEAD`。检出的完整提交应等于索引 `source_commit`。

```sh
git init checked-source
git -C checked-source fetch "$bundle" HEAD
git -C checked-source checkout --detach FETCH_HEAD
git -C checked-source rev-parse HEAD
```

## 接收与重放

在 Windows 使用相对成员列表，例如 `--include gaussian-corner-03-results-01 --include gaussian-corner-03-execution-01`。正式回传时提供该增量的全部相关成员、实际源码身份和 `plan` 输出的 `manifest_file_sha256`。块序号从 0 起。

```powershell
& $pbPython -B scripts/windows/compact_transfer.py plan --root $pbSource --output $pbManifest --include gaussian-corner-03-results-01 --include gaussian-corner-03-execution-01
& $pbPython -B scripts/windows/compact_transfer.py emit --root $pbSource --manifest $pbManifest --manifest-sha256 $pbManifestSha --index 0 --output $pbPart
```

在 Mac 从收到的源码启动。将 `$received` 设为全新接收根下的 `output` 目录，以保留原生资源回执所绑定的归档相对路径。每块核验后按序接收至同一新目录，接收完才执行最终 `verify`。只读科学回放另用新分析目录。原始数组和数值失败均由原成员保存。

```sh
python -B scripts/windows/compact_transfer.py ingest --manifest "$manifest" --manifest-sha256 "$sha" --index "$index" --chunk "$part" --output "$received"
python -B scripts/windows/compact_transfer.py verify --manifest "$manifest" --manifest-sha256 "$sha" --output "$received"
python -B scripts/prospective_plan/replay_early_gaussian.py "$received/gaussian-corner-03-results-01" "$analysis/batch-03.json"
```

逐批 R 重建按 [资格状态与回放说明](WINDOWS-QUALIFICATION-PROGRESS.md) 执行。合并账本以各接收树共同父目录作 `--artifact-root`，传入 `reconcile_qualification_batches.py` 的 `--batch 编号=相对目录`。由该工具重绑定各批的资产路径，避免为全量对账再复制一个原始树。对账只报告 880 个预定任务的实际尝试、失败和未执行项。正式留出采样启动数为 0。

## 384 项时点的四角元数据增量

`output/private-transfer-corners-04-07/windows-native-20261123T033447Z.tar` 为 1,372,160 字节，SHA-256 `7267bef22924b2f8026646fc8deae6e22e58b5ede442d37c94d4b4010305a470`。第 4 至 7 批的 256 项台账及各批原生终态、独立重放报告和资源观察均纳入。Windows 对 37 个成员逐件验证、解包至新目录并按原清单重新取哈希。解包回执 `output/private-transfer-corners-04-07/extraction-verification.json` 的 SHA-256 为 `b37b3158e67b69ea928d338bee6c9b6c433b3bc28c86e6f4872346d4864a20b2`。

增量源码 bundle 为 17,985 字节，SHA-256 `6f813438f58782831b0114c943d2790d11c4dca84fb9d303df5a0a526cfb9489`。实际 `git bundle verify` 以及解包后的二次核验确认头 `a6e6378f4cef4b2ef5eb2a5c0b7f63b05421781e`，前置 `0bb6effcac48fef67ebe7094dec8d2ed59654394` 由上一私有元数据包提供。四角累计 384 项完成。这个包只含元数据和源码，工作流原始数组仍位于 Windows 原目录，待有界传输和 Mac 独立重放。

## 576 项时点的元数据增量

`output/private-transfer-batches-08-16/windows-native-20261123T101230Z.tar` 为 1,382,400 字节，SHA-256 `5e3f4f8353654fd9b19bbf2233dff045dd70472caca85638e0bb02c8125725d9`。包含第 8–16 批新完成的 192 项台账、独立重放、原生终态、资源回执、两份短链预测及首条常规 ODE 拟合的只读摘要。Windows 对 83 个成员逐一核对并安全解包到新目录，再验证大小和 SHA-256。解包回执 `output/private-transfer-batches-08-16/extraction-verification.json` 的 SHA-256 为 `7e34a8a3a03aad0320e2de7af77ee311af1253ab04a19f2e2acc7cce6e1c4109`。

增量源码 bundle 为 13,285 字节，SHA-256 为 `db3d09bf3d1e48d75979ce29d2a1fa36e162b7c55a49d59bd59dc32ea0b95b59`，HEAD `0ed2297d045f5aa8359ae65d35a00610c48fe9f6`，前置 `a6e6378f4cef4b2ef5eb2a5c0b7f63b05421781e` 由第 4–7 批元数据增量提供。原始轨迹和 R 二进制待有界传输。该包保存本机核验的元数据和源身份，Mac 独立原始回放仍待完成。

## ODE 开发证据增量

`D:/workspace/ParallelBayes/output/prospective-ode-fit-proofs-return-01` 保存顺序拟合的关闭回执、窗口 32 的配对输入以及运行中日志前缀佐证。`ode-fit-proofs.json` 的 SHA-256 为 `7c2599d655c50afcb07f071301976d5418a6d83bdad5fe63cdcf2509e6fc0576`。单块 `ode-fit-proofs.block` 为 17,798 字节，SHA-256 `9e6c52e8a03d8fcd286a01e0fc1a7dd8c1a9d0c638719b3456a1f43a8bfc6222`。Windows 新目录接收并核对三个文件，重复接收写入 0 字节，三文件的大小、SHA-256 和修改时间保持一致。首次外层检查误读分块字段，已保留失败记录并从原清单继续，清单与原件均未重建。`DELIVERY-SHA256.json` 的 SHA-256 为 `026d9cd05323d752608f1983356c76118c45b2e6655980933de7142b4fa71fb7`。

该增量的源码 bundle 需要第 8–16 批元数据增量提供的 `0ed2297d045f5aa8359ae65d35a00610c48fe9f6`。bundle HEAD 为 `2b82c245c5dd6055928704d3e76da5ecc9e60963`，SHA-256 为 `045f85d48a119a5b8fb34e1bdf6287adba704bf9ec1ba881126eaa3b9e3172a1`。Mac 可按前文命令接收块 0，使用上述清单文件的 SHA-256 与全新接收目录。该块只含三份回执，所引用的开发轨迹与资格原始数据由后续 ODE 数据组提供。

收到完整 ODE 数据组后，先验证冻结输入。对每个有原始终态的资格批执行只读重放。以下为第 17 批的目录形状，两个分析输出均须选用新路径：

```sh
python -B scripts/prospective_plan/ode_proxy_inputs.py verify "$received/ode-proxy-inputs-01"
ode_batch="$received/ode-proxy-qualification-campaign-01/batch-17/results"
python -B scripts/prospective_plan/replay_early_gaussian.py "$ode_batch" "$analysis/batch-17-paths.json"
python -B scripts/prospective_plan/replay_qualification_diagnostics.py --batch 17 --evidence "$ode_batch" \
  --output "$analysis/batch-17-r" --rscript "$rscript" --r-library "$rlib"
```

路径入口也会用独立 SciPy 重算 ODE 交付中的 `hare_t20`，R 入口另行重建诊断。第 17 批原始数据尚待前置校准，因此当前只完成了回执的 Windows 搬移校验。

### 首份已关闭 ODE 配对的原始路径增量

`D:/workspace/ParallelBayes/output/prospective-ode-first-pair-raw-return-01` 保存实际随机数组、两条路径、决定和终态共 17 个成员。Windows 已从独立目录重读，两条实际轨迹的接受事件零失配，重复接收写入 0 字节。单块为 1,751,710 字节，SHA-256 为 `2fa70d81417d7c5202c168478051c5b5bf57a03f7c9eb58080cb4d7d56939837`。`path-replay.json` 的 SHA-256 为 `d713f3b8589e86d2e041ebc07fe7b12a7c797d9a2733044131fe1deb302a5154`。完整小包清单 `DELIVERY-SHA256.json` 的 SHA-256 为 `4898c0bc34dd946a5f608d5ae2c69f150c00ac0cba6be9755cc363b92077bb97`。

增量源码 bundle 的 HEAD 为 `386527c2d0fa6b68343a8b0cb752ff06f7740420`，前置为 `2b82c245c5dd6055928704d3e76da5ecc9e60963`。bundle SHA-256 `c43862f67b81c7a2ea869106ed57aa002f07ee19c5b49732e3a34f6480ffac26`。在 Mac 执行 `READ-ME-FIRST.md` 中的两条只读路径回放前先建立新的分析目录。路径增量的核验范围含原数组、原路径以及每步接受事件和拒绝自环。R 诊断二进制和求解日志保留在原 Windows 目录，随完整 ODE 数据组交付。Mac 独立接收和路径复验仍待实际执行。

第二份配对的增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-second-pair-raw-return-01`。17 个成员共 1,764,057 字节，单块 SHA-256 为 `07b98a5d2e47a1bd7a83de800b27834bee26c74e095e59475f5ca2bbbba35672`，清单 `path-replay.json` SHA-256 为 `f2de5cdb91b9e06d6cdf1df3ea4461e6ac18f4e6a4fd024c876aeac5521622d3`。Windows 从独立接收目录核对实际输入和两条原始路径，重复接收写入 0 字节。`DELIVERY-SHA256.json` 的 SHA-256 为 `56427d3957cea486cfaa1aeaebfb80dddef9445b34933518f49ef456fa2ef878`。

第二份源码 bundle 的 HEAD 为 `90be584b1c99a32eba6411cf0fc12d76efdde05a`，前置为第一份路径增量的 `386527c2d0fa6b68343a8b0cb752ff06f7740420`，bundle SHA-256 为 `c2115d6e19592db04cf5ee336dce6343158df580a15250621b273567b0a046ec`。包内 `READ-ME-FIRST.md` 绑定第二份原始输入和两条完整路径的 Mac 只读回放命令。Mac 仍需实际执行。两份小包分别使用独立接收目录，原始 R 二进制和求解波继续随完整 ODE 数据组保存。

第三份增量 `D:/workspace/ParallelBayes/output/prospective-ode-third-pair-raw-return-01` 共 23 个成员、1,773,682 字节。单块 SHA-256 为 `d54ca31198451329dda3c0296ce41789b0bc2bd0a98f39b46b702f3bb48c287e`，`path-replay.json` SHA-256 为 `19ecaee84ac4533ec695bb4ed0260fefe0611dae816386332bf4ed174b96376f`。Windows 已搬移校验两条新路径、三个独立输入的原拟合回执、`fit.json` 与首份校准预测。重复接收写入 0 字节。`DELIVERY-SHA256.json` SHA-256 为 `37597426a33f6881c63054c134c18fc56f0248ab2b84fca503140d987f27c90d`。该增量包含配对基线不可变的启动回执，随后发生的基线数据仍在原执行目录。

前三份拟合的原始文件补充包位于 `D:/workspace/ParallelBayes/output/prospective-ode-fit-terminal-supplement-return-01`。已按六个拟合终态逐文件核对早期路径包中缺少的 54 个原件，包括求解日志、R 二进制、诊断及进程日志。补充计划共 55 个成员，单块 56,184,088 字节，SHA-256 `3a51142deaaa570e7fe71e9b8a3d783b5449b2f23cf208f757bf252ec5859ef8`。传输清单 SHA-256 `9256aa777564376e4074f8e9b92f11e4fdb64a9b62d711040092609fccbce720`，交付清单 SHA-256 `e9a7be0803b46a63feddb7eb44ba4ad9c985246cae81e4e069e17b428cc5e7a4`。Windows 独立接收核验通过，重复接收新增 0 字节。接收命令见补充包的 `READ-ME-FIRST.md`，首份校准预测还需原清单第 4 包的实际输入。

通过原目录终态、48 个原回传计划和补充包逐项核对了 52 次完整轨迹与 8 次独立预测的 854 条文件绑定，覆盖 11 份互不相同的实际随机数组。覆盖回执 `REPLAY-COVERAGE.json` SHA-256 为 `2b99c86eb24693f5def0065ce875e01195d8fdb3f8236b13855d8cdfe2dd4e88`。这是回传清单及原件绑定核验，Mac 独立接收和复验仍待执行。补充包保留原回传顺序，新增采样为 0。

随后直接从 Windows 的三个原接收目录和补充接收目录读取并核验三份实际拟合输入、六个终态和其绑定的 78 个文件，包含补充包的全部 54 个原件。六份 R 二进制往返逐字节一致，诊断哈希与原结果一致。回执 `output/ode-normal-n1024-cpu-rwm-fit-terminal-readback-01.json`，SHA-256 `f0d72461055da4dc3cf4be3ada7010be413eecc9d76ac5ec34b39db25806d93f`。该操作未产生新采样或科学重放。

第三份增量 bundle 核对 HEAD `4cfa0e9b15853a680286d282c4056ff6b4579574` 和前置 `90be584b1c99a32eba6411cf0fc12d76efdde05a`，SHA-256 为 `02f7a9e868523f459d637d3696d7e84005f1ed3cfe0fc2977911c8b56f8aa610`。包内含实际只读接收与回放命令。三份增量仍待 Mac 实际接收和复验。

### 首份 ODE 校准顺序与窗口 4 增量

`D:/workspace/ParallelBayes/output/prospective-ode-first-calibration-w4-return-01` 保存 49 个原始成员，包括预测探测、共用实际输入、顺序与窗口 4 的路径、求解波、R 二进制和完整终态。单块为 11,261,694 字节，SHA-256 `0fba70c7440b8f7598b8479a0c492e02b2035867b11cf52469b4fc0444c0a8bf`；`calibration-w4.json` 的 SHA-256 为 `98980303d2ff17647faa92ec9ca243b08d7a5989bf74af56596afd7fd0089789`。Windows 已在短路径的新接收目录核验 49 个成员。重复接收写入 0 字节，所有成员与生成的接收清单共 50 个文件的大小、哈希和修改时间保持一致。原长路径接收及两次外层断言的失败记录随包保留，沿用原清单与块完成核验。

执行源码固定于 `6e0cb2b31548d22130f10d883075d9d0962431d2`。包内 `READ-ME-FIRST.md` 给出源 bundle、准确的接收参数和两条独立 SciPy 回放命令。Mac 的实际接收与复验仍待执行，本包只覆盖首份校准输入的两条完整路径。

同一开发输入的 W8 增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-first-calibration-w8-return-01`。18 个成员包含 W8 的原始路径、求解日志、R 往返、执行与独立审计终态和配对回执。单块 7,068,684 字节，SHA-256 `c7e96b410ba1fd98b698752cd32f151d27c0d865e8549f296747a062b768facd`；`calibration-w8.json` SHA-256 `355fba3edebbb4850528aeb98a0701bdf8e73f81a9f798f4efedf267cfd035a7`。Windows 在独立目录逐件核验，重复接收写入 0 字节，18 个成员及接收清单大小、哈希和修改时间一致。增量依赖上一包提供的实际输入和基线，Mac 两包各使用独立接收目录，按新包 `READ-ME-FIRST.md` 配对执行只读回放。

同一输入的 W16 增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-first-calibration-w16-return-01`，同样包含 18 个成员。单块 9,587,630 字节，SHA-256 `ed78d2162243437dfd72ccb098af33026102d407910ff26d77fef1b5cc8091a0`。`calibration-w16.json` 的 SHA-256 为 `5c34447efc198939cf78fbbf67a52969b4656a0a6ea641c538eeda6a27d3359d`。Windows 独立接收核对全部原件，重复接收新增 0 字节，含接收清单的 19 个文件均保持原大小、哈希和修改时间。Mac 端仍需实际执行说明中的接收与回放。实际随机输入沿用 W4 包中的 `calibration-1`；源码 bundle 以前一 W8 增量的源码头为前置提交。

W32 增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-first-calibration-w32-return-01`，包含 20 个成员。除 W32 原始路径、终态、R 二进制、求解日志及配对回执，还保存重复短探测与冻结批次依赖的只读回执。单块 14,976,721 字节，SHA-256 `3b487a3cbdd255b077d023dd0aa008dd20d4ef9c7e2e4282331081600a197505`。传输清单 SHA-256 `21ea1d5eec8d5d373db94112ae3ab6435b970c3b1ecd53e909eeda811af2dd4e`。Windows 接收逐件核验，重复接收新增 0 字节，原成员与接收清单均保持大小、哈希和修改时间。Mac 实际接收与回放依照包内命令，实际输入仍由 W4 包提供，源码 bundle 以前一 W16 增量为前置。

`D:/workspace/ParallelBayes/output/prospective-ode-return-catalog-01/CATALOG.json` 汇总截至 W32 的七个私有增量。Windows 核验 77 项包文件、七个原块及全部 Git bundle 的前置和分支头。七个增量有 162 项成员记录，块总计 48,184,178 字节，目录仅保存索引和接收说明。索引 SHA-256 为 `68090807973a2db031c7e4b302094c2b93db639d752a369638c754c6f7bfd62f`。Mac 可据索引依序取回源码与原块，W8/W16/W32 共用 W4 包的输入；Mac 独立复验仍待执行。

W64 的独立增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-first-calibration-w64-return-01`，共 20 个成员，含原始 W64 调用、求解前缀复核和首份输入的五窗实测汇总。单块 26,778,547 字节，SHA-256 `fc7c21738811c596230f6e7b002a9281600a0e3c12a6dbe1850085568f9f9c0b`，传输清单 SHA-256 `3e762efcae4a5e106c2ab29277367b4045fae46c6a668358643e50ae9e86ef51`。Windows 搬移逐件核验通过，第二次接收新增 0 字节，20 个成员及接收清单大小、哈希和修改时间一致。Mac 可在 W32 源增量之后按包内说明取回，W64 使用 W4 包的同一输入。Mac 的实际回放仍待执行。

第二份校准的顺序基线增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-second-calibration-baseline-return-01`。31 个成员包含新实际数组、基线前预测、顺序路径、求解波、R 二进制、终态及 W4 的启动绑定。单块为 5,293,444 字节，SHA-256 `0aecf891dfbb7ffd04717649fcb18b3216245234c305d925ec49e55b7f737cd1`，传输清单 SHA-256 `0fa0f102325f1bfa6ed592301c4cd159271ab76deef7ae2f431359ba27a09fed`。Windows 从独立目录逐件核对，重复接收新增 0 字节，含生成清单的 32 个文件大小、哈希和修改时间一致。Mac 可在 W64 增量的源码基础上按包内说明独立回放这条基线。第二份输入的窗对照原件随之后的闭合增量交付。

第二份输入的 W4 增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-second-calibration-w4-return-01`，共 18 个成员。单块 6,103,835 字节，SHA-256 `908f5a76fb605ae235db20e17aca43e5c1d18bb4488d803cafea15e500d533fe`，传输清单 SHA-256 `80ecaab52f53e697853374b21a5b0274e9f4ef79d804c63690beacccceb38fc5`。Windows 已独立接收并逐件核验，重复接收新增 0 字节，含生成清单共 19 个文件保持大小、哈希和修改时间。Mac 按 `READ-ME-FIRST.md` 使用第二份基线包的实际数组回放本增量。Mac 收包与复验仍待执行。

第二份输入的 W8 增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-second-calibration-w8-return-01`，同样包含 18 个成员，保存 W8 原始路径、求解波、实际 R 二进制、审计终态与配对回执。单块 7,066,885 字节，SHA-256 `1e239a571c60d79c286a7144262c9d4ec483ace53b9a67cbb1f5348022a56cf7`，传输清单 SHA-256 `a7d1f9ddc7ba0cc41cd511ce34e71f1ca0a3eecba9e9bf2696e1913a9cdfcabf`。Windows 独立接收逐件核验，重复接收新增 0 字节，含接收清单的 19 个文件保持大小、哈希和修改时间。实际输入仍由第二份基线包提供，Mac 接收与重放仍待实际执行。

第二份输入的 W16 增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-second-calibration-w16-return-01`。19 个成员包括 W16 原始路径、求解波、R 二进制与诊断、终态、配对回执以及两份 W16 的重算判据复核。单块 9,626,672 字节，SHA-256 `f5fae4570b2e5d9ad783f8789cc4e0c2f18f75d58815e17836d716a71d0ad82b`，传输清单 SHA-256 `fdc6c563b53b0da4e555967b0dfbd0a9238dd0745931fab35527bf3fa2560400`。Windows 搬移逐件核验通过，重复接收新增 0 字节，含生成清单的 20 个文件保持原大小、哈希和修改时间。实际输入由第二份基线包提供，Mac 独立复验仍待执行。

第二份输入的 W32 增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-second-calibration-w32-return-01`，包含 18 个原始成员和回执。单块 15,250,282 字节，SHA-256 `9a8eea0fb76910793b10ee26fe3d7a8fdab46d2a3d82bb97ced83b16a11dd367`，传输清单 SHA-256 `6b5289ba04b39fe88e43f0a15108571061bb25d85752c61b5eabbbf73b73c61e`。Windows 独立接收逐件核验，重复接收新增 0 字节，含接收清单共 19 个文件保持大小、哈希和修改时间。Mac 的复验说明使用第二份基线包的实际数组，仍待执行。

第二版私有回传索引 `D:/workspace/ParallelBayes/output/prospective-ode-return-catalog-02/CATALOG.json` 覆盖截至第二份校准 W32 的 13 个已封存增量。Windows 逐项核验 149 项包文件、13 个原块与全部 Git bundle。286 项成员记录涉及 278 个不同源路径，同名资产字节一致；原块累计 118,303,843 字节。索引 SHA-256 为 `64e6cdf37a25ad8a7fbe9bd9a845ed9bfebfbe980c9ce2f563cd41d6b78ca4cb`。索引列出首份和第二份校准各窗口的实际输入包，Mac 可沿已有源码与接收目录继续，独立复验仍待执行。

第二份输入的 W64 增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-second-calibration-w64-return-01`。21 个成员含完整 W64 路径、R 往返、终态、两份重算日志复核与全部五窗实测汇总。单块 26,923,567 字节，SHA-256 `7900fd21b069cd863084adabbce195893fe2e4535b4a5573131f82dcad76e348`；传输清单 SHA-256 `ac1e3a9f928fed8b6743decd397cf980bbc402826890aac77944764b69fa05fb`。Windows 已独立接收并逐件核验，重复接收新增 0 字节，含生成清单共 22 个文件保持原大小、哈希和修改时间。此包接在第二版索引的第 13 包之后，仍使用第 9 包的实际输入。Mac 独立回放仍待执行。

第三份顺序基线增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-third-calibration-baseline-return-01`。31 个成员包含实际数组、基线前预测、顺序路径、重算日志、R 往返、原生终态及配对 W4 的不可变启动信息。单块 5,279,440 字节，SHA-256 `5eacc1a4115a6c3e1e605af926a837fc96276bfb7da23c5f981bef31588517d2`，传输清单 SHA-256 `2658ea00187c7c94dd535f9e23c2b29b84c196c300ca60f0735427a26a2dd1d0`。Windows 搬移逐件核验，重复接收新增 0 字节，原始成员及生成清单共 32 个文件的大小、哈希和修改时间一致。Mac 可在第二份 W64 增量的源码基础上按包内命令复验。

第三份 W4 增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-third-calibration-w4-return-01`。18 个成员保存 W4 原始路径、求解波、R 二进制、终态和配对回执。单块 6,197,501 字节，SHA-256 `84a72b6a72262cabacfe3ad3664607f14002476c09a1e9fee8073a1da16b6dde`，传输清单 SHA-256 `5ae52e7f99c31c48cf07dd7e9f27b0eccfacf141959022c7da936621b0393211`。Windows 搬移核验逐件通过，重复接收新增 0 字节，含生成清单的 19 个文件大小、哈希和修改时间一致。实际输入由第三份基线增量提供，Mac 独立回放仍待实际执行。

第三份 W8 增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-third-calibration-w8-return-01`，含 18 个成员。单块 7,264,280 字节，SHA-256 `ebd56f01a6f5042b734f248280c66027fd665df7a3460f9c9420e77bf24ce533`，传输清单 SHA-256 `40aae6a59972e3d0aed256f854b28f1166c1860fd180848f64dc4afd05199770`。Windows 独立接收和逐件核验通过，重复接收新增 0 字节，含生成清单的 19 个文件大小、哈希和修改时间一致。Mac 回放使用第三份基线增量的实际输入，仍待执行。

第三份 W16 增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-third-calibration-w16-return-01`，含 18 个成员。单块 10,283,228 字节，SHA-256 `a9569cbf14db37a401dfb30795c42c7842a3613ece3ba0f16fee52a9c3d4671a`，传输清单 SHA-256 `e67d699071b7ed37491bed61af4ba111e55e11ad5e45ab025ebdd429bf166e9d`。Windows 从新目录逐件核对，重复接收新增 0 字节，含接收清单的 19 个文件大小、哈希和修改时间一致。另附三份 W16 的细化原因复核回执。Mac 可根据说明使用第三份基线包中的实际输入独立回放 W16。

第三份 W32 增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-third-calibration-w32-return-01`，含 19 个成员，包含求解前缀复核回执。单块 16,156,770 字节，SHA-256 `a05cc636335e4b15696929f74ed9577fad051cf61e90890e68dda435f003615c`，传输清单 SHA-256 `c0067fa293abcfb6ad5d5f96b32f3d32f734ceb3b3616ea31ac6f72e7c3b57ba`。Windows 新目录逐件核验通过，重复接收新增 0 字节，含接收清单的 20 个文件保持大小、哈希和修改时间一致。Mac 沿用第三份基线包的实际输入独立重放，仍待执行。

`D:/workspace/ParallelBayes/output/prospective-ode-return-catalog-03/CATALOG.json` 绑定到 W16 增量为止的 18 个包和前置拟合证明包，SHA-256 `ae0c6b9525fdbfaa204693422dd15bb0c9b938c5e58a8f8e96bd55d62c1e9dc6`。W32 紧接该索引中的第 18 包，依赖第 15 包的实际随机输入。

第三份 W64 增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-third-calibration-w64-return-01`，含 20 个成员，其中包括原路径、求解日志、R 诊断、求解前缀核对及第三份输入的五窗终态汇总。单块 28,663,422 字节，SHA-256 `c39443765e982019e74f073d4e6a1e73f4d3ea44dce1b9fb03ff29e199a89bd3`，传输清单 SHA-256 `aa7b600f200d13906cb8e648953332af2ac78d4344354cf26c68dc1982718061`。Windows 新目录逐件核验通过，重复接收新增 0 字节，含接收清单的 21 个文件保持大小、哈希和修改时间一致。Mac 仍待从第三份基线增量的实际输入独立重放。

第四份顺序基线增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-fourth-calibration-baseline-return-01`，含 31 个成员，保存实际随机数组、基线前预测、顺序路径、求解波、R 二进制、审计及窗口 4 不可变启动回执。单块 5,194,111 字节，SHA-256 `d5d97401688e0065682dd5db772cc8fdcbe88cd321793a62ae7f6c6cf95eb613`，传输清单 SHA-256 `b6ca54e81618ce09e4baaef9aefa2b21aa5117d93a518a9c750aee4247c56916`。Windows 新目录逐件核验通过，重复接收新增 0 字节，含接收清单的 32 个文件大小、哈希和修改时间一致。Mac 接续第三份 W64 的源码 bundle，可独立重放第四份顺序基线。

第四份 W4 增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-fourth-calibration-w4-return-01`，含 18 个成员，保存原始路径、求解波、R 二进制、独立终态和配对回执。单块 6,013,293 字节，SHA-256 `cb2b7abf00ae2144cff3bc778ece9df5bd3b598042770a6058e907164916e3ab`，传输清单 SHA-256 `6e46e016d90ffc0c67b673d927d1f572da1aa949506e65ed2a32b54c5c481359`。Windows 新目录逐件核验通过，重复接收新增 0 字节，含接收清单的 19 个文件保持大小、哈希和修改时间一致。Mac 可使用第四份基线包提供的实际输入独立重放，仍待执行。

第四份 W8 增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-fourth-calibration-w8-return-01`，含原始路径、求解波、R 二进制、终态和配对回执共 18 个成员。单块 7,145,347 字节，SHA-256 `08dfa28bb0ea7dcbf5eb3a695769b700fe7543285c40b663b9dd53ecc389e4f2`，传输清单 SHA-256 `42962385b6b0f0e1cf0fdd6fd14eac0dbdbd9b70bb953df080c168617e53c673`。Windows 新目录逐件核验通过，重复接收新增 0 字节，含接收清单的 19 个文件保持大小、哈希和修改时间一致。Mac 回放继续使用第四份基线包提供的实际输入，仍待执行。

第四份 W16 增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-fourth-calibration-w16-return-01`，含原始路径、求解波、R 二进制、终态及四份输入的细化原因回执共 19 个成员。单块 9,782,312 字节，SHA-256 `d98b2f47c8f952d38a634950aba002b0f16f79b35fe82dd9fbed23ac28418446`，传输清单 SHA-256 `1fd4168d8655307195304b0fde1631987b06bfc2c10e3e8faf8271db4541c539`。Windows 新目录逐件核验通过，重复接收新增 0 字节，含接收清单的 20 个文件保持大小、哈希和修改时间一致。Mac 回放继续使用第四份基线包提供的实际输入，仍待执行。

第四份 W32 增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-fourth-calibration-w32-return-01`，含原始路径、求解波、R 二进制、终态及四份输入的求解前缀回执共 19 个成员。单块 15,887,639 字节，SHA-256 `3ccadb667574538be16aefab9112d5256123729ae6613658affdc5757d5a3536`，传输清单 SHA-256 `4dced8207fb267e20b3621022a21d95cadfc4e1814bcb308390858f553e616dd`。Windows 在新目录逐件核验通过，重复接收新增 0 字节，含接收清单的 20 个文件保持大小、哈希和修改时间一致。Mac 独立回放仍待执行，回放使用第四份基线包的实际输入。

第四份 W64 增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-fourth-calibration-w64-return-01`，含原始路径、求解波、R 二进制、终态、前缀回执和第四份输入的五窗汇总共 20 个成员。单块 28,071,297 字节，SHA-256 `15f8d56eddf878e4d6c9c43de46c3f68d641cba445e3ed343ba2aca0276a961d`，传输清单 SHA-256 `8ab0cfd69d747f23e05f18d55a39be5970d868365cf24e6f670b1c55dd45be70`。Windows 新目录逐件核验通过，重复接收新增 0 字节，含接收清单的 21 个文件保持大小、哈希和修改时间一致。Mac 独立回放仍待执行，回放使用第四份基线包的实际输入。

第五份顺序基线增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-fifth-calibration-baseline-return-01`，含 32 个成员，保存新实际数组、基线前预测、顺序路径、求解波、R 往返、独立审计、已知费用回执和窗口 4 的不可变启动记录。单块 5,279,140 字节，SHA-256 `f410abb9c790f34a77658e565eeb10924ce3db8d5fe1a2b7716841e370aae154`，传输清单 SHA-256 `276376170d029e1904f0d741cd43cf23b7620c5db97abaa63ce4040c0f87429d`。Windows 新目录逐件核验通过，重复接收新增 0 字节，含接收清单的 33 个文件保持大小、哈希和修改时间一致。Mac 端可接续第四份 W64 源码包进行独立重放，仍待执行。

第五份窗口 4 增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-fifth-calibration-w4-return-01`，含 18 个成员，保存封存路径、完整求解日志、计时、R 往返及独立审计。单块 6,188,313 字节，SHA-256 `6f97223a000554910080987d730374e0a2ec4945a16797c158fb1b2194307ff2`，传输清单 SHA-256 `2daa5fdfa4acaeae12e2ea78ba4e8374c18c7c9e643758b63f6f6b67bf725176`。Windows 新目录重复接收新增 0 字节，含接收清单的 19 个文件保持大小、哈希和修改时间一致。对应独立重放使用第五份顺序基线增量中的原始实际数组。Mac 重放待执行。

## 最终原生资格回执

第五份窗口 8 增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-fifth-calibration-w8-return-01`。18 个成员保留完整轨迹、求解日志、R 往返、计时和独立审计。单块 7,453,643 字节，SHA-256 `e213f44f43614280045f056a7215d12ff87f820b80bf2d63eef7b5ff36e17f55`，传输清单 SHA-256 `db2515bc5ddb452cdfd334f1af4a82c86cc3a6801c58dea9310d678d00937f2c`。Windows 复验后含接收清单的 19 个文件不变，重复接收新增 0 字节。该窗口在 Mac 上独立重放时使用第五份顺序基线增量中的实际输入，Mac 独立重放待执行。

第五份窗口 16 的回传包位于 `D:/workspace/ParallelBayes/output/prospective-ode-fifth-calibration-w16-return-02`。18 个成员保存匹配第五份实际输入的完整原始证据，单块 10,155,252 字节，SHA-256 `2de158dafbfe3fd0ac3dfaad5350a99b395aab682930f2ddef913870e683eb53`，传输清单 SHA-256 `647c908a01eb9180e2a542e377d8bb08d9642c8004f9fdaafa642870c4c4bcf7`。Windows 接收重复执行新增 0 字节，19 个文件的大小、哈希及修改时间相同。首个封装曾额外包含前四份输入的求解复核，原封装与回执独立保留。第五份重放使用其顺序基线包的实际输入，Mac 独立重放待执行。

第五份窗口 32 增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-fifth-calibration-w32-return-01`。19 个成员保存原始窗口路径、求解日志、R 往返、独立审计以及截至窗口 16 的已知费用账。单块 16,597,002 字节，SHA-256 `d6c264f886ecab0fa28450c4a0746df2beeb5a82611f89e5a780674db197478e`，传输清单 SHA-256 `f301a997faa2c489b4d387e5cf2aa354e17fea214fc671f4ebc1daa79589d520`。在 Windows 重复接收新增 0 字节，20 个文件大小、哈希和修改时间保持一致。对应输入取自第五份基线增量，Mac 独立重放待执行。

2026-11-26 01:31 JST，按已排队回传提交 `41e564369955e2b5abf6a77869ccf7eee6ae5bd8` 的清单选择逻辑核对原生 ODE Job 日志。仍在追加的 `ownership.ndjson` 当时为 3,724,015,499 字节，路径在 `ode` 组出现一次。终态回传使用 1 MiB 复制缓冲和不超过 1 GiB 的分块。相同源码及测试执行 20 通过、0 失败、0 跳过，含原地分块、缺块拒绝及恢复零新增写入。JUnit SHA-256 为 `cc60ff62c3caae7d12bd3cc6142ad62f3ac0705dea40f5de63ea2612ecfbfeaf`。本次仅检查路径覆盖与分块行为，活动日志的完整哈希和正式归档待 Job 结束。回执 `output/qualification-owned-log-transfer-inventory-observation-01.json`，SHA-256 `ad48f5efbedfdb5ede247795dba4dc10c63f14ca851678ed89fdc152d5d85395`。

第五份窗口 64 增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-fifth-calibration-w64-return-01`。23 个成员包含封存轨迹、求解日志、R 往返、五窗配对汇总及只读过程记录。单块 29,978,740 字节，SHA-256 `83f29065d1f54ac70cfbe2e25ea575487e9648b934c9e4eca67ca4f0416b01ee`，传输清单 SHA-256 `4e4c2244f3e3fddf6a19d49ca15000c47dde5c572bc2c5770fd998aec738f65f`。Windows 本地重复接收新增 0 字节，24 个文件的大小、哈希和修改时间一致。已包含原生 Job 运行中观察的回执，仍在增长的外层完整登记日志留在 Windows 原目录。Mac 重放使用第五份基线增量中的实际数组，待执行。

第六份顺序基线增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-sixth-calibration-baseline-return-01`。32 个成员保存该输入的实际随机数组、基线前预测、原始路径、求解日志、R 往返、独立审计、前五份已知费用及本输入窗口 4 的启动记录。单块 5,305,072 字节，SHA-256 `bbc757bdca0850b45f62e8ff9165561f063acf08d1e9c2592eb9f676ce1d6b79`，传输清单 SHA-256 `e850e4a2a44789f990d5df1d96d5b1c05baf0e4e73cea1829344695bfc9ee231`。Windows 本地重复接收新增 0 字节，含清单的 33 个文件大小、哈希和修改时间保持一致。Mac 独立接收和复验待执行。

第六份窗口 4 增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-sixth-calibration-w4-return-01`，含 18 个成员，保存完整路径、求解日志、R 往返、实际计时和独立审计。单块 5,998,239 字节，SHA-256 `b3e01fd7144e8b0f75e7d7a826a19090d28d459014c8fd6584ed499dc8875aef`，传输清单 SHA-256 `e2ce6c1b5148a37f00a3a62bba028ce160691741c24178918e6b94724de01d5d`。Windows 接收逐件检验通过，重复接收新增 0 字节，含清单的 19 个文件大小、哈希及修改时间保持一致。重放使用第六份顺序基线增量的实际数组，Mac 独立重放待执行。

第六份窗口 8 增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-sixth-calibration-w8-return-01`。18 个成员保存完整路径、求解日志、R 往返、计时及独立路径审计。单块 6,975,383 字节，SHA-256 `65d3e32072138912b2421127931fe8f8fd19b49200fa5d15bc99e37c95c4e8ca`，传输清单 SHA-256 `5918b439b6e1380e75433f7a6d6248fd9951d3b4cf785db3a59ac69c737281cf`。Windows 重复接收新增 0 字节，包含接收清单的 19 个文件保持大小、哈希和修改时间一致。Mac 重放使用第六份顺序基线增量中的实际数组，待执行。

第六份窗口 16 增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-sixth-calibration-w16-return-01`。18 个成员保存轨迹、求解日志、R 往返、实际计时与独立审计。单块 8,885,318 字节，SHA-256 `2177af5bf9122184121de4a6750b8b6d2bf7428ba27278aee5b26dd09207563c`，传输清单 SHA-256 `a65e0be43919b844c86ffba63da3b0af2a0813aecf754819f0141afe84efa78e`。Windows 逐件接收核验通过，重复接收新增 0 字节，含生成清单的 19 个文件保持相同大小、哈希和修改时间。Mac 独立重放使用第六份基线包中的实际输入，待执行。

第六份窗口 32 增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-sixth-calibration-w32-return-01`。18 个成员保存完整轨迹、求解日志、R 往返、实际计时和独立审计。单块 13,848,751 字节，SHA-256 `a847b86396d09df9edf16c97f83f1813af1c739357b9a79b4f6a6c9e0c83b36c`，传输清单 SHA-256 `b3e16cba2b2b5fdd2c2c8fda50bb8f79e19d8fc174489dfe3f0889ee28559d19`。Windows 本地接收校验通过，重复接收新增 0 字节，含接收清单的 19 个文件保持大小、哈希和修改时间一致。Mac 待用第六份基线包的实际数组独立重放。

第六份窗口 64 增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-sixth-calibration-w64-return-01`。20 个成员保存封存轨迹、求解日志、R 往返、独立审计、五窗汇总及该组已知实付费用。单块 24,710,428 字节，SHA-256 `47b11185865f4118dc1d79b819b111cf9a264b60e4dd63e56dfbbe8a9c147507`，传输清单 SHA-256 `9f06f5776e0a686d4596b961790affb2590988a484acd646d1b547d75dfd2ada`。Windows 本地接收逐件通过，重复接收新增 0 字节，包含清单的 21 个文件大小、哈希和修改时间一致。Mac 独立重放待执行，使用第六份顺序基线增量的实际数组。

第七份顺序基线增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-seventh-calibration-baseline-return-01`。32 个成员保存实际随机数组、基线前预测、原始路径、求解日志、R 往返、独立审计、前六份已知费用及窗口 4 的启动绑定。单块 5,263,796 字节，SHA-256 `9b36aee1da799ef731ef3a4e95aae0081ffd7dd4f091af83eb6a650b4507defe`，传输清单 SHA-256 `47acf46e53a0be4b5da656b3e19cb185d15dc1bc1ad3b38f580e3bd9bdb21beb`。Windows 重复接收新增 0 字节，含清单的 33 个文件大小、哈希和修改时间一致。Mac 独立接收与重放待执行。

第七份窗口 4 增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-seventh-calibration-w4-return-01`。18 个成员保存完整轨迹、求解日志、R 往返、实际计时与独立审计。单块 5,951,267 字节，SHA-256 `f9eeb0f0e07e6737a40518fdf6ba9492a32da985912a9d00d75a8a3094db35b6`，传输清单 SHA-256 `d7ffad8a220b6e322d6c0dba488d7da51bf6e6bfe55a8dc7cc1fcb085558a222`。Windows 重复接收新增 0 字节，含接收清单的 19 个文件大小、哈希和修改时间一致。Mac 待用第七份顺序基线增量中的实际数组独立重放。

第七份窗口 8 增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-seventh-calibration-w8-return-01`。18 个成员保存完整路径、求解日志、R 往返、实际计时和独立审计。单块 6,929,270 字节，SHA-256 `2489dfe2b5c9c8dab257d5ab2028b109876bfd488631a448f89b183bd8fab8a0`，传输清单 SHA-256 `de0fbe9a04022cdf9bc49ce28fafda088788370e1924aa70a5ef8d72f94665ed`。Windows 重复接收新增 0 字节，含清单的 19 个文件大小、哈希和修改时间一致。Mac 待用第七份基线包中的实际数组独立重放。

第七份窗口 16 增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-seventh-calibration-w16-return-01`。18 个成员保存完整轨迹、求解日志、R 往返、实际计时和独立路径审计。单块 9,245,572 字节，SHA-256 `de42ee5b5808a90d4acc8248faefd6b812d5987b70cb1b75512c0c5f85cfcfed`，传输清单 SHA-256 `e17dfedc537a2d65b6342048e63c17178a0a407d5fd10ab27e48b86fdad733be`。Windows 重复接收新增 0 字节，含清单的 19 个文件保持大小、哈希和修改时间一致。Mac 独立重放使用第七份顺序基线增量中的实际数组，待执行。

第七份窗口 32 增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-seventh-calibration-w32-return-01`。18 个成员保存完整轨迹、求解日志、R 往返、实际计时和独立路径审计。单块 14,769,054 字节，SHA-256 `8210dab627f0930f4bc75842e941d554c37e4a863bf0f524c058c0a8fb745f93`，传输清单 SHA-256 `46c99c5fa835328fddf62b10a2cedcbefbf046578a8f983592b6a6ec568dc8ac`。Windows 重复接收新增 0 字节，含清单的 19 个文件保持大小、哈希和修改时间一致。Mac 独立重放使用第七份顺序基线增量中的实际数组，待执行。

第七份窗口 64 增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-seventh-calibration-w64-return-01`。22 个成员保存完整轨迹、求解日志、R 往返、实际计时、独立审计、七份输入的费用对账、第七份五窗汇总、原生资源回执和 880 项状态快照。单块 26,409,073 字节，SHA-256 `cc2749ce8d57a68c50accd792049ddcd72d1ac5faf3d8538907adeb69cfd25e4`，传输清单 SHA-256 `cb2ba83b4b259aee6b8d7e0c44b864a7b1c5043fb669b311060644a1c7fdd503`。Windows 重复接收新增 0 字节，含清单的 23 个文件保持大小、哈希和修改时间一致。Mac 独立重放使用第七份顺序基线增量中的实际数组，待执行。

第八份顺序基线增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-eighth-calibration-baseline-return-01`。32 个成员保存实际随机数组、基线前预测、原始顺序轨迹、求解日志、R 往返和独立审计、前七份已知费用与窗口 4 的启动绑定。单块 5,490,191 字节，SHA-256 `3bac2ca329ba4b1cd824d82fd733f6748d054563f67d0071e9edacdc373be5fa`，传输清单 SHA-256 `4a45f3b1e0960fd134d172b239f3ad09ed4db4c1202b40bf9eb8442f3deedb4e`。Windows 重复接收新增 0 字节，含清单的 33 个文件保持大小、哈希和修改时间一致。Mac 独立接收与重放待执行。

第八份窗口 4 增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-eighth-calibration-w4-return-01`。18 个成员保存完整路径、求解日志、R 往返、实际计时和独立审计。单块 6,503,331 字节，SHA-256 `5d8ffc56a75cee62a77d82b23e58e732998b1618dc8080555622d4d120eaf9cb`，传输清单 SHA-256 `01d86e5c4d9f0095f8cb5805fdd43684c525ebeeb2452a1605d06d70adcfd257`。Windows 重复接收新增 0 字节，含清单的 19 个文件保持大小、哈希和修改时间一致。Mac 独立重放使用第八份顺序基线增量中的实际随机数组，待执行。

第八份窗口 8 增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-eighth-calibration-w8-return-01`。18 个成员保存完整路径、求解日志、R 往返、实际计时和独立审计。单块 7,556,569 字节，SHA-256 `5309b466e53585f20b46fa634ca08811213733519d6d08e26dacf2c6748ae2ab`，传输清单 SHA-256 `7fc40468e8f68030c180ec28217c5f646e65917de174ccf85f14556ddef70ff6`。Windows 重复接收新增 0 字节，含清单的 19 个文件保持大小、哈希和修改时间一致。Mac 独立重放使用第八份顺序基线增量中的实际随机数组，待执行。

第八份窗口 16 增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-eighth-calibration-w16-return-01`。19 个成员保存完整路径、求解日志、R 往返、实际计时、独立审计及窗口 8 封存后的实付费用对账。单块 10,491,216 字节，SHA-256 `f6f8584cd3f9cc0c1cca5ee19a88ee514d0ebf907a57eb566053695e49e3417f`，传输清单 SHA-256 `af566b9a1a06c2fb5b72ba27f2a8bfba18671d1cc28b70186e31596914cdef3a`。Windows 重复接收新增 0 字节，含清单的 20 个文件保持大小、哈希和修改时间一致。Mac 独立重放使用第八份顺序基线增量中的实际随机数组，待执行。

第八份窗口 32 增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-eighth-calibration-w32-return-01`。19 个成员保存完整路径、求解日志、R 往返、实际计时、独立审计和运行期原生资源回执。单块 16,681,305 字节，SHA-256 `403b1992617caac460ba1c861d6227e05c1ff5a0b2c6f433dd09d5fe2e11d804`。传输清单 SHA-256 `a4fb63dbdd25d49916d86ccc8fb9174d2d336cf66fc32c83f872aa43aa3e534e`。Windows 重复接收新增 0 字节，含清单的 20 个文件保持大小、哈希和修改时间一致。Mac 独立重放使用第八份顺序基线增量中的实际随机数组，待执行。

第八份窗口 64 增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-eighth-calibration-w64-return-01`。23 个成员保存完整轨迹、求解日志、R 往返、实际计时、独立审计、五窗汇总、两份费用对账、拟合原件接收核验及八个原生控制器的状态回执。单块 30,557,086 字节，SHA-256 `6f027072ca0b712d1b2666aaf53a4f4b8e3549359bd79bb9dc919be2580e4982`，传输清单 SHA-256 `52d628220c34208972658dc8a690e9f3451e213011f80c850661526fba0636cf`。Windows 重复接收新增 0 字节，含清单的 24 个文件保持大小、哈希和修改时间一致。Mac 独立重放使用第八份顺序基线增量中的实际随机数组，待执行。

第九份顺序基线增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-ninth-calibration-baseline-return-01`。32 个成员保存实际随机数组、基线前预测、完整顺序路径、求解日志、R 往返、独立审计、前八份已知费用和窗口 4 的启动绑定。单块 5,406,663 字节，SHA-256 `09f59461c4727ff728a27eef29067866001e25d329be277159d55bed9c256e2f`，传输清单 SHA-256 `0084fa3570bb15d247302bc35f360876daa93dd2197d597eb057c3caae37a605`。Windows 重复接收新增 0 字节，含清单的 33 个文件保持大小、哈希和修改时间一致。Mac 独立接收与重放待执行。

第九份窗口 4 增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-ninth-calibration-w4-return-01`。18 个成员保存完整路径、求解日志、R 往返、实际计时和独立审计。单块 6,278,842 字节，SHA-256 `42143c740efb4f55ec12a97d14eb33ec3ab5dc95d9a27135714a13fe59cf1b46`，传输清单 SHA-256 `ceb8fe5abf2144cd33511bc9710a47437600c62efca529bc3941527d07c06940`。Windows 重复接收新增 0 字节，含清单的 19 个文件保持大小、哈希和修改时间一致。Mac 独立重放使用第九份顺序基线增量中的实际随机数组，待执行。

2026-11-27 11:32 JST 关闭的第九份常规 ODE、1,024 保留步、CPU RWM 的窗口 8 增量保存在 `D:/workspace/ParallelBayes/output/prospective-ode-ninth-calibration-w8-return-01`。转交清单 SHA-256 为 `c598ab848f96c88c5ead61ee9807812bfe1e947288df9b2c213b16e77384ec2a`。单块 7,410,674 字节，SHA-256 为 `114ec63221072605b842b378150007d4978869fb96046c2e137197b4a4923216`。含原任务目录、审计回执、两份已核对的成本账和资源记录。Windows 独立目录已核对 21 个原始成员，重复接收新增写入 0 字节，文件大小、哈希与修改时间不变。Mac 独立重放仍待接收，正式留出采样为 0。

另用 66 个原始调用终态逐件核对了从初版到第九份窗口 8 的 13 份 CPU RWM 历史成本账。此前缺少的三份原件与核验回执合为四成员补充包 `D:/workspace/ParallelBayes/output/prospective-ode-cpu-rwm-cost-history-supplement-return-01`。转交清单 SHA-256 为 `627ab2e7f2674ab6f6c047414f2963196013be1df874dcf381d7ec20330329c4`，单块 63,128 字节，SHA-256 为 `baee63f9a6c37d44e9add111afc634a268d09757229eb393876e91526a7eb715`。Windows 独立接收及零新增写入复核通过，原件均保留。第一版尚无终态的输入汇总显示为零，第二版修正为未定，逐调用记录和已知费用总和相同。本补充由 `D:/workspace/ParallelBayes/output/prospective-ode-return-catalog-33/CATALOG.json` 引用，索引 SHA-256 为 `04086fb8ae6010f88b24901018b98f4e9025e41a93bdeeca55f7b11b1eaa2263`。Mac 接收待执行。

对窗口 8 封存时点的常规 ODE（CPU RWM、1,024 保留步）逐项复核。回传索引覆盖 57 条已核验的轨迹调用、9 次预测及 12 份实际输入，1,005 个终态及其资产与 48 个输入成员均能定位到原分块。9 次原预测的落盘时间早于对应顺序基线命令启动。路径核验使用原 SciPy 回执，Windows 未重复采样。回执 `output/ode-proxy-normal-n1024-cpu-rwm-closed-return-coverage-through-c9w8-01.json` 的 SHA-256 为 `d78279fd61aa6c84d5dba50d4853b00365d4beafb134a10709532b47c230b492`，Mac 独立重放待执行。

2026-11-27 11:47 JST 复核八个已登记控制器的原生进程句柄创建时间、命令行、启动器哈希及四个冻结检出。第九份窗口 16 仍属原 Job，观察时有 5 个活跃进程。已收账 576 项，第 17 批 16 项尚未启动。固定执行源码要求先结束常规 ODE 1,024 保留步的 CPU/CUDA × RWM/MALA 开发校准及独立审计，再由原控制器放行第 17 批。回执 `output/qualification-controller-chain-observation-05.json` 的 SHA-256 为 `13892b830754c4e5f4c23eb930840dd36f09af7558ce17aed81625f2f9a5b29f`。本次新增采样和正式留出采样均为 0。

2026-11-27 12:52 JST 关闭的第九份常规 ODE、1,024 保留步、CPU RWM 的窗口 16 增量保存在 `D:/workspace/ParallelBayes/output/prospective-ode-ninth-calibration-w16-return-01`。转交清单 SHA-256 为 `8ccf20a3b24443761689e15b7d71846754176e4f994d5e0ed10e8044ecc76544`。单块 10,351,825 字节，SHA-256 为 `8cecbd48561a8b8707a09eb73fcadfe870a7a492e2efe93f91b926f4fb93ec0c`。含原任务目录、审计回执、累计费用账、既有证据覆盖与原生控制器回执。Windows 独立目录已核对 21 个原始成员，重复接收新增写入 0 字节，文件大小、哈希与修改时间不变。首次打包预检沿用了第八份成本账哈希，失败时尚未创建目标目录。改用本次已核对的成本账哈希后完成打包，采样原件保持不变。Mac 独立重放仍待接收，正式留出采样为 0。

窗口 32 在途期间核对了后续两个控制器的冻结来源。最长链第 26–31 批的六组输入绑定对应 72 项，全部尚未启动。低成本高斯保留了 1,024 保留步原预测和加入 8 条实际 4,096 步轨迹的更新预测，两版均已绑定原独立审计。高成本高斯的 1,024 步来源第 4、7 批已封存，其新增锚点尚未启动。快速 ODE 的两版预测等待指定 ODE 批次。回执 `output/qualification-longest-queued-plan-observation-01.json` 的 SHA-256 为 `67b92e79838a14ab726e78afc3233aea2126a35b38a2b28f964ab90b718a590b`。另逐项核对了 profiler 的 24 项原计划和六份输入、eager 与 Inductor 配对及已登记编译环境。profiler 尚未启动，回执 `output/profiler-qualification-queued-plan-observation-01.json` 的 SHA-256 为 `15643901894ff7218e99381a0ee856a8718db38963a11ce1f34abdde7997fbd1`。本次新增采样为 0。

2026-11-27 15:07 JST 关闭的第九份常规 ODE、1,024 保留步、CPU RWM 的窗口 32 增量保存在 `D:/workspace/ParallelBayes/output/prospective-ode-ninth-calibration-w32-return-01`。转交清单 SHA-256 为 `7df4f5cf6f9bfed0e48666603b4fb8dfab9814b16d348a9b8335a2b0498e5e8e`。单块 16,677,969 字节，SHA-256 为 `c164a33c1c3e9b9336226ede4496d5cacdcf0fcdb6611bdd3bcbc56286a82867`。含原任务目录、审计回执、累计费用账、窗口 32 启动绑定及其时间戳精度修正、运行期资源记录、最长链与 profiler 前置核对回执。Windows 独立目录已核对 24 个原始成员，重复接收新增写入 0 字节，文件大小、哈希与修改时间不变。Mac 独立重放仍待接收，正式留出采样为 0。

2026-11-27 19:17 JST 的第九份窗口 64 与 CPU RWM 全组增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-ninth-calibration-w64-return-01`。含原任务、输入绑定、五窗汇总、原校准记录、费用、只读全帧对账、回归和资源记录。单块 30,328,297 字节，SHA-256 为 `5971eeb94019d7daeac4f363251458cbde23ae0d879e49eb89d1e22f2102036b`，传输清单 SHA-256 为 `f9ca33b2735ec95db30c6fa2b38feca95776b83aa325924cc9d0ee37f71e9706`。Windows 独立目录复核 30 个原始成员，重复接收新增 0 字节。监视脚本首次汇总后误判完成字段，再次写入被独占创建保护拒绝。原回执已重新核对，采样原件未变。Mac 独立重放待执行。

2026-11-27 19:59 JST 的 CPU MALA 第一份顺序拟合增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-cpu-mala-fit-1-sequential-return-01`。共 19 个原始成员，含实际输入、原任务全目录及终态回执。单块 4,327,364 字节，SHA-256 为 `5726d4ff25d7d34ffb343d6226403fdd72124465773fc81cee9f1e0c75a39766`，传输清单 SHA-256 为 `f6d518a3b984449d6779737353c9c2f64b6853cafbd885fcf35f333f8128bb80`。Windows 独立接收复核通过，重复接收新增 0 字节。Mac 独立重放待执行。

2026-11-28 22:03 JST 封存的同输入 CPU/MALA 窗口 32 位于 `D:/workspace/ParallelBayes/output/prospective-ode-cpu-mala-fit-1-w32-closed-return-01`。21 个成员覆盖实际输入、float64 路径、接受事件、求解记录、R 往返、原独立审计和窗口关闭回执。块大小 24,137,467 字节，SHA-256 `89253174720e532a3c505e24d9585624a660e3ffe89f6b32d0aed39fe37eabb8`。传输清单 SHA-256 `fb9c374f4e7056764e490d1fd603231c2ed905f170ceffbef5d3f85a01d15655`，总校验清单 SHA-256 `fbfe54b5dcbd52b490dec17104a58663bf75ef672dd5d2deb76b5e0ec287909c`。独立 Windows 目录已逐件核验，重复接收新增 0 字节。源码 `a389c25bdb97c4d516f4da9fbb88157a07df6cec` 的前置由中断与恢复增量提供。用随包说明在 Mac 实际接收和重放，当前尚未执行。后续运行不改此包。

22:47 JST 封存的 CPU/MALA 第二份顺序拟合位于 `D:/workspace/ParallelBayes/output/prospective-ode-cpu-mala-fit-2-sequential-return-01`。实际 worker 用时 2,539.218 秒，独立 SciPy 核验的接受事件与拒绝自环零失配，保留 19 次拒绝。数据块 4,323,825 字节，SHA-256 `62fd83683620d88e325daa01df80c4a24dc4207ed427a008abd051004a270cad`，传输清单 SHA-256 `5d51478bccccecb26f7588dd793ddaefb0afadc0385ac9371e94b3e68878c463`。Windows 独立接收核验 19 个成员，重复接收新增 0 字节。封存时核对同一 Windows Job 已接续 `fit-2-w32`，先后两次共享实际输入 `f5703e374dcd5c992f627ef64e3bd937e06072e71503b56aca9ed05714fce414`。Mac 接收与回放待执行，正式留出采样为 0。

2026-11-30 00:38 JST 的续接增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-post-pause-metadata-return-01`。含六次新封口的路径和接受数组、一次基线前预测、实际输入和终态。单块 5,780,957 字节，SHA-256 `f98e7cf575169f66ab1d10f0b78855631e71c132dde6f42768cd5f9694ba0042`，清单 SHA-256 `f2a8a52a56d002a980b17da89bf42a8fd4815a9b6e82b460790feaadd3274ea1`。Windows 独立目录核验 37 个成员，重复接收新增 0 字节。完整求解日志、R 往返与其余资产留在原始目录，作为后续静止后的有界回传成员。Mac 接收和完整独立重放待执行。

03:19 JST，CPU/MALA 第一份校准窗口 16 完成，四链各 1,536 步独立 SciPy 核验通过。接受事件及拒绝自环零失配，保留 12 次拒绝。窗口已知 worker 墙钟 18,420.372 秒，为同输入顺序运行 2,389.458 秒的约 7.71 倍。正式留出采样为 0。原生 Job 已开始同输入窗口 32，观察时 70/960 次完整校准和 10/144 次预测完成。回传增量 `D:/workspace/ParallelBayes/output/prospective-ode-cpu-mala-cal1-w16-return-01` 含完整日志、冻结实际数组和回放入口，独立 Windows 目录核对 24 个成员、重复接收新增 0 字节。块 20,307,135 字节，SHA-256 `cb0592c5a305942d0f32669731c29aba0f0f11c3c54322e4562fae7b85674a66`，清单 SHA-256 `121a602ab6135c9ef1489f18f19e34135618203c418289b3a0dabed64d8530c6`。Mac 接收和重放待执行。

09:26 JST 封口的 CPU/MALA 第一份校准窗口 32 增量位于 `D:/workspace/ParallelBayes/output/prospective-ode-cpu-mala-cal1-w32-return-01`。完整同输入顺序基线与窗口 32 轨迹、接受数组、冻结输入、求解日志、R 往返、独立审计及原生回执共 39 个成员。单块 27,688,361 字节，SHA-256 `31b5f979b982a07c6755d7858603da42253aa23d705501e0acced95544a511c6`。传输清单 SHA-256 `86a6775df6a39e9e0de768c7155e71db5f30b9f2e433ed2655f31321e67df315`，总校验清单 SHA-256 `30d077001363b2c4821ad69dc8a61064d42317fb26f42d5195ebff14ca48a27d`。Windows 独立目录逐件核验，重复接收新增 0 字节，含接收清单的 40 个文件大小、修改时间及哈希一致。随包说明包含两条路径的 Mac 重放命令，实际 Mac 接收与重放待执行。

接收索引续页 `D:/workspace/ParallelBayes/output/prospective-ode-return-catalog-38` 的 `SUPPLEMENT.json` SHA-256 为 `615e0f2fcb8b7cd820697634adb840002823681a93fd7304c18ad51e1e7fa47c`。它把 58–63 包与前 57 包绑定，六个新增块共 93,806,530 字节，已核验分块、接收回执、源码 bundle 以及共有成员一致性。第 58 包提供中断恢复提交 `8c666c5`，第 59 包在其基础上提供两条完整路径的回放提交 `a389c25`，更正第 63 包说明中的源码位置。第 61 包保留部分终态证据，完整原件仍在 Windows。索引没有新增原始数据副本，Mac 接收与重放待执行。

第 64 包 `D:/workspace/ParallelBayes/output/prospective-ode-post-pause-complete-return-02` 补齐第 61 包所列六次完整调用及一次预测的终态资产。按原终态核验 99 个文件，和第 61 包重叠的 35 个成员一致。独立 Windows 目录核验 113 个交付成员，重复接收新增 0 字节，含清单的 114 个文件大小、修改时间及哈希一致。三块共 89,612,973 字节，最大 32 MiB。传输清单 SHA-256 `62817eff69fb23102257b4872717bb3b3aec6abb31826cfee19fb57ce23bb853`，总校验清单 SHA-256 `13d45e68d6ef6bc59dc5c9b256f4cb8f35f6b0ec2ea741b23533ee034866107b`。第 39 版索引 `D:/workspace/ParallelBayes/output/prospective-ode-return-catalog-39/SUPPLEMENT.json` 的 SHA-256 为 `cda4e3d3febe262a2ffabc68a7e832ca8423f23ad7aa21afd8de3eb2c1fa1c13`。首次规划加载了冻结工作树中缺少按成员选取参数的旧传输工具，未写数据块。失败回执 SHA-256 `85d2061e50930c83b11eff1a6fb304c46e17169966a852f866aa75c7b9efb0a9`，已用开发检出的现有工具在新目录完成。Mac 接收与独立重放待执行，新增采样为 0。

第 65 包 `D:/workspace/ParallelBayes/output/prospective-ode-cpu-mala-cal1-w64-return-01` 包含窗口 64 的完整原件、实际冻结输入、独立审计和第一份 CPU/MALA 校准六臂对账，总计 23 个成员。一个数据块 30,133,903 字节，SHA-256 `bb40c49b4b91f64f4c11c89a9fc79735ce7942180cf58b41648466a97937fc6b`，传输清单 SHA-256 `ad4346cd56530ce31438cbdb99b451c090bd78d70f985daf2051c39416f33376`，总校验清单 SHA-256 `ef4080fd5d4e5a659512a49e0ebd38c48d5dc50fddcefbf51a01bfee09d4c3a3`。Windows 独立目录已逐件核验，含清单的 24 个文件在重复接收前后大小、修改时间与哈希一致，新增 0 字节。第 40 版索引 SHA-256 `9daf3fc4786168e769e2a5a6b010c88a11a7186fe7d5475c906d128cf47f1073`，Mac 接收和重放待执行。

第 66 包 `D:/workspace/ParallelBayes/output/prospective-ode-cpu-mala-cal2-baseline-return-01` 保存 CPU/MALA 第二份开发校准的基线前预测、实际输入、顺序基线、独立审计和原生接续回执，共 30 个成员。单块 6,408,905 字节，SHA-256 `dc7760dc240e9cda4521580a348c1f5121f9c4da7d6b7e3b1b12f44c27a86834`，传输清单 SHA-256 `382f5035de18aceb2df118a7d67d88708014f9aa69c5e0394ffb93c295b2fe53`，总校验清单 SHA-256 `3a61ad2885e5da56f88379140e82a7e74fd7962f185fcd1e648830b1ab8922cc`。Windows 独立目录核验通过，含接收清单的 31 个文件在重复接收前后大小、修改时间与哈希一致，新增 0 字节。第 41 版索引 SHA-256 `2462e40d14bcd65404a621cf5d9c76e9a56bafc71e54836cc5db623970db2939`，Mac 接收和基线重放待执行。

第 67 包 `D:/workspace/ParallelBayes/output/prospective-ode-cpu-mala-cal2-w4-return-01` 保存第二份校准窗口 4 原件、实际冻结输入、独立审计和原生接续回执，共 23 个成员。单块 14,952,960 字节，SHA-256 `df9f332adaeb06ba3b985056885559bcae988e37cf415c9ca48373f0161fdea4`，传输清单 SHA-256 `1da13c4bc3a2e922ef53b9d846dd01f8b7462a476521b9228815b5fad7522df6`，总校验清单 SHA-256 `1508624a4528cbec48ae0d1411da54d5f2490a18d19b78691ec50aa531b5467e`。Windows 独立目录逐件核验，通过重复接收新增 0 字节，含接收清单的 24 个文件在重复接收前后大小、修改时间和哈希一致。同输入基线和预测见第 66 包。第 42 版索引 SHA-256 `c855861d80a2f85b42d6c9f5212f39cbc04e196c19ab4d14360a11500d4fafb8`。Mac 接收与重放待执行。

第 68 包 `D:/workspace/ParallelBayes/output/prospective-ode-cal2-w8-recovery-return-01` 保存第二份窗口 8 的中断原尝试、停止和恢复回执、实际输入、原调度记录及求解前缀比对，共 45 个成员。单块 4,248,381 字节，SHA-256 `918569608b5461f6c07c6962e5e611bc2538dc693f5f1fb763bf533ab7f8aa89`，传输清单 SHA-256 `cd71a622af23ece00568da1bdd6e4f135d90306350d6aa749ade1973c1cd3402`。源码 bundle 使用第 59 包的检出作为前置，目标 `814cf590509d423e256713e9e39789e761dc902d`，SHA-256 `f66b50eaaf85d82bf1fae5148a11988f4ced8ad53ce173d488b0481857194d6f`。Windows 独立接收逐件验证，重复接收新增 0 字节。第 43 版索引 SHA-256 `18193b71dafdce27de7b45f75abb16eebef24b6c853acb3737b4f972282772bd`。原 3,708,156,152 字节 Job 观察流仍保存在 Windows，成员大小和哈希已在原件保全回执绑定。Mac 接收、完整日志分块以及窗口 8 终态仍待完成。

2026-12-01，接收总索引 `D:/workspace/ParallelBayes/output/prospective-ode-return-68-reception-index-01` 绑定第 37–43 版目录，覆盖 68 个编号包、1 个源码前置包及 2 个未编号补充。1,697 条成员记录涉及 1,572 个原文件路径，重复路径的大小与哈希一致。复核源码 bundle 的哈希、头提交及前置顺序，73 个数据块的大小和计划绑定一致，整块字节哈希沿用逐包 Windows 接收回执。总索引未复制数据块。`RECEPTION-INDEX.json` SHA-256 为 `206097d41c93a2d6ace8e47fc32d74bcfd0e74c9bbac308140fe6537eabc3a1c`。Mac 实际接收与重放待执行。

第 69 包 `D:/workspace/ParallelBayes/output/prospective-ode-cpu-mala-cal2-w8-closed-return-01` 保存第二份窗口 8 成功恢复后的完整终态、实际冻结输入、独立审计和原生接续回执，共 24 个成员。单块 18,445,891 字节，SHA-256 `3a3a05bfb0714191a62586c3ddba9299baa3deb854cc4d5f94716d37cbcd3874`。传输清单 SHA-256 `a4cc79fcb899d08d398400df0534a57993a458f2019276bcc739247dd577f80d`，总校验清单 SHA-256 `f9892519922e390d889b2e788c49ddd938bfde956b859adddcf3bff9097c0a8a`。Windows 独立接收逐件核验，重复接收新增 0 字节，含接收清单的 25 个文件大小、修改时间与哈希一致。第 44 版续页 `D:/workspace/ParallelBayes/output/prospective-ode-return-catalog-44/SUPPLEMENT.json` 的 SHA-256 为 `f95586cf87d47851b7b7512a980dd02c92cf975bdb9b363d023c6b4eb743a0ea`。同输入基线见第 66 包，原中断尝试见第 68 包。随包说明使用第 59 包源码 `a389c25bdb97c4d516f4da9fbb88157a07df6cec` 重放该路径。Mac 接收和重放待执行。

第 70 包 `D:/workspace/ParallelBayes/output/prospective-ode-dec01-capacity-return-01` 保存窗口 16 运行时的费用快照、128 条原生 Job 观测原字节及待定容量评估，共 5 个成员。单块 931,561 字节，SHA-256 `86a0302e9cbbada354a9c1b04230561804cdb7f214054c977219ed2190c67cad`。传输清单 SHA-256 `1bcb4ea9db4fbad91bad10880645975f2cb2020e1749633d5832e0e92a386555`，总校验清单 SHA-256 `e339e55e6214ac49f5de48b82f9a0ba11916c2500f689fd0dec83d303544f185`。Windows 独立接收从原字节重新核对资源观测并逐字节重建 `pending` 容量评估。重复接收新增 0 字节，含清单的 6 个文件大小、修改时间与哈希一致。首次接收因目标目录预建被拒，目录为空，保留失败记录后使用新路径核验。第 45 版续页 `D:/workspace/ParallelBayes/output/prospective-ode-return-catalog-45/SUPPLEMENT.json` 的 SHA-256 为 `c171d9fc065bb71fbe48d2d8a3f86a4c50b3dba939f423d178d25255cd735dc4`。Mac 接收待执行。

第 71 包 `D:/workspace/ParallelBayes/output/prospective-ode-cpu-mala-cal2-w16-closed-return-01` 保存第二份窗口 16 的完整终态、实际冻结输入、独立审计和原生接续回执，共 23 个成员。单块 20,211,464 字节，SHA-256 `a618809fa33da0bac4bdd5ccd709ee973de7df23a7f905a5beaed91df539795d`。传输清单 SHA-256 `afdf711e9717170e4fb4210eaf04928e3f381c16f407d8ca11d2b5249cff3bdc`，总校验清单 SHA-256 `daead852d13893b2aac3be4087f965465240aced86e5750397beaf2e7f170667`。Windows 独立接收逐件核验，重复接收新增 0 字节，含接收清单的 24 个文件大小、修改时间与哈希一致。第 46 版续页 `D:/workspace/ParallelBayes/output/prospective-ode-return-catalog-46/SUPPLEMENT.json` 的 SHA-256 为 `f6d0e56799ff83ebb6f5c74d29c90cfab7883078378f107a93d7598dc5aeb6a3`。同输入基线见第 66 包，窗口运行期容量观察见第 70 包。随包说明使用第 59 包源码 `a389c25bdb97c4d516f4da9fbb88157a07df6cec` 重放该路径。Mac 接收和重放待执行。

更新后的接收总索引 `D:/workspace/ParallelBayes/output/prospective-ode-return-71-reception-index-01` 覆盖 71 个编号包、1 个源码前置包及 2 个未编号补充。1,749 条成员记录涉及 1,615 个原文件路径，重复路径的大小与 SHA-256 一致。76 个分块共 994,188,277 字节。已重新读取此前所有成员计划，核对第 59 包源码 bundle 及第 69–71 包的整块哈希和独立接收回执。旧块哈希沿用此前逐包核验。索引未复制分块。`RECEPTION-INDEX.json` 的 SHA-256 为 `2fdde9152e95179c2a44cc43e01a495cb567cf9ef0a463fbaea05ce25542f67b`。Mac 接收与独立重放待执行。

第 72 包 `D:/workspace/ParallelBayes/output/prospective-ode-cpu-mala-cal2-w32-closed-return-01` 保存第二份窗口 32 的完整终态、实际冻结输入、独立审计和原生接续回执，共 23 个成员。单块 24,344,442 字节，SHA-256 `830381c343450ada54171638bd37c6507126b6e1ddbce9189d613fa54fa78002`。传输清单 SHA-256 `d6b531b3347afdc6897983c317f3c6fec4c5ca8d0511f3e64e5b69b77298ae35`，总校验清单 SHA-256 `9efbfac0df8890915fb9e604da54aa43c9cc78ed46e2185e764cebcb10f056b2`。Windows 独立接收逐件通过，重复接收新增 0 字节，含接收清单的 24 个文件大小、修改时间和哈希一致。与第 71 包共用的 4 个原始输入文件字节一致。第 47 版续页 `D:/workspace/ParallelBayes/output/prospective-ode-return-catalog-47/SUPPLEMENT.json` 的 SHA-256 为 `b0c4ecfb46d5b9eff15b4a1a522018b0b7c9aa7371ccb41e26ddc1f9916d89d5`。同输入基线见第 66 包，重放使用第 59 包的 `a389c25bdb97c4d516f4da9fbb88157a07df6cec`。Mac 接收和重放待执行。

第 73 包 `D:/workspace/ParallelBayes/output/prospective-ode-cpu-mala-cal2-w64-closed-return-01` 保存第二份窗口 64 的完整终态、冻结输入、独立审计及第 3 份预测的中断原件、暂停和恢复凭证。44 个成员，单块 32,127,096 字节，SHA-256 `9640a3b7c8b55db883148a40f5636a5cf465f68eaabe08a5c12b692ef3b7db2f`。传输清单 SHA-256 `4823b65fc3ed8f9646d4a6c176534f0ed0eac24cacbdc7d02a6ae0cb604ee7ae`，总校验清单 SHA-256 `cb9ec49c7d236aef00cc8761569cf7fe4dfa5d0662ff0eaf0cc7f616e4e83107`。第 48 版续页 `D:/workspace/ParallelBayes/output/prospective-ode-return-catalog-48/SUPPLEMENT.json` 的 SHA-256 为 `fb9af9e16d07a34ba4fce478ccc42bbb68e0324263b272504c9dc8a4506cc919`。与第 72 包共用的四个输入文件哈希一致。原 600,711,785 字节 Job 观测日志仍保存在 Windows 保全目录，SHA-256 `9e3b65699e1cc2e8fdc3403f64a9af84e407948d7c599da5fb3d3bae8aa6fc18`。Windows 独立接收逐件通过，重复接收新增 0 字节，含接收清单的 45 个文件大小、修改时间和哈希一致。重放命令随包，Mac 接收和重放待执行。

第 74 包 `D:/workspace/ParallelBayes/output/prospective-ode-cpu-mala-cal3-prediction-closed-return-01` 保存第 3 份基线前预测的完整终态、三份实际短探测、冻结输入、顺序基线启动意图、原预测恢复核验及去标识化的重启证据。20 个成员，单块 3,054,097 字节，SHA-256 `f1c59b46f865b8539749079c391c52b3f4c8feb584d9ee19a11357d8b12c5b70`。传输清单 SHA-256 `ade95b27da6f3cb4a668c33d01b4934f1da750c79ab9915c8e9137ef1c1fbfd9`，总校验清单 SHA-256 `da1e77e810c2d33af2f02cc773554846b4837611dee83eaa8369ba9e61bf0478`。第 49 版续页 `D:/workspace/ParallelBayes/output/prospective-ode-return-catalog-49/SUPPLEMENT.json` 的 SHA-256 为 `f1bb584ce65fc02dfe25d90ad093f8b00364d979bb3a01db2d53d198973e92c1`。Windows 接收逐件核对通过，重复接收新增 0 字节，含接收清单的 21 个文件大小、修改时间和哈希一致。第 3 份基线完整轨迹仍在生成，Mac 接收待执行。

第 75 包 `D:/workspace/ParallelBayes/output/prospective-ode-cpu-mala-cal3-baseline-closed-return-01` 保存第 3 份顺序基线的完整轨迹、实际输入、R 往返、独立路径审计、窗口 4 接续及资源记录。28 个成员，单块 5,234,743 字节，SHA-256 `deec7b78e30b578118c67ad31663d3ff33be5b5bb4bfecf47fffcca6f0ca3c5c`。传输清单 SHA-256 `0e0ed59c300bd549664aa4a132d93fca197f35ef8e9924bcb1e83c00390a6231`，总校验清单 SHA-256 `e87fcb9a29848ec503d313bf06c594ba6f36d7e4df673c640dd316b46b0aec3d`。第 50 版续页 `D:/workspace/ParallelBayes/output/prospective-ode-return-catalog-50/SUPPLEMENT.json` 的 SHA-256 为 `6d7441bdae6f3a8b63633e7305f41a085810081a6f3a8a1865720c4c79cd8013`。首次 Windows 迁移在 262 字符的临时路径失败，保留原接收目录和失败回执。以相同块在短路径 `D:/workspace/ParallelBayes/output/pfu-r75` 验证全部成员，重复接收新增 0 字节，含清单的 29 文件未变。与第 74 包共用的四个原始输入成员哈希一致。Mac 接收与重放待执行。

合并接收索引 `D:/workspace/ParallelBayes/output/prospective-ode-return-75-reception-index-01/RECEPTION-INDEX.json` 的 SHA-256 为 `cf66492d418ec8a082762fcc8e4a3f96fd1555076ec7e013efe6f35101725eff`。索引涵盖 75 个编号包及三个未编号前置或补充，核对 1,864 条成员记录、1,710 个不同路径，重复路径大小和哈希一致。80 个分块共 1,058,948,655 字节。重新核验第 72–75 包的各分块、成员校验清单、Windows 接收回执及第 59 包的源码 bundle，此前分块沿用原核验回执。索引不新增原始副本。完整中断 Job 日志仍在 Windows，原大小与 SHA-256 均登记。Mac 接收与独立重放待执行。

同一 Windows 主机 `LongPathsEnabled=0`。从总索引读取 1,710 个实际成员路径，按原接收器的同级状态目录与 `partials` 拼接方式计算，首次失败所用长根有 12 个临时路径达到或超过 260 个 UTF-16 单元，短根 `D:/workspace/ParallelBayes/output/pfurx75` 下最长为 212 个单元。取最长相对路径搭配少量非科学夹具字节，实际分块、短路径接收、改名和逐文件核验通过，重复接收新增 0 字节。回执 `D:/workspace/ParallelBayes/output/prospective-receiver-path-check-75-01/receipt.json` 的 SHA-256 为 `8d59840b83294a529a1bdf5e3d803e463a9aff617322954a995c13889894ae81`。本次核验覆盖当前索引的路径形状，新增科学数据副本及采样均为 0。

第 76 包 `D:/workspace/ParallelBayes/output/prospective-ode-cpu-mala-cal3-w4-closed-return-01` 保存第 3 份窗口 4 的完整四链轨迹、实际输入、R 往返、独立审计、窗口 8 接续及原生资源记录。28 个成员，单块 15,608,192 字节，SHA-256 `e01ed74de365629c224575542d159df0038085a100d410d4197f9313bd9596d8`。传输清单 SHA-256 `851a665cce97db596bf4d6f5807e17fc9dc1304e66489399f29522758238a580`，总校验清单 SHA-256 `b69cdb2f9b7f70a5a4bb34c8cc7870772f4f05f7e3b645e849b405e5b713d2fd`。第 51 版续页 `D:/workspace/ParallelBayes/output/prospective-ode-return-catalog-51/SUPPLEMENT.json` 的 SHA-256 为 `ed15cdbc8cdabde4b11b5007773d854d0d264781ab083acce3b39aaa06a2a1e9`。Windows 短路径接收逐件通过，重复接收新增 0 字节，含接收清单的 29 文件未变；与第 75 包共用的四个输入成员哈希一致。Mac 接收和独立重放待执行。

第 77 包 `D:/workspace/ParallelBayes/output/prospective-ode-cpu-mala-cal3-w8-closed-return-01` 保存第 3 份窗口 8 的完整四链轨迹、实际输入、R 往返、独立审计、窗口 16 原生接续及原生资源记录。29 个成员，单块 19,281,579 字节，SHA-256 `276877c52c8bb866e3ac642daea64224f598525b823e9c02720992025b4dfae8`。传输清单 SHA-256 `cc2deefa634f89018b88b093853ff63dbdc48c57b06bc8b7168566322dd14730`，总校验清单 SHA-256 `8ad29226dae0365f69f095ff9b59b7bc46b08a01711aff2b8c16e2539201df55`。第 52 版续页 `D:/workspace/ParallelBayes/output/prospective-ode-return-catalog-52/SUPPLEMENT.json` 的 SHA-256 为 `c220ae5daffc60c3e91050c19aac4ca8d67dc401e2bf5de8e4617bb5a8c28ca5`。Windows 短路径接收逐件通过，重复接收新增 0 字节，含接收清单的 30 文件未变；与第 76 包共用的四个输入成员哈希一致。Mac 接收和独立重放待执行。

合并索引 `D:/workspace/ParallelBayes/output/prospective-ode-return-77-reception-index-01/RECEPTION-INDEX.json` 涵盖 77 个编号包及三个未编号前置或补充，SHA-256 为 `913fd7b90fe32ca9f8a26f254515d3dd83dae2a997655cb1a9eb5364eaa99c67`。全索引共有 1,921 条成员记录、1,758 个不同路径，重复成员的大小和哈希一致。82 个分块合计 1,093,838,426 字节。重新核对第 76–77 包的分块、传输清单与 Windows 接收回执，并复核第 59 包源码 bundle；此前分块沿用原核验回执。索引未复制科学原件。Mac 实际接收和独立重放待执行。

第 78 包 `D:/workspace/ParallelBayes/output/prospective-ode-cpu-mala-cal3-w16-closed-return-01` 保存第 3 份窗口 16 的完整四链轨迹、实际输入、R 往返、独立审计、原生资源记录及窗口 32 接续证明。28 个成员，单块 21,778,735 字节，SHA-256 `f15697f274bf5b462ee9ddca19c11f85f1610ca3d8f89ed789587c2f26dfee96`。传输清单 SHA-256 `1ab49a91f6e1e9ca82162c5cc7568563c2b0b63cee2cafb0a3af367502ff8c50`，总校验清单 SHA-256 `c400ef27306fbe07acb37786a12a363a54618e8f51fb28b320b0dcbce4aead4f`。第 53 版续页的 SHA-256 为 `9cb2277c3551f47cf48cee852facc7c99f5016dbcb8ca185aa95711de6a693a8`。Windows 短路径接收逐件通过，重复接收新增 0 字节，28 个成员的哈希与修改时间未变。与第 77 包共用的四个实际输入成员同哈希。Mac 接收和独立重放待执行。

合并索引 `D:/workspace/ParallelBayes/output/prospective-ode-return-78-reception-index-01/RECEPTION-INDEX.json` 的 SHA-256 为 `ab70e42a5d51663d828bee3188444ebac98e0ebf6fd406a8686a2417a886213e`。涵盖 78 个编号包及三个未编号前置或补充，1,949 条成员记录对应 1,781 个不同原始路径。全部重复路径的大小与哈希一致。83 个分块共 1,115,617,161 字节，索引未新增原始副本。已重核第 78 包的成员清单、分块和本机接收回执，并复核第 59 包的重放源码 bundle。

第 79 包 `D:/workspace/ParallelBayes/output/prospective-ode-cpu-mala-cal3-w32-closed-return-01` 保存第 3 份窗口 32 的完整四链轨迹、实际输入、R 往返、独立审计、原生资源记录及窗口 64 接续证明。29 个成员，单块 26,169,166 字节，SHA-256 `5df965f5ebb2a2808adc9d0ec8891959f13cfc96d9ecf977a349db1f06fae4d6`。传输清单 SHA-256 `fdab2a952cadb9307e99eb89b6a1c7538ab09c37a2ee2d2a6d5e7b82242a5e2b`，总校验清单 SHA-256 `54ed5ce5233cb57180734e7ba40f773ae114c38653a2d8e66728c0977cf01209`。第 54 版续页 SHA-256 为 `35cb0647622e2d6799b5cb23d133b521df6823223066c971a39dd48b8ff4ec97`。Windows 短路径接收逐件通过，重复接收新增 0 字节，29 个成员的哈希与修改时间未变。与第 78 包共用的四个实际输入成员同哈希。Mac 接收与独立重放待执行。

合并接收索引 `D:/workspace/ParallelBayes/output/prospective-ode-return-79-reception-index-01/RECEPTION-INDEX.json` 的 SHA-256 为 `6f21a370b985b6338a90bbaa20e37e049a670fc2a4ad638bef83ff66764717f2`。涵盖 79 个编号包及三个未编号前置或补充，1,978 条成员记录，1,805 个不同路径。全部重复路径大小和哈希一致。84 个分块共 1,141,786,327 字节。已重核第 79 包的成员清单、分块及 Windows 接收回执，并复核第 59 包的重放源码 bundle。索引未新增原始副本。

第 80 包 `D:/workspace/ParallelBayes/output/prospective-ode-cpu-mala-cal3-w64-closed-return-01` 包含第 3 份窗口 64 终态和实际输入、独立审计、R 往返、原生资源记录、前三份 15 个配对的对账，以及第 4 份预测的接续证明与实际输入。33 个成员，两个分块合计 33,597,116 字节。第 0 块 33,554,432 字节，SHA-256 `cafe4861f5bdf2c40736b6937d11fd408be2a9b119d151f07164688aa75510f1`。第 1 块 42,684 字节，SHA-256 `047290d9088f7d536bd5e554d1f3e0d31fd95c1aa8550fc46d783dc4046cba76`。传输清单 SHA-256 `8ee8f7b3d27646661bcd02d9d2e2695c188a977299968e0b99ef15b9502b2689`，总校验清单 SHA-256 `4debe2d08c38e2111c8685f18f3751c6c8399d4ba54f13d49be1b5883e3b112e`。第 55 版续页 SHA-256 为 `0f4167a4f163df6fb4aa1e0334a49af8e32c73846b443c35bc4d038ef33557d6`。短路径 Windows 接收逐件通过，重复接收新增 0 字节，33 个成员的哈希和修改时间未变。与第 79 包共用的第 3 份输入四件同哈希。Mac 接收与独立重放待执行。

合并接收索引 `D:/workspace/ParallelBayes/output/prospective-ode-return-80-reception-index-01/RECEPTION-INDEX.json` 的 SHA-256 为 `d1d6c397a7a530c69349bcb284a24b7935e42765fa3970d8a6510275498bec7e`。含 80 个编号包与三个未编号前置或补充，共 2,011 条成员记录、1,829 条不同路径，重复路径的大小与哈希均一致。86 个分块合计 1,175,383,443 字节。已重核第 80 包两个分块、传输清单和 Windows 接收回执，并复核第 59 包的重放源码 bundle，索引未新增原始副本。

第 81 包 `D:/workspace/ParallelBayes/output/prospective-ode-cpu-mala-cal4-prediction-closed-return-01` 保存第 4 份基线前预测、三份短探测、实际输入和顺序基线启动证明。18 个成员，单块 2,996,979 字节，SHA-256 `0a0c75a4573bbb9206476360c90af77a5b0a9708bbc57c7756b862438528cc5a`。传输清单 SHA-256 `2776fc447e649b4469f4ab16e6364e6bcd4432ea9ce9b4e9766691e4dfc9f033`，总校验清单 SHA-256 `6a49eb27992b61fbfeb71677220248e40bc5fc159890aab8cc1e8d563f98c324`。第 56 版续页 SHA-256 为 `c929c8e0acb551a6cb69021a6c5d30ccc6a0a30c1a02249323f632d5815875a2`。Windows 短路径接收逐件核验通过，重复接收新增 0 字节，18 个成员的哈希和修改时间未变。第 4 份输入与第 80 包的四个共用成员逐件同哈希。Mac 接收待执行。

合并接收索引 `D:/workspace/ParallelBayes/output/prospective-ode-return-81-reception-index-01/RECEPTION-INDEX.json` 的 SHA-256 为 `5e0234db646ae190372276521d357bb613bb1377c4127da4ec6c4039d9efc53d`。涵盖 81 个编号包和三个未编号前置或补充，共 2,029 条成员记录、1,840 个不同路径，87 个分块合计 1,178,380,422 字节。重复路径的大小和哈希均一致。已重核第 81 包的分块、清单和本机接收回执，并复核第 59 包重放源码 bundle。

第 81 包原说明的两条命令误引第 80 包的清单名。保留已校验的原说明，在接收端使用以下命令。Windows 已用更正后的命令复核全部 18 个成员，重复接收新增 0 字节。

```sh
manifest=2776fc447e649b4469f4ab16e6364e6bcd4432ea9ce9b4e9766691e4dfc9f033
python -B scripts/windows/compact_transfer.py ingest --manifest "$pack/cal4-prediction-closed.json" --manifest-sha256 "$manifest" --index 0 --chunk "$pack/part-000000.bin" --output "$received"
python -B scripts/windows/compact_transfer.py verify --manifest "$pack/cal4-prediction-closed.json" --manifest-sha256 "$manifest" --output "$received"
```

第 82 包 `D:/workspace/ParallelBayes/output/prospective-ode-cpu-mala-cal4-baseline-closed-return-01` 保存第 4 份完整顺序轨迹、实际输入、独立审计、R 往返、资源观测和窗口 4 原生接续。25 个成员，单块 5,216,812 字节，SHA-256 `496fb499ccac89ac2d0304f62aa308f6e0c6875022bb503db7ca15efa5801d3b`。传输清单 SHA-256 `88074a8c7b3e22643c8dd8d2b9a1baf8c9f33a6da0a681b1db9e7e467a68c2da`，总校验清单 SHA-256 `a6a13b832fad87ebde9cf90153a36c928b7151dba5690e33b19b736156acbe70`。第 57 版续页 SHA-256 为 `da16dbced6a26fb6f967a121c909b3905a0c10232d1a7ed0315a6e786cad69d0`。Windows 短路径接收逐件核验，重复接收新增 0 字节，25 个原始成员的哈希和修改时间未变。与第 81 包共用的四个输入文件同哈希，Mac 独立重放待执行。

合并索引 `D:/workspace/ParallelBayes/output/prospective-ode-return-82-reception-index-01/RECEPTION-INDEX.json` SHA-256 为 `5078caa9a1f2d66f6860c085754a151aca8b63725c3fc524e0016306afdc1b69`。82 个编号包及三个未编号前置或补充共 2,054 条成员记录、1,859 个不同路径，88 个分块共 1,183,597,234 字节。重复路径的大小与哈希一致。已重核第 82 包清单、分块和短路径接收回执，并复核第 59 包源码 bundle。

第 83 包 `D:/workspace/ParallelBayes/output/prospective-ode-cpu-mala-cal4-w4-closed-return-01` 保存第 4 份窗口 4 完整四链轨迹、实际输入、独立审计、R 往返、资源观测和窗口 8 接续。28 个成员，单块 15,534,391 字节，SHA-256 `ddf2cabfff05dafc5e41cef23585ba6b17a935daf4b90f61acad0ea39f3bd9d3`。传输清单 SHA-256 `cb6493c63ead00ad710f5663997b741c6ceae6996e1c037646cf00eac1ae1cab`，总校验清单 SHA-256 `8013b8f8be2b73d2970f85b4b4b5f22492552be126e08317c6154d30b7c8d8f7`。第 58 版续页 SHA-256 为 `b989bf48a55bff753346039f47956c2535a8ab6782912cdfc10d785b947b6686`。Windows 短路径接收逐件通过，重复接收新增 0 字节，28 个原成员的哈希与修改时间未变。第 82 包的四个共用输入文件同哈希，Mac 独立重放待执行。

合并索引 `D:/workspace/ParallelBayes/output/prospective-ode-return-83-reception-index-01/RECEPTION-INDEX.json` SHA-256 为 `fa87a3f400867be98eef9eda342cd210255554a774fd73b187219474eb441382`。83 个编号包及三个未编号前置或补充共 2,082 条成员记录、1,882 个不同路径。89 个分块合计 1,199,131,625 字节，所有重复路径的大小和哈希一致。已重核第 83 包清单、分块和本机接收回执，并复核第 59 包的重放源码 bundle。

第 84 包 `D:/workspace/ParallelBayes/output/prospective-ode-cpu-mala-cal4-w8-closed-return-01` 保存第 4 份窗口 8 的完整四链轨迹、实际输入、独立审计、R 往返、原生资源记录和窗口 16 接续。28 个成员，单块 19,231,194 字节，SHA-256 `5c9a7865f5d7aa26ef242c908e3b0ad459b49b190fdc15e3e27f85bc3e50de30`。传输清单 SHA-256 `5623d4e50b82971c59aa5e8f6bad54f73d903080bfcc6cc48b8a140529a2083b`，总校验清单 SHA-256 `9a620dbbcf7b38277eb5e3536d9f7ab66e99f0d3dcba5190c4d4a621f25c0bf4`。第 59 版续页 SHA-256 为 `d58459b273508172501aa1d349eb1f65fadbed98d53ee8b434477ae0bceca76d`。Windows 短路径接收逐件通过，重复接收新增 0 字节，28 个成员的哈希和修改时间未变。与第 83 包共用的四个实际输入成员同哈希。Mac 独立重放待执行。

合并索引 `D:/workspace/ParallelBayes/output/prospective-ode-return-84-reception-index-01/RECEPTION-INDEX.json` 的 SHA-256 为 `07ea908f6e68376a436bfe4636d7cfbd675e98c822dd4383b00070f0971d82ed`。84 个编号包和三个未编号包共 2,110 条成员记录、1,905 个不同路径，90 个分块共 1,218,362,819 字节。重复路径的大小和哈希一致。已重核第 84 包的分块、清单及本机接收回执，并复核第 59 包的重放源码 bundle。

第 85 包 `D:/workspace/ParallelBayes/output/prospective-ode-cpu-mala-cal4-w16-closed-return-01` 保存第 4 份窗口 16 的完整四链轨迹、实际输入、独立审计、R 往返、原生资源记录和窗口 32 接续。28 个成员，单块 21,451,194 字节，SHA-256 `92b2ab070b0febe3ba9109edb2512a9d557d56aecfd3b92d8027a4b265f52622`。传输清单 SHA-256 `bde32e5bcaea98e65fa94631dce0ab1b3b73c3b5f6b1272e2221861ba8459092`，总校验清单 SHA-256 `2ede9e9735d1dfe419869ec534fbea26e994a8f75027d03fd91442199d746833`。第 60 版续页 SHA-256 为 `f6e536d542770dfc62f9af7aa8cabac2ac1ac94c6879c9495aed42d89119d72c`。Windows 短路径接收逐件通过，重复接收新增 0 字节，28 个成员的哈希和修改时间未变。与第 84 包共用的四个实际输入成员同哈希。Mac 独立重放待执行。

合并索引 `D:/workspace/ParallelBayes/output/prospective-ode-return-85-reception-index-01/RECEPTION-INDEX.json` 的 SHA-256 为 `789ea25d0d61dfd3abfe3cb7d88dcea86e96e1a19d773abef59a04a7261ce089`。85 个编号包和三个未编号包共 2,138 条成员记录、1,928 个不同路径，91 个分块共 1,239,814,013 字节。重复路径的大小和哈希一致。已重核第 85 包的分块、清单及本机接收回执，并复核第 59 包的重放源码 bundle。

第 86 包 `D:/workspace/ParallelBayes/output/prospective-ode-cpu-mala-cal4-w32-closed-return-01` 保存第 4 份窗口 32 的完整四链轨迹、实际输入、独立审计、R 往返、原生资源记录和窗口 64 接续。28 个成员，单块 25,507,564 字节，SHA-256 `3b7f8b26642b80c56301c384c0638ea1e9ec78e3c2267e2e845a092ed5b17535`。传输清单 SHA-256 `5147dbbce3f21d9d0bfacb26023ad70b4d2bf98bb3e056c963bb6398dd024a76`，总校验清单 SHA-256 `99484e1d810092b8457eafbae046121af22ce45a23144663f43762465bc70568`。第 61 版续页 SHA-256 为 `d9173aee36bc0659971abb4c76e95639cf827e32f8acdd016179a5359265a3af`。Windows 短路径接收逐件通过，重复接收新增 0 字节，28 个成员的哈希及修改时间未变。与第 85 包共用的四个实际输入成员同哈希。Mac 独立重放待执行。

合并索引 `D:/workspace/ParallelBayes/output/prospective-ode-return-86-reception-index-01/RECEPTION-INDEX.json` 的 SHA-256 为 `c7f2bfc4d3dce55885850965356e707f5d31a5c0a5c439aae78846802bc4437b`。86 个编号包和三个未编号包共 2,166 条成员记录、1,951 个不同路径，92 个分块共 1,265,321,577 字节。重复路径的大小与哈希一致。已重核第 86 包的分块、清单与本机接收回执，并复核第 59 包的重放源码 bundle。

第 87 包 `D:/workspace/ParallelBayes/output/prospective-ode-cpu-mala-cal4-w64-closed-return-01` 保存第 4 份窗口 64 的完整四链轨迹、实际输入、独立审计、R 往返、资源观察、前四份预测配对汇总及第 5 份输入和预测启动。33 个成员，单块 33,503,535 字节，SHA-256 `1835eff642b5f075a6e4d4d82dc3233fd0b84c5ed426c031fe0849702dc2ef4c`。传输清单 SHA-256 `1a88665d23b4dba2712133cd1088065fce5b3d29dbab41ab2f0ce7a77e3fbd46`，总校验清单 SHA-256 `28c6f2e18df4ea2f20a50ea407e3c22b172a0618b04b85fdb6a915f0f88385c1`。第 62 版续页 SHA-256 为 `1a80315e40a919db9bb8aa585e6c3eee6072fe4a86102b7635c6369ae8924a13`。Windows 短路径接收逐件通过，重复接收新增 0 字节，33 个成员的哈希及修改时间未变。与第 86 包共用的第 4 份实际输入同哈希。Mac 独立重放待执行。

合并索引 `D:/workspace/ParallelBayes/output/prospective-ode-return-87-reception-index-01/RECEPTION-INDEX.json` 的 SHA-256 为 `fe91039091df77dc8104cf1d922170c3184b9d17ab0f6cc2e91eef7ebf231772`。87 个编号包和三个未编号包共 2,199 条成员记录、1,975 个不同路径，93 个分块共 1,298,825,112 字节。重复路径的大小与哈希一致。已重核第 87 包的分块、清单与本机接收回执，并复核第 59 包的重放源码 bundle。另核对 90 个包的随包说明路径和命令引用。第 81 包使用上文更正的命令，未编号的拟合回执前置包使用本节开头的接收说明。

第 87 包的索引与源码交接回执位于 `D:/workspace/ParallelBayes/output/prospective-ode-return-87-source-receipt-01`。增量 Git bundle 为 66,607 字节，SHA-256 `ac5765a79cd713a8a31c36dc5580210e87563dc8ee3b46d2bedf9bfb629e526a`，HEAD 为 `e1c9e9daf9c04ed14c2586c0a9d085bf4f668ab4`，前置是第 59 包的 `a389c25bdb97c4d516f4da9fbb88157a07df6cec`。Windows 的 `git bundle verify` 已通过。回执目录的 `SHA256SUMS` 文件 SHA-256 为 `24d453de27e847bedb3be66741cc1e33242be60c4fc0cdfa008151b9f7ce2277`。

第 88 包 `D:/workspace/ParallelBayes/output/prospective-ode-cpu-mala-cal5-prediction-closed-return-01` 保存第 5 份实际冻结输入、三个短探测数组、基线前决策、求解日志及顺序基线接续。18 个成员，单块 2,984,845 字节，SHA-256 为 `d58102f57f5c8342fd56067db95ebcf19bfd6c77797412ca6635d2fe6511ed34`。传输清单 SHA-256 为 `6dac22b11a8be16e1bdbba28ac6896f7cff579d08e697662d3529248bf31af54`，接收清单 SHA-256 为 `45ab3fdf5cd8a2606f98ff8b054fa0141aa24591f01fdec81dceb0e5b2ce54a1`。第 63 版续页 SHA-256 为 `45d3bbd9b537515dd2ed3d933b73fb633ac99ea1d5c045c167536c7677f121f4`。Windows 短路径接收逐件通过，重复接收新增 0 字节，18 个成员的哈希与修改时间未变。与第 87 包共用的四个实际输入成员同哈希。Mac 独立接收待执行。

合并索引 `D:/workspace/ParallelBayes/output/prospective-ode-return-88-reception-index-01/RECEPTION-INDEX.json` 的 SHA-256 为 `8066e0869b70d79d853f5fe3959f3ec031ed4158c9294537331fe8d8e9f07a10`。88 个编号包和三个未编号包共 2,217 条成员记录、1,986 个不同路径，94 个分块共 1,301,809,957 字节。重复路径的大小和哈希一致。已重核第 88 包的分块、清单与本机接收回执，并复核第 59 包的重放源码 bundle。

第 89 包 `D:/workspace/ParallelBayes/output/prospective-ode-cpu-mala-cal5-baseline-closed-return-01` 保存第 5 份完整顺序轨迹、实际冻结输入、独立审计、R 往返、两份资源观察及窗口 4 的接续和观察拒绝记录。28 个成员，单块 5,719,108 字节，SHA-256 为 `1da79e7aea6ecf9e1ab53287be3366f7756a8bd74d06e1f33c36e3cd87846df9`。传输清单 SHA-256 为 `278c119bab8a635ef5fbdf01c188b242ed619633634bd478661aa26c1f4fcc01`，接收清单 SHA-256 为 `6238653b7386d5646a66efcfb7dc25f20d2fd5d0aef4e427508fbd8236c7b5bd`。第 64 版续页 SHA-256 为 `309e6ca781b11041aeaea42c5482ff3a1312e5fd8a94672a5949641bc953f78c`。Windows 短路径接收逐件通过，重复接收新增 0 字节，28 个文件的哈希与修改时间未变。与第 88 包共用的四个实际输入成员同哈希。Mac 独立接收与重放待执行。

合并索引 `D:/workspace/ParallelBayes/output/prospective-ode-return-89-reception-index-01/RECEPTION-INDEX.json` 的 SHA-256 为 `7c20b73e7b1f9afb24fed5d75f9b629d372c9d7e1330e5c40768f6a8b524d884`。89 个编号包和三个未编号包共 2,245 条成员记录、2,008 个不同路径，95 个分块共 1,307,529,065 字节。重复路径的大小和哈希一致。已重核第 89 包的分块、清单和 Windows 接收回执，并复核第 59 包的重放源码 bundle。

使用第 88 版接收索引检查了 91 个包，其中 90 份具有随包说明。31 份说明可与总校验清单直接绑定，31 份含字面清单哈希，30 份逐项列出分块。核对结果沿用上文给出的第 81 包命令更正和未编号拟合前置包接收说明。审计回执 `D:/workspace/ParallelBayes/output/prospective-ode-return-88-guide-audit-01/READ-ME-AUDIT.json` 的 SHA-256 为 `62b6d6c68b6e4405a60bfc50db281f4b1d41c4612997d0de1066c861392d8511`。

第 90 包 `D:/workspace/ParallelBayes/output/prospective-ode-cpu-mala-cal5-w4-closed-return-01` 保存第 5 份窗口 4 完整四链轨迹、实际输入、独立审计、R 往返、资源和容量观察及窗口 8 接续。31 个成员，单块 15,543,872 字节，SHA-256 为 `3242fd744f6ece734238260225fb12994c45a8c4013bd9d6700265ebf364a065`。传输清单 SHA-256 为 `45820ef1b71a9963b512b1945ef355a6736e30d0b358eacd738ecaf44a77903f`，总校验清单 SHA-256 为 `4fc58cbd8d723f2555085be8782301a66ed8b31a904b281c0f365db354a47eb9`。第 65 版续页 SHA-256 为 `a7a30738759bb6a2b049251cd9db86058512db3a1eab4f94a5e646720f03e6bc`。Windows 短路径接收逐件通过，重复接收新增 0 字节，31 个成员哈希及修改时间一致。与第 89 包共用的四个实际输入成员同哈希。

第 90 包原说明误写基线前预测所在的包号。第 5 份预测在第 88 包，顺序基线在第 89 包，续页记录的两个绑定均已核对。随包原说明继续保存，重放命令和校验和仍可使用。Mac 独立接收与重放待执行。

合并索引 `D:/workspace/ParallelBayes/output/prospective-ode-return-90-reception-index-01/RECEPTION-INDEX.json` 的 SHA-256 为 `789ba5747a496aeec24c520d5f8640e0fb6647b7cd47d72f27d5266da7a6feb3`。90 个编号包及三个未编号包共 2,276 条成员记录、2,034 个不同路径，96 个分块共 1,323,072,937 字节。重复路径的大小和哈希一致。已复核第 90 包分块、清单、Windows 接收回执和第 59 包的重放源码 bundle。

第 91 包 `D:/workspace/ParallelBayes/output/prospective-ode-cpu-mala-cal5-w8-closed-hold-namespaced-01` 保存窗口 8 的完整四链轨迹、冻结输入、原部分轨迹、独立审计和边界停点。39 个成员，单块 26,415,389 字节，SHA-256 为 `24d8a2ea24dd837eec8319131242630461e8127f80dcb4cf8a1ae1712c9261a1`。传输清单 SHA-256 为 `3c5a8d3d5151e77aa80fbb360ec2ddb9ffe4466d9c8f47e24f4bca48f2515a10`，接收清单 SHA-256 为 `066026d619d4c49569c99b9a9cdb3a3d1fa2b79788eb8dc8fc96f89851427128`。第 66 版续页 SHA-256 为 `a595cf4f719f50f29a29ffc1a4957d135b5b85ff70d1c0c768bc6ea7124ea8b4`。Windows 已逐件核验，重复接收新增 0 字节。

原版本回传使用和第 90 包相同的意图路径，合并器拒绝了两个不同尝试的同名内容。保留原包与失败记录，恢复尝试改为独立接收路径。首次以硬链接准备源文件遇到 Windows 访问拒绝，随后用已校验的复制完成独立接收路径，源结果未改动。已验证合并索引 `D:/workspace/ParallelBayes/output/prospective-ode-return-91-reception-index-01/RECEPTION-INDEX.json` SHA-256 为 `2f9e03c543dda9c590384c18c0a5eeca0ec717de0049fc5cc9dcaa5ad6a59ea4`，包括 2,315 条成员记录、2,069 个独立路径，97 块共 1,349,488,326 字节。重新读块和源码包后的回执 SHA-256 为 `6bedaebf11f0e68a4af9513d28310c833ed3b94f51c57e1508fc645ce530a7cc`。Mac 接收与独立重放待执行。

### 历史中断 Job 原始日志

已为四份已停止的 Windows Job 全量观察日志及各自保全回执生成独立按需分块计划。第 89 版索引登记的三份之外，此次也包含最早保全的窗口 32 原始观察流。四份日志共 12,500,277,121 字节，已全部对照原保全 SHA-256 重新读取核验，计划前后原文件大小与修改时间一致。

清单位于 `D:/workspace/ParallelBayes/output/prospective-ode-interrupted-job-logs-plan-01/INTERRUPTED-JOB-LOGS.json`，SHA-256 为 `69d311a57c73d2daa3837bb8022e7be2528ff72b6eb03204bf795dd3036e84dc`。8 个成员共 12,500,351,043 字节、187 块，上限 64 MiB。已实际生成并校验 67,108,864 字节的第 0 块，SHA-256 为 `2907fe96128a496b67c3309dca33b44a1a31e771fcc327f8fcd115d8f6526334`。计划回执 `PLAN-RECEIPT.json` 的 SHA-256 为 `5569e10207cc6431454c959a227ab7afd3a23fed85a453891a2118dbdd4c4fca`。其余 186 块按随包说明生成。Mac 接收时按块号顺序组装，并复核已保全日志的完整哈希。

随后用同一清单实际生成了第 149 块，读取窗口 32 原日志中从 4,312,261,578 字节开始的区间。块大小为 67,108,864 字节，SHA-256 为 `a2c5529051eeaa1979612a1a84f727433a625719df9de532a17f900bf0eba5d0`。首条命令在落盘后因打印字段重名退出，已用独立命令从磁盘核验现有块和清单。块及回读回执位于 `D:/workspace/ParallelBayes/output/prospective-ode-interrupted-job-log-large-offset-check-01`，回读回执 `EXAMPLE-VERIFICATION.json` 的 SHA-256 为 `a49e868f5114cfeade0b1f8fffd62afa2071d3980090e5311afd370ad99aa319`。Mac 端仍按计划块序接收。

### Mac 传输预检

将各包目录按索引中的目录名放在同一个本地目录。用当前回传源码检出执行，`pack_root` 指向各包的父目录，`index` 指向所收到的第 90 版 `RECEPTION-INDEX.json`，回执使用新路径。

```sh
python3.12 -B scripts/prospective_plan/verify_return_index.py \
  --root "$pack_root" --index "$index" \
  --index-sha256 789ba5747a496aeec24c520d5f8640e0fb6647b7cd47d72f27d5266da7a6feb3 \
  --receipt transfer-audit-90.json
```

Windows 已用该命令对应的原生 Python 入口重新读取 93 份清单、96 个分块的全部 1,323,072,937 字节和 61 个 Git bundle。已核对每个分块的大小与 SHA-256、各 bundle 的 SHA-256 和声明的 Git ref，以及 2,034 条原始成员路径的大小与哈希一致性。传输预检直接读取分块，产生一份 JSON 回执。接收和独立科学重放按各包说明执行。

第 90 版复核结果保存在 `D:/workspace/ParallelBayes/output/prospective-ode-return-90-portable-verification-01/TRANSFER-AUDIT.json`，SHA-256 为 `6ba14b9bce5ed0d3a169d629c8728deb4c5d247dcae076825aae2e5dbc1d5135`。工具与第 89 版一致，传输相关 21 项测试已通过，JUnit `tests.xml` SHA-256 为 `43406029c304719e3bf8fd5937439a85ce343dd0511138e2d66bb6b51049df9e`。本次预检新增采样数为 0。

`scripts/prospective_plan/issue_windows_qualification.py` 使用同一原生主机锁，重新核对实际 880 项的原始资产、31 批独立全路径回放、R 重建、24 次演练、长链 NUTS、24 项性能剖析与三份最长预算预测比较。明确留证的编译失败可以与同输入的有效 eager 路径并存。预测超出预设倍数的结果原样保留。签发文件绑定原始台账 SHA-256，容量确认另用 `prospective_capacity.py`。

在所有原生任务结束且 R 重建完成后，以新的 `windows_qualification.json` 路径运行：

```powershell
& $pbPython -B scripts/prospective_plan/issue_windows_qualification.py --evidence-output $pbEvidence --host-lock $pbLock --output $pbQualification
```

当前只验收拒绝条件和记录绑定。便携核验 8 通过、0 失败、0 跳过，`output/qualification-issuer-tests-02/tests.xml` 的 SHA-256 为 `9cb00dcde4d0309e6b6c86e637d172f53ca2e64fa1af2243076ad64cc8ef4b20`。实际原生共享锁竞争返回 `HostBusy`、退出码 1，未写资格回执。`output/qualification-issuer-native-guard-observation-01/receipt.json` 的 SHA-256 为 `026fc0591c1ea2b5e925166d92e22ac7e08fb2082262a3f657a3fc907ca6358f`。完整签发待实际资格完成，新增正式留出调用为 0。

`scripts/windows/run_qualification_issuer_after_closeout.ps1` 等待原始对账、R 重建及有界回传规划的原生控制器。进程等待依据登记 PID、创建时间、命令行与真实句柄。对账和 R 重建确认成功后，它从记录的提交建立独立检出，再以原共享锁启动只读签发工具。实际通过时，输出目录保存最终资格回执、增量源码 bundle 和成员 SHA-256。进程身份异常、输入证据缺失或校验失败均保留原错误，供接续排查。
