# RC9 Volturn 神殿入口两键选项（#1736/#1737）

## 范围与固定候选

- 目标键：`rules.csv#lppVolturnShrineOption$options`（#1736）、`rules.csv#lppVolturnShrineOptionAgain$options`（#1737）。
- 固定改写：保留 RC9 优先级 `21` 与动作 ID `lpp_volturnVisitStart`，仅将标签 `Take a shuttle to visit the Luddic shrine` 替换为 `乘坐穿梭机前去拜访卢德圣地`（详见 [rows.json](rows.json)）。
- 保持未登记、未写入：`rules.csv#lppVolturnShrineOptionPostLPP$options`（#1738）保持 `pending`，不写入 `RELOCATED`、核销或回执。
- 正式审计守卫：`para_tranz.temporary_scripts.audit_rc9_data_dispositions.verify_volturn_shrine_options` 同时允许既有无回执数据层与带双键回执的候选层，拒绝移除回执但保留字段译文、错误控制字段、错误优先级/ID/标签及 `#1738` 现身或登记。

## 可复跑隔离入口

在仓库根目录执行完整三端与正式对账复跑（含三端派发、502 条加载期同形 `WARN`、`stock→baseline`、`baseline→candidate` 与 `stock→candidate` 原生全表读回；输出目录必须位于 `$env:TEMP` 且尚不存在；不改写主库、正式 `localization/` 或实时指针）：

```powershell
.\para_tranz\temporary_scripts\rc9_volturn_options\replay.ps1 -Out "$env:TEMP\全新目录名"
```

若仅复核候选生成、三向字段差分、正式对账、2,039 条首遍历史回执与 `#10036`/`#13089` 保留（跳过已完成的原生 JVM 派发与全表回读），可附加 `-SkipNative`；指针已推进后复跑时，须传入合并前基线（如 Elek 基线层与审计目录）`-BaselineLayer` 与 `-BaselineAudit`：

```powershell
.\para_tranz\temporary_scripts\rc9_volturn_options\replay.ps1 -Out "$env:TEMP\全新目录名" -BaselineLayer $ElekLayer -BaselineAudit $ElekAudit
.\para_tranz\temporary_scripts\rc9_volturn_options\replay.ps1 -Out "$env:TEMP\全新目录名" -SkipNative
```
