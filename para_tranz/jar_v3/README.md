# Jar v3 本地快照

## 审阅原子组

组表用于必须一起写入的同 Jar 显示词条，例如正文与高亮，或动态拼接的前后半句。
从仓库根目录运行；先用各 Jar 的稳定目录和对应版本绑定生成清单，确认清单包含该 Jar 组表的全部 key：

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.jar_loader.v3_snapshot import $ApiManifest $ApiReviewed $ApiWrites --review-groups para_tranz/jar_v3/review_groups/starfarer.api.jar.tsv
uv run --project para_tranz --locked python -X utf8 -m para_tranz.jar_loader.v3_snapshot import $ObfManifest $ObfReviewed $ObfWrites --review-groups para_tranz/jar_v3/review_groups/starfarer_obf.jar.tsv
```

`--review-groups` 可与 `--literal-percent-sites $ApiLiteralPercentSites` 同时传入；省略原子组参数则沿用原流程。
[API 组表](review_groups/starfarer.api.jar.tsv)与[混淆 Jar 组表](review_groups/starfarer_obf.jar.tsv)不可互用，也不得用于缺少组员的旧清单。

组表是 UTF-8 TSV，表头为 `group<TAB>key`（`<TAB>` 表示制表符），每行登记一个稳定 key，不含版本或指令序号。
组名以 ASCII 字母或数字开头，其余字符可为 ASCII 字母、数字、`_` 或 `-`。表内至少有一条成员记录；
所有 key 必须出现在传入的单 Jar 清单中，且各自只能登记一次。

若组内任一成员将产生写入，同一快照中所有组员都必须通过现有格式守卫，且 `stage > 0`、译文非空并不同于原文；
否则整份 Jar 写入被拒绝，不生成或覆盖输出。全草稿仍写入 0 条；隐藏项和原样项不触发组检查。
显式审核空串若会产生写入，也触发组检查，但不能满足组内非空条件。组外词条规则不变。

卢德翻倍和 Coureuse 探针还依赖其他已审阅译文。两份快照仍各自回导；[四 Jar 构建入口](../../jar_pre_processing/README.md#rc9-v3-四-jar-构建入口)
会同时核对两份实际写入清单，缺项、空格漂移或未写入所需空串时拒绝生成产物。

## Windows RC9 控制值隔离复核

原子组只能保证一起写入，不能证明写入的值适合参与比较或用作内存键。例如，把三个 `mission` 一起译为“任务”，仍会让 `$mission.test` 回退到 `local`。用[隔离重建脚本](../temporary_scripts/rc9_control_quarantine.py)从同一份 Windows RC9 原版分别生成问题对照和纠正候选。脚本不改映射、原快照、游戏目录或平台，也不改变常规导入和发布入口。

| Jar 内编号 | 暂挂范围与理由 |
| --- | --- |
| `starfarer.api.jar#000625` 至 `#000627` | `FleetInteractionDialogPluginImpl.setActiveMission` 读写同一个 `mission` 域，三处一起恢复。`#001972`、`#005096` 是同文的任务名称，保留译文。 |
| `starfarer_obf.jar#002045` 至 `#002053`、`#002066` 至 `#002081` | 势力命名的比较、保存和随机重试需要英文语法值；空前缀会匹配所有名字。六个按钮和示例也随之恢复，否则按钮会显示“对，你不想”等误导文案，示例与保存值不符。接受局部英文，中文界面方案待审。 |
| `starfarer_obf.jar#001951` | 殖民地随机名按小写化后的 `the ` 前缀重试，尾部半角空格用于区分 `The Sparna` 和 `Thebe`。`#001949`、`#001950` 是改名时的跳点后缀，来源有 `Gravity Well` 和“重力井”两种，单边回退会漏掉另一种。暂不改动，需另审双语识别及旧存档改名策略。 |

从仓库根目录运行。`$Formal` 是待复核的隔离预览根，须有两个 Jar 的 `.tiny`、`.tsv`、`.guard-pass-preview.json`、`.held.tsv` 以及 `writes/` 和 `reviewed/`；`$Core` 是未修改的 Windows RC9 `starsector-core`。使用 JDK 17 或 25，预先准备本机 Maven 缓存中的 ASM 9.7.1 和 mapping-io 0.6.1。将本进程的 `TEMP`、`TMP` 指向仓库和输入以外的专用临时目录。

```powershell
$out = Join-Path $env:TEMP ('rc9-control-' + [guid]::NewGuid().ToString('N'))
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_control_quarantine --formal $Formal --stock-core $Core --output $out
```

目标不能已存在。脚本先核对绑定、原快照回导、暂挂集合和旧译，再只将上述 29 键的 `stage` 设为 0，保留译文与上下文。当前对照共 11,618 键，候选写入 10,998 键（API 6,644、混淆包 4,354），暂挂 620 键。`quarantine.json` 的 `previous_stages` 记录逐键回滚值；恢复后重导的写入清单须与原清单逐字节一致。回滚只用于复现问题，不能用问题包覆盖正式资源。

只有四包条目、三个目标类内的指令差量和任务内存方法探针都通过，才会生成包含 `snapshots/`、`writes/`、`reviewed/` 和 `probes.log` 的目标目录。探针用独立内存表执行真实方法片段，不证明具体剧情可达。实机还需核对任务切换和清除、势力名称八组设置的保存与重开、随机名重试和跳点改名；候选不作为发布包。
