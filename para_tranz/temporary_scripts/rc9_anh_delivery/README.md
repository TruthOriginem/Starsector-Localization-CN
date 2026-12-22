# RC9 ANH 交付收束脚本核对与 `#11223` 隔离试写

本模块核对 RC8 → Windows RC9 三个改源规则脚本（`anhDiktatPatrolQuestEnd$script`、`anhCheckCompletionOnlyKid2$script`、`anhCompleteDelivery$script`）、新增纯控制规则 `ANHcheckSDRupdate` 及原生 `SDR_CMD` / `SD*Factor` 消费链。

## 核对结论

1. **合格并原样迁移（1 格，同键改源写回 `#11223`）**：
   - `rules.csv#anhDiktatPatrolQuestEnd$script`（盘点 `#11223`，`changed_source`）：RC9 仅在脚本末尾新增一行纯控制调用 `FireAll ANHcheckSDRupdate`；唯一显示参数 `AddTextSmall "Delivered possible Volturnian Resistance members to the Sindrian Diktat" highlight` 原义与上下文不变，可原样复用 RC8 旧译 `AddTextSmall "把可能是 Volturn 反抗军的人员交给了 辛达强权" highlight`，并完整保留 `$global.anh_completed = true`、`Call $global.anh_ref updateStage` 与 `FireAll ANHcheckSDRupdate`。
2. **纯控制改源规则（2 格，不写入、不写回执）**：
   - `rules.csv#anhCheckCompletionOnlyKid2$script` 与 `rules.csv#anhCompleteDelivery$script` 在 RC8 与 RC9 均无显示参数（RC8 原文与旧译一致，不进入旧版盘点）；RC9 仅在末尾新增 `FireAll ANHcheckSDRupdate`，两格均冻结为与 RC9 原版一致。
3. **新增控制与原生消费链**：
   - `ANHcheckSDRupdate`（`trigger=ANHcheckSDRupdate`，`conditions=$global.askoniaStandoff\n!$global.askoniaStandoffCompleted`，`notes=# highly unlikely, but...`）为纯控制规则（`text=''`、`options=''`），依次执行 `SDR_CMD updateARCeffects`、`SDR_CMD updateACAeffects`、`SDR_CMD updateVSDCeffects`。
   - `ANewHope.class` 维持 `GO_TO_VOLTURN -> COMPLETED` 阶段流转，在 `$global.anh_completed = true` 后经 `Call $global.anh_ref updateStage` 设置 `$global.anh_missionCompleted = true`。
   - `SDR_CMD.class`（位于 `starfarer.api.jar`）向 `SDDevastation`（`$sdd_ref`）与 `SDResolution`（`$sdr_ref`）安装/替换 5 个事件因子：`SDDInsurgentARCFactor`、`SDDInsurgentACAFactor`、`SDRInsurgentACAFactor`、`SDDInsurgentVSDCFactor`、`SDRVolturnVSDCFactor`。其中 4 个因子依据 `$anh_missionCompleted`、`!$anh_handedOverEveryone` 与 `$anh_handedOverRobedMan` 决定是否追加叛军/义军加成与提示（交出两人时不加，仅送达少年时加成 ARC，全员送达时加成 ACA 与 VSDC）。
4. **该链新增需汉化内容（未改共享导出器或总文档）**：
   - `rules.csv`：`ANHcheckSDRupdate` 与两处纯控制脚本无新增显示文本；关联下游 `retire_optionIndieAsharu` 已在共享导出器中纳入待译；同系列 RC8 改词旧键 `anhDiktatPatrolGreeting$text`（`#11177`，`officers says` → `officer says`）与其余同源待核旧键仍保留 `pending`，不在本批范围内。
   - `starfarer.api.jar`（未进 `para_tranz_map.json` 的 RC9 新增 Java 事件类）：`SDR_CMD` 消费的 5 个 `com/fs/starfarer/api/impl/campaign/intel/events/sd/*Factor` 及其 `$1` tooltip 内部类新增事件标题（`getDesc`）与悬浮说明段落/高亮（尤其是消费 `$anh_missionCompleted` 的青年飞行员、退役将军、经验丰富军官提示），以及 `SDR_CMD` 的 `ARC/ACA/VSDC insurgent activity` 动荡来源标签。

## 复跑命令

从仓库根目录运行，`$BASE` 指向固定显式基线（如 `TEMP\rc9-reynard-join-publish-37108cc6\candidate`），`$STOCK` 为 `F:/Game/Starsector/0985-RC9/starsector-core/data/campaign/rules.csv`，`$INVENTORY` 与 `$FORMAL` 取自当前 `USE` 路径，`$OUT` 为全新 TEMP 目录：

```powershell
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_anh_delivery.replay --base $BASE --stock $STOCK --inventory $INVENTORY --output "$OUT\run"
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.audit_rc9_data_dispositions --inventory $INVENTORY --layer "$OUT\run\candidate" --stock $STOCK --output "$OUT\audit"
uv run --project para_tranz --locked python -X utf8 -m para_tranz.temporary_scripts.rc9_anh_delivery.native --base $BASE --candidate "$OUT\run\candidate" --stock $STOCK --formal $FORMAL --output "$OUT\native"
$env:RC9_ANH_BASE = $BASE
$env:RC9_INVENTORY = $INVENTORY
$env:RC9_STOCK_RULES = $STOCK
uv run --project para_tranz --locked python -X utf8 -m unittest para_tranz.temporary_scripts.rc9_anh_delivery.test_batch para_tranz.temporary_scripts.test_audit_rc9_data_dispositions
```
