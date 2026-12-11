# BaseHubMission.setPersonTokens（#005114–#005133）待定位证据与留审复核

本复核覆盖 Windows `0.98.5a-RC9` 待定位清单中 `shadow/starfarer_api/class_000493.method_001322`（`BaseHubMission#setPersonTokens(MemoryAPI)V`）全部 **20 条**词条（`starfarer.api.jar#005114–#005133`），详见逐键台账 [jar_v3_api_basehub_method1322_pending_evidence.tsv](jar_v3_api_basehub_method1322_pending_evidence.tsv)。

- **正式状态不变**：20 键均继续保留在 [jar_v3_pending_locations.tsv](jar_v3_pending_locations.tsv)（`pending_locations`），不核销台账，不纳入 `FORMAL` 正式目录、Tiny、mapping 或审阅原子组，不修改任何代码或已结案的 `BaseHubMission` 四键（`#005035`、`#005040–#005042`）。
- **逐键建议**：全部 20 键建议维持 **人工留审**（无需专用 ASM，其中 14 键具备按指令位点 `ordinary` 改写的字节码条件，6 键在原版无消费者但属 Mod 可达 API 语言变量）。

## Canonical USE / FORMAL 漂移核对

调研期间主库唯一写者正在推进委任标题，canonical `FORMAL` 指针发生切换；经核对，`BaseHubMission.class` 与目标 20 键在漂移前后完全一致：

| 快照节点 | 指针与目标路径 | `BaseHubMission.class` SHA-256 / 20 键状态 |
| --- | --- | --- |
| Canonical USE | `starsector-rc9-current-use-audit.txt` -> `starsector-rc9-use-audit-863c4949` | `jar-all-dispositions.tsv` 20 键均为 `pending_locations` |
| 起点 FORMAL | `rc9-commodity-show-total-formal-0985-20261211-192721-2435361f/bundle/formal`（指针 SHA-256 `de574a54e2eec8f485157d9ff4e598d466fe34d45cf6f5d189d79406873f5028`） | `d163dfeea56cca7de32a6b63b7132f9880b7ed55cadf7e921c5afd323b5447ea`；正式目录 0 命中 |
| 终了 FORMAL | `rc9-commission-formal-0985-20261211-193600/bundle/formal`（指针 SHA-256 `3caa21940907a39162e7c10a9f7f5ad0623493c7fd9bdc7d3d4db093e1f3da73`） | `d163dfeea56cca7de32a6b63b7132f9880b7ed55cadf7e921c5afd323b5447ea`（未变）；`jar-all-dispositions.tsv` 20 键仍为 `pending_locations` |
| RC9 原版基底 | `F:\Game\Starsector\0985-RC9\starsector-core\starfarer.api.jar` | `ade53f8c900e7aacb2b6e471c7a1f0d5df5d8657276dc584279830af7cdb6cc9` |

## 字节码定位与共享常量池角色

- **方法变更原因**：RC8 `setPersonTokens(MemoryAPI)V` 共 `203` 条指令，RC9 共 `217` 条指令。`ord 0..164`（字节码偏移 `0..430`）在操作码、栈帧、控制流与常量池引用上完全一致；RC9 仅在 `ord 165`（偏移 `431`）起新增 `$PersonFirstName` 与 `$PersonLastName` 共 `14` 条指令，导致预筛归入 `changed_method`。
- **共享 CP 与独立位点**：
  - RC8 `game data/` 中 `CP #956`（`"her"`）由 `ord 62`（`$hisOrHer`）与 `ord 72`（`$himOrHer`）共享，`CP #958`（`"Her"`）由 `ord 67`（`$HisOrHer`）与 `ord 77`（`$HimOrHer`）共享。经 RC8 解耦器处理后，`original/` 保留 `#956` / `#958` 为 `"her":0` / `"Her":0` 未用旧槽，新增 `#3367` / `#3375` 与 `#3371` / `#3379` 对应 4 个实际 `ldc_w`。
  - RC9 原版无字符串解耦步骤，20 个位点在 `ord 11..107` 与 RC8 一一对应，且 18 个常量池条目均无任何非 `String` 引用。Jar v3 按 `(owner, method, desc, ordinal)` 独立改写 `LDC`，无需 ASM 即可区分 `ord 62/72` 与 `ord 67/77`。
