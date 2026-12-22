# `CoreRuleTokenReplacementGeneratorImpl` M1a 四键候选装配说明

本页记录 Windows `0.98.5a-RC9` 候选分支对 `shadow/starfarer_api/class_000053.method_000088`（`CoreRuleTokenReplacementGeneratorImpl#getTokenReplacements(Ljava/lang/String;Ljava/lang/Object;Ljava/util/Map;)Ljava/util/Map;`）中 **M1a 四键**的最小 `ordinary` 装配与全量前向验证；逐键位点台账见 [jar_v3_api_core_rule_person_honorific4_evidence.tsv](jar_v3_api_core_rule_person_honorific4_evidence.tsv)。**当前四键接入普通目录与正式层，同方法其余 51 键全部保留在 [jar_v3_pending_locations.tsv](jar_v3_pending_locations.tsv)。**

## 候选范围与原子契约

| 变量 | 键 | RC9 / Post-Display 序号 | 原文 | 候选译文 | 原子组 ID | 共享 CP 玩家对照位（保持英文） |
| --- | --- | ---: | --- | --- | --- | --- |
| `$brotherOrSister`（男性） | `starfarer.api.jar#000492` | `851` | `"brother"` | `"兄弟"` | `corerule-active-brother-or-sister` | `#000457` `@177` `"brother"` |
| `$brotherOrSister`（女性/ANY） | `starfarer.api.jar#000506` | `922` | `"sister"` | `"姐妹"` | `corerule-active-brother-or-sister` | `#000467` `@228` `"sister"` |
| `$SirOrMadam`（男性） | `starfarer.api.jar#000495` | `866` | `"Sir"` | `"先生"` | `corerule-active-sir-or-madam` | `#000456` `@172` `"Sir"` |
| `$SirOrMadam`（女性/ANY） | `starfarer.api.jar#000509` | `937` | `"Ma'am"` | `"女士"` | `corerule-active-sir-or-madam` | `#000466` `@223` `"Ma'am"` |

- **只改替换值，不改逻辑键与其它位点**：仅替换 `Map.put` 的替换值 `LDC`，映射键名 `$brotherOrSister` / `$SirOrMadam`、共享常量池的 Player 位点（`@172` / `@177` / `@223` / `@228`）、M1b（`#000493` / `#000507`）、M1c（`#000494` / `#000508`）、其余 47 个同方法位点、保存逻辑及 `DisplayShadowMain`（未触及该类，post-display 序号与原版一致）全部保持不变，不新增 ASM。
- **两变量各一男女原子对契约**：[starfarer.api.jar.tsv](../../para_tranz/jar_v3/review_groups/starfarer.api.jar.tsv) 与 `Rc9WriteDependencies` 分别对 `corerule-active-brother-or-sister`（`#000492` + `#000506`）与 `corerule-active-sir-or-madam`（`#000495` + `#000509`）独立施加成对原子约束。每个变量的两个性别分支必须成对启用或成对缺席；两个变量之间互相独立，不强制四键绑定为单一原子组。任一成员缺失、空白、原文漂移或误填 `$` 变量键名均在快照导入及 `Rc9BuildMain` 构建前被拒绝。

## 与归档 BaseHub 证据的关系及 51 键保留边界

- **与归档 BaseHub 可追溯关系**：已归档的 [BaseHubMission.setPersonTokens 留审复核](jar_v3_api_basehub_method1322_review.md)（20 键 `#005114–#005133`）仅写入人物代词与成人称谓（`$hisOrHer`、`$HisOrHer`、`$himOrHer`、`$HimOrHer`、`$heOrShe`、`$HeOrShe`、`$himOrHerself`、`$HimOrHerself`、`$manOrWoman`、`$ManOrWoman`），与 `CoreRuleTokenReplacementGeneratorImpl` 的 **M4（20 键 `#000482–#000491`、`#000496–#000505`）** 存在前序生成器遮蔽与双轨耦合；`BaseHubMission#setPersonTokens` 不写入 `$brotherOrSister` 或 `$SirOrMadam`。
- **51 键仍留待定位**：因 `BaseHubMission`（20 键）、`Misc.SIR/MAAM/CAPTAIN`（`#007388–#007390`）、`pwi2Bluff`、`rules.csv` / `askoniaCrisis2.csv` 未译消费及原版不可达/死存储缺陷，同方法其余 51 键（M1b 2 键、M1c 2 键、M2 4 键、M3a 12 键、M3b 10 键、M4 20 键、M5 1 键）全部维持 `pending_locations`，本次只将 `jar_v3_pending_locations.tsv` 由 `666`（API `325` / OBF `341`）核减至 `662`（API `321` / OBF `341`）。

## 现行数据与全量前向验证

当前 DATA / AUDIT 均指向 `rc9-rules-text-third40-merge-9304dca8`，USE 指向 `starsector-rc9-use-audit-863c4949`。`rules.csv` 15 个活跃字段合计 16 处消费均有 `verified_write` 回执；第三组 `gaFCFikenhildBotherPM3` 大小写修正按现行审核记录保留。注释行 `#LOCRLsayKnightsOpt` 不作为活跃消费。

由同一 Windows RC9 原版经 `Rc9BuildMain` 重建四包：基线与市场 FORMAL 四包逐字节一致；候选仅 `CoreRuleTokenReplacementGeneratorImpl.class` 变化，1,103 条指令中仅 851、866、922、937 四条 LDC 不同。静态字节码校验和逆写还原通过，共享玩家槽与 M1b/M1c 保持原值。API 清单 7,096、写入 6,647、暂挂 449；OBF 清单 4,518、写入 4,376、暂挂 142；旧账 11,609 ordinary、662 pending、247 其他，新增 RC9 5 键不变。草稿回导为 0。

随附 JRE 使用真实生成器与代理对象对照男女、ANY、实体与舰队、旧档称谓、插件覆盖及 16 处消费，并验证注释反例。四个缺成员构建反例及快照成对校验通过；保留市场四成员及 13 键。该代理验证未运行完整客户端，也未验证第三方 Mod 的行为。

## 复跑入口

1. 窄测试（仓库根运行）：
   - Python：`uv run --project para_tranz --locked python -X utf8 para_tranz/temporary_scripts/test_jar_v3_core_rule_person_honorific4.py`
   - Java：在 `jar_pre_processing/` 运行 `.\mvnw.cmd -q test "-Dtest=Rc9WriteDependenciesCoreRuleHonorificTest"`
2. 全量前向等价构建：`uv run --project para_tranz --locked python -X utf8` 合成 `writes` 后在 `jar_pre_processing/` 调用 `Rc9BuildMain` 传入 RC9 原版 `starsector-core`、`mappings/0.98.5a-RC9/structure`、双 `.tiny`、`writes` 与新建隔离 TEMP 输出目录，再用 RC9 随附 JRE 对输出四包运行 `CoreRuleM1aVerifyProbe`。
