# RC9 `rules.csv` `B5_pending_script_SetTooltip_only_and_HL` 复用与原生验证

本包核实 `%TEMP%/rc9-research-0985-8bd69f7b/report/batch_candidates.json` 中的 `B5_pending_script_SetTooltip_only_and_HL`（共 **47** 个真正未决的 `$script` 词条），基于当前基线 `%TEMP%/rc9-rank-desc-79a4307b/replay/{candidate,audit}` 与盘点 `%TEMP%/starsector-rc9-use-audit-863c4949/data-inventory-checked/data-audit.json` 完成逐项核对：安全复用 **39 项**，留审 **8 项**。

## 核查结果汇总（39 核准复用 / 8 留审 `pending`）

### 核准原样复用（39 项）

- **`script_SetTooltip_only`（35 项）**：`marketAddOptionRepair1`、`marketAddOptionRepair2`、`marketAddOptionRepair3`、`marketOptionRepairAll`、`customsInspectionConvStart`、`ngcPickSecondShip`、`ngcDifficulty`、`lppHesperusShrineOptionCheck`、`LKEbornanewPrepMarinesOff`、`BFFImmBornBuyerOptHubB2`、`BFFImmBornBuyerOptHubC`、`BFFIapStartOptionRaidCheck2`、`BFFIulmusPrestart3`、`BFFIpsRuseNiceAoptCheck`、`dstr_updateCrewOption`、`gaATGluddicScanSupplyCheck`、`gaDataNotEnoughSuppliesForDistraction`、`gaOpPlanetRogueAICanNotRaid`、`LOCRMofferTransportColonyCheck`、`LOCRPofferTransportCheckA`、`LOCRLhubOfferTransportCheckOpt`、`MOTRcrewCheck`、`rdsmNotEnoughSuppliesForDistraction`、`raoAskDiktatMerc3`、`sdtuRamPrepMarinesOff`、`sdtuUmbraImoinuWarning`、`sdtuUmbraAskAgentQM4`、`ttVIPCounterRaiding`、`ttArroyoCounterRaiding`、`pkSentinelHubLeaveCrewCheck`、`PKSentinelOutSequenceIntCrewCheck`、`BarLREend`、`BarLREendPirate`、`BarLREendPather`、`bqfsAskForSuppliesOptAgainCheck2`。
- **`script_SetTooltip_and_Highlights`（4 项）**：`LOCRPraidCheck`、`LOCRLFmissionBringNewsMaybe`、`LOCRLsayLuddicOpt`、`LOCRLsayChurchOpt`。
- 其中 `ttVIPCounterRaiding` 与 `ttArroyoCounterRaiding` 在 RC9 中更新了 `conditions`（如新增 `$id != glamor_rotanev` 与 `$personFaction.id == tritachyon`），脚本 `$script` 及选项关联均与 RC8 一致，`guards.py` 固定该条件迁移见证；其余 37 项 `conditions` 与 RC8 原版完全一致。
- 本包只校验并写入目标规则的 `$script` 字段及非显示控制列（`id`、`trigger`、`conditions`、`notes`），不把同规则 `text` / `options` 或其他 677 个覆盖层文件固化为英文，兼容其他批次先行或后续写入同规则正文/选项。

### 留审 `pending`（8 项，不得写入或写回执）

