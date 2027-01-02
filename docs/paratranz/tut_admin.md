# 汉化管理员指南

## 准备环境

从仓库根目录运行 `uv sync --locked`，使用 Python 3.14。需初始化仓库子模块。将环境变量
`ORIGINAL_GAME_FOLDER` 指向仓库外的只读 Windows 游戏根目录，或按根目录 `.env.example` 配置本地 `.env`。
临时目录应位于仓库和游戏目录之外。不要提交凭据、平台备份、游戏原版或构建产物。

```powershell
$env:ORIGINAL_GAME_FOLDER = 'F:\Game\Starsector\0985-RC10'
uv run --locked ss --version
uv run --locked ss check --snapshot
uv run --locked ss check
uv run --locked ss check --full
```

`ss check --snapshot` 和 CI 只读检查本地 `data/snapshots/`，无需原版或平台凭据。检查已有排序键的格式和全局唯一性、船插 `%s` 数量、剧情变量和译文相对原文新增的 Unicode 格式字符（如零宽空格 `U+200B`）。快照检查、同步和非 Jar 渲染按词条列出新增格式字符的码点及数量。状态 0 的草稿只警告，其余状态新增格式字符会阻止生成。请在平台核对并修正译文，工具不会自动删除字符。快照检查不替代原版、映射或渲染校验。

`ss check` 读取 `packaging/stock/` 中与游戏版本匹配的清单，核对构建所需输入。`ss check --full` 和完整包要求整树一致。
清单缺失、版本不符或文件被修改时请先核对来源，不要用待检查的副本覆盖可信清单。
Jar 校验及构建需要 JDK 17 或以上和预先缓存的 Maven Wrapper、插件及依赖，详见[构建说明](../../jar_pre_processing/README.md)。
生成 EXE 还需要 Inno Setup 6；非默认安装路径可用 `ISCC_PATH` 指向编译器。

## 同步、导出和构建

- **同步会写工作区。** 先保存本地修改。在线同步从 `PARATRANZ_PROJECT_ID` 指定的项目读取，需要配置 `PARATRANZ_API_KEY`。正式项目 `3489` 和 `master` 上的快照均使用 `0.98.5a-RC10/v3`。演练项目 `21794` 请使用独立工作区和凭据。正式迁移及补录的所有平台操作，包括下载、导出和评论，均使用专用账号 `jnxyp-agent`。
  获准更新正式快照后，运行 `uv run --locked ss sync --project 3489`。此处 `--project` 只核对配置中的项目号，不会切换项目，也不验证账号。项目不符时不联网，无权生成新导出时停止；请核对打印的项目号和导出编号。不指定项目时，若平台拒绝导出（403），工具会提示并尝试下载已有导出。
  只用本地数据时，运行 `uv run --locked ss sync --from-dir 'F:\temp\snapshot'`，输入目录的相对结构与 `data/snapshots/` 相同。
  两种方式都以现有快照核对文件、键和原文，先在隔离目录校验 Jar、渲染文本并核对 `localization/localization_version.json`，再整体替换 `data/snapshots/`、`localization/`。版本文件缺失、损坏、含重复键或元数据不合法时，同步停止，工作区保持不变。
  默认将版本文件中的 `version` 更新为执行机器的本地日期（`YYYY.MM.DD`），即使译文没有变化也会更新。若已是当天日期，则不重写版本文件。在线同步和 `--from-dir` 均可加 `--keep-version` 保留版本文件原样，仍会校验该文件。交互菜单中可在选择同步来源后选择「保留当前版本号」。
  校验失败即停止；不要跳过检查、手改成品或用状态隐藏错误。成功后以 `git status` 和 `git diff` 核对两处变化。
- **导出不做同步。** `uv run --locked ss export --output 'F:\temp\new-export'` 重新提取非 Jar 文本，复制校验过的 Jar 快照并刷新上下文。
  指定一个不存在的独立目录，省略时输出到 `build/` 下的新目录。导出的关联词条组链接默认指向正式项目，演练请加 `--project 21794`。导出不会覆盖快照，不会修改平台，也不负责分配新身份。
