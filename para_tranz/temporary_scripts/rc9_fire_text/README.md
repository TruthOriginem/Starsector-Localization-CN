# RC9 `rules.csv` `B10_pending_text_firebest_fireall` 复用与原生验证

本包复核 `%TEMP%/rc9-research-0985-8bd69f7b/report/batch_candidates.json` 中的 `B10_pending_text_firebest_fireall`（共 **17** 格待决 `$text` 词条），以 `dfbe82b6` 后的隔离层 `%TEMP%/rc9-display110-2783ce3e/tooltip_scripts/{candidate,audit}` 为基底，只读引用当前 `USE` 盘点与 `FORMAL` 指针完成逐项核对：**核准复用 8 格，留审 `pending` 9 格**。

## 核查结果汇总（8 核准复用 / 9 留审 `pending`）

### 核准原样复用（8 格，全部属于 `text_pass_guard_firebest_script`）

- **Siyavong 盘问开场与分支（5 格）**：
  - `#6642` `rules.csv#gaATGsiyavongQuestioningStartA$text`：RC9 条件与脚本由局部 `$metAlready` 迁移为持久状态 `!$player.metSiyavong` / `$player.metSiyavong = true`，其余与 RC8 一致；`$playerName`（1 次）精准匹配，`FireBest DialogOptionSelected` 转入已译 `gaATGsiyavongQuestioning1`。
  - `#6643` `rules.csv#gaATGsiyavongQuestioningStartB$text`、 `#6644` `rules.csv#gaATGsiyavongQuestioningStartC$text`、`#6645` `rules.csv#gaATGsiyavongQuestioningStartD$text`：RC8/RC9 全字段一致，`$playername`（1 次，已验证 RC9 `CoreRuleTokenReplacementGeneratorImpl` 与 `$playerName` 同等解析为舰长名）精准匹配。
  - `#6654` `rules.csv#gaATGsiyavongQuestioning7$text`：上下游 `gaATGsiyavongQuestioning5` 与 `gaATGsiyavongQuestioningEnd` 均已合入，原版与旧译语义、无变量边界一致。
- **其余 `FireBest DialogOptionSelected` 链（3 格）**：
  - `#11829` `rules.csv#lcMakeDealIntroA$text`：与同组已译 `lcMakeDealIntroB/C` 语境一致，`$playerSirOrMadam` 与 `$heOrShe` 精确匹配，上下游 `lcMakeDealSel` / `lcMakeDealIntro2` 均已就绪。
  - `#12081` `rules.csv#PKPatherSayYes$text`：与同组已译 `PKPatherSayYesLie` 及上下游 `PKPatherRecoverMissionSel` / `pkPatherMissionBeginReal` 一致，语义忠实。
  - `#12677` `rules.csv#bqfsAskedForSuppliesScamChurch$text`：与同组已译 `2generic/Heg/TT/League/SD` 五分支一致，`$post` 与 `$HeOrShe` 精确匹配，`flagging your commission` 统一对应「把你的雇佣 ID 标记了一个星历年」。
- 守卫只校验与写入目标 `$text` 字段及非显示控制字段（`id`、`trigger`、`conditions`、`notes`），不锁定同规则 `options`、`script` 等旁列，兼容并发与后继基线。

### 留审 `pending`（9 格，不得写入或写回执）

