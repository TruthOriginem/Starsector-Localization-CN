# RC9 同源 `rules.csv` 正文第三组 40 键复核与晋升说明

本说明与逐键证据台账 [data_migration_rule_text_third40_evidence.tsv](data_migration_rule_text_third40_evidence.tsv) 对应，覆盖 `rules.csv` 中紧接第二组 40 键（`#1073–#2356`）之后、按 canonical 零基索引升序选取的 40 条 `pending + same_key_same_source_candidate + $text` 词条（`#2485–#4083`）。可复跑装配与校验入口为 [replay.py](../../para_tranz/temporary_scripts/rc9_rules_display_text_third40/replay.py)，仅向新建 TEMP 候选输出写入精确 12 格（8 原样 + 4 称谓大小写唯一对齐），其余 28 键继续保留 `pending`，不改写仓库 `localization/` 或平台词条。

## 动态锚点与无交叠核查

- 运行时通过 `starsector-rc9-remaining-data-f531f795` 与 `starsector-rc9-current-use-audit.txt` 动态解析 canonical DATA / AUDIT / USE / FORMAL 指针（不硬编码用户目录）。
- 本批已重锚至 `8b25ef5b`（包含 `dd99cbda` `#9806` `not_loaded` 核销与 `8b25ef5b` `MarketTooltipFactory$8` 正式 Jar 更新）对应的正式基线：
  - DATA：`dd99cbda`（`16,421` 条写入回执、`674` 个 overlay 文件）
  - AUDIT：`dd99cbda`（`17,847` 行：`16,417` `verified_write`、`1,392` `pending`、`28` `not_loaded`、`9` `covered_alias`、`1` `retain_rc9`、`51` `missing_key`）
  - USE：`starsector-rc9-use-audit-863c4949`
  - FORMAL：`rc9-mtf8-formal-0985-20261211-203500/bundle/formal`
- 无交叠核查：第三组 40 个目标键（`#2485–#4083`）在 `dd99cbda` 基线下全部处于 `pending + same_key_same_source_candidate + $text`，与 `#9806`、`second40`（`744347a9`）、`review20`（`189c384a`）、`text40`（`bc915e14`）、`74-batch`、`2,039` 条首遍写入及既有核销/暂挂清单零交叠，且跑前跑后输入文件 SHA-256 指纹一致。

## 40 键处置汇总

| 处置分类 | 数量 | 精确索引 | 说明 |
| --- | ---: | --- | --- |
| `exact_approved_for_isolated`（原样安全试写候选） | 8 | `2514, 2522, 3001, 3011, 3150, 3249, 3255, 3431` | 同源同控制，通过 `check_rule_text` 与 RC9 `oO0o`/脚本原生验证，原样沿用 canonical 旧译。 |
| `person_case_repaired_for_isolated`（称谓大小写唯一对齐试写候选） | 4 | `4054, 4055, 4056, 4070` | 沿用 `bc915e14` 既有称谓大小写唯一对齐规则（`$hisOrHer -> $HisOrHer` 或 `$heOrShe -> $HeOrShe`），通过 `check_rule_text` 与 `FireAll BFFIstationTalkHub` 男女 NPC 原生探针验证。 |
| `held_existing_overlap`（既有暂挂重合） | 2 | `2889, 3669` | 与 [rule_lkevirens_rc9.tsv](../../para_tranz/temporary_scripts/rule_lkevirens_rc9.tsv)（`#2889` `$PlayerName` vs `$playerName`）及 [data_migration_menes_buyer_holds.tsv](data_migration_menes_buyer_holds.tsv)（`#3669` 唯一发布者注释停用）重合，保留原结论与暂挂。 |
| `held_cn_omission_followup_candidate`（缺代词中文省译后续候选） | 7 | `2502, 2551, 2581, 2612, 2617, 2619, 3870` | 仅缺续接主语或惯用属格代词且有明确中文省译证据，受现行严格变量计数守卫 `check_rule_text` 拦截，继续保持 `pending`，不放宽现有守卫。 |
| `held`（其余严格人工留审） | 19 | `2485, 2570, 2655, 2670, 2696, 2703, 3163, 3164, 3168, 3171, 3197, 3213, 3392, 3781, 4073, 4074, 4076, 4081, 4083` | 含脏花括号与边界耦合（11）、无花括号但 `oO0o` 高亮目标失配（2：`#3168`、`#3781`）、混用变量大小写或语义误译（6）。 |

