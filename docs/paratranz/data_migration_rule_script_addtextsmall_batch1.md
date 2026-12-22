# RC9 `rules.csv` 同源含 `AddTextSmall` `$script` 首批 20 键复核与隔离验证

本复核覆盖 Windows `0.98.5a-RC9` `data/campaign/rules.csv` 同源 `$script`（`review_rule_action_or_markup` 组含 `AddTextSmall`）首批精确 **20 个** canonical 零基索引：`488, 671, 863, 891, 893, 895, 916, 918, 933, 935, 937, 943, 945, 1010, 1734, 2284, 2301, 2307, 2327, 2525`。逐键台账见 [data_migration_rule_script_addtextsmall_batch1.tsv](data_migration_rule_script_addtextsmall_batch1.tsv)。

**当前处置**：本批初审试写 19 键，其中 18 键已经通过独立重放并写入当前 DATA。`#488`、`#1010` 以及 `#2307` 的正文仍待审；不对 `text40` 的 `#1011` 守卫作例外。实际写入及复跑见[批次说明](../../para_tranz/temporary_scripts/rc9_addtextsmall18/README.md)；以下保留初审证据，不能将历史试写当作当前写入。

## 1. 动态四指针与并发批核对

调研起止动态读取四指针与 `DATA` / `AUDIT` 账本，起点与终点完全一致，未发生漂移：

| 指针/基准 | 起点与终点路径 | 状态与焦点核对 |
| --- | --- | --- |
| 主库基线 | `1ab442cc`（`t3/audit-rc9-script-display`） | 只读基准，本分支仅新增 2 个专属交付文件 |
| `DATA` | `TEMP/rc9-yaribay-9806-not-loaded-merge-dd99cbda/candidate` | 17,847 行、16,421 回执；20 个目标 `$script` 全为 RC9 原文 |
| `AUDIT` | `TEMP/rc9-yaribay-9806-not-loaded-merge-dd99cbda/audit-verified` | `verified_write: 16417`、`pending: 1392`、`not_loaded: 28`、`covered_alias: 9`、`retain_rc9: 1`；`review_rule_action_or_markup: 443` |
| `USE` | `TEMP/starsector-rc9-use-audit-863c4949` | `data-inventory-checked/data-audit.json` 共 17,847 行 |
| `FORMAL` | `TEMP/rc9-mtf8-formal-0985-20261211-203500/bundle/formal/reviewed` | `starfarer_obf.jar`、`starfarer.api.jar`、`fs.common_obf.jar`、`fs.sound_obf.jar` |
| 并发焦点核对 | `#1211`, `#1212`, `#1677`, `#2132`, `#9806` | `#1211/#1212/#1677/#2132` 已在 `dd99cbda` 为 `verified_write`，`#9806`（`YaribayFollowupNotDone$options`）已为 `not_loaded`；与本批 20 键规则 ID 交集为空，起止零改 |

## 2. 复用既有证据与 RC9 原生词法/指令核实

复用先验清单 [remainder-733-reviewed.tsv](../../para_tranz/temporary_scripts/rc9_firstpass/remainder-733-reviewed.tsv)（20 键初审均因混用高亮/颜色或非显示控制命令暂挂）、[VerifyAddTextSmall.java](../../para_tranz/temporary_scripts/VerifyAddTextSmall.java) 与 [VerifyRc9DisplayBodyReadback.java](../../para_tranz/temporary_scripts/VerifyRc9DisplayBodyReadback.java)，并通过 CFR 反编译 RC9 `Rules`、`A`、`Misc.tokenize`、`AddTextSmall`、`EndConversation`、`BeginMission`、`CallEvent`、`SetPersonHidden`、`AdjustRep`、`MakeOtherFleet*`、`ShowDefaultVisual`、`ShowLargePlanet`、`AddStoryPoints`、`unset` 与 `LuddicKnightErrant` 补齐缺失证据：

