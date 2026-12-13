# 0.98.5a-RC9 数据词条迁移审计

**范围：Windows RC9 原版数据，按仓库当前 ParaTranz 映射读取。** 旧端以 RC8 本地 `original/` 与 `localization/` 为准，
新端使用隔离的 RC9 原版。用现有 CSV、Alexson、TXT、Java loader 对候选做只读筛查。
目前覆盖 725 个旧原文文件中 17,847 条非空且与原文不同的本地译文。台账以相对路径与旧词条 key 标识，
保留旧原文、旧译、目标原文和状态。此处不统计 Jar、未进映射的人工文件及资源、刻意留空的文本；
它们由[补充盘点](data_migration_unmapped_audit.md)单独对账，不能用本表作为整包完成率。

| 当前状态 | 条数 | 处理条件 |
| --- | ---: | --- |
| 已隔离试写非规则译文 | 5,088 | CSV 3,315、JSON 1,473、Java 281、TXT 19，按旧键计数；另扩展 23 格，新增 4 个装配覆盖文件 |
| 已隔离试写规则译文 | 11,812 | 5,380 条旧选项、5,901 条旧正文、531 条脚本的显示参数；实际写入 5,395 个选项、5,908 个正文、534 个脚本字段 |
| 规则同源候选待核对 | 697 | 保留逐条留审原因 |
| 规则原文变化或旧锚点未命中 | 206 | 单独判断用途、改词与 ID 变化 |
| 非规则已核销，不重复写入 | 5 | 2 个旧 variant 路径由新版同 ID 的现有译文覆盖；1 个武器数值参数保留 RC9 原值；2 个画廊内景字段不再加载 |
| 规则已核销，不重复写入 | 39 | 6 个旧 DevBar 字段、1 个 Siyavong 开场断通讯字段、1 个旧军官满编拒绝招募字段、8 个旧 Standfast 捐赠字段、6 个旧 Caden 字段、2 个辛达惩戒远征说谎独白和 1 个 Yaribay 旧等待提醒退出字段（`YaribayFollowupNotDone$options`）不再加载；3 个原规则仍在役但选项格全为 `#` 注释的字段及 4 个仅注释行有译文的脚本核销 `not_loaded`；1 个佣兵离开选项已由通用同译文覆盖；6 个 Umbra 字段随同译旧键合流 |
| **合计** | **17,847** | **16,900 条旧译已试写，44 条已核销，903 条待核对** |

用 RC8 盘点与完整隔离层按旧 key 逐条对账。旧分支拆为多个新版显示目标时，要求所有目标有回执，旧译只计一次。多个旧键合流时，只有旧原文与旧译逐字相同、代表键的全部目标已验证，才以 `covered_alias` 核销。本表按 [ANH 金额正文](../../para_tranz/temporary_scripts/rc9_anh_amounts/README.md)隔离后继层统计，16,948 个写入回执对应 16,900 条试写旧译。未切换的封存基底仍为 16,946 个回执、16,898 条试写旧译。规则 `options`、`text`、`script` 的实际差分须和写入回执完全对应，拒绝孤立回执、迁位后双写、规则 ID 或非显示字段变化。`mapped-dispositions.json` 可按旧 key 查去向；`verified_write` 是隔离试写记录，不代表平台核审或实机验收。没有写入回执或核销证据的条目保留为 `pending`。第四组 15 条正文的核对与复跑见[该批说明](data_migration_rule_text_fourth40_note.md)。同源 `AddTextSmall` 已写入八批共 72 条既有译文，只替换脚本显示参数。[首批 18 条](../../para_tranz/temporary_scripts/rc9_addtextsmall18/README.md)保留 `#488`、`#1010` 和 `#2307` 正文待审；[第二批 5 条](data_migration_rule_script_addtextsmall_batch2.md)保留 Nile Virens 相关七条待审；[第三批 9 条](data_migration_rule_script_addtextsmall_batch3.md)保留 `#4899` 待审，未放宽同行正文的脚本守卫；[第四批 9 条](data_migration_rule_script_addtextsmall_batch4.md)保留 `#6586` 待审（含 `Highlight` 改词且同行 `#6587` `$text` 仍为 `pending`）；[第五批 8 条](data_migration_rule_script_addtextsmall_batch5.md)保留 `#8734`（同时改写 `AddPopGrowth` 显示参数）待审；[第六批 9 条](data_migration_rule_script_addtextsmall_batch6.md)包含 10 处小字显示，`#9062` 的注释译文已核销；[第七批 9 条](data_migration_rule_script_addtextsmall_batch7.md)保留 `#11066` 与 `#11067` 待审，旧译同时改动高亮参数，同行正文仍为英文；[第八批 5 条](data_migration_rule_script_addtextsmall_batch8.md)包含 9 处小字显示，`#11823`、`#11853` 同时改动悬停提示及高亮，`#12782` 同时改动 `AddText`，三条均留审。同源小字脚本已筛查至清单末尾。[第五组](data_migration_rule_text_fifth40_note.md)仅写入 `#4997`，其余 39 条仍待审。待查均为规则：同源 564、同源但需核对动作或标记 133、改词 158、缺旧锚 48。[首遍逐条决策](../../para_tranz/temporary_scripts/rc9_firstpass/)首遍当时包含 2,039 个写入和 1,502 个留审原因；完整隔离层的 674 个文件中，673 个与基线逐字节相同。原生读取器核对 10,627 个规则 ID 及精确的 2,039 个显示字段差异。

[段落](../../para_tranz/temporary_scripts/rc9_addtext_paragraphs/README.md)、[地图](../../para_tranz/temporary_scripts/rc9_showmap_titles/README.md)、[故事选项](../../para_tranz/temporary_scripts/rc9_story_option_scripts/README.md)与[悬停提示](../../para_tranz/temporary_scripts/rc9_tooltip_scripts/README.md)分别复用 51、56、39、39 格旧译。同行正文和问候路由只接受原版或带回执的确切显示参数。[ANH 交付](../../para_tranz/temporary_scripts/rc9_anh_delivery/README.md)保留 RC9 的 `FireAll ANHcheckSDRupdate`；[残骸探索](../../para_tranz/temporary_scripts/rc9_mk1_interrupt/README.md)复用 `#12762` 正文和 `#12921` 的扩展选项；[Imoinu](../../para_tranz/temporary_scripts/rc9_imoinu_extensions/README.md)五个源键另扩展十格。合计 198 处新增差分，旧键只计 187 条。

[变量大小写](../../para_tranz/temporary_scripts/rc9_text_reorder/README.md)、[分段调整](../../para_tranz/temporary_scripts/rc9_copyedit_spacing/README.md)和[派发关联](../../para_tranz/temporary_scripts/rc9_fire_text/README.md)分别复用 32、23、8 格正文。`#4074`、`#4076` 仅接受定位到具体句位的大小写调整，`#7652`、`#7695` 保留已核准的故事选项脚本。Hyder 对话中，`#10631` 仅能通过注入选项触发，未找到入口，保留英文；同文且有发布者的 `#10632` 已复用。[配对高亮](../../para_tranz/temporary_scripts/rc9_paired_highlight/README.md)复用 11 格正文和 4 格脚本，核对原生渲染、配对回执及原版脚本边界；[勘误](../../para_tranz/temporary_scripts/rc9_copyedit_typo/README.md)原样复用 37 格正文。

[突袭目标与混合脚本](../../para_tranz/temporary_scripts/rc9_raid_objective_scripts/README.md)复用 14 格，[打捞退出与奇异计划](../../para_tranz/temporary_scripts/rc9_display_assignments/README.md)复用 16 格。`#10830` 仅替换任务目标，`#10831` 正文仍留审。[改源正文核验](../../para_tranz/temporary_scripts/rc9_revised_reuse/README.md)另复用 7 格，`#4551` 的方括号仍留审。[Mk.I 残骸](../../para_tranz/temporary_scripts/rc9_mk1_interrupt/README.md)的 `#12920` 与新增 D 正文成对复用，Calt 仍不可达。[Elek 三处拼写勘误](../../para_tranz/temporary_scripts/rc9_copyedit_typo/elek.py)原样复用 `#12916、#13141、#13142`，保留赞助人线索分流及两种放弃报酬的不同性格计数。阵列出口 `#13038` 的旧译已对应 `that ivory torus` 与 `You may simply`，用同一模块的 `--array-end` 单独重放；三路入口均指向该选项，原生派发后进入 `ARRAY_THEN_ABYSS`，保留 `#13039` 的退出选项。[改源脚本](../../para_tranz/temporary_scripts/rc9_revised_script_reuse/README.md)复用 15 格显示参数，保留新版指令、派发及变量高亮。[同源脚本复核](../../para_tranz/temporary_scripts/rc9_script_followup_reuse/README.md)另原样复用 15 格，`#7446` 仍受既有控制锁保护。原生回读 10,627 个规则 ID，累计 11,835 处显示差分。RC9 原版另有 5 条规则同段调用多次高亮命令，仍会阻断 `CsvFile` 全表保存；原生回读通过不代表正式导入通过。

**首次导出必须使用全新空目录。** 当前非 Jar 词条的 v2 上下文仍标 RC8，已有导出会按键沿用历史状态，不能用前缀或键数判断是否混入旧审核结果。在 `para_tranz/` 下执行以下只读核对，三个目录必须彼此独立：

```powershell
uv run --locked python -B -X utf8 -m para_tranz.temporary_scripts.audit_rc9_clean_snapshot `
  --core $rc9Core --candidate $mappedFiles --snapshot $firstExport
```

`$rc9Core` 是已另行确认来源的 Windows 原版核心目录。`$mappedFiles` 仅放当前映射命中的 746 个候选文件，保留原版相对路径，未改项也要放入；`$firstExport` 仅放来自同批输入的 100 个非 Jar 导出 JSON。工具从原版展开映射并直接提取候选，不读取旧导出作为参照。按文件和键核对原文、译文、状态、上下文，拒绝重复项、提取告警及有效 CSV 行 ID 错位。另从仓库 `original/` 读取 RC8 规则，检查两版同 ID 的 199 个改源脚本，拒绝候选原样退回旧脚本（含空值）。返回 0 表示一致，1 表示存在差异，2 表示输入或提取失败。范围检查不能鉴别原包真伪，或排除其他脚本逻辑变化；一致也不代表平台审核、正式导入或写入许可。

隔离对照使用未更改高亮的规则表、合成的 settings 和 16 个试验增量文件，含未批准的 24 条附加词条。按 CSV、JSON、TXT、Java 分别读取 16、644、20、66 个文件，其中 53 个文件没有可导出项。首次导出 25,324 键；在输出目录预置 RC8 旧快照后，同一输入的 26 份文件共 11,769 键仅 `stage` 不同，其中 6,471 键从 0 变为正值。此处按目标快照全量计数，与上表的旧译去向口径不同。不得用旧快照覆盖，也不得通过改状态消除差异。

CSV 交接要同时检查原始字段与游戏读值。[保存器](../../para_tranz/csv_loader/csv_preserve.py)在整表校验后，
只对已定位且内容变化的映射列编码，原样保留其余字段、引号和行尾。目标列缺失、重名、记录错位、回读不符或文件已变时停止，
不回退到整表重写。单文件在同目录暂存后替换，不提供多文件事务。用 `python -X utf8 -m unittest csv_loader.test_preserve`
在 `para_tranz/` 下复核。Windows RC9 隔离夹具中，9 个待审正文含非 UTF-8 字节，按规范化视图重写会改变其中 3 处游戏引号；
从同一夹具重放 16 个显示赋值后，9 格原样保留，10,627 条规则回读与夹具一致。该试验未批准高亮改动或草稿写入。

[学院与左径对话八格核验](../../para_tranz/temporary_scripts/rc9_simple_text8/README.md)写入 `#4976、#7404、#7420、#7444、#7447、#7569、#7930` 七格正文。前六格原样沿用，`#7930` 仅将 `$HeOrShe` 对齐为 `$heOrShe`。核对原始非 UTF-8 字节及变量替换后，原生回读确认 10,627 条规则仅七格正文变化；`#10166` 旧译的时间关系有误，继续留审。

[脚本注释核验](../../para_tranz/temporary_scripts/VerifyCommentedRuleScripts.java)覆盖 `#7221`、`#7233`、`#8407`、`#9062`。RC8 译文只改动 5 行注释，RC9 原版和隔离层仍执行 `zalCommHack` 与 `KantaCMD loseProtection`，后两格无可执行表达式。仅在临时副本删除 5 个注释符后，原生解析才增加 5 条命令。核销仅针对未加载的译文，不删除规则、不生成回执或新词条。

[辛达惩戒远征独白核验](../../para_tranz/temporary_scripts/VerifyRetiredLiarPoints.java)覆盖 `#11922`、`#11923`。RC9 将 `sdPunExCommsSDcomLiarPoint` 和 `LiarPointB` 两行及 `SubmitLie` 的 `FireBest` 派发一起注释，第二段即使从 Hyder 改为 Caden 也不加载。原版和隔离层均加载 10,627 条规则；仅在测试副本去除三处注释符后，原生装载才恢复两段正文和一条派发。保留 `SubmitLie` 自身已译正文和退出选项。

首遍复跑使用先前数据层和审计层指针目录 `$Pointers`、盘点入口指针 `$UsePointer`、RC9 核心目录 `$Core` 和其随附 Java `$Rc9Java`。输出 `$Run` 须位于 TEMP 且尚不存在：

```powershell
$Review = 'para_tranz/temporary_scripts/rc9_firstpass'
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_firstpass_rc9 --pointers $Pointers --use-pointer $UsePointer --core $Core --java $Rc9Java --decisions "$Review/body-2589-reviewed.tsv" "$Review/options-219-reviewed.tsv" "$Review/remainder-733-reviewed.tsv" --output $Run
```

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.audit_rc9_data_dispositions --inventory "$Run/baseline/data-audit.json" --layer $CheckedLayer --stock "$Core/data/campaign/rules.csv" --output "$Run/dispositions"
```

`$CheckedLayer` 指向完整隔离层，输出目录须尚不存在且位于 TEMP 下。对账复用上述非规则核销证据及各批写入守卫，不以规则差分代替定向行为验证。

## RC9 新增非规则映射词条

[独立导出器](../../para_tranz/temporary_scripts/rc9_nonrule_new_terms/README.md)对照 RC8 原版、现有映射、隔离层及词条台账，发现 138 个新增非规则键。七份 `stage: 0` 空译草稿含 103 个新增待译字段和 2 个小行星基地语法留审字段；另 29 个同文候选中 23 格已复用、6 格因英文判等保留原值，2 个势力称谓由既有生成器覆盖，图鉴解锁标记与纯数值高亮各 1 个不翻译。新增键不增加 17,847 条旧译的分母，也不包含未映射文件或 Jar。

[职级与装配](../../para_tranz/temporary_scripts/rc9_rank_variant_extensions/README.md)复用 4 个职级或职务名称和 4 个装配名；[图鉴与 Volturn](../../para_tranz/temporary_scripts/rc9_description_extensions/README.md)复用 11 个受限图鉴说明和 4 个行星首段。9 个旧源键通过 `additional_targets` 关联 23 条回执，完整层共 678 个覆盖文件。原生三端回读 42 个职级、75 个职务、724 个装配和 772 条描述。三端均提示 `flare`、`module_hightech_decor` 缺少船体表记录，未出现新增装载错误。`mudskipper2_Starting` 的 `Frigate` 来自映射外的皮肤舰级；[单资源根补充验证](../../para_tranz/temporary_scripts/rc9_unmapped_skill_skin19/README.md)合成「弹涂鱼 Mk.II 级 特装 护卫舰」，不重复计入本表。

6 个 Threat 舰船 `text2` 同时用于显示和控制：`ui.impl.L$1.createImpl` 比较小写英文 `unidentified vessel` 后转读 `text3`，直接替换会改变分支。保留英文并标记 `control_review`，不计为已迁或普通待译。

## RC9 新增规则词条

[Askonia Crisis 2 独立规则表](../../para_tranz/temporary_scripts/rc9_askonia_new_terms/README.md#完整交付入口)有 5,514 条有效规则，排除 273 条开发测试规则。联合清单 7,160 格：6,410 格首轮空译、12 格复审空译、738 格旧译候选（713 格已审来源，25 格主表回执复核）。33 条局部匹配落在 29 格，已含在首轮空译中。FORMAL 与候选主表联合回读 16,141 条规则，独立表精确变更 729 个选项、4 段正文、5 个脚本。该表独立输出，不计入主表盘点；联合装载不等于逐条实机可达。

[奖学金](../../para_tranz/temporary_scripts/rc9_scholarship_credit/README.md)的 `$player.creditsStrC` 已带单位；机械替换后紧跟句号会丢失余额高亮，保留 RC9 脚本，两段正文交审。

[规则草稿合并入口](../../para_tranz/temporary_scripts/export_rc9_rule_draft.py)接收 `--core`、`--layer`、`--audit` 和全新 TEMP `--output`。`draft/data/campaign/rules.json` 共 923 格（576 正文、235 选项、112 脚本），含联盟成员称谓与委任说明 2 格、Elek 阵列 `#13023` 句首称谓与末尾换行复审、ZGR 与 Elek 对话改写 4 格、辛达巡逻队问候改源且旧译多出引号 1 格、[主表补查](../../para_tranz/temporary_scripts/rc9_rule_coverage.py)的 558 格、[逐键核查](../../para_tranz/temporary_scripts/rc9_rule_review_notes.py)确认的 11 格改源选项和 3 格改源脚本、[实质改源](../../para_tranz/temporary_scripts/rc9_revised_text_terms/README.md) 82 格、勘误后旧译不适用的 15 格、下述 179 格、奖学金两段改源正文、`#1711` 否定关系误译、`#10831` 漏译 ANTI 及 [Imoinu 对话](../../para_tranz/temporary_scripts/rc9_imoinu_new_terms/README.md) 63 格。后者含 54 个新规则字段、3 格原纯控制改显脚本，以及 `#11252、#11317、#11362、#11370、#11371` 五格改源；`#11362` 的时间词须与同规则高亮一起审。另含 `imoinuARCofferBack$options` 拆分返回项，其旧菜单已清空，动作 ID 变化。其余 10 格同源候选已复用；4 个被高分问候遮蔽的分支及 DEV 专用入口均未导出。

`recheck/data/campaign/rules.json` 单列 404 格同源旧译复审（299 正文、9 选项、96 脚本）。其中 13 格核对通讯备选、方括号、军衔和悬赏高亮，120 格正文涉及漏句、指代、实质变量缺失、断代、打捞权、财务流程、引语边界及高亮失配等问题。自然省译或代词大小写差异本身不足以判定需重译。阵列 `#13034` 与 `#13023` 首句的 `$PlayerSirOrMadam` 经原生验证会区分英文称谓大小写，两格联审。[选项专题](../../para_tranz/temporary_scripts/rc9_rule_options_review20/manifest.py)留审的 9 格选项涉及动作前缀、变量、括号、换行和语义，按整格导出，保留 `(dev)RACA_override` 门控，奖学金两格与改源正文联审。其中 36 个脚本涉及称谓、金额单位、引号、高亮顺序及任务目标等，其中 14 格须与同行正文联审高亮，包含跳跃能力、应答器、朝圣路线、设备名与撤离任务等。教程与货舱稳定脚本核对行内高亮，巡逻队提示核对 `without a fight`。再次查验应答器的 `#1357` 核对 `last time`，取得数据前后的 `#7440、#7443` 核对故事日志中蒙骗与威胁的区别。另 5 格需复核蒙骗压价、指定仓库或调换数据核心的语义。五个原版提示错绑选项或缺少选项 ID 的脚本（`#3342、#7375、#7376、#7377、#10592`）另留控制核查，不交译者改控制参数。

[同源对话复审](../../para_tranz/temporary_scripts/rc9_dialogue_review.py)占 78 格正文和 11 格脚本。`#1580、#1582` 的 `10` 贴中文标点、`#3781` 的 `10,000` 漏千位逗号，均只交正文。`#3167/3168、#11066/11067、#12807/12808` 成对交审，分别核对身份推断、跳跃点路线和断讯原因，保留末组额外的 `highlight` 参数。Nile Virens 的七处小字联审 `tactical data` 与突袭方案的区别，其中 `#2695` 已随旧花括号联审，仅补其余六格。`#11823、#11853` 区分立即移除收益与发展后可能失去特质，不改动作绑定、双高亮或赋值。三条旧库已审项 `#2606、#9098、#9225` 同样只交空译，不继承审核状态。