- **控制分支**：`ord 0..5` 若 `getPerson() == null` 直接返回；`ord 7..8` 调用 `PersonAPI.isMale()`（`ifeq -> 152`），`true` 走 `ord 10..59`（10 个男性变量），`false`（包括 `Gender.FEMALE` 与 `Gender.ANY`）走 `ord 61..109`（10 个女性/默认变量）。全部 20 条均为写入 `MemoryAPI.set(token, val, 0.0f)` 的语言变量，非内部 ID 或条件谓词。

## 消费者链与未解决阻断理由

1. **与 `CoreRuleTokenReplacementGeneratorImpl`（`#000455–#000509`）双源耦合**：
   - `BaseHubMission#updateInteractionData` 仅在 `isBarEvent() || !memoryMap.containsKey("entity")` 时调用 `setPersonTokens(interactionMemory)`，将 10 个变量写入 `local` 内存（`expiry = 0.0f`，campaign clock 首次前进时过期清除）。
   - `CampaignEngine$3#performTokenReplacement` 先执行 `RuleTokenReplacementGeneratorPlugin`（即 `CoreRuleTokenReplacementGeneratorImpl`），再执行 `Misc.replaceTokensFromMemory`（内部以 `Misc$1` 按键长降序排序，保证 `$himOrHerself` 先于 `$himOrHer` 替换）。
   - 当前 `FORMAL` 中 `CoreRuleTokenReplacementGeneratorImpl`（`#000455–#000509`）仍处于 `pending_locations` 且输出英文；若仅晋升 `BaseHubMission.setPersonTokens`，当 `entity.getActivePerson() != null` 时会被生成器英文覆盖，且酒吧任务与非酒吧联络人/舰队对话会出现中英文双轨割裂。同属人物代词的 `Person#getHeOrShe` / `getHisOrHer` / `getHimOrHer` / `getManOrWoman`（`starfarer_obf.jar#003762–#003769`）已在 `FORMAL` 译为「他 / 她 / 男人 / 女人」。
2. **RC9 规则文本混语缺口**：
   - **历史快照统计**（调研时点 `checked-data-layer-pointer.txt` 指向 `rc9-rules-display-74-merge-3bd28a76`，早于后续 `bc915e14` / `189c384a` 规则批）：彼时 `rules.csv` 存在 **1,460 处**英文代词占位与 **14 处**已译中文占位共存（含 `AVIPToptionBar`、`sitmOfferTextBar1` 等酒吧规则），原版 `askoniaCrisis2.csv` 另有 **488 处**英文占位（含 2 处原版拼写 `$HeOrshe`）。截至本归档时点（`@189c384a`，`rc9-rule-options-review20-merge-189c384a/candidate`），`rules.csv` 仍余 **681 处**（256 行）英文占位与 **793 处**（321 行）中文占位并存；在此状态下提前切换为中文变量，未翻规则与英文 Mod 仍会产生中英混杂句。
3. **语义合流与模板约束**：
   - RC8 将 8 个男性格位/大小写词合流为「他」、8 个女性词合流为「她」、`man/Man` 合流为「男人」、`woman/Woman` 合流为「女人」。
   - RC9 已迁规则中 `sdtuPatrolOptionMutiny` 写作 `说服$hisOrHer的船员`、`LOCRLjudgeResponseF` 写作 `$HisOrHer 的声音`、`HistorianBackstoryBlurb12` 写作 `敲了敲$hisOrHer手里的书`，均要求属格不带「的」（与 `FORMAL` `Person.getHisOrHer` 一致）；反身词在 RC8 `gaBAPatherAccept1` 写作 `对$himOrHerself 自己说到`，而在 RC9 `HistorianBackstoryBlurb12` 写作 `打趣$himOrHerself`，需在规则全部收口时统一审校。
4. **6 键原版 0 消费者**：`$HimOrHer`（`#005117`/`#005127`）、`$HimOrHerself`（`#005121`/`#005131`）与 `$ManOrWoman`（`#005123`/`#005133`）在 RC9 原版 `rules.csv`、`askoniaCrisis2.csv`、`data/` 与两个核心 Jar 均无消费者（0 引用），但 `setPersonTokens` 为 `protected` API，外部 Mod 或后续规则可读取，故不建议按死代码退役，留待与同组 14 键统筹。

