# RC9 B7 配对高亮与花括号批次（`rc9_paired_highlight`）

## 批次范围与结论

本包仅处理 `%TEMP%/rc9-research-0985-8bd69f7b/report/batch_candidates.json` 中的 `B7_pending_coupled_braces_and_highlight`（共 **193** 格，涉及 138 条 `data/campaign/rules.csv` 规则），剔除 `B6` / `B8` / `B10` 及既有批次锁定项，缺配对或存在缺陷的条目保留英文留审。

| 分类 | 数量 | 说明 |
|---|---:|---|
| 核准迁入 (`approved`) | **15 格**（12 条规则） | `$text` 11 格 + `$script` 4 格 |
| 配对双格（3 规则 × 2） | 6 格 | `PLLeaveThreatsC`、`bqfsAskedForSuppliesFirstNoLuddic`、`gaKAGargoyleExplain` |
| 仅 `script` 配既定文本 | 1 格 | `PLLeaveThreatsD$script`（配对 `$text` 已由基线 `verified_write` 且含空格分隔） |
| 仅 `text` 配既定/未改脚本 | 8 格 | `gaATGluddicScan41/41b/41c`、`gaDataMissionTextPulsar`、`gaDAMissionTextRemnants2`、`gaDADeclineBuyAggroStronger`、`rdsmOfferTextContactDeciv2*`（2 条） |
| 留审保持英文 (`held`) | **178 格** | 外包锁定、缺配对、含 `{}` 标记或未通过语义/原生 `oO0o` 边界校验 |

### 留审分类明细（178 格）

| 留审类别 | 格数 | 原因 |
|---|---:|---|
| `hold_dirty_brace_paired_with_script` | 50 | `text` 含 RC8 `{}` 标记且配对 `script` 一同位于 B7 |
| `hold_script_missing_or_pending_text_partner` | 35 | 仅 `script` 在 B7 或配对 `text` 为空/未生效/被外包锁定留审（含 `BFINaskConflicts$script`、`tut_mainGetDataEBurn$script` 等） |
| `hold_script_paired_with_held_brace_text` | 33 | 未被外包锁定且配对 `text` 含 `{}` 留审的 `script` 同步留审 |
| `hold_dirty_brace_script_unchanged_no_inv` | 29 | `text` 含 `{}` 标记，原版 `script` 无改动 |
| `hold_text_locked_by_external_batch` | 10 | 已被既定包（`rc9_rules_display_text_second40`/`third40`/`fourth40`）明确锁定留审的 `text` 项 |
| `hold_dirty_brace_script_already_verified` | 5 | `text` 含 `{}` 标记，配对 `script` 已在基线 `verified_write` |
| `hold_dirty_brace_missing_or_held_script_partner` | 5 | `text` 含 `{}` 标记，且配对 `script` 已被外包留审/缺有效配对 |
| `hold_text_missing_or_held_script_partner` | 4 | `text` 无 `{}`，但配对 `script` 缺有效译文（`gaKAReturnToAcademy11b`、`gaPZIntro5`、`gaPZIntro6b`、`sdtuPostCadenInt2`） |
| `hold_semantic_mistranslation` | 6 | #7423、7464、7557、8555、8557 涉及语义或引号问题； `proComDeliverGreeting$text` 将 `"yes, it says here"` 误译为 `"哦不"` |
| `hold_script_highlight_unmatched_in_verified_text` | 1 | `PLLeaveThreatsC2$script` 的 `"再也不能加入联盟"` 在既定 `text` 无空格分隔导致原生 0 命中 |

## 核心设计要点

- **可逆幂等与编码保真**：通过 `apply_batch` 对 `text` 与 `script` 分两列重放，验证二次重放无 diff 且按 `script -> text` 逆序可逐字节还原基底；对含 Windows-1252 `0x92`（`\udc92`）的 6 条原文以 `surrogateescape` 与 `_normalize_inventory_source` 核验。
- **不锁非目标列与后继基线兼容**：`verify_overlay` 仅断言 15 个核准格点精确写入且其余格子与所给 `--base` 一致，不锁定同规则 `options` 列或 `overlay/` 下其他文件集合。
- **原生高亮探针与全表回读**：`VerifyPairedHighlightNative.java` 复用 `VerifyAddTextSmall.bootParser()`，用 RC9 原版 `com.fs.starfarer.campaign.rules.A` 校验 AST 与 Token 签名、真实调用 `Highlight`/`SetTextHighlights` 与 `com.fs.starfarer.ui.oO0o.getRenderer().o00000`，并联合 `VerifyRc9DisplayBodyReadback` 完成 `rules.csv` 全表回读及负对照（4 条 `oO0o` 失配样本）验证。

## 复跑方式

在仓库根目录执行（默认基线为 `%TEMP%/rc9-text64-bc301a0b/b10/candidate`，盘点与 formal 目录从只读指针解析，所有产物写入全新 `%TEMP%` 目录）：

```powershell
# 1. 隔离重放并自动运行对账审计
$out = Join-Path $env:TEMP ("rc9-paired-highlight-run-" + [guid]::NewGuid().ToString("N").Substring(0,8))
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_paired_highlight.replay --output $out

# 2. 原生全表回读与 Highlight / oO0o 探针校验
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_paired_highlight.native --candidate "$out\candidate"

# 3. 单元测试与静态检查
uv run --project para_tranz --locked python -X utf8 -m unittest para_tranz.temporary_scripts.rc9_paired_highlight.test_batch
uv run --project para_tranz --locked ruff check para_tranz/temporary_scripts/rc9_paired_highlight
uv run --project para_tranz --locked ruff format --check para_tranz/temporary_scripts/rc9_paired_highlight
uv run --project para_tranz --locked ty check para_tranz/temporary_scripts/rc9_paired_highlight
```

若需在自定义后继基线上演进，只需向 `replay` 与 `native` 显式传入 `--base <successor_candidate_dir>`。
