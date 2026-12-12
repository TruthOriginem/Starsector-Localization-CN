# RC9 `rules.csv` `AddRaidObjective` 与混合脚本 19 项核验与隔离试写

本包独立核验 `%TEMP%/rc9-research-0985-8bd69f7b/report/pending_1289_classified.tsv` 中的 `script_AddRaidObjective_only`（13 项）与 `script_mixed_AddRaidObjective+SetStoryOption`（6 项），共 **19** 格待决 `$script` 词条；以 `b10` 后继层 `%TEMP%/rc9-text64-bc301a0b/b10/{candidate,audit}` 为基底交叉核对，确认该基底 19 项均处于 `pending`（`review_rule_action_or_markup`），未写任何回执。

实际派发路径、变量语义、原生 AST 和既有正文守卫均须通过。14 格原样复用，5 格保持英文并纳入同源复审空译。

## 1. 核准原样复用（14 项，`verified_write`）

| 索引 | 规则键 | 子类 | 变量 | 核查要点 |
| ---: | --- | --- | --- | --- |
| `2866` | `rules.csv#lkeVirensRaidStart$script` | `AddRaidObjective_only` | 无 | `lkeRaidVirens` -> `LKEVirensRaidFinishedA/B` 链路完整；同行 `text`/`options` 已核销，`劫掠 Virens 的左径据点` 准确 |
| `3670` | `rules.csv#BFFIpartyBeginRaid$script` | `AddRaidObjective_only` | 无 | `BFFImpRaid1/2` 主动派发，`从 Menes 的庄园中获取圣物` 与同任务译名一致 |
| `4150` | `rules.csv#BFFIpatherStationRaidStart$script` | `AddRaidObjective_only` | 无 | `BFFIaddStationRaidOption` -> `BFFIpatherStationRaidOutro1/2` 完整；`数据存储单元` / `纳米锻炉` 与正文一致 |
| `4153` | `rules.csv#BFFIpatherStationRaidStartNoBorn$script` | `AddRaidObjective_only` | 无 | 同 `#4150`，对应 `$global.bornanewWasShotBySedge` 分支 |
| `7054` | `rules.csv#gaATGkantasDenRaidStart$script` | `AddRaidObjective_only` | 无 | `gaATGraidKantasDenOptionA` -> `GAATGkantaRaidFinishedA/B` 完整，`从 Kanta 之巢营救 Elissa Zal` 一致 |
| `7083` | `rules.csv#gaATGcottonRaidStart$script` | `AddRaidObjective_only` | 无 | `gaATGraidCottonOption` -> `GAATGcottonRaidFinishedA/B` 完整，`从 Epiphany 营救克隆人 Loke` 一致 |
| `7433` | `rules.csv#gaDataDecivInteractionRaidOptions$script` | `mixed` | `$gaData_target` | `GADataRaidBegin` 派发，`$gaData_target` 与剧情点日志（`gaData_getAvoidCombat`）语义均准确 |
| `8662` | `rules.csv#extrOpenMarket1$script` | `AddRaidObjective_only` | `$extr_danger` | `COLONY` 分支，`$extr_danger` 作为非显示第 3 参原样保留，`执行解救行动` 准确 |
| `8663` | `rules.csv#extrOpenMarket2$script` | `AddRaidObjective_only` | `$extr_danger` | `PIRATE_BASE` 分支；RC9 原文 `"Perform extraction operation"$extr_danger` 无空格，原生 `Misc.tokenize` 仍等价拆分为 6 个 AST Token |
| `8664` | `rules.csv#extrOpenMarket3$script` | `AddRaidObjective_only` | `$extr_danger` | `LUDDIC_PATH_BASE` 分支，`$extr_danger` 保留，`执行解救行动` 准确 |
| `8859` | `rules.csv#LOCRPraidStart$script` | `AddRaidObjective_only` | 无 | `LOCRPofferToPrison2` -> `LOCRPraidFinishedA/B` 完整，`抓捕受困的海盗` 准确 |
| `9175` | `rules.csv#rsomRaidOptions$script` | `mixed` | 无 | `rsomPlanetInteraction` 派发，突袭目标与剧情点日志均忠实，`rsom_getAvoidCombat` 宿主与目标均在位 |
| `9322` | `rules.csv#jabrOpenMarket1$script` | `AddRaidObjective_only` | `$jabr_danger` | `OpenInteractionDialog` -> `JABRRaidFinished` 完整，`$jabr_danger` 保留，`实施越狱行动` 准确 |
| `10830` | `rules.csv#sdtuUmbraRaidStart$script` | `AddRaidObjective_only` | 无 | 双面特工目标名称与旧译一致；`#10831` 正文漏译 ANTI，仍独立留审 |

守卫仅校验目标 `$script` 与控制字段（`id`、`trigger`、`conditions`、`notes`），不锁定同行 `$text` 与 `$options`，兼容并发或后续正文/选项批次。

## 2. 留审明细（5 项，保持 `pending`）

以下 5 项在隔离重放产出目录另生成 `stage0-retranslation.json`（`stage: 0`、`translation: ""`），并在 `manifest.json` 的 `retranslation_stage0` 段完整登记：

