# RC9 `rules.csv` 20 个 `review_rule_action_or_markup` 同源 `$options` 旧键专项复核

本页记录 `data/campaign/rules.csv` 中 20 个 `review_rule_action_or_markup` 同源 `$options` 暂挂旧键的逐键源码溯源、RC9 原生解析与消费面验证、分组结论及后续行动项。配套明细表见 [data_migration_rule_options_review20.tsv](data_migration_rule_options_review20.tsv)。

## 1. 复核基准与输入边界

- **主库基线（只读）**：`0.985` `@5f1cd87b`
- **DATA 基线（只读）**：`rc9-rules-display-74-merge-3bd28a76`（规范台账 17,847 行、回执 16,400 条、RC9 规则 10,627 条）；20 个目标键在该层 `candidate/overlay/data/campaign/rules.csv` 中均为 `options=stock`、`resolution.status=pending`
- **RC9 Jar 校验基线（只读）**：`rc9-basehub-formal-57c1bc20/formal/reviewed`（`starfarer_obf.jar`、`starfarer.api.jar`、`fs.common_obf.jar`、`fs.sound_obf.jar`）及 `stock-rc9/starsector-core` 依赖
- **复用先验清单**：[options-219-reviewed.tsv](../../para_tranz/temporary_scripts/rc9_firstpass/options-219-reviewed.tsv)、[rule_gadho_visit_elek_rc9_holds.tsv](../../para_tranz/temporary_scripts/rule_gadho_visit_elek_rc9_holds.tsv) 与 `TEMP/starsector-rc9-same-source-options-01a25f0a-dd42-7a46-b8cf-016d929ae74f/`
- **范围约束**：仅复核以下 20 个零基台账索引：`1358, 2089, 2634, 2645, 4502, 4629, 4713, 4846, 5572, 7371, 7374, 8062, 8129, 9089, 9226, 10941, 11404, 11610, 13109, 13112`；未改动共享汇总文档，未向 live `DATA` / `AUDIT` / `USE` / `FORMAL` 或正式 `localization/` 写入任何数据或回执

## 2. RC9 原生解析与消费机制核实

通过 CFR 反编译 RC9 引擎类，并在随附 JRE 中直接运行 `Rules`、`FireAll`、`FireBest`、`DismissDialog` 与渲染器 `C`：

1. **`#` 注释行与末尾换行（`com.fs.starfarer.campaign.rules.Rules.o00000`）**：
   - 加载 `options` 列时执行 `replaceAll("\\r", "").trim()` 后按 `\n` 切分，跳过空行与 `trim().startsWith("#")` 的行。
   - 因此，整格为 `#` 注释的规则（`#8129`、`#10941`、`#11404`）在 RC9 中 `getOptions()` 为空列表 `[]`；混排注释的规则（`#1358`、`#2089`）仅加载非 `#` 活跃行；末尾多出空换行的规则（`#5572`、`#8062`）在 `trim()` 后仅加载真实选项。
   - 特别针对 `#2089`（`lppHesperusExcubitorDenied1`）：脚本调用 `FireBest LPPCheckCanThreatenExcubitor` 触发 `lppHesperusExcubitorThreatCheck`，对注释掉的 `lpp_hesperusExcubitorForce` 调用 `SetEnabled` / `SetTooltip`。`oo0O.setEnabled` / `setTooltip` 遍历按钮映射未命中时直接返回，在原生 JVM 实测中属于安全空操作。
2. **`Highlight` / `SetTextHighlights` 与孤立 `{` / `}`（`SetTextHighlights`、`Highlight`、`oo0O`、`t`、`C`）**：
   - `Highlight` 继承自 `SetTextHighlights`，其 `execute` 方法仅调用 `dialog.getTextPanel().highlightInLastPara(...)`，作用于 `TextPanelAPI`（`com.fs.starfarer.ui.newui.c`）最后一段正文，完全不触及 `OptionPanelAPI`（`com.fs.starfarer.ui.newui.oo0O`）。
   - `oo0O.addOption` 通过按钮渲染器 `t` 与文本渲染器 `C` 显示选项标签。反编译股票与正式版 `C.o00000(String, boolean)` 确认仅剥离 `<highlight>` / `</highlight>`，`{` 与 `}` 会被原样保留在文本中并直接绘制到选项按钮上；`{` / `}` 仅在 `C.o00000(boolean, String...)` 正文高亮词界判定中作为分隔字符。
   - 针对 `#13109`（`gaDHOvisitElekAltIntroBusiness`）与 `#13112`（`gaDHOvisitElekAltIntroBusiness100k`）：两行在当前 DATA 中 `$text` 均已汉化、`$script` 保持原版（`Highlight "50,000" "100k"` 与 `Highlight "100k"`）。原生探针与渲染器匹配实证：`#13109` 仅在 `$text` 命中 `"50,000"`，`"100k"` 在两行 `$text` 中均零命中且绝不作用于选项按钮；移除选项标签中的孤立 `}` 后与同对话兄弟规则 `gaDHOvisitElekAltAboutThatPayment$options`（已在 DATA 使用 `100,000`）保持一致。
