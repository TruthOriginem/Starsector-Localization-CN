# RC9 `B1_pending_safe_text_verify` 8 格逐项核验与隔离重放

本模块专门处理 `%TEMP%/rc9-research-0985-8bd69f7b/report/batch_candidates.json` 中 `B1_pending_safe_text_verify` 的 8 个 `rules.csv` `$text` 候选格，基于当前核验基准 `%TEMP%/rc9-rank-desc-79a4307b/replay/{candidate,audit}`、原版 `F:/Game/Starsector/0985-RC9/starsector-core`、盘点 `data-audit.json` 与 `formal/reviewed` Jar 进行隔离重放、审计守卫与原生全表及正负控验证。

所有实现均限定在 `para_tranz/temporary_scripts/rc9_simple_text8/`，不固定覆盖文件数（可接续包含后续新增 4 个装配的任意后继基底），不改动旧 TEMP、指针、共享代码、文档、游戏目录、正式资源或远端。

## 8 格逐项核对处置

| 索引 | 规则键 | 原文 / 字节 | 控制与关联规则 | 变量与高亮 | 处置与依据 |
| ---: | --- | --- | --- | --- | --- |
| 4976 | `gaRequestMeeting$text` | RC8=RC9（1 处 `0x92`） | `$player.metBaird`、`$market.gaIntro_completed`、`Call $global.gaIntro_ref updateStage`（`GAIntro` 仅检阶段） | 无变量、无高亮 | **原样复用**：`"come back in-"` 紧接被传呼打断并立即召见，语境衔接成立 |
| 7404 | `asebAskedForWorkBairdTalk$text` | RC8=RC9（1 处 `0x92`） | `$gaTTB_askedAlready`、`$global.bairdWillTalk`、`BeginMission gaTTB`（`GATalkToBaird`） | 无变量、无高亮 | **原样复用**：脚本仅初始化任务实例，无文本或高亮副作用 |
| 7420 | `gaDataMissionTextRemnants2$text` | RC8=RC9（1 处 `0x92`） | `Call $global.gaData_ref showMap "Target: $gaData_planetName"`（`BaseHubMission` 仅标地图） | `$personLastName`、`$heOrShe` 精确匹配；无高亮 | **原样复用**：语境、术语（第一次 AI 战争 / 英仙座星域研究部）与变量计数均一致 |
| 7444 | `gaDataPirateConvAfterGotData$text` | RC8=RC9（1 处 `0x92`） | `$transmitNoun = "this data" 0`、`SetStoryOption gaData_bluff ...`（仅绑选项确认） | 无变量、无高亮 | **原样复用**：不改写 `$script` 故事点描述，正文语义忠实 |
| 7447 | `gaDataGiveCoordsSel$text` | RC8=RC9（2 处 `0x92`） | `$global.gaData_gaveCoordsToPirates`、`Call updateStage`、`MakeOtherFleet*` | 无变量、无高亮 | **原样复用**：仅阶段与舰队指派，正文忠实且衔接 `gaDataCutCommAngry` |
| 7569 | `gaCOPatherOpenComm$text` | RC8=RC9（1 处 `0x94`） | 条件 `Call $global.gaCO_ref updateData`、脚本 `$entity.ignorePlayerCommRequests`、`SetStoryOption gaCO_convince` | `$HeOrShe`、`$heOrShe` 精确匹配；无高亮 | **原样复用**：调用与故事选项不涉正文或高亮，双代词大小写与次数完全一致 |
| 7930 | `pwi2Bluff$text` | RC8=RC9（1 处 `0x93`） | `DialogOptionSelected`、`$option == pwi2_bluff`、空脚本、出口 `pwi2_bluff1` | 原文 `$BrotherOrSister` + `$heOrShe`；旧译第 2 段误作 `$HeOrShe`；无高亮 | **窄规则对齐复用**：经既有 `repair_person_token_case` 唯一将 `$HeOrShe` 对齐为 `$heOrShe`（不改散文、不放宽守卫） |
| 10166 | `ZGRstartPitch7$text` | 正文 RC8=RC9；脚本 RC9 新增 `$global.gaDHO_zgrHintedButDidNotNameThreat = true` | 设全局标记供 RC9 新规则 `ArroyoAskAboutZGR4noOMKI` 消费 | 无变量、无高亮 | **留审不写（`pending`）**：RC8 旧译将 `Early Domain`（人之领早期）误译为“早于 人之领 时期”，颠倒历史断代；保留 RC9 原文与脚本不变 |

