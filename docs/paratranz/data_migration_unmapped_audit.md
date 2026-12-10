# RC8 → RC9 数据台账补充盘点

本盘点补充 [17,847 条数据译文台账](data_migration_rc9_audit.md)。取 `0.985` 分支的 RC8 `original/` 和 `localization/` 隔离副本，目标使用未覆盖汉化的 Windows 0.98.5a-RC9 `starsector-core`。工具按实际 loader 展开通配映射，逐条核对基准台账中的 RC8 路径、key、原文和旧译。盘点工具只生成报告；已核定的名称由独立工具试写到隔离目录。

## 隔离实跑结果

| RC8 路径范围 | 原译有字节差异 | 原译字节相同 | 仅有原文 | 仅有汉化 | 合计 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 已映射数据 | 687 | 38 | 0 | 0 | 725 |
| 未映射文件 | 1 | 20 | 1 | 29 | 51 |
| Jar（只分组） | 2 | 2 | 0 | 0 | 4 |
| **合计** | **690** | **60** | **1** | **29** | **780** |

- **手动设置 2 项。** `data/config/settings.json` 的 `cjkMode`（RC8 原译、RC9 均为第 68 行）和 `showCNTranslationCredits`（RC8 第 116 行，RC9 第 340 行）均为 `false → true / RC9 false`，待合包时按[手动设置指引](../settings_json_manual_processing.md)核对。另核对了 `designTypeColors` 的 24 组中英文键及色值，RC9 的 24 个英文键和色值均与 RC8 一致；键翻译已在基准台账中，不重复计数。完整旧原译行差异可查到分隔符等语法改动；解析后，配色表以外的顶层值变化只有这两个开关。
- **未映射的 35 项名称已隔离试写。** `data/campaign/procgen/name_gen_data.csv` 的 RC8、RC9 原文逐字节相同，按完整六列记录定位，只替换 35 个唯一命中的 `name` 单元格。34 项原样继承；`Asteroid Field` 改用 RC8 `NameAssigner` 已有译法「小行星群」，与可复用的 `Asteroid Belt`「小行星带」区分。RC9 `SpecStore` 按名称和标签装载，`ProcgenUsedNames` 却按裸名称记录占用；若沿用这两处相同的旧译，会改变跨标签的占用行为。命名表字段不计入 17,847 条映射译文。
- **仅有旧汉化 29 个文件。** 22 个字体文件（11 份 `.fnt` 和 11 张图集）、5 张 UI 图片、2 个汉化包元数据文件。RC9 有 26 个同路径文件；另 3 个路径缺失，其中 `localization_license.txt`、`localization_version.json` 按合包元数据处理。`orbitron12condensed.fnt` 两版同路径，但旧汉化引用 `orbitron12condensed_0.png`，RC9 原版引用 `orbitron12_0.png`，两张图都在各自的输入树中。字体待按 `.fnt` 和图集成对验收；5 张 UI 图待在启动器和载入界面核对尺寸、透明边缘及文字。不能单凭文件存在性决定覆盖或删除。
- **实存空译 0 项。** 在 687 个旧原译有差异、适用文本定位的文件中，没有发现 RC8 非空原文对应旧译侧真实存在的空单元格、空字符串字面量或零字节 TXT。`settings.json` 的映射只翻译键，单独检查；`manticore_pather.skin` 复用既有的结尾语法和皮肤 ID 检查，仅在内存处理后盘点。缺文件、缺列、缺键、`null`、空白字符以及 loader 导出时用空值表示“未翻译”的情况不算实存空译。该数字不含 Jar、未列入映射的内部字段或平台状态，也不推断作者是否有意留空。

**确认停用 0 项。** `missing_at_path` 只描述同路径缺失。已映射的 `data/variants/kite/kite_Stock.variant` 和 `data/variants/ziggurat_HF.variant` 在 RC9 都有同 `hullId`、同 `variantId` 的平铺路径（`data/variants/kite_original_Stock.variant`、`data/variants/ziggurat_Experimental.variant`）；这些路径在 RC8 也存在，且显示名和译文分别是 `Stock / 货运`、`Experimental / 实验性`。保留为同 ID 证据，合并台账时按现行路径核对一份，不能据此推断旧路径的加载顺序或恢复旧文件。唯一仅有旧原文的 `data/missions/mission_list.csv` 在 RC9 同路径原样存在，旧端没有译文可继承。

## 命名表运行时回归

在 RC9 随附 JRE 内调用实际 `SpecStore` 和 `NameGenData` 装载两份表，确认 1,212 条规格的键集合只发生预期的 35 处改名，副名、标签、父对象、权重和复用属性相同。逐条给 `ProcgenUsedNames.pickName` 提供单一合法候选，35 条都能命中并按预期替换 `$parent`、`$L`。另验证 `Diyu` 优先选到「奈何桥」、其他父对象不会选到它，以及两种小行星名称占用互不遮蔽。逐条选择测试使用隔离候选池和存档内存代理，不保证同 seed 跨语言生成完全相同的星域。另在 Windows 兰亭黑体 `1280×720` 窗口用含名称的隔离合包新建战役并保存，存档中的地形名称已看到「磁场」「Guayota 吸积盘」等；实机只覆盖本次实际生成的样本。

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