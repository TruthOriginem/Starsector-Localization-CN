# RC9 `changed_text_tiny_typo` 52 格核查与可逆重放

本模块对 `%TEMP%/rc9-research-0985-8bd69f7b/report/pending_1289_classified.tsv` 中 `subcat=changed_text_tiny_typo` 的 **52** 个 `rules.csv` `$text` 候选格进行独立核实（基于 `%TEMP%/rc9-display110-2783ce3e/tooltip_scripts/{candidate,audit}` 基底、原版 `F:/Game/Starsector/0985-RC9/starsector-core`、盘点 `data-audit.json` 与正式 `formal/reviewed` Jar）：

- **核准原样复用**：**37** 格（严格原样复用 canonical RC8 旧译，对账由 `pending(changed_source)` 转为 `verified_write`）
- **留审保持原版（`pending`）**：**15** 格（含语义/数值冲突、反义误译、术语偏差、孤立花括号/单引号与多余/缺失 `$` 变量等，不写入且不写回执）
- 兼容任意后继基底：不锁定 `overlay` 文件总数，亦不锁定目标规则的旁列（`script` / `options`）。

[Elek 三格勘误](elek.py)独立于这 52 格。`#12916` 只改所有格拼写；没有获知赞助人线索时才走 `3d`，只知道赞助人存在时由 `3c` 优先。`#13141、#13142` 只改 `marvellous` 的拼法，两条回复相同，但必须分别增加 `ethosKnowledge` 和 `ethosLiar`。三格均与 RC8 逐列对照，要求控制列不变、两段正文逐字复用、回执同时存在或同时缺席。重放时以尚未写入三格的候选为 `--base`，运行下方第 1 步时将模块名换为 `rc9_copyedit_typo.elek`，然后运行共享全量审计。37 格专用增量审计与探针不适用于这三格。

## 核准与留审统计（37 写入 / 15 留审）

### 核准原样复用（37 格）

`#582 abyssalPlanetoidMiningOp2`、`#773 gh_activateSel`、`#777 gateHaulerStart4`、`#1602 lppGileadShrineVisitAgainEndB2`、`#2480 lkeSedgeEnd2Outside`、`#4544 CMSNTextChangeMind_tritachyon`、`#4555 CMSNTextChangeMind_persean`、`#4557 CMSNResignConfirmed_persean`、`#4615 dcall_openComms`、`#4844 mercs_checkLeavingInDebt`、`#4947 gaMeetHegLieutenantOnCoatlSel`、`#5108 gaKAArroyoVisit4`、`#5272 GAKABairdGreeting_RETREIVE_ARCHIVE_Sel`、`#6962 gaATGgateJanusUseResult`、`#7917 pwiOpenComm`、`#7938 pwi2_accept1`、`#7940 ttwiOpenComm`、`#8124 gaIntro2returnSeb5`、`#8888 LOCRPimprisonPiratesAristo`、`#8985 LOCRLoffloadToChurchSecular2`、`#9233 dhiOfferTextBarPirate`、`#9308 hijackOperation3Bar`、`#9621 RaoPitchTestTooSoon`、`#9685 RaoPitchAccept`、`#10154 ZGRstartPitch4`、`#10692 sdtuHyderTalk2BattleLieC2`、`#10746 sdtuHyderTalk3LeadershipCaden`、`#10801 sdtuPostHyderHateRespE`、`#10807 sdtuPostHyderLieBacksCaden`、`#10808 sdtuPostHyderLieBacksMacario`、`#10920 sdtuCadenTalk1`、`#11007 sdtuCadenPledgeVsMacarioText`、`#11138 sdtuReturnNewsEnd`、`#11251 ImoinuKatoSDcomConfront2`、`#11325 ImoinuKantoUmbraMother1liar`、`#11585 plReynardHannanJoinSelYesDev`、`#11595 plReynardHannanJoinSelYes`。

### 不适用旧译与复审建议（15 格，保持 `pending`）