3. **开发者模式门控（`#4713 RACA_force`）**：
   - `Rules` 将 `(dev)RACA_override:Remove the AI core [dev mode only]` 解析为 `Option(order=0.0f, id="(dev)RACA_override", text=...)`（前缀 `(dev)` 属于 `option.id` 本身）。
   - `FireAll` 与 `FireBest` 检查 `option.id.startsWith("(dev)") && !Global.getSettings().isDevMode()`，非开发者模式下隐藏该项；开发者模式下选中后触发规则 `(dev)RACA_override` 执行 `DismissDialog override`，由 `AdminPickerDialog.dialogDismissed` 返还 AI 核心且不添加 `rogue_ai_core` 状态。
4. **变量替换与方括号机制（`CoreRuleTokenReplacementGeneratorImpl`、`DistressResponse`、`BaseDisruptIndustry`、`AngryVIPTransport`、`t`）**：
   - `$factionAOrAn`（`#4502`）来自 `FactionAPI.getPersonNamePrefixAOrAn()`（英文冠词 `a`/`an`），`Faction.class` 未翻译该词。
   - `$dhi_marketOnOrAt`（`#9226`）来自 `MarketAPI.getOnOrAt()`（`on`/`at`），在中文 `Market.class` 映射中为空字符串 `""`。
   - `$distressPaymentC`（`#4629`）由 `DistressResponse.init()` 拼接为 `<数量>¢`；`t.o00000(I)` 仅在存在额外快捷键时通过 `contains("[") && contains("]")` 跳过追加快捷键后缀，而 `dcallPay` 无任何 `SetShortcut` 调用，故 `[` `]` 属于纯视觉括号。
   - `$hisOrHer` 在 `CoreRuleTokenReplacementGeneratorImpl` 中对应英文物主代词 `his`/`her`（中文 Jar 映射为 `他`/`她`）；`#9089`（`AVIPTtextBar2`）RC9 原文无任何变量（`they`），RC8 译文凭空引入 `$hisOrHer`。

## 3. 总体处置分布

| 处置分类 | 键数 | 零基台账索引 | 核心依据 |
| --- | ---: | --- | --- |
| `isolated_write_candidate`（可独立写入的纯清理候选组） | 8 | `1358, 2089, 2634, 2645, 8062, 11610, 13109, 13112` | 仅保留 `#` 注释行、补回末尾 `\n` 或剥离孤立 `{`/`}`；RC8→RC9 全行与全部接收规则零变化；已完成隔离 TEMP 正负控与 RC9 原生 10,627 规则回读校验 |
| `not_loaded`（纯注释未加载，建议核销） | 3 | `8129, 10941, 11404` | 整格均以 `#` 开头，RC9 `Rules` 加载 `getOptions()` 为空 `[]`；保持 RC9 原版不写入 |
| `hold_followup_candidate`（后续候选，需译审或同规则协同确认） | 9 | `4502, 4629, 4713, 4846, 5572, 7371, 7374, 9089, 9226` | 涉及英文变量增删、方括号展示取舍、`[仅限开发者模式]` 措辞修订、意译偏离或同行 `$text/$script` 未迁移与扣款/委任/故事点消费 |

## 4. 逐键复核摘要

### 4.1 可独立写入的纯清理候选组（8 键，已做隔离 TEMP 正负控）

