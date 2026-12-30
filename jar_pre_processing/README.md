# Jar 预处理工具

## RC10 v3 四 Jar 构建入口

从仓库根目录运行。`ORIGINAL_GAME_FOLDER` 指向仓库外的只读游戏根目录，其中应包含
`starsector-core`。需要干净的 Git 检出、与原版匹配的 Windows 版本清单、完整的当前词条和汉化文本、
JDK 17 或以上，以及本地已缓存的 Maven Wrapper 指定版本、插件和依赖。Java 工程在独立临时目录离线编译。

```powershell
uv sync --locked
uv run --locked ss check
uv run --locked ss build
```

`build` 按当前提交组装所有字体，结果在 `build/` 的独立子目录。`ss package` 会自行构建，
安装包输出到 `dist/`。两者均不下载译文，也不改写游戏目录。切换源码、映射或版本后应重新构建，
不能拼接已有 Jar 或单独移植 class 文件。

[构建驱动](../ss_tool/jars.py)按 Jar 合并稳定目录与补丁后绑定，校验[本地快照与联审组](../data/mappings/jar/README.md)，
生成 API、OBF 写入清单，并从舰船描述的有效值生成 `unidentified-vessel.txt`。`SnapshotPlanCheck`
核对清单、显示层 Tiny 和跨包依赖。`BuildMain` 复核依赖后，从只读原版按以下顺序构建：

1. `StructureMain` 按结构映射生成四 Jar 基底，包括原版问题修复和中文排版支持。
2. `DisplayShadowMain` 核对原版调用，按用途联改固定常量或应用必要的局部逻辑，记录普通写入点的位移。仅预检的用途不改指令。
3. `OrdinaryShadowMain` 在补丁后的 `starfarer.api.jar` 和 `starfarer_obf.jar` 上按位置写入，校验联动条件，派生配套常量并回读。派生位置不另设普通词条。
4. 从结构基底取 `fs.common_obf.jar` 和 `fs.sound_obf.jar`。`Rc10StructureGuard` 将四份成品逐包与原版比较，失败不发布。三种字体共用通过检查的四个 Jar。

单独诊断 Java 构建时，`BuildMain` 依次接收原版核心目录、结构映射目录、API Tiny、OBF Tiny、
写入清单目录和新输出目录。清单目录须同时含两份 `*.jar.writes.tsv` 和上述判据文件。输出目录必须尚不存在，
其父目录应为 `java.io.tmpdir` 下已建的独立子目录。`structure-patches.tsv` 记录结构阶段补丁，
`ordinary-site-delta.tsv` 记录普通位置变化，`ordinary-writes.tsv` 统计清单写入项，不把派生操作数另计为词条。

普通词条的写入位置以[当前绑定](../data/mappings/jar/bindings/)为准，指令序号只用于定位。
[快照导入器](../para_tranz/jar_loader/v3_snapshot.py)核验后从写入清单排除 OBF 的四处交易行 ID 前缀 `buy:`、`sell:`。开发者专用界面和日志不纳入当前绑定。交易显示动词、普通菜单和武器编组提示按各自绑定处理。
[编号账本](../data/mappings/jar/numbering/)中的退役号永久保留，禁止复用。
已退役用途转为普通写入时，可承接历史译文和评论，但须另用有效稳定键。

## 现行写入边界

优先用已有数据，其次是原位文本或数值。显示值参与判断时，先核实全部内置生产者、比较、存储和读取路径，
能封闭核对才联改常量。不要按相同原文批量替换，也不要为边缘文案增加复杂注入；必要时说明理由并保留英文。

### 数据和普通词条

