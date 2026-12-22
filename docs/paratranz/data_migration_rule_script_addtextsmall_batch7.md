# RC9 `rules.csv` 同源含 `AddTextSmall` `$script` 第七批 10 键筛查与 9 键隔离试写

本复核基于本地 `0.985` 提交 `10394fb1` 与第六批 `DATA/AUDIT`（`TEMP/rc9-addtextsmall-batch6-publish-ca94a16e/{candidate,audit}`，前六批 58 键已写入），从 canonical 零基索引 `#10218`（`rules.csv#ZGRstartPitch9threat2OMKI$script`）起按序筛查接下来的 **10 个** pending 同源 `AddTextSmall` `$script` 候选：`10218, 10226, 10332, 10612, 10771, 10834, 10859, 10900, 10954, 11066`（其间跳过已写入的 `#10270..#10288` `GRBHexamine*` 7 键、`#10818` `sdtuPostHyderMission2$script`、`#10961` `sdtuCadenAgentTransfer$script` 与非同源 `changed_source` 的 `#10764` `sdtuPostHyderPrisonerRespA$script`）。逐键台账见 [data_migration_rule_script_addtextsmall_batch7.tsv](data_migration_rule_script_addtextsmall_batch7.tsv)。

**当前处置**：**9 键**（`10218, 10226, 10332, 10612, 10771, 10834, 10859, 10900, 10954`，共 **9 条** `AddTextSmall` 指令）通过语义、派发、同行与守卫核对，原样复用 RC8 旧译仅替换 `AddTextSmall` 首个带引号显示参数，在新 TEMP 隔离目录通过重放、全量审计与原生验证；**1 键**留审 `pending`（`#11066` `rules.csv#sdtuPostCadenInt2$script` 的 RC8 旧译同时修改 `SetTextHighlights "fringe jump-point"` 参数且同行 `#11067` `$text` 仍为 `pending` 英文），不改译、不放宽守卫。已更新[共享审计总表](data_migration_rc9_audit.md)和本地隔离 DATA/AUDIT 指针，USE 与 FORMAL 不变。

## 1. 基底与范围

- 校验基底：`DATA` 为 `TEMP/rc9-addtextsmall-batch6-publish-ca94a16e/candidate`（含前六批 58 键），`AUDIT` 为同目录 `audit`，`USE` 为 `TEMP/starsector-rc9-use-audit-863c4949`（盘点 `data-inventory-checked/data-audit.json`），`FORMAL` 为 `TEMP/rc9-xp-formal-111e78d7-7b683554/bundle/formal`，原版规则为 `F:/Game/Starsector/0985-RC9/starsector-core/data/campaign/rules.csv`。
- 隔离产出：新建 TEMP 目录 `TEMP/rc9-addtextsmall-batch7-publish-10394fb1`，仅修改 `data/campaign/rules.csv` 的 9 格 `$script`，其余 673 个叠加文件与既有回执完整保留。

## 2. 复用既有证据与 RC9 原生核实

核对 `original/data/campaign/rules.csv`、`localization/data/campaign/rules.csv`、RC9 原版 `rules.csv`、`AUDIT` 台账、既有 `audit_rc9_data_dispositions.py` 守卫，并使用 `javap` 检查 RC9 `AddRemoveAnyItem`（`WEAPONS` 分支与 `AddRemoveCommodity.addWeaponGainText`）、`AdjustRepPerson`、`AdjustRepActivePerson`、`SetTextHighlights` 与 `EndConversation`：

