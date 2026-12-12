# gaDHO 阵列调查：坐标提示与新增分支

RC8 `#13033`（`gaDHOjustFoundArray5$script`）原文和旧译均比 RC9 多一个起始换行。三个 RC9 目标的脚本完全相同，复用引号内的“获得深渊中某颗流浪行星的坐标”，保留 RC9 行首、`highlight`、`$global.gaDHO_foundArrayFirst = true` 和 `BeginMission gaDHO`。旧键保留，两个新增目标记入 `additional_targets`。三条回执必须同时存在或同时缺席。

`gaDHOjustFoundArray4` 发布 `gaDHO_justFoundArray5`。原生 `DialogOptionSelected` 分派如下：

| 条件 | 命中规则 | 待译范围 |
| --- | --- | --- |
| 两个标记均未设置 | `gaDHOjustFoundArray5` | 无新增字段。`#13034` 旧译改变 `$PlayerSirOrMadam` 大小写，与 `#13023` 联审，分别按同源和改源导出空译正文 |
| 仅 `gaDHO_rejectedOffer` | `gaDHOjustFoundArray5alt` | 正文。选项中前往深渊的标签已有旧源，重谈的标签是新增内容，整格留审 |
| `gaDHO_declinedTwice2`，不论前一标记是否设置 | `gaDHOjustFoundArray5alt2`（`score:100`） | 正文及唯一的前往坐标选项 |

`gaDHOvisitElekNotInterested` 和 `gaDHOvisitElekAgainDecline` 分别设置这两个标记。新增正文的末段与旧分支不同，不能直接套用旧译。两段正文及一格选项按 RC9 原文导出为空译，不生成重复脚本词条。

在仓库根目录运行。`$BASE` 为含第八批的隔离层，`$STOCK` 为 RC9 原版规则文件，`$INVENTORY` 为旧译盘点，`$OUT` 为尚不存在的新 TEMP 目录。原生探针要求运行时 DATA 指向 `$BASE`，不要为历史复跑回退指针。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_dho_array --base $BASE --stock $STOCK --output $OUT
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.audit_rc9_data_dispositions --inventory $INVENTORY --layer "$OUT/candidate" --stock $STOCK --output "$OUT/audit"
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_dho_array --base $BASE --stock $STOCK --probe-candidate "$OUT/candidate" --output "$OUT/native"
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.export_rc9_new_rule_terms --stock $STOCK --layer "$OUT/candidate" --output "$OUT/terms"
```

原版、基底、候选各加载 10,627 条规则，告警列表一致。验证三个脚本的九条表达式、四种标记组合和无效选项负控，执行至小字输出及全局标记赋值；任务创建仅比对 `BeginMission` 的解析结果，未启动客户端或载入存档。基底到候选只有三格脚本差异，673 个非目标文件逐字节一致。
