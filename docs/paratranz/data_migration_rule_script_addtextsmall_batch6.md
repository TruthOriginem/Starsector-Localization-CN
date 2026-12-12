# RC9 `rules.csv` 同源含 `AddTextSmall` `$script` 第六批 10 键筛查与 9 键隔离试写

本复核基于本地 `0.985` 提交 `ca94a16e` 与第五批 `DATA/AUDIT`（`TEMP/rc9-addtextsmall-batch5-publish-f7cc1de3/{candidate,audit}`，前五批 49 键已晋升），从 canonical 零基索引 `#9062`（`rules.csv#lptPostAccept$script`）起按序筛查接下来的 **10 个** pending 同源 `AddTextSmall` `$script` 候选：`9062, 9147, 9156, 9160, 9173, 9179, 9207, 9456, 10206, 10217`（其间跳过已核销或已写入的 `#9447` `standfastGiveOffering$script`〔`not_loaded`〕、`#9709` `kdDevToggleKantaProtectionOn$script`、`#9710` `kdDevToggleKantaProtectionOff$script` 与 `#10193` `ZGRmakePitch9OMKIscan0$script`〔`verified_write`〕，区间内无 `changed_source` 跳过项）。逐键台账见 [data_migration_rule_script_addtextsmall_batch6.tsv](data_migration_rule_script_addtextsmall_batch6.tsv)。

**当前处置**：**9 键**（`9147, 9156, 9160, 9173, 9179, 9207, 9456, 10206, 10217`，含 **10 条** `AddTextSmall` 指令，其中 `#10206` 含 2 条）通过语义、控制、颜色/无色后缀、前导空格与守卫核对，原样复用 RC8 旧译仅替换 `AddTextSmall` 首个带引号显示参数，在新 TEMP 隔离目录通过重放、全量审计与原生验证；**1 键**留审 `pending`（`#9062` `rules.csv#lptPostAccept$script` 仅含 `#AddTextSmall` 注释行且不由 RC9 加载执行），不放宽规则、不补译。已更新[共享审计总表](data_migration_rc9_audit.md)及本地隔离 DATA/AUDIT 指针，USE 与 FORMAL 不变。

## 1. 基底与范围

- 校验基底：`DATA` 为 `TEMP/rc9-addtextsmall-batch5-publish-f7cc1de3/candidate`（含前五批 49 键），`AUDIT` 为同目录 `audit`，`USE` 为 `TEMP/starsector-rc9-use-audit-863c4949`（盘点 `data-inventory-checked/data-audit.json`），`FORMAL` 为 `TEMP/rc9-xp-formal-111e78d7-7b683554/bundle/formal`，原版规则为 `F:/Game/Starsector/0985-RC9/starsector-core/data/campaign/rules.csv`。
- 隔离产出：新建 TEMP 目录 `TEMP/rc9-addtextsmall-batch6-publish-ca94a16e`，仅修改 `data/campaign/rules.csv` 的 9 格 `$script`，其余 673 个叠加文件与既有回执完整保留。

## 2. 复用既有证据与 RC9 原生核实

核对 `original/data/campaign/rules.csv`、`localization/data/campaign/rules.csv`、RC9 原版 `rules.csv`、`AUDIT` 台账、既有 `audit_rc9_data_dispositions.py` 守卫，并使用 `javap` 检查 RC9 `Rules`、`AddTextSmall`、`AddRemoveCommodity`（`AddCommodity` / `AddCredits`）、`ShowImageVisual`、`ShowDefaultVisual` 与 `Misc` 高亮色获取方法：

