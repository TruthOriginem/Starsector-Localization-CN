# RC9 `rc9_revised_text_terms` 复用线索逐格核验与隔离重放（`rc9_revised_reuse`）

本包对 `rc9_revised_text_terms` 未落层的 **8** 个可复用线索（`#4529`、`#4551`、`#4562`、`#6685`、`#9435`、`#9486`、`#10861`、`#11061`）以及 `#12920` `rules.csv#gaDHO_mk1explore8interruptC$text` 连同相邻 RC9 新增规则 `gaDHO_mk1explore8interruptD`、`gaDHO_mk1explore8interruptCalt` 与既有锁进行逐格核验、控制/可达性验证与可逆隔离重放。

## 逐项处置汇总（7 写入 / 1 留审 / 1 交由 Mk.I 专题处理）

| 索引 | 规则键 | 处置 | 分类依据与核验结论 |
| ---: | --- | --- | --- |
| 4529 | `rules.csv#CMSNTextSuitedPart1_hegemony$text` | **核准复用（写入）** | RC9 仅补全 3 段英文成对双引号，无变量/标记/控制改动，无既有锁 |
| 4551 | `rules.csv#CMSNTextSuitedPart1_persean$text` | **标记拦截留审（`hold_markup`）** | 语义已完全覆盖（无需重译），但 RC8 旧译含 `[联盟宪章]` 方括号被 `check_rule_text` 拦截；遵循不自行改写且不绕过校验原则，保持 `pending` 待平台/人审处理括号 |
| 4562 | `rules.csv#CMSNTextSuitedPart1_sindrian_diktat$text` | **核准复用（写入）** | RC9 仅补全第 1-2 段闭合引号及第 3 段段首引号，语义一致，无标记与锁 |
| 6685 | `rules.csv#gaATGdaudMeeting3c$text` | **核准复用（写入）** | RC9 删去重复词笔误 `stares you down at you` -> `stares down at you`，并在 `conditions` 补 `score:2` 消除与 `3b` 平局；`$playerName` 一致，下游 `gaATGdaudMeeting4` 已入库且无高亮耦合 |
| 9435 | `rules.csv#defaultJaspisGreeting$text` | **核准复用（写入）** | RC9 仅补定冠词 `the`；`BeginConversation jaspis` 与 `FireAll PopulateOptions` 无正文高亮耦合 |
| 9486 | `rules.csv#raoWarHero1$text` | **核准复用（写入）** | RC9 仅将 `- for` 改为 `. For`；`$saidWarHero = true` 与 `FireAll PopulateOptions` 无正文高亮耦合 |
| 10861 | `rules.csv#sdtuUmbraAskAgentSD$text` | **核准复用（写入）** | RC9 正文删去旧译本未译出的 `at first`；`script` 新增 `$market.sdtu_askedAgentWithSDcom = true` 与 `FireAll PopulateOptions` 用于隐藏 Umbra VIP 选项，`SDTUUmbraMakeFleetsHostile` 仅调 `MakeNearbyFleetsHostile` 置舰队敌对记忆，JAR 字节码与原生运行期均无 `TextPanel`/高亮耦合；`$HeOrShe(2)/$heOrShe(2)` 精确匹配 |
| 11061 | `rules.csv#sdtuPostCaden1$text` | **核准复用（写入）** | RC9 将 `Rao` 补全为 `Orcus Rao`，RC8 旧译已作 `Orcus Rao`；`script` 独立 |
| 12920 | `rules.csv#gaDHO_mk1explore8interruptC$text` | **交由 [Mk.I 专题](../rc9_mk1_interrupt/README.md)复用** | RC9 仅修正 `elses'` 为 `else's`。C 与新增 D 正文共用一条旧译，计入 Mk.I 专题，不重复计入本批。 |

### 相邻规则的校验

`EXTENDED` 将 C 正文扩展至 D。两条正文必须均为原文且无回执，或均持回执、逐字复用旧译且已有两条选项回执。
- `gaDHO_mk1explore8interruptCalt`（`$text` 与 `$options`）：**控制/不可达（`hold_control_unreachable`）**。`$global.gaDHO_declinedTwice2` 与 `$gaDHO_stage == ABYSS_NO_ELEK` 在 RC9 `GADetectHyperspaceOddity` 中不可兼得（强行同置亦与 `D` 同为 6 分平局），永久保持 RC9 原版英文，不写入亦不导出。

## 共享审计可调守卫入口

- `para_tranz.temporary_scripts.rc9_revised_reuse.guards.verify_overlay(inventory, stock, overlay, receipts, ...)`
- `para_tranz.temporary_scripts.rc9_revised_reuse.guards.verify_audit_overlay(inventory, stock, overlay, receipts)`

共享审计核对规则 ID、触发器、条件、备注、正文及回执，不冻结七条规则的 `script` 和 `options`。隔离重放另要求所有旁列及其余文件与输入基底一致。

## 复跑、审计、原生验证与静态检查命令

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$Core = 'F:/Game/Starsector/0985-RC9/starsector-core'
$Stock = "$Core/data/campaign/rules.csv"
$BaseRoot = "$env:TEMP/rc9-commands-d3406fbe/assign"
$Base = "$BaseRoot/candidate"
$BaseAudit = "$BaseRoot/audit"
$Terms = "$BaseRoot/terms"
$Use = (Get-Content "$env:TEMP/starsector-rc9-current-use-audit.txt" -Encoding utf8 -Raw).Trim()
$Inv = "$Use/data-inventory-checked/data-audit.json"
$Formal = (Get-Content "$Use/latest-formal-v3-replay.txt" -Encoding utf8 -Raw).Trim()
$Out = Join-Path $env:TEMP ("rc9-revised-reuse-" + [guid]::NewGuid().ToString('N').Substring(0, 8))

# 1. 可逆、幂等隔离重放（7 写 + 1 留审 + Mk.I 专题保护）
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_revised_reuse.replay `
  --base $Base --stock $Stock --inventory $Inv --terms $Terms --output "$Out/replay"

# 2. 增量对账与现有全量共享审计
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_revised_reuse.guards `
  --inventory $Inv --base $Base --base-audit $BaseAudit --candidate "$Out/replay/candidate" --stock $Stock --terms $Terms --output "$Out/audit-inc"
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.audit_rc9_data_dispositions `
  --inventory $Inv --layer "$Out/replay/candidate" --stock $Stock --output "$Out/audit-shared"

# 3. RC9 原生整表回读与运行期正负控
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_revised_reuse.native `
  --base $Base --candidate "$Out/replay/candidate" --stock $Stock --formal $Formal --output "$Out/native"

# 4. 隔离单测与静态检查
uv run --project para_tranz --locked python -X utf8 -m unittest para_tranz.temporary_scripts.rc9_revised_reuse.test_batch -v
Set-Location para_tranz
uv run --locked ruff check temporary_scripts/rc9_revised_reuse
uv run --locked ruff format --check temporary_scripts/rc9_revised_reuse
uv run --locked ty check temporary_scripts/rc9_revised_reuse
```