**待审设计决策：旧键去向与译文复用分开判断。** [交接检查](../../para_tranz/temporary_scripts/audit_rc9_rule_handoff.py)以 `--core`、`--layer`、`--inventory` 和 `--terms`（上述合并入口的输出目录）重新对账，只读检查原版、隔离层回执、导航来源与空译草稿。逐键校验同源复审范围及提示，拒绝漏项、额外键或提示丢失。903 条待核对旧键中，536 条同键已入空译（132 条改源、404 条同源），其余 367 条为 48 条失锚、26 条改源、265 条同源正文及 28 条同源脚本。空译不算写入或核销。`plReynardHannanJoinSelNo$options` 的旧菜单已迁往 `…NoMore$options`，原键现为新过渡选项，空译不重复计入旧键待办。

| 复核对象 | 暂行处理及理由 | 后续 review |
| --- | --- | --- |
| 48 条失锚旧键 | 对照 51 个不同现行字段，39 个已入改源或新增草稿、4 个已持回执、3 个由独立导航承接，另有 3 个开发入口和 2 个排除项。多对一去重，一对多逐格核对。 | 功能相近不能证明逐字同译，例如 Imoinu 将星币捐助改为燃料；暂不批量登记迁位、别名或退役。Volturn `#1738` 仍受原守卫约束。 |
| Hyder、Reynard `#10343、#11648、#11650` | 只接受独立导航的已核来源；后两项已由 `cutCommLinkPolite` 改为 `cutCommLink`，不补旧动作或第二份主表回执。 | 建议按旧 ID 退役单独核销，保留新键独立候选；未执行核销。 |
| 26 条改源留审 | 19 格已空（`#9017` 只剩两个换行）、3 格为开发菜单、2 格为余额高亮、1 格只剩 Imoinu 派发、1 格 `#10631` 未见正常选项入口。 | 空格不代表整条规则退出；开发入口、纯控制和未见入口分开保留。须另证旧显示功能去向后再结账。 |
| 联盟 `#3554、#4551` | 前者与非成员分支共用动作但称谓不同，后者改为三对引号且旧译额外带方括号。都用 RC9 原文、空译，保持游戏候选原样。 | 确认 `demarchon` 与 `SetPLtitleA` 的术语、宪章标记和引语格式，不自动修旧译。 |
| 同源显示复审 | 余辉三种通讯保留独立 `OR` 备选，残句不能机械补括号。`#5193、#5195` 的 `$ranks` 与旧译 `$rank` 不同，前者还漏掉 inspection。三条 `REDACTED` 悬赏由 `MilitaryCustomBounty` 注册，`BaseCustomBounty` 按创建器类名加 `OfferDesc` 派发，只交正文。 | 正式预处理 Jar 的 `Misc.replaceTokensFromMemory` 受控实测：仅供 `$rank=舰长` 时 `$ranks` 输出“舰长s”，若两键并存则长键优先。实际对话内存与变量例外须另审，暂不改拼写或放宽守卫。 |
| ANH `#11155、#11160` | 保留旧译和 `10,000`、`17,000` 两侧空格，原文和旧译分别命中一次，去空格粘连中文或互换金额均不命中。后续 `AddCredits` 与加价标记一致。原生回读 10,627 条规则，基底至后继只差这两格，逆向恢复正文和回执。 | 只允许两格一起原样复用；不扩展为通用数字放行，未做客户端实机验收。 |
| 玩家称谓与职务 | 正式预处理 Jar 在两组人物配置下对 345 格原文和旧译作 690 组受控替换。`#5373、#12908` 可见 `Sir/sir` 或 `Ma'am/ma'am`，`#11541、#11911` 可见 `commander/Commander`，后者还把通信稳定写反。 | 只交空译。姓名大小写在样例中同值，不能类推职务、代词或任务局部变量；未注入全部任务状态。 |
| 未导出同源正文 | 按每格首次检查结果分组：243 格变量拼写或次数不同、9 格标记或转义待查、13 格通过正文检查但仍有入口、配对或专题限制。`#9048` 上游发布 `locrlf_returnHereticsChurch3`，接收端要求 `locrlf_returnHereticsPath2`；`#11346–11348` 的共同前置选项被注释。 | 不能把语义可读、自然省译或静态未找到入口当作放行或退役证据。等待统一变量规则、任务绑定及可达性复核，不补原版动作。 |
| 未导出同源脚本 | 交接报告 `same_source_script_holds` 按主因列出 28 个旧索引，核对索引与规则 ID。5 格提示控制缺陷，4 格停用、开发或仅见注释入口，5 格旧译合并多条高亮，6 格受小字、混合命令或旁列锁限制，5 格需检查配对或跨段高亮，另 3 格 Elek `100k` 在对应正文无落点。 | `#13107、#13110、#13134` 建议保留 RC9 原脚本，待确认是否按 `retain_rc9` 核销；`#11664` 等不据单次零命中结账。 |

[旧花括号标记复审](../../para_tranz/temporary_scripts/rc9_brace_review.py)包含 88 格正文、48 格同行脚本及 1 格跨规则脚本。`#8058、#8059、#8060` 联审跳跃能力已掌握时再次高亮的分支；`#9126` 正文没有奖励变量，不按普通分支补写。7 格已写脚本及已交审的 `#9382` 不重复导出。另 10 格正文暂不导出：停用的调查事件 3 格、仅有注释入口的 2 格、开发模式 1 格、原版同段双高亮 3 格，以及 `#8987` 原版高亮短语与正文不匹配的 1 格。复审词条只供复核，不作为新增键上传。两份均为空译，合并时拒绝重键、已写回项及非零阶段。

主表补查按规则入口、竞争条件和显示参数分组，开发入口 176 格、不可达或纯控制 56 格不导出。合并后校验 Elek 通讯专题的完整键集，拒绝不可达的两处通讯入口及依赖首次通讯标志的重访选项。[新增导航选项](../../para_tranz/temporary_scripts/rc9_new_navigation_reuse/README.md)单列：31 个已持回执的来源覆盖 104 格 `stage:1`；另 15 格 `stage:0` 空译复审，2 格 Standfast 冻结、3 格不可达，不导出。两份独立词条均不重复计入旧键回执或主表 `terms`；隔离回放与复审测试值回读分别只改动 104、15 格选项。`mercs_leavingInitial` 的新高亮脚本与 `#4841` 旧正文分列待译、复审。`SetPLtitleA/B` 和 `SetHegTitleA/B` 四格赋值在两表中用作称谓，按整格空译交审，须保留大小写变量、引号及行尾期限。

[高亮回退核验](../../para_tranz/temporary_scripts/rc9_highlight_withdraw/README.md)将 `#3950`、`#8537`、`#9165` 三格旧正文退回复审，不动地图标题或选项。正式预处理 Jar 实测英文正文恢复 1/1、5/5、4/4 命中，含行星与星系同名边界。补查和撤回两组空译子集写回均无变化，测试值整表回读分别精确命中 558 格与 7 格。

[新增规则导出](../../para_tranz/temporary_scripts/export_rc9_new_rule_terms.py)将 179 个 RC9 显示字段纳入待译或复核（96 格正文、49 格选项、34 格脚本）：[Elek 通讯](../../para_tranz/temporary_scripts/rc9_elek_comms/README.md)仅收录两段问候及拒邀后重访选项，其余七格无可达入口；阿喀琉斯势力关系与卢德左径 AI 核心交付共 13 段正文，扩展模式开局 8 个标签和悬停字段，舰队支援 18 个字段（8 段正文、6 格选项、4 格禁用提示），另有 1 条勘探完成后由 `CheckNoColonization` 显示的禁建殖民地提示，退役对话的 63 个显示字段，Arroyo 询问 Faro Inesis 分支的 11 个显示字段（6 段正文、5 格选项），Faro Inesis 本人对话的 26 个显示字段（20 格正文、6 格选项），ZGR 的 2 格正文，SDTU 辛达强权委任分支的 7 个字段（4 格正文、1 格选项、2 格悬停脚本），gaDHO 阵列调查的 3 格正文和 2 格选项，安德拉达赠书的 2 格脚本、Hannan 拒绝入盟分支的 6 格拆分和改源词条、返回对话的 11 格随机应答和三一速子委任的 3 格改源正文。

[委任派发验证](../../para_tranz/temporary_scripts/VerifyCommissionRc9.java)在原版和隔离层各检查三个 `FireBest` 桶的五个势力与默认分支，共 18 次匹配。只导出三一速子 `#4540..#4542`：首段新增 `$hisOrHer` 动作及责任条款，第二段改为触碰通知并新增安全隐患描写，欢迎辞改为合同服务。原文 `will be be responsible` 保持不变；三格旧键仍为 `pending`，不回填旧译。

[返回对话原生验证](../../para_tranz/temporary_scripts/VerifyBackConvRc9.java)覆盖 `defaultBackConv` 默认应答、9 种 `$voice` 变体及 Arroyo 的高分覆盖。原版与隔离层各执行 30 个匹配检查，含无效选项负控；核对 37 个随机分段和 `FireAll PopulateOptions`，未假定全部人物在实际存档中都能走到该入口。默认、士兵和官员应答各含一段与 `PLArmadaThisIsPiracy2a` 相同的点头旧句，标注段号后整格交审；信徒与左径共用英文但分别导出，保留独立规则键。

舰队支援范围只到通信中继器／军事基地指挥官的请求入口、分支结果和规模选择。按 RC9 规则检查 `COB_support` 和 `csf_callInFromBase` 的显示链，以及补给与作战两种派发；不导出仅负责路由的字段或规模选择中已注释的提示。4 格禁用提示保留原脚本作词条原文，翻译时只改 `SetTooltip` 的引号内文本，不改 `SetEnabled`、选项 ID 或动作顺序。

退役对话覆盖 `RetirementScript` 调用的普通／历史学家入口、`RetireOptions` 目的地菜单及选择结果，共 20 段正文、23 格选项和 20 格悬停提示。不收录 `Continue` 等已有同源选项、注释行、开发者测试入口或纯控制脚本。`BeginRetirement$script` 只待译 `retire_gracefully` 的提示；RC9 tokenizer 将 `retire_NO:` 作为含冒号的选项 ID 读取，与 `retire_NO` 不同，相关行保持原样。

Arroyo 询问 Faro Inesis 分支覆盖 `ArroyoAskAboutInesis` 至 `ArroyoAskAboutInesis3` 共 7 条规则的 6 段正文与 5 格选项，检查 `RayanArroyoDefaultGreeting`、`RayanArroyoDefaultBack` 与 `InesisGreetingDefault` 上游派发及 `$player.metFaroInesis`／`!$askedAboutFaroInesis` 门控，不收录仅设标记、好感度或 `FireAll PopulateOptions` 的纯控制脚本。

Faro Inesis 对话覆盖初次与再次问候、ZGR 和 SD7S 两种引荐、工作内容问答、样本交付与联络人邀约。重复交付的 7 段随机响应按 `OR` 分别查重，仍按一格导出。`InesisZGRhubTurnIn$options` [复用样本选项旧译](../../para_tranz/temporary_scripts/rc9_inesis_zgr_option/README.md)，与 RC8 `#10005` 的 `ZGRtechPlayerHasOption$options` 共用“选择上交的样本”。只增加一条目标回执，不重复计旧键，也不列为新增待译。`InesisOfferContactStart$options` 混有旧标签 `Yes?` 和 `No.`，整格留审。原版和现行 DATA 各加载 10,627 条规则，核对 25 条目标规则的显示字段。限定菜单范围的代理测试覆盖两种引荐、四条问答路径、交付响应及邀约派发，两端 231 个事件一致。货舱状态由代理提供，邀约只验证至命中 `InesisOfferContactStart2`，未实际创建联络人。

ZGR 只导出 `ZGRtechReturnDisableOMKIcheck$text` 和 `ZGRstartPitch9aNoThreat$text`。原版与现行 DATA 的原生规则代理各验证 11 个场景：首次和再次交付入口、5 种不应显示出价对话的条件，以及发现攻势 Mk.I 与深渊佣兵两种标记的 4 种组合。前者的出价选项与 RC8 两个旧键同文同译，保留 RC9 顺序前缀 `1:`，不生成待译项。后者与普通分支首句含义不同，不套用旧译。

[gaDHO 阵列调查](../../para_tranz/temporary_scripts/rc9_dho_array/README.md)的 `gaDHOjustFoundArray5alt` 与 `gaDHOjustFoundArray5alt2` 分别显示拒绝提案后重谈和二次拒绝后的去向。两格正文与两格选项均按原文待译；前者保留直赴深渊的旧标签，重谈标签从 `first` 改为 `again`，整格交译审。拒邀后的 `gaDHOjustFoundArray3alt1` 正文也按新增待译。[拒邀后重谈](../../para_tranz/temporary_scripts/rc9_dho_followup/README.md)复用 `#13017`、`#13018`、`#13028`、`#13036`、`#13037` 的五格旧译，覆盖入口提示和选项、调查继续选项、重谈前的正文与退出选项。原生三端各加载 10,627 条规则，核对调查分流、取消拒邀标记与 `ARRAY_THEN_ELEK` 阶段；不假定两个同分条件同时成立时的结果。三个分支的坐标小字共用改源旧键 `#13033`，只计一条旧译，保留三条目标回执。

SDTU 的 4 段正文对应 Caden 对自由佣兵身份的回应、Macario 对质、中断对话与结尾效忠。另收录 `sdtuPostCadenNoTrustOptsF` 的委任选项和 Hyder、Caden 两组共 4 条 `SetTooltip`。原版与隔离层各加载 10,627 条规则，分别验证辛达强权、霸主及无委任时的派发，核对两对提示及其关联选项的显示条件。中断对话验证至命中 `sdtuPostCadenInt2`，未执行其脚本；结尾从已付款状态选择规则，未执行音乐调用。`sdtuPostCadenInterruptionOptsB` 和 `sdtuNewsEndOptionsSD` 的选项格混有旧标签，整格留审；`sdtuNewsEndHullEagle` 正文与 RC8 旧键同源，不列为新增。

[安德拉达赠书](../../para_tranz/temporary_scripts/rc9_andrada_office_book/README.md)的两种承诺共用军官应答，`andradaOfficeBook1sd$text` 复用 `#10337` 旧译，只增加目标回执。`andradaOfficeBook$script` 在 RC8 仅设标记，原文与译文相同；按改源键导出一次，待译两条 `SetTooltip`。`andradaOfficeBook1sd$script` 只待译 `AddTextSmall` 小字。保留控制命令、选项 ID、`^n^n` 和高亮色。`#10335` 正文旧译缺少 `$hisOrHer`，`#10336` 选项混有旧句和新增说谎标记，均留审。

[Hannan 拒绝入盟](../../para_tranz/temporary_scripts/rc9_reynard_join_no_options/README.md)的退出选项 `#11581`、`#11584` 分别迁至 `NoMore` 与 `NoMoreDEV`，保留 DEV 优先级 `80:`。第一步正文和 `rh_joinLeagueNoMore:Continue` 按原键改源复核，第二步普通与 DEV 分支各收录正文和小字脚本。旧译把“共至少三个殖民地”误作另有一个三级殖民地，原生 `HA_CMD` 验证 `(4,3)` 不满足条件而 `(4,3,3)` 满足。两条旧脚本与两条拆分前正文仍待核对，不计作迁移。

在 176 格基础导出中，除赠书纯控制键、Hannan 第一步两个改源键和三一速子委任三个改源键外，新增字段须无 RC8 旧键和项目重键。所有目标格均须与 RC9 原版一致；舰队支援、勘探提示、退役对话、两组 Inesis 对话、ZGR 及 SDTU 还核对不同键是否已有同源正文、选项标签或悬停文本。上述入口以规则关系静态核对（Arroyo 询问 Inesis 分支另于新 TEMP 完成原生装载、正负控可达性与新旧导出差分验证），未运行完整游戏。输出全部为 `stage: 0`、译文为空，不计入旧译迁移台账，不写入仓库词条目录，也不上传平台。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.export_rc9_new_rule_terms --stock "$Core/data/campaign/rules.csv" --layer $CheckedLayer --output $NewRuleDraft
```

`$NewRuleDraft` 须为 TEMP 下尚不存在的目录。导出文件 `data/campaign/rules.json` 是本批增量草稿，不可替换整份词条文件。

## 非规则文件隔离重建

批次工具 `para_tranz.temporary_scripts.migrate_data_batch` 从 RC9 原版文件开始，逐项与 RC8 原文、旧译、盘点台账交叉核对，只替换已定位字段的原始字符区间。CSV 用稳定 ID 和字段名定位，独立回读全部记录确认行列和实际变化数；Alexson 保留注释、分隔符和未选中节点，数组项要求原文文件完全相同且旧译不改变数组及其非译文结构；Java 要求原文文件完全相同、旧原译字面量之外的源码一致（仅允许行首和行尾的空格或 Tab 差异；含文本块或 Unicode 转义时不忽略空白），回读全部字符串字面量；TXT 只处理整文件原文相同的项。补丁保留新版文件的其他字节，不复制旧文件的人工改动。含规则、配色及交易守卫的 34 项批次测试通过。输出为隔离 `overlay/` 与逐条 `result.json`，没有写入正式 `localization/`；尚未实机遍历这一批。

### 非规则显示指引、说明和格式化参数

[非规则候选表](../../para_tranz/temporary_scripts/nonrule_followup_rc9.tsv)覆盖 64 条：合并层只试写 36 个 CSV 字段和 6 个 Alexson 值，12 个文件之外逐字节不变。此前 32 个补充显示点仍在；规则 CSV 不变化。回收穿梭机的 `uiTags` 沿用已写分类，`tags` 中的 `req_spaceport` 不动；脱离提示与既有中文高亮词配对。两条交易悬停提示的金额由 `Misc.getWithDGS(float)` 产生，使用 `%s`；相邻拆解提示仍用 `%d`。在 RC9 依赖下以 `0`、`1,234`、`1,234,567` 核对显示格式，未把这项校验计为交易实机验证。

以下命令的 `$BasePointer` 应指向保存了 `overlay/` 和 13,017 条 `verified-mapped.json` 的合并基线，`$FollowupOut` 是仓库外尚不存在的叠加目录。将输出套到该基线上，不单独用它覆盖整个数据树。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.migrate_nonrule_followup original localization $Core --base-pointer $BasePointer $FollowupOut
```

### RC9 改词的蓝图、武器和地点说明

[7 条修订](../../para_tranz/temporary_scripts/nonrule_lore_rc9.tsv)以 RC9 原文重译：霸主军事配件蓝图的历史说明、飓风和暴风的武器档案、Ilm、Horn、Athulf 和 Laicaille 的自定义描述。沿用原 ID、武器描述类别和段落字段。蓝图包仍由 `MultiBlueprintItemPlugin` 交给 `BaseSpecialItemPlugin` 显示 `desc`；固定地点的生成脚本仍设置同名 `CUSTOM` ID。校验旧原文、旧译、RC9 原文、段落分隔和数值；合并层中只改 `special_items.csv` 和 `descriptions.csv` 的 7 个字段。逆向替换恢复原始文件字节；旧层规则和其他文件不动。待集中游玩检查装备说明与地点长段落换行。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.migrate_nonrule_lore original localization $Core $MergedLayer $NewMergedLayer
```

`$MergedLayer` 指向既有完整合并目录，`$NewMergedLayer` 必须是仓库外的新目录；输出包含完整 overlay 和更新后的台账。

### 船体插件和武器显示参数

[10 条说明](../../para_tranz/temporary_scripts/nonrule_parameter_notes_rc9.tsv)根据 RC9 参数顺序重译。核对护航套件的驱逐舰和巡洋舰两档、神经接口及集成器的技能分句和瞬时切换阈值、救援穿梭舱四级人数和精英倍率、强化舱壁的回收区间、渊幕套膜的完整度与伤亡、武器位损坏的耐久与补给。随附 JRE 调用补丁后预览 Jar 中的实际说明参数方法，核对 21 个返回值；强化舱壁使用 RC9 原版 Java 源码编译。两处技能分句已由现有 API Jar 普通词条 `#007342/43` 提供中文，合包使用含这两处写入的 Jar。

裂解炮保留 `1000 | 10` 原版高亮参数，只在正文补充命中战机时可能渗透到机体的行为说明。本批只改九个船体插件说明字段和一个武器说明字段，未改游戏数值或规则。

「权衡设计」新增「时流之壳」时间流速倍率，机库名后移到第 6 槽。合包使用 API 普通词条 `#007285` 返回「机库改装」。随附 JRE 对照四种舰型的七个参数，除机库名称外均保持原值；第 8 槽仍为 `null`。完整数据层与前一批逐文件比较，仅这个船体插件正文变化。待集中游玩检查七个高亮槽和换行。

复跑与上批共用入口，在命令尾加 `--parameter-notes`。

### 日冕分流器画廊内景

`descriptions.csv#('coronal_tap', 'GALLERY')$text1`（内景标题）和 `$text2`（正文）已核销，不恢复注释行。RC9 随附 JRE 运行实际 `SpecStore` 描述装载与精确查询：同一读取器加载 RC8 表时能找到内景，加载 RC9 原版和当前合并层时都找不到内景。三者仍分别加载 `coronal_tap2/GALLERY`（外景）和 `coronal_tap/CUSTOM`（战役描述）；外景标题和正文已写入译文，内景正文虽与旧外景同文，仍不重复写入。此结论只针对两个画廊文本字段，不表示内景图片退役，也不涵盖第三方 Mod。

