# RC9 `rules.csv` 同源含 `AddTextSmall` `$script` 第八批 8 键筛查与 5 键隔离试写

本复核基于本地 `0.985` 提交 `4e8b237d` 与基底 `DATA/AUDIT`（`TEMP/rc9-inesis-option-publish-4319557f/{candidate,audit}`，含前七批 67 键与 `#10005` `InesisZGRhubTurnIn$options` 扩展回执），从 canonical 零基索引 `#11214`（`rules.csv#anhDiktatPatrolMixedEnd$script`）起按序筛查至 canonical 清单末尾（`#17846`）剩余的全部 **8 个** pending 同源 `AddTextSmall` `$script` 候选：`11214, 11823, 11853, 11929, 11940, 11950, 12782, 12785`（其间跳过已写入的 `#11237..#11238` `anhReward*`、`#11343` `imoinuUmbraGoGargoyle2`、`#11731..#11735` `ttMakeDealOptSelNo*`、`#12186..#12328` `PK*`/`DevPKSentinel*`、`#12769..#12779` `mk1_explore2/3/6`、`#12875..#13119` `gaDHO*` 共 25 键，以及非同源的 `#11223` `anhDiktatPatrolQuestEnd`、`#11579` `plReynardHannanJoinSelNo`、`#11582` `plReynardHannanJoinSelNoDev`（`missing_key`）与 `#13033` `gaDHOjustFoundArray5`）。逐键台账见 [data_migration_rule_script_addtextsmall_batch8.tsv](data_migration_rule_script_addtextsmall_batch8.tsv)。

**当前处置**：**5 键**（`11214, 11929, 11940, 11950, 12785`，共 **9 条** `AddTextSmall` 指令）通过语义、派发、同行与守卫核对，原样复用 RC8 旧译仅替换 `AddTextSmall` 首个带引号显示参数，在新 TEMP 隔离目录通过重放、全量审计与原生验证；**3 键**留审 `pending`（`#11823` `lcMakeDealSelAgainReview$script` 与 `#11853` `lcMakeDealProposal2$script` 的 RC8 旧译同时修改 `SetTooltip` 与 `SetTooltipHighlights` 参数；`#12782` `mk1_explore7$script` 的 RC8 旧译同时修改 `L4` `AddText` 参数），不拆行改写、不放宽守卫。未改动词条导出器、旧 TEMP 产物、`localization/`、游戏目录、平台或远端。

## 1. 基底与范围

- 校验基底：`DATA` 为 `TEMP/rc9-inesis-option-publish-4319557f/candidate`（`16,512` `verified_write`、`16,517` 回执、`1,297` `pending`，含前七批 67 键与 `#10005` `InesisZGRhubTurnIn$options`），`AUDIT` 为同目录 `audit`，`USE` 为 `TEMP/starsector-rc9-use-audit-863c4949`（盘点 `data-inventory-checked/data-audit.json`），`FORMAL` 为 `TEMP/rc9-xp-formal-111e78d7-7b683554/bundle/formal`，原版规则为 `F:/Game/Starsector/0985-RC9/starsector-core/data/campaign/rules.csv`。
- 隔离产出：新建 TEMP 目录 `TEMP/rc9-addtextsmall-batch8-publish-4e8b237d`，仅修改 `data/campaign/rules.csv` 的 5 格 `$script`，其余 673 个叠加文件与既有回执（含 `#10005` `InesisZGRhubTurnIn$options`）完整保留。

## 2. 复用既有证据与 RC9 原生核实

核对 `original/data/campaign/rules.csv`、`localization/data/campaign/rules.csv`、RC9 原版 `rules.csv`、`AUDIT` 台账、既有 `audit_rc9_data_dispositions.py` 守卫，并使用 `javap` 检查 RC9 `AddTextSmall`、`AddText`、`SetTooltip`、`SetTooltipHighlights`、`SetTooltipHighlightColors`、`AddCredits`、`AddRemoveCommodity`、`CallEvent`、`AdjustRepActivePerson`、`AdjustRep`、`MakeOtherFleetGoAway`、`MakeOtherFleetNonHostile`、`MakeOtherFleetAvoidContact`、`Commission`（`resignNoPenalty`）、`MiscCMD`（`mk1_spawnThreatFleet`）与 `SalvageSpecialInteraction`：

