# RC9 `andradaOfficeBook1sd$text` 单键同源扩展试写

- 源键：`rules.csv#andradaOfficeBook1$text`（RC8/RC9 原文 `"Excellent," $heOrShe says with a decisive nod.`，RC8 旧译 `"很好。" $heOrShe坚定地点了点头。`，盘点 `#10337`，已有 `verified_write` 回执）。
- 扩展目标：`rules.csv#andradaOfficeBook1sd$text`（RC9 新增 `andradaOfficeBook1sd` 规则，与 `andradaOfficeBook1` 共用同一军官应答与 `FireAll AndradaOfficeReplies` 派发，额外执行 `$player.sd_trueBeliever++` 与 `AddTextSmall "Pledged to study the wisdom of Philip Andrada" highlight`）。
- 审计策略：通过 `audit_rc9_data_dispositions.EXTENDED` 登记一源多目标映射，增补目标回执 `rules.csv#andradaOfficeBook1sd$text` 并归并到源键 `additional_targets`，不双计旧键，不修改 `andradaOfficeBook$text`（`#10335`）、`andradaOfficeBook$options`（`#10336`）及两格脚本的游戏内容。
- [新增词条导出器](../export_rc9_new_rule_terms.py)单独核对 `andradaOfficeBook$script` 的 RC8 纯控制记录及新增 `andradaOfficeBook1sd$script`，按原格生成两条空译词条，分别只译两段悬停提示和一段小字。旧控制键须按改源处理，不另建同键。

## 隔离重放

下列命令使用同一基底，输出目录均须为新的 TEMP 子目录。原生探针要求基底和 formal 与运行时的本地 DATA、FORMAL 指针一致，且不改写指针。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_andrada_office_book.replay `
  --base "<candidate-dir>" `
  --stock "F:/Game/Starsector/0985-RC9/starsector-core/data/campaign/rules.csv" `
  --inventory "<data-audit.json>" `
  --output "$env:TEMP\rc9-andrada-office-book-replay"
```

## 隔离全量对账校验

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.audit_rc9_data_dispositions `
  --inventory "<data-audit.json>" `
  --layer "$env:TEMP\rc9-andrada-office-book-replay\candidate" `
  --stock "F:/Game/Starsector/0985-RC9/starsector-core/data/campaign/rules.csv" `
  --output "$env:TEMP\rc9-andrada-office-book-audit"
```

## 原生读取与正负控探针

使用原生规则和代理面板校验两种承诺、变量替换及选项派发。中文代词由测试注入，未启动游戏客户端或加载存档。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_andrada_office_book.native `
  --base "<candidate-dir>" `
  --candidate "$env:TEMP\rc9-andrada-office-book-replay\candidate" `
  --stock "F:/Game/Starsector/0985-RC9/starsector-core/data/campaign/rules.csv" `
  --formal "<formal-bundle-dir>" `
  --output "$env:TEMP\rc9-andrada-office-book-native"
```
