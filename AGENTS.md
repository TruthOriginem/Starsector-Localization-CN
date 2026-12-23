# AGENTS.md

本文件给 Codex / Claude Code 等代码代理提供仓库级工作指引。面向用户和译者的完整说明请优先参考 [README.md](README.md)。

## 项目概况

本仓库是《远行星号》中文汉化项目。正式发布版本见 [README.md](README.md)，工具处理的游戏版本见
[ss_tool/stock.py](ss_tool/stock.py)。迁移任务、进度和决策统一维护在 [#113](https://github.com/TruthOriginem/Starsector-Localization-CN/issues/113) 及其子任务中。

## 目录与数据边界

- `ORIGINAL_GAME_FOLDER` 指向仓库外只读原版根目录，包含 `starsector-core/`。不在原版上安装、调试或写入结果。
- `para_tranz/output/` 是当前有效词条快照，`localization/` 存放汉化文本和覆盖素材。同步前保存本地修改，完成后检查两个目录的 `git diff`。
- `para_tranz/para_tranz_map.json` 配置非 Jar 提取；`para_tranz/jar_v3/` 管理稳定身份、绑定及联审组；`jar_pre_processing/` 是 Java 工程。
- `fonts/` 保存共用和分字体素材，`packaging/` 保存安装器源码、打包工具和原版清单。`build/`、`dist/` 为本地输出。
- 不要直接编辑 `game data/`、`original/`、`original.old/`、`localization.old/` 等历史输入，除非任务明确要求。预处理 Jar 不等同于游戏原版。
- 不提交凭据、平台备份、原版、预处理或汉化成品 Jar。不要根据待检查副本自动更新已确认的原版清单。

## 编码和命令

- 默认使用 UTF-8。PowerShell、Python、Java 命令涉及中文文件时必须显式避免本地编码乱码。
- Python 命令优先使用 `python -X utf8 ...`（或本地实际可用的 Python 3 解释器）或显式 `encoding='utf-8'`。
- Java 命令优先使用 `-Dfile.encoding=UTF-8`；编译时使用 `-encoding UTF-8`。
- Windows PowerShell 中读写文本文件时使用 `-Encoding UTF8`。

## 常用命令

在仓库根目录使用 uv 和 Python 3.14.x，依赖变化同步提交根目录 `pyproject.toml` 和 `uv.lock`。

```powershell
uv sync --locked
uv run --locked ss --help
uv run --locked ss check
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked ty check
uv run --locked python -B -X utf8 -m unittest discover -s tests -t .
uv run --locked python -B -X utf8 -m unittest discover -s para_tranz/jar_loader/test -t .
uv run --locked python -B -X utf8 -m unittest discover -s para_tranz/jar_loader/integration -t .
```

- `uv run ss` 打开中文菜单。各子命令的输入和副作用见[管理员指南](docs/paratranz/tut_admin.md)。`sync` 仅在授权后手动运行，`--from-dir` 同样会更新工作区。`export` 只生成独立目录。
- 新检出在根目录运行 `uv run --locked pre-commit install --config para_tranz/.pre-commit-config.yaml --allow-missing-config`。手动检查使用 `uv run --locked pre-commit run --config para_tranz/.pre-commit-config.yaml --all-files`。
- [CI](.github/workflows/paratranz-check.yml) 运行离线回归。全量导入、原版核对、构建和安装测试须单独验收。提交前做相关验证，提交说明使用中文。

## 词条与 Jar

- [ParaTranz 项目 3489](https://paratranz.cn/projects/3489)。平台读写需要明确授权；上传前备份、使用安全模式，保留词条 ID、历史和评论，禁止删除旧记录。新词条交管理员确认。
- 按[人工迁移手册](docs/paratranz/migration.md)执行正式迁移，所有平台操作（含读取、导出及评论）只用 `jnxyp-agent`。禁止复用演练项目的文件 ID、词条 ID 和回执。仅最后编辑者署名或贡献统计变化不阻塞；旧历史或评论缺失、错位或无法核实时停止。
- 查找现有词条用 `uv run ss search '关键词'`。补充 Jar 映射前核实原版调用路径、用途、同文不同位置与非显示引用，不得仅凭常量号或原文相同决定写入。参见 [v3 校验](para_tranz/jar_v3/README.md)。
- 所有当前词条都参与校验。状态 0 保留草稿，生成时使用目标版本原文；非空草稿涉及不可拆分的联审组时整组回退。其他状态的非空译文照用。空译仅在状态 1、5 时写入空串，其他状态回退原文。导入校验失败立即停止后续流程，待问题修正后再同步，禁止绕过校验。
- 在干净检出运行 `uv run ss build` 或 `uv run ss package`，均从源码构建，不自动同步。上游更新或 rebase 后，即使没有冲突或只更新版本号，也要重新执行完整 Jar 管线并核对结果。独立补丁分支遵循对应分支的完整构建说明。
- 禁止手动合并 Jar，包括逐个合并、替换或移植 `.class` / ZIP 条目，以及拼接上下游 Jar。先解决源码、配置和映射冲突，再重新生成；不能沿用某一侧旧 Jar。

## 分支和字体

- 同一提交用 `--font` 选择 `lantinghei`、`simsong`、`zongyi`，默认 `all`。包内 `branch` 分别为 `master`、`font-simsong`、`font-zongyi`，不需要切换分支。
- `startup-optimization` 是独立实验分支，常规构建不引入其动态字体、中文输入法或启动优化。
- `legacy-097-miko`、`legacy-097-miko-j23`：**仅存档**的 0.97 历史分支，不再维护。今后“所有分支”等批量操作默认不包含这两个分支，包括同步、版本更新、rebase / merge、重建、测试、推送、部署和打包；只有用户明确点名要求处理历史分支时才操作。

## 参考链接

- [译者指南](docs/paratranz/tut_translator.md)、[译文格式规范](docs/paratranz/format_standard.md)
- [Jar 构建说明](jar_pre_processing/README.md)、[非标准 JSON 解析设计](para_tranz/json_loader/DESIGN.md)
