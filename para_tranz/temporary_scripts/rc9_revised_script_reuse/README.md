# rc9_revised_script_reuse

独立复核并重放旧版清单 `git show 4930bc23:para_tranz/temporary_scripts/rc9_revised_script_review/manifest.py` 中 `reusable_legacy` 分类下的 15 格 `rules.csv` `$script` 线索，在不恢复 `rc9_revised_script_review` 包、不改动共享代码与正式文件的前提下，在独立新 `TEMP` 目录完成可逆隔离重放、增量与共享审计对账、单元测试及 RC9 原生整表与运行期正负控验证。

## 目录内容

- [__init__.py](__init__.py)：包标识文件。
- [guards.py](guards.py)：15 格复用清单 `SPECS`、按命令族细化的 `$script` 守卫、`verify_audit_overlay` 共享钩子及增量审计 `audit_incremental` 入口。
- [replay.py](replay.py)：后继基底兼容的新 `TEMP` 可逆隔离重放入口，内置幂等重放、单表差量与非 UTF-8 字节校验。
- [native.py](native.py)：RC9 原版整表回读、补丁合并读回、`VerifyRevisedScriptReuseNative` 编译与正负控运行验证入口，拒绝日志出现 `Problem with command` 或 `Exception:`。
- [VerifyRevisedScriptReuseNative.java](VerifyRevisedScriptReuseNative.java)：RC9 原生 `Rules.o00000` 加载、AST 令牌结构一致性、`oO0o` 高亮匹配、`AddPopGrowth`、`showMap`、门派派发执行与 5 组负控探针。
- [test_batch.py](test_batch.py)：隔离单元测试，覆盖 15 格清单形态、可调留审切换、`replay` 幂等与失败回退、字节拒绝、`showMap`/括号/引号边界及增量审计钩子。

## 15 格 `$script` 复核结论（全部核准复用）

只读基底 `%TEMP%/rc9-review-02df8a82/reuse/{candidate,audit,terms}` 下，15 格在 `manifest` 与 `terms/{draft,recheck}` 中均无冲突，均通过术语、同行正文、高亮、派发与控制字段核对：

| 序号 | 规则 `id` | 复用动作 | 术语 / 控制 / 同行与高亮实测 | Askonia 同源线索 |
| ---: | --- | --- | --- | --- |
| 1246 | `ngcMercPicked` | `AddTextSmall "获得一名 1 级军官" good` + `SetTextHighlights "1 级军官"` | 保留 RC9 末尾 `FireBest NGCSelectDifficulty`；原生 `oO0o` 稳定命中 `[1 级军官]` | 无 |
| 1251 | `ngcKitePicked` | `AddTextSmall "获得一名 1 级军官" good` + `SetTextHighlights "1 级军官"` | 同 `#1246`，保留 RC9 `FireBest NGCSelectDifficulty` | 无 |
| 3338 | `BFFImmBornBuyerOptHubD` | `SetTooltip bffi_mmBornBuyerLeague "..."` | RC9 `demarch` 规范为 `demarchon` 与旧译 `民选统领` 一致；同行 `$options` 为 `verified_write`；保留末尾引号外空格同构行为 | 与 Askonia `demarchon -> 统领/大统领` 一致 |
| 5441 | `gaFCFikenhildBioneB2` | `AddTextSmall "获得了 Finlay Siyavong 的通讯 ID" highlight` | 对齐主表已有规范译名；同行 `$text`/`$options` 为 `verified_write`；保留 RC9 移动与隐藏控制命令 | 下游 `SD7S*` 三条同源提示可复用 |
| 5466 | `gaFCFikenhildSiyavongInterruptEnd` | `AddTextSmall "获得了 Finlay Siyavong 的通讯 ID" highlight` | 同 `#5441`；保留 RC9 `MovePersonToMarket` 与 `SetPersonHidden` | 同 `#5441` |
| 5517 | `gaFCFikenhildCavinLeave3End` | `AddTextSmall "获得了 Finlay Siyavong 的通讯 ID" highlight` | 同 `#5441`；保留 RC9 `MovePersonToMarket` 与 `SetPersonHidden` | 同 `#5441` |
| 5666 | `gaFCScavengerWait3` | `AddTextSmall "探测到货仓离舰" highlight` | 同行 `$text`/`$options` 为 `verified_write`；原样保留 `#Call $global.gaFC_ref updateStage` 注释与 RC9 行尾空格 | 无 |
| 5675 | `gaFCScavengerThreaten2` | `AddTextSmall "探测到货仓离舰" highlight` | 同 `#5666`；原样保留 `MakeOtherFleetGoAway`/`NonHostile` 控制 | 无 |
| 8037 | `gaTJMissionText4` | `Call $global.gaTJ_ref showMap "目标：$gaTJ_planetName "` | 同行 `$text` 当前仍为英文（`pending`），`Highlight $gaTJ_dist` 在原生 `oO0o` 下正常命中 `[12.4]`；`showMap` 与 `rc9_showmap_titles` 前例一致，保留标题末尾空格 | 无 |
| 8790 | `LOCRPremoveBecauseColony2` | `AddTextSmall "被困海盗已获救" good` + `AddPopGrowth 2 90 "获救的被困海盗"` | 同行 `$text` 为 `verified_write`；保留 RC9 `FireBest MarketPostDock`；原生运行 `TempImmigrationModifier` 正常生成人口增长词条 | 无 |
| 8904 | `LOCRLremoveBecauseColonyA2` | `AddTextSmall "卢德异端获救" good` + `AddPopGrowth 5 90 "被救回的卢德异端"` | 同行 `$text` 为 `verified_write`；保留 RC9 `FireBest MarketPostDock` | 无 |
| 8909 | `LOCRLremoveBecauseColonyB2` | `AddTextSmall "卢德异端获救" good` + `AddPopGrowth 5 90 "被救回的卢德异端"` | 同 `#8904` | 无 |
| 9015 | `locrlfOfferTextBar2` | `Call $locrlf_ref showMap "目标：$locrlf_systemName"` | RC9 已将带半角引号故障的 `"信徒"` `SetTooltip` 迁至 `*2optA`；当前仅留存 `showMap`；同行 `$text` 仍为英文且含 `Highlight $locrlf_rewardAmount`，`oO0o` 命中 `[35,000]`；保留 `FireAll locrlfOfferTextBar2opts`；B7 守卫未锁本格 `$script` | 无 |
| 9022 | `locrlfOfferTextContact2` | `Call $locrlf_ref showMap "目标：$locrlf_systemName"` | 同 `#9015`；保留 `FireAll locrlfOfferTextContact2opts` | 无 |
| 10764 | `sdtuPostHyderPrisonerRespA` | `AddTextSmall "'叛国' 的军官被转交给 辛达强权 INTSEC 羁押" highlight` | 与 `rc9_addtextsmall_batch7` 已核准的 `#10771 sdtuPostHyderPrisonerRespC3` 逐字一致；同行 `$text` 为 `verified_write` | 与 Askonia `辛达强权` 译法一致 |

