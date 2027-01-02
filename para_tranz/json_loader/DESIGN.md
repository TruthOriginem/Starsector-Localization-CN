# JSON Loader 设计说明

[映射配置](../para_tranz_map.json) 中 `type` 为 `json` 的规则由 [JsonFile](json_file.py) 处理。它使用 Alexson 解析游戏的非标准 JSON，在语法树上修改文本，保留注释和原有格式。[ss_tool/texts.py](../../ss_tool/texts.py) 负责展开文件路径、核对快照、生成译文和反向导出。

## ParaTranz 词条键与上下文

词条键由相对于 `starsector-core/` 的完整源文件路径和以 `$` 开头的具体数据路径拼成。文件路径统一用 `/`，按第一个 `$` 分隔。翻译对象键名时另加 `#key` 后缀。`combined_output` 只指定合并快照的路径，不改变词条键。

| 对象 | 词条键示例 |
|------|------------|
| 普通字段 | `data/config/battle_objectives.json$.nav_buoy.name` |
| 数组中的对象字段 | `data/strings/tips.json$.tips[0].tip` |
| 数组中的字符串 | `data/strings/tips.json$.tips[1]` |
| 合并快照中的任务难度 | `data/missions/ambush/descriptor.json$.difficulty` |
| 含空格的设计色键名 | `data/config/settings.json$.designTypeColors["Low Tech"]#key` |

新提取的 `context` 以 [config.py](../config.py) 的 `CONTEXT_HEADER` 开头。第二行的排序键使用相对 `data/` 的小写源文件路径，分隔符为 `/`，下划线转为连字符；具体路径只对数组下标补足四位，保留字段名和 `#key`。源文件行使用本机路径分隔符，数据路径行不含 `#key`。以下是 Windows 上的示例，最后一行仅用于键名词条：

```text
版本：0.98.5a-RC10/v3
排序键：json config/settings.json$.designTypeColors["Low Tech"]#key
源文件：data\config\settings.json
数据路径：$.designTypeColors["Low Tech"]
（词条内容为json key值）
```

同步和反向导出时，`text_context()` 刷新版本行和排序键，保留换行、来源和人工附注。紧跟版本行的排序键格式异常时停止。

## `text_paths` 规则

映射的 `path` 匹配文件，`text_paths` 使用项目支持的 JSONPath 子集和 `.$key` 扩展选择文本。字符串规则适用于全部匹配文件：

```json
{
  "type": "json",
  "path": "data/config/battle_objectives.json",
  "text_paths": ["$.*.name"]
}
```

同一 `text_paths` 数组内还可使用对象规则，限定某个字段只在指定文件中提取和写回。例如技能映射中的一条规则：

```json
{
  "path": "$.scopeStr2",
  "files": [
    "data/characters/skills/carrier_group.skill",
    "data/characters/skills/fighter_uplink.skill"
  ]
}
```

对象规则只含 `path` 和 `files`。`files` 是非空、无重复的精确路径列表，路径相对于 `starsector-core/`，使用 `/`，不允许通配符。

| 路径段 | 作用 | 规则示例 |
|--------|------|----------|
| `.字段名` | 访问对象的指定字段 | `$.difficulty` |
| `.*` | 枚举当前对象的键，进入各自的值 | `$.*.name`、`$.*.*.body` |
| `[*]` | 枚举数组元素，下标从 0 开始 | `$[*]`、`$.tips[*]`、`$.tips[*].tip` |
| `.$key` | 提取当前对象的非空键名，用在路径末尾 | `$.designTypeColors.$key` |

- 具体下标 `[0]` 和带引号的键名 `["Low Tech"]` 是展开后的词条路径写法，不用于配置 `text_paths`。枚举到含空格、双引号、方括号、点或 `$` 的键名时使用方括号写法。
- 值路径只提取非空字符串。字段缺失、类型不匹配或空串时跳过。以 `$` 开头的文本也会提取，例如 `data/strings/strings.json$.fleetInteractionDialog.battleDefeat`，翻译时须保留变量。
- `ss` 提取时会预检完整词条键，超过 `MAX_STRING_KEY_LENGTH`（256 个字符）即报错。

## RC10 文件与映射

`0.98.5a-RC10/v3` 的 16 组 JSON 映射匹配 644 个原版文件，共提取 1,732 条词条（含情报标签补项）。表中列出通用规则，势力和技能的限定规则见下文。

