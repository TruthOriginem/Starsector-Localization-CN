# RC9 `#7370` (`asebScholarshipPitch$text`) 与 `#7373` (`asebScholarshipPitchAgainSel$text`) 核验与留审

本包针对 RC8 至 Windows RC9 奖学金游说分支的两处改源正文 `#7370`（`rules.csv#asebScholarshipPitch$text`）与 `#7373`（`rules.csv#asebScholarshipPitchAgainSel$text`）及关联脚本、选项与余额门槛执行隔离核验、正式 Jar 消费实证、原生全表回读及规则行为探针，结论为**保持 `pending` 留审**，不写入未核准译文，不改变 RC9 控制与回执数。

## 核验要点与结论

| 核验维度 | 实测依据 | 结论 |
| --- | --- | --- |
| RC8 → RC9 差异 | `#7370`/`#7373` 末句将 `You have $player.credits credits available.` 改为 `You have $player.creditsStrC available.`；同行脚本 `#7369`/`#7372` 将 `Highlight "100,000" "$player.credits credits"` 改为 `Highlight "100,000" "$player.creditsStrC"`。 | 必须联合 `$script` 高亮与单位消费核对 |
| 正式 Jar 消费与单位 | 对比 `stock` 与 `formal/reviewed/starfarer.api.jar`，`CoreCampaignPluginImpl.class` 逐字节一致；`CoreCampaignPluginImpl.updatePlayerFacts`、`AddRemoveCommodity.updatePlayerMemoryQuantity("credits")` 与 `Misc.getDGSCredits` 在 7 组余额下均写入 `$creditsStrC = Misc.getWithDGS(credits) + "¢"`（含 `¢` 单位，字形 `U+00A2` 已覆盖现有字库）。 | `$player.creditsStrC` 自带 `¢` 单位，不等同于 `$player.credits 星币` 拼接 |
| 机械替换与 `oO0o` 高亮 | 仅作机械等值变量/单位替换（`$player.credits 星币` → `$player.creditsStrC`）得到末句“你目前持有 $player.creditsStrC。”，虽通过 `check_rule_text` 变量检查，但经正式 `starfarer_obf.jar` 的 `com.fs.starfarer.ui.oO0o` 实测，因中文句号 `。` 紧邻 `¢`，渲染器仅命中 `["100,000"]` 而丢失余额高亮（RC9 英文稳定命中 `["100,000", "<DGS>¢"]`）。 | 不可直接写入候选层；加 `{}` 触犯 `MARKUP` 守卫，句号前加空格违背格式规范，改写为“你有 $player.creditsStrC 可用。”属新译 |
| 余额门槛与初次/再访 | 初访 `asebScholarshipPitch`（`!$gotFirstScholarshipPitch`，置位 `$gotFirstScholarshipPitch = true`）与再访 `asebScholarshipPitchAgainSel`（score 2 覆盖初访且不重复置位）经 `FireAll ASEBscholarshipCredCheck` 在 `<100k` / `100k..199,999` / `200k..499,999` / `>=500k` 四档分别禁用对应选项并写入 `bffi_mmBornBuyerColony` 悬停提示；`PopulateOptions` 入口按 `askedScholarship`、`gotFirstScholarshipPitch`、`setUpGAscholarship` 四态分流。 | 保持 RC9 原版控制、门槛与正文不变，留审 `#7369`–`#7377` |

## 模块说明

- `guards.py`：提供 RC8/RC9/盘点见证校验、`mechanical_substitute_text` 预览函数，以及兼容 `audit_rc9_data_dispositions` 签名规范的共享审计守卫 `verify_overlay(inventory, stock, overlay, receipts)`（拒绝 `#7369`–`#7377` 写入回执、控制漂移或提前写入机械/加花括号/改写正文）。
- `replay.py`：隔离校验基底与盘点后在全新 `TEMP` 目录输出 `candidate/`（与基底逐字节一致、`result.json` 为空、`adjudication.json` 记录机械替换预览与留审依据）与 `audit/`（`summary.json` 与 `mapped-dispositions.json`）。
- `VerifyScholarshipCreditNative.java` 与 `native.py`：串联 `VerifyRc9DisplayBodyReadback`（10,627 条规则全表回读）与原生行为探针（正式 Jar 单位消费、入口 4 态、初访/再访与 4 档余额门槛、`oO0o` 正负控渲染），同时前后快照检查共享指针不变。
- `test_scholarship_credit.py`：离线单测，覆盖机械替换、`verify_legacy_sources`、`verify_overlay` 正负控及合成数据隔离重放。

## 运行命令

下列命令均须指向尚不存在的 `$env:TEMP` 子目录，且不修改主树、指针或旧 TEMP 目录：

```powershell
# 1. 隔离重放
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_scholarship_credit.replay `
  --base "$env:TEMP\rc9-rank-desc-79a4307b\replay\candidate" `
  --base-audit "$env:TEMP\rc9-rank-desc-79a4307b\replay\audit" `
  --stock "F:\Game\Starsector\0985-RC9\starsector-core\data\campaign\rules.csv" `
  --inventory "$env:TEMP\starsector-rc9-use-audit-863c4949\data-inventory-checked\data-audit.json" `
  --output "$env:TEMP\rc9-scholarship-replay-out"

# 2. 隔离共享对账审计
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.audit_rc9_data_dispositions `
  --inventory "$env:TEMP\starsector-rc9-use-audit-863c4949\data-inventory-checked\data-audit.json" `
  --layer "$env:TEMP\rc9-scholarship-replay-out\candidate" `
  --stock "F:\Game\Starsector\0985-RC9\starsector-core\data\campaign\rules.csv" `
  --output "$env:TEMP\rc9-scholarship-audit-out"

# 3. 原生全表回读与行为探针
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_scholarship_credit.native `
  --base "$env:TEMP\rc9-rank-desc-79a4307b\replay\candidate" `
  --candidate "$env:TEMP\rc9-scholarship-replay-out\candidate" `
  --stock "F:\Game\Starsector\0985-RC9\starsector-core\data\campaign\rules.csv" `
  --formal "$env:TEMP\rc9-xp-formal-111e78d7-7b683554\bundle\formal" `
  --output "$env:TEMP\rc9-scholarship-native-out"

# 4. 单元测试与静态检查（在 para_tranz/ 下）
Set-Location para_tranz
uv run --locked python -X utf8 -m unittest temporary_scripts/rc9_scholarship_credit/test_scholarship_credit.py -v
uv run --locked ruff check temporary_scripts/rc9_scholarship_credit
uv run --locked ruff format --check temporary_scripts/rc9_scholarship_credit
uv run --locked ty check temporary_scripts/rc9_scholarship_credit
```