1. **原文与非显示字段一致性**：10 条候选规则的 `id`、`trigger`、`conditions`、`script` 原文与 `notes` 在 RC8 与 RC9 原版之间均逐字节一致，基底 `DATA` 中 10 格 `$script` 均为 RC9 原文，且与既有各批守卫均无冲突。
2. **`#10218` `ZGRstartPitch9threat2OMKI$script`**：原样复用 `"已传输 '威胁' 的遭遇数据"`（与第六批 `#10206` L0 一致，保留 `'威胁'` 单引号与 `highlight` 颜色），保留 `$global.gaveZGRthreatData = true`、`$option = zgr_makePitch9threat3 0` 与 `FireBest DialogOptionSelected`；同行 `$text`（`#10219`）及下游 `ZGRstartPitch9threat3/3z` 均已在 `DATA` 写入。
3. **`#10226` `ZGRstartPitch9dweller2$script`**：原样复用 `"已传输异常遭遇数据"`（与第六批 `#10206` L1 及 `#10217` 一致），保留 `$global.gaveZGRdwellerData = true`、`$option = zgr_makePitch9dweller3 0` 与 `FireBest DialogOptionSelected`；上游 `ZGRstartPitch9dweller` 与下游 `ZGRstartPitch9dweller3/3z` 均已在 `DATA` 写入。
4. **`#10332` `andradaOfficeServe2$script`**：原样复用 `"获得了 \"最高元首语录\""`（保留 `\"` 转义双引号与 `highlight` 颜色），保留 `$player.gotAndradaBook = true`；同行 `$text`（`#10333`）与 `$options`（`#10334`）均已在 `DATA` 写入。
5. **`#10612` `sdtuTraitorPatrolDefeated$script`**：原样复用 `"抓获了 '叛徒'。"`（原样保留 RC8 末尾句号与 `highlight` 颜色），完整保留 `AddRemoveAnyItem WEAPONS gigacannon 1`、`Call $entity.sdtu_ref makeUnimportant`、`unset $entity.sdtu_interceptFleet`、`Call $global.sdtu_ref updateStage`、`Call $global.sdtu_ref tryMakeHyderImportant` 等 8 条控制指令；同行 `$text`（`#10613`）已在 `DATA` 写入。
6. **`#10771` `sdtuPostHyderPrisonerRespC3$script`**：原样复用 `"'叛国' 的军官被转交给 辛达强权 INTSEC 羁押"`（与跳过改源的 `#10764` 同源提示一致），保留 `AdjustRepPerson macario VENGEFUL -1` 与 `FireAll SDTUPostHyderReports`（匹配 8 条已写选项规则）；同行 `$text`（`#10772`）已在 `DATA` 写入。
7. **`#10834` `sdtuUmbraRaidFinishedB$script`、`#10859` `sdtuUmbraAskAgentQM5$script` 与 `#10900` `sdtuUmbraTrickVIPending2$script`**：三键均原样复用 `"成功救出了狮心卫队的双面特工"`，各自完整保留 `FireAll SDTUUmbraGotAgent`（派发 `sdtuUmbraGotAgentNextStage`）、`EndConversation DO_NOT_FIRE`、`FireAll PopulateOptions` 与 `ShowDefaultVisual` 等全部控制指令；三行 `$text`（`#10835`、`#10860`、`#10901`）与 `#10836` `$options` 均已在 `DATA` 写入。
8. **`#10954` `sdtuCadenAgentMacarioSecondLie3b$script`**：原样复用 `"将你没有可以交给 Caden 的特工的责任归咎于 Macario"`，保留 `AdjustRepActivePerson VENGEFUL -5` 与已写 `$options`（`#10956`）；同行 `$text`（`#10955`）因 RC9 改源为 `"for this bullying threat."` 处于 `pending`，但本 `$script` 无文本高亮耦合，保持 `$text` 原文不动。
9. **`#11066` `sdtuPostCadenInt2$script`（不合格/留审）**：RC8 旧译在 `L0` 同时将 `SetTextHighlights "fringe jump-point"` 改为 `SetTextHighlights "边缘跳跃点"`，实核 `SetTextHighlights` 调用 `TextPanelAPI.highlightInLastPara` 作用于同行 `$text`（`#11067`）；而 `#11067` 当前在 `DATA` 仍为 `pending` 英文。不得拆行改写或放宽仅替换 `AddTextSmall` 的守卫，保留 `pending`。

## 3. 逐键处置明细（按 canonical 索引顺序）

