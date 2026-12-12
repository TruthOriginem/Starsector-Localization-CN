# RC9 `rules.csv` 同源含 `AddTextSmall` `$script` 第五批 10 键筛查与 8 键隔离试写

本复核基于本地 `0.985` 提交 `d89ecb48` 与当前 `DATA/AUDIT`（`TEMP/rc9-addtextsmall-batch4-publish-7f4858c4/{candidate,audit}`，前四批 41 键已晋升），从 canonical 零基索引 `#7203`（`rules.csv#gaATGmeetCottonEnd4$script`）起按序筛查接下来的 **10 个** pending 同源 `AddTextSmall` `$script` 候选：`7203, 7229, 7231, 7233, 7256, 7320, 8324, 8734, 8853, 8863`（期间跳过非同源 `changed_source` 的 `#8790` `rules.csv#LOCRPremoveBecauseColony2$script`）。逐键台账见 [data_migration_rule_script_addtextsmall_batch5.tsv](data_migration_rule_script_addtextsmall_batch5.tsv)。

**当前处置**：**8 键**（`7203, 7229, 7231, 7256, 7320, 8324, 8853, 8863`）通过语义、控制、颜色/无色后缀、前导空格与守卫核对，原样复用 RC8 旧译仅替换 8 条 `AddTextSmall` 首个带引号显示参数，通过隔离重放、全量审计与原生验证后写入当前 DATA；**2 键**留审 `pending`（`#7233` `rules.csv#gaATGkillLokeKantaCheck$script` 仅含 `#AddTextSmall` 注释行且不由 RC9 加载执行；`#8734` `rules.csv#LOCRMremoveBecauseColony2$script` 的 RC8 旧译同时修改 `AddPopGrowth` 显示参数），不放宽规则、不补译。仅推进 DATA 与 AUDIT；USE、FORMAL、旧 TEMP、`localization/`、游戏目录、平台和远端均未修改。

## 1. 基底与范围

- 校验基底：写入前的 `DATA` 指向 `TEMP/rc9-addtextsmall-batch4-publish-7f4858c4/candidate`（含前四批 41 键），`AUDIT` 指向同目录 `audit`，`USE` 指向 `TEMP/starsector-rc9-use-audit-863c4949`（盘点 `data-inventory-checked/data-audit.json`），`FORMAL` 指向 `TEMP/rc9-xp-formal-111e78d7-7b683554/bundle/formal`。
- 隔离产出：新建 TEMP 目录 `C:\Users\jinan\AppData\Local\Temp\rc9-addtextsmall-batch5-publish-f7cc1de3`，仅修改 `data/campaign/rules.csv` 的 8 格 `$script`，其余 673 个叠加文件与既有回执完整保留。

## 2. 复用既有证据与 RC9 原生核实

核对 `original/data/campaign/rules.csv`、`localization/data/campaign/rules.csv`、RC9 原版 `rules.csv`、`AUDIT` 台账、既有 `audit_rc9_data_dispositions.py` 守卫，并使用 `javap` 检查 RC9 `Rules`、`AddTextSmall`、`BeginConversation`、`KantaCMD`、`AdjustRepPerson`、`AddStoryPoints`、`SetPersonHidden`、`EndConversation`、`AddPopGrowth`、`TempImmigrationModifier`、`ShowDefaultVisual`、`Misc.incrUntrustwortyCount` 与 `GAAtTheGates.callAction`（`giveJanusDevice`、`updateStage`）：

