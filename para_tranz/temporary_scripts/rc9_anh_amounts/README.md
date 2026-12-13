# ANH 金额正文隔离复用

只复用 `#11155 anhCantinaTransport$text` 和 `#11160 anhCantinaChargeMore$text` 的原有译文。两条 `SetTextHighlights` 的金额与 `anhRewardLow`、`anhRewardHigh` 实际发放金额对应。原生渲染器验证了千位逗号和两侧空格的作用，不改变通用脚本或数字守卫。

[全量审计](../audit_rc9_data_dispositions.py)和[交接检查](../audit_rc9_rule_handoff.py)接受两格全为原文且无回执，或两格均为精确旧译且都有回执。同时检查盘点、脚本、配对选项、入口及报酬。`replay` 核对逐字节往返和完整覆盖层差量，`native` 用正式预处理 Jar 和随附 JRE 做三端全表回读，再用实际正文做金额正负控，不启动游戏客户端。

在仓库根目录运行。`$publish` 读取待复核的封存层描述，`data`、`audit`、`use`、`formal` 分别指向候选、对应的完整审计、盘点根目录及含 `reviewed` 的正式预处理目录。只在当前 PowerShell 会话设置临时目录。

```powershell
$env:TEMP = $env:TMP = 'F:\temp\Starsector-Localization-CN'
$env:PYTHONDONTWRITEBYTECODE = '1'
$publish = Get-Content '<封存层>/publish.json' -Raw -Encoding UTF8 | ConvertFrom-Json
$inv = Join-Path $publish.use 'data-inventory-checked/data-audit.json'
$stock = 'F:\Game\Starsector\0985-RC9\starsector-core\data\campaign\rules.csv'
$run = Join-Path $env:TEMP ('rc9-anh-' + [guid]::NewGuid().ToString('N'))
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_anh_amounts.replay --base $publish.data --audit $publish.audit --inventory $inv --stock $stock --output $run &&
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.audit_rc9_data_dispositions --layer "$run\candidate" --inventory $inv --stock $stock --output "$run\audit" &&
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_anh_amounts.native --base $publish.data --candidate "$run\candidate" --stock $stock --formal $publish.formal --output "$run\native"
```

重复重放用 `--base "$run\candidate" --audit "$run\audit"` 和全新输出目录；加 `--reverse` 可成对撤回。两种方向都支持幂等重放。原生差量探针只接受未写入基底与精确写入两格的后继。