以空目录作为 `$EmptyMods`、仓库外目录作为 `$ProbeClasses`，用 RC9 随附 JRE 复跑；`$MergedLayer` 为当前完整数据合并目录：

```powershell
javac '-J-Dfile.encoding=UTF-8' -encoding UTF-8 --release 17 -cp "$Core/*" -d $ProbeClasses para_tranz/temporary_scripts/VerifyCoronalGallery.java
& $Rc9Java '-Dfile.encoding=UTF-8' "-Dcom.fs.starfarer.settings.paths.mods=$EmptyMods" --enable-preview -noverify -cp "$ProbeClasses;$Core/*" VerifyCoronalGallery $Old $Core "$MergedLayer/overlay"
```

### Java 排版与旧皮肤语法

`HardenedSubsystems.java`、`forlornhope/MissionDefinition.java`、`Duzahk.java` 的 9 条白名单译文已回读，三个隔离文件均用 RC9 原版 Jar 作类路径、以 `--release 17 -encoding UTF-8` 编译通过。RC9 原文逐字节未变；写入只替换对应字面量。`Hyper Station` 仍属于开发模式路径；任务中未进映射的 `The TTS Invincible` 另行对账。

`manticore_pather.skin` 中的 `hullName`、`tech`、`descriptionPrefix` 已写入。仅解析该 RC8 旧原文时，临时去掉合法 `},` 之后多出的一行 `}`；三端均须解析无警告，且基础型号 `manticore` 和皮肤 ID `manticore_luddic_path` 一致。RC9 文件的其余内容（含新增 `parts/dmod:6`）直接保留。

### 固定星系生成名称

按 [24 条旧 key 和 RC9 锚点](data_migration_fixed_system_names.tsv)，隔离试写 Askonia 13 条、Galatia 7 条、TiaTaxet 4 条。RC9 的新生涯入口 `SectorGen` 仍调用三份 `generate(SectorAPI)`。用 Javac AST 核对旧原文、旧译与 RC9 顶层调用，按实体 ID、类型或地形创建与轨道参数定位；只替换显示名称。14 条实体 ID 不变；Salus 导航浮标与外部监听站的新版固定 ID 保留；8 条无固定 ID 的地形按类型和轨道区分。同名的随机命名池与其他任务文案不随此批更改。

三份 RC9 原文和试写 Java 均用 RC9 依赖编译，逆替换 24 个字面量后逐字节复原原文。随附 JRE 的原版插件和任务选择器回归覆盖这 8 对地形及 4 个对照。Salus L4/L5 保留 ASCII 空格与原标签，证实相关任务仍选用通用地形类别。可用 `migrate_fixed_system_names` 从 RC9 原版复跑；脚本核对调用和后续轨道或注册上下文，只替换选定字面量。装入脚本的窗口包已用隔离存档冒烟；24 个名字须新建生涯才生效，未验证旧存档重命名。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.migrate_fixed_system_names $Core $FixedOut --v6-overlay $NonRuleOut/overlay
```

`$FixedOut` 在仓库和输入之外，且尚不存在。可传 `--verified-overlay` 与已验证输出逐字节比较。

### 设计类型颜色一并迁移

`settings.json` 的 `designTypeColors` 由 RC9 游戏按显示用的设计类型名称查色。根据旧原文、保持中英文双键的旧译和 RC9 原版，同步迁移 24 个中文色键；中文与英文共用 RC9 色值，原版英文键、外部 Mod 查色及其他设置均保留。旧原文的重复键只在所有副本的色值相同才接受；新版存在重复、条目增减或译名冲突时整组暂缓。中文别名排在英文之前，保留现有 ParaTranz `#key` 回读的对应关系。

已用旧 JSON loader 回读 24 个中文键，并验证已试写的 239 个 `tech/manufacturer` 单元格（舰船 178、武器 38、特殊物品 23）都能命中相应别名。RC9 原版运行时查色方法在隔离 JRE 测试中返回预期的 48 个中英文 RGBA 值。`cjkMode` 与制作组署名另属[手动设置项](../settings_json_manual_processing.md)，不计入本表。

**v6 的补充叠加层。** 新增 12 个 `descriptions.csv` 正文、5 个 `skill_data.csv` 描述、6 份 Java 的 15 个玩家显示字面量。CSV 以稳定 ID 锁定显示字段，核对 RC8 与 RC9 仅排版变化，保留 v6 已写字段和非目标字节。Java 以语法树核对状态、拒绝原因和任务简报的实际显示实参，保留 RC9 条件、舰队归属和败北条件。仅输出 8 个文件，其他继续使用 v6。全量回读通过，6 个 RC9 原版和 6 个试写 Java 均可编译；未逐项游玩。

## 规则数据隔离重建与实机抽查

选项、正文和脚本均要求同规则 ID、触发、条件、原文脚本、原文正文与原文选项一致。参照 RC9 `Rules` 的读取路径，选项逐行对比标签以外的字段，保留浮点优先级、动作 ID、行序、空行及注释。显示变量逐个核对拼写与次数，正文遇到复杂标记或未经验证的变量差异时保留原文；用 `OR` 定义的随机备选按段比较。

带脚本的正文要求命令不依赖当前正文。旧原译脚本可相同，也可只改 `AddTextSmall` 的首个带引号显示参数；后一种情况仍逐行核对其余命令。颜色参数、变量、控制标记和同行结构必须不变，遇到依赖正文的高亮、不明派发或未知命令时挂起。独立回读全部 12,083 条 CSV 记录，差异只出现在批准的字段。用 RC9 原始表达式解析器与 `AddTextSmall.execute` 回归了 74 个命令位置：实际传入文本面板的译文和行数符合预期，颜色及其他参数不变。测试用替身接收面板调用，未模拟整场任务。

最近一次新生涯实机合包包含 7,738 条规则译文、4,973 条非规则译文、35 个未映射名称与 Jar 试写。Windows 兰亭黑体 `1280×720` 窗口成功进入中文主菜单、新建 RC9 战役、保存到隔离空槽。16,141 条规则加载日志与前一合包顺序完全一致，两项已知的 `flare` 和 `module_hightech_decor` 舰体规格告警仍在。未逐条触发新增规则，命令行为由下文的 RC9 JVM 夹具验证。

### 标准模式职业开局标签及悬停

[六组旧职业开局](../../para_tranz/temporary_scripts/rule_new_game_choices_rc9.tsv)各成对迁移一个标签和一条 `SetTooltip` 字面量，共 12 个字段。RC9 新增 `!$extendedMode` 门槛，继续保留；太空佬仍需 `enableSpacerStart`，同 ID 的扩展模式分支原样保留。校验入口、选项 ID、优先级、唯一接收者和 CSV 逆差分，原舰队、星币、军官及难度分派未写。随附 JRE 对照原译 6 对实际悬停实参，断行和转义引号正常，未执行新游戏分派或扣款。复跑零写入。扩展模式新增职业留在 RC9 新增内容台账范围，本批不借旧词条覆盖。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_new_game_choices_rc9 --baseline $PreviousLayer --stock "$Core/data/campaign/rules.csv" --output $NewGameChoicesOut
```

### 幽灵残骸首次接近正文

[7 段正文](../../para_tranz/temporary_scripts/rule_body_wreck_open_rc9.tsv)只在匹配 `gsType`、残骸可打捞且尚未探索时显示。RC8、RC9 原版及合并前的相关选择用随附 JRE 各核对 7 个命中、21 个回退用例。保留探索／离开选项、优先级、`Explore` 接收者与 `sal_default` 回退；未执行探索后的状态和打捞脚本。合并至 674 文件数据层后只有这 7 个 `text` 字段变化，复跑零写入，未实机。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_body_wreck_open_rc9 --baseline $PreviousLayer --stock "$Core/data/campaign/rules.csv" --output $WreckOpenOut
```

### 独立高亮的对话正文

[31 条正文](../../para_tranz/temporary_scripts/rule_body_highlights_rc9.tsv)在 RC8 与 RC9 的整条原版规则一致。只改 `text`；原条件、高亮命令及实参、选项 ID 和顺序保持，已有选项译文须有单独回执。正文变量、段落与显式高亮边界逐条核对。反向恢复批准字段后 `rules.csv` 逐字节等于合并前，其他文件不变，复跑零写入。`cpmOfferTextBarUW2` 的旧译会让两个金额高亮并成同一色区，暂挂。

原版、合并前、合并后的 RC9 随附 JRE 各跑 62 个用例（每条两组变量），核对实际 CSV 解析、`FireBest` 正文回调、渲染器的高亮匹配和选项 ID 顺序。夹具指定选中的规则与变量值，未执行接受、拒绝、付款等后继动作；这些场景留待集中实机验收。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_body_highlights_rc9 --baseline $PreviousLayer --stock "$Core/data/campaign/rules.csv" --output $HighlightsOut
javac '-J-Dfile.encoding=UTF-8' -encoding UTF-8 --release 17 -cp "$Core/*" -d $Classes para_tranz/temporary_scripts/VerifyAddTextSmall.java para_tranz/temporary_scripts/VerifyRuleHighlightsRc9.java
& (Join-Path (Split-Path $Core) 'jre/bin/java.exe') '-Dfile.encoding=UTF-8' "-Djava.library.path=$Core/native/windows" --enable-preview -noverify -cp "$Classes;$Core/*" VerifyRuleHighlightsRc9 "$HighlightsOut/overlay" "$HighlightsOut/highlight-fixture.json"
```

### 个人悬赏的距离、时限与报酬

[10 条正文](../../para_tranz/temporary_scripts/rule_body_custom_bounty_rc9.tsv)分别来自军方和地下渠道个人悬赏。守卫核对双版整行原文、四条详情入口、七个完整有序触发桶及原有选项；只改 `text`，不动条件、悬赏产生器、金额／天数实参或奖励逻辑。两条贵族口吻分支仅作同触发器对照，没有移植文本。规则文件反向差分只涉及批准字段；其余 673 个文件逐字节一致，复跑零写入。

原版和合并前后各通过 36 条随附 JRE 轨迹：12 个分支各取三个距离与报酬样例（含距离、时限同值），通过实际候选选择、`FireBest` 和渲染器确认正文与高亮一致。此回归未玩完任务、验收奖励或测试外部 Mod。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_body_custom_bounty_rc9 --baseline $HighlightsOut --stock "$Core/data/campaign/rules.csv" --output $CustomBountyOut
javac '-J-Dfile.encoding=UTF-8' -encoding UTF-8 --release 17 -cp "$Core/*" -d $Classes para_tranz/temporary_scripts/VerifyAddTextSmall.java para_tranz/temporary_scripts/VerifyRuleHighlightsRc9.java para_tranz/temporary_scripts/VerifyCbBounty.java
& (Join-Path (Split-Path $Core) 'jre/bin/java.exe') '-Dfile.encoding=UTF-8' "-Djava.library.path=$Core/native/windows" --enable-preview -noverify -cp "$Classes;$Core/*" VerifyCbBounty "$CustomBountyOut/overlay" "$(Resolve-Path 'para_tranz/temporary_scripts/rule_body_custom_bounty_rc9.json')"
```

### 静态 FireBest 调用链

61 条新增正文经 RC9 原版规则图核对。仅接受派发到字面量触发器的 `FireBest`；按 RC9 实际触发器分组检查所有候选行的条件与脚本，不预判哪个分支胜出。目标行只允许简单内存判断，脚本须独立于当前正文；多层派发继续沿图核对，遇到反射、未知命令、循环、未列出的触发器或高亮操作就挂起。此结论限于未加载外部 Mod 的 RC9 原版规则。

隔离 JVM 用 RC9 原版解析器、条件匹配与派发实现验证正反分支和嵌套派发：更换正文后，派发选中的分支和后继段落相同。另实测 `FireAll` 内建拦截器：`local` 与 `entity` 内存分离时，即使此次目标不为 `PopulateOptions`，仍可能读到 `local` 中旧值并走拦截器。故不凭 `FireAll` 的字面量目标放行；带反射和正文清理的原版拦截规则仍须联审。

### 结束对话与小段附加文字

新增 94 条正文和其中 7 条的脚本显示字段。43 条正文的旧译脚本只改 `AddTextSmall` 的首个显示参数，44 条正文的原译脚本一致且使用 `EndConversation DO_NOT_FIRE`，另外 7 条同时满足两项。对 `EndConversation` 只放行字面量参数 `DO_NOT_FIRE`。RC9 随附 JRE 回归确认该分支正常结束对话并保留已添加的正文，但不执行 `reinit`、`FireBest` 或 `FireAll`；三个对照用例分别确认相关派发路径确实可运行。无参数、`NO_CONTINUE` 和变量参数仍挂起。这批没有修改任何选项优先级或 ID。

### 切换对话对象

53 条规则的 53 个正文和 2 个 `AddTextSmall` 显示参数已试写。`BeginConversation` 只放行字面量人物 ID 和至多两个布尔参数；变量人物、`POST:` 查找和其他参数继续挂起。RC9 原版 `FireBest`、命令解析器、对话插件和舰队委托的隔离回归覆盖本批实际出现的 21 个命令形式及 5 个对照用例。人物查找、内存更新、肖像参数和派发轨迹在两种正文下均相同。与已实机冒烟的规则批次逐字段对比，仅增加这 55 个改动字段，其他字节相同；这次未做实机对话遍历。

### 随机正文备选

RC9 按 `\nOR\n` 把正文构造成随机文本池。要求两版同原文，旧译保留分隔符、备选数量、顺序及每段的变量和控制标记，再写入对应译文字段。累计 **43 条规则正文，共 119 个备选**；两份完整规则 CSV 通过 RC9 原版流解码、预处理和 CSV 解析，119 个备选的实际内容与分段顺序均与台账一致。其余未解决的变量差异留在对应备选待确认，不用相邻备选的翻译补位。

### 舰队通讯与联络人问候

`data/campaign/rules.csv` 中 `convOptionLeave$options` 和 `convOptionLeavePolite$options` 在两版有相同规则 ID、
触发条件、脚本和英文标签。用各自的 RC8 译文替换 `Cut the comm link` 的显示标签，保留优先级 `100`、
动作 ID `cutCommLink` / `cutCommLinkPolite`、行顺序及其他字段；复读全部 12,083 条 CSV 记录确认只有这两处变化。
Windows 兰亭黑体 `1280×720` 窗口下复测霸主巡逻队：打开通讯后显示「切断通讯链接」，点击仍回到舰队交互菜单，
快捷键提示仍显示 `Esc`。未单独触发礼貌分支，也未把 API Jar 的同文加载点当作规则项的迁移证据。

这两条是仍在使用的数据词条。[Jar 审计](jar_v3_baseline_audit.md)单独记录旧战役协议的停用证据。
待核对规则按脚本用途分批处理：脚本不依赖正文的条目先迁移；高亮、条件分支和改写脚本按命令联审，再用已有 UI 路径或测试 Mod 做行为回归。

同批流程还覆盖 [31 条问候正文](../../para_tranz/temporary_scripts/rule_body_greetings_rc9.tsv)：16 条舰队通讯、15 条联络人问候。四个有序桶共 788 条控制规则，保留选择条件、首次回访标志、人物肖像、拦截和菜单派发；三个既有脚本显示译文须与台账和固定原／译字面量相符。随附 JRE 用原版规则解析和派发对照 31 次正文回调、58 个随机备选；完整隔离层只写批准的 `text` 字段。没有进行游戏内通讯验收。

[6 条后续问候](../../para_tranz/temporary_scripts/rule_body_greeting_followup_rc9.tsv)覆盖五类默认联络人和中立无人舰，按 RC9 原文修整称谓和改词。最新隔离层的随附 JRE 对照 6 个正文回调、10 个随机备选及四桶 788 条规则，未改回访标志、肖像和后继菜单。另有 [3 条状态问候](../../para_tranz/temporary_scripts/rule_body_greeting_state_rc9.tsv)：臭名声望特例、优势敌对海盗和遇险不友善舰队。随附 JRE 对照完整 185 条候选桶、3 个命中与 5 个未命中或近邻场景、9 个正文备选，确认拒接标志、第二次通讯、清除任务状态与离场指令的轨迹保持。两个批次仅写 9 个 `text` 字段，另 673 个文件字节不变。辛达中立舰队及其余未通过审查的联络人问候仍待核。

[两条通用拒接正文](../../para_tranz/temporary_scripts/rule_body_comm_refusal_rc9.py)分别对应临时拒接和持续拒接。守卫核对 PickGreeting 候选与调用者、RC9 的 `score:10000`、两种拒接标记和断线后继；继续使用已审核的断线选项。实际 RC9 合并器逐字段对照 10,627 个规则 ID，只改批准的两个 `text` 字段，其余 673 个文件逐字节一致；这批没有执行派发脚本，仍待实机验收。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_body_greetings_rc9 --baseline $CopyEditsOut --stock "$Core/data/campaign/rules.csv" --output $GreetingsOut
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_body_greeting_followup_rc9 --baseline $CheckedLayer --stock "$Core/data/campaign/rules.csv" --output $GreetingFollowupOut --probe-fixture
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_body_greeting_state_rc9 --baseline $GreetingFollowupOut --stock "$Core/data/campaign/rules.csv" --output $GreetingStateOut --probe-fixture
# $Core 需来自含随附 JRE 的完整 Windows RC9 游戏目录
.\para_tranz\temporary_scripts\rule_body_greeting_state_rc9_native.ps1 -Batch followup -Core $Core -Baseline $CheckedLayer -Layer $GreetingFollowupOut -Logs $FollowupProbeLogs
.\para_tranz\temporary_scripts\rule_body_greeting_state_rc9_native.ps1 -Batch state -Core $Core -Baseline $GreetingFollowupOut -Layer $GreetingStateOut -Logs $StateProbeLogs
```

### 舰队、人物及其他独立命令正文

[102 条正文](data_migration_rule_body_families.tsv)仅改 `text`，包括 45 条舰队状态、30 条人物显隐或肖像、16 条历史学家延时标记、
6 条恢复音乐及 5 条变量自增。96 条直接走经验证的命令，6 条通过静态 `FireBest` 逐分支验证。只放行核对过的命令和参数语法；
通用 `FireAll`、正文高亮及反射仍保留挂起。增量与上一版本逐字节比较只改 102 个字段，另有 27 条变量差异和 1 条控制标记继续挂起。
随附 JRE 执行实际 CSV 解析、命令与派发，覆盖 155 个规则／命令证据点（51 种命令形式）及 10 个对照用例；两种正文下的命令
副作用一致。尚未在战役中逐条触发。复跑时 `$PreviousRulesOverlay` 指向这 102 条写入之前的 7,738 条规则试写 overlay。

### 历史学家其余正文

[13 条历史学家正文](../../para_tranz/temporary_scripts/rule_body_historian_rc9.json)接续上面的 16 条。按 RC9 原文恢复 14 处代词变量，迁入一处原版英文拼写修订对应的旧译。守卫对照两版原文与旧译，核对 RC9 全部 29 条的顺序、选项与延时写入脚本；`HistorianBackstoryBlurb19` 的两个新版剧情门槛保持原样。

随附 JRE 对照 26 个带两种人物代词的场景和 4 个剧情阻止对照：合格正文首次命中、延时标记仅写一次，已读和受剧情阻止的正文不再出现。实际重建合并器核对 10,627 个规则 ID，只改 13 个 `text` 字段，其他 673 个文件保持字节相同。待集中游玩。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_body_historian_rc9 --baseline $CheckedLayer --stock "$Core/data/campaign/rules.csv" --output $NewLayer --structured-jars $RebuiltJars
```

### 人物称谓变量的大小写

[33 条正文](data_migration_rule_person_token_case.tsv)只恢复 RC9 原文中 51 处人物称谓变量的大小写。
变量按每个 `OR` 备选独立核对；仅在原文中的拼写唯一、译文的变量数相符，且整段重新通过正文及脚本守卫时写入。
不猜测原文同段混用两种拼写的变量，也不补缺失的变量。未知脚本、正文高亮或递归派发仍须单审。
相较 7,840 条规则的上一批，仅这 33 个 `text` 字段有变化。随附 JRE 使用原版 CSV 与称谓解析器，
对 60 个备选执行 480 次隔离重放，验证两种正文的命令副作用一致，称谓和句首大小写符合预期；未做战役实机遍历。

### 三条原版 `FireAll` 路径

对本版 RC9 的 18 个明确规则 ID 放行正文：Mazalot 的 Jethro 对话 16 条、Kazeron 提交 AI 核心 1 条、Kanta's Den 拾荒舰队扫描 1 条。只修改 `text`，保留入口、条件、脚本和选项。批次仅接受原版 RC9 的派发表布局，并检查完整目标桶和 Kanta 原版拦截规则；其余调用仍不进入通用递归白名单。

