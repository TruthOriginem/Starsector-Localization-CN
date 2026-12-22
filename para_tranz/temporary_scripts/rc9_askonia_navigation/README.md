# RC9 `askoniaCrisis2.csv` 633 条 Tier 2 标准导航旧译复用核查包

此处仅列专项初审。最终处置与交付使用[独立表合流入口](../rc9_askonia_new_terms/README.md#完整交付入口)，另核实已在主表验证的同源旧译。

本包针对 `rc9_askonia_new_terms`产出的 `checklists/reusable_items.json` 中 **`633`** 条 `exclude_reusable_tier2` 标准导航选项，以 RC8 `para_tranz/output/data/campaign/rules.json` **已审核词条（`stage: 5`）**为唯一实据（并校验与 `localization/data/campaign/rules.csv` 一致），逐项核查可复用性，保留所有 RC9 选项 ID、优先级、顺序与控制字符，输出可合并清单与留审清单，并在新建 TEMP 目录完成隔离写入、幂等校验及 RC9 原生联合加载回读验证。

## 核查结果汇总（总计 `633` 条）

- **确认可复用（`624` 条）**：RC8 `stage: 5` 已审词条存在且译文 100% 唯一，同时核实 RC9 上下文无语义冲突。
- **歧义 / 缺已审实据留审（`9` 条）**：RC8 ParaTranz **无 `stage: 5` 已审词条**（仅有 `stage: 1` 未审初译，且存在术语冲突），不自动复用，输出至 `review_items.{json,tsv}`。

| 英文导航标签 | RC9 数量 | 处置 | 候选译文 | RC8 `stage: 5` 实据数 | 代表来源键（`stage: 5`） | 说明 |
| --- | ---: | --- | --- | ---: | --- | --- |
| `Continue` | 586 | 可复用 | `继续` | 1,349 | `rules.csv#gaATGgateScanSummaryLuddic$options` | 另有 3 条 `stage: 1` 未审孤例 `'继续。'`；`SD7SgaEndTalkHercHubBairdBsel` 保留尾随 `\n`（CSV 内 `\r\n`） |
| `Cut the comms` | 21 | 可复用 | `切断通讯` | 5 | `rules.csv#BFFItalkHorusPartyAttendEnd$options` | 原 `reusable_items.json` 引用 `stage: 1` 的 `lkeChalcedonLookingRecMad1`，本包改用 `stage: 5` 实据 |
| `Cut the comm link` | 5 | 可复用 | `切断通讯链接` | 272 | `rules.csv#PathFleetWeirdModsAgain2$options` | 已审词条 100% 一致 |
| `Cut the link` | 4 | 可复用 | `切断通讯链接` | 6 | `rules.csv#TTmarketWeirdModsOutro2a$options` | 4 条 RC9 规则均为 Hercules 通讯链路收尾（`sd7s_hercToOwnAskDone`） |
| `Leave` | 5 | 可复用 | `离开` | 215 | `rules.csv#defaultOpenDialog$options` | 已审词条 100% 一致 |
| `Open the comm directory` | 3 | 可复用 | `打开通讯目录` | 2 | `rules.csv#marketAddOptionCommDir$options` | RC9 与 `marketAddOptionCommDir` 同选项 ID `marketCommDir`，去掉原版 `1:` 优先级前缀保留 RC9 无前缀格式 |
| `"Patch it through to my TriPad."` | 8 | **留审** | — | 0 | — | RC8 仅 2 条 `stage: 1` 未审词条（`gaDHOhookStart` / `gaDHOhookStartDev`），无已审实据 |
| `Close the comms interface` | 1 | **留审** | — | 0 | — | `SDSEreynardDenyToWait`；RC8 仅 1 条 `stage: 1`（`lkeVirensCommsFirstWait` -> `关闭通信界面`），“通信”与已审“通讯”术语冲突 |

## 输出产物（新建 TEMP 目录）

- `checklists/reusable_candidates.{json,tsv}`：`624` 条可复用清单（含 `target_key`、`original`、`donor_key`、`donor_stage`、`donor_original`、`donor_translation`、`reviewed_donor_count`、`candidate_translation`、`preserved_control_chars`）。
- `checklists/review_items.{json,tsv}`：`9` 条留审清单（含 `target_key`、`original`、`reason`、`unreviewed_evidence` 与 RC9 触发/文本预览）。
- `checklists/summary.json`：总量、分标签统计及控制字符清单。
- `paratranz_candidates/data/campaign/rules/askoniaCrisis2.json`：`624` 条可直接合并到 RC9 ParaTranz 草稿的候选词条（`stage: 1`，`版本：0.98.5a-RC9`）。
- `isolated_core/` 与 `native_verify/`：`CsvFile` 隔离写入、二次幂等对比，以及 RC9 JRE 编译运行 `VerifyAskoniaNavNative` 的完整联合加载回读日志（`settings.json` 双表联合 `16,141` 条、`askoniaCrisis2.csv` `5,514` 条，逐条比对 `RuleAPI.getOptions()` 中 `Option.id`、`Option.order`、`Option.text` 与其余全部未改格）。

## 复跑命令

从仓库根目录运行，`$OUT` 必须为系统 `TEMP` 下尚不存在的新目录：

```powershell
$OutAudit = Join-Path $env:TEMP ('rc9-askonia-nav-audit-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_askonia_navigation.audit `
  --stock 'F:/Game/Starsector/0985-RC9/starsector-core/data/campaign/rules/askoniaCrisis2.csv' `
  --output $OutAudit

$OutNative = Join-Path $env:TEMP ('rc9-askonia-nav-native-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_askonia_navigation.native `
  --stock 'F:/Game/Starsector/0985-RC9/starsector-core/data/campaign/rules/askoniaCrisis2.csv' `
  --output $OutNative

uv run --project para_tranz --locked python -X utf8 -m unittest -v para_tranz.temporary_scripts.rc9_askonia_navigation.test_batch
```
