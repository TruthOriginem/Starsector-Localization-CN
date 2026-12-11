# RC9 任务难度 14 条旧译

根据[映射外明细台账](../../../docs/paratranz/data_migration_unmapped_reconciliation.tsv)原样恢复 RC8 的「简单」「中等」「困难」「不可能」「无法预估」，覆盖 RC9 `mission_list.csv` 的全部 14 个在役任务。仅在已有 `descriptor.json` 映射中增加 `$.difficulty`，原有 14 条标题导出不变；没有需新译的难度词条。

`SpecStore.Õ00000(ResourceLoaderState)` 从描述文件把 `difficulty` 读为字符串，`title.Object.N` 原样储存。核对当前四 Jar 的类引用与调用点后，`title.Object.I` 是唯一调用该字段 getter 的外部类，直接将其拼入任务卡片文本，没有难度枚举解析或据此配色。探针调用实际任务规格装载器，不调用任务脚本或打开游戏界面。

从仓库根目录复跑，`$Out` 必须是尚不存在的 TEMP 子目录：

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_mission_difficulty.replay --core <RC9的starsector-core> --output $Out
```

重放逐项核对 RC8 原文与旧译、RC9 原版与现行 DATA，单格替换后可逐字节还原；零重叠于 DATA 回执、AUDIT 处置和 FORMAL 旧台账。三层各由 RC9 随附 JRE 原生回读 14 项，候选与 DATA 的任务 ID、顺序、标题、简报、图像路径和脚本路径均相同，只有难度变化。`overlay/` 是叠加到现行 DATA 之上的独立候选，`mission_descriptor_combined.json` 是隔离词条导出。未改现行指针、正式汉化、仓库导出文件或平台；完整客户端任务卡片显示仍待验收。