1. **脚本换行、转义与词法（`Rules` + `Misc.tokenize` + `A`）**：
   - `Rules` 读取 `script` 列时按真实 `\n` 切分指令行，逐行 `trim()` 后交由 `new A(line)` 解析。
   - `Misc.tokenize` 在双引号字面量内把 `\n`（反斜杠加 `n`）解码为真实换行符 `\n`，并完整保留字面量内的前导空格；`AddTextSmall` 仅读取 `params.get(0)`（经 `performTokenReplacement` 替换后按 `\nOR\n` 拆分，再传给 `TextPanelAPI.addParagraph(text, color)`）与可选 `params.get(1)` 颜色标记（`highlight` / `bad`）。
   - `#488`（`abyssalLight_whatSel2$script`）RC9 原版 4 个项目符号行均以 **4 个空格**（`"    - "`）开头；RC8 旧译首行误多出第 5 个前导空格（`"     - "`），且第 4 行写为 `"在深渊光点附近"`，与 `DATA` 中已通过试写的同源兄弟规则 `abyssalLightBeginAgain$script`（4 空格且作 `"在 深渊光点 附近"`）不一致。
2. **前导空格与双份自增等结构不变量**：
   - `#863`（`TTmarketWeirdModsOutro`）地址区 5 行 `AddTextSmall` 在原版均带 **3 个前导空格**（`"   ..."`），`#1010`（`TTpatrolWeirdMods6`）同地址 5 行均带 **0 个前导空格**，各自第 6 行均为 `highlight`；两键候选中文与 `DATA` 已试写的 `GRBHexamine` / `GRBHexamineA` 用词逐字一致且分别严守 3 空格与 0 空格。
   - `#2284`（`LKEchalcedonThreatSedge2`）末尾连续两条 `$market.lkeBuggedVIPs++` 在 `A` 中各自独立执行一次浮点 `+1.0f`，一次执行递增 2 点，不得去重。
3. **非显示控制指令与派发链**：
   - **舰队敌对 10 键**（`#891, #893, #895, #916, #918, #933, #935, #937, #943, #945`）：`AdjustRep`（`luddic_church` / `luddic_path`、`HOSTILE -30 / -200`）、`MakeOtherFleetHostile true`、`MakeOtherFleetAggressive true` / `MakeOtherFleetGoAway` + `MakeOtherFleetAllowDisengage true`、`$entity.ignorePlayerCommRequests = true 0`、`$player.excommunicatedFromChurch = true`（`#918`）、`$player.didPathWeirdHullmodReaction = true 180`（`#943/#945`）、`EndConversation`（无参数）与 `ShowDefaultVisual` 均不读取 `AddTextSmall` 文本；其文案与 `DATA` 已写入的 `CGRmarketWeirdOutro*`、`PathMarketWeird2`、`PathFleetWeirdModsAgain2` 一致。另外，`#891/#893/#895` 与 `#916/#918` 的上游 `CGRpatrol_weirdModsEnd2unknown` / `End2` 在 RC9 还新增了 `tOffPatrolOpenCommWeirdHulls`（`OpenCommLink`）调用入口。
   - **`#1734`（`lppJaspisWrapUp5`）**：`EndConversation DO_NOT_FIRE` 抑制自动触发菜单，随后 `$global.jaspisMadeOffer = true`、`ShowLargePlanet`、`FireAll PopulateOptions`、`SetPersonHidden jaspis false`、`AddStoryPoints 1` 与高亮 `AddTextSmall` 顺序执行，参数与控制流无文本耦合。
   - **LKE Chalcedon 4 键与测试菜单 1 键**（`#2284, #2301, #2307, #2327, #2525`）：`Call $global.lke_ref updateStage` 触发 `LuddicKnightErrant` 阶段推进（`$global.lke_contactRecruiter` -> `CONTACT_RECRUITER`；`$global.lke_contactBornanew` -> `CONTACT_BORNANEW`），`unset $lke_searchForBornanew` 清除局部记忆，`BeginMission lke` 实例化并接受 `lke` 任务。其中 `#2307`（`lkeChalcedonLookingRecruiterC2b`）同行 `$text` 在 `DATA` 因缺少 `$himOrHerself` 仍为 `pending`，但 `$script` 无正文高亮依赖；`#2525`（`LKEmazTest3a`）仅在 `$global.isDevMode` 的 `DEVlkeMazTestMenuOptions` 可达（入口选项 `LKE_mazTest3a` 已在 `DATA` 写入）。