| 索引 | 规则键 | 分类 | 留审原因 |
| --- | --- | --- | --- |
| `#3342` | `rules.csv#BFFImmBornBuyerOptHubFno$script` | `script_SetTooltip_and_Highlights` | 原版 `SetTooltipHighlights "500,000 credits" "alternate means"` 缺 `optionId` 参数；RC8 旧译改写该缺参高亮并在 `SetTooltip` 插入 `{500,000 星币}`、`{其他凭证}` 花括号（提示框渲染器 `oo0O$1`/`oO0o` 不剥离 `{}`），且 `SetEnabled` (`bffi_mmBornDoBuyer`) 与 `SetTooltip` (`bffi_mmBornBuyerColony`) 目标不一致 |
| `#7375` | `rules.csv#asebScholarshipCredCheck1$script` | `script_SetTooltip_and_Highlights` | 原版 `SetTooltipHighlights "100,000"` 缺 `optionId` 参数且 `SetTooltip` 指向 `bffi_mmBornBuyerColony`（与 `SetEnabled aseb_scholarship100k` 不一致）；RC8 旧译修改缺参 `SetTooltipHighlights` 首参 |
| `#7376` | `rules.csv#asebScholarshipCredCheck2$script` | `script_SetTooltip_and_Highlights` | 同上：原版 `SetTooltipHighlights "200,000 credits"` 缺 `optionId` 且 `SetTooltip` 指向 `bffi_mmBornBuyerColony`（与 `SetEnabled aseb_scholarship200k` 不一致）；RC8 旧译修改缺参首参 |
| `#7377` | `rules.csv#asebScholarshipCredCheck3$script` | `script_SetTooltip_and_Highlights` | 同上：原版 `SetTooltipHighlights "500,000 credits"` 缺 `optionId` 且 `SetTooltip` 指向 `bffi_mmBornBuyerColony`（与 `SetEnabled aseb_scholarship500k` 不一致）；RC8 旧译修改缺参首参 |
| `#8757` | `rules.csv#LOCRMofferTransportCrewCheck$script` | `script_SetTooltip_only` | RC8 旧译 `(需要 136 $player.crewRoomStr)` 颠倒变量与 `136` 语序并漏译 `/`；`SetTooltipHighlights` 按 `$player.crewRoomStr 136` 顺序匹配时，RC9 渲染器先命中末尾变量后跳过 `136`，导致 `136` 漏高亮 |
| `#8945` | `rules.csv#LOCRLjudgeOptionLast$script` | `script_SetTooltip_and_Highlights` | RC8 旧译 `SetTooltip` 含未转义双引号 `"卢德循径派"`，被 RC9 解析器 `rules.A` 拆为 4 参并截断正文为 `"真正的 "`；且高亮词 `"卢德循径派"` 0 命中并偏离标准译名 `"卢德左径"` |
| `#11791` | `rules.csv#lcSacredProtectorsGiveSuppliesFaith$script` | `script_SetTooltip_and_Highlights` | RC8 旧译 `"交出 $SP_supplies 单位的补给。"` 中 `"$SP_supplies 单位"` 后紧接中文 `"的"` 无词界，RC9 高亮渲染器 `oO0o` 判定 0 命中 |
| `#12665` | `rules.csv#bqfsAskForSuppliesOptAgainCheck$script` | `script_SetTooltip_and_Highlights` | RC8 旧译将 `$faction` 置于 `$daysLeft 天` 之前，与 `SetTooltipHighlights("$daysLeft 天", "$faction")` 及颜色顺序相反，RC9 顺序匹配先命中 `"$daysLeft 天"` 后漏高亮 `$faction` |

## 主线程接入守卫入口

- `para_tranz.temporary_scripts.rc9_tooltip_scripts.guards.verify_overlay(stock, overlay, receipts)`
- `para_tranz.temporary_scripts.rc9_tooltip_scripts.guards.verify_audit_overlay(inventory, stock, overlay, receipts)`

## 复跑、审计、原生验证与单测命令

以下命令均只在系统 `TEMP` 下新建尚不存在的输出目录执行，不改动基线、主树、`starsector-core`、旧 TEMP 或活动指针：

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$Core = 'F:/Game/Starsector/0985-RC9/starsector-core'
$Base = Join-Path $env:TEMP 'rc9-rank-desc-79a4307b\replay\candidate'
$Inv = Join-Path $env:TEMP 'starsector-rc9-use-audit-863c4949\data-inventory-checked\data-audit.json'
$Stamp = Get-Date -Format 'yyyyMMdd-HHmmss'

# 1. 可逆、幂等隔离重放（39 项写入 + 8 项留审）
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_tooltip_scripts.replay `
  --base $Base `
  --stock "$Core/data/campaign/rules.csv" `
  --inventory $Inv `
  --output (Join-Path $env:TEMP "rc9-tooltip-scripts-replay-$Stamp")

# 2. 现有全量对账审计
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.audit_rc9_data_dispositions `
  --inventory $Inv `
  --layer (Join-Path $env:TEMP "rc9-tooltip-scripts-replay-$Stamp\candidate") `
  --stock "$Core/data/campaign/rules.csv" `
  --output (Join-Path $env:TEMP "rc9-tooltip-scripts-audit-$Stamp")

# 3. RC9 原生加载、表达式解析、oO0o 高亮命中及派发正负控
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_tooltip_scripts.native `
  --base $Base `
  --candidate (Join-Path $env:TEMP "rc9-tooltip-scripts-replay-$Stamp\candidate") `
  --stock "$Core/data/campaign/rules.csv" `
  --output (Join-Path $env:TEMP "rc9-tooltip-scripts-native-$Stamp")

# 4. 隔离单元测试
uv run --project para_tranz --locked python -X utf8 -m unittest para_tranz.temporary_scripts.rc9_tooltip_scripts.test_tooltip_scripts -v
```
