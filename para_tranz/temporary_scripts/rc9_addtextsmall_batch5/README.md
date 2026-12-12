# RC9 AddTextSmall 第五批（筛查 10 键：8 写 2 留审）旧译迁移

本批次从 canonical 索引 `#7203`（`rules.csv#gaATGmeetCottonEnd4$script`）起按序筛查 10 个 pending 同源 `AddTextSmall` `$script` 候选：将合格的 **8 键**（`#7203`、`#7229`、`#7231`、`#7256`、`#7320`、`#8324`、`#8853`、`#8863`，含 8 条 `AddTextSmall` 显示指令）固化为清单并写入当前 DATA；`#7233`（`rules.csv#gaATGkillLokeKantaCheck$script`）因仅含 `#AddTextSmall` 注释行且不由 RC9 加载执行而留审 `pending`；`#8734`（`rules.csv#LOCRMremoveBecauseColony2$script`）因 RC8 旧译同时修改 `AddPopGrowth` 显示参数（超出仅替换 `AddTextSmall` 范围）而留审 `pending`；下一入口为 `#9062`（`rules.csv#lptPostAccept$script`）。详情与逐键证据见[第五批复核说明](../../../docs/paratranz/data_migration_rule_script_addtextsmall_batch5.md)。

从仓库根目录运行，`$BASE` 指向本批试写前的 live DATA（`TEMP/rc9-addtextsmall-batch4-publish-7f4858c4/candidate`），`$STOCK` 为 RC9 原版 `rules.csv`，`$INVENTORY` 为当前 `USE` 盘点，`$OUT` 必须是不存在的 TEMP 目录：

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_addtextsmall_batch5.replay --base $BASE --stock $STOCK --output $OUT
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.audit_rc9_data_dispositions --inventory $INVENTORY --layer "$OUT/candidate" --stock $STOCK --output "$OUT/audit"
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_addtextsmall_batch5.native --base $BASE --candidate "$OUT/candidate" --stock $STOCK --output "$OUT/native"
uv run --project para_tranz --locked python -X utf8 -m unittest para_tranz.temporary_scripts.rc9_addtextsmall_batch5.test_batch
```

验证复用 `rc9_addtextsmall9` 与通用探针 `VerifyAddTextSmall` / `VerifyRc9DisplayBodyReadback`，在代理游戏接口上执行全表 10,627 规则加载回读与规则脚本对照，未启动完整客户端或遍历真实存档；原生探针要求 `$BASE` 与 DATA 指针一致，须在推进前运行。推进后可用原基底独立重放并复跑全量审计。未改写仓库 `localization/` 或旧 TEMP。