4. **跨批守卫发现（`#1010` vs `text40` `#1011`）**：
   - `TTpatrolWeirdMods6$text`（`#1011`）已在 `bc915e14`（`text40`）写入 `DATA`；当前 [rc9_rules_display_text40/guards.py](../../para_tranz/temporary_scripts/rc9_rules_display_text40/guards.py) 复用 `CONTROL_FIELDS = ('id', 'trigger', 'conditions', 'script')` 冻结 `TTpatrolWeirdMods6.script == stock`。
   - `#1010` 的 6 条 `AddTextSmall` 文本与 0 前导空格本身完全安全，但在未经调整的 `audit_rc9_data_dispositions.py` 全量守卫下会触及 `#1011` 的 `script` 冻结断言；后续正式合批写入 `#1010` 时，须在 `text40` 守卫中同步放宽 `TTpatrolWeirdMods6$script` 的已批准变更。

## 3. 逐键处置明细

| 零基索引 | 规则 ID | 分类 | 显示片段（条数/颜色/前导空格） | 同行 `$text/$options` 状态 | 风险、最小写法或阻断说明 |
| ---: | --- | --- | --- | --- | --- |
| `488` | `abyssalLight_whatSel2` | `hold_review` | 1 条 4 行 `highlight`（stock 4 空格 vs RC8 首行 5 空格） | `text=verified_write`；`options=empty` | **人审阻断**：首行多第 5 个前导空格，且第 4 行 `"在深渊光点附近"` 异于 `DATA` 兄弟 `abyssalLightBeginAgain`（`"在 深渊光点 附近"`）；建议译审在对齐兄弟规则（候选 A）与仅修 4 空格（候选 B）间拍板。 |
| `671` | `gsVambraceSample` | `isolated_write_candidate` | 1 条 `highlight`（0 空格）：`获得了废弃结构体的样本` | `text=verified_write`；`options=empty` | **低**：保留 `$player.tookVambraceSamples = true`、`SetPersonHidden nanoforge_engineer false`、`FireAll gsVambraceHubOpts`。 |
| `863` | `TTmarketWeirdModsOutro` | `isolated_write_candidate` | 5 条无颜色（3 前导空格）+ 1 条 `highlight`（0 空格） | `text=empty`；`options=verified_write` | **低**：严格保留前 5 行 3 前导空格及全部控制指令，文本与 `GRBHexamine*` 一致。 |
| `891` | `CGRpatrolWeirdModsUnknownEnd` | `isolated_write_candidate` | 1 条 `bad`：`因使用非常规改装而受到敌视` | `text=verified_write`；`options=empty` | **低**：保留 `AdjustRep luddic_church HOSTILE -30`、`MakeOtherFleetHostile/Aggressive`、记忆、结束对话与视觉命令。 |
| `893` | `CGRpatrolWeirdModsUnknownEndWeaker` | `isolated_write_candidate` | 1 条 `bad`：`因使用非常规改装而受到敌视` | `text=verified_write`；`options=empty` | **低**：保留较弱舰队撤退链（`MakeOtherFleetGoAway` / `AllowDisengage` 等 7 条控制指令）。 |
| `895` | `CGRpatrolWeirdModsUnknownEndTrade` | `isolated_write_candidate` | 1 条 `bad`：`因使用非常规改装而受到敌视` | `text=verified_write`；`options=empty` | **低**：保留贸易舰队分支 7 条控制指令。 |
| `916` | `CGRpatrolWeirdModsEnd3` | `isolated_write_candidate` | 1 条 `bad`：`因使用非常规改装而受到敌视` | `text=verified_write`；`options=empty` | **低**：保留第 2 行位置与 `-200` 声望等 4 条控制指令。 |
| `918` | `CGRpatrolWeirdModsEnd3b` | `isolated_write_candidate` | 2 条 `bad`：`因使用非常规改装而受到敌视`、`已被银河救赎教会逐出教门` | `text=verified_write`；`options=empty` | **低**：与 `DATA` `CGRmarketWeirdOutroFaith` 用词一致，保留 `$player.excommunicatedFromChurch = true` 等 5 条控制指令。 |
| `933` | `PathFleetWeirdModsUnknownEnd` | `isolated_write_candidate` | 1 条 `bad`：`因使用非常规改装而受到敌视` | `text=verified_write`；`options=empty` | **低**：保留 `luddic_path HOSTILE -30` 与接战控制链。 |
| `935` | `PathFleetWeirdModsUnknownEndWeaker` | `isolated_write_candidate` | 1 条 `bad`：`因使用非常规改装而受到敌视` | `text=verified_write`；`options=empty` | **低**：保留较弱舰队撤退链 7 条控制指令。 |
| `937` | `PathFleetWeirdModsUnknownEndTrade` | `isolated_write_candidate` | 1 条 `bad`：`因使用非常规改装而受到敌视` | `text=verified_write`；`options=empty` | **低**：保留贸易舰队分支 7 条控制指令。 |
| `943` | `PathFleetWeirdModsEnd4` | `isolated_write_candidate` | 1 条 `bad`：`因使用非常规改装而受到敌视` | `text=verified_write`；`options=empty` | **低**：保留 `$player.didPathWeirdHullmodReaction = true 180` 与 `-200` 声望等 5 条控制指令。 |
| `945` | `PathFleetWeirdModsEnd4b` | `isolated_write_candidate` | 1 条 `bad`：`因使用非常规改装而受到敌视` | `text=verified_write`；`options=empty` | **低**：同 `#943` 最小替换。 |
| `1010` | `TTpatrolWeirdMods6` | `isolated_write_candidate` | 5 条无颜色（0 空格）+ 1 条 `highlight`（0 空格） | `text=verified_write`；`options=verified_write` | **低（跨批守卫边界）**：文本与 0 空格安全；正式合批须同步放宽 `text40` `#1011` 对同规则 `script` 的冻结。 |
| `1734` | `lppJaspisWrapUp5` | `isolated_write_candidate` | 1 条 `highlight`：`获得了 Sophronia Jaspis 的通讯 ID` | `text=verified_write`；`options=empty` | **低**：保留第 7 行位置，不改动 `EndConversation DO_NOT_FIRE`、`FireAll PopulateOptions`、`SetPersonHidden`、`AddStoryPoints 1`。 |
| `2284` | `LKEchalcedonThreatSedge2` | `isolated_write_candidate` | 1 条 `highlight`：`获得了一家位于 Chalcedon 上的太空佬酒吧的地址` | `text=verified_write`；`options=verified_write` | **低**：保留 `$lke_ignorePlayer = true 30`、两次 `$market.lkeBuggedVIPs++` 与 `Call $global.lke_ref updateStage`。 |
| `2301` | `lkeChalcedonLookingRecruiterB` | `isolated_write_candidate` | 1 条 `highlight`：`获得了一家位于 Chalcedon 上的太空佬酒吧的地址` | `text=verified_write`；`options=verified_write` | **低**：保留 `$global.lke_contactRecruiter = true` 与 `Call $global.lke_ref updateStage`。 |
| `2307` | `lkeChalcedonLookingRecruiterC2b` | `isolated_write_candidate` | 1 条 `highlight`：`获得了一家位于 Chalcedon 上的太空佬酒吧的地址` | `text=pending`；`options=verified_write` | **低**：同行 `$text` 留审（缺 `$himOrHerself`），不耦合本 `$script` 执行；单独保留 `$text` 原样。 |
| `2327` | `lkeChalcedonLookingBornanewA3` | `isolated_write_candidate` | 1 条 `highlight`：`获得了一家位于 Chalcedon 上的太空佬酒吧的地址` | `text=verified_write`；`options=verified_write` | **低**：保留 `unset $lke_searchForBornanew` 等 3 条控制指令。 |
| `2525` | `LKEmazTest3a` | `isolated_write_candidate` | 1 条 `highlight`：`获得了 Jethro Bornanew 的位置` | `text=empty`；`options=empty` | **低**：仅开发者模式 `DEVlkeMazTestMenuOptions` 可达；与 `DATA` `LKEvirensEndingOut1*` 一致，保留 `BeginMission lke` 等 4 条控制指令。 |

