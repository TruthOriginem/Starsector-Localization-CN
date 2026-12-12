# RC9 同源脚本核验与隔离复用

按[清单](manifest.json)逐项核对 19 格旧译。15 格逐字复用，4 格保留 RC9 原文和 `pending` 状态。`#1357`、`#7440`、`#7443` 仅进入主表 `recheck`，按 `stage:0` 空译交审；`#7446` 不导出。原生探针核对再次查验时的两行警告，以及获取数据前后 `$transmitNoun` 的不同值和相同的故事日志。

## 包内结构

- [manifest.json](manifest.json)：离线固化 19 项核查清单（15 `approved` + 4 `held`），记录控制字段、派发链、可见性、现有锁与留审依据。
- [guards.py](guards.py)：按命令族细化的逐行守卫（`wait_assignment`、`addtext_story_option`、`set_option_text`、`make_other_fleet_do_thing`、`set_story_option`、`apply_cr_damage`、`show_map_marker`）、主表互斥校验（兼容未导出复审的旧基底，已导出时要求三格同时出现且为空译）、`verify_overlay` / `verify_audit_overlay`（支持全旧未落层 `False` 与核准已落层 `True`，拒绝部分回执、留审写入与控制/译文漂移，不锁同行旁列或覆盖文件总数）及 `audit_incremental` 增量对账入口。
- [replay.py](replay.py)：支持显式 `--base`的新 `TEMP` 可逆幂等隔离重放入口，内置非 UTF-8 代理字节拒绝、逐字节逆向还原与全量对账验证。
- [native.py](native.py) 与 [VerifyScriptFollowupReuseNative.java](VerifyScriptFollowupReuseNative.java)：RC9 原生全表回读（`VerifyRc9DisplayBodyReadback`）及 10,627 条规则 `Rules.o00000` 加载、AST 结构对等、真实触发派发与正负控验证。
- [test_batch.py](test_batch.py)：完全隔离单元测试，覆盖 19 项清单不变量、7 类命令守卫负控、部分回执与漂移拒绝、后继基底兼容重放与增量对账。

## 核查处置汇总（15 核准复用 / 4 单独留审）

### 1. 核准原样复用（15 项，`verified_write`）

| 盘点索引 | 规则键 | 命令族 | 核准依据摘要 |
| ---: | --- | --- | --- |
| `1207` | `rules.csv#customsInspectionAgree$script` | `Wait` + `GiveOtherFleetAssignment` | `ciAgree` 派发可达；`"扫描中..."` 与 `"执行海关检查中"` 仅作进度条/舰队行动显示；控制与数值不变 |
| `1351` | `rules.csv#tOffPatrolOpenComm$script` | `AddText` + `SetStoryOption` | 保留 `\"` 与 `$faction`；`avoid_scan` 日志 `"说服对方以避免货物扫描"` 合规；同行 `$options` 已落层 |
| `1353` | `rules.csv#tOffPatrolOpenCommUnknown$script` | `AddText` + `SetStoryOption` | 保留 `\"`、`$shipOrFleet` 与 `$faction`；`$options` 已落层 |
| `1355` | `rules.csv#tOffPatrolOpenCommTOn$script` | `AddText` + `SetStoryOption` | 保留 `\"` 与 `$faction`；`$options` 已落层 |
| `1379` | `rules.csv#cargoScanFirstComms$script` | `AddText` + `SetStoryOption` | 保留 `\"` 与 `$marketName`；`$options` 已落层 |
| `7353` | `rules.csv#asebOpenMHOptionText$script` | `SetOptionText` | `FireAll PopulateOptions` 先挂 `mh_open` 再由 `UpdateMHOpenOptionText` 覆盖为 `"询问可提供的任务"`，现库 `stage:5` |
| `7454` | `rules.csv#gaDataGiveDataNegotiateAcceptCoords$script` | `MakeOtherFleetDoThing` | `ORBIT_PASSIVE` 行动文本 `"从残骸获取数据"` 与任务 `$options` 一致；未被 `rc9_simple_text8` 锁定 |
| `11176` | `rules.csv#anhDiktatPatrolGreeting$script` | `SetStoryOption` | 保留首行 `Call $entity.ahn_ref makeUnimportant`；不耦合待审 `$text`（`#11177`）；无活锁 |
| `11195` | `rules.csv#anhDiktatPatrolAgainOptionC$script` | `SetStoryOption` | `ANHDiktatPatrolAgainOptions` 可达；`"用搭载 Asharu 沙漠农夫做慈善为借口糊弄过了 辛达强权 巡逻队。"` 准确 |
| `11198` | `rules.csv#anhDiktatPatrolRights$script` | `SetStoryOption` | `DialogOptionSelected` 可达；同行 `$text`/`$options` 已落层 |
| `11201` | `rules.csv#anhDiktatPatrolSearch$script` | `ApplyCRDamage` | `RepairTrackerAPI.applyCREvent` 原因 `"报复性搜查"` 准确；数值参数不变 |
| `11523` | `rules.csv#plEnforcerComplySel$script` | `ApplyCRDamage` | 原因 `"英仙座联盟 检查"` 原样保留势力空格（与 `rc9_revised_script_reuse` `#3338` 一致） |
| `11545` | `rules.csv#plArmadaComms$script` | `ShowMapMarker` | 实体 `kazeron` 有效，标题 `Kazeron` 不译，地图说明忠实 |
| `11980` | `rules.csv#hegInvestigatorComplySelWk$script` | `ApplyCRDamage` | 原因 `"霸主调查"` 准确；`$entity.relativeStrength < 0` 数值参数 (`0.1 1`) 不变 |
| `11985` | `rules.csv#hegInvestigatorComplySel$script` | `ApplyCRDamage` | 原因 `"霸主调查"` 准确；数值参数 (`0.2 1`) 不变 |

