# RC9 非规则已映射新增待译词条导出

本包从 RC9 原版文件、仓库 `PARA_TRANZ_MAP` 与现行台账/隔离基线出发，复核并分流 138 个 RC9 非规则已映射新增词条键；只为 105 个新增待译或需语境复核的字段生成独立的 `stage: 0` 空译草稿，不写 `localization/`、`para_tranz/output/`、正式映射或平台数据。

## 分类汇总（合计 138 个新增映射键）

| 分类 | 数量 | 处置方式 | 说明 |
| --- | ---: | --- | --- |
| 已由既有脚本处理 | 2 | 去重不导出 | 与 `rc9_faction_new_fields` 重复 |
| 内部控制标记 / 纯数值占位 | 2 | 排除不导出 | 图鉴解锁开关与纯数字高亮参数 |
| 同源扩展 | 23 | 按回执和审计去向核实 | 8 格职级和装配，15 格图鉴和行星介绍 |
| 显示兼控制 | 6 | 保留原值 | Threat 舰船的 `text2` 参与英文判等 |
| 新增待译或复核字段 | 105 | 生成 `stage: 0` 空译 | 按项目既有 loader 与映射路径导出 |

## 导出明细（105 条 `stage: 0` 空译）

| 输出路径（相对输出目录） | 条数 | 覆盖内容 |
| --- | ---: | --- |
| `data/campaign/commodities.json` | 1 | `commodities.csv#parts$name`（`Domain-grade Parts`） |
| `data/hullmods/hull_mods.json` | 7 | `low_maintenance` 与 `manual_systems` 的 `name`/`short`/`desc`（6），`shrouded_lens$sModDesc`（1） |
| `data/weapons/weapon_data.json` | 2 | `heavymg$customPrimary`、`taclaser$customPrimary` |
| `data/strings/descriptions.json` | 71 | `parts` 资源说明（1）、`asteroid_base` 自定义说明（1）、`diktat_hector`/`diktat_achilles` 势力说明（2）、Askonia 行星状态描述（38：`planet_sindria_*` 8、`planet_cruor_*` 6、`planet_volturn_*$text3` 4、`planet_umbra_*` 10、`planet_nortia_*` 10）、图鉴新增条目（10：`cruor`、`distant_asteroid`、`marines_space_op`、`committee`、`base_interior` 各 `text1`/`text2`）、七子任务自定义说明（19：`sd7s_*`） |
| `data/config/custom_entities.json` | 5 | `$.asteroid_base.defaultName`、`$.asteroid_base.nameInText`、`$.asteroid_base.shortName`、`aOrAn`、`isOrAre` |
| `data/world/factions/default_ranks.json` | 7 | `$.ranks.{artificialIntelligence,fugitive}.name`、`$.posts.{personnelOfficer,underworldBoss,associate_academician,assistant_academician,exile}.name` |
| `data/variants/variants_combined.json` | 12 | `Mercenary`（4）、`Advanced`（3）、`Restricted`（2）、`Classified`（1）、`Command`（1）、`Executive`（1） |

其中 103 格为新增待译，另 2 格为语法留审。`AnalyzeEntityMissionIntel.createSmallDescription` 在自定义实体分支用 `getAOrAn()` 接目标名称，用 `getIsOrAre()` 连接短名与 `BreadcrumbSpecial.getLocatedString` 的位置文本。对应[扫描任务整句](../../../docs/paratranz/jar_v3_api_analyze_entity_evidence.tsv)仍待审核，不能仅凭 `an`、`is` 同形直接采用其他实体的「一处」「可能」。两格在草稿上下文中标记用途，不假设该任务必然选中此基地。

12 条新装配 `displayName` 中的 `Mercenary`、`Command`、`Executive` 虽在 Jar/职位词条中出现过相同英文，但属于军官类型、UI 页签或企业职级等不同语义场景，不能直接复用，按新装配显示名导出待译。

## 不导出的键清单（33 条）

### 1. 已处理去重（2 条）

| 原文文件 | 词条键 | 处理来源 |
| --- | --- | --- |
| `data/world/factions/diktat_achilles.faction` | `data/world/factions/diktat_achilles.faction$.displayName` | `para_tranz/temporary_scripts/rc9_faction_new_fields/entries.json` |
| `data/world/factions/diktat_achilles.faction` | `data/world/factions/diktat_achilles.faction$.displayNameWithArticle` | `para_tranz/temporary_scripts/rc9_faction_new_fields/entries.json` |