## 4. 新 TEMP 隔离试写、可复跑日志与验证边界

所有隔离试写与原生测试仅在新建 TEMP 目录 `C:\Users\jinan\AppData\Local\Temp\rc9-script-addtextsmall-batch1-verify-14` 执行（`formal` 使用 `FORMAL` 四包，`stock` 使用 RC9 原版库与 JRE），正式 `localization/`、共享指针与既有 TEMP 均零修改：

- **`VerifyAddTextSmall`**：验证 19 个安全键全部 **30 条** `AddTextSmall` 显示命令，确认仅 `params.get(0)` 为期待中文且 `Color` 与原版一致（日志 `verify-add-text-small.log`）。
- **`VerifyRc9DisplayBodyReadback`（10,627 规则三端原生全表回读）**：
  - `stock -> baseline`：10,627 规则、精确 `11,333` 格显示变化（日志 `native-readback-stock-base.log`）。
  - `baseline -> candidate`（19 键）：10,627 规则、精确 `19` 格 `$script` 变化（`#488`、所有 `$text`/`$options` 与 `#1211/#1212/#1677/#2132/#9806` 零变化，其余 673 个叠加文件逐字节不变；日志 `native-readback-base-cand.log`）。
  - `stock -> candidate`：10,627 规则、精确 `11,352` 格显示变化（日志 `native-readback-stock-cand.log`）。
  - `baseline -> candidate-18-compat`（剔除 `#1010` 用于无改动 CLI 闭环）：10,627 规则、精确 `18` 格变化（日志 `native-readback-base-cand18.log`）。
