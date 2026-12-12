# RC9 `events/sd/` 与 `SDR_CMD` 可见词条核验及隔离导出

本包针对 Windows 0.98.5a-RC9 原版 `starfarer.api.jar` 中新增的 `com/fs/starfarer/api/impl/campaign/intel/events/sd/` 全部 82 个类与 `com/fs/starfarer/api/impl/campaign/rulecmd/SDR_CMD.class`（共 83 个类、839 个 `String` 引用常量）做字节码与官方源码调用点核验，对照 RC8 原版、仓库 `para_tranz_map.json`、`para_tranz/output/` 及 `formal` 只读基线，生成适配既有 `para_tranz.jar_loader` 的隔离映射增量与 `stage: 0` 空译 JSON，只输出到新建系统 `TEMP` 目录。

`combined/starfarer.api.json` 为 `stage0/` 的 211 条和 `reuse/` 的 1 条的不重复并集。词条使用 `版本：0.98.5a-RC9 词条格式：v2`，不分配正式 v3 ID。仅在独立单线程命令内临时切换两个 Jar loader 的目标版本，结束即恢复；仓库 RC8 配置不直接消费此包。验证包括 Tiny 类名反查、正式普通回执与原译比对、83 个目标类与隔离基线逐字节相等、错版拒绝、空译无变化、合并后仅改 `AchillesForces` 常量 279，以及 212 个哨兵往返和 `javap` 检查。

## 盘点与分类统计

- **基线对照结果**：RC8 `original/starfarer.api.jar`、仓库 `para_tranz_map.json`、`para_tranz/output/starfarer.api.json` 与 `formal`（`starfarer.api.jar.tsv`、`starfarer.api.jar.held.tsv`、`rc9-new-keys.tsv`、`jar-all-dispositions.tsv`）对上述 83 个类均为 0 收录。
- **类级分布（83 个类）**：61 个类含可见待译词条；8 个为仅由 `askoniaCrisis2.csv` 中 `DEVsdseOptions*` 调试规则触发的测试因子类（`SDDTestDevastationFactor`、`SDDTestDevastationSubFactor`、`SDRTestAchillesFactor`、`SDRTestHectorFactor` 及其 `$1` 内部类）；14 个为纯内部结构/枚举/纯控制类（含 0 常量类与 `Stage`/`StandoffWinner`/`ShipsDestroyedType` 等枚举类）。
- **常量级分类（839 个被 `CONSTANT_String` 引用的 UTF-8 常量）**：

| 分类 | 数量 | 处置方式 | 说明 |
| --- | ---: | --- | --- |
| 可见新增/复用词条 | 212 | 211 条空译，1 条复用 | 全部唯一出现（`occurrence_total = 1`），无 `extra_ref` 冲突 |
| 内部 ID / 内存键 / 资源名 | 507 | 排除 | `$sdr_*`/`$sdse_*`/`$anh_*` 内存标志、势力/市场/船体/技能/贴图/对话触发器 ID |
| 人名保留原文 | 31 | 排除 | 依据 [format_standard.md](../../../docs/paratranz/format_standard.md) 保留人名英文：4 处 `setLast` 姓氏（`Andrada`/`Hannan`/`Kato`/`Yaribay`）与 27 处纯人名 `addPara` 高亮实参 |
| 调试日志输出 | 30 | 排除 | `SDResolution.endStandoffInAskonia` 开发模式统计转储与 `SDR_CMD.doHyderDecision` `log.info` |
| 命令分发动作名 | 24 | 排除 | `SDR_CMD.execute` 动作分支匹配键（如 `updateARCeffects`、`doHyderDecision`） |
| 枚举元信息常量 | 15 | 排除（不可替换） | `SDDevastation$Stage`、`SDResolution$Stage`、`SDResolution$StandoffWinner`、`SDShipsDestroyedFactor$ShipsDestroyedType` 枚举名称，含 `extra_ref` |
| DEV 测试类常量 | 14 | 排除 | 仅用于 `DEVsdseOptions*` 测试因子的标题与提示 |
| 控制判等字符串 | 3 | 排除 | `SDDevastation`/`SDResolution` 中 `.getName().toLowerCase().contains("lion's guard")`（2）及 `contains("navigation")`（1） |
| 纯空白分隔符 | 3 | 排除 | `SDDFuelFactor`、`SDDHighCommandFactor`、`SDDInstabilityFactor` 中 `getOnOrAt()` 后的单空格 `' '` |

## 重点范围：ANH 关联因子与动荡来源

### 1. ANH 关联因子及 `$1` Tooltip 内部类（29 条导出）

`ANHcheckSDRupdate` 通过 `SDR_CMD` 更新的 4 个叛军因子及其 `$1` 内部类均已收录（共 29 条词条），涵盖 `getDesc` 标题与 `$anh_missionCompleted` / `$anh_handedOverEveryone` / `$anh_handedOverRobedMan` 门控分支段落及高亮：

