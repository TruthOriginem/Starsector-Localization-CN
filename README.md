# Starsector-Localization-CN

本项目为《远行星号》游戏的中文翻译项目。

当前发布版本为 **0.98a-RC8**。[0.98.5a-RC10 迁移进度与决策见 #113](https://github.com/TruthOriginem/Starsector-Localization-CN/issues/113)。

## 下载汉化

请到远星论坛下载 [0.98a-RC8 中文汉化包](https://www.fossic.org/thread-19430-1-1.html)，按发布帖说明安装。
请先核对游戏版本并备份配置。仓库源码压缩包不是安装包，不能直接覆盖游戏目录。

## 参与汉化

如果想参与汉化或者想为汉化提出意见和建议，请通过 QQ 553816216 添加 **议长**的好友，或者申请加入 QQ 群 **788249918 汉化顾问团**，然后才申请加入本项目。
申请入群时**请注明你的来历和英语水平**，英语水平需达到 **CET6** 或更高。

之后，参照这个[非常简单的翻译指南](docs/paratranz/tut_translator.md)开始使用Paratranz平台进行翻译

## 译文格式规范

请参见[远行星号译文格式规范](docs/paratranz/format_standard.md)

## 译名表

请参见[远行星号术语参考表](https://paratranz.cn/projects/3489/terms)

## 维护工具（Windows）

在仓库根目录使用 uv 和 Python 3.14。`ss` 面向 0.98.5a-RC10，不能用于安装上面的 RC8 发布包。正式快照切换前，仓库仍使用 RC8 词条，不可用它构建 RC10 或同步平台。管理员请按[迁移手册](docs/paratranz/migration.md)在隔离副本建立 RC10 基准，不要把测试项目的导出当作正式数据。
交互终端运行 `uv run ss` 打开中文菜单；脚本请直接指定子命令。

```powershell
uv sync --locked
uv run --locked ss --help
uv run --locked ss search 'Unknown Location'
```

`search` 搜索本地词条。其余操作需要在仓库外准备只读原版，将 `ORIGINAL_GAME_FOLDER` 指向包含
`starsector-core` 的游戏根目录。缺少已确认的版本清单或输入不匹配时，工具会停止。

| 命令 | 输入和输出 |
|---|---|
| `uv run ss check` | 按版本清单校验原版依赖；`--full` 校验整树。 |
| `uv run ss export` | 从本地汉化文本和快照生成独立导出目录，不上传。 |
| `uv run ss extract --key '完整 Jar 键'` | 从已审核的映射提取一条状态 0 空译，写入本地快照，不上传。 |
| `uv run ss sync` | 下载并校验词条，更新工作区快照和汉化文本。`--project ID` 核对配置并只用新导出；`--from-dir PATH` 从本地同步，同样会写工作区。 |
| `uv run ss entries add` / `delete` | 仅供已切换到目标版本的项目日常补词或清理误建空项。预览也会读取平台，须先获授权，确认后才写入。 |
| `uv run ss build` | 用干净检出的当前提交和原版重新构建，输出到 `build/`。 |
| `uv run ss package` | 自动构建，默认在 `dist/` 生成三种字体的独立 EXE 和 ZIP；`--full` 单独生成含游戏的完整包。 |

构建和打包不触发同步。`--font` 可选 `all`、`lantinghei`、`simsong`、`zongyi`，打包还可用
`--format` 选择 `all`、`exe` 或 `zip`。独立 ZIP 覆盖安装会替换 `settings.json`，请先备份。

环境准备、日常维护与映射见[管理员指南](docs/paratranz/tut_admin.md)，切换游戏版本见[人工迁移手册](docs/paratranz/migration.md)，Jar 输入和校验见[构建说明](jar_pre_processing/README.md)。
