# RC9 AddTextSmall 第八批（筛查末尾 8 键：5 写 3 留审）旧译迁移

本批次从 canonical 零基索引 `#11214`（`rules.csv#anhDiktatPatrolMixedEnd$script`）起按序筛查至 canonical 清单末尾（`#17846`）剩余的全部 **8 个** pending 同源 `AddTextSmall` `$script` 候选：将合格的 **5 键**（`#11214`、`#11929`、`#11940`、`#11950`、`#12785`，含 **9 条** `AddTextSmall` 显示指令）固化为清单并在隔离候选中写入；`#11823`（`lcMakeDealSelAgainReview$script`）与 `#11853`（`lcMakeDealProposal2$script`）因 RC8 旧译同时修改 `SetTooltip` 与 `SetTooltipHighlights` 参数而留审 `pending`，`#12782`（`mk1_explore7$script`）因 RC8 旧译同时修改 `AddText` 参数而留审 `pending`；本批结束后，canonical 清单中已无新的待筛查同源 `AddTextSmall` `$script` 入口。详情与逐键证据见[第八批复核说明](../../../docs/paratranz/data_migration_rule_script_addtextsmall_batch8.md)。

从仓库根目录运行，`$BASE` 指向前七批与 Inesis 选项试写基底（`TEMP/rc9-inesis-option-publish-4319557f/candidate`），`$STOCK` 为 RC9 原版 `rules.csv`，`$INVENTORY` 为当前 `USE` 盘点，`$OUT` 必须是不存在的 TEMP 目录：

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_addtextsmall_batch8.replay --base $BASE --stock $STOCK --output $OUT
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.audit_rc9_data_dispositions --inventory $INVENTORY --layer "$OUT/candidate" --stock $STOCK --output "$OUT/audit"
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_addtextsmall_batch8.native --base $BASE --candidate "$OUT/candidate" --stock $STOCK --output "$OUT/native"
uv run --project para_tranz --locked python -X utf8 -m unittest para_tranz.temporary_scripts.rc9_addtextsmall_batch8.test_batch
```

验证复用 `rc9_addtextsmall9` 与通用探针 `VerifyAddTextSmall` / `VerifyRc9DisplayBodyReadback`，在代理游戏接口上执行全表 10,627 规则加载回读与规则脚本对照，未启动完整客户端或遍历真实存档；原生探针要求 `$BASE` 与运行时 DATA 指针一致，指针推进后不可直接以历史基底执行原生探针。重放工具不改写指针、旧 TEMP、`localization/`、游戏目录、平台与远端。
