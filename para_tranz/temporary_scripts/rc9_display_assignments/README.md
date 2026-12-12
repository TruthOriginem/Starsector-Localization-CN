# RC9 `rules.csv` 显示变量赋值 16 格核验与隔离重放

本包独立核验 Windows 0.98.5a-RC9 `rules.csv` 在 `%TEMP%/rc9-research-0985-8bd69f7b/report/pending_1289_classified.tsv` 中的 `script_salvageLeaveText_only`（9 格）与 `script_gaOp_bizarreProjectStr_only`（7 格），共 **16** 格脚本显示变量赋值词条；与 `%TEMP%/rc9-text64-bc301a0b/b10/{candidate,audit}` 交叉确认该基底 16 格均处于 `pending`。

核查结果：**16 格全部核准原样复用，0 格留审**（框架支持 `retranslate` / `control` / `unreachable` 三类留审区分及负控）。

## 核查结论（16 核准复用 / 0 留审）

### 1. `$salvageLeaveText` 组（9 格：`script_salvageLeaveText_only`）

- **目标规则**：
  - 7 条幽灵船探索终段：`#588 GS_AI_CORES_cont2Sel`、`#597 GS_TRI_TACHYON_cont3Sel`、`#608 GS_ADVENTURERS_cont2Sel`、`#617 GS_OPIS_cont3Sel`、`#624 GS_PIRATES_cont2Sel`、`#639 GS_ZGR_MERC_cont5Sel`、`#660 GS_ACADEMY_cont7Sel`（`$salvageLeaveText = Leave 0` → `$salvageLeaveText = 离开 0`）。
  - `#1431 sal_noHostileNearby`（`$salvageLeaveText = Leave 0\nFireAll PopulateSalvageOptions1` → `$salvageLeaveText = 离开 0\nFireAll PopulateSalvageOptions1`）。
  - `#4893 salRuins_noHostileNearby`（`SalvageGenFromSeed\n$leaveGoesToMenu = true 0\n$doNotDismissDialogAfterSalvage = true 0\n$salvageLeaveText = "Go back"` → `...$salvageLeaveText = "返回"`）。
- **运行期展示、判等与控制流核验**：
  - RC8 与 RC9 原版 9 格 `trigger`、`conditions`、`script`、`options`、`notes` 完全一致，零非 UTF-8 字节；仅 `GS_*` 7 格与 `#4893` 的 `$text`/`$options` 已在基底写入。
  - 全表 10,627 条规则与核心 Jar（`starfarer.api.jar`、`starfarer_obf.jar`、`fs.common_obf.jar`）中**不存在任何 `$salvageLeaveText` 判等**。
  - `$salvageLeaveText` 仅在 `sal_defaultLeave1`、`sal_showRatingAndCostUnable`、`sal_optionLeave` 的 `100:defaultLeave:$salvageLeaveText`（经 `FireAll$OptionAdder` 调用 `performTokenReplacement` / `Misc.replaceTokensFromMemory`）及 `SalvageEntity.performSalvage()` 空打捞分支（读取 `memory.getString("$salvageLeaveText")` 后 `addOption(leaveText, "defaultLeave")`）用于展示；选项 ID 仍为 `defaultLeave`，`SetShortcut defaultLeave ESCAPE` 与 `oo0O` 快捷键绑定及 `salRuins_leaveToMenu`（`$option == defaultLeave` + `$leaveGoesToMenu`）均按选项 ID 派发。
  - 7 类幽灵船均由 `AbyssalRogueStellarObjectDireHintsEPEC$GhostShipType` 主动生成，9 格均可实际派发到达；语义与全库 `defaultLeave:离开` / `Go back:返回` 一致，无既有留审锁。

### 2. `$gaOp_bizarreProjectStr` 组（7 格：`script_gaOp_bizarreProjectStr_only`）

