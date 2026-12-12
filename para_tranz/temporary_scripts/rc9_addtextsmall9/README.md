# RC9 AddTextSmall 第三批（筛查 10 键：9 写 1 留审）旧译迁移

本批次从 canonical 索引 `#4174`（`BFFIpsDestroyed6$script`）起按序筛查 10 个 pending 同源 `AddTextSmall` `$script` 候选：将合格的 **9 键**（`#4174`、`#4272`、`#4295`、`#4413`、`#5107`、`#5379`、`#5483`、`#5496`、`#5639`，含 9 条 `AddTextSmall` 显示指令）固化为清单并写入当前 DATA；`#4899`（`rules.csv#zig_encounterDesc1$script`）因同行 `#4900`（`zig_encounterDesc1$text`）受 [display_batch 守卫](../rc9_rules_display_batch/guards.py) 冻结 `script == stock` 而留审 `pending`；下一入口为 `#5642`（`rules.csv#gaFCProbe2InvestigationStart$script`）。详情与逐键证据见[第三批复核说明](../../../docs/paratranz/data_migration_rule_script_addtextsmall_batch3.md)。

从仓库根目录运行，`$BASE` 指向本批试写前的 live DATA（`TEMP/rc9-addtextsmall5-publish-5a0038b2/candidate`），`$STOCK` 为 RC9 原版 `rules.csv`，`$INVENTORY` 为当前 `USE` 盘点，`$OUT` 必须是不存在的 TEMP 目录：

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_addtextsmall9.replay --base $BASE --stock $STOCK --output $OUT
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.audit_rc9_data_dispositions --inventory $INVENTORY --layer "$OUT/candidate" --stock $STOCK --output "$OUT/audit"
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_addtextsmall9.native --base $BASE --candidate "$OUT/candidate" --stock $STOCK --output "$OUT/native"
uv run --project para_tranz --locked python -X utf8 -m unittest para_tranz.temporary_scripts.rc9_addtextsmall9.test_batch
```

验证使用真实 RC9 解析器、全表 10,627 规则加载回读与代理游戏接口，未启动完整客户端或遍历真实存档；原生探针要求 `$BASE` 与 DATA 指针一致，须在推进前运行。推进后可用原基底独立重放并复跑全量审计。未改写仓库 `localization/` 或旧 TEMP。
