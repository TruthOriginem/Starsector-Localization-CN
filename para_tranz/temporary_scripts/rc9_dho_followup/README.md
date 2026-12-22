# RC9 `gaDHOjustFoundArrayStartDeniedE`、`gaDHOjustFoundArray3alt1` 与 `gaDHOjustFoundArrayEndElekB` 同源扩展试写

本包按 `audit_rc9_data_dispositions.EXTENDED` 一源多目标机制，将 RC8 既有五格旧译扩展写入 RC9 新增的拒绝提议后先发现阵列分支：

| 源键 | 盘点号 | 目标键 | 字段内容 | 保持不变的关键行为 |
| --- | --- | --- | --- | --- |
| `rules.csv#gaDHOjustFoundArrayStart$script` | `#13017` | `rules.csv#gaDHOjustFoundArrayStartDeniedE$script` | `AddText "常规扫描显示该传感器阵列已被改装。"` | `ShowDefaultVisual`、`PrintDescription 1`、`$text` 四空换行 `\n\n\n\n` |
| `rules.csv#gaDHOjustFoundArrayStart$options` | `#13018` | `rules.csv#gaDHOjustFoundArrayStartDeniedE$options` | `gaDHO_justFoundArray0:调查改装部件` / `100:defaultLeave:离开` | 选项 ID 与优先级 `100:` |
| `rules.csv#gaDHOjustFoundArray3e1$options` | `#13028` | `rules.csv#gaDHOjustFoundArray3alt1$options` | `gaDHO_justFoundArray3e2:继续` | 拒邀与完成前置任务两条路径均接入 `gaDHOjustFoundArray3e2` |
| `rules.csv#gaDHOjustFoundArrayEndElek$text` | `#13036` | `rules.csv#gaDHOjustFoundArrayEndElekB$text` | “深渊不容轻视……”全段译文 | 段落结构与原文一致 |
| `rules.csv#gaDHOjustFoundArrayEndElek$options` | `#13037` | `rules.csv#gaDHOjustFoundArrayEndElekB$options` | `defaultLeave:离开` | `$script` 完整保留 `$global.gaDHO_arrayFirstThenElek = true`、`unset $global.gaDHO_rejectedOffer`、`$global.gaDHO_rejectedOfferChangedMind = true` 与 `Call $global.gaDHO_ref updateStage` |

- 审计与守卫：五条目标回执必须同时存在或同时缺席，全部归并到各自源键的 `additional_targets`，不双计旧键，不放宽既有 `rc9_dho_array` 三分支守卫。
- 拒邀后的 `3alt1` 正文及 `5alt` 混合选项按 RC9 原文导出待译。分别核对拒邀、完成前置任务和二者均未满足的分支；两条件同时成立时同分，不假定唯一胜者。
- 未启动完整游戏客户端或加载真实存档，原生探针以隔离 `Rules` 装载、代理面板及 `GADetectHyperspaceOddity` 子类验证规则派发与阶段迁移。

## 隔离重放

下列命令使用同一基底，输出目录均须为尚不存在的 TEMP 子目录，且不修改主树、旧 TEMP 产物及 live 指针：

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_dho_followup.replay `
  --base "<candidate-dir>" `
  --stock "F:/Game/Starsector/0985-RC9/starsector-core/data/campaign/rules.csv" `
  --inventory "<data-audit.json>" `
  --output "$env:TEMP\rc9-dho-followup-replay"
```

## 隔离全量对账校验

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.audit_rc9_data_dispositions `
  --inventory "<data-audit.json>" `
  --layer "$env:TEMP\rc9-dho-followup-replay\candidate" `
  --stock "F:/Game/Starsector/0985-RC9/starsector-core/data/campaign/rules.csv" `
  --output "$env:TEMP\rc9-dho-followup-audit"
```

## 原生读取与正负控探针

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_dho_followup.native `
  --base "<candidate-dir>" `
  --candidate "$env:TEMP\rc9-dho-followup-replay\candidate" `
  --stock "F:/Game/Starsector/0985-RC9/starsector-core/data/campaign/rules.csv" `
  --formal "<formal-bundle-dir>" `
  --output "$env:TEMP\rc9-dho-followup-native"
```