### 2. 单独留审（4 项，保持 RC9 原版与 `pending`）

| 盘点索引 | 规则键 | 留审分类 | 留审依据 |
| ---: | --- | --- | --- |
| `1357` | `rules.csv#tOffPatrolOpenCommNotFirstTime$script` | `hold_existing_lock` | 受 `audit_rc9_data_dispositions.py` 调用的 `rc9_rule_options_review20/guards.py`（`CONTROL_FIELDS` 含 `script`）锁定必须等于 RC9 原版；另首行含无空格 `AddText"..."` 且漏译 `"last time"`（`"上次"`） |
| `7440` | `rules.csv#gaDataPirateConvBeforeGotData$script` | `hold_existing_lock_and_semantic` | 受 `rc9_simple_text8/guards.py`（`WITNESS_NEIGHBOR_CONTROLS`）锁定必须等于 RC9 原版；且 `SetStoryOption gaData_bluff` 将 `"Bluffed pirates into giving you supplies and fuel"` 误译为 `"威胁海盗提供燃料和补给"`（下游 `gaDataBluff` 实际为假冒速子科技装腔蒙骗，并非威胁） |
| `7443` | `rules.csv#gaDataPirateConvAfterGotData$script` | `hold_existing_lock_and_semantic` | 受 `rc9_simple_text8/guards.py`（`RULE_CONTROLS` 未列入 `approved_scripts`）锁定必须等于 RC9 原版；且同 `#7440` 存在 `"Bluffed"` 误译为 `"威胁"` 问题 |
| `7446` | `rules.csv#gaDataGiveCoordsSel$script` | `hold_existing_lock` | 受 `rc9_simple_text8/guards.py`（`RULE_CONTROLS` 未列入 `approved_scripts`）锁定必须等于 RC9 原版，不旁路放宽既有守卫 |

## 复跑与验证命令

以下命令均在仓库根目录运行，`$Base` 可替换为任意尚未落层这 15 项的显式后继基底，`$Out` 须为系统 `TEMP` 下尚不存在的目录：

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$Core = 'F:/Game/Starsector/0985-RC9/starsector-core'
$Stock = "$Core/data/campaign/rules.csv"
$BaseRoot = "$env:TEMP/rc9-mk1pair-bf79b598/full"
$Base = "$BaseRoot/candidate"
$BaseAudit = "$BaseRoot/audit"
$Terms = "$BaseRoot/terms"
$Use = (Get-Content "$env:TEMP/starsector-rc9-current-use-audit.txt" -Encoding utf8 -Raw).Trim()
$Inv = "$Use/data-inventory-checked/data-audit.json"
$Formal = (Get-Content "$Use/latest-formal-v3-replay.txt" -Encoding utf8 -Raw).Trim()
$Out = Join-Path $env:TEMP ('rc9-script-followup-reuse-' + [guid]::NewGuid().ToString('N').Substring(0, 8))

# 1. 新 TEMP 可逆幂等隔离重放（+15 verified_write / -15 pending，4 项保持 pending）
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_script_followup_reuse.replay `
  --base $Base --stock $Stock --inventory $Inv --terms $Terms --output "$Out/replay"

# 2. 增量对账与全量既有守卫审计（含 audit_rc9_data_dispositions）
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_script_followup_reuse.guards `
  --inventory $Inv --base $Base --base-audit $BaseAudit --candidate "$Out/replay/candidate" --stock $Stock --output "$Out/audit-inc"
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.audit_rc9_data_dispositions `
  --inventory $Inv --layer "$Out/replay/candidate" --stock $Stock --output "$Out/audit-shared"

uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.export_rc9_rule_draft `
  --core $Core --layer "$Out/replay/candidate" --audit "$Out/audit-shared" --output "$Out/terms"

# 3. RC9 原生整表回读与命令派发正负控验证
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_script_followup_reuse.native `
  --base $Base --candidate "$Out/replay/candidate" --stock $Stock --formal $Formal --output "$Out/native"

# 4. 隔离单元测试与静态检查
uv run --project para_tranz --locked python -X utf8 -m unittest para_tranz.temporary_scripts.rc9_script_followup_reuse.test_batch -v
uv run --project para_tranz --locked ruff check para_tranz/temporary_scripts/rc9_script_followup_reuse
uv run --project para_tranz --locked ruff format --check para_tranz/temporary_scripts/rc9_script_followup_reuse
uv run --project para_tranz --locked ty check para_tranz/temporary_scripts/rc9_script_followup_reuse
```