- **目标规则**：`#7789..#7795` `gaOpPlanetRogueAIProject0`..`gaOpPlanetRogueAIProject6`（`GAOpUpdateBizarreProject`）。
- **运行期展示、判等与语义核验**：
  - RC8 与 RC9 原版 7 格全字段一致，零非 UTF-8 字节；`GAOutpost.create()` 通过 `genRandom.nextInt(7)` 等概率选取 `0..6`，经 `gaOpPlanetRogueAICont`（`FireBest GAOpUpdateBizarreProject`）赋值至 `local.$gaOp_bizarreProjectStr`。
  - 全表与核心 Jar 中**不存在任何 `$gaOp_bizarreProjectStr` 判等**，仅由 `gaOpPlanetRogueAICont2$text`（基底已写入 `它正强迫研究人员$gaOp_bizarreProjectStr\n\n...`）经 `Misc.replaceTokensFromMemory` 拼接展示。
  - 7 格旧译在 `gaOpPlanetRogueAICont2` 语境下语义忠实、末尾句号与基底模板衔接完整；`Project6` 的转义引号 `\"` 经 `Misc.tokenize` 解析为普通双引号 `"`，不含残留 `\` 或 `$`，不会触发 `String.replaceAll` 替换异常。
  - `rc9_firstpass/remainder-733-reviewed.tsv` 中仅为脚本赋值延迟批注，无语义/控制/不可达留审锁。

## 共享审计接入接口

- `para_tranz.temporary_scripts.rc9_display_assignments.guards.verify_overlay(stock, overlay, receipts)`
- `para_tranz.temporary_scripts.rc9_display_assignments.guards.verify_audit_overlay(inventory, stock, overlay, receipts)`

守卫不锁定同规则旁列 `$text` / `$options`，也不固定 `overlay/` 文件总数，兼容后继增量基底；留审清单结构支持 `retranslate`、`control`、`unreachable` 三类原因区分。

`GS_ADVENTURERS_cont2Sel` 和 `GS_ACADEMY_cont7Sel` 的正文沿用原核验。两条脚本只有在具备相应脚本回执、赋值与核准旧译逐字一致时才可替换，其他控制字段仍锁定。

## 复跑、审计、原生验证与单测命令

以下命令只在系统 `TEMP` 下新建尚不存在的目录输出，不修改基底、仓库共享文件、旧 `TEMP`、活指针、`starsector-core`、平台或远端：

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$Core = 'F:/Game/Starsector/0985-RC9/starsector-core'
$Base = Join-Path $env:TEMP 'rc9-text64-bc301a0b\b10\candidate'
$BaseAudit = Join-Path $env:TEMP 'rc9-text64-bc301a0b\b10\audit'
$Classified = Join-Path $env:TEMP 'rc9-research-0985-8bd69f7b\report\pending_1289_classified.tsv'
$UseRoot = (Get-Content -Encoding utf8 (Join-Path $env:TEMP 'starsector-rc9-current-use-audit.txt')).Trim()
$Inv = Join-Path $UseRoot 'data-inventory-checked\data-audit.json'
$Stamp = Get-Date -Format 'yyyyMMdd-HHmmss'

# 1. 可逆、幂等、后继兼容隔离重放（16 格写入 + pending 校验）
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_display_assignments.replay `
  --base $Base `
  --base-audit $BaseAudit `
  --classified-tsv $Classified `
  --stock "$Core/data/campaign/rules.csv" `
  --inventory $Inv `
  --output (Join-Path $env:TEMP "rc9-display-assign-replay-$Stamp")

# 2. 现有全量对账审计
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.audit_rc9_data_dispositions `
  --inventory $Inv `
  --layer (Join-Path $env:TEMP "rc9-display-assign-replay-$Stamp\candidate") `
  --stock "$Core/data/campaign/rules.csv" `
  --output (Join-Path $env:TEMP "rc9-display-assign-audit-$Stamp")

# 3. RC9 原生加载、AST 对等与运行期正负控验证
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_display_assignments.native `
  --base $Base `
  --candidate (Join-Path $env:TEMP "rc9-display-assign-replay-$Stamp\candidate") `
  --stock "$Core/data/campaign/rules.csv" `
  --output (Join-Path $env:TEMP "rc9-display-assign-native-$Stamp")

# 4. 隔离单元测试
uv run --project para_tranz --locked python -X utf8 -m unittest para_tranz.temporary_scripts.rc9_display_assignments.test_batch -v
```