1. **原文与非显示字段一致性**：10 条候选规则的 `id`、`trigger`、`conditions`、`script` 原文与 `notes` 在 RC8 与 RC9 原版之间均逐字节一致，基底 `DATA` 中 10 格 `$script` 均为 RC9 原文，且与既有各批守卫均无冲突。
2. **`#9062` `lptPostAccept$script`（不合格/留审）**：唯一内容为 `#AddTextSmall "Luddic pilgrims boarded $shipOrFleet" highlight` 注释行；`javap` 实核 RC9 `Rules` 加载 `script` 时按 `trim().startsWith("#")` 直接跳过，不解析也不执行，不得作为活跃 `AddTextSmall` 写入或写回执，保留 `pending`。
3. **`#9147` `rdsmFinishedRaid$script` 与 `#9156` `rdsmPlanetGetDataDistraction2$script`**：两键均原样复用 `"获得了 $rdsm_megacorpName 的数据核心"`，保留 `$rdsm_megacorpName` 变量、`highlight` 颜色、`$global.rdsm_gotData = true`、`Call $global.rdsm_ref updateStage` 与前者 `ShowImageVisual salvor_ruins`；两行 `$text`（`#9148`、`#9157`）与 `$options`（`#9149`、`#9158`）均已在 `DATA` 写入。
4. **`#9160` `rdsmreturnToContact2$script`**：原样复用 `"已移交数据核心"`，保留 `$global.rdsm_returnedData = true 0`、`Call $global.rdsm_ref updateStage` 与 `FireAll PopulateOptions`；同行 `$text`（`#9161`）已在 `DATA` 写入。
5. **`#9173` `RSOMfakeAccept$script`**：原样复用 `"已接收到敌对走私者据点的 IFF 代码"`，保留 `$option = contact_accept 0` 与 `FireBest DialogOptionSelected`（派发至 `contactMissionAcceptGeneric`）；上游 `RSOMofferTextContact2` / `RSOMofferAsk1` / `RSOMofferAsk2` 的 `rsom_fakeAccept` 选项均已写入。
6. **`#9179` `rsomDidRaidOutro$script` 与 `#9207` `rsomAvoidCombatOutro$script`**：两键均原样复用 `"掠夺据点"`，完整保留 `$global.rsom_raidedOutpost = true`（后者）、`AddCommodity $rsom_productID $rsom_quantity`、`Call $global.rsom_ref updateStage`、`FireAll PopulateOptions` 与 `ShowDefaultVisual`；两行 `$text`（`#9180`、`#9208`）均已在 `DATA` 写入。
7. **`#9456` `defaultDaudHolo2$script`**：原样复用 `"获得了霸主 150 周年纪念活动全息体验影像"`，保留 `$gotHoloExperience = true`、`$player.gotHegemonyHoloExperience = true` 与 `FireAll PopulateOptions`；同行 `$text`（`#9457`）与上游 `defaultDaudHolo$options`（`defaultDaud_holoExperience`）均已在 `DATA` 写入。
8. **`#10206` `ZGRmakePitch9both2$script`**：同脚本含 2 条 `AddTextSmall`，分别原样复用 `"已传输 '威胁' 的遭遇数据"` 与 `"已传输异常遭遇数据"`（保留 `'威胁'` 单引号与 `highlight` 颜色），完整保留 `$global.gaveZGRthreatData = true`、`$global.gaveZGRdwellerData = true`、`$option = zgr_makePitch9both2aside 0` 与 `FireBest DialogOptionSelected`（下游 `ZGRmakePitch9bothAside*` 与 `ZGRstartPitch9both3*` 展示字段均已写入）。
9. **`#10217` `ZGRstartPitch9threat2$script`**：原样复用 `"已传输异常遭遇数据"`（与 `#10206` 第 2 条及 `#10226` 一致，对应 `!$global.foundOneslaught` 分支），保留 `$global.gaveZGRthreatData = true`、`$option = zgr_makePitch9threat3 0` 与 `FireBest DialogOptionSelected`（下游 `ZGRstartPitch9threat3/3z` 均已写入）。

## 3. 逐键处置明细（按 canonical 索引顺序）

