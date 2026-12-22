# RC9 `B6_pending_text_person_case_broader` 38 格变量变位与大小写核验

本模块核查 `%TEMP%/rc9-research-0985-8bd69f7b/report/batch_candidates.json` 中 `B6_pending_text_person_case_broader` 全组 38 个 `rules.csv` `$text` 候选格（经核全组均为 `other_team=False`、无其他批次重叠、无基底已迁项），基于当前基准 `%TEMP%/rc9-text7-826171d6/replay/{candidate,audit}`、原版 `F:/Game/Starsector/0985-RC9/starsector-core`、盘点 `data-audit.json` 与 `formal/reviewed` Jar 进行隔离重放、审计守卫与原生运行期正负控验证。

## 处置汇总（32 复用 / 6 留审）

- **核准写入（32 格）**：仅对齐 `$variable` 大小写（保留中文原散文、变位语序、控制脚本、触发条件、选项及原版非 UTF-8 字节边界，不新增译文）：
  - **人称代词大小写/混用/变位对齐（29 格）**：`#865 TTmarketWeirdModsOutro2a`、`#871 TTmarketWeirdModsOutro2c`、`#991 TTpatrolWeirdMods0`、`#4074 BFFIstationTalk2sedge`、`#4076 BFFIstationTalk2sedgeZ`、`#5383 gaFCFikenhildBotherVIPoptDsel`、`#5393 gaFCFikenhildBotherQM2`、`#5845 gaFCarchonAskDemarchonAgainNo`、`#5854 gaFCarchonAskDemOptsCsel2b`、`#5868 gaFCarchBeatReynard`、`#6040 postGAFCretiredArchonPL1`、`#6179 gaPZ_adminAstraia7`、`#6191 gaPZ_rkAgree`、`#7587 gaCOPatherOpenCommAfter`、`#7646 gaProbeDenyAid`、`#7652 gaProbeScavCommBefore`、`#7695 gaVIPPirateOpenComm`、`#7739 gaVIPConMerc`、`#7895 gaBAPirateAccept1`、`#7902 gaBAPirateAccept2`、`#7904 gaBAPirateBluff`、`#7942 ttwi_accept`、`#9167 RSOMofferTextContact2`、`#9380 fwt_acceptSelPay`、`#9392 fwtOpenCommPatherAggroNoPay`、`#9400 fwt_acceptPather`、`#9404 fwt_acceptTriTach`、`#10304 ttContactBribeRep500kAccept`、`#10308 ttContactBribeRep1mAccept`。
  - **非人称核心令牌大小写对齐（3 格）**：`#498 abyssalLight_dwellerContSel`（`$shipOrFleet` → `$ShipOrFleet`；RC9 新增 `!$juvenileDweller` 分流幼体）、`#6212 gaPZmercOpenComm`（`$playername` → `$PlayerName`）、`#11908 sdPunExCommsHostile`（`$post` → `$Post`）。
  - **RC8→RC9 非正文变更见证**：`#498`（`conditions` 新增 `!$juvenileDweller`）、`#865`/`#871`（`options` 改派 `TTmarket_weirdModsFakeCutOut`，基底已迁）、`#10304`/`#10308`（`script` 将 `AdjustRep` 对象修正为 `tritachyon`，正文不含势力名）。

### 留审分类列键（6 格）

| 原因分类键 | 说明 | 留审键（`rules.csv#...$text`） |
| --- | --- | --- |
| `hardcoded_gender_pronoun` | 硬编码性别代词导致女性 NPC 触发时与 `$heOrShe` 冲突 | `#7726` `rules.csv#gaVIPReturnToHubGoHostile$text` |
| `semantic_mistranslation` | 旧译存在关键语义误译或动词漏译 | `#4512` `rules.csv#CMSNResignAskToConfirm_default$text`、`#7654` `rules.csv#gaProbeConfront$text`、`#7662` `rules.csv#gaProbeConfrontAfter$text`、`#7668` `rules.csv#gaProbeConfrontAfter3$text`、`#9389` `rules.csv#fwtAcceptPirates$text` |

共享审计同时核对本组回执与第三组原有留审约束。`#4074` 和 `#4076` 仅允许整组核准后按位置调整变量大小写；`#7652` 和 `#7695` 同行脚本只接受原版或持回执的 B4 已核准值。

## 模块结构

- `guards.py`：38 格清单、`TOKEN_CASE_ALIGNED` / `HELD` 处置、按位置索引且零散文改动的 `align_token_case`、RC8/RC9 控制与邻接见证、`verify_b6_batch_scope`、`verify_overlay`、增量对账及分类留审导出（`held-reasons.json`）。
- `replay.py`：面向任意后继基底的轻量可重放包（校验幂等、逆向字节还原、`diff_sites` 精确为 32 格、`overlay/` 仅修改 `rules.csv`、相对增量 `+32 verified_write` / `-32 pending`）。
- `VerifyTextReorderNative.java` & `native.py`：原生全表回读（`VerifyRc9DisplayBodyReadback`：`10,627` 条规则 ID、精确 `32` 格正文差量、`502` 条既有警告零新增）及全部 38 格运行期正负控。
- `test_batch.py`：隔离单元测试、合成后继基底测试（含额外文件与无关预迁规则）及负控测试。

## 复跑命令

从仓库根目录运行，`$OUT` 须为 TEMP 下尚不存在的新目录：

```powershell
$BASE = "$env:TEMP\rc9-text7-826171d6\replay\candidate"
$BASE_AUDIT = "$env:TEMP\rc9-text7-826171d6\replay\audit"
$STOCK = 'F:\Game\Starsector\0985-RC9\starsector-core\data\campaign\rules.csv'
$INV = "$env:TEMP\starsector-rc9-use-audit-863c4949\data-inventory-checked\data-audit.json"
$BATCH = "$env:TEMP\rc9-research-0985-8bd69f7b\report\batch_candidates.json"
$FORMAL = "$env:TEMP\rc9-xp-formal-111e78d7-7b683554\bundle\formal"
$OUT = "$env:TEMP\rc9-text-reorder-verify"

uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_text_reorder.replay --base $BASE --stock $STOCK --inventory $INV --batch-candidates $BATCH --output $OUT
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_text_reorder.guards --inventory $INV --base $BASE --base-audit $BASE_AUDIT --candidate "$OUT\candidate" --stock $STOCK --output "$OUT\audit"
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_text_reorder.native --base $BASE --candidate "$OUT\candidate" --stock $STOCK --formal $FORMAL --output "$OUT\native"
uv run --project para_tranz --locked python -X utf8 -m unittest para_tranz.temporary_scripts.rc9_text_reorder.test_batch
```