1. **原文与非显示字段一致性**：8 条候选规则的 `id`、`trigger`、`conditions`、`script` 原文与 `notes` 在 RC8 与 RC9 原版之间均逐字节一致，基底 `DATA` 中 8 格 `$script` 均为 RC9 原文，且与前七批 67 键及既有各守卫均无冲突。
2. **`#11214` `anhDiktatPatrolMixedEnd$script`**：原样复用 `"把可能是 Volturn 反抗军的人员交给了 辛达强权"`（与跳过改源的 `#11223` `anhDiktatPatrolQuestEnd` 同源提示一致，保留 `highlight` 颜色与 0 空格），完整保留 `Call $entity.anh_ref makeUnimportant`、`$entity.ignorePlayerCommRequests = true`、`AddCredits 8000`、`AdjustRepActivePerson FRIENDLY 5`、`AdjustRep $personFaction.id COOPERATIVE 2`、`$global.anh_handedOverRobedMan = true` 与 3 条 `MakeOtherFleet*` 控制指令；同行 `$text`（`#11215`）为 `pending(same_key_same_source_candidate)` 但 `$script` 无文本高亮耦合，同行 `$options`（`#11216`）已写入。
3. **`#11823` `lcMakeDealSelAgainReview$script` 与 `#11853` `lcMakeDealProposal2$script`（不合格/留审）**：RC8 旧译分别在 `L0..L1` 和 `L1..L2` 同时修改 `SetTooltip lcDealConfirm` 与 `SetTooltipHighlights lcDealConfirm` 显示参数，超出仅替换 `AddTextSmall` 范围。不得拆行改写或放宽守卫，保留 `pending`。
4. **`#11929` `SDMakeDealSel$script` 与 `#11940` `SDMakeDealSelCom2$script`**：原文均为 `Earmarks 50% of your fuel export gross profits for the Diktat`，对应协议要求将燃料销售利润的一半交给辛达强权。两键均原样复用 `"将 50% 燃料产业毛利润交给 辛达强权"`（保留 `highlight` 颜色与 0 空格），后者保留 `FireAll SDMakeDealSelComOptions`（匹配 `SDMakeDealSelComOptA..D` 4 条已写选项规则）；两行 `$text`（`#11930`、`#11941`）为 `pending(same_key_same_source_candidate)` 且无文本高亮耦合，`#11931` `$options` 已写入。
5. **`#11950` `SDHAmakeDealSelComReject2$script`**：原样复用 `"失去 辛达强权 的雇佣协议"`（严格保留 `bad` 颜色与 0 空格），完整保留 `Commission resignNoPenalty`、`AdjustRepActivePerson VENGEFUL -20` 与 `AdjustRep sindrian_diktat INHOSPITABLE -80`；同行 `$text`（`#11951`）与 `$options`（`#11952`）均已在 `DATA` 写入。
6. **`#12782` `mk1_explore7$script`（不合格/留审）**：除 `L1..L3` 三条 `AddTextSmall` 外，RC8 旧译同时在 `L4` 修改了 `AddText "\"I think it's working.\" Their words are almost a whisper."`（译为 `"\"现在我觉得它起效了。\" 对方的声音近乎耳语。"`），超出仅替换 `AddTextSmall` 范围。不得拆行改写或放宽守卫，保留 `pending`。
7. **`#12785` `mk1_explore8$script`**：5 条重复 `AddTextSmall` 均原样复用 `"侦 测 到 威 胁"`（与已写入的 `#12769` `mk1_explore2`、`#12772` `mk1_explore3` 一致，严格保留 `bad` 颜色与 0 空格），完整保留 `L5` `SalvageSpecialInteraction`；同行 `$text`（`#12786`）已在 `DATA` 写入。

## 3. 逐键处置明细（按 canonical 索引顺序）

