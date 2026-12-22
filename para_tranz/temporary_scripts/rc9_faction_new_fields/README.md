# RC9 势力新增显示字段

`entries.json` 是独立待译导出，不写共享映射或平台数据。两个前缀原文相同但分别属于不同字段，不能合并。

| 路径末尾 | RC9 原文 | 判定 |
| --- | --- | --- |
| `diktat_achilles.faction$.entityNamePrefix` | Sindrian Reformer | 新增显示字段，空译导出 |
| `diktat_achilles.faction$.personNamePrefix` | Sindrian Reformer | 新增显示字段，空译导出 |
| `diktat_achilles.faction$.displayName` | Sindrian Reformers | 新增势力显示名，空译导出 |
| `diktat_achilles.faction$.displayNameWithArticle` | the Reformed Sindrian Diktat | 新增带冠词显示名，空译导出 |
| `diktat_achilles.faction$.ranks.ranks.factionLeader.name` | Supreme Executor | RC8 `sindrian_diktat` 同字段同原文，旧译「最高元首」 |
| `diktat_achilles.faction$.ranks.posts.factionLeader.name` | Supreme Executor | 同源旧译「最高元首」 |
| `diktat_achilles.faction$.ranks.posts.guardLeader.name` | Leader of Executive Guard | 同源旧译「执行护卫队队长」 |
| `diktat_achilles.faction$.ranks.posts.militaryAdministrator.name` | Controller-General | 同源旧译「总审计长」 |
| `player.faction$.fleetCompositions.ext_respawn.displayName` | Fleet | RC8 `player.faction` 的 `start1`、`start2`、`shuttle`、`shuttle_easy` 同原文均译为「舰队」，不作为无旧译新增词条；具体显示条件未核实 |

RC8 没有 `diktat_achilles.faction`，扫描 RC8 全部 `.faction` 的前缀及势力显示名，没有找到上述四条原文。RC9 显式给出四个新增显示字段和四个可复用旧译的称谓。`Faction.getEntityNamePrefix` 与 `getPersonNamePrefix` 在无运行时名称覆盖时读取各自规格字段；`getRank`、`getPost` 先查本势力，缺失才回退默认职级。因此四个显式称谓不会自动从辛达强权继承中文，四条同叶同源旧译已另做隔离候选，见下文；不计入待译词条。

RC9 `FleetInteractionDialogPluginImpl.getString` 从对方舰队势力读取 entity 前缀并用于对话字符串；同类战斗描述将前缀与 ` forces` 拼接。`FactionCommissionIntel.getName` 将 person 前缀用于委任情报名称；其 tooltip 路径也将该前缀传给 `addPara`。`Faction.getDisplayName` 与 `getDisplayNameWithArticle` 也读取对应规格字段，`FactionCommissionIntel` 分别用于雇佣协议标题及描述。上述载入字段均有文本消费证据，是否在特定改革派战役状态出现仍取决于游戏流程和运行时覆盖；没有实机验证。翻译时还须留意英文拼接空格及上下文。

从仓库根目录执行，输出必须是仓库外尚不存在的 JSON 文件：

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_faction_new_fields.export --core <RC9的starsector-core> --output <新JSON文件>
```

脚本校验 RC9 的 ID 和精确原文、RC8 同源显示字段、仓库 `docs/paratranz/*.tsv` 台账及 `para_tranz/output` 词条键，再以 v2 结构生成四个 `stage:0` 空译项。入库复跑确认输出与仓库 JSON 一致，四键与现行 DATA 回执、AUDIT 处置、USE 盘点、FORMAL 台账及 21 条新增规则词条无重叠。未核对平台或其他候选隔离层，上传前仍须查重。不修改共享映射或游戏数据。

## 四条同源称谓隔离迁移

从 RC9 原版注册的 `diktat_achilles.faction` 构建候选，仅用辛达强权 RC8 同字段、同原文的四项旧译替换名称字面值。现行 DATA 尚未覆盖该文件，候选只新增这一份覆盖文件，既有 DATA 文件不变。四个目标字段与历史 DATA、Jar、354 条对账及空译词条均无精确键重叠。逆向替换逐字节还原 RC9 原版。

`SpecStore` 和 `Faction.getRank` / `getPost` 原生回读四条目标，两项默认回退以及上表四个待译显示字段；六项对照均与基线相同。改革派其他名称（含九条仍混语的舰队名）保持 RC9 原文。探针未运行完整客户端或战役。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_faction_display63.replay --reformer --output "$env:TEMP\rc9-reformer-ranks-new"
```
