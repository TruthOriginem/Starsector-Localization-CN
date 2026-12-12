# RC9 Imoinu 对话簇新增可见字段排查与 stage:0 导出

本工具从 RC9 原版 `starsector-core`、RC8 `original/` 与 `localization/`、`para_tranz/output/` 及现行或后继 DATA 基线／审计目录出发，动态校验 `# # Umbra - Imoinu Kato`（`ImoinuUmbraGreeting..imoinuUmbraOfferHelpAllDone3b`）簇内 114 个新增或旧控制改显候选字段，为 57 个确认新增可见或由纯控制改显的字段生成独立的 `stage: 0` 空译草稿（与 `export_rc9_new_rule_terms.py` 键及上下文约定兼容，可去重合并），另单列 11 个可复用 RC8 旧译字段。不改动仓库正式资源、旧 TEMP 目录或平台数据。

[合并导出入口](../export_rc9_rule_draft.py)另核验 `#11252、#11317、#11362、#11370、#11371` 五格同键改源，连同本包共 62 格。`#11362` 的正文与 `Highlight "month"` 脚本需一起审核。已复用且回执与旧译相符的字段不会在复用候选中重复出现。

[原生问候验证](VerifyImoinuGreeting.java)与 `rc9_addtextsmall_batch8/VerifyScript5Batch8Native.java` 一起编译，依次传入 RC9 原版规则、候选规则与新的临时目录。两表各测试 128 组标志，含未设置返回标志的对照；并列时不指定唯一胜者。此检查验证问候桶评分，未运行完整存档剧情。

## 簇内候选字段分类汇总（合计 114 个字段）

| 分类 | 数量 | 处置方式 | 说明 |
| --- | ---: | --- | --- |
| 新增可见待译（全新规则） | 54 | 生成 `stage: 0` 空译 | 28 `text`、15 `options`、11 `script`（含 `SetTooltip`、`AddTextSmall`、`Highlight`、`SDR_CMD addSDInsurgentActivity`） |
| RC8 `stage:5` 控制改显 | 3 | 生成 `stage: 0` 空译 | `imoinuUmbraOfferHelpTooSoon$script`、`imoinuUmbraOfferHelpSupplies$script`、`imoinuUmbraOfferHelpWeapons$script` |
| 可复用 RC8 旧译 | 11 | 单列清单不导出 | 全文或全行选项标签与 RC8 既有词条完全同源 |
| 遮蔽不可达问候 | 4 | 排除并留审 | `ImoinuUmbraGreeting` 先置 `$contact_printedFirstReturnGreeting = true 0`，`score:1` 恒低于 `Again(2)` 与 `PostSDR(10)` |
| 开发者测试入口 | 5 | 排除不导出 | `DEVimoinu*` 仅 `$global.isDevMode` 触发（另有 3 个纯控制脚本计入控制项） |
| 纯控制与非显示脚本 | 35 | 排除不导出 | 32 个非 DEV 控制脚本与 3 个 DEV 控制脚本，无任何玩家可见显示指令 |
| 已在 `verified-mapped` 收录 | 2 | 去重不导出 | `ImoinuGreetDefaultAgain$text`、`ImoinuGreetDefaultAgainNice$text` |

簇外关联线索（4 条规则，未纳入本包导出）：

| 规则 ID | 所属位置 | 判定说明 |
| --- | --- | --- |
| `sdtuUmbraImoinuCheck` | SDTU 支线 | `PopulateOptions` 纯控制路由，无显示字段 |
| `umbraWarbossHelpFight1b` | `# # Umbra ANTIs and Pirates` | Umbra 海盗头目对话，非 Imoinu 本人对话 |
| `greetingsPirateAskoniaARC` | `# ARC-aligned pirate fleet lines` | Askonia 海盗舰队 `OpenCommLink` 招呼，宜归舰队问候批处理 |
| `greetingsPirateAskoniaARC2` | `# ARC-aligned pirate fleet lines` | Askonia 海盗舰队断联应答与 `AddTextSmall`，同上 |
| `#ImoinuUmbraGoOptB` | 簇内注释行 | `#` 注释未加载规则（`TODO`），已校验未进入有效规则表 |

## 可复用 RC8 旧译清单（11 条，供主线程复核处置）