1. **原文与非显示字段一致性**：10 条候选规则的 `id`、`trigger`、`conditions`、`script` 原文与 `notes` 在 RC8 与 RC9 原版之间均逐字节一致，基底 `DATA` 中 10 格 `$script` 均为 RC9 原文，且与既有 `display_batch`、`text40`、`second40`、`third40`、`fourth40`、`review20` 及前四批 `AddTextSmall` 守卫均无冲突。
2. **`#7203` `gaATGmeetCottonEnd4$script`**：`AddTextSmall "Acquired clone Loke" highlight` 原样复用 `"获得克隆人 Loke"`，与第四批 `#7087`（`gaATGcottonRaidFinishedB$script`）逐字一致；保留 `BeginConversation clone_loke`、`unset $global.gaATG_findingLoke`、`$global.gaATG_foundLoke = true` 与 `Call $global.gaATG_ref updateStage`；同行 `$text`（`#7204`）与 `$options`（`#7205`）均已在 `DATA` 写入。
3. **`#7229` `gaATGreturnLokeAirlock1a$script` 与 `#7231` `gaATGreturnLokeAirlock1b$script`**：两键均原样复用 `"把克隆人 Loke 丢进了太空"`（对应 `Spaced clone Loke`），保留 `$option = gaATG_returnLokeGateRunStart1`、`FireBest DialogOptionSelected`（派发至已写入 `$text/$options` 的 `gaATGreturnLokeGateRunStart1`），后者另保留 `$global.murderedCloneLoke = true`、`AdjustRepPerson kanta VENGEFUL -100` 与 `FireBest GAATGkillLokeKantaCheck`；两行 `$text`（`#7230`、`#7232`）均已在 `DATA` 写入。
4. **`#7233` `gaATGkillLokeKantaCheck$script`（不合格/留审）**：`L0` 为 `KantaCMD loseProtection`（`javap` 实核该方法内部已直接输出负高亮提示 `"失去了 Kanta 的保护"`），`L1` 为 `#AddTextSmall "Kanta's Protection lost" bad` 注释行；`javap` 实核 RC9 `Rules` 加载 `script` 时按 `trim().startsWith("#")` 直接跳过，不解析也不执行，不得作为活跃 `AddTextSmall` 写入或写回执，保留 `pending`。
5. **`#7256` `gaATGMagecGateJanus$script`**：原样复用 `"双面神装置已临时安装"`，保留 `$global.gatesActive = true`、`$global.playerCanUseGates = true` 与 `FireAll GAATGmagecGateOptions`（`GAATGmagecGateOptions` 全桶 10 条规则的全部显示字段均已在 `DATA` 写入）；同行 `$text`（`#7257`）已在 `DATA` 写入。
6. **`#7320` `gaATGconclusion$script`**：原样复用 `"'双面神'装置已获取"`（无多余转义与前导空格），保留全部 9 条控制指令（`Call $global.gaATG_ref giveJanusDevice`、`SetPersonHidden coureuse true`、`SetPersonHidden adonya_coureuse false`、`Call $global.gaATG_ref updateStage`、`AddStoryPoints 1` 等）；同行 `$text`（`#7321`）与 `$options`（`#7322`）均已在 `DATA` 写入，且无全局审计守卫冻结该字段。
7. **`#8324` `soeDuelPrepStudied$script`**：原样复用 `"展现出接受过剑术训练"`，保留 `$player.bladeSkill = true`、`$player.gotSword = true 0` 与 `FireAll SOEDuelPrepResponse`（同桶全部展示字段均已在 `DATA` 写入）；同行 `$text`（`#8325`）已在 `DATA` 写入。
8. **`#8734` `LOCRMremoveBecauseColony2$script`（不合格/留审）**：RC8 旧译在 `L1` 同时将 `AddPopGrowth 3 90 "Rescued abandoned miners"` 改为 `AddPopGrowth 3 90 "被救出的失联矿工"`（非 `AddTextSmall` 改词）；`javap` 实核 `AddPopGrowth` 构造 `TempImmigrationModifier` 写入市场移民修正描述。不可拆行改写或放宽仅替换 `AddTextSmall` 的守卫，保留 `pending` 留审。
9. **`#8853` `LOCRPtransportLie$script` 与 `#8863` `LOCRPraidFinishedB$script`**：分别原样复用 `"俘虏了被遗弃的海盗船员"`（严格保留无颜色参数，实核 `AddTextSmall` 在无颜色参数时调用单参 `addParagraph(String)`）与 `"抓捕了海盗"`（保留 `highlight`），各自完整保留 `AdjustRepPerson`、`unset`、`EndConversation NO_CONTINUE` / `EndConversation DO_NOT_FIRE` 与 `FireAll PopulateOptions`；两行 `$text`（`#8854`、`#8864`）均已在 `DATA` 写入。

