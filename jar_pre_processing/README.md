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
不能拼接旧 Jar 或单独移植 class 文件。

[构建驱动](../ss_tool/jars.py)按 Jar 合并稳定目录与补丁后绑定，校验[本地快照与联审组](../para_tranz/jar_v3/README.md)，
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

普通词条的写入位置以[当前绑定](../para_tranz/jar_v3/bindings/)为准，指令序号只用于定位。
[快照导入器](../para_tranz/jar_loader/v3_snapshot.py)核验后从写入清单排除 10 处仅保留历史的 OBF 绑定：交易行 ID 前缀 `buy:`、`sell:`，以及开发者变体编辑器入口和性格弹窗。交易显示动词、普通菜单和旧武器编组仍按各自绑定处理。
[编号账本](../para_tranz/jar_v3/numbering/)中的退役号永久保留、不再分配。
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
- `LoadingUtils` 只为 `data/campaign/rules.csv` 增加跨分块连续解码的 UTF-8 读取方法，其他路径仍用原读取器。
- 保留优先标签计数、百科武器筛选、高 DPI 窗口、顶部消息与实体提示布局、渲染器中文高亮及空颜色修复。字体、列宽、日期和提示宽度等能用常量解决的调整不扩展控制流。

**警告与失败**： 快照提示变量、标签或特殊字符变化，或 Java 输出 `SS_WARN:` 提示空格、花括号及排版风险时，
按实际拼接和高亮位置复核。例如未绑定键位的尖括号可能触发标签警告，须核对显示值和派生比较值。
格式参数不符、必需联动缺项、绑定漂移、回读不符或结构越界均应中止。
修改白名单前逐项对照源码、调用和分支差异，禁止批量导入报告。变更绑定时同步核对 Tiny、联审与写入回读，
从源码重建四 Jar。覆盖目标与非目标、中文与回退路径；构建检查不能代替 JVM 验证、实机排版或存读档测试。

**兼容边界**： 首发须保护原版功能、任务、经济、玩家正常输入和本版新档的保存、重载与继续游戏。Mod 若依赖英文判等、
共享字段、同名分类、排序或特殊命名，需自行适配。无需兼容中英文互换档、第三方汉化档或开发测试档，不为历史值增加转换代码。
正式发布后的同游戏版本汉化更新须保护已发布中文档；安装器始终须保护用户文件。

## 添加新 Patch

先区分普通绑定、`v3/` 的用途检查与专用改写、结构阶段的 `JarPatch`。RC10 结构入口 `StructureMain.patches()`
按 Registry 顺序解析继承项，核对映射或稳定目标，再接入本版渲染器和规则读取补丁。仅注册 Registry 不足以完成 RC10 接线。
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
`PatchCompositionTest` 按 Registry 顺序验证默认汉化和禁用全部 Patch 两种配置；
在本目录运行 `./mvnw.cmd clean test`，历史组合测试仅在显式指定 `-Drc8.stockDir=<RC8 原版四包所在目录>` 时运行。[写入器 CI](../.github/workflows/jar-writer-check.yml) 仅取预处理项目，在 JDK 17 和 25 上运行不依赖游戏文件的用途追踪、写入隔离与依赖检查；真实归档回放需在受信环境另行执行。

---

## 补丁用途与示例

以下沿用原有条目号。示例中 `-` 表示原版，`+` 表示补丁效果；历史混淆名仅供理解，RC10 以本版映射和原版调用为准。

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

**`starfarer_obf.jar:com/fs/starfarer/ui/impl/StandardTooltipV2.class`** — 此处只检查是否出现上述目标模式，发现模式时停止构建并重新审查补丁。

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

相关文件：`starfarer.api.jar: com/fs/starfarer/api/impl/campaign/intel/FactionHostilityIntel.class`

![hostilities_intel_title.png](docs/hostilities_intel_title.png)
![hostilities_intel_title-code.png](docs/hostilities_intel_title-code.png)

**当前处理方式**：结构阶段只检查 `Hostilities` 原文未被手工替换。事件名称等已核实的位置由 v3 普通绑定写入「敌对活动」。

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