| 零基索引 | 规则 ID | 处置 | 显示片段（条数/颜色/前导空格） | 同行 `$text/$options` 状态 | 核对结论 |
| ---: | --- | --- | --- | --- | --- |
| `10218` | `ZGRstartPitch9threat2OMKI` | `verified_write` | 1 条 `highlight`（0 空格）：`已传输 '威胁' 的遭遇数据` | `text=verified_write`; `options=empty` | 合格：对齐 `#10206` L0，保留 `ZGRstartPitch9threat3/3z` 派发 |
| `10226` | `ZGRstartPitch9dweller2` | `verified_write` | 1 条 `highlight`（0 空格）：`已传输异常遭遇数据` | `text=empty`; `options=empty` | 合格：对齐 `#10206` L1/`#10217`，保留 `ZGRstartPitch9dweller3/3z` 派发 |
| `10332` | `andradaOfficeServe2` | `verified_write` | 1 条 `highlight`（0 空格）：`获得了 "最高元首语录"` | `text=verified_write`; `options=verified_write` | 合格：保留转义 `\"`、`highlight` 与 `$player.gotAndradaBook = true` |
| `10612` | `sdtuTraitorPatrolDefeated` | `verified_write` | 1 条 `highlight`（0 空格）：`抓获了 '叛徒'。` | `text=verified_write`; `options=empty` | 合格：原样复用句号，保留 `AddRemoveAnyItem` 等 8 条控制 |
| `10771` | `sdtuPostHyderPrisonerRespC3` | `verified_write` | 1 条 `highlight`（0 空格）：`'叛国' 的军官被转交给 辛达强权 INTSEC 羁押` | `text=verified_write`; `options=empty` | 合格：保留 `AdjustRepPerson` 与 `FireAll SDTUPostHyderReports` |
| `10834` | `sdtuUmbraRaidFinishedB` | `verified_write` | 1 条 `highlight`（0 空格）：`成功救出了狮心卫队的双面特工` | `text=verified_write`; `options=verified_write` | 合格：对齐 `#10859`/`#10900`，保留 `SDTUUmbraGotAgent` 派发 |
| `10859` | `sdtuUmbraAskAgentQM5` | `verified_write` | 1 条 `highlight`（0 空格）：`成功救出了狮心卫队的双面特工` | `text=verified_write`; `options=empty` | 合格：保留 `DO_NOT_FIRE`、`PopulateOptions` 与 `ShowDefaultVisual` |
| `10900` | `sdtuUmbraTrickVIPending2` | `verified_write` | 1 条 `highlight`（0 空格）：`成功救出了狮心卫队的双面特工` | `text=verified_write`; `options=empty` | 合格：保留 `sdtu_usedTrickToExtractAgent` 等 5 条控制 |
| `10954` | `sdtuCadenAgentMacarioSecondLie3b` | `verified_write` | 1 条 `highlight`（0 空格）：`将你没有可以交给 Caden 的特工的责任归咎于 Macario` | `text=pending(changed_source)`; `options=verified_write` | 合格：`$script` 无文本高亮耦合，保留 `AdjustRepActivePerson` |
| `11066` | `sdtuPostCadenInt2` | `hold_settexthighlights_and_sibling_pending`（保持 `pending`） | 1 条 `highlight`（0 空格）：`收到了加密的 应答器 频率`（未写入） | `text=pending(same_key_same_source_candidate)`; `options=verified_write` | **留审阻断**：同时改写 `SetTextHighlights` 且同行 `#11067` 仍为 `pending` 英文 |

## 4. 新 TEMP 隔离试写与原生验证结果

所有重放、审计与原生验证均在新建 TEMP 目录 `TEMP/rc9-addtextsmall-batch7-publish-10394fb1` 执行（见 [批次工具说明](../../para_tranz/temporary_scripts/rc9_addtextsmall_batch7/README.md)）：

- **重放与正控**：`replay` 复用 `rc9_addtextsmall9.replay.replay_batch` 基于 `DATA`（`rc9-addtextsmall-batch6-publish-ca94a16e/candidate`）写入 9 格并生成 `candidate/`，核对基底含前六批 58 键且无重复或重叠回执；二次重放幂等（0 写、9 已存在）；逆向切片逐字节还原基底；673 个非目标叠加文件逐字节不变；`#11066` 保持原版未写入。
- **全量对账与守卫**：`audit_rc9_data_dispositions.py`（已接入 `rc9_addtextsmall_batch7.guards.verify_overlay`）对新候选层执行审计通过：`verified_write` 由 `16,503` 净增 `+9` 至 `16,512`，`write_receipts` 由 `16,507` 增至 `16,516`，`pending` 由 `1,306` 降至 `1,297`（`review_rule_action_or_markup` 由 `385` 降至 `376`），其余 `same_key_same_source_candidate: 621`、`changed_source: 249`、`missing_key: 51`、`not_loaded: 28`、`covered_alias: 9`、`retain_rc9: 1` 均不变。
- **`VerifyAddTextSmall`**：实测 9 规则共 `9` 条 `AddTextSmall` 命令，确认仅 `params.get(0)` 变为预期中文（含转义双引号解码后比较）且颜色（`highlight`）与原版一致。
- **`VerifyRc9DisplayBodyReadback`（10,627 规则全表三端回读）**：
  - `stock -> base`：`10,627` 条规则、`11,419` 格显示变化。
  - `base -> candidate`：`10,627` 条规则、精确 `9` 格变化（即本批 9 个 `$script`）。
  - `stock -> candidate`：`10,627` 条规则、`11,428` 格显示变化。
