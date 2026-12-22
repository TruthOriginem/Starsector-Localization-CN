# RC9 `askoniaCrisis2.csv` 新增在役可见待译词条审核与导出包

本包针对 RC9 新增规则表 `data/campaign/rules/askoniaCrisis2.csv`（由 `data/config/settings.json` 第 1300–1303 行与 `data/campaign/rules.csv` 一并加载；RC8 同路径不存在），复用项目现有 `CsvFile` 与规则解析逻辑，筛选在役、玩家可见且无合格同源旧译的 `text` / `options` / `script` 显示字段，在新建 TEMP 目录生成独立、可复跑的 `stage: 0` 空译 RC9 JSON 及三类可核对清单。

## 完整交付入口

在仓库根运行 `join`，显式指定已验的主表 DATA 层和 FORMAL 目录。只读输入，输出限新 TEMP；独立表尚未纳入 RC8 映射，不改变主表回执、盘点或指针。

```powershell
$ptr = Join-Path $env:TEMP 'starsector-rc9-remaining-data-f531f795'
$layer = (Get-Content -Encoding utf8 "$ptr/checked-data-layer-pointer.txt" -Raw).Trim()
$use = (Get-Content -Encoding utf8 "$env:TEMP/starsector-rc9-current-use-audit.txt" -Raw).Trim()
$formal = (Get-Content -Encoding utf8 "$use/latest-formal-v3-replay.txt" -Raw).Trim()
$core = 'F:/Game/Starsector/0985-RC9/starsector-core'
$out = Join-Path $env:TEMP ('rc9-askonia-' + [guid]::NewGuid().ToString('N'))
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_askonia_new_terms.join `
  --core $core --layer $layer --formal $formal --output $out
```

`combined/data/campaign/rules/askoniaCrisis2.json` 为 7,160 个区分大小写的唯一键。以下三个分包与合包二选一，不重复导入：

| 子目录 | 数量 | 处置 |
| --- | ---: | --- |
| `draft` | 6,410 | 首轮待译，`stage:0`。33 条同源片段分布于 29 格，全部保留整格空译。 |
| `recheck` | 12 | `stage:0` 空译复审。3 组消息正文与高亮共 6 格、3 格 `Burn bright.`、酒吧返回、关闭通讯界面与 `"No."` 各 1 格。 |
| `reuse` | 738 | 729 个选项、4 段正文、2 个酒吧事件脚本、3 个通讯 ID 脚本。目标仅标 `stage:1`，不继承来源审核等级。 |

[精确同源与脚本](../rc9_askonia_exact/README.md)的 89 格和[导航标签](../rc9_askonia_navigation/README.md)的 624 格均有唯一已审译文。其余 37 格逐一与主表核准回执比对：10 个 `cutCommLink:Cut the comms` 仅取 `GAPZArroyoKelise3` 同一行；8 个 TriPad 转接沿用 `gaDHOhookStart` 的标签，核实各自后继动作；2 个 Fortuna 点头和 2 个 Hannan 秘书拒见分别沿用 `imoinuUmbraGoBackB` 和 `RHannanGreetingRealGAFCnope` 的同文正文。另 3 格仅复用 Finlay Siyavong 的通讯 ID 显示行，必须同时确认主表 `#5441`、`#5466`、`#5517` 的旧译与回执，保留独立表其余命令。历史层若三条回执均未写入，保留 735 格复用、15 格复审；拒绝部分写入。当前剩余 12 格见 `checklists/hold_manifest.json`。

`overlay/` 只写独立表。对照原版逐格检查，二次写入逐字节一致，反向还原零格差异。`native_verify/` 用 FORMAL 的四个 Jar 和实际候选主表联合加载，验证 16,141 个规则 ID、738 格差分、选项顺序与标识、正文、脚本参数、正负控及原版与候选各 678 条同集告警。`summary.json` 仅在全部通过后生成。设置 `RC9_ASKONIA_CORE`、`RC9_ASKONIA_LAYER`、`RC9_ASKONIA_FORMAL` 后运行 `rc9_askonia_new_terms.test_join` 可复跑联合集成测试。

## 盘点与导出统计

