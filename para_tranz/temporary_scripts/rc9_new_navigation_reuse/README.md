# RC9 新增导航选项复用核验包（`rc9_new_navigation_reuse`）

本包对 `rc9-review-d`（51 reuse + 11 hold）与 `rc9-uncovered-e`（58 reuse + 4 hold）共 **124** 条 RC9 新增 `$options` 候选进行离线固化、逐行守卫、`stage: 1` 复用和 `stage: 0` 复审空译导出、隔离 `CsvFile` 回放及 RC9 原生回读与正负控验证。包内所有清单数据固化于 [manifest.json](manifest.json)，不依赖系统 `TEMP` 文件作为长期输入。

## 核查处置汇总（104 核准写入 / 5 历史专题锁 / 15 留审 = 124）

| 分类 | 数量 | D 批 | E 批 | 说明 |
| --- | ---: | ---: | ---: | --- |
| 核准复用（`approved`） | **104** | 49 | 55 | 来源均已进入主表回执 `verified-mapped.json` 且语境匹配；精确保留优先级、`option_id`、`$var`、引号与行序；导出为独立新键 `stage: 1` `String` 列表 |
| 历史专题锁（`hold_existing_lock`） | **2** | 2 | 0 | `standfastShrineLeave$options`、`standfastVSDCOfferDoneB$options` 受 `audit_rc9_data_dispositions.STANDFAST_VSDC_RULES` 冻结，当前保持原版并纳入复审交接清单 |
| 不可达锁定（`hold_control_unreachable`） | **3** | 0 | 3 | `gaDHO_mk1explore8interruptCalt$options`（`rc9_mk1_interrupt` / `rc9_revised_reuse` 锁）、`gaDHOvisitElekCommsStart2$options` 与 `gaDHOvisitElekCommsStart2B$options`（`rc9_elek_comms` 锁）在 RC9 不可达，永久保持原版不写不导 |
| 人工留审（`hold_review`） | **15** | 11 | 4 | 缺主表已验证回执、来源仅 `stage: 1` 未审、跨行标点冲突或术语分歧（其中 `standfastVSDCofferBack$options` 同时在 `STANDFAST_VSDC_RULES` 中），隔离表保持原版，另导出整格空译供复审 |

`export/paratranz_candidates/data/campaign/rules.json` 放 104 格复用，`export/review/data/campaign/rules.json` 放 15 格复审空译。`export/checklists/review_items.json` 含上述 15 格及 5 格锁定记录，不另计词条。两份词条与主表 `terms/{draft,recheck}` 互斥。`replay/candidate` 只供验证，不可替代旧键 DATA 层。

## 供主表新增键导出集成的 Python 接口

可直接导入 `para_tranz.temporary_scripts.rc9_new_navigation_reuse`：

- `build_stage1_strings(stock_path, *, overlay_path, receipts, inventory_path=None, existing_term_keys=None, manifest=None, version_prefix='版本：0.98.5a-RC9') -> list[String]`：校验主表回执来源、逐行守卫、历史锁与不重键不变量后，生成按 `key` 排序的 104 条 `stage: 1` `String` 列表。
- `build_review_strings(stock_csv, manifest)`：提取 15 个待复审选项的 RC9 原文和提示，不写入旧译。
- `build_review_checklist(stock_path, *, include_locked_unreachable=False, manifest=None) -> list[dict[str, object]]`：返回其余需复审或待锁交接的清单（默认 17 条 = 15 条 `hold_review` + 2 条 Standfast `hold_existing_lock`；传 `include_locked_unreachable=True` 时含 3 条不可达锁共 20 条）。
- `verify_reuse_sources(...)` / `verify_overlay(...)`：供审计与整合流程复用的守卫函数。
- `export_navigation_reuse(...)` / `replay(...)`：在全新 `TEMP` 目录执行导出或隔离 `CsvFile` / 切片重放（绝不修改主表 `verified-mapped.json` 或审计产物）。

## 复跑、重放、原生验证与测试命令

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$Core = 'F:/Game/Starsector/0985-RC9/starsector-core'
$Stock = "$Core/data/campaign/rules.csv"
$BaseRoot = "$env:TEMP/rc9-withdraw-e1460da8/full"
$Base = "$BaseRoot/candidate"
$Terms = "$BaseRoot/terms"
$Use = (Get-Content "$env:TEMP/starsector-rc9-current-use-audit.txt" -Encoding utf8 -Raw).Trim()
$Inv = "$Use/data-inventory-checked/data-audit.json"
$Formal = (Get-Content "$Use/latest-formal-v3-replay.txt" -Encoding utf8 -Raw).Trim()
$Out = Join-Path $env:TEMP ('rc9-new-nav-reuse-' + [guid]::NewGuid().ToString('N').Substring(0, 8))

# 1. 分别导出复用、复审空译和交接清单
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_new_navigation_reuse.export `
  --stock $Stock --base $Base --inventory $Inv --terms $Terms --output "$Out/export"

# 2. 隔离切片 + CsvFile 往返回放与负控（不改动 verified-mapped.json）
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_new_navigation_reuse.replay `
  --base $Base --stock $Stock --inventory $Inv --terms $Terms --output "$Out/replay"

# 3. 候选层审计校验
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_new_navigation_reuse.guards `
  --inventory $Inv --base $Base --candidate "$Out/replay/candidate" --stock $Stock --terms $Terms

# 4. RC9 原生整表回读与运行期正负控
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_new_navigation_reuse.native `
  --base $Base --candidate "$Out/replay/candidate" --stock $Stock --formal $Formal --output "$Out/native"

# 5. 单元测试与静态检查
$env:RC9_NAVIGATION_ROOT = $BaseRoot
uv run --project para_tranz --locked python -X utf8 -m unittest para_tranz.temporary_scripts.rc9_new_navigation_reuse.test_batch -v
Set-Location para_tranz
uv run --locked ruff check temporary_scripts/rc9_new_navigation_reuse
uv run --locked ruff format --check temporary_scripts/rc9_new_navigation_reuse
uv run --locked ty check temporary_scripts/rc9_new_navigation_reuse
```