## 3. 逐键处置明细（按 canonical 索引顺序）

| 零基索引 | 规则 ID | 处置 | 显示片段（条数/颜色/前导空格） | 同行 `$text/$options` 状态 | 核对结论 |
| ---: | --- | --- | --- | --- | --- |
| `7203` | `gaATGmeetCottonEnd4` | `verified_write` | 1 条 `highlight`（0 空格）：`获得克隆人 Loke` | `text=verified_write`; `options=verified_write` | 合格：对齐 `#7087`，保留 `BeginConversation clone_loke` 等 4 条控制 |
| `7229` | `gaATGreturnLokeAirlock1a` | `verified_write` | 1 条 `highlight`（0 空格）：`把克隆人 Loke 丢进了太空` | `text=verified_write`; `options=empty` | 合格：保留 `FireBest` 跳转 `gaATGreturnLokeGateRunStart1` |
| `7231` | `gaATGreturnLokeAirlock1b` | `verified_write` | 1 条 `highlight`（0 空格）：`把克隆人 Loke 丢进了太空` | `text=verified_write`; `options=empty` | 合格：保留 `AdjustRepPerson` 与 `GAATGkillLokeKantaCheck` 派发 |
| `7233` | `gaATGkillLokeKantaCheck` | `hold_commented_out`（保持 `pending`） | 1 条 `#` 注释行（未写入）：`失去了 Kanta 的保护` | `text=empty`; `options=empty` | **留审阻断**：`#AddTextSmall` 为注释行，RC9 不加载执行 |
| `7256` | `gaATGMagecGateJanus` | `verified_write` | 1 条 `highlight`（0 空格）：`双面神装置已临时安装` | `text=verified_write`; `options=empty` | 合格：保留 `FireAll GAATGmagecGateOptions`（同桶已写） |
| `7320` | `gaATGconclusion` | `verified_write` | 1 条 `highlight`（0 空格）：`'双面神'装置已获取` | `text=verified_write`; `options=verified_write` | 合格：保留 `giveJanusDevice`、`AddStoryPoints 1` 等 9 条控制 |
| `8324` | `soeDuelPrepStudied` | `verified_write` | 1 条 `highlight`（0 空格）：`展现出接受过剑术训练` | `text=verified_write`; `options=empty` | 合格：保留 `FireAll SOEDuelPrepResponse`（同桶已写） |
| `8734` | `LOCRMremoveBecauseColony2` | `hold_addpopgrowth_diff`（保持 `pending`） | 1 条 `highlight`（0 空格）：`失联矿工获救`（未写入） | `text=verified_write`; `options=empty` | **留审阻断**：RC8 旧译同时改写 `AddPopGrowth` 描述参数 |
| `8853` | `LOCRPtransportLie` | `verified_write` | 1 条无色（0 空格）：`俘虏了被遗弃的海盗船员` | `text=verified_write`; `options=empty` | 合格：保留无颜色参数与 `EndConversation NO_CONTINUE` |
| `8863` | `LOCRPraidFinishedB` | `verified_write` | 1 条 `highlight`（0 空格）：`抓捕了海盗` | `text=verified_write`; `options=empty` | 合格：保留 `EndConversation DO_NOT_FIRE` 与 `PopulateOptions` |

## 4. 新 TEMP 隔离试写与原生验证结果

所有重放、审计与原生验证均在新建 TEMP 目录 `C:\Users\jinan\AppData\Local\Temp\rc9-addtextsmall-batch5-publish-f7cc1de3` 执行（见 [批次工具说明](../../para_tranz/temporary_scripts/rc9_addtextsmall_batch5/README.md)）：