| 索引 | 规则键 | 分类 | 留审原因 |
| --- | --- | --- | --- |
| `#1513` | `rules.csv#lppHookCurateNope$text` | `firebest` | 既有 `hold_unpublished_gate`：全表 10,627 条规则与 RC9 四包均无 `lpp_hookCurateNope` 发布者（`#lppHookCurateResponse7` 整行注释），且旧译存在「说到」错字 |
| `#1540` | `rules.csv#lppHookCurateCredits2$text` | `firebest` | 既有 `hold_shadowed_condition`：条件 `!$didShrineJobInfo` 被全部 4 个调用方预置 `$didShrineJobInfo = true` 遮蔽，现行路由恒假 |
| `#3669` | `rules.csv#BFFImpBuyerCallRaid$text` | `firebest` | 既有 Menes 留审：唯一选项发布者 `#BFFImpBuyerHub3OptRaid` 在 RC9 原版整行注释，原版不可达 |
| `#5435` | `rules.csv#gaFCFikenhildBioneAstart$text` | `firebest` | 既有第五组语义留审：错断句并将 `"Unless she thought the teacher was wrong, and then, She wouldn't stand down."` 误译为「在她认为老师没错的情况下，她的成绩都很好。还有...她绝不会让步」，校园语境 `worked hard` 误作「工作很努力」 |
| `#7351` | `rules.csv#asebMeetDo$text` | `fireall` | 语义与排版问题：将 `"run jobs by the finance office"` 误译为「我还会干财务科的事」，将 `"meeting a real-life space captain"` 误作「正面面对一位太空舰长」，含「Baird  院长」双空格；另含 `0x92` 字节且 RC9 脚本改用 `$player.metSebestyen = true` |
| `#10163` | `rules.csv#ZGRstartPitch6a$text` | `firebest` | 既有语义留审：`"No, we have people for that. Although, ... they've made quite a mess of it"` 中 `they` 指代前句公司「专人」，旧译误作非人称「它们确实搞得一团糟」 |
| `#11346` | `rules.csv#imoinuUmbraGoGargoyle3a$text` | `fireall` | 既有 Imoinu 留审：前置 `imoinuUmbra_goGargoyle` 唯一发布者 `#ImoinuUmbraGoOptB` 在 RC9 原版整行注释（`TODO`），前置入口不可达 |
| `#11347` | `rules.csv#imoinuUmbraGoGargoyle3b$text` | `fireall` | 同 `#11346`：`#ImoinuUmbraGoOptB` 在 RC9 原版整行注释，前置入口不可达 |
| `#11348` | `rules.csv#imoinuUmbraGoGargoyle3c$text` | `fireall` | 同 `#11346`：`#ImoinuUmbraGoOptB` 在 RC9 原版整行注释，前置入口不可达 |

## 共享审计接入入口

- `para_tranz.temporary_scripts.rc9_fire_text.guards.verify_overlay(stock, overlay, receipts)`
- `para_tranz.temporary_scripts.rc9_fire_text.guards.verify_audit_overlay(inventory, stock, overlay, receipts)`

## 复跑、审计、原生验证与单测命令

以下命令只在系统 `TEMP` 下新建尚不存在的目录输出，不修改基底、仓库共享文件、`starsector-core`、既有 TEMP 目录或活指针：

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$Core = 'F:/Game/Starsector/0985-RC9/starsector-core'
$Base = Join-Path $env:TEMP 'rc9-display110-2783ce3e\tooltip_scripts\candidate'
$UseRoot = (Get-Content -Encoding utf8 (Join-Path $env:TEMP 'starsector-rc9-current-use-audit.txt')).Trim()
$Inv = Join-Path $UseRoot 'data-inventory-checked\data-audit.json'
$Stamp = Get-Date -Format 'yyyyMMdd-HHmmss'

# 1. 可逆、幂等隔离重放（8 格写入 + 9 格留审）
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_fire_text.replay `
  --base $Base `
  --stock "$Core/data/campaign/rules.csv" `
  --inventory $Inv `
  --output (Join-Path $env:TEMP "rc9-fire-text-replay-$Stamp")

# 2. 现有全量对账审计
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.audit_rc9_data_dispositions `
  --inventory $Inv `
  --layer (Join-Path $env:TEMP "rc9-fire-text-replay-$Stamp\candidate") `
  --stock "$Core/data/campaign/rules.csv" `
  --output (Join-Path $env:TEMP "rc9-fire-text-audit-$Stamp")

# 3. RC9 原生加载、AST 对等与 FireBest/FireAll 正负控
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_fire_text.native `
  --base $Base `
  --candidate (Join-Path $env:TEMP "rc9-fire-text-replay-$Stamp\candidate") `
  --stock "$Core/data/campaign/rules.csv" `
  --output (Join-Path $env:TEMP "rc9-fire-text-native-$Stamp")

# 4. 隔离单元测试
uv run --project para_tranz --locked python -X utf8 -m unittest para_tranz.temporary_scripts.rc9_fire_text.test_batch -v
```