| 索引 | 规则键 | 问题命令 | 留审与重译理由 |
| ---: | --- | --- | --- |
| `7861` | `rules.csv#GABAPatherMainOptions$script` | `SetStoryOption gaBA_bluffPather` | 下游 `gaBAPatherBluff` 实际为假扮同行者温暖安抚/蒙骗左径分子，并非「恐吓」；旧译「恐吓左径分子来以更低的价格获得 $gaBA_aOrAnItem 」语义误译且含「来以」语法冗余及尾部空格 |
| `7888` | `rules.csv#GABAPirateMainOptions$script` | `SetStoryOption gaBA_bluffPirate` | 下游 `gaBAPirateBluff` 实际为顺着玩笑捧杀吹捧海盗，并非「恐吓」；旧译「恐吓海盗**为以**更低的价格获得 $gaBA_aOrAnItem 」含明显错字「为以」、语义误译与尾部空格 |
| `7997` | `rules.csv#GARRPirateMainOptions$script` | `SetStoryOption gaRR_bluffPirate` | 下游 `gaRRPirateBluff` 为捧杀欺瞒海盗绑匪，非「恐吓」；漏译 `kidnapper`（绑匪）；且同一规则第 2 行将 `researcher` 译作「研究人员」、第 11 行译作「学者」，术语不统一 |
| `8513` | `rules.csv#dcomOpenMarket$script` | `AddRaidObjective` | 原文 `"Raid designated warehouse"` 指竞争对手的「指定仓库」（`DisruptCompetitorMission` 与 `dcomOfferTextContact/Bar2` 均译作「仓库」），旧译 `"劫掠指定位置"` 将具体目标 `warehouse` 误泛化为「位置」 |
| `9145` | `rules.csv#rdsmDecivInteractionRaidOptions$script` | `SetStoryOption rdsm_getAvoidCombat` | 原文 `"Created a distraction to swap the datacore without bloodshed"` 核心动作为「掉包/替换数据核心」，旧译 `"分散敌方注意力，以不流血的方式获取数据"` 照搬 `gaData` 译文而丢失「掉包/替换数据核心」语义 |

### 控制错绑 / 不可达单列（0 项）

- `control_misbound_or_unreachable`: `[]`（0 项）。19 项本身均在 RC9 主动派发路径内可达，无整行注释或死选项错绑。
- 邻接原版附注（不阻塞目标 19 项执行）：`rsomPrintHostilesText` 误写 `SetEnabled rsom_get false`（应为 `rsom_getAvoidCombat`）；`BFFIpartyBeginRaid` 所设 `$raidGoBackTrigger = BFFIapRaidBackHub` / `$raidContinueTrigger = BFFIattendPartyRaidFinishedB` 及 `BFFIattendPartyRaidFinishedA` 所设 `$option = bffi_mpRaidOutro1` 无同名规则，实际由 `RemoveOption mktRaidGoBack` / `BFFIraidGoBackOverride` 与 `BFFIapRaidOutro1`（`$option == mktRaidResult`）承接。

## 3. 全量审计接入接口

- `para_tranz.temporary_scripts.rc9_raid_objective_scripts.guards.verify_overlay(stock, overlay, receipts)`
- `para_tranz.temporary_scripts.rc9_raid_objective_scripts.guards.verify_audit_overlay(inventory, stock, overlay, receipts)`

## 4. 复跑、审计、原生验证与单测命令

以下 `$OutRoot` 必须为系统 `TEMP` 下尚不存在的新建目录，不改动既有 TEMP、live 指针、共享脚本、正式资源或游戏目录：

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$Core = 'F:/Game/Starsector/0985-RC9/starsector-core'
$Base = Join-Path $env:TEMP 'rc9-text64-bc301a0b\b10\candidate'
$UseRoot = (Get-Content -Encoding utf8 (Join-Path $env:TEMP 'starsector-rc9-current-use-audit.txt')).Trim()
$Inv = Join-Path $UseRoot 'data-inventory-checked\data-audit.json'
$Stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$OutRoot = Join-Path $env:TEMP "rc9-raid-objective-verify-$Stamp"
New-Item -ItemType Directory -Path $OutRoot | Out-Null

# 1. 可逆幂等隔离重放（14 写 + 5 留审 + stage0-retranslation.json）
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_raid_objective_scripts.replay `
  --base $Base --stock "$Core/data/campaign/rules.csv" --inventory $Inv --output (Join-Path $OutRoot 'replay')

# 2. 全量对账审计（verified_write: +14; pending: -14）
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.audit_rc9_data_dispositions `
  --inventory $Inv --layer (Join-Path $OutRoot 'replay\candidate') --stock "$Core/data/campaign/rules.csv" --output (Join-Path $OutRoot 'audit')

# 3. RC9 原生加载、AST 签名与 AddRaidObjective/SetStoryOption 正负控
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_raid_objective_scripts.native `
  --base $Base --candidate (Join-Path $OutRoot 'replay\candidate') --stock "$Core/data/campaign/rules.csv" --output (Join-Path $OutRoot 'native')

# 4. 隔离单元测试与静态检查
uv run --project para_tranz --locked python -X utf8 -m unittest para_tranz.temporary_scripts.rc9_raid_objective_scripts.test_batch -v
uv run --project para_tranz --locked ruff check para_tranz/temporary_scripts/rc9_raid_objective_scripts
uv run --project para_tranz --locked ruff format --check para_tranz/temporary_scripts/rc9_raid_objective_scripts
uv run --project para_tranz --locked ty check para_tranz/temporary_scripts/rc9_raid_objective_scripts
```