- **`VerifyScript9Batch7Native`（AST 与代理执行）**：
  - `stock`、`base`、`candidate` 三端各自全量加载 `10,627` 条规则，加载告警均为 `502` 条一致。
  - 校验 9 合格规则及 1 留审规则（`sdtuPostCadenInt2` 3 条未脱敏全同）共 `41` 条表达式 AST 签名在三端一致。
  - 在代理环境下覆盖 **13 条** `RuleAPI.runScript` 执行轨迹（含 `sdtuPostCadenInt2#held`、`ZGRstartPitch9threat2OMKI`/`ZGRstartPitch9dweller2` 各自 `default/abyssMercs` 双分支、`andradaOfficeServe2`、`sdtuTraitorPatrolDefeated` `AddRemoveAnyItem WEAPONS gigacannon 1`、`sdtuPostHyderPrisonerRespC3` `base/rich` 双分支、`sdtuUmbraRaidFinishedB`/`sdtuUmbraAskAgentQM5`/`sdtuUmbraTrickVIPending2` 的 `SDTUUmbraGotAgent` 与 `PopulateOptions` 拦截、`sdtuCadenAgentMacarioSecondLie3b`），`stock` 与 `candidate` 控制与内存快照全同，`base` 与 `candidate` 除 9 格目标 `AddTextSmall` 文本外所有级联展示与控制事件全同；执行起止 live 指针一致。
- **负控与单元测试**：`para_tranz.temporary_scripts.rc9_addtextsmall_batch7.test_batch`（含 `#11066` 写入与写回执拦截、缺回执、幽灵回执、转义引号缺失、句号增删、颜色/缩进/控制指令删改）与前六批测试、`test_audit_rc9_data_dispositions` 共 53 项单元测试全部通过；`ruff check`、`ruff format --check`、`ty check` 通过；Java 原生 `A` 解析器负控拦截颜色篡改、去色、前导空格篡改、`SetTextHighlights` 改词并验证转义双引号解码。

## 5. 待核对的新增与改源字段

以下字段须分别排查 RC8 跨键旧译和 RC9 派发，暂不计作新增待译项：

- `andradaOfficeBook`（RC9 改源，新增 `SetTooltip` 与 `andradaOffice_book1sd` 选项）及新增规则 `andradaOfficeBook1sd`（`$script` 含 `AddTextSmall "Pledged to study the wisdom of Philip Andrada" highlight`、`$text` 为 `"Excellent," $heOrShe says with a decisive nod.`）。
- `sdtuPostCadenInterruption` 拆分改源接管规则 `sdtuPostCadenInterruptionOptsA`、新增辛达强权雇佣分支 `sdtuPostCadenInterruptionOptsB` 与 `sdtuPostCadenInt2sd`（后者 `$text` 为 `'You see a flash of impatience cross his face.'` 并跳转 `#11066` 所属 `sdtu_postCadenInt2`）。
- 同期在 `sdtu*` 对话线中伴随的 RC9 新增/改源可见字段：`sdtuUmbraVIPoptA`、 `sdtuUmbraVIPoptB`（`SetStoryOption` 与选项）、`sdtuUmbraAskAgentQM4`（选项改词）、`sdtuCadenAgentMacarioSecondLie3b$text`（`changed_source`）、`sdtuPostCadenSDcom`、`sdtuCadenMacFreelancer1sd`、`sdtuNewsEndOptionsSD`、`sdtuNewsEndHullEagle`、`sdtuNewsEndGlory`。

## 6. 验证边界、留审项与下一入口

- **验证边界**：未启动完整游戏客户端、OpenGL 界面渲染或加载真实存档遍历剧情；未改动词条导出器、旧 TEMP、`localization/`、游戏目录、平台或远端。
- **本次留审项**：`#11066`（`rules.csv#sdtuPostCadenInt2$script`，含 `SetTextHighlights` 改词且同行 `#11067` `$text` 仍为 `pending` 英文）。
- **下一入口**：`AddTextSmall` 同组下一个待核对 canonical 入口为 `#11214`（`rules.csv#anhDiktatPatrolMixedEnd$script`）。
