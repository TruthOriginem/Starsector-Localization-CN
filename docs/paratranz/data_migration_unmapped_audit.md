# RC8 → RC9 数据台账补充盘点

本盘点补充 [17,847 条数据译文台账](data_migration_rc9_audit.md)。取 `0.985` 分支的 RC8 `original/` 和 `localization/` 隔离副本，目标使用未覆盖汉化的 Windows 0.98.5a-RC9 `starsector-core`。工具按实际 loader 展开通配映射，逐条核对基准台账中的 RC8 路径、key、原文和旧译。盘点工具只生成报告；已核定的名称由独立工具试写到隔离目录。已映射文件中的额外遗漏另见[逐项覆盖对账](data_migration_unmapped_reconciliation.md)，其中五条工具提示旧译已完成独立试写与原生回读。

## 隔离实跑结果

| RC8 路径范围 | 原译有字节差异 | 原译字节相同 | 仅有原文 | 仅有汉化 | 合计 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 已映射数据 | 687 | 38 | 0 | 0 | 725 |
| 未映射文件 | 1 | 20 | 1 | 29 | 51 |
| Jar（只分组） | 2 | 2 | 0 | 0 | 4 |
| **合计** | **690** | **60** | **1** | **29** | **780** |

- **两个本地化开关已隔离试写。** 从已含中英文设计色的 RC9 数据层读取 `data/config/settings.json`，只将顶层 `cjkMode`、`showCNTranslationCredits` 的 `false` 改为 `true`。两版原文值和旧译逐项对证；保留注释、行尾、原英文配置与已写的 48 个配色键。另核对了 `designTypeColors` 的 24 组中英文键及色值，RC9 的 24 个英文键和色值均与 RC8 一致；键翻译已在基准台账中，不重复计数。完整旧原译行差异可查到分隔符等语法改动；解析后，配色表以外的顶层值变化只有这两个开关。
- **未映射的 35 项名称已隔离试写。** `data/campaign/procgen/name_gen_data.csv` 的 RC8、RC9 原文逐字节相同，按完整六列记录定位，只替换 35 个唯一命中的 `name` 单元格。34 项原样继承；`Asteroid Field` 改用 RC8 `NameAssigner` 已有译法「小行星群」，与可复用的 `Asteroid Belt`「小行星带」区分。RC9 `SpecStore` 按名称和标签装载，`ProcgenUsedNames` 却按裸名称记录占用；若沿用这两处相同的旧译，会改变跨标签的占用行为。命名表字段不计入 17,847 条映射译文。
- **仅有旧汉化 29 个文件。** 22 个字体文件（11 份 `.fnt` 和 11 张图集）、5 张 UI 图片、2 个汉化包元数据文件。RC9 有 26 个同路径文件；另 3 个路径缺失，其中 `localization_license.txt`、`localization_version.json` 已完成[合包预览核对](#合包元数据)。字体按 `.fnt` 和图集成对验收，Windows 三种静态字体各有 10 套已生成[隔离层](#windows-静态字体)，每种的 `victor10` 继续待核；5 张 UI 图中，启动器背景、常态／悬停按钮和载入进度纹理共 4 张已隔离试写；双语主标题另待验收。不能单凭文件存在性决定覆盖或删除。
- **实存空译 0 项。** 在 687 个旧原译有差异、适用文本定位的文件中，没有发现 RC8 非空原文对应旧译侧真实存在的空单元格、空字符串字面量或零字节 TXT。`settings.json` 的映射只翻译键，单独检查；`manticore_pather.skin` 复用既有的结尾语法和皮肤 ID 检查，仅在内存处理后盘点。缺文件、缺列、缺键、`null`、空白字符以及 loader 导出时用空值表示“未翻译”的情况不算实存空译。该数字不含 Jar、未列入映射的内部字段或平台状态，也不推断作者是否有意留空。

**确认停用 0 项。** `missing_at_path` 只描述同路径缺失。已映射的 `data/variants/kite/kite_Stock.variant` 和 `data/variants/ziggurat_HF.variant` 在 RC9 都有同 `hullId`、同 `variantId` 的平铺路径（`data/variants/kite_original_Stock.variant`、`data/variants/ziggurat_Experimental.variant`）；这些路径在 RC8 也存在，且显示名和译文分别是 `Stock / 货运`、`Experimental / 实验性`。保留为同 ID 证据，合并台账时按现行路径核对一份，不能据此推断旧路径的加载顺序或恢复旧文件。唯一仅有旧原文的 `data/missions/mission_list.csv` 在 RC9 同路径原样存在，旧端没有译文可继承。

## 本地化开关复现

本批是最终合包的独立设置 overlay，应用在映射内数据层之后；不改用户设置，不在 17,847 条数据词条中重复计数。对输出来一轮重放，两个布尔值均不再写入。RC9 启动器仍将 `cjkMode` 传给换行实现；署名界面按 `showCNTranslationCredits` 决定是否添加中文组署名，未设置覆盖文本。随附 JRE 用实际 `LoadingUtils` 和布尔读取方法分别回读原版、合并前及合并后，得到 `false / false / true` 两组一致结果，设计色数量为 `24 / 48 / 48`。没有启动游戏，特定窗口宽度的断行及署名仍需[集中游玩确认](rc9_windows_playtest.md)。普通 Windows 安装包的现有[就地设置合并策略](../settings_json_manual_processing.md)不变。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.migrate_rc9_localization_switches --original $Old --localized $Localized --rc9 $Rc9 --baseline "$CheckedLayer/overlay" --output "$Run/switches"
uv run --project para_tranz --locked python -X utf8 -m unittest para_tranz.temporary_scripts.test_migrate_rc9_localization_switches
javac '-J-Dfile.encoding=UTF-8' -encoding UTF-8 --release 17 -cp "$Rc9/*" -d "$Run/classes" para_tranz/temporary_scripts/VerifyLocalizationSwitchesRc9.java
& $Rc9Java '-Dfile.encoding=UTF-8' "-Djava.library.path=$Rc9/native/windows" --enable-preview -noverify -cp "$Run/classes;$Rc9/*" VerifyLocalizationSwitchesRc9 "$Run/switches/overlay" true 48
```

## 启动器与载入界面贴图

| 路径（`graphics/ui/`） | RC9 路径与用途 | 处置 |
| --- | --- | --- |
| `launcher_bg.jpg` | Swing 与 OpenGL 启动器的默认背景 | 原样迁入含汉化组署名的 597×373 JPEG；原作背景和标识保留 |
| `play_button0.png`、`play_button1.png` | Swing 与 OpenGL 启动器的常态／悬停图 | 两张 172×32 PNG 成组复制，文字为「开始游戏」，透明度逐像素与 RC9 原图一致 |
| `loading_widget_glow.png` | 启动载入与存档读取共用的 414×48 进度纹理 | 迁入含汉化组字样的纹理，透明度逐像素不变，保留原进度裁切 |
| `starsector_title_alpha.png` | 主菜单及启动载入屏的同一标题精灵 | **暂挂**。RC9 原图为 450×50，旧双语图为 450×100。两处都读精灵实际大小，但定位基点不同：载入屏对标题居中，主菜单按坐标偏移绘制。须确认窗口中双语标题完整且不压住进度条或菜单，再决定直接沿用或重排 |

静态核对 RC9 的实际图片引用并检查可见文字和边缘。工具验证四张图的格式、尺寸、透明度及可见译文差异，全部通过才原样写入独立 overlay。误用原版当作旧译、尺寸错误或目标已存在时拒绝写入。使用系统 JDK 的 ImageIO（游戏随附 JRE 缺 JPEG 解码所需的 `javajpeg`）；未做实际渲染或更改游戏设置。

```powershell
javac '-J-Dfile.encoding=UTF-8' -encoding UTF-8 --release 17 -d "$Run/classes" para_tranz/temporary_scripts/MigrateUiArtworkRc9.java
java '-Dfile.encoding=UTF-8' '-Djava.awt.headless=true' -cp "$Run/classes" MigrateUiArtworkRc9 $Localized $Rc9 "$Run/artwork"
```

## 命名表运行时回归

在 RC9 随附 JRE 内调用实际 `SpecStore` 和 `NameGenData` 装载两份表，确认 1,212 条规格的键集合只发生预期的 35 处改名，副名、标签、父对象、权重和复用属性相同。逐条给 `ProcgenUsedNames.pickName` 提供单一合法候选，35 条都能命中并按预期替换 `$parent`、`$L`。另验证 `Diyu` 优先选到「奈何桥」、其他父对象不会选到它，以及两种小行星名称占用互不遮蔽。逐条选择测试使用隔离候选池和存档内存代理，不保证同 seed 跨语言生成完全相同的星域。另在 Windows 兰亭黑体 `1280×720` 窗口用含名称的隔离合包新建战役并保存，存档中的地形名称已看到「磁场」「Guayota 吸积盘」等；实机只覆盖本次实际生成的样本。

## Windows 静态字体

兰亭黑体、宋体、综艺体各生成 10 套 `.fnt` 与图集的独立隔离层（每层 20 个文件）。各层从已审的 RC8 Git 供体读入，其中 7 套相同，三套 `insignia` 必须按体例拆分。验证 RC9 字体路径、描述符页引用、图集尺寸、字形边界和透明度。`orbitron12condensed.fnt` 使用汉化私有页 `orbitron12condensed_0.png`，原版 `orbitron12.fnt` 和它的 `orbitron12_0.png` 原样保留。按套覆盖，三种隔离层不可互相叠加。

`victor10` 暂不覆盖：RC9 原版 `victor10-1.fnt` 也引用 `victor10_0.png`。直接替换共享页会影响另一套字体，236 个裁框中有 18 个会从可见变空。候选方案是保留 `victor10.fnt` 路径、改用私有页并保留原版共享页；RC9 的 `¢` 原版纵偏移也发生变化，仍需验证汉化行高下的正确基线。隔离校验含 17 项正反例；未验证游戏内字距、裁切或其他平台。

```powershell
$Sources = 'para_tranz/temporary_scripts'
javac '-J-Dfile.encoding=UTF-8' -encoding UTF-8 --release 17 -d "$Run/classes" "$Sources/MigrateStaticFontsRc9.java" "$Sources/MigrateStaticFontsRc9Test.java"
java '-Dfile.encoding=UTF-8' '-Djava.awt.headless=true' -cp "$Run/classes" MigrateStaticFontsRc9Test
foreach ($font in 'lanting','simsong','zongyi') {
    java '-Dfile.encoding=UTF-8' '-Djava.awt.headless=true' -cp "$Run/classes" MigrateStaticFontsRc9 (Get-Location).Path $Rc9WindowsZip "$Run/$font"
    if ($LASTEXITCODE -ne 0) { throw "静态字体试写失败：$font" }
}
```

`$Rc9WindowsZip` 使用未修改的 Windows RC9 原版 ZIP；`$Run` 是仓库外已建立的 TEMP 目录，三种字体输出子目录必须不存在。`static-fonts.tsv` 记录来源、单套页名、边界与透明度统计。

## 合包元数据

| 文件 | RC9 处置 |
| --- | --- |
| `localization_license.txt` | 汉化包随附说明，逐字节沿用 RC8。保留 ZIP 内原相对路径，不替换原版游戏许可证，也不与 Windows 安装器的 `packaging/PACK_LICENSE.txt` 合并。 |
| `localization_version.json` | 保留原署名、名称和 `zh-Hans`；随目标发布重新生成 `game_version`、版本号、变体对应的分支和发布地址。隔离预览使用 `0.98.5a-RC9`、`0.0.0-preview` 和 `0.985`，不带旧更新或发布地址，不覆盖仓库的 RC8 文件。 |

Windows 打包器从隔离目录读取两份元数据，生成只含这两份文件的冒烟 ZIP；回读检查文件名、版本、语言、原许可证字节、条目路径和 CRC。打包单测 15 项通过。RC9 完整包尚未登记独立验证的原版目录基准，保留现有拒绝门槛；未构建完整游戏包、未发布。正式合包应使用确定的发布版本和地址。

## 复跑

从仓库根目录运行。前三个路径分别指向 RC8 原文、RC8 汉化和 RC9 原版三个独立的目录；`$Run` 是已存在的独立 TEMP 父目录，两个输出子目录必须尚不存在。

```powershell
uv run --project para_tranz --locked python -X utf8 -B -m para_tranz.temporary_scripts.inventory_data_migration $Old $Localized $Rc9 "$Run/baseline"
uv run --project para_tranz --locked python -X utf8 -B -m para_tranz.temporary_scripts.inventory_unmapped_migration $Old $Localized $Rc9 "$Run/baseline/data-audit.json" "$Run/report"
uv run --project para_tranz --locked python -X utf8 -B -m unittest para_tranz.temporary_scripts.test_inventory_unmapped_migration
```

| 报告 | 用途 |
| --- | --- |
| `unmapped-summary.json` | 输入、分组及筛查计数，含未完成字段核查的文件 |
| `unmapped-by-file.json` | 以相对路径索引的原译分组、RC9 同路径关系、大小、基准覆盖、字体页和同 ID 候选 |
| `unmapped-audit.json` | 与基准相同的七列：类型、路径、key、状态、RC8 原文、旧译、RC9 原文 |
| `unmapped-evidence.json` | 按路径和 key 定位行号或 JSONPath，并列出命名表其他列；配色及资源证据在文件索引中 |
| `unmapped-old-deltas.diff` | 未映射变更和 `settings.json` 的旧原译行差异，换行已规整，仅供查看 |

状态 `review_*` 和 `unverified` 均需人工复核；`not_assessed` 表示未评估停用。已映射文件除手动设置外，只补查映射字段中的实存空译，不审计其余列、JSON 字段或 Java 代码改动。两次隔离运行的五份报告逐字节一致，RC8 隔离输入复核仍与原始归档一致。

命名表试写输出 `overlay/data/campaign/procgen/name_gen_data.csv`、逐项 `name-gen.tsv` 和可读的 `result.json`。`$Rc9Java` 指向测试安装附带的 Windows `jre/bin/java.exe`，用系统 JDK 17 或更新版本编译验证程序：

```powershell
uv run --project para_tranz --locked python -X utf8 -B -m para_tranz.temporary_scripts.migrate_name_gen $Old $Localized $Rc9 "$Run/names"
uv run --project para_tranz --locked python -X utf8 -B -m unittest para_tranz.temporary_scripts.test_migrate_name_gen
$Sources = 'para_tranz/temporary_scripts'
javac -encoding UTF-8 --release 17 -cp "$Rc9/*" -d "$Run/classes" "$Sources/VerifyAddTextSmall.java" "$Sources/VerifyNameGen.java"
& $Rc9Java '-Dfile.encoding=UTF-8' --enable-preview -noverify -cp "$Run/classes;$Rc9/*" VerifyNameGen $Rc9 "$Run/names/overlay" "$Run/names/name-gen.tsv"
```