## 模块结构

- `guards.py`：8 格清单、非 UTF-8 字节计数（`0x92`/`0x93`/`0x94`）、RC8/RC9 控制与邻接规则见证、`approvals()`（7 写 / 1 留审）、`verify_overlay()`（不绑定覆盖文件总数），以及增量对账审计 CLI（`python -m para_tranz.temporary_scripts.rc9_simple_text8.guards`）。
- `replay.py`：面向任意后继基底的隔离重放（校验幂等、逆向字节还原、`diff_sites` 精确为 7 个 `text` 格、`overlay/` 除 `rules.csv` 外逐字节不变）。
- `VerifySimpleText8Native.java` & `native.py`：原生全表回读（`VerifyRc9DisplayBodyReadback`：`10,627` 条规则 ID、精确 `7` 格正文差异、`502` 条既有装载警告零新增）及运行期正负控（8 格真实 `Rules`/`FireBest` 触发、男女 NPC 经 `CoreRuleTokenReplacementGeneratorImpl` 替换、无活跃人物负控、`ZGRstartPitch7` 标记正负控与不回写旧误译断言）。
- `test_batch.py`：隔离单测与负控，包含“带 `+4` 个新增装配文件的合成后继基底”重放与审计测试；设置环境变量后也可运行真实数据回放集成检查。

## 复跑命令

从仓库根目录运行，`$BASE` 可为 `%TEMP%/rc9-rank-desc-79a4307b/replay/candidate` 或任意尚未写入这 8 格的后继基底，`$OUT` 须为 TEMP 下尚不存在的新目录：

```powershell
$BASE = "$env:TEMP\rc9-rank-desc-79a4307b/replay\candidate"
$BASE_AUDIT = "$env:TEMP\rc9-rank-desc-79a4307b/replay\audit"
$STOCK = 'F:\Game\Starsector\0985-RC9\starsector-core\data\campaign\rules.csv'
$INV = "$env:TEMP\starsector-rc9-use-audit-863c4949\data-inventory-checked\data-audit.json"
$FORMAL = "$env:TEMP\rc9-xp-formal-111e78d7-7b683554\bundle\formal"
$OUT = "$env:TEMP\rc9-simple-text8-verify"

uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_simple_text8.replay --base $BASE --stock $STOCK --inventory $INV --output $OUT
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_simple_text8.guards --inventory $INV --base $BASE --base-audit $BASE_AUDIT --candidate "$OUT\candidate" --stock $STOCK --output "$OUT\audit"
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.audit_rc9_data_dispositions --inventory $INV --layer "$OUT\candidate" --stock $STOCK --output "$OUT\audit-shared"
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_simple_text8.native --base $BASE --candidate "$OUT\candidate" --stock $STOCK --formal $FORMAL --output "$OUT\native"
uv run --project para_tranz --locked python -X utf8 -m unittest para_tranz.temporary_scripts.rc9_simple_text8.test_batch
```

## 后续线索

1. `#10166 ZGRstartPitch7$text`：需在平台将“早于 人之领 时期”改译为“人之领早期”后再单独复核写入，同时保留 RC9 `$global.gaDHO_zgrHintedButDidNotNameThreat = true`。
2. `#7930 pwi2Bluff$text` 合流后，DATA 层 `$BrotherOrSister` 已全部覆盖，可为后续 `CoreRuleTokenReplacementGeneratorImpl` M1b（`#000493`/`#000507` `Brother`/`Sister`）装配提供依据（当前 `formal/reviewed/starfarer.api.jar` 仍保留英文 `Brother`/`Sister`）。
