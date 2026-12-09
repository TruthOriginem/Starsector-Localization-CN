# 0.98 Jar 词条 v2 基线对账

这是迁移计划 [#113](https://github.com/TruthOriginem/Starsector-Localization-CN/issues/113) 的只读步骤。
输入是 0.98a-RC8 Windows 原版在旧流程中的两种状态，以及当前的 v2 词条快照。输出逐条记录旧 key
在解耦前已打补丁 Jar 的使用点候选。不发 v3 ID、不写 Jar、不访问 ParaTranz。

## 准备基线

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
| `Base value for colony size`、`<none>` | 分别有两个显示用加载点，按各自使用点走通用写入，不修改公开字段。 |
| 巡逻返航阶段 `d` | 字段及三个加载点均用于阶段标识，保留英文 `d`；显示文案 `returning to` 按原显示词条处理。 |
| `Cut comm link`、`Persuade`、`Surrender`、`Threaten` | 归入同一个战役对话专用补丁待办，普通迁移中保留原文。详见下方专用处理队列。 |

本次为只读静态复核。冻结 v3 基线前仍需核准保留词条的显示用途、生成 key 对照并验证新旧写入差异。

## 同版本影子验证

用 0.98a-RC8 Windows 的隔离预处理产物作为唯一基底。仅对能与 v2 快照及现有汉化 Jar 一致对账的
写入点分配**临时** v3 ID，从 Tiny 逆查类和方法，再由 ASM 替换同一基线上的字符串加载指令。定位
使用对账得到的同版本有效指令序号与精确原文；该序号以及这批临时编号不用于跨版本匹配，也不供
ParaTranz 导入。复核通过也不代表每条译文已经确认了显示用途。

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

完整结构基底尚未进行全量译文重绑定。上一版 12 项补丁的隔离产物上曾重绑定并试写 9,644 处
（API 6,621，混淆 Jar 3,023）；逐点复查 52,905 个加载点，只有批准试写的位置变化，未改条目
解压内容相同，1,384 个翻译改动类通过 ASM 及原版 JRE 配置类加载。该数字不代表完整基底的
写入结果。下一步在完整基底重跑全部 12,518 个普通加载点的绑定，先前因高亮补丁排除的 20 个点
也重新进入候选。RC9 尚未在游戏内验收；战役对话仍单独挂起，原文保留。

## 专用处理队列

| 分类 | 条目与处置 |
| --- | --- |
| 已确认需要拆分显示与动作值 | 战役对话四项合用一个待实施的专用 ASM 补丁。用中间名定位到实际显示入口，只用 v3 译文替换显示标签；原列表、动作值、常量和回传比较维持原样。验收时实机点选四项，确认中文显示与原来的分支。 |
| 已有结构补丁 | 现有[预处理补丁目录](../../jar_pre_processing/README.md)作为迁移清单，按 RC9 原版验证其目标和前置条件，独立于普通词条对齐；`Hostilities` 仅作守卫，词条仍走通用路径。 |
| 需确认后才新增专用补丁 | 单一加载值流向显示和逻辑，或 UI 直接使用字段、动态拼接、引导常量而无法绑定独立 `ldc`。先确认玩家可见入口和内部值，再决定是否做窄范围补丁；不按字节码形态直接列为必做项。 |
| 不需要补丁 | 旧槽、元数据、内部阶段 ID `d` 保留原值；`ConstantValue` 字段也保持原样。已有独立显示加载点的 `Base value for colony size`、`<none>` 走普通写入。 |

RC8 旧汉化同时改了这四项的 14 处列表输入和 3 处回传比较。RC9 仍存在这些列表写入及比较，
但在四个原版 Jar 中未找到列表 getter 的直接调用者，暂无法确定显示入口或排除间接调用。
专用处理在确认入口前先挂起，不阻塞普通词条影子迁移；未确认的使用点保持原文。
