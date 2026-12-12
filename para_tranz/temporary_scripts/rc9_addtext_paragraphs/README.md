# RC9 `B2_pending_script_AddText_only` 整组 `$script` 段落迁移

本包处理 `TEMP/rc9-research-0985-8bd69f7b/report/batch_candidates.json` 中的 `B2_pending_script_AddText_only` 整组共 **54** 条规则脚本（不含 `other_team=True` 与 `#7221/#7233/#8407/#9062`），以 `0.985` `e11e83ed` 与 `TEMP/rc9-dho-followup-publish-8bd69f7b/{candidate,audit}` 为固定基线：

- **纳入迁移（51 键 / 63 条 `AddText` 指令）**：固化于 [manifest.json](manifest.json)，仅原样复用合格 RC8 旧译替换 `AddText` 首个字面量参数；完整保留颜色参数（`$faction.baseColor`、`bad`、`buttonText`、`textEnemyColor`）、转义引号与段落换行、变量拼写次数，以及同脚本中的 `SetTextHighlights`、`SetEnabled`、`FireBest`、`FireAll`、`Call`、`CallEvent` 等原生动作与内存读写。
- **继续留审（3 键 / `pending`）**：
  - `#1338` `rules.csv#ome_askSkillsSelNoSkillAdmin$script`：与 `rule_nonbody_ome_rc9_holds.tsv` 留审重合（`$heOrShe` 变量由 1 次增为 2 次，且 `administrator` 译作“管理者”而非规范术语“管理员”）。
  - `#1340` `rules.csv#ome_askHireSelMerc$script`：与 `rule_nonbody_ome_rc9_holds.tsv` 留审重合（残留未译英文 `credit`，且两处 `\n\n` 后多出前导空格）。
  - `#4864` `rules.csv#psi_disableIfCanNotPay$script`：`$psi_playerCredits` 由 `Misc.getDGSCredits` 生成并已带 `¢` 后缀，RC8 旧译追加“星币”导致 `5,000¢ 星币` 单位重复且缺句末句号，同时上游 `psi_pilotBarter$text` 仍在留审。

## 复跑方式

下列命令显式传入固定基线、RC9 原版与 USE 盘点/FORMAL 路径（不依赖或改写 TEMP 活指针），`$OUT` 为 `$env:TEMP` 下尚不存在的新目录前缀：

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_addtext_paragraphs.replay `
  --base "<fixed-base-candidate-dir>" `
  --stock "F:/Game/Starsector/0985-RC9/starsector-core/data/campaign/rules.csv" `
  --inventory "<use-data-audit.json>" `
  --output "$OUT-replay"

uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.audit_rc9_data_dispositions `
  --inventory "<use-data-audit.json>" `
  --layer "$OUT-replay/candidate" `
  --stock "F:/Game/Starsector/0985-RC9/starsector-core/data/campaign/rules.csv" `
  --output "$OUT-audit"

uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_addtext_paragraphs.native `
  --base "<fixed-base-candidate-dir>" `
  --candidate "$OUT-replay/candidate" `
  --stock "F:/Game/Starsector/0985-RC9/starsector-core/data/campaign/rules.csv" `
  --formal "<use-formal-dir>" `
  --output "$OUT-native"

uv run --project para_tranz --locked python -X utf8 -m unittest para_tranz.temporary_scripts.rc9_addtext_paragraphs.test_batch
```

## 审计接入语句

在 `para_tranz/temporary_scripts/audit_rc9_data_dispositions.py` 的 `main()` 中接入：

```python
from para_tranz.temporary_scripts.rc9_addtext_paragraphs.guards import (
    verify_overlay as verify_addtext_paragraphs,
)

verify_addtext_paragraphs(stock, overlay, receipts)
```
