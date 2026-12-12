# RC9 `rules.csv` 同源含 `AddTextSmall` `$script` 第四批 10 键筛查与 9 键隔离试写

本复核基于本地 `0.985` 提交 `6d20f501` 与本批试写前的 live `DATA/AUDIT`（`TEMP/rc9-addtextsmall9-publish-3bfe90c1/{candidate,audit}`，前三批 32 键已晋升），从 canonical 零基索引 `#5642`（`rules.csv#gaFCProbe2InvestigationStart$script`）起按序筛查接下来的 **10 个** pending 同源 `AddTextSmall` `$script` 候选：`5642, 6586, 6618, 6732, 6785, 6806, 6945, 7009, 7058, 7087`（期间跳过非同源 `changed_source` 的 `#5666`、`#5675`）。逐键台账见 [data_migration_rule_script_addtextsmall_batch4.tsv](data_migration_rule_script_addtextsmall_batch4.tsv)。

**当前处置**：**9 键**（`5642, 6618, 6732, 6785, 6806, 6945, 7009, 7058, 7087`）通过语义、控制、高亮、前导空格与守卫核对，原样复用 RC8 旧译仅替换 9 条 `AddTextSmall` 首个带引号显示参数，通过隔离重放、审计与原生验证后写入当前 DATA；**1 键**（`#6586` `rules.csv#gaATGgetScanner5$script`）因 RC8 旧译同时改动 `Highlight "Janus Device"`、同行 `#6587` `$text` 仍为 `pending`（旧译含未闭合 `}`）且 `AddTextSmall` 译文含多余空格而留审 `pending`，不放宽规则、不补译。本批仅推进 DATA 与 AUDIT；USE、FORMAL、旧 TEMP、`localization/`、游戏目录、平台和远端均未修改。

## 1. 基底与范围

- 校验基底：写入前的 `DATA` 指向 `TEMP/rc9-addtextsmall9-publish-3bfe90c1/candidate`（含前三批 32 键），`AUDIT` 指向同目录 `audit`，`USE` 指向 `TEMP/starsector-rc9-use-audit-863c4949`，`FORMAL` 指向 `TEMP/rc9-xp-formal-111e78d7-7b683554/bundle/formal`。
- 隔离产出：新建 TEMP 目录 `C:\Users\jinan\AppData\Local\Temp\rc9-addtextsmall-batch4-publish-7f4858c4`，仅修改 `data/campaign/rules.csv` 的 9 格 `$script`，其余 673 个叠加文件与既有回执完整保留。

## 2. 复用既有证据与 RC9 原生核实

核对 `original/data/campaign/rules.csv`、`localization/data/campaign/rules.csv`、RC9 原版 `rules.csv`、`AUDIT` 台账、既有 `audit_rc9_data_dispositions.py` 守卫，并使用 `javap` 检查 RC9 `AddTextSmall`、`Highlight`、`SetTextHighlights`、`DespawnEntity`、`RemoveCommodity`、`AddRemoveCommodity`、`AdjustRepActivePerson`、`AdjustRepPerson`、`MakeOtherFleetGoAway`、`ShowDefaultVisual`、`Misc.giveStandardReturnToSourceAssignments` 与 `GAAtTheGates.callAction`（`setGalatiaGateScanned`、`sentHegemonyScan`、`boughtTTscan`、`updateStage`）：

