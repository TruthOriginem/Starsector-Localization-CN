# RC9 势力舰队名称隔离验证

`decisions.tsv` 保留 87 条既有静态分类：66 条旧译候选、21 条留审。`native-dispositions.tsv` 记录原生名称拼接筛选：49 条进入语义审校，17 条因混语留审。`semantic-dispositions.tsv` 逐项记录这 49 条的原文、原样旧译、显示结果和判断，其中 46 条保留旧译，3 条因语义可能偏移留审。其余既有留审未重新分类。覆盖层只供隔离审校，不写入正式汉化。与军衔及职位同用时请生成[合载覆盖层](../../../docs/paratranz/data_migration_faction_display63_inventory.md)，避免完整势力文件互相覆盖。

改革派 `diktat_achilles.faction` 的九个舰队名叶项与 RC8 `sindrian_diktat.faction` 的对应叶项同英文，九条旧译均存在。`reusable-evidence.json` 保存对应关系及实际原生拼接结果。九条属于可复用旧译证据，不是无旧译新增项；由于显示结果带有 `Sindrian Reformer` 英文前缀，九条均留审，不写入审校结果。四条真正新增显示名和前缀已另行入库，本模块不重新导出。

复跑读取现行 DATA、AUDIT、USE、FORMAL 指针和完整 RC9 核心资源（原版用原版 Jar，其余各组用现行 FORMAL），在全新 TEMP 子目录中核对旧译及原文、映射和回执的零重叠。46 条结果逐文件独立比较全部舰队名叶值和目标键集合，并反向还原字节。原生探针以独立进程分别加载原版、DATA、66 条静态候选、46 条语义结果及九条跨势力试验结果；检查 96 个键的原生回读、名称拼接及非目标回读。九条试验仅在独立临时根目录装载，不进入 46 条结果。本批无待译导出；若出现未审校的新叶，脚本会停止要求复审。46 条隔离审校结果位于 `native-candidate-overlay/`，`static-probe-overlay/` 仅用于复现初筛，不是最终候选。

探针使用真实 `SpecStore`、`FactionSpec`、`Faction.getFleetTypeName` 和 `CampaignFleet` 名称格式方法。舰队对象仅填充名称方法所需字段，未运行构造器、指挥官脚本或完整战役，不能代替游戏内验收。加载日志记录 `flare` 和 `module_hightech_decor` 在 ship_data.csv 中缺行，探针仍完成。

在仓库根目录运行：

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$Core = 'F:/Game/Starsector/0985-RC9/starsector-core'
$Out = Join-Path $env:TEMP 'rc9-fleet-names-new-run'
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_unmapped_fleet_names.replay --core $Core --output $Out
```

输出目录必须尚不存在；默认使用 RC9 随附 JRE，可通过 `--java` 和 `--javac` 指定 Java 17 工具。`--static-only` 跳过原生探针和语义结果生成。结果、日志及独立覆盖层保留在输出目录，现有指针和旧 TEMP 只读。
