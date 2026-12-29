# AGENTS.md

《远行星号》中文汉化项目。发布与参与方式见 [README](README.md)，工具目标版本见 [GAME_VERSION](para_tranz/version.py)。0.98.5a-RC10 迁移已完成，记录和决策见 [#113](https://github.com/TruthOriginem/Starsector-Localization-CN/issues/113) 及其子任务中。

**当前版本边界：** `ss`、正式快照和汉化文本均对应 0.98.5a-RC10，词条格式为 v3。仅使用正式项目 3489 的导出更新快照。

## 工作区与命令

`ss_tool/` 编排命令、同步和构建；`para_tranz/` 保存快照、映射、文件解析器和共享规则。依赖方向为 `ss_tool` → `para_tranz`。

- 在仓库根目录用 uv 和 Python 3.14.x。依赖变更同步提交 `pyproject.toml` 和 `uv.lock`。文本使用 UTF-8：PowerShell 指定 `-Encoding UTF8`，Python 使用 `-X utf8`，Java 使用 `-Dfile.encoding=UTF-8`，编译指定 `-encoding UTF-8`。
- `ORIGINAL_GAME_FOLDER` 指向仓库外含 `starsector-core/` 的只读原版根目录。不要在原版安装、调试或写入，不能用预处理 Jar 代替原版，也不能从待检副本自动更新 `packaging/stock/` 的受信清单。
- `uv run ss` 打开中文菜单，命令细节见[管理员指南](docs/paratranz/tut_admin.md)。`search '关键词'` 搜索本地快照；`export` 只生成独立目录；`extract` 从已审核映射补一条本地 Jar 空译。
- `sync` 仅在获准后手动运行，`--from-dir` 同样会更新 `para_tranz/output/` 和 `localization/`。操作前保存本地修改，完成后检查两处 `git diff`。校验失败立即停止，修正后再同步，不得绕过校验。
- 不提交凭据、平台备份、原版、预处理或汉化成品 Jar。构建输出在 `build/`，安装包在 `dist/`。

## 平台与词条

- [正式项目 3489](https://paratranz.cn/projects/3489) 和演练项目 `21794` 分开操作。平台读写均须明确授权，包括 `entries` 预览。写入前备份，更新使用安全增量模式，保留沿用词条的 ID、历史和评论。新词条交管理员确认；`entries` 仅处理日常补词和已确认误建的空项。
- 清理 ParaTranz 时，只有旧版本才适用的词条暂留平台，注明最后适用版本，不进有效快照。当前版本确认不需要的词条（含开发、调试选项和日志专用文本）从提取范围、快照和平台直接删除，不用隐藏或退役标记代替删除。逐项核对用途、文件、完整键和平台 ID，按 ID 删除后回读核验。Jar 稳定编号仍永久退役。
- 正式迁移按[人工迁移手册](docs/paratranz/migration.md)执行，读取、导出、写入、评论和恢复均只用 `jnxyp-agent`。不得复用演练项目的文件 ID、词条 ID 或回执。仅署名或贡献统计变化不阻塞；旧历史或评论缺失、错位或无法核实时停止。
- 所有有效词条都要校验。状态 0 保留草稿，生成时使用目标版本原文；非空草稿命中不可拆分的联审组时整组回退。其他状态的非空译文照用。空译仅在状态 1、5 写入空串，其余回退原文。
- 非 Jar 提取见 [映射配置](para_tranz/para_tranz_map.json)。Jar 编号、绑定与联审见 [v3 校验](para_tranz/jar_v3/README.md)。补映射前核实原版调用路径、用途、同文不同位置及非显示引用，不能只凭常量号或同文决定写入。

## 构建与分支

- 在干净检出运行 `uv run ss build` 或 `uv run ss package`，均从源码构建，不自动同步。上游更新或 rebase 后，即使无冲突或仅版本号变化，也须重新执行[完整 Jar 管线](jar_pre_processing/README.md)并核对结果。独立补丁分支按对应构建说明执行。
- 禁止手动合并 Jar、替换或移植 `.class` / ZIP 条目、拼接或沿用任一侧旧 Jar。先解决源码、配置和映射冲突，再重新生成。
- `fonts/` 存放字体素材，`packaging/` 存放安装器和原版清单。同一提交用 `--font` 选择 `lantinghei`、`simsong`、`zongyi`，默认 `all`。包内 `branch` 分别为 `master`、`font-simsong`、`font-zongyi`，无需切换分支。
- 日常开发以 `master` 为基线。`0.98` 标签保留旧版主线。`legacy-097-*` 和 `legacy-098-*` 仅供存档，除非用户明确点名，批量操作均排除这些分支。常规构建不引入 `legacy-098-startup-optimization` 的动态字体、中文输入法或启动优化。

## 离线检查

新检出先运行 `uv sync --locked` 和 `uv run --locked pre-commit install --config para_tranz/.pre-commit-config.yaml --allow-missing-config`。提交前按改动范围运行 [CI 检查](.github/workflows/paratranz-check.yml)，提交说明使用中文。

```powershell
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked ty check
uv run --locked python -B -X utf8 -m unittest para_tranz.csv_loader.test_preserve
uv run --locked python -B -X utf8 -m unittest discover -s tests -t .
uv run --locked python -B -X utf8 -m unittest discover -s para_tranz/jar_loader/test -t .
uv run --locked python -B -X utf8 -m unittest discover -s para_tranz/jar_loader/integration -t .
```

原版核对（`uv run --locked ss check --full`）、全量导入、构建和安装测试须单独验收。
