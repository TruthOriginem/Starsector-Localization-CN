# RC8 → Windows 0.98.5a-RC9 映射外旧译与仅汉化资源覆盖对账

本文与逐项明细表 [data_migration_unmapped_reconciliation.tsv](data_migration_unmapped_reconciliation.tsv)（共 354 行）记录 RC8 至 Windows 0.98.5a-RC9 映射外旧译、仅汉化资源及本次全量扫描发现的“已映射文件内未映射差异”的对账结果。

## 台账隔离与统计边界

1. **禁止重复计数**：本文不计数 DATA 17,847 条映射词条（`data_migration_rc9_audit.md`、`AUDIT/mapped-dispositions.json`）与 Jar 12,518 条映射词条（`FORMAL/jar-all-dispositions.tsv`），亦不改写两条台账或工作区正式 `localization/`。
2. **明确排除项**：`data/config/settings.json` 的 24 个 `designTypeColors` 中英文键（DATA 已试写 48 键）、`data/variants/kite/kite_Stock.variant` 与 `data/variants/ziggurat_HF.variant`（DATA 已按同 ID 核销 `covered_alias`），以及 `starfarer.api.jar`、`starfarer_obf.jar`、`fs.common_obf.jar`、`fs.sound_obf.jar` 4 个 Jar，均归属前述两条主台账，不纳入本文计数。
3. **当前落盘边界**：截至本对账完成，工作树 `localization/` 仍为 RC8 快照；所有已完成校验的 RC9 迁移产物均仅生成于隔离 TEMP 目录（或 `DATA` 合并候选层中的 `name_gen_data.csv`），尚未正式回写 `localization/` 或打包发布，因此 `正式已写` 计数为 `0`。

## 总览汇总

