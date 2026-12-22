import com.fs.starfarer.api.FactoryAPI;
import com.fs.starfarer.api.GameState;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.SoundPlayerAPI;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.CargoAPI;
import com.fs.starfarer.api.campaign.CargoPickerListener;
import com.fs.starfarer.api.campaign.CargoStackAPI;
import com.fs.starfarer.api.campaign.CharacterDataAPI;
import com.fs.starfarer.api.campaign.FactionAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.InteractionDialogPlugin;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.ReputationActionResponsePlugin.ReputationAdjustmentResult;
import com.fs.starfarer.api.campaign.RuleBasedDialog;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.SpecialItemSpecAPI;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.VisualPanelAPI;
import com.fs.starfarer.api.campaign.rules.MemKeys;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.Option;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.characters.ImportantPeopleAPI;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.combat.WeaponAPI.WeaponSize;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireAll;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.api.impl.campaign.rulecmd.salvage.ZGRTurnIn;
import com.fs.starfarer.api.loading.WeaponSpecAPI;
import com.fs.starfarer.api.ui.LabelAPI;
import com.fs.starfarer.api.util.MutableValue;
import java.awt.Color;
import java.io.ByteArrayOutputStream;
import java.io.PrintStream;
import java.lang.reflect.Field;
import java.lang.reflect.Proxy;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.*;
import org.codehaus.janino.JavaSourceClassLoader;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Isolated RC9 native verification for rules.csv#InesisZGRhubTurnIn$options
 * and its canonical source rules.csv#ZGRtechPlayerHasOption$options.
 */
public final class VerifyInesisZgrOptionNative {
    private static final String RULES_REL = "data/campaign/rules.csv";
    private static final String EN_LABEL = "Select specimens to turn in";
    private static final String ZH_LABEL = "选择上交的样本";

    private static void check(boolean ok, String msg) {
        if (!ok) throw new AssertionError(msg);
    }

    private static <T> T proxy(Class<T> iface, java.lang.reflect.InvocationHandler h) {
        return iface.cast(Proxy.newProxyInstance(iface.getClassLoader(), new Class<?>[]{iface}, h));
    }

    private static Object getStaticField(Class<?> cls, String name) throws Exception {
        Field f = cls.getDeclaredField(name);
        f.setAccessible(true);
        return f.get(null);
    }

