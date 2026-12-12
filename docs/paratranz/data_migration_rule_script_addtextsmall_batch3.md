# RC9 `rules.csv` 同源含 `AddTextSmall` `$script` 第三批 10 键筛查与 9 键隔离试写

本复核基于本地 `0.985` 提交 `226a64ff` 与本批写入前的 `DATA/AUDIT`（`TEMP/rc9-addtextsmall5-publish-5a0038b2/{candidate,audit}`，第二批 5 键已晋升），从 canonical 零基索引 `#4174`（`rules.csv#BFFIpsDestroyed6$script`）起按序筛查接下来的 **10 个** pending 同源 `AddTextSmall` `$script` 候选：`4174, 4272, 4295, 4413, 4899, 5107, 5379, 5483, 5496, 5639`（期间跳过非同源 `changed_source` 的 `#5441`、`#5466`、`#5517`）。逐键台账见 [data_migration_rule_script_addtextsmall_batch3.tsv](data_migration_rule_script_addtextsmall_batch3.tsv)。

**当前处置**：**9 键**（`4174, 4272, 4295, 4413, 5107, 5379, 5483, 5496, 5639`）通过语义、控制、高亮、前导空格与守卫核对，原样复用 RC8 旧译仅替换 9 条 `AddTextSmall` 首个带引号显示参数，通过隔离重放与原生验证后写入当前 DATA；**1 键**（`#4899` `rules.csv#zig_encounterDesc1$script`）因既有批次守卫冻结而留审 `pending`，不放宽守卫、不补译、不重审已处理批次。本批仅推进 DATA 和 AUDIT，USE、FORMAL、旧 TEMP、`localization/`、游戏目录、平台和远端均未修改。

## 1. 基底与范围

- 校验基底：`DATA` 指向 `TEMP/rc9-addtextsmall5-publish-5a0038b2/candidate`（含首批 18 键与第二批 5 键），`AUDIT` 指向同目录 `audit`，`USE` 指向 `TEMP/starsector-rc9-use-audit-863c4949`，`FORMAL` 指向 `TEMP/rc9-xp-formal-111e78d7-7b683554/bundle/formal`。
- 隔离产出：新建 TEMP 目录 `C:\Users\jinan\AppData\Local\Temp\rc9-addtextsmall9-publish-3bfe90c1`，仅修改 `data/campaign/rules.csv` 的 9 格 `$script`，其余 673 个叠加文件与既有回执完整保留。

## 2. 复用既有证据与 RC9 原生核实

核对 `original/data/campaign/rules.csv`、`localization/data/campaign/rules.csv`、RC9 原版 `rules.csv`、`AUDIT` 台账、既有 `audit_rc9_data_dispositions.py` 守卫，并使用 `javap` 检查 RC9 `AddTextSmall`、`SetTextHighlights`、`PauseMusic`、`AddStoryPoints`、`DespawnEntity`、`SetPersonHidden`、`SetPersonPortrait`、`EndConversation`、`ShowDefaultVisual`、`HideSecondPerson` 与 `BornanewFilesFalseIdols.callAction("shootEm")`：

