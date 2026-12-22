# RC9 `rules.csv` 同源含 `AddTextSmall` `$script` 第二批 5 键复核与隔离验证

本复核覆盖 Windows `0.98.5a-RC9` `data/campaign/rules.csv` 同源 `$script`（`review_rule_action_or_markup` 组含 `AddTextSmall`）第二批精确 **5 个** canonical 零基索引：`3733, 3920, 4100, 4146, 4157`（全部属于 `BornanewFilesFalseIdols` 剧情线，共 **7 条** `AddTextSmall` 显示命令）。逐键台账见 [data_migration_rule_script_addtextsmall_batch2.tsv](data_migration_rule_script_addtextsmall_batch2.tsv)。

**当前处置**：5 键原样复用 RC8 旧译，只替换 7 条小字显示命令的第一个参数，已纳入本地隔离 `DATA` 与 `AUDIT`。已留审的 `#2558, #2572, #2606, #2651, #2682, #2695, #2705`（Nile Virens `tactical data` 组）及[首批 18 键](data_migration_rule_script_addtextsmall_batch1.md)保持原处置。不写入平台、`localization/` 或游戏安装目录。

## 1. 基底与发布范围

验证基底为 `TEMP/rc9-ga-decline-merge-ccb95546/{candidate,audit}`，本批 `DATA/AUDIT` 指向 `TEMP/rc9-addtextsmall5-publish-5a0038b2/{candidate,audit}`；`USE` 与 `FORMAL` 未动。只改变 `data/campaign/rules.csv` 的 5 格 `$script`，其他 673 个覆盖文件及既有回执均保留。

## 2. 复用既有证据与 RC9 原生代码核实

核对 `original/data/campaign/rules.csv`、`localization/data/campaign/rules.csv`、RC9 原版 `rules.csv`、`AUDIT` 台账，并使用 CFR 反编译 RC9 `BornanewFilesFalseIdols`、`HideSecondPerson`、`BeginConversation`、`FireBest`、`FireAll`、`RemoveOption`、`SetEnabled`、`SetTooltip`、`SetTooltipHighlights` 与 `SetStoryOption`，逐条确认非显示控制链与语义适用性：

1. **原文与非显示字段一致性**：5 规则的 `id`、`trigger`、`conditions`、`script` 原文与 `notes` 在 RC8 与 RC9 原版之间均逐字节相同，当前 `DATA` 中 5 格 `$script` 均为 RC9 原文，且无任何既有批次守卫冻结这 5 格 `script`。
2. **`#3733` `BFFIpartyOutro1buyer$script`**：`AddTextSmall "Acquired the false relic" highlight` 原样复用 `"获得伪造圣物"`，与当前 `DATA` 已写入的 `#3499`（`BFFImenesPartySteal17c$script`）及 `#3635`（`BFFIapHorus19$script`）逐字一致；保留 `unset $global.bffi_intendToBeBuyer`、`$player.bffi_boughtRelic = true`、`BeginConversation bornanew` 与 `FireBest BFFIpartyOutro1buyerCheck`（按 `$global.bffi_jethroCalledOutPondEarly` 仅清理冗余选项）。同行 `$text`（`#3734`）与 `$options`（`#3735`）均已在 `DATA` 写入。
3. **`#3920` `BFFIulmusSedge3$script`**：`AddTextSmall "Ulmus Pond is shot" highlight` 原样复用 `"Ulmus Pond 中枪了"`，与 `DATA` 已写入的兄弟规则 `#3924`（`BFFIulmusSedge4$script`，`"Jethro Bornanew 中枪了"`）用词一致；保留 `HideSecondPerson`、`$global.bffi_pondFateKilledBySedge = true`、`$option = bffi_ulmusTalkSedge3b 0` 与 `FireBest DialogOptionSelected`（级联至已写译文的 `BFFIulmusSedge3b`）。RC9 仅在后续 `BFFIulmusSedge6` 新增 `MiscCMD loseContact sedge true`，不影响本规则语义。
4. **`#4100` `BFFIpsRuseNiceA$script`**：`AddTextSmall "Promised to pay 50,000 credits if the Pather agrees to your terms." highlight` 原样复用 `"承诺以 50,000 星币换取左径分子对你的条件的接受"`。核对上下文选项 `BFFIpsRuseNiceAopt`（50,000 星币助其迁离）、禁用检查 `BFFIpsRuseNiceAoptCheck`（`$player.credits < 50000`）与结算规则 `BFFIpsRuseNiceGoBribe`（仅当对方同意条件且 `$didBribe` 为真时执行 `AddCredits -50000`），译文准确传达“对方接受条件时支付 50,000 星币”的承诺语义；原文末尾带句号而旧译按全局 `AddTextSmall` 提示条习惯省略中文句号，数字 `50,000` 与 `highlight` 颜色一致，保留 `$didBribe = true`、`$reasons++` 与 `FireAll BFFIpsRuseNiceOpts`（含 `$reasons >= 3` 触发 `SetStoryOption` 路径）。
5. **`#4146` `BFFIpatherStationDefeated$script`**：在 `BornanewFilesFalseIdols.callAction("spawnPatherBase")` 中通过 `Misc.addDefeatTrigger` 注册触发；两条 `AddTextSmall` 分别复用 `"已销毁左径内应的证据"`（与同行已写 `$text` `"揪出内应的证据"` 用词一致）与 `"已摧毁纳米锻炉"`，保留 `$global.bffi_destroyedStationEarly = true`、`$global.bffi_keepfaithEscaped = true` 与两次 `Call $global.bffi_ref`（`updateStage`、`cleanUpPatherBase`）。
6. **`#4157` `BFFIpatherStationRaidOutro2$script`**：由 `BFFIpatherStationRaidStart` / `StartNoBorn` 的 `$raidContinueTrigger = BFFIpatherStationRaidDescription` 触发；两条 `AddTextSmall` 分别复用 `"已提取数据核心"`（与全库 `rdsm*` `"数据核心"` 一致）与 `"已摧毁纳米锻炉"`（与 `#4146` 一致），保留 `$global.bffi_raidedPatherStation = true` 与 `Call $global.bffi_ref cleanUpPatherBase`。同行 `$text`（`#4158`）与 `$options`（`#4159`）均已在 `DATA` 写入。

