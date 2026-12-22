# RC9 `default_ranks.json` 4 格与 4 个 `variant` `displayName` 同源旧译复用

本包按一源多目标扩展机制（兼容 `audit_rc9_data_dispositions.EXTENDED`），将 RC8 既有译文扩展写入 RC9 新增的 8 个非规则目标格（包含跨 loader / 跨文件复用及 4 个新增 `.variant` 覆盖文件）：

## 源目标对应关系

| 组别 | 源键（`loader`, 盘点号） | 原文 | 复用旧译 | 目标键 | 写入方式 |
| --- | --- | --- | --- | --- | --- |
| `default_ranks` | `json` `default_ranks.json$.posts.criminal.name` (`#16760`) | `Criminal` | `罪犯` | `default_ranks.json$.ranks.criminal.name` | 同文件跨节点修补 |
| `default_ranks` | `csv` `commodities.csv#gamma_core$name` (`#48`) | `Gamma Core` | `Gamma 核心` | `default_ranks.json$.posts.gammaCore.name` | **跨 loader / 跨文件**修补 |
| `default_ranks` | `csv` `commodities.csv#beta_core$name` (`#47`) | `Beta Core` | `Beta 核心` | `default_ranks.json$.posts.betaCore.name` | **跨 loader / 跨文件**修补 |
| `default_ranks` | `csv` `commodities.csv#alpha_core$name` (`#46`) | `Alpha Core` | `Alpha 核心` | `default_ranks.json$.posts.alphaCore.name` | **跨 loader / 跨文件**修补 |
| `variant` | `json` `aurora/aurora_Assault.variant$.displayName` (`#17127`) | `Assault` | `突击` | `data/variants/grendel_Assault.variant$.displayName` | **新增覆盖文件** |
| `variant` | `json` `aurora/aurora_Support.variant$.displayName` (`#17131`) | `Support` | `支援` | `data/variants/grendel_Support.variant$.displayName` | **新增覆盖文件** |
| `variant` | `json` `apogee_Starting.variant$.displayName` (`#17121`) | `Custom` | `特装` | `data/variants/hyperion_Starting.variant$.displayName` | **新增覆盖文件（一源多目标）** |
| `variant` | `json` `apogee_Starting.variant$.displayName` (`#17121`) | `Custom` | `特装` | `data/variants/mudskipper2_Starting.variant$.displayName` | **新增覆盖文件（一源多目标）** |

## 守卫与约束

- 8 个目标回执必须全部存在或全部缺席；对账通过 `audit_rc9_data_dispositions.EXTENDED` 接入 `audit_rc9_data_dispositions.reconcile`，挂入 7 个源键的 `additional_targets`，不双计旧键，保持既有处置总数不变。
- `default_ranks.json` 其余 7 个 RC9 新增待译键（`ranks.artificialIntelligence.name`、`ranks.fugitive.name`、`posts.personnelOfficer.name`、`posts.underworldBoss.name`、`posts.associate_academician.name`、`posts.assistant_academician.name`、`posts.exile.name`）保持 RC9 原版英文不变。
- 校验 RC9 原版及覆盖层所有 `.faction` 未覆写 `ranks.criminal` 或 `posts.{gammaCore,betaCore,alphaCore}`；校验所有既有 `Assault` / `Support` / `Custom` 装配译文一致。
- 隔离重放与审计输出必须写入尚不存在的 `$env:TEMP` 子目录，绝不修改主树、`original/`、`localization/`、`para_tranz/output/`、旧 TEMP 产物、live 指针或游戏目录。

## 隔离重放

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_rank_variant_extensions.replay `
  --base "$env:TEMP\rc9-sd-liar-retire-156f4e25\candidate" `
  --stock "F:\Game\Starsector\0985-RC9\starsector-core" `
  --inventory "$env:TEMP\starsector-rc9-use-audit-863c4949\data-inventory-checked\data-audit.json" `
  --output "$env:TEMP\rc9-rank-variant-replay"
```

## 隔离全量审计（含既有规则守卫与本批扩展）

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.audit_rc9_data_dispositions `
  --inventory "$env:TEMP\starsector-rc9-use-audit-863c4949\data-inventory-checked\data-audit.json" `
  --layer "$env:TEMP\rc9-rank-variant-replay\candidate" `
  --stock "F:\Game\Starsector\0985-RC9\starsector-core\data\campaign\rules.csv" `
  --output "$env:TEMP\rc9-rank-variant-audit"
```

## 原生读取与正负控探针

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_rank_variant_extensions.native `
  --base "$env:TEMP\rc9-sd-liar-retire-156f4e25\candidate" `
  --candidate "$env:TEMP\rc9-rank-variant-replay\candidate" `
  --stock "F:\Game\Starsector\0985-RC9\starsector-core" `
  --formal "$env:TEMP\rc9-xp-formal-111e78d7-7b683554\bundle\formal" `
  --output "$env:TEMP\rc9-rank-variant-native"
```

## 单元测试与静态检查

```powershell
Set-Location para_tranz
uv run --locked python -X utf8 -m unittest temporary_scripts/rc9_rank_variant_extensions/test_extensions.py -v
uv run --locked ruff check temporary_scripts/rc9_rank_variant_extensions
uv run --locked ruff format --check temporary_scripts/rc9_rank_variant_extensions
uv run --locked ty check temporary_scripts/rc9_rank_variant_extensions
```