| 零基索引 | 规则 ID | 处置 | 显示片段（条数/颜色/前导空格） | 同行 `$text/$options` 状态 | 核对结论 |
| ---: | --- | --- | --- | --- | --- |
| `9062` | `lptPostAccept` | `hold_commented_out`（保持 `pending`） | 1 条 `#` 注释行（未写入）：`卢德朝圣者们登上了你的$shipOrFleet` | `text=verified_write`; `options=empty` | **留审阻断**：`#AddTextSmall` 为注释行，RC9 不加载执行 |
| `9147` | `rdsmFinishedRaid` | `verified_write` | 1 条 `highlight`（0 空格）：`获得了 $rdsm_megacorpName 的数据核心` | `text=verified_write`; `options=verified_write` | 合格：保留 `$rdsm_megacorpName` 与 `ShowImageVisual salvor_ruins` 等 3 条控制 |
| `9156` | `rdsmPlanetGetDataDistraction2` | `verified_write` | 1 条 `highlight`（0 空格）：`获得了 $rdsm_megacorpName 的数据核心` | `text=verified_write`; `options=verified_write` | 合格：对齐 `#9147`，保留 `updateStage` 等 2 条控制 |
| `9160` | `rdsmreturnToContact2` | `verified_write` | 1 条 `highlight`（0 空格）：`已移交数据核心` | `text=verified_write`; `options=empty` | 合格：保留 `updateStage` 与 `PopulateOptions` 等 3 条控制 |
| `9173` | `RSOMfakeAccept` | `verified_write` | 1 条 `highlight`（0 空格）：`已接收到敌对走私者据点的 IFF 代码` | `text=empty`; `options=empty` | 合格：保留 `contact_accept` 派发链路 |
| `9179` | `rsomDidRaidOutro` | `verified_write` | 1 条 `highlight`（0 空格）：`掠夺据点` | `text=verified_write`; `options=empty` | 合格：保留 `AddCommodity`、`ShowDefaultVisual` 等 4 条控制 |
| `9207` | `rsomAvoidCombatOutro` | `verified_write` | 1 条 `highlight`（0 空格）：`掠夺据点` | `text=verified_write`; `options=empty` | 合格：对齐 `#9179`，保留 5 条控制 |
| `9456` | `defaultDaudHolo2` | `verified_write` | 1 条 `highlight`（0 空格）：`获得了霸主 150 周年纪念活动全息体验影像` | `text=verified_write`; `options=empty` | 合格：保留 `$gotHoloExperience` 等 3 条控制 |
| `10206` | `ZGRmakePitch9both2` | `verified_write` | 2 条 `highlight`（0 空格）：`已传输 '威胁' 的遭遇数据` / `已传输异常遭遇数据` | `text=empty`; `options=empty` | 合格：双 `AddTextSmall` 精确替换，保留 4 条控制与下游派发 |
| `10217` | `ZGRstartPitch9threat2` | `verified_write` | 1 条 `highlight`（0 空格）：`已传输异常遭遇数据` | `text=empty`; `options=empty` | 合格：对齐 `#10206` L1，保留 3 条控制与下游派发 |

## 4. 新 TEMP 隔离试写与原生验证结果

所有重放、审计与原生验证均在新建 TEMP 目录 `TEMP/rc9-addtextsmall-batch6-publish-ca94a16e` 执行（见 [批次工具说明](../../para_tranz/temporary_scripts/rc9_addtextsmall_batch6/README.md)）：

