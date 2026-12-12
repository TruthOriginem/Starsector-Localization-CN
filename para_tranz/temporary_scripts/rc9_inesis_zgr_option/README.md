# RC9 `InesisZGRhubTurnIn$options` 单键同源扩展试写

- 源键：`rules.csv#ZGRtechPlayerHasOption$options`（RC8/RC9 原文 `0:zgr_techSelectCargo:Select specimens to turn in`，RC8 旧译 `0:zgr_techSelectCargo:选择上交的样本`，盘点 `#10005`，已有 `verified_write` 回执）。
- 扩展目标：`rules.csv#InesisZGRhubTurnIn$options`（RC9 新增 `InesisZGRhubOpts` 触发桶，共用下游 `ZGRtechNeverMindOptionSelected` -> `ZGRTurnIn selectSellableItems`）。
- 审计策略：通过 `audit_rc9_data_dispositions.EXTENDED` 登记一源多目标映射，增补目标回执 `rules.csv#InesisZGRhubTurnIn$options` 并归并到源键 `additional_targets`，不双计旧键，不削弱 `RELOCATED` 与 `closures` 守卫。

第七批小字旧译基线上，10,627 条规则原生回读仅新增一格选项变化，`#10005` 增加一个目标。原生 `Rules` 和 `ZGRTurnIn` 配合代理货舱与面板核对有货时的选择及交付、无货自动退出、原发布者的禁用状态，以及仅篡改 Inesis 选项 ID 时的解析拒绝。未启动完整客户端或读取真实存档。

## 隔离重放

下列命令使用同一基底，输出目录均须为新的 TEMP 子目录。原生探针要求基底和 formal 与运行时的本地 DATA、FORMAL 指针一致。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_inesis_zgr_option.replay `
  --base "<candidate-dir>" `
  --stock "F:/Game/Starsector/0985-RC9/starsector-core/data/campaign/rules.csv" `
  --inventory "<data-audit.json>" `
  --output "$env:TEMP\rc9-inesis-zgr-option-replay"
```

## 隔离全量对账校验

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.audit_rc9_data_dispositions `
  --inventory "<data-audit.json>" `
  --layer "$env:TEMP\rc9-inesis-zgr-option-replay\candidate" `
  --stock "F:/Game/Starsector/0985-RC9/starsector-core/data/campaign/rules.csv" `
  --output "$env:TEMP\rc9-inesis-zgr-option-audit"
```

## 原生读取与正负控探针

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_inesis_zgr_option.native `
  --base "<candidate-dir>" `
  --candidate "$env:TEMP\rc9-inesis-zgr-option-replay\candidate" `
  --stock "F:/Game/Starsector/0985-RC9/starsector-core/data/campaign/rules.csv" `
  --formal "<formal-bundle-dir>" `
  --output "$env:TEMP\rc9-inesis-zgr-option-native"
```