随附 JRE 对原版选项和试写后的选项各跑 159 组原文／译文对照，覆盖 22 个末端选项 ID。对照用例显示，内存分离可能让 Kanta 拦截器读取 `local` 的旧值；移除拾荒舰队设置 `$menuState` 的命令同样会使正文被拦截清空。测试覆盖实际解析、派发和文本替换边界，没有进入战役画面。

### 交易正文与货物追加提示

RC9 原版按 18 个规则 ID 白名单放行正文：10 条固定货物或星币，3 条特殊物品，5 条固定 ID 搭配受控的作用域变量或数值。守卫绑定原版触发器、条件和完整脚本，核对选项布局；特殊物品另核对原版名称和插件，Kanta 穿梭机入口另核对其目标桶的两个原版叶节点。不把整个交易命令族加入通用正文白名单。相对 7,891 条的 v12 规则批次，只有指定 18 个 `text` 字段变化，规则 CSV 的其他字节完全一致。

随附 JRE 走实际规则和命令派发，33 对英文／中文轨迹中的交易结果、内存、追加提示和高亮保持一致，覆盖余额下限。对照确认正文联动高亮会被检测；直接定位正文的 `SetTextHighlights`、动态货物 ID、插件或穿梭机派发结构漂移均不放行。上述为隔离运行，未做实机交易验收。

#### AI 核心交付对话

[13 条正文](../../para_tranz/temporary_scripts/rule_body_ai_core_witness_rc9.json)覆盖 6 个交付前答复和 7 个成交反馈。冻结 22 个原版规则、三类动作及后继；保留 `dont_take_ai_cores` 门槛、Kazeron 既有答复、旧标签和两条 RC9 新增的卢德左径原文。称谓变量逐槽核对，辛达强权的两个 `OR` 备选均能由原版规则显示。RC9 UTF-8 合并器逐字段回读全部 10,627 个规则 ID，仅改 13 个 `text`，另 673 个文件字节一致。随附 JRE 规则夹具覆盖 9 个势力／市场和 5 个入口门槛；未打开货舱或执行真实结算。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_body_ai_core_rc9 --baseline $CheckedLayer --stock "$Core/data/campaign/rules.csv" --structured-jars $Structured --output $AiCoreOut
```

可额外传 `--native-fixtures "$AiCoreOut/native-fixtures"`，为 [RC9 原生派发夹具](../../para_tranz/temporary_scripts/VerifyAiCoreBodiesRc9.java)导出原版、基底及试写三个规则子表。

#### Tseen Ke 的 Daud 话题

[11 段正文和 1 个选项](../../para_tranz/temporary_scripts/rule_tseen_ke_daud_witness_rc9.json)沿用同源旧译。入口只改标签，保留 RC9 生效的 `$player.metDaud` 门槛和未认识 Rao 时的选项移除逻辑；同族七个已有回执保持原样。`TseenKeAskDaudOpE2` 有接收规则，但原版 CSV 未找到发布者或脚本转接，保留待查。RC9 UTF-8 合并器逐字段回读全部 10,627 个规则 ID，只改批准的 12 个字段，另 673 个文件字节一致。原版、基底、试写层各用随附 JRE 对照 15 个入口和意见分支，规则选择、选项增删、内存标记轨迹一致；未启动游戏。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_tseen_ke_daud_rc9 --baseline $AiCoreOut --stock "$Core/data/campaign/rules.csv" --structured-jars $Structured --output $TseenKeOut
```

### Bornanew 冒充买家方案

[14 段正文](../../para_tranz/temporary_scripts/rule_bornanew_buyer_witness_rc9.json)沿用同源旧译，覆盖首次讨论、余额回应、Arroyo 四条回应、分期与回到话题。只改 `text`，保留 500,000 星币门槛、分期资格、选项启用、提示高亮、品性计数与返回目标；联盟选项 `BFFImmBornBuyerOptHubD$options` 仍待核。随附 JRE 在原版、13,924 回执基底和新层各执行 11 个派发场景，均由实际发布的选项到达 14 段正文，控制轨迹相同。全表回读 10,627 个规则，其余 673 个数据文件逐字节不变；未执行购买或实机测试。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_bornanew_buyer_rc9 --baseline $TseenKeOut --stock "$Core/data/campaign/rules.csv" --structured-jars $Structured --output $BuyerOut
```

### LKEvirens 会面与突袭对话

[42 项清单](../../para_tranz/temporary_scripts/rule_lkevirens_rc9.tsv)中试写 31 条正文、3 个 `AddTextSmall` 显示参数和 1 个选项，另 7 项保留原处置。RC9 随附 JRE 在原版、基线和候选层各执行 78 次规则派发，基线与候选的 1,024 个控制事件一致；选项由规则实际生成，界面捕获使用面板代理，不等同于窗口实机渲染。三端逐条对照 502 条加载期变量提示，执行期警告和异常拒绝，并以注入告警验证门禁。全表原生回读 10,627 条规则，只有指定 35 个字段变化，其他 673 个数据文件逐字节不变。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_lkevirens_rc9 --baseline $GreetingOut --audit-file "$GreetingAudit/mapped-dispositions.json" --inventory "$Inventory/data-audit.json" --stock "$Core/data/campaign/rules.csv" --structured-jars $Structured --output $LkeOut
```

### Imoinu Kato 在 Umbra 的对话

[8 条同源正文](../../para_tranz/temporary_scripts/rule_imoinu_kato_rc9.tsv)只写 `text`。原版、输入层及试写层各用随附 JRE 派发 5 个场景，160 个控制事件一致，覆盖 Cavin 两种追问、Volturn 两种乘客分支、通行提议后选项撤回及 `$notHelpful` 达阈值后的转接和清零。全表回读 10,627 个规则，其余 673 个数据文件逐字节不变。[另 8 条暂挂](data_migration_rc9_imoinu_holds.tsv)，包括原文已改的 Volturn 入口及未证实前置动作可达的 Gargoyle 后继。


[两条再次问候](../../para_tranz/temporary_scripts/rule_imoinu_greetings_rc9.tsv)从 RC8 旧规则迁入 RC9 同源正文。原版、基线和候选分别从 `OpenCDE` 实际派发，`PopulateOptions` 返回并执行真实匹配结果；覆盖普通与支援后的首次和再次问候、竞争分支及退出对照。三端各 9 组控制轨迹一致，原版与基线显示一致，候选仅两条正文变化；10,627 条规则原生回读通过。装载期 502 条既有变量提示在三端多重集一致，执行期警告和异常均拒绝。另九个缺锚旧键保留原处置，含三项旧捐赠或退出字段，未在此核销。

以当前完整数据层为 `$GreetingBase`，正式四 Jar 目录为 `$Structured`，输出 `$GreetingOut` 为全新 TEMP 目录：

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_imoinu_greetings_rc9 --baseline $GreetingBase --stock "$Core/data/campaign/rules.csv" --structured-jars $Structured --output $GreetingOut
```

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_imoinu_kato_rc9 --baseline $BuyerOut --stock "$Core/data/campaign/rules.csv" --structured-jars $Structured --output $ImoinuOut
```

### Sentinel 上 Skiron 的问答与质询

[28 条同源正文](../../para_tranz/temporary_scripts/rule_sentinel_skiron_rc9.tsv)只写规则的 `text`，保留条件、脚本、选项和派发顺序。原版、输入层、试写层各使用随附 JRE 派发 7 个场景，378 个控制事件一致。覆盖无信任、已有信任、霸主委任、模糊与具体危险提示，以及 199／200 船员门槛；全表回读 10,627 条规则，其他 673 个数据文件逐字节不变。[另有 14 项待查](../../para_tranz/temporary_scripts/rule_sentinel_skiron_rc9_holds.tsv)，包括船坞、首次交互的实体变量和高亮，以及接收物资与人事动作。既有 Imoinu 回执完整保留。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_sentinel_skiron_rc9 --baseline $ImoinuOut --stock "$Core/data/campaign/rules.csv" --structured-jars $Structured --output $SentinelOut
```

### Adonya 与 Scylla 的对话

[10 条同源正文](../../para_tranz/temporary_scripts/rule_adonya_scylla_rc9.tsv)覆盖打听 Scylla、解释身份、报告发现、三种回应和后续线索。只写 `text`；30 条相关规则、15 条既有回执及五个有序触发桶的条件、选项与优先级保持不变。原版、输入层、试写层各通过三个随附 JRE 派发场景，156 个控制事件一致。全表回读 10,627 条规则，其他 673 个数据文件逐字节不变。[另有 7 项待查](../../para_tranz/temporary_scripts/rule_adonya_scylla_rc9_holds.tsv)，含入场肖像、离场动作，以及旧译有不成对花括号的正文和配套 `Highlight`。未启动完整战役。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_adonya_scylla_rc9 --baseline $SentinelOut --stock "$Core/data/campaign/rules.csv" --structured-jars $Structured --output $AdonyaOut
```

### Kanta's Den 的 DEV 子菜单

[6 条旧译迁位](../../para_tranz/temporary_scripts/rule_kantas_den_dev_rc9.json)：四个调试选项迁到 `DEVkantasDenOptsD/E/F/G`，保留 RC9 的选项 ID 和顺序；头盔区分与唬骗计数逐次加一按新版含义翻译。获得与失去保护的两条提示迁到 `DEVkantasDenSelGb/G`，只修改 `AddTextSmall` 的引号内文本，不恢复旧版刷新动作。

随附 JRE 全表回读 10,627 条规则，仅六个目标字段变化，其他 673 个数据文件逐字节不变。原版、输入层、试写层的 100 个控制事件一致，覆盖 DEV／地点／菜单状态门槛、子菜单发布、D/E/F/G 分派、E 的计数分支及保护变量的写入和删除。颜色键保留 `good`、`bad`；未启动战役或检查实际渲染。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_kantas_den_dev_rc9 --baseline $AdonyaOut --stock "$Core/data/campaign/rules.csv" --structured-jars $Structured --output $KantaDevOut
```

### Hesperus 神殿的年轻骑士对话

[10 条同源正文](../../para_tranz/temporary_scripts/rule_hesperus_initiate_rc9.tsv)覆盖接管对话、信仰回应、Cotton 的线索和结束交谈，只写 `text`。随附 JRE 在原版、Kanta DEV 输出层和试写层各重放 10 个场景，每层 291 个控制事件一致，覆盖互斥分支、态度分数、激进化、人物交还和菜单恢复。原生整表回读 10,627 条规则，其他 673 个数据文件及既有回执不变。神殿收束的访问状态和经验结算由下述独立回放覆盖。未启动战役；图鉴持久化与 UI 为夹具接点。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_hesperus_initiate_rc9 --baseline $KantaDevOut --stock "$Core/data/campaign/rules.csv" --structured-jars $Structured --output $HesperusOut
```

### Rao 对 Dolos 的问答

[7 个失锚选项](../../para_tranz/temporary_scripts/rule_rao_dolos_rc9.json)迁到 RC9 的首层 A–F 发布者及 E 的后继「继续」。保留 RC9 选择 ID、顺序和派发脚本；第二层的重复英文不作为首层旧键的目标。随附 JRE 整表回读 10,627 条规则，仅七个 `options` 字段变化，其他 673 个数据文件及已有回执保持原样。三层共用的 74 个原生控制事件覆盖四个入口条件、两种霸主称谓、首层发布顺序和 E 的真实继续链。A/B/C/D/F 只核对选择目标，未执行其任务或声望动作；A、E、E2、F 的四段原文已改写，保留在同一见证的人审清单。未启动战役或渲染菜单。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_rao_dolos_rc9 --baseline $HesperusOut --stock "$Core/data/campaign/rules.csv" --structured-jars $Structured --output $RaoDolosOut
```

### Hesperus 神殿收束

只写 `lppHesperusShrineWrapUp$text`，[冻结神殿访问与奖励派发](../../para_tranz/temporary_scripts/rule_hesperus_wrapup_rc9.tsv)。随附 JRE 在原版、Rao／Dolos 输出层和试写层各重放四次点击，50 项控制事件一致。真实规则和任务回调确认首站 12,000 XP、第六站 22,000 XP，无任务和重复点击均不发奖；第六站进入 `RETURN_TO_GILEAD`。访问标记、贿赂／等待变量的清理和 `shrineDoLeave` 发布不变。全表回读 10,627 条规则，仅一个正文变化。未点击离场、运行完整战役或生成实际存档；XP、情报及界面收件端为夹具。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_hesperus_wrapup_rc9 --baseline $RaoDolosOut --stock "$Core/data/campaign/rules.csv" --structured-jars $Structured --output $HesperusWrapOut
```

### Umbra 特工撤离菜单

[四个旧岗位的选项与脚本](../../para_tranz/temporary_scripts/rule_sdtu_umbra_rc9.json)两两同文同译。旧选项拆到 `sdtuUmbraVIPoptA$options`、`sdtuUmbraVIPoptB$options`，故事日志参数写入 `sdtuUmbraVIPoptB$script`。保留原选项 ID 与 RC9 的 `FireBest SDTUUmbraVIPwarnCheck`，不沿用旧汉化中省略警告派发的脚本。管理员的两个旧键登记三个写入目标，其他六个旧键按参照目标核销。

完整层只改这三格，随附 JRE 回读 10,627 条规则。RC9 原版、基底和试写层对照 18 个原生场景，185 项控制事件保持一致，覆盖任务门槛、岗位、两条警告分支及故事选项发布。任务入口使用夹具，尚未点击选项、扣故事点、实际写日志或渲染。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_sdtu_umbra_rc9 --baseline $HesperusWrapOut --stock "$Core/data/campaign/rules.csv" --structured-jars $Structured --output $SdtuUmbraOut
```

### Volturn 神殿首次会见 Standfast

[21 条同源正文](../../para_tranz/temporary_scripts/rule_volturn_curate_rc9.tsv)只改 `text`。原版、基底和试写层用原生规则派发对照普通访问与辛达强权访问，共 27 次点击、415 项相同控制事件；逐条核对实际命中和正文回调。保留声望服务收到的 `SUSPICIOUS / -10` 请求、状态门槛和菜单流，未验证存档中的声望结算。完整合并器回读 10,627 个规则，另 673 个覆盖文件不变。[开场角色切换、额外声望转接、贿赂和离场收束](data_migration_rc9_volturn_holds.tsv)未纳入本批。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_volturn_curate_rc9 --baseline $SdtuUmbraOut --stock "$Core/data/campaign/rules.csv" --structured-jars $Structured --output $VolturnCurateOut
```

#### Volturn 神殿入口两键选项（#1736/#1737）

`rules.csv#lppVolturnShrineOption$options`（#1736）与 `rules.csv#lppVolturnShrineOptionAgain$options`（#1737）保留 RC9 优先级 `21` 与动作 ID `lpp_volturnVisitStart`，仅将标签替换为「乘坐穿梭机前去拜访卢德圣地」（见 [候选见证](../../para_tranz/temporary_scripts/rc9_volturn_options/rows.json)）；`rules.csv#lppVolturnShrineOptionPostLPP$options`（#1738）保持 `pending`，不登记 `RELOCATED`、核销或第三回执。仓库守卫 `verify_volturn_shrine_options` 与既有 Elek `#13089`、ZGR `#10036` 守卫共驻对账入口，并保留 `2,039` 条首遍写入与 `16,324` 条既有回执。

随附 JRE 在原版、基底与候选三端通过 [原生派发探针](../../para_tranz/temporary_scripts/rc9_volturn_options/VerifyLppVolturnShrineRc9.java) 校验 8 组入场分流与 7 组首访／重访／Askonia 对峙后重访场景（共 `540` 项控制事件与 `56` 个显示捕获；三端加载期 `502` 条单用变量 `WARN` 一致），并经 `VerifyRc9DisplayBodyReadback` 原生全表回读 `10,627` 条规则（`stock→baseline` 11,236 格、`baseline→candidate` 2 格、`stock→candidate` 11,238 格）；674 个覆盖文件仅 `rules.csv` 改动，尚未实机。

```powershell
.\para_tranz\temporary_scripts\rc9_volturn_options\replay.ps1 -Out $VolturnOptionsOut -BaselineLayer $ElekLayer -BaselineAudit $ElekAudit
```

### Arroyo 询问 ZGR 的续谈菜单

[一个 RC8 旧选项字段](../../para_tranz/temporary_scripts/rule_arroyo_zgr_options_rc9.json)拆到 `ArroyoAskAboutZGR4found$options` 与 `ArroyoAskAboutZGR4noOMKI$options`。两个分支各保留三条选项的 ID 和顺序，两个回执齐全后才登记旧键。佣兵消息分支自身的菜单和三个已译正文保持原样。

10,627 条规则的原生回读仅两格变化。原版、基底、试写层的 358 项控制事件一致，覆盖发布「继续」、状态分流、记忆写入及后继选项。原版 matcher 会用发布值 `5b` 命中 CSV 的 `5b-a` 条件，原样保留；`5a`、`5b` 仅核对匹配，`5c` 实际推进到下一组菜单。未实机。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_arroyo_zgr_options_rc9 --baseline $VolturnCurateOut --stock "$Core/data/campaign/rules.csv" --structured-jars $Structured --output $ArroyoZgrOptionsOut
```

### Bornanew 逮捕对话

14 条正文接在 7,909 条的 v13 批次之后，只改指定的 `text` 字段。放行范围限定于原版 `DialogOptionSelected` 派发链和九个选项 ID。守卫保留规则顺序、条件、脚本、选项及所有选项生产者，不把通用 `FireBest DialogOptionSelected` 加入白名单。

RC9 随附 JRE 使用完整 6,546 条原版规则桶，分别在原版、v13、v14 重放 84 组正常场景及 3 组分流压力场景。对照覆盖受伤分流、同分双赢家、贷款 `CallEvent` 在选项条件前求值、无 `$option` 的 `GAFCSiyavongStonewall1*` 抢占，以及 `$entity.option` 作用域反例。选项 ID、赢家和事件轨迹不变；待集中游玩验收逮捕对话。

### 学院对话正文

[33 条学院正文](../../para_tranz/temporary_scripts/rule_body_academy_rc9.tsv)只写单段、无变量的 `text`：主线 21 条、Coureuse 8 条、Elek 3 条、Gargoyle／Arroyo 1 条。原版选项生产者、根条件、写入 `local.$option`、静态 `FireBest` 派发和后继段均保留。冻结完整 6,546 条有序触发器桶的条件与分支约束；后继必须保持原来的无脚本显示形状。

随附 JRE 以实际匹配器、贷款对象和内存验证 132 对正常路径及 3 对反例，包含同桶贷款条件提前求值、Siyavong 抢占与错误内存作用域。接入 13,261 条完整层后，`rules.csv` 与通过该验证的版本逐字节一致。只增加 33 个正文，既有规则选项、权衡设计说明及其他文件均不改变。含变量、声望变更或缺少发布者的相邻规则不放行；实机待集中验收。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_body_academy --baseline $ParameterLayer --baseline-count 13261 --stock "$Core/data/campaign/rules.csv" --output $AcademyOut
```

### 单步选项转接正文

[50 条白名单](../../para_tranz/temporary_scripts/rule_body_firebest50_rc9.tsv)仅写原版 `DialogOptionSelected` 的单段正文。入口只改写当前对话的选项内存并触发一次 `FireBest`；[有序路由证据](../../para_tranz/temporary_scripts/rule_body_firebest50_routes_rc9.json)固定 37 个选项发布者、50 个入口、26 个目标选项及 33 个无脚本后继。保留 2 个脚本入口和完整 6,546 条触发器桶；变量只接受本批已核对的原版称谓写法。复杂脚本、高亮与多段正文继续单审。

实际 RC9 匹配器隔离对照通过 100 对常规输入和 1 对 Siyavong 抢占压力输入，保留赢家、分流及选项；测试观察正文变量替换边界，不计实机游玩。合并产物的 674 个文件仅 `rules.csv` 变化；逆还原 50 个 `text` 字段后原版合并层字节一致，选项、条件和脚本不改。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_body_firebest50 --baseline $SameSourceOut --stock "$Core/data/campaign/rules.csv" --output $FireBestOut
```

### 退出通讯与单步对话选项

[12 个选项字段](../../para_tranz/temporary_scripts/rule_options_exit_dialogue_rc9.tsv)含 13 个显示标签。守卫保留原选项 ID、顺序、`$playerName`、引号、优先级及[接收规则](../../para_tranz/temporary_scripts/rule_options_exit_dialogue_rc9.json)。区分普通通讯退出、联络人的二次派发、酒吧「继续」与后继「离开」、以及学院的双选项。Tartessus 线索的接受／拒绝仍保留原文，待复制存档核对。

在 RC9 原版、13,365 条基线及 13,377 条合并层上，用随附 JRE 的原版规则解析器回读 13 个标签，并在完整选项桶匹配 11 个后继（含有／无联络人任务中心）；未执行后继脚本，也未做实机游玩。674 个覆盖文件仅 `rules.csv` 改动，只变化这 12 个 `options` 字段，重放不重复写入。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_options_exit_dialogue --baseline $FireBestOut --stock "$Core/data/campaign/rules.csv" --output $ExitDialogueOut
```

