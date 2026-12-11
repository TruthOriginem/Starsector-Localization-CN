# RC9 规则正文第四组隔离写入

本批依据 [40 项证据台账](data_migration_rule_text_fourth40_evidence.tsv)，对 `rc9-rules-text-third40-merge-9304dca8` 基线隔离写入 15 个正文单元格，其中 6 项沿用旧译，9 项仅修正代词大小写；另 25 项维持待审。`#4935` 原始目标字段含两个 `0x92` 字节，写入时仅对该字段核对原始字节和规范化见证，并用原始切片验证逆向恢复。

使用以下命令在 TEMP 下新建候选与审计报告；输入基线和盘点文件必须存在，输出目录必须尚不存在：

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_rules_display_text_fourth40.replay --output "$env:TEMP/rc9-fourth40-replay-新名称"
```

重放检查 674 个 overlay 文件仅 `rules.csv` 变化、恰好 15 个 `text` 字段变化、反向还原逐字节一致，保留原有回执和 `changes.json`，并运行共享审计 CLI。审计预期 17,847 行、16,448 条回执、16,444 条 `verified_write`、1,365 条 `pending`、28 条 `not_loaded`。在 M1a 四键晋升后的 FORMAL Jar 上，全表回读覆盖 10,627 条规则，原版到基线、基线到候选、原版到候选分别变化 11,345、15、11,360 个显示字段。25 个规则探针场景的派发、内存、高亮参数、选项 ID 和段落数相同，基线与候选的选项标签相同；三端均有相同的 502 条加载期告警。未启动完整客户端。
