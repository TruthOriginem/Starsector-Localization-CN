# RC9 技能范围与舰壳称谓隔离候选

重放时读取当前 DATA 和 FORMAL，只读核对 RC8 原文、旧译、RC9 原版和 DATA 基线。清单覆盖 14 个技能范围字段及 5 个舰壳称谓，18 项沿用旧译试写；`neural_link.skill$.scopeStr` 的旧译含“船插”，留审并保持原文。逐项原文、译文和处置见 `dispositions.tsv`，可执行清单见 `manifest.py`。

在仓库根运行 `uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_unmapped_skill_skin19.replay --output <TEMP下不存在的目录>`。脚本只读现有指针和输入，输出独立候选，不修改 localization 或主台账。基线 DATA 为 674 文件，候选为 685 文件；新增 11 个技能字段覆盖文件，修改 5 个已有舰壳文件，其余 669 个基线文件逐字节不变。17,847 项 DATA 审计及 12,518 项 Jar 台账均无 19 个目标键，5 个舰壳既有 15 个同文件映射字段保留。逐字段核对、逆向还原和幂等检查均通过；留审项同时精确核对三份源值。

RC9 加载器会合并资源根目录中的技能数组。完整复制 `.skill` 到覆盖层会重复追加 effectGroups；候选技能文件因此只含目标标量字段。原生回放使用 RC9 Java、正式审校 Jar 和真实 SpecStore/舰壳加载器，按 SpecStore 顺序先加载武器，再加载舰壳；只对颜色等 UI 环境使用最小代理。输出目录的 `native-verify.log` 保留完整输出：12 个技能显示范围、4 个基础舰壳、5 个皮肤的图鉴标题与舰船变体读回均通过，技能效果与原版一致，留审项仍为英文。此为原生类加载与读回探针，未启动游戏或进行实机测试。

加载器对 `flare` 和 `module_hightech_decor` 在三组读回中均记录缺少 ship_data 行，探针继续完成。既有 DATA 基线的 5 个皮肤在原生读取时已经出现内置插件重复，日志列出原版与基线；本候选与基线比较，插件列表及武器配置保持不变。修复该既存问题前，不将本候选合入 live DATA，也不扩充平台共享映射。

单元与负向控制：`uv run --project para_tranz --locked python -X utf8 -m unittest para_tranz.temporary_scripts.rc9_unmapped_skill_skin19.test_skill_skin19`，10 项通过。游戏、存档、平台、远端、旧 TEMP 和 live 指针未写入。