1. **原文与非显示字段一致性**：10 条候选规则的 `id`、`trigger`、`conditions`、`script` 原文与 `notes` 在 RC8 与 RC9 原版之间均逐字节一致，当前 `DATA` 中 10 格 `$script` 均为 RC9 原文。
2. **`#4174` `BFFIpsDestroyed6$script`**：`AddTextSmall "Additional false relics destroyed" highlight` 原样复用 `"已销毁额外的伪造圣物"`，与 `DATA` 已写 `#3499` / `#3635` / `#3733`（`"伪造圣物"`）及 `BFFIdeliverGloveCheck2` 一致；保留 `EndConversation`、`ShowDefaultVisual`；同行 `$text`（`#4175`）与上游选项 `BFFIpsDestroyed5` 均已在 `DATA` 写入。
3. **`#4272` `BFFIarrestShotBorn0$script` 与 `#4295` `BFFIarrestShotShove0$script`**：两键为 `BFFIarrest13` / `BFFIarrest13bb` 同场景兄弟分支，分别原样复用 `"Bornanew 中弹"` 与 `"你中弹了"`。实核 RC9 `BornanewFilesFalseIdols.callAction("shootEm")` 仅播放 `storyevent_diktat_execution` 音效，不读取文本；保留 `PauseMusic`、`Call $global.bffi_ref shootEm`、`HideSecondPerson` 与两个全局布尔写入。同行 `$text` 与 `$options` 均已在 `DATA` 写入。
4. **`#4413` `BFFIdeliverToOakBody2$script`**：`AddTextSmall "Bornanew's body delivered to the Luddic Knights" highlight` 原样复用 `"Bornanew 的遗体已被移交至卢德骑士团"`，保留 `AddStoryPoints 2`；同行 `$text`（`#4414`）与 `$options`（`#4415`）已在 `DATA` 写入。
5. **`#4899` `zig_encounterDesc1$script`（不合格/留审）**：虽然 `"对不明舰船的进一步扫描已完成"` 与 `highlight`、0 前导空格本身无误，但同行 `$text`（`#4900` `rules.csv#zig_encounterDesc1$text`）已由 `rc9_rules_display_batch` 写入，且 [rc9_rules_display_batch/guards.py](../../para_tranz/temporary_scripts/rc9_rules_display_batch/guards.py) 定义 `CONTROL_FIELDS = ('id', 'trigger', 'conditions', 'script')` 并通过 `verify_batch_overlay` 冻结 `zig_encounterDesc1$script == stock`（实测 `audit_rc9_data_dispositions.py` 会抛出 `overlay 控制字段 script 偏离 stock`）。遵循“不放宽守卫、不重审已处理批次”，保留为 `pending` 留审。
6. **`#5107` `gaKAArroyoVisit4$script`**：`SetTextHighlights Gargoyle` 作用于此前已渲染的 `$text`（`#5108`，当前在 `DATA` 为 `changed_source / pending` 原文且仍含 `Gargoyle`，RC8 旧译亦保留 `Gargoyle`），不读取 `AddTextSmall`；`AddTextSmall "Received comms ID for Gargoyle" highlight` 原样复用 `"获得了 Gargoyle 的通讯 ID"`（与 `#1734` / `#5483` 一致）；`FireAll GAKAArroyoHub1` 的 3 条选项规则均无 `script`/`text` 且已在 `DATA` 写入，三者全数保留。
7. **`#5379` `gaFCFikenhildBotherVIPoptA4yes$script`**：原样复用 `"已通过非正式渠道联系官员询问了 Scylla Coureuse 的下落"`，完整保留 3 条连续 `$global.gaFC_beingConspicuous++`（各自独立 `+1.0f`，不可去重）、`$global.gaFC_calledFavorFromVIP = true` 与 `FireAll PopulateOptions`；同行 `$text`（`#5380`）已在 `DATA` 写入。
8. **`#5483` `gaFCFikenhildCavinB2$script` 与 `#5496` `gaFCFikenhildCavinD$script`**：两条分别原样复用 RC8 旧译 `"获得了 Elissa Zal 的通讯 ID"` 与 `"收到了 Elissa Zal 的通讯 ID"`（`DATA` 已写 `#1734` 作 `"获得了 ... 的通讯 ID"`、`#5040` `bairdIntroArchive1` 作 `"收到了 Rayan Arroyo 的通讯 ID"`，均准确传达原意）；保留 `$player.ethosLiar++`、`$global.gaFC_knowElissasName = true`、`SetPersonHidden zal false`、`SetPersonPortrait zal "zal2"` 与 `$global.gaFC_gotZalContactFromCavin = true`；两行 `$text` 与 `$options` 均已在 `DATA` 写入。
9. **`#5639` `gaFCProbe1Investigation3$script`**：原样复用 `"找到了 3 个探测器中的 1 个"`（与 `DATA` 已写 `#5645` `gaFCProbe3InvestigationStart` `"已找到全部的 3 个探测器"` 用词一致），保留 `$global.gaFC_probesDone++` 与 `DespawnEntity`；同行 `$text`（`#5640`）与 `$options`（`#5641`）已在 `DATA` 写入。

## 3. 逐键处置明细（按 canonical 索引顺序）

| 零基索引 | 规则 ID | 处置 | 显示片段（条数/颜色/前导空格） | 同行 `$text/$options` 状态 | 核对结论 |
| ---: | --- | --- | --- | --- | --- |
| `4174` | `BFFIpsDestroyed6` | `verified_write` | 1 条 `highlight`（0 空格）：`已销毁额外的伪造圣物` | `text=verified_write`; `options=empty` | 合格：术语对齐 `BFFI*`，保留 `EndConversation`/`ShowDefaultVisual` |
| `4272` | `BFFIarrestShotBorn0` | `verified_write` | 1 条 `highlight`（0 空格）：`Bornanew 中弹` | `text=verified_write`; `options=verified_write` | 合格：对齐 `#4295`，`shootEm` 仅播音效，控制链完整保留 |
| `4295` | `BFFIarrestShotShove0` | `verified_write` | 1 条 `highlight`（0 空格）：`你中弹了` | `text=verified_write`; `options=verified_write` | 合格：对齐 `#4272`，保留 `PauseMusic`/`shootEm` |
| `4413` | `BFFIdeliverToOakBody2` | `verified_write` | 1 条 `highlight`（0 空格）：`Bornanew 的遗体已被移交至卢德骑士团` | `text=verified_write`; `options=verified_write` | 合格：语义准确，保留 `AddStoryPoints 2` |
| `4899` | `zig_encounterDesc1` | `hold_guard_conflict`（保持 `pending`） | 1 条 `highlight`（0 空格）：`对不明舰船的进一步扫描已完成`（未写入） | `text=verified_write`（`rc9_rules_display_batch`）; `options=empty` | **留审阻断**：`rc9_rules_display_batch` 守卫冻结同行 `script==stock` |
| `5107` | `gaKAArroyoVisit4` | `verified_write` | 1 条 `highlight`（0 空格）：`获得了 Gargoyle 的通讯 ID` | `text=pending(changed_source)`; `options=empty` | 合格：保留 `SetTextHighlights Gargoyle` 与 `FireAll GAKAArroyoHub1` |
| `5379` | `gaFCFikenhildBotherVIPoptA4yes` | `verified_write` | 1 条 `highlight`（0 空格）：`已通过非正式渠道联系官员询问了 Scylla Coureuse 的下落` | `text=verified_write`; `options=empty` | 合格：保留 3 条 `++`、`true` 与 `FireAll PopulateOptions` |
| `5483` | `gaFCFikenhildCavinB2` | `verified_write` | 1 条 `highlight`（0 空格）：`获得了 Elissa Zal 的通讯 ID` | `text=verified_write`; `options=verified_write` | 合格：用词对齐 `#1734`/`#5107`，保留 `SetPersonHidden`/`SetPersonPortrait` |
| `5496` | `gaFCFikenhildCavinD` | `verified_write` | 1 条 `highlight`（0 空格）：`收到了 Elissa Zal 的通讯 ID` | `text=verified_write`; `options=verified_write` | 合格：复用 RC8 旧译且对齐 `#5040`，保留 `ethosLiar++` 等 5 条控制指令 |
| `5639` | `gaFCProbe1Investigation3` | `verified_write` | 1 条 `highlight`（0 空格）：`找到了 3 个探测器中的 1 个` | `text=verified_write`; `options=verified_write` | 合格：用词对齐 `#5645`，保留 `gaFC_probesDone++` 与 `DespawnEntity` |

## 4. 新 TEMP 隔离试写与原生验证结果

所有重放、审计与原生验证均在新建 TEMP 目录 `C:\Users\jinan\AppData\Local\Temp\rc9-addtextsmall9-publish-3bfe90c1` 执行（见 [批次工具说明](../../para_tranz/temporary_scripts/rc9_addtextsmall9/README.md)）：

- **重放与正控**：`replay` 基于 live `DATA` 写入 9 格并生成 `candidate/`，核对含前两批 23 键且无重复或重叠回执；二次重放幂等（0 写、9 已存在）；逆向切片逐字节还原基底；673 个非目标叠加文件逐字节不变；`#4899` 保持原版未写入。
- **全量对账与守卫**：`audit_rc9_data_dispositions.py`（已接入 `rc9_addtextsmall9.guards.verify_overlay`）基底对账通过（`verified_write: 16,468`、`pending: 1,341`），对新候选层执行审计通过：`verified_write` 由 `16,468` 净增 `+9` 至 `16,477`，`pending` 由 `1,341` 降至 `1,332`（`review_rule_action_or_markup` 由 `420` 降至 `411`），其余 `same_key_same_source_candidate: 621`、`changed_source: 249`、`missing_key: 51`、`not_loaded: 28`、`covered_alias: 9`、`retain_rc9: 1` 均不变。
- **`VerifyAddTextSmall`**：实测 9 规则共 `9` 条 `AddTextSmall` 命令，确认仅 `params.get(0)` 变为预期中文且 `Color` 与原版一致。
- **`VerifyRc9DisplayBodyReadback`（10,627 规则全表三端回读）**：
  - `stock -> base`：`10,627` 条规则、`11,384` 格显示变化。
  - `base -> candidate`：`10,627` 条规则、精确 `9` 格变化（即本批 9 个 `$script`）。
  - `stock -> candidate`：`10,627` 条规则、`11,393` 格显示变化。
- **`VerifyScript9Batch3Native`（AST 与代理执行）**：
  - `stock`、`base`、`candidate` 三端各自全量加载 `10,627` 条规则，加载告警均为 `502` 条一致。
  - 校验 9 合格规则及 1 留审规则（`zig_encounterDesc1`）共 `40` 条表达式 AST 签名在三端一致（其中 `#4899` 未脱敏逐字一致）。
  - 在代理环境下覆盖 **11 条** `RuleAPI.runScript` 执行轨迹（包含 `#5107` 的 `GAKAArroyoHub1` 双分支及 `#4899` 留审对照），`stock` 与 `candidate` 控制与内存快照全同，`base` 与 `candidate` 除 9 格目标 `AddTextSmall` 文本外所有级联展示与控制事件全同。
- **负控与单元测试**：`para_tranz.temporary_scripts.rc9_addtextsmall9.test_batch`（含 `#4899` 写入/写回执拦截、缺回执、幽灵回执、颜色/缩进/数字/控制指令删改）与 `rc9_addtextsmall5` / `rc9_addtextsmall18` / `test_audit_rc9_data_dispositions` 共 37 项单元测试全部通过；Java 原生 `A` 解析器负控拦截颜色篡改、前导空格篡改与 `SetTextHighlights` 参数篡改。
- **验证边界、留审项与下一入口**：未启动完整游戏客户端、OpenGL 界面渲染或加载真实存档遍历剧情。本次留审项为 `#4899`（`rules.csv#zig_encounterDesc1$script`）；`AddTextSmall` 同组下一个待核对 canonical 入口为 `#5642`（`rules.csv#gaFCProbe2InvestigationStart$script`）。
