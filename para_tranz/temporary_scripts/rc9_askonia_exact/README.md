# RC9 `askoniaCrisis2.csv` 109 条 Tier1 精确同源与 8 条同源脚本核审包

此处仅列专项初审。最终处置与交付使用[独立表合流入口](../rc9_askonia_new_terms/README.md#完整交付入口)，另核实已在主表验证的同源旧译。

本包专查 RC9 `data/campaign/rules/askoniaCrisis2.csv`（参照 `checklists/reusable_items.json`）中的 **109** 条 Tier1 精确同源项（101 `$options` + 8 `$text`）与 **8** 条同源 `$script` 项（合计 **117** 项），显式排除 **633** 条 Tier2 导航标签（`exclude_reusable_tier2`）与 **33** 条局部复用项（`partial_in_exported_mixed`）。

对这 117 项逐一核查 RC8 现行 ParaTranz 审核状态（`para_tranz/output/data/campaign/rules.json` 与 `original/`、`localization/` 严格一致）、全量来源分歧、RC9 上下文及控制参数后，在新建 `TEMP` 目录输出可合并清单、留审清单，并完成隔离回写与 RC9 原生引擎联合回读验证。

## 核查结果汇总（合计 117 项）

| 分类 | 数量 | 处置 | 细项说明 |
| --- | ---: | --- | --- |
| 可合并清单（已审唯一） | **89** | 隔离回写通过 | `87` 条 `$options` + `2` 条 `$script`（均具备 RC8 `stage: 5` 唯一已审旧译且上下文/控制匹配） |
| 留审清单（歧义或未审） | **28** | 保持 RC9 原文 | `14` 条 `$options` + `8` 条 `$text` + `6` 条 `$script`（`stage: 5` 译文冲突 1 项；`stage: 1` 未审 27 项） |
| 排除范围（不纳入本批） | **666** | 本次不处理 | `633` 条 Tier2 单一导航标签 + `33` 条导出混合格局部复用 |

### 可合并清单明细（89 项）

| 目标模式 | 字段 | 数量 | 规范 RC8 来源键（`stage: 5`） | 候选旧译 | 上下文与控制核实 |
| --- | --- | ---: | --- | --- | --- |
| `cutCommLink:Cut the comm link` | `options` | 54 | `rules.csv#GAFCFikenhildSiyavongWrapUp2$options` | `cutCommLink:切断通讯链接` | 195 个 `stage: 5` 来源零冲突；`cutCommLink` 由主表 `convEnd` / `contactConvEnd` 处理 |
| `\ncutCommLink:Cut the comm link` | `options` | 6 | `rules.csv#GAFCFikenhildSiyavongWrapUp2$options` | `\ncutCommLink:切断通讯链接` | 保留前导 `\n` 满足 `CsvFile` 行数校验，原生 `RuleAPI.getOptions()` 解析为单选项 `cutCommLink` |
| `defaultLeave:Leave` | `options` | 8 | `rules.csv#AbyssalLightLeave$options` | `defaultLeave:离开` | 67 个 `stage: 5` 来源零冲突；由主表 `defaultLeave` 处理 |
| `cutCommLinkNoText:Cut the comms` | `options` | 8 | `rules.csv#PLArmadaThisIsPiracy2d$options` | `cutCommLinkNoText:切断通讯` | 4 个 `stage: 5` 来源零冲突；由主表 `convEndNoText` 处理 |
| `cutCommLink:Close comms` | `options` | 5 | `rules.csv#gaKAArroyoGreetingIgnoreCall$options` | `cutCommLink:关闭通讯` | `stage: 5` 唯一来源；对应通信结束出口 |
| `cutCommLink:Cut the link` | `options` | 4 | `rules.csv#TTmarketWeirdModsOutro2a$options` | `cutCommLink:切断通讯链接` | 6 个 `stage: 5` 来源零冲突 |
| `mktRaidNonMarket:Continue` | `options` | 1 | `rules.csv#BFFIpartyBeginRaid$options` | `mktRaidNonMarket:继续` | 11 个 `stage: 5` 来源零冲突；对应 `SD7SqarasRaidStart` 突袭准备入口 |
| `cutCommLinkNoText:Continue` | `options` | 1 | `rules.csv#GAKAGargoyleGreeting_GET_HACK_HARDWARE$options` | `cutCommLinkNoText:继续` | 122 个 `stage: 5` 来源零冲突；对应 `SDSEtalkSiyavongFakeCommsOut` |
| `AddBarEvent iscare_barEvent "Talk to the distinguished academician" ... highlight` | `script` | 2 | `rules.csv#goToTheGABarEventOption$script` | `AddBarEvent iscare_barEvent "和院士对话" "几位看起来十分成功的舰船军官正倾听着一位穿着制服的著名院士讲话。" highlight` | 保留 RC9 事件 ID `iscare_barEvent`（来源为 `goToGA_barEvent`）及 `highlight`；对应 `IscareBarEventNotMetNortia` 与 `IscareBarEventNotMet`，人物与身份无冲突 |

### 留审清单明细（28 项）

| 留审原因 | 字段 | 数量 | 目标键示例与说明 |
| --- | --- | ---: | --- |
| `stage5_translation_conflict` | `options` | 1 | `SD7SaskNomiosBarCyd4$options`（`backToBar:Return to the bar`）：RC8 `stage: 5` 存在 `回到酒吧`（`goToGA_barEvent4`，1 处）与 `返回酒吧`（`gaFCAskAroundFikenhildBar5` 等 4 处）冲突 |
| `rc8_unreviewed_stage1_only` | `options` | 13 | `cutCommLink:Cut the comms` 10 项（仅 `GAPZArroyoKelise3$options`，`stage: 1`）；`cutCommLink:"Burn bright."` 3 项（仅 `sdtuMercGreetingGotDebrisHeg2/2b$options`，`stage: 1`，且星域内另有 `祝航行无阻` 等译法） |
| `rc8_unreviewed_stage1_context_ambiguity` | `text` | 1 | `SDRrao2BriefingHyderDeal4b$text`（`"No."`）：唯一来源 `LKEvirensRaidToBusiness$text` 为 `stage: 1`（`"不。"`），且 RC9 上文为否定猜测 `"I'm guessing it isn't as easy as..."`，直译 `"不。"` 存在语境歧义 |
| `rc8_unreviewed_stage1_only` | `text` | 4 | `SD7SfortunaSiyavong3$text`、`SD7SfortunaAndradaSelf2a$text`（`She nods.` -> `imoinuUmbraGoBackB$text`，`stage: 1`）；`SDRReynardGreetingRealOverride$text`、`SDSEReynardGreetingRealOverride$text`（-> `RHannanGreetingRealGAFCnope$text`，`stage: 1`） |
| `rc8_unreviewed_stage1_paired_highlight` | `text` + `script` | 6 | `SDRraoMessage`、`SDRfortunaMessage`、`SDRreynardMessage` 的 `$text` 与 `$script`（`Highlight "message for you"`）：RC8 来源 `gaDHOhookStart` / `gaDHOhookStartDev` 均为 `stage: 1`，且 `$text` 含 `{一条给您的讯息}` 高亮定界符与 `$script` 强耦合 |
| `rc8_unreviewed_stage1_only` | `script` | 3 | `SD7SPLdecryptionSel2a$script`、`SD7SdecryptionPLreynard2$script`、`SD7SdecryptionPLhorus3$script`：RC8 来源 `gaFCFikenhild*` 均为 `stage: 1`，且 RC9 原格带多条控制指令 |

## 模块结构

- `audit.py`：全量 RC8 `stage: 5` / `stage: 1` 来源索引、117 项核查与可合并/留审切分（支持与 `reusable_items.json` 严格比对）。
- `replay.py`：在新建 `TEMP` 目录输出 `checklists/{mergeable_manifest,hold_manifest}.{json,tsv}`、`checklists/summary.json`、`para_tranz/data/campaign/rules/askoniaCrisis2.json`，并在 `overlay/` 执行 `CsvFile` 隔离回写、89 格精确差分校验、幂等校验与逆向恢复校验。
- `VerifyAskoniaExactNative.java` 与 `native.py`：调用 RC9 随附 JRE 与核心 Jar，验证 `settings.json` 注册表、`LoadingUtils`/`G` CSV 精确 89 格差分、联合装载 `rules.csv`（10,627 条）+ 隔离 `askoniaCrisis2.csv`（5,514 条）= 16,141 条零碰撞，以及 `RuleAPI` / `Rules.getBestMatching` 正负控探针。
- `test_batch.py`：隔离单元测试与本地 RC9 集成测试。

## 复跑命令

在仓库根目录运行（`$Out` 须为系统 `TEMP` 下尚不存在的新目录）：

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$Out = Join-Path $env:TEMP ('rc9-askonia-exact-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_askonia_exact.native `
  --stock 'F:\Game\Starsector\0985-RC9\starsector-core\data\campaign\rules\askoniaCrisis2.csv' `
  --output $Out
```

仅运行隔离清单导出与回写验证（无需 JRE）：

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$Out = Join-Path $env:TEMP ('rc9-askonia-replay-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_askonia_exact.replay `
  --stock 'F:\Game\Starsector\0985-RC9\starsector-core\data\campaign\rules\askoniaCrisis2.csv' `
  --output $Out
```

运行单元测试与集成测试：

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
uv run --project para_tranz --locked python -X utf8 -m unittest -v para_tranz.temporary_scripts.rc9_askonia_exact.test_batch
```