### 2. 内部控制标记与纯数值占位（2 条）

| 原文文件 | 词条键 | 原文 | 判定依据 |
| --- | --- | --- | --- |
| `data/strings/descriptions.csv` | `descriptions.csv#('distant_asteroid', 'GALLERY')$text3` | `unlocked` | `CodexDataV2$23.isLocked()` 检查 `getText3().toLowerCase().contains("unlocked")`，属内部解锁控制标记，不可翻译 |
| `data/weapons/weapon_data.csv` | `weapon_data.csv#taclaser$customPrimaryHL` | `3% \| 6% \| 8% \| 10% \| 4` | 纯数值与符号高亮参数，不含英文，`CsvFile` 自动判为 `stage: 1` 留空 |

### 3. 同文旧译来源（23 格复用，6 格保留英文）

`summary.json` 按实际输入层将下列各项标成 `candidate`、`verified_write` 或 `control_review`。前六格 `Unidentified Vessel` 的旧译只作来源见证，不能直接写回。

| 词条键 | 原文 | 同源旧译来源键（`para_tranz/output`） | 现有旧译 |
| --- | --- | --- | --- |
| `descriptions.csv#('skirmish_unit', 'SHIP')$text2` | `Unidentified Vessel` | `data/strings/descriptions.json` / `descriptions.csv#('aspect', 'SHIP')$text2` | `不明舰船` |
| `descriptions.csv#('overseer_unit', 'SHIP')$text2` | `Unidentified Vessel` | `data/strings/descriptions.json` / `descriptions.csv#('aspect', 'SHIP')$text2` | `不明舰船` |
| `descriptions.csv#('assault_unit', 'SHIP')$text2` | `Unidentified Vessel` | `data/strings/descriptions.json` / `descriptions.csv#('aspect', 'SHIP')$text2` | `不明舰船` |
| `descriptions.csv#('hive_unit', 'SHIP')$text2` | `Unidentified Vessel` | `data/strings/descriptions.json` / `descriptions.csv#('aspect', 'SHIP')$text2` | `不明舰船` |
| `descriptions.csv#('standoff_unit', 'SHIP')$text2` | `Unidentified Vessel` | `data/strings/descriptions.json` / `descriptions.csv#('aspect', 'SHIP')$text2` | `不明舰船` |
| `descriptions.csv#('fabricator_unit', 'SHIP')$text2` | `Unidentified Vessel` | `data/strings/descriptions.json` / `descriptions.csv#('aspect', 'SHIP')$text2` | `不明舰船` |
| `descriptions.csv#('skirmish_unit', 'SHIP')$text3` | `UNKNOWN ENTRY...` | `data/strings/descriptions.json` / `descriptions.csv#('aspect', 'SHIP')$text3` | `未知条目\n\n请注册您的速子科技数据平板以获得最新资讯与功能升级。` |
| `descriptions.csv#('overseer_unit', 'SHIP')$text3` | `UNKNOWN ENTRY...` | `data/strings/descriptions.json` / `descriptions.csv#('aspect', 'SHIP')$text3` | 同上 |
| `descriptions.csv#('assault_unit', 'SHIP')$text3` | `UNKNOWN ENTRY...` | `data/strings/descriptions.json` / `descriptions.csv#('aspect', 'SHIP')$text3` | 同上 |
| `descriptions.csv#('hive_unit', 'SHIP')$text3` | `UNKNOWN ENTRY...` | `data/strings/descriptions.json` / `descriptions.csv#('aspect', 'SHIP')$text3` | 同上 |
| `descriptions.csv#('standoff_unit', 'SHIP')$text3` | `UNKNOWN ENTRY...` | `data/strings/descriptions.json` / `descriptions.csv#('aspect', 'SHIP')$text3` | 同上 |
| `descriptions.csv#('fabricator_unit', 'SHIP')$text3` | `UNKNOWN ENTRY...` | `data/strings/descriptions.json` / `descriptions.csv#('aspect', 'SHIP')$text3` | 同上 |
| `descriptions.csv#('shrouded_vortex', 'SHIP')$text3` | `UNKNOWN ENTRY...` | `data/strings/descriptions.json` / `descriptions.csv#('aspect', 'SHIP')$text3` | 同上 |
| `descriptions.csv#('shrouded_tendril', 'SHIP')$text3` | `UNKNOWN ENTRY...` | `data/strings/descriptions.json` / `descriptions.csv#('aspect', 'SHIP')$text3` | 同上 |
| `descriptions.csv#('shrouded_eye', 'SHIP')$text3` | `UNKNOWN ENTRY...` | `data/strings/descriptions.json` / `descriptions.csv#('aspect', 'SHIP')$text3` | 同上 |
| `descriptions.csv#('shrouded_maelstrom', 'SHIP')$text3` | `UNKNOWN ENTRY...` | `data/strings/descriptions.json` / `descriptions.csv#('aspect', 'SHIP')$text3` | 同上 |
| `descriptions.csv#('shrouded_maw', 'SHIP')$text3` | `UNKNOWN ENTRY...` | `data/strings/descriptions.json` / `descriptions.csv#('aspect', 'SHIP')$text3` | 同上 |
| `descriptions.csv#('planet_volturn_achilles', 'CUSTOM')$text1` | `Volturn possesses...` | `data/strings/descriptions.json` / `descriptions.csv#('planet_volturn', 'CUSTOM')$text1` | RC8 `planet_volturn` 首段旧译 |
| `descriptions.csv#('planet_volturn_church', 'CUSTOM')$text1` | `Volturn possesses...` | `data/strings/descriptions.json` / `descriptions.csv#('planet_volturn', 'CUSTOM')$text1` | RC8 `planet_volturn` 首段旧译 |
| `descriptions.csv#('planet_volturn_persean', 'CUSTOM')$text1` | `Volturn possesses...` | `data/strings/descriptions.json` / `descriptions.csv#('planet_volturn', 'CUSTOM')$text1` | RC8 `planet_volturn` 首段旧译 |
| `descriptions.csv#('planet_volturn_indie', 'CUSTOM')$text1` | `Volturn possesses...` | `data/strings/descriptions.json` / `descriptions.csv#('planet_volturn', 'CUSTOM')$text1` | RC8 `planet_volturn` 首段旧译 |
| `data/world/factions/default_ranks.json$.ranks.criminal.name` | `Criminal` | `data/world/factions/default_ranks.json$.posts.criminal.name` | `罪犯` |
| `data/world/factions/default_ranks.json$.posts.gammaCore.name` | `Gamma Core` | `data/campaign/commodities.json` / `commodities.csv#gamma_core$name` | `Gamma 核心` |
| `data/world/factions/default_ranks.json$.posts.betaCore.name` | `Beta Core` | `data/campaign/commodities.json` / `commodities.csv#beta_core$name` | `Beta 核心` |
| `data/world/factions/default_ranks.json$.posts.alphaCore.name` | `Alpha Core` | `data/campaign/commodities.json` / `commodities.csv#alpha_core$name` | `Alpha 核心` |
| `data/variants/grendel_Assault.variant$.displayName` | `Assault` | `data/variants/variants_combined.json` / `aurora_Assault` | `突击`（已有 32 条） |
| `data/variants/grendel_Support.variant$.displayName` | `Support` | `data/variants/variants_combined.json` / `aurora_Support` | `支援`（已有 27 条） |
| `data/variants/hyperion_Starting.variant$.displayName` | `Custom` | `data/variants/variants_combined.json` / `apogee_Starting` | `特装`（已有 15 条） |
| `data/variants/mudskipper2_Starting.variant$.displayName` | `Custom` | `data/variants/variants_combined.json` / `apogee_Starting` | `特装`（已有 15 条） |

## 复跑与验证

从仓库根目录运行（输出目录必须位于系统 `TEMP` 下且尚不存在）：

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$Core = 'F:/Game/Starsector/0985-RC9/starsector-core'
$Pointers = Join-Path $env:TEMP 'starsector-rc9-remaining-data-f531f795'
$Candidate = (Get-Content -Encoding utf8 "$Pointers/checked-data-layer-pointer.txt").Trim()
$Audit = (Get-Content -Encoding utf8 "$Pointers/checked-data-audit-pointer.txt").Trim()
$Out = Join-Path $env:TEMP 'rc9-nonrule-new-terms-draft'
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_nonrule_new_terms.export `
  --core $Core `
  --candidate $Candidate `
  --audit $Audit `
  --output $Out
```

运行隔离单元测试与负向控制：

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
uv run --project para_tranz --locked python -X utf8 -m unittest para_tranz.temporary_scripts.rc9_nonrule_new_terms.test_export
```