### 共享入口的分支正文

[23 条字面正文](../../para_tranz/temporary_scripts/rule_body_firebest_shared23_rc9.tsv)按[八个完整入口桶](../../para_tranz/temporary_scripts/rule_body_firebest_shared23_routes_rc9.json)迁移。一个选项的所有竞争分支保持原条件、分数和顺序，每条只把本地 `$option` 转接给唯一无脚本后继。固定 6 个直接发布路径、8 个脚本转接和原版的贷款前置、无选项拦截条件，不为其他 `FireBest` 或 `FireAll` 放宽守卫。

原版、13,377 条基线和 13,400 条合并层均使用游戏随附 JRE 对照：23 个分支逐个命中，每层 46 对正文用例，加两对首次及嵌套的 Siyavong 抢占用例；内存、选项和非正文轨迹不变。674 个覆盖文件仅 `rules.csv` 的 23 个正文变化，保留上一批 12 个选项；逆向还原正文即可恢复基线文件字节。实机仍待验收。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_body_firebest_shared23 --baseline $ExitDialogueOut --stock "$Core/data/campaign/rules.csv" --output $SharedBodyOut
```

### 多级转接的规则正文

[9 个同源正文](../../para_tranz/temporary_scripts/rule_body_firebest_chain_rc9.tsv)覆盖 Usulmus 安保简报、Virens 谈及 Sedge、Neriene 对话和卢德祭司回应。按[固定路由](../../para_tranz/temporary_scripts/rule_body_firebest_chain_routes_rc9.json)核对 7 个入口组及完整后继，保留 11 个已迁后继正文、选项及卢德态度后置变化。对原版、上批及本批分别用真实 RC9 规则匹配器对照 86 对输入，包括全部目标分支、外层与嵌套拦截，均通过；尚未实机游玩。完整 674 文件层只改 `rules.csv` 的 9 个 `text` 字段，可逐字段逆转。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_body_firebest_chain_rc9 --baseline $SharedBodyOut --stock "$Core/data/campaign/rules.csv" --output $ChainBodyOut
```

[Hesperus 与 Elek 的 4 个同源正文](../../para_tranz/temporary_scripts/rule_body_firebest_story_rc9.tsv)按[固定入口和后继](../../para_tranz/temporary_scripts/rule_body_firebest_story_routes_rc9.json)补入。只改风险、罪责以及 Elek 两路问询的正文；同桶的贿赂动作、任务阶段条件和选项作用域保持。原版、上批、本批各用 RC9 随附 JRE 对照 20 对输入，覆盖常规、错误阶段和先查阵列分支；没有执行贿赂，也没有启动游戏验证。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_body_firebest_story_rc9 --baseline $ChainBodyOut --stock "$Core/data/campaign/rules.csv" --output $StoryBodyOut
```

### 锁定市场入口的 FireAll 正文

[Mazalot 和 Asharu 的 8 个旧正文](../../para_tranz/temporary_scripts/rule_body_fireall_market_rc9.tsv)按原版[完整派发桶](../../para_tranz/temporary_scripts/rule_body_fireall_market_routes_rc9.json)及[市场入口图](../../para_tranz/temporary_scripts/rule_body_fireall_market_graph_rc9.json)写入。只放行 Virens 及 Asharu 酒馆已核对的字面正文。53 个选项门槛、两个目标桶的 16 条选项规则及 Kanta 拦截器保持原样；Virens 两条带连字符的竞争分支只作对照，不写入。附带 JRE 通过 72 对正常场景及 2 对 Kanta 重入场景，核对 15 个选项 ID；上游 Hesperus／Elek 的 20 对定向回归仍通过。完整 674 文件层只变 `rules.csv` 的 8 个 `text` 字段，逆替换后恢复基底字节。未实机游玩。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_body_fireall_market_rc9 --baseline $StoryBodyOut --stock "$Core/data/campaign/rules.csv" --output $MarketBodyOut
```

### 势力关系正文

[74 条白名单](../../para_tranz/temporary_scripts/rule_relationship_body_rc9.tsv)覆盖情报界面的八个势力。原版 `SelectedFactionInfo` 以该势力内存触发 `FireBest RelationshipLevelDesc`，命中规则先显示主段落，再以字面量 `FireAll RelLevelMoreDescription` 追加说明。合并前核对完整的 94 条主规则、16 条无脚本和选项的追加规则，以及唯一的 Kanta 拦截规则。该界面的 `FireAll` 在 `local` 写入目标触发器，Kanta 的首条件只接受 `PopulateOptions`，因此不会触发其脚本。这里不放宽其他 `FireAll` 路径。

只移植 RC8 和 RC9 同原文的正文，条件、脚本、选项、变量及字段换行不变。两条原文变化的辛达强权正文和 9 条 RC9 新增的 Achilles 正文不纳入本批。以含状态选项的 13,160 条完整合并层试写，仅变更 74 个 `text` 字段；其余 CSV 字节及其他覆盖文件不变，合并台账为 13,234 条。采用原版命令静态核对与完整 CSV 差分，未新增运行时探针。

从仓库根目录运行，`$MergedDataLayer` 指向包含 `overlay/` 与 `verified-mapped.json` 的 13,160 条合并层，`$RelationshipOut` 为尚不存在的 TEMP 目录。输出为完整合并层，另含本批增量 `result.json` 和字段字面量差分 `changes.json`：

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_relationship_body_batch --baseline $MergedDataLayer --stock "$Core/data/campaign/rules.csv" --output $RelationshipOut
```

### 正文变化后的对话选项

119 条候选的触发、条件、脚本和英文选项结构在两版保持一致，仅正文改动。首批按 [63 条白名单](../../para_tranz/temporary_scripts/rule_options_first_batch_rc9.tsv)试写 55 条继续、7 条离开、1 条切断通讯；逐行核对 10,627 条规则，只改批准的 `options` 字段，保留动作 ID、顺序和 14 条另有旧译的脚本。两个基底生成的规则文件逐字节相同，对产物复跑时写入 0 条。再按 [31 条剧情白名单](../../para_tranz/temporary_scripts/rule_options_context31_rc9.tsv)写入 54 个标签（51 个动作 ID）。逐项核对两版接收规则和新版上下文，保持深渊学院三路回答、见过与未见 Caspian 的分流，以及选项原有括注和行尾空白。用实际 RC9 CSV 读取和 `OptionAdder` 核对全部 54 个 ID、顺序及接收标签；整张 CSV 只变 31 个批准字段，复跑时写入 0 条。另有 [7 条状态选项](../../para_tranz/temporary_scripts/rule_options_state_rc9.tsv)已核对打捞、跳跃准备、星门部署确认、礼貌断联和辛达巡逻。回放前检查 RC9 与合并基底的入口、关键条件与脚本、后继动作及优先级；随附 JRE 的 `OptionAdder` 对照通过 17 个实际标签，未执行任务或消耗。`sdtuUmbraTrickVIPending1` 和 `sdtuPatrolAgainDidWarrantOpen` 暂挂，分别涉及答复语义与转敌对时序。

[10 条交易与委托选项](../../para_tranz/temporary_scripts/rule_options_transaction_rc9.tsv)覆盖 21 个按钮标签和 20 个动作 ID。对照 64 条关键规则的条件、脚本和后继，保留学院预拨与后付、故事点确认、三联报酬方向、无偿委托与拒绝／取消路径。在 13,234 条合并层复跑，10,627 条规则仅改这 10 个 `options` 字段，势力关系等已迁入正文原样保留；二次重放写入 0。这里验证路径和字段，不计作实际交易。完整派发证据与暂挂项详见 [交易守卫表](../../para_tranz/temporary_scripts/rule_options_transaction_rc9.json)。

贵族联系人旧货船另写 [1 个选项字段](../../para_tranz/temporary_scripts/rule_options_transaction_freighter_rc9.tsv)，仅购买与婉拒两个标签。用实际 RC9 定价、条件匹配、扣款和加船命令在两种语言 × 普通与 Extended 模式下做了 20 个[JRE 场景对照](../../para_tranz/temporary_scripts/rule_options_transaction_freighter_runtime/evidence.md)；样本金额 12,000／77,000，余额不足禁购，等额可买，成交只扣一次并交付同一预览船，拒绝不扣费不交船。合入完整学院层仅变该 `options` 字段。`lptOfferTextBarRich` 的 Tartessus 线索仍保留英文：在未领线索的复制存档上分别接受／拒绝，待到港记录目标变量原值、匹配规则和一次性报酬。

剩余 199 条同源选项中，再放行 [20 个单标签](../../para_tranz/temporary_scripts/rule_options_same_source_rc9.tsv)：8 个结束或断联、11 个单步对话、1 个演出后继续。按[派发证据](../../para_tranz/temporary_scripts/rule_options_same_source_rc9.json)固定 20 个发布规则、20 个接收规则和 17 个动作的候选顺序；逐条核对原文，保留动作 ID、优先级、变量和外层引号。完整层 674 个文件中仅 `rules.csv` 变化，10,627 条规则仅批准的 20 个 `options` 字段变化；对产物复跑写入 0 条。其余 179 个同源选项尚待核对，不按退役处理。该批合并层通过静态自动校验，实机抽查集中进行。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_options_first_batch --baseline $DataLayer --stock "$Core/data/campaign/rules.csv" --output $OptionsOut
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_options_context31 --baseline $OptionsOut --stock "$Core/data/campaign/rules.csv" --output $ContextOut
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_options_state --baseline $ContextOut --stock "$Core/data/campaign/rules.csv" --output $StateOut
```

`$DataLayer` 可指定包含 `overlay/` 的合并层或具体 `rules.csv`，`$OptionsOut`、`$ContextOut`、`$StateOut` 为尚不存在的 TEMP 目录。未逐条实机触发，仍纳入集中验收。

交易批以 `$RelationshipOut` 或其中的 `rules.csv` 为基底，输出差量 `overlay/data/campaign/rules.csv`、`result.json`、`changes.json`。并入完整隔离层前核对增量键与已有台账无重叠，其余文件沿用基底。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_options_transaction --baseline $RelationshipOut --stock "$Core/data/campaign/rules.csv" --output $TransactionOut
```

贵族联系人旧货船可直接接学院输出。先执行规则写入，定向夹具读取同一输入层及实际输出的标签：

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_options_transaction --baseline $AcademyOut --stock "$Core/data/campaign/rules.csv" --output $FreighterOut --freighter-only --merge-layer
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_options_transaction_freighter_replay --game $Rc9Game --baseline $AcademyOut
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_options_same_source --baseline $FreighterOut --stock "$Core/data/campaign/rules.csv" --output $SameSourceOut
```

### 唯一选项入口的改词正文

[24 段正文](../../para_tranz/temporary_scripts/rule_body_copyedits_rc9.tsv)覆盖隐匿船体插件、Jangala、Bornanew、学院、Rao、ZGR、辛达和深渊探索。拼写、英语时态等不影响含义的改动复用旧译；新增分段、补引号、删对白引导语等按 RC9 调整。每行保留双版原文、旧译和采用理由。`sdtuRamSafehouse10` 有竞争入口，`gaDHOjustFoundArray3` 的相关动作索引在隔离层与原版不一致，均未写入；需核对实际后继。

守卫只接受无脚本、双版唯一 `$option` 入口，核对原文、译文标记及 RC9 合并层的选项 ID、优先级与派发成员。完整隔离层仅改 24 个 `text` 字段，逆向还原后字节一致，重复运行零写入；尚未实机。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_body_copyedits_rc9 --baseline $CheckedLayer --stock "$Core/data/campaign/rules.csv" --output $CopyEditsOut
```

同源的 [10 段无脚本正文](../../para_tranz/temporary_scripts/rule_body_scriptless_display_rc9.tsv)另行试写，涵盖 Jangala、人物称谓、星门扫描、不受控 AI、ZGR、卢德援助与 Elek。守卫只写无脚本目标的 `text`，检查其现行触发器、条件、选项动作及标记。方括号只放行逐条核对的叙事文本，不放宽变量、嵌套或跨行标记。原版 loader 回读 10,627 个规则 ID，只改变批准的 10 个解析后正文字段；其他 673 个文件逐字节相同。未实机。

### 选项改词与发布规则迁位

[10 个选项字段](../../para_tranz/temporary_scripts/rule_options_changed_source_rc9.tsv)按 RC9 原文与[派发证据](../../para_tranz/temporary_scripts/rule_options_changed_source_rc9.json)重译，共 11 个按钮标签。星际反射镜和遮阳板的「离开」分别从旧规则 `stellarMirrorOpenDialog`、`stellarShadeDialog` 移到 `stellarMirrorLeaveOpt`、`stellarShadeLeaveOpt`，只为新版发布规则写入回执，旧词条各记一次迁移。Rao 的优先级 `5`、动作 ID 及 ZGR 两个按钮的顺序均保持原样。

完整 674 文件层只变 `rules.csv` 的 10 个 `options` 字段，复跑增量为 0。用 RC9 随附 JRE 核对 11 个标签和接收规则、ZGR 讽刺计数与单项移除、反射镜和遮阳板的独占发布与 ESC 关闭。实机抽查集中进行。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_options_changed_source --baseline $MarketBodyOut --stock "$Core/data/campaign/rules.csv" --output $ChangedOptionsOut
```

### 市场、货舱和打捞面板说明

[23 个脚本字段](../../para_tranz/temporary_scripts/rule_market_flavor_rc9.json)只替换 `AddText` 的 30 段显示文字，保留原版 28 处 `marketFlavorTextColor` 与 2 处 `textGrayColor`。RC9 交易面板以现有面板和内存调用 `FireBest TradePanelFlavorText`；`AddText` 的文字只进入 `TextPanelAPI.addParagraph`。复跑核对完整 27 条规则的优先级、条件、顺序和原文，货舱、打捞与市场说明仍由各自条件选中；4 条 Hector、Achilles 新分支原样保留，不沿用邻近旧文。完整 674 文件层只变 `rules.csv` 的批准脚本字段，再跑写入 0。无独立实机覆盖。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_market_flavor_rc9 --original original --localization localization --stock "$Core/data/campaign/rules.csv" --baseline $ChangedOptionsOut --output $MarketFlavorOut
```

### 朝圣入口和剧情对话选项

[9 个选项字段](../../para_tranz/temporary_scripts/rule_options_shrine_dialogue_rc9.tsv)只改 11 个标签。Gilead、Jangala 的启动与重访入口保留优先级 `21` 及原路径；BFFI、Yaribay、ZGR 按 RC9 正文和接收规则落实译文，保留 ZGR 共用同一动作 ID 的另一条选项。Baird 重译两条标签，去掉旧译多余的 `}`，保留正文高亮脚本及后续重复发布。全量只改 9 个 `options` 字段，复跑零写入；随附 JRE 核对 11 个解析标签及 13 个派发用例，未执行接收规则的任务脚本或实机游玩。Tartessus 与 Hesperus 的其他朝圣选项仍单审。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_options_shrine_dialogue --baseline $MarketFlavorOut --stock "$Core/data/campaign/rules.csv" --output $ShrineDialogueOut
```

[Cavin 与 Jangala 的两个选项字段](../../para_tranz/temporary_scripts/rule_options_cavin_jangala_rc9.tsv)另覆盖 4 个显示标签。Cavin 旧键 `gaFCCavinInterruptOptions1$options` 只迁首次确认身份的 `gaFCCavinInterruptOptions1a$options`，保留优先级 `10` 和目标动作；新版已知特工的 `1b` 独立选项保持原样。Jangala 保留继续、到室外和离开的三个新版动作，包括新版 `LeaveNoHook` 分支。全量仅改批准的两个 `options` 字段，复跑写入 0；随附 JRE 用完整规则核对四种 Cavin 标记组合、四个解析标签及八个派发赢家。未在战役内触发后续任务。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_options_cavin_jangala --baseline $DialogueHubsOut --stock "$Core/data/campaign/rules.csv" --output $CavinJangalaOut
```

[ZGR 远征与 Arroyo 费用的五个选项字段](../../para_tranz/temporary_scripts/rule_options_pitch_gargoyle_rc9.tsv)对应四条旧译。ZGR 旧佣兵选项拆到 RC9 是否已找到攻势级残骸的两个分支，保留普通远征的原有选项和派发；缺任一新目标都不能结案。Arroyo 的三个旧选项随两个阶段入口及费用警告的接收规则迁位，保留优先级 `10`、一次性开销提醒标记和后继动作。只改五个 `options` 字段，完整层复跑写入零。随附 JRE 核对 ZGR 四组标记及后继、Arroyo 三组阶段和两次隔离标记转移。未执行实际付款或战役任务。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_options_pitch_gargoyle --baseline $CavinJangalaOut --stock "$Core/data/campaign/rules.csv" --output $PitchGargoyleOut
```

### Hesperus 接待与学院任务的脚本正文

[14 个脚本字段](../../para_tranz/temporary_scripts/rule_literal_paragraphs_rc9.tsv)只替换 `AddText` 或 `AddTextSmall` 的字面段落：Hesperus 等候、取消穿梭机和两种进入提示 7 段，深渊光点四行指引、改装传感器阵列、Yaribay 通讯码、全息武器目录和三档奖学金确认共 7 段。各行与 RC8 原文等同才进入试写，保持转义引号、段落缩进与配色；分支条件、同一脚本内的原派发命令和其他字段不变。涉及扣物资、调整声望或任务状态的邻近脚本不在本批范围。

完整隔离层只改 `rules.csv` 的 14 个批准字段，再跑写入 0。使用复用的随附 JRE 探针核对 14 段的解析结果、配色和传入文本面板的实际字串；没有执行后继规则或实机游玩。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_literal_paragraphs_rc9 --original original --localization localization --stock "$Core/data/campaign/rules.csv" --baseline $ShrineDialogueOut --output $LiteralParagraphsOut
```

### 固定选项转接正文

[30 条正文](../../para_tranz/temporary_scripts/rule_body_firebest_handoff_rc9.tsv)只替换 `text`。本地入口设置原版固定 `$option` 或布尔标记后转交 `FireBest DialogOptionSelected`；后继只显示文本、发布选项或写原版固定标记。守卫对照 23 个入口桶、19 个目标桶及 126 条相关规则，保留发布者、竞争分支、兜底、优先级、已有选项译文与两个原人物名变量。674 文件层仅 `rules.csv` 的批准段落变化，反向复原后字节一致。

RC9 随附 JRE 对照 1,112 个已执行路径、798 个拦截用例及一个真实贷款条件的两种控制对照，入口与后继命中、动作 ID 和内存标记轨迹一致；4 个后继只有静态覆盖。测试未实际扣费、完成任务或游玩。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_body_firebest_handoff_rc9 --baseline $LiteralParagraphsOut --stock "$Core/data/campaign/rules.csv" --output $FireBestHandoffOut
```

### 酒吧事件的选项与描述

[16 个脚本字段](../../para_tranz/temporary_scripts/rule_bar_events_rc9.tsv)只汉化 `AddBarEvent` 的按钮文字与描述，保留事件 ID、空描述、颜色与后续 `BarCMD showOptions`。14 条完整原版规则与 RC8 相同。另 2 条仅触发条件变化：Galatia 学院入口继续使用 RC9 的 150 天及原版判断顺序，Asharu 老人入口保留辛达任务互斥条件。两条的显示参数与 RC8 原文相同；写入前同时核对两版完整条件，未回退 RC9 条件。只改 `rules.csv`，复跑零写入。

RC9 `AddBarEvent` 以选项 ID 为 `TempBarEvents` 的键；`BarCMD.showOptions` 把描述送入正文面板，并将标签与 ID 作为两个独立参数发布。随附 JRE 对照 16 条真实解析和事件登记，含同 ID 覆盖、空描述及颜色。未进入酒吧实机，也未执行支付或后继任务。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_bar_events_rc9 --original original --localization localization --stock "$Core/data/campaign/rules.csv" --baseline $FireBestHandoffOut --output $BarEventsOut
javac '-J-Dfile.encoding=UTF-8' -encoding UTF-8 --release 17 -cp "$Core/*" -d "$BarEventsOut/classes" para_tranz/temporary_scripts/VerifyAddTextSmall.java para_tranz/temporary_scripts/VerifyBarEventLiterals.java
& $Rc9Java '-Dfile.encoding=UTF-8' --enable-preview -noverify -cp "$BarEventsOut/classes;$Core/*" VerifyBarEventLiterals "$BarEventsOut/display-commands.tsv"
```

### 对话枢纽的转接正文

[35 条正文](../../para_tranz/temporary_scripts/rule_body_fireall_dialogue_hubs_rc9.tsv)按 `FireAll` 的五个目的枢纽核定。守卫覆盖 31 个入口桶、41 个只发布选项的后继和 129 条相关规则，保留原优先级、布尔标记、拦截及动作 ID。组合层只有 35 个 `text` 字段变化；已有酒吧脚本和选项标签译文保持原样。

RC9 随附 JRE 对照 654 组正文、派发和内存轨迹，并核验 41 个选项后继与 3 个控制场景。原版和叠加层的选项译文可以不同，比较时仍要求动作 ID、顺序和行为相同。没有执行后继任务或实机游玩。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_body_fireall_dialogue_hubs_rc9 --baseline $BarEventsOut --stock "$Core/data/campaign/rules.csv" --output $DialogueHubsOut
```