| 类路径 | 导出条数 | 核心可见内容 |
| --- | ---: | --- |
| `SDDInsurgentARCFactor` + `$1` | 9 | `ARC insurgency`、基地说明与青年飞行员支线（`mop-haired youth` 及高亮 `youth`） |
| `SDDInsurgentVSDCFactor` + `$1` | 7 | `VSDC uprising`、基地说明与退役将军支线（`retired general` 及高亮） |
| `SDRInsurgentACAFactor` + `$1` | 7 | `Charterist raiding in Askonia`、中立阻碍说明与青年飞行员支线（`youth`） |
| `SDRVolturnVSDCFactor` + `$1` | 6 | `VSDC uprising on Volturn`、说明段落与经验丰富军官支线（`experienced officer`） |

### 2. 动荡来源（`RecentUnrest` 与燃料短缺修正）

| 来源类 | 条数 | 原文 | 关联说明 |
| --- | ---: | --- | --- |
| `SDR_CMD` | 4 | `ACA insurgent activity`、`ARC insurgent activity`、`VSDC insurgent activity`、`insurgency` | 前三项对应 `addACAStartUnrest`/`addARCStartUnrest`/`addVSDCStartUnrest`，后一项为 `addSDInsurgentActivity` 缺省原因；前两项并与 `askoniaCrisis2.csv` / `rules.csv` 共用 |
| `SDFuelShortage` | 2 | `Outbreak of civil war in the Sindrian Diktat`、`Sindrian Diktat civil war` | 前者为 `RecentUnrest` 来源，后者为全星域燃料可用性临时减成标签 |
| `SDResolution` | 15 | `de-Andradification campaign`、`League-sponsored counter-insugency` 等 | 结局清算写入 Sindria / Volturn / Cruor / Nortia / Umbra 的 `RecentUnrest` 原因（保留原版 `insugency` 拼写） |

## 复用与留审清单

导出同时在 `checklists/` 下生成 `excluded_items.{json,tsv}`（627 条）、`reusable_items.{json,tsv}`（5 条）与 `review_hold_items.{json,tsv}`（16 条）。

1. **安全复用候选（1 条独立 + 4 条耦合高亮词）**：
   - 独立安全复用：`AchillesForces.class` 的 `preparing for departure` 与 RC8 `GenericRaidFGI.class` 及 `formal` `starfarer.api.jar#003755`（「准备启程」）调用语义完全一致，在 `reuse/` 标为 `stage: 1`，不进入 `stage0/`。
   - 耦合术语参考：`High Command`（「最高指挥部」，`starfarer.api.jar#003136`）、`Ragnar Complex`（「Ragnar 综合设施」，`Valhalla.java`）、`Tri-Tachyon`（「速子科技」）、`Sindrian Diktat`（「辛达强权」）均有既有译名，但作为段落高亮实参，必须随所属段落一并审核译出。
2. **留审与兼容风险重点（16 条）**：
   - **英文控制判等风险（3 处）**：`SDDevastation` 与 `SDResolution` 的 `lion's guard`（`lions_guard.faction` 已译为「狮心卫队」）及 `SDResolution` 的 `navigation`（`Askonia.java` 已将导航浮标译为「Salus 导航浮标」）。这些常量已排除在翻译映射之外，后续迁移时需评估是否补充字节码双判。
   - **高亮实参耦合与原版瑕疵**：`SDRHyderFactor$1` 高亮参数 `Oxana Hyder'` 多出末尾单引号（同段另有 `Executor.This` 缺空格）；`SDRArroyoFactor$1` 含所有格高亮 `Hector's`、`Achilles'`；翻译时须将高亮词对齐中文正文，避免高亮失效。
   - **伪复用警示**：`SDRPlayerColonyFactor$1` 的 `significant`、`SDDevastation` 与 `SDStationDestroyedFactor` 的 ` destroyed` 虽在旧包出现过相同英文，但语境或拼接结构不同，禁止盲目套用旧译。
   - **`getOnOrAt()` 拼接与原版拼写**：`SDDFuelFactor`、`SDDHighCommandFactor`、`SDDInstabilityFactor` 依赖 `Market.getOnOrAt()`（中文 `formal` 返回空串），且 `SDDHighCommandFactor$1` 传入 `market.getName()` 却未在串中写 `%s`；`SDResolution` 保留原版拼写 `League-sponsored counter-insugency`。

## 复跑与测试命令

在仓库根目录执行导出与往返验证（`--output` 须位于系统 `TEMP` 子目录下且尚不存在）：

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$Out = Join-Path $env:TEMP ('rc9-sd-event-terms-' + [guid]::NewGuid().ToString('N'))
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_sd_event_terms.export --output $Out
```

运行单元测试、往返可消费性校验及负向控制：

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
uv run --project para_tranz --locked python -X utf8 -m unittest para_tranz.temporary_scripts.rc9_sd_event_terms.test_export
```