- **`VerifyScript20Batch1Native`（逐指令 AST 与执行轨迹对照）**：在 `stock`、`baseline`、`candidate` 三端各自全量加载 `10,627` 条规则（同形变量加载告警三端均为 `502` 条一致），校验 20 规则共 **122 条表达式**词法/操作符/命令类/非显示参数零漂移，并在代理环境下实测 **20 条** `RuleAPI.runScript` 控制执行轨迹三端一致（日志 `native-script20.log`）。
- **对账与正负控**：
  - 在 19 格候选上复现 `audit_rc9_data_dispositions.py` 拦截 `#1010` 触及 `text40` `#1011` 冻结守卫（日志 `audit-dispositions-19-guard.log`）；直接对 19 格候选执行 `verify_rule_receipts` + `reconcile` 净增 `+19` 条 `verified_write`、`review_rule_action_or_markup` 降至 `424`（`#488` 保持 `pending`）。
  - 在 18 格兼容子集上完整跑通未改动的 `audit_rc9_data_dispositions.py` CLI（退出码 `0`，净增 `+18` 条 `verified_write`、`review_rule_action_or_markup` 降至 `425`，日志 `audit-dispositions-18.log`）。
  - **2 组正控**（19 格逆向切片逐字节复原基底、二次重放幂等 `0` 写）与 **12 组负控**（拦截 `#488` 原样 5 空格复制、颜色后缀篡改、`#863`/`#1010` 前导空格增删、`#2284` 去重 `++`、`#1734` 丢弃 `DO_NOT_FIRE` 或改故事点、`#891` 改声望值、`#2327` 改 `unset`、`#2525` 改 `BeginMission` 及 `#488/#9806` 幽灵回执）全部通过。
- **代理与实机边界**：JVM 探针使用代理 `InteractionDialogAPI` / `TextPanelAPI` / `OptionPanelAPI` / `VisualPanelAPI` / `SectorAPI` / `CampaignFleetAPI` / `ImportantPeopleAPI` / `PersonMissionSpec` 配合 RC9 真实 `Rules`、`A`、`Memory` 与各 `rulecmd` 执行，对于 `#891..#945` 置 `$doNotFireOnConvEnd=true` 并在 `#1734` 拦截 `FireAll PopulateOptions` 以避免展开无关的 371 条 `PopulateOptions`；未启动完整游戏客户端、OpenGL 文本渲染或读取真实存档遍历剧情。