    private static void bootParser() throws Exception {
        var settings = Class.forName("com.fs.starfarer.settings.StarfarerSettings");
        var config = settings.getDeclaredField("öØ0000");
        config.setAccessible(true);
        var packages = new JSONArray();
        for (String suffix : List.of("", ".salvage", ".newgame", ".missions", ".academy")) {
            packages.put("com.fs.starfarer.api.impl.campaign.rulecmd" + suffix);
        }
        config.set(null, new JSONObject()
                .put("ruleCommandPackages", packages)
                .put("rules", new JSONArray())
                .put("devMode", false));
        var store = Class.forName("com.fs.starfarer.loading.scripts.ScriptStore");
        var loader = store.getDeclaredField("ø00000");
        loader.setAccessible(true);
        loader.set(null, new JavaSourceClassLoader(VerifyInesisZgrOptionNative.class.getClassLoader()));

        Global.setSettings(proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCurrentState" -> GameState.CAMPAIGN;
            case "isDevMode" -> false;
            case "isInGame" -> false;
            case "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getBonusXP" -> 0f;
            case "getColor" -> new Color(((String) a[0]).hashCode());
            case "getHighlightColor" -> new Color(0x112233);
            case "getNegativeHighlightColor" -> new Color(0x445566);
            case "getPositiveHighlightColor" -> new Color(0x223344);
            case "getString" -> "";
            default -> null;
        }));
    }

    private static final class LoadResult {
        final Map<String, RuleAPI> byId;
        final List<String> warnings;

        LoadResult(Map<String, RuleAPI> byId, List<String> warnings) {
            this.byId = byId;
            this.warnings = warnings;
        }
    }

    private static LoadResult loadRulesNative(Path csvPath, Path scratchRoot) throws Exception {
        Path isolated = scratchRoot.resolve("isolated-data");
        Files.createDirectories(isolated.resolve(RULES_REL).getParent());
        Files.copy(csvPath, isolated.resolve(RULES_REL), StandardCopyOption.REPLACE_EXISTING);

        var pathsCls = Class.forName("com.fs.util.C");
        Object pathResolver = pathsCls.getMethod("Object").invoke(null);
        pathsCls.getMethod("o00000", String.class, boolean.class, Object.class)
                .invoke(pathResolver, isolated.toString(), false, null);

        var rulesCls = Class.forName("com.fs.starfarer.campaign.rules.Rules");
        org.apache.log4j.Logger.getLogger(rulesCls).setLevel(org.apache.log4j.Level.ERROR);

        PrintStream origOut = System.out;
        ByteArrayOutputStream baos = new ByteArrayOutputStream();
        try {
            System.setOut(new PrintStream(baos, true, StandardCharsets.UTF_8));
            rulesCls.getMethod("o00000", String.class, Class.forName("com.fs.starfarer.loading.ResourceLoaderState"))
                    .invoke(null, RULES_REL, null);
        } finally {
            System.setOut(origOut);
        }

        List<String> warnings = Arrays.stream(baos.toString(StandardCharsets.UTF_8).split("\\R"))
                .filter(s -> !s.isBlank())
                .toList();

        @SuppressWarnings("unchecked")
        Map<String, LinkedHashSet<?>> byTrigger = (Map<String, LinkedHashSet<?>>)
                getStaticField(rulesCls, "ô00000");

        Map<String, RuleAPI> byId = new LinkedHashMap<>();
        for (var bucket : byTrigger.values()) {
            for (Object obj : bucket) {
                RuleAPI r = (RuleAPI) obj;
                check(byId.put(r.getId(), r) == null, "Duplicate rule id: " + r.getId());
            }
        }
        return new LoadResult(byId, warnings);
    }

    private static List<String> optionSummary(RuleAPI r) {
        List<String> out = new ArrayList<>();
        for (Option o : r.getOptions()) {
            out.add(o.order + ":" + o.id + ":" + o.text);
        }
        return out;
    }

    private static MemoryAPI newNativeMemory() throws Exception {
        Class<?> memCls = Class.forName("com.fs.starfarer.campaign.rules.Memory");
        return (MemoryAPI) memCls.getConstructor().newInstance();
    }

    private static CargoAPI makeCargo(List<CargoStackAPI> stacks, MutableValue credits) {
        return proxy(CargoAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getStacksCopy" -> new ArrayList<>(stacks);
            case "isEmpty" -> stacks.isEmpty();
            case "addFromStack" -> {
                stacks.add((CargoStackAPI) a[0]);
                yield null;
            }
            case "removeItems" -> {
                // Remove first matching stack for turn-in verification
                if (!stacks.isEmpty()) stacks.remove(0);
                yield true;
            }
            case "sort" -> null;
            case "getCredits" -> credits;
            default -> throw new AssertionError("CargoAPI." + m.getName());
        });
    }

    private static CargoStackAPI makeThreatWeaponStack() {
        WeaponSpecAPI spec = proxy(WeaponSpecAPI.class, (p, m, a) -> switch (m.getName()) {
            case "hasTag" -> "threat".equals(a[0]);
            case "getSize" -> WeaponSize.MEDIUM;
            case "getWeaponId" -> "threat_test_weapon";
            case "getWeaponName" -> "Threat Test Weapon";
            default -> throw new AssertionError("WeaponSpecAPI." + m.getName());
        });
        return proxy(CargoStackAPI.class, (p, m, a) -> switch (m.getName()) {
            case "isWeaponStack" -> true;
            case "isSpecialStack" -> false;
            case "isCommodityStack" -> false;
            case "isFighterWingStack" -> false;
            case "isFuelStack" -> false;
            case "isSupplyStack" -> false;
            case "getWeaponSpecIfWeapon" -> spec;
            case "getSpecialItemSpecIfSpecial" -> null;
            case "getSize" -> 10.0f;
            case "getBaseValuePerUnit" -> 10000;
            case "getDisplayName" -> "Threat Test Weapon";
            case "getType" -> CargoAPI.CargoItemType.WEAPONS;
            case "getData" -> "threat_test_weapon";
            default -> throw new AssertionError("CargoStackAPI." + m.getName());
        });
    }

    private static final class TraceResult {
        final List<String> hubOptions = new ArrayList<>();
        final List<String> options = new ArrayList<>();
        final List<String> disabled = new ArrayList<>();
        final List<String> tooltips = new ArrayList<>();
        final List<String> texts = new ArrayList<>();
        final List<String> events = new ArrayList<>();
        CargoPickerListener pickerListener;
        CargoAPI pickerCargo;
    }

    private static TraceResult runFlow(
            String personId,
            boolean hasSellable,
            boolean selectAndTurnIn,
            Path csvPath,
            Path scratchRoot
    ) throws Exception {
        loadRulesNative(csvPath, scratchRoot);
        var rulesCls = Class.forName("com.fs.starfarer.campaign.rules.Rules");
        var bestM = rulesCls.getMethod("o00000", String.class, String.class, InteractionDialogAPI.class, Map.class);
        var allM = rulesCls.getMethod("Ò00000", String.class, String.class, InteractionDialogAPI.class, Map.class);

        TraceResult res = new TraceResult();
        MemoryAPI globalMem = newNativeMemory();
        MemoryAPI playerMem = newNativeMemory();
        MemoryAPI entityMem = newNativeMemory();
        MemoryAPI marketMem = newNativeMemory();
        MemoryAPI localMem = newNativeMemory();
        entityMem.set("$id", personId);
        localMem.set("$id", personId);
        if ("faro_inesis".equals(personId)) {
            entityMem.set("$ZGRtoldMe", true);
            entityMem.set("$didInesisIntro", true);
            localMem.set("$ZGRtoldMe", true);
            localMem.set("$didInesisIntro", true);
        }

        Map<String, MemoryAPI> memoryMap = new LinkedHashMap<>();
        memoryMap.put(MemKeys.GLOBAL, globalMem);
        memoryMap.put(MemKeys.PLAYER, playerMem);
        memoryMap.put(MemKeys.ENTITY, entityMem);
        memoryMap.put(MemKeys.MARKET, marketMem);
        memoryMap.put(MemKeys.LOCAL, localMem);

        MutableValue credits = new MutableValue(0f);
        List<CargoStackAPI> playerStacks = new ArrayList<>();
        if (hasSellable) {
            playerStacks.add(makeThreatWeaponStack());
        }
        CargoAPI playerCargo = makeCargo(playerStacks, credits);

        Global.setFactory(proxy(FactoryAPI.class, (p, m, a) -> switch (m.getName()) {
            case "createCargo" -> makeCargo(new ArrayList<>(), new MutableValue(0f));
            default -> throw new AssertionError("FactoryAPI." + m.getName());
        }));

        RulesAPI rulesProxy = proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getBestMatching" -> {
                RuleAPI matched = (RuleAPI) bestM.invoke(null, a[0], a[1], a[2], a[3]);
                res.events.add("FIRE_BEST:" + a[1] + ":" + (matched == null ? "null" : matched.getId()));
                yield matched;
            }
            case "getAllMatching" -> allM.invoke(null, a[0], a[1], a[2], a[3]);
            case "performTokenReplacement" -> a[1];
            default -> throw new AssertionError("RulesAPI." + m.getName());
        });

        FactionAPI ttFaction = proxy(FactionAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getId" -> "tritachyon";
            case "getDisplayName" -> "Tri-Tachyon";
            case "getDisplayNameWithArticle" -> "Tri-Tachyon";
            case "getBaseUIColor" -> Color.CYAN;
            case "getLogo" -> "graphics/factions/tritachyon.png";
            default -> throw new AssertionError("FactionAPI." + m.getName());
        });

        PersonAPI activePerson = proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getId" -> personId;
            case "getFaction" -> ttFaction;
            case "getMemoryWithoutUpdate" -> entityMem;
            case "getMarket" -> null;
            default -> throw new AssertionError("PersonAPI." + m.getName());
        });

        SectorEntityToken targetEntity = proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
            case "getActivePerson" -> activePerson;
            case "getFaction" -> ttFaction;
            case "getMemoryWithoutUpdate" -> entityMem;
            default -> throw new AssertionError("SectorEntityToken." + m.getName());
        });

        CampaignFleetAPI playerFleet = proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCargo" -> playerCargo;
            default -> throw new AssertionError("CampaignFleetAPI." + m.getName());
        });

        ImportantPeopleAPI importantPeople = proxy(ImportantPeopleAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getPerson" -> "faro_inesis".equals(a[0]) ? activePerson : null;
            default -> throw new AssertionError("ImportantPeopleAPI." + m.getName());
        });

        CharacterDataAPI charData = proxy(CharacterDataAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getMemoryWithoutUpdate" -> playerMem;
            default -> throw new AssertionError("CharacterDataAPI." + m.getName());
        });

        SectorAPI sector = proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getRules" -> rulesProxy;
            case "isExtMode" -> false;
            case "getPlayerFleet" -> playerFleet;
            case "getPlayerFaction" -> ttFaction;
            case "getPlayerMemoryWithoutUpdate" -> playerMem;
            case "getCharacterData" -> charData;
            case "getMemoryWithoutUpdate" -> globalMem;
            case "getImportantPeople" -> importantPeople;
            case "adjustPlayerReputation" -> {
                Object target = a[1];
                String targetDesc = target instanceof PersonAPI per ? per.getId() : String.valueOf(target);
                res.events.add("REP:" + targetDesc);
                yield new ReputationAdjustmentResult(0.1f);
            }
            default -> throw new AssertionError("SectorAPI." + m.getName());
        });
        Global.setSector(sector);

        try {
            Field spField = Global.class.getDeclaredField("soundPlayer");
            spField.setAccessible(true);
            spField.set(null, proxy(SoundPlayerAPI.class, (p, m, a) -> null));
        } catch (NoSuchFieldException ignored) {
        }

        LabelAPI dummyLabel = proxy(LabelAPI.class, (p, m, a) -> switch (m.getName()) {
            case "setHighlight", "setHighlightColors", "setHighlightColor" -> null;
            default -> null;
        });

        TextPanelAPI textPanel = proxy(TextPanelAPI.class, (p, m, a) -> switch (m.getName()) {
            case "addParagraph", "addPara" -> {
                res.texts.add(String.valueOf(a[0]));
                yield dummyLabel;
            }
            case "setFontSmallInsignia", "setFontInsignia", "highlightInLastPara",
                 "setHighlightColorsInLastPara", "addCostPanel" -> null;
            default -> null;
        });

        OptionPanelAPI optionPanel = proxy(OptionPanelAPI.class, (p, m, a) -> switch (m.getName()) {
            case "clearOptions" -> {
                res.options.clear();
                yield null;
            }
            case "addOption" -> {
                res.options.add(a[1] + ":" + a[0]);
                yield null;
            }
            case "setEnabled" -> {
                res.disabled.add(a[0] + "=" + a[1]);
                yield null;
            }
            case "setTooltip" -> {
                res.tooltips.add(a[0] + "=" + a[1]);
                yield null;
            }
            case "setShortcut" -> null;
            default -> null;
        });

        VisualPanelAPI visualPanel = proxy(VisualPanelAPI.class, (p, m, a) -> null);

        InteractionDialogPlugin plugin = (InteractionDialogPlugin) Proxy.newProxyInstance(
                RuleBasedDialog.class.getClassLoader(),
                new Class<?>[]{InteractionDialogPlugin.class, RuleBasedDialog.class},
                (p, m, a) -> null);

        InteractionDialogAPI dialog = proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getTextPanel" -> textPanel;
            case "getOptionPanel" -> optionPanel;
            case "getVisualPanel" -> visualPanel;
            case "getInteractionTarget" -> targetEntity;
            case "getPlugin" -> plugin;
            case "showCargoPickerDialog" -> {
                res.events.add("SHOW_CARGO_PICKER:" + a[0]);
                res.pickerCargo = (CargoAPI) a[5];
                res.pickerListener = (CargoPickerListener) a[6];
                yield null;
            }
            default -> throw new AssertionError("InteractionDialogAPI." + m.getName());
        });

        String entryTrigger = "faro_inesis".equals(personId)
                ? "InesisZGRhubOpts"
                : "PopulateZGRturnInOpts";
        FireAll.fire(null, dialog, memoryMap, entryTrigger);
        res.hubOptions.addAll(res.options);
        res.events.add("OPTIONS_AFTER_TRIGGER:" + String.join("|", res.hubOptions));

        if (selectAndTurnIn) {
            localMem.set("$option", "zgr_techSelectCargo");
            FireBest.fire(null, dialog, memoryMap, "DialogOptionSelected");
            check(res.pickerListener != null && res.pickerCargo != null,
                    personId + ": ZGRTurnIn selectSellableItems did not open cargo picker");
            res.pickerListener.pickedCargo(res.pickerCargo);
            res.events.add("CREDITS:" + (int) credits.get());
            res.events.add("DID_FIRST_SALE:" + (localMem.getBoolean("$didFirstSale")
                    || entityMem.getBoolean("$didFirstSale")
                    || playerMem.getBoolean("$didFirstSale")
                    || globalMem.getBoolean("$didFirstSale")));
            res.events.add("GOT_INESIS:" + playerMem.getBoolean("$gotInesisContactFromZGR"));
            res.events.add("TEXTS:" + res.texts);
        }
        return res;
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 4, "usage: <stock.csv> <baseline.csv> <candidate.csv> <scratchDir>");
        Path stockCsv = Path.of(args[0]);
        Path baseCsv = Path.of(args[1]);
        Path candCsv = Path.of(args[2]);
        Path scratch = Path.of(args[3]);

        // Bytecode sanity check on ZGRTurnIn in starfarer.api.jar
        Class<?> zgrCls = ZGRTurnIn.class;
        zgrCls.getDeclaredMethod("playerHasSellableItems");
        zgrCls.getDeclaredMethod("selectSellableItems");
        zgrCls.getDeclaredMethod("getSellableItems");
        zgrCls.getDeclaredMethod("isThreatStack", com.fs.starfarer.api.campaign.CargoStackAPI.class);
        zgrCls.getDeclaredMethod("isMonsterStack", com.fs.starfarer.api.campaign.CargoStackAPI.class);

        bootParser();
        LoadResult stockRes = loadRulesNative(stockCsv, scratch.resolve("load-stock"));
        LoadResult baseRes = loadRulesNative(baseCsv, scratch.resolve("load-base"));
        LoadResult candRes = loadRulesNative(candCsv, scratch.resolve("load-cand"));

        check(stockRes.byId.size() == 10627
                && baseRes.byId.size() == 10627
                && candRes.byId.size() == 10627,
                "Expected 10627 rules across stock/baseline/candidate");
        check(stockRes.warnings.equals(baseRes.warnings)
                && baseRes.warnings.equals(candRes.warnings),
                "Load warnings drifted across stock/baseline/candidate");

        // Compare native parsed Option objects
        check(optionSummary(stockRes.byId.get("ZGRtechPlayerHasOption"))
                        .equals(List.of("0.0:zgr_techSelectCargo:" + EN_LABEL)),
                "stock ZGRtechPlayerHasOption options mismatch");
        check(optionSummary(baseRes.byId.get("ZGRtechPlayerHasOption"))
                        .equals(List.of("0.0:zgr_techSelectCargo:" + ZH_LABEL)),
                "base ZGRtechPlayerHasOption options mismatch");
        check(optionSummary(candRes.byId.get("ZGRtechPlayerHasOption"))
                        .equals(List.of("0.0:zgr_techSelectCargo:" + ZH_LABEL)),
                "cand ZGRtechPlayerHasOption options mismatch");

        check(optionSummary(stockRes.byId.get("InesisZGRhubTurnIn"))
                        .equals(List.of("0.0:zgr_techSelectCargo:" + EN_LABEL)),
                "stock InesisZGRhubTurnIn options mismatch");
        check(optionSummary(baseRes.byId.get("InesisZGRhubTurnIn"))
                        .equals(List.of("0.0:zgr_techSelectCargo:" + EN_LABEL)),
                "base InesisZGRhubTurnIn options mismatch");
        check(optionSummary(candRes.byId.get("InesisZGRhubTurnIn"))
                        .equals(List.of("0.0:zgr_techSelectCargo:" + ZH_LABEL)),
                "cand InesisZGRhubTurnIn options mismatch");

        check(optionSummary(candRes.byId.get("InesisZGRhubBack"))
                        .equals(optionSummary(stockRes.byId.get("InesisZGRhubBack"))),
                "InesisZGRhubBack unexpectedly changed");

        // Positive and negative runtime controls across stock / baseline / candidate
        TraceResult stockInesisPos = runFlow("faro_inesis", true, true, stockCsv, scratch.resolve("run-stock-inesis-pos"));
        TraceResult baseInesisPos = runFlow("faro_inesis", true, true, baseCsv, scratch.resolve("run-base-inesis-pos"));
        TraceResult candInesisPos = runFlow("faro_inesis", true, true, candCsv, scratch.resolve("run-cand-inesis-pos"));

        check(stockInesisPos.hubOptions.get(0).equals("zgr_techSelectCargo:" + EN_LABEL),
                "stock Inesis positive option mismatch: " + stockInesisPos.hubOptions);
        check(baseInesisPos.hubOptions.get(0).equals("zgr_techSelectCargo:" + EN_LABEL),
                "base Inesis positive option mismatch: " + baseInesisPos.hubOptions);
        check(candInesisPos.hubOptions.get(0).equals("zgr_techSelectCargo:" + ZH_LABEL),
                "cand Inesis positive option mismatch: " + candInesisPos.hubOptions);
        check(candInesisPos.hubOptions.size() == 2
                && candInesisPos.hubOptions.get(1).equals("defaultBackConv:\"Maybe later.\""),
                "cand Inesis options list mismatch: " + candInesisPos.hubOptions);
        check(candInesisPos.events.stream().anyMatch(e -> e.startsWith("SHOW_CARGO_PICKER:"))
                && candInesisPos.events.contains("FIRE_BEST:ZGRItemsTurnedIn:InesisTechTurnInResponseThreat")
                && candInesisPos.events.contains("REP:faro_inesis")
                && candInesisPos.events.contains("CREDITS:300000")
                && candInesisPos.events.contains("DID_FIRST_SALE:true")
                && candInesisPos.events.contains("GOT_INESIS:false"),
                "cand Inesis downstream turn-in events mismatch: " + candInesisPos.events);

        // Negative control: Inesis with no sellable items auto-exits to PopulateOptions without zgr_techSelectCargo
        TraceResult candInesisNeg = runFlow("faro_inesis", false, false, candCsv, scratch.resolve("run-cand-inesis-neg"));
        check(candInesisNeg.hubOptions.stream().noneMatch(o -> o.startsWith("zgr_techSelectCargo:")),
                "Inesis negative visibility leaked zgr_techSelectCargo: " + candInesisNeg.hubOptions);
        check(candInesisNeg.texts.stream().anyMatch(t -> t.contains("perhaps another time")),
                "Inesis negative visibility did not fire InesisZGRhubAutoExit: " + candInesisNeg.texts);

        // Source rule positive & negative control: Glamor-Rotanev
        TraceResult candZgrPos = runFlow("glamor_rotanev", true, true, candCsv, scratch.resolve("run-cand-zgr-pos"));
        check(candZgrPos.hubOptions.stream().anyMatch(o -> o.equals("zgr_techSelectCargo:" + ZH_LABEL)),
                "cand ZGR positive option mismatch: " + candZgrPos.hubOptions);
        check(candZgrPos.events.contains("FIRE_BEST:ZGRItemsTurnedIn:ZGRtechTurnInResponseFirst")
                && candZgrPos.events.contains("REP:glamor_rotanev")
                && candZgrPos.events.contains("GOT_INESIS:true"),
                "cand ZGR downstream turn-in events mismatch: " + candZgrPos.events);

        TraceResult candZgrNeg = runFlow("glamor_rotanev", false, false, candCsv, scratch.resolve("run-cand-zgr-neg"));
        check(candZgrNeg.hubOptions.stream().anyMatch(o -> o.equals("zgr_techSelectCargo:" + ZH_LABEL))
                && candZgrNeg.disabled.contains("zgr_techSelectCargo=false"),
                "cand ZGR negative disable guard mismatch: " + candZgrNeg.disabled);

        // Parser negative control: $-prefixed option ID rejected by RC9 Rules parser
        Path badCsv = scratch.resolve("bad-rules.csv");
        String target = "InesisZGRhubTurnIn,InesisZGRhubOpts,ZGRTurnIn playerHasSellableItems,,,0:zgr_techSelectCargo:";
        String rawIso = Files.readString(candCsv, StandardCharsets.ISO_8859_1);
        check(rawIso.contains(target) && rawIso.indexOf(target) == rawIso.lastIndexOf(target),
                "Expected exactly one Inesis option to mutate");
        Files.writeString(badCsv, rawIso.replace(target, target.replace("zgr_techSelectCargo", "$badOption")),
                StandardCharsets.ISO_8859_1);
        try {
            loadRulesNative(badCsv, scratch.resolve("load-bad"));
            throw new AssertionError("Parser accepted $-prefixed Inesis option id");
        } catch (java.lang.reflect.InvocationTargetException ex) {
            Throwable cause = ex.getCause();
            while (cause.getCause() != null) cause = cause.getCause();
            check(String.valueOf(cause.getMessage()).contains("Option id starts with $ for rule [InesisZGRhubTurnIn]"),
                    "Unexpected parser rejection: " + cause);
            System.out.println("Parser negative control: " + cause.getMessage());
        }

        System.out.println("PASS VerifyInesisZgrOptionNative: rules=10627, warnings="
                + stockRes.warnings.size()
                + ", Inesis(pos/neg)+ZGR(pos/neg)+parserNeg=OK");
    }
}