另有 [61 段纯菜单转接正文](../../para_tranz/temporary_scripts/rule_body_pure_menu_rc9.tsv)。[路由清单](../../para_tranz/temporary_scripts/rule_body_pure_menu_rc9_routes.json)冻结 61 个入口和 40 个后继桶的 228 条选项发布规则，单独守卫拦截、调用引用、贷款前置和既有翻译脚本。这些后继只发布菜单选项；保留进入条件、所选项、后继顺序及选项动作。原版 loader 回读 10,627 个规则 ID，只改变批准的 61 个解析后正文字段；其他 673 个文件逐字节相同。未实机。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_body_scriptless_display_rc9 --baseline $CheckedLayer --stock "$Core/data/campaign/rules.csv" --output $ScriptlessOut
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_body_pure_menu_rc9 --baseline $ScriptlessOut --stock "$Core/data/campaign/rules.csv" --output $PureMenuOut
```

两条命令的 `$Core` 使用含随附 JRE 的完整 Windows RC9 游戏目录，输出分别为新建 TEMP 目录。

### Kanta 接见迁位与两阶段菜单转接

[3 段 Kanta 接见正文](../../para_tranz/temporary_scripts/rule_body_kanta_audience_rc9.tsv)从旧 ID 迁至 `kdKantaAudienceInGAATG`、`kdKantaAudienceInProt` 和 `kdKantaAudienceInProtLost`，分别对应 Nashyan 令牌、仍受庇护和失去庇护。条件、变量、所有者门槛和后续选项沿用 RC9。随附 JRE 对照 26 条首次与回访轨迹及完整派发桶，没有改变原选项、评分或内存行为。

[两条「继续」选项](../../para_tranz/temporary_scripts/rc9_kanta_options/README.md)另从旧 ID 迁到 `kdKantaAudienceInGAATG$options` 和 `kdKantaAudience1Bluffs$options`。保留 `gaATG_kantaMeeting2`、`kp_audienceBluffs2` 及原有控制字段；原版、首遍基线和候选各重放 26 个场景，原生整表回读 10,627 条规则，只改这两个标签。首遍 2,039 项写入均保留；17,847 条原始记录中只更新这两项处置，其余八个 Kanta 缺锚项待审。未做完整游戏或旧存档验收。

[27 段两阶段转接正文](../../para_tranz/temporary_scripts/rule_body_firebest_tail_menu_rc9.tsv)覆盖 Arroyo、Menes、Ulmus、Virens、Elek、学院、Daud、左径及 Rao。守卫核对原版挂载、转接条件、局部赋值、间接派发和末端菜单。随附 JRE 对照 1,916 条轨迹、4 组同分对照，以及 80 组末端选项（含原版条件抑制）；只有批准的正文变化。两批合计只写 30 个 `text` 字段，其他 673 个文件字节相同；双版内容与原版派发已核对，未实机。

RC9 原版读取器按最多 1 MiB 分块独立解码 UTF-8。只叠加上述 27 段时，读块切开了不在本批的 `ZGRacknowledgeChurchOpsG$options` 的「荒」，原版回读拒绝。3 段 Kanta 正文与这批独立核准，合包恰好避开了该边界。现行结构补丁保持 `data/campaign/rules.csv` 每个来源流的 UTF-8 解码状态，不需填充、改词或调整写入顺序。随附 JRE 从重建 Jar 执行实际 CSV 合并器；历史失败样本保有 10,627 个 ID，逐字段与连续 UTF-8 对照，精确只变 27 个正文，当前合包也通过同一校验并精确只变 30 个正文。实际 `Rules` 加载确认该 ZGR 选项读回「荒」；原版与 Mod 双来源、完整覆盖与 `fs_rowSource` 对照通过，`askoniaCrisis2.csv` 和通用读取器继续走原路径。历史数据中已有的非法字节仍按原 Java UTF-8 替换规则交给原版规范化器，不重编码未改字段。旧脚本默认保留原版回读；使用修复链构建的新批次须用重建 Jar 对最终整表做同样的校验。

```powershell
$Stock = "$Core/data/campaign/rules.csv"
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_body_kanta_audience_rc9 --baseline $CheckedLayer --stock $Stock --output $KantaLayer
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_body_firebest_tail_menu_rc9 --baseline $KantaLayer --stock $Stock --output $NewLayer
.\para_tranz\temporary_scripts\rule_body_kanta_audience_rc9_native.ps1 -Core $Core -Baseline $CheckedLayer -Layer $KantaLayer -Logs $KantaLogs
.\para_tranz\temporary_scripts\rule_body_firebest_tail_menu_rc9_native.ps1 -Core $Core -Baseline $KantaLayer -Layer $NewLayer -Logs $HandoffLogs
```

要对只改正文的批次复跑重建 Jar 的实际合并器，`$BaselineRules` 与 `$LocalizedRules` 指向隔离数据层的整张表，`$ApprovedIds` 是 UTF-8 文件（每行一个批准的 RC9 规则 ID，不加字段后缀），`$RebuiltJars` 是同版结构或完整重建输出目录：

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_body_display_overlay_rc9 --core $Core --before $BaselineRules --after $LocalizedRules --manifest $ApprovedIds --structured-jars $RebuiltJars
```

### Arroyo 追问与 ZGR 佣兵远征正文迁位

[两条旧正文](../../para_tranz/temporary_scripts/rule_body_arroyo_zgr_rc9.tsv)保留三处新版显示：`ArroyoAskAboutZGR4` 拆到已发现／未发现攻势级残骸的两个入口，`ZGRstartPitch10z` 只迁到佣兵远征 `ZGRstartPitch10mercs`。普通远征和仍可派发的旧十号入口不借用同文；拆分旧译须同时具备两个新回执。

随附 JRE 对照 16 条完整轨迹、五个有序派发桶及一组原版同分边界，保留待选标签、后续动作与路由。原版和修复后的 CSV 合并器均核对 10,627 个规则 ID，仅三个 `text` 字段改变，其他 673 文件不变。已核对定向派发，待集中游玩。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_body_arroyo_zgr_rc9 --baseline $CheckedLayer --stock "$Core/data/campaign/rules.csv" --output $NewLayer
.\para_tranz\temporary_scripts\rule_body_arroyo_zgr_rc9_native.ps1 -Core $Core -Baseline $CheckedLayer -Layer $NewLayer -Logs $NativeLogs
```

ZGR 开场的 `ZGRstartPitch0OMKI` 与中段的 `ZGRstartPitch4OMKI` 各按[正文与高亮脚本成组迁入](../../para_tranz/temporary_scripts/rule_zgr_pairs_rc9.json)。每组仅接受两字段均为原文且无回执，或两字段均为指定译文且有回执；拒绝缺字段、缺回执和控制变化。已在原版、Kanta 后基线和候选各回放未发现、已发现未持舰、持舰三种场景。原生全表回读仅这四个字段变化，旧账仅四行处置变化；首遍开场正文及待译审的持舰正文和后续两段不变。验证使用面板代理，未验收游戏窗口渲染。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_zgr_pairs_rc9 --baseline $CheckedLayer --stock "$Core/data/campaign/rules.csv" --reviewed $ReviewedJars --output $NewLayer
```

### 选项悬停提示

65 条脚本在 v14 批次之后隔离试写。核对同一规则 ID 的 RC8 与 RC9 原版内容和旧译执行条件，只替换 `SetTooltip` 中固定选项 ID 后的字面提示；保留同一选项的 `SetEnabled … false`、注释、空行及原始换行。跳过引用 `SetTooltipHighlights` 的选项和含变量、占位符或控制标记的提示。输出规则表只变这 65 个 `script` 字段，旧译台账也只变对应 65 行。

随附 JRE 使用 RC9 的命令解析器和插件对照了 67 对 `SetTooltip` 与 52 对 `SetEnabled` 调用；选项 ID、禁用状态、返回值及空对话行为不变。实机悬停样式和长文本断行待集中游玩确认。

## 复现

从仓库根目录运行，`<RC9原版目录>` 指向 Windows 版 `starsector-core`，输出目录必须尚不存在，且位于输入树之外（提示批次放在系统临时目录）：

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.inventory_data_migration original localization <RC9原版目录> <台账目录>
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.migrate_data_batch original localization <RC9原版目录> <台账目录>/data-audit.json <非规则输出目录>
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.migrate_nonrule_display original localization <RC9原版目录> <非规则 v6 批次目录> <非规则补充输出目录> --compile
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.migrate_data_batch --rules original localization <RC9原版目录> <台账目录>/data-audit.json <规则输出目录>
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_tooltip_batch original localization <RC9原版目录> <7,923 条 v14 规则输出目录> <临时提示批次目录>
uv run --project para_tranz --locked python -X utf8 -m unittest para_tranz.temporary_scripts.test_migrate_data_batch para_tranz.temporary_scripts.test_migrate_nonrule_display para_tranz.temporary_scripts.test_rule_tooltip_batch para_tranz.temporary_scripts.test_rule_relationship_body_batch
```

规则批次另输出 `add-text-small.tsv`、`text-alternatives.tsv`、`begin-conversation.txt` 和 `person-token-case.tsv`。在合格的 RC9 原版上还输出 `fire-all-routes.json`。若保留上批 7,873 条规则的输出目录，在 `--rules` 后加 `--fire-all-baseline <上批规则输出目录>`；写出前要求台账及规则 CSV 仅变化上述 18 条正文。交易批次改用 `--rules --cargo-baseline <7,891 条 v12 规则输出目录>`，另输出 `cargo-bodies.tsv` 供交易回归。逮捕对话批次用 `--rules --bornanew-baseline <7,909 条 v13 规则输出目录>`，另输出 `bornanew-bodies.json`。将下列 `$Core`、`$RulesOut` 设为 RC9 原版 `starsector-core` 与规则批次输出的绝对路径，用该版随附 JRE 运行命令级回归：

```powershell
$ClassPath = "$RulesOut;" + ((Get-ChildItem -LiteralPath $Core -Filter *.jar -File).FullName -join ';')
javac '-J-Dfile.encoding=UTF-8' -encoding UTF-8 --release 17 -cp $ClassPath -d $RulesOut para_tranz/temporary_scripts/VerifyAddTextSmall.java para_tranz/temporary_scripts/VerifyRuleDispatch.java para_tranz/temporary_scripts/VerifyEndConversation.java para_tranz/temporary_scripts/VerifyBeginConversation.java para_tranz/temporary_scripts/VerifyRuleBodyCommandFamilies.java para_tranz/temporary_scripts/VerifyRulePersonTokenCase.java para_tranz/temporary_scripts/VerifyRuleFireAll.java para_tranz/temporary_scripts/VerifyRuleCargoBody.java para_tranz/temporary_scripts/VerifyRuleBornanew.java para_tranz/temporary_scripts/VerifyRuleTooltip.java
& (Join-Path (Split-Path $Core) 'jre/bin/java.exe') '-Dfile.encoding=UTF-8' --enable-preview -noverify -cp $ClassPath VerifyAddTextSmall "$RulesOut/add-text-small.tsv"
& (Join-Path (Split-Path $Core) 'jre/bin/java.exe') '-Dfile.encoding=UTF-8' --enable-preview -noverify -cp $ClassPath VerifyEndConversation
& (Join-Path (Split-Path $Core) 'jre/bin/java.exe') '-Dfile.encoding=UTF-8' "-Djava.library.path=$Core/native/windows" --enable-preview -noverify -cp $ClassPath VerifyRuleFireAll "$RulesOut/fire-all-routes.json"
& (Join-Path (Split-Path $Core) 'jre/bin/java.exe') '-Dfile.encoding=UTF-8' "-Djava.library.path=$Core/native/windows" --enable-preview -noverify -cp $ClassPath VerifyRuleCargoBody "$CargoRulesOut/cargo-bodies.tsv"
& (Join-Path (Split-Path $Core) 'jre/bin/java.exe') '-Dfile.encoding=UTF-8' "-Djava.library.path=$Core/native/windows" --enable-preview -noverify -cp $ClassPath VerifyRuleBornanew $Core "$BornanewOut/bornanew-bodies.json" before
& (Join-Path (Split-Path $Core) 'jre/bin/java.exe') '-Dfile.encoding=UTF-8' "-Djava.library.path=$Core/native/windows" --enable-preview -noverify -cp $ClassPath VerifyRuleBornanew "$BornanewOut/overlay" "$BornanewOut/bornanew-bodies.json" after
& (Join-Path (Split-Path $Core) 'jre/bin/java.exe') '-Dfile.encoding=UTF-8' --enable-preview -noverify -cp $ClassPath VerifyRuleTooltip "$TooltipOut/tooltip-commands.b64.tsv"
& (Join-Path (Split-Path $Core) 'jre/bin/java.exe') '-Dfile.encoding=UTF-8' --enable-preview -noverify -cp $ClassPath VerifyBeginConversation "$RulesOut/begin-conversation.txt"
& (Join-Path (Split-Path $Core) 'jre/bin/java.exe') '-Dfile.encoding=UTF-8' --enable-preview -noverify -cp $ClassPath VerifyRuleBodyCommandFamilies "$Core/data/campaign/rules.csv" "$PreviousRulesOverlay/data/campaign/rules.csv" "$RulesV10Out/overlay/data/campaign/rules.csv" "$RulesV10Out/rule-body-command-families.tsv"
& (Join-Path (Split-Path $Core) 'jre/bin/java.exe') '-Dfile.encoding=UTF-8' --enable-preview -noverify -cp $ClassPath VerifyRuleDispatch
& (Join-Path (Split-Path $Core) 'jre/bin/java.exe') '-Dfile.encoding=UTF-8' --enable-preview -noverify -cp $ClassPath VerifyRuleDispatch "$Core/data/campaign/rules.csv" "$RulesOut/overlay/data/campaign/rules.csv" "$RulesOut/text-alternatives.tsv"
& (Join-Path (Split-Path $Core) 'jre/bin/java.exe') '-Dfile.encoding=UTF-8' "-Djava.library.path=$Core/native/windows" --enable-preview -noverify -cp $ClassPath VerifyRulePersonTokenCase "$Core/data/campaign/rules.csv" "$RulesV10Out/overlay/data/campaign/rules.csv" "$RulesOut/overlay/data/campaign/rules.csv" "$RulesOut/person-token-case.tsv"
```

`$PreviousRulesOverlay` 指向 7,738 条规则的 overlay。`$RulesV10Out` 指向 7,840 条规则的批次目录（含 `overlay/` 和见证 TSV），用于分别验证 102 条命令批次和 33 条称谓批次。`$CargoRulesOut` 指向启用 `--cargo-baseline` 后生成的批次目录。`$BornanewOut` 指向启用 `--bornanew-baseline` 后生成的批次目录。`$TooltipOut` 指向 `rule_tooltip_batch` 生成的批次目录。

### 嵌套选项转接正文

[8 个正文](../../para_tranz/temporary_scripts/rule_body_nested_option_rc9.tsv)经两次选项派发进入 Rao、Menes 和 Elek 的对话，守卫完整核对七个外层入口、五个内层入口及 31 个只发布选项的后继。只改 `text`；同一输入两次重建文件一致，对已应用层再写会被拒绝。随附 JRE 覆盖 472 条派发轨迹：468 条完全相同，另四个 Rao 并列用例的选项和内存写入保持一致。未实机。

[BFFI 的 Menes 谈判](../../para_tranz/temporary_scripts/rule_menes_buyer_rc9.tsv)另试写 20 段正文。复用旧译，包括同一动作下民选统领、联盟委任及普通来访的分流；正文金额与 RC9 一致，报价实际状态、人物代词变量、发布脚本和末端选项保持。原版、累计层和候选层各核对 70 次真实派发、948 个控制事件，只有所选正文不同。完整层仅 20 个 `text` 格变化，未实机。[两条暂挂正文](data_migration_menes_buyer_holds.tsv)分别缺少可达返回路径和现行菜单发布者，不发布对应选项。

[星门干扰微卫星与警报正文](../../para_tranz/temporary_scripts/rule_gaatg_scan_bodies_rc9.tsv)试写 `gaATGscanJammerDestroy2$text`、`gaATGscanJammerRecover3$text` 与 `gaATGscanTripwireAlarm$text` 三条同源旧译，守卫校验 38 条见证规则、16 条既有邻项显示回执及全五桶（`OpenInteractionDialog` 124、`DialogOptionSelected` 6546、`PopulateGateOptions` 8、`GAATGGateScanSummary` 3、`FireAllIntercept` 1）条件、选项结构与非豁免脚本零漂移。随附 JRE 在原版、累计层与候选层各执行 26 次原生派发、267 个控制事件与 11 次正文渲染（覆盖男女称谓、单舰／舰队变量代入与清旗后 `PopulateGateOptions` 菜单），只改 3 个 `text` 字段、重复回放零写入，其余 673 个数据文件不变；未实机。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_gaatg_scan_bodies_rc9 --baseline $CheckedLayer --stock "$Core/data/campaign/rules.csv" --structured-jars $ReviewedJars --output $GaAtgOut
```

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_menes_buyer_rc9 --baseline $CheckedLayer --stock "$Core/data/campaign/rules.csv" --structured-jars $ReviewedJars --output $MenesOut
```

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_body_nested_option_rc9 --baseline $PitchGargoyleOut --stock "$Core/data/campaign/rules.csv" --output $NestedOptionOut
```

### 行星杀手与四个会话菜单

[30 条正文](../../para_tranz/temporary_scripts/rule_body_fireall_followup_rc9.tsv)来自行星杀手对话、Bornanew 偷窃与 Ulmus 池塘、Persean Zone 开场及 Gargoyle。分组为 12、6、5、4、3 条。守卫核对完整有序选项入口、发布与转接，后继仅按原条件发布选项；正文以外的字段和字节全部保留。批次通过合并层回读与旧键对账，实机列入集中游玩验收。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_body_fireall_followup_rc9 --baseline $NestedOptionOut --stock "$Core/data/campaign/rules.csv" --output $FiveHubsOut
```

### 返回通用菜单的选项正文

[30 条正文](../../para_tranz/temporary_scripts/rule_body_populate_rc9.tsv)均有同源旧译、唯一的选项入口和明确的选项发布者。点击后原规则仍只执行 `FireAll PopulateOptions`；正文由原版派发器选取，完成变量替换后追加到文本面板。校验保留原文、变量和 `OR` 边界、完整有序选项桶与既有脚本；沿固定转接检查后继能否读到上一段。Kanta 敌对拦截仍清整块文本面板；工具提示的高亮仍只作用于选项。反向恢复 30 个 `text` 后，`rules.csv` 逐字节等于合并前；其余文件不变。该批仅做自动校验，未实机。

同一入口还有分支、上游跨任务状态、交易或脚本改派发时不纳入此批。例如：

| 暂挂场景 | 待核对 |
| --- | --- |
| 热点数据、Cotton、Umbra 回退 | 同一选项有竞争分支，需同时复核分支文案和动态称谓 |
| Jangala 抗议、Yaribay 情报、Coureuse 扫描汇报、Jaspis 问候 | 分开核对骚乱和声望、任务阶段、扫描门槛及会话重新进入 |
| Mazalot 说谎、Gargoyle 改答、Umbra 对 Andrada 的回应 | 区分直接点击和脚本重定向，核对原有记忆标志及声望 |
| Sebestyen 奖学金、Tri-Tachyon 贿赂、Arroyo 的行星杀手报价 | 上游有金额高亮或可支付检查，单独设计验证 |
| 朝圣舰队通讯 | 审核舰队对话插件的关闭与恢复路径 |

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_body_populate_rc9 --baseline $FiveHubsOut --stock "$Core/data/campaign/rules.csv" --output $PopulateOptionsOut
```

### 失锚选项与 DevBar 核销