| 目标词条键 | 原文要点 | RC8 同源键 | 既有 RC8 译文 |
| --- | --- | --- | --- |
| `rules.csv#ImoinuKantoUmbraSaluteLiarB$text` | `"A pathetic attempt to ingratiate yourself..."` | `rules.csv#ImoinuKantoUmbraSaluteLiar$text` | `"在搞砸了之后..."`（同源全文） |
| `rules.csv#ImoinuKantoUmbraSaluteLiarB$options` | `imoinuKato_sayMother` / `sayMotherB` | `rules.csv#ImoinuKantoUmbraSaluteLiar$options` | 两行选项 ID 与译文完全同源 |
| `rules.csv#imoinuARCofferBack$options` | `imoinuUmbra_offerHelpDoneCheck:"Maybe another time."` | `rules.csv#imoinuUmbraOfferHelp$options#imoinuUmbra_offerHelpBack` | `"算了，下次吧。"`（仅动作 ID 变更） |
| `rules.csv#imoinuUmbraOfferHelpDoneCheckA$text` | `She nods.` | `rules.csv#imoinuUmbraGoBackB$text` | `她点了点头。` |
| `rules.csv#imoinuUmbraOfferHelpDoneCheckC$text` | `She nods.` | `rules.csv#imoinuUmbraGoBackB$text` | `她点了点头。` |
| `rules.csv#imoinuUmbraOfferHelpDoneCheckB$options` | `imoinuUmbra_offerHelpDoneCheck2:Continue` | `rules.csv#ImoinuUmbraMacarioHubSelA$options#imoinuUmbra_sayAndrada4b` | `继续` |
| `rules.csv#imoinuUmbraOfferHelpDoneCheckD$options` | `imoinuUmbra_offerHelpDoneCheck2:Continue` | `rules.csv#ImoinuUmbraMacarioHubSelA$options#imoinuUmbra_sayAndrada4b` | `继续` |
| `rules.csv#ImoinuUmbraOfferHelpDoneCheck2$options` | `imoinuUmbra_offerHelpDone2:Continue` | `rules.csv#ImoinuUmbraMacarioHubSelA$options#imoinuUmbra_sayAndrada4b` | `继续` |
| `rules.csv#ImoinuUmbOfferHelpDoneCheck2during$options` | `imoinuUmbra_offerHelpDone2:Continue` | `rules.csv#ImoinuUmbraMacarioHubSelA$options#imoinuUmbra_sayAndrada4b` | `继续` |
| `rules.csv#imoinuUmbraOfferHelpAllDone3a$options` | `cutCommLink:Cut the comm link` | `rules.csv#convOptionLeave$options#cutCommLink` | `切断通讯链接` |
| `rules.csv#imoinuUmbraOfferHelpAllDone3b$options` | `cutCommLink:Cut the comm link` | `rules.csv#convOptionLeave$options#cutCommLink` | `切断通讯链接` |

## 留审线索

1. **`ImoinuGreetPostSDRhappy` 与 `ImoinuGreetPostSDRblowup` 被遮蔽**：两规则均仅 1 条条件且无 `score:` 加权（总分 1），在 `ImoinuUmbraGreeting` 触发后恒被 `ImoinuGreetDefaultAgain`（`score:2`）与 `ImoinuGreetPostSDR`（`score:10`）遮蔽，若上游后续热修补高分，须再纳译。
2. **`ImoinuKatoUmbraAskWhat2liar` 的条件来源**：读取 `$liedAboutSDTUagent`；原版仅 `sdtuUmbraTrickVIPwarned2` 写入该局部标记，而 `sdtuUmbraImoinuWarningHerself` 会在相关条件下禁用 `sdtu_umbraTrickVIP`。该规则虽在 RC9 正常加载并参与 `DialogOptionSelected` 评分，实际触发条件存在上游脚本接线瑕疵。
3. **原版引号与拼写瑕疵**：`ImoinuGreetPostSDR$text` 首段缺结尾引号，`ImoinuUmbraOfferHelpDoneCheck2$text` 与 `ImoinuUmbOfferHelpDoneCheck2during$text` 第 3 段缺前引号且含 `tyrrany`，`imoinuARCofferWeaponsDone$script` 含 `armamements`；草稿保留原版字符并在 `context` 提示译者按正常引语与拼写翻译。
4. **`imoinuUmbraOfferHelpDoneCheckD$script` 上游命令名**：写入 `SDR_CMD updateARCeffect`（少尾字母 `s`），因属纯控制脚本未导出；与 `ARCduringStandoffUnrest$script` 的有效 `SDR_CMD addSDInsurgentActivity 1 "ARC insurgent activity"` 区分。
5. **RC8 控制脚本耦合**：`imoinuUmbraOfferHelpTooSoon$script`（`Highlight "month"`）与 `imoinuUmbraOfferHelpTooSoonSDR$script`（`Highlight "two days"`）须与同规则 `$text` 的时间译词保持一致；`imoinuUmbraOfferHelpSupplies$script` 与 `imoinuUmbraOfferHelpWeapons$script` 在 `para_tranz/output` 原为 `stage: 5` 控制脚本，RC9 新增 `AddTextSmall` 后一并导出待译。

## 复跑与单测命令

从仓库根目录运行（输出目录必须位于系统 `TEMP` 下且尚不存在）：

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$Out = Join-Path $env:TEMP ('rc9-imoinu-new-terms-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_imoinu_new_terms.export `
  --core 'F:/Game/Starsector/0985-RC9/starsector-core' `
  --candidate "$env:TEMP/rc9-rank-desc-79a4307b/replay/candidate" `
  --audit "$env:TEMP/rc9-rank-desc-79a4307b/replay/audit" `
  --output $Out
```

运行隔离单元测试：

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
uv run --project para_tranz --locked python -X utf8 -m unittest -v para_tranz.temporary_scripts.rc9_imoinu_new_terms.test_export
```