## 交接注意事项

1. [Askonia 联合导出](../rc9_askonia_new_terms/README.md)核对 `#5441`、`#5466`、`#5517` 三条回执后，只复用 `SD7SPLdecryptionSel2a`、`SD7SdecryptionPLreynard2`、`SD7SdecryptionPLhorus3` 的同源通讯 ID 提示。
2. 错别字原样复用边界：`#5666` 与 `#5675` 的 RC8 旧译使用 `"探测到货仓离舰"`，而同行 `#5675$text` 及邻近 `gaFCScavengerDefeated` 作 `"货舱"`。按本批不自行改译规则保持原样复用，后续如需统一交由 `copyedit/typo` 或平台集中校准。
3. 同行仍为英文的三格：`#8037 gaTJMissionText4`、`#9015 locrlfOfferTextBar2`、`#9022 locrlfOfferTextContact2` 当前层 `$text` 仍为 `pending` 英文；`#8037` 原译在 `changed_source` 中缺右引号且含 `$gaTJ_HeOrShe应该` 粘连，`#9015/#9022` 的 `$text` 由 `rc9_paired_highlight` B7 因 `{$locrlf_rewardAmount` 脏左花括号留审。本批只复用各自 `$script` 中的 `showMap`，不越界改写同行 `$text`。
4. 可调留审机制：`guards.py` 通过 `HELD_SPECS` 与 `verify_overlay(..., base_overlay=...)` 支持任意条目退回留审而不改核心流程。

## 验证命令（新 `TEMP` 示例）

在仓库根目录执行：

```powershell
$Base = "$env:TEMP\rc9-review-02df8a82\reuse\candidate"
$BaseAudit = "$env:TEMP\rc9-review-02df8a82\reuse\audit"
$Stock = "F:\Game\Starsector\0985-RC9\starsector-core\data\campaign\rules.csv"
$Inv = "$((Get-Content -Encoding utf8 $env:TEMP\starsector-rc9-current-use-audit.txt -Raw).Trim())\data-inventory-checked\data-audit.json"
$Out = "$env:TEMP\rc9-revised-script-reuse-$([guid]::NewGuid())"

uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_revised_script_reuse.replay --base $Base --stock $Stock --inventory $Inv --output "$Out\replay"
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_revised_script_reuse.guards --inventory $Inv --base $Base --base-audit $BaseAudit --candidate "$Out\replay\candidate" --stock $Stock --output "$Out\audit-inc"
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_revised_script_reuse.native --base $Base --candidate "$Out\replay\candidate" --stock $Stock --output "$Out\native"
uv run --project para_tranz --locked python -X utf8 -m unittest para_tranz.temporary_scripts.rc9_revised_script_reuse.test_batch -v
```