| RC8 旧锚 | RC9 处置 | 证据 |
| --- | --- | --- |
| `GAFCSiyavongStonewallGreetOption1$options` | 写入 `gaFCsiyavongStonewallOpt$options` | 发布者移到 `PopulateOptions`；保留新版人物与任务门槛、动作 `gaFC_siyavongStonewallScylla` 和同一接收者 |
| `GAFCSiyavongStonewallGreetOption2$options` | `not_loaded` | 旧开场选项桶为空，发布者与调用只留注释；后续菜单的 `cutCommLink` 仍在，不能作为本条的迁位目标 |
| `ttDevMenuOption$options` | 写入 `DEVttMenuOption$options` | 保留新版测试菜单动作、置灰脚本、资格和优先级 200 |
| `ttDevMenuOptionClose$options` | 写入 `DEVttOptionsBack$options` | 只写 TT 返回标签，保留共享 `defaultBack`、其他发布者及返回通用菜单的脚本 |
| `YaribayFollowup$options` | 写入 `YaribayDaudFollowup$options` | 保留 `yaribay_followup1`、新版顺序 2 和既有悬停脚本 |
| `HYaribayTalkAboutReynardOption$options` | 写入 `HorusTalkAboutReynardOption$options` | 保留 `hyaribay_askReynardHub`、新版顺序 5 和中立声望门槛 |
| `DevBarOOCtest`、`DevBarHREtest`、`DevBarLREtest`、`DevBarSetMetEveryone`、`DevBarReturn` 的选项及 `DevBarSetMetEveryone2$text` | `not_loaded` | RC8 这些行仍加载；RC9 原版和试写层均未加载旧链，活跃规则和补扫的 19 个 Jar、127 个文本资源均未找到旧路由标识。正常酒吧事件不在核销范围内 |
| `ome_wontHireMerc$options` | `covered_alias`，沿用 `ome_wontHire$options` 的写入回执 | 原选项 ID `ome_convEnd`、优先级 2、ESC 和译文「结束谈话」相同；原版谓词对佣兵和非佣兵只按可聘状态决定 |
| `ome_cantHire$options` | `not_loaded` | RC9 整行注释为 `#ome_cantHire` 且取消 `ome_askHire` 的 `!atLimit` 拦截（满编后仍可转为非活跃军官），活跃规则与 23 个 Jar、非规则资源均无旧拒绝发布器或文案引用；[26 个军官招募旧键台账](data_migration_officer_hire_dispositions.tsv)区分 `1` 条本批核销、`1` 条既有 alias（`ome_wontHireMerc$options`）、`22` 条已试写和 `2` 条仍在役待核 |

[军官招募七条在役正文](data_migration_ome_bodies.tsv)（`ome_greeting`、`ome_greetingMerc`、`ome_greetingMercPlayerWasJerk`、`ome_greetingAdmin`、`ome_hireNoSel`、`ome_hireNoSelJerk`、`ome_hireNoSel2`）以 [规则清单](../../para_tranz/temporary_scripts/rule_body_ome_rc9.tsv) 隔离试写，包含 9 个 `OR` 备选并照实保留 `$heOrShe` 的动态性别代词输出，不修改全局代词生成逻辑。守卫在入库端冻结 5 桶计数（`PickGreeting` 231、`PopulateOptionsHire` 5、`HireOptionSet` 3、`DialogOptionSelected` 6,546、`FireAllIntercept` 1）、22 条 `ome_*` 规则及外部关联规则 `PersonnelOfficerLookForOfficersSel` 闭包与停用发布器拦截，运行时由原版全有序桶生成探针见证；随附 JRE 在原版、累计层与候选层各执行 15 个场景、196 个相同原生控制事件，仅改 7 个 `text` 字段、重复回放零写入，其余 673 个数据文件不变，尚未实机。

[军官招募六条纯显示非正文](../../para_tranz/temporary_scripts/rule_nonbody_ome_rc9.tsv)接续在七条正文之后试写 `ome_askHire$options`、`ome_askSkillsSel$script`、`ome_askHireSel$script`、`ome_askHireSelAdmin$script`、`ome_hireOptionsNormalMerc$script` 与 `ome_hireYesSel$script` 的纯显示参数，保留 RC9 去掉 `!atLimit` 拦截、新增 `CallEvent $ome_eventRef printActive`、扣费、故事点 `1 / hireMerc` 与高亮参数；守卫接受前述七处正文并保持其余控制及 673 个文件不变。[两条暂挂脚本](../../para_tranz/temporary_scripts/rule_nonbody_ome_rc9_holds.tsv)保持 RC9 原版：`ome_askSkillsSelNoSkillAdmin$script` 因旧译 `$heOrShe` 重复且将 `administrator` 译作“管理者”而非“管理员”留待人审，`ome_askHireSelMerc$script` 因旧译残留 `credit` 与 `\n\n ` 段落缩进留待人审。随附 JRE 复用 [退役发布器探针](../../para_tranz/temporary_scripts/VerifyOfficerRetiredPublishers.java)（三层 193 个原生控制事件）与 [8 键脚本探针](../../para_tranz/temporary_scripts/VerifyOmeNonBody8Keys.java)（147 个原生控制事件一致，覆盖 `printActive`、扣费、故事点与高亮），尚未实机。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_body_ome_rc9 --baseline $CheckedLayer --stock "$Core/data/campaign/rules.csv" --structured-jars $ReviewedJars --output $OmeBodiesOut
.\para_tranz\temporary_scripts\rule_body_ome_rc9_native.ps1 -Core $Core -ReviewedJars $ReviewedJars -Baseline $CheckedLayer -Layer $OmeBodiesOut -Logs $OmeBodiesLogs
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_nonbody_ome_rc9 --baseline $OmeBodiesOut --stock "$Core/data/campaign/rules.csv" --structured-jars $ReviewedJars --output $OmeNonBodyOut
.\para_tranz\temporary_scripts\rule_nonbody_ome_rc9_native.ps1 -Core $Core -ReviewedJars $ReviewedJars -Baseline $OmeBodiesOut -Layer $OmeNonBodyOut -Logs $OmeNonBodyLogs
```

### 卢德朝圣（Luddic Pilgrimage）偶遇与祭司对话正文

[卢德朝圣 28 条同源正文](../../para_tranz/temporary_scripts/rule_lpp_hook_rc9.tsv)（参见[文本台账](data_migration_lpphook_dispositions.tsv)）在 `14,072` 基底与正式四 Jar 上隔离试写 `text` 字段，覆盖见习修士偶遇、祈祷与祭司问候、圣地介绍、坐标传输及告别分支。守卫冻结 105 条关联规则与 15 个有序触发器桶（`DialogOptionSelected` 6,546、`PopulateOptions` 371、`FireAllIntercept` 1 及 12 个 `LPPHook*`/`PPHook*`/`Shrine*` 桶），校验 RC8/RC9 同源、脚本、既有选项及单变体正文边界；随附 JRE 通过[原生派发探针](../../para_tranz/temporary_scripts/VerifyLppHookDialogue.java)在原版、基底与试写层对照 9 个场景、1,005 个控制事件一致，整表回读 10,627 条规则仅这 28 个目标 `text` 变化，其余 673 个数据文件逐字节不变，重复回放零写入，尚未实机。

同簇余项保持 RC9 原版：[7 条旧正文暂挂](../../para_tranz/temporary_scripts/rule_lpp_hook_rc9_holds.tsv)（`lppHookStartAgain2` 含方括号、`lppHookCurateNope` 缺发布者、`lppHookCurateThanks1` 脚本改写且接新分支、`lppHookCurateCalled`/`lppHookCurateCottonKill` 缺代词、`lppHookCurateInfoDump` 含花括号及缺代词、`lppHookCurateCredits2` 条件被遮蔽）与[2 条旧非正文暂挂](data_migration_lpphook_non_text_holds.tsv)（`lppHookResponseTroll$options` 改词且拆双选项、`lppHookCurateInfoDump$script` 含 `Highlight "Pilgrim's Path"`）继续留在旧键 `pending`；另有 3 条 RC9 新增规则（`lppHookProAI$text`、`lppHookCurateSegueNot$text`、`lppHookResponseProAI$options`）在 RC8 盘点为 `unmapped`，不混入旧键 `pending` 计数。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_lpp_hook_rc9 --baseline $CheckedLayer --stock "$Core/data/campaign/rules.csv" --structured-jars $ReviewedJars --output $LppHookOut
```

### 辛达强权 Ram 安全屋与 Macario 对话

[安全屋 31 条写入](../../para_tranz/temporary_scripts/rule_sdtu_ram_safehouse_rc9.tsv)（30 条正文与 1 条连字符选项 `sdtuRamSafehouse10$options`；参见[逐键台账](data_migration_sdtu_ram_safehouse_dispositions.tsv)）在 `14,100` 基底与正式四 Jar 上隔离试写，覆盖伪装陆战队侦察、`SetTextHighlights "Oxana Hyder"`、六种隐藏武器准备与缴械分支、Macario 突袭处决、坐下／站起选项以及收束转入 `SDTUMacarioIntroHub`。守卫冻结 14 个完整有序触发器桶与 32 项选项发布者拓扑，校验 `$playerName` 插值、`Oxana Hyder` 高亮及连字符动作 ID；随附 JRE 经正式四 Jar 原生全表回读 10,627 条规则仅这 31 个显示字段变化，并通过[原生派发探针](../../para_tranz/temporary_scripts/VerifySdtuRamSafehouse.java)在原版、基底与试写层对照 129 次派发、1,648 个控制事件一致（`RemoveCommodity marines` 实际扣减 20→16 与 15→10），其余 673 个数据文件逐字节不变，重复回放零写入，尚未实机。

[暂挂台账](data_migration_sdtu_ram_safehouse_holds.tsv)保留 `rules.csv#sdtuRamSafehouse5$text` 为 RC9 英文原版：其 RC8 旧译含多余右花括号 `Horacio Caden}` 并配有 `SetTextHighlights "Horacio Caden"`，留在 `pending` 等待平台清理后再结合高亮人审迁移。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_sdtu_ram_safehouse_rc9 --baseline $CheckedLayer --stock "$Core/data/campaign/rules.csv" --structured-jars $ReviewedJars --output $SdtuSafehouseOut
```

`sdPunExSayEconWar$text` 的 RC9 原文仅把 `transcendent  vision` 的双 ASCII 空格缩为单空格。沿用旧译并保留 `$hisOrHer`；规则里的 `RemoveOption` 仍只接收原选项 ID。[单字段复跑守卫](../../para_tranz/temporary_scripts/rule_econ_war_rc9.py) 使用正式四包整表回读，仅目标正文变化；17,847 行审计只更新该项处置。未做实机验证。

### Caden 通讯旧字段

四个弱舰队旧正文／选项字段在 RC9 中只留注释，两个旧选项字段由共用菜单替代，按 `not_loaded` 核销；数据层与写入回执不变。三端原生回放 12 个场景，选项 ID、胜出规则、后续动作及控制一致。两个改词正文保持待审，原文、旧译与候选逐键记录在 [Caden 留审表](data_migration_caden_review.tsv)，不写入数据层。

```powershell
./para_tranz/temporary_scripts/run_caden_native.ps1 -Core $Core -ReviewedJars $ReviewedJars -Baseline $CheckedLayer -Logs $NativeLogs
```

`$ReviewedJars` 直接包含四个正式 Jar，日志目录须尚不存在。尚待使用复制存档检查通讯文本和选项。

### 直接结束对话正文

`gaMeetingEnd`、`bairdIntro_outro2`、`sdtuMercSeeRao` 三条正文以[守卫](../../para_tranz/temporary_scripts/rule_direct_exit_rc9.py)隔离写入；九个规则桶及三端 13 个原生控制事件一致。`npcCommsDecline` 可能由旧存档或 Mod 发布，保留原文并逐键人审。全表回读仅三个显示字段变化，其他 673 个数据文件不变；尚待实机检查。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_direct_exit_rc9 --core $Core --baseline $CheckedLayer --baseline-audit $CheckedAudit --structured-jars $ReviewedJars --out-root $ExitOut
./para_tranz/temporary_scripts/verify_direct_exit_native.ps1 -Core $Core -ReviewedJars $ReviewedJars -Baseline $CheckedLayer -Candidate "$ExitOut/candidate" -Logs $NativeLogs
```

输出目录位于 TEMP，候选目录与日志目录须尚不存在。`$ReviewedJars` 直接包含四个正式 Jar。

### 通灵塔任务显示文本

[gaPZ 处置表](../../para_tranz/temporary_scripts/gapz_58_dispositions.tsv)保留 58 个旧键的逐项依据，其中 31 条正文和 2 条显示脚本经[守卫](../../para_tranz/temporary_scripts/rule_gapz_rc9.py)隔离写入，另 25 条保留人审。三端原生派发各 441 个控制事件一致，33 个目标显示变化和 25 个暂挂字段逐项核对；原生读取器回读 10,627 条规则，其他 673 个数据文件不变。尚需实机检查长文本、高亮和分支。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_gapz_rc9 --baseline $CheckedLayer --stock "$Core/data/campaign/rules.csv" --reviewed-jars $ReviewedJars --output $GaPzOut
./para_tranz/temporary_scripts/run_gapz_native.ps1 -Core $Core -ReviewedJars $ReviewedJars -Baseline $CheckedLayer -Candidate $GaPzOut -Logs $NativeLogs
```

`$ReviewedJars` 直接包含四个正式 Jar；输出与日志目录须位于隔离位置且尚不存在。

### Standfast 问候迁位与旧捐赠线核销

[Standfast 11 键处置台账](data_migration_standfast_dispositions.tsv)在 `14,200` 基底与正式四 Jar 上完成 3 项显示写入（`greetingStandfastDefault$text`、以及由 `greetingStandfastDiktat` 迁位到 `greetingStandfastSDcom` 的 `$text` 与 `$options`）与 8 项停用核销（`standfastResponseOfferArms`、`standfastOfferingOptionCheck`、`standfastOfferingAlreadyMade`、`standfastOfferingEnough`、`standfastGiveOffering` 对应旧字段均已随 `MarketCMD.assistVolturnInsurgents` 在 RC9 移除，以 `not_loaded` 结案）。仓库守卫 `verify_standfast_retirement` 与[便携重放脚本](../../para_tranz/temporary_scripts/rule_standfast_rc9.py)冻结 6 条旧捐赠规则及 5 个旧标识符、保留 `greetingStandfastSDcom$script` 的 `BeginConversation standfast`、45 条 RC9 VSDC 新规则原样以及共用退出菜单 `convOptionLeave` / `convOptionLeavePolite` / `convEndPolite`。随附 JRE 全表回读 10,627 条规则仅这 3 个字段变化，并通过[原生派发探针](../../para_tranz/temporary_scripts/VerifyStandfastDispatch.java)对照 4 个分支（非委任、辛达委任、Reynard、Orcus Rao）及 `PickGreeting` 顺序一致，同时实证委任分支的 `greetingStandfastSDcom$options`（`0:cutCommLinkPolite:切断通讯链接`）仅在 `PopulateOptions` `clearOptions` 重绘前短暂加入且后续菜单仍由 `PopulateOptions` 填充，其余 673 个数据文件不变，尚未实机。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_standfast_rc9 --baseline $CheckedLayer --audit-dir $CheckedAudit --stock "$Core/data/campaign/rules.csv" --reviewed-jars $ReviewedJars --rc8-core "game data" --output $StandfastOut
```

### 深渊异象 Elek 初访与任务承接对话（`gaDHOvisitElek*`）

[Elek 初访对话 31 条写入](../../para_tranz/temporary_scripts/rule_gadho_visit_elek_rc9.tsv)（29 条正文与 `gaDHOvisitElekAccept$script`、`gaDHOvisitElekAgainAccept$script` 两处 `AddTextSmall` 显示参数）在 `14,169` 基底与正式四 Jar 上隔离试写，保持相邻 `gaDHOending*` 零改。守卫冻结 9 个完整有序触发器桶（含 `gaDHOvisitElekHub` 7 条、`gaDHOvisitElekAltAskHub` 3 条与 `gaDHOvisitElekAltAboutPayCheck` 1 条）、143 条 `gaDHOvisitElek*` 见证行、`$shipOrFleet` 变量与 `AddTextSmall` 非显示控制命令（`$global.gaDHO_gotScanPackage = true`、`Call $global.gaDHO_ref updateStage`），并通过 [16 项逐键暂挂台账](../../para_tranz/temporary_scripts/rule_gadho_visit_elek_rc9_holds.tsv)记录了当时冻结的 `gaDHOvisitElekIntroz$options` 拆分（首访分支现已迁位写入）及 6 条改词（`HubSelA$text`、`HubSelA2$options`、`AgainDecline$text/$options`、`AltIntroA2b$text`、`AltNoPayment$text`、`AltNoPaymentLie$text`）、4 条多余右花括号（`AskPatron3$text`、`AltPayment100k$text`、`AltIntroBusiness$options`、`AltIntroBusiness100k$options`）、3 条仅作用正文的 `Highlight` 脚本（`AltIntroBusiness$script`、`AltIntroBusiness100k$script`、`AltAboutThatPayment$script`）以及目标被 `gaDHOabyssEndElekAltIntro3` 遮蔽不可达的 `gaDHOvisitElekAltIntroPiracyOutB$text`。随附 JRE 经正式四 Jar 原生全表回读 10,627 条规则仅这 31 格变化，并通过[原生派发探针](../../para_tranz/temporary_scripts/VerifyGaDhoVisitElek.java)在原版、基底与试写层对照 233 次派发、214 条渲染正文、2,202 个控制事件、6 条 `AddTextSmall` 与 26 项高亮一致，其余 673 个数据文件逐字节不变，重复回放零写入，尚未实机。

