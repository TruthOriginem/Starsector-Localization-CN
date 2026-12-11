# RC9 规则正文第五组核对与单键迁移

[逐键证据台账](data_migration_rule_text_fifth40_evidence.tsv)覆盖指定的 40 个 canonical 零基索引。盘点中的 RC8 原文与 RC9 目标经现有规范化后均相等，live AUDIT 在读取时均为 `pending`。表为试写前的证据，记录盘点原文与旧译、RC9 目标、DATA 当前正文，以及同规则的 RC8 原版和汉化控制字段、RC9 原版和 DATA 当前选项／脚本；JSON 字符串中的转义可无损区分换行、控制字符与非 UTF-8 字节。

`#4997`（`gaMeetingDecline$text`）已原样迁移旧译。`#4976` 虽通过静态守卫，仍须核对正文语义，不写入；其余 38 条同样留审。`#5397`、`#5398` 的大小写看似可单独修正，但同规则的 `FireAll PopulateOptions` 超出第四组大小写修复脚本窄规则，仍需独立证据。

`#4937`、`#4976`、`#4997` 的盘点规范化文本与 RC8 文件及 DATA 实际字段存在字符差异：前者各有一个 `0x92` 和一个 `0x94`，后两者各有一个 `0x92`；台账以 surrogate escape 保留 DATA 原始字符。`#4997` 重放时只接受已记录的单个物理 `0x92` 和规范化后的精确原文，反写逐字节等于迁移前文件；不放宽其他键的编码或正文守卫。

迁移基线为已经包含首批 18 条 `AddTextSmall` 的 DATA，原生探针使用 M1a FORMAL。原生全表回读覆盖 10,627 条规则，唯一变化是该条正文；原有 `gaMeetingEnd` 选项与脚本未改。实际 `FireBest`、`SetPersonHidden` 和 `BeginMission` 经三端隔离对照，验证联系人公开、拒绝标志、`gaTTS` 创建成功／失败两条轨迹，以及选中接受项时不误派发拒绝规则。三端 502 条加载告警一致。任务实现、对话和联系人为代理，未运行客户端或实际生成任务。

重放在晋升前以 live DATA 为基底，`$Out` 须为尚不存在的 TEMP 目录：

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_ga_decline.replay --output $Out
```
