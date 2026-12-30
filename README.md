# Starsector-Localization-CN

《远行星号》中文汉化项目。主分支 `master` 和 [ParaTranz 正式项目](https://paratranz.cn/projects/3489) 当前对应游戏版本 **0.98.5a-RC10**。

[参与汉化](#参与汉化) · [翻译指南](docs/paratranz/tut_translator.md) · [译文格式规范](docs/paratranz/format_standard.md) · [术语参考表](https://paratranz.cn/projects/3489/terms)

## 下载汉化

汉化包下载和安装说明请查看[远星论坛](https://www.fossic.org/)的发布帖。安装前请核对游戏版本并备份配置。不要将 GitHub 源码压缩包直接覆盖到游戏目录。

## 参与汉化

想参与翻译或提出建议，请先添加 **议长** 为 QQ 好友（553816216），或申请加入 QQ 群 **788249918 汉化顾问团**，再申请加入 ParaTranz 项目。
申请入群时**请注明你的来历和英语水平**，英语水平需达到 **CET6** 或更高。

申请通过后，请参照[翻译指南](docs/paratranz/tut_translator.md)在 ParaTranz 上参与翻译。只翻译上下文首行为 `版本：0.98.5a-RC10/v3` 的词条。看到「关联词条组」时，点击五位编号即可查看同组词条，一起核对译法。

## 维护工具（Windows）

日常维护以 `master` 为基线。三种字体均从同一提交构建，用 `--font` 选择，无需切换分支。[正式快照](data/snapshots/)只使用 ParaTranz 项目 `3489` 的导出。
在仓库根目录使用 uv 和 Python 3.14。交互终端运行 `uv run ss` 打开中文菜单；脚本请直接指定子命令。

```powershell
uv sync --locked
uv run --locked ss --help
uv run --locked ss search 'Unknown Location'
```

`search` 搜索本地词条，`review-groups` 列出[关联词条组](data/review_groups.tsv)，两者均可离线运行，无需原版或凭据。其余操作需要在仓库外准备只读原版，将 `ORIGINAL_GAME_FOLDER` 指向包含
`starsector-core` 的游戏根目录。缺少已确认的版本清单或输入不匹配时，工具会停止。

| 命令 | 输入和输出 |
|---|---|
| `uv run ss check` | 按版本清单校验原版依赖；`--full` 校验整树。 |
| `uv run ss export` | 从本地汉化文本和快照生成独立导出目录，不上传。 |
| `uv run ss extract --key '完整 Jar 键'` | 从已审核的映射提取状态 0 空译，不上传。单键默认写入本地快照；多个键须在 `--key` 后一起列出，并用 `--output` 指定新目录。 |
| `uv run ss sync` | 下载并校验词条。`--project ID` 核对配置并只用新导出；`--from-dir PATH` 从本地同步。两种来源都会更新工作区快照和汉化文本，默认将汉化版本号更新为本机当天日期（`YYYY.MM.DD`），加 `--keep-version` 可保留原版本号。 |
| `uv run ss entries add` / `delete` | 用于当前版本的日常补词或清理误建空项。预览也会读取平台，须先获授权，确认后才写入。 |
| `uv run ss build` | 用干净检出的当前提交和原版重新构建，输出到 `build/`。 |
| `uv run ss package` | 自动构建，默认在 `dist/` 生成三种字体的独立 EXE 和 ZIP；`--full` 单独生成含游戏的完整包。 |

构建和打包不触发同步。`--font` 可选 `all`、`lantinghei`、`simsong`、`zongyi`，打包还可用
`--format` 选择 `all`、`exe` 或 `zip`。独立 ZIP 覆盖安装会替换 `settings.json`，请先备份。

环境准备、日常维护与映射见[管理员指南](docs/paratranz/tut_admin.md)，切换游戏版本见[人工迁移手册](docs/paratranz/migration.md)，Jar 输入和校验见[构建说明](jar_pre_processing/README.md)。
