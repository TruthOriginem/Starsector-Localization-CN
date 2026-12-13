# 0.98 → 0.98.5 Jar 词条对账与影子迁移

这是迁移计划 [#113](https://github.com/TruthOriginem/Starsector-Localization-CN/issues/113) 的 Windows 基线对账与隔离验证。
基线对账读取 0.98a-RC8 原版在旧流程中的两种状态和 v2 词条快照，逐条记录旧 key
在解耦前已打补丁 Jar 的使用点候选。后续在隔离目录验证 RC8 写入等价性，并演练迁往 0.98.5a-RC9。
不分配正式 v3 ID，不改仓库中的 Jar，不访问 ParaTranz。

[SD 事件与动荡来源增量](../../para_tranz/temporary_scripts/rc9_sd_event_terms/README.md)单独使用 RC9 v2 候选格式，不计入 v3 旧键总账。83 个新增类中 212 个可见常量分为 211 条空译和 1 条已核实的独立动作旧译。四个段落高亮词只供对照，仍与正文一起待译。`lion's guard`、`navigation` 的三处英文判等不导出，须另核对中文名称对分支的影响。

## Windows 三字体旧版基线（M0）

[隔离核对脚本](../../packaging/rc8_baseline.py)只复跑受信任的 RC8 旧代码。它从本地 Git 对象取三份提交、旧 map、快照及其锁定的 Alexson 子模块，不读取工作树中的同名产品，不切分支，不访问平台，不打包。先准备 Git 对象和子模块、Python 3.14、运行在 JDK 17 上的 Maven 及离线依赖（包括 exec 插件 3.5.0）。在仓库根目录执行，临时目录须在仓库外，报告名不能已存在：

```powershell
$env:TEMP = $env:TMP = (New-Item -ItemType Directory -Force 'F:/temp/Starsector-Localization-CN/m0').FullName
uv run --project para_tranz --locked python -X utf8 packaging/rc8_baseline.py `
  --lantinghei ed502bf9 --simsong f388fc69 --zongyi 023e8222 `
  --output (Join-Path $env:TEMP 'rc8-windows.json')
```

报告记录解析后的提交、工具版本、补丁、字体、快照计数、输入范围和逐文件结果。**本组基准预期退出 2**：已完成对账，有 `review_required` 待复核。退出 0 表示没有这些待复核项；任一结果都只供审计，`release_ready` 固定为 `false`。构建或导入失败、Jar 条目或解压内容不同、文件清单异常、静态资源漂移、旧成品重导出现非换行差异均中止，不生成新报告。临时构建副本随运行结束清理。

### 同平台可共用的输入

三份提交两两比较都只有 8 个跟踪文件不同：`README.md` 的分支下载链接，`localization_version.json` 的 `branch`，以及 `insignia15LTaa`、`insignia21LTaa`、`insignia25LTaa` 的三个 `.fnt` 和对应三张 `_0.png`。版本查询仍指向 `master`，发布时另验。三款字体均核对页面、图集尺寸、字形数和坐标。基于其余文件一致的前提，只重建一次公共内容，宋体与综艺体分别核对 7 个产品覆盖文件；未执行三套安装或实机验收。

| 层次 | 固定输入和核对结果 |
| --- | --- |
| 原版 → `original` | 1,400 个非 Jar 文件中选取 747 个；746 个字节相同，`settings.json` 为 `designTypeColors` 原样追加第二组 24 个键值，按原始字节核对，避免字典折叠重复键。另 653 个仅列清单，不据此推断漏译。 |
| Jar | 从空输出目录执行旧版预处理，只启用 `localization`，15 个补丁 ID、19 条记录（含预期零命中检查）。API、混淆主包、common、sound 分别 3,540、2,928、122、26 个条目。前两包重建译文。四包在预处理、冷导入和重导后均与各自参考包逐字节相同；另列条目顺序及压缩方法或压缩长度变化。 |
| 快照 | 102 条旧映射覆盖 725 个数据文件和两个 Jar。103 份快照共 37,373 行，`data/campaign/reports.json` 的 99 行不在旧 map 消费范围，保留待核。 |
| 产品 | 746 个数据文件（排除仅原文存在的 `data/missions/mission_list.csv`）、四个 Jar、29 个显式静态文件（22 个字库文件、5 张 UI 图、许可证和版本文件）。 |

### 冷导入与旧成品重导的差异

旧 loader 会在已有文件上修改译文。对同一快照分别以 `original/data` 和旧成品 `localization/data` 为模板执行 `2 --rebuild-jars`，对比 Git 存储的内容，单列 CRLF/LF 差异。**不能用旧成品重导一致来证明可从原文重建**。

| 775 个非 Jar 文件 | 字节相同 | 仅换行不同 | 其他差异 |
| --- | ---: | ---: | ---: |
| 原文模板 | 50 | 661 | 64 |
| 旧成品模板 | 51 | 724 | 0 |

对 64 个文件另外做了只读抽取和逐字段复核，脚本报告仍保留文件级差异，不据此自动修改旧译或配置：

- 60 个 Alexson 文件中，4 个只有格式或注释差异；56 个有 265 处叶节点差异。247 处在旧映射外，另 18 处是 `tag_data.json` 中只有成品才有的标签名。旧原文可遍历的映射值未发现差异。对象视图不能证明重复键逐次相同。`cjkMode`、`showCNTranslationCredits` 两个开关以及 `venture_p.skin` 的两个数组应独立核对，不能整文件照搬。这里的叶节点数与 [RC9 映射外台账](data_migration_unmapped_reconciliation.md) 口径不同。
- `name_gen_data.csv` 不在旧映射中，35 个 `name` 值回退为原文。3 个 Java 文件中两份仅空白不同，`forlornhope/MissionDefinition.java` 的非白名单英文标语由 `TTS Invincible` 变回 `The TTS Invincible`。
- 两轮各有三条旧导入告警：`ise_offerBribeSelNotEnough` 缺少 `ESCAPE` 高亮目标，`PLLeaveThreatsC2` 缺少“再也不能加入联盟”高亮目标，`spacers_manual_campaign.txt` 缺键。最后一项原文和成品均为空文件。告警照实列出，不放宽正式导入校验。

## Windows 旧基准隔离预览（M1）

[预览入口](../../packaging/windows_preview.py)只接受 `0.98a-RC8/windows/x86_64`。它固定使用上表三份提交和兰亭黑体提交锁定的 Alexson、旧 map 及 v2 快照，不从当前分支、工作树成品或平台选择输入。沿用 M0 的离线环境，每次使用仓库外的专用临时目录，所有输入须独占，期间不要启动游戏或改动文件。

```powershell
$env:TEMP = $env:TMP = (New-Item -ItemType Directory -Path (Join-Path 'F:/temp/Starsector-Localization-CN' ([guid]::NewGuid().ToString('N')))).FullName
$cli = @('run', '--project', 'para_tranz', '--locked', 'python', '-X', 'utf8', 'packaging/windows_preview.py')
$target = '0.98a-RC8/windows/x86_64'
$build = Join-Path $env:TEMP 'build'
$digest = uv @cli build --target $target --output $build
if ($LASTEXITCODE) { throw '预览构建失败' }
$inputArgs = @('--root', $build, '--digest', $digest, '--target', $target, '--font', 'lantinghei')
uv @cli verify @inputArgs
uv @cli package @inputArgs --kind zip --output (Join-Path $env:TEMP 'zip')
uv @cli package @inputArgs --kind exe --iscc 'C:/Program Files (x86)/Inno Setup 6/ISCC.exe' --output (Join-Path $env:TEMP 'exe')
```

- `build` 一次生成 `lantinghei`、`simsong`、`zongyi` 三套目录和一份 `manifest.json`。每套 779 个文件，两两只允许上述 7 个覆盖文件不同。四个 Jar 都来自本次预处理及重建；非 Jar 采用**旧成品数据模板重导**以保留映射外内容。清单包含逐文件归属和摘要、三份输入提交、工具链、补丁与两轮对账。`complete` 仅表示预览完成；64 个冷导入差异、未映射快照及三条旧告警仍须复核，`release_ready` 固定为 `false`。
- 快照回读在独立副本中执行旧导出 `1`，保留旧导出器按 key 取回 `stage` 的行为。仅在副本 JSON 末尾添加合法空白，以区分未重写的文件。102 份、37,274 条已重新导出，按文件和 key 核对 `original`、`translation`、`stage`、`context` 无差异。`data/campaign/reports.json` 的 99 条仅原样保留，未计入重导。文件、键、字段或未重写范围改变均中止。这不验证平台历史、评论或 v3 身份。
- `verify` 和 `package` 要求显式字体与**构建时另存的可信摘要**。不要从待验目录现场重算摘要作为凭据，摘要不等于签名。两者均复查所有字体的目录、文件和元数据，拒绝重解析点、额外或缺失文件、未完成或被改动的清单。打包另验独占副本；临时工作副本清理后才交付新目录，不覆盖已有结果。`receipt.json` 关联清单和实际包的摘要，安装器及 ZIP 本身不承诺跨次字节相同。
- 默认生成独立包。ZIP 逐条解压比对，保留 `localization/`；独立 EXE 从固定提交提取安装脚本、素材及片段生成器，仅对 `settings.json` 生成 24 项中文设计色补丁。加 `--game 'F:/Game/Starsector/098-RC8'` 并换新输出目录可演练完整包，游戏根目录及独占副本都须通过现有原版校验，汉化覆盖 `starsector-core/`。预览不替代生产打包入口，禁止上传完整包或将预览用于正式发布。

两次隔离构建的清单逐字节一致。另在 detached HEAD 复跑综艺体独立 ZIP 和宋体独立 EXE，未依赖分支选择。三字体均已实跑独立 ZIP 和 Inno Setup 6.7.1 编译；兰亭黑体另实跑完整 ZIP 和 EXE（原版 5,845 文件、309 目录）。安装器未运行，未验证实际安装、切换字体、启动或恢复。编译器提示现有 `WizardResizable` 已忽略，完整包另有管理员安装与用户桌面快捷方式作用域告警，留待 Windows 安装验收。

### Windows 文件级切换与恢复演练（M4 的一部分）

沿用 M1 的 `$build`、`$digest`、`$target` 和独占 TEMP。[演练入口](../../packaging/windows_rehearsal.py)只读预览和未经使用的 RC8 原版，**没有就地安装模式**。每次指定新的输出目录，成功时仅交付 `rehearsal.json`。原版和预览在演练前后都须通过校验。

```powershell
uv run --project para_tranz --locked python -X utf8 packaging/windows_rehearsal.py `
  --root $build --digest $digest --target $target `
  --game 'F:/Game/Starsector/098-RC8' --output (Join-Path $env:TEMP 'rehearsal')
```

| 检查 | 设计与两轮 RC8 副本实测结果 |
| --- | --- |
| 初装与配置保护 | 在验证过的副本里加入模拟存档、Mod、截图、空目录、未知配置与字体。预置自定义帧率和“普通”色值，仅开启 `cjkMode`、`showCNTranslationCredits` 并补齐缺少的 23 项中文设计色。遇到歧义或不支持的设置格式直接拒绝。兰亭黑体 779 个目标中替换 731 个、新增 3 个、保留 45 个，同字体再次运行零写入。 |
| 换字体 | 兰亭黑体 → 宋体 → 兰亭黑体 → 综艺体 → 宋体 → 综艺体 → 兰亭黑体。每次恰好改变 6 个字库文件和版本文件，公共 Jar、数据、原版共享图集及玩家内容不变。 |
| 失败与恢复 | 写入前核对差量清单、备份与待写副本。初装写完第 711 项（新增私有图集）、首次切换写完第 3 项时分别注入异常，均逆序恢复。模拟安装后玩家修改帧率时，整批恢复在写入前拒绝；撤回该模拟编辑后，从首次备份还原。逐步核对文件内容、路径、类型及空目录，最终 6,162 个条目与初态一致。另用小夹具实测 Windows 文件占用导致第二个目标替换失败，首个目标已恢复。 |

这里验证的是独占副本内的文件内容和进程内异常处理，临时备份随副本清理。报告不作为恢复指令，不保证断电、进程终止、并发修改或文件系统元数据恢复。未执行安装器或启动游戏，不能据此判定正式版本、实机字形、新档和读档验收通过。

## 准备 Jar 使用点对账基线

在仓库外的隔离目录复制 `game data/` 中的四个原版 Jar，以及 `jar_pre_processing/` 的 `pom.xml`、
`src/`、`vendor/`。保留仓库目录布局，并在隔离目录创建空的 `original/` 和 `localization/`。
从隔离副本的 `jar_pre_processing/` 用 Java 17 和 Maven 执行 `mvn "-Dfile.encoding=UTF-8" compile exec:java`。
不要在正式工作区重跑旧预处理。

用隔离副本的 `target/preprocess-work/patched/` 与 `decoupled/`。不要用旧构建缓存：Java 对账工具会把隔离
副本的 `decoupled/` 和本仓库 `original/` 对应 Jar 的**全部解压条目**逐个比较，发现差异会终止。

## 生成证据和报告

从仓库根目录运行。`$baselineWork` 指向隔离副本的 `jar_pre_processing/target/preprocess-work`，
`$out` 指向新建的报告目录，两个变量均用绝对路径。分别审计两个 Jar（将 `$stem` 改为 `starfarer.api` 可审计 API Jar）：

```powershell
$stem = 'starfarer_obf'
$jar = "$stem.jar"
$legacy = (Resolve-Path "original/$jar").Path
$evidence = Join-Path $out "$stem.evidence.json"
$report = Join-Path $out "$stem.report.json"
$arguments = '"{0}" "{1}" "{2}" "{3}"' -f (Join-Path $baselineWork "patched/$jar"),
    (Join-Path $baselineWork "decoupled/$jar"), $legacy, $evidence

mvn -f jar_pre_processing/pom.xml "-Dfile.encoding=UTF-8" `
    "-Dexec.mainClass=org.fossic.starsector.preprocessing.LegacySiteEvidence" `
    "-Dexec.args=$arguments" compile exec:java &&
uv run --project para_tranz --locked python -X utf8 -m para_tranz.jar_loader.legacy_audit `
    --legacy $legacy --snapshot "para_tranz/output/$stem.json" `
    --mapping para_tranz/para_tranz_map.json --evidence $evidence --output $report
```

Java 读取旧 class 的 `ldc` / `ldc_w` 实际引用，经 `CONSTANT_String` 找到旧 UTF-8 常量，另外记录
字段初始值和引导参数中的引用。它对照同一版本、同一类、同一方法，将方法重编码到独立常量池后比较；
只有方法一致，才可用该方法内的有效指令序号定位解耦前的加载点。**这个序号只用于同版本基线对账，
不能用来跨版本匹配。** Python 再对照当前白名单、快照中的 key、原文、同值序号和常量号；任何一项
不一致都不会产生绑定候选。旧快照和证据必须来自同一套输入。

| 状态 | 含义 |
| --- | --- |
| `candidate` | 精确的旧 UTF-8 常量只有一个 `ldc`，且解耦前后方法一致。仅为定位候选，仍需确认显示用途和新旧写入等价。 |
| `ambiguous` | 同一个旧 UTF-8 常量有多个 `ldc`。不按序号猜测要保留哪个。 |
| `missing` | 未找到旧输入中的精确加载点或对应 class。某些旧常量可能是解耦后保留的旧槽位；不能按这一状态自动删除、合并或继承。 |
| `needs_special` | 检测到共享非 String 引用、字段初始值／引导参数，或解耦前后方法不等价。须单独审核。 |
| `inconsistent` | 快照、白名单和旧常量池的身份信息不一致。先修正输入，再重新对账。 |

报告中的 `loads` 是旧流程证据，不是 v3 定位表或构建输入。审核多个候选、判定用途和批准保留旧译文
属于下一步。本工具不会分析单个加载点的完整数据流，也不会以同值关系作为删除或迁移批准。

## 缺少加载点的复核与处置

对照 ASM 补丁后、解耦前的 Jar 与解耦后的 `original/`，以类、方法名、描述符和规范化指令序号
逐点核对。只有旧常量池前缀一致、解耦前确有加载、解耦后对应指令全部指向池尾同字节的新
`String → Utf8`，才认定旧加载点已经迁走。同时另查旧索引是否仍被字段、引导参数或 class 属性
引用；直接引用 `Utf8` 的注解、变量名和内部类名也在检查范围内。不能根据同文或常量序号退役。

0.98a-RC8 两个基线 Jar 的 1,117 条 `missing` 均找到解耦前的加载点，共核对 2,771 个迁走的
`ldc` / `ldc_w`。其中 1,102 条旧槽无剩余使用点，15 条仅被元数据引用（API Jar 的 14 条局部变量名、
1 条内部类简单名）。本批没有发现注解字符串引用。对照现有 `localization/starfarer.api.jar`，
15 处元数据均被旧译文一并改写，包括 `BaseHubMission$Abandon` 在 `InnerClasses` 中的简单名
`Abandon` 被写成「放弃」。v3 基线保留原有元数据，只通过使用点继承实际显示位置的译文；这些旧
key 保留在 v2 历史里，不单独编号。

| 个案 | 复核结论与后续 |
| --- | --- |
| 6 条同文异译（包含在上述 1,102 条内） | 六组各有两个活位置。活译文比残留译文多一个必要的 `{` 或 `}` 高亮分隔符，应保留活位置自己的译文。`BaseHubMission` 超空间分支的重复逗号另列译文修订，不混入基线迁移。 |
| 7 条 `needs_special`（不计入 1,117 条） | 全部是 `ConstantValue` 字段初始值，无引导参数。旧字段 key 保留历史，v3 保留字段原值。原版四个 Jar 未找到直接访问这些字段的指令或字段句柄；静态证据不排除反射和外部 Mod。 |
| `Base value for colony size`、`<none>` | 前者有两个独立显示点。后者在 RC8 混淆 Jar 中有五处加载，仅空对象标签可单独处理；其余四处参与键位查询，见下方 M2 演练。公开字段不改。 |
| 巡逻返航阶段 `d` | 字段及三个加载点均用于阶段标识，保留英文 `d`；显示文案 `returning to` 按原显示词条处理。 |
| `Cut comm link`、`Persuade`、`Surrender`、`Threaten` | 归入同一个战役对话专用补丁待办，普通迁移中保留原文。详见下方专用处理队列。 |

本次为只读静态复核。冻结 v3 基线前仍需核准保留词条的显示用途、生成 key 对照并验证新旧写入差异。

## 同版本影子验证

用 0.98a-RC8 Windows 的隔离预处理产物作为唯一基底。仅对能与 v2 快照及现有汉化 Jar 一致对账的
写入点分配**临时** v3 ID，从 Tiny 逆查类和方法，再由 ASM 替换同一基线上的字符串加载指令。定位
使用对账得到的同版本有效指令序号与精确原文；该序号以及这批临时编号不用于跨版本匹配，也不供
ParaTranz 导入。复核通过也不代表每条译文已经确认了显示用途。

[旧键溯源检查](../../para_tranz/temporary_scripts/audit_rc8_shadow_origins.py)只读核对这次影子演练。`$shadow` 指向保留的 `shadow-baseline` 目录，内含 `paratranz-v3-keys.provisional.json` 和每个 Jar 的 `.tiny`、`.sites.json`、`.draft-writes.tsv`；`$out` 中两份报告须按上文用同版输入重新生成。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.audit_rc8_shadow_origins `
    --shadow $shadow --api-report "$out/starfarer.api.report.json" --obf-report "$out/starfarer_obf.report.json"
```

12,518 个影子键均已从完整旧键追溯至唯一的旧 UTF-8 常量加载点，核对解耦前后方法等价性、Tiny 中间名、描述符、同版指令序号、原文和旧稿。这里的“唯一”指每个旧键各有一个加载点，不排除一个加载点流向多个用途。两 Jar 的局部编号各自起算，历史 `nextEntryId` 分别为 7,469 和 5,051。只检查这份历史快照，不分配正式编号，也不证明未来删除后的编号永不复用。同号同文跨 Jar 互换绑定或快照须拒绝；同一方法两个独立 `ldc` 可分别写入不同译文。两项均有隔离回归。

| Jar | 总加载点 | 复现现有译文 | 相比旧汉化的预期加载点差异 | 改动类 |
| --- | ---: | ---: | --- | ---: |
| `starfarer.api.jar` | 28,754 | 7,468 | 3 处返航阶段 ID 恢复 `d` | 993 |
| `starfarer_obf.jar` | 20,590 | 5,050 | 17 处战役对话选项暂保留原文 | 581 |

重读输出后逐点验证，未发现其他字符串加载点差异。其余 ZIP 条目的解压内容与构建输入一致；15 处
元数据引用和 7 个字段初始值保持原样。`TTBlackSite.generate` 中允许翻译的 `Unknown Location`
仍译为「未知地点」，同文的内部用法仍为英文。1,574 个改动类通过项目 ASM 校验，并使用 Windows
原版自带的 Zulu 17 在游戏原有验证设置下加载及读取方法签名。兰亭黑体的隔离 Windows 实机通过
启动器、主菜单、中文技能及战略界面、新建生涯、保存和读取本次测试档；未覆盖旧用户存档、未经
确认的对话选项、其他字体或平台。

### Windows RC8 的 Tiny 与使用点候选（M2b）

[离线演练](../../para_tranz/temporary_scripts/rc8_cutover/site_pairs.py)先核对上文的旧键来源，仅在生成候选时用同版旧序号选取样本。`mappings/0.98a-RC8/windows/` 每包只有 `<jar>.tiny` 和 `<jar>.sites.json`。后者沿用临时局部编号，保存中间方法、`ldc-string`、预期原文和结构证据，不含旧键、指令序号、译文或审核状态。`candidate` 只表示有待核对的定位条件；`retain_original`、`absent`、`unresolved` 分别表示保留原文、目标不存在和未决。当前样本全为 `candidate`，不分配或冻结编号。

[扫描器](../../jar_pre_processing/src/main/java/org/fossic/starsector/preprocessing/TargetSiteEvidence.java)接受 Tiny v2 的类、方法和限定的静态 `String` 字段记录。它枚举映射方法内**全部**字符串加载点，包括未选作词条的竞争者。[定位器](../../para_tranz/jar_loader/v3_sites.py)要求同一中间方法内结构唯一且有消费者，再逐字核对原文。多点键要整组匹配，旧单点快照接口拒绝多点输入。报告的 `proof` 标出首次消除歧义的证据层；候选声明的后续证据也必须匹配，缺失时不降级。

1. `context`：前后各最多六条有效操作码及直接消费者的「操作码:操作数位置:是否合流」。旧 `ldc-context` 候选只用这一层，仍与所有同形点竞争。复跑旧映射，逐键状态与位置相同。
2. `flow`：`ldc-flow` 另存直接和方法内可追踪的转发用途，排序但保留重复项。调用和字段保留原始类型、数组维数及 `String` 与其他引用的区别，不存物理符号。操作数位置用于区分同次调用的不同参数，不靠指令顺序消歧。
3. `enum`：[枚举证据](../../jar_pre_processing/src/main/java/org/fossic/starsector/preprocessing/EnumSiteWitness.java)仅用于无分支和异常处理的枚举静态初始化。核对构造器接收对象与静态枚举字段写入对象同源，枚举名唯一、字段只写一次，且名称和目标字符串分别直接传入不同参数。`enumName` 取业务枚举名，不取字段名或序号。API `000011/000012` 的 `Orbiting` 分别对应 `ORBIT_PASSIVE` 和 `ORBIT_AGGRESSIVE`；混淆包 `003881` 的 `GENERAL_CODEX` 带额外的上下文数组参数。
4. `argument`：[同次调用的参数](../../jar_pre_processing/src/main/java/org/fossic/starsector/preprocessing/ArgumentWitness.java)要求键与显示值均来自独立、未合流且无其他用途的字符串加载。`Map.put`、`MemoryAPI.set` 使用区分大小写的 `$` 变量名；资源筛选项使用构造器的 `deposit:` ID。模拟器 `sim:` 仅适用于直接字面量夹具，实包选项另查字段。
5. `branch`：[称谓分支](../../jar_pre_processing/src/main/java/org/fossic/starsector/preprocessing/TokenBranchWitness.java)只记录 `PersonAPI.isMale()` 的布尔结果。仅在两臂无额外入口、内部跳转或提前返回，且同一调用类型和变量名在两臂各有一处直接配对时使用。API `000456/000466` 都给 `$PlayerSirOrMadam` 赋值，按实际条件方向区分，不能将 `false` 推断为某一特定性别或用英文大小写反推分支。
6. `field`：Windows RC8 API 的[字段清单](../../para_tranz/temporary_scripts/rc8_cutover/site_fields.py)限定 79 个本类静态 `String` 字段。旧 Tiny 可不含 `f`，也可使用不含两个模拟器复选框字段的完整 77 项清单；含 `f` 时核对完整的所属类、描述符和名称映射，拒绝缺项、重号和互换，行序不影响身份。扫描器核对声明，锚点只存临时中间名。百科 41 处取 `<clinit>` 内唯一、未合流的直接 `PUTSTATIC` 去向。[选项构造](../../jar_pre_processing/src/main/java/org/fossic/starsector/preprocessing/StaticOptionWitness.java)要求同次调用的首参来自唯一 `GETSTATIC`，显示值只有这一处直接用途。模拟器取第 2、3 参数，自动装配取第 2、4 参数，分别消歧 36、15 处。`000313/000320` 的字段初值都为 `none`，不能按值合并；`000278/000281` 共用 `AGGRO_DEFAULT`，靠上下文区分，若结构仍相同则留审。

7. `stage`：[任务阶段](../../jar_pre_processing/src/main/java/org/fossic/starsector/preprocessing/StageBranchWitness.java)仅用于 API 任务的 `addDescriptionForNonEndStage` 和 `addNextStepText`。先[核实枚举](../../jar_pre_processing/src/main/java/org/fossic/starsector/preprocessing/StageEnumNames.java)的声明、构造、静态赋值和完整值数组，`missionStage` 保存构造时的业务名，不使用枚举序号。只认 `this.currentStage == 本类.Stage.常量` 成立后的单入口直线段，遇到跳入、分支、字段写入或终止即截止。正文须在段内直接或经同一 `StringBuilder` 送入 `addPara` 或本类 `addStandardMarketDesc`。合同提示 `004328/004333` 在后续判断前已完成显示，可分别归入 `WAITING/PAYING`；多个阶段共用入口的 `004568` 不附阶段。该证据只排除已证实属于其他阶段的同形点，未知阶段仍参与竞争，也不能满足指定阶段。
8. `event`：[超空间测绘情报](../../jar_pre_processing/src/main/java/org/fossic/starsector/preprocessing/EventStageWitness.java)沿用枚举核验和单入口限制，单独保存 `eventStage`。列表只认从 `this.getListInfoParam()` 转为 `EventStageData` 后唯一赋值的局部变量的 `id`，详情只认未被覆盖的阶段参数。两个入口分别核对 `addPara` 的正文；若末参是当场创建、仅写入索引零并直接传入的单元素字符串数组，同时核对该字面量。`003520/003522` 都是 `%s ability unlocked`，分别属于 `REVERSE_POLARITY` 和 `GENERATE_SLIPSURGE`；`003521/003523` 的能力名由同次调用证明。详情 `003527` 属于多元素数组，不取阶段证据。两个入口各消歧 6 处，不在方法间合并同文键。
9. `tutorial`：[教程任务](../../jar_pre_processing/src/main/java/org/fossic/starsector/preprocessing/TutorialStageWitness.java)的列表和详情按 `this.stage` 分派。先核实 11 个枚举常量，再逐项读取 [ECJ 分派表](../../jar_pre_processing/src/main/java/org/fossic/starsector/preprocessing/TutorialSwitchTable.java)的实际赋值，核对缓存、异常处理和编号与枚举名的一一对应。编号只用于追踪 `tableswitch`，`tutorialStage` 仅存业务名。只收单入口、无落穿的分支内直接或拼接送入 `addPara` 的正文；同阶段仍有同形候选时留审，高亮数组不取证。列表的 `006834/006839/006842` 同为 ` at Ancyra`，分别属于 `INIT/GOT_DATA/GOT_AI_CORE`。列表消歧 12 处，详情消歧 15 处。
10. `patrol`：[巡逻行动](../../jar_pre_processing/src/main/java/org/fossic/starsector/preprocessing/PatrolActionWitness.java)核对 `PatrolAssignmentAIV4.getActionText` 的当前任务、目标名称来源和 `$isPirate` 两臂。`patrolAction` 用舰队类别和返回用途命名。两臂各有 9 处直接或拼接返回，4 处已有唯一上下文，另 14 处由该证据区分。`001838/001839/001847/001848` 都是 `guarding `，须同时区分海盗与普通舰队、`objective` 与 `jump_point`。任一条件、跳转目标或返回路径失配则整方法不出该证据。`a` 至 `e`、标签和内存键只参与判定，不作为显示值。
11. `pool`：[学院送客任务](../../jar_pre_processing/src/main/java/org/fossic/starsector/preprocessing/VipPoolWitness.java)的 `vipPool` 记录公共池或 `Map.put` 的阵营键、`subjects` 或 `events` 字段、数组长度及 `AASTORE` 实际下标。下标是本版存储地址，不是文案出现次序或跨版身份。扫描器核对完整静态初始化路径、接收对象和直接消费边；重复写、越界、别名或额外分支会使整个方法失去该证据。调换阵营块或写入顺序不会改变槽位地址，重扫时仍须通过原有上下文核对。声明该证据的数组须逐槽独立建键，两侧槽位齐全且一一对应；任一槽改源或匹配失败，保留该处诊断，撤回同池其余命中。`004635` 至 `004693` 共 12 池 59 处，17 处上下文已唯一，另 42 处由池地址区分。
12. `sim`：[模拟器选项](../../jar_pre_processing/src/main/java/org/fossic/starsector/preprocessing/SimulatorTextWitness.java)的 `simText` 记录选项字段的临时中间名及构造表达式内的用途。只认 `getSimOptions` 内无中途跳入的完整构造，核对首参字段、拼接链、实际消费位置及适用的性格 ID 和图标键。五组 `replaceAll` 的匹配式和替换值、三组核心说明和句号、两组复选框标题和说明各自成对，任一侧缺失、改源或有歧义即撤回另一侧命中。阵营默认和 Omega 核心各有一条独立说明，共消歧 22 处。`000279/000280` 与 `000287/000288` 都取 `steady`，但字段和图标不同；`000282` 与第一对共用 `AGGRO_DEFAULT`，仅为阵营默认说明。未知用途仍参与竞争，性格 ID、图标和控制键不据此授权翻译。
13. `department`：[学院院系](../../jar_pre_processing/src/main/java/org/fossic/starsector/preprocessing/AcademyDepartmentWitness.java)只认 `GADepartments` 完整静态初始化：五个标签常量、新列表、35 次 `add` 和返回。名称必须是首参且无其他用途，标签数组须逐槽填满，拒绝越界、重复标签或额外分支。`departmentTags` 取本项及前后各两项的标签集合，组内排序，边界用 `_`，不存院系名称或序号。`004730/004738` 的相邻三组同为 `social/science/science+weird`，须查外侧两组；五组仍相同时保留歧义。`004712` 至 `004746` 中 4 处上下文已唯一，另 31 处由此区分。此窗口只适用于 Windows RC8 的注册结构，不证明跨版本身份。
14. `postfix`：[基地名称后缀](../../jar_pre_processing/src/main/java/org/fossic/starsector/preprocessing/BasePostfixWitness.java)只认 `LuddicPathBaseIntel` 和 `PirateBaseIntel` 的完整 `pickPostfix()`。先核对本包 `WeightedRandomPicker` 的构造和两个 `add` 重载，确认对象和单位权重分别追加到新建的两个列表。再核对每个字符串仅传给同一实例的 `add`，末尾只取一次 `pick()` 并返回。`basePostfix` 保存本版阵营、池容量和列表槽，不能当作跨版身份。卢德左径 `002840` 至 `002861`、海盗 `002969` 至 `003020` 各自要求全池一一对应、原文不变，缺项、重排导致的改源或未知竞争均阻止该池部分通过。两池首尾各两项由上下文区分，其余各 18、48 项由列表槽区分。
15. `faction`：玩家势力名称后缀来自混淆包 `marketinfo/o0Oo.OÖ0000()`。`TargetSiteEvidence` 扫描该包时以第四参数传入同目录 `starfarer.api.jar`，仅借用其 `WeightedRandomPicker` 核对追加语义，不引入 API 键或映射。缺少第四参数时不产生 `factionPostfix`；传错配套路径、选择器重复或追加契约不符时拒绝扫描。完整方法必须向同一选择器追加 78 项。零基槽 52 `Inc`、56 `MC` 在 v2 中无键，影子包保留英文；两槽仍参与竞争和原文核对，不分配候选，也不据此认定应当保留英文。其余 76 槽与 `001967` 至 `002042` 一一对应，首尾各两项由上下文区分，另 72 项由本版列表槽区分。缺槽、重复、改源或未知竞争均阻止该池部分通过。
16. `slipsurge`：[激流能力提示表](../../jar_pre_processing/src/main/java/org/fossic/starsector/preprocessing/SlipsurgeTableWitness.java)按 `GenerateSlipsurgeAbility.addInitialDescription` 的实际表头和 `REQUIRE_GIANT_STARS_OR_STRONGER` 两臂构造 `slipsurgeCell`。核对同一提示框、列宽、对齐、颜色来源、对象数组下标、直接写入及 `beginTable → addRow → addTable` 的控制流。地址区分表头、四行 `giant` 或六行 `all` 的零基行及天体类型或强度列，仅在本版有效。22 个位置中 `giant.3.strength` 的 `---` 无旧键，须保留并参与核对。其余 21 个位置与 `000991` 至 `001011` 一一对应，缺项、改源或同形未知竞争阻止整表通过。两个表头和末行 `Very low` 已由上下文区分，另 18 处由表格地址区分。
17. `monthly`：[月报提示](../../jar_pre_processing/src/main/java/org/fossic/starsector/preprocessing/MonthlyReportWitness.java)以 `MonthlyReport` 初始化的节点 ID 和 `FDNode.custom` 的实际判等分支区分 17 处 `monthlyReport`。`000789` 至 `000808` 中，`000794`、`000801`、`000802` 已由上下文区分，不入组。其余 11 段正文、6 个分节标题须整组唯一且原文一致。分类、条件跳转、工资实参、标题与列表内容或直接消费边不符时不出具该组证据；未知同形竞争者仍阻止匹配。
18. `cost`：[能力费用](../../jar_pre_processing/src/main/java/org/fossic/starsector/preprocessing/AbilityCostWitness.java)按图鉴或舰队、双费用或单费用、前缀是否为空引用区分六套拼句。`sentencePart` 记录句首、接续、正文和尾句等用途。检查倍率或实际消耗量、前缀合流、单位、附加说明及 `addPara` 的参数来源和顺序。`001110` 至 `001134` 除独立警告 `001123` 共 24 处，6 处上下文已唯一，另 18 处由此区分。
19. `delivery`：[酒吧交付委托](../../jar_pre_processing/src/main/java/org/fossic/starsector/preprocessing/DeliveryTextWitness.java)按市场归属、代词、货物和目的地、海盗优先于左径的两端风险、燃料舱或货舱余量大于 1、报价和托管金条件区分 19 处 `sentencePart`。逐段核对构造器、拼接、合流及返回的完整消费链。两组同文交付片段和三处查看平板分别对应旧键 `:1/:2`、`:1/:2/:3`，`:0` 均无加载点。两类 `sentencePart` 各自整组核对，缺项、改源或未知同形竞争均阻止组内部分通过。

| Jar | 映射方法内扫描 | 唯一且原文一致（context / flow / enum / argument / branch / field / stage / event / tutorial / patrol / pool / sim / department / postfix / faction / slipsurge / monthly / cost / delivery） | 同结构且同文多处 | 同结构、仅一处同文 | 未追到直接消费者 |
| --- | ---: | ---: | ---: | ---: | ---: |
| API | 13,470 | 6,570（5,936 / 36 / 19 / 18 / 56 / 92 / 127 / 12 / 27 / 14 / 42 / 22 / 31 / 66 / 0 / 18 / 17 / 18 / 19） | 327 | 553 | 18 |
| 混淆包 | 8,789 | 3,876（3,674 / 17 / 111 / 2 / 0 / 0 / 0 / 0 / 0 / 0 / 0 / 0 / 0 / 0 / 72 / 0 / 0 / 0 / 0） | 295 | 835 | 44 |

10,446 个唯一点与历史清单逐键核对中间方法、描述符、位置和原文一致，空译 `stage:0` 往返产生零写入。独立重扫无需旧对照，结果一致。换用已汉化影子包作负控，这些点全部报 `changed_source`，零命中。

**月报同文与改源边界。** `Ships`、`Resources` 的 v2 `:0` 都没有加载点。`Ships` 对应生产、动用库存、补足库存三处 `showShips`，`Resources` 对应后两类的 `showCargo`。按货物和封存舰船列表各自的非空条件确定标题用途，再对照旧加载点，不靠同文出现顺序分配。`000803/000804` 分别从 `crewSalary`、`marineSalary` 取值，经 `getWithDGS` 传入 `addPara`。RC9 `000803` 的参数改指后备船员月薪，仍须[按改源复核](jar_v3_reworded_api_evidence.tsv)。两套 RC8 包中 15 个分类字段的初值各不相同，扫描英文四包和影子 API、混淆包只见初始化器直接写入；字段可变，不能排除外部修改。

**拼句定位与译审边界。** RC8 英文四包只查到 `ReversePolarityToggle.createTooltip` 直接调用费用提示，传入非空前缀。默认图鉴倍率为燃料 `1.0`、战备 `0.25`，双费用旧译 `001113/001114` 拼出两次「所有舰船」。[离屏探针](../../jar_pre_processing/src/test/resources/v3/VerifyAbilityCost.java)另以可控倍率覆盖仅战备分支：`001118` 单个 `%s` 收到 `[0, 37%]`，原版 `String.format` 取首项 `0`。这不代表默认能力会走到该分支，也未验证屏幕高亮。保留[原版参数问题](jar_v3_api_ability_cost_holds.tsv)和旧译花括号待审，不在定位器修文或改调用。

交付委托由 `BaseGetCommodityBarEvent.init` 展示。数量、目的地、阵营、容量、报酬、期限、托管金依次传入；满载文本仍以空串占第四槽，只有托管报价使用第七槽。`002332/002335/002341` 的旧译「看着」弱化了再次核对的含义，须与代词及相邻的 TriPad 文案联审。此处只核对调用路径，未实机遍历委托。

**同一构建的批量复核。** [批量审计](../../para_tranz/temporary_scripts/rc8_cutover/site_bulk.py)只生成独立报告，不改变以上结构定位器、映射或写入器。信任输入是独立保存的 Windows RC8 影子包、旧报告和清单。先核对 v2 实际加载点、中间类、方法、描述符、Tiny 与旧译，再由[内存探针](../../jar_pre_processing/src/test/java/org/fossic/starsector/preprocessing/VerifyRc8BulkShadow.java)从补丁后、解耦前英文包复现影子包。两包共 49,344 处字符串加载，逐一比对 6,468 个 ZIP 条目的解压字节，回读 12,518 处译文，恢复原文后对照规范化类字节。英文与影子还须逐键具有相同的消费边。仅比较包名或字符串总数不能证明输入正确。不可同时用待验证输入重建参照物。

旧端按已核对的加载顺序确定最近的严格唯一邻键；目标端独立重扫，用同一方法内全部加载点[分段](../../para_tranz/temporary_scripts/rc8_cutover/site_segments.py)，包括未管理项。原文在方法内唯一时至少要一侧邻键，重复时要求两侧邻键相同且开区间内仅一处同文。候选不能递推为锚点；不以旧序号解平局。位置、原文或结构与旧证据冲突时整批拒绝。未追到消费、合流或缺少终点均不出具本批候选。

| 严格定位未决 | 方法内唯一候选 | 双锚点重复候选 | 无锚点 | 重复且缺一侧 | 区间仍重复 | 消费链待核 | 未追到消费 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| API 898 | 408 | 149 | 80 | 121 | 49 | 73 | 18 |
| 混淆包 1,174 | 729 | 160 | 18 | 66 | 84 | 73 | 44 |

2,072 个结构未决键中有 1,446 个同版候选，剩余 626 个。1,388 个同形位置仅一处同文的键中，101 个在方法其他位置仍有同文，按重复组处理。1,137 个方法内唯一候选中，875 个双边有锚点，262 个只有一侧。309 个双边重复候选中，49 个来自这 101 个键。146 个消费链待核项中 144 个合流、2 个未追到终点。

**同版结构指纹。** 可选的[窗口扫描](../../jar_pre_processing/src/test/java/org/fossic/starsector/preprocessing/ScanRc8Windows.java)在每个字符串加载点向前、向后各取至多 12 条有效指令，记录操作码、方法与字段符号、描述符和接口调用标志。不取原文、译文、常量值、行号、跳转目标或加载序号。[复核器](../../para_tranz/temporary_scripts/rc8_cutover/site_windows.py)从已验证的影子加载点取指纹，在同一英文方法的全部字符串加载点中查找；异文和未管理点同样参与竞争。唯一命中后核对旧位置和原译，合流、缺消费或并列不自动通过。完整输入校验和逐点恢复不能省略。窗口可能跨越分支，物理符号又随构建变化；该证据限本版，不能推断可达性或作为持久 ID。

两套包的 49,344 处指纹逐点一致。原有 1,446 个候选中 1,109 个也有唯一窗口，不重复计数。在其余 626 个键中，窗口另给出 **240 个同版候选**（API 160，混淆包 80），包括 107 个重复且缺一侧锚点、76 个无锚点和 57 个区间仍重复的键。合计 10,446 个严格唯一点和 1,686 个同版候选，另有 **386 个待查**：175 个窗口冲突、149 个窗口唯一但消费合流、62 个未追到消费。冲突项也可能合流，按上述先后顺序只计一次。不开启该选项时报告保持原格式。

[用途标记](../../para_tranz/temporary_scripts/rc8_cutover/site_nonuse.py)可重叠，独立于定位结果。1,686 个同版候选含 58 个直接日志和 18 个疑似控制点，如混淆包 `002419` 的 `common` 判等。RC8 同版候选中，API `004806` 在 RC9 的唯一旧同文落在不可达分支，`002776` 又与改源的 `002777` 合并，见[阶段核查](jar_v3_api29_decisions.tsv)与[历史学家核查](jar_v3_historian_evidence.tsv)。不可用同版结果继承跨版身份、审核状态或写入许可。

API 两类任务提示的 183 个歧义点中，阶段证据区分了 93 处直接正文和 34 处拼接片段，56 处仍未决。例：`004807/004808` 分别对应 `ARRAY_THEN_ABYSS` 和 `ABYSS_NO_ELEK`，但 `004806/004813` 都判断 `GO_TO_LOCATION`，即使其中一处在实际流程中不可达，也不能据此分配两个键。

**未追到消费的 62 个加载点。** [局部槽探针](../../jar_pre_processing/src/test/java/org/fossic/starsector/preprocessing/TraceRc8Stores.java)仅接受可达、直接、单一来源的 `LDC → ASTORE`。从赋值的正常后继遍历控制流，遇槽覆盖截断正常路径，保留异常边，检查回跳及双槽覆盖。[复核器](../../para_tranz/temporary_scripts/rc8_cutover/site_stores.py)要求英文包和影子包的加载、存储、局部槽、读取与覆盖位置逐键一致。61 个赋值在覆盖或退出前未见读取（API 17、混淆包 44）；其中 34 个存在可达覆盖点，27 个未见覆盖。覆盖点存在不表示所有路径都经过它。结果仅附在 `stores` 中，不减少 386 个待查键，不核销同文活点。

API `004027` 留为 `unproven`。`SalvorsTallyIntel.addBulletPoints` 按 `ruins > 1` 选择 `s` 或空串，汇入槽 11 后被 `004028` 覆盖，之后才取槽拼接遗迹提示。RC8 英文和 RC9 `reviewed` 的两次存储分别在字节偏移 112/116 和 113/117；后者两处译文均为空串。按值或按最近的读取反推都会混淆两处。单独核对 RC9 普通写入清单、绑定、Tiny 和 `reviewed` 包，42 个同键普通写点中 41 个直接赋值未见读取、1 个仍为上述合流。另 20 个旧键不在普通写点中，不据此推断新版不存在。

[62 项逐键复核](jar_v3_rc8_store_reviews.json)记录两版方法、赋值、覆盖或退出路径、竞争位置、建议处置和译审条件。按 RC9 离线台账分为 42 个普通点、10 个待定位点、10 个覆盖或未使用点。该分类描述现有清单，不是对写入或归档的批准。复核时尤其要区分三种情况：

- API `000481` 的第二组赋值与实际替换 `$otherShipOrFleet` 所取的槽不同。`005663` 的默认文案被覆盖，两个同文显示分支仍须分别保留。
- 混淆包 `003753` 的空目标路径跳过 `setText`，有目标时初值被 `TARGET: %s` 覆盖。译出初值不代表目标标签已译。
- 混淆包 `004593–004597` 的详情方法中，五个舰级名在 RC8 槽 33 和 RC9 对应候选槽 32 均未见读取。RC9 的 `prototype.Utils` 却在字节偏移 68、75、82、89、96 独立加载英文并用于标签。交易界面的 `002202–002206` 不覆盖这里。须另查普通舰船与空间站的显示路径，不能将这五个旧键直接重绑到工具方法。

**双版审查任务包。** [任务包生成器](../../para_tranz/temporary_scripts/rc8_cutover/review_packets.py)将 386 个待查键按 RC8 中间类、方法和描述符分成 102 组，便于按方法复核分支。`review.methods` 索引指向 `review.entries`。同键的 `entries`、`windows.entries`、`stores.entries` 分别提供 RC8 消费边和相邻锚点、窗口竞争位置、未见消费的局部槽证据。`sourcePhysical.instruction` 和 `physical.ldc` 是各版有效指令序号；`legacyOffset` 对应 v2 `original/` 旧包的字节偏移，不能直接查预处理包或译包。窗口并列时 `competingLoads` 包含同方法的其他同窗位置，包括未管理和异文位置，不代表同文位置全集。

| RC8 范围 | 方法 | 待查键 | RC9 普通点：已写 / 留原文 | 待定位 | 覆盖或未用 | 专用补丁 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| API | 50 | 181 | 153 / 10 | 13 | 5 | 0 |
| 混淆包 | 52 | 205 | 169 / 8 | 20 | 6 | 2 |

以独立留存的 Windows RC9 `post-display` 离线快照为观察对象，按原 `sealed.json` 核对所用文件，不重签。先将 12,518 个旧键与新增键分账，对照仓库稳定表和绑定重建全部 11,618 个普通点，核对位置、原文、写入与拦截分区、联审组完整性及 Tiny 反查。旧台账中的草稿不能覆盖现表，任务内 API `002265/002267/002269` 以 `ledgerDraftDiffers` 提醒差异。再从 `reviewed` 实包逐点检查 340 个普通点的读值和消费边，其中 18 个拦截点按原文检查，15 个点列有联审成员。其余 46 键仅附处置依据，不能从缺少普通绑定推断新版不存在。`possible_control` 标出 23 个目标，只是审查线索，跨方法传递的内部 ID 等仍需追踪。所有任务都保留 `crossVersion=unassessed`、`inherit=false`、`authorizeWrite=false`；实读到译文不表示译文或用途已获批准。

[149 个消费合流键](jar_v3_rc8_flow_reviews.json)包含 API 95 个、混淆包 54 个。RC9 的 138 个普通点中 133 个实读译文、5 个按拦截原因保留英文；另有 9 个待定位和 2 个专用补丁点。合流只说明多个输入可能到达同一消费者。逐项复核须检查条件、覆盖顺序和参数位置：

- `RaidIntel` 的地面预测中，启用地面比较且摘要仍为空时，`004238` 在偏移 320 使用参数 7 预测结果不定，`004241` 在偏移 359 使用参数 6 预测成功。偏移 272 是弱势击退预测。三处均从 `The ` 起句，不能按原文或共同的 `addPara` 匹配。
- `005469/005471/005473` 的容量提示因花括号留原文，切勿与酒吧事件中已去括号的另一组混用；`007087/007088` 的旧译遗漏 `%s`，还混同了永久损坏与战斗中故障。`003692/003693` 的饱和轰炸提示漏掉灾难性破坏，句子与高亮须联审。
- 混淆包 `002169–002172` 生成交易行 ID，分别是卖、买、买、卖。前两处属于合流组，后两处属于窗口冲突组。[交易行探针](../../jar_pre_processing/src/test/resources/v3/VerifyTradeRowIds.java)从实包读取四处前缀，在内存中执行 `J.addOrUpdateItem` 的实际查找、比较和插入片段，替换行构造与容器，止于界面更新前。RC8 英文、影子和 RC9 `reviewed` 均能在同方向复用同一行；只改一路会分裂行，强制买卖同名会合并。未验证拖放、撤销、清空或第三方依赖，四点须成组审核，不单改一个前缀。

[175 个窗口冲突键](jar_v3_rc8_window_reviews.json)包含 API 68 个、混淆包 107 个。RC9 的 160 个普通点中 147 个实读译文、13 个被拦截；另有 14 个待定位和 1 个覆盖或未使用点。三份建议合计覆盖 386 个待查键，各键只归一组。建议尚待人工审核，不计入同版唯一点或跨版获批数。

- API `004593` 在拾荒者分支设置巡逻文本 `observing`。同窗有效序号 560 是海盗巡逻的 `loitering`，相邻同文 `004594` 设置旅行文本。混淆包 `002513` 恰好相反：同窗的撤退提示指向地图顶端，另一个窗口里的同文提示才同指底端，仍须按战役状态区分。
- 混淆包 `001515–001533` 按经济事件枚举配对前后缀。贸易与走私指上月，生产与消耗指每月，库存不带周期。RC9 所查图标路径在数量小于经济单位的四分之一时跳过，悬停近似值却按五分之一取整。经济单位为 100 时，数量 25 可显示为约 20。`NON_CONSUMING` 在所查商品详情创建路径条件恒假，其他入口及贸易结算边界待查。
- 混淆包 `004720–004723/004731/004733/004735` 的七个逗号按效果来源和百科模式分别核对，RC9 候选点仍为英文，不按序号差补绑。`004767/004768` 的严重度文字拼接后只存局部变量，未见显示；已归窗口冲突，不重复计入未追到消费组。

**同版候选复核。** 默认任务只含上述 386 键。加 `--review-candidates` 后，另取 1,686 个 RC8 候选，先按 RC8 消费标志区分 18 个控制和 58 个日志候选，再按 RC9 处置分出 52 个待定位点和 36 个其他特殊处置，再从普通点分出 92 个拦截项、171 个位置或原文变化项、29 个联审项和 73 个组外草稿变化项，余下 1,157 个候选。合计 2,072 键、425 个方法（API 898 键、215 个方法；混淆包 1,174 键、210 个方法）。RC9 普通点中 1,789 个读回译文、110 个读回拦截后的原文，另 173 个只有处置依据。`sharedOperandWith` 仅统计本轮抽取的共用操作数；扩大范围时原任务有 30 个键补充了共用关系，不能据此推断字节码变化。两次重放应使用相同范围。

[18 个控制候选](jar_v3_rc8_candidate_control_reviews.json)中，RC9 有 13 个普通点、4 个待定位、1 个内部控制点。十一组建议合计 915 键，不产生生产绑定：

- API `000564/000565` 的船员和陆战队损失相互独立。RC8 英文、影子的零值生产与比较分别同为 `no`、`0`，会清空相应高亮槽。RC9 `reviewed` 返回 `0` 却比较 `no`，传入高亮数组的仍是 `0`。两处保留待定位，需与生产端联审。`003670/003672` 还依赖星云和星系后缀的空格及去除顺序；`005110/005112` 所在方法将三个冠词判断都译为单空格，遇英文物品名时不能去掉冠词。`DeadDropMission` 确实传入任务物品名，但译包自带的中文物品名与旧存档输入须分开验证。
- [API 控制探针](../../jar_pre_processing/src/test/resources/v3/VerifyApiControlStrings.java)在内存中提取三个实际方法和两次伤亡比较到高亮数组的指令片段。三包各验 12 个名称输入和 4 对伤亡数字，错配模式均拒绝。没有执行完整战斗或绘制，不能据此断言损失数值变化或零字符在 `10` 中误亮。
- 混淆包 `002052/002053` 在覆盖值非空引用时按前缀设置互斥选项，译包的空前缀会匹配任何字符串。`002419/002428/002431` 的 `common` 控制是否添加设计类型段，须分清舰船插件、武器和战机变体取厂商的路径。`003571–003577` 的页签判等与选择参数一致，但三包中仅证实改装页的实际注册值；标题界面的控制和游戏设置调用不能证明其余六页已注册。保留动态注册、运行时按键及确认保存的复核条件。

**[52 个待定位候选](jar_v3_rc8_candidate_pending_reviews.json)。** 这组只含同版候选扣除控制与日志后仍为 `pending_locations` 的键（API 29、混淆包 23），并非全部待定位点。结合两版分支逐键选出待复核位置，再独立从 v2 原包、RC8 预处理和影子、RC9 原版和 `reviewed` 回读。52 个位置在后两包均为原文，消费终点的调用、参数与合流标志相同，但两包间有 5 个字节偏移、4 个有效指令序号发生变化。32 个可由 RC9 Tiny 反查到相同方法；另 20 个缺该方法对应，不能据位置核对补齐映射。

传入 `--notes candidate_pending` 才会重放提议的 `observed9.physical`（`reviewed` 物理类、方法、描述符、有效序号）。仅取这四项作为输入，按封存的 Jar、Tiny 与目录拒绝已知方法冲突、批内重用、占用普通点、原文不符或缺消费终点。实测结果单列于 `review.observations`，复核时比对 `tinyMethod` 和 `terminals`。`target` 仍为空，不生成普通回执。RC9 游戏原版的偏移是独立核对记录，不由这条命令复现。即使提议位置和消费证据一起改动，语义仍须独立复核，使用既有 `--reference` 才能锁定整份报告。

- API `000549` 两版均属撤退成员列表，预处理偏移 442 对应 RC9 原版 636；普通部署循环 327 对应 462，属于 `000547`。两个旧键在 RC9 共用常量池项，不是一个键拆成两个。仅把撤退候选换为部署位置会触发消费终点漂移；另测错位一条指令、占用普通点和重复占位，全部拒绝。
- API `006938` 在 `reviewed` 偏移 294 仍为英文，305 另传 `click on empty space`。需要合审正文和新增高亮参数。混淆包 `000170/000171` 与 `004673–004676` 是 `replace` 或 `replaceFirst` 的匹配输入，原先的控制标签没有覆盖这类用途，不能按可见文本处理。
- 混淆包 `002414/002429/002432` 区分舰体、武器和战机的价格说明。RC9 增加舰体价格乘数，武器处的 `no_sell` 结果被丢弃；字面对应不能证明计算或显示条件不变。`003317/003322` 修复确认在费用等于余额时仍允许修复。`004730/004732/004734` 普通标签在图鉴模式下会被另一组标签覆盖，须分别定位。

**[36 个特殊处置](jar_v3_rc8_candidate_special_reviews.json)。** API 23 键、混淆包 13 键。13 个显示专补、7 个诊断、7 个旧档相关点、4 个隐藏表头、2 个覆盖或未用点、2 个旧用途退出点、1 个句段合并点都不生成普通目标。显示专补须另查实际显示端，不得直接翻译控制字段。

- API `000520` 的月报节点从全体船员改为在役船员，后备工资另列，旧月报仍有历史名称。`003089/003090/003093/003094` 分属两张表，表头透明度为零，列名还参与构造列 ID；相邻可见标题和空表提示另审。
- API `002776` 与 `002777` 合流，后者承接新句尾。`004813/004816` 再次判断同一阶段时，前一次命中已返回。`006139` 原航速上限 10% 与新战机承伤减免上限 40% 使用近似提示结构，须另查新文本，不继承旧键。混淆包中仅见旧档类族内部引用的结论不覆盖反射或第三方调用。

**[92 个普通拦截项](jar_v3_rc8_candidate_held_reviews.json)。** API 68 键、混淆包 24 键，78 个译文控制标记、3 个原文控制标记、11 个原文百分号序列。`reviewed` 全部读回英文。独立复查 RC9 游戏原版时，20 个字节偏移与 `reviewed` 不同，其中混淆包 `001486/001488/001489/001494` 的有效序号后移 3 条；按各自出口条件核对后，消费边起点、使用点和转发位置同步平移，其余 88 键的消费边不变。这里的原版比对不属于 `--notes` 自动校验。

- API `000427` 的人物全名与势力名高亮实参不一致。`005048/005050` 的四参入口改为向五参重载传空颜色，两处逗号分属超空间和星系分支。`004054/004057` 须连读模拟器更新的单复数后缀，避免重复“势力”或把装配方案按艘计数。
- 混淆包 `001837` 在 `cancelUpgrade` 后退款，不能与两个 `removeIndustry` 的同文点交换。`001694/001702/001703` 被固定局部值跳过，`002293/002294` 的修正值在判空前被置空，均待可达性复核。`004027/004036/004038` 教程正文仍为英文，高亮实参已为中文。须按实际消费者联审格式、分支和高亮，不统一删除花括号或放宽百分号校验。

**[171 个位置或原文变化项](jar_v3_rc8_candidate_drift_reviews.json)。** API 53 键、混淆包 118 键。按中间类、方法、描述符、有效序号与原文比对，不按物理混淆名、字节偏移或草稿分组。155 项仅序号变化，8 项同时换方法、描述符和序号，4 项换描述符和序号，3 项改原文和序号，1 项只改原文。草稿变化和涉及联审组各有 36 项，范围有交集。证据只支持逐项复核，不据此批准迁移。

- API `002777` 承接 `002776` 合并后的句尾。`004806` 的首次 `GO_TO_LOCATION` 已改写，唯一保留旧原文的是后置不可达分支 `004813`。`006271` 相邻的精度与伤害提示之间新增导弹生命值，不能套用统一序号差。混淆包 `001136` 新增禁用自动存档，旧译还漏掉读档限制；`003093` 指把已有技能升为精英级。
- 独立核对 RC9 原版与 `reviewed` 时，149 项的有效序号、原文和消费边一致。对其余 22 项，枚举同方法同文加载并平移消费边，17 项唯一匹配，5 项仍各有两个解。混淆包 `002221/002222` 与 `002224/002225` 分属修正后每秒战备损失大于零和不大于零两条路径，分别显示非战机战备消耗与部署点。`002262` 取局部槽 17 指定列的第 7 行，同一取值调用还出现在固定列 1 的第 6 行。五项只能结合分支和行列区分，不以位置或消费边相同作身份证明。
- `BlackMarketPlugin.getTooltipAppendix` 离屏探针保留实际分支、阈值比较和拼接，用测试值替代外部状态及计算结果。对 0.05、0.1、0.2、0.3、0.5 各测本值和相邻两个浮点值，交叉 128 种开关、自由港、应答器、潜入、核心和费率组合。RC8 预处理、影子、RC9 原版与 `reviewed` 各 1,920 例通过。RC9 试译包的两种贿赂前缀仍为英文，后面接中文嫌疑等级；静态核对高亮参数为整串。没有验证实际数值来源或画面。上述原版比对和离屏探针不由 `--notes` 执行。

**[29 个联审项](jar_v3_rc8_candidate_group_reviews.json)。** API 9 键、混淆包 20 键，先按组归类，其中 12 键的草稿也有变化。19 组共 49 个成员，另 20 键中 API `000087/000089` 已属窗口冲突任务，其余 18 键（API 12、混淆包 6）在任务外。只对这 18 键单独探测封存 `reviewed` 的实际译文，在 `review.groupCompanions` 保存坐标和文本，避免改变原任务的 `sharedOperandWith`。每条建议用 `companions9` 锁定所有同组其他成员的 RC9 坐标、原文和草稿。成员缺失、移位或换译均拒绝；补读不计作新增审核。

API 跃迁提示 `000755` 对应燃料足够；不足时，`000758` 判断燃料转整数后为零（含 0.9），`000761` 对应转整数后非零。混淆包 `004844/004845` 取玩家分支的槽 7，v2 偏移 676/715 对应 `patched` 的 673/712。组内各点须联审，不能只凭片段相同或旧偏移继承。

**[73 个组外草稿变化项](jar_v3_rc8_candidate_draft_reviews.json)。** API 44 键、混淆包 29 键。方法身份、有效序号和原文均相同仍需译审。例如 API `000938/000939` 漏译“最多”；`003197/003198` 涉及稳定度 1 和流通性 0.1，当前先命中双项分支，单项分支不可达。混淆包 `004496–004498` 的数值是超额容量产生的每日补给成本；`004510/004511` 漏掉舰队平均的限定，恢复分支也包含零值。

**[1,157 个剩余普通点的风险筛查](../../para_tranz/temporary_scripts/rc8_cutover/candidate_risk.py)。** 在同一次完整重放中，另给 Windows RC9 原版核心和隔离重建目录。以封存写入为上限，核对候选撤回清单、全部字符串加载及其指令窗口，按物理方法、描述符和有效指令序号核实原版原文、候选读值与消费边。检查原版同方法同文的所有位置，含未受管点。295 个键有同文竞争，除自身外按键合计 501 个位置，不作跨键去重。所有选中点和竞争点均通过两包消费边核对。此检查限定在现有构建和被扫描的方法；不能证明原版来源、其他类的非字符串逻辑或第三方行为。

- 仅将无竞争、无共用操作数、无格式或用途标记、两版完整消费边相同且直接传给列明的正文或标题接口第一参数的项纳入抽样。按 Jar 取向下取整的 10%，依用途和方法轮转，同层按完整键排序。API 485 项中 29 项入池，取 2 项；混淆包 672 项中 12 项入池，取 1 项。其余 1,116 项按 `risks` 保留升级原因，含 162 个数组写入、82 个返回、62 个字段使用及 409 个消费者符号或路径差异（包括正常混淆改名）。标签可重叠，不能把这个总数当成已发现的缺陷数，也不把抽查结论推广到这些项。
- API `000124` 是军官失去技能列表前的正文，`000215` 是气态巨行星筛选标题。两版实包分别在有效序号 21 加载，传给 23 的 `addPara` 和 22 的 `addTitle`，未发现错位。混淆包 `000450` 虽准确落在舰队规模说明，却漏译“更多小舰或更少大舰”的取舍。升级同方法全部 12 个入池项后，另有 `000455` 漏掉大型舰为主并把小型护航舰限定为护卫舰，`000464/000470/000476` 将“占主导”强化为近乎排他，`000482` 夸大训练程度。六项均需译审；同方法另 20 个竞争项不据此放行。
- 6 个 `String.contains` 实参是控制用途，不能因消费边未变而继承。API `001020–001022` 属于激流强度的未知类型回退，`005857/005859/005861` 属于线索星体颜色解析。与对应方法内其他操作数及星体名称联验，见下方控制复核。候选回读的 `withdrawn` 列出整包撤回项，`quarantine` 标示本范围的交集；两者均不改变原审核状态或授予写入许可。

可选的 [离线复核校验](../../para_tranz/temporary_scripts/rc8_cutover/review_notes.py)由调用方指定完整范围。`context.rc8` 和存在普通绑定时的 `rc9` 依次记录中间类、方法、描述符、有效指令序号、原文、草稿。同版候选另锁定 `candidateWindow`。同版候选、窗口冲突键和消费合流键另附左右锚点和两版可用的消费终点 `[有效序号, 操作数位置, 消费者, 是否合流]`。窗口冲突键还须逐项匹配 `competingLoads`，即使数量不变也拒绝替换或重排。`oldOffset` 取自 `legacyOffset`。四包抽取中，386 个旧包加载点有 98 个与 RC8 `patched` 字节偏移不同，后者另有 85 个与影子包不同。例如混淆包 `004925` 的 v2 原包、预处理包、影子包和 RC9 `reviewed` 分别为 378、375、380、380。文字证据中的 `javap` 偏移须按具体构建读取，跨包对照以结构化坐标和实际分支为准。校验器将上下文、处置、拦截、联审和局部槽与重放逐项比对，拒绝漏项、跨包、重绑、重复证据对和额外字段。它仅将六个文字字段输出到 `advisoryNotes`，不改变任务或候选数，不判定文字结论真伪。日常构建不读取这些建议。

**名称控制项的双版反例。** 以下 12 个 API 键均有同窗竞争项。对照 RC8 预处理英文、RC8 旧译影子与 RC9 `reviewed`，分别追踪业务分支和调用方，再用真实方法离屏验证。下列结论只用于审核，不能接入普通写入。探针通过表示复现了指定快照的行为，包括已知不一致。

| 键与业务用途 | 实测证据 | 拟处置与待审条件 |
| --- | --- | --- |
| `004969/004970` Hyder、`004971/004972` Caden | `TheUsurpers.callAction` 中 RC8 有效指令 342/370、398/426 各是设置/清除舰队重要性的名称比较。RC8 英文生成与查找均为英文，影子均为中文；RC9 `001854/001853` 生成中文，四处查找仍为英文。 | 四键保留 `pending_locations`，与两个生成点联审。修复须兼顾英文旧存档和中文新舰队，并测试改名、同名、阶段切换与清理；不据此改动人名或任务情报。 |
| `005259/005260` 生成名屏蔽词 | `MarkovNames.blocked` 的 `him`、`his` 都译成“他”，集合从 42 项缩至 41 项。两份译包的 `sanityCheck` 均放行 `him`、`His`、`him-the`，英文包拒绝。`him star` 与 `Jahim` 在三包均放行。 | 建议两处按控制值保留英文，复核独立词与混合词；不改其他姓名或全局过滤规则。 |
| `005261–005264` 生成名样本 | `createNames()` 第 105、106、112、732 项（从零计）为 Ring System、Accretion Disk、Asteroid Belt、Abandon。二阶单样本训练总权重从 12/0/0/8 变为 4/4/5/3，中文绕过了 `disk`、`asteroid` 的整词排除。 | 建议保留原样本。`main` 使用此列表，正常 `loadIfNeeded` 则按 `NameGenData` 配置训练。三包在设置替身下均只取一次配置并生成 Abandon。不能由单样本差异推断实际星区生成受影响。 |
| `005858/005860` 星体颜色提取 | `BreadcrumbSpecial.getStarColorName` 的 `replace` 分别与 `005857/005859` 的 `contains` 配套。用仓库 `planets.json` 的 11 对 `star_*` 名称调用真实方法，英文包匹配全部英文样本，两个译包均不匹配这 11 对中的任何名称。`红 巨星` 可返回 `红`，`红巨星` 返回 `null`。 | 需将 `005855–005862` 四对操作数与实际配置联审。只改替换端会与检测端失配；去空格还可能将超巨星误分为巨星。RC9 原版配原数据可从 11 个星体名称提取颜色，中文试译配候选配置为 0/11，仅恢复八个英文操作数仍为 0/11。隔离试验将 `005855–005869` 的颜色、类型判断及返回值与 11 个配置名称一起保留英文，11 组真实方法的颜色、类型与计数、混合计数、跳过星云及双星的结果均与原版一致。但合成场景显示“拥有a blue主星”，须单独处理显示；未验证实际装载顺序或模组覆盖。 |

[舰队探针](../../jar_pre_processing/src/test/resources/v3/VerifyUsurpersFleetNames.java)检查两处 `spawnFleet` 传给 `triggerFleetSetName` 的常量及其后续建舰调用，以接口替身运行真实 `callAction` 和 `Misc`，每包 48 个场景，含已有/无标记、错误人物、无关名及生成名。名称不匹配时仍返回 `true`，但没有设置或清除 `$missionImportant_$sdtu_ref`，不能只检查返回值。没有启动完整游戏或读取存档。[名称探针](../../jar_pre_processing/src/test/resources/v3/VerifyNameOperands.java)使用真实 API 接口、过滤器与颜色提取方法，配置输入为仓库样本，不等于 RC9 部署结果。两项探针在三包上切换到错误模式均被拒绝。

**[58 个诊断日志候选](jar_v3_rc8_candidate_log_reviews.json)。** 按 `CampaignGameManager` 的异常表、清理动作和退出方式区分同文分支。独立读取 RC8 `patched`、影子、RC9 原版及 `reviewed` 共 232 个加载点，每处均只有一条直接到 `Logger.info(Object)` 的消息边。阶段号不能证明对应操作成功，例如线程为空会跳过整段，`join` 中断或 `makeCurrent` 抛错会跳过各自的成功日志。

- `method_000188` 保存方法中 `000907–000912` 是保存阶段 10 至 15。另四组 `Loading stage … (exception)` 分别位于特定异常返回、一般异常返回、兜底重抛和正常保存收尾。`000941–000947` 可由 `Finished saving` 后的正常跳转进入，不宜按字面归为载入失败。34 处在影子包为中文，RC9 [诊断保留台账](jar_v3_closed_without_ordinary.tsv)列的是原版有效序号；`reviewed` 在这些位置的序号和偏移各大 1，逐处核实仍为英文。例如 `000907` 是原版 @506（偏移 1258）与 `reviewed` @507（偏移 1259），不可用原版序号直接读译包。
- `method_000192` 载入方法的 `000969–000976`、`000979–000986`、`000989–000996` 分别对应捕获异常后清理、兜底重抛前清理和正常收尾。三组均报告阶段 12 至 19。24 处在影子与 `reviewed` 均为中文，RC9 台账仍列为普通点。是否为方便对照原版统一保留英文，交人工决定。未运行存读档，不以日志用途推定可以归档。

**结构唯一不能证明用途或授权写入**。混淆包 `000007/000008` 的 `Hidden `（含尾空格）分别参与拼接和 `replaceFirst`，相邻 `000006` 的 `Hidden` 是 `startsWith` 比较输入，三者都能唯一定位。此样本没有验证跨版身份，不能替代控制用途审计、联审组或专用写入器。

### v2 与临时 v3 键的离线追加和恢复（M2）

[演练入口](../../para_tranz/temporary_scripts/rc8_cutover/rehearse.py)只读上述影子目录、两份 `legacy_audit` 报告和同一批 v2 快照。请使用仓库外的独占临时目录，报告源目录与结果目录分开；下例沿用上文的 `$shadow` 和 `$out`。所有输入在运行期间保持不变。

```powershell
$env:TEMP = $env:TMP = (New-Item -ItemType Directory -Path (Join-Path 'F:/temp/Starsector-Localization-CN' ([guid]::NewGuid().ToString('N')))).FullName
# 可选实包回读：JDK 17，使用项目已下载的 ASM 依赖，编译输出只放本次临时目录。
$asm = 'asm','asm-tree','asm-analysis','asm-commons' | ForEach-Object { "$HOME/.m2/repository/org/ow2/asm/$_/9.7.1/$_-9.7.1.jar" }
$src = 'jar_pre_processing/src'
$classes = Join-Path $env:TEMP 'classes'
javac -encoding UTF-8 --release 17 -cp ($asm -join ';') -d $classes `
    "$src/main/java/org/fossic/starsector/preprocessing/LiteralUseEvidence.java" `
    "$src/main/java/org/fossic/starsector/preprocessing/EnumSiteWitness.java" `
    "$src/main/java/org/fossic/starsector/preprocessing/ArgumentWitness.java" `
    "$src/main/java/org/fossic/starsector/preprocessing/TokenBranchWitness.java" `
    "$src/main/java/org/fossic/starsector/preprocessing/StaticOptionWitness.java" `
    "$src/main/java/org/fossic/starsector/preprocessing/StageEnumNames.java" `
    "$src/main/java/org/fossic/starsector/preprocessing/EventStageWitness.java" `
    "$src/main/java/org/fossic/starsector/preprocessing/TutorialSwitchTable.java" `
    "$src/main/java/org/fossic/starsector/preprocessing/TutorialStageWitness.java" `
    "$src/main/java/org/fossic/starsector/preprocessing/StageBranchWitness.java" `
    "$src/main/java/org/fossic/starsector/preprocessing/PatrolActionWitness.java" `
    "$src/main/java/org/fossic/starsector/preprocessing/VipPoolWitness.java" `
    "$src/main/java/org/fossic/starsector/preprocessing/SimulatorTextWitness.java" `
    "$src/main/java/org/fossic/starsector/preprocessing/AcademyDepartmentWitness.java" `
    "$src/main/java/org/fossic/starsector/preprocessing/BasePostfixWitness.java" `
    "$src/main/java/org/fossic/starsector/preprocessing/SlipsurgeTableWitness.java" `
    "$src/main/java/org/fossic/starsector/preprocessing/MonthlyReportWitness.java" `
    "$src/main/java/org/fossic/starsector/preprocessing/AbilityCostWitness.java" `
    "$src/main/java/org/fossic/starsector/preprocessing/DeliveryTextWitness.java" `
    "$src/test/resources/v3/VerifyAbilityCost.java" `
    "$src/main/java/org/fossic/starsector/preprocessing/TargetSiteEvidence.java" `
    "$src/test/resources/v3/VerifyPatrolActions.java" `
    "$src/test/resources/v3/VerifyVipPools.java" `
    "$src/test/resources/v3/VerifySimDescriptions.java" `
    "$src/test/java/org/fossic/starsector/preprocessing/VerifyRc8BulkShadow.java" `
    "$src/test/java/org/fossic/starsector/preprocessing/ScanRc8Windows.java" `
    "$src/test/java/org/fossic/starsector/preprocessing/TraceRc8Stores.java" `
    "$src/test/java/org/fossic/starsector/preprocessing/AuditRc8FormatUses.java" `
    "$src/test/java/org/fossic/starsector/preprocessing/Rc8TooltipArguments.java" `
    "$src/test/java/org/fossic/starsector/preprocessing/Rc8HighlightProbe.java" `
    "$src/test/java/org/fossic/starsector/preprocessing/Rc8WrapRecovery.java" `
    "$src/test/java/org/fossic/starsector/preprocessing/Rc8PercentPrefix.java"
if ($LASTEXITCODE) { throw '探针编译失败' }
$env:RC8_PROBE_CLASSPATH = (@($classes) + $asm) -join ';'
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc8_cutover.rehearse `
    --shadow $shadow --snapshot para_tranz/output `
    --api-report "$out/starfarer.api.report.json" --obf-report "$out/starfarer_obf.report.json" `
    --probe-classpath $env:RC8_PROBE_CLASSPATH --output (Join-Path $env:TEMP 'audit')

# 可选：生成上述两包候选，再只用两个映射对和英文补丁后底包重扫。
$module = 'para_tranz.temporary_scripts.rc8_cutover.site_pairs'
$argsBase = @('--patched', "$baselineWork/patched", '--probe-classpath', $env:RC8_PROBE_CLASSPATH)
uv run --project para_tranz --locked python -X utf8 -m $module @argsBase `
    --shadow $shadow --api-report "$out/starfarer.api.report.json" --obf-report "$out/starfarer_obf.report.json" `
    --output "$env:TEMP/pilot" &&
uv run --project para_tranz --locked python -X utf8 -m $module @argsBase `
    --pairs "$env:TEMP/pilot/mappings/0.98a-RC8/windows" --output "$env:TEMP/rescan"

# 同版独立报告，复验要求逐字节一致；每次指定新的输出目录。
$bulk = 'para_tranz.temporary_scripts.rc8_cutover.site_bulk'
$inputs = $argsBase + @('--pairs', "$env:TEMP/pilot/mappings/0.98a-RC8/windows", '--shadow', $shadow,
    '--api-report', "$out/starfarer.api.report.json", '--obf-report', "$out/starfarer_obf.report.json")
uv run --project para_tranz --locked python -X utf8 -m $bulk @inputs --output "$env:TEMP/bulk" &&
uv run --project para_tranz --locked python -X utf8 -m $bulk @inputs `
    --reference "$env:TEMP/bulk/report.json" --output "$env:TEMP/bulk-recheck"
# 窗口与局部槽可分别开启。复验时两次须使用相同开关。
uv run --project para_tranz --locked python -X utf8 -m $bulk @inputs `
    --window-evidence --store-evidence --output "$env:TEMP/bulk-windows"
# $formal 为既有离线包的 formal 目录，上一级有原 sealed.json。输出须为独立新目录。
$review = @('--window-evidence', '--store-evidence', '--review-formal', $formal)
# 可分别省略 --notes；全部省略则只生成任务包。
$review += @('--notes', 'no_consumer_review', 'docs/paratranz/jar_v3_rc8_store_reviews.json')
$review += @('--notes', 'flow_review', 'docs/paratranz/jar_v3_rc8_flow_reviews.json')
$review += @('--notes', 'window_tie', 'docs/paratranz/jar_v3_rc8_window_reviews.json')
# 可选扩展；省略以下八行则只审查 386 个疑难键。
$review += @('--review-candidates', '--notes', 'candidate_control', 'docs/paratranz/jar_v3_rc8_candidate_control_reviews.json')
$review += @('--notes', 'candidate_log', 'docs/paratranz/jar_v3_rc8_candidate_log_reviews.json')
$review += @('--notes', 'candidate_pending', 'docs/paratranz/jar_v3_rc8_candidate_pending_reviews.json')
$review += @('--notes', 'candidate_special', 'docs/paratranz/jar_v3_rc8_candidate_special_reviews.json')
$review += @('--notes', 'candidate_held', 'docs/paratranz/jar_v3_rc8_candidate_held_reviews.json')
$review += @('--notes', 'candidate_drift', 'docs/paratranz/jar_v3_rc8_candidate_drift_reviews.json')
$review += @('--notes', 'candidate_group', 'docs/paratranz/jar_v3_rc8_candidate_group_reviews.json')
$review += @('--notes', 'candidate_draft', 'docs/paratranz/jar_v3_rc8_candidate_draft_reviews.json')
# 可选风险复核（需上述 --review-candidates）：$riskStock 是 RC9 原版核心，
# $riskCandidate 含 reviewed/ 四包和 writes/ 实际写入清单。两次重放须使用同一组输入。
# $review += @('--risk-stock', $riskStock, '--risk-candidate', $riskCandidate)
uv run --project para_tranz --locked python -X utf8 -m $bulk @inputs @review `
    --output "$env:TEMP/review" &&
uv run --project para_tranz --locked python -X utf8 -m $bulk @inputs @review `
    --reference "$env:TEMP/review/report.json" --output "$env:TEMP/review-recheck"

# $classes 是本次临时编译目录，$cp 含 ASM、asm-tree、asm-commons。
javac -encoding UTF-8 --release 17 -cp $cp -d $classes jar_pre_processing/src/test/resources/v3/VerifyTradeRowIds.java
java '-Dfile.encoding=UTF-8' -Xverify:all -cp "$classes;$cp" VerifyTradeRowIds "$patched/starfarer_obf.jar" rc8 en
java '-Dfile.encoding=UTF-8' -Xverify:all -cp "$classes;$cp" VerifyTradeRowIds "$shadow/result/starfarer_obf.jar" rc8 zh
java '-Dfile.encoding=UTF-8' -Xverify:all -cp "$classes;$cp" VerifyTradeRowIds "$formal/reviewed/starfarer_obf.jar" rc9 zh

javac -encoding UTF-8 --release 17 -cp $cp -d $classes jar_pre_processing/src/test/resources/v3/VerifyApiControlStrings.java
java '-Dfile.encoding=UTF-8' -Xverify:all -cp "$classes;$cp" VerifyApiControlStrings "$patched/starfarer.api.jar" en
java '-Dfile.encoding=UTF-8' -Xverify:all -cp "$classes;$cp" VerifyApiControlStrings "$shadow/result/starfarer.api.jar" shadow
java '-Dfile.encoding=UTF-8' -Xverify:all -cp "$classes;$cp" VerifyApiControlStrings "$formal/reviewed/starfarer.api.jar" reviewed

# 可选控制项复验。$deps 只含外部依赖，不含游戏四 Jar；每个模式用新 JVM 隔离静态状态。
$probes = "$src/test/resources/v3"
javac -encoding UTF-8 --release 17 -cp "$env:RC8_PROBE_CLASSPATH;$baselineWork/patched/*;$deps" `
    -d $classes "$probes/VerifyUsurpersFleetNames.java" "$probes/VerifyNameOperands.java"
if ($LASTEXITCODE) { throw '名称探针编译失败' }
foreach ($case in @(@("$baselineWork/patched",'en-en','en'), @("$shadow/result",'zh-zh','zh'), @("$formal/reviewed",'zh-en','zh'))) {
    $dir, $fleetMode, $nameMode = $case
    $cp = "$dir/*;$deps;$env:RC8_PROBE_CLASSPATH"
    java "-Dfile.encoding=UTF-8" -Xverify:all -cp $cp VerifyUsurpersFleetNames "$dir/starfarer.api.jar" $fleetMode
    if ($LASTEXITCODE) { throw '舰队查找与预期不同' }
    java "-Dfile.encoding=UTF-8" -Xverify:all -cp $cp VerifyNameOperands "$dir/starfarer.api.jar" $nameMode `
        original/data/config/planets.json localization/data/config/planets.json
    if ($LASTEXITCODE) { throw '名称控制项与预期不同' }
}
```

[巡逻探针](../../jar_pre_processing/src/test/resources/v3/VerifyPatrolActions.java)在内存中分别执行英文和影子包的原方法，用接口替身提供任务及目标。每包 40 例，覆盖自定义实体默认名替换、标签顺序、两类舰队的市场文案、空值和未知状态。超空间目标在 `b` 返回概括文案，在 `d` 仍拼入目标名；`d` 本身保持原值。将第二个输入换成英文包时，首例即拒绝。未运行实际舰队调度或界面绘制。

[送客任务探针](../../jar_pre_processing/src/test/resources/v3/VerifyVipPools.java)分别执行两包的静态初始化和 `pickSubject`、`pickEvent`，用记录型选择器核对公共池先入、阵营池后入的逐槽内容、权重和返回值。五个已配置阵营和一个未知阵营回退共计每包 124 次选择，59 槽均非空且英、汉逐槽不同；双英文输入被拒绝。`pirates` 在数据表中但不在 `ALLOWED_FACTIONS`，直接调用选择方法不能证明正常任务会抽到该阵营。未检验随机分布或实机显示。

[模拟器性格探针](../../jar_pre_processing/src/test/resources/v3/VerifySimDescriptions.java)提取两包的五组 `replaceAll` 操作数和调用指令，用仓库英、汉 `personalities.csv` 样本分别执行，核对单次、重复和无匹配输入。双英文包或互换 CSV 均被拒绝。影子包依赖精确短语“这名军官”，替换后会出现“这个侵略性等级将根据现场状况选择合适而均衡的战术”。这五对须与性格说明联审，检查替换能否命中及整句是否通顺。探针未执行完整菜单构造、运行时 CSV 加载或界面绘制。

[学院院系探针](../../jar_pre_processing/src/test/resources/v3/VerifyAcademyDepartments.java)隔离加载两个 API Jar，按仓库 v2 快照核对 35 对名称、注册顺序和标签。五标签子集分别带或不带未知标签，共测 2,304 组固定种子和 1,550 个受控抽取区间，双英文输入被拒绝。三个入口无匹配时均回退首项。带 `ReqMode` 的 `pick` 仅保留首个匹配项，本组输入只返回过 14 个名称；不能据此排除其余 21 个。`GABaseMission` 实际调用的 `pick(Random, String...)` 和 `pickWithAllTags` 分别收集任一或全部标签匹配的院系。`GADerelictArtifact` 的五标签任一匹配可抽到全部 35 项；`GACelestialObject` 除按 `science` 和 `weird` 同时匹配外，还可单独覆盖为 `Holoart Studies`，与注册项同译“全息艺术研究”，保留独立使用点。未验证任务生成及界面显示。

[基地后缀探针](../../jar_pre_processing/src/test/resources/v3/VerifyBasePostfixes.java)保留默认构造器，仅在内存中控制两包各自 `pick()` 的 `Math.random()` 返回值。逐槽与所属类的 v2 键核对，海盗和卢德左径每包分别测 517、217 个抽样值，覆盖中点、边界两侧及接近 1 的舍入。抽样值乘总权重再转 `float`，恰等于累计权重时仍命中前一槽。双英文输入被拒绝。两池共享 12 个英文后缀，`Harbor` 分别译为“袭击港”和“庇护港”。`generateName()` 会在拼入后缀后检查长度，超过 22 个 UTF-16 代码单元则重试，最多尝试 10 次。译文长度可能改变重试行为；本探针不证明完整基地生成结果一致，也未验证实机显示。

同一探针对英文和影子混淆包分别测 777 个抽样值，核对 76 个 v2 键及两个未受管槽。双英文输入、调换混淆包、缺少光标字形均被拒绝。玩家势力命名界面初始化和随机按钮都会使用后缀；已有覆盖名优先，生成时拼接角色名片段，也可回退到 Markov 名称，最多尝试 20 次。临时输入框（220 × 28，内边距 3）逐个检查 UTF-16 代码单元，排除 NUL、`%`、`$`，还要有对应字形并给光标 `_` 留出宽度。三套 `insignia21LTaa.fnt` 均覆盖后缀、空格和光标所需的 99 个字符，不能据此保证每个完整名称都能放下。确认时 `dismiss(0)` 将去除首尾空白的名称及带冠词形式写入势力显示名覆盖字段，取消不写。`Corp` 和 `Corps` 旧译同为“公司”，语义仍需复审。未验证完整界面、输入法或存档往返。

[激流表格探针](../../jar_pre_processing/src/test/resources/v3/VerifySlipsurgeTable.java)在内存中保留两包的实际提示方法，以界面替身捕获调用。普通模式给定总宽 400，列宽为 250、150；图鉴模式为 280、220。两种宽度分别核对四行和六行，未验证实机折行。六组同文的 v2 `:0` 均无直接加载点，实际为 `:1` 对应四行、`:2` 对应六行。如 `High` 分别用于超巨星和巨星，译文相同也不能合键。修改 `Average:0` 不影响结果，缺失或改动 `:1`、`:2` 任一项或提供两份英文包均被拒绝。开关默认开启，四包中未发现其他类直接引用该字段；六行分支由探针显式切换，不能据此断言普通游戏会进入。

**强度计算单独留审。** `001018` 至 `001023` 是 `getStrengthForStellarObject` 对未知类型名称执行 `contains` 的参数，不属于提示表。[查找探针](../../jar_pre_processing/src/test/resources/v3/VerifySlipsurgeLookup.java)直接调用两包的原方法，每包 20 例。已知类型优先按 ID 取值；未知非气态、非脉冲星的 `Red giant` 在英文包为 0.6，影子包因 `giant` 译成“巨行星”回落到 0.4。`findGravityWell` 默认要求强度严格大于 `star_yellow` 的 0.4，此差异可改变候选资格。此处使用合成天体，不代表已发现受影响的原版星系。冻结前须复核名称来源与双语兼容策略，不能按表格结论放行这六个判断词。

```powershell
$patrolCp = "$env:RC8_PROBE_CLASSPATH;$baselineWork/patched/starfarer.api.jar;$shadow/game-rc8/starsector-core/*"
java '-Dfile.encoding=UTF-8' -Xverify:all -cp $patrolCp VerifyPatrolActions `
    "$baselineWork/patched/starfarer.api.jar" "$shadow/result/starfarer.api.jar"
java '-Dfile.encoding=UTF-8' -Xverify:all -cp $env:RC8_PROBE_CLASSPATH VerifyVipPools `
    "$baselineWork/patched/starfarer.api.jar" "$shadow/result/starfarer.api.jar"
java '-Dfile.encoding=UTF-8' -Xverify:all -cp $env:RC8_PROBE_CLASSPATH VerifySimDescriptions `
    "$baselineWork/patched/starfarer.api.jar" "$shadow/result/starfarer.api.jar" `
    original/data/characters/personalities.csv localization/data/characters/personalities.csv
$jsonJar = "$shadow/game-rc8/starsector-core/json.jar"
javac -encoding UTF-8 --release 17 -cp "$env:RC8_PROBE_CLASSPATH;$jsonJar" -d $classes `
    "$src/test/resources/v3/VerifyAcademyDepartments.java" "$src/test/resources/v3/VerifyBasePostfixes.java"
if ($LASTEXITCODE) { throw '院系和名称后缀探针编译失败' }
$fonts = foreach ($ref in 'master','font-simsong','font-zongyi') {
    $path = Join-Path $env:TEMP "$ref.fnt"
    git show "${ref}:localization/graphics/fonts/insignia21LTaa.fnt" | Set-Content -LiteralPath $path -Encoding utf8
    if ($LASTEXITCODE) { throw $ref }
    $path
}
java '-Dfile.encoding=UTF-8' -Xverify:all -cp "$env:RC8_PROBE_CLASSPATH;$jsonJar" VerifyBasePostfixes `
    "$baselineWork/patched/starfarer.api.jar" "$shadow/result/starfarer.api.jar" `
    "$baselineWork/patched/starfarer_obf.jar" "$shadow/result/starfarer_obf.jar" @fonts
if ($LASTEXITCODE) { throw '名称后缀探针失败' }
$core = "$shadow/game-rc8/starsector-core"
$english = "$baselineWork/patched/starfarer.api.jar"
$translated = "$shadow/result/starfarer.api.jar"
java '-Dfile.encoding=UTF-8' -Xverify:all -cp $env:RC8_PROBE_CLASSPATH VerifyAbilityCost $english $translated
if ($LASTEXITCODE) { throw '能力费用拼句核对失败' }
javac -encoding UTF-8 --release 17 -cp "$env:RC8_PROBE_CLASSPATH;$jsonJar;$english;$core/*" -d $classes `
    "$src/test/resources/v3/VerifySlipsurgeTable.java" "$src/test/resources/v3/VerifySlipsurgeLookup.java"
if ($LASTEXITCODE) { throw '激流探针编译失败' }
java '-Dfile.encoding=UTF-8' -Xverify:all -cp "$env:RC8_PROBE_CLASSPATH;$jsonJar" VerifySlipsurgeTable $english $translated
if ($LASTEXITCODE) { throw '激流表格核对失败' }
foreach ($mode in 'en','shadow') {
    $api = if ($mode -eq 'en') { $english } else { $translated }
    java '-Dfile.encoding=UTF-8' -Xverify:all -cp "$classes;$api;$core/*" VerifySlipsurgeLookup $api $mode
    if ($LASTEXITCODE) { throw "激流名称匹配核对失败：$mode" }
}
java '-Dfile.encoding=UTF-8' -Xverify:all -cp "$classes;$jsonJar" VerifyAcademyDepartments `
    "$baselineWork/patched/starfarer.api.jar" "$shadow/result/starfarer.api.jar"
```

只做静态分诊时跳过编译并省略 `--probe-classpath`，此时 `formatProbe` 为 `null`。启用时只读配套的 `$shadow/result` 两个影子 Jar，按物理类、方法、描述符和有效指令序号核对字符串 `ldc` 及其旧译，再追踪方法内的数据流。不要用原版或 RC9 Jar 替代影子 Jar。上述类路径也可让 `unittest discover -s para_tranz/temporary_scripts/rc8_cutover` 运行独立 JDK 夹具，验证中文判等、空串、提示文本的实参数组及译文不匹配时整批拒绝。

只在受信的 Windows RC8 环境中，给上述命令加 `--probe-highlights` 并换用全新输出目录，可对照 `game data/` 和 `$shadow/game-rc8/starsector-core/` 的 `fs.common_obf.jar`。后者须含预处理补丁，且同目录须有 `lwjgl.jar`、`lwjgl_util.jar` 和 `log4j-1.2.9.jar`。仅运行匹配器的独立 JDK 17 子进程使用 `-Xverify:none`，因为 `while.new` 等带点成员名无法通过标准校验。探针核对类来源、补丁标识、正负控及两端逐字符结果，任一冲突均不交付报告。这不计入开启验证的 JVM 验收。运行对应的实包单测还需设置 `$env:RC8_SHADOW = $shadow` 和 `$env:RC8_PROBE_HIGHLIGHTS = '1'`。

需要核对折行时，在 `--probe-highlights` 基础上加 `--probe-layout $env:RC8_M1_MANIFEST`。先将该环境变量设为独立输入目录中已验证的 Windows RC8 M1 `baseline-preview-only` 清单文件路径，运行三字体实包单测时也使用它。本地 Git 须有 `audit.commits` 对应的三个提交。[字体准备](../../para_tranz/temporary_scripts/rc8_cutover/fonts.py)只读这三份提交的 `localization/graphics/fonts/insignia15LTaa.fnt`，与清单逐份核对归属、内容摘要、字体名和关键字形，不切换分支。字体描述文件的临时副本随演练清理。

输出目录必须不存在。成功仅交付 `rehearsal.json`，按 Jar 列出旧新文件名、逐键去向、旧状态、空译标记及默认写入校验的首个拒绝原因。**命令成功表示对账和拒绝行为符合预期，不表示允许切换。** 报告不含可导入的词条数组，临时快照和试写清单在交付前清理。没有调用平台、生成正式 ID 或写入游戏 Jar。

| RC8 文件 | 旧键 | 临时新键 | 仅留旧历史 | 模拟保留旧状态（1 / 2 / 5） | 新键中的空译 | 默认校验拒绝行 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `starfarer.api.json` | 8,159 | 7,468 | 691 | 7,389 / 11 / 68 | 63 | 1,160 |
| `starfarer_obf.json` | 5,513 | 5,050 | 463 | 4,855 / 0 / 195 | 21 | 399 |

- **旧键均保留。** 1,154 条不追加新键：1,117 条缺旧槽加载、7 条特殊字段、10 条原译相同、3 条返航阶段 ID 和 17 条旧战役选项。两文件共 9 条隐藏旧键均未激活。严格检查旧 key、Jar、常量、同值序号、内容和状态；报告不含完整旧 context，不能证明其历史全文未变。新 context 独立核对参考版本、格式和中间名三行，只作展示。
- **追加与恢复。** 先用 v3 导出器生成含旧稿的 `stage:0` 快照，两份回导均为零写入。另在隔离副本模拟原样沿用旧状态，按原文件只追加临时键，不改旧行。序列化后逆序读回 26,190 行，核对完整字段、类型及键集，重复追加不变。恢复前拒绝缺项、冲突和后续编辑，再从观察结果按原顺序选回 13,672 行，比较规范化 JSON，不要求原文件缩进相同。两轮报告字节一致；模拟改动混淆 Jar 最后一条新键的状态后，整批恢复拒绝且无报告交付。
- **构建仍被阻断。** 原样沿用旧状态的两份完整新键快照均被 `v3_snapshot.import_snapshot` 拒绝，既有试写输出未变。逐条以默认规则统计 1,559 条首因：译文控制标记 1,310、原文控制标记 38、原文百分号形式 203、译文百分号形式 1、占位符序列不同 7。这是格式兼容性检查，不是错译总数；未应用 RC9 专属放行表，也不把其余条目视为已批准。

每个被拒绝的键在 `formatReview` 中保留一项主队列和独立证据，其他键该字段为 `null`。`formatQueues` 与首因是对同一批键的两种统计，不能相加。比如占位序列变化共 11 项，除首因 7 项外，另有 4 项先被花括号拦截。**分诊不授予写入许可，不自动去标记、补参数或继承状态。**

| 复核方向 | API | 混淆 Jar | 判断边界 |
| --- | ---: | ---: | --- |
| 单花括号包裹标准占位符 / 其他文字 | 810 / 53 | 308 / 8 | 旧版可用作高亮词界，单凭括号不能证明有高亮调用。 |
| 花括号片段 / 双花括号 | 93 / 0 | 32 / 1 | 125 个片段包括仅开 68、仅闭 51、两端残段 6；须按拼接结果核对。双括号另查解析器。 |
| 变量 / 教程标签 / 其他界面标记 | 14 / 0 / 0 | 0 / 12 / 13 | 保留变量和标签的出现顺序，另查命令语法、判等及改键。 |
| 占位序列变化 / 特殊百分号语法 | 11 / 8 | 0 / 0 | 区分跨段移位、实参损失、宽度格式以及 `%s` 紧邻英文。 |
| 显示百分号候选 / 记号变化 / 脚注变化 | 167 / 3 / 1 | 23 / 2 / 0 | 190 项仅通过显示百分号语法比对；不能据此排除格式化、日志或相邻段落风险。 |

实包回读覆盖全部 1,559 项，两轮报告字节一致，原追加、拒绝与恢复字段不变。`uses.terminals` 是方法内追踪终点，可能只是返回、存字段或诊断。653 项经过 `StringBuilder`，136 项经过 `String.format`，85 项有来源合流，14 项有多个终点，3 项进入 `String.equals`，这些计数可重叠。288 项的 `sharedOperandWith` 列出同一 Jar 的被拒绝键中，共用同方法、同消费指令及同参数位置的其他键。分支可能互斥，构造器按分配点追踪，不能还原每次读取时的内容；`builder_multiple_reads` 提醒同一实例有多个读取点。不得据此自动合并键或推定玩家可见。`unknown` 表示未找到用途边，`no_terminal` 表示未找到终点，本批均为零。

**百分号按原文写法和实际调用分开判断。** `uses.percentUse` 仅覆盖首因是原文百分号的 203 条，`formatProbe.percentUses` 按 Jar 汇总。固定数值看原文；动态后缀另查影子 Jar 中同一 `StringBuilder` 的前一项和旧译是否仍以 `%` 起头。格式宽度必须有直接传给 `String.format` 格式参数的证据。跳转入口、非相邻调用或类型不明时不推定整数，后续合流与共用参数仍看 `uses`。190 条显示语法比对通过（后缀 117、固定 73），不能用这个结果生成写入许可。

| 原文与消费方式 | API | 混淆 Jar | 字节码与复审边界 |
| --- | ---: | ---: | --- |
| 动态后缀 | 108 | 11 | 109 条紧接 `append(int)`，7 条由 `String.valueOf(int)` 构造前缀。另 3 条不能只按整数处理：API `006230` 追加局部字符串，来自 `round` 后的十进制文本；混淆 `001782`、`001783` 用 `valueOf(Object)`，局部值还可能是 `<1`。混合固定 `0%` 的 `006320` 只计一次。 |
| 固定百分比 | 63 | 13 | 按顺序保留数值、符号和区间。59 条的追踪止于返回，另有数组写入、构造器和 UI 调用；数值相同不能证明效果方向或适用条件相同。 |
| 格式宽度 | 6 | 0 | API `000385` 至 `000389` 用 `%40s` 排列舰船型号和船体名，`report` 开启时只打印，旧译花括号会照印，`disabled` 指战斗失能。`005282` 的 `%4d` 接收装箱后的程序生成星系数，`print` 写入文本面板及标准输出。 |
| 紧邻英文的 `%s` | 2 | 0 | `ambiguous_append` 仅标识拼接位置，见下表 `DeliveryBarEvent`，不能将片段当作孤立格式串。 |

进一步静态核对：90 条动态后缀来自 83 个类的 `getEffectDescription(float)`。两份影子 Jar 中，五个直接调用均在 `StandardTooltipV2$3.createImpl`（有效指令 818、1019、1710、1987、2271），返回值进入 UI 标签；同方法 2588 的 `String.format` 用于另一条百科快捷键提示。`006267`、`006425`、`006523` 的自定义描述可绕过普通标签路径，不能依此断言每条都可达。该结论不覆盖外部实现、反射或实际屏幕效果。

**提示文本的格式参数与高亮词须分开核对。** 在 1,118 条 `wrapped_placeholders` 中，仅对无风险标志、不与其他被拒键共用参数、唯一终点是 `TooltipMakerAPI.addPara` 单色或双色重载首个文本参数的 417 条追加 `uses.tooltipArguments`，按 Jar 汇总到 `formatProbe.tooltipArguments`。其余 701 条不外推。探针用字节码核对直接加载、内联 `String[]` 长度和每个槽位的写入指令，再以不同样本值调用 `String.format`。遇到间接来源、无法证明的数组或分支，单列未决；缺行、重复、位置或签名冲突则拒绝交付。

`StandardTooltipV2Expandable` 的单色重载转调双色重载。数组非 `null` 时先格式化正文，再将**原数组**交给高亮逻辑；`null` 跳过两步。普通 `addPara` 的单花括号可作词界，匹配时仍留在文本里。`addParaWithMarkup` 另行解析双花括号，不能互推。

| 样本结果 | API | 混淆 Jar | 复核重点 |
| --- | ---: | ---: | --- |
| 按序替换且全部带花括号 | 399 | 10 | 仍须核对变量含义、数值方向和适用条件。 |
| 首项未包裹 | 6 | 0 | `001189` 至 `001191` 首项在句首；`006168`、`006328`、`006354` 的首项紧邻负号。带符号、百分比及上限的样本均按预期命中，模板中的负号不属于高亮范围。 |
| 末项为固定高亮词 | 2 | 0 | `003464` 的“单一商品”来自 `003466`，`006946` 的“一半”来自 `006947`。按第三槽实际加载点核对同类、同方法、描述符、指令及译文，均命中正文中唯一的固定词。保留两个 `%s`，不要补第三个。 |

`--probe-highlights` 将 `String.format` 的实测文本交给原版、预处理版匹配器的文本 setter 和高亮方法，按模板插入位置独立计算 UTF-16 预期范围，对照掩码和槽号。两端各 1,870 组结果一致，逐键见 `uses.tooltipArguments.highlights`，汇总见 `formatProbe.highlights`。417 条分别测试不同值和首项空串，97 条多占位模板另测相同值及数字前缀（`1`、`10` 等），表中 8 个例外再测代表值，均符合预期。空串不占高亮槽；同值从上次命中末尾继续找。负控 `10 {10}` 只传一个 `10` 会先亮正文里的数字，不能仅凭命中次数判定位置正确。

**保留原有分隔符交译审。** 不折行时，直接去掉 `{%s}` 的括号会使 182 条至少漏亮一处（API 180、混淆 Jar 2）；换成两侧空格时 417 条均命中。但兰亭黑体、宋体、综艺体三份默认正文字体中，`{`、`}` 的宽、高、水平步进均为 0，空格的水平步进为 4。改空格会改变断行，也不能消除漏亮。

[折行探针](../../para_tranz/temporary_scripts/rc8_cutover/layout.py)使用 RC8 自带的无纹理模式、字体解析器和渲染器，显式开启 CJK。按 `StandardTooltipV2Expandable.addPara` 的顺序先格式化，再模拟 `Label.autoSizeToWidth` 调用原生折行方法，最后传入原高亮数组。每端各测 11,331 组（每个样本分别用三套字体与 200、300、400 像素三种正文宽度）。两端的折行文本、掩码、槽号、最大行宽和缺字记录一致。下表的键数按每行去重，行间可重复。

| 样本 | 每端组数 | 漏亮组数（键数） | 最大行宽超出设定值的组数 |
| --- | ---: | ---: | ---: |
| 保留原模板，`样本0星` 等不同值 | 3,753 | 258（108） | 187 |
| 保留原模板，`New 星系0` 等带空格短语 | 3,753 | 374（113） | 191 |
| 8 个例外的代表值 | 72 | 4（1，API `003464`） | 2 |
| 仅将占位符两侧花括号换成空格，使用第一行的值 | 3,753 | 281（100） | 152 |

四组样本在折行前全部命中。折行后，917 组漏亮的槽号都与词内新增空白的槽号吻合，未发现错位、错槽或缺字。原生匹配器查找时把 LF 替换成一个空格，`多\n词` 能匹配“多 词”却不能匹配“多词”；若原空格仍在，`多 \n词` 连“多 词”也匹配不到。`003464` 的代表值“将生产能力降低”跨行时会漏亮。换空格对照有 841 组（225 键）改变了断行位置。

**候选决策：只重试搜索词，不改显示文本。** `--probe-layout` 同时执行[隔离重试](../../jar_pre_processing/src/test/java/org/fossic/starsector/preprocessing/Rc8WrapRecovery.java)。按折行前原生命中的 UTF-16 位置和槽号对齐文字，允许折行时插入 LF 或在断点消耗空格。仅对整个漏掉、词内因 LF 增加间隔的槽，在参数副本中用折行后的对应片段替换搜索词（每个 LF 换一个空格）。原文自带换行、原命中不完整、部分漏亮或既有命中错位时跳过。用独立渲染器重放，核对折行文本和每行宽度，再用模板插入位置独立复核完整掩码，含词内空格、LF 和其他槽。负控 `{多 词} {多\n词}` 中，重试“多 词”会命中第一处，必须拒绝。

原版和预处理版每端都恢复了原模板 636 组（149 键、657 槽）及换空格对照 281 组（290 槽），其余 10,414 组未重试。`formatProbe.layout.profiles` 各字体的 `wrapRetry` 按样本分别统计恢复、拒绝、跳过及原本完整的组数；漏亮明细另列重试结论，原 `status` 仍记漏亮。此结果仅验证测试探针内的搜索策略。生产接入前还需核对实际动态值、重复词、重排后重新匹配及绘制颜色，不据此改译文、放宽格式守卫或继承旧状态。

逐键见 `uses.tooltipArguments.layout`，各字体仅列异常和断行变化；汇总见 `formatProbe.layout`。`wrongUnits` 按去掉 ASCII 空格和 LF 的 UTF-16 下标从 0 计，`breaks` 及 `originalBreaks` 另排除花括号以便比较两种模板。宽度是测试输入，超宽只表示原生逐行复测值较大，不能据此判定画面裁切。未覆盖实际调用方的自定义字体、项目符号、宽度覆盖和全部动态值，未绘制画面或验收颜色。

| 重点复核的临时键 | 处置依据与待审决策 |
| --- | --- |
| API `000897`、`001244`、`001186` 至 `001191` | 前两条分别指近期动荡至少达到阈值、稳定性惩罚每三个月减轻，旧译改成稳定性低于阈值、稳定性每三个月降低。`FreeMarket` 六条将达到上限所需天数误作持续天数。 |
| API `001047`、`003434`、`007360` | 分别核对深渊例外、多座殖民地中至少一座达到规模、传感器强度相同的舰船。旧译遗漏例外，把一座扩大为全部，或将强度相同写作同型。 |
| API `002420` 至 `002422`、`002460` 与 `002461` | 工艺行会旧译把单价移至中段。候选按“他/她 + 解释与数量 + 仓库 + 单价”拼接。左径旧译把成本移至代词之前，候选按“你估计，满足 + 他/她 + 的要求要花 … 左右。你目前有 … 可用。”拼接，两个金额都在末段。保留参数两侧空格，费用不足时只有成本应为负面色。 |
| API `002329`、`002331` | `DeliveryBarEvent` 满载分支的 `%sYour` 仍消耗第 4 个空字符串，不能删除占位符，否则后面的报酬等实参会移位。 |
| API `003099` | `BaseEventIntel$2.createTooltip` 先说事件可能发生的进展值 `progress`，再说较早确定结果的 `progressToRollAt`。旧译只有一个 `{%s}`，且断言必然发生。候选恢复两个 `%s` 和不确定语气，不改后续可重复性提示。 |
| API `007086` 至 `007091` | `CRPluginImpl.getCREffectDescription` 六条均恢复“该%s”，区分永久损坏、战斗中武器和引擎故障及性能变化，不添加系统超载。RC8 封存混淆包 `N$1.ÔO0000` 的 `004547` 至 `004549` 分别提供“舰船”“战机联队”“战机”，这些词还供其他调用使用，不改共享词根，不假定 RC9 或 Mod 也传中文。 |
| API `006137`、`006265`、`006274` | 战机补充速度提高 20% / 15%、维修速度提高 25%，旧译保留数字但省略“提高”。`006498` 和 `006535` 调用 `getAutofireAimAccuracy`，应复核目标预判瞄准与“投弹精度”的区别。 |
| 混淆 Jar `003656`、`003659`、`003661`、`004036` | 启动器的 `003659` 和相邻片段建议在缩放不为 100%、200%、300% 时使用足够高的抗锯齿采样，旧译反向建议改用非整数缩放。不要把三个明确值扩展为任意整数。教程 `004036` 的基础 DPS 遗漏“每秒”。 |
| API `006162` 至 `006164`、`006320`、`006437` | 三处新增正号与效果方向一致，仍需确认格式。`006320` 的“每个 D 插件”已移至 `006319`。`006437` 缺 `*`，须结合 `PolarizedArmor` 前段和无盾、无相位舰按 50% 硬幅能计算的脚注复核。 |
| API `005476` | 四个 `$` 参数都在，旧诊断却把命令译为“等待”。建议 `Wait 用法：Wait $handle duration $finished $interrupted $inProgress <text>`。`duration` 表示要填入的时长数值。 |
| API `005876`、`005880`、`005925`、`005926`、`005932`、`005934`、`005995`、`005999` | `$shortName`、`$nameInText` 来自当前交互对象，注意与发现的目标区分。`005880`、`005926`、`005999` 把 `$aOrAn $nameInText` 改为“一处$nameInText”，量词未必适用。对照情报和对话，连同“该$shortName在最后一次发现它时”后接的位置一起审。 |
| API `005888`、`005924`、`005954`、`005993`、`006019` | 货物清单须核对“送往”修饰的对象，废墟分支重复“发现”。辐射清空存储器两处同文保留独立键。舰船回收默认描述与非行星后缀接成“位于附近位置 探测船”，还须核对自定义描述和单复数。发信器原文 `inside` 未明说“隐藏”。 |
| 混淆 Jar `001263`、`003010` 与 `003011`、`002645` | `{{Ctrl-S}}` 由 `addParaWithMarkup` 解析，不能按单括号清理。`003010` 与 `003011` 在同一 `addPara` 参数拼接。`002645` 属异常文本，不能套用正文高亮规则。 |
| 混淆 Jar `001696`、`001703` | 前者错误套用本地供应和库存满足率，原意为其他市场价格更优导致额外进口。后者表示因出口而未满足的本地需求比例，旧译混入库存说明且缺 `%`，与另取的数字加百分号高亮不符。 |
| 混淆 Jar `003865`、`003866`、`004003`、`004004` | 前两处以 `<none>` 判等，后两处在未映射键码 `-1`、`0` 时产生对应文字，经非空绑定的 `getName` 可流入比较。封存影子包四处均为 `<未指定>`；候选成组恢复英文，只在显示处转换。空对象标签 `003828` 和等待输入提示 `003829` 保留旧译。 |
| 混淆 Jar `004060` 至 `004094` | 旧教程步骤，未见原版主菜单构造入口。建议整组保留英文并归档旧译，不与现行插件按同文互迁。 |
| 混淆 Jar `004706` 至 `004711` | 出售、购买、基础价值各有一对前后缀。`004710` 的 `{` 原样显示，建议改为 `基础价值：每单位 `（末尾半角空格），与 `004711` 的 ` 。` 联审。判等只控制标签刷新。 |
| 混淆 Jar `004994`、`005042`、`005043` | 构造时按绑定补键名，后两条逐帧覆盖整句。建议保留默认键提示“角色技能 [C] +”和“角色技能 [C]”供联审，不自动去括号或继承旧状态。 |

**旧教程与现行插件。** [教程联审](../../para_tranz/temporary_scripts/rc8_cutover/tutorial_review.py)对照 Windows RC8 英文预处理底包和封存影子，每端检查四个 Jar 的 6,382 个类。`TitleScreenState.menuItemSelected` 调用 `tutorial/o0OO` 的三个静态工厂，分别由 `addPlugin` 挂载 `super`、`OoOO`、`void`，再交给 `missionAccepted`。旧控制器的实例构造器则注册 9 个战斗步骤和 7 个舰队步骤。未找到该构造器的引用，也未找到从控制器以外直接构造这些步骤的引用。另查影子 `starsector-core/data` 未发现控制器完整类名。这不能排除动态拼接类名、反序列化或外部模组入口。

| 混淆 Jar 临时键 | 依据与候选处置 |
| --- | --- |
| `004060` 至 `004080`、`004081` 至 `004094` | 旧战斗 21 条、旧舰队 14 条。隔离激活 35 条时导入器在 `004082` 拒绝整文件且未覆盖已有输出；只退回 12 条 `highlight_tags` 仍会生成其余 23 条计划。建议全组保持草稿。单独激活现行开场 `004159` 只生成该条，全部恢复草稿后零写入。 |
| `004082` 至 `004085`、`004087` 至 `004094` | 12 条各有一对标签，10 条经过 `String.format`，`004088`、`004089` 直接返回。`004087`、`004090` 按地图、暂停填值；`004091` 按局部槽 3、5、4 填地图、自动驾驶、暂停；`004092` 只填地图。`004093` 的 `Escape` 为静态文字。 |
| `004019` 至 `004059`、`004095` 至 `004158`、`004159` 至 `004217` | 对照三个插件及其内部类的 41、64、59 条。舰队插件 `void.createScript` 的 58 条追到数组写入；`void$1` 的 `004217` 与按钮标签 `004887` 联审。类归属不证明每个分支都已实机显示。 |

原版与预处理版 `fs.common_obf.jar` 各复测 40 个中英文样本，含不同键、同键和模拟未绑定的 `null`。解析器去掉标签，保留旧译 `{%s}` 格式化后的字面花括号；两对标签的对照只记录第一对区间。`004082`、`004085` 旧译各少一个换行；`004084` 把巡洋舰写成战斗巡洋舰，`004085` 把 `Direct Orders` 写成“直接撤退”，与 `002644`、`002670` 的“直接命令”不符。旧教程中的 `Sensor Array` 还需对照战斗目标“传感干扰器”。这些差异留作历史复审，不改现行教程或默认守卫。

舰队教程的部署箭头依赖按钮标签。Windows RC8 `tutorial/void$1.super` 和 RC9 `tutorial/oOoO$1.super` 在 `@60` 把 `004217` 交给 `findButtonWithText`，结果传给 `showArrow`。两版 `ui/impl/oO0O` 分别在 `õ00000(Z)V`、`Object(Z)V` 的 `@340` 把 `004887` 作为按钮工厂首参，工厂交给文字渲染器，构造的按钮随后加入面板。查找谓词要求按钮和渲染器类型匹配，并以 `String.equals` 比较文字。`004218/004219` 的 `DEPLOY` 是舰船条目状态，`004890/004891` 的 `Deployed` 是进度控件，均不纳入[同文组](../../para_tranz/jar_v3/README.md)。查找失败会丢失箭头目标；`waitUntilDeployed` 另按 `getDeployed` 返回的舰船规格 ID 逐项核销四艘 `wolf_CS` 和一艘 `hammerhead_Balanced`，不能据此断言教程会卡住。

RC8 的 5,050 条混淆 Jar 草稿全部保持 `stage:0` 时零写入。隔离试验仅激活这两条旧译“部署”，只改变上述两个类；单侧写入被拒绝。RC9 控制键隔离快照原已成对写入，启用组表后两份写入计划不变（API 6,644、混淆 Jar 4,354），按原构建参数（含 `javac -g`）从原版前向重建，四包条目逐字节一致。此验证不提升平台状态。

沿用前文 M2 的 JDK 17、探针和独占临时目录。只对受信的 RC8 输入执行；解析探针在子进程内重映射带点的混淆成员名，用 `Unsafe` 创建无字体对象，核对去标签文本和高亮区间，不测试排版或绘制。输出仅 `tutorial.json`；设置 `RC8_PROBE_TUTORIAL=1` 并提供下列环境变量后，测试还会复核报告可重复、大小写错位不交付。

```powershell
$test = "$src/test/java/org/fossic/starsector/preprocessing"
$env:RC8_SHADOW = $shadow
$env:RC8_PATCHED = Join-Path $baselineWork 'patched'
$env:RC8_OBF_REPORT = Join-Path $out 'starfarer_obf.report.json'
$env:RC8_PROBE_CLASSPATH += ";$HOME/.m2/repository/org/ow2/asm/asm-commons/9.7.1/asm-commons-9.7.1.jar"
javac -encoding UTF-8 --release 17 -cp $env:RC8_PROBE_CLASSPATH -d $classes `
    "$test/Rc8TutorialRoutes.java" "$test/Rc8TutorialBindings.java" "$src/test/resources/v3/VerifyRc8TutorialMarkup.java" `
    "$src/test/resources/v3/VerifyTutorialDeployLookup.java"
if ($LASTEXITCODE) { throw '教程探针编译失败' }
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc8_cutover.tutorial_review `
    --shadow $env:RC8_SHADOW --patched $env:RC8_PATCHED --obf-report $env:RC8_OBF_REPORT `
    --probe-classpath $env:RC8_PROBE_CLASSPATH --output (Join-Path $env:TEMP 'tutorial')
```

[部署查找探针](../../jar_pre_processing/src/test/resources/v3/VerifyTutorialDeployLookup.java)每端 11 例。读取实际两处常量与相邻调用，用面板夹具提供根节点，执行游戏的递归查找和谓词。单侧翻译、大小写、空格和子串均不命中；重名时深度优先取首个。未运行完整窗口、备用根节点或实机绘制。每次用独立进程，`$obfJar` 指定待查混淆 Jar，`$libs` 指向同版 API 和 common Jar 所在目录，`$gameCore` 提供同版依赖；RC9 用 `rc9`，英文底包把末参改为 `Deploy`。

```powershell
$probeCp = "$env:RC8_PROBE_CLASSPATH;$obfJar;$libs/starfarer.api.jar;$libs/fs.common_obf.jar;$gameCore/lwjgl_util.jar;$gameCore/log4j-1.2.9.jar"
java '-Dfile.encoding=UTF-8' -Xverify:all -cp $probeCp VerifyTutorialDeployLookup rc8 部署
```

**变量与诊断。** [变量联审](../../para_tranz/temporary_scripts/rc8_cutover/variable_review.py)对照 Windows RC8 英文预处理底包和封存影子，逐点核对 14 条 `variables` 和 61 条关联常量的加载及方法内消费路径。只在受信的 Windows RC8 环境复跑，沿用前文 M2 探针类路径。JDK 17 子进程从影子环境的 `native/windows` 加载 LWJGL；`Unsafe.allocateInstance` 仅用于创建未初始化的引擎容器，编译时有内部 API 警告。

```powershell
$env:RC8_SHADOW = $shadow
$env:RC8_PATCHED = Join-Path $baselineWork 'patched'
$env:RC8_API_REPORT = Join-Path $out 'starfarer.api.report.json'
javac -encoding UTF-8 --release 17 -cp "$env:RC8_PATCHED/starfarer.api.jar;$shadow/game-rc8/starsector-core/*" -d $classes `
    "$src/test/resources/v3/VerifyRc8WaitUsage.java" "$src/test/resources/v3/VerifyRc8CargoManifest.java" `
    "$src/test/resources/v3/VerifyRc8SalvageTokens.java"
if ($LASTEXITCODE) { throw '变量探针编译失败' }
$env:RC8_PROBE_VARIABLES = '1' # 启用对应的离线实包单测
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc8_cutover.variable_review `
    --shadow $shadow --patched $env:RC8_PATCHED --api-report $env:RC8_API_REPORT `
    --probe-classpath $env:RC8_PROBE_CLASSPATH --output (Join-Path $env:TEMP 'variables')
```

`variables.json` 只供复审：1 条命令诊断、3 条省略冠词、10 条保留 `$shortName`。两包分别实调 `Wait.execute` 的 0 至 7 个参数，只有 6 个时到达首参读取，随即停止。货物清单用接口替身触发默认、废墟和行星三种分支，截取完整 `addText` 入参。其余 14 组拼接按字节码模拟，行星类型另模拟空冠词后接空格。17 组文本均交影子包 `CampaignEngine$3` 用固定示例值替换，未运行战役或验证排版。四项对照确认中文可紧邻变量、空冠词留下空格、大小写敏感、`$shortNameSuffix` 会被部分替换，仍须校验完整变量名。

`005994` 是 `String.replaceFirst` 的匹配参数，英文 `located ` 在影子包中变为“正”。取 `005816` 至 `005836` 中 15 个位置前缀各接“正阳”，两种语言共 30 例均保留名称。`005816`、`005821`、`005823` 的英文 `orbiting` 分支原本不匹配，中文却会删首字，跳跃点片段变成“在沿轨道运行在跳跃点附近”。若没有带“正”的前缀，“位于正阳星系”会变成“位于阳星系”；这是反例，未证明当前游戏会这样拼接。匹配串与位置文案须联审，不能独立当作普通显示词放行。

**占位符移位与缺参。** [参数联审](../../para_tranz/temporary_scripts/rc8_cutover/argument_review.py)覆盖 Windows RC8 的 11 条 `argument_change` 和相邻的 `002420`，分工艺行会、左径、事件、战备四组。沿用上文已编译的 M2 探针和 `$baselineWork`，另编译同版 Tiny 写入器及实参探针。`--probe-highlights` 仅在上述受信环境使用，省略时不检查匹配器。

```powershell
$env:RC8_SHADOW = $shadow
$env:RC8_PATCHED = Join-Path $baselineWork 'patched'
$env:RC8_API_REPORT = Join-Path $out 'starfarer.api.report.json'
$env:RC8_PROBE_CLASSPATH += ";$HOME/.m2/repository/org/ow2/asm/asm-commons/9.7.1/asm-commons-9.7.1.jar"
$env:RC8_PROBE_CLASSPATH += ";$HOME/.m2/repository/net/fabricmc/mapping-io/0.6.1/mapping-io-0.6.1.jar"
javac -encoding UTF-8 --release 17 -cp $env:RC8_PROBE_CLASSPATH -sourcepath "$src/main/java" -d $classes `
    "$src/main/java/org/fossic/starsector/preprocessing/v3/OrdinaryShadowMain.java"
if ($LASTEXITCODE) { throw '写入器编译失败' }
javac -encoding UTF-8 --release 17 -cp "$env:RC8_PATCHED/starfarer.api.jar;$shadow/game-rc8/starsector-core/*" -d $classes `
    "$src/test/resources/v3/VerifyRc8EventArguments.java" "$src/test/resources/v3/VerifyRc8CrArguments.java"
if ($LASTEXITCODE) { throw '实参探针编译失败' }
$env:RC8_PROBE_ARGUMENTS = '1' # 启用对应的离线实包单测
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc8_cutover.argument_review `
    --shadow $shadow --patched $env:RC8_PATCHED --api-report $env:RC8_API_REPORT `
    --probe-classpath $env:RC8_PROBE_CLASSPATH --probe-highlights --output (Join-Path $env:TEMP 'arguments')
```

`arguments.json` 逐条列原文、旧译、候选和方法内消费点，不可直接导入。全量快照的 `stage:0` 草稿产生零写入；仅在临时副本模拟批准 12 条，默认守卫通过。三个多键组逐条撤销一项共 11 次，导入均整体拒绝，已有输出不变。以英文预处理底包生成候选时只改 API Jar 的四个类，逐点回读译文并与封存影子对照数据流。临时 Jar 和写入计划自动清理，不冲减 1,559 条继承阻断。

事件探针在英文底包、封存影子、候选上各测可重复与不可重复两条路径，实参均为 `83`、`27`，并核对 `buttonShortcut` 颜色引用；旧译只消费第一项。战备探针用接口替身控制条件，实调候选的六个分支 × 五种称谓 × 三种舰队状态，90 组通过。酒吧事件依据字节码还原拼接，未运行战役。两端原生匹配器各核对 17 组模拟值（含相同金额、`¢` 和“星币”）的完整高亮位置；另有一组反例：`要花 %s。你目前有 %s 可用。` 两处同为 `10,000¢` 时，紧邻句号的成本漏亮，余额占用成本的颜色槽。仅核验匹配结果，排版、实际色彩和译文仍待审。

**价格缓存与角色按钮。** [显示状态联审](../../para_tranz/temporary_scripts/rc8_cutover/display_state_review.py)沿用上文 M2 的 `AuditRc8FormatUses`、Tiny 写入器、ASM 和独占临时目录。RC8 仅输出 `display-state.json`，列出九个物理落点、旧译、拦截原因分类、试写内容和探针结果。角色三键只作对照。5,050 条草稿零写入；模拟激活六条价格片段只改 `StandardTooltipV2$15`，三个临时组逐条撤销任一成员均整批拒绝且保留已有计划。未改正式组表、平台状态或 1,559 项继承阻断统计。

```powershell
$env:RC8_OBF_REPORT = Join-Path $out 'starfarer_obf.report.json'
$env:RC8_PROBE_DISPLAY_STATE = '1' # 启用对应的离线实包单测
javac -encoding UTF-8 --release 17 -cp $env:RC8_PROBE_CLASSPATH -d $classes `
    "$src/test/resources/v3/VerifyCharacterButton.java" "$src/test/resources/v3/VerifyPriceCache.java"
if ($LASTEXITCODE) { throw '显示状态探针编译失败' }
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc8_cutover.display_state_review `
    --shadow $shadow --patched $env:RC8_PATCHED --obf-report $env:RC8_OBF_REPORT `
    --probe-classpath $env:RC8_PROBE_CLASSPATH --output (Join-Path $env:TEMP 'display-state')
```

- **价格。** 两版 `advance(F)V` 优先显示非法交易提示。否则，清单或交易对象为空、交易无成本时取基础价值；其余按清单身份取卖价或买价。`@164 equals` 比较整句，命中仍重新计价，但跳过文字、尺寸、高亮和颜色刷新。人为令警告与上帧价格同文可复现颜色不变，因此三种价格须保留不同前缀。金额由 `Misc.getDGSCredits` 另传单串高亮，无需 `{}`。RC8 影子显示 `基础价值：{1,234¢ 。`；RC9 控制键隔离快照只激活了基础价值的后缀，显示 `Base value: 1,234¢ 。`。仅在该快照副本补 `004710` 并联审前后缀，原版前向重建后 API 6,644、混淆 Jar 4,355 条写入，四包仅上述一类变化，得到 `基础价值：每单位 1,234¢ 。`。
- **角色。** 两版 `CORE_CHARACTER` 默认 C，`UNCONFIGURABLE` 不进常规设置和保存。RC9 离屏实测手工注入 Ctrl-K 可生效，不能保证模组或外部配置仍为 C。`setShortcut` 会把“角色技能”补成“角色技能 [C]”，高亮下标 6。RC8 `thissuper`、RC9 `returnsuper` 的 `advanceImpl(F)V` 在有技能点且升级后未打开角色页时写 `@27 Character +`，否则写 `@46 Character`，均直接覆盖渲染文本，不再补键名。RC9 隔离快照构造已译、刷新仍为英文。单删 `[C]` 会丢提示；固定保留又可能与手工绑定不符，维持两条草稿，待决定是否按运行时绑定生成。

[价格探针](../../jar_pre_processing/src/test/resources/v3/VerifyPriceCache.java)执行实际构造器、刷新和金额格式化，交易与渲染用替身。每种宽度测 12 帧、8 次刷新，另测空清单和空交易对象。[角色探针](../../jar_pre_processing/src/test/resources/v3/VerifyCharacterButton.java)执行刷新方法，记录八帧写入与闪烁，另测四种缺按钮组合。独立复跑时 `$libs` 指向同一版本的两个 Jar；价格末参依次可选 `en`（英文）、`legacy`（RC8 旧译）、`mixed`（RC9 隔离快照）、`zh`（六段完整候选）。角色参数按版本和实际普通标签填写。探针不验证窗口绘制或用户配置。

```powershell
java '-Dfile.encoding=UTF-8' -Xverify:all -cp $env:RC8_PROBE_CLASSPATH VerifyPriceCache "$libs/starfarer_obf.jar" "$libs/starfarer.api.jar" mixed
java '-Dfile.encoding=UTF-8' -Xverify:all -cp $env:RC8_PROBE_CLASSPATH VerifyCharacterButton rc9 "$libs/starfarer_obf.jar" Character
```

**未绑定键位的显示与判等。** [RC8 键位演练](../../para_tranz/temporary_scripts/rc8_cutover/keyboard.py)只用于 Windows RC8。动机是防止只修改生产者或判等一侧时，未绑定动作被误报为有键名。`getName(null)` 返回空对象标签；非空绑定仍按原顺序拼接修饰键和原始键名。两个查询入口继续以完整英文 `<none>` 判等并返回 `null`，不改 API 和公开字段。

- 四个 Jar 共扫描 6,382 个类。`getName` 的 66 个直接调用均在混淆 Jar。设置页主、副按钮的初建和刷新共 4 处，三个教程 `OoOO`、`super`、`void` 分别有 3、16、2 处调用结果实际被读取。只在这 25 处改调各自类内的私有方法，完整匹配 `<none>` 时复用 `getName(null)` 的译文。教程正文、高亮参数和 `super$8` 回调沿用同一局部值。教程其余 39 处只存不读，另 2 处用于判等，均保持原调用。
- 从 `patched` 重新执行 5,050 条历史写入，每个解压条目先与 `result` 对齐，再生成候选。候选比封存影子只变 6 个类：键名生产类、管理类、设置行和三个教程。撤销 4 个私有方法和 25 处调用变更后，回读原有 20,590 个字符串加载点，其中 5,046 处保留历史写入（含 21 处显式空译），4 处恢复英文。新增方法中的判等常量不计旧键。还原其余译文后比较 ASM 结构，写入类另做 ASM 校验。
- 原版、封存影子和候选分进程实测空对象、主副键、键码 `-1`、`0`、`3` 和清除操作。候选四个显示方法均将裸哨兵显示为 `<未指定>`；正常清除会重置修饰键。人为构造的 `Ctrl-Alt-Shift-<none>` 等带修饰键的组合按原样返回，不作后缀替换。只在内存中单改生产者时，两处查询均返回错误标记，验证了单侧修改风险。混淆成员名需要子进程使用 `-Xverify:none`，不等同于完整 JVM 验证或游戏窗口测试。

沿用上文的 JDK 17、`$src`、`$classes`、`$asm` 和独占临时目录。`$shadow/game-rc8/starsector-core` 仅提供 LWJGL、Log4j、JSON 及 LWJGL Util 依赖，原版对照来自仓库 `game data/`。不要用已装汉化的游戏副本替代原版。

```powershell
$test = "$src/test/java/org/fossic/starsector/preprocessing"
javac -encoding UTF-8 --release 17 -cp ($asm -join ';') -sourcepath "$src/main/java" -d $classes `
    "$test/Rc8KeyboardDisplay.java" "$test/Rc8KeyboardTutorial.java" "$test/ReplayRc8Keyboard.java" `
    "$src/test/resources/v3/VerifyRc8KeyboardSentinels.java"
if ($LASTEXITCODE) { throw '键位探针编译失败' }
$env:RC8_SHADOW = $shadow
$env:RC8_PATCHED = Join-Path $baselineWork 'patched'
$env:RC8_OBF_REPORT = Join-Path $out 'starfarer_obf.report.json'
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc8_cutover.keyboard `
    --shadow $env:RC8_SHADOW --patched $env:RC8_PATCHED --obf-report $env:RC8_OBF_REPORT `
    --probe-classpath $env:RC8_PROBE_CLASSPATH --output (Join-Path $env:TEMP 'keyboard')
```

成功仅交付 `keyboard.json`。上述三个输入变量和 `RC8_PROBE_CLASSPATH` 同时存在时，离线测试还验证缺键、位置漂移、标签错误及误用未翻译 Jar 作封存对照均拒绝交付。候选和计划在临时目录自动清理。此结论不改变 1,559 项拒绝统计，不批准旧状态继承，也不直接移植到 RC9。

**待管理员复核：** 两份本地快照只有 key、原文、译文、状态和 context。正式切换前须在获批的独立测试环境验证同名文件安全追加、状态继承（特别是存疑、隐藏、空译）、重试和恢复；另行保全平台文件及词条 ID、评论、历史、贡献者和时间信息，按旧文件与旧 key 关联归档。不能确认可恢复时不切换、不删旧键。离线恢复只重建旧行视图，不证明平台能撤销新增键或迁移元数据。

### RC8 冻结候选与 Windows RC9 例外清单

[冻结核对器](../../para_tranz/temporary_scripts/rc8_cutover/freeze.py)只生成 `freeze.json`，不生成写入映射。`entries` 按完整 v2 旧键索引，可查旧状态、旧槽与加载证据、临时键、两版位置、首要处置和并存风险。`newKeys` 另列 5 个新增键。`candidateWrite` 仅说明隔离预览实际包含该点，10,970 个点中 10,965 个来自旧键；身份、译审、继承、写入许可均未批准。**同版定位可复现不证明跨版同用途，预览已写入也不能作为批准依据。**

13,672 个旧键按首要处置互斥计数。先查特殊用途和隔离，再查格式、控制、身份、用途与译文；`reasons`、`advisory`、`group` 和 `hold9` 保留并行审查条件。下列数量不再加上前述分批复核数。

| 首要处置 | 数量 | 冻结前的审查条件 |
| --- | ---: | --- |
| `inheritance_candidate` | 4,903 | 4,868 个同版严格唯一点、35 个筛查后普通点未见当前风险标记，仍需确认跨版用途和译文 |
| `use_review` / `identity_review` | 3,453 / 1,762 | 复核消费路径、竞争位置、改源和方法漂移，排除同文异用 |
| `translation_review` / `control_review` | 706 / 141 | 逐组校对草稿、参数与上下文，控制值另证判等和行为不变；抽查扩展发现的 6 项译审已在内 |
| `format_hold` / `location_review` | 591 / 658 | 格式须通过默认校验，位置须有唯一用途证据；已审的 92 和 52 项分别包含在内 |
| `keep_original` / `display_patch` | 185 / 85 | 前者含 57 个隔离点，保留内部值；后者分 68 个已有专补及 17 个待处理对话点，分别验显示与控制 |
| `retire` / `merged` | 51 / 3 | 确认用途终止或承接键，不重复绑定 |
| `history_only` / `preserve_field` / `no_existing_write` | 1,117 / 7 / 10 | 归档旧槽、保护字段或保留原译相同记录，均不新增写入点 |

[来源追溯](../../para_tranz/temporary_scripts/rc8_cutover/freeze_origins.py)将解耦前的加载与解耦后同版等价方法中的使用点相连。1,117 个历史槽对应 2,771 个加载，其中 2,768 个临时键已计入 12,518 个映射，另有 3 个空串。7 个字段槽对应的 24 处加载中，4 个有临时键，3 个为内部 ID，17 个属对话控制。引用关系不授权改字段，也不产生新的平台键。该步骤信任独立留存的解耦前证据，不能用解耦后常量池替代。

复跑前按上文生成两包报告、`pilot` 和含全部 11 份建议、`--risk-stock`、`--risk-candidate` 的 `review`。`$pre` 内的 `starfarer.api.pre.evidence.json`、`starfarer_obf.pre.evidence.json` 用上文 `LegacySiteEvidence` 生成，前三个参数均使用同版解耦前 `patched` 输入的独立等字节副本。`$shadow` 须为离线追加所用的原封存 `sites`，`--pairs` 才读取新版 `entries` 和锚点；不要改写旧快照来适配新格式。`$riskCandidate` 还须有 57 点隔离后的 `snapshots/` 和 `quarantine.json`。

```powershell
$proof = (New-Item -ItemType Directory -Path "$env:TEMP/freeze-proof").FullName
Copy-Item -LiteralPath "$out/starfarer.api.report.json" -Destination "$proof/api-report.json"
Copy-Item -LiteralPath "$out/starfarer_obf.report.json" -Destination "$proof/report.json"
$freeze = 'para_tranz.temporary_scripts.rc8_cutover.freeze'
$check = $argsBase + @('--pairs', "$env:TEMP/pilot/mappings/0.98a-RC8/windows", '--shadow', $shadow,
    '--snapshot', "$PWD/para_tranz/output", '--proof', $proof, '--pre', $pre,
    '--bulk', "$env:TEMP/review/report.json", '--formal', $formal, '--stock', $riskStock, '--candidate', $riskCandidate)
uv run --project para_tranz --locked python -X utf8 -m $freeze @check --output "$env:TEMP/freeze" &&
uv run --project para_tranz --locked python -X utf8 -m $freeze @check --reference "$env:TEMP/freeze/freeze.json" --output "$env:TEMP/freeze-check"
```

每次从实包重建整份批量证据并与 `--bulk` 逐字节对照，再演练追加和恢复。候选快照相对封存预览只允许指定 27 个 API、30 个混淆包键的状态降至 0，回退状态须逐键一致。拒绝拆组、其他字段变动、竞争位置或消费边替换。回滚限于离线文件，不证明平台元数据或游戏存档可恢复。

**验收顺序（#113）：** `0.985` 上的 RC8 来源、离线恢复、#152 至 #166 证据链先按祖先顺序复验，再用独立 #118 → #167 的隔离产物核对冻结候选。Windows 字体基线、隔离预览、恢复演练为另一条依赖链。#116 迁移审计和 `rc9/guard-shared-predicates` 也不随隔离链自动接入。管理员须确认目标基线、隔离取舍及例外后再合载，随后从源码完整重建，复验同一快照的三字体安装、启动和回滚。跨分支读取候选文件不表示已合并、已冻结或已完成实机验收。


## Windows RC9 普通词条预筛

对 Windows `0.98.5a-RC9` 未打补丁的原版 Jar 做只读预筛。输入是 RC8 同版本影子验证已对账的
12,518 个普通加载点，暂用 RC8 影子 key 关联证据，不分配正式 ID。API Jar 以同类、同签名方法
作为候选；混淆 Jar 使用 Matcher 的类和方法候选。方法结构核对包含符号重映射（包括已对齐字段）、
指令及操作数、控制流和异常处理；不比较调试信息和帧。只在整方法证据通过时给出目标指令对照，
未通过时不按旧序号、唯一同文或跨 Jar 内容兜底。

| 只读预筛结果 | `starfarer.api.jar` | `starfarer_obf.jar` | 合计 |
| --- | ---: | ---: | ---: |
| 整方法结构一致候选 | 6,620 | 3,017 | 9,637 |
| 方法有差异；目标同文 1 处 | 578 | 1,562 | 2,140 |
| 方法有差异；目标同文多处 | 218 | 358 | 576 |
| 目标方法内未找到精确原文 | 51 | 21 | 72 |
| RC8 对应方法存在预处理前后差异 | 1 | 77 | 78 |
| 未解出目标符号 | 0 | 15 | 15 |
| 合计 | 7,468 | 5,050 | 12,518 |

已核对改名、改词和指令移位对照：`No command points available` 类和方法改名后仍通过结构核对；
`Confirm & Continue` 未按近似文本自动匹配；`Maximum level reached` 在发生指令移位的方法中只有
一个同文，仍留待按结构锚点核准。`TTBlackSite.generate` 的两条 `Unknown Location` 在 RC9 仍各有
独立调用：显示词条锚定 `StarSystemAPI.setName`，`SectorAPI.createStarSystem` 的同文参数保留原值。
四个对话选项和内部阶段 ID `d` 未进入扫描；七项隔离用例通过，覆盖原文校验及不允许回退到旧序号。

这批原版预筛仅用于分流，实际写入以补丁产物的重新绑定为准，不冻结正式映射或平台快照。

### 完整结构基底与高亮补丁必要性

先验证原版，再决定是否移植。使用 Windows RC9 原版 Jar、随附 JRE 和独立 OpenGL 上下文，
以现有兰亭黑体字库及 `cjkMode` 构造标签。代码和业务数据仍来自原版；只在隔离目录替换测试字库。
分别对照原版顺序与先布局的顺序，不依赖动态字体或汉化运行时。

| 既有补丁 | RC9 原版复现 | 对照结果 |
| --- | --- | --- |
| 顶部消息高亮 | 直接调用消息构建方法；预排版带换行时将 `12` 记在索引 `23..24`，显示阶段的 `autoSize()` 恢复单行但不更新索引。 | 实际打补丁的消息方法得到 `11..12`，显示阶段仍保留正确索引。 |
| 战役实体提示高亮 | 原版字节码先算两个高亮，再按宽度排版。用相同 Label、渲染器及调用顺序复现；使用现有译文的 `}，{` 分隔符时，命中落到分隔符，关系文本未标色。 | 先按宽度排版后，势力与关系分别获得正确的颜色索引。已从产物重读并核对实际 tooltip 方法的调用顺序；尚未在战役界面悬停验收。 |
| 渲染器空颜色防护 | 直接调用原版颜色 setter 和透明度计算。数组为 `null`、空数组、元素齐全均通过；含一个空元素时在 `Color.getAlpha()` 抛 `NullPointerException`。 | 打补丁后含空项的数组以默认高亮色补齐且不污染调用方数组，透明度计算通过；其他三种数组保留原引用，复制时默认色为空的白色回退也已单独检查。 |

三项均保留，并从临时 Tiny v2 解析对应的 RC9 目标、Label、Position 和渲染器符号；补丁前置条件
保持不变。Windows RC9 的 15 项既有补丁或守卫已从纯净输入重建，四个结构 Jar 的 6,559 个 class
通过 ASM 校验；只有登记的目标归档条目发生变化，`fs.sound_obf.jar` 解压内容保持原样。与上一版
部分结构产物相比仅新增修改上述三项的三个目标 class。重跑 RC8 默认映射与此前结构基底对比，
只有渲染器中注入辅助方法的源码行号变化，去除调试信息后的 class 内容一致。

### 完整基底上的译文重绑定与隔离试写

在完成结构补丁或守卫的 Windows RC9 Jar 上，对 RC8 的全部 12,518 个普通加载点重新绑定。
现行基底含第 16 项战役规则 UTF-8 修复。该结构修复仅改变 `LoadingUtils.class`；反向还原合并器的两条调用相关指令并移除新增辅助方法后，类的规范化字节码与原结构基底一致。
两版都由同一结构补丁改动的方法，须对照补丁记录和原版方法，且补丁后整方法经符号重映射一致，才可直接沿用。
最新隔离包从同一结构基底重新生成，**11,591 个旧加载点**已有普通绑定（含自动存档和 Codex 船体插件表头专补提供的独立显示槽），另有 5 个 RC9 目录新增点（相位场高亮、D-插件修复停靠提示、Coureuse 阵营高亮、Codex 的 D-插件高亮和 `FactionCommissionIntel.getName` 的 RC9 废除通知后缀）。未以跨版本指令序号、同文唯一性或整方法等价
单独作为变化方法词条的写入依据。最新 `formal` 完整快照含 11,618 个普通目录项（`jar-all-dispositions.tsv` 12,518 条 = 普通 11,613 + `pending_locations` 658 + `closed_without_ordinary` 247，另加 5 条 RC9 新增位点；由仓库当前 `para_tranz/jar_v3/stable/` 与 `post-display/` 组件表经 `v3_catalog.merge_manifest` 合成的 API 7,096 / 混淆 4,522 清单与 `formal` 清单逐字节一致）；模拟审阅及四 Jar 重建写入 11,027 条（API 6,647、混淆 4,380），另有 591 条待格式单审（API 449、混淆 142，其中战果评分与任务高分弹窗 3 项见[逐键暂挂台账](jar_v3_obf_score_dialog_holds.tsv)）。草稿快照回导写入 0，各批文内所述写入计数均指对应历史批次范围。

| 对账结果 | API Jar | 混淆 Jar | 合计 |
| --- | ---: | ---: | ---: |
| 保留初次试写 | 6,619 | 3,019 | 9,638 |
| 补足符号映射，整方法等价 | 0 | 242 | 242 |
| 逐点确认显示调用 | 32 | 1 | 33 |
| 确认同 Jar 搬移或原目标缺符号的显示点 | 18 | 19 | 37 |
| 补齐符号并逐点确认显示实参 | 0 | 171 | 171 |
| 补齐符号并追踪方法内数据流 | 0 | 307 | 307 |
| 确认现行存读档界面的显示路径 | 0 | 32 | 32 |
| 确认市场图例、空表、小提示和面板标签的显示实参 | 0 | 25 | 25 |
| 舰队舰船卡片状态标签 | 0 | 5 | 5 |
| 战后回收提示和选中标签 | 0 | 3 | 3 |
| AI 核心来源、通讯交付者、自动存档高亮和情报勘测状态 | 0 | 8 | 8 |
| 确认技能面板和地图导航的显示实参 | 0 | 17 | 17 |
| 战术舰船信息与战斗目标框标签 | 0 | 6 | 6 |
| 核对月度报告的节点分派与显示调用 | 25 | 0 | 25 |
| 船体插件选择器的确认、表列、提示和图例 | 0 | 24 | 24 |
| 同用途改词重译与关联高亮 | 22 | 8 | 30 |
| 审核新版合并模板与新增高亮 | 2 | 0 | 2 |
| 历史学家对话按分支核对并成组写入 | 23 | 0 | 23 |
| 货舱失稳提示前缀及句末成组写入 | 2 | 0 | 2 |
| 技能面板和船体插件提示已用专用 ASM 覆盖 | 0 | 16 | 16 |
| 管理员说明由专用 ASM 在显示边界生成 | 1 | 1 | 2 |
| 管理员比较词与数值用途，按原版保留 | 1 | 1 | 2 |
| Codex 图例、默认提示与双键后缀由专用 ASM 覆盖 | 0 | 6 | 6 |
| Codex 匹配与双键清理内部值，按原版保留 | 0 | 2 | 2 |
| 市场行星类型后缀由专用 ASM 覆盖 | 0 | 1 | 1 |
| 行星类型后缀谓词，按原版保留 | 0 | 1 | 1 |
| 确认 GUI 标签、标题及提示参数 | 0 | 34 | 34 |
| 确认 GUI 控制值或显示前覆盖点 | 0 | 7 | 7 |
| 殖民警告正文与两色高亮由专用 ASM 覆盖 | 0 | 4 | 4 |
| 人物军衔和职位缺省值由专用 ASM 覆盖 | 0 | 2 | 2 |
| 战备面板词根由专用 ASM 覆盖，保留插件参数 | 0 | 3 | 3 |
| 横轴跳跃、出口威胁与深渊任务显示 | 28 | 0 | 28 |
| 跳跃提示未读取和任务重复分支核销 | 3 | 0 | 3 |
| 复核左径分部与个人赏金的情报段落 | 35 | 0 | 35 |
| 确认殖民条件、工业提示与两项任务的直接显示实参 | 27 | 0 | 27 |
| 卢德殖民特质、工业中断及 Bornanew 的显示原子组 | 13 | 0 | 13 |
| Coureuse 情报正文，与新增阵营高亮成组 | 1 | 0 | 1 |
| 卢德翻倍段落和 Coureuse 探针指引的配套写入 | 5 | 0 | 5 |
| 确认殖民商品、开局和远程商品价格悬停 | 0 | 29 | 29 |
| 权衡设计的机库名称参数 | 1 | 0 | 1 |
| 舰船详情的战斗、后勤和舰级标签 | 0 | 76 | 76 |
| 舰船详情中停用的重复舰级行与保留英文的比较值 | 0 | 7 | 7 |
| 舰船详情的相位线圈、护盾角度和机动性由专用 ASM 处理 | 0 | 5 | 5 |
| 开局、舰队操作、殖民地和 Codex 陆战队说明 | 0 | 56 | 56 |
| 深渊异象情报正文与后续提示 | 22 | 0 | 22 |
| 深渊异象重复阶段的不可达提示 | 2 | 0 | 2 |
| 军官和技能界面、武器组与教程显示 | 0 | 49 | 49 |
| 行星交互、稳定点资源与履历、黑洞情报因子 | 27 | 0 | 27 |
| 行星交互中未读取的两个名词初值 | 2 | 0 | 2 |
| 存档完成、失败提示、开局进度、地图动作和军官显示 | 0 | 35 | 35 |
| 战斗自动驾驶、镜头、暂停和低战备消息 | 0 | 22 | 22 |
| 事件进度表标题和空态 | 4 | 0 | 4 |
| 事件进度表原版隐藏列头，保留 ID | 4 | 0 | 4 |
| 地图提示描述符演进与残骸回收表行名 | 0 | 15 | 15 |
| 保留原版存档与自动结算诊断 | 12 | 51 | 63 |
| 舰队遭遇菜单标签与悬停 | 39 | 0 | 39 |
| 舰队对非敌对势力行动的确认按钮 | 10 | 0 | 10 |
| Codex 商品价值与工业设施详情 | 0 | 7 | 7 |
| ZGR 上交科技样本的窗口标题与按钮 | 3 | 0 | 3 |
| 玩家角色页经验提示 | 0 | 9 | 9 |
| 玩家角色页的故事点正文由专用 ASM 覆盖 | 0 | 5 | 5 |
| 自动存档进度标题，写入专补新增的显示槽 | 0 | 1 | 1 |
| 战机联队技术数据卡 | 0 | 15 | 15 |
| 战机联队的相位名称显示，由专用 ASM 处理 | 0 | 1 | 1 |
| 战机联队相位名称比较值，按原版保留 | 0 | 1 | 1 |
| 武器、舰船与改装武器组的数据显示 | 0 | 53 | 53 |
| 指挥、地图、改装按钮及护盾与相位行名 | 0 | 28 | 28 |
| 殖民地和委任数额、Codex、扫描结果与虫洞提示 | 24 | 0 | 24 |
| 舰队通讯、虫洞与 Bornanew 对话及技能说明 | 22 | 0 | 22 |
| 舰队指挥教程的正文、高亮词及动态按键 | 0 | 32 | 32 |
| 指挥面板与教程增援提示 | 0 | 8 | 8 |
| 黑市、相位场、成型政体及其他提示 | 18 | 0 | 18 |
| 数据百科显示与全面进攻初始标题 | 0 | 12 | 12 |
| 数据百科船体插件表头，写入专补新增的显示槽 | 0 | 2 | 2 |
| 蓝图包成功提示的三组拼接 | 6 | 0 | 6 |
| 技能变更的 S-插件移除提示及选项 | 5 | 0 | 5 |
| 数据百科系统类型与 D-插件说明 | 0 | 3 | 3 |
| 船体插件加载默认值与 Codex 设计类型谓词，按原版保留 | 0 | 3 | 3 |
| 悬赏地图目标标签由专用 ASM 覆盖 | 1 | 0 | 1 |
| 舰船战备详情表的行名与精度档位 | 10 | 0 | 10 |
| 商品悬停的本地库存及远程买卖价格显示 | 0 | 24 | 24 |
| 战斗 HUD 旗舰指挥转移及部署提示 | 0 | 10 | 10 |
| 舰队遭遇选择器、盟军后缀及战利品标题 | 12 | 0 | 12 |
| 凿沉确认窗的标题、按钮、资源提示及经验奖励 | 0 | 10 | 10 |
| 武器分组弹窗的 Shift 提示、舰船属性行及单位 | 0 | 8 | 8 |
| 殖民物品安装条件由专用 ASM 覆盖 | 13 | 0 | 13 |
| 行星情报详情的标题、危险等级、勘测正文及表头 | 0 | 12 | 12 |
| 行星情报详情单一标题后缀局部投影 | 0 | 1 | 1 |
| 行星情报详情被覆盖的值及分类控制值，保留原版 | 0 | 2 | 2 |
| 跳跃点与虫洞的燃料正文和确认按钮 | 17 | 0 | 17 |
| 月报根标签、历史市场危险津贴及船员工资由专用 ASM 覆盖 | 5 | 0 | 5 |
| 自定义生产舰船蓝图表的规模与舰种 | 0 | 10 | 10 |
| 自定义生产舰船蓝图表的级别后缀匹配值保留原版 | 0 | 1 | 1 |
| 舰长指派悬停的 AI 核心、战斗倾向、指派后缀和共享技能区 | 0 | 18 | 18 |
| 舰长指派悬停的雇佣军官合同正文、单位与高亮 | 0 | 7 | 7 |
| 舰长指派悬停的月薪与未指派减薪 | 0 | 3 | 3 |
| 交战后战备损失的不可达事件原因，保留原版 | 1 | 0 | 1 |
| 扫描任务情报的接受与放弃按钮 | 2 | 0 | 2 |
| 中继站 Alpha 核心的说明前缀与库存后缀 | 4 | 0 | 4 |
| 技能悬停的作用范围、解锁标签、快捷键与永久提示 | 0 | 10 | 10 |
| 技能组标题与解锁描述裁剪控制值（`StandardTooltipV2$3`） | 0 | 5 | 5 |
| 武器物品提示的参数行、弹药充能、特殊伤害与开火间隔（`CargoTooltipFactory.super`） | 0 | 18 | 18 |
| 设施提示的标题后缀、建造工期与费用拼接 | 16 | 0 | 16 |
| 设施短缺图标谓词投影（`BaseIndustry.createTooltip` `#001342`） | 1 | 0 | 1 |
| 月报月末收支消息（`CoreScript.reportEconomyMonthEnd` `#000517–#000518`） | 2 | 0 | 2 |
| 势力委任标题五旧点（`FactionCommissionIntel.getName` `#001996–#002000`） | 5 | 0 | 5 |
| 市场商品悬停十三旧点（`MarketTooltipFactory$8.createImpl` `#000579–#000582`、`#000585`、`#000587–#000590`、`#000592–#000595`） | 0 | 13 | 13 |
| 活跃人物称呼四旧点（`CoreRuleTokenReplacementGeneratorImpl.getTokenReplacements` `#000492`、`#000495`、`#000506`、`#000509`） | 4 | 0 | 4 |
| 玩家经验满级倍率四旧点（`Oo0o$1.createImpl` `#003077–#003080`） | 0 | 4 | 4 |
| 仍待定位、确认用途或构建专用显示槽 | 321 | 337 | 658 |
| 非玩家殖民条件的备用高亮原文不匹配，保留 | 1 | 0 | 1 |
| 旧用途已移除、停用或被不同用途替代 | 5 | 10 | 15 |
| 原版存读档不再使用的旧界面或未挂载标签 | 0 | 31 | 31 |
| 技能、导航、插件选择器、殖民地面板、通讯详情、武器标签和凿沉界面的不可达、未读取或显示前覆盖点 | 0 | 19 | 19 |
| 快捷键及全面进攻模式内部值，按原版保留 | 0 | 6 | 6 |
| 旧片段合流，试写目标已由另一条覆盖 | 2 | 1 | 3 |
| **旧加载点合计** | **7,468** | **5,050** | **12,518** |

用旧加载点清单与最新普通写入按唯一 key 对账。未进入普通写入但已有处置的 [247 个旧点](jar_v3_closed_without_ordinary.tsv)另外列出，
其中 68 个已由专用 ASM 覆盖，其余按控制值、原版隐藏列头或诊断保留、旧用途停用、显示前覆盖或合流分类。剩余 **658 个旧点待查**：详见[待定位清单](jar_v3_pending_locations.tsv)。同文计数不作为写入依据。

- **市场商品悬停（`MarketTooltipFactory$8.createImpl`）。** [13 个混淆 Jar 旧显示点](jar_v3_obf_market_tooltip_factory8_evidence.tsv)按实际字节码序号与 `addPara`/高亮消费链接入普通目录并从待定位清单移除（不新增专用 ASM）：首 4 键构成原子审阅组 `colony-header-location`（`#000579` @53 单个 ASCII 空格 `" "`、`#000580` @67 `" 超空间内"`、`#000581` @79 `"是一个规模为 %s 的 %s 殖民地，位于"`、`#000582` @83 `"。其目前的稳定性为 %s 。"`），在保持组内非空与 `fs.common_obf.jar` 渲染器 ASCII 词界高亮的同时避免星系/星云拼接双空格；其余 9 个独立段（`#000585` @312、`#000587` @533、`#000588` @659、`#000589` @677、`#000590` @692、`#000592` @741、`#000593` @793、`#000594` @817、`#000595` @850）去除花括号并按需保留 `%s` 数量、顺序与半角空格高亮边界，相邻已写点（`#000583`、`#000584`、`#000586`、`#000591`、`#000596`）与同族 `MarketTooltipFactory$7`（`#000575–#000578`）及既有 `held` 项（含战果弹窗 3 项）原样保持。`Rc9WriteDependencies` 仅对这 13 个位点实施最窄护栏，不放宽全局 null/空白/占位符守卫。由 `Rc9BuildMain` 从同一 Windows RC9 原版前向重建基线与候选四 Jar：基线四包与原正式产物逐字节一致，候选四包仅 `starfarer_obf.jar` 的 `MarketTooltipFactory$8.class` 条目变化（13 条目标 LDC；`VerifyMarketTooltipFactory8` 规范逆写与静态 `BytecodeVerifier` 通过），其余三包与条目不变；OBF 清单 4,505 → 4,518、OBF 写入 4,363 → 4,376、API 清单 7,092 / 写入 6,643 / 暂挂 449 与 OBF 暂挂 142 不变、草稿回导 0、12,518 旧账仅该 13 键由 `pending_locations` 转为 `ordinary`（11,605 / 666 / 247）、5 条 RC9 新增键不变、`review_groups` 仅增 `colony-header-location` 四键，9 项 `Rc9BuildMain` 负控与 4 项快照缺成员负控均被拒绝。随附 JRE 以输出四包运行 LWJGL `Pbuffer(800, 600)` 7 场景 121 标签及无空格/未初始化负控离屏对照全数通过；探针输入采用代理 `SectorAPI`/`FactionAPI`/`LocationAPI`/`MarketAPI` 与 `ProbeSpec`/`ProbeCommodity`（含原版对 `"Station 6"` 名称数字碰撞的既有一致行为），尚未在完整游戏客户端实机验收。

- **活跃人物称呼 M1a 四键（`CoreRuleTokenReplacementGeneratorImpl.getTokenReplacements`）。** [四键台账](jar_v3_api_core_rule_person_honorific4_evidence.tsv)将 `#000492` @851、`#000506` @922 的 brother/sister 与 `#000495` @866、`#000509` @937 的 Sir/Ma'am 接入普通目录，分别译为「兄弟」「姐妹」「先生」「女士」。两组男女称谓各自成对受快照与构建护栏保护；共享常量池的玩家槽、同方法其余 51 键及 BaseHub 均保持。基于现行第三组 DATA 的 15 条规则、16 处消费核对写入回执；从相同 RC9 原版前向构建，基线四包与市场正式层逐字节一致，候选仅 API 目标类四条 LDC 变化，逆向校验及随附 JRE 代理正反例通过。完整客户端尚未验收，详见[说明](jar_v3_api_core_rule_person_honorific4_review.md)。

- **玩家经验上限倍率（`Oo0o$1.createImpl`）。** `#003077–#003080` 按原子组合入普通目录。两句模板保留各自 RC8 措辞，仅把 `{%s}` 改为两侧各一个半角空格的 `%s`；相邻九键继续留审。原版四包前向重建、规范逆向、离屏高亮及负控通过，详见[四键复核与重放](jar_v3_obf_player_xp_bonus13_review.md)。

- **势力委任标题（`FactionCommissionIntel.getName`）。** [五旧点与一新点](jar_v3_api_faction_commission_name_evidence.tsv)接入 API 普通目录与 `starfarer.api.jar.tiny`（补齐 `method_000500` `getName()Ljava/lang/String;`）并从待定位清单移除：`#001996`（ord 8 `' Commission'` → `' 雇佣协议'`）、`#001997`（ord 30 `' - Annulled'` → `' - 已废除'`）、`#001998`（ord 39 同）、`#001999`（ord 48 `' - Resigned'` → `' - 已解除'`）、`#002000`（ord 64 `' - Accepted'` → `' - 已接受'`）及 RC9 新增分支 `starfarer.api.jar#900003`（ord 80 `@192` `' - Annulled'` → `' - 已废除'`；经当前正式层与仓库 API 命名空间核查未冲突，独立于 OBF 同号条目）。三处同文 `' - Annulled'` 按指令序号独立写槽（非按常量池批量替换），保留月报 `#002002`（`reportEconomyTick`）、`getSortString()`（`"Commission"`）、`UPDATE_PARAM_ACCEPTED` / `UPDATE_PARAM_ANNULLED`、`node_id_fleet` / `node_id_stipend_` 及既有 591 条待审 payload（API 449 / OBF 142）；审阅原子组 `faction-commission-name` 与 `Rc9WriteDependencies` 同步阻止少分支及缺失前导 ASCII 空格（含缺失或 NBSP）的写入，并覆盖 `CP 错锚` / 重复序号反例。由 `Rc9BuildMain` 从同一 Windows RC9 原版前向重建四包，仅 `FactionCommissionIntel.class` 的 6 条目标 `LDC` 变化，规范化逆向比对与其余三包逐字节一致（API 清单 7,092 / 写入 6,643、OBF 4,505 / 4,363、草稿回导 0、12,518 台账仅目标 5 条由 `pending_locations` 转为 `ordinary` 成为 11,592 / 679 / 247、RC9 新增键表仅增 `API#900003` 总 5 条）；直接以候选输出四包（非 classpath 覆盖）通过真实 `StarfarerSettings`、LWJGL 离屏 9 组阵营 HUD/列表/详情/星图提示与窄宽布局及 `SDResolution` 崩溃通知接续 `@48` 收尾态校验（未实机游玩）。

- **舰队和任务对话、技能说明。** [22 个 API 显示点](jar_v3_api_dialog_skill22_evidence.tsv)包括两句失败提示、八段虫洞对话、四处 Bornanew 任务提示、七条技能及一条教程。任务提示按阶段分支区分重复正文；联队伤害的槽位跟随实际伤害系数，未写入 RC9 新增的导弹耐久槽。仅补三个技能类及各自的说明方法映射。[另外七处](jar_v3_api_dialog_skill22_holds.tsv)因第三方替换插件会接收整段英文或新版高亮需配套定位，继续待查。
- **指挥和战地维修的技能说明。** [5 个 API 普通点](jar_v3_api_skill_percent5_evidence.tsv)已从格式待审转为写入。原版技能定义加载对应效果类，说明方法直接返回字面正文，`StandardTooltipV2` 将它交给描述标签和高亮。保留 50%、5% 及 30-40% 的两个端点，并补足 RC9 原版的战备上限说明。只对精确登记的显示位点支持无符号百分比范围，不放行普通格式串。两版随附 JRE 分别在原版、基底和新层调用五个内置效果各四次；四 Jar 前向重建只改五个类的 5 个 LDC，逆向校验指令和帧相同。未检查实机换行。
- **技能悬停。** [十个显示点](jar_v3_obf_skill_tooltip_evidence.tsv)覆盖单项及双项作用范围、正常和 Codex 的两类解锁标签、数据百科快捷键及永久技能说明。四个原子组的九条撤票均被拒绝；两侧各跑 14 个代码切片与 10 个真实标签离屏对照。作用范围的全角冒号后保留半角空格，永久高亮词两侧也保留半角空格。

  [五键结案台账](jar_v3_obf_skill_tooltip_5keys_evidence.tsv)接入 `SkillTooltipHeaderDisplayPatch`，仅在 `StandardTooltipV2$3#createImpl(Z)V` 的相等默认显示支路（`@655` 与 Codex `@669` 后插入无栈帧干扰的 `cn$skillGroupHeader`）将 `Level <整数>` 与 `Mastery` 投影为「等级 <整数>」「精通」，保持原值与定制分支；`#004715`、`#004717` 归入 `asm`，`#004716`（`@562 equals`）与 `#004726`、`#004729`（`HULLMOD_UNLOCK` / `ABILITY_UNLOCK` `@1395` / `@1560 endsWith(".")` 裁剪谓词）保留原版控制字面量归入 `internal_control`。`post-display/starfarer_obf.jar.tsv` 八处下游普通绑定（`#004724`–`#004725`、`#004727`–`#004728`、`#004740`–`#004743`）随两条注入指令同步后移 `+2`，10 个普通显示点均已写入（该批次 OBF 总计 4,345、API 总计 6,627、草稿回导 0）。

  [其余 16 个暂挂点](jar_v3_obf_skill_tooltip_holds.tsv)保持 `pending_locations`。按 RC8／RC9 原版与重编译产物对照，16 处原版序号（`686`–`2511`，`ops=2948`）在 `formal` 均同步后移 `+2`（`688`–`2513`，`ops=2950`）：`#004718`–`#004719` 写入 `local 34` 后进入 5 条可达 `isLevelBased()` 支路共 8 处 `ALOAD 34`（旧记「六处」未区分 `@1901 CHARACTER_STATS` 已被 `@1628`/`@1897 -> @2462` 跳过，且 `SHIP` 在 `Codex` 存在省略 `local 34` 的非对称支路）。

  10 个逗号（`#004720`–`#004723`、`#004730`–`#004735`）均为正文标签前缀 `", " + desc + " "` 且每对的第二处为 `CODEX_TOOLTIP_MODE` 替换标签，其中 `@935/@1136/@1812/@2091/@2373 appendLabel` 先于 `renderer.Ø00000` 高亮、4/5 条 Codex 支路未再调用 `ø00000(true)`。`LiteralUseEvidence` 在 RC8 原版、RC9 原版与 RC9 预处理后各追到 5 处普通构造器和 5 处 `createSmallInsigniaLabel`，每处均经 `StringBuilder` 到达标签。RC8 该类的 11 条 `", "` 中，同值序号 0 的 `Utf8 #0585` 已无加载点；序号 1–10 的旧常量与影子键已逐一核实，详见暂挂表。例如 `#004720` 对应序号 1、`Utf8 #0976`、同版 `@899`，旧汉化 Jar 实际加载 `，`。这只证明 RC8 来源，不按同序号把普通标签与 Codex 替换标签自动绑定到 RC9。

  `#004736`–`#004739` 仅在 Codex 且 `reqPoints>0` 时拼接前置条件并将原数字作为单一高亮目标，存在与天赋名重数字碰撞及折行布局缺口，16 项均尚未运行离屏或实机正反例。

  由 `Rc9BuildMain` 从同一 Windows RC9 原版完整前向重建四 Jar，对照上一版正式产物：`starfarer.api.jar`（3,688 项）、`fs.common_obf.jar`（124 项）与 `fs.sound_obf.jar`（26 项）全部条目逐字节一致，`starfarer_obf.jar`（2,957 项）仅 `StandardTooltipV2$3.class` 变更；静态 `BytecodeVerifier` 与 [Release 525 审计探针](../../jar_pre_processing/src/test/resources/v3/VerifyRelease525.java)通过（`ops=2950`，5 键与 16 hold 与 10 普通写一致），随附 JRE 在 `-Xverify:none` 下通过[标准与 Codex 离屏探针](../../jar_pre_processing/src/test/resources/v3/SkillTooltip5KeysReplayProbe.java)（含匹配／错级自定义分支、永久技能及中英文句点裁剪），尚未实机游玩；技能前置条件与 API `#001342` 不在本批范围。
- **中继站 Alpha 核心说明。** [四个显示点](jar_v3_api_waystation_evidence.tsv)分别绑定已指派与短前缀、父提示和图标子容器的同文库存后缀；[两个维护费显示点](jar_v3_api_waystation_upkeep_evidence.tsv)（`#001607`、`#001609`）在 `%s` 与中文句号间补充半角空格（`维护成本降低 %s 。`），保留原句号、前后缀、图标布局路径、颜色与实参来源，不改全局渲染器及其他位点。四 Jar 从同一原版前向重建只改变 `Waystation.addAlphaCoreDescription` 的两条对应 LDC（指令 34、72），其余条目与三包字节一致。正式层与候选层各 32 组原生离屏对照（4 种模式、230/480 px、25%/63%/5%/100% 四个倍率）确认正式层无高亮而候选层均精准高亮百分比；候选层 120–500 px（步长 4 px）横跨扫描通过 766/768（140 px 及以上全数通过，仅 136 px 图标窄栏因 `25%` / `63%` 跨行折断漏亮）。[同簇暂挂与未收录位点](jar_v3_api_waystation_upkeep_cluster_holds.tsv)（`BaseIndustry` 11 项暂挂、17 项待核及 `Waystation` Beta/Gamma 未映射字面量）按键保留，未作核销；待实机验收。
- **API 能力消耗提示。** [14 个待格式显示点](jar_v3_api_ability_cost14_evidence.tsv)（`DurationAbilityWithCost2.createTooltip` 6 个、`ToggleAbilityWithCost.addCostTooltipSection` 8 个）移除 `{}` 并为句末与低战备负高亮补充半角空格，新增 5 个审阅原子组，5 个缺成员反例均被 `v3_snapshot` 拒绝；API 写入由 6,597 增至 6,611、混淆 Jar 保持 4,345、API 待格式由 471 减至 457，草稿回导写入 0。`Rc9BuildMain` 从同一 RC9 Windows 原版完整前向生成四 Jar，三包逐字节不变，`starfarer.api.jar` 的 3,688 个 ZIP 条目仅 `DurationAbilityWithCost2.class`（6 个 `LDC`）与 `ToggleAbilityWithCost.class`（8 个 `LDC`）变更，其余指令与 `StackMapTable` 帧一致；[3 个逐键待人工项](jar_v3_api_ability_cost_holds.tsv)继续保留英文原样并留在待审：`#000934`、`#000935` 为 `fuelCostMult>0 || crCostMult>0` 下的不可达死分支，`#001118` 因原版单 `%s` 实参数组错传 `[fuelCostMult, crPercent]` 且相邻 `#001117` 无标点，不修改旧原版逻辑。RC9 随附 JRE 配合兰亭黑体与 `StandardTooltipV2Expandable` 在 230 px 与 480 px 下完成 40 组离屏对照（含 `GenerateSlipsurgeAbility`、`ReversePolarityToggle`、等值与低战备警告），尚未实机游玩。
- **基础工业设施提示（`BaseIndustry.createTooltip`）。** [16 个待定位显示点](jar_v3_api_base_industry_create_tooltip_evidence.tsv)按实际字节码与消费点接入普通目录并从待定位清单移除：`isIndustry` / `isStructure` 标题后缀 2 处（`#001312`–`#001313`）、`QUEUED` 分支 4 处（`#001323`–`#001326`，修正「 建造时常。」为「完成建造。」）、建造中分支 4 处（`#001328`–`#001331`，补全 `more` 为「还需 %s 」），以及 `UPGRADE` / `ADD_INDUSTRY` 费用与工期分支 6 处（`#001332`–`#001337`，移除 `{}` 并将「建成完毕」修为「完成建造」）。上述 16 项同步兑现了[中继站同簇台账](jar_v3_api_waystation_upkeep_cluster_holds.tsv)中的 16 条 `PENDING` 位点（同簇 11 项 `HELD` 与 Waystation Beta/Gamma 未映射字面量维持不变）。新增 3 个审阅原子组（`industry-queued-build`、`industry-under-construction`、`industry-build-cost`），7 个缺成员反例均被 `v3_snapshot` 拒绝；API 写入由 6,611 增至 6,627，待格式保持 API 457 / 混淆 142，草稿回导写入 0。随后接入 `BaseIndustryShortageDisplayPatch` 结案 `#001342`（详见[短缺谓词记录](jar_v3_api_base_industry_create_tooltip_holds.tsv)），在 `createTooltip@907–908` 插入 `cn$isShortageDesc(String)Z`（保留空值分支与英文 `contains("shortage")` 语义，同时匹配 `#001360`「全面短缺」与 `#001361` 后缀「 短缺」），`#001342` 保持禁用普通写并由 `Rc9WriteDependencies` 锁定 `#001360` / `#001361` 两个中文模板；同方法下游普通位点 `#001343`（`977 -> 976`）与 `#001344`（`1109 -> 1108`）各 `-1` 重绑，不扩大至无关说明且 `PopulationAndInfrastructure` 原样保留。`Rc9BuildMain` 从同一 RC9 Windows 原版完整前向生成四 Jar，对照第 3 批正式产物：`starfarer_obf.jar`（含 `StandardTooltipV2$3.class` 与 `CargoTooltipFactory.class`）、`fs.common_obf.jar` 与 `fs.sound_obf.jar` 全部条目逐字节一致，`starfarer.api.jar` 仅 `BaseIndustry.class` 变更（`createTooltip` 1,139 → 1,138 条指令，仅 `@907–908` 替换且尾部 `-1` 一致）；静态 `BytecodeVerifier`、5 项 `BaseIndustryShortageDisplayPatchTest`（含 `URLClassLoader` 链接）、`VerifyRelease525` 与随附 JRE 56 组原生离屏对照（含 20 项 `DIM_RED` 图标正反例与 36 项既有布局回归）全部通过，尚未实机游玩。
- **任务行动提示（`BaseHubMission`）。** 普通显示点 `#005035` 独立处理，`#005040`–`#005042` 为不可拆分的瘫痪提示原子组；分别撤去三键中的每一键均被回导拒绝。保留 `%s` 与中文句号之间的半角空格以维持危险度高亮，补足「至少」并修正行动人数语义。API 实际写入 6,627 → 6,631，混淆 Jar 保持 4,363；12,518 条旧账顺序及非目标值不变。四 Jar 从同一 Windows 原版前向重建，仅 `BaseHubMission.class` 的四条对应 LDC 改变，其他指令与常量语义保持。原版、现正式、同源基底及候选各通过 14 个原生离屏场景，核对文字、高亮位置与颜色；探针使用代理市场和产业并覆盖人数计算，不能代替真实任务与实机游玩。
- **月结收支情报消息（`CoreScript.reportEconomyMonthEnd`）。** [2 个显示点](jar_v3_api_month_end_intel_evidence.tsv)（`#000517` `@248` `"Monthly income: "` -> `"每月收益： "`、`#000518` `@260` `"Monthly expenses: "` -> `"每月支出： "`）在 Tiny 补入 `method_000091` 后经普通绑定接入目录并从待定位与留审表移除，去除 RC8 末尾孤立 `{` 并保留全角冒号后单个半角空格 `U+0020`；由 `core-month-end-intel` 原子组同审，分别撤回任一键均被 `v3_snapshot` 拒绝。独立 12,518 对账仅 `#000517` / `#000518` 由 `pending_locations` 转为 `ordinary`，API 写入 6,631 → 6,633（含 `BaseHubMission` 四条等既有写入不变）、混淆 Jar 保持 4,363、595 条 `held`（API 453 / 混淆 142）逐字节不变、草稿回导 0。由 `Rc9BuildMain` 从同一 Windows RC9 原版完整前向重建四 Jar，除 `starfarer.api.jar` 仅 `CoreScript.class` 变更外，其余三包全部条目逐字节一致；`CoreScript.class` 通过 `BytecodeVerifier`，逆写 `@248` / `@260` 两条 LDC 后规范字节码与基底完全一致（`308` 条指令、`@257 IFGE` 与 `@266` 负色槽不变）。使用候选真实四包（无 classpath 类覆盖）、基底真实四包及无空格负控四包直接运行原生 LWJGL `Pbuffer(700, 190)` + `TextPanelAPI` 离屏探针：候选包在 `insignia21` 与 `defaultFont` 双字号下正（`+12,345`）、零（`0`）、负（`-12,345`）均精确命中 `12,345¢` / `0¢` 高亮及对应 `RGB(255,210,0)` / `RGB(255,100,0)` 色槽并保持 `creditsAfter`、`INCOME_TAB`、`income_report`、图标与正负音效控制，`tutorial` 静默退出（`0` 条消息），`settings=null` 负控按预期 NPE 退出，无空格对照（`每月收益：` / `每月支出：`）则复现高亮完全丢失（`hit=""`）；非实机游玩。
- **酒吧商品收购事件（`BaseGetCommodityBarEvent.showTotalAndOptions`）。** [四个格式留审项](jar_v3_api_commodity_show_total_evidence.tsv)（`#002265` ord 47、`#002267` ord 76、`#002269` ord 103、`#002271` ord 145）原本已在 `ordinary` 目录与 `post-display` 绑定，仅因 RC8 旧花括号被格式守卫拦截；本次未改动 `pending_locations`（保持 684）与通用守卫。移除四处 `{}` 后，`#002271`（`总价为 %s 。你有 %s 可用。`）在首个 `%s` 与中文句号间保留恰一个 ASCII 空格，以维持 `fs.common_obf.jar` 渲染器词界与首槽总价（含不足时负色）高亮（无空格反例会丢失首槽高亮并在等额时错位高亮第二处）。四键归入原子组 `commodity-bar-show-total` 并由 `Rc9WriteDependencies` 最窄护栏校验；撤去任意单键、错误格式、双空格、非 ASCII 空格或无空格反例均被拒绝。API 实际写入 6,633 → 6,637，API 待格式 453 → 449，混淆 Jar（4,363）与 12,518 条旧账、相邻 `#002254` / `#002266` / `#002268` / `#002270` 及其他回执均不变。`Rc9BuildMain` 从同一 Windows RC9 原版前向重建四 Jar，仅 `BaseGetCommodityBarEvent.class` 的四条 LDC 变化，其余类与三包逐字节一致；随附 JRE 完成 27 组容量（燃料／船员／货物 `0`、`1`、`1.9`、`2`、`47`、`1234`、负值）与价格（零价、负价、等额、足额、不足、截断及 `qty=0`）真实四包离屏对照，尚未在完整客户端实机游玩。
- **武器物品提示（`CargoTooltipFactory.super`）。** [18 个普通显示点](jar_v3_obf_weapon_tooltip18_evidence.tsv)按实际字节码与消费点接入混淆 Jar 普通目录并从待定位清单移除：`n3<=0` 装配点默认 `n/a`（`#004253` @150）、光束精确度 `Perfect`（`#004263` @428）、MIRV 三处逗号分隔（`#004269`–`#004271`）、光束／软幅能后缀（`#004272`、`#004275`）、安装类型逗号（`#004279`）、属性视作类型前后缀（`#004284`–`#004285`，组 `weapon-tooltip-counts-as`）、`damage_special` 特殊伤害（`#004290`）、有限弹药／充能数与无幅能前缀（`#004296`–`#004297`、`#004299`–`#004300`，组 `weapon-tooltip-limited-ammo`）以及投射物／脉冲光束开火间隔与秒数（`#004309`、`#004311`–`#004312`，组 `weapon-tooltip-refire-seconds`）。3 个新增审阅原子组的 9 个缺成员反例均被 `v3_snapshot` 拒绝；混淆 Jar 普通目录增至 4,505 条、普通写入由 4,345 增至 4,363、API 写入保持 6,627、草稿回导写入 0，既有 `StandardTooltipV2$3` 技能组标题五键与下游 `+2` 绑定完整保留。[2 个不可达比较分支旧点](jar_v3_obf_weapon_tooltip_compare_unreachable2_evidence.tsv)（`#004286` @1168 `Ordnance points` 与 `#004288` @1211 `Range`）因方法入口 `@0 ACONST_NULL / @1 ASTORE 3` 覆盖 `o2=null` 且无跳入/异常入口，经控制流与常量空传播静态验证严格不可达，按 `overwritten_or_unused` 核销结案；[RC9 新增不可卸载分支 `@170 n/a`](jar_v3_obf_weapon_tooltip_rc9_candidates.tsv)独立登记并严格保持英文原样，不与 `#004253` 混用。`Rc9BuildMain` 从同一 Windows RC9 原版完整前向生成四 Jar，对照上一版正式产物：`starfarer.api.jar`（3,688 项）、`fs.common_obf.jar`（124 项）与 `fs.sound_obf.jar`（26 项）全部条目逐字节一致，`starfarer_obf.jar`（2,957 项）仅 `CargoTooltipFactory.class` 变更且 `StandardTooltipV2$3.class` 逐字节不变（`VerifyRelease525` `ops=2950` 与静态 `BytecodeVerifier` 通过）；随附 JRE 完成 9 组三端原生重放（36 处基线→候选行差分，18 个存活显示点与 RC9 `@170 n/a` 保持、实时 `compareMode` 代理调用为 0），尚未实机游玩。
- **特定目标扫描任务情报。** [两处按钮和六处待核正文](jar_v3_api_analyze_entity_evidence.tsv)按 `AnalyzeEntityMissionIntel` 的状态分支定位。只改「接受」「放弃」标签；既有按钮身份对象和快捷键 20／22 保持。四 Jar 前向重建仅改目标类的 2 个 LDC，逆还原后指令和帧不变。原生离屏对照 12 组状态、宽度与名称，其他段落和参数相同；自定义名称含裸 `%` 时仍复现原版格式器异常。六处正文涉及两种主语、目标冠词和第三方语法，继续暂停。未执行确认后的任务逻辑。
- **玩家角色页经验提示。** [9 个普通点](jar_v3_obf_player_xp_evidence.tsv)覆盖满级和未满级的等级、经验、下一级技能点及额外经验标题。同文的延期奖励片段保留，满级译文不写死经验阈值。三个审阅组分别校验整组写入，8 个撤票反例均被拒绝。两版随附 JRE 验证五组实际消费分支、数字格式与高亮；省去半角空格会丢失高亮。四 Jar 前向重建仅改变提示类的 9 个 LDC，逆还原后指令和帧一致。[五个故事点片段](jar_v3_obf_player_xp_story_evidence.tsv)由专用 ASM 合并为中文正文，只在 `addPara` 消费前匹配完整原生模板，未知文本原样通过。不改共享 `Misc.STORY`、等级经验、插件的每级故事点数量或高亮参数。后续「额外经验」标题绑定从指令 217 迁至 223，译文不变。两版随附 JRE 各通过 24 组代码切片对照。四 Jar 前向重建只改变该提示类，逆还原六条新指令及其栈帧后整类一致，其余 ZIP 条目逐字节相同。未验证实机布局。
- **ZGR 上交科技样本。** [3 个普通点及 2 个预览暂挂点](jar_v3_api_zgr_turn_in_evidence.tsv)分别定位到标题及确认／取消实参、监听器内的赏金格式片段。前向重建仅改变 `ZGRTurnIn.selectSellableItems` 的 3 个 LDC，保留货舱、监听器、按钮身份及布局宽度。随附 JRE 执行真实生产方法，15 组原生离屏赏金预览一致，其中 3 组保留原生格式化异常。英文基底和诊断译文均出现势力名称中同字数字抢占声望高亮、裸 `%` 触发格式化异常，因此两片段不写。未执行完整货舱交易。
- **舰队非敌对确认框。** [10 个按钮标签](jar_v3_api_fleet_confirmation10_evidence.tsv)按五个选项枚举分别绑定确认和取消，成对审阅，任意单项缺失都会被拒绝。四 Jar 从同一原版前向重建，逆还原目标类的 10 条 LDC 后连同帧等元数据与输入层一致，其余三 Jar 字节相同。随附 JRE 以英语势力和自定义中文势力共重放 10 个注册与关闭场景：确认回传原文标题和原枚举，取消不触发选择，动态正文保持不变。尚未实机验证进入条件、弹窗渲染或故事点确认框；10 个相邻正文片段继续待查。
- **舰队指挥教程。** [32 个混淆包显示点](jar_v3_obf_fleet_command_tutorial32_evidence.tsv)组成 11 对正文与高亮词、5 对动态按键拼句。按展示调用、页槽和样式槽区分同文，不改教程阶段、按键读取或指令分派。[两处暂挂](jar_v3_obf_fleet_command_tutorial32_holds.tsv)是原版正文和「部署点」高亮失配，不计退役。
- **黑市、相位场、成型政体及其他提示。** [14 个 API 显示点](jar_v3_api_market_phase14_evidence.tsv)包括黑市六档嫌疑提示、三段相位场说明、成型政体标题和数值行、蓝图重复学习、非商品扣押及打捞窗口标题。嫌疑阈值、战备分支、扣押逻辑、打捞监听器和数值来源保持；四 Jar 重建仅改 6 个 API 类的 14 个 `LDC`，精确逆写通过，其余三包逐字节不变。[相位锚点、相位场及自动化禁装](jar_v3_api_phase4_evidence.tsv)另补 4 处。相位场倍率正文与固定高亮须同时审核，拒绝部分审核；定向夹具以真实高亮匹配器核对 360 组，完整重建只改变 3 个 API 类的 4 个 `LDC`，另外三包逐字节不变。未实机。
- **悬赏地图目标前缀。** API `#004976` 保留英文模型标题 `Target: `，专补只在军事和地下悬赏的原版地图标签显示「目标: 」。原样截断、标签集合、情报名和排序仍使用原版值，第三方悬赏和面板保持原行为。同号混淆 Jar 词条属于舰队限制，不改。随附 JRE 离屏对照三种 Windows 字体：每种 56 个可配对用例中 12 个只改标签，44 个完全一致；另核对了原版标记构造、点击情报及同级排序。两处普通词条随同一指令节点重绑，译文不变；完整战役待实机。
- **相位场动态数值高亮。** [3 个已绑定正文](jar_v3_api_phase_spacing_evidence.tsv)只在紧贴全角标点的格式槽后加入半角空格；不换绑定、不改数值来源、顺序、颜色或显式断行。真实标签与高亮器按兰亭、宋体、综艺及两种中文断行状态对照：280–720 px 共 14,256 个数值槽，原版与修正稿皆完整命中，修正稿恢复原来漏亮的六个槽位。30–180 px 的极窄对照有 71 个原版命中而修正稿漏亮的例子；另有原版本身在 40 px 漏亮的例子，自动折行随字体和宽度变化。四 Jar 重建只改 `PhaseField` 的 3 个 `LDC`，精确逆写通过，待实机。
- **技能变更时的 S-插件移除面板。** [5 个显示点](jar_v3_api_smod_removal5_evidence.tsv)涵盖警告正文与负色高亮、舰名拼句与复选框费用后缀。两个配套组拒绝部分审阅。随附 JRE 对照真实显示、回调及清除方法：默认最低装配点、选择第二项、标签相同、无选择及重复 ID 的分支仍以原对象和插件 ID 操作。三字体分别验证 200–700 px 的 23 个宽度和两种中文折行开关，终稿高亮完整且不误染。四 Jar 重建仅改一个 API 类的 5 个 `LDC`，逆写通过；完整战役的技能重分配待实机。
- **数据百科系统类型与 D-插件说明。** [4 个普通点](jar_v3_obf_codex_display4_evidence.tsv)含 3 个旧键和 1 个高亮配套新键。仅替换系统类型标题、默认「特殊」及全面修复说明与高亮，行业同文与新版零件维修分支不动。原版最后一段格式化与高亮指令对照验证全角标点前的半角空格，保留 MOD 动态名称。两组部分审阅均拒绝写入；四 Jar 重建只改 `CodexDetailPanel` 的 4 个 `LDC`，逆写通过；未实机。
- **蓝图包学习提示。** [6 个正文片段](jar_v3_api_blueprint_package6_evidence.tsv)按舰船、武器、战机的计数来源与消息调用配对，拒绝单译半句。保留「已全部掌握」分支、数字高亮、学习调用、音效及 RC9 新增的 Codex 解锁尾段。真实方法在原版、前一合包和当前合包的随附 JRE 中分别跑 27 种计数组合、54 次学习及重复学习调用；本夹具未执行解锁写盘。四 Jar 重建仅改一个 API 类的 6 个 `LDC`，逆写通过。未实机。
- **指挥面板与增援提示。** [8 个混淆包显示点](jar_v3_obf_command_panel8_evidence.tsv)包括增援教程正文及高亮、三个计数标题和三个按钮。正文、高亮和实际增援按钮同审，6 种部分审批都拒写；教程箭头仍取按钮对象，部署、指挥与撤退按对象分派。四 Jar 重建仅改两个混淆类的 8 个 `LDC`；精确逆写通过，另三包逐字节不变。未实机。
- **全面进攻初始标题与数据百科。** [双版逐槽对照](jar_v3_obf_full_assault_evidence.tsv)确认 RC8 曾将输入 `#004574` 与精确谓词 `#004934` 双写为同值。RC9 保留这对活跃英文控制值，首次渲染用自己的旧 key `#004935` 写「全面进攻！」，启用及关停标题沿用现有绑定，撤退走原另一分支。另迁 [11 个数据百科显示点](jar_v3_obf_codex11_evidence.tsv)：说明、战备标签、势力徽标悬浮与船体插件表行名。初始标题与 11 个显示点的重建只改两个混淆类的 12 个 `LDC`。[两个船体插件表头](jar_v3_obf_codex_hullmod_table_evidence.tsv)由专补隔离列标题，在创建和测量控件前按索引与英文锚匹配；原英文列 ID、随机调用、列宽和排序配置不改。两个旧 key 各自通过普通快照写入显示槽，错绑拒绝；完整重建只改两个目标混淆类，既有落点序号不变，ASM 逆归一化、实际方法投影和 RC9 随附 JRE 链接通过。[周边未成组高亮和市场构造参数](jar_v3_obf_codex11_holds.tsv)继续挂起。未实机。
- **船体插件的默认设计类型。** `#003677`、`#003678` 保留加载值 `Common`，`#002419` 保留 Codex 小写比较条件。专补只在改装列表第 1 号设计类型列把精确的 `Common` 显示为「普通」，颜色、排序和筛选仍使用原值；显式第三方「普通」保有原 ID 和 Codex 可见性。四 Jar 前向重建仅改变混淆 Jar 的 `SpecStore`（恢复两个原版 LDC）和改装行；两套随附 JRE 按原版对照 7 种输入和 147 组筛选分支。蓝图库、蓝图物品提示和技术筛选标签不在此补丁范围内，实机待验收。
- **市场、货舱和战斗消息格式。** [14 个已绑定点](jar_v3_obf_complete_format14_evidence.tsv)修整现有译稿，保留运输上限、额外补给日耗、舰名与船级的变量及原分支；改装超舰数的前后段同组审阅。三个批次合并回放草稿零写入，模拟审阅新增 68 个写入，34 个半组审阅反例均拒写。四 Jar 重建后，只改 7 个 API 类的 22 个 `LDC` 和 9 个混淆类的 46 个 `LDC`；逆还原通过，另外两包字节相同。未实机。
- **危险等级与舰船上限拼句。** [两个原子组](jar_v3_obf_dependent_format5_evidence.tsv)共放行 2 条已绑定格式，并替换 3 个配套片段。危险等级的槽位依次为维护倍率与人口增长点数，单数与复数均明确写「点」并保留原惩罚后缀。舰队通知显示的是舰船数量上限，唯一 `%s` 仍为额外补给日耗。原判定、计时和高亮实参不变。JDK 验证五个拼句样例；8 种部分审阅全部拒写且不覆盖现有回执。四 Jar 重建只变化两个混淆类的 5 个指令，逆还原通过，另外三包字节相同。未实机。
- **按钮标题与防御行名。** [28 个混淆包显示点](jar_v3_obf_buttons_and_defence28.tsv)包括 20 个按钮或复选框标题和 8 个护盾／相位行名。指挥、地图、武器组及改装动作仍按原按钮对象或勾选状态分派；保留自动装配、恢复、维修路径及费用逻辑。三对同文防御行按各自分支和同一接收字段绑定，不改护盾判定、数值或无防御的 `---`。四 Jar 重建只改 5 个混淆类的 28 个指令，逆还原通过。旧「每充能秒数」「发射周期」的两次死赋值在读取前被覆盖，原版及重建包通过 CFG 检查，不改活跃标签。战后恢复画面的[两个同文点](jar_v3_obf_recovery_mode_holds.tsv)一个是模式按钮，一个是独立标签；待复制存档定向核对选择集及故事点费用，未核销。
- **殖民地、委任与工具提示。** [24 个 API 显示点](jar_v3_api_intel_and_tooltip24_evidence.tsv)按双版分支和消费点建立绑定。保留 Kanta 两种保护模式及其高亮实参、基础产业退款和月收支的数值来源、势力委任赏金与津贴模式。四个扫描结果只写判定后的正文，扫描逻辑不变。虫洞锚的燃料实参顺序不变。草稿回导零写，模拟审阅只新增这 24 点；四 Jar 重建只改变 9 个 API 类，指令逆还原通过，另三包字节相同。未实机。
- **独立正文、后勤容量和教程格式。** [API 的 108 处](jar_v3_api_display_format108_evidence.tsv)分为 92 处悬停正文、16 处文本面板正文；内置显示链按原实参数组格式化，生成标签后照原样高亮。修整 `%s` 旧标记及与原文不符的表述，保留槽位顺序、数值来源和颜色。混淆 Jar 另修 [8 处后勤容量和 13 处教程](jar_v3_obf_format_logistics_tutorial21_evidence.tsv)、[7 处情报金额与时限](jar_v3_obf_format_intel7_evidence.tsv)，保留原按键动作、分页、固定高亮和补给实参。同文情报按各自的正文调用和高亮数组区分。草稿回导为零，模拟审阅新增 136 个写入；以前的写入清单逐条不变。四 Jar 重建只改 59 个 API 类的 108 个 `LDC` 和 7 个混淆类的 28 个 `LDC`，其余两 Jar 逐字节一致。未实机；需拼接、复用标签或相邻高亮未闭合的候选不放行。

- **武器、舰船与改装武器组。** [53 个普通点](jar_v3_obf_stats_tooltip53_evidence.tsv)覆盖武器数据 40 条、舰船预部署提示 10 条、改装武器组 3 条。RC8、RC9 原版、专补后分别核对表格标签、段头和舰船状态标签；射程、装配点、峰值、回充等重复文本按重载、数值来源和分支区分，保留行列、颜色、数值和控制指令。草稿回导写 0，模拟审阅新增写 53；四 Jar 重建只改 3 个混淆类的这 53 个 `LDC`，反向还原后 ASM 字节一致，另外三 Jar 逐字节不变。7 条还会参与 `travel speed`、`maneuverability` 或 `Shield arc` 行名判断，暂留待定向对照：`#004286`、`#004288`、`#004690`、`#004691`、`#004692`、`#004693`、`#004696`。同族的存在性分支、疑似死赋值或拼接片段仍另行核对。未实机。

- **战机联队技术数据卡。** [17 个旧点](jar_v3_obf_wing15_evidence.tsv)对照 Codex 及货舱提示构造路径。标题和 14 个行名经独立文本参数进入标签，数字、行坐标与相位分类保持；补齐 `class_000214.method_000373` 的 RC9 Tiny 绑定。`#002161` 保留活跃英文比较，`#002159` 由专用 ASM 在表格行显示边界写「相位线圈」。缺省系统保留防御类；内置 `phasecloak` 的英文和汉化名归入同一防御分支，第三方异 ID 的同名和异名沿用原分类及显示。保留原取值顺序、行坐标和空值行为。随附 JRE 对照 80 次实际指令切片调用；完整构建只改变一个混淆类，5 个既有普通点按同一指令节点重绑，15 个译文回读不变。完整类按游戏的验证参数链接成功，未实机。

- **舰队遭遇菜单。** 已核对 [39 个 API 点](jar_v3_api_fleet_options39_evidence.tsv)（36 个标签、3 个悬停），两版的标题与 [原生消费链](jar_v3_api_fleet_options39_native_chain.tsv)均把选项枚举作为独立数据实参；22 处重复原文以枚举、调用重载和条件定位，不按出现顺序对齐。内部 `no` 谓词、未确认的整句与合流槽等 [43 个候选](jar_v3_api_fleet_options39_holds.tsv)仍待核对。本地草稿回导为零；模拟审阅后完整四 Jar 写入 API 6,258、混淆 3,972 条，归档只改 `FleetInteractionDialogPluginImpl` 的 39 个 `LDC`，另外三 Jar 逐字节一致。未实机。

- **GUI 显示参数。** 按两版方法、指令和消费点核对 [47 个旧点](jar_v3_gui47_decisions.tsv)，批准 [34 个普通写入](jar_v3_gui47_writes.tsv)，其中 6 个需要[合并 Tiny 增量](jar_v3_gui47_mapping.tiny)。普通写入涉及 19 个类，核对三个高亮家族（「可用」「模拟战斗」「联络」）和配对正文保持一致。贸易裸 `%` 高亮实参、6 个英文谓词或正则、1 个显示前覆盖点均保留。战备事件的单日后缀 `#004567` 改为 ` 天前`，复用调用端已拼入的数字；与前一合包对照，仅该加载点变化，「过去 7 天」分流不变。未逐项实机。

- **API 正文、高亮和动态拼接。** [13 处旧落点](jar_v3_api_review_group13_evidence.tsv)组成五组：玩家／非玩家的卢德殖民特质说明、设施名称提示、工业中断天数、Bornanew 遗物情报。沿用 Tiny，保留原有颜色、天数、动态星系名和分支；非玩家备用高亮槽的 `removed` 在固定正文中不会命中，读回原值。API 快照启用[原子组](../../para_tranz/jar_v3/README.md)，五组分别缺一条的全量快照均拒绝覆盖输出；四 Jar 重建仅改 3 个 API 类，反向还原 13 个 LDC 后归一一致。Coureuse 情报正文与「霸主」高亮见[原子组证据](jar_v3_api_coureuse_hegemony.tsv)：正文保留旧 key `#004819`，此前未收录的第 0 号高亮槽分配 `#900002`。缺任一条的快照拒绝输出；兰亭高亮匹配器通过 422 次显示宽度／换行设置对照。全量重建仅变目标类，逆还原两个 LDC 后与上一批一致，原阵营 ID 和取色不变。

- **卢德翻倍和 Coureuse 探针。** [5 个 API 旧点](jar_v3_api_dependent_evidence.tsv)接入普通写入，依赖既有词条，保留各自 Jar 的 key。卢德四处同审，正式构建确认两条介词译文都确实写为空串，高亮匹配正文。探针检查「前往 」和四处「星系／星云」对应的实际写入；阶段、星系名称、颜色及相邻空探针提示不变。缺任一卢德项的快照均拒绝输出，缺任一配套写入均拒绝构建。四 Jar 重建只改两个 API 类的 5 个字符串指令；随附 JRE 复核三种市场介词及四种星系／星云与空探针组合。

- **军官、武器组与教程。** [41 个混淆 Jar 显示点](jar_v3_obf_officer_groups_tutorial_evidence.tsv)包含 14 个军官与技能窗口标签、11 个武器组界面标签、16 个教程段落。按两版构造参数和使用点定位，按钮正文与动作对象分开；保留窗口模式、武器组模式和教程流程。Tiny 补 2 个类映射和 4 个方法。四 Jar 重建只改变混淆 Jar 的 4 个类，逆还原 41 个 LDC 后一致。另有[8 处旧译重写](jar_v3_obf_tutorial_wording_evidence.tsv)，按 RC9 原文补齐目标占领和战斗教程条件、武器型号与槽位、幅能机制；混合消息中的独立末页只写该页正文，保留前页颜色与动态快捷键，两个目标类之外不变。[暂挂清单](jar_v3_obf_officer_groups_tutorial_holds.tsv)保留高亮、动态快捷键、动作指向不明或旧译语义不符的候选；不计为停用。

- **深渊异象情报。** [22 个普通点与两个核销点](jar_v3_api_oddity22_evidence.tsv)按两版枚举阶段、分支和 `addPara` 消费点核对。带 Elek 动态姓名、星系名称或跨加载点的[八组拼接](jar_v3_api_oddity22_groups.tsv)必须一并导入，逐组缺一条均拒绝覆盖输出。后续提示的第二次 `RETURN_TO_ELEK` 判断在两版都被先前相同条件及 `IRETURN` 遮蔽，两个旧点核销；首次的两条独立迁入。重建只变一个 API 类，逆还原 22 个 LDC 后与上批归一一致，拒绝条件、阶段和动态参数不动。

- **权衡设计机库名称。** API 旧词条 `#007285` 保留 key 和稳定方法名。RC8 的第 5 个说明参数在 RC9 移到第 6 个；两版都由 `DesignCompromises.getDescriptionParam` 直接返回。重新绑定该返回指令后，全量 v3 重建仅变更一个类；还原该 LDC 后 ASM 归一一致。和[新版七槽正文](data_migration_rc9_audit.md#船体插件和武器显示参数)配套验收。

- **舰船详情。** [72 个普通点](jar_v3_obf_ship_detail72_evidence.tsv)对照紧凑／完整、后勤可用／不可用及舰级分支，以标签参数、对应 getter 和消费位置核对同文项。护盾、幅能、机动、战备、部署、船员、载量及传感器数值不改。沿用 Tiny；快照重建仅改变舰船详情类的目标加载点。[另 4 个词条](jar_v3_obf_ship_detail4_reword.tsv)补全每光年与跳跃油耗的文意、将 `full` 改为「满额」，并按 RC9 新原文绑定完整布局的护盾维持标签。正常后勤的重复舰级行已撤销，不占用不可用分支的五个独立落点；相位线圈的两个英文比较值保留。[5 个比较与显示共用的落点](jar_v3_obf_ship_detail_asm.tsv)由局部 ASM 写入：护盾角度和机动性保留英文数值格式化实参，仅替换行标题；相位线圈保留原比较，以 `phasecloak` ID 识别内置译名并维持防御分类。JDK 17 用原版格式化方法切片对照 360 组数值、颜色和高亮；两种布局另核对缺省、内置或第三方系统及 getter 次数。该类原有 77 个普通落点逐一回读，70 个按同指令节点重绑；两种补丁只改此类。待集中游玩。

- **Codex 商品与设施详情。** [7 个普通点及 4 个边界反例](jar_v3_obf_codex_industry_evidence.tsv)覆盖商品单位价值、设施类型、双向升级关系和建造成本。保留设施标签检测、升级 ID、动态名称与格币格式；全角冒号后保留半角空格，否则真实 `addPara` 会失去金额高亮。两版随附 JRE 核对四种设施标签组合、两种段落重载和高亮范围；四 Jar 前向重建后仅 `CodexDetailPanel` 的 7 个 LDC 改变，逆还原后的指令和帧与输入一致。`$Market` 会先匹配 `$MarketName`，整组照搬旧译会产生「殖民地Name」，故关联四键继续暂挂。未打开图鉴或检查界面布局。
- **开局、舰队操作、殖民地和 Codex。** [56 个普通点](jar_v3_obf_display56_evidence.tsv)包括开局登记 20、舰队操作和撤退条件提示 15、殖民地经营及需求表 14、Codex 陆战队说明 7。按显示标签、悬停和行实参定位；补齐 3 个稳定类别名和 7 个方法绑定。完整快照重建只改变 7 个混淆类的 56 个加载点，其余指令保持。存档状态、维修指令、殖民队列与舰队条件不变。[7 个其余候选](jar_v3_obf_display56_holds.tsv)因格式槽、联动段落或消费者未明确继续暂挂。

- **殖民商品、开局和远程商品价格悬停。** [29 个混淆 Jar 普通点](jar_v3_obf_tooltip29_evidence.tsv)包括殖民商品 5 处、开局 7 处、两张远程价格表 17 处。定位依据是标题与段落实参、表列次序和各自数据流。两张表的标题与「在超空间」兜底各自绑定；列宽、排序及动态星系名不变。没有新增 Tiny 映射或专用 ASM。全量快照模拟审阅从原版重建，只有 3 个目标类变化；还原 29 个 LDC 后类内容与上一批一致。

- **战备面板词根。** `#004547–#004549` 以专用 ASM 在面板四处 `String.format` 调用内显示「舰船／战机联队／战机」，保留原始 `ship`、`fighter wing`、`fighter` 作为默认和第三方插件的入参。原战备数值、`FleetMemberAPI`、派发和返回正文及高亮控制流不变；不会替换第三方插件输出，默认插件旧译省略的六处主体槽也未改。已随附 JRE 执行真实格式化方法切片，错位或插件形状漂移时拒绝。15 个相邻普通落点按节点和原文重绑，四个显示模板用无花括号且保留原槽的草稿通过快照导入；四 Jar 重建仅改战备面板类，待实机。

- **殖民警告。** `#001942–#001945` 在非受委任分支合为局部专用补丁，不进入普通写入。原版字串查找在 CJK 排版后可能匹配错位，旧花括号也会显示。补丁从当前标签的排版结果按完整句和动态势力名计算字符范围，沿用原势力色与警告色；匹配失败时仍显示正文，不染错别段。受委任分支、判断、字体选择与全局渲染器均不改。在 RC9 随附 JRE 和真实 tooltip 上离屏对照 60 组兰亭排版和两色像素，其中 11 组跨行切分警告词。最新双 Jar 只变化这一界面类，后续仍需实机抽查。

- **人物缺省字段。** `#005032–#005033` 使用专用 ASM：军衔、职位为 `null` 或空串时只在两个标签显示「无」，动态值（即使为英文 `None`）原样显示。相等检查仍为缺省值使用英文 `None`，不透明度、取色、字体和其余指令保持。用真实 RC9 方法切片比较 64 组输入，覆盖显式 `None`、`无` 和混合输入；实际类通过 ASM 和 RC9 依赖链接。三条相邻普通标签按同一指令节点重绑，重建的四 Jar 仅修改这一界面类，仍待实机。

- **API 能力和任务提示。** 按 [31 个旧点](jar_v3_api29_decisions.tsv)核对横轴跳跃、跳跃点出口告警和深渊异象任务。确认 [28 个普通落点](jar_v3_api29_writes.tsv)，含两条「与」前缀，成组保留各自任务句。`#004806–004808` 同文候选在重复的深渊阶段分支；按该阶段前置分支和返回路径定位仍在运行的新句，未误写后面的同文。重复分支和两处未读取的变量赋值共 3 个旧点核销，保留原值。完整 API 包只有 3 个相关类的这 28 个加载点变化；与混淆 GUI 批次合包后，两种构建顺序的归档内容归一后仍相同。未逐项实机。

- **左径分部与个人赏金。** [54 处决策](jar_v3_api_intel2_decisions.tsv)逐个对照两版分支及 `addPara` 消费点，批准 [35 个普通写入](jar_v3_api_intel2_writes.tsv)；[Tiny 增量](jar_v3_api_intel2_mapping.tiny)只补个人赏金详情方法。相同英文的行星爆弹前缀分别在引爆与拆除两段写入，赏金代词只写普通舰队情报，保留调试分支。19 处暂挂：左径预告需确认状态组合是否可达；个人赏金开场须重译整句以保留赏金发布方，两个 `replaceAll` 匹配输入也留在原位。两个构建顺序的合包对照仅在预期的两个 API 类中改动这 35 处，不改依赖的市场介词或已有日期单位。未逐项实机。

- **API 直接段落与标题。** [35 处双版证据](jar_v3_api_plain_evidence.tsv)记录两版字节码的加载指令、显示实参与分支锚点。确认 25 处无高亮 `addPara` 和 2 处 `addSectionHeading`，分别来自 `LuddicMajority`（5）、`BaseIndustry`（7）、`GAFindingCoureuse`（6）和 `BornanewFilesFalseIdols`（9）。正式 stable 和 RC9 Windows 补丁后绑定各增加 27 条，API Tiny 补充 3 个方法，`BaseIndustry` 复用已有映射。
  另 8 处继续待查：5 处需要成组核对高亮或含 `%s` 的正文，3 处需要复核动态拼接整句。它们没有进入普通写入，也没有核销。
  用全量目录导出 API 6,835 条、混淆 Jar 3,924 条。本地全草稿回导为 `0 / 0`；仅模拟审核本批 27 条，现有格式守卫通过 27 条、拒绝 0 条，四 Jar 主入口报告普通写入 `27 / 0`。与全草稿构建对照，API 仅 4 个目标类变化；还原 27 个目标 LDC 后，四类 ASM 归一一致，14 处非目标对照（含 8 处暂挂）和其余三 Jar 的归档内容保持原样。未接平台，未实机。

- **映射与高亮。** 用跨 Jar 的 `getRenderer()` 返回类型及两个重载的调用关系补齐一对渲染器类映射。
  实体提示方法的 562 条可执行指令经映射后吻合，恢复剩余 5 处高亮关联点（保留原译的花括号边界），
  同一映射还使其他 239 处通过整方法核对。先前其余 15 处高亮关联点继续试写。
- **补齐变化方法的符号。** 按 346 个目标方法归组筛查未写的 2,495 处。对照两版定义与不含待迁词条的独立调用方，
  确认混淆 Jar 的 9 对临时映射（4 类、4 方法、1 字段）；已有写入位置不变。补齐后，107 个方法内的 647 处
  达到整方法等价。用 ASM 数据流跟踪局部变量和栈复制，并复核接收函数的实参，仅批准其中 60 个方法内的
  171 处标签、表格、列标题和存档提示（不含旧存档界面）。继续追踪其余 474 处的 920 条使用边，区分按钮标签与字体资源，
  核对提示框、标签和表格接收函数及重载，校验占位符和标签，最终保留 310 处。现行存档词条按独立的双版本显示证据统计。
  依赖符号可以跨 Jar 核对；词条不跨 Jar 继承。
- **直接显示锚点。** 在变化方法中核查 2,772 个有同文候选的旧点，要求两版加载值都是同一已知 UI API
  的直接 `String` 实参，接收方与局部指令上下文一致，且双向唯一，再逐点核对用途。
  `TTBlackSite.generate` 只将传给 `StarSystemAPI.setName` 的显示名写成「未知地点」，
  `SectorAPI.createStarSystem` 的内部名保持 `Unknown Location`。两个调用都已在主试写 Jar 重读确认。
- **缺原文或目标符号。** 87 个候选均已分类：37 处试写、36 个旧点对应改词、12 个旧用途移除或变更、
  1 个内部哨兵和 1 个已覆盖的合流点。改词和新用途不继承旧译或审核状态；片段合并和目标合流不在此阶段处置正式 ID。
- **快捷键行为。** 两个 Jar 中查到 5 个相关加载点。撤回 3 处共享哨兵写入，另 1 处比较字面量始终保留
  `<none>`。早期试写仅空对象标签使用 `<未指定>`；封存的 RC9 `reviewed` 中，`003828`、`003829` 均因控制标记暂挂，仍为英文。早期试写复跑时，键码 `0`、`-1` 的普通动作查询恢复
  返回 `null`，Codex 查询恢复返回 `UNBOUND`，有效键码 `3` 的对照返回值也与基底一致。这些内部用途不进入普通写入。

逐点重读两个 Jar 的 52,905 个字符串加载点，仅清单内位置发生变化。改动 class 回填原文后 ASM 结构一致，
覆盖字段和元数据；未改归档条目的解压内容一致。与上一版隔离试写包对比，API Jar 解压条目完全一致；混淆 Jar
新增 16 处写入，解压条目差异限于 2 个 class。1,472 个改动类通过项目 ASM 校验，并以 Windows 随附
JRE 按原版启动器的 `-noverify` 设置加载及读取成员签名。这里不将类加载等同于通过 `-Xverify:all`。

**窗口化实机。** 隔离副本使用 Windows RC9 原版数据、22 个兰亭黑体静态字库和 `cjkMode`，在启动器确认
`fullscreen` 未勾选后用 `1280×720` 窗口测试。首版试写走通中文主菜单、新建生涯、保存到空槽和读回。
前一版复核包读回测试档进入战役地图，确认舰队提示使用中文逗号、未显示花括号，关系色和 Jangala 行星的
势力／关系色正确，并抽查了顶部导航与能力提示。存档验证在隔离副本中完成：新存档对话框的标题、备注、保存与取消按钮显示中文，取消关闭对话框，保存到空槽后读回战役。
另一个带 JRE 类加载跟踪的窗口包验证主菜单读档、战役另存、当前存档标记、简单模式日期和相对时长；
中文「读取」进入战役，中文「返回」关闭另存列表。`<empty slot>` 的旧词条没有有效译文，这次不计作迁移遗漏。
未点击删除。含月报、规则和命名表增量及技能专用原型的合包已在同配置窗口新建生涯并保存到隔离空槽。月报的舰队与殖民地两种正文提示实机显示中文；技能面板的「故事点」计数标题和无故事点提示显示中文，后者保留橙色。未在实机扣点或重分配。开局职业、难度正文及若干选项仍有英语，不能将新建生涯通过视为界面全量验收。
顶部消息换行数字高亮仍仅有定向回归；其他字体和平台另行验收。

**历史学家对话。** 两版按 `optionSelected` 的选项分支、代词拼接链和显示调用核对，
通过中间名 `class_000255/method_000697` 普通写入 23 个旧点，另修整 1 个已计入普通写入的题干 `#002772`，使它和 `#002773` 选项语义相接。
告别段 `#002776` 的独立片段和所有格代词调用已消失，由 `#002777` 承接合并后缀，不另写入。
[逐点证据](jar_v3_historian_evidence.tsv)与[同版写入清单](jar_v3_historian_writes.tsv)按旧 key 关联；应用时替换 `#002772` 的已有行，其余新增。
全量回读仅发现这 24 处变化，合包只改变 `HistorianBarEvent.class`。随附 JRE 使用实际方法重放 `MALE`、`FEMALE`、`ANY`，验证 45 个文本输出变化，
原选项 ID、规则派发和副作用不变。未验证实机渲染；RC9 新增退休段落尚是英文夹中文代词，另列新增词条，不修改共享代词 getter。

**货舱失稳提示。** 两版 `CargoPods.destabilize()` 都从实体插件读取剩余天数，调用 `Misc.getAtLeastStringForDays(int)`，
拼接后交给 `TextPanelAPI.addParagraph(String)`，最后清除 `$stabilized`。`#005510` 的原文仅修正 `destablized` 的拼写；与 `#005511` 的句末一起
用中间名 `class_000566/method_001469` [普通写入](jar_v3_cargo_pods_writes.tsv)。原版和结构基底的该方法保持同一显示链。
真实文本面板的离屏对照确认单参数调用不解析花括号或自动高亮，普通写入不再插入标记。全量回读只变这两个点，其余归档条目不变。
随附 JRE 重放两份合包实际的方法，九档时限均正确拼接，并验证未稳定时提前返回、稳定状态下的轨道状态更新与 `$stabilized` 键保持。

**存读档对账（Windows 原版）。** `CampaignState` 和 `TitleScreenState` 都进入 `LoadGameDialog`。两版分别追踪
表头和空表提示到表格组件、标题到标签、按钮文字到工厂的显示参数；槽位中相同的时间单位按各自的阈值分支及余数
角色对应，未以重复次序跨版本匹配。现行界面写入 32 处，包括槽位列表的 `#001020–001027`、`#001044–001050`、
`#001052–001064` 和确认框的 `#001120`、`#001121`、`#001127`、`#001128`。确认框的勾选框、确认按钮比较的是按钮实例；
提示中的「此存档已是当前存档」只在 `isCurrent()` 分支拼入正文，保留前导换行。
`#001051` 仅用于 `createRow` 内的备用月份标签；该标签只设置自身样式且未挂载，日期组只挂载完整日期标签。
`LoadGameDialogOld` 全族 10 个类无族外引用；在随附 19 个 Jar（8,836 个 class、174 个归档资源）及 1,412 个本地文件
中仅另命中 `MANIFEST.MF` 的条目摘要；主菜单读取和战役另存也只加载现行类。旧界面的 `#001065–001094` 按 Windows
原版停用对账，第三方 MOD 不在这项结论范围内。其中 `#001065–001091` 已撤回试写；`#001092` 是旧槽的难度标签，
`#001093–001094` 是旧槽的 MOD 警告，这三处从未写入。现行槽的 MOD 警告单独由 `#001063–001064` 覆盖。

**市场、空表与确认提示。** 双版本分别确认以下加载点的实际接收方，再以补齐符号后的整方法等价核对绑定。
编号只用于关联当前影子记录，不分配正式 ID。

| 混淆 Jar 影子词条 | RC9 落点（省略 `com/fs/starfarer/`） | 实际用途 |
| --- | --- | --- |
| `#000700` | `campaign/command/I.recreate` | 无殖民地，`UITable.setEmptyText` 传给表格标签 |
| `#001120`、`#001121` | `campaign/save/K.init` | 使用当前存档复选框、确认按钮的显示参数 |
| `#001127`、`#001128` | `campaign/save/K.init` | 现行槽提示正文及可选后缀，经 `StandardTooltipV2Expandable$6` 成为段落 |
| `#001236` | `campaign/ui/o0OO.sizeChanged` | 殖民地详情小提示，`createTextTooltipSmall` 的正文 |
| `#001464–001466` | `campaign/ui/marketinfo/CommodityTooltipFactory$1.createImpl` | 本地生产、同势力进口、势力外进口；按调用分支写入独立说明标签 |
| `#001467–001471` | 同上 | 走私、生产去向、一次性货源、过剩和短缺；按调用分支写入独立说明标签，不动分组值和图例标记 |
| `#001552` | `campaign/ui/marketinfo/ExistingIndustryPickerDialog.createUI` | 空产业列表，`UITable.setEmptyText` |
| `#001580` | `campaign/ui/marketinfo/GroundRaidTargetPickerDialog.createUI` | 无有效突袭目标，`UITable.setEmptyText` |
| `#003425` | `coreui/refit/O0oO.syncWithVariant` | 空机库安装联队的小提示，`createTextTooltipSmall` 的正文 |

**技能面板与地图导航。** 两版 4 个目标方法的指令、操作数和跳转边在符号归一后逐项一致。
[逐项台账](jar_v3_coreui_decisions.tsv)用旧影子 key 记录 35 处用途与 RC9 位置。新增 16 处试写：技能界面 13，地图导航 3。
正文和高亮查找词 `#002964–002965` 成组迁移，动态数量的单复数 `#002972–002975` 也成组写入。两个「自动导航前往」
对应不同分支，各保留自己的使用点。另 5 处不写：两个导航占位标签必被目的地名覆盖，技能替换分支不可达，永久技能提示正文
在读取前清空且其高亮查找词无从命中。14 处已单独制作专用原型，接入正式中间名构建前仍列在有定位候选队列，见下表。

**月度报告工具提示。** `MonthlyReportNodeTooltipCreator#createTooltip` 的整方法发生变化。按 `FDNode.custom` 的原版字段分派对齐分支，再核对局部指令、跳转与最终显示实参；生产、短缺消耗、舰队提取后补库中重复的「舰船」「资源」分别绑定其实际分支。工资、库存占比、数量单位保留格式槽、实参顺序和原版条件。25 条[双版本证据](jar_v3_monthly_report_evidence.tsv)及[影子写入增量](jar_v3_monthly_report_writes.tsv)可对照复跑。增量文件为现有 `BuildShadow` 的七列格式（旧 key、中间类名、中间方法名、描述符、本版指令序号、Base64 原文与译文），仅用于本次 RC9 底包和 Tiny 映射。回扫 API Jar 的 31,868 个加载点，只有这 25 处值变化；原版及试写版的无界面实参探针覆盖全部 25 处，已抽查舰队、殖民地两处实际渲染，未覆盖其余 23 处。旧船员统一月薪 `#000803` 已按 RC9 语义另行重译，见下方改词批次。

**月报节点名、生产报告及消息。** [5 个旧点](jar_v3_api_monthly_report_row_asm.tsv)通过同一个混淆 Jar 显示专补覆盖「殖民地」「舰队」根行、历史市场「危险津贴」及船员工资。专补只改 `sizeChanged` 中的 `Label.create` 文本实参；按节点类型、控制值、同一历史报表内的父子身份判断，不读取实时市场。前向重建只改变月报行类和 API 工资的一个英文恢复点，没有普通绑定移位。随附 JRE 的 50 个标签切片案例覆盖第三方和异常节点回退；原生比较器、当月与上月存档回读确认显示不改节点名、关系及排序。[12 个待查节点名](jar_v3_api_monthly_report_node_holds.tsv)仍不直接写入 `FDNode.name`。仓储和未指派管理员须按历史节点证据识别，不能从当前费率或任命反推。工资 `#000520` 的 RC9 原版 `Active-duty crew payroll` 进入新存档，原生行显示「在役船员工资」。RC8 历史快照的原版 `Crew payroll` 按旧语义显示「船员工资」，已存中文与无法核验的节点均原样显示；后备工资保持原值。原生经济 tick 仍可按游戏原流程更新当月节点。普通写入拒绝旧键和物理槽位的别名。`CoreScript.reportEconomyMonthEnd()` 的两条 `MessageIntel` 文案（`#000517`、`#000518`）已去掉旧草稿末尾孤立 `{` 并保留冒号后单个半角空格，接入普通目录并由 `core-month-end-intel` 原子组同审，见[月结收支证据](jar_v3_api_month_end_intel_evidence.tsv)；其余 [11 个关联情报待查点](jar_v3_api_report_intel_holds.tsv)继续留审，其中 `#000510` 兼作定制生产 Cargo 的 Map 键及排序值，`#003074–#003083` 需按文明丧失分支整段核对动态名称、高亮与折行，不加入普通目录。

**船体插件选择器。** 按确认动作日志的上下文参数、表格枚举和列号、不可内置提示、状态图例的图标和取色，核对
[27 个旧点的双版本证据](jar_v3_modpicker_evidence.tsv)。新增 24 处普通写入，状态列的 `#003225` 在两版都在显示前
被图例覆盖；`#003228–003229` 已由专用 ASM 在内置点数不足的通知中生成「没有故事点可用」，不改全局 `Misc.STORY`。
随附 JRE 跑了零余额、抵消到零、超额、余额充足及两个原版豁免分支；正好只改同类的三个显示指令节点，原分支和敌对色字段保持。
[反例清单](jar_v3_modpicker_controls.tsv)覆盖 RC9 新增的修理模式；把 `OP` 点误绑 `Parts` 已被原值
守卫拒绝。将 [Tiny 增量](jar_v3_modpicker_mapping.tiny)按类合并入同版表（不直接拼接），用 [七列写入增量](jar_v3_modpicker_writes.tsv)
从原结构基底合包。回扫 21,037 个加载点，只新增 24 处；归档只改变两个类，通过项目 ASM 和随附 JRE 类加载。已能与技能专用
补丁一起构建，插件选择器尚未在窗口中遍历。

**技能说明的字面百分号。** RC9 的 `StandardTooltipV2$3.createImpl` 从 `getEffectDescription(float)` 取技能说明，经过直接使用或拼接作用范围后交给标签。核实 53 处常量直接返回及 77 处整数紧随 `%` 后缀的加载点，逐点加入 [API 字面百分号绑定](../../para_tranz/jar_v3/bindings/0.98.5a-RC9/windows/post-display/starfarer.api.jar.literal-percent.tsv)。使用 130 条模拟审阅的快照从原版重建，只有 API Jar 的 130 个目标类改变，随附 JRE 对照 260 次调用确认原数字、符号和拼接前缀不变。这里仅解除这些已有落点的文本守卫限制，不增加已定位词条数，也未执行技能或进入界面。
技能页其余单审候选暂留：`#006162–64` 有符号变动；`#006259–60` 是数值区间；`#006267` 走自定义说明；`#006230`、`#006299–300`、`#006319–20`、`#006341`、`#006437`、`#006515`、`#006538` 涉及复合拼接、括号或脚注语义。其他路径的 `%` 及花括号暂不复用这张表。

**技能自定义说明的高亮占位符。** [30 处既有草稿](jar_v3_api_skill_format30.tsv)只改译文；以标准技能段落的 `addPara` 实参数组为依据，将紧贴格式槽的符号、花括号和标点改为可独立匹配的措辞。保持实参顺序、单位和由实参提供的正负号，保留相位传感器脚注。30 对实际技能方法调用的实参不变；兰亭高亮匹配器的 6,360 个对照中，14 个窄幅用例两版均未命中，其余全部命中。四 Jar 重建仅变 21 个 API 类，逆还原 30 个 LDC 后一致。未放宽守卫。

**武器伤害类型的字面百分号。** [4 个既有绑定](jar_v3_api_damage_description_evidence.tsv)获逐点许可，沿用 RC8 实装译文及原百分比顺序。两版均经武器图鉴标签和货舱武器提示的值列显示；软幅能后缀仍由原分支补充。随附 JRE 验证 5 个枚举的 15 项倍率、标识、名称与描述 setter 不变，`OTHER` 保留既有译文。四 Jar 前向重建仅改 `DamageType` 中的 4 个 LDC，待实机检查窄列。

**殖民物品安装条件。** [`#001430–#001442`](jar_v3_api_install_requirement_asm.tsv)由一个显示专补处理。资格、行星筛选和 Codex 继续读取原版英文；星冕分流器只在完整动态键匹配时替换成对的前后缀，保留距离数字。专补按每次出现的位置，将条件区间投影到原生提示的折行标签；第三方提示或覆写子类仍使用原正文和公共高亮调用。不明键保留文本；原生排版对齐失败时该标签不着色，避免串色。离屏对照 550 组由 61 组漏色或串色降至 0，另核对行业管理、货舱、行星搜索的标签尺寸变化和重建。四 Jar 从原版前向重建，仅 API Jar 的 `GenericSpecialItemPlugin.class` 变化；同版节点证据将普通标题 `#000061` 重定位到新序号，译文和总写入数不变。未做完整游戏实测。

**殖民特征及设施的单槽说明。** [48 处既有草稿](jar_v3_api_econ_format48.tsv)使用同一 `TooltipMakerAPI.addPara` 单槽路径。更新正文的花括号和高亮边界，保留原实参的正负号、百分比、倍率与单位；不改数值计算、颜色或后续说明。复用真实兰亭高亮匹配器，在 201 个代表输入及 CJK／宽度组合中对照 42,612 对，全部命中。四 Jar 重建只改 22 个 API 类，逆还原 48 个 LDC 后一致。

**存档、地图和军官界面。** [35 处写入](jar_v3_obf_map_save_officer_evidence.tsv)经两版消费点核对，保存事件、地图动作身份和数值不变。两处「访问…获取详细星图」各以独立原子组一起回导。前 34 处重建只改六个混淆 Jar 类；存档失败正文另独立写入，覆盖保存确认、自动保存、快捷键、命令及开局存档失败路径，保留异常信息和判空分支。增量只改存档管理类的一个 LDC，逆转后归一一致。同方法的 51 个旧点只流入 Log4j 日志；两版逐点取证，RC9 原版和当前合包的 51 个实际加载点一致。异常清理分支的同文分别检查。暂保留原版诊断，便于按英文日志排障；它们仍在使用，不计为停用或已汉化。

**地图提示与残骸回收表。** [9 处地图提示](jar_v3_obf_map_signature_evidence.tsv)随实际显示实现从 `CampaignPlanet` 扩展到 `LocationAPI`；保持旧 key 和中间类／方法名，当前目录和绑定更新描述符。RC9 的旧重载只转发调用，无字面量；继续保留重载和两个类型的独立含义。错混旧目录和新绑定、使用旧描述符、误绑转发重载均被拒绝；同 key、同原文的历史快照 context 可导回新版绑定。另有 [6 处回收表行名](jar_v3_obf_recovery_table_evidence.tsv)只改补给和船员标签，保留索引、数值及船只回收行为。四 Jar 重建后仅两个混淆 Jar 类变化，逆转 15 个 LDC 后归一一致。

**自动存档进度标题。** `starfarer_obf.jar#000897` 保留稳定 key，新绑定指向专用 ASM 在 `class_000094.<init>(String, boolean)` 提供的独立显示槽。自动存档仍将原英文 `Autosaving...` 传给原构造器，两处 `contains("auto")`、保存进度、手动保存／加载及公开构造行为不改变。译文只在自动保存实例实际渲染标题时使用；原控制位或别名 key 的写入在四 Jar 构建前被拒绝。`#000924`、`#000949` 按原节点顺延，保存失败正文、异常信息和保存成功提示保持。新合包只变存档管理器和进度窗口两个混淆类，随附 JRE 用真实指令切片验证双路构造、标题与进度调用和第三方用法。未执行存档写盘或实机渲染。本条按稳定词条的普通写入计一次，不重复计入 40 条仅经 ASM 处置的旧点。

**行星交互。** [逐点证据](jar_v3_api_planet_dialog_evidence.tsv)确认 `PlanetInteractionDialogPluginImpl` 的 24 个选项、提示和拼接片段。反物质接近和稳定点描述的两个拼接组缺项会拒绝回导；另有两处同文初值在两版均不读取，原样核销。四 Jar 重建只改这个 API 类，逆转 24 个字面量后归一一致。独立 JRE 使用真实方法及代理对象对照两版各 10 组，包括星冕／事件视界、资源不足、稳定点数量、交付行星杀手和进入原稳定点生成器；不视为实际支付故事点或生成成功。另独立写入「所需资源（可用）」标题，核对资源组件后确认仅传显示标签，库存及按钮结果不变。黑洞情报因子和新故事点履历另各写一处，均不参与控制。两版随附 JRE 对原文和候选共跑 32 个组合：一次性因子在新建或复用事件中仍加 25，返访不重复；0 点禁用、取消不扣，确认从 3 扣至 1 并仅写一条新履历，再派发一次原动作。已有英文履历不动。未验真实世界中生成稳定点、经验奖励数值或存档序列化。

**事件进度表。** [逐点证据](jar_v3_api_event_table_evidence.tsv)区分外层标题、空态和列头。本批写入月度／一次性的两个外层标题及两条空表文案，保留对齐、行过滤和列宽。四个列头在两代原版均随 `showHeader=false` 构建，实际随附 JRE 确认表头透明度为零，渲染不会访问子控件；原版添加表格和因子行不会重开列头。四处原文仍用作随机列 ID 的前缀，保留英文，不引入专用 ASM。此结论不涵盖自定义表格的第三方 Mod。四 Jar 重建只变这个类和上述行星资源标题所在类，逆转五个目标 LDC 后归一一致。

**特殊物品设计类型与普通实体发现。** [3 处既有绑定](jar_v3_api_design_discovery_format3.tsv)移除旧花括号。设计类型正文与特殊物品前缀测宽须成对审阅，拒绝单边回导；保留原设计类型颜色键与空值宽度兜底。真实兰亭字体测得译后前缀 89 px，仍容纳两个 85 px 的设施／环境标签。随附 JRE 对照 7 种设计类型与 12 种普通发现组合，实体名、颜色、图标、音效、经验与事件顺序不变，警告信标分支不改。4,368 对离屏输入仅有 19 个布局中两版均未完全命中同一长名称，未新增错高亮。四 Jar 前向重建只改 3 个 API 类各 1 个 `LDC`。

**蓝图与特殊物品悬停、深渊光点消息。** [6 处既有绑定](jar_v3_api_blueprint_abyssal_format6.tsv)只修订花括号和显示文案。蓝图列表保留溢出计数和类型名，货舱提示仍分别调用买入价、卖出价与基础价值来源；两条深渊光点消息保留航程的原 `+`、配色和效果结算。两套随附 JRE 执行原方法到 UI 桩，真实兰亭渲染器离屏对照 12,480 对，动态高亮全部命中。前向重建仅改 2 个 API 类的 6 个 `LDC`，逆写归一一致；其余三个 Jar 逐字节不变。整页与战役中实际触发仍待实机。

**舰船系统状态的字面百分号。** [8 处既有 API 绑定](jar_v3_api_combat_status_percent8.tsv)核对两版显示用途后允许原样沿用旧译。七处由原方法拼接百分数，稳定相位线圈另显示固定 `100%`；不改效果倍率、动态数字、状态索引、正负标记、HUD 键或相位受扰分支。字面百分号仍按精确绑定放行，移动前置 `%` 或改 `100%` 均被拒绝。原版、上一隔离包、新包各由随附 JRE 执行 909 个场景，其中 254 次命中这批显示点。四 Jar 前向重建只改变 5 个 API 类的 8 个 `LDC`，逆写归一一致，另外三包逐字节相同。尚未实机。

**自动战斗结算的诊断。** [12 个 API 旧点](jar_v3_api_autoresolve_diagnostics12.tsv)经两版实际加载点复核，只将格式化后的信息送给默认关闭的 `report`，开启时写标准输出。沿用英文以便和原版诊断对照；原版与隔离包均用随附 JRE 验证开关，移出普通目录后四 Jar 字节不变。`#000384` 是另一条异常消息。两版 `applyDamageToFleetMember` 字节码 `@155` 的文本经 `String.format @260` 进入 `RuntimeException @271`，并由 `ATHROW @274` 抛出。RC9 原版自动结算及玩家追击调用链不在战斗结果处捕获它；顶层 `CombatMain` 捕获游戏循环异常后写日志，并把 `getMessage()` 拼入 `Sys.alert`。这条保留普通绑定，仅移除旧稿高亮花括号，保留七个 `%s` 的顺序：舰船名、舰队名、船体 ID、原装配方案对象的字符串、位置、模块状态数和模块槽数。随附 JRE 用实际方法逐项核对三种有无舰队或位置的抛出场景及两个原早退场景，异常类型、数据来源与调用顺序不变。四 Jar 重建仅 API 目标类的这一个 LDC 变化；未在实际游戏故意触发崩溃。

**凿沉确认窗。** [10 处混淆 Jar 写入](jar_v3_obf_scuttle10_evidence.tsv)保留舰名、舰船／联队分流、资源和经验计算；按钮仍按对象身份分派。标题两段、奖励正文与高亮各成一组，缺项不回导。使用两版六份 Jar 回读并对照指令切片；原生标签在实际 506 px 及邻近宽度通过 112 组双高亮。`S-插件` 两侧的半角空格不可删除，否则会漏掉第二个高亮。四 Jar 前向重建仅改变确认窗类的 10 个 `LDC`。两处旧单词只写入两版均无读取的局部槽，已核销，不执行实际凿沉。

**武器分组弹窗。** [8 个混淆 Jar 显示点](jar_v3_obf_weapon_group8_evidence.tsv)包括两行 Shift 提示、护盾维持、幅能耗散、幅能容量及单位。Shift 两行统一审阅，按键仍由原事件读取；数值来源、截断、定宽样本和颜色保持。护盾和耗散两处同文单位按所邻接的标签绑定，单独写入一处不会改另一处。四 Jar 前向重建仅改变目标构造器的 8 个 `LDC`；在原生标签布局对照中，两行提示为 77/90 px，三行译文均容纳于 100 px 列宽。未执行实机分组操作。

**行星情报详情。** [12 个新增普通显示点、1 个 ASM 和 2 个保留原版的旧点](jar_v3_obf_planet_intel_evidence.tsv)按原生调查状态和实际表列定位。两段动态名称正文与句号分别成组。初步与完整调查的危险等级各保留一个 `%s`，其后须有 ASCII 空格，否则百分数可见但不着色；四 Jar 和单 Jar 构建均检查。真实标签对照覆盖 58 项，四 Jar 前向重建只改混淆 Jar `campaign/ui/intel/J.class` 的 12 个 LDC，逆写与基底一致。`#001266` 在读取前被覆盖，`#001268` 是原版巨行星分类谓词；`#001267` 由局部 ASM 处理：只在原生保留 ` World` 的路径，使用产生该后缀时的同一份类型对象生成简中标题。类型 ID、译名、巨行星与恒星属性须符合已核准数据，第三方类型或改名回退原版；原版分支与分类常量不变。61 组配对 Pbuffer 标题检查涵盖巨行星、恒星、非行星和回退反例。15 个既有普通绑定沿同一指令节点顺移 7 位，旧表拒绝写入；四 Jar 前向重建只改 `campaign/ui/intel/J.class`。尚未进入实机战役。

**交战后战备事件。** `#000552` 的旧文案在双版均不会显示。`applyExtendedCRLossIfNeeded` 将同一次 `getBaseCR()` 返回值复制到两个局部槽，`FCMPL` 比较自身后 `IFLE` 总跳到返回；NaN 也走该分支。随附 JRE 对当前正式隔离 Jar 强制进入外层战机联队分支，七种输入均无事件。[另有 13 个原因须人工核实](jar_v3_api_crevent_holds.tsv)。夹具在原版设置下复现九个生产分支；四个分支受原版零乘数门控，改设为非零后可生成事件。原生 XStream 对 13 个原因均会写入并重读玩家舰船的 `CREvent.text`，普通写入会改变存档及公开 getter。Mod 通过公开 API 可创建字段完全相同的事件，不能按文案或 `z/ref` 认源。若后续做显示专补，只考虑原生 tooltip 的 `getText()` 消费点，未知来源与重读历史保持原文。未用完整战役存档，13 个旧点仍列待查，不改 Jar。

**舰长指派悬停。** [28 个旧点](jar_v3_obf_officer_tooltip_evidence.tsv)中，18 个普通绑定覆盖安装 AI 核心、战斗倾向与学说说明、三种指派后缀，以及共用的自身称谓、性格和技能标题／空栏。四个审阅组逐一拒绝 11 个单成员缺项，双语性格、两类只读角色、技能筛选与插入顺序、空栏四个 ASCII 空格及灰色后缀均已在真实 425px 悬停宽度离屏检查（两批各 37、41 项）。月报只读角色使用同一悬停工厂，各自沿原判定显示性格与技能，仍无指派后缀。安装与指派动作未执行。另有 [7 个合同显示点](jar_v3_obf_merc_contract_evidence.tsv)。合同沿用原版浮点阈值与整数截断，425px、175px 等宽度下，剩余 0.99、1、1.99、2 天及多位数字的实测高亮均正常，非佣兵不显示合同正文。反例确认正文间的 ASCII 空格和称呼匹配不可省略。未触发实机到期或离队。[3 个月薪显示点](jar_v3_obf_officer_salary_evidence.tsv)按未指派总督、全薪总督及非文明区域舰长分开绑定，保留信用点格式、整数百分比和原色。81 个离屏场景覆盖人物门槛、文明区、舰船津贴、三种区域格式及窄栏；去掉半角边界会令金额和百分比失去高亮。文明区减薪和战斗津贴的 [3 个 RC9 新点](jar_v3_obf_officer_salary_rc9_candidates.tsv)只在夹具中试译，未加入正式目录。四批前向重建均只改混淆 Jar 的同一个类，分别逆还原 12、6、7、3 个 LDC 后与各自基底一致。未实机验收。

**自定义生产舰船蓝图表。** [12 个旧点](jar_v3_obf_production_blueprint_evidence.tsv)中，10 个规模与舰种标签普通绑定。五个舰种词条同组审批；其任一缺失时拒绝写入。旧「相位舰 (民用舰)」在兰亭字体宽 106px，缩为 68px 的「相位舰(民)」；50 个真实 80px 单元格离屏通过。默认规模排序继续比较枚举，手动舰种排序使用译文，25 组真实比较均与 RC8 汉化一致，其中 14 组不同于 RC9 英文。仅目标类内 10 个 LDC 改变，逆归一化后相同。`#000712` 是 `replaceFirst` 的正则参数，保留 `-class`；中文后缀由上游 `#003712/#003713` 生成。200 组舰名与型号在原版命中 93 次，隔离汉化层未命中；回填旧版查找和替换参数会改变其中 101 组。`#000713` 是替换串，仍会被第三方动态舰名触发；26 项实引擎离屏断言覆盖宽度、原名高亮和反例，继续保留原文待人工核实。两处均未改 Jar。

**跳跃点与虫洞。** [17 个 API 显示点](jar_v3_api_jump_fuel17_evidence.tsv)包括共享名称、燃料足够／为零／不足的拼接正文、回收虫洞锚按钮，以及应答器关闭时的跳跃确认按钮。三个审阅组分别验证不能拆开导入。基底与重建包各用随附 JRE 调用真实 `optionSelected` 8 次，燃料数值、原高亮输入及颜色、按钮枚举和快捷键保持不变。四 Jar 前向重建仅 API 目标类的 17 个 LDC 变化，逆写一致。实际跳跃、扣费、回收及应答器警告正文未验收。

**情报的单金额槽。** [28 处格式草稿](jar_v3_api_intel_format28.tsv)均为 `Misc.getDGSCredits` 提供一个金额的标准提示。正文保留实收、基础赏金、托管、应还等含义，金额单位沿用原工具，未改付款和状态逻辑。复用真实金额格式化器及兰亭高亮匹配器，对照负数、分组逗号、`¢` 和百万位，共 47,432 对全部命中；四 Jar 重建只改 12 个 API 类的 28 个目标加载点。另有 [23 处单槽情报草稿](jar_v3_api_intel_single_slot.tsv)，覆盖计数、人物、稳定性、联络人、滑流和市场名称。逐点核对 `addPara` 的参数生产者，保留负号、百分号、日期单位和原配色。四 Jar 重建只改 11 个 API 类，随附 JRE 对照高亮，长地名以句首形式在预期宽度内命中。

**殖民地危机情报和航程标签。** [12 个 API 正文](jar_v3_api_crisis_format12_evidence.tsv)复用战术轰炸地名、佣兵倍率等原实参。六个固定高亮短语和正文分别成组，12 个缺项快照均拒绝输出；2,904 个代表性离屏排版用例通过，[15 个折行、高亮或拼接点](jar_v3_api_crisis_format_holds.tsv)仍暂挂。[7 个混淆 Jar 航程标签](jar_v3_obf_route_format7_evidence.tsv)保留油量和距离的整数槽、速度的字符串槽以及原生数值计算；[两处出口解释](jar_v3_obf_accessibility_format_holds.tsv)原版额外传入金额但正文无对应槽，待确认，不增加格式槽。完整重建只改变七个 API 类的 12 个 LDC 与两个混淆类的 7 个 LDC，另外两 Jar 逐字节一致。待实机抽查。

**打捞说明和舰队战备概览。** [17 个 API 正文](jar_v3_api_salvage_format17_evidence.tsv)保留资源回收、稀有物品数量、燃料和勘探的原实参及颜色判断。打捞记录的六条拼接正文只有在对应的八个前置片段齐全且内容吻合时才可构建，包含六个应明确写入的空译文；[六个涉及时限或搜索高亮的点](jar_v3_api_salvage_format_holds.tsv)暂挂。[三个混淆 Jar 战备段落](jar_v3_obf_fleet_cr_format3_evidence.tsv)保留平均基础战备、当前战备、上限的来源和顺序，百分号由原实参提供。完整重建的非目标条目保持，尚未实机。

**混淆 Jar 的殖民地数值说明。** [22 处既有草稿](jar_v3_obf_colony_format22.tsv)均为独立 `addPara` 正文，仅修订外层 `%s` 的花括号和高亮分隔：11 个星币槽、6 个已带百分号的槽和 5 个整数槽保持原生产者，订单、开支、市场状态和颜色不改。旧花括号译文仍被守卫拒绝。复用同版格式化和标签匹配路径，代表性输入在不同显示宽度和 CJK 设置下通过 38,720 对离屏对照。相对上一隔离包只改 12 个混淆类的 22 个 LDC，逆转后归一一致；待集中游玩确认具体界面。

**舰船战备详情表。** [10 个 API 普通点](jar_v3_api_cr_details10_evidence.tsv)复用 RC8 实装译文，按两版构造器的描述列和精度值列定位。九组随附 JRE 对照确认 RC9 的数值、枚举、统计键、行序与零精度档位不变；四 Jar 前向重建仅改变 `CRPluginImpl` 的 10 个 LDC。未知 Mod 可能读取公共 `CREffectDetail` 字段，双列布局待实机。[`#007106` 导弹备弹数](jar_v3_api_cr_details_holds.tsv)在原版默认插件不出现，有导弹的第三方覆盖路径仍可到达，单列待核。`#007086–007091` 六条正文保留在同一待查表：旧译省略了 `%s`，RC9 仍传入三个英文单位名，且同一个本地值还供该提示的其他分支使用；不直接重译共享入参。

**战斗消息。** [22 处普通写入](jar_v3_obf_combat_message22_evidence.tsv)覆盖自动驾驶、战斗结束与镜头切换、暂停恢复、低战备及长时部署。以两版消息数组的字符串实参定点；舰型后缀用同一数组里的舰型生产者和消息句尾定位，不按重复序号。三个暂停前后缀和三组舰型后缀与句尾各为审阅原子组，缺一项即拒绝回导。四 Jar 重建只改三个混淆类，逆转 22 个 LDC 后归一一致；战备分支、镜头模式、颜色和动态按键不变。

**舰队遭遇选船及战利品。** [12 个 API 普通点](jar_v3_api_fleet_encounter_evidence.tsv)按枚举分支与显示实参区分同文按钮，覆盖追击、紧急封存、选旗舰、两侧盟军以及打捞所得。随附 JRE 对照两份各 18 个实际指令切片，保持舰船名单、货舱、监听器及选择器配置；四 Jar 重建仅改同一类的 12 个 `LDC`。[回收窗构造标题](jar_v3_api_fleet_encounter_holds.tsv)会被更新循环覆盖，尚未证实有独立可见帧，暂留英文。普通写入仅影响内置插件提供的显示实参，不替换 Mod 自定义标题。

**战斗 HUD 旗舰指挥转移及部署提示。** [10 个混淆 Jar 点](jar_v3_obf_combat_command_hud_evidence.tsv)按通用指挥转移、仅有后备、旗舰未部署的分支定位，保留三个快捷键来源、换行、空串、字体及颜色。五份方法各回放 80 组后备／已部署场景，核对文本变化判定、格式槽和渲染器的文本往返；四 Jar 前向重建只改一个类的十个 `LDC`，其余三个 Jar 逐字节不变。实机布局待查。相邻 `#002309–#002310` 尚未确认量表宽度，`#002311–#002312` 需单审战斗状态显隐，`#002313` 的撤退与未绑定路径另核。

**货舱商品库存与远程价格表。** [18 个混淆 Jar 普通点](jar_v3_obf_commodity_remote18_evidence.tsv)按中继提示、买卖分支、列号及行数组槽对齐；排序、定价、中继条件、宽度、颜色、批量与脚注 `*` 保持原值。随附 JRE 各跑 20 例，到正文、表头、行实参为止；四 Jar 前向重建仅改 `CargoTooltipFactory$3` 的 18 个 LDC。相邻[六条本地库存、操作提示及脚注](jar_v3_obf_commodity_followup6_evidence.tsv)只改同一类的六个 `LDC`。随附 JRE 对照两版各 42 个指令切片，保留分组／原始数字来源及段落、数字的配色实参；真实兰亭渲染器离屏检查 7,488 对，三个动态高亮均命中。实际交易及整张悬停尚待实机。

**货舱快捷键与市场悬停。** [12 个已绑定点](jar_v3_obf_cargo_market_formats12.tsv)通过格式守卫。货舱的 8 个加载点按初建和刷新分成四对，保留展开／收起与图鉴的键位、高亮实参和英文比较结果；独立 JVM 覆盖 `Tab` 和组合键。市场的 4 个点保留危险等级的动态百分号、同势力与跨势力的容量选路、出口份额的原有乘号。草稿回导零写；模拟审阅仅增加这 12 个点，四 Jar 重建只改变混淆 Jar 的 4 个目标类，反向指令校验通过，其余三 Jar 字节相同。未实机。

**图鉴快捷键悬停。** [四个已核实的正文](jar_v3_obf_codex_shortcuts4.tsv)通过 `addPara` 显示返回上级或取消搜索、返回、前进及随机条目的键名。只删去旧花括号，保留方括号、槽顺序和已有方向键译名。少槽与旧稿均继续拒绝导入；1,936 对实际标签离屏高亮验证通过，原键盘事件处理未改。四 Jar 重建只改四个图鉴悬停类的目标 LDC，未验证物理按键。

**Alpha 核心设施提示。** 修整 [30 个既有 API 绑定](jar_v3_api_alpha_core_format30_evidence.tsv)，覆盖八个设施的图片子提示和直接提示，共 16 个完整段落。按设施将两种模式及拆分正文列为原子组；缺少任一成员的快照均拒绝写入。保留原版标题、拼接顺序、三个取值链以及维护成本和专属增益的 `%`、正号或倍率格式。完整四 Jar 只改变八个 API 类的 30 个 `LDC`，其余三 Jar 逐字节一致；未离屏渲染或实机。

**舰船插件说明格式。** 修整 [13 个既有 API 绑定](jar_v3_api_hullmod_format13_evidence.tsv)，核对显示重载、%s 槽序、数组构造及百分号来源，没有修改数值、颜色、绑定或方法指令结构。离屏验证 8,228 个显示宽度和值组合中预期高亮与正文一致；[另有 9 条](jar_v3_api_hullmod_format13_holds.tsv)因多片段拼接、后置高亮或折行失配未通过。四 Jar 重建只改 5 个 API 类的 13 个目标 LDC，其余三 Jar 逐字节一致，待实机抽查。

**混淆 Jar 后勤和悬停格式。** 修整 [11 条情报、工业设施和舰队提示](jar_v3_obf_tooltip_paras11_evidence.tsv)、[8 条每日补给明细](jar_v3_obf_daily_supply8_evidence.tsv)及 [7 条船体、装甲与维修提示](jar_v3_obf_hull_repair7_evidence.tsv)。前 19 条只去掉 `%s` 外多余花括号，后 7 条按原槽序调整句式；取值、维护分类、当前状态、高亮实参及原有分支保持。旧草稿 26 条都被守卫拒绝，新草稿全数通过。四 Jar 重建只改 8 个混淆类的 26 个目标常量，另外三 Jar 逐字节一致，未实机。

**标准段落的占位符。** 按 [182 处唯一显示消费点](jar_v3_display_placeholder_braces.tsv)处理悬停提示 `TooltipMakerAPI.addPara`（API 120 处）、对话 `TextPanelAPI.addPara`（API 21 处）和悬停提示 `StandardTooltipV2Expandable.addPara`（混淆 Jar 41 处）。这 41 处的两种重载在原版内均解析到同一个标准提示实现，没有子类覆盖。RC9 先格式化模板，再将原高亮实参交给标签。仅从旧草稿删去两侧已有 ASCII 空格的 ` {%s} ` 的花括号，共 229 对，保留空格、槽顺序和传入参数；原文、绑定和格式守卫不变。各批从原版重建，相比各自基线仅目标类变化（API 82、14 个，混淆 Jar 31 个）。多消费、拼接与没有空格分隔的情况继续单审。

**战果评分与任务高分弹窗暂挂。** [3 个待格式暂挂点](jar_v3_obf_score_dialog_holds.tsv)（`#002579`、`#002604`、`#004010`）在 v3 账本及 `post-display/starfarer_obf.jar.tsv` 均属普通目录，但因 RC8 旧译含 `{}` 触发 `para_tranz/jar_loader/v3_snapshot.py` 的 `_MARKUP` 守卫（`unsupported control marker in translation`），在 `formal` 维持暂挂、未晋升也未核销。`#002579`（`@174` / `pc 394`）与 `#002604`（`@320` / `pc 728`）在 `com/fs/starfarer/combat/B/D#o00000(I)V`（RC8 为 `combat/Object/String#super(I)V`，原版及 `formal` 共用常量池 `#384`；RC8 `para_tranz/output/starfarer_obf.json` 另计入解耦保留旧常量 `#0385` 共 3 条）分别对应胜场 `(int)(score * 100)` 与败北 `0` 分支，经 `String.format` 追加至 `D.õ00000` 并由战果弹窗 `com/fs/starfarer/combat/B/oOOO.<init>` 在 `pc 688..692` 写入 `oO0o.setText`，旧译漏掉前导两半角空格且未调用 `setHighlight`。`#004010`（`@4` / `pc 8`）在 `TitleScreenState#showHSDialog(IILjava/lang/String;)V` 以 `[newScore, missionTitle, prevScore]` 格式化后交 `com/fs/starfarer/ui/impl/E` 的 `oO0o` 显示；`E.<init>` 对渲染器调用 `Object(true)` 设置 `super.super` 投影并设置 `BUTTON_SHORTCUT` 颜色，但未调用 `setHighlight`，渲染器 `com/fs/graphics/.../C` 中 `{}` 的搜索命中仅反映折行标点与静态字符集，不能证明三处 `{}` 在该路径是高亮控制还是可见字面字符。三项均未做原生四 Jar 运行、花括号显示语义、胜负双分支或高分提交控制验收，须在独立隔离环境以原版前向重建四 Jar 完成双分支、两空格、单百分号、`'{%s}'` 与有无花括号渲染对照及译文审校后再评估放行。

**同用途改词与关联高亮。** 按 [API 逐点证据](jar_v3_reworded_api_evidence.tsv)与[混淆 Jar 逐点证据](jar_v3_reworded_obf_evidence.tsv)迁入 27 处改词和 2 处关联高亮。只在显示用途及接收调用都相符时绑定。纯拼写等变动沿用旧译；规则含义与格式参数变化按 RC9 原文重译。出口敌对警告将正文和「敌意」「威胁」两个查找词一道更新，原有两处高亮颜色保持。月报的 `#000803` 用真实提示生成器分别回放在役与后备节点及缺省上下文对照，只改共用模板与生成文本，保留原有后备月薪参数。
将 [API Tiny](jar_v3_reworded_api_mapping.tiny)和[混淆 Jar Tiny](jar_v3_reworded_obf_mapping.tiny)分别按类合并入对应同版表，不重复添加已有类头；再追加 [API 写入增量](jar_v3_reworded_api_writes.tsv)和[混淆 Jar 写入增量](jar_v3_reworded_obf_writes.tsv)，从同一结构基底重建。两包回读全部 52,905 个加载点，仅有批准的 30 处变化，归档仅变更 23 个类。ASM、随附 JRE 类加载、快捷键哨兵和 `TTBlackSite` 回归通过，尚未实机抽查这批重译。

**劫掠、勘测和殖民地标签。** 对照 RC8 与 RC9 的标签构造和显示路径，复用现有类、方法 Tiny 映射，应用[七个普通写入](jar_v3_market_panel_writes.tsv)。

| RC8 点 | RC9 用途及处置 |
| --- | --- |
| `#001577–#001579` | `GroundRaidTargetPickerDialog.createUI` 把标题传入当前标签／数值小部件，构造器将其作为上方标签挂载，刷新路径更新数值。保留预计战利品价值和劫掠效率的旧译；伤亡标题统一为说明中已使用的「预计伤亡人数」。 |
| `#001749–#001751` | `PlanetSurveyPanel.sizeChanged` 把标题交给对应的资源面板 `OOoO`；首个构造参数仅用于空值检查和构建实际标签。只覆盖此方法的所需、消耗、可用三个标题，同文的其他分支未一并替换。 |
| `#000624` | `OutpostListPanel` 的个人控制殖民地列块构造后挂入面板；`updateStats` 只刷新此块的数值及高亮，保留标题。 |
| `#000617` | 两版构建行政标签后，在方法返回前均调用 `updateStats`。它会把同一小部件的标题改写为处罚或增益，现行三个显示点 `#000642–#000644` 已有普通译文；原构造初值按显示前覆盖结案，不另写。 |

普通 Jar 回扫 21,037 个点，叠加专用 ASM 后回扫 21,061 个点；两次对照各只变上述三类、七个字符串点，API Jar 逐字节不变。
改动类通过项目 ASM 与游戏随附 JRE 的原版启动参数 `-noverify` 下的类加载，未实机打开这三个面板。

**市场详情、地图与战斗状态。** [十一处普通写入](jar_v3_map_hud_writes.tsv)复用市场和地图的方法映射；战斗两构造器按类合并
[补充的 Tiny 方法条目](jar_v3_hud_constructors.tiny)。双版按调用和数据流定位，保留按钮 ID、资源路径和条件值。

| RC8 点 | RC9 用途及处置 |
| --- | --- |
| `#001231–#001234` | 市场页面显示分隔符、无人居住状态和「殖民地信息／返回殖民地列表」初始按钮文案。无人居住由 `isPlanetConditionMarketOnly()` 决定，与势力归属无关；按钮动作按对象和面板状态分流。 |
| `#002138` | 通讯消息预览在超空间时，小地图底部显示「超空间内」。星系内继续使用 `getBaseName()`，不改动态星系名称。 |
| `#002637–#002640` | 战术舰船信息卡的「幅能、结构、战备」显示；普通舰船和战机联队各有一个独立的 `cr` 加载点。 |
| `#003739–#003740` | 战斗目标框的「结构、幅能」标签。保留字体、图标和 `module_hull_bar_only` 分支。 |
| `#001225`、`#001228–#001230` | 小写 ` world` 在显示前被覆盖；三处位置短语只参与生成不再读取的局部变量。两版均无显示输出，不写。 |
| `#001227` | `giant` 是行星名称后缀判断的参数，保留英文控制值。 |
| `#001226` | 市场标题的 ` World` 由专用 ASM 在显示边界处理。英文和未知类型仍使用原版片段，详见下文。 |

隔离普通包及专用 ASM 合包相对上一批都只改变四类的十一处显示点，API Jar 逐字节一致；项目 ASM 无新增错误，随附 JRE 按原版启动参数加载通过。未检查战斗和地图画面的字体裁切。

**舰队状态与打捞标题兜底。** [六处普通写入](jar_v3_fleet_loot_writes.tsv)保持数值、动作和覆盖顺序；舰队状态按类加入
[Tiny 增量](jar_v3_fleet_status_mapping.tiny)，打捞复用现有市场详情映射。

| RC8 点 | RC9 用途及验证 |
| --- | --- |
| `#001243–#001247` | 双版 `FleetMemberView.updateRankIcon` 经状态覆盖层写真实标签。装配点数字由原版先拼，单复数两处都用「装配点可用」后缀。随附 JRE 离屏执行五条真实分支和两个对照，读回标签、渲染文本和像素输出；不显示状态时仍为空，另一刷新点 `#001248` 已有译文且未重写。 |
| `#001237` | `VisualPanelAPI.showLoot` 实际能在未传标题时到达 `LOOT` 右侧货舱标签。「打捞」仅用于 API 标题和显式覆盖均为 `null` 的情况，空串及显式标题保持原样。新版合包前后各重放 8 组，只有该兜底变更；原版已查调用仍显式传标题，未确认自然触发。 |

普通包及专用 ASM 合包各只改变两类、六个字符串点，API Jar 逐字节一致。未在完整舰队界面检查布局。

**AI 核心来源、通讯详情、自动存档与情报勘测。** [八处普通写入](jar_v3_admin_save_comms_writes.tsv)复用现有中间名映射。

| RC8 点 | 双版用途 |
| --- | --- |
| `#000328–#000329` | 来源货舱对象与来源显示名分字段保存。两个核心转移分支只把该名称传给 `addMessage`；扣除与退回使用独立的货舱对象和商品 ID。殖民地其他子市场仍取 `getNameOneLine`。 |
| `#000824` | 有交付者时作为日期行的显示前缀；`null` 时仍不拼此前缀。`#000764`、`#000816` 的星系尾缀局部值没有读取点，原样保留。 |
| `#000892–#000893` | 自动存档加载页的 `setHighlight` 实参，与已写入的 `#000891` 中文正文一致；原 `auto` 分支判断不变。 |
| `#001251–#001253` | 三个状态同时参与不同显示路径。此处的局部状态词在无势力色分支拼到情报标题，经标签构造显示；独立勘测徽标由 `Misc.getSurveyLevelString` 生成。只改标题所用三处，枚举分流不变。 |

普通混淆 Jar 回扫 21,037 处加载点，只改四个类中的上述八个字符串操作数，ASM 校验无失败。上述场景待集中游玩验收。

**战后回收提示与旧部署面板。** `#004967–#004969` [普通写入](jar_v3_recovery_writes.tsv)，在 [Tiny 增量](jar_v3_recovery_mapping.tiny)中补齐 `addToList`。
四组真实回收方法离屏回归覆盖双 D-插件、单 D-插件、仅非 D-插件及空列表；既有结构补丁的分隔符与末尾裁切仍成对，未截掉名称。
选中时真实图标绘制「恢复」，取消时不绘制；选择与内部筛选仍使用原版状态和 `dmod`。未做实际战后悬停或点击验收。
`#004913–#004915` 属于未启用的部署面板，两版实际部署入口均创建另一套窗口。核心及相关原版归档和数据未发现旧面板外部调用；仍保留原值，不绑定到现用部署窗口。

**舰船修复停靠提示。** `#003326` 原先属于「缺目标符号」，未出现在同类同方法缺字面量的清单中。RC8 的 `refit/Q$1` 与 RC9 的
`refit/interface$2` 均在改装面板禁用修复按钮时挂载提示。现行文案增加「合法」停靠条件，同时按 `Misc.usePartsBasedDModRepairs()`
区分修复船体和修复 D-插件两段正文。按类并入[同版 Tiny 增量](jar_v3_refit_dock_mapping.tiny)，应用[两处普通写入](jar_v3_refit_dock_writes.tsv)：
旧点只迁入船体分支，D-插件分支用 RC9 新临时键 `#900002`，避免复用旧键。回扫仅变一个类的两个显示加载点。
[随附 JRE 探针](../../jar_pre_processing/src/test/resources/v3/RefitDockRuntimeProbe.java)执行两份合包中抽出的真实 `createImpl`，
保留实际设置判断和分支，只替换字体准备与文本接收器；两分支在展开／未展开情况下均返回对应正文、保留 `3f` 段距。
未覆盖面板渲染或实施修复后的舰船状态。

**朝圣时限与相位场。** `#004430–004431` 的两段字串改为一个朝圣时限模板，只向 RC9 同一加载点写入一次。`#004430` 代表合并模板，`#004431` 记为由该条覆盖。`#007354` 改为按 RC9 语义描述被探测距离，新增「相位场」高亮，要求两个数字在正文中的出现顺序仍与高亮实参一致。真实 RC9 匹配器拒绝了将「相位场」移到第二个数字之前的初稿；调整后实测三个范围均命中。新高亮单用临时键 `#900001`，未占用旧词条或冻结正式 ID。复跑时按类并入 [Tiny 增量](jar_v3_reworded_tooltip_mapping.tiny)并追加[三处写入](jar_v3_reworded_tooltip_writes.tsv)。API Jar 回扫只变更两类三处；随附 JRE 调用实际方法，核对整数截断、非运输分支不生成段落、相位场两处数值和高亮，尚未实机渲染。

其余 1,861 处方法变化点留待复核：67 处有定位候选，1,770 处还缺定位证据。另有 5 处同用途改词暂缓；其中历史学家对话应与相邻称谓和引号一起迁移。
每个旧点须能追溯到确认的译文落点，或证明旧用途已停用；仅未观察到、没找到同文、没能定位的点不能计作退役。

### 重跑方法内用途追踪

`LiteralUseEvidence` 只读指定的已定位 Jar。从仓库根目录运行：

```powershell
mvn -q -f jar_pre_processing/pom.xml '-Dfile.encoding=UTF-8' compile exec:java `
    '-Dexec.mainClass=org.fossic.starsector.preprocessing.LiteralUseEvidence' `
    "-Dexec.args=`"$stagedJar`" `"$requestsTsv`""
```

输入是 UTF-8 无表头的五列 TSV：旧 key、斜线路径类名、方法名、JVM 描述符、从 0 开始的 ASM 可执行指令序号。
序号只用于当前已定位的 Jar，不用于跨版本匹配。输出记录每条数据流边、使用指令及实参位置（实例调用的接收者占第 0 位），
`forward_to` 表示继续追踪的来源，`merged` 表示入边汇合。它能跟踪局部变量、栈复制、本地 `StringBuilder` 的拼接结果，以及
`String.format` 和 `String.valueOf(Object)` 的返回值。同一分配点的多次 `toString()` 都作为候选；返回值、字段、数组写入
和未知调用留作边界供复核。工具不判断词条用途、不校验格式串译文，也不批准写入。

低风险显示点按批进行自动回读，涉及行为和派发继续做定向回归。自动、离屏和实机的覆盖差异在 [Windows 集中游玩验收](rc9_windows_playtest.md) 对账。

## 专用处理队列

| 分类 | 条目与处置 |
| --- | --- |
| Windows 原版旧路径已停用 | 旧战役四选项的 14 处列表输入与 3 处动作比较不进入普通写入，也不做专用补丁。现行舰队通讯由 API 插件与规则数据分别对账，保留动作标识。 |
| 管理员加成说明专用 ASM | 保留三个生产者写入的 `Administrator` 与 `#001474–001475` 两个比较值。`#001475` 对应商品供给提示的显示用途，与 API `#001369` 一起由专用处理接管。`#001474` 的商品数量谓词、API `#001370` 的需求减免说明保留英文：双版本核对仅确认原版数值消费。第三方描述及行业名分支保持。 |
| 技能术语与高亮专用 ASM | [逐项证据](jar_v3_skill_special_evidence.tsv)记录 14 个旧点、9 个局部生成点，已纳入 RC9 中间名隔离构建。全局 `Misc.STORY` 保持 `story`；保留重分配正文分段、原有颜色槽和分支，修复孤立的 `}`。计数与不足提示已实机抽查，实际扣点和重分配仍待验证。 |
| Codex 快捷键显示专用 ASM | 商品提示为可展开图例设置 Codex 条目。`#001461–001462`、`#004633–004634`、`#004636` 由专用补丁在单键和双键的显示边界转换；`#004672` 的双键后缀局部汉化。`#004635` 的 `contains("Codex")` 与 `#004671` 的 `replaceAll("Press ", "")` 保留原值。 |
| 已有结构补丁 | 现有[预处理补丁目录](../../jar_pre_processing/README.md)作为迁移清单，按 RC9 原版验证其目标和前置条件，独立于普通词条对齐；`Hostilities` 仅作守卫，词条仍走通用路径。 |
| 需确认后才新增专用补丁 | 单一加载值流向显示和逻辑，或 UI 直接使用字段、动态拼接、引导常量而无法绑定独立 `ldc`。先确认玩家可见入口和内部值，再决定是否做窄范围补丁；不按字节码形态直接列为必做项。 |
| 不需要补丁 | 旧槽、元数据、内部阶段 ID `d` 保留原值；`ConstantValue` 字段也保持原样。`Base value for colony size` 和空对象标签有独立显示加载点，仍须通过普通写入守卫。快捷键内部哨兵 `<none>` 不翻译；非空绑定的显示转换需另验。 |

技能树说明另有「story点」：API Jar 的 `AptitudeDesc$Level0.getString` 在已试写的 `#006030–006031` 之间读取 `Misc.STORY`，`getHighlights` 同样拼接该字段与已试写的后缀 `#006029`。另用 RC9 影子 Tiny 的 `class_000598`、`method_001563`、`method_001564` 解析两个实参生成点，只将各自读取的 `STORY` 改为局部「故事」，保留后缀「点」，并修整旧译「精英化」后的孤立 `}`。ASM 单类通过，两个方法指令数不变；随附 JRE 的真实匹配器回归确认六行正文、「4」「1」「2」三个数字槽及故事色槽保持，槽 3 从「story点」改为「故事点」，全局字段仍为 `story`。此三处原已计入普通试写，不重复计数，也不属于上述 14 项。

技能面板、技能树、船体插件、管理员、Codex 提示及市场行星标题统一由 `DisplayShadowMain` 复跑，命令见 [Jar 预处理说明](../../jar_pre_processing/README.md#rc9-专用显示补丁隔离构建)。
当前隔离步骤接收已完成普通写入的 Jar，逐方法与同版原版核对结构及补丁持有的输入，防止用旧指令编号写入结构改动之后的代码。
**构建顺序对照。** 对两份完成结构补丁的 RC9 原文 Jar 先应用专用补丁，再做普通写入。回放前审阅 `#006030` 的已核对标点，以普通译文写入；其余译文和旧 key 保持不变。按 ASM 指令节点身份和原文追踪同版补丁，确认 48 个普通位点需更新本版序号（其中「打捞」移至 538），旧表直接写入会因原文不符被拒绝。重绑后构建 10,638 个普通点（含 2 个 RC9 新点）；相对先写后补丁的基线，两 Jar 的全部 6,644 个归档条目内容在 ASM 归一后相同，其中 6 个 class 仅原始编码不同。用补丁后的「打捞」和原试点 11 条重跑 v3 本地快照，草稿无写入，模拟审阅后 12 个普通点通过写入器。仓库的 [RC9 v3 四 Jar 构建入口](../../jar_pre_processing/README.md#rc9-v3-四-jar-构建入口)已接通：从原版重建后，通过两份稳定目录、补丁后绑定与本地快照往返，API 与混淆 Jar 各 12 条仅模拟审阅后写入；草稿写入 0，错误序号拒绝发布整套产物。完整已获准的普通批次也从原版复跑，四份归档已和独立隔离构建对照，人物缺省字段补丁及其普通序号调整已纳入新入口。Windows 的两份稳定目录、版本绑定和 Tiny 已跟踪，合并后覆盖全部 10,759 个验证过的普通点；完整快照以 stage 0 回导，写入 0 条。默认命令、ParaTranz 平台与实机仍未切换。

这不是正式的 v3 总构建。两个技能输出类、船体插件选择器、两个管理员提示类、`StandardTooltipV2` 和市场标题类之外的归档条目不变。回归确认映射缺失、重入和覆盖输出均被拒绝，
项目 ASM、随附 JRE（游戏的 `-noverify` 参数）、真实文字高亮、快捷键及 TTBlackSite 检查通过。Windows 兰亭黑体窗口
读入隔离存档后，实机确认战斗技能树六行说明和「故事点」高亮；未尝试消耗和重分配。

管理员补丁从混淆 Jar 的 `class_000149/method_000267` 和 `class_000057/method_000126` 定位商品、市场提示。
按类加入[市场提示的 Tiny 增量](jar_v3_market_admin_mapping.tiny)；API 现有 `class_000126/method_000278` 用作生产者守卫。
普通写入先排除 API 的 `#001369–001370`。回扫 31,868 个 API 加载点，只撤回这两处；原值、索引来源和值均由新版重新回读。
商品提示保留跳过 `ind_sb`、英文前缀、后缀与 `getSupplyBonusFromOther()` 等判断，只在生成显示副本时按本行业的槽 1 或
燃料行业槽 2 与精确说明匹配。市场保留追加行业名与裁剪；实际探针验证到裁剪前。随附 JRE 复跑实际生产方法和抽取的提示分支，
测试每包 25 个提示和 2 个生产用例。普通行业与燃料加成均显示「管理员」，第三方「管理员协议」仍按原分支追加行业名；
数值、原始说明、来源及原版分支调用不变。同槽同值的第三方统计仍可能局部显示为中文。两个提示类去掉专用调用和私有辅助方法后
与原指令、跳转及帧一致；通过项目 ASM 和随附 JRE 类加载。尚未实机检查市场字体裁剪。

Codex 普通输入回扫 21,037 个混淆 Jar 加载点，只恢复 `#004671–004672` 的两个英文原值。与此前合包相比，API Jar 字节一致，混淆 Jar 仅改变 `StandardTooltipV2.class`，改动限于 `makeExpandable()`、`toggleExpandedLabelAndBoolean()` 与一个私有辅助方法。真实合包经随附 JRE 的无界面探针确认默认展开和隐藏、图例、仅 Codex、自定义模板及无 Codex 条目的路径；验证 F1/F2、重绑 F3/F4、F1/Shift+F1、真实高亮范围，以及合成事件仍打开商品条目 `codex_commodity_supplies`。未验证物理按键、真实 Codex 窗口和字体裁剪；独立的 `StandardTooltipV2$3` 标签未纳入此补丁。

市场行星标题在 `class_000119/method_000228(FF)V` 复用原判定取到的 `PlanetSpec`，只在类型 ID、当前有效名和两个类型标志均吻合时替换最终显示片段。28 个普通类型补「行星」，2 个巨行星和 15 个星体直接用已有译名。其余输入、非行星和空实体沿用原版结果；第三方若完整复用已批准组合，显示行为与原组合相同。不改 `PlanetSpec`、`giant` 谓词、标题分隔符或「打捞」兜底。
双版随附 JRE 用实际规格加载器与标题拼接指令重放：每版 45 个英文类型全部不变、45 个项目译名全部通过，第三方对照也按原版回退。最新合包仅 `o0OO.class` 变更，原方法 26 个字符串加载值未变，混淆 Jar 的 2,846 个类通过项目 ASM 校验；市场标题布局待集中游玩验收。

含管理员补丁、朝圣时限、相位场及 7,873 条规则译文的合包，在 Windows 兰亭黑体 `1280×720` 窗口中启动并读入隔离战役存档。16,141 条规则的加载顺序与上一包一致，日志无新增错误。此项只覆盖启动和读档，没有触发各新增译文。

RC8 的 `campaign/A/E` 协议族和 RC9 的 `campaign/super/o0OO` 协议族分别只有族内引用；按上面的 Windows
运行范围检查类名、常量池描述符及资源，族外只有归档条目摘要，没有找到注册或配置入口。窗口下主动接触霸主巡逻队，
打开通讯再点击 `Cut the comm link`，回到原舰队交互菜单；JRE 跟踪加载 `FleetInteractionDialogPluginImpl`，未加载
旧协议族。该现行选项及其他巡逻／任务选项仍需按 `FleetInteractionDialogPluginImpl` 和 `data/campaign/rules.csv` 等实际落点
分别迁移，不能用旧协议族的同文充数。现行巡逻通讯的两个规则标签已另行[试写复核](data_migration_rc9_audit.md)。17 处旧协议触点不属于表中的
12,518 个普通加载点。
