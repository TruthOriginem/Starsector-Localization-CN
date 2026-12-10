# 0.98.5a-RC9 数据词条迁移审计

**范围：Windows RC9 原版数据，按仓库当前 ParaTranz 映射读取。** 旧端以 RC8 本地 `original/` 与 `localization/` 为准，
新端使用隔离的 RC9 原版。用现有 CSV、Alexson、TXT、Java loader 对候选做只读筛查。
目前覆盖 725 个旧原文文件中 17,847 条非空且与原文不同的本地译文。台账以相对路径与旧词条 key 标识，
保留旧原文、旧译、目标原文和状态。此处不统计 Jar、未进映射的人工文件及资源、刻意留空的文本；
它们需另外对账，不能用本表作为整包完成率。

| 当前状态 | 条数 | 处理条件 |
| --- | ---: | --- |
| 已隔离试写非规则译文 | 4,937 | CSV 3,245、JSON 1,440、Java 233、TXT 19，共 657 个文件 |
| 已隔离试写规则译文 | 6,568 | 5,000 条选项列、1,568 条无关联脚本的正文 |
| 规则正文、选项或脚本待核对 | 5,685 | 含 638 条此前原文未变的脚本；正文关联合并验证高亮、分支与行为 |
| JSON 对象键重命名待核对 | 24 | 核对键的显示用途、重复键和其他引用，不当作普通字符串值 |
| Java 旧译源码结构变更待核对 | 9 | `HardenedSubsystems.java` 5 条、`forlornhope/MissionDefinition.java` 和 `Duzahk.java` 各 2 条 |
| 原文变化 | 458 | 核对新版用途；需重译时不继承旧审核状态 |
| 文件或 key 未命中 | 123 | 搜索移动、改名或替代用途；不自动判为停用 |
| 位置锚点待确认 | 40 | Java 重复字面量、JSON 数组等须核对调用或父节点语义 |
| 解析警告 | 3 | `data/hulls/skins/manticore_pather.skin` 旧原文尾部多余右花括号，暂不自动迁移 |
| **合计** | **17,847** | **11,505 处已试写，6,342 处待核对** |

## 非规则文件隔离重建

批次工具 `para_tranz.temporary_scripts.migrate_data_batch` 从 RC9 原版文件开始，逐项与 RC8 原文、旧译、盘点台账交叉核对，只替换已定位字段的原始字符区间。CSV 用稳定 ID 和字段名定位，独立回读全部记录确认行列和实际变化数；Alexson 保留注释、分隔符和未选中节点，数组项要求原文文件完全相同且旧译不改变数组及其非译文结构；Java 要求原文文件完全相同、旧原译字面量之外的源码一致，回读全部字符串字面量；TXT 只处理整文件原文相同的项。补丁保留新版文件的其他字节，不复制旧文件的人工改动。5 项夹具测试通过。输出为隔离 `overlay/` 与逐条 `result.json`，没有写入正式 `localization/`；尚未实机遍历这一批。

## 规则数据隔离重建与实机抽查

选项和纯正文要求同规则 ID、触发、条件、脚本、原文正文与原文选项一致。参照 RC9 `Rules` 的读取路径，选项逐行对比标签以外的字段，保留浮点优先级、动作 ID、行序、空行及注释；显示变量逐个核对拼写与次数。正文遇到脚本关联、`OR` 分支、复杂标记或变量差异则保留原文。独立回读 12,083 条 CSV 记录，只改变 6,568 个白名单目标字段，未写入脚本。

两批数据与 Jar 影子包合并后，用 Windows 兰亭黑体 `1280×720` 窗口启动进入中文主菜单并成功载入 RC9 测试战役。两次测试的 16,141 条规则加载日志顺序一致；装载日志均报告原有 `flare` 和 `module_hightech_decor` 舰体规格告警。启动和读档只验证批次可用，未遍历全部规则交互。

### 舰队通讯样本

`data/campaign/rules.csv` 中 `convOptionLeave$options` 和 `convOptionLeavePolite$options` 在两版有相同规则 ID、
触发条件、脚本和英文标签。用各自的 RC8 译文替换 `Cut the comm link` 的显示标签，保留优先级 `100`、
动作 ID `cutCommLink` / `cutCommLinkPolite`、行顺序及其他字段；复读全部 12,083 条 CSV 记录确认只有这两处变化。
Windows 兰亭黑体 `1280×720` 窗口下复测霸主巡逻队：打开通讯后显示「切断通讯链接」，点击仍回到舰队交互菜单，
快捷键提示仍显示 `Esc`。未单独触发礼貌分支，也未把 API Jar 的同文加载点当作规则项的迁移证据。

这两条是仍在使用的数据词条。[Jar 审计](jar_v3_baseline_audit.md)单独记录旧战役协议的停用证据。
待核对规则按脚本用途分批处理：脚本不依赖正文的条目先迁移；高亮、条件分支和改写脚本按命令联审，再用已有 UI 路径或测试 Mod 做行为回归。

## 复现

从仓库根目录运行，`<RC9原版目录>` 指向 Windows 版 `starsector-core`，三个输出目录必须尚不存在，且位于输入树之外：

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.inventory_data_migration original localization <RC9原版目录> <台账目录>
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.migrate_data_batch original localization <RC9原版目录> <台账目录>/data-audit.json <非规则输出目录>
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.migrate_data_batch --rules original localization <RC9原版目录> <台账目录>/data-audit.json <规则输出目录>
uv run --project para_tranz --locked python -X utf8 -m unittest para_tranz.temporary_scripts.test_migrate_data_batch
```