1. **原文与非显示字段一致性**：10 条候选规则的 `id`、`trigger`、`conditions`、`script` 原文与 `notes` 在 RC8 与 RC9 原版之间均逐字节一致，写入前的 `DATA` 中 10 格 `$script` 均为 RC9 原文，且与既有 `display_batch`、`text40`、`second40`、`third40`、`fourth40`、`review20` 守卫均无冲突。
2. **`#5642` `gaFCProbe2InvestigationStart$script`**：`AddTextSmall "Found 2 of 3 probes" highlight` 原样复用 `"找到了 3 个探测器中的 2 个"`，与第三批 `#5639`（`"找到了 3 个探测器中的 1 个"`）及 `DATA` 已写 `#5645`（`"已找到全部的 3 个探测器"`）一致；保留 `$global.gaFC_probesDone++` 与 `DespawnEntity`；同行 `$text`（`#5643`）与 `$options`（`#5644`）均已在 `DATA` 写入。
3. **`#6586` `gaATGgetScanner5$script`（不合格/留审）**：RC8 旧译在 `L0` 把 `Highlight "Janus Device"` 改为 `Highlight "'双面神' 装置"`（非 `AddTextSmall` 改词）；实测 `Highlight` 继承自 `SetTextHighlights` 并调用 `TextPanelAPI.highlightInLastPara` 作用于同行 `$text`（`#6587`）。同行 `#6587` 因 RC8 旧译含未闭合 `}`（`'双面神' 装置}`）目前在 `DATA` 仍为 `pending` 英文，且 `L1` 旧译 `"获得了 星门扫描装置"` 含多余空格。不可原样套写或拆行改写，保留 `pending` 留审。
4. **`#6618` `gaATGcontactYaribay4$script`**：原样复用 `"获得了 Yaribay 氏族的外交证件"`，完整保留 `unset $global.gaATG_goTalkToYaribay`、L3 `$player.gotYaribayCredentials = true ` 行尾空格与 `Call $global.gaATG_ref updateStage`；同行 `$text`（`#6619`）与 `$options`（`#6620`）已在 `DATA` 写入。
5. **`#6732` `gaATGdaudMeetingHubA1$script`**：原样复用 `"已将 Yaribay 氏族的通讯代码交给了 Daud"`（与 `#6622` 用词一致），保留 `$askedA = true 0`、`$player.gaveDaudYaribayContact = true`、`$answered++`、`$option = gaATG_daudMeetingHub 0` 与 `FireBest DialogOptionSelected`；同行 `$text`（`#6733`）已在 `DATA` 写入。
6. **`#6785` `gaATGhegFleetScanTransmit3$script`**：原样复用 `"已将扫描数据传输给 霸主 舰队"`（与同行已写 `$text` `#6786` 的 `" 霸主 "` 与 `"扫描完成后"` 语境一致），保留 `Call $global.gaATG_ref sentHegemonyScan`、`unset $GAATGhegSendScan` 与 `FireAll PopulateGateOptions`（`PopulateGateOptions` 全部 5 条显示选项规则已在 `DATA` 写入）。
7. **`#6806` `gaATGttScanFleet2accept$script`**：原样复用 `"获得了星门扫描数据"`，完整保留 `RemoveCommodity credits $gaATG_ttScanCost`、`AdjustRepActivePerson COOPERATIVE 10`、`$global.numGatesScanned++`、`Call $global.gaATG_ref boughtTTscan`、`FireBest GAATGBoughtTTFinalScan`、`unset $entity.gaATG_ttScanFleet`、`$entity.ignorePlayerCommRequests = true`、`MakeOtherFleetGoAway true`、`ShowDefaultVisual` 与 `EndConversation NO_CONTINUE`；同行 `$text`（`#6807`）已在 `DATA` 写入。
8. **`#6945` `gaATGjanusPrototype4$script`**：原样复用 `"获得了 '双面神' 装置 原型"`（与同行已写 `$text` `#6946` `"第一台 '双面神' 装置 原型机"` 用词一致），保留 3 条 `unset`、`$global.gaATG_useJanusPrototype = true` 与 `Call $global.gaATG_ref updateStage`；同行 `$text` 与 `$options`（`#6947`）均已在 `DATA` 写入。
9. **`#7009` `gaATGzalMissionHubD2$script`**：原样复用 `"获得了 Kanta 帮派的数字令牌"`，保留 `$global.gaATG_gotKantaToken = true`、`unset $global.gaATG_getMissionFromCoureuse` 与 `FireAll GAATGzalMissionStartHub2`（目标 6 条选项规则均已在 `DATA` 写入且 `script`/`text` 为空）；同行 `$text`（`#7010`）已在 `DATA` 写入。
10. **`#7058` `gaATGkantaRaidFinishedB$script` 与 `#7087` `gaATGcottonRaidFinishedB$script`**：分别原样复用 `"已营救 Elissa Zal"`（与 `DATA` 已写 `gaATGreturnLokeZal3` 一致）与 `"获得克隆人 Loke"`（与后续 `#7203` 用词一致），各自保留 `AdjustRepPerson kanta VENGEFUL -20`、`unset`、全局布尔设置与 `Call $global.gaATG_ref updateStage`；两行 `$text` 与 `$options` 均已在 `DATA` 写入。

