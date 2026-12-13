# Jar v3 本地快照

## 审阅原子组

Windows RC9 演练的原子组校验不能排除控制用途。发布前请先看[迁移与用途复核](../../docs/paratranz/jar_v3_transition_review.md)，尤其是势力命名的空串回归。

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

混淆 Jar 的 `tutorial-deploy` 另有同文约束。舰队教程用 `#004217` 精确查找 `#004887` 的按钮文字，
两处原文均应为 `Deploy`。可一起保留英文；写入时译文须逐字相同且不能全为空白，不忽略大小写或首尾空格。
这一约束仅用于这两个键。即使快照导入时省略组表，Java 单 Jar 写入和四 Jar 构建仍会检查实际写入计划。

卢德翻倍和 Coureuse 探针还依赖其他已审阅译文。两份快照仍各自回导；[四 Jar 构建入口](../../jar_pre_processing/README.md#rc9-v3-四-jar-构建入口)
会同时核对两份实际写入清单，缺项、空格漂移或未写入所需空串时拒绝生成产物。

## Windows RC9 控制值隔离复核

原子组只能保证一起写入，不能证明写入的值适合参与比较或用作内存键。例如，把三个 `mission` 一起译为“任务”，仍会让 `$mission.test` 回退到 `local`。用[隔离重建脚本](../temporary_scripts/rc9_control_quarantine.py)从同一份 Windows RC9 原版分别生成问题对照和纠正候选。脚本不改映射、原快照、游戏目录或平台，也不改变常规导入和发布入口。

| Jar 内编号 | 暂挂范围与理由 |
| --- | --- |
| `starfarer.api.jar#000575` | `getApproximate(0)` 的 `no` 同时被伤亡高亮用作哨兵。译成 `0` 会将零值加入高亮。暂保留英文，正文措辞须联审。 |
| `starfarer.api.jar#001853`、`#001854` | Caden 和 Hyder 舰队生成名须与任务查找名相同。两组生成与查找均用英文，未验证已存中文名称的存档。 |
| `starfarer.api.jar#001018` 至 `#001023`、`#005855` 至 `#005869` | `GenerateSlipsurgeAbility` 的未知类型强度后备判断和 `BreadcrumbSpecial` 的颜色、类型、计数共用星体规格名。必须同时恢复下述 11 个数据值，不能只回退比较串。 |
| `starfarer_obf.jar#002169` 至 `#002172` | 交易行生成与更新用的 `sell:`、`buy:` 前缀。原预览四处中文相互一致，未确认已发生交易错误；整组恢复是为避免内部 ID 随译文变化。 |
| `starfarer.api.jar#000625` 至 `#000627` | `FleetInteractionDialogPluginImpl.setActiveMission` 读写同一个 `mission` 域，三处一起恢复。`#001972`、`#005096` 是同文的任务名称，保留译文。 |
| `starfarer_obf.jar#002045` 至 `#002053`、`#002066` 至 `#002081` | 势力命名的比较、保存和随机重试需要英文语法值；空前缀会匹配所有名字。六个按钮和示例也随之恢复，否则按钮会显示“对，你不想”等误导文案，示例与保存值不符。接受局部英文，中文界面方案待审。 |
| `starfarer_obf.jar#001951` | 殖民地随机名按小写化后的 `the ` 前缀重试，尾部半角空格用于区分 `The Sparna` 和 `Thebe`。`#001949`、`#001950` 是改名时的跳点后缀，来源有 `Gravity Well` 和“重力井”两种，单边回退会漏掉另一种。暂不改动，需另审双语识别及旧存档改名策略。 |

从仓库根目录运行。`$Formal` 是待复核的隔离预览根，须有两个 Jar 的 `.tiny`、`.tsv`、`.guard-pass-preview.json`、`.held.tsv` 以及 `writes/` 和 `reviewed/`；`$Core` 是未修改的 Windows RC9 `starsector-core`。`$Overlay` 是隔离数据覆盖树，须含未隔离星体名的中文 `data/config/planets.json`。使用 JDK 17 或 25，预先准备本机 Maven 缓存中的 ASM 9.7.1 和 mapping-io 0.6.1。将本进程的 `TEMP`、`TMP` 指向仓库和输入以外的专用临时目录。

```powershell
$out = Join-Path $env:TEMP ('rc9-control-' + [guid]::NewGuid().ToString('N'))
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_control_quarantine --formal $Formal --stock-core $Core --overlay $Overlay --output $out
```

目标必须是输入以外的新目录。脚本核对绑定、快照回导、暂挂集合和旧译，只将上述 57 键的 `stage` 设为 0，保留译文与上下文。当前对照共 11,618 键，候选写入 10,970 键（API 6,620、混淆包 4,350），暂挂 648 键。`quarantine.json` 的 `previous_stages` 记录回滚值；恢复后重导的清单与原清单逐字节一致，源码重建的四包逐条目等于原预览。回滚用于复现问题，不用问题包覆盖正式资源。

`overlay/` 只含一份增量 `data/config/planets.json`。脚本逐项校验 `star_*` 的 ID、原译名及完整星体规格，只恢复 11 个 `name`，并按 `previous-star-names.json` 所列旧值验证逆操作能逐字节还原输入。演练时先复制 `$Overlay`，再叠加输出的 `overlay/` 和同批 `reviewed/` 中的四个 Jar。撤销时一起退回原数据覆盖树和对应 Jar，不得只换其中一层。

只改 Jar、仍用中文规格名时，11 种星体均取不到原版颜色。联合隔离后，[星体探针](../../jar_pre_processing/src/test/resources/v3/VerifyStarControls.java)用代理规格调用原版和候选的真实分类、计数与强度方法，逐星、混合星座、跳过分支及 18 组强度输入均通过。未知类型 `Blue Giant` 的强度从问题包的 0.4 恢复至原版的 0.6；这不保证任意 Mod 的中文名称兼容。星体名将显示英文，线索可能出现“拥有a blue主星”等混排，需审定显示层方案。

四包条目、八个目标类的指令差量、任务内存和星体探针全部通过才生成 `snapshots/`、`writes/`、`reviewed/`、`overlay/` 和 `probes.log`。另用隔离探针核对了零值高亮、交易行分拆和碰撞、两支舰队生成与查找的 48 组场景。离屏结果不证明剧情可达；实机还需核对任务切换和清除、势力名称八组设置的保存与重开、随机名重试、跳点改名、交易刷新、旧档舰队、星体线索和滑流。候选不作为发布包。