## 隔离探针验证与边界

在隔离 TEMP 目录构建仅改写 `BaseHubMission.class` 目标 20 条 `LDC` 的候选 Jar（`OrdinaryShadowMain` 写入 + `BytecodeVerifier` + `8,560` 条指令全量反查仅此 20 条 `ldc_w` 变化），并以 `F:\Game\Starsector\0985-RC9\jre\bin\java.exe` 直接运行真实 `BaseHubMission`、`Memory`、`Misc.replaceTokensFromMemory` 与 `CoreRuleTokenReplacementGeneratorImpl` 配合最小动态代理（`PersonAPI` / `InteractionDialogAPI` / `SectorEntityToken` / `Global`）：

- **正例通过**：`isBarEvent=true` 或 `!memoryMap.containsKey("entity")` 均进入 `setPersonTokens`；`MALE`/`FEMALE`/`Gender.ANY` 分别写入预期 10 键；`TAGGED` 隔离包在 `FEMALE` 分支输出 `她_ord62_hisOrHer`、`她_ord67_HisOrHer`、`她_ord72_himOrHer`、`她_ord77_HimOrHer`，实证原版共享 CP `#956` / `#958` 在 RC9 按位点独立改写无串扰；`sdtuPatrolOptionMutiny`、`LOCRLjudgeResponseF`、`HistorianBackstoryBlurb12`、`gaBAPatherAccept1`、`BFFIstationTalkOutA`、`proComTextRemoteBarUnderworld` 拼接结果及 `sdtuPatrolOptionHelpYou` 的 `10,000 credits` 高亮目标保持完好。
- **负例复现**：`getPerson()==null` 提前返回（0 键写入）；`!isBarEvent && memoryMap.containsKey("entity")` 跳过 `setPersonTokens`（0 键写入）；未翻译酒吧规则 `AVIPToptionBar` / `sitmOfferTextBar1` 在 `CANDIDATE` 下复现中英混杂（`well-dressed 女人`、`她 leans close`）；`entity.getActivePerson() != null` 时 `FORMAL` 的 `CoreRuleTokenReplacementGeneratorImpl` 在前序替换阶段以英文 `her` 遮蔽 `BaseHubMission` 的中文 `Memory` 值。
- **未测试边界**：未运行完整 Starsector 客户端实机游玩、未触发真实 `BarCMD` / `HubMissionBarEventWrapper` 存档会话与 `CampaignClock` 跨天过期清理，也未用 `StandardTooltipV2` / `TextPanelAPI` 做 OpenGL 离屏像素渲染。

## 最小复现入口（仅只读与隔离 TEMP）

所有操作仅在新建 TEMP 目录执行，不改写工作区或正式四包：

1. 将当前 `FORMAL/reviewed/starfarer.api.jar` 复制到新建 TEMP 子目录 `patched/starfarer.api.jar`，复制 `FORMAL/starfarer.api.jar.tiny` 并于 `shadow/starfarer_api/class_000493` 下追加一行 `\tm\t(Lcom/fs/starfarer/api/campaign/rules/MemoryAPI;)V\tsetPersonTokens\tmethod_001322`。
2. 在 `jar_pre_processing/` 执行 `.\mvnw.cmd -q compile exec:java -Dexec.mainClass=org.fossic.starsector.preprocessing.v3.OrdinaryShadowMain` 传入上述临时 `patched.jar`、临时 `.tiny`、20 行候选 `writes.tsv` 与新建 TEMP 输出路径。
3. 使用 RC9 随附 `jre\bin\java.exe -Dfile.encoding=UTF-8 --enable-preview -noverify` 运行最小代理探针分别对照 `FORMAL`、`CANDIDATE` 与 `TAGGED` 包；待后续与 `CoreRuleTokenReplacementGeneratorImpl`（`#000455–#000509`）及 `rules.csv` / `askoniaCrisis2.csv` 规则收口后，再在独立集成测试中执行全量回归与实机酒吧任务验收。