后续 `gaDHOvisitElekIntroz$options` 已由[迁位见证](../../para_tranz/temporary_scripts/elek_first_option_rc9.py)与审计守卫 `verify_elek_first_relocation` 接入 `gaDHOvisitElekIntroArrayFirst$options`（保留 `gaDHO_visitElekIntro2y` 动作 ID、默认优先级与 `$playerName` 变量）；`gaDHOvisitElekIntroMetz` 保持不变，改词后的 `gaDHOvisitElekIntroRejected$options` 仍留待重译。在含 `ZGRpreFirstVisitGreeting$text` 的合并基底上，随附 JRE 全表回读 10,627 条规则仅该选项字段变化，其余 673 个数据文件逐字节不变；三端受控回放对照 `first`、`met`、`rejected` 三条入场分流与 191 个控制事件一致，双次重放输出一致，未做实机验证。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_gadho_visit_elek_rc9 --baseline $CheckedLayer --stock "$Core/data/campaign/rules.csv" --structured-jars $ReviewedJars --output $GaDhoVisitElekOut
```

### 深渊异象任务结案与 Elek 汇报对话（`gaDHOending`）

[结案对话 38 条写入](../../para_tranz/temporary_scripts/gaDHOending_rc9_manifest.tsv)（32 条正文、5 条脚本显示参数与 1 条选项 `gaDHOendingAskRewardPostOptB$options`；参见[逐键台账](data_migration_gadho_ending_dispositions.tsv)）在 `14,131` 基底与正式四 Jar 上隔离试写，将 `gaDHOending*` 83 条规则与相邻的 `gaDHOvisitElek*`、`gaDHOabyssEnd*` 切开。守卫冻结全部 `AddCredits` 赏金与危险津贴实参、4 条退出规则（`$global.gaDHO_completed`、`updateStage`、`$ignorePlayerCommRequests` 及保持注释的 `#FireBest gaDHOendingLastWord`）、5 条不可达 `gaDHOendingLastWordA..E` 既有译文不重开、`gaDHOendingFoundFirst1` 正文与 `Highlight "威胁"` 成组迁移及 `ZGRpostGADHOconfrontOpt` 解锁控制字段；随附 JRE 经正式四 Jar 原生全表回读 10,627 条规则仅这 38 格变化，并通过[原生派发探针](../../para_tranz/temporary_scripts/VerifyGaDhoEndingRc9.java)在原版、基底与试写层对照 291 个原生控制事件一致且仅 38 个显示项差分（`stock == baseline != candidate`），其余 673 个数据文件逐字节不变，重复回放零写入，尚未实机（参见[控制冻结与切分台账](data_migration_gadho_ending_holds.tsv)）。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_gadho_ending_rc9 --baseline $CheckedLayer --stock "$Core/data/campaign/rules.csv" --structured-jars $ReviewedJars --output $GaDhoEndingOut
.\para_tranz\temporary_scripts\run_gadho_ending_native.ps1 -Core $Core -ReviewedJars $ReviewedJars -Baseline $CheckedLayer -Candidate $GaDhoEndingOut -Logs $GaDhoEndingLogs
```

[回放脚本](../../para_tranz/temporary_scripts/rule_options_relocated_rc9.py)只写 3 个 `options` 字段，反向恢复后整表字节一致，其他 673 个文件不变；重复回放零写入。两版原版加载器检查了 DevBar 加载状态、3 个选项的标签、ID、优先级和实际接收规则；RC9 另对佣兵身份与可聘状态作四组谓词对照。未执行派发后脚本或启动游戏。

```powershell
$Stock = "$Core/data/campaign/rules.csv"
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_options_relocated_rc9 --baseline $CheckedLayer --stock $Stock --rc8 original/data/campaign/rules.csv --donor localization/data/campaign/rules.csv --output $NewLayer
.\para_tranz\temporary_scripts\rule_options_relocated_rc9_native.ps1 -Rc8Core 'game data' -Rc9Core $Core -Layer $NewLayer
```

[Yaribay 的两条问话与四处待核](../../para_tranz/temporary_scripts/rule_yaribay_options_rc9.json)单独回放。原版、累计层及候选层的规则桶顺序和 113 个原生控制事件一致，实际对照中立声望门槛、Daud 转交状态、Reynard 首次与再次追问。674 个覆盖文件仅 `rules.csv` 的两格变化。未执行选项后续的剧情或 DEV 揭除隐藏动作，未实机。等待 Daud 的提醒已移入 `PopulateOptions`，有对峙抑制和三天冷却，不再带专用离开选项；旧离开标签 `#9806`（`YaribayFollowupNotDone$options`）现已按 `not_loaded` 正式核销（见下文），旧提醒正文与两个 DEV 字段继续保留 `pending`，未迁到无关的通用文本。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_yaribay_options_rc9 --baseline $CheckedLayer --stock $Stock --reviewed-jars $ReviewedJars --output $YaribayOut
.\para_tranz\temporary_scripts\rule_yaribay_options_rc9_native.ps1 -Core $Core -ReviewedJars $ReviewedJars -BaselineCsv "$CheckedLayer/overlay/data/campaign/rules.csv" -OverlayCsv "$YaribayOut/overlay/data/campaign/rules.csv"
```

[另五条 Fikenhild 与 Siyavong 旧正文](data_migration_siyavong_stonewall_dispositions.tsv)已定位但继续人审。复用的 RC9 规则 ID 可能承接另一条 RC8 正文，成员和非成员也改用共享文案：应保留 `$TitlePL`／`$titlePL` 的大小写和真实语境，不能按旧 ID 原样套译。两层原生回放核对 20 个场景、204 个控制事件和 14 个显示见证；未验证动态称谓在实机中的中文插值，也未改任何规则格或新增回执。

### 继续、离开与剧情回答的显示选项

[16 个字段](data_migration_rule_options_display16.tsv)的 18 个可见标签复用 RC8 译文。保留同一选项 ID、显式优先级、动态人名、注释、完整有序接收者和相关菜单分流。Ulmus 的第三项是注释，保持 RC9 原样。静态核对 Isirah 的首次点击仍走任务说明，ZGR 仍按原条件决定第八段选项，其他阶段回调和状态标志不变。用 RC9 的原版 `OptionAdder` 解析并验证 18 个标签、10 个直接派发查找和 3 种 ZGR 菜单状态；夹具没有执行规则脚本。合并层只改该批 `options` 字段，复跑零写入；未实机。

涉及市场快捷键、Daud 的后续信任分流、拾荒者买通或舰队状态、行星芯片、奖品获取的邻近选项仍分别待查。缺失显式优先级或改变动作集合的旧译不直接复制。

另有 [4 个单标签发布点](../../para_tranz/temporary_scripts/rule_options_single_display_rc9.tsv)：BFFI 的前往大教堂选项、Rao 的追问及两个开发测试菜单。核对准确的接收者、重复发布者与有序菜单，保留动作 ID、原优先级、动态人名、引号和开发前缀。全层只改 4 个 `options` 字段，复跑零写入。带 `#66` 的报价字段保持原样，待受理入口和报价逻辑独立核对。未执行剧情或开发菜单脚本。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_options_display_rc9 --baseline $PopulateOptionsOut --stock "$Core/data/campaign/rules.csv" --output $DisplayOptionsOut
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rule_options_single_display_rc9 --baseline $CustomBountyOut --stock "$Core/data/campaign/rules.csv" --output $SingleDisplayOut
```

### RC9 原文微调规则纯显示批次（42 正文 + 32 选项）

依据[正文裁定清单](../../para_tranz/temporary_scripts/rc9_rules_display_batch/text_exact_adjudication_58.json)与[选项裁定清单](../../para_tranz/temporary_scripts/rc9_rules_display_batch/options_adjudication_65.json)，在 Volturn 基线（`16,326` 条既有回执）上隔离试写 `42` 条 `$text`（严格沿用 canonical 旧译，保留变量、换行与 `OR` 边界）与 `32` 条 `$options`（保留 RC9 选项 ID、显式优先级、顺序、变量与行骨架，仅替换可见标签），共计 `74` 个纯显示字段。`49` 条留审（`33` 条选项 + `16` 条正文）与 `#4551`（`CMSNTextSuitedPart1_persean$text`）继续保留 `pending` 且不核销；既有的 `Volturn #1736/#1737/#1738`、`Elek #13089`、`ZGR #10036`、`2,039` 条首遍写入与 `changes.json` 保持不变。

审计守卫 `verify_batch_overlay` 已并入对账入口，经 `VerifyRc9DisplayBodyReadback` 完成原生 `10,627` 条规则三端全表回读（`stock→baseline` 11,238 格、`baseline→candidate` 74 格、`stock→candidate` 11,312 格），`674` 个覆盖文件仅 `rules.csv` 改动且逆向还原字节一致；全量对账共 `17,847` 行、`16,400` 回执、`16,396` 条 `verified_write`、`34` 条既有核销与 `1,417` 条 `pending`（`changed_source` 降至 `249`）。未做集中实机遍历。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_rules_display_batch.replay --output $DisplayBatchOut
```

`$DisplayBatchOut` 须为 `TEMP` 下尚不存在的新目录，自动读取当前 live 数据、审计、USE 与正式四 Jar 指针并校验输入指纹不漂移。

### RC9 同源规则正文前 40 项隔离审查（9 试写 + 31 留审）

依据[40 项同源正文裁定清单](../../para_tranz/temporary_scripts/rc9_rules_display_text40/adjudication_40.json)，从 `same_key_same_source_candidate` `$text` 组按零基索引升序审查前 40 项（排除 `#498/#871/#4551/#12908`），在 74 批基线（`16,400` 条既有回执）上仅隔离试写 `9` 条 `$text`：零基 `#806`、`#807` 严格沿用 canonical 旧译，`#493`、`#844`、`#846`、`#1000`、`#1008`、`#1009`、`#1011` 仅按唯一规则对齐敬称变量大小写。其余 `31` 项因含未闭合花括号、混合变量大小写或变量计数不等继续保留 `pending` 且不核销；既有的 `#498/#871/#4551/#12908`、`Volturn #1736/#1737/#1738`、`Elek #13089`、`ZGR #10036`、`74` 批写入、`2,039` 条首遍写入与 `changes.json` 保持不变。

审计守卫 `verify_text40_overlay` 已并入对账入口，经 `VerifyRc9DisplayBodyReadback` 完成原生 `10,627` 条规则三端全表回读（`stock→baseline` 11,312 格、`baseline→candidate` 9 格、`stock→candidate` 11,321 格），并由 `VerifyRc9Text40Probe` 在三端执行 `22` 组原生派发与高亮渲染对照（`502` 条加载期同形变量告警、控制事件、选项 ID、小字与内存赋值均一致）；`674` 个覆盖文件仅 `rules.csv` 改动且逆向还原字节一致；全量对账共 `17,847` 行、`16,409` 回执、`16,405` 条 `verified_write`、`34` 条既有核销与 `1,408` 条 `pending`（`same_key_same_source_candidate` 降至 `653`）。未做集中实机遍历。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_rules_display_text40.replay --output $Text40Out
```

`$Text40Out` 须为 `TEMP` 下尚不存在的新目录，自动读取当前 live 数据、审计、USE 与最新正式四 Jar 指针并校验输入指纹不漂移。

### RC9 同源规则选项 20 项专项审查（8 试写 + 3 核销 + 9 留审）

依据[20 项同源选项专项复核](data_migration_rule_options_review20.md)、[20 项逐键处置台账](data_migration_rule_options_review20.tsv)与[8 键候选表](../../para_tranz/temporary_scripts/rc9_rule_options_review20/isolated_8_candidates.tsv)，在 `text40` 基线（`16,409` 条既有回执）上对 `review_rule_action_or_markup` `$options` 组 20 个指定旧键执行分流：隔离试写 `8` 项 `$options`（`#1358`、`#2089`、`#2634`、`#2645`、`#8062`、`#11610`、`#13109`、`#13112`，原样保留 `#` 注释行、选项 ID、优先级与末尾换行，清理 `#2634/#11610/#13109/#13112` 中渲染器会原样显示的孤立 `}`）；将原规则仍加载但 `$options` 格全为 `#` 注释的 `3` 项（`#8129` `gaIntro2returnSeb7$options`、`#10941` `sdtuCadenAgentMacarioLieB$options`、`#11404` `kpZigguratSel$options`）核销为 `not_loaded`（不写入回执，保持规则控制字段与注释格原样）；其余 `9` 项（`#4502`、`#4629`、`#4713`、`#4846`、`#5572`、`#7371`、`#7374`、`#9089`、`#9226`）继续保留 `pending`。既有的 `text40` `9` 条正文写与 `31` 条留审、`Volturn #1736/#1737/#1738`、`Elek #13089`、`ZGR #10036`、`74` 批写入、`2,039` 条首遍写入与 `changes.json` 保持不变。

共享审计入口 `audit_rc9_data_dispositions.py` 同时保留 `verify_text40_overlay`、`verify_review20_options_overlay` 与 `verify_comment_only_options_retirement`。经 `VerifyRc9DisplayBodyReadback` 完成原生 `10,627` 条规则三端全表回读（`stock→baseline` 11,321 格、`baseline→candidate` 8 格、`stock→candidate` 11,329 格），并由[原生探针](../../para_tranz/temporary_scripts/rc9_rule_options_review20/Verify20OptionsNative.java)实测 `3` 条纯注释规则 `getOptions() == []`、`#13109/#13112` `Highlight "100k"` 仅作用于 `TextPanelAPI`、`#4713` 开发者模式门控及 `#2089/#2634/#2645/#7371/#7374/#11610` 事件与脚本不变量（`502` 条加载期同形变量告警一致），`2` 组正控（逆向还原字节一致、重放幂等 0 写）与 `18` 组负控全数通过。`674` 个覆盖文件仅 `rules.csv` 改动 `8` 格；全量对账共 `17,847` 行、`16,417` 回执、`16,413` 条 `verified_write`、`37` 条其他关闭（`27 not_loaded + 9 covered_alias + 1 retain_rc9`）与 `1,397` 条 `pending`（`review_rule_action_or_markup` 降至 `443`、`same_key_same_source_candidate` 保持 `653`、`changed_source` `249`、`missing_key` `52`）。未运行完整客户端。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_rule_options_review20.replay --output $Review20Out
```

`$Review20Out` 须为 `TEMP` 下尚不存在的新目录，自动读取当前 live 数据、审计、USE 与最新正式四 Jar 指针并校验输入指纹不漂移。

### RC9 同源规则正文第二组 40 项隔离审查（4 试写 + 36 留审）

依据[第二组 40 项复核说明](data_migration_rule_text_second40_note.md)与[40 项逐键证据台账](data_migration_rule_text_second40_evidence.tsv)，紧接首组 40 项（`#493–#1053`）之后从 `same_key_same_source_candidate` `$text` 组按零基索引升序审查 `40` 项（`#1073–#2356`），在 `review20` 基线（`16,417` 条既有回执）上隔离试写 `4` 条 `$text`（`#1211` `customsInspectionResultToll$text`、`#1212` `customsInspectionResultTollFine$text`、`#1677` `lppEnding4d$text`、`#2132` `lppHesperusBarEventSel$text`），严格沿用 canonical 旧译并保持 `$tollAmount` 两侧空格、控制字段与备注不变。其余 `36` 项继续保留 `pending` 且不核销：其中 `8` 项与既有暂挂重合、`7` 项缺代词中文省译后续候选（`#1959`、`#1969`、`#2249`、`#2271`、`#2308`、`#2310`、`#2316`）仍受 `check_rule_text` 严格变量计数守卫拦截而暂缓（不全局放宽守卫）、另 `21` 项含脏标记、`oO0o` 标点边界失效或语义／代词陷阱继续留审。既有的 `text40`（`9` 写入／`31` 留审）、`review20`（`8` 写入／`3` `not_loaded`／`9` 留审）、`Volturn #1736/#1737/#1738`、`Elek #13089`、`ZGR #10036`、`74` 批写入、`2,039` 条首遍写入与 `changes.json` 完整保留。

共享审计入口 `audit_rc9_data_dispositions.py` 同时保留 `verify_text40_overlay`、`verify_second40_text_overlay`、`verify_review20_options_overlay` 与 `verify_comment_only_options_retirement`。经 `VerifyRc9DisplayBodyReadback` 完成原生 `10,627` 条规则三端全表回读（`stock→baseline` 11,329 格、`baseline→candidate` 4 格、`stock→candidate` 11,333 格），并由[原生探针](../../para_tranz/temporary_scripts/rc9_rules_display_text_second40/VerifyRc9Second40Probe.java)执行 `12` 组原生派发与 `oO0o` 高亮渲染正控对照（`502` 条加载期同形变量告警、控制事件、选项 ID、小字与内存赋值均一致），另以 `2` 组正控（逆向还原字节一致、重放幂等 0 写）与 `18` 组负控（含 `#1580/#1582/#1416/#2353` 高亮或控制边界、7 项省译不放宽与 `review20` 3 项核销键不可写回）验证守卫有效。`674` 个覆盖文件仅 `rules.csv` 改动 `4` 格；全量对账共 `17,847` 行、`16,421` 回执、`16,417` 条 `verified_write`、`37` 条其他关闭（`27 not_loaded + 9 covered_alias + 1 retain_rc9`）与 `1,393` 条 `pending`（`same_key_same_source_candidate` 降至 `649`、`review_rule_action_or_markup` `443`、`changed_source` `249`、`missing_key` `52`）。未运行完整客户端。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_rules_display_text_second40.replay --output $Second40Out
```

`$Second40Out` 须为 `TEMP` 下尚不存在的新目录，自动读取当前 live 数据、审计、USE 与最新正式四 Jar 指针并校验输入指纹不漂移。

### Yaribay 旧等待提醒退出选项核销（#9806 `not_loaded`）

依据[Arroyo/Dolos/Yaribay 9 键证据表](data_migration_rule_missing_arroyo_dolos_yaribay.tsv)与 `second40` 基线（`16,421` 条既有回执），将零基 `#9806` `rules.csv#YaribayFollowupNotDone$options` 正式核销为无回执 `not_loaded`：RC8 旧规则为不调用 `PopulateOptions` 的 `PickGreeting`，RC9 已整行删除且全 RC9 674 个数据文件与四份 Jar 均无引用；新承接规则 `HorusPostGAATGnoDealNag` 保留空 `options` 与三天冷却（`$buggedAboutNoDeal = true 3`），离开选项统一由已入库的通用 `PopulateOptions` 规则 `convOptionLeave`（`100:cutCommLink:切断通讯链接`）与 `convOptionLeavePolite`（`100:cutCommLinkPolite:切断通讯链接`）提供。本次仅更新审计核销，不写新词条回执，候选 `674` 个 overlay 文件、`16,421` 条回执文件与 `changes.json` 均与 `second40` 基线逐字节一致；同证据表中其余 `6` 条迁位待审与 `2` 条 DEV 重构继续保留 `pending`。

共享审计入口 `audit_rc9_data_dispositions.py` 同时保留 `verify_text40_overlay`、`verify_second40_text_overlay`、`verify_review20_options_overlay`、`verify_comment_only_options_retirement` 与新增的 `verify_yaribay_followup_not_done_retirement`。经 `VerifyRc9DisplayBodyReadback` 完成原生 `10,627` 条规则全表回读（`stock→candidate` `11,333` 个历史显示差分保持不变），并由[原生探针](../../para_tranz/temporary_scripts/rc9_yaribay_followup_not_done/VerifyYaribayFollowupNotDoneNative.java)在 RC9 原版、基线与候选三端实测 `YaribayFollowupNotDone` 全桶不加载、`HorusPostGAATGnoDealNag$options` 为空、两条通用退出分支真实派发、对峙抑制与四条 `HorusGreeting*` 变体（`502` 条加载期同形变量告警与控制轨迹三端一致），`1` 组正控与 `8` 组负控（含凭空回执、新格长出退出项、旧行回归及泛用退出/新正文未持回执改写）全部通过。全量对账共 `17,847` 行、`16,421` 回执、`16,417` 条 `verified_write`、`38` 条其他关闭（`28 not_loaded + 9 covered_alias + 1 retain_rc9`）与 `1,392` 条 `pending`（`same_key_same_source_candidate` `649`、`review_rule_action_or_markup` `443`、`changed_source` `249`、`missing_key` 降至 `51`）。未运行完整客户端。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_yaribay_followup_not_done.replay --output $Yaribay9806Out
```

`$Yaribay9806Out` 须为 `TEMP` 下尚不存在的新目录，自动读取当前 live 数据、审计、USE 与最新正式四 Jar 指针并校验输入指纹不漂移。

### RC9 同源规则正文第三组 40 项隔离审查（12 试写 + 28 留审）

依据[第三组 40 项复核说明](data_migration_rule_text_third40_note.md)与[40 项逐键证据台账](data_migration_rule_text_third40_evidence.tsv)，紧接第二组 40 项（`#1073–#2356`）之后从 `same_key_same_source_candidate` `$text` 组按零基索引升序审查 `40` 项（`#2485–#4083`），在 `#9806` 基线（`16,421` 条既有回执、`28` 条 `not_loaded`）上隔离试写 `12` 条 `$text`：其中 `8` 项（`#2514`、`#2522`、`#3001`、`#3011`、`#3150`、`#3249`、`#3255`、`#3431`）严格沿用 canonical 旧译并保持 `#3150` ` 50,000 ` 两侧空格与控制字段不变；另 `4` 项（`#4054`、`#4055`、`#4056`、`#4070`）仅按既有称谓大小写唯一对齐规则修正 `$hisOrHer -> $HisOrHer` 或 `$heOrShe -> $HeOrShe`。其余 `28` 项继续保留 `pending` 且不核销：其中 `2` 项（`#2889`、`#3669`）与既有暂挂重合、`7` 项缺代词中文省译后续候选（`#2502`、`#2551`、`#2581`、`#2612`、`#2617`、`#2619`、`#3870`）仍受 `check_rule_text` 严格守卫拦截而暂缓（不放宽守卫）、另 `19` 项含脏花括号与中文标点边界失效、`oO0o` 高亮目标失配（`#3168`、`#3781`）或混用变量大小写／语义误译继续留审。既有的 `#9806`（`not_loaded`）、`second40`（`4` 写）、`review20`（`8` 写 / `3` `not_loaded`）、`text40`（`9` 写）、`74` 批、`2,039` 条首遍写入与 `changes.json` 完整保留。

共享审计入口 `audit_rc9_data_dispositions.py` 同时保留 `verify_text40_overlay`、`verify_second40_text_overlay`、`verify_review20_options_overlay`、`verify_comment_only_options_retirement`、`verify_yaribay_followup_not_done_retirement` 与新增的 `verify_third40_text_overlay`。经 `VerifyRc9DisplayBodyReadback`（基于 `rc9-mtf8-formal-0985-20261211-203500/bundle/formal/reviewed/starfarer_obf.jar`）完成原生 `10,627` 条规则三端全表回读（`stock→baseline` `11,333` 格、`baseline→candidate` `12` 格、`stock→candidate` `11,345` 格），并由[原生探针](../../para_tranz/temporary_scripts/rc9_rules_display_text_third40/VerifyRc9Third40Probe.java)执行 `23` 组三端原生正控对照（`502` 条加载期同形变量告警、控制事件、选项 ID、小字与内存赋值均一致，`#3150` `oO0o` 精确命中 `[50,000, 50,000]`）、`14` 组独立预览副本 `followup` 省译验证（与正式候选隔离）、`2` 组正控（逆向还原字节一致、重放幂等 `0` 写）与 `30` 组负控（含 `#3781/#3168/#3163/#3164/#2570/#2696/#2703/#3197/#3213/#3669/#2889`、`7` 项省译不放宽、混用大小写、`review20` `3` 项核销键及 `#9806` / `HorusPostGAATGnoDealNag$options` 守卫）全部通过。`674` 个覆盖文件仅 `rules.csv` 改动 `12` 格；全量对账共 `17,847` 行、`16,433` 回执、`16,429` 条 `verified_write`、`38` 条其他关闭（`28 not_loaded + 9 covered_alias + 1 retain_rc9`）与 `1,380` 条 `pending`（`same_key_same_source_candidate` 降至 `637`、`review_rule_action_or_markup` `443`、`changed_source` `249`、`missing_key` `51`）。未运行完整客户端。

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_rules_display_text_third40.replay --output $Third40Out
```

`$Third40Out` 须为 `TEMP` 下尚不存在的新目录，自动读取当前 live 数据、审计、USE 与最新正式四 Jar 指针并校验输入指纹不漂移。
