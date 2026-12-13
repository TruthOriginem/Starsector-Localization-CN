# Windows RC8 → RC9：普通写入的迁移与用途复核

**暂不批准按现有预览自动继承。** 两包的普通写入都能定位到预期的译文加载点，但混淆 Jar 的势力命名出现控制回归。以下是 [#113](https://github.com/TruthOriginem/Starsector-Localization-CN/issues/113) 的隔离演练，`formal` 指本地封存的演练目录，不代表发行版本。各项检查可独立运行，不改变生产写入器、映射或 ParaTranz 状态。

## 先审势力命名

`starfarer_obf.jar` 的 `com/fs/starfarer/campaign/ui/marketinfo/o0Oo` 同时处理选项、名称生成和设置回写。下表 `@` 指方法内从零起算的有效指令序号，不是字节偏移。

| 键 | 用途 | 问题包与隔离对照 |
|---|---|---|
| `#002051`–`#002053` | `createUI @307/329/351` 比较 `a`、`the`、`is`，驱动三对 `setChecked` | 空串使 `equals` 和两处 `startsWith` 的结果改变。每处用正例、反例和空值分别执行原版、问题包及候选的指令切片。 |
| `#002066` | `ØÒ0000 @16`，将候选名转小写后排除 `the ` 前缀 | `startsWith("")` 对任何非 null 字符串都成立。保留原跳转和上限的切片中，问题包连第 1 或第 20 次提供的 `League` 也跳过，耗尽后返回 null；原版和候选均接受。三者均不接受第 21 次才出现的合法名。 |
| `#002067`–`#002071` | `int.new @13/19/25/27/33` 构造 `Faction` 的带冠词名称、`is/are` 和 `an/a` 覆盖值 | 以三位开关代替控件读取，执行八种组合并截取三个 setter 的实参。问题包均为 `League`、空串、空串；原版和候选按开关返回原值。`the ` 参与拼接，整个名称并未被清空。 |

静态核对生成器的两处调用：`createUI @112` 和 `actionPerformed @5`。后者在结果为 null 时跳过 `setText`。探针用固定名称流代替 Markov 生成，在通过前缀检查后直接接受，未执行字体过滤、按钮事件、真实 setter 或磁盘存读档。不能据此判定已有存档损坏。

**待决定：** 保护上述 9 处控制值；六个按钮标签（`#002045`–`#002050`）的旧稿只剩两种笼统答复，十个示例片段（`#002072`–`#002081`）又与语法选项联动，故对照试验将这 **25 项一起**降为 `stage:0`，不逐项猜译、不核销旧键。正式方案须确认显示层如何表达三组选择，以及如何兼容已有空值。审批前不要把本次临时快照用作发行输入。

[重建脚本](../../para_tranz/temporary_scripts/replay_rc9_faction_name.py)从同一 Windows RC9 原版前向构建两套四 Jar，逐项核对解压内容。对照与封存层完全相同；候选 API 仍写 6,647 项，混淆包由 4,380 减至 4,355，仅该类发生变化。[Java 探针](../../jar_pre_processing/src/test/resources/v3/VerifyFactionNameControls.java)确认 25 处恢复原值，在内存中归一化这些字面量后整类一致。JDK 17、25 的 `-Xverify:all` 切片均通过。

## 编号和译审状态分开验证

[编号演练](../../para_tranz/temporary_scripts/rc9_id_lifecycle/rehearse.py)先运行相邻快照对账，再假设以 RC8 Windows 影子目录作为唯一前代，将每包新增临时键按完整 key 排序，连续分配演练号。**这些号只在本次进程中有效。** 不回写 `.sites.json`、稳定表、Jar 或平台。正式编号须先核对已审核 Windows 基准、历史分配和平台占用；若高号已计入正式历史，就不能按下表回退。混淆包未见 `#900001` 的分配或退役证据，不能据此补洞，也不能借用 API 包的记录。

| Jar | 影子 `nextEntryId` → 模拟值 | 临时键 → 模拟键 | 历史身份含新增 | 未改源暂挂 / 改源复核 / 新建 |
|---|---|---|---:|---:|
| API | 7469 → 7472 | `#900001–3` → `#007469–71` | 7,471 | 7,065 / 28 / 3 |
| 混淆包 | 5051 → 5053 | `#900002–3` → `#005051–52` | 5,052 | 4,511 / 9 / 2 |

- **身份。** 12,518 个旧身份全部保留。未进入普通绑定的 905 个仍按原处置分类，不能把定位未决、保留原文、专用 ASM 和退役混为一类。多代夹具从当前代推进，过期代不得发号；退役号与计数器以下的空洞均不回收。`999999` 后计数器为耗尽哨兵 `1000000`，禁止继续发号。跨包夹具将原包目标标记为不存在，新包即使分到相同数字也以空译 `stage:0` 起步；任一侧校验失败，两边均不推进。
- **换号对照。** 仅在临时副本中同步修改稳定表、绑定、审阅组、百分号例外和预览的键列。API、混淆包分别涉及 2、1 个审阅组成员。反向还原的清单和 11,027 条预览写入逐字节一致，保留每包分别 134、77 种同文异译原文。模拟后的普通绑定有 4,294 对跨包同号；只互换 `#005051`、`#005052` 的包名，四次均因未知键被拒且未覆盖旧输出。API `#005052` 有绑定但不在试写中。
- **状态迁移。** 换号对照复现原预览，不能用作继承凭据。独立试验从 RC8 影子草稿出发，没有已批准的逐项安全清单，因此全部 11,618 个普通目标以空译 `stage:0` 回导，零写入。只有受控夹具验证同完整键、同用途、同原文且安全时保留译文和原 `stage`。普通目标中 37 个改源键仅保留身份供复核；旧译仍可从原快照查阅。`release_ready` 固定为 `false`。
- **误匹配抽查。** [API `#004806–8`](jar_v3_api29_decisions.tsv) 的旧原文在 RC9 唯一同文点 `@177` 属于不可达的 `#004813`；[混淆包 `#002257`](jar_v3_obf_ship_detail4_reword.tsv) 的唯一同文点 `@455` 已属于紧凑属性块 `#002193`，完整块在 `@1707`。另有 [API `#000803`](jar_v3_reworded_api_evidence.tsv) 的 `%s` 从全体船员月薪改指后备船员月薪。以上是拒绝按文字或参数数量猜测身份、译文的依据，不表示当前绑定已经错配。

## 哪些证据能支持迁移

- **身份与回导。** [相邻快照对账](../../para_tranz/temporary_scripts/audit_rc9_jar_transition.py)将 12,518 个 RC8 影子键分为 11,613 个普通键、[658 个定位待审键](jar_v3_pending_locations.tsv)和[247 个其他处置](jar_v3_closed_without_ordinary.tsv)。再加 API `#900001`–`#900003`、混淆包 `#900002`–`#900003` 五个临时键，合计 11,618 个普通键。按 Jar 检查旧 `nextEntryId`、历史与新增集合、绑定、草稿、原子组和百分号例外；预览回导 11,027 项，另留审 591 项（API 449、混淆包 142）。切回全草稿后写入表为空。这里只检查两份快照，不能替代正式编号分配器，也不能证明同 key 的用途未被偷换。
- **账本与写源。** 只用仓库稳定目录和 `post-display` 绑定重建清单。历史账本中 API `#002265/67/69/71` 仍是带花括号的旧稿，按[逐键证据](jar_v3_api_commodity_show_total_evidence.tsv)分别核对旧稿和当前候选，其他定位字段不得漂移。账本不用于写入。普通键中有 37 个改源键，逐个替换成 RC8 原文与已审旧稿，全部拒绝且原输出未变。预览含其中 35 项，另两项 API `#006538`、`#007354` 未写；混淆包 `#000897`、`#002422`、`#002423` 的 owner 变化对应专用显示槽。
- **回读与用途。** [实包探针](../../jar_pre_processing/src/test/resources/v3/AuditReviewedLiteralUses.java)从 Tiny 反查物理位置，核对两包 11,027 处实际译文，再按方法追踪加载值。JDK 17、25 生成的 UTF-8 证据一致。[离线分类](../../para_tranz/temporary_scripts/audit_rc9_jar_uses.py)按键去重后标出 **1,485 项需复审**（API 794、混淆包 691），并不表示有 1,485 处错误。各维度重叠：无终端 13/38，多终端 201/168，来源合流 730/603，字符串比较 35/26，判空 28/4。另显式标出上表四个空比较实参和五个设置来源。
- **判定边界。** 一个加载值同时进入 `equals` 和返回值的夹具可以被普通写入器改写，导致原英文输入被拒绝。实包中比较且多终端的七项是 API `#000587/590`（前导空格仍在）与混淆包 `#004706`–`#004709`、`#004711`（价格显示缓存），抽查未见同类错误。反而上表四个空比较实参都只有一个终端。不能按终端个数直接放行或永久退役；方法外调用、未知 setter 和跨方法传值仍需追踪。API `#003751`、`#006696` 的默认生产值有配对，外部传英文时仍需验证；`#006961` 当前固定输入 `Cicero` 不命中 `common`。

**译审保留项。** API `#000786` 把可能敌对写成确定敌对，`#004059` 把模拟器势力解锁写成解锁情报，`#005752` 把立即可用写成立即稳定；混淆包 `#003326` 和 `#900002` 将 `market` 限定为殖民地船坞。需核实语义和联动高亮，不在本轮改译。[技能悬停的 16 项](jar_v3_obf_skill_tooltip_holds.tsv)也保持暂挂：用 `per skill level` 仿普通与 Codex 标签做离屏抽样，200 px 均一行；60 px 下普通标签将 `, ` 换作 `，` 后高度从 34 增至 51，Codex 均为 54。显式 `setHighlight` 正控能区分词界，但实际分支接口未读到可判定的高亮掩码，不能推断完整界面必然失去高亮。

## 隔离复跑

在仓库根目录使用 PowerShell 7.4+。`$shadow` 指 RC8 的 `shadow-baseline`；`$formal` 含 RC9 的两份 Tiny、清单、快照、去向表、`writes/` 与 `reviewed/`；`$core` 是未改动的 RC9 `starsector-core`。使用 JDK 17 或 25、项目锁定的 Python 环境，以及本地 Maven 缓存中的 mapping-io 0.6.1 和 ASM 9.7.1（含 tree、analysis、commons）。在独立进程运行，结束后清理本次生成的 `$out`。

```powershell
$out = (New-Item -ItemType Directory -Path (Join-Path 'F:/temp/Starsector-Localization-CN' ([guid]::NewGuid().ToString('N')))).FullName
$env:TEMP = $env:TMP = $out
$env:JAVA_TOOL_OPTIONS = "-Djava.io.tmpdir=$out -Dfile.encoding=UTF-8"
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_id_lifecycle.rehearse --shadow $shadow --formal $formal
if ($LASTEXITCODE) { throw '快照对账或编号演练失败' }
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.replay_rc9_faction_name --stock-core $core --formal $formal
if ($LASTEXITCODE) { throw '隔离重建失败' }

$m2 = "$HOME/.m2/repository"
$deps = @("$m2/net/fabricmc/mapping-io/0.6.1/mapping-io-0.6.1.jar")
$deps += 'asm','asm-tree','asm-analysis' | ForEach-Object { "$m2/org/ow2/asm/$_/9.7.1/$_-9.7.1.jar" }
$src = 'jar_pre_processing/src'
javac '-J-Dfile.encoding=UTF-8' -encoding UTF-8 --release 17 -cp ($deps -join ';') -d $out `
  "$src/main/java/org/fossic/starsector/preprocessing/LiteralUseEvidence.java" "$src/test/resources/v3/AuditReviewedLiteralUses.java"
if ($LASTEXITCODE) { throw '探针编译失败' }
foreach ($jar in 'starfarer.api.jar','starfarer_obf.jar') {
  java '-Dfile.encoding=UTF-8' '-Xverify:all' -cp "$out;$($deps -join ';')" org.fossic.starsector.preprocessing.AuditReviewedLiteralUses $formal $jar > "$out/$jar.uses.tsv"
  if ($LASTEXITCODE) { throw "实包回读失败：$jar" }
  uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.audit_rc9_jar_uses "$formal/writes/$jar.writes.tsv" "$out/$jar.uses.tsv" > "$out/$jar.review.json"
  if ($LASTEXITCODE -notin 0,2 -or !(Get-Content -Raw -Encoding utf8 "$out/$jar.review.json" | ConvertFrom-Json)) { throw "分类失败：$jar" }
}
```

分类命令产生有效 JSON 且退出码为 `2` 表示有待审项，`0` 只表示未命中这些启发式条件。不要复用旧 TSV 代替本次 Java 回读，也不要用单独的快照对账代替实包验证。