| 分组（`cohort`） | 条数 | 正式已写 | 隔离已验证 | 人工留审 | 无旧译或确认不再用 | 核心依据与说明 |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `name_gen_35` | 35 | 0 | 35 | 0 | 0 | [data_migration_unmapped_audit.md](data_migration_unmapped_audit.md#命名表运行时回归)；`Migrate` + RC9 JRE `VerifyNameGen` 通过，已合入 `DATA` 隔离层（`Asteroid Field` 采「小行星群」） |
| `settings_switch_2` | 2 | 0 | 2 | 0 | 0 | `cjkMode` 与 `showCNTranslationCredits`；`DATA` 隔离层保持 `false`，独立开关 overlay 已通过 RC9 JRE `VerifyLocalizationSwitchesRc9` 回读 `true / 48` |
| `static_font_22` | 22 | 0 | 20 | 2 | 0 | 11 份 `.fnt` 与 11 张 `_0.png`；三变体各生成 10 套（20 文件）隔离层，`victor10` 2 项暂挂留审 |
| `ui_artwork_5` | 5 | 0 | 4 | 1 | 0 | `launcher_bg.jpg`、`loading_widget_glow.png`、`play_button0/1.png` 通过同尺寸与逐像素 alpha 校验；`starsector_title_alpha.png` 暂挂留审 |
| `packaging_metadata_2` | 2 | 0 | 2 | 0 | 0 | `localization_license.txt` 与 `localization_version.json` 通过隔离独立包冒烟 ZIP 回读与 15 项打包单测；正式版本号、URL 与 RC9 原版基准待定 |
| `unmapped_no_delta_21` | 21 | 0 | 0 | 0 | 21 | 20 个 `byte_identical`（`channels.json`、`game_mechanics.txt`、`m2/m3` Java 及 16 张任务图标）与 1 个 `original_only`（`mission_list.csv`） |
| `scope_omission_mapped_file` | 266 | 0 | 155 | 107 | 4 | 全量扫描 687 个已变更映射文件发现的映射外差异（含 `tag_data.json` 16 项已验情报标签与 7 项留审、`venture_p.skin` 误删数组与 `settings.json` 16 行分号改逗号） |
| `extraction_anomaly` | 1 | 0 | 0 | 0 | 1 | `data/codex/spacers_manual_campaign.txt`（0 字节，官方 RC9 Windows ZIP 存在而隔离解包目录缺席） |
| **合计** | **354** | **0** | **218** | **110** | **26** | 明细见 [data_migration_unmapped_reconciliation.tsv](data_migration_unmapped_reconciliation.tsv) |

## 三字体变体配对与验证边界

Windows 静态字体共 22 个路径（11 份 `.fnt` 与 11 张图集），跨三个分支核对：`lanting`（`0.985@45c0cede`，与 `master@ed502bf9` 一致）、`simsong`（`font-simsong@f388fc69`）、`zongyi`（`font-zongyi@023e8222`）。

| 字体组 | 路径数量 | 配对关系 | 三变体差异 | 当前处置 | 实测边界与剩余验收 |
| --- | ---: | --- | --- | --- | --- |
| `insignia15LTaa`、`insignia21LTaa`、`insignia25LTaa` | 6 | `.fnt` 与同名 `_0.png` 成对原位替换 | 三变体各自独立（不可混叠），`lineHeight/base` 等度量不同 | `隔离已验证` | 仅通过头字段、单页约束、PNG CRC、RGBA 解码与字形零越界检查；未启客户端验证 GPU 采样、字距、行高裁切及 `U+00AD` 缺失 |
| `orbitron12condensed` | 2 | `.fnt` 原位替换并将 `page file` 指向私有页 `orbitron12condensed_0.png` | 三变体 Git blob 逐字节相同（6,506 字形，`2048×1024`） | `隔离已验证` | RC9 原版 `orbitron12.fnt` 与共用页 `orbitron12_0.png` 原样保留；未在游戏内验证渲染效果 |
| `orbitron20aa/20aabold/24aa/24aabold`、`victor14/16` | 12 | `.fnt` 与同名 `_0.png` 成对原位替换 | 三变体 Git blob 逐字节相同 | `隔离已验证` | 结构与像素校验通过；`victor14/16` 缺 `U+00AD`（半角 `{ }` 在全部 33 套中均为零面积/零 advance）；未启客户端实测 |
| `victor10` | 2 | `.fnt` 指向 `victor10_0.png`，与 RC9 原版 `victor10-1.fnt` 共用同页 | 三变体 Git blob 逐字节相同（6,738 字形，`2048×512`） | `人工留审` | **已取消自动重试，仅引用既有证据**：覆盖会导致 `victor10-1` 236 个裁框中 18 个由可见变空、132 个图案改变；另漏 RC9 原版 `U+00A2` `yoffset 1→3` 及 `U+00AD/U+221E/U+2260/U+2264/U+2265` 五字符 |

## 已取消／暂挂留审组（仅引既有证据）

1. **`graphics/fonts/victor10.fnt` 与 `graphics/fonts/victor10_0.png`**：维持 `人工留审`，未重新构建或重试覆盖。证据固定在隔离字体审计目录 `starsector-rc9-static-font-audit-45c0cede`（`victor10-shared-page.tsv`、`victor10-stock-delta.tsv`、`visible-coverage.tsv`）及 `MigrateStaticFontsRc9.java` 显式排除逻辑。
2. **`graphics/ui/starsector_title_alpha.png`**：维持 `人工留审`，未重新生成候选或运行评估脚本。既有证据固定在分支 `t3/rc9-title-evidence` 提交 `b6d5299f` 的 `title_alpha_rc9_eval.md` 与 `title_alpha_rc9_runs.tsv`（24 组离线 OpenGL 实测）：450×100 旧双语图在 `1280×720, uiScale=1.25` 下顶裁 `247/337` px，简单底裁 68/71 px 会压住载入条或触发外发光顶裁；450×50 候选版式待人工拍板后另行接入。

## 扫描发现的原 Scope 遗漏与优先级

`inventory_unmapped_migration.py` 原先仅审计未映射文件、手动开关与映射字段实存空译，未检查 687 个已变更映射文件中的其余字段、列或 Java 字面量。本次在隔离环境对 `RC8 original` 与 `RC8 localization` 执行全字段/全字面量/全列比对（并用 RC9 `javap` 核对消费类），新发现 266 项映射外差异及 1 项解包目录镜像差异：

| 优先级 | 对象范围 | 项数 | RC9 使用证据（`starfarer_obf.jar`） | 处置 | 下一步 |
| --- | --- | ---: | --- | --- | --- |
| **P1** | `data/strings/tooltips.json` 8 个两层键（`logistics.*` 4、`misc.jumpPoint*` 3、`warroom.combatTime` 1） | 8 | `StarfarerStrings.new` 在值为字符串时直接取作 `body`；`JumpPointTooltipFactory$1` 直接消费 `misc.jumpPoint*` | 5 项隔离已验证，3 项人工留审 | 5 项纳入精确白名单；[查看试写与留审依据](data_migration_unmapped_tooltips8.md) |
| **P1** | `data/characters/skills/*.skill` 的 `$.scopeStr` / `$.scopeStr2`（12 文件） | 14 | `SkillSpec` 直接以 `getString` 读取 | 13 项原样旧译隔离已验证，`neural_link` 留审 | 单资源根按完整文件替换，技能效果与原版一致；留审项独立导出空译 |
| **P1** | `data/hulls/skins/*.skin` 的 `$.hullDesignation`（5 文件） | 5 | `ShipHullSpecLoader` 读取并调用 `setDesignation` | 5 项原样旧译隔离已验证 | 单资源根的插件与内置武器均与原版一致；多资源根会重复追加插件，不可混用 |
| **P1** | `data/world/factions/*.faction` 名称与前缀（`fleetTypeNames` 87、`ranks.posts` 37、`ranks.ranks` 14、`entityNamePrefix` 3、`personNamePrefix` 5、`fleetCompositions.*.displayName` 4） | 150 | `SpecStore` 与 `Faction` 直接读取 | 51 项军衔、职位及 46 项舰队名隔离已验证，53 项留审 | [军衔与职位原生读回](data_migration_faction_display63_inventory.md)、[舰队名称拼接复核](../../para_tranz/temporary_scripts/rc9_unmapped_fleet_names/README.md)；前缀和编制名称继续留审 |
| **P2** | `data/world/factions/*.faction` 英文冠词/系动词清空（`displayNameIsOrAre` 21、`personNamePrefixAOrAn` 21） | 42 | `SpecStore` 使用 `optString(..., "is"/"a")` 传入 `Faction`；`DESIGN.md` 已注明不翻译且旧译置空 | `人工留审` | 核查 RC9 拼接模板置空后是否产生多余空格或默认值回退 |
| **P2** | `data/missions/*/descriptor.json` 的 `$.difficulty`（14 任务） | 14 | `SpecStore` 读取，任务卡片直接拼接难度标签 | `隔离已验证` | 14 条旧译原样保留；[原生回读和独立导出](../../para_tranz/temporary_scripts/rc9_mission_difficulty/README.md)，未实机 |
| **P2** | `data/config/planets.json` 的 5 个显式 `aOrAn` 字段 | 5 | `PlanetSpec.getAOrAn()` 进入任务目的地及遗迹描述；FORMAL 已把其他类型的缺省冠词改为「一颗」 | `隔离已验证` | 原样沿用 RC8「一颗」，精确加入 5 条映射；未合入 live DATA 或实机验收 |
| **P2** | `data/config/tag_data.json` 18 个仅旧译新增标签对象（`.name` 18、`.width` 4）与 `Fleet log.sort`（`45→35`） | 23 | `SpecStore` 装载 `tag_data.json` 到 `ooOO` 并由 `EventsPanel` 读取；16 个标签在 RC9 `getIntelTags` 存在实际 `Set.add` 消费点 | 16 项 `.name` 隔离已验证，7 项人工留审 | 16 项按纯 NAME-only 原样插入且保留 9 个原有对象；`Commission`（无活跃 `Set.add`）、`Comm sniffers`（旧译「传感器嗅探」疑似指错设备）及 5 项 `width/sort` 继续留审 |
| **P3** | `data/missions/forlornhope/MissionDefinition.java` 玩家舰队标语（`"The TTS Invincible"`→`"TTS Invincible"`） | 1 | 第 23 行 `setFleetTagline`；同文件第 31/35 行 `TTS Invincible` 为船舶内部名 | `人工留审` | 确认维持原文或单翻标语，切勿改动第 31/35 行船舶 ID |
| **P3** | 非语义格式、误删与解包镜像差异（`skill_data.csv` 第 87 空行换行、16 行 `settings.json` `;`→`,`、`venture_p.skin` 误删 `removeWeaponSlots/removeEngineSlots`、`spacers_manual_campaign.txt` 0 字节文件在隔离解包目录缺席） | 5 | `RC9` 与 `DATA` 均已保留原版配置；官方 RC9 ZIP 实存 0 字节 `spacers_manual_campaign.txt` | `无旧译或确认不再用` | 保持 RC9 原版，不回迁误删或格式改写；重建干净 RC9 解包目录时从官方 ZIP 完整提取 |

技能与舰壳候选的[精确范围和复跑入口](../../para_tranz/temporary_scripts/rc9_unmapped_skill_skin19/README.md)独立于现行 DATA。18 项试写不改历史主台账或共享映射。单资源根对照 724 个原生装配，仅 12 个装配的舰级和派生名称变化。

## 可复现验证记录

行星量词使用 [独立五键重放](../../para_tranz/temporary_scripts/migrate_rc9_planet_articles.py)：`--core` 为完整 RC9 核心目录，`--layer`、`--audit`、`--formal` 分别传入现行 DATA、AUDIT 和 FORMAL，`--output` 必须是 TEMP 下尚不存在的目录。候选只替换 `planets.json` 的 5 个值，逆向切片可逐字节恢复现行文件。随附 JRE、`LoadingUtils` 及 `PlanetSpec` 回读 45 个规格，覆盖 5 个显式值和 40 个缺省值；用代理行星和星系调用真实 `BaseHubMission.getGoToPlanetTextPre`、`BreadcrumbSpecial.getNameWithAOrAn`，负控可检出未写入的 `an`。未启动游戏或修改 live 指针。

情报筛选标签使用 [独立 16 键重放](../../para_tranz/temporary_scripts/migrate_rc9_intel_tags.py)，参数规范同上。脚本核验 RC9 API Jar 的 `getIntelTags` 对 16 项的 `Set.add`，并在 API 和混淆 Jar 中检查未发现 `Commission` 的直接 `Set.add` 调用；`Comm sniffers` 关联通讯中继器，旧译继续留审。候选向 `tag_data.json` 仅插入 16 个 NAME-only 对象并保留 9 个现有对象与 `Fleet log.sort=45`，逆向切片可逐字节还原基底；`$.*.name` 以原版 9 项为导出来源，新增的 16 个配置对象须通过独立叠加层迁移，不会随现有词条导出或回写生成。随附 JRE 通过 [VerifyIntelTagsRc9](../../para_tranz/temporary_scripts/VerifyIntelTagsRc9.java) 校验 `SpecStore` 原生回读（`base` 9 项、`candidate` 25 项），并由漏写负控与注入 `Contacts.width=118`/`Fleet log.sort=35` 的布局负控拒绝异常输入。未并入现行 DATA 或启动客户端。情报面板按显示名排序的组可能因译名而改变顺序，原有宽度和显式排序值保持不变。

在全新隔离 TEMP 目录执行以下只读/隔离重放，全部通过（未写入仓库 `localization/`、旧 TEMP、live 指针或游戏目录）：

1. `inventory_unmapped_migration`：780 个旧端唯一路径，基准 17,847 条，实存空译 0，确认停用 0，增补候选 `review_manual_setting: 2`、`review_same_record: 35`；`unmapped-audit.json`、`unmapped-evidence.json`、`unmapped-old-deltas.diff` 与原报告逐字节一致（`unmapped-by-file.json` 仅反映上述 `spacers_manual_campaign.txt` 隔离解包目录缺失差异）。
2. `migrate_name_gen` + RC9 Zulu 17.0.10 JRE `VerifyNameGen`：1,212 条规格，35 条可预测选中与 `$parent`/`$L` 展开及占用校验通过；输出 CSV 与 `DATA` 隔离层逐字节一致。
3. `migrate_rc9_localization_switches` + RC9 Zulu 17.0.10 JRE `VerifyLocalizationSwitchesRc9`：基于 `DATA` 含 48 色表的 `settings.json` 仅改写 2 个布尔值，回读 `cjkMode=true, showCNTranslationCredits=true, palette=48`；与既有开关隔离层逐字节一致。
4. `MigrateUiArtworkRc9`：4 张同尺寸 UI 图通过格式、尺寸与逐像素 alpha 校验，输出与既有隔离层逐字节一致。
5. `MigrateStaticFontsRc9Test`（17 例正反控通过）+ `MigrateStaticFontsRc9`（`lanting`/`simsong`/`zongyi` 各 10 套 20 文件，均与既有隔离层逐字节一致）。
6. 单元测试：`test_inventory_unmapped_migration`、`test_migrate_name_gen`、`test_migrate_rc9_localization_switches` 共 17 项通过；`packaging/tests` 共 15 项通过。
