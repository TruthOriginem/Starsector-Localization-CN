# RC9 `Call <ref> showMap` 脚本显示参数守卫与隔离重放

本包核验 `B3_pending_script_Call_showMap_only`（57 条）及排除项（`other_team=True`、`#7221`、`#7233`、`#8407`、`#9062`），对通过守卫的 **56 条**仅改 `Call <ref> showMap "..."` 显示参数的词条原样复用 RC8 译文，并将不准确的 **1 条**留待审：

- **批准写入（56 条）**：见 [manifest.json](manifest.json)。覆盖 25 个 `BaseHubMission` 派系/学院/酒吧任务前缀，保持控制字段、高亮命令、`$ref`、`$变量` 边界与顺序、非 `showMap` 脚本行及其余列不变。
  - 原生消费路径：`Rules` 在装载脚本时对每行执行 `.trim()`（忽略引号闭合后的尾随空白，如 `#8584`、`#8589`、`#8620`、`#8623`），随后 `CallEvent` 经 `BaseHubMission.callEvent("showMap", ...)` 调用 `Misc.Token.getStringWithTokenReplacement` 与 `Misc.replaceTokensFromMemory` 解析 `$变量`，再交由 `VisualPanelAPI.showMapMarker` 与 `com.fs.starfarer.coreui.oOOO.Y` 渲染地图标记标题。
- **留待审（1 条）**：`#9339`（`rules.csv#ddroOfferTextContact1$script`）。原文参数为 `"Destination: $ddro_systemName"`，RC8 旧译误作 `"目标：$ddro_systemName "`，与同任务 `#9336 ddroOfferTextBar1` 及其余 15 条 `Destination:` 词条的 `"目的地："` 不一致；按不自译原则留待审，待平台修正。
- **排除项**：`other_team=True`（由各自团队/专项分支处理）及 `#7221`、`#7233`、`#8407`、`#9062`（混合或注释行脚本）均保持原版状态与未写入回执。

## 单元与集成测试

```powershell
uv run --project para_tranz --locked python -X utf8 -m unittest para_tranz.temporary_scripts.rc9_showmap_titles.test_batch
```

## 隔离重放

下列命令使用固定基底与 USE 盘点/正式包，输出目录必须为 `TEMP` 下尚不存在的目录，不改主树、指针、旧 `TEMP`、游戏或平台：

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_showmap_titles.replay `
  --base "$env:TEMP\rc9-dho-followup-publish-8bd69f7b\candidate" `
  --stock "F:/Game/Starsector/0985-RC9/starsector-core/data/campaign/rules.csv" `
  --inventory "$env:TEMP\starsector-rc9-use-audit-863c4949\data-inventory-checked\data-audit.json" `
  --output "$env:TEMP\rc9-showmap-titles-replay"
```

## 隔离全量对账校验

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.audit_rc9_data_dispositions `
  --inventory "$env:TEMP\starsector-rc9-use-audit-863c4949\data-inventory-checked\data-audit.json" `
  --layer "$env:TEMP\rc9-showmap-titles-replay\candidate" `
  --stock "F:/Game/Starsector/0985-RC9/starsector-core/data/campaign/rules.csv" `
  --output "$env:TEMP\rc9-showmap-titles-audit"
```

## 原生全表回读与定向正负控

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_showmap_titles.native `
  --base "$env:TEMP\rc9-dho-followup-publish-8bd69f7b\candidate" `
  --candidate "$env:TEMP\rc9-showmap-titles-replay\candidate" `
  --stock "F:/Game/Starsector/0985-RC9/starsector-core/data/campaign/rules.csv" `
  --formal "$env:TEMP\rc9-xp-formal-111e78d7-7b683554\bundle\formal" `
  --output "$env:TEMP\rc9-showmap-titles-native"
```