## 3. 逐键处置明细

| 零基索引 | 规则 ID | 处置 | 显示片段（条数/颜色/前导空格） | 同行 `$text/$options` 状态 | 核对结论 |
| ---: | --- | --- | --- | --- | --- |
| `3733` | `BFFIpartyOutro1buyer` | `verified_write` | 1 条 `highlight`（0 空格）：`获得伪造圣物` | `text=verified_write`; `options=verified_write` | 合格：用词对齐 `#3499`/`#3635`，控制指令完整保留 |
| `3920` | `BFFIulmusSedge3` | `verified_write` | 1 条 `highlight`（0 空格）：`Ulmus Pond 中枪了` | `text=verified_write`; `options=empty` | 合格：用词对齐 `#3924`，级联 `BFFIulmusSedge3b` 不变 |
| `4100` | `BFFIpsRuseNiceA` | `verified_write` | 1 条 `highlight`（0 空格）：`承诺以 50,000 星币换取左径分子对你的条件的接受` | `text=verified_write`; `options=empty` | 合格：金额与条件语义准确，省略末尾句号符合小字惯例 |
| `4146` | `BFFIpatherStationDefeated` | `verified_write` | 2 条 `highlight`（0 空格）：`已销毁左径内应的证据`、`已摧毁纳米锻炉` | `text=verified_write`; `options=empty` | 合格：用词对齐同行 `$text`，保留双 `Call` 控制流 |
| `4157` | `BFFIpatherStationRaidOutro2` | `verified_write` | 2 条 `highlight`（0 空格）：`已提取数据核心`、`已摧毁纳米锻炉` | `text=verified_write`; `options=verified_write` | 合格：用词对齐 `rdsm*` 与 `#4146`，保留 `cleanUpPatherBase` |

## 4. 隔离重建与验证结果

所有重放、审计与原生验证均在新建 TEMP 目录 `C:\Users\jinan\AppData\Local\Temp\rc9-addtextsmall5-publish-5a0038b2` 执行（见 [批次工具说明](../../para_tranz/temporary_scripts/rc9_addtextsmall5/README.md)）：

- **重放与正控**：基于发布前 `DATA` 写入 5 格并生成 `candidate/`，核对基底含首批 18 键且无重复或重叠回执；二次重放幂等（0 写、5 已存在）；逆向切片逐字节还原基底；673 个非目标叠加文件逐字节不变。
- **全量对账与守卫**：`audit_rc9_data_dispositions.py`（已接入 `rc9_addtextsmall5.guards.verify_overlay`）对隔离迁移层执行审计，回执合计 `16,472`，`verified_write` 由 `16,463` 净增 `+5` 至 `16,468`，`pending` 由 `1,346` 降至 `1,341`（`review_rule_action_or_markup` 由 `425` 降至 `420`），其余 `same_key_same_source_candidate: 621`、`changed_source: 249`、`missing_key: 51`、`not_loaded: 28`、`covered_alias: 9`、`retain_rc9: 1` 均不变。
- **`VerifyAddTextSmall`**：实测 5 规则共 `7` 条 `AddTextSmall` 命令，确认仅 `params.get(0)` 变为预期中文且 `Color` 与原版一致。
- **`VerifyRc9DisplayBodyReadback`（10,627 规则全表三端回读）**：
  - `stock -> base`：`10,627` 条规则、`11,379` 格显示变化。
  - `base -> candidate`：`10,627` 条规则、精确 `5` 格变化（即本批 5 个 `$script`）。
  - `stock -> candidate`：`10,627` 条规则、`11,384` 格显示变化。
- **`VerifyScript5Batch2Native`（AST 与代理执行）**：
  - `stock`、`base`、`candidate` 三端各自全量加载 `10,627` 条规则，加载告警均为 `502` 条一致。
  - 校验 5 规则共 `24` 条表达式 AST 签名在三端完全一致。
  - 在代理环境下覆盖 **7 条** `RuleAPI.runScript` 执行轨迹（包含 `#3733` 的 `CheckA`/`CheckB` 双分支及 `#4100` 的 `reasons=1`/`reasons=3` 含 `SetStoryOption` 双分支），`stock` 与 `candidate` 控制与内存快照全同，`base` 与 `candidate` 除本规则 `AddTextSmall` 文本外所有级联展示与控制事件全同。
- **负控**：Python 单元测试 `para_tranz.temporary_scripts.rc9_addtextsmall5.test_batch` 与 Java 原生 `A` 解析器负控均通过，覆盖缺回执、幽灵回执、原文漂移、颜色后缀篡改、前导空格篡改、数字/译文篡改及控制指令删改。
- **未验证项与下一批入口**：未启动完整游戏客户端、OpenGL 界面渲染或加载真实存档实机遍历剧情。`AddTextSmall` 同组下一个待核对 canonical 入口为 `#4174`（`rules.csv#BFFIpsDestroyed6$script`）。
