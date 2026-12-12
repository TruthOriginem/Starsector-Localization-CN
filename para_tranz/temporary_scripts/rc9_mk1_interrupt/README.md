# RC9 `mk1_wreckDetails$text` 与 `gaDHO_mk1explore8interruptD/Calt` 核对与隔离重放

本模块核对 `#12762` `rules.csv#mk1_wreckDetails$text` 的 RC9 改源尾标点，以及 RC9 新增规则 `gaDHO_mk1explore8interruptD`、`gaDHO_mk1explore8interruptCalt` 与 RC8 同源规则 `gaDHO_mk1explore8interruptC`（`#12920`/`#12921`）的同源关系、高分遮蔽、RC9 实际可达性与旧译适用性。

## 核对结论

1. **残骸说明和 D 选项（默认重放 2 格）**：
   - `rules.csv#mk1_wreckDetails$text`（`#12762`，`changed_source`）：RC8 原文末尾多余空格（`"Power signs are minimal "`），RC9 改为句号（`"Power signs are minimal."`）。RC8 旧译已以句号结尾（`"这台战争机器漂流着，船体饱经沧桑，战痕累累。能源信号微乎其微。"`），控制与条件字段（`ShowSalvageEntityDetails`、`$customType == wreck`、`$onslaughtMkI score:1000`、`ShowDefaultVisual`）不变；首次交互触发 `mk1_wreckDetailsFirstTime` 并设置 `$encountered = true`，再次交互实际命中 `mk1_wreckDetails`。原样复用 RC8 旧译，对账由 `pending(changed_source)` 转为 `verified_write`。
   - `rules.csv#gaDHO_mk1explore8interruptD$options`：RC9 新增规则，选项原文 `gaDHO_mk1continue8interruptOutB:Continue` 与已写入 `verified_write` 的 `#12921` `gaDHO_mk1explore8interruptC$options`（`gaDHO_mk1continue8interruptOutB:继续`）完全一致，下游同为 `gaDHO_mk1explore8interruptOutB`。二次拒绝 Elek（`gaDHOvisitElekAgainDecline` 置 `$global.gaDHO_declinedTwice2` 并结束旧任务）后调查阵列（`gaDHOjustFoundArray5alt2` -> `BeginMission gaDHO` -> `gaDHOjustFoundArrayEndAbyss`）并在探索 攻势 Mk.I 抵达 `mk1_continue8` 时，`D` 以 `1+1+4=6` 分胜出（高于 `A` 的 4 分与 `mk1_explore8` 的 1 分，`C` 与 `Calt` 不匹配）。原样复用 `gaDHO_mk1continue8interruptOutB:继续`，作为 `#12921` 的 `EXTENDED` 扩展目标登记（`write_receipts +1`，不重复计 `verified_write`）。
2. **中断正文（`--interrupt-text` 成对重放 2 格）**：RC9 `C$text` 相比 RC8 `#12920` 仅修正 `elses'` 为 `else's`，`D$text` 与 RC9 `C$text` 相同。两条均为读到阵列数据后与 Elek 决裂的三段独白，无变量或高亮，经同一选项转到 `OutB` 并完成任务。原生探针验证：`PiracyOutA` 后直接调查残骸命中 C，先访无名岩则转入 `INVESTIGATE_SHIP`，改由 A 胜出；二次拒绝后重新调查阵列，两种顺序都命中 D。两项选项回执齐备后，正文沿用 `#12920` 旧译，按 `EXTENDED` 计两个目标、一条旧键。审计兼容正文均未写入的基底，拒绝单写、单回执和正文漂移。
3. **不可达分支**：
   - `gaDHO_mk1explore8interruptCalt`（`$options` 与 `$text`）：要求同时满足 `$global.gaDHO_declinedTwice2` 与 `$gaDHO_stage == ABYSS_NO_ELEK`。查证 `GADetectHyperspaceOddity` 与全表规则：`ABYSS_NO_ELEK` 仅由 `$global.gaDHO_playerMadeElekMad` 触发（`gaDHOvisitElekAltIntroPiracyOutA`），且在 `$global.gaDHO_declinedTwice2` 路径下无入口可使其进入该阶段（`gaDHOjustFoundArray5alt2` 走 `ARRAY_THEN_ABYSS`/`INVESTIGATE_SHIP`，`gaDHOabyssEndElekStart` 明确阻断 `!$global.gaDHO_declinedTwice2`）。另外 `D`（`1+1+4=6`）与 `Calt`（`1+1+2+1+1=6`）分数相等，不存在高分遮蔽关系；`Calt` 在 RC9 中本身不可达，强行同时置位时两者在 `Rules.getBestMatching` 中同分随机平局。故 `Calt` 的选项与正文均保持 RC9 原版不变，不写入也不导出。
4. **导出**：主表导出器核实 RC8 残骸与 C 正文词条、候选正文和选项，最终合并时拒绝 C/D 正文及不可达的 Calt 正文、选项进入草稿或复审。

## 复跑命令

从仓库根目录运行，`$BASE` 为基底 `candidate` 目录（如 `TEMP/rc9-reynard-join-publish-37108cc6/candidate`），`$STOCK` 为 `F:/Game/Starsector/0985-RC9/starsector-core/data/campaign/rules.csv`，`$INVENTORY` 为 `USE` 盘点，`$FORMAL` 为 `FORMAL` 包，`$OUT` 为尚不存在的新 TEMP 目录：

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_mk1_interrupt.replay --base $BASE --stock $STOCK --inventory $INVENTORY --output $OUT
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.audit_rc9_data_dispositions --inventory $INVENTORY --layer "$OUT/candidate" --stock $STOCK --output "$OUT/audit"
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_mk1_interrupt.native --base $BASE --candidate "$OUT/candidate" --stock $STOCK --formal $FORMAL --output "$OUT/native"
# 正文层以已有两项选项回执、尚无两项正文回执的候选为基底。
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_mk1_interrupt.replay --interrupt-text --base "$OUT/candidate" --stock $STOCK --inventory $INVENTORY --output "$OUT/pair"
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.audit_rc9_data_dispositions --inventory $INVENTORY --layer "$OUT/pair/candidate" --stock $STOCK --output "$OUT/pair/audit"
$env:RC9_MK1_BASE = $BASE
$env:RC9_INVENTORY = $INVENTORY
$env:RC9_STOCK_RULES = $STOCK
uv run --project para_tranz --locked python -X utf8 -m unittest para_tranz.temporary_scripts.rc9_mk1_interrupt.test_batch para_tranz.temporary_scripts.test_audit_rc9_data_dispositions
```
