# Jar v3 本地快照

[四 Jar 构建入口](../../../jar_pre_processing/README.md#rc10-v3-四-jar-构建入口)读取当前版本的
`stable/` 稳定目录、`bindings/` 中的补丁后绑定以及 `review_groups/` 联审组。
快照位于 `data/snapshots/`，文件名分别是 `starfarer.api.json` 和 `starfarer_obf.json`。

[编号账本](numbering/)按 Jar 记录下一可分配号 `nextEntryId`、暂挂号 `reserved` 和永久退役号 `retired`。
六位编号从 `000001` 开始，同一 Jar 在各平台共用编号。新增身份从下一号顺序分配并递增，
不能用空缺号。暂挂身份核实后沿用原号，移出暂挂列表并补齐绑定；确认退役的编号永久保留在退役列表。
根命令在导入 Jar 前检查：小于下一号的编号必须恰好出现在绑定、暂挂、退役三者之一。
单包命令只检查所给的映射和快照，不代替根命令的编号核对。

调整补丁或写入位置时，保留已确认的稳定身份，并同步核对绑定、Tiny、联审组和快照。日志、内部 ID、资源路径、存档字段、正则及判等控制值须按实际用途保护，不作为普通显示词条翻译。显示与判等混用时，先核实全部内置生产者和消费者；仅在证明范围封闭后，才可按精确位置联改并由显示译文派生比较值，校验缺译、回退、空串、碰撞和单边漂移。无法封闭时采用局部显示处理或留待审查，不按同文全局替换。

## 词条上下文

当前有效词条的 `context` 前四行由导出工具维护。例如 `starfarer.api.jar#003099`：

```text
版本：0.98.5a-RC10/v3
排序键：api 25e58f.7319f4.0002.0000.01a85d:0005
中间名：starfarer_api.class_000275#method_000759
原始名：com.fs.starfarer.api.impl.campaign.intel.events.BaseEventIntel$2.createTooltip
```

中间名保留 Jar 命名空间和非数字别名。原始名来自对应版本和 Jar 的 [Tiny 映射](tiny/)（`<版本>/windows/display/`），
包括混淆名、内部类、构造和静态初始化方法。名称行省略描述符，重载可以同名。定位仍以完整绑定为准。

排序键格式为 `api` 或 `obf` 加空格和 `包.顶级类.内部类1.内部类2.方法:指令序号`。各段只取本条绑定的数据：

- 包名（点分隔）、顶级类简单名各取原始名称的 UTF-8 SHA-256 前六位小写十六进制。方法对原始方法名、一个 NUL 字节和完整原始 JVM 描述符的拼接结果作同样处理，区分重载和混淆名。
- 内部类按 `$` 分层，缺位为 `0000`，匿名数字补足四位，命名内部类用 `n` 加该层名称的六位摘要。
- 指令序号取 `post-display` 绑定中从 0 开始的 `ordinal`，补足四位。内部类超过两层、匿名编号或指令序号超过 9999 时停止。导出和完整 Jar 快照校验按包、顶级类、实际类、完整方法及最终排序键逐层检查碰撞。

人工附注保留在四行之后。译文格式限制和待校疑问使用对应词条的评论，勿写入自动头或译文。退役项保留原上下文和版本标记。

面向平台的 `ss export` 和 `ss sync` 会转义普通文本（例如 `&lt;init&gt;` 在页面显示为 `<init>`），并为关联词条生成一行「关联词条组：00123」，其中五位数字链接到同组词条。使用 `uv run --locked ss review-groups` 核对[扁平导航清单](../../../docs/paratranz/tut_admin.md#维护关联词条组)。例如两个 Jar 中依赖共享故事点前缀的成员统一归到 `00273`（登记描述 `story-points`），具体写入条件仍由下方的校验规则决定。

下例合并清单后，可运行 `uv run --locked python -B -X utf8 -m para_tranz.jar_loader.v3_snapshot export $manifest $snapshot --game-version 0.98.5a-RC10`。
`$snapshot` 指向新的临时文件时生成空译快照，首次导出可加 `--include-drafts` 生成状态 0 的草稿。
若文件已存在，须为与清单键和原文一致的完整有效快照，工具仅刷新自动头，保留译文、状态和附注。
跨版本改键、改源和退役须使用可逆迁移清单。`sync` 只在暂存副本上刷新，校验失败不替换正式目录。

## 单 Jar 校验

在仓库根目录执行以下 PowerShell 示例。临时文件只用于检查，不替换快照或发布产物。

```powershell
$work = New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid().ToString()))
$v3 = 'data/mappings/jar'
foreach ($name in 'starfarer.api', 'starfarer_obf') {
    $jar = "$name.jar"
    $manifest = Join-Path $work.FullName "$jar.manifest.tsv"
    $writes = Join-Path $work.FullName "$jar.writes.tsv"
    uv run --locked python -B -X utf8 -m para_tranz.jar_loader.v3_catalog merge `
        "$v3/stable/$jar.tsv" "$v3/bindings/0.98.5a-RC10/windows/post-display/$jar.tsv" $manifest
    if ($LASTEXITCODE) { throw "$jar 绑定校验失败" }
    uv run --locked python -B -X utf8 -m para_tranz.jar_loader.v3_snapshot import `
        $manifest "data/snapshots/$name.json" $writes --review-groups "$v3/review_groups/$jar.tsv"
    if ($LASTEXITCODE) { throw "$jar 快照校验失败" }
}
```

单包快照必须完整覆盖清单，不能有未知键、重复键或原文漂移。所有合法状态均参与校验。
状态 0 的草稿保留在快照中，不写入 Jar，游戏使用目标版本原文。其他状态的非空译文照用。空译仅在状态 1、5 时写入空串，其他状态回退原文。
普通词条仅在生效值与原文不同时写入。百科未绑定提示 `UNBOUND`（OBF `#005233`）独立写入或回退，不参与 `<none>` 的派生与判等。
格式或完整性检查失败时，导入器不会生成或覆盖本次写入文件。单包通过后仍需用完整构建核对 Tiny 映射和跨 Jar 依赖。

**OBF 交易行 ID 前缀** `#002169` 至 `#002172` 保留快照、译文和评论。[导入器](../../../para_tranz/jar_loader/v3_snapshot.py)核对位置和原文后排除这四个写点，状态 1、5 的空译也不写。开发者编辑器和纯日志等[专用词条](../excluded.json)不纳入稳定目录或当前绑定，已分配的编号永久退役。

武器编组的 Shift 点击提示由 `starfarer_obf.jar#003331` 和 `starfarer_obf.jar#003332` 拼接，按 `weapon-groups-shift-3331` 一起核对。

## 审阅原子组

[API 组表](review_groups/starfarer.api.jar.tsv)与[混淆 Jar 组表](review_groups/starfarer_obf.jar.tsv)
分别登记需要一同写入的词条，例如正文和高亮片段。文件为 UTF-8 TSV，表头为 `group<TAB>key`，
每行一个稳定键。组名以 ASCII 字母或数字开头，其余字符可为 ASCII 字母、数字、`_` 或 `-`。
组表至少有一条记录，每个键必须在该 Jar 的清单中且只能登记一次。

若组内有状态 0 的非空草稿，暂缓全组写入，保留每个成员的译文和状态。
以下各组在任一成员为状态 0 时就暂用原文，包括空草稿。每组独立生效，生效后各项译文不得为空白。

- 图鉴 `codex-design-size` 与舰船提示 `tooltip-design-size` 各 12 项。提示框沿用前缀 `#004592`，同组长短两行的冒号须一致。`monster` 和 `common` 只用于判断，不提取。
- 军官停用、复任、视图切换及月薪：两处启用按钮须同译并与停用区分，紧凑和详细视图须能区分。地区月薪 `#005135` 与 `#004853` 至 `#004855` 一起生效。折后金额和工资比例由游戏传入，比例已带百分号。
- 军官说明和零件警告的正文与高亮分别配对，高亮词须在对应正文中逐字出现一次。本地、异地复任说明都生效时须一致。零件来源、库存提示按各自的拼接分支联审。
- 战役提示按正文和高亮、拼接顺序分别联审。固定高亮须在对应正文中逐字出现一次。决斗教程的 `ESCAPE`、档案说明的 `Hegemony` 各随正文生效；测绘提示的两处高亮须依次出现在距离占位符之后。两处 `Oxana Hyder` 的高亮不要保留原文末尾多出的撇号。
- `Deep Space` 在 `abyss-deep-space` 和 `hauler-deep-space` 组内分别同译。`storage-gain` 保留数量前、商品名后的半角空格，不另加百分号或乘号。
- 选项 `option-sp-xp`（OBF `#005228`、`#005229`）独立于跨包故事点组。前段两端保留半角空格，后段以 `%` 开头、以 `]` 结尾，数值由游戏提供。
- `crisis-outcome`、`hub-task` 各自组内同译，危机名称还须与已生效的对应标签一致。这两组和 `fighter-blueprints` 生效时须有配套模板译文，回退时不影响模板。舰船、武器和战机蓝图名称须可区分。
- `recent-unrest`（API `#008113` 至 `#008137`、`#008193`）的 26 处动乱原因兼作计时键，任一项回退则全组回退。同因须同译，异因不得重名。完整导入按两包生效值检查与规则参数、固定原因和动态原因后缀的冲突；单包预览按英文处理 OBF `#001679`。
- API `#008199` 与 `rules.csv#ARCduringStandoffUnrest$script` 共用导航 `00271`，独立于上述 26 项同退。只翻译 `SDR_CMD addSDInsurgentActivity 1 "ARC insurgent activity"` 引号内的原因，须与 Jar 逐字一致且非空白。任一侧为草稿或回退空译时，两侧均用英文；单独诊断 Jar 时也用英文。最终原因参与同一套计时键冲突检查。
- 技能中的修复概率、零件倍率、极化装甲航速，以及两条含动态数字的脚注（API `#006215` 与 `#006216`、`#006431` 与 `#006432`）各自成组。检查相邻数字、倍率和脚注符号。过载时间后缀 `#007520` 须以一个半角 `%` 开头。

战术按钮的 `Search & Destroy` 和武器比较栏的 `travel speed`、`maneuverability` 是控制值，不能作为普通词条写入。武器标签译文也不能命中这两个比较值。

联审组原则上须整组使用原文或整组实际写入。战役提示中明确允许保留原名的高亮是例外：人名经确认与原文相同时，参与正文匹配校验，无需重复写入。状态 0 的同文草稿仍会使该组等待。
已确认的空串算作写入，仍须满足格式、判等和跨包依赖约束。
`tutorial-deploy` 中的 `#004217` 和 `#004887` 分别用于查找和显示 `Deploy` 按钮，
两处译文必须逐字一致且不能全为空白。联审只核对已声明的约束，不能据此推断字符串适合用作内部标识。

Windows RC10 的联审还包括以下跨组约束：

- 市场位置提示的前缀分别生效。前缀须有正文，配套的模板后段须非空并保留格式参数。按[高亮文本规范](../../../docs/paratranz/format_standard.md#高亮文本)自然排版。需要省略英文介词的提示生效时，OBF `#000835` 和 `#000836` 均须确认写空。
- 故事点正文与高亮沿用两个 Jar 的原生 `Misc.STORY` 读取。完整构建用 `import_snapshots` 联合检查两包，相关片段须配套写入或整体回退。单包命令只预览包内各组，不能替代跨包校验。中文生效时由构建程序同步派生「故事」和 12 处词内空串，保留数量后的空格。独立完整句不因包含同文自动入组。
- 产业短缺 `#001360`、`#001361` 成组，两个搜索常量由显示片段派生。物品安装条件联审 11 个固定值和两个距离片段，不能把判断用的市场 ID 作为同文翻译。殖民警告把势力名放在句首，三处译文配套时派生空前缀。
- `data/strings/descriptions.json` 中 12 个不明舰船 `SHIP.text2` 须全组统一。完整构建使用 `writes/unidentified-vessel.txt` 传递判据，禁止将判据另作普通译文。只有纯 Jar 测试输入才可从经核实的原版 CSV 取得英文值。