- **重放与正控**：`replay` 复用 `rc9_addtextsmall9.replay.replay_batch` 基于 `DATA`（`rc9-addtextsmall-batch4-publish-7f4858c4/candidate`）写入 8 格并生成 `candidate/`，核对基底含前四批 41 键且无重复或重叠回执；二次重放幂等（0 写、8 已存在）；逆向切片逐字节还原基底；673 个非目标叠加文件逐字节不变；`#7233` 与 `#8734` 保持原版未写入。
- **全量对账与守卫**：`audit_rc9_data_dispositions.py`（已接入 `rc9_addtextsmall_batch5.guards.verify_overlay`）对新候选层执行审计通过：`verified_write` 由 `16,486` 净增 `+8` 至 `16,494`，`write_receipts` 由 `16,490` 增至 `16,498`，`pending` 由 `1,323` 降至 `1,315`（`review_rule_action_or_markup` 由 `402` 降至 `394`），其余 `same_key_same_source_candidate: 621`、`changed_source: 249`、`missing_key: 51`、`not_loaded: 28`、`covered_alias: 9`、`retain_rc9: 1` 均不变。
- **`VerifyAddTextSmall`**：实测 8 规则共 `8` 条 `AddTextSmall` 命令，确认仅 `params.get(0)` 变为预期中文且颜色（含 `#8853` 无色分支）与原版一致。
- **`VerifyRc9DisplayBodyReadback`（10,627 规则全表三端回读）**：
  - `stock -> base`：`10,627` 条规则、`11,402` 格显示变化。
  - `base -> candidate`：`10,627` 条规则、精确 `8` 格变化（即本批 8 个 `$script`）。
  - `stock -> candidate`：`10,627` 条规则、`11,410` 格显示变化。
- **`VerifyScript8Batch5Native`（AST 与代理执行）**：
  - `stock`、`base`、`candidate` 三端各自全量加载 `10,627` 条规则，加载告警均为 `502` 条一致。
  - 校验 8 合格规则及 2 留审规则（`gaATGkillLokeKantaCheck` 仅加载 1 条活跃表达式 `KantaCMD loseProtection`、`LOCRMremoveBecauseColony2` 4 条表达式）共 `50` 条表达式 AST 签名在三端一致。
  - 在代理环境下覆盖 **13 条** `RuleAPI.runScript` 执行轨迹（包含 `#7231` `$player.kantaProtection=false/true` 双分支、`#7256` `GAATGmagecGateOptions` 双分支、`#8324` `SOEDuelPrepResponse` 双分支、`#8863` `PopulateOptions` 拦截及 `#7233`/`#8734` 留审对照），`stock` 与 `candidate` 控制与内存快照全同，`base` 与 `candidate` 除 8 格目标 `AddTextSmall` 文本外所有级联展示与控制事件全同；执行起止 live 指针一致。
- **负控与单元测试**：`para_tranz.temporary_scripts.rc9_addtextsmall_batch5.test_batch`（含 `#7233`/`#8734` 写入与写回执拦截、缺回执、幽灵回执、无色改有色、颜色/缩进/控制指令删改）与 `rc9_addtextsmall_batch4`、`rc9_addtextsmall9`、`rc9_addtextsmall5`、`rc9_addtextsmall18`、`test_audit_rc9_data_dispositions` 共 45 项单元测试全部通过；Java 原生 `A` 解析器负控拦截颜色篡改、无色加色、前导空格篡改与 `AddPopGrowth` 参数篡改。
- **验证边界、留审项与下一入口**：未启动完整游戏客户端、OpenGL 界面渲染或加载真实存档遍历剧情。本次留审项为 `#7233`（`rules.csv#gaATGkillLokeKantaCheck$script`）与 `#8734`（`rules.csv#LOCRMremoveBecauseColony2$script`）；`AddTextSmall` 同组下一个待核对 canonical 入口为 `#9062`（`rules.csv#lptPostAccept$script`）。