## 3. 逐键处置明细（按 canonical 索引顺序）

| 零基索引 | 规则 ID | 处置 | 显示片段（条数/颜色/前导空格） | 同行 `$text/$options` 状态 | 核对结论 |
| ---: | --- | --- | --- | --- | --- |
| `5642` | `gaFCProbe2InvestigationStart` | `verified_write` | 1 条 `highlight`（0 空格）：`找到了 3 个探测器中的 2 个` | `text=verified_write`; `options=verified_write` | 合格：对齐 `#5639`/`#5645`，保留 `DespawnEntity` |
| `6586` | `gaATGgetScanner5` | `hold_highlight_and_sibling_pending`（保持 `pending`） | 1 条 `highlight`（0 空格）：`获得了 星门扫描装置`（未写入） | `text=pending(same_key_same_source_candidate)`; `options=verified_write` | **留审阻断**：旧译同时改写 `Highlight`，且同行 `#6587` 仍为 `pending` 英文 |
| `6618` | `gaATGcontactYaribay4` | `verified_write` | 1 条 `highlight`（0 空格）：`获得了 Yaribay 氏族的外交证件` | `text=verified_write`; `options=verified_write` | 合格：保留 `unset`、L3 行尾空格与 `updateStage` |
| `6732` | `gaATGdaudMeetingHubA1` | `verified_write` | 1 条 `highlight`（0 空格）：`已将 Yaribay 氏族的通讯代码交给了 Daud` | `text=verified_write`; `options=empty` | 合格：对齐 `#6622`，保留 `$answered++` 与 `FireBest` |
| `6785` | `gaATGhegFleetScanTransmit3` | `verified_write` | 1 条 `highlight`（0 空格）：`已将扫描数据传输给 霸主 舰队` | `text=verified_write`; `options=empty` | 合格：对齐同行 `$text`，保留 `sentHegemonyScan` 与 `PopulateGateOptions` |
| `6806` | `gaATGttScanFleet2accept` | `verified_write` | 1 条 `highlight`（0 空格）：`获得了星门扫描数据` | `text=verified_write`; `options=empty` | 合格：保留扣款、调声望、`boughtTTscan`、遣返与 `EndConversation NO_CONTINUE` |
| `6945` | `gaATGjanusPrototype4` | `verified_write` | 1 条 `highlight`（0 空格）：`获得了 '双面神' 装置 原型` | `text=verified_write`; `options=verified_write` | 合格：对齐同行 `$text`，保留 3 条 `unset` 与 `updateStage` |
| `7009` | `gaATGzalMissionHubD2` | `verified_write` | 1 条 `highlight`（0 空格）：`获得了 Kanta 帮派的数字令牌` | `text=verified_write`; `options=empty` | 合格：保留 `FireAll GAATGzalMissionStartHub2` 等 3 条控制指令 |
| `7058` | `gaATGkantaRaidFinishedB` | `verified_write` | 1 条 `highlight`（0 空格）：`已营救 Elissa Zal` | `text=verified_write`; `options=verified_write` | 合格：对齐 `gaATGreturnLokeZal3`，保留 `AdjustRepPerson` 与 `updateStage` |
| `7087` | `gaATGcottonRaidFinishedB` | `verified_write` | 1 条 `highlight`（0 空格）：`获得克隆人 Loke` | `text=verified_write`; `options=verified_write` | 合格：保留 `$bairdWillTalk = false` 等 4 条控制指令 |

