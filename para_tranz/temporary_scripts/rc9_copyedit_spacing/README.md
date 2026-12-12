# RC9 `B8_pending_changed_text_whitespace_case` 26 格核验与隔离重放

本模块基于固定基线 `%TEMP%/rc9-text7-826171d6/replay/{candidate,audit}`、RC9 原版 `F:/Game/Starsector/0985-RC9/starsector-core`、`data-audit.json` 与 `formal/reviewed` Jar，对 `%TEMP%/rc9-research-0985-8bd69f7b/report/batch_candidates.json` 中的 `B8_pending_changed_text_whitespace_case` 26 个 `rules.csv` `$text` 格先与当前审计求交，再逐项核验后执行隔离重放与原生读取/派发正负控验证。

核准 23 格，2 格误译交复审，1 格入口待核。

## 26 格逐项处置清单

- **基线求交**：26 项在 `rc9-text7-826171d6/replay/audit/mapped-dispositions.json` 中全部处于 `changed_source` / `pending` 且均未写入 `verified-mapped.json`。
- **共性校验**：26 项均无 `$` 变量、无 `\nOR\n` 随机备选、无 `Highlight`/`SetTextHighlights` 命令、无非 UTF-8 字节；脚本内涉及的 `Call`（`GAKallichore` / `TheUsurpers` `updateStage`）、`FireAll` / `FireBest`、声望、移除选项、`BeginConversation POST:stationCommander` 与 `EndConversation DO_NOT_FIRE` 均经静态与原生 JVM 实测与正文无耦合。

