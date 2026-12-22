# RC9 技能范围与舰壳称谓隔离候选

重放时读取当前 DATA 和 FORMAL，只读核对 RC8 原文、旧译、RC9 原版和 DATA 基线。清单覆盖 14 个技能范围字段及 5 个舰壳称谓，18 项沿用旧译试写；`neural_link.skill$.scopeStr` 的旧译含“船插”，留审并保持原文。逐项原文、译文和处置见 `dispositions.tsv`，可执行清单见 `manifest.py`。

## 单资源根验证

在仓库根运行以下命令，`$Out` 须为 TEMP 下尚不存在的目录：

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_unmapped_skill_skin19.replay --single-root --output $Out
uv run --project para_tranz --locked python -X utf8 -m unittest para_tranz.temporary_scripts.rc9_unmapped_skill_skin19.test_skill_skin19
```

此模式按完整文件替换。以已封签 DATA 的文件清单和内容为基线，`overlay/` 新增 11 个完整技能文件，改动 5 个已有皮肤文件，其他文件逐字节不变。`base-root/data` 和 `candidate-root/data` 分别以原版为底合成，每次只注册一个资源根。不能将这里的完整技能文件作为第二个资源根加载，否则会重复追加 `effectGroups`。`review/data/characters/skills/skills_combined.json` 单列 `neural_link` 的 `stage: 0` 空译草稿，不属于覆盖层。正式映射尚未包含该字段。

RC9 随附 JRE 与审校 Jar 原生核对 12 个技能、4 个基础舰壳、5 个皮肤；技能效果、内置插件和内置武器保持原版。两个独立 JVM 通过 `VerifyRankVariantNative` 比较 724 个装配的快照：只有相关 12 个装配的舰级及合成称谓变化，`mudskipper2_Starting` 显示「弹涂鱼 Mk.II 级 特装 护卫舰」。原生探针中 `flare`、`module_hightech_decor` 缺少船体表记录的日志在原版、基线与候选均有。未启动完整客户端或实际存档。

## 多资源根对照

省略 `--single-root` 可复现多资源根诊断，技能文件只含标量，禁止用作整文件替换。此时 5 个皮肤在 DATA 基线就重复添加内置插件，候选与基线相同，不能把多根结果当作上线验证。两种模式均不改 live 指针、游戏或正式资源；独立台账不重复计入 17,847 条数据或 12,518 条 Jar 盘点。