| 源文件或匹配模式 | 文件数 | 词条数 | 通用 `text_paths` |
|------------------|-------:|-------:|-------------------|
| `data/config/battle_objectives.json` | 1 | 3 | `["$.*.name"]` |
| `data/config/contact_tag_data.json` | 1 | 5 | `["$.*.name"]` |
| `data/config/custom_entities.json` | 1 | 186 | `["$.*.defaultName", "$.*.nameInText", "$.*.shortName", "$.*.aOrAn", "$.*.isOrAre"]` |
| `data/config/planets.json` | 1 | 50 | `["$.*.name", "$.arid.aOrAn", "$.ice_giant.aOrAn", "$.irradiated.aOrAn", "$.star_orange.aOrAn", "$.star_orange_giant.aOrAn"]` |
| `data/config/settings.json` | 1 | 24 | `["$.designTypeColors.$key"]` |
| `data/config/tag_data.json` | 1 | 26 | `["$.*.name"]` |
| `data/strings/strings.json` | 1 | 229 | `["$.*.*"]` |
| `data/strings/tips.json` | 1 | 55 | `["$.tips[*]", "$.tips[*].tip"]` |
| `data/strings/tooltips.json` | 1 | 57 | `["$.*.*.title", "$.*.*.body", "$.logistics.credits", "$.logistics.crew", "$.logistics.marines", "$.misc.jumpPointNormal", "$.misc.jumpPointStar", "$.misc.jumpPointGasGiant"]` |
| `data/world/factions/default_fleet_type_names.json` | 1 | 28 | `["$.*"]` |
| `data/world/factions/default_ranks.json` | 1 | 117 | `["$.ranks.*.name", "$.posts.*.name"]` |
| `data/missions/*/descriptor.json` | 16 | 32 | `["$.title", "$.difficulty"]` |
| `data/world/factions/*.faction` | 22 | 228 | `["$.displayName", "$.displayNameWithArticle", "$.displayNameLong", "$.displayNameLongWithArticle"]` |
| `data/hulls/skins/*.skin` | 66 | 182 | `["$.hullName", "$.hullDesignation", "$.tech", "$.descriptionPrefix"]` |
| `data/characters/skills/*.skill` | 70 | 63 | `["$.effectGroups[*].name"]` |
| `data/variants/**/*.variant` | 459 | 447 | `["$.displayName"]` |

`.variant` 中有 12 个文件的 `displayName` 为空。`.skin` 的 `$.hullDesignation` 适用于所有文件，只有 5 个文件命中。`data/campaign/channels.json` 和 `data/strings/ship_names.json` 未纳入映射。

### 限定文件的规则

- **技能**：`$.scopeStr` 仅用于映射列出的 10 个技能；其中 `carrier_group.skill` 和 `fighter_uplink.skill` 还提取 `$.scopeStr2`，共 12 条范围说明。
- **势力**：除 68 条势力显示名外，另有 160 条按文件限定的词条。下表的 `<id>` 代表映射逐一列出的实际字段名，每个字段都有自己的 `files` 列表，不能直接改成通配符。`shipNamePrefix`、`personNamePrefixAOrAn`、`displayNameIsOrAre` 未纳入映射。

| 势力字段 | 用途 | 词条数 |
|----------|------|-------:|
| `$.entityNamePrefix` | 实体名称前缀 | 4 |
| `$.personNamePrefix` | 人物名称前缀 | 7 |
| `$.fleetTypeNames.<id>` | 舰队类型名，如 `$.fleetTypeNames.patrolLarge` | 96 |
| `$.ranks.posts.<id>.name` | 职位名 | 38 |
| `$.ranks.ranks.<id>.name` | 军衔名 | 15 |

## 写回与校验

`ss` 以原版为基底，先核对快照键集和原文，再按[译文取值规则](../values.py)写回。状态 0 的草稿保留在快照中，生成时回退原文。其他状态的非空译文照用；空译仅在状态 1、5 时写入空串，其余回退原文。以下字段另有约束：

- **势力**：[text_rules.py](../../ss_tool/text_rules.py) 要求限定的职衔、舰队名和名称前缀写回后非空。舰队名须保持剧情判定和 `Hidden` 前缀判定不变。`_TITLES` 指定的 7 对同势力军衔与职位须联审：任一项无生效译文时两项都回退原文；两项都生效时须同译且非空，否则报错。
- **情报标签**：`tag_data.json` 原版有 9 个已启用的标签名。[IntelTagFile](../../ss_tool/intel_tags.py) 在内存中为另 17 个以 ID 作默认显示名的标签补入仅含 `name` 的对象。只翻译 `name`，保留英文 ID。原版若启用同名项，严格解析会报错。
- **设计色**：`settings.json` 由 [settings.py](../../ss_tool/settings.py) 单独生成。保留 `designTypeColors` 的英文键，在色表开头为与原名不同的生效译名添加同色别名，如 `Low Tech` 和 `低端技术` 的 RGBA 值均为 `[209,110,91,255]`。空白别名或名称冲突会报错。生成时还将 `cjkMode` 和 `showCNTranslationCredits` 设为 `true`，并校验其余设置与原版一致。反向导出沿用快照译文，不从别名位置推断译文。

通用 `JsonFile.update_strings()` 按 `text_paths` 顺序单遍写回，键名按对象中的位置匹配。若先改键名，后续值路径可能找不到原键。不要对同一对象同时配置 `.$key` 和该对象下的值路径。当前仅设计色使用 `.$key`，写回走上述专用流程。
