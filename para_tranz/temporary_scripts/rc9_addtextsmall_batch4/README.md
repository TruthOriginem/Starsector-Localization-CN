# RC9 AddTextSmall 第四批（筛查 10 键：9 写 1 留审）旧译迁移

本批次从 canonical 索引 `#5642`（`rules.csv#gaFCProbe2InvestigationStart$script`）起按序筛查 10 个 pending 同源 `AddTextSmall` `$script` 候选：将合格的 **9 键**（`#5642`、`#6618`、`#6732`、`#6785`、`#6806`、`#6945`、`#7009`、`#7058`、`#7087`，含 9 条 `AddTextSmall` 显示指令）固化为清单并写入当前 DATA；`#6586`（`rules.csv#gaATGgetScanner5$script`）因 RC8 旧译同时修改 `Highlight "Janus Device"`、同行 `#6587` `$text` 仍为 `pending`（含未闭合 `}`）且 `AddTextSmall` 译文含多余空格而留审 `pending`；下一入口为 `#7203`（`rules.csv#gaATGmeetCottonEnd4$script`）。详情与逐键证据见[第四批复核说明](../../../docs/paratranz/data_migration_rule_script_addtextsmall_batch4.md)。

从仓库根目录运行，`$BASE` 指向本批试写前的 live DATA（`TEMP/rc9-addtextsmall9-publish-3bfe90c1/candidate`），`$STOCK` 为 RC9 原版 `rules.csv`，`$INVENTORY` 为当前 `USE` 盘点，`$OUT` 必须是不存在的 TEMP 目录：

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_addtextsmall_batch4.replay --base $BASE --stock $STOCK --output $OUT
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.audit_rc9_data_dispositions --inventory $INVENTORY --layer "$OUT/candidate" --stock $STOCK --output "$OUT/audit"
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_addtextsmall_batch4.native --base $BASE --candidate "$OUT/candidate" --stock $STOCK --output "$OUT/native"
uv run --project para_tranz --locked python -X utf8 -m unittest para_tranz.temporary_scripts.rc9_addtextsmall_batch4.test_batch
```

验证复用 `rc9_addtextsmall9` 与通用探针 `VerifyAddTextSmall` / `VerifyRc9DisplayBodyReadback`，在代理游戏接口上执行全表 10,627 规则加载回读与规则脚本对照，未启动完整客户端或遍历真实存档；原生探针要求 `$BASE` 与 DATA 指针一致，须在推进前运行。推进后可用原基底独立重放并复跑全量审计。未改写仓库 `localization/` 或旧 TEMP。