| 索引 | 规则 ID | 原因归类 | 候选处理与依据 |
| ---: | --- | --- | --- |
| `1358` | `tOffPatrolOpenCommNotFirstTime` | 注释混排 | 保留首行 `#0:tOff_notFirstTimeCont:Continue` 原样，次行译为 `cutCommLinkNoText:继续`（接 `convEndNoText`）。 |
| `2089` | `lppHesperusExcubitorDenied1` | 注释混排 | 前 3 项沿用 RC8 译文，第 4 行保持 `#lpp_hesperusExcubitorForce:"With my fleet, how can you stop me?"` 原样；`LPPCheckCanThreatenExcubitor` 对缺席 ID 的禁用/提示调用在原生实测中为安全空操作。 |
| `2634` | `LKEaskMazalotBar2` | 孤立 `{` | 移除第 2 项 `{3,000` 中的孤立 `{` 并清理第 3 项尾随空格；`SetTextHighlights` 仅作用于 `TextPanelAPI`。 |
| `2645` | `lkeMazBarAgentOptBribe` | 孤立 `{` | 移除 `{6,000` 中的孤立 `{`；`SetTextHighlights` 仅作用于 `TextPanelAPI`，`DoCanAffordCheck` 不改写选项文本。 |
| `8062` | `gaTJPlanetContact4response2` | 末尾 `\n` | 沿用 RC8 两项译文并保留末尾 `\n`，与 RC9 物理行数及 `Rules` 解析结果一致。 |
| `11610` | `PLDealArgumentsHannanNanoforge` | 孤立 `}` | 移除 `完好的纳米锻炉}` 中的孤立 `}`；`Highlight "pristine nanoforge"` 仅作用于 `TextPanelAPI`。 |
| `13109` | `gaDHOvisitElekAltIntroBusiness` | 孤立 `}` + `Highlight "100k"` | 移除 `100,000}` 中的孤立 `}`；`$text` 已在 DATA 试写并原生实证仅高亮 `"50,000"`，`"100k"` 在正文零命中且不触及选项面板。 |
| `13112` | `gaDHOvisitElekAltIntroBusiness100k` | 孤立 `}` + `Highlight "100k"` | 移除 `100,000}` 中的孤立 `}`；`$text` 已在 DATA 试写且不含 `100k`，`Highlight "100k"` 对选项面板零影响。 |

### 4.2 纯注释未加载组（3 键，`not_loaded`）

| 索引 | 规则 ID | RC9 原文 | 结论与证据 |
| ---: | --- | --- | --- |
| `8129` | `gaIntro2returnSeb7` | `# > "Want me to kill him for you?"` | 无冒号分隔符的纯注释行；原生 `Rules` 加载 `options=[]`，若去 `#` 会导致 `split(":")` 越界崩溃。建议按 `not_loaded` 核销。 |
| `10941` | `sdtuCadenAgentMacarioLieB` | `#sdtu_cadenAgentMacarioSecondLie:...` 与 `#sdtu_cadenTooFar:...` | 两行均已注释；实际选项已迁至脚本 `FireAll SDTUCadenAgentDemand2Options` 下的 `sdtuCadenDemand2OptB/C`（已在 DATA）。建议按 `not_loaded` 核销。 |
| `11404` | `kpZigguratSel` | `#kpLeaveProt:Continue` | 唯一行已注释禁用；Kanta 拒绝通灵塔且不赋予保护，留在本级礼物菜单。建议按 `not_loaded` 核销。 |

### 4.3 后续候选 / 待人工复核组（9 键）

| 索引 | 规则 ID | 问题类型 | 待人工裁定与下一步 |
| ---: | --- | --- | --- |
| `4502` | `cmsn_meetsCriteria2` | 省略 `$factionAOrAn` | 已证明 `$factionAOrAn` 为未翻译英文冠词 `a`/`an`，省略合理；但 `cmsn_accept` 触发 `Commission accept` 授予势力委任，待人工确认后入批。 |
| `4629` | `dcall_paymentOptions` | `[$distressPaymentC]` 方括号 | 已证明无额外快捷键时 `[` `]` 纯属视觉展示；待译审拍板采用 `主动支付 [$distressPaymentC]`（保原括号）或 `主动支付 $distressPaymentC`（沿用 RC8），并复核 `DistressResponse` 扣款分支。 |
| `4713` | `RACA_force` | `(dev)RACA_override` 开发者模式 | 保留 `(dev)RACA_override` 字面 ID 及 `RACA_confirm`/`RACA_ignore`；待译审确认将 RC8 `[测试模式]` 修订为 `[仅限开发者模式]`。 |
| `4846` | `mercs_leavingOptions` | 省略 `$hisOrHer` + 故事点 | 第 2、3 项省略 `$hisOrHer`（中文包映射为 `他`/`她`）更符合中文习惯；待译审确认省略或补回，并配合 `SetStoryOption`（1 故事点）与 `MarketCMD` 验证。 |
| `5572` | `GAFCSiyavongFikenhildHubB4` | 末尾 `\n` + 译文偏离 | 末尾 `\n` 已证明由 `Rules` 自动裁切；但 RC8 `"一件非常重要的事"` 偏离原文 `"some kind of secret project"`，待译审选定保留旧译或改为 `"处理某个秘密项目"`（保留末尾 `\n`）。 |
| `7371` | `asebScholarshipPitch` | 双孤立 `}` + 同行待迁 | 除第 1 项外第 2 项同样含孤立 `}`（`200,000 星币}`），均需清除；同行 `$text`/`$script` 在 RC9 改为 `$player.creditsStrC` 且在 DATA 仍为英文，接收者涉及 10 万至 50 万星币 `AddCredits` 扣款，建议与同行正文/脚本同步复核写入。 |
| `7374` | `asebScholarshipPitchAgainSel` | 双孤立 `}` + 同行待迁 | 同 `#7371`，需清除第 1、2 项双 `}` 并与同行 `$player.creditsStrC` 正文/脚本及奖学金扣款分支一并复核写入。 |
| `9089` | `AVIPTtextBar2` | 无依据新增 `$hisOrHer` | 第 3 项原文无任何变量（`they`），RC8 凭空引入物主代词 `$hisOrHer`；待译审确认移除 `$hisOrHer` 后的中文措辞（如 `向 VIP 解释他们大概活该被撇下`）并复核 `avipt_textBarDeclineRude` 分支。 |
| `9226` | `dhiOfferOption` | 省略 `$dhi_marketOnOrAt` | 已证明 `$dhi_marketOnOrAt` 来自 `market.getOnOrAt()`（中文映射为空字符串 `""`）；待译审确认 `"$dhi_marketName 上的 $dhi_industry"` 语序并与 `dhi` 关联文案一并写入。 |