| 用途 | 写入与保留项 |
| --- | --- |
| 情报标签 | `data/config/tag_data.json` [补齐 17 项默认显示名](../ss_tool/intel_tags.py)，只译 `name`。按钮显示名称，`putFirst` 计数和「重大事件」快捷键判定均读英文 ID。 |
| 不明舰船 | `descriptions.csv` 指定的 `SHIP.text2` 须整组为「不明舰船」或整组回退英文。同步派生小写比较值，命中后原生读取 `getText3()`。回读 CSV 时还要排除其他舰船的 `text2` 或 `text2` 缺省时的 `text1` 首段误命中。 |
| 安装条件 | `ItemEffectsRepo.<clinit>` 中的条件名成组写入，非空且互异。星冕分流器距离前后缀在数字两侧保留半角空格，数字取运行时字段。资格检查、百科、筛选与提示共用字段，不译条件和商品 ID。 |
| 殖民警告 | 衔接语、警告正文和负面高亮短语成组写入，短语在拼接文本中须恰好出现一次。整组写入时才把前缀派生为空串，让动态势力名居首。保留原生拼接、着色和独立的受委任分支。 |
| 战备面板 | 舰船、战机联队和战机名词在原位翻译。面板和配置的 CR 插件接收同一名词，保留原生格式化、战备数值与分级。 |
| 悬赏地图标记 | `BaseCustomBounty.callAction` 的「目标: 」保留唯一的半角冒号和末尾一个半角空格。原版裁剪并高亮首个冒号前的文字；标题也用于情报名称和排序，同名标记仍按对象区分。 |
| 百科快捷键 | `GENERAL_CODEX` 未绑定时显示的 `UNBOUND`（OBF `#005233`）按普通词条独立写入或回退。译文须为非空白单行，不得用半角尖括号包裹，不参与 `<none>` 判等。 |
| 百科改装表头 | 两个表头分别普通写入，可独立回退。`beginTable` 用标题作临时随机列 ID 的前缀，保留四档费用对应关系。与百科武器类型筛选修复分开验证。 |

**故事点须跨包联审**。 `Misc.STORY` 保持可变，中文组仅把默认值派生为「故事」。技能与专长说明、角色升级、
船体插件、恢复舰船及其他正文和高亮仍读取原字段。普通词尾用「点」，只去掉字段与词尾之间的词内空格，
保留数量分隔、换行、格式参数和额外经验的字面百分号。API、OBF 拼接组、默认值及词内空格须一并生效或一并回退，
不得单包写入。核对零、单数、复数、满级分支和高亮，不改变消耗或经验计算。

### 显示与判断共用的常量

- 通用未绑定标记 `<none>`（OBF `#003828`）保留半角尖括号，由它派生两处键名和两处比较值。自动存档从生效标题派生两处小写匹配串；回退英文时保留 `auto`。不改按键码或存档标识。
- 产业的「全面短缺」与「 短缺」配对，派生提示 `contains` 和人口产业 `SHIPS` 分支 `replaceAll` 使用的「短缺」。供给、需求减免和燃料加成描述与商品提示的判断统一为「管理员」，保留修正项 ID 和重算逻辑。
- 舰体、武器和船体插件加载器对缺失或空制造商统一取「普通」，百科和提示同步判断。非空名称和配色逻辑不改，蓝图与改装直接保存、恢复本版筛选键。
- 称谓只改 `Misc` 中的初值，保留原生选择与剧情替换。军衔和职位缺省同用「无」，原生比较决定是否隐藏重复职位。`CoreScript` 在创建月报节点时写固定标题，保留账务路径，不按文本匹配玩家命名。
- 联队和舰船详情的相位系统缺省名与判等同用「相位线圈」。护盾角度、机动性标题与私有格式化方法中的判断联改，保留角度上限、差值及独立的 `travel speed` 判断。
- 百科单键、双键模板与「数据百科」判据配套，保留键名槽和原英文清理正则。技能标题的「等级 」和「精通」与技能组名配套，保留自定义分支；解锁说明按中文短描述的末尾「。」裁剪。
- 市场和行星情报标题同步使用「行星」后缀和「巨行星」判据，沿用各自原生分支。恒星线索另按下节处理。

**舰级和位置文本只改原调用的正则及必要的替换串**。 生产蓝图、舰级提示和存档、战斗背景标题从开头识别独立的
`class` 或「级」标记，保留约定的半角连字符及空格，避免改写玩家方案名。人物悬赏把藏身语义放在人称后的独立前置语，
中文直接接 `BreadcrumbSpecial.getLocatedString` 的完整位置描述。英文替换只匹配开头的 `orbiting `、`located in `
或 `located inside `。勘测只去掉开头的 `located ` 或「正在」「正沿轨道」的首字「正」，不扫描或改写地名中的同文。

