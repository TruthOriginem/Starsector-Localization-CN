# RC9 AddTextSmall 第二批（5 键）旧译迁移

本批次核对并固化第二批 canonical 索引 `#3733`、`#3920`、`#4100`、`#4146`、`#4157` 共 5 个 `$script` 候选（含 7 条 `AddTextSmall` 显示指令）。已审留审的 `#2558/#2572/#2606/#2651/#2682/#2695/#2705` 保持原样待审不重复处理；现行隔离 DATA 已含两批译文。详情与逐键证据见[第二批复核说明](../../../docs/paratranz/data_migration_rule_script_addtextsmall_batch2.md)。

从仓库根目录运行，`$BASE` 指向本批发布前的 DATA（含首批 18 键，不含本批 5 键），`$STOCK` 为 RC9 原版 `rules.csv`，`$INVENTORY` 为当前 `USE` 盘点，`$OUT` 必须是不存在的 TEMP 目录：

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_addtextsmall5.replay --base $BASE --stock $STOCK --output $OUT
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.audit_rc9_data_dispositions --inventory $INVENTORY --layer "$OUT/candidate" --stock $STOCK --output "$OUT/audit"
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_addtextsmall5.native --base $BASE --candidate "$OUT/candidate" --stock $STOCK --output "$OUT/native"
uv run --project para_tranz --locked python -X utf8 -m unittest para_tranz.temporary_scripts.rc9_addtextsmall5.test_batch
```

验证使用真实 RC9 解析器、全表 10,627 规则加载回读与代理游戏接口，未启动完整客户端或遍历真实存档；原生工具要求 `$BASE` 与实时 DATA 一致，只在晋升前执行；用发布前基底可独立复跑写入与全量审计。未改动仓库 `localization/`。