| 零基索引 | 规则 ID | 处置 | 显示片段（条数/颜色/前导空格） | 同行 `$text/$options` 状态 | 核对结论 |
| ---: | --- | --- | --- | --- | --- |
| `11214` | `anhDiktatPatrolMixedEnd` | `verified_write` | 1 条 `highlight`（0 空格）：`把可能是 Volturn 反抗军的人员交给了 辛达强权` | `text=pending(same_key_same_source_candidate)`; `options=verified_write` | 合格：`$script` 无高亮耦合，保留 `AddCredits 8000` 等 9 条控制 |
| `11823` | `lcMakeDealSelAgainReview` | `hold_settooltip_and_highlights`（保持 `pending`） | 1 条 `highlight`（0 空格）：`移除你殖民地上 卢德信众 的正面效果`（未写入） | `text=verified_write`; `options=verified_write` | **留审阻断**：同时改写 `SetTooltip` 与 `SetTooltipHighlights` |
| `11853` | `lcMakeDealProposal2` | `hold_settooltip_and_highlights`（保持 `pending`） | 1 条 `highlight`（0 空格）：`移除你殖民地上 卢德信众 的正面效果`（未写入） | `text=verified_write`; `options=verified_write` | **留审阻断**：同时改写 `SetTooltip` 与 `SetTooltipHighlights` |
| `11929` | `SDMakeDealSel` | `verified_write` | 1 条 `highlight`（0 空格）：`将 50% 燃料产业毛利润交给 辛达强权` | `text=pending(same_key_same_source_candidate)`; `options=verified_write` | 合格：对齐 `#11940`，`$script` 无高亮耦合 |
| `11940` | `SDMakeDealSelCom2` | `verified_write` | 1 条 `highlight`（0 空格）：`将 50% 燃料产业毛利润交给 辛达强权` | `text=pending(same_key_same_source_candidate)`; `options=empty` | 合格：对齐 `#11929`，保留 `FireAll SDMakeDealSelComOptions` |
| `11950` | `SDHAmakeDealSelComReject2` | `verified_write` | 1 条 `bad`（0 空格）：`失去 辛达强权 的雇佣协议` | `text=verified_write`; `options=verified_write` | 合格：保留 `bad`、`Commission resignNoPenalty` 与两条 `AdjustRep*` |
| `12782` | `mk1_explore7` | `hold_addtext_diff`（保持 `pending`） | 3 条 `bad`（0 空格）：`侦 测 到 威 胁`（未写入） | `text=verified_write`; `options=verified_write` | **留审阻断**：同时改写 `L4` `AddText` 参数 |
| `12785` | `mk1_explore8` | `verified_write` | 5 条 `bad`（0 空格）：`侦 测 到 威 胁` | `text=verified_write`; `options=empty` | 合格：对齐 `#12769`/`#12772`，保留 `bad` 与 `SalvageSpecialInteraction` |

## 4. 新 TEMP 隔离试写与原生验证结果

所有重放、审计与原生验证均在新建 TEMP 目录 `TEMP/rc9-addtextsmall-batch8-publish-4e8b237d` 执行（见 [批次工具说明](../../para_tranz/temporary_scripts/rc9_addtextsmall_batch8/README.md)）：

- **重放与正控**：`replay` 复用 `rc9_addtextsmall9.replay.replay_batch` 基于 `DATA`（`TEMP/rc9-inesis-option-publish-4319557f/candidate`）写入 5 格并生成 `candidate/`，核对基底含前七批 67 键与 `#10005` Inesis 扩展回执且无重复或重叠回执；二次重放幂等（0 写、5 已存在）；逆向切片逐字节还原基底；673 个非目标叠加文件逐字节不变；`#11823`、`#11853`、`#12782` 保持原版未写入。
- **全量对账与守卫**：`audit_rc9_data_dispositions.py`（已接入 `rc9_addtextsmall_batch8.guards.verify_overlay`）对新候选层执行审计通过：`verified_write` 由 `16,512` 净增 `+5` 至 `16,517`，`write_receipts` 由 `16,517` 增至 `16,522`，`pending` 由 `1,297` 降至 `1,292`（`review_rule_action_or_markup` 由 `376` 降至 `371`），其余 `same_key_same_source_candidate: 621`、`changed_source: 249`、`missing_key: 51`、`not_loaded: 28`、`covered_alias: 9`、`retain_rc9: 1` 均不变，且 `#10005` `InesisZGRhubTurnIn$options` 守卫继续通过。
- **`VerifyAddTextSmall`**：实测 5 规则共 `9` 条 `AddTextSmall` 命令，确认仅 `params.get(0)` 变为预期中文且颜色（`highlight` / `bad`）与原版一致。
- **`VerifyRc9DisplayBodyReadback`（10,627 规则全表三端回读）**：
  - `stock -> base`：`10,627` 条规则、`11,429` 格显示变化。
  - `base -> candidate`：`10,627` 条规则、精确 `5` 格变化（即本批 5 个 `$script`）。
  - `stock -> candidate`：`10,627` 条规则、`11,434` 格显示变化。
