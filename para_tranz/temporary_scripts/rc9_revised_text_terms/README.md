# RC9 `changed_text_substantive` 102 项逐格核对与 `stage: 0` 导出包

本包针对 `%TEMP%/rc9-research-0985-8bd69f7b/report/pending_1289_classified.tsv` 中 `subcat=changed_text_substantive` 的 **102** 项 `data/campaign/rules.csv` `$text` 词条，对照 `%TEMP%/rc9-display110-2783ce3e/tooltip_scripts/{candidate,audit,terms}`、RC9 原版 `F:/Game/Starsector/0985-RC9/starsector-core` 与 RC8 `original/` / `localization/` 完成逐格语义、可见性与上下游核对。

## 分类处置汇总（合计 102 项）

| 分类 | 数量 | 处置方式 | 说明 |
| --- | ---: | --- | --- |
| 需重新汉化 | **82** | 导出 RC9 原文 `stage: 0` 空译 | 按键记录具体差异、`$变量`、高亮命令（`Highlight`/`SetTextHighlights`）、`OR` 分支、`* * *` 与旧译瑕疵提示；含 `#5992` 前导空格键 `rules.csv# gaFCReturnHubLeague$text` 与 `#7415` 尾字节 `0x93` 归一化 |
| 明确可复用旧译 | **8** | 单列证据移交，**不写覆盖** | `#4529`、`#4551`（含既有 `[联盟宪章]` 文风）、`#4562`（仅补全分段引号）；`#6685`（删多余 `you`）；`#9435`（补 `the`）；`#9486`（破折号改句号）；`#10861`（删旧译本未译出的 `at first`）；`#11061`（补 `Orcus`，旧译已作 `Orcus Rao`） |
| 排除：`terms/draft` 已收录 | **10** | 排除不重复导出 | `#4540..4542`（三一速子委任）、`#7370/#7373`（奖学金余额）、`#11317/#11362/#11370/#11371`（Imoinu 对话）、`#11580`（Hannan 拒绝入盟） |
| 排除：失效清空规则 | **2** | 排除不导出 | `#1292 convEnd2$text` 与 `#11241 ImoinuUmbraGreeting$text` 在 RC9 中正文均已清空为纯控制跳转 |

另：`#7977 gaRRChurchGreeting1faithful$text` 与 `#9372 fwtOpenCommGenericAggroNoPay$text` 原文虽仅微调拼写，但 RC8 旧译存在 `$HisOrHer`/`$heOrShe` 大小写或格位错配；`#8189 soeHouseRaoUnsure1$text` 旧译误将 `Hegemony navy` 译作“后备舰队”；`#12357 PKSentinelHubConfInB$text` 旧译含“发现 。”多余空格且 Sentinel 批已标记不沿用；四者均不可直接复用，已纳入 **82** 项 `stage: 0` 并在上下文逐一标明。

## 复跑命令

所有产物只写入系统 `TEMP` 下尚不存在的新目录，不改动仓库正式资源、共享脚本/文档、旧 TEMP 目录或指针：

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$Out = Join-Path $env:TEMP ('rc9-revised-text-' + [guid]::NewGuid().ToString('N').Substring(0, 8))

# 1. 导出 stage:0 空译草稿与可复用/排除证据清单
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_revised_text_terms.export --output $Out

# 2. 原生 Rules 装载、CsvFile 往返、派发与 oO0o 高亮正负控实测（另用新目录）
$NativeOut = Join-Path $env:TEMP ('rc9-revised-text-native-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_revised_text_terms.native --output $NativeOut

# 3. 隔离单测与静态检查（在 para_tranz/ 下）
Set-Location para_tranz
uv run --locked python -X utf8 -m unittest temporary_scripts/rc9_revised_text_terms/test_batch.py -v
uv run --locked ruff check temporary_scripts/rc9_revised_text_terms
uv run --locked ruff format --check temporary_scripts/rc9_revised_text_terms
uv run --locked ty check temporary_scripts/rc9_revised_text_terms
```