## 最小结构与验证

尽量保持原版类结构和供 Core Mod 定位的指令形状。常量不足时优先等栈局部替换，最后才加必要逻辑。
禁止增删类、改动字段、继承、既有签名或可见性，不新增构造重载或静态初始化。已有 `<clinit>` 只改核准的同类型字面量。
同类型字面量以外的方法体差异及新增的 `private static synthetic` 方法须逐项命中 `Rc10StructureAllowlist`。
白名单只限定允许范围，不能代替用途、值和字节码检查。辅助方法必须在本类有调用，不能缺失或闲置。
每个例外都要说明原版风险和最小修改范围，给出正反例。按成品差异评估，不靠合并补丁、内联大段代码或删除检查精简。

- `SDResolution` 保留狮心卫队英文名称筛选，按个人舰队身份让 Caden 跳过随机和保底倒戈；Achilles 抵达 Volturn 时只移交 ID 为 `askonia_nav_buoy` 的目标，不依赖浮标译名。配套的非 Jar 渲染仅将霸主交付行星杀手的两处上将专属对话条件改为 `$rankId == spaceAdmiral`，保留结算脚本。
- `BaseLocation.getId()` 从原名生成内部 ID。只在 `getDisplayName()` 对真实超空间的默认名返回「超空间」，存档列表直接读取保存的地点描述，不替换同名地点。
- 恒星线索保留 `BreadcrumbSpecial` 的原分支顺序，类型判断和颜色去后缀分别用 `matches`、`replaceAll`，计数与查找共用分类。中文只匹配已核准的完整类型名，类型标签不能与颜色键冲突。`getLocationDescription` 仅在中文固定前缀清理冠词，保留英文模板和星座名。
- [结构补丁](#结构补丁与核对要点)按界面和用途核对。字体、列宽、日期和提示宽度等能用常量解决的调整不扩展控制流。

**警告与失败**： 快照提示变量、标签或特殊字符变化，或 Java 输出 `SS_WARN:` 提示拼接或排版风险时，
按实际拼接和高亮位置复核。例如未绑定键位的尖括号可能触发标签警告，须核对显示值和派生比较值。
格式参数不符、必需联动缺项、绑定漂移、回读不符或结构越界均应中止。
修改白名单前逐项对照源码、调用和分支差异，禁止批量导入报告。变更绑定时同步核对 Tiny、联审与写入回读，
从源码重建四 Jar。覆盖目标与非目标、中文与回退路径；构建检查不能代替 JVM 验证、实机排版或存读档测试。

**兼容边界**： 首发须保护原版功能、任务、经济、玩家正常输入和本版新档的保存、重载与继续游戏。Mod 若依赖英文判等、
共享字段、同名分类、排序或特殊命名，需自行适配。无需兼容中英文互换档、第三方汉化档或开发测试档，不为历史值增加转换代码。
正式发布后的同游戏版本汉化更新须保护已发布中文档；安装器始终须保护用户文件。

## 添加新 Patch

先区分普通绑定、`v3/` 的用途检查与专用改写、结构阶段的 `JarPatch`。RC10 结构入口 `StructureMain.patches()`
按 Registry 顺序核对映射或稳定目标，再接入渲染器和规则读取补丁。新增补丁须同时核对 Registry 和结构入口。
以下步骤适用于 Registry 管理的补丁：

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
在本目录运行 `./mvnw.cmd clean test`。依赖游戏文件的测试须在受信环境中指定对应的原版输入，核对测试报告中的跳过项。
[写入器 CI](../.github/workflows/jar-writer-check.yml) 在 JDK 17 和 25 上运行不依赖游戏文件的用途追踪、写入隔离与依赖检查。

## 结构补丁与核对要点

[结构入口](src/main/java/org/fossic/starsector/preprocessing/v3/StructureMain.java)决定补丁的执行顺序和目标类。
下文的 `patch/…` 是中间名，实际类名和方法名见 [OBF 映射](../data/mappings/jar/tiny/0.98.5a-RC10/structure/starfarer_obf.jar.tiny)和[渲染器映射](../data/mappings/jar/tiny/0.98.5a-RC10/structure/fs.common_obf.jar.tiny)。

### 舰船信息与提示框

[ShipInfoSeparatorPatch](src/main/java/org/fossic/starsector/preprocessing/patches/ShipInfoSeparatorPatch.java) 使用全角逗号 `，` 分隔列表项。拼接和裁剪必须配套：末项仅截去一个字符，保留舰船改装名末字和 `(D)`、`(S)` 标记。

- `patch/MarketShipInfo`、`patch/FleetShipInfo` 和 `FleetMemberRecoveryDialog` 各核对一处拼接与裁剪。
- `FleetMemberOrdnancePanel` 核对两处武器和插件列表、一处带标记的改装列表。
- `StandardTooltipV2` 只做检查。如果命中相同模式，停止构建并复核用途。

[TowCableTooltipWidthPatch](src/main/java/org/fossic/starsector/preprocessing/patches/TowCableTooltipWidthPatch.java) 将 `TowCable.getTooltipWidth()` 固定为 `369`，与 `BaseHullMod` 的标准宽度一致，避免中文按单字竖排。写入前校验原版方法的有效指令仅为 `FCONST_0; FRETURN`。其他船插和 Mod 自定义宽度不受影响。

### 字体、日期与列表布局

| 界面 | 补丁和目标 | 显示要求 |
|---|---|---|
| 战斗部署提示 | [CombatDeploymentFontPatch](src/main/java/org/fossic/starsector/preprocessing/patches/CombatDeploymentFontPatch.java) · `patch/CombatDeployment` | 两处提示均使用 `graphics/fonts/victor16.fnt`。 |
| 星系地图 | [StarSystemMapFontPatch](src/main/java/org/fossic/starsector/preprocessing/patches/StarSystemMapFontPatch.java) · `patch/SystemMap` | 缩放值大于阈值时用 `victor14.fnt`，否则用 `victor16.fnt`。先处理大字再处理小字，避免重复替换。 |
| 战役日期 | [CampaignDateWidthPatch](src/main/java/org/fossic/starsector/preprocessing/patches/CampaignDateWidthPatch.java) · `patch/CampaignDate` | 日期后缀为 `日,`。年份、月份、日期和整体组件宽度分别为 `100`、`55`、`50` 和 `150`。 |
| 存档列表 | [SaveDateLocalePatch](src/main/java/org/fossic/starsector/preprocessing/patches/SaveDateLocalePatch.java) · `LoadGameDialog$o` | 保存时间按 `yyyy年M月d日 HH:mm:ss` 显示，使用 `Locale.ENGLISH`。 |
| 行星列表 | [PlanetListColumnWidthPatch](src/main/java/org/fossic/starsector/preprocessing/patches/PlanetListColumnWidthPatch.java) · `PlanetListV2` | `SL` 列宽 `75`，`Class` 列宽 `60`，其他列使用游戏默认宽度。 |

### 情报与数据百科

- [FactionHostilityNoManualPatch](src/main/java/org/fossic/starsector/preprocessing/patches/FactionHostilityNoManualPatch.java) 在结构阶段校验 `FactionHostilityIntel` 中的 `Hostilities` 原文。事件标题「敌对活动」由 v3 普通绑定写入。
- [IntelPutFirstTagIdPatch](src/main/java/org/fossic/starsector/preprocessing/patches/IntelPutFirstTagIdPatch.java) 在 `patch/IntelPanel` 中按标签 ID 补入 `putFirst` 计数键、判断 `Major events` 的 `TAB_4` 快捷键。`addTag(id, name, …)` 分别接收内部 ID 和显示名。核对「新消息」只出现一次，且「重大事件」快捷键生效。
- [CodexWeaponTypeFilterPatch](src/main/java/org/fossic/starsector/preprocessing/patches/CodexWeaponTypeFilterPatch.java) 在 `CodexDataV2$21.matchesTags` 中先检查挂载类型，再检查武器自身类型。直接将 `getType()` 设为 `HYBRID`、`COMPOSITE`、`SYNERGY` 或 `UNIVERSAL` 的武器只有匹配挂载筛选或选中自身类型才显示。基础类型和未知扩展类型遵循原版规则。核对列表与按钮计数一致，并检查四类字段访问和布尔组合，禁止新增跳转、Label 或 StackMap 帧。

### 窗口与航行状态栏

[WindowDecorationPhysicalResolutionPatch](src/main/java/org/fossic/starsector/preprocessing/patches/WindowDecorationPhysicalResolutionPatch.java) 在 `CombatMain` 中使用 LWJGL 的 `Display.getDesktopDisplayMode()` 取得物理桌面分辨率，判断是否自动隐藏边框。以 2560×1600、缩放 150% 的桌面为例，1920×1080 的普通窗口应保留边框。真正全屏、显式无边框和 `alwaysUndecoratedAtFullscreen` 设置遵循原版规则。

[TerrainStatusBarSeparatorPatch](src/main/java/org/fossic/starsector/preprocessing/patches/TerrainStatusBarSeparatorPatch.java) 在 `patch/TerrainBar.refresh` 中用空格分隔地形名。后续名称为空或被裁掉时，最后一个可见名称后不会出现逗号。为避免随游戏提供的 Zulu 17 C1 编译器在热点编译时崩溃，只改分隔符常量，保持控制流、局部变量和 StackMap 不变。

### 规则文件读取

[RulesUtf8Patch](src/main/java/org/fossic/starsector/preprocessing/v3/RulesUtf8Patch.java) 在 `patch/CampaignRulesCsvLoader` 中连续解码 `data/campaign/rules.csv`，保证跨读取分块的 UTF-8 字符完整。其他路径使用原版读取器。

### 高亮布局与颜色

中文换行会改变文本索引。以下两处提示都须先确定最终布局，再查找高亮范围。核对标签创建、宽度、颜色和高亮调用顺序，保持控制流、局部变量和 StackMap 不变。

- [TopMessageHighlightLayoutPatch](src/main/java/org/fossic/starsector/preprocessing/patches/TopMessageHighlightLayoutPatch.java) 在 `patch/TopMessage` 中设置底色后调用 `autoSize()`，再设置高亮色并定位文字。保留显示阶段的尺寸更新，检查动态数字的着色位置。
- [CampaignEntityTooltipHighlightLayoutPatch](src/main/java/org/fossic/starsector/preprocessing/patches/CampaignEntityTooltipHighlightLayoutPatch.java) 在 `patch/EntityTooltip` 中先调用一次 `autoSizeToWidth(width - margin * 2)`，再定位势力名和关系文本并分别着色。核对两项高亮数组，避免势力色落在逗号上或关系色缺失。

[RendererHighlightColorNullPatch](src/main/java/org/fossic/starsector/preprocessing/patches/RendererHighlightColorNullPatch.java) 在 `patch/TextRenderer` 保存颜色数组前检查空项，防止重算透明度时对空值调用 `Color.getAlpha()`。数组引用为空或没有空项时直接使用传入值。仅对含空项的数组创建副本，用默认高亮色补齐；默认色为空时使用白色。须校验目标字段、setter 和唯一的数组写入位置。

### 中文高亮跨行与词边界

[RendererChineseHighlightPatch](src/main/java/org/fossic/starsector/preprocessing/patches/RendererChineseHighlightPatch.java) 在 `fs.common_obf.jar` 中处理多项、首处、末处查找及绘制时的颜色起点。
私有静态合成方法
`fossic$highlightLineMap` 在原文与排版文本可以逐字对齐时建立换行映射，查找结果写回排版坐标；
无法可靠对齐时沿用排版文本查找。`fossic$highlightBoundary` 处理汉字、中文标点以及汉字与 ASCII 字母或数字相接的边界，
多项查找优先使用原版严格命中，因中文边界缺项时才重试一次，避免把小数或千分位尾数当成独立金额。
首末查找命中时重置多色索引；连续高亮的颜色序号变化时，两条绘制路径均从新位置切色。
不改坐标版高亮、外层包装或颜色接口，也不能替代上面的布局和空颜色修复。

**注意**：相同文本可能对应不同对象，须在文案中消歧，例如殖民警告让势力名居首。原版设置相同显示文本时可能提前返回，
若缓存原文与排版结果仍可对齐，仅靠索引映射无法识别来源。验收时同时检查窄宽换行、同词不同色、首末匹配和纯英文输入。
