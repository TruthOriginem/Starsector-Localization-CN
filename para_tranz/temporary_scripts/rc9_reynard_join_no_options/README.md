# RC9 `plReynardHannanJoinSelNo` 与 `plReynardHannanJoinSelNoDev` 核对与两键隔离重放

本模块核对 RC8 `plReynardHannanJoinSelNo`（`#11579..#11581`）与 `plReynardHannanJoinSelNoDev`（`#11582..#11584`）在 Windows RC9 同名规则及新增拆分规则 `plReynardHannanJoinSelNoMore`、`plReynardHannanJoinSelNoMoreDEV` 中的实际迁位、派发和显示用途。

## 核对结论

1. **合格并原样复用（2 个 `$options` 字段）**：
   - `rules.csv#plReynardHannanJoinSelNoMore$options` <- `#11581` `rules.csv#plReynardHannanJoinSelNo$options`：RC8 与 RC9 原文同为 `cutCommLinkNoText2:Slam the comms off\ncutCommLinkNoText:Cut the comm link`，下游仍为 `convEndNoText2` -> `convEndNoText`，原样复用 `cutCommLinkNoText2:猛然切断通讯\ncutCommLinkNoText:切断通讯链接`。
   - `rules.csv#plReynardHannanJoinSelNoMoreDEV$options` <- `#11584` `rules.csv#plReynardHannanJoinSelNoDev$options`：RC9 删除 `plReynardHannanJoinSelNoDev` 后将全部 3 个选项迁至 `plReynardHannanJoinSelNoMoreDEV`，仅在首行增加优先级前缀 `80:`（配合脚本 `SetOptionColor devReynardUseBrainWave gray`），下游仍为 `plReynardHannanJoinSelYesDev` 与 `convEndNoText2` -> `convEndNoText`。保留 RC9 `80:` 前缀，原样复用 3 条中文标签。
2. **不合格或不可原样复用而继续留审（4 条旧键，不写入、不削弱守卫）**：
   - `#11579` `plReynardHannanJoinSelNo$script`（`changed_source`，RC9 同名规则已清空并迁至 `NoMore`/`NoMoreDEV`）：RC8 旧译将 `"or a size 4 colony and at least 3 colonies total"` 误译为 `"或是同时拥有一个4级与一个3级殖民地"`（并多出句号 `。`）。实查 RC9 `HA_CMD.canPlayerJoinTheLeague()` 字节码确认要求 `LARGE_COLONY(5)` 或 `MEDIUM_COLONY(4) && total >= COUNT_IF_MEDIUM(3)`，旧译语义错误。
   - `#11582` `plReynardHannanJoinSelNoDev$script`（`missing_key`）：RC8 原文为 `"size 4 and a size 3 colony"`，RC9 已修正为 `"size 4 colony and at least 3 colonies total"` 并新增 `SetOptionColor devReynardUseBrainWave gray`，旧译同样为 `"4级与3级"`，语义不合格。
   - `#11580` `plReynardHannanJoinSelNo$text`（`changed_source`）：RC9 将首段 `"And pauses."` 独立成段，并将第 3 段拆入 `NoMore`/`NoMoreDEV`；RC8 旧译首段将动作与停顿合译为 `"然后准备关闭通讯链接，却又停了下来。"`，不可在不改写的情况下原样拆分复用。
   - `#11583` `plReynardHannanJoinSelNoDev$text`（`missing_key`）：为含 3 段的 Dev 变体（第 2、3 段英文措辞与非 Dev 版亦有差异），不得在 `#11580` 前两段留空的情况下单独切出第 3 段并核销 3 段旧键。
3. **[待复核词条](../export_rc9_new_rule_terms.py)**：迁位完成后，按 RC9 在役字段导出 6 格 `stage:0` 空译。第一步 `plReynardHannanJoinSelNo` 的正文和 `rh_joinLeagueNoMore:Continue` 复用旧键名，但须按改源处理，尤其不能将原来的断通讯选项写回第一步。第二步 `NoMore` 与 `NoMoreDEV` 各导出正文和小字脚本；末段与 RC8 普通分支中的一段同源，需与拆分的上文一起复核。仅翻译 `AddTextSmall` 的显示参数，保留 `ShowDefaultVisual`、`highlight` 和 DEV 的 `SetOptionColor`。不导出第一步空脚本、已迁移的两格退出选项或已删除的 `NoDev`。

原生探针通过真实规则加载和代理交互验证普通、DEV、可入盟分支以及非法 ID、优先级负控；未启动完整客户端或加载存档。

## 复跑命令

从仓库根目录运行，`$BASE` 指向迁位前尚未写入这两格的 DATA 基底（原生探针要求与当前指针一致），`$STOCK` 为 RC9 原版 `rules.csv`，`$INVENTORY` 为当前 `USE` 盘点，`$FORMAL` 为当前 `FORMAL` 包，`$OUT` 必须是不存在的 TEMP 目录：

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_reynard_join_no_options.replay --base $BASE --stock $STOCK --inventory $INVENTORY --output $OUT
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.audit_rc9_data_dispositions --inventory $INVENTORY --layer "$OUT/candidate" --stock $STOCK --output "$OUT/audit"
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_reynard_join_no_options.native --base $BASE --candidate "$OUT/candidate" --stock $STOCK --formal $FORMAL --output "$OUT/native"
$env:RC9_REYNARD_BASE = $BASE
$env:RC9_INVENTORY = $INVENTORY
$env:RC9_STOCK_RULES = $STOCK
uv run --project para_tranz --locked python -X utf8 -m unittest para_tranz.temporary_scripts.rc9_reynard_join_no_options.test_batch para_tranz.temporary_scripts.test_audit_rc9_data_dispositions
```
