# Windows 实测容量账

2026-11-23 03:12 JST 已从本机 Windows 11 读取物理卷、内存、CPU、显示设备和驱动。工作目录在 D 卷，NTFS，总容量 2,000,381,014,016 字节，观测空闲 1,366,619,246,592 字节。RTX 5080 驱动 616.56，设备总显存 16,303 MiB，查询时空闲 14,547 MiB。后者是设备瞬时余量。单任务分配、保留和峰值须从实际运行回执核验。C、D 卷完整数值、机器版本和原命令保存在 `output/prospective-capacity-observation-01/native-observation.json`，SHA-256 `83ba78eecc2c030fa2d73d91e027b7e40f3ed2bb7e4aeef7ddd37e077ef041cc`。

`prospective_capacity.py` 按原协议把 Windows 独占机时、Windows 工作盘、Mac 接收峰值和长期归档分别与已确认额度的 80% 核对。共用同卷的角色另合计实际并存峰值。分别核对单任务 RAM 和 VRAM，分开保存物理观测、实际预算及保守用量的证据哈希。最新回归 **73 通过、0 失败、0 跳过**，XML SHA-256 `7d5d6f52e51f35d7fe147bcc8ad4bc1436ce59d25e37a32da68d735a12b9c9e3`。测试覆盖缺少额度、成员哈希变动、80% 边界和同卷容量不够。

实际待核对报告 `output/prospective-capacity-observation-01/assessment.json` 的 SHA-256 为 `0eb789beb22043db24b007aec73aa6e39026fb7139d177ccb7e392128d89eb03`。正式完整保守用量待资格实测，独占机时额度、确认空间、Mac 接收卷与长期归档卷待收齐。未知值保留空值。现有报告状态为 `pending`，正式 `capacity.json` 尚未签发。资格运行保持原计划，正式留出采样为 0。
