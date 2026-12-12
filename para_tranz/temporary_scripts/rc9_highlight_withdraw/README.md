# RC9 高亮回退三格窄范围可逆隔离撤回（`rc9_highlight_withdraw`）

本包基于 `%TEMP%/rc9-highlight-audit-313a6b9d/` 原生探针结果与 `%TEMP%/rc9-coverage-4bafb1ae/full/{candidate,audit,terms}` 基线，对正式 Jar 下发生原生高亮匹配回退的 **3** 格 `data/campaign/rules.csv` `$text` 译文及回执执行窄范围可逆隔离撤回，使三格恢复 RC9 原版英文并回到 `pending`；同规则旁列与其余所有文件、规则、回执保持完全不动。

## 撤回范围与成因汇总

| 索引 | 规则键 | 正式 Jar 原生对照（撤回前 -> 撤回后） | 旁列保护与成因 |
| ---: | --- | --- | --- |
| 3950 | `rules.csv#BFFIulmusSedge8$text` | `0/1`（`ZERO`）-> `1/1`（`FULL`） | 脚本为 `SetTextHighlights "$bffi_patherStationSystem."`；旧译结尾作 `就在 $bffi_patherStationSystem 星系。`，既与 `StarSystem.getName()` 自带的 `星系` 重复，又缺少末尾句点 `.` 导致零命中 |
| 8537 | `rules.csv#cpmOfferTextBarUW2$text` | `4/5`（`PARTIAL`）-> `5/5`（`FULL`） | 脚本按 `$cpm_needed $cpm_missionCycles $cpm_monthlyPayment $cpm_contractCycles $cpm_totalPayment` 顺序匹配；旧译将 `$cpm_contractCycles` 提前至 `$cpm_monthlyPayment` 之前导致漏高亮合同年数；同规则 `$options` 保持不动 |
| 9165 | `rules.csv#RSOMofferTextContact$text` | `3/4`（`PARTIAL`）-> `4/4`（`FULL`） | 脚本按 `$rsom_planetName $rsom_systemName $rsom_dist $rsom_marinesReq` 顺序匹配；旧译将 `$rsom_systemName` 提前，正常情况漏高亮星系且在行星与星系基名同名边界（`Aelurus` / `Aelurus 星系`）下误命中星系名内子串；同规则 `$script`（`目标：$rsom_planetName`）与 `$options` 及邻接 `RSOMofferTextContact2` 保持不动 |

## 共享审计可调用入口

- `para_tranz.temporary_scripts.rc9_highlight_withdraw.guards.verify_audit_overlay(inventory, stock, overlay, receipts) -> bool`
- `para_tranz.temporary_scripts.rc9_highlight_withdraw.guards.verify_overlay(inventory, stock, overlay, receipts, *, original=None, localization=None, base_overlay=None, base_receipts=None) -> bool`

守卫语义：
- **历史全旧**：3 键均存在于 `receipts` 且 3 格 `$text` 均为 RC8 规范旧译，返回 `False`。
- **新全撤**：3 键均不在 `receipts` 且 3 格 `$text` 均恢复 RC9 原版英文，返回 `True`。
- **禁止混合或误删**：拒绝部分回执（`1/3`、`2/3`）、混合正文、回执与正文不匹配、删除规则行或列、控制字段漂移、旁列译文或旁列回执误删；在提供 `base_overlay` / `base_receipts` 时额外锁定其余全表单元格与其余全部回执零改动。

## 复审导出

[主表审计](../audit_rc9_data_dispositions.py)核对三条回执与正文状态。[草稿入口](../export_rc9_rule_draft.py)对已撤回的三格生成 `terms/recheck/data/campaign/rules.json` 的 `stage:0` 空译词条，附带变量顺序、句点和同名边界提示。历史层若仍持有全部三条回执，不重复导出。同行地图标题与选项均保留已有译文。

## 复跑、审计、原生验证与单测命令

以下命令仅写入全新 `%TEMP%` 目录，不改动仓库共享文件、既有 `TEMP`、指针、游戏或平台：

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$Core = 'F:/Game/Starsector/0985-RC9/starsector-core'
$Stock = "$Core/data/campaign/rules.csv"
$BaseRoot = "$env:TEMP/rc9-coverage-4bafb1ae/full"
$Base = "$BaseRoot/candidate"
$BaseAudit = "$BaseRoot/audit"
$Terms = "$BaseRoot/terms"
$Use = (Get-Content "$env:TEMP/starsector-rc9-current-use-audit.txt" -Encoding utf8 -Raw).Trim()
$Inv = "$Use/data-inventory-checked/data-audit.json"
$Formal = (Get-Content "$Use/latest-formal-v3-replay.txt" -Encoding utf8 -Raw).Trim()
$Out = Join-Path $env:TEMP ("rc9-highlight-withdraw-" + [guid]::NewGuid().ToString('N').Substring(0, 8))

# 1. 可逆、幂等、后继兼容隔离撤回重放（3 格撤回至 RC9 原版 pending）
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_highlight_withdraw.replay `
  --base $Base --stock $Stock --inventory $Inv --terms $Terms --output "$Out/replay"

# 2. 增量对账与现有共享全量审计
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_highlight_withdraw.guards `
  --inventory $Inv --base $Base --base-audit $BaseAudit --candidate "$Out/replay/candidate" --stock $Stock --terms $Terms --output "$Out/audit-inc"
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.audit_rc9_data_dispositions `
  --inventory $Inv --layer "$Out/replay/candidate" --stock $Stock --output "$Out/audit-shared"

# 3. 正式 Jar 原生整表回读、高亮恢复全命中、同名边界与正负控
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_highlight_withdraw.native `
  --base $Base --candidate "$Out/replay/candidate" --stock $Stock --formal $Formal --output "$Out/native"

# 4. 隔离单元测试与静态检查
uv run --project para_tranz --locked python -X utf8 -m unittest para_tranz.temporary_scripts.rc9_highlight_withdraw.test_batch -v
Set-Location para_tranz
uv run --locked ruff check temporary_scripts/rc9_highlight_withdraw
uv run --locked ruff format --check temporary_scripts/rc9_highlight_withdraw
uv run --locked ty check temporary_scripts/rc9_highlight_withdraw
```
