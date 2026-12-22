# RC9 tooltips.json 两层旧译迁移候选

8 项来自映射外对账 `dbf3620c`，不属于原 DATA 的 17,847 条或 FORMAL 的 12,518 条。对账明细保存在 [映射外台账](data_migration_unmapped_reconciliation.tsv)。当前 DATA 层仍未合入此候选，正式 `localization/` 未改写。

| 处置 | JSON 路径 | 依据 |
| --- | --- | --- |
| 隔离试写 | `$.logistics.credits`、`$.logistics.crew`、`$.logistics.marines` | RC8 与 RC9 原文一致，RC9 物流提示实际读取，无格式参数 |
| 隔离试写 | `$.misc.jumpPointNormal`、`$.misc.jumpPointStar` | RC8 与 RC9 原文一致，RC9 跳跃点提示实际读取；恒星旧译弱化了危险程度，后续可交译者润色 |
| 留审 | `$.logistics.supplies` | RC9 原版 Jar 未找到此键的消费者，舰队补给提示使用其他路径 |
| 留审 | `$.misc.jumpPointGasGiant` | 旧译把离开超空间的方向写反，且漏译气态 |
| 留审 | `$.warroom.combatTime` | RC9 原版 Jar 未找到此键的消费者，旧译把已流逝时间写成倒计时 |

映射保留原有两个三层表达式及其 51 个键，另用五条精确路径列出试写项。留审项暂不加入映射，因为现有导出器会从 RC8 `localization/` 自动取旧译；这些旧译需先审核，避免误传平台。全量两层叶键扫描在本次 RC9 文件中仅发现上述 8 项，没有额外的新显示键或新译文。三层映射与两层白名单无重复。映射扩展后的未来导出数量与历史 17,847 条基准分开核算，平台上传仍需安全模式及人工审核。

隔离重放入口为 `uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_unmapped_tooltips8.replay --core <RC9完整图形镜像的starsector-core> --java <完整Java 17> --output <尚不存在的TEMP子目录>`，默认读取当前 DATA 和 FORMAL 指针，不更新指针。脚本校验源文、旧译、51 个历史映射、独立 354 行台账、DATA 回执、FORMAL 台账与重放期间输入稳定性；仅生成独立 overlay 和八项台账，反向差异与幂等性检查限制为五处写入。执行须在仓库根目录，并设置 `PYTHONDONTWRITEBYTECODE=1`。

复跑基底已包含第四组规则正文和首批 `AddTextSmall`，FORMAL 已包含 M1a。实测核对 DATA/AUDIT 17,847 行、16,466 个物理回执与 FORMAL 12,518 行，八键均不与两份历史台账重叠，起止指针及相关输入未变化。原生探针使用 RC9 原版 Jar；图形模式须提供带 `graphics/backgrounds/background4.jpg` 的完整 RC9 资源目录，探针只从该目录读取，输出都留在 TEMP。

真实 `StarfarerStrings` 回读、物流提示与跳跃点工厂的构造、标签布局和离屏绘制在 stock、candidate、candidate-cjk-proxy 三种模式通过；CJK 模式五条译文宽度均为正且未超框，三条留审保持原文。探针使用 Pbuffer、空目的地跳跃点、最小 Sector 及仅提供玩家势力标题配色的隔离对象，CJK 模式从本地字体副本加载字形；不启动完整客户端，不能代替游戏内悬停验收或发布验证。