- **CSV 总行分解**：`6,124` 行 = `357` 条 `#` 注释行 + `253` 条空 ID 行 + `5,514` 条有效规则（与 `data/campaign/rules.csv` `10,627` 条零重名、零大小写冲突；原生 `Rules` 联合装载 `16,141` 条）。
- **DEV / 测试隔离**：排除 `273` 条开发测试规则（`267` 条直接规则 + `6` 条仅由其派发的子规则；保留含 `Devastation` 字样的 `PostSDRreynardTalkHectorDev` 与 `SEFwrapWinnerDefaultDev4`），余 `5,241` 条非 DEV 规则（`15,723` 个字段格）。
- **导出与排除**（`stage: 0` 空译 JSON 共 **`6,410`** 条）：
  - `$text`：`3,473` 条导出；排除 `1,760` 条无可见载荷（含 3 条 `* * *`）与 `8` 条 RC8 同源可复用原文。
  - `$options`：`2,117` 条导出；排除 `2,388` 条无可见载荷、`2` 条纯 `#` 注释、`101` 条 RC8 同 `id:label` 选项、`633` 条单一标准导航标签（如 `Continue` / `Cut the comms` / `Leave` / `Cut the comm link` 等，兼容含连字符的选项 ID）。
  - `$script`：`820` 条导出；排除 `1,733` 条无可见载荷（含 44 条纯数字高亮）、`11` 条纯 `#` 注释、`2,667` 条纯控制命令（含 `SetShortcut ... "ESCAPE"`）、`2` 条纯文件代码 ID（`ANDRADA-*`，RC8 `sdtuDebrisData1` 保持英文）、`8` 条 RC8 同源可复用脚本（3 条 `AddTextSmall`、3 条与同源 `$text` 成对的 `Highlight "message for you"`、2 条 `AddBarEvent`）。

## 重点边界与可核对清单

导出同时生成 `checklists/` 下的 `reusable_items.{json,tsv}`（`783` 条）、`mixed_items.{json,tsv}`（`74` 条）与 `hard_display_items.{json,tsv}`（`157` 条，含导出确认与排除对照）：

- **重名与大小写碰撞**：全表无精确重名，但存在大小写碰撞对 `SD7SstartHackHubPLNo`（`$script` 含 `SetTooltip`）与 `SD7SstartHackHubPLno`（`$text`），原生 `Rules` 与 `CsvFile` 均按大小写区分独立加载并分别导出。
- **特殊换行与文本变体**：`24` 条 `$script` 的 `SetTooltip` 含字面量 `\n`（`CsvFile` 归一化为 `^n`，回写测试确认可无损还原为 `\n`）；`18` 条 `$text` 含 `\nOR\n` 随机分支（其中 `greetingDiktatReformerWeaker` 第 1 分支同源 RC8 `greetingDiktatHostileWeaker`）。
- **脚本内难辨显示参数**：收录 `AddText"` 缺空格语法（2 条）、`AddTextSmall` 尾引号残缺（2 条）、`SetTooltip` 首参引号选项 ID（1 条）、`AddBarEvent`（13 条导出 / 2 条可复用）、`SetStoryOption`（9 条）、`AddRaidObjective`（3 条）、`SDR_CMD ... "ACA insurgent activity"`（1 条）、`$callPC` 内存字符串（3 条，下游 `AddTextSmall` 拼接输出）、`SetShortcut` 同格提示（1 条）及独立英文高亮（45 条，含 `flashing` / `insufficient` 两个无引号参数）。
- **验证边界**：`VerifyAskoniaNative` 使用 RC9 随附 JRE、原生 `LoadingUtils`/`G`/`Rules` 装载器验证 `settings.json` 双表联合加载、`16,141` 条规则无冲突、特殊语法解析及 `CsvFile` JSON 导出与 `^n` 回写 roundtrip；未启动完整游戏客户端逐条跑通 5,241 条非 DEV 规则的战役运行时可达性，不虚称全部可达。

## 复跑命令

导出 `stage: 0` RC9 JSON 与三份清单到新建 TEMP 目录（仓库根运行）：

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_askonia_new_terms.export `
  --stock "F:/Game/Starsector/0985-RC9/starsector-core/data/campaign/rules/askoniaCrisis2.csv" `
  --output "$env:TEMP\rc9-askonia-export"
```

执行原生装载、导出回读与 `^n` CSV 写回验证：

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_askonia_new_terms.native `
  --stock "F:/Game/Starsector/0985-RC9/starsector-core/data/campaign/rules/askoniaCrisis2.csv" `
  --output "$env:TEMP\rc9-askonia-native"
```

运行单元测试与集成测试：

```powershell
uv run --project para_tranz --locked python -X utf8 -m unittest para_tranz.temporary_scripts.rc9_askonia_new_terms.test_batch
```