- **切换游戏版本**请按[人工迁移手册](migration.md)在隔离副本建立新基准。日常同步不能接受另一版本的键集或原文。测试项目含演练专用的译文和新增键，不能用它的导出覆盖正式快照，也不要将正式预检当作一次 `sync`。
- **构建和打包只读取本地输入。** 确认版本信息和工作树干净后运行 `uv run --locked ss build` 或 `uv run --locked ss package`。
  在同一提交上用 `--font` 选择字体。包内 `branch` 字段标识字体，三种字体的版本文件地址均指向 `master`。格式和输出目录见[根目录说明](../../README.md#维护工具windows)。打包会自行构建，不复用上一次的 Jar。

### 核对上下文排序

`ss export` 和 `ss sync` 根据原版和映射生成首行 `版本：0.98.5a-RC10/v3` 和第二行 `排序键：`，保留来源、人工附注和换行。仅识别紧跟版本行的机器排序键；该位置格式异常时停止，请先核实并移出人工说明。`ss entries add` 要求待补词条已含有效排序键。排序键只用于展示，不参与词条身份、译文回退和写入定位。

| 类型 | 排序键内容 |
| --- | --- |
| Jar | `api` 或 `obf`，按[原始包、类、方法和指令位置](../../data/mappings/jar/README.md#词条上下文)分组排序 |
| CSV | `csv 路径.五位行号.两位列序`，行号与上下文的「行」一致。按映射 `text_column_names` 从 `01` 编号，空列仍占位。两份剧情规则表固定为 `text → options → script` |
| JSON | `json 路径$.字段[0010]`，保留扩展名、字段原样和键名后缀 `#key`，只补齐实际数组下标 |
| Java | `java 路径.四位源码序号`，按原版字符串位置编号 |
| TXT | `txt 路径`，保留扩展名 |

非 Jar 路径相对 `data/`，用 `/` 分隔，转小写并将 `_` 换成 `-`。CSV、Java 去掉扩展名。合并输出仍按各自的源文件定位。同一版本增删其他词条不会改变已有位置的排序键。

### 维护关联词条组

项目须启用 ParaTranz 的 HTML 上下文。`ss export` 和 `ss sync` 按本地映射重建链接，保留来源与人工附注，并将普通文本中的 `&`、`<`、`>` 转义。关联链接放在上下文末行，显示为「关联词条组：00123」，点击数字查看同组词条。在线同步和 `ss entries add` 使用目标项目号；离线同步使用正式项目号。同步本身不更新平台上的上下文。

[编号登记表](../../data/review_groups.tsv)每组一行，描述沿用规则名称，只用于本地对照。新组在表尾顺延五位编号，首号为 `00001`。改名时同步修改规则和描述，保留编号；合并时沿用其中一个编号，停用编号在表中永久保留，禁止复用。

运行 `uv run --locked ss review-groups` 查看按编号排序的四列清单：编号、描述、平台文件、完整键。命令只读本地数据，不需要原版或凭据。例如：

```powershell
uv run --locked ss review-groups | Select-String '^00123\s'
```

- [Jar 联审表](../../data/mappings/jar/review_groups/)和[非 Jar 规则](../../ss_tool/text_rules.py)共用各自的写入校验成员。Jar 中额外需要对照的拼接、同译、判等关系在对应校验器的 `related_keys()` 中声明，优先复用已有键集合。
- [导航生成器](../../ss_tool/review_groups.py)为独立 Jar 组的描述加 `api:` 或 `obf:` 前缀。跨文件成员使用相同描述，如 `recent-unrest` 对应 `00271`。成员直接归到同一组，不嵌套、不复制清单。新增关系若连接多个命名组，请合并为一个稳定 ID，并检查所有相关文件的导出差异。
- 更新平台前核对目标项目号、成员和转义显示。已有词条只改 `context`，不要用整份导出覆盖线上译文和状态。点击编号，核对返回的文件和键。关联词条组仅供对照，不扩大构建时整组回退的范围。

### 快照与渲染结果如何审核

`data/snapshots/` 保存当前词条的键、原文、译文、状态和上下文。保留 `localization/` 是为了让审核者通过 `git diff` 直接看到游戏实际使用的文本、配置和素材。每次同步同时检查两处：

```powershell
git status --short -- data/snapshots localization
git diff -- data/snapshots localization
```

例如，把状态 0 的中文草稿改成另一版草稿，应只改变快照；审核后生效才会改变渲染结果。构建会用同一原版和快照重新渲染，要求文件集合恰好等于渲染结果加上 [STATIC_FILES](../../ss_tool/files.py) 列出的版本信息、许可、名称表和五张界面图。渲染文件必须逐字节一致，包括编码、空白和换行。不要直接修补成品、加入字体或 Jar 来消除差异。

`ss export` 回读非 Jar 文本，与快照逐键核对原文，沿用状态和人工附注，刷新版本头。回退到英文的条目保留快照草稿；派生配置也不能反向覆盖词条。发现手工改动时只在独立导出目录审查，确认来源和状态后再按流程同步。Jar 译文从快照取得，不从成品反推。

## 日常补词与删除误建空项

`ss entries` 每次只在当前版本的**已有文件**中补一条空译或删除一条误建空项，不能创建文件、修改译文或退役词条。跨版本操作请按[正式预检与分批切换](migration.md#5-正式预检与分批切换)核对平台 ID、历史和评论。

1. **先取得明确授权，包括预览读取。** 指定项目（测试 `21794` 或正式 `3489`）、文件、键和操作，核对精确原文。暂停该文件的并发编辑，在 Git 外备份完整平台数据。由管理员向进程环境注入 `PARATRANZ_AGENT_API_KEY`，不在命令、日志或仓库写密钥。工具只接受 `jnxyp-agent`（UID `87444`），交叉核对账号和项目成员权限，不回退到下载密钥。更换专用账号或项目号时，须同步更新 [entries.py](../../ss_tool/entries.py) 的身份校验、项目白名单和项目提示。仍需配置 `ORIGINAL_GAME_FOLDER` 以保护路径。
2. **补词**：先核对原版、映射和本地基准，确认新键需要翻译，补齐当前版本头及来源。在隔离副本用完整候选通过校验。目标在本地必须唯一、原文完全匹配、译文为空且状态为 0，线上不能有同键记录，包括隐藏和退役项。`add` 默认直接读取本地原文，避免手工转抄引号、换行与缩进；显式指定 `--original` 时要求逐字一致。
3. **删除**：只限已人工确认误建的当前版本空项。必须提供平台实际 ID，本地该文件仍有效且不含目标键，线上 ID、键和原文完全一致，状态为 0，无译文、编辑历史、导入历史和评论。**删除不可逆，备份不能恢复原平台 ID。** 不得用 `ss entries` 清理已使用过的词条，也不要为了通过检查而从本地删键。当前版本不需要的词条按[迁移手册](migration.md)单独核实并删除，归属不明的记录先交管理员确认。

**新增 Jar 词条示例。** 先在独立工作区核对原版调用路径、显示用途和控制引用，按 [Jar v3 规则](../../data/mappings/jar/README.md) 更新编号账本、稳定清单、版本绑定和必要的 Tiny 映射。下例以演练项目 `21794` 的制作团队页为例，仅供说明。正式项目和测试项目均已存在 `#005106`，不要再次上传；实际操作时请替换项目、文件、键和日志目录。单键原地提取也可从菜单第 7 项进入。

```powershell
uv run --locked ss extract --key 'starfarer_obf.jar#005106'
git diff -- data/mappings/jar data/snapshots/starfarer_obf.json
uv run --locked ss entries add --project 21794 --file starfarer_obf.json `
    --key 'starfarer_obf.jar#005106' --journal 'F:\temp\entry-jar-01'
```

`extract` 只按完整键从已审核的绑定提取状态 0 空译，不按原文猜测，不带入映射草稿，不访问平台。单键省略 `--output` 时，校验通过后原地补入 `data/snapshots/`。请核对原文和上下文，确认只新增预期词条。预览并确认上传后，在平台翻译并设为已翻译，再用同一工作区同步、检查差异、提交并打包。只改 Jar 译文时，`localization/` 可以没有变化，译文在构建时写入成品 Jar。

**批量离线提取。** 两个 Jar 同时补词时，在同一个 `--key` 后列出本次全部缺键，**多键必须指定 `--output`**。下例的键请换成实际审核通过的新键：

```powershell
uv run --locked ss extract --key 'starfarer.api.jar#000123' 'starfarer_obf.jar#005107' `
    --output 'F:\temp\jar-candidate'
```

指定 `--output` 时（包括单键），工具完整复制本地快照，在副本中按文件追加指定词条，最后一次性校验两个 Jar 的完整清单和跨包依赖。重复指定、键已存在、绑定缺失或仍有漏键都会停止，不发布部分结果。目标须为不存在的新目录，不能位于原版内或经过链接，仓库内仅允许 `build/` 或 `dist/` 下的路径。请将输出与 `data/snapshots/` 对比审核。`ss entries add` 仍从当前工作区的 `data/snapshots/` 读取单条，`ss sync` 也以它为有效键清单。获准补词后，在独立工作副本中以审核过的完整候选作为本地基准，逐条预览、确认和回读。待全部新键上线，再在该副本中从正式项目同步并核对差异。不要把离线候选直接作为正式快照提交。

以下示范另外两个互相独立的测试项目预览。把参数换成实际值，文件名与快照的相对路径一致；日志父目录须已存在且访问受限，每次使用仓库和原版之外的全新子目录。

```powershell
uv run --locked ss entries add --project 21794 --file 'data/test.json' `
    --key 'new.key' --original 'A new item' --journal 'F:\temp\entry-add-01'
uv run --locked ss entries delete --project 21794 --file 'data/test.json' `
    --key 'mistake.key' --original 'An item' --id 123 --journal 'F:\temp\entry-delete-01'
```

预览只读平台并保存 `plan.json`。逐项核对项目、文件 ID、目标 `target` 和含隐藏项的全文件前值 `before`。确认获准写入后，在**同一条命令**末尾追加 `--confirm <预览给出的确认码>`，沿用原日志目录。工具拒绝混有其他版本有效词条的文件，重新核验权限、目标和文件前值，独占创建 `intent.json`，发出一次请求，保存 `reply.json` 和 `after.json`。新增会核实实际 ID 与详情，增删均回读整份文件，确认其他条目未变才生成 `verified.json`。之后另行核对标准导出并同步。

平台重查与写入之间仍有并发窗口。写入后若回读中断，**不要重发写请求**。保留日志，将原命令的 `--confirm` 及确认码替换成 `--verify-only`，其余参数不变。此操作只读平台和本次日志，不补写成功记录。它核对的是当前值：若上传的空译已被翻译，会提示状态变化。缺少回执或结果不一致时，按键、ID 和编辑历史人工查明状态。日志含平台数据，按备份管理，不入 Git。

## 维护映射

非 Jar 映射位于 `para_tranz/para_tranz_map.json`，`path` 相对于 `starsector-core/`，分隔符使用 `/`。
汉化文本在 `localization/` 下保留相同路径。映射、原文和有效快照的键集必须一致。
Jar 的稳定键、绑定与联审组见 [Jar v3 本地快照](../../data/mappings/jar/README.md)。

### 非 Jar 游戏规则

[通用文本流程](../../ss_tool/texts.py)处理映射展开、读取、键和原文对账、状态应用与写入。游戏特例统一由 [text_rules.py](../../ss_tool/text_rules.py) 接入：

| 规则 | 渲染与回读要求 |
|---|---|
| 船插制造商 | `Threat` 三项统一用「威胁」，`Shrouded Dweller` 三项统一用「渊幕原种」。各组独立生效，任一项状态 0 时该组回退。译名也会用于接口返回值、筛选和排序，须核对设计色；空值保持原样，由游戏归到 `Common`。 |
| 船插占位符 | `hull_mods.csv` 生效译文的 `%s` 数量必须与原文一致，包括状态 1、5 的有意空译。非空草稿数量不符只警告，生成时回退原文。 |
| 安全协议超驰 | `SafetyOverrides.java` 的伤亡和补贴提示由两段组成，任一段状态 0 时两段一起回退，合计保留一个 `%s`。备用分支的同文句首不参与。 |
| 情报标签 | [专用加载器](../../ss_tool/intel_tags.py)为 `data/config/tag_data.json` 补齐 17 项默认以英文 ID 显示的标签。保留英文 ID，只译 `name`。`putFirst` 计数和「重大事件」快捷键判定均读 ID，按钮显示译名。 |
| 不明舰船 | 12 条 `SHIP.text2` 和 Jar 比较值共同决定是否回退；校验实际 CSV，防止混用、误匹配及丢失第三段。 |
| 设置文件 | 从原版保留设计色键和值，为有效译名增加同色别名，拒绝重名和空白；开启 `cjkMode`、`showCNTranslationCredits`。导出时校验生成结果，沿用快照译名。 |
| 剧情规则 | `rules.csv` 与 `askoniaCrisis2.csv` 写入前检查 `script`、`options` 等控制字段不能被译成空串。`rules.csv#ARCduringStandoffUnrest$script` 只翻译 `SDR_CMD addSDInsurgentActivity 1 "ARC insurgent activity"` 引号内的原因，与 `starfarer.api.jar#008199` 逐字同译且非空白。任一侧为状态 0 或回退空译，两侧均用英文，反向导出保留快照译文。两项共享导航 `00271`，独立于其余 26 个动乱计时键同退。 |
| 剧情高亮 | `rules.csv` 的 `StrandedInDeepSpace2`、`gaTJMissionText5`、`mercs_leavingInitial` 按[生效正文确定高亮参数](../../ss_tool/rules_highlights.py)，选项独立生效。正文回退时用英文目标；只有脚本未生效时，从正文匹配已核实的短语，不使用草稿。学院简报把人名和跳跃术语放在同一条命令中，保留后续 `FireBest`。目标缺失、重复或顺序不明时提示核对，无法确定时不猜译。控制命令损坏仍会阻断生成。导出核对生成结果后保留快照中的脚本译文和状态。 |

新增规则时在适配层声明匹配范围和读写阶段。复杂规则用独立模块，在渲染后和导出前复核派生结果；用定向测试覆盖正常往返、空译与草稿回退、碰撞、控制字段损坏和无关文件不变。不要给通用加载器增加依赖工作区或平台的默认路径。

### CSV

```json
{
    "type": "csv",
    "path": "data/campaign/rules.csv",
    "id_column_name": "id",
    "text_column_names": ["script", "text", "options"]
}
```

`id_column_name` 指定能唯一标识行的列名，组合键使用列名数组。`text_column_names` 列出需提取的列。
剧情中的选项 ID、排序前缀、脚本命令及变量有控制作用，不能作为显示文本随意改写。`rules.csv` 与 `askoniaCrisis2.csv` 的非空草稿缺少 `$变量` 时，按生效译文相同的匹配和豁免规则提示，转正前须核对。
`Highlight` 与 `SetTextHighlights` 的所有参数都是高亮目标，包括末尾的 `bad` 和 `highlight`。颜色由 `SetTextHighlightColors` 等命令单独解析。实际换行与原文不一致、高亮目标缺失时保留警告，即使问题来自原版。警告不阻断生成。只有确认无误的显示差异才免除对应提示。

## 添加新 JSON/游戏数据文件

脚本根据 `para_tranz_map.json` 中的配置提取 JSON 类文件（`.json`、`.faction`、`.skin`、`.skill`、`.variant` 等）的可翻译词条。配置格式如下：

```json
{
    "type": "json",
    "path": "data/config/battle_objectives.json",
    "text_paths": [
        "$.*.name"
    ]
}
```

- `type`：固定为 `"json"`
- `path`：文件路径（相对于原版 `starsector-core/`），支持 glob 通配符（如 `data/variants/**/*.variant`）
- `text_paths`：路径表达式列表，指定文件中哪些字段需要翻译。字符串规则适用于本组所有文件。仅部分文件需要某字段时，可写成 `{"path": "$.scopeStr2", "files": ["data/characters/skills/carrier_group.skill", "data/characters/skills/fighter_uplink.skill"]}`。`files` 为相对 `starsector-core/` 的精确路径，使用 `/`，不得留空、重复或使用通配符。维护技能范围时保留原有 `effectGroups` 规则，避免把废弃技能一并提取。

### `text_paths` 路径表达式语法

| 表达式 | 含义 | 生成 key 示例 |
|--------|------|--------------|
| `$.fieldName` | 根级别字段，值为字符串 | `$.fieldName` |
| `$.*.name` | 根对象下任意 key 的 `name` 字段 | `$.nav_buoy.name` |
| `$.*.*` | 根对象下任意 key 的任意子字段（值为字符串） | `$.group.key` |
| `$.*.*.title` | 3 层嵌套，第 3 层指定字段 | `$.codex.damage_kinetic.title` |
| `$.key[*]` | `key` 字段下的数组，每个元素是字符串 | `$.tips[0]` |
| `$.key[*].field` | `key` 字段下的数组，每个对象的指定字段 | `$.tips[0].tip` |
| `$[*]` | 根数组，每个元素是字符串 | `$[0]` |
| `$.key.$key` | 翻译 `key` 字段下对象的所有 **key 名称**（而非 value） | `$.designTypeColors["Low Tech"]` |

规则：
- `*` 匹配对象的任意 key；`[*]` 匹配数组的任意下标（从 0 开始）
- `.$key` 后缀表示翻译 key 名称本身，一般按译文重命名；`settings.json` 的设计配色保留原名并增加别名
- key 中含特殊字符（如空格）时，生成的路径使用 `["key"]` 形式
- 路径对应值不存在、不是字符串、为空字符串，或以 `$` 开头的模板变量（如 `$sender`）→ 静默跳过
- 使用 `combined_output` 可把同组文件合并到一个快照；空原文不作为可译词条

### 注意事项

- 对同一 Object 的同一层级，**不要同时**配置 `.$key`（重命名 key）和值路径（如 `.*`），否则 key 重命名先执行后，值替换找不到原始 key 会静默失败

## 在平台筛选词条

在[翻译界面](https://paratranz.cn/projects/3489/strings)打开[高级筛选](advance_filter.png)，
按词条修改时间或添加时间设置[筛选条件](filter_options.png)，结合上传时段核对变化。

## 词条状态

| stage | 平台含义 |
|---|---|
| -1 | 已隐藏 |
| 0 | 未翻译 |
| 1 | 已翻译 |
| 2 | 有疑问 |
| 3 | 已检查（项目未启用二校） |
| 5 | 已审核 |
| 9 | 已锁定 |

本地生成会校验全部当前词条。**状态 0 的译文只作草稿**，即使非空或只含空格，生成时也使用目标版本的英文原文。快照和回导保留草稿及状态，翻译完成后才写入译文。其他状态的非空译文（含空格）照用。

非空草稿涉及不可拆分的联审组时，整组暂用原文，不改其他成员的译文或状态。例如两个 Jar 共用的故事点片段，以及 12 条不明舰船描述和对应的 Jar 判据。部分 [Jar 联审组](../../data/mappings/jar/README.md#审阅原子组)遇到状态 0 的空稿也整组回退。百科快捷键的 `UNBOUND`（OBF `#005233`）按普通词条独立翻译。缺键、原文不符或有效译文校验失败仍须停止。

空译且状态为 1 或 5 时实际写入空串；其他状态的空译回退原文。同用途迁移保留已确认空串及其原状态，即使原文有变化。新增和主动清空回退原文的词条使用空译、状态 0。

仅旧版本适用的词条暂留平台，不进入当前快照。当前版本确认不需要的词条从提取范围、快照和平台直接删除。开发、调试和日志专用文本按[文件与完整键](../../data/mappings/excluded.json)排除。单独隐藏普通词条不会阻止写入。OBF 的[四处交易行 ID 前缀](../../data/mappings/jar/README.md#单-jar-校验)参与快照校验，任何状态下都不写入 Jar。
