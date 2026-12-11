# RC9 势力显示字段隔离候选

本批覆盖映射外对账中的 63 项 `.faction` 显示字段，不含 `fleetTypeNames`。其中 37 个职位及 14 个军衔沿用 RC8 同键旧译，形成独立 TEMP overlay；其余 12 项留审，不写入候选。

| 字段 | 数量 | 处置 |
| --- | ---: | --- |
| `ranks.posts.*.name` | 37 | 隔离已验证 |
| `ranks.ranks.*.name` | 14 | 隔离已验证 |
| `entityNamePrefix` | 3 | 留审 |
| `personNamePrefix` | 5 | 留审，`remnants` 空旧译不得复制 |
| `fleetCompositions.*.displayName` | 4 | 留审 |

盘点清单保存在 `para_tranz/temporary_scripts/rc9_faction_display63/cohort.json`。脚本先核对映射外台账中 63 项的键与旧端文本，写入前再逐项核对 RC8 原文和译文、RC9 原版及 DATA 基线，检查目标键不与 DATA 已验证记录、17,847 项审计和 12,518 项 Jar 台账重叠。候选保留 DATA 的 674 个文件，仅 7 个势力文件发生变化；语义差异仅包含 51 个目标叶，替换逆向恢复后与基线逐字一致。全部检查通过且起止 live 指针一致后，输出目录才生成 `VERIFIED.txt`。

先以路德教之径的 8 个键验证，再扩展至全部 51 项。原生探针通过真实 RC9 `SpecStore` 读取基线及候选，再通过 `Faction.getPost` 和 `Faction.getRank` 分别验证每项；7 个势力各验证一项职位及一项军衔默认回退，共 14 项。`baseCommander` 与 `stationCommander` 虽同为 `Shepherd-militant`，分别读回“牧师-斗士”和“牧羊人-斗士”。探针使用最小战役环境与设置代理，预先加载武器、舰壳、变体、战机和商品；未启动游戏或使用存档。加载时报告 `flare`、`module_hightech_decor` 缺少舰船数据行，以及 `lightmortar_fighter` 缺少武器规格，两组均完成验证。

在仓库根目录复跑，输出必须是 TEMP 下尚不存在的目录：

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_faction_display63.replay --pilot --output "$env:TEMP\rc9-faction-pilot-new"
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_faction_display63.replay --output "$env:TEMP\rc9-faction-full-new"
uv run --project para_tranz --locked python -X utf8 -m unittest para_tranz.temporary_scripts.rc9_faction_display63.test_replay
```

`manifest.json` 记录原生验证项及期望值，`native-baseline.log` 和 `native-candidate.log` 保存读回结果。专项测试覆盖同原文不同键、非目标键、原文漂移及空译拒绝。前缀和编制名称仍缺少消费位置、空格拼接或运行时覆盖行为的证明，不纳入试写。共享映射、主台账和正式汉化文件保持只读。
