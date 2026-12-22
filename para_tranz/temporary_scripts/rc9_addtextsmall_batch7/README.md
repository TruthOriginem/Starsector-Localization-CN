# RC9 AddTextSmall 第七批（筛查 10 键：9 写 1 留审）旧译迁移

本批次从 canonical 索引 `#10218`（`rules.csv#ZGRstartPitch9threat2OMKI$script`）起按序筛查 10 个 pending 同源 `AddTextSmall` `$script` 候选：将合格的 **9 键**（`#10218`、`#10226`、`#10332`、`#10612`、`#10771`、`#10834`、`#10859`、`#10900`、`#10954`，含 9 条 `AddTextSmall` 显示指令）固化为清单并在隔离候选中写入；`#11066`（`rules.csv#sdtuPostCadenInt2$script`）因 RC8 旧译同时改动 `SetTextHighlights` 参数且同行 `#11067` `$text` 仍为 `pending` 英文而留审 `pending`；下一入口为 `#11214`（`rules.csv#anhDiktatPatrolMixedEnd$script`）。详情与逐键证据见[第七批复核说明](../../../docs/paratranz/data_migration_rule_script_addtextsmall_batch7.md)。

从仓库根目录运行，`$BASE` 指向前六批试写基底（`TEMP/rc9-addtextsmall-batch6-publish-ca94a16e/candidate`），`$STOCK` 为 RC9 原版 `rules.csv`，`$INVENTORY` 为当前 `USE` 盘点，`$OUT` 必须是不存在的 TEMP 目录：

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_addtextsmall_batch7.replay --base $BASE --stock $STOCK --output $OUT
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.audit_rc9_data_dispositions --inventory $INVENTORY --layer "$OUT/candidate" --stock $STOCK --output "$OUT/audit"
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_addtextsmall_batch7.native --base $BASE --candidate "$OUT/candidate" --stock $STOCK --output "$OUT/native"
uv run --project para_tranz --locked python -X utf8 -m unittest para_tranz.temporary_scripts.rc9_addtextsmall_batch7.test_batch
```

验证复用 `rc9_addtextsmall9` 与通用探针 `VerifyAddTextSmall` / `VerifyRc9DisplayBodyReadback`，在代理游戏接口上执行全表 10,627 规则加载回读与规则脚本对照，未启动完整客户端或遍历真实存档；原生探针要求 `$BASE` 与 live DATA 指针一致。重放工具不改写指针、旧 TEMP、`localization/`、游戏目录、平台与远端。
