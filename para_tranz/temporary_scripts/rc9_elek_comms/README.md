# RC9 Elek 通讯与入场分流 8 条规则核对说明

本模块核对 RC9 新增的 8 条 Cornelius Elek 相关规则（共 10 个可见字段），基线固定为 `8bd69f7b` 与 `$env:TEMP/rc9-reynard-join-publish-37108cc6/{candidate,audit}`，不触碰 `justFoundArray*` 与 `mk1*`。

## 核对结论

1. **安全原样旧译（0 项写入）**：
   - 8 条规则均不存在于 RC8 `original/` 或 `localization/`，且均不具备安全可原样套用的 RC8 旧译。
   - 仅 `gaDHOvisitElekCommsStart2$options` 与 `gaDHOvisitElekCommsStart2B$options` 含 `cutCommLink:Cut the comms`（RC8 在无关规则 `GAPZArroyoKelise3$options` 末行译为 `cutCommLink:切断通讯`），但这两条规则本身在原版 RC9 中**不可达**且正文为未译新词，亦无 RC8 同源规则继承关系，不得孤立写入。
   - 隔离重放保持 674 个覆盖文件逐字节不变、`verified-mapped.json` 零新增回执，仅通过守卫与审计对账冻结现状。

2. **可达且需待译导出（3 条规则，3 个字段）**：
   - `gaDHOvisitElekIntroRejected$options`：`gaDHO_visitElekIntro2y:"I'm $playerName, remember? I've found your sensor array on the Fringe."`（在拒绝邀请并先发现阵列选 `gaDHOjustFoundArrayEndElekB` 后，由 `$global.gaDHO_rejectedOfferChangedMind score:3` 于 `ARRAY_THEN_ELEK` 阶段胜出；相对 RC8 已撤下的 `gaDHOvisitElekIntroz$options` 新增 `remember?` 等改词，不可沿用旧译）。
   - `gaDHOelekGreeting$text`：`VISIT_ELEK` 阶段接受邀请并取消隐藏后，经星站通讯录首次呼叫 Elek 时由 `PickGreeting`（3 条件）胜过 `defaultElekGreeting`（2 条件），含两段 `\nOR\n` 随机变体。
   - `gaDHOelekGreetingAgain$text`：同次停靠/周期内再次经通讯录呼叫 Elek 时由 `PickGreeting`（`$contact_printedFirstReturnGreeting` + `$gaDHO_answerInvite`）胜过 `defaultElekGreetingAgain`。
   - 精确清单 `EXPORT_FIELDS` 与校验函数 `verify_elek_comms_new_terms` 已在 `guards.py` 实现，共享导出器 `export_rc9_new_rule_terms.py` 校验后导出 `stage:0` 空译词条，`export_rc9_rule_draft.py` 在合并补查与复审清单后再次核对这三键。

3. **原版不可达死分支（5 条规则，7 个字段，不导出、不写入）**：
   - `gaDHOabyssEndElekStartComms$options`（`PopulateOptions`）：同时要求 `$gaDHO_stage == ARRAY_THEN_ELEK` 与 `$gaDHO_arrayThenElekThenAbyss`，但后者仅在亲自进入 Elek 办公室后由 `gaDHOvisitElekIntroMetz` / `gaDHOvisitElekIntroArrayFirst` 写入，而该对话链中途无 `PopulateOptions` / `EndConversation` / `ESCAPE` 出口，结束时必定经 `gaDHOvisitElekAltEnd`（`$global.gaDHO_gotCoordinates = true` -> `GO_TO_LOCATION`）或 `gaDHOvisitElekAltIntroPiracyOutA`（`$global.gaDHO_playerMadeElekMad = true` -> `ABYSS_NO_ELEK`）离开 `ARRAY_THEN_ELEK`。
   - `gaDHOvisitElekCommsStart2`（`$text` + `$options`）：仅由 `gaDHOabyssEndElekStartComms` 派发 `gaDHO_visitElekCommsStart`，不可达，也是唯一写入 `$gaDHO_didFirstCommsAttempt = true` 的节点。
   - `gaDHOabyssEndElekStartCommsB$options`（`PopulateOptions`）：同时要求不可共存的 `ARRAY_THEN_ELEK` + `$gaDHO_arrayThenElekThenAbyss` 与无法写入的 `$gaDHO_didFirstCommsAttempt`。
   - `gaDHOvisitElekCommsStart2B`（`$text` + `$options`）：仅由 `gaDHOabyssEndElekStartCommsB` 派发 `gaDHO_visitElekCommsStartB`，不可达。
   - `gaDHOvisitElekIntroMetComms$options`（`DialogOptionSelected`）：要求无法写入的 `$gaDHO_didFirstCommsAttempt`，且在所有可能满足 `$player.metElek` 的常规阶段均被更高分规则（`Met` 4 分、`Metz` 5 分、`Rejected` 7 分）压制。

## 复跑命令

从仓库根目录运行，`$BASE` 固定为 `$env:TEMP\rc9-reynard-join-publish-37108cc6\candidate`，`$STOCK` 为 `F:\Game\Starsector\0985-RC9\starsector-core\data\campaign\rules.csv`，`$INVENTORY` 为 `$env:TEMP\starsector-rc9-use-audit-863c4949\data-inventory-checked\data-audit.json`，`$FORMAL` 为 `$env:TEMP\rc9-xp-formal-111e78d7-7b683554\bundle\formal`，`$OUT` 为全新 TEMP 目录：

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_elek_comms.replay --base $BASE --stock $STOCK --inventory $INVENTORY --output $OUT
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.audit_rc9_data_dispositions --inventory $INVENTORY --layer "$OUT/candidate" --stock $STOCK --output "$OUT/audit"
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_elek_comms.native --base $BASE --candidate "$OUT/candidate" --stock $STOCK --formal $FORMAL --output "$OUT/native"
$env:RC9_ELEK_COMMS_BASE = $BASE
$env:RC9_ELEK_COMMS_INVENTORY = $INVENTORY
$env:RC9_ELEK_COMMS_STOCK = $STOCK
uv run --project para_tranz --locked python -X utf8 -m unittest para_tranz.temporary_scripts.rc9_elek_comms.test_batch para_tranz.temporary_scripts.test_audit_rc9_data_dispositions
```