## 4. 新 TEMP 隔离试写与原生验证结果

所有重放、审计与原生验证均在新建 TEMP 目录 `C:\Users\jinan\AppData\Local\Temp\rc9-addtextsmall-batch4-publish-7f4858c4` 执行（见 [批次工具说明](../../para_tranz/temporary_scripts/rc9_addtextsmall_batch4/README.md)）：

- **重放与正控**：`replay` 复用 `rc9_addtextsmall9.replay.replay_batch` 基于 live `DATA` 写入 9 格并生成 `candidate/`，核对基底含前三批 32 键且无重复或重叠回执；二次重放幂等（0 写、9 已存在）；逆向切片逐字节还原基底；673 个非目标叠加文件逐字节不变；`#6586` 保持原版未写入。
- **全量对账与守卫**：`audit_rc9_data_dispositions.py`（已接入 `rc9_addtextsmall_batch4.guards.verify_overlay`）对新候选层执行审计通过：`verified_write` 由 `16,477` 净增 `+9` 至 `16,486`，`write_receipts` 由 `16,481` 增至 `16,490`，`pending` 由 `1,332` 降至 `1,323`（`review_rule_action_or_markup` 由 `411` 降至 `402`），其余 `same_key_same_source_candidate: 621`、`changed_source: 249`、`missing_key: 51`、`not_loaded: 28`、`covered_alias: 9`、`retain_rc9: 1` 均不变。
- **`VerifyAddTextSmall`**：实测 9 规则共 `9` 条 `AddTextSmall` 命令，确认仅 `params.get(0)` 变为预期中文且 `Color` 与原版一致。
- **`VerifyRc9DisplayBodyReadback`（10,627 规则全表三端回读）**：
  - `stock -> base`：`10,627` 条规则、`11,393` 格显示变化。
  - `base -> candidate`：`10,627` 条规则、精确 `9` 格变化（即本批 9 个 `$script`）。
  - `stock -> candidate`：`10,627` 条规则、`11,402` 格显示变化。
- **`VerifyScript9Batch4Native`（AST 与代理执行）**：
  - `stock`、`base`、`candidate` 三端各自全量加载 `10,627` 条规则，加载告警均为 `502` 条一致。
  - 校验 9 合格规则及 1 留审规则（`gaATGgetScanner5`）共 `59` 条表达式 AST 签名在三端一致（其中 `#6586` 含 `Highlight "Janus Device"` 与 `AddTextSmall` 未脱敏逐字一致）。
  - 在代理环境下覆盖 **14 条** `RuleAPI.runScript` 执行轨迹（包含 `#6732` `$answered=1/2` 双分支、`#6785` `PopulateGateOptions` 双分支、`#6806` `scan1/scan6` 含 `GAATGBoughtTTFinalScan` 双分支、`#7009` `GAATGzalMissionStartHub2` 双分支及 `#6586` 留审对照），`stock` 与 `candidate` 控制与内存快照全同，`base` 与 `candidate` 除 9 格目标 `AddTextSmall` 文本外所有级联展示（含 `RemoveCommodity` 扣款提示）与控制事件全同；执行起止 live 指针一致。
- **负控与单元测试**：`para_tranz.temporary_scripts.rc9_addtextsmall_batch4.test_batch`（含 `#6586` 写入/写回执拦截、缺回执、幽灵回执、颜色/缩进/行尾空格/控制指令删改）与 `rc9_addtextsmall9`、`rc9_addtextsmall5`、`rc9_addtextsmall18`、`test_audit_rc9_data_dispositions` 全部通过；Java 原生 `A` 解析器负控拦截颜色篡改、前导空格篡改与 `Highlight` 参数篡改。
- **验证边界、留审项与下一入口**：未启动完整游戏客户端、OpenGL 界面渲染或加载真实存档遍历剧情。本次留审项为 `#6586`（`rules.csv#gaATGgetScanner5$script`）；`AddTextSmall` 同组下一个待核对 canonical 入口为 `#7203`（`rules.csv#gaATGmeetCottonEnd4$script`）。
