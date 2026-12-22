# RC9 规则正文第六组核对

[逐键证据](data_migration_rule_text_sixth40_evidence.tsv)记录 canonical 零基索引大于 5765 的前 40 条 `same_key_same_source_candidate`、`pending` 的规则正文。每行保留原文、旧译、RC9 与 DATA 的正文，以及四端触发器、条件、选项和脚本；变量计数区分大小写。JSON 转义保留控制字符和潜在非 UTF-8 字节。

核对时 DATA 和 AUDIT 指向 `rc9-ga-decline-merge-ccb95546`，USE 指向 `starsector-rc9-use-audit-863c4949`，FORMAL 指向 `rc9-xp-formal-111e78d7-7b683554/bundle/formal`。读取前后指针一致。实际 RC9 原版 `data/campaign/rules.csv` 与 DATA 的 stock 文件逐字节相同；40 条的 RC8 原文、旧译、RC9 原文和 DATA 正文分别与盘点对应，所检查字段无无法按 UTF-8 解码的字节。RC8 原版与 RC9 的同规则触发器、条件、选项、脚本一致。前五组证据清单和 DATA 写入回执均无本组精确旧键重叠。

40 条均留审：35 条旧译的变量拼写或次数不同，3 条含守卫拒绝的控制标记。另两条通过正文静态守卫，但 `#6065` 的脚本要求高亮 `Alpha Site`、`#6067` 要求高亮 `Project Ziggurat`，两处旧译均没有对应英文短语；`#6065` 的上下文剥离描述也须译审核对。此处不修改高亮参数或旧译，也不推断其他变量和脚本的安全性。

本批未生成候选层或新增回执，未执行全量重审、原生回读、负控或客户端测试；上述静态核对不构成发布验证。相关原文、旧译与控制字段见逐键台账，留审原因给出当前阻塞点，并非所有潜在问题的穷举。
