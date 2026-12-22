# RC9 同源 `rules.csv` 正文第二组 40 键隔离复核说明

本说明与逐键证据台账 [data_migration_rule_text_second40_evidence.tsv](data_migration_rule_text_second40_evidence.tsv) 对应，覆盖 `rules.csv` 中紧接首组 40 键（`#493–#1053`）之后、按 canonical 零基索引升序选取的 40 条 `pending + same_key_same_source_candidate + $text` 词条（`#1073–#2356`）。可复跑隔离装配入口为 [replay.py](../../para_tranz/temporary_scripts/rc9_rules_display_text_second40/replay.py)，仅向新建 TEMP 候选输出写入精确 4 格，不改写仓库 `localization/`、平台词条或共享 live 指针。

## 动态锚点与漂移核查

- 运行时通过 `starsector-rc9-remaining-data-f531f795` 与 `starsector-rc9-current-use-audit.txt` 动态解析 canonical DATA / AUDIT / USE / FORMAL 指针（不硬编码用户目录），基线为 `189c384a`（`16,417` 条写入回执、`16,413` 条 `verified_write`、`27` 条 `not_loaded`、`9` 条 `covered_alias`、`1` 条 `retain_rc9`、`1,397` 条 `pending`）。
- 若后续有不相交正式批次前移，`replay.py` 会从当前 `AUDIT` 动态重锚并推导预期台账增量，同时继续要求 40 个目标键仍处于 `pending + same_key_same_source_candidate + $text`、且 `not_loaded >= 27`（保留 `review20` 3 条核销）。
- 漂移核查：首批 9 正文（`bc915e14`）与 20 键同源选项专项批（`189c384a`）先后推进期间，上述 40 个目标键仍全部处于 `pending + same_key_same_source_candidate + $text`，且其下游选项/触发链未发生意外漂移。

## 40 键处置汇总

| 处置分类 | 数量 | 精确索引 | 说明 |
| --- | ---: | --- | --- |
| `exact_approved_for_isolated`（安全隔离试写候选） | 4 | `1211, 1212, 1677, 2132` | 同源同控制，通过 `check_rule_text` 与 RC9 `oO0o`/脚本原生验证，可原样沿用 canonical 旧译。 |
| `held_existing_overlap`（既有暂挂重合） | 8 | `1475, 1513, 1519, 1530, 1540, 1565, 1780, 1782` | 与 `rule_lpp_hook_rc9_holds.tsv`（6 条）及 `data_migration_rc9_volturn_holds.tsv`（2 条）重合，保留原暂挂不动。 |
| `held_cn_omission_followup_candidate`（缺代词中文省译后续候选） | 7 | `1959, 1969, 2249, 2271, 2308, 2310, 2316` | 仅缺惯用属格/反身代词或续接主语且有明确中文省译证据，已跑通控制与原生渲染对照，但受现行严格变量计数守卫 `check_rule_text` 拦截，继续保持 `pending`，不纳入本批试写。 |
| `held`（其余人工留审） | 21 | `1073, 1074, 1076, 1078, 1224, 1302, 1305, 1370, 1393, 1400, 1405, 1416, 1427, 1580, 1582, 1940, 1981, 2208, 2251, 2353, 2356` | 含 `[]`/`{}` 脏标记（13）、`oO0o` 中文标点边界导致高亮失效或上游变量错写（3）、多译/误译/硬编码量词/混用大小写/漏 `$PlayerName`（5）。 |

## 关键核查结论

1. **高亮边界负控（`#1580, #1582, #1416`）**：经 RC9 `com.fs.starfarer.ui.oO0o` 渲染器实测，`#1580`（`解释说，10 单位`）与 `#1582`（`提供捐助。10 单位`）因中文逗号/句号后未加空格，导致 `SetTextHighlights 10` 命中为空（`[]`，英文为 `[10]`），不可因 `check_rule_text` 通过而放行；`#1416` 正文含上游笔误 `$ise_bribeAmountDGS`（脚本为 `$igr_bribeAmountDGS`），且 `，嗯，$ise_bribeAmountDGS` 同理在同值时丢失边界高亮。
2. **语义与代词陷阱（`#1427, #1940, #2251`）**：`#1427 sal_derelictDefault` 删去 `$aOrAn` 并硬编码“一艘”，会覆盖探测卫星、采矿站与日冕分流器等非舰船实体；`#1940` 末句将 `$hisOrHer` 误作主格（`随后$hisOrHer对着通讯器`）且同段混用 `$HeOrShe/$heOrShe`；`#2251` 备选 2 漏译 `"Captain $PlayerName,"`。以上均不属安全中文省译。
3. **隔离装配与原生验证（TEMP 可复跑入口：`1211, 1212, 1677, 2132`）**：
   - 可复跑入口（`$Second40Out` 须为 `$env:TEMP` 下尚不存在的新目录）：
     ```powershell
     uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_rules_display_text_second40.replay --output $Second40Out
     ```
   - 全表对比与回执：`674` 个覆盖文件仅 `data/campaign/rules.csv` 改动；`2,039` 条首遍写入、`text40`（`9` 写入/`31` 留审）、`review20`（`8` 写入/`3` `not_loaded`/`9` 留审）及 `changes.json` 完整保留；`verified-mapped.json` 从 `16,417` 增至 `16,421`（仅新增 `4` 条 `verified_write` 回执）。
   - 对账守卫 `verify_second40_text_overlay` 已并入 `audit_rc9_data_dispositions.py`：`17,847` 条记录中仅 `[1211, 1212, 1677, 2132]` 由 `pending` 转为 `verified_write`（`16,413 -> 16,417`），`pending` 由 `1,397` 降至 `1,393`（`same_key_same_source_candidate` `653 -> 649`），`review20` 的 `3` 条 `not_loaded`（`#8129/#10941/#11404`）连同既有核销合计 `27` 条完整保留。
   - RC9 原生读取（`VerifyRc9DisplayBodyReadback` + `formal/reviewed/starfarer_obf.jar`）：三端（`stock→baseline` `11,329`、`baseline→candidate` `4` 条 `text`、`stock→candidate` `11,333`）均为 `10,627` 条规则 ID，非目标显示字段与控制字段零变化。
   - RC9 原生规则探针（`VerifyRc9Second40Probe`）与正负控：装载期变量警告多重集一致（`502` 条）；`main` 模式 `12` 个正控场景在三端 `events/memory/smallTexts/highlightCalls` 与选项 ID 全等、`#1211/#1212` `oO0o` 精确高亮 `[1234]/[500]`、`#1677` 正确穿过 `lppEnding4makeTea -> lppEnding5blind -> LPPEnding5blindOptions`、`#2132` 保留 `DoCanAffordCheck` 行为；正负控验证逆向逐字节还原、重放幂等、`oO0o` 边界负控（`#1580/#1582/#1416/#2353`）、未声明留审篡改拦截与 `check_rule_text` 未放宽。以上均为隔离探针验证，**未开启完整游戏客户端实机测试**。