- **`VerifyScript5Batch8Native`（AST 与代理执行）**：
  - `stock`、`base`、`candidate` 三端各自全量加载 `10,627` 条规则，加载告警均为 `502` 条一致。
  - 校验 5 合格规则及 3 留审规则（留审规则不屏蔽显示参数）共 `38` 条表达式 AST 签名在三端一致。
  - 在代理环境下覆盖 **9 条** `RuleAPI.runScript` 执行轨迹（含 `anhDiktatPatrolMixedEnd`、`lcMakeDealSelAgainReview#held`、`lcMakeDealProposal2#held`、`SDMakeDealSel`、`SDMakeDealSelCom2` 的 `default/questioned` 双分支、`SDHAmakeDealSelComReject2`、`mk1_explore7#held` 与 `mk1_explore8`），`stock` 与 `candidate` 控制与内存快照全同，`base` 与 `candidate` 除 5 格目标 `AddTextSmall` 文本外所有级联展示与控制事件全同；执行起止 live 指针一致。
- **负控与单元测试**：`para_tranz.temporary_scripts.rc9_addtextsmall_batch8.test_batch`（含 `#11823`/`#11853`/`#12782` 写入与写回执拦截、缺回执、幽灵回执、颜色/缩进/控制指令删改）与前七批测试、`test_audit_rc9_data_dispositions` 全部通过；`ruff check`、`ruff format --check`、`ty check` 通过；Java 原生 `A` 解析器负控拦截颜色篡改（`highlight` <-> `bad`）、去色、前导空格篡改与 `SetTooltip` / `SetTooltipHighlights` / `AddText` 参数篡改。

## 5. 跳过的改源/缺键与待译线索

- **跳过的改源/缺键项**（`#11214..#17846` 之间）：
  - `#11223` `rules.csv#anhDiktatPatrolQuestEnd$script`（`changed_source`：RC9 末尾新增 `FireAll ANHcheckSDRupdate`）。
  - `#11579` `rules.csv#plReynardHannanJoinSelNo$script`（`changed_source`：RC9 将脚本清空，对应的疑似迁位目标为 `plReynardHannanJoinSelNoMore`）。
  - `#11582` `rules.csv#plReynardHannanJoinSelNoDev$script`（`missing_key`：RC9 已删除，对应的疑似迁位目标为 `plReynardHannanJoinSelNoMoreDEV`）。
  - `#13033` `rules.csv#gaDHOjustFoundArray5$script`（`changed_source`：RC9 去除首行前导换行）。
- **周边迁位与改源线索**（本批次未导出或写入）：
  - `plReynardHannanJoinSelNoMore`、`plReynardHannanJoinSelNoMoreDEV`（RC9 新增规则，待核对旧源，均含 `AddTextSmall`、`$text` 与 `$options`）。
  - `gaDHOjustFoundArray5alt`、`gaDHOjustFoundArray5alt2` 的坐标提示与 `#13033` 同源，见[阵列调查专项](../../para_tranz/temporary_scripts/rc9_dho_array/README.md)。
  - `anhDiktatPatrolQuestEnd$script`（`changed_source`）、`anhCheckCompletionOnlyKid2$script` 与 `anhCompleteDelivery$script`（新增 `FireAll ANHcheckSDRupdate`）、`ANHcheckSDRupdate`（纯规则指令 `SDR_CMD`）、`anhDiktatPatrolGreeting$text`（`officers -> officer` 拼写修正）及 `mk1_wreckDetails$text`（末尾空格改句号）。

## 6. 验证边界、留审项与下一入口

- **验证边界**：原生探针使用代理接口，未启动完整客户端、渲染界面或加载真实存档。候选层导出的 149 条待译词条与基底逐字节一致。
- **本次留审项**：`#11823`（`lcMakeDealSelAgainReview$script`）、`#11853`（`lcMakeDealProposal2$script`）与 `#12782`（`mk1_explore7$script`）。
- **下一入口**：已到达 canonical 清单末尾（`#17846`），后续无新的待筛查同源 `AddTextSmall` `$script` 入口（历史前七批及本批累计留审项需待各自专项规则核对后再处理）。
