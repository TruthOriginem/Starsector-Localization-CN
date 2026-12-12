# RC9 Imoinu 对话簇同源旧译扩展（10 格适用，1 格留审）

本包核实 `TEMP/rc9-imoinu-verify-924b4166/reusable_legacy_terms.json` 所列 11 格 Imoinu 对话簇候选，按 `audit_rc9_data_dispositions.EXTENDED` 一源多目标机制仅复用已核实适用项（10 格），并将不适用项保留英文供主线程另行送审。

## 逐项核实结论

### 适用复用（10 格，归属 5 个已持回执的 RC8 源键）

| 目标词条键 | 字段 | RC9 实际选项 / 正文 | 核实依据与旧译来源 |
| --- | --- | --- | --- |
| `rules.csv#ImoinuKantoUmbraSaluteLiarB$text` | `text` | `"A pathetic attempt..."` | 逐字同 RC8 `rules.csv#ImoinuKantoUmbraSaluteLiar$text`（`#11309`）；`$liedAboutSDTUagent` 分支 score 2 高于 `Salute1`（score 1） |
| `rules.csv#ImoinuKantoUmbraSaluteLiarB$options` | `options` | `imoinuKato_sayMother` / `imoinuKato_sayMotherB` | 两行选项 ID、顺序与标签逐字同 `rules.csv#ImoinuKantoUmbraSaluteLiar$options`（`#11310`），下游消费者完整且无重复选项 |
| `rules.csv#imoinuUmbraOfferHelpDoneCheckA$text` | `text` | `She nods.` -> `她点了点头。` | 逐字同 RC8 `rules.csv#imoinuUmbraGoBackB$text`（`#11357`），未捐齐且非对峙期返回 |
| `rules.csv#imoinuUmbraOfferHelpDoneCheckC$text` | `text` | `She nods.` -> `她点了点头。` | 逐字同 `rules.csv#imoinuUmbraGoBackB$text`（`#11357`），未捐齐且 `$global.askoniaStandoff` 期执行 `SDR_CMD updateARCeffects` 后返回 |
| `rules.csv#imoinuUmbraOfferHelpDoneCheckB$options` | `options` | `imoinuUmbra_offerHelpDoneCheck2:Continue` -> `:继续` | 复用 `rules.csv#ImoinuUmbraMacarioHubSelA$options`（`#11270`）单行 `Continue -> 继续`；保留目标动作 ID 并锚定 `DoneCheck2/2during` |
| `rules.csv#imoinuUmbraOfferHelpDoneCheckD$options` | `options` | `imoinuUmbra_offerHelpDoneCheck2:Continue` -> `:继续` | 同上（`#11270`）；脚本 `SDR_CMD updateARCeffect` 原样保留，选项先于脚本压入且无重复选项 |
| `rules.csv#ImoinuUmbraOfferHelpDoneCheck2$options` | `options` | `imoinuUmbra_offerHelpDone2:Continue` -> `:继续` | 同上（`#11270`）；保留目标动作 ID 并锚定 `AllDone2/2during` |
| `rules.csv#ImoinuUmbOfferHelpDoneCheck2during$options` | `options` | `imoinuUmbra_offerHelpDone2:Continue` -> `:继续` | 同上（`#11270`）；邻接未译正文保持 RC9 原文 |
| `rules.csv#imoinuUmbraOfferHelpAllDone3a$options` | `options` | `cutCommLink:Cut the comm link` -> `cutCommLink:切断通讯链接` | 原清单暂指 `convOptionLeave$options`（含 `100:` 优先级且属 `PopulateOptions` + `SetShortcut`）；改锚至同簇 `rules.csv#sdtuUmbraImoinu3b$options`（`#10842`），逐字节同源、同为 `DialogOptionSelected` 且不触发 `PopulateOptions` 重入 |
| `rules.csv#imoinuUmbraOfferHelpAllDone3b$options` | `options` | `cutCommLink:Cut the comm link` -> `cutCommLink:切断通讯链接` | 同上（`#10842`） |

### 不适用复用（1 格，保留英文交主线程另送审）

| 目标词条键 | 暂指源键 | 不适用原因 |
| --- | --- | --- |
| `rules.csv#imoinuARCofferBack$options` | `rules.csv#imoinuUmbraOfferHelp$options#imoinuUmbra_offerHelpBack` | 1. `imoinuUmbraOfferHelp$options`（`#11365`）在 RC9 已清空（`changed_source`）且未持 `verified_write` 回执（`pending`），`reconcile()` 禁止无回执源键入 `EXTENDED`；2. RC8 为 4 行菜单且动作为 `imoinuUmbra_offerHelpBack`，RC9 为单行 `ImoinuKatoOfferCheck` 且动作改为 `imoinuUmbra_offerHelpDoneCheck`（转向 `DoneCheckA/B/C/D`）；3. RC8 持回执规则中无单行 `"Maybe another time."` 同源词条 |

## 共享审计并入指引

主线程合入共享审计时，仅需在 `para_tranz/temporary_scripts/audit_rc9_data_dispositions.py`：
1. 引入 `from para_tranz.temporary_scripts.rc9_imoinu_extensions import guards as imoinu_extensions`；
2. 将 `**imoinu_extensions.EXTENDED` 并入 `EXTENDED` 映射；
3. 在 `main()` 中调用 `imoinu_extensions.verify_overlay(inventory, stock, overlay, receipts)`。

## 隔离重放、审计、原生验证与单测命令

以下输出目录均须为系统 `TEMP` 下尚不存在的新目录，不修改主树、旧 TEMP、live 指针或游戏目录：

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$Base = "$env:TEMP\rc9-rank-desc-79a4307b\replay\candidate"
$Stock = "F:/Game/Starsector/0985-RC9/starsector-core/data/campaign/rules.csv"
$Inv = "$env:TEMP\starsector-rc9-use-audit-863c4949\data-inventory-checked\data-audit.json"
$Tag = [guid]::NewGuid().ToString('N').Substring(0, 8)
$ReplayOut = "$env:TEMP\rc9-imoinu-ext-replay-$Tag"
$AuditOut = "$env:TEMP\rc9-imoinu-ext-audit-$Tag"
$NativeOut = "$env:TEMP\rc9-imoinu-ext-native-$Tag"

# 1. 隔离单元测试（不依赖游戏文件或 TEMP 基线）
uv run --project para_tranz --locked python -X utf8 -m unittest -v para_tranz.temporary_scripts.rc9_imoinu_extensions.test_extensions

# 2. 隔离重放（含幂等性与逐字节逆向还原校验）
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_imoinu_extensions.replay `
  --base $Base --stock $Stock --inventory $Inv --output $ReplayOut

# 3. 隔离全量对账审计（含全部既有审计钩子与 Imoinu 扩展守卫）
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_imoinu_extensions.audit `
  --inventory $Inv --layer "$ReplayOut\candidate" --stock $Stock --output $AuditOut

# 4. 原生加载回读与正负控真实派发（可选加 --formal 指向已审查四 Jar 目录）
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_imoinu_extensions.native `
  --base $Base --candidate "$ReplayOut\candidate" --stock $Stock --output $NativeOut
```
