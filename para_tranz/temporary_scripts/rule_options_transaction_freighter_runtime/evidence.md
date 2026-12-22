# RC9 交易 #63：贵族联系人货船选项

批准清单 `rule_options_transaction_freighter_rc9.tsv` 只含
`rules.csv#hmdfLookAtFreighterAristo$options`。两个标签分别写入
`以 $hmdf_price 星币买下这艘货船`、`婉拒`。选项动作、顺序和变量不变。

- `hmdf_start` 和 `hmdf_look` 各保留贵族与通用候选。贵族条件为 `$voice == aristo`；查看时调用 `showShip`，随后执行 `DoCanAffordCheck $hmdf_price contact_accept false`。
- `contact_accept` 仍命中 `contactMissionAcceptGeneric`，执行接受回应和联系人 hub，再派发 `ContactPostAccept`。`hmdfPostAccept` 在 `$missionId == hmdf` 时执行 `RemoveCommodity credits $hmdf_price`、`AddShip $hmdf_member`，之后调用声望／联系人处理并返回列表。
- `contact_decline` 仍命中 `contactMissionDeclineGeneric`，显示拒绝回应，返回列表，不进入扣费或加船后继。

## 随附 JRE 离屏复验

以 Windows 原版 RC9 安装目录、PATH 上的 JDK 17、已有 ASM / ASM Tree 9.7.1 为输入。启动的只是 Java 测试进程，所有生成文件在 TEMP。它装载原版 `A`、`Rules`、`Memory`、`FireBest` 及实际检查、扣费和加船命令，并从 `HandMeDownFreighter.create` 抽取真实定价尾段。Extended 标志、船型样本、UI、联系人 hub 和声望端点用进程内替身；保留完整的本选项直接候选与三个后继规则桶。标签从原版 CSV 与实际批次输出读取，变量插入和按钮状态在面板替身中记录。`-Xverify:none` 仅用于测试 classpath 覆盖，不改游戏启动参数或 Jar。

20 个场景通过：两种语言 × 两种模式 × 每种五个场景。样本价格普通 12,000、Extended 77,000。余额 `P−1`、`P−0.5` 时禁用购买；`P`、`P+1` 时启用。购买只扣一次 `P`，交付预览的同一个船对象一次；拒绝（含可购买时主动拒绝）无扣费、加船或声望调用。只证明上述隔离路径，不覆盖完整战役任务生成、实际界面渲染、存档注册或声望变化。

## #66 保持暂挂

`lptOfferTextBarRich` 保持 RC9 的 `Accept / Decline`。此前隔离验证确认 `$lpt_targetEntityName != Tartessus` 在值缺失时为真、显式 `Tartessus` 时为假；这个谓词用于非市场一次性分支，市场完成分支不用它。仍未验证完整战役中 Tartessus 到港的实际分支和该变量的真实值（含缺值）。复核时记录接取／拒绝、到港首次匹配规则、动作 ID、实际变量值、完成标志及到账一次；不要手工补变量，也不要从显示名推定变量值。本批不写入此项。