| 索引 | 规则 ID | 原文变化类型 | 处置 | 依据 |
| ---: | --- | --- | --- | --- |
| 1711 | `lppJaspisBaird1` | 单空格改 `\n\n` 分段 | **留审 (`pending`)** | RC8 旧译将 `"I hold not your work for her against your character."` 误译为 `"我觉得你为她干的活并不符合你的性格。"`（语义反转），漏译 `"suitability for what is in my mind"` 且缺句号 |
| 4993 | `gaMeetingScholarship` | 单空格改 `\n\n` 分段 | **原样复用** | 仅叙述/对话分段，`FireAll GARequestMeeting5extras` 仅 3 条纯选项，旧译忠实 |
| 5081 | `gaKAArroyoProvostSel2` | 单空格改 `\n\n` 分段 | **原样复用** | `Call $global.gaKA_ref updateStage` 仅推进阶段，既有中文选项保留，旧译忠实 |
| 6601 | `gaATGcontactYaribayStart` | 单空格改 `\n\n` 分段（条件增 `score:1000` 已在基底） | **原样复用** | `ShowPersonVisual` 与 2 条纯选项无正文耦合，旧译忠实 |
| 6630 | `gaATGcontactYaribayA3` | 单空格改 `\n\n` 分段 | **原样复用** | `FireAll GAATGcontactYaribayHub` 仅 4 条纯选项，旧译忠实 |
| 6631 | `gaATGcontactYaribayA4` | 单空格改 `\n\n` 分段 | **原样复用** | `AdjustRepPerson` 与 Hub 无正文耦合，旧译忠实 |
| 8337 | `soeDuelPrepLeaveDatingSim` | 单空格改 `\n\n` 分段 | **原样复用** | `AdjustRepPerson` 与布尔赋值无耦合，既有选项保留，旧译忠实 |
| 9581 | `raoNerieneConvOut3` | 单空格改 `\n\n` 分段（`script` 去首行空行已在基底） | **原样复用** | `FireBest` 接已入库 `raoNerieneConvOutPitchCheckA/B`，无高亮，旧译忠实 |
| 9585 | `raoAskDiktatMerc2` | 单空格改 `\n\n` 分段 | **原样复用** | `FireAll MostLuddicEthosRefresh` 仅重置内存，既有选项保留，旧译忠实 |
| 9713 | `kdSKConvoStart` | 末尾追加 `\n\n` | **原样复用** | RC9 `Rules` 加载期 `replaceAll("\\s+$", "")` 完整裁去末尾 `\n\n`，运行期等价；下游 6 条规则已入库 |
| 9767 | `kdLandingDeniedTransponder` | 单空格改 `\n\n` 分段（选项另属他批） | **原样复用** | `EndConversation DO_NOT_FIRE` 与 `ShowDefaultVisual` 无正文耦合，与 `kdLandingDenied` 同源一致，旧译忠实 |
| 9769 | `kdLandingDeniedStopMe` | 单空格改 `\n\n` 分段 | **原样复用** | 仅 `RemoveOption kd_landingDeniedStopMe`，旧译忠实 |
| 9786 | `kdKantaFirstIntro4stand` | 单空格改 `\n\n` 分段 | **原样复用** | 仅 `AdjustRepActivePerson COOPERATIVE 5`，既有选项保留，旧译忠实 |
| 9869 | `RHannanMsgFollowupHub` | 单空格改 `\n\n` 分段（`script` 增标记已在基底） | **原样复用** | `FireAll RHannanMsgFollowHub` 仅 7 条纯选项，旧译忠实 |
| 10626 | `sdtuHyderOfficerSmuggling` | 单空格改 `\n\n` 分段 | **原样复用** | `FireBest` 接无正文的 `sdtuHyderTalk1Responses`，旧译忠实 |
| 10631 | `sdtuHyderTalk1DServeHeg` | 单空格改 `\n\n` 分段 | **留审 (`pending`)** | `sdtu_hyderTalk1ServeHeg` 在原版数据及四个游戏 Jar 中未见发布者。注入选项可强制派发，但正常菜单只发布同文的 `DontApprove` 分支，故仅迁 #10632。 |
| 10632 | `sdtuHyderTalk1DontApprove` | 单空格改 `\n\n` 分段 | **原样复用** | `FireBest` 接已入库 `sdtuHyderTalk1Results`，旧译忠实 |
| 10698 | `sdtuHyderTalk3Start2` | 单空格改 `\n\n` 分段 | **原样复用** | `FireBest SDTUHyderTalk3judgment` 与 `FireAll SDTUHyderTalk3Options` 下游均已入库，无高亮，旧译忠实 |
| 10733 | `sdtuHyderTalkBossPromotionB` | 单空格改 `\n\n` 分段 | **原样复用** | `FireAll SDTUHyderTalkBossPromotionOpts` 下游唯一正文已入库，旧译忠实 |
| 10815 | `sdtuPostHyderUsefulnessCheckA` | 单空格改 `\n\n` 分段 | **原样复用** | 仅 `AdjustRepPerson macario VENGEFUL -1`，旧译忠实 |
| 10821 | `sdtuPostHyderMission2a` | 单空格改 `\n\n` 分段 | **原样复用** | `Call $global.sdtu_ref updateStage` 与 `FireBest sdtuMacarioPostHyderEnd` 无高亮耦合，旧译忠实 |
| 10822 | `sdtuPostHyderMission2b` | 单空格改 `\n\n` 分段 | **原样复用** | 与 `2a` 同构，旧译忠实 |
| 10823 | `sdtuPostHyderMission2c` | 单空格改 `\n\n` 分段 | **原样复用** | 仅 `RemoveOption sdtu_postHyderMission2c`，旧译忠实 |
| 10831 | `sdtuUmbraRaidStart` | `Anti` 改 `ANTI`（强调/专名大写） | **留审 (`pending`)** | RC9 为 Askonia 危机专名/强调改写（非排版空白），且 RC8 旧译 `"在 Umbra 的革命者委员会和狮心卫队内部"` 漏译 `"/Anti-affiliated insurrectionists"` |
| 10851 | `sdtuUmbraAskAgentQM2` | 单空格改 `\n\n` 分段 | **原样复用** | 脚本为空，既有 3 个中文选项保留，旧译忠实 |
| 11385 | `kpAudience1StoleZal2` | 单空格改 `\n\n` 分段（`script`/`options`/`notes` 已在基底） | **原样复用** | 无变量、无高亮，既有选项 `kpAudienceStart:继续` 保留，旧译忠实 |

## 复跑命令

从仓库根目录运行，`$OUT` 须为 `%TEMP%` 下尚不存在的新目录：

```powershell
$BASE = "$env:TEMP\rc9-text7-826171d6\replay\candidate"
$BASE_AUDIT = "$env:TEMP\rc9-text7-826171d6\replay\audit"
$BATCH = "$env:TEMP\rc9-research-0985-8bd69f7b\report\batch_candidates.json"
$STOCK = 'F:\Game\Starsector\0985-RC9\starsector-core\data\campaign\rules.csv'
$INV = "$env:TEMP\starsector-rc9-use-audit-863c4949\data-inventory-checked\data-audit.json"
$FORMAL = "$env:TEMP\rc9-xp-formal-111e78d7-7b683554\bundle\formal"
$OUT = "$env:TEMP\rc9-copyedit-spacing-verify"

uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_copyedit_spacing.replay --base $BASE --base-audit $BASE_AUDIT --batch-candidates $BATCH --stock $STOCK --inventory $INV --output $OUT
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.audit_rc9_data_dispositions --inventory $INV --layer "$OUT\candidate" --stock $STOCK --output "$OUT\audit-shared"
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_copyedit_spacing.native --base $BASE --candidate "$OUT\candidate" --stock $STOCK --formal $FORMAL --output "$OUT\native"
uv run --project para_tranz --locked python -X utf8 -m unittest para_tranz.temporary_scripts.rc9_copyedit_spacing.test_batch
```
