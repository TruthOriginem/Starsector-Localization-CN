# RC9 `descriptions.csv` 15 个非规则同源扩展目标复用与原生验证

本包核查并实现 `data/strings/descriptions.csv` 中 15 个 RC9 非规则新增目标对正式 RC8 旧译的隔离复用、审计守卫与原生读取消费验证。

## 核查与复用明细（2 源键对应 15 格，另留审 6 格）

| 源键 | 盘点号 | 目标范围 | 原文与正式 RC8 旧译 | 原生消费与负控见证 |
| --- | --- | --- | --- | --- |
| `descriptions.csv#('aspect', 'SHIP')$text2` | `#15289` | Threat 6 船 `$text2`：`skirmish_unit`、`overseer_unit`、`assault_unit`、`hive_unit`、`standoff_unit`、`fabricator_unit` | `Unidentified Vessel` 保留英文，旧译 `不明舰船` 暂不写入 | 6 船均带 `limited_tooltip_if_locked`；未解锁时 `supersuper$1`、`CodexDataV2.createTempFleetMemberEntry` 与 `combat.ooOO.V$1` 读取 `getText2()`（RC9 新填英文会屏蔽 Jar 内置中文兜底）；`shrouded_*$text2` 维持 `不明物体` 不受影响 |
| `descriptions.csv#('aspect', 'SHIP')$text3` | `#15290` | Threat 6 船 + Shrouded 5 船（`shrouded_vortex`、`shrouded_tendril`、`shrouded_eye`、`shrouded_maelstrom`、`shrouded_maw`）`$text3`（共 11 项） | `UNKNOWN ENTRY\n\nPlease register your Tri-Tachyon datapad to receive the latest news and updates.` -> `未知条目\n\n请注册您的速子科技数据平板以获得最新资讯与功能升级。` | 11 船均带 `limited_tooltip_if_locked`；未解锁时 `supersuper$1`、`CodexDetailPanel` 与 `combat.ooOO.V$1` 读取 `getText3()`；RC8 中 Threat/Shrouded 这两列为空，RC9 新增后须同步复用旧译；`ziggurat$text3` 与各船 `$text1` 保持不变 |
| `descriptions.csv#('planet_volturn', 'CUSTOM')$text1` | `#14724` | Volturn 4 结局变体 `$text1`：`planet_volturn_achilles`、`planet_volturn_church`、`planet_volturn_persean`、`planet_volturn_indie` | `Volturn possesses a thick atmosphere over a world-sea...` -> `Volturn 是一个拥有浓厚大气层的海洋世界……` | `SDResolution` 按 Askonia 僵局结局设置 `customDescriptionId`；战役行星悬停提示 `ui.impl.return.o00000(CampaignPlanet)`、情报行星面板 `campaign.ui.intel.J` 与 `PrintDescription 1` 均读取 `CUSTOM$text1`；各变体 `$text2` 为空、`$text3` 保留独立结局英文待译 |

`ui.impl.L$1.createImpl` 在字节码偏移 533 至 557 将 `text2` 转为小写，与 `unidentified vessel` 判等后改读 `text3`。替换为中文会改变这条路径。6 个 Threat `text2` 同时用于显示和控制，保留原值并由守卫拒绝误写，待核实消费者兼容方案。既有 `aspect` 等旧键的同类风险须另外核查。

共享审计通过 `DESCRIPTION_EXTENDED` 和 `verify_audit_layer` 按 `(id, type)` 复合主键对照全部差分与回执；15 格同时存在或同时缺席，不双计旧键。

## 复跑、原生验证与测试命令

以下输出目录须为系统 `TEMP` 下尚不存在的目录，且不改动基线、`starsector-core`、主树或活动指针：

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$Core = 'F:/Game/Starsector/0985-RC9/starsector-core'
$Base = Join-Path $env:TEMP 'rc9-sd-liar-retire-156f4e25\candidate'
$Inv = Join-Path $env:TEMP 'starsector-rc9-use-audit-863c4949\data-inventory-checked\data-audit.json'
$Formal = Join-Path $env:TEMP 'rc9-xp-formal-111e78d7-7b683554\bundle\formal'

# 1. 可复跑、幂等、可逆的隔离 replay（验证与审计对账）
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_description_extensions.replay `
  --base $Base `
  --stock "$Core/data/strings/descriptions.csv" `
  --inventory $Inv `
  --output (Join-Path $env:TEMP 'rc9-description-extensions-replay')

# 2. 原生 SpecStore / LoadingUtils 回读、PrintDescription 与 ship_data 消费探针
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_description_extensions.native `
  --base $Base `
  --candidate (Join-Path $env:TEMP 'rc9-description-extensions-replay\candidate') `
  --stock "$Core/data/strings/descriptions.csv" `
  --formal $Formal `
  --output (Join-Path $env:TEMP 'rc9-description-extensions-native')

# 3. 隔离单元测试（含一源多目标不双计、错路径拦截、幂等与字节可逆）
uv run --project para_tranz --locked python -X utf8 -m unittest para_tranz.temporary_scripts.rc9_description_extensions.test_batch -v
```
