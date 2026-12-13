# Jar 预处理工具

本工具用于对《远行星号》游戏 jar 文件进行汉化前预处理，输出可供 ParaTranz 工作流直接使用的 jar 文件。

## 功能

预处理分三个阶段，对 `starfarer.api.jar`、`starfarer_obf.jar`、
`fs.common_obf.jar` 和 `fs.sound_obf.jar` 依次执行：

1. **ASM 字节码 Patch**：通过 [ASM](https://asm.ow2.io/) 库直接修改 `.class` 文件中的字节码，修复游戏原代码中与中文显示不兼容的逻辑（分隔符、字体、列宽、日期格式等）。各 Patch 的详细说明见下文。

2. **字符串解耦（jar-string-decoupler）**：调用 `vendor/jar-string-decoupler-1.0.1-all.jar`，将 `.class` 文件中硬编码的字符串常量提取并解耦，使 ParaTranz 的 jar 加载器能够读取、翻译并写回字符串，无需再手动修改字节码。该工具来自[jar-string-decoupler项目](https://github.com/jnxyp/jar-string-decoupler)。

   解耦器同时重定位 `StackMapTable` 中指向 `new` 指令的偏移，并校验目标有效性；
   校验失败即中止分发。保留原有常量池索引和 class 版本，避免影响翻译 occurrence。
   源码与构建信息见 [vendor/README.md](vendor/README.md)。

3. **ASM 检查**：只读检查四个最终 Jar 的基础数据流、栈/局部变量容量、跳转目标帧及
   未初始化对象引用。全部通过后才分发；失败信息包含 Jar、类、方法和相关 Patch。
   不加载游戏类、不自动重算帧或容量，也不改写常量池；该检查不等同于完整 JVM 校验。

`fs.common_obf.jar` 和 `fs.sound_obf.jar` 执行 Patch 和最终检查，不做字符串解耦。
主分支会在前者中修复高亮颜色数组的空值崩溃；后者的产物仍是原版副本。两者都纳入
分发，以便各变体汉化包能够互相覆盖安装，避免切换版本后残留旧 hook 或运行时类。

处理完成后，结果 jar 同时写入仓库根目录的 `original/` 和 `localization/`，
并在 `target/preprocess-work/preprocess-report.json` 生成处理报告（含输入/输出哈希、
各 Patch 结果）。如果新产物与现有 `original/` 的 entry 内容完全一致，工具会保留
现有 `original/` 和结构兼容的 `localization/`，避免仅因 ZIP 时间戳、压缩流或权限
字段变化而产生二进制 diff；内容实际变化、文件缺失或结构不兼容时仍会重置两个输出。

## 环境要求

- **JDK 17+**（Maven Wrapper 已内置，无需单独安装 Maven）

## 使用方法

在 `jar_pre_processing/` 目录下执行：

```bash
# Windows
.\mvnw.cmd compile exec:java

# Linux / macOS
./mvnw compile exec:java
```

Patch 通过系统属性按组选择。当前主分支只有始终默认启用的基线组
`localization`；可用下面的诊断命令显式关闭它，验证无 Patch 的管线：

```powershell
.\mvnw.cmd -Dstarsector.preprocess.optimizations=none `
  -Dstarsector.preprocess.disabledPatchGroups=localization compile exec:java
```

选择器采用严格语义：只启用明确请求的组，不自动补齐依赖，也不递归禁用依赖方；
显式禁用一个未请求的组、请求未知组或缺少依赖都会在改写 Jar 前汇总报错。
主分支没有优化组，因此优化参数应为 `none`；包含优化实现的分支可使用 `all` 或
逗号分隔的优化组 ID。最终请求和实际启用组会写入 `preprocess-report.json`。

**前置条件**：仓库根目录的 `game data/` 下需存在待处理的原版 jar 文件：
- `game data/starfarer.api.jar`
- `game data/starfarer_obf.jar`
- `game data/fs.common_obf.jar`
- `game data/fs.sound_obf.jar`

**输出**：
- `original/` 与 `localization/` 下的 `starfarer.api.jar`、`starfarer_obf.jar`、
  `fs.common_obf.jar` 和 `fs.sound_obf.jar`
- `target/preprocess-work/preprocess-report.json`（处理报告）
- `target/preprocess-work/reports/*.decoupler.json`（解耦报告）

## RC9 普通词条隔离构建

在 `jar_pre_processing/` 下运行。输入是已完成同版结构补丁的基底，位于 `patched` 目录；试写目标放在已存在的独立 TEMP 子目录内，文件名须与基底一致，且不能覆盖现有文件：

```powershell
$arguments = '"{0}" "{1}" "{2}" "{3}"' -f $PatchedJar, $Tiny, $Writes, $OutputJar
.\mvnw.cmd compile exec:java '-Dexec.mainClass=org.fossic.starsector.preprocessing.v3.OrdinaryShadowMain' "-Dexec.args=$arguments"
```

`$Tiny` 是同版同 Jar 的 `obf → intermediary` Tiny v2；`$Writes` 是无表头的 UTF-8 TSV，每行依次为词条 key、中间类名、中间方法名、中间描述符、同版可执行指令序号、Base64 原文和 Base64 译文。序号只在该版的补丁基底内有效。写入器拒绝符号歧义、原文不符及重复落点，回读确认只变更目标 `LDC`，并通过 ASM 校验后发布到隔离目录。不执行解耦，不写正式产物，也不替代显示用途审查。

**共享加载的写前检查。** 单 Jar 试写与 `Rc9BuildMain` 都在修改类之前，用 `LiteralUseEvidence` 按方法追踪本批每条 `LDC`。同文或同常量池槽的不同加载点分别处理。局部变量、`DUP`、类型转换、已建模的局部 `StringBuilder` 拼接和部分格式化可传递来源；合流到同一消费指令的同一操作数只计一次。若同一加载同时到达已识别的比较和其他终端（例如返回值、字段写入或另一比较），以 `shared predicate` 和完整 key 拒绝整次试写。比较包括 `String` 的相等、前后缀、包含、匹配、排序和查找等操作、`Object.equals`、`Objects.equals` 与引用判等。分析异常同样中止，不发布部分结果。

Windows RC9 隔离预览的 11,027 个写入键中，有 7 个落在上述交集。仅限以下两个场景，换键、换落点、消费端或相应分支漂移须重新核查：

| 场景 | 允许条件与原因 |
| --- | --- |
| `starfarer.api.jar#000587`、`#000590`，`FleetInteractionDialogPluginImpl.getString` | 势力前缀为空时，拼接结果必须仍以半角空格开头，才能回退到显示名。固定 `startsWith(" ")` 的空格不允许单独或随批改动。后缀不得为空白，也不得含 `replaceAll` 替换参数中的 `$` 或反斜杠。 |
| `starfarer_obf.jar#004706–004709`、`#004711`，`StandardTooltipV2$15.advance` | 完整显示串只和上一帧文本比较；命中跳至返回，未命中把同一局部值交给 `setText` 并写回同一缓存。只接受当前核查的五个片段，防止买卖标签碰撞。`#004710` 不在许可内。不能据此推断任意插件提示与价格文本均不会撞词。 |

这项检查只覆盖方法内已建模的比较交集。未建模的转换、数组内容、跨方法传递、`isEmpty`／`isBlank`、集合键与单用途比较仍需单审。保留可重建的历史预览用于复现问题，不把构建成功当作发布批准。例如 `starfarer.api.jar#000625–000627` 的 `mission` 属于规则内存键。预览中三处同译为「任务」，写入和删除虽成对，原生 `Misc.Token` 解析 `$mission.test` 时却会退回 `local`，不能作为显示词放行。原版具体触发场景尚未确认。相反，`#007037` 的 `Special` 与生产端 `#007058` 在预览中同译，`#007027`、`#007031`、`#007042` 的后缀与隔离数据中 8 条 `(机载)` 记录配对，不能仅因出现比较就单边撤回；混用不同语言的数据和 Jar 仍须复核。

源清单与译文清单可在仓库根目录通过隔离 ParaTranz v3 快照往返。先导出草稿，审阅后的独立快照再导入；下面 `$Writes` 用作上方 ASM 写入器的输入：

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.jar_loader.v3_snapshot export $Manifest $Draft --game-version 0.98.5a-RC9 --include-drafts
uv run --project para_tranz --locked python -X utf8 -m para_tranz.jar_loader.v3_snapshot import $Manifest $Reviewed $Writes
```

每份试点快照只对应一个 Jar。key 是 `Jar 文件名#词条 ID`，context 只写参考版本、格式版本和中间方法。不以 context 或表内顺序定位；导入要求 key 集合与原文完整匹配，草稿和隐藏词条不生成写入。默认只支持普通文本和简单占位符；已核准的字面百分号可按下方单 Jar 绑定启用，其他控制标记需要单审。试点不访问 ParaTranz 平台，也不接入正式导入导出命令。

### v3 稳定目录和补丁后绑定

每个 Jar 单独管理两份有表头的 UTF-8 TSV，文本列使用 JSON 字符串，保留首尾空白并转义换行和制表符。

| 表 | 列 |
| --- | --- |
| 稳定目录 | `key`, `owner`, `method`, `descriptor`, `original_json`, `draft_json` |
| 版本绑定 | `key`, `owner`, `method`, `descriptor`, `ordinal`, `expected_original_json` |

`key` 是翻译身份。两表必须覆盖完全相同的 key、方法和原文；`owner`、`method`、`descriptor` 均使用中间命名空间。
若双版证据确认实现连续而签名改变，保留 key 和中间类／方法名，当前目录和新版绑定同步演进描述符。旧目录与旧绑定须配对使用；不要为了匹配旧签名全局合并两个不同的类型。
例如[地图提示](../docs/paratranz/jar_v3_obf_map_signature_evidence.tsv)只将新版 `LocationAPI` 实现映射为 `method_000498`，保留 `CampaignPlanet` 转发重载。快照 context 不参与定位。
`draft_json` 可留空；`ordinal` 只存于该版的补丁后绑定，从 0 开始数方法内带操作码的 ASM 指令。
从仓库根目录运行，`split` 仅用于从已校验的同版清单建立首份目录和绑定：

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.jar_loader.v3_catalog split $VerifiedManifest $Catalog $Bindings
uv run --project para_tranz --locked python -X utf8 -m para_tranz.jar_loader.v3_catalog merge $Catalog $Bindings $Manifest
```

普通落点覆盖与验证进度见[基线审计](../docs/paratranz/jar_v3_baseline_audit.md#完整基底上的译文重绑定与隔离试写)。
本地草稿导出为 stage 0，直接回导写入 0 条。模拟审阅只验证导入和重建，不等同平台审核；格式待审词条保留在映射，不绕过守卫。平台文件尚未冻结，不上传平台。

- 可跨版本维护的词条目录：[para_tranz/jar_v3/stable/](../para_tranz/jar_v3/stable/)。
- RC9 Windows 补丁后的绑定：[para_tranz/jar_v3/bindings/0.98.5a-RC9/windows/post-display/](../para_tranz/jar_v3/bindings/0.98.5a-RC9/windows/post-display/)。
- 对应两个核心 Jar 的完整 Tiny：[mappings/0.98.5a-RC9/windows/display/](mappings/0.98.5a-RC9/windows/display/)。

API 显示文案中的字面百分号使用 [RC9 API 专用表](../para_tranz/jar_v3/bindings/0.98.5a-RC9/windows/post-display/starfarer.api.jar.literal-percent.tsv)。它是版本绑定的严格子集，列和表头完全相同；只有逐点核实 `%` 直接供技能说明、武器描述等界面显示而不参与格式化，才复制对应行。导入规则要求有序的百分号数值（含正负号及 `30-40%` 这类范围的两个端点）不变，动态整数后的 `%` 保持在词条开头，脚注 `*` 数量一致。旧有控制标记及未知格式串仍拒绝。
字面百分号表和[审阅原子组表](../para_tranz/jar_v3/README.md)由本地版本控制维护，不出现在 ParaTranz 快照中。回导分支的完整快照时，API Jar 传入两表，混淆 Jar 只传对应的审阅原子组表：

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.jar_loader.v3_snapshot import $Manifest $Reviewed $Writes --literal-percent-sites $ApiLiteralPercentSites --review-groups para_tranz/jar_v3/review_groups/starfarer.api.jar.tsv
uv run --project para_tranz --locked python -X utf8 -m para_tranz.jar_loader.v3_snapshot import $ObfManifest $ObfReviewed $ObfWrites --review-groups para_tranz/jar_v3/review_groups/starfarer_obf.jar.tsv
```

自动存档标题 `starfarer_obf.jar#000897` 绑定专用 ASM 创建的独立显示槽，仍通过 v3 快照管理译文。普通写入不得绑定存档管理器的原 `Autosaving...` 控制串；没有批准译文时，新显示槽保留英文。

变更专用补丁后，按 `ordinary-site-delta.tsv` 的同一指令节点和原文重绑；同时复跑两个稳定目录，不把旧序号沿用到新基底。 字面百分号表也须重新核实并更新，缺失或失配的落点不得继续沿用。

## RC9 v3 四 Jar 构建入口

先对 API 和混淆 Jar 分别合并目录与绑定，再从审阅过的本地快照导入普通写入。将结果分别保存为
`$WritesDir/starfarer.api.jar.writes.tsv` 和 `$WritesDir/starfarer_obf.jar.writes.tsv`；没有获准译文时也保留空文件。
然后在 `jar_pre_processing/` 内运行：

```powershell
$StructureMaps = (Resolve-Path 'mappings/0.98.5a-RC9/structure').Path
$arguments = '"{0}" "{1}" "{2}" "{3}" "{4}" "{5}"' -f $StockCore, $StructureMaps, $ApiTiny, $ObfTiny, $WritesDir, $NewTempOutput
.\mvnw.cmd compile exec:java '-Dexec.mainClass=org.fossic.starsector.preprocessing.v3.Rc9BuildMain' "-Dexec.args=$arguments"
```

入口先校验两份普通写入清单，再从原版 RC9 依次执行结构补丁、专用显示补丁、普通写入。卢德多数条件的翻倍句和 Coureuse
探针指引依赖两份 Jar 的译文；只要选择相关 API 词条，`Rc9WriteDependencies` 就要求本组齐全，且配套原文、译文（包括空串和空格）
与已验证的组合完全一致。打捞记录的六条正文还各自依赖同 Jar 的单复数或拼接片段；需清空的片段必须显式写入空串。
配套词条可以独立审阅。单 Jar 隔离入口不能写入这些依赖组。
只有两个普通写入和四个归档均通过校验才发布到
`$NewTempOutput`，同时附结构补丁、普通落点变化和写入计数报告。输出目录必须是独立 TEMP 子目录下尚不存在的路径；不调用旧版
解耦器、ParaTranz API 或打包脚本，不覆盖现有汉化或安装目录。下面两个分阶段入口用于定位失败或独立复跑。

## RC9 原版 Jar 与结构基底

新流程从原版 RC9 Windows `starsector-core` 读取 API、混淆、公共与声音四个 Jar。先用下列入口执行 16 项结构补丁或守卫，
其中改名的混淆符号通过本版 Tiny 表绑定，已核对未改名的目标沿用稳定名称。全部归档通过 ASM 校验才生成隔离结构基底，
不运行解耦，不写 `original/`、`localization/` 或游戏目录，声音 Jar 的归档内容保持原样。
战役规则 UTF-8 补丁只在 CSV 合并器读取逻辑路径 `data/campaign/rules.csv` 时跨读块解码，涵盖该路径的原版和 Mod 来源，
保持规则解析、来源优先级、行来源及覆盖行为；其他 CSV 路径和通用文本读取不变。

在 `jar_pre_processing/` 内运行，`$Structured` 是 `%TEMP%` 独立子目录中尚不存在的目录：

```powershell
$StructureMaps = (Resolve-Path 'mappings/0.98.5a-RC9/structure').Path
$arguments = '"{0}" "{1}" "{2}"' -f $StockCore, $StructureMaps, $Structured
.\mvnw.cmd compile exec:java '-Dexec.mainClass=org.fossic.starsector.preprocessing.v3.Rc9StructureMain' "-Dexec.args=$arguments"
```

新流程继续以 `$Structured` 作为下节 `--before-ordinary` 的输入，再写入普通译文。旧版 Maven 默认命令保持原样。

## RC9 专用显示补丁隔离构建

使用 RC9 Windows 原版 core、同版的两份输入 Jar 和各自 `obf → intermediary` Tiny 表。输出目录须尚不存在，
且父目录已在 `%TEMP%` 的独立子目录下。以下命令从 `jar_pre_processing/` 运行：

```powershell
$arguments = '"{0}" "{1}" "{2}" "{3}" "{4}"' -f $StockCore, $OrdinaryOverlay, $ApiTiny, $ObfTiny, $NewTempOutput
.\mvnw.cmd compile exec:java '-Dexec.mainClass=org.fossic.starsector.preprocessing.v3.DisplayShadowMain' "-Dexec.args=$arguments"
```

此步骤用 Tiny 定位技能面板、技能树、船体插件选择器、两个管理员提示、Codex 快捷键、市场与情报行星标题、殖民警告、人物缺省字段、战备词根、舰船详情及联队技术数据卡，再核对原版方法结构、输入字面量及显示用途。
普通输入须排除下列加载点：

- `starfarer.api.jar#004976`：原版 `Target: ` 仍供情报名称和排序；仅在原版悬赏地图的标签使用中文。补丁在混淆 Jar 额外生成一个本次调用的内部载体类，原 Set 进入标记后原样取回。
- `starfarer.api.jar#000511`、`#000516`、`#000519`、`#000520`、`#000523`：只在月报原生行 `Label.create` 投影「殖民地」「危险津贴」「舰队」及船员工资。保留 `FDNode.name`、父子关系及排序；历史 RC8 原版工资名称使用旧语义，已有中文或识别不了的节点原样显示。禁止普通写入 `#000520` 和同一存档槽位的别名。实物测试使用 `-DmonthlyRow.stock`（RC9 原版 core 目录）和 `-DmonthlyRow.formal`（接入此专补前的审阅层目录）。
- `starfarer.api.jar#001430–001442`：`ItemEffectsRepo` 的原版控制值不改。只在 `GenericSpecialItemPlugin.addReqsSection` 的已验证原生提示中投影正文与着色区间；第三方 tooltip 保持原正文及公共高亮。动态星冕分流器条件按完整 live 键匹配，保留数字；`#000061` 仍由普通目录在专补后的同版位置写入。若运行真实 RC9 定向测试，向 `InstallRequirementDisplayPatchTest` 提供 `-DinstallReq.stock`（原版 API）以及接入本专补前的审阅层 `-DinstallReq.overlay`、`-DinstallReq.obf`、`-DinstallReq.common`（API、混淆、common Jar）。
- `starfarer.api.jar#001369–001370`：管理员统计沿用原版 `Administrator`。
- `starfarer_obf.jar#001461–001462`、`#004633–004636`、`#004671–004672`：保留商品图例／默认／Codex 模板存储与英文谓词、清理值，只在显示边界应用专用处理。
- `starfarer_obf.jar#001942–001945`：非受委任分支的警告语句和两色高亮统一由局部专用补丁生成。
- `starfarer_obf.jar#005032–005033`：只在人物军衔和职位标签显示「无」；不透明度判断仍用原版 `None`。
- `starfarer_obf.jar#002419`、`#003677–003678`：保留 Codex 设计类型谓词与两个加载默认值；只在改装列表设计类型单元格将精确的 `Common` 显示为「普通」。筛选 ID、颜色、排序及显式第三方值不改。可用 `-Drc9.hullmod.stock=<RC9 原版 starfarer_obf.jar>` 启用 `HullmodCommonDisplayPatchTest` 的原版字节码测试。
- `starfarer_obf.jar#002159`、`#002161`：联队相位系统只在最终显示行局部汉化，首个旧点由专用 ASM 覆盖，第二个保留原比较。
- `starfarer_obf.jar#002182`、`#002192`、`#002200`、`#002246`、`#002256`：舰船详情按显示边界分别写相位线圈、护盾角度和机动性，保留分类及数值格式化的英文比较。
- `starfarer_obf.jar#004715–#004717`、`#004726`、`#004729`：`StandardTooltipV2$3#createImpl(Z)V` 保留原版 `Level ` / `Mastery` / `.` 比较与裁剪谓词，仅在相等默认显示分支（标准与 Codex）投影「等级 <整数>」「精通」；同方法 8 处下游普通位点随 `+2` 偏移重绑。可用 `src/test/resources/v3/VerifyRelease525.java`（静态 `BytecodeVerifier` 及逐键 LDC 检查）与 `src/test/resources/v3/SkillTooltip5KeysReplayProbe.java`（标准／Codex 离屏 OpenGL 对照）复核重建产物。

两个 Jar 通过校验后才一并输出；补丁目标类之外的归档条目保持不变。默认命令以上批已验证的普通写入包为输入，供对照复跑。
**先补丁后写入的隔离流程**以仅完成结构补丁的两份原文字串 Jar 为输入，将 `$OrdinaryOverlay` 换为该目录，并在 exec 参数末尾加 `--before-ordinary`。将输出目录命名为 `patched`，再基于此目录生成普通词条的新版同版定位表，最后通过普通写入器构建译文。

该模式同时输出 `ordinary-site-delta.tsv`：记录补丁目标类中补丁前的字符串加载点、原文和补丁后的可执行指令序号。只追踪仍在原方法中的同一个 ASM 指令节点，且其字符串操作数未变；`-1` 表示补丁改写或移除，不可自动转交普通写入。表只用于同一版本的补丁前后核对，不作为跨版本匹配依据。`starfarer.api.jar#006030` 的精英化句式与标点从审阅后的普通译文写入，专用补丁只改局部的故事点构造，不再读取旧译前缀。两种隔离顺序都不解耦、不分发正式产物。

若要复跑船体插件点数通知的无界面回归，在此目录执行 `mvnw.cmd test-compile dependency:build-classpath`，并用随附 JRE
运行 `org.fossic.starsector.preprocessing.v3.ModPickerStoryProbe`。类路径包含 `target/test-classes`、Maven 依赖、输出的两份
Jar 和 RC9 其他游戏依赖，游戏原版的 API 和混淆 Jar 不重复加入。参数依次为普通写入后的 `starfarer_obf.jar`、专用补丁输出的
`starfarer_obf.jar`。沿用游戏的 `-noverify --enable-preview` 启动参数。探针替身只提供故事点余额等输入、取色哨兵和消息捕获器，
执行两份真实字节码中抽取的比较分支与正文拼接，未执行整个界面的扣点操作。

管理员探针分两步：在同一项目类路径（`target/classes`、`target/test-classes` 和 Maven 依赖）中运行
`org.fossic.starsector.preprocessing.v3.MarketAdminDisplayProbe`，依次传入普通混淆 Jar、专用补丁后的混淆 Jar、
已合并的混淆 Jar Tiny 和一个尚不存在的隔离输出目录。然后把探针生成的 `before/` 以及 RC9 游戏依赖加入编译类路径，
用 `javac -encoding UTF-8 --release 17` 编译 `src/test/resources/v3/MarketAdminRuntimeProbe.java` 到隔离目录；
使用随附 JRE 的 `-Xverify:all --enable-preview` 分别运行 `MarketAdminRuntimeProbe before` 和 `MarketAdminRuntimeProbe after`。
运行时类路径选对应的 `before/` 或 `after/`、探针编译目录、同阶段两份游戏 Jar 及 RC9 其他依赖，不重复加入原版 API／混淆 Jar。
探针执行真实生产方法和从对应 Jar 抽取的提示分支，核对说明、行业后缀与数值；不渲染提示框或验证字体裁剪。

用实际 RC9 归档复跑殖民补丁的指令差分测试时，给 `mvnw.cmd test` 提供 `colony.stockObf`、`colony.overlayObf`
和 `colony.common` 三个 `-D` 路径，分别指向原版混淆 Jar、尚未应用殖民专用补丁的同版混淆 Jar 和原版 `fs.common_obf.jar`。

殖民警告的离屏探针为 `src/test/resources/v3/ColonyWarningRuntimeProbe.java`。用 `javac -encoding UTF-8 --release 17`

技能组标题（`StandardTooltipV2$3`）复跑方式：先用 `Rc9BuildMain` 重建四 Jar；用 `test-compile dependency:build-classpath` 取得 ASM 类路径并编译 `src/test/resources/v3/VerifyRelease525.java` 与 `SkillTooltip5KeysReplayProbe.java`，先以随附 JRE 执行 `VerifyRelease525 <stockObf> <baseObf> <releaseObf> <outTsv>`（`BytecodeVerifier` 静态校验 + 5 键／16 暂挂／10 普通写对比），再在含兰亭字库和空 Mods 的隔离场景目录以 `-Xverify:none --enable-preview` 分别运行 `SkillTooltip5KeysReplayProbe base` 与 `SkillTooltip5KeysReplayProbe release`。

```
jar_pre_processing/
├── src/main/java/.../preprocessing/
│   ├── JarPreProcessorMain.java   # 主入口
│   ├── JarWorkspace.java          # 路径管理与文件 IO
│   ├── JarRewriter.java           # ASM Patch 调度器
│   ├── DecouplerRunner.java       # jar-string-decoupler 调用
│   ├── PatchGroup.java            # 组目录、类型与组间依赖
│   ├── PatchSelection.java        # 严格解析和校验组选择
│   ├── PatchRegistry.java         # 有序注册所有 Patch
│   ├── JarPatch.java              # Patch 接口
│   └── patches/                   # 各具体 Patch 实现
├── vendor/
│   └── jar-string-decoupler-1.0.1-all.jar
├── docs/                          # 截图等文档资源
└── pom.xml
```

## 添加新 Patch

1. 在 `patches/` 目录下新建实现 `JarPatch` 接口的类。
2. 由 Patch 的 `group()` 返回所属 `PatchGroup`；分组事实不要重复写在 Registry。
3. 在 `PatchRegistry` 的有序 catalog 中注册该类。Registry 只决定执行顺序并按
   Patch 自身声明的组筛选。
4. 若需新组，在 `PatchGroup` 中定义稳定 ID、类型和直接依赖。依赖仅用于严格校验，
   不会隐式启用或禁用其它组。
5. 补充 Registry 顺序、组声明和选择失败路径的单元测试。

优先复用 `AsmUtil`（精确查找）、`MethodEdits`（方法体与局部变量）、`EntryHooks`
（有限模式的入口返回）、`FrameSupport` 和 `InstructionRanges`。具体业务锚点与数量断言
仍由 Patch 负责；分配临时变量不会自动修复跨分支的帧，删除帧须维护后续压缩帧语义。
新增测试应检查 `ClassWriter(0)` 写出的真实结果，再执行可能重算帧的行为 fixture。
`PatchCompositionTest` 按 Registry 顺序验证默认汉化和禁用全部 Patch 两种配置；
在本目录运行 `./mvnw.cmd clean test`，组合测试需要 `game data/` 的四个原版 Jar。[写入器 CI](../.github/workflows/jar-writer-check.yml) 仅取预处理项目，在 JDK 17 和 25 上运行不依赖游戏文件的用途追踪、写入隔离与依赖检查；真实归档回放需在受信环境另行执行。

---

# 修改记录

本节记录当前版本中各 ASM Patch 的修改背景与 diff，以及其他需要手动维护的配置文件改动。

> 以下所有 diff 方向均为：`game data/`（未修改的游戏原文件） → `original/`（已手动修改后的版本），
> 即 `-` 行为游戏原始内容，`+` 行为我们的修改结果。

游戏本身的代码逻辑需要修改，以适应翻译后的文本。

### 6. 舰船信息页文本末尾丢字

**对应 ASM Patch**：`src/main/java/org/fossic/starsector/preprocessing/patches/ShipInfoSeparatorPatch.java`

![line_end_char_missing-1.png](docs/line_end_char_missing-1.png)
![line_end_char_missing-2.png](docs/line_end_char_missing-2.png)

**原因**：游戏原代码在列举多个词条时，每项末尾追加 `", "`（英文逗号+空格，2字符），再统一截去末尾2字符。为了使用中文全角逗号作为分隔符，需要将分隔符改为 `"，"`（1字符），并同步调整去尾长度，否则会多截或少截字符。

**修改方案**：将分隔符从 `", "` 改为 `"，"`，并将 `substring(0, length()-2)` 改为 `substring(0, length()-1)`。

**涉及文件**（均在 `starfarer_obf.jar`）：

**`starfarer_obf.jar:com/fs/starfarer/campaign/ui/S.class`、`starfarer_obf.jar:com/fs/starfarer/ui/newui/FleetMemberRecoveryDialog.class`、`starfarer_obf.jar:com/fs/starfarer/ui/newui/G.class`** — 各1处，模式相同：

```diff
- string = String.valueOf(string) + mod.getDisplayName() + ", ";
+ string = String.valueOf(string) + mod.getDisplayName() + "，";
  ...
- string = string.substring(0, string.length() - 2);
+ string = string.substring(0, string.length() - 1);
```

**`starfarer_obf.jar:com/fs/starfarer/ui/impl/StandardTooltipV2.class`** — 当前 0.98 `game data/` 与 `original/` 中未发现上述目标模式，预处理脚本仅保留 guard 检查；若后续版本重新出现该模式，strict 模式应失败并要求补充 patch。

**`starfarer_obf.jar:com/fs/starfarer/ui/impl/FleetMemberOrdnancePanel.class`** — 共3处，前两处为武器/插件列表，第三处含 `(D)`/`(S)` 标记：

```diff
// 武器/插件列表（前两处，变量名略有不同）
- object10 = hashMap.get(string5) + "×" + " " + string5 + ", ";
+ object10 = hashMap.get(string5) + "×" + " " + string5 + "，";
  if (...last element...) {
-     object10 = ((String)object10).substring(0, ((String)object10).length() - 2);
+     object10 = ((String)object10).substring(0, ((String)object10).length() - 1);
  }

// 改装列表（第三处，含 D-Mod/S-Mod 标记）
- object4 = mod.getDisplayName() + ", ";
+ object4 = mod.getDisplayName() + "，";
  if (bl8) {
-     object4 = mod.getDisplayName() + " (D), ";
+     object4 = mod.getDisplayName() + " (D)，";
  } else if (bl9) {
-     object4 = mod.getDisplayName() + " (S), ";
+     object4 = mod.getDisplayName() + " (S)，";
  }
  if (...last element...) {
-     object4 = ((String)object4).substring(0, ((String)object4).length() - 2);
+     object4 = ((String)object4).substring(0, ((String)object4).length() - 1);
  }
```

---

### 7. 敌对活动事件名称为英文 'Hostilities'

**对应 ASM Patch**：`src/main/java/org/fossic/starsector/preprocessing/patches/FactionHostilityNoManualPatch.java`

> **0.98 中不再适用**：当前 `original/starfarer.api.jar` 中仍保留 `Hostilities`，但 ParaTranz 导出数据中已有 `"Hostilities" -> "敌对活动"` 译文。后续预处理应依赖 `jar-string-decoupler` 解耦后由 ParaTranz 写回，不再作为 ASM 或手动替换项处理。

相关文件：`starfarer.api.jar: com/fs/starfarer/api/impl/campaign/intel/FactionHostilityIntel.class`

旧版本中代码直接引用了事件 tag `Tags.INTEL_HOSTILITIES`，曾计划通过手动修改返回值处理。

![hostilities_intel_title.png](docs/hostilities_intel_title.png)
![hostilities_intel_title-code.png](docs/hostilities_intel_title-code.png)

**当前处理方式**：不再手动修改此 class，保留原文字符串并交由 ParaTranz 流程写入译文。

---

### 8. 战斗页面舰船部署提示字体不显示

**对应 ASM Patch**：`src/main/java/org/fossic/starsector/preprocessing/patches/CombatDeploymentFontPatch.java`

相关文件：`starfarer_obf.jar: com/fs/starfarer/class/new/return.class`

![combat-ship_deployment_note.jpg](docs/combat-ship_deployment_note.jpg)
![combat-ship_deployment_note-after.jpg](docs/combat-ship_deployment_note-after.jpg)

**修改**：将字体从 `graphics/fonts/victor21.fnt` 改为 `graphics/fonts/victor16.fnt`。该类共有 2 处此字符串引用，均被替换。

```diff
- d d2 = new d(string, "graphics/fonts/victor21.fnt");
+ d d2 = new d(string, "graphics/fonts/victor16.fnt");
```

---

### 9. 战役界面左上角日期显示宽度不足

**对应 ASM Patch**：`src/main/java/org/fossic/starsector/preprocessing/patches/CampaignDateWidthPatch.java`

相关文件：`starfarer_obf.jar: com/fs/starfarer/campaign/ui/Oo0o.class`

![campaign_date_overlap.png](docs/campaign_date_overlap.png)

**修改**：
1. 日期显示末尾加上 `"日"` 字。
2. 调整各显示元素宽度：年份/周期 60→100，月份 38→55（较原汉化宽度 50 加宽 10%），日期 35→50，整体组件 135→150。

```diff
- this.ø0Oo00 = new d(campaignClock.getDay() + ",", ...);
+ this.ø0Oo00 = new d(campaignClock.getDay() + "日,", ...);

- this.OOOo00.setSize(60.0f, ...);   // 年份/周期
- this.do.this$do.setSize(38.0f, ...); // 月份
- this.ø0Oo00.setSize(35.0f, ...);   // 日期
- this.setSize(135.0f, 28.0f);       // 整体
+ this.OOOo00.setSize(100.0f, ...);
+ this.do.this$do.setSize(55.0f, ...);
+ this.ø0Oo00.setSize(50.0f, ...);
+ this.setSize(150.0f, 28.0f);
```

---

### 10. 存档列表页存档保存日期未按中文格式化

**对应 ASM Patch**：`src/main/java/org/fossic/starsector/preprocessing/patches/SaveDateLocalePatch.java`

相关文件：`starfarer_obf.jar: com/fs/starfarer/campaign/save/LoadGameDialog$o.class`

![save_date_locale.png](docs/save_date_locale.png)

**修改**：将日期格式和 Locale 改为中文。

```diff
- SimpleDateFormat simpleDateFormat = new SimpleDateFormat("EEE, MMM d, yyyy, hh:mm a", Locale.ENGLISH);
+ SimpleDateFormat simpleDateFormat = new SimpleDateFormat("yyyy年M月d日 HH:mm:ss", Locale.CHINESE);
```

---

### 11. 星球列表页部分列宽度不足

**对应 ASM Patch**：`src/main/java/org/fossic/starsector/preprocessing/patches/PlanetListColumnWidthPatch.java`

相关文件：`starfarer_obf.jar: com/fs/starfarer/campaign/ui/intel/PlanetListV2.class`

**修改**：调整 SL（稳定点）和 Class（等级）列的宽度。

```diff
- this.øÓØ000.addColumn(..., "SL",    50.0f, ...);
- this.øÓØ000.addColumn(..., "Class", 65.0f, ...);
+ this.øÓØ000.addColumn(..., "SL",    75.0f, ...);
+ this.øÓØ000.addColumn(..., "Class", 60.0f, ...);
```

改动前后列宽对照：

| 列 | 改动前 | 改动后 |
|---|---|---|
| Name（名称） | 230+（浮动） | 230+（浮动） |
| Type（类型） | 270+（浮动） | 270+（浮动） |
| Location（位置） | 85 | 85 |
| Pop.（人口） | 60 | 60 |
| SL（稳定点） | 50 | 75 |
| Class（等级） | 65 | 60 |
| Hazard（危险度） | 75 | 75 |
| Dist（距离） | 60 | 60 |

---

### 12. 星系地图星系名称字体偏小

**对应 ASM Patch**：
- `src/main/java/org/fossic/starsector/preprocessing/patches/StarSystemMapFontPatch.java`

**背景**：星系地图的星系名称 label 在缩放时会在两档字体间切换：

- 缩放值 > 阈值 → 小字（原为 `graphics/fonts/victor10.fnt`）
- 缩放值 ≤ 阈值 → 大字（原为 `graphics/fonts/victor14.fnt`）

切换逻辑位于通用地图标记父类 `starfarer_obf.jar: com/fs/starfarer/coreui/A/ooOO.class`。

汉字在原始小字体下可读性较差，因此将两档字体整体上调一级。

**修改：两档字体整体上调**

涉及文件：`starfarer_obf.jar: com/fs/starfarer/coreui/A/ooOO.class`

Patch 先替换大字体 `victor14.fnt` → `victor16.fnt`，再替换小字体 `victor10.fnt` → `victor14.fnt`，避免新写入的小字体 `victor14.fnt` 被二次替换。

```diff
- object = f5 > this.ö00000() ? "graphics/fonts/victor10.fnt" : "graphics/fonts/victor14.fnt";
+ object = f5 > this.ö00000() ? "graphics/fonts/victor14.fnt" : "graphics/fonts/victor16.fnt";
```

---

### 13. 情报页优先标签汉化后重复

**对应 ASM Patch**：`src/main/java/org/fossic/starsector/preprocessing/patches/IntelPutFirstTagIdPatch.java`

相关文件：`starfarer_obf.jar: com/fs/starfarer/campaign/comms/v2/EventsPanel.class`

**原因**：游戏按英文标签 ID 统计情报数量，但补充 `putFirst` 标签时误将配置中的
本地化显示名加入统计表。英文配置的 ID 与显示名相同，问题不会显现；汉化后会同时
出现例如 `New` 和 `新消息` 两个键，最终生成两个同名按钮。

**修改**：补充 `putFirst` 标签时使用配置 ID，显示按钮时仍使用本地化 `name`。

```diff
- countingMap.add(tagSpec.getName(), 0);
+ countingMap.add(tagSpec.getId(), 0);
```

Patch 只替换紧邻 `CountingMap.add(Object, int)` 的一处 getter 调用，并验证后续两处
合法的显示名读取保持不变。

---

### 14. 高 DPI 缩放下窗口模式错误隐藏边框

**对应 ASM Patch**：`src/main/java/org/fossic/starsector/preprocessing/patches/WindowDecorationPhysicalResolutionPatch.java`

相关文件：`starfarer_obf.jar: com/fs/starfarer/combat/CombatMain.class`

**原因**：游戏用启动分辨率与 `Toolkit.getScreenSize()` 返回的桌面尺寸判断窗口是否铺满
屏幕。Windows 开启 DPI 缩放后，启动分辨率是物理像素，而 AWT 返回的是逻辑像素；
例如 2560×1600、缩放 150% 时会被报告为约 1707×1067，使 1920×1080 窗口被误判为
铺满屏幕并自动隐藏边框。

**修改**：改用 LWJGL 返回的物理桌面分辨率进行比较。仅修正自动隐藏边框的判定，
不改变真正全屏、显式无边框和 `alwaysUndecoratedAtFullscreen` 设置的行为。

> **维护备注**：预计游戏下一版本会在原版中修复此问题。本 Patch 属于临时兼容修复；
> 升级目标游戏版本时应优先检查原版实现，若上游修复已包含等价逻辑，则移除此 Patch。

```diff
- Toolkit.getDefaultToolkit().getScreenSize().width
- Toolkit.getDefaultToolkit().getScreenSize().height
+ Display.getDesktopDisplayMode().getWidth()
+ Display.getDesktopDisplayMode().getHeight()
```

---

### 15. 航行状态栏地形名称出现尾随逗号

**对应 ASM Patch**：`src/main/java/org/fossic/starsector/preprocessing/patches/TerrainStatusBarSeparatorPatch.java`

相关文件：`starfarer_obf.jar: com/fs/starfarer/ui/newui/public.class`

**原因**：游戏按内部地形表的原始条目位置判断是否在名称后绘制分隔符，之后才跳过
名称为 `null` 的地形；较长或不可见的后续名称也可能被状态栏裁掉。此时最后一个可见
名称后会留下一个 ASCII 逗号。

**修改**：仅把该控件唯一的逗号常量改成一个空格。多个地形名称之间仍有间距，末尾
空格则不可见。这里刻意不改控制流、局部变量或 StackMap：游戏随附的、关闭字节码验证
的 Zulu 17 C1 编译器会在热点编译这个高度混淆的方法时因结构改写而崩溃。

```diff
- 如果当前条目不是原始表最后一项：绘制英文逗号
+ 如果当前条目不是原始表最后一项：绘制空格
```

---

### 16. 数据百科特殊类型武器错误通过其它类型筛选

**对应 ASM Patch**：`src/main/java/org/fossic/starsector/preprocessing/patches/CodexWeaponTypeFilterPatch.java`

相关文件：`starfarer.api.jar: com/fs/starfarer/api/impl/codex/CodexDataV2$21.class`

**原因**：原版武器通常用 `type=BALLISTIC/MISSILE/ENERGY` 表示基础类型，再用
`mountTypeOverride=HYBRID/COMPOSITE/SYNERGY/UNIVERSAL` 表示特殊挂载分类。原版筛选器
先按特殊挂载类型放行，再明确拒绝未选中的三种基础类型，最后默认返回 `true`。

部分 mod 直接把特殊类型写入武器的 `type`，且不设置 `mountTypeOverride`。此时
`getType()` 与 `getMountType()` 都是例如 `COMPOSITE`；未选择“复合”时，它仍会避开
三种基础类型的拒绝分支，并被末尾默认值错误放行到“能量”“通用”“光束”等列表。
按钮计数使用另一段严格判断，所以还会出现计数正确而列表内容错误。

**修改**：保留原版基础类型与特殊挂载类型可以交叉匹配的行为，只把末尾默认放行改成
对四种特殊 `getType()` 的严格检查。直接定义为复合、混合、协同或通用的 mod 武器必须
选中自身类型（或由前面的挂载类型判断命中）才能显示；普通基础类型及未知扩展类型仍
沿用原版回退行为，降低 mod 兼容风险。

注入逻辑不新增跳转、Label 或 StackMap frame，而是使用布尔按位组合完成判断，避免改写
该混淆类的控制流。测试直接读取 0.98a-RC8 原始类，校验原始锚点、四类字段访问和最终
无分支保护结构。

```diff
- 未被实弹、导弹、能量拒绝：默认显示
+ 若 getType() 是特殊类型：仅在对应类型已选择时显示
+ 其它类型：保留原版默认行为
```

---

### 17. 屏幕顶部提示的高亮位置偏移

**对应 ASM Patch**：`src/main/java/org/fossic/starsector/preprocessing/patches/TopMessageHighlightLayoutPatch.java`

相关文件：`starfarer_obf.jar: com/fs/starfarer/campaign/ui/O00O$o.class`

**原因**：顶部消息在标签尚未取得最终宽度时就按当前文本计算高亮索引。中文文本会进入
CJK 排版路径，该路径可能在初始的零宽度布局中插入换行并删除断行空格。消息随后调用
`autoSize()` 恢复成最终单行文本，却不会重新计算之前保存的高亮范围，因此数字等动态
内容的颜色会落到错误字符上。

**修改**：在设置高亮前先调用一次 `autoSize()`，使高亮查找基于最终文本。消息显示阶段
原有的尺寸更新保持不变；Patch 不修改分支、局部变量或 StackMap，并严格校验原版创建、
设色和高亮调用的结构。

```diff
  label.setColor(baseColor);
+ label.autoSize();
  label.getRenderer().setHighlightColor(highlightColor);
  label.getRenderer().highlight(highlightText);
```

---

### 18. 牵引线缆船插提示框宽度异常

**对应 ASM Patch**：`src/main/java/org/fossic/starsector/preprocessing/patches/TowCableTooltipWidthPatch.java`

相关文件：`starfarer.api.jar: com/fs/starfarer/api/impl/campaign/TowCable.class`

**原因**：原版 `TowCable` 直接实现 `HullModEffect`，其 `getTooltipWidth()` 固定返回 `0`，
没有继承 `BaseHullMod` 的标准提示框宽度 `369`。该船插虽在原版中隐藏，仍可能被 Mod 引用；
中文可按字符换行，因此零宽度提示框会把描述排成一条很长的竖线。

**修改**：仅将 `TowCable.getTooltipWidth()` 的返回值改为原版标准宽度 `369`。Patch 严格
校验目标方法仍为唯一的 `FCONST_0; FRETURN` 指令序列，不改变其它船插或 Mod 自定义宽度。

```diff
- return 0.0f;
+ return 369.0f;
```

---

### 19. 大地图实体提示的势力与关系高亮错位

**对应 ASM Patch**：`src/main/java/org/fossic/starsector/preprocessing/patches/CampaignEntityTooltipHighlightLayoutPatch.java`

相关文件：`starfarer_obf.jar: com/fs/starfarer/ui/impl/F$2.class`

**原因**：实体提示先在 Label 尚未取得最终宽度时解析势力名和关系文本的高亮范围，之后
才调用 `autoSizeToWidth()`。中文文本在初始零宽度布局中会被临时插入换行；最终布局会
恢复正常文本，却不会重算已保存的高亮索引。因此势力色可能落到逗号上，而被换行拆开的
关系文本没有找到匹配范围，表现为关系颜色缺失。

**修改**：把原有的 `autoSizeToWidth()` 调用块移动到高亮解析之前。原宽度公式、调用次数、
高亮颜色、控制流、局部变量和 StackMap 均保持不变；Patch 同时校验目标 Label 字段、两项
高亮数组和宽度计算结构，原版代码发生漂移时中止构建。

---

### 20. 高亮颜色数组含空项时偶发崩溃

**对应 ASM Patch**：`src/main/java/org/fossic/starsector/preprocessing/patches/RendererHighlightColorNullPatch.java`

**原因**：底层文本渲染器允许单项高亮颜色为空，并在部分路径中把它视为“使用默认
高亮色”，但透明度重算的另一条路径会直接调用该空项的 `Color.getAlpha()`。模组若传入
含空项的颜色数组，便可能在界面刷新或存档期间触发 `NullPointerException`；原版代码也
存在同一缺陷，只是原版内容较少生成这种输入。

**修改**：在底层渲染器保存颜色数组前进行规范化。空数组引用仍原样保留；不含空项的
数组保持原对象；仅对含空项的数组创建副本，并以渲染器默认高亮色补齐，默认色意外为空
时退回白色。补丁把自包含的私有静态规范化方法直接加入目标类，不依赖动态字体运行时，
并严格校验目标字段、setter 和唯一数组写入结构。

```diff
+ label.autoSizeToWidth(width - margin * 2);
  label.getRenderer().highlight(factionName, relationshipText);
  label.getRenderer().setHighlightColors(factionColor, relationshipColor);
- label.autoSizeToWidth(width - margin * 2);
```