| 索引 | 规则键 | 问题类型 | 不适用原因与复审建议 |
| ---: | --- | --- | --- |
| 500 | `rules.csv#abyssalLight_maxSensorsSel$text` | 事实/语义变更 | RC9 将 `shield bubble` 改为 `drive bubble`，旧译仍写“护盾泡”；须改译为“驱动泡”并核实 `DwellerCMD largeFleet` 后复审 |
| 741 | `rules.csv#StrandedInDeepSpace2$text` | 脏花括号 + 高亮耦合 | 旧译含孤立右花括号 `横轴跳跃}`，且脚本含 `SetTextHighlights "Transverse Jump"`；须清理 `}` 并联合核对高亮后复审 |
| 4168 | `rules.csv#BFFIpsDestroyed3$text` | 误译（错字导致） | RC8 错拼 `upon or meeting`，旧译臆译为“也不愿妥协”；RC9 已修正为 `upon our meeting`（会面时），须按原意重译后复审 |
| 4966 | `rules.csv#goToGA_barEvent1a$text` | 多余 `$` 变量 | 原文使用写死代词 `he`/`He`，旧译擅自插入 `$heOrShe`、`$HeOrShe`（2 处多余变量）未通过守卫；须核对是否对齐原文后复审 |
| 4968 | `rules.csv#goToGA_barEvent1b$text` | 多余 `$` 变量 | 同 `#4966`，原文使用 `he`/`He`，旧译擅自插入 `$heOrShe`、`$HeOrShe`；须清理或统一变量规范后复审 |
| 5564 | `rules.csv#GAFCSiyavongFikenhildLongEnough$text` | 多余变量 + 动作改写 | 旧译多出原文不存在的 `$playerName`，且 RC9 将 `reading it` 改为 `glancing at it`、删 `rather` 并分段；须清理变量并改译后复审 |
| 5566 | `rules.csv#GAFCSiyavongFikenhildLongEnoPL$text` | 多余变量 + 动作改写 | 同 `#5564`，旧译多出 `$playerName` 且 `reading it` 已改 `glancing at it`；须清理变量并改译后复审 |
| 5944 | `rules.csv#gaFCLaicaileVisitStartAlamangYes$text` | 孤立标点残留 | RC9 唯一改动即删除 `('Sub-Kay` 中的孤立单引号 `'`，旧译仍原样保留 `('Sub-Kay 牌，蓝调酒吧特供)`；须删去孤立 `'` 后复审 |
| 8041 | `rules.csv#gaTJMissionText5$text` | 脏花括号 + 高亮耦合 | 旧译含未闭合 `{Scylla Coureuse` 与 `{横轴跳跃}`，且脚本含 `SetTextHighlights "Transverse Jump"`；须清理标记并联合核对高亮 |
| 8703 | `rules.csv#CBPather1Aristo$text` | 语义与术语偏差 | RC9 将 `apply technology` 改为 `use real technology`，且旧译将单数 `An adherent of the so-called 'Luddic Path'` 误译为“这有群所谓的 '卢德循径派'”；须改译并统一“卢德左径”后复审 |
| 9230 | `rules.csv#dhiOfferTextBar$text` | 缺失 `$` 变量 | 原文含 `$dhi_marketOnOrAt`，旧译漏掉该变量（直写 `$dhi_marketName 上的`）未通过守卫；须参照正式 Jar `Market.getOnOrAt()` 规则补全或联合处理 |
| 10583 | `rules.csv#sdtuPatrolAgainDidWarrantOpen$text` | 缺失 `$` 变量 | 原文为 `$HeOrShe looks over $hisOrHer shoulder`（RC9 修正 `should->shoulder`），旧译略写而遗漏 `$hisOrHer`；须补全变量后复审 |
| 10732 | `rules.csv#sdtuHyderTalkBossPromotionA$text` | 错字引发反义误译 | RC8 错拼 `empathically` 被误译为“她语气同情”，RC9 已修正为 `emphatically`（坚定地/着重地）；语义相反，须改译后复审 |
| 10744 | `rules.csv#sdtuHyderTalk3Leadership$text` | 新增词与旧译矛盾 | RC9 新增 `joyless,`（`joyless, cynical laugh`）并删 `itself`，旧译仍为“愤世嫉俗的大笑”，与“毫无笑意”直接矛盾；须改译后复审 |
| 12270 | `rules.csv#PKGiveToDiktat3$text` | 数值变更 + 脏花括号 | RC9 将金额与脚本高亮从 `10,000` 上调为 `100,000`，旧译仍为 `{10,000 星币` 且含孤立 `{`；须改译 `100,000` 并清理 `{` 后复审 |

## 共享审计可调守卫入口

- `para_tranz.temporary_scripts.rc9_copyedit_typo.guards.verify_overlay(inventory, stock, overlay, receipts, ...)`
- `para_tranz.temporary_scripts.rc9_copyedit_typo.guards.verify_audit_overlay(inventory, stock, overlay, receipts)`

## 复跑、审计、原生验证与静态检查命令

以下所有写操作均只写入系统 `TEMP` 下尚不存在的新目录，不修改基线、旧 TEMP、指针、游戏目录、正式资源、仓库共享脚本或远端：

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$Core = 'F:/Game/Starsector/0985-RC9/starsector-core'
$Stock = "$Core/data/campaign/rules.csv"
$Base = "$env:TEMP/rc9-display110-2783ce3e/tooltip_scripts/candidate"
$BaseAudit = "$env:TEMP/rc9-display110-2783ce3e/tooltip_scripts/audit"
$Use = (Get-Content "$env:TEMP/starsector-rc9-current-use-audit.txt" -Raw).Trim()
$Inv = "$Use/data-inventory-checked/data-audit.json"
$Formal = (Get-Content "$Use/latest-formal-v3-replay.txt" -Raw).Trim()
$Out = Join-Path $env:TEMP ("rc9-copyedit-typo-" + (Get-Date -Format 'yyyyMMdd-HHmmss'))

# 1. 可逆、幂等隔离重放（37 写 + 15 留审）
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_copyedit_typo.replay `
  --base $Base --stock $Stock --inventory $Inv --output "$Out/replay"

# 2. 增量对账与共享审计（两步均可独立验证）
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_copyedit_typo.guards `
  --inventory $Inv --base $Base --base-audit $BaseAudit --candidate "$Out/replay/candidate" --stock $Stock --output "$Out/audit-inc"
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.audit_rc9_data_dispositions `
  --inventory $Inv --layer "$Out/replay/candidate" --stock $Stock --output "$Out/audit-shared"

# 3. RC9 原生加载、10627 规则回读、oO0o 高亮命中、Market.getOnOrAt() 及运行期正负控
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_copyedit_typo.native `
  --base $Base --candidate "$Out/replay/candidate" --stock $Stock --formal $Formal --output "$Out/native"

# 4. 隔离单测 + 静态检查
uv run --project para_tranz --locked python -X utf8 -m unittest para_tranz.temporary_scripts.rc9_copyedit_typo.test_batch -v
uv run --project para_tranz --locked ruff check temporary_scripts/rc9_copyedit_typo
uv run --project para_tranz --locked ruff format --check temporary_scripts/rc9_copyedit_typo
uv run --project para_tranz --locked ty check temporary_scripts/rc9_copyedit_typo
```