**修改**：将日期格式改为中文格式，保留原版 `Locale.ENGLISH`。

```diff
- SimpleDateFormat simpleDateFormat = new SimpleDateFormat("EEE, MMM d, yyyy, hh:mm a", Locale.ENGLISH);
+ SimpleDateFormat simpleDateFormat = new SimpleDateFormat("yyyy年M月d日 HH:mm:ss", Locale.ENGLISH);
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

### 13. 情报页优先标签计数和「重大事件」快捷键

**对应 ASM Patch**：`src/main/java/org/fossic/starsector/preprocessing/patches/IntelPutFirstTagIdPatch.java`

相关文件：`starfarer_obf.jar: com/fs/starfarer/campaign/comms/v2/EventsPanel.class`

**原因**：情报按英文 ID 计数。用显示名补入 `putFirst` 标签会让 `New` 和 `新消息` 生成两个同名按钮；用显示名匹配 `Major events` 则会漏绑「重大事件」的 `TAB_4` 快捷键。

**修改**：`EventsPanel` 仅在补入计数键和判断是否绑定 `TAB_4` 时改读 ID。

```diff
- countingMap.add(tagSpec.getName(), 0);
+ countingMap.add(tagSpec.getId(), 0);
- if ("Major events".equals(tag.name))
+ if ("Major events".equals(tag.id))
```

保留 `Major events` 英文计数键、`addTag(id, name, …)` 的参数顺序和两处显示名读取。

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

> **维护备注**：升级目标游戏版本时检查原版是否已包含等价修复，保留既有修复效果。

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

相关文件：`starfarer_obf.jar: com/fs/starfarer/ui/impl/return$2.class`（RC10）

**原因**：实体提示先在 Label 尚未取得最终宽度时解析势力名和关系文本的高亮范围，之后
才调用 `autoSizeToWidth()`。中文文本在初始零宽度布局中会被临时插入换行；最终布局会
恢复正常文本，却不会重算已保存的高亮索引。因此势力色可能落到逗号上，而被换行拆开的
关系文本没有找到匹配范围，表现为关系颜色缺失。

**修改**：把原有的 `autoSizeToWidth()` 调用块移动到高亮解析之前。原宽度公式、调用次数、
高亮颜色、控制流、局部变量和 StackMap 均保持不变；Patch 同时校验目标 Label 字段、两项
高亮数组和宽度计算结构，原版代码发生漂移时中止构建。

```diff
+ label.autoSizeToWidth(width - margin * 2);
  label.getRenderer().highlight(factionName, relationshipText);
  label.getRenderer().setHighlightColors(factionColor, relationshipColor);
- label.autoSizeToWidth(width - margin * 2);
```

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

---

### 中文高亮跨行与词边界

**对应 ASM Patch**：`src/main/java/org/fossic/starsector/preprocessing/patches/RendererChineseHighlightPatch.java`

`fs.common_obf.jar` 的底层渲染器调整字符串多项、首处、末处查找及绘制时的颜色起点判断。
私有静态合成方法
`fossic$highlightLineMap` 在原文与排版文本可以逐字对齐时建立换行映射，查找结果写回排版坐标；
无法可靠对齐时沿用排版文本查找。`fossic$highlightBoundary` 处理汉字和中文标点边界，
多项查找优先使用原版严格命中，遇到非 ASCII 边界导致的缺项才重试，避免把小数或千分位尾数当成独立金额。
首末查找命中时重置旧的多色索引；连续高亮的颜色序号变化时，两条绘制路径均从新位置切色。
不改坐标版高亮、外层包装或颜色接口，也不能替代上面的布局和空颜色修复。

**注意**：相同文本可能对应不同对象，须在文案中消歧，例如殖民警告让势力名居首。原版设置相同显示文本时可能提前返回，
若旧原文仍能与排版结果对齐，仅靠索引映射无法识别来源。验收时同时检查窄宽换行、同词不同色、首末匹配和纯英文输入。
