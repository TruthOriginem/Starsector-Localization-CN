# RC9 `B4_pending_script_SetStoryOption_only` 42 键核查与 39 键隔离试写

本包核实 `%TEMP%/rc9-research-0985-8bd69f7b/report/batch_candidates.json` 中的 `B4_pending_script_SetStoryOption_only` 全部 **42 个**候选（按基线 `%TEMP%/rc9-rank-desc-79a4307b/replay/{candidate,audit}` 核对，42 项均处于 `pending`，盘点状态均为 `review_rule_action_or_markup`）：其中 **39 项**通过旧译、命令显示消费、变量占位符、参数结构、选项关联与语义核查，按原样复用 RC8 旧译生成可逆幂等隔离重放；**3 项**因语义误译或偏离故事点日志行为记录而留审 `pending`，不新译、不放宽守卫。

## 1. 处置总览与守卫边界

- **批准复用（39 键，`verified_write`）**：`#503`、`#1754`、`#2258`、`#2497`、`#2643`、`#3559`、`#4093`、`#4121`、`#4845`、`#5186`、`#5189`、`#5192`、`#5685`、`#6131`、`#6335`、`#6437`、`#6775`、`#6850`、`#6874`、`#7493`、`#7518`、`#7568`、`#7651`、`#7694`、`#7751`、`#7811`、`#7916`、`#7927`、`#7979`、`#8314`、`#8670`、`#9325`、`#11439`、`#11482`、`#11489`、`#11492`、`#11795`、`#12031`、`#12114`。
- **关键核查要点**：
  - **命令与参数**：`SetStoryOption` 在 RC9 存在 3 参（`optionId soundId "logText"`，默认 `numPoints=1`、`bonusXPID=optionId`）与 5 参（`optionId numPoints bonusXPID soundId "logText"`）两种形式；全部 42 项的非显示参数及同格其余脚本指令（`ShowImageVisual`、`SetTextHighlights`、`Highlight`、`DoCanAffordCheck`、`FireBest`、`Call`、`MakeOtherFleetImportant` 及内存赋值）均与 RC9 原版完全一致。
  - **变量保留**：`#7493`、`#7518`（`$gaDA_widget`）、`#7916`（`$entity.pwi_item`）、`#7927`（`$entity.pwi2_item`）严格保留 `$` 变量占位符；`Token.getStringWithTokenReplacement` 经原生实测正确替换并同步写入 `StoryOptionParams.logText` 与 `BaseOptionStoryPointActionDelegate.getLogText()`。
  - **选项关联**：41 项绑定同行 `$options`；`#7751 gaVIPRevengeStoryNotWeaker` 同行 `$options` 为空，通过 `gaVIPRevengeOpenComm` 派发 `FireBest GAVIPRevSetStoryOption` 绑定到 `gaVIPRevengeOpenComm$options` 的 `gaVIP_revTrick`。`#11482 pirateSKGreetingUntrustedBad` 的 `SetStoryOption` 绑定同行已译选项 `psk_discussBusinessStory`（RC9 原版下游规则 `pirateStationKingBusinessSelUntrustedBad` 误写为 `$option == psk_discussBusiness`，属原版问题，不影响本项 `$script` 原样复用）。
  - **同行显示列隔离（678 / `#7444` 安全）**：`guards.py` 仅校验 `$script` 与控制字段（`id`、`trigger`、`conditions`、`notes`），**刻意不锁定同行 `$text` 与 `$options` 为英文**，避免阻断 `#7444`、678 同源正文或其他选项批（如 `#4846 mercs_leavingOptions$options`）的独立复用。
  - **整批原子性**：`guards.verify_overlay` 要求 39 键回执要么全在、要么全无，且 3 个留审键永不写入、永无回执。

## 2. 留审明细（3 键，保持 `pending`）