## 5. 验证记录与测试边界

- **原生验证脚本**：在隔离工作目录 `$env:TEMP\rc9-review-20-options-84e3ce26` 中运行 `Verify20OptionsNative.java`（基于 `rc9-basehub-formal-57c1bc20/formal/reviewed` 与 `stock-rc9` 运行时库），完成：
  - `Rules.o00000` 原生全表加载 10,627 条规则，实证 `#8129`、`#10941`、`#11404` 解析为 `[]`，`#1358` 解析为 1 项、`#2089` 解析为 3 项、`#5572` 解析为 1 项、`#8062` 解析为 2 项。
  - `#4713 RACA_force` 在 `isDevMode=false`（2 项）与 `isDevMode=true`（含 `(dev)RACA_override`）下的显隐门控及 `DismissDialog("override")` 执行链实测。
  - `#2089` 触发 `LPPCheckCanThreatenExcubitor` 对缺席 `#lpp_hesperusExcubitorForce` 的禁用与提示调用安全通过。
  - `#2634`、`#2645`、`#7371`、`#7374`、`#11610`、`#13109`、`#13112` 的 `Highlight` / `SetTextHighlights` 与 `C` 渲染器调用隔离实测，确认只读/修改 `TextPanelAPI.highlightInLastPara` 而绝不触及 `OptionPanelAPI`。
- **8 键隔离正负控（仅位于 TEMP）**：
  - 隔离输出：`TEMP/rc9-review-20-options-84e3ce26/isolated_8_test/isolated_8_candidates.tsv` 与 `rules.csv`（以 `rc9-rules-display-74-merge-3bd28a76` 为只读基底试写 8 格）。
  - 正控：`apply_batch` 精确修改 8 个 `$options` 单元格（12 个 `not_loaded` / 暂挂键与其余 673 个叠加文件无改动）；重放幂等 0 变更；逆向补丁逐字节还原基线；`VerifyRc9DisplayBodyReadback` 原生全表回读通过（10,627 条规则、精确 8 处显示字段变更）；在补丁后产物上复跑 `Verify20OptionsNative` 全项通过。
  - 负控：拦截注释行改译（`#1358`、`#2089`）、漏末尾换行（`#8062`）、保留孤立 `}`（`#13109`、`#13112`）、动作 ID 变更（`#2645`）、无变更空写，以及未声明规则外篡改（`#4713`）共 8 项均按预期拒绝。
- **测试边界**：
  - 所有 JVM 探针使用代理面板（`InteractionDialogAPI` / `TextPanelAPI` / `OptionPanelAPI` / `MemoryAPI`）结合 RC9 真实 `Rules`、`FireAll`/`FireBest`、`SetTextHighlights`/`Highlight`、`DismissDialog` 与渲染器 `C` 执行；未启动完整战役存档、OpenGL 客户端或执行实机点击测试。
  - 本次交付未修改任何仓库正式译文或 live TEMP 指针，8 键候选尚未合批发布，未生成正式 `verified-mapped.json` 写入回执。
