# RC9 AddTextSmall 首批旧译迁移

本批次将 [首批复核证据](../../../docs/paratranz/data_migration_rule_script_addtextsmall_batch1.md)中 18 个 `$script` 候选固化为清单。`#488`、`#1010` 保留待审，`#1011` 的既有守卫不作例外；`#2307` 的 `$text` 仍待审。本批次仅写当前 DATA 隔离层，未修改 `localization/`、Jar 或平台。

从仓库根目录运行，`BASE` 为本批晋升前的第四组完整候选层（晋升前是 live DATA），`STOCK` 为该层 `changes.json` 中的原版规则文件，`OUT` 必须是不存在的 TEMP 目录：

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_addtextsmall18.replay --base $BASE --stock $STOCK --output $OUT
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.audit_rc9_data_dispositions --inventory $INVENTORY --layer "$OUT/candidate" --stock $STOCK --output "$OUT/audit"
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_addtextsmall18.native --base $BASE --candidate "$OUT/candidate" --stock $STOCK --output "$OUT/native"
uv run --project para_tranz --locked python -X utf8 -m unittest para_tranz.temporary_scripts.rc9_addtextsmall18.test_batch
```

重放拒绝重复或重叠回执，核对精确原文、译文与幂等性。审计守卫逐键核对回执和完整脚本，包括颜色、缩进和控制命令。原生验证读取当前 DATA、AUDIT、USE、FORMAL 指针，要求基底为当前 DATA，核对三组全表回读以及 18 项和两项留审规则的 AST、代理执行轨迹与显示参数，并在结束时复读指针。相对第四组基线，RC9 原生全表回读为 `11,360 / 18 / 11,378` 个显示字段差异（stock→基线、基线→候选、stock→候选）。三端共加载 10,627 条规则；122 个表达式、20 条执行轨迹以及 502 条同形加载告警通过对照。晋升后仍可从保留的基线重放与审计，`native` 的 live 基底检查用于晋升前验证。

验证使用真实 RC9 解析器和代理游戏接口，未启动完整客户端或遍历存档。