## 关键核查结论

1. **高亮与标点边界负控（`#3781, #3168, #3163, #3164, #2570, #2696, #2703, #3197, #3213`）**：
   - `#3781`（`10000` 缺逗号）与 `#3168`（高亮词被翻译为中文）虽通过 `check_rule_text`，但经 `com.fs.starfarer.ui.oO0o` 实测高亮命中均为空 `[]`；`#3163/#3164/#2570/#2696/#2703/#3197/#3213` 仅去花括号而不处理中文标点空格边界同样会丢失高亮命中。安全候选 `#3150 BFINstart5` 两处 `50,000` 均保留前后空格，三端原生 `oO0o` 均精确命中 `[50,000, 50,000]`。
2. **既有暂挂与混合变量大小写/语义负控（`#2889, #3669, #2485, #4073, #4074, #4076, #4081, #4083`）**：
   - `#2889` 虽有大小写双键供给但受变量拼写门禁及同簇暂挂阻断；`#3669` 经原生 `getAllMatching("BFFImpBuyerHub")` 实测无活跃发布者；`#4073/#4074/#4076/#4081/#4083` 存在同段混用 `$HeOrShe/$heOrShe` 或 `$HisOrHer/$hisOrHer`、合并或漏译，`repair_person_token_case` 均拒绝自动对齐。
3. **隔离装配、对账与原生验证（未启动完整游戏客户端）**：
   - 覆盖与回执：`674` 个覆盖文件仅 `data/campaign/rules.csv` 改动 `12` 格（逆向切片逐字节还原，重放幂等 `0` 写）；`2,039` 条首遍写入、`changes.json`、`text40`（`9` 写）、`review20`（`8` 写 / `3` `not_loaded`）、`second40`（`4` 写）与 `#9806`（`not_loaded`）完整保留；`verified-mapped.json` 从 `16,421` 增至 `16,433`。
   - 对账守卫：`verify_third40_text_overlay` 已并入 `audit_rc9_data_dispositions.py`（完整保留 `verify_yaribay_followup_not_done_retirement` 及既有全部守卫与核销闭包）。`17,847` 行真实前后对账仅上述 `12` 个索引由 `pending` 转为 `verified_write`，正式汇总直接达成 `write_receipts=16,433`、`verified_write=16,429`、`pending=1,380`（`same_key_same_source_candidate=637`、`review_rule_action_or_markup=443`、`changed_source=249`、`missing_key=51`）、`not_loaded=28`、`covered_alias=9`、`retain_rc9=1`。
   - 原生全表读取与探针：`VerifyRc9DisplayBodyReadback`（基于 `rc9-mtf8-formal-0985-20261211-203500/bundle/formal/reviewed/starfarer_obf.jar`）实测三端均为 `10,627` 条规则 ID（`stock→baseline` `11,333`、`baseline→candidate` `12`、`stock→candidate` `11,345`）；[VerifyRc9Third40Probe.java](../../para_tranz/temporary_scripts/rc9_rules_display_text_third40/VerifyRc9Third40Probe.java) 以代理（proxy）接口承载 `Rules` / `oO0o` 运行期，实测 `502` 条既有装载告警一致、`23` 个正控场景与高亮/多跳/男女 NPC 分支全部通过，`2` 组正控与 `30` 项负控拦截全部通过，独立预览副本上的 `14` 个 `followup` 省译场景与正式候选严格隔离。

## 复跑入口

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_rules_display_text_third40.replay --output $Third40Out
```

`$Third40Out` 须为 `$env:TEMP` 下尚不存在的新目录。