- **重放与正控**：`replay` 复用 `rc9_addtextsmall9.replay.replay_batch` 基于 `DATA`（`rc9-addtextsmall-batch5-publish-f7cc1de3/candidate`）写入 9 格并生成 `candidate/`，核对基底含前五批 49 键且无重复或重叠回执；二次重放幂等（0 写、9 已存在）；逆向切片逐字节还原基底；673 个非目标叠加文件逐字节不变；`#9062` 保持原版未写入。
- **全量对账与守卫**：`audit_rc9_data_dispositions.py`（已接入 `rc9_addtextsmall_batch6.guards.verify_overlay`）对新候选层执行审计通过：`verified_write` 由 `16,494` 净增 `+9` 至 `16,503`，`write_receipts` 由 `16,498` 增至 `16,507`，`pending` 由 `1,315` 降至 `1,306`（`review_rule_action_or_markup` 由 `394` 降至 `385`），其余 `same_key_same_source_candidate: 621`、`changed_source: 249`、`missing_key: 51`、`not_loaded: 28`、`covered_alias: 9`、`retain_rc9: 1` 均不变。
- **`VerifyAddTextSmall`**：实测 9 规则共 `10` 条 `AddTextSmall` 命令，确认仅 `params.get(0)` 变为预期中文且颜色（`highlight`）与原版一致。
- **`VerifyRc9DisplayBodyReadback`（10,627 规则全表三端回读）**：
  - `stock -> base`：`10,627` 条规则、`11,410` 格显示变化。
  - `base -> candidate`：`10,627` 条规则、精确 `9` 格变化（即本批 9 个 `$script`）。
  - `stock -> candidate`：`10,627` 条规则、`11,419` 格显示变化。
- **`VerifyScript9Batch6Native`（AST 与代理执行）**：
  - `stock`、`base`、`candidate` 三端各自全量加载 `10,627` 条规则，加载告警均为 `502` 条一致。
  - 校验 9 合格规则及 1 留审规则（`lptPostAccept` 仅加载 `0` 条活跃表达式）共 `39` 条表达式 AST 签名在三端一致。
  - 在代理环境下覆盖 **14 条** `RuleAPI.runScript` 执行轨迹（含 `lptPostAccept#held` 0 条输出、`RSOMfakeAccept` 派发 `contactMissionAcceptGeneric` 及对 `contactPrintAcceptTextGeneric` 多句 `OR` 文本成员校验、`rsomDidRaidOutro`/`rsomAvoidCombatOutro` 的 `AddCommodity` 与 `ShowDefaultVisual`、`ZGRmakePitch9both2` 4 条 `OMKI/AbyssMercs` 分支与 `ZGRstartPitch9threat2` 2 条 `AbyssMercs` 分支），`stock` 与 `candidate` 控制与内存快照全同，`base` 与 `candidate` 除 10 处目标 `AddTextSmall` 文本外所有级联展示与控制事件全同；执行起止 live 指针一致。
- **负控与单元测试**：`para_tranz.temporary_scripts.rc9_addtextsmall_batch6.test_batch`（含 `#9062` 写入与写回执拦截、缺回执、幽灵回执、颜色/缩进/控制指令删改、`ZGRmakePitch9both2` 双行校验）与前五批测试、`test_audit_rc9_data_dispositions` 共 49 项单元测试全部通过；Java 原生 `A` 解析器负控拦截颜色篡改、去色与前导空格篡改。

## 5. ZGR 相关显示字段

`ZGRtechReturnDisableOMKIcheck$text` 与 `ZGRstartPitch9aNoThreat$text` 未发现 RC8 完全相同的正文，不套用相似的旧译。前者的 `options` 与 RC8 `ZGRtechPlayerOMKIbother`、`ZGRtechPlayerHasOptionOMKI` 共用 `zgr_makePitch9OMKIbuy`，标签和两处旧译均相同，但 RC9 增加了 `1:` 顺序前缀。该选项另核对复用，不计作新词条。

## 6. 验证边界、留审项与下一入口

- **验证边界**：未启动完整游戏客户端、OpenGL 界面渲染或加载真实存档遍历剧情；未改动旧 TEMP、`localization/`、游戏目录、平台或远端。
- **本次留审项**：`#9062`（`rules.csv#lptPostAccept$script`，仅含 `#AddTextSmall` 注释行）。
- **下一入口**：`AddTextSmall` 同组下一个待核对 canonical 入口为 `#10218`（`rules.csv#ZGRstartPitch9threat2OMKI$script`）。
