# Jar v3 本地快照：审阅原子组

组表用于必须一起写入的同 Jar 显示词条，例如正文与高亮，或动态拼接的前后半句。
从仓库根目录运行；先用各 Jar 的稳定目录和对应版本绑定生成清单，确认清单包含该 Jar 组表的全部 key：

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.jar_loader.v3_snapshot import $ApiManifest $ApiReviewed $ApiWrites --review-groups para_tranz/jar_v3/review_groups/starfarer.api.jar.tsv
uv run --project para_tranz --locked python -X utf8 -m para_tranz.jar_loader.v3_snapshot import $ObfManifest $ObfReviewed $ObfWrites --review-groups para_tranz/jar_v3/review_groups/starfarer_obf.jar.tsv
```

`--review-groups` 可与 `--literal-percent-sites $ApiLiteralPercentSites` 同时传入；省略原子组参数则沿用原流程。
[API 组表](review_groups/starfarer.api.jar.tsv)与[混淆 Jar 组表](review_groups/starfarer_obf.jar.tsv)不可互用，也不得用于缺少组员的旧清单。

组表是 UTF-8 TSV，表头为 `group<TAB>key`（`<TAB>` 表示制表符），每行登记一个稳定 key，不含版本或指令序号。
组名以 ASCII 字母或数字开头，其余字符可为 ASCII 字母、数字、`_` 或 `-`。表内至少有一条成员记录；
所有 key 必须出现在传入的单 Jar 清单中，且各自只能登记一次。

若组内任一成员将产生写入，同一快照中所有组员都必须通过现有格式守卫，且 `stage > 0`、译文非空并不同于原文；
否则整份 Jar 写入被拒绝，不生成或覆盖输出。全草稿仍写入 0 条；隐藏项和原样项不触发组检查。
显式审核空串若会产生写入，也触发组检查，但不能满足组内非空条件。组外词条规则不变。

混淆 Jar 的 `tutorial-deploy` 另有同文约束。舰队教程用 `#004217` 精确查找 `#004887` 的按钮文字，
两处原文均应为 `Deploy`。可一起保留英文；写入时译文须逐字相同且不能全为空白，不忽略大小写或首尾空格。
这一约束仅用于这两个键。即使快照导入时省略组表，Java 单 Jar 写入和四 Jar 构建仍会检查实际写入计划。

卢德翻倍和 Coureuse 探针还依赖其他已审阅译文。两份快照仍各自回导；[四 Jar 构建入口](../../jar_pre_processing/README.md#rc9-v3-四-jar-构建入口)
会同时核对两份实际写入清单，缺项、空格漂移或未写入所需空串时拒绝生成产物。