| 盘点索引 | 规则键 | 处置分类 | RC9 原文 `logText` | RC8 旧译 `logText` | 留审原因 |
| ---: | --- | --- | --- | --- | --- |
| `7717` | `rules.csv#gaVIPMercOption6$script` | `hold_semantic_mistranslation` | `Tricked mercenary looking to kidnap Kanta's relative` | `欺骗雇佣兵说他试图绑架 Kanta 的亲属` | 主客倒置：原文意为“欺骗企图绑架 Kanta 亲属的雇佣兵”（玩家伪造冷冻舱骗取赏金），旧译误作向雇佣兵宣称他企图绑架 |
| `9382` | `rules.csv#fwtOpenCommPirates$script` | `hold_semantic_mistranslation` | `Bluffed pirate to keep $entity.fwt_thing` | `对海盗虚张声势来得到 $entity.fwt_thing ` | 动词错误：玩家已持有 `$entity.fwt_thing` 并假借 Kanta 名号吓退海盗以“保住/留住”（`keep`），旧译误作“得到”且带尾空格 |
| `9391` | `rules.csv#fwtOpenCommPatherAggroNoPay$script` | `hold_semantic_retranslation` | `Bluffed Pather to keep $entity.fwt_thing` | `为了留下 $entity.fwt_thing 而开始你的表演` | 漏译核心动作与对象（`Bluffed Pather` 对左径分子虚张声势）并改写为网络梗用语“而开始你的表演”，偏离故事点日志语义 |

## 3. 主线程接入入口

- `para_tranz.temporary_scripts.rc9_story_option_scripts.guards.verify_overlay(stock, overlay, receipts)`
- 或带盘点校核的 `para_tranz.temporary_scripts.rc9_story_option_scripts.guards.verify_inventory_and_overlay(inventory, stock, overlay, receipts)`

## 4. 复跑、审计、原生验证与单测命令

以下 `$Out` 必须为 `%TEMP%` 下尚不存在的目录，运行过程中不改动基线、旧 TEMP、live 指针、`original/`、`localization/`、游戏目录、平台或远端：

```powershell
$Base = Join-Path $env:TEMP 'rc9-rank-desc-79a4307b\replay\candidate'
$Inv = Join-Path $env:TEMP 'starsector-rc9-use-audit-863c4949\data-inventory-checked\data-audit.json'
$StockRules = 'F:\Game\Starsector\0985-RC9\starsector-core\data\campaign\rules.csv'
$Out = Join-Path $env:TEMP 'rc9-story-option-scripts-verify'

# 1. 可逆幂等隔离重放（验证 39 键写入、二次幂等与逐字节逆向还原）
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_story_option_scripts.replay `
  --base $Base --stock $StockRules --inventory $Inv --output "$Out\replay"

# 2. 既有全量盘点审计（verified_write: 16520 -> 16559; pending: 1283 -> 1244）
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.audit_rc9_data_dispositions `
  --inventory $Inv --layer "$Out\replay\candidate" --stock $StockRules --output "$Out\audit"

# 3. RC9 原生加载、AST 签名、42 规则执行与参数/派发正负控验证
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_story_option_scripts.native `
  --base $Base --candidate "$Out\replay\candidate" --stock $StockRules --output "$Out\native"

# 4. 单元测试与静态检查
uv run --project para_tranz --locked python -X utf8 -m unittest para_tranz.temporary_scripts.rc9_story_option_scripts.test_batch -v
uv run --project para_tranz --locked ruff check para_tranz/temporary_scripts/rc9_story_option_scripts
uv run --project para_tranz --locked ruff format --check para_tranz/temporary_scripts/rc9_story_option_scripts
uv run --project para_tranz --locked ty check para_tranz/temporary_scripts/rc9_story_option_scripts
```

实库验证实测结果（输出位于 `$env:TEMP\rc9-story-option-scripts-20261212-143539`）：
- 全量审计：`verified_write` 由 `16,520` 增至 `16,559`（`+39`），`write_receipts` 由 `16,556` 增至 `16,595`，`pending` 由 `1,283` 降至 `1,244`（`review_rule_action_or_markup` 由 `367` 降至 `328`），其余分类计数值不变。
- 原生回读（`VerifyRc9DisplayBodyReadback`）：`stock -> base = 11,445`、`base -> candidate = 39`、`stock -> candidate = 11,484`，10,627 条规则全表加载无异常；677 个非目标叠加文件逐字节不变。
- 原生探针（`VerifyStoryOptionScriptsNative`）：三端各加载 `10,627` 条规则且警告数均为 `502`；检验 `67` 条 AST 表达式签名、42 条规则脚本执行（39 写入 + 3 留审）、`StoryOptionParams` 与 `BaseOptionStoryPointActionDelegate.getLogText()`、`$gaDA_widget`/`$entity.pwi_item`/`$entity.pwi2_item` 变量替换、`GAVIPRevSetStoryOption` 与 `DialogOptionSelected` 正负控派发及 RC9 `A` 解析器参数负控均通过。
