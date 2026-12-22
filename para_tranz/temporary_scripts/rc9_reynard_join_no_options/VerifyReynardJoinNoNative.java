import com.fs.starfarer.api.GameState;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.SoundPlayerAPI;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.FactionAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.InteractionDialogPlugin;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.RuleBasedDialog;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.VisualPanelAPI;
import com.fs.starfarer.api.campaign.comm.IntelManagerAPI;
import com.fs.starfarer.api.campaign.econ.EconomyAPI;
import com.fs.starfarer.api.campaign.econ.MarketAPI;
import com.fs.starfarer.api.campaign.rules.MemKeys;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.Option;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.characters.ImportantPeopleAPI;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.api.impl.campaign.rulecmd.HA_CMD;
import com.fs.starfarer.api.ui.LabelAPI;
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
 * Isolated RC9 native verification for plReynardHannanJoinSelNo,
 * plReynardHannanJoinSelNoMore, and plReynardHannanJoinSelNoMoreDEV.
 */
public final class VerifyReynardJoinNoNative {
    private static final String RULES_REL = "data/campaign/rules.csv";

    private static final String EN_SLAM = "Slam the comms off";
    private static final String EN_CUT = "Cut the comm link";
    private static final String EN_DEV = "DEV Use mind powers to make him let you into the League";
    private static final String EN_CONTINUE = "Continue";

    private static final String ZH_SLAM = "猛然切断通讯";
    private static final String ZH_CUT = "切断通讯链接";
    private static final String ZH_DEV = "DEV 使用灵能操纵他允许你加入联盟";
    private static final String ZH_GO_ON = "继续...";

    private static final String EXPECTED_ADD_TEXT_SMALL =
            "Joining the Persean League requires at least a size 5 colony, "
                    + "or a size 4 colony and at least 3 colonies total, and also requires "
                    + "never having committed any atrocities against the Persean League";
    private static final String EXPECTED_NO_TEXT =
            "He laughs as if at some private joke then moves to close the comm link.\n\n"
                    + "And pauses.\n\n"
                    + "\"Oh, you were serious?\" He starts to shake his head, suppressing a smile. "
                    + "But not quite succeeding, because he wants you to see it. \"That's even better.\"";
    private static final String EXPECTED_NO_MORE_TEXT =
            "He completes the motion, leaving you to contemplate the choices which led you to "
                    + "this moment with the crest of Gens Hannan wrapped in the sigil of the "
                    + "office of Prime Demarchon.";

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
        loader.set(null, new JavaSourceClassLoader(VerifyReynardJoinNoNative.class.getClassLoader()));

        Global.setSettings(proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCurrentState" -> GameState.CAMPAIGN;
            case "isDevMode" -> false;
            case "isInGame" -> false;
            case "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getBonusXP" -> 0f;
            case "getColor" -> "highlight".equals(a[0])
                    ? new Color(0x112233)
                    : ("gray".equals(a[0]) ? Color.GRAY : new Color(((String) a[0]).hashCode()));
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

    private static MarketAPI makeMarket(String id, FactionAPI faction, String factionId, int size, boolean playerOwned) {
        return proxy(MarketAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getId" -> id;
            case "getFaction" -> faction;
            case "getFactionId" -> factionId;
            case "getSize" -> size;
            case "isPlayerOwned" -> playerOwned;
            case "isHidden" -> false;
            case "isInEconomy" -> true;
            case "hasCondition" -> false;
            case "getPlanetEntity" -> null;
            case "getMemoryWithoutUpdate" -> null;
            case "getPeopleCopy" -> List.of();
            case "getCommDirectory" -> null;
            default -> throw new AssertionError("MarketAPI." + m.getName());
        });
    }

    private static final class TraceResult {
        final List<String> step1Options = new ArrayList<>();
        final List<String> step2Options = new ArrayList<>();
        final List<String> currentOptions = new ArrayList<>();
        final List<String> texts = new ArrayList<>();
        final List<String> smallTexts = new ArrayList<>();
        final List<String> optionColors = new ArrayList<>();
        final List<String> events = new ArrayList<>();
    }

    private static TraceResult runFlow(
            int[] playerColonySizes,
            boolean isDevMode,
            String step2Choice,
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
        MemoryAPI factionMem = newNativeMemory();
        MemoryAPI localMem = newNativeMemory();

        globalMem.set("$isDevMode", isDevMode);
        entityMem.set("$id", "reynard_hannan");
        localMem.set("$id", "reynard_hannan");
        localMem.set("$isPerson", true);

        Map<String, MemoryAPI> memoryMap = new LinkedHashMap<>();
        memoryMap.put(MemKeys.GLOBAL, globalMem);
        memoryMap.put(MemKeys.PLAYER, playerMem);
        memoryMap.put(MemKeys.ENTITY, entityMem);
        memoryMap.put(MemKeys.MARKET, marketMem);
        memoryMap.put(MemKeys.LOCAL, localMem);

        FactionAPI plFaction = proxy(FactionAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getId" -> "persean";
            case "getDisplayName" -> "Persean League";
            case "getDisplayNameWithArticle" -> "the Persean League";
            case "getBaseUIColor" -> Color.YELLOW;
            case "getLogo" -> "graphics/factions/persean_league.png";
            case "getMemoryWithoutUpdate" -> factionMem;
            case "getCustomBoolean" -> false;
            default -> throw new AssertionError("FactionAPI." + m.getName());
        });

        FactionAPI playerFaction = proxy(FactionAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getId" -> "player";
            case "getDisplayName" -> "Player";
            case "getDisplayNameWithArticle" -> "the player";
            case "getMemoryWithoutUpdate" -> playerMem;
            default -> throw new AssertionError("PlayerFactionAPI." + m.getName());
        });

        List<PersonAPI> kazeronPeople = new ArrayList<>();
        MarketAPI kazeron = proxy(MarketAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getId" -> "kazeron";
            case "getFaction" -> plFaction;
            case "getFactionId" -> "persean";
            case "getSize" -> 7;
            case "isPlayerOwned" -> false;
            case "isHidden" -> false;
            case "isInEconomy" -> true;
            case "hasCondition" -> false;
            case "getPlanetEntity" -> null;
            case "getMemoryWithoutUpdate" -> null;
            case "getPeopleCopy" -> new ArrayList<>(kazeronPeople);
            case "getCommDirectory" -> null;
            default -> throw new AssertionError("MarketAPI." + m.getName());
        });
        List<MarketAPI> allMarkets = new ArrayList<>();
        allMarkets.add(kazeron);
        for (int i = 0; i < playerColonySizes.length; i++) {
            allMarkets.add(makeMarket("player_col_" + i, playerFaction, "player", playerColonySizes[i], true));
        }
        EconomyAPI economy = proxy(EconomyAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getMarket" -> "kazeron".equals(a[0]) ? kazeron : null;
            case "getMarketsCopy" -> new ArrayList<>(allMarkets);
            default -> throw new AssertionError("EconomyAPI." + m.getName());
        });

        IntelManagerAPI intelManager = proxy(IntelManagerAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getFirstIntel" -> null;
            default -> throw new AssertionError("IntelManagerAPI." + m.getName());
        });

        RulesAPI rulesProxy = proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getBestMatching" -> {
                RuleAPI matched = (RuleAPI) bestM.invoke(null, a[0], a[1], a[2], a[3]);
                res.events.add("FIRE_BEST:" + a[1] + ":" + (matched == null ? "null" : matched.getId()));
                yield matched;
            }
            case "getAllMatching" -> {
                res.events.add("FIRE_ALL:" + a[1]);
                yield "PopulateOptions".equals(a[1]) ? List.of() : allM.invoke(null, a[0], a[1], a[2], a[3]);
            }
            case "performTokenReplacement" -> a[1];
            default -> throw new AssertionError("RulesAPI." + m.getName());
        });

        PersonAPI activePerson = proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getId" -> "reynard_hannan";
            case "getFaction" -> plFaction;
            case "getMemoryWithoutUpdate" -> entityMem;
            case "getMarket" -> kazeron;
            default -> throw new AssertionError("PersonAPI." + m.getName());
        });
        kazeronPeople.add(activePerson);

        SectorEntityToken targetEntity = proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
            case "getActivePerson" -> activePerson;
            case "setActivePerson" -> {
                res.events.add("SET_ACTIVE_PERSON:" + (a[0] == null ? "null" : ((PersonAPI) a[0]).getId()));
                yield null;
            }
            case "getFaction" -> plFaction;
            case "getMarket" -> kazeron;
            case "getMemoryWithoutUpdate" -> entityMem;
            case "getCustomInteractionDialogImageVisual" -> null;
            case "getContainingLocation" -> null;
            default -> throw new AssertionError("SectorEntityToken." + m.getName());
        });

        CampaignFleetAPI playerFleet = proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCargo" -> null;
            case "getStarSystem" -> null;
            case "getContainingLocation" -> null;
            default -> throw new AssertionError("CampaignFleetAPI." + m.getName());
        });

        ImportantPeopleAPI importantPeople = proxy(ImportantPeopleAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getPerson" -> "reynard_hannan".equals(a[0]) ? activePerson : null;
            case "getData" -> null;
            default -> throw new AssertionError("ImportantPeopleAPI." + m.getName());
        });

        SectorAPI sector = proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getRules" -> rulesProxy;
            case "getPlayerFleet" -> playerFleet;
            case "getEconomy" -> economy;
            case "getIntelManager" -> intelManager;
            case "getImportantPeople" -> importantPeople;
            case "getFaction" -> "persean".equals(a[0]) ? plFaction : ("player".equals(a[0]) ? playerFaction : null);
            case "getPlayerMemoryWithoutUpdate" -> playerMem;
            case "getMemoryWithoutUpdate" -> globalMem;
            case "getPlayerFaction" -> playerFaction;
            default -> throw new AssertionError("SectorAPI." + m.getName());
        });
        Global.setSector(sector);

        try {
            Field spField = Global.class.getDeclaredField("soundPlayer");
            spField.setAccessible(true);
            spField.set(null, proxy(SoundPlayerAPI.class, (p, m, a) -> null));
        } catch (NoSuchFieldException ignored) {
        }

        final boolean[] smallMode = {false};
        LabelAPI dummyLabel = proxy(LabelAPI.class, (p, m, a) -> null);
        TextPanelAPI textPanel = proxy(TextPanelAPI.class, (p, m, a) -> switch (m.getName()) {
            case "setFontSmallInsignia" -> {
                smallMode[0] = true;
                yield null;
            }
            case "setFontInsignia" -> {
                smallMode[0] = false;
                yield null;
            }
            case "addParagraph" -> {
                if (smallMode[0]) {
                    res.smallTexts.add(a[0] + "|color=" + (a.length > 1 ? a[1] : "null"));
                } else {
                    res.texts.add(String.valueOf(a[0]));
                }
                yield dummyLabel;
            }
            default -> null;
        });

        OptionPanelAPI optionPanel = proxy(OptionPanelAPI.class, (p, m, a) -> switch (m.getName()) {
            case "clearOptions" -> {
                res.currentOptions.clear();
                yield null;
            }
            case "addOption" -> {
                res.currentOptions.add(a[1] + ":" + a[0]);
                yield null;
            }
            default -> null;
        });

        VisualPanelAPI visualPanel = proxy(VisualPanelAPI.class, (p, m, a) -> switch (m.getName()) {
            case "showPersonInfo", "showImageVisual", "showPlanetInfo" -> {
                res.events.add("VISUAL:" + m.getName());
                yield null;
            }
            default -> null;
        });

        InteractionDialogPlugin plugin = (InteractionDialogPlugin) Proxy.newProxyInstance(
                RuleBasedDialog.class.getClassLoader(),
                new Class<?>[]{InteractionDialogPlugin.class, RuleBasedDialog.class},
                (p, m, a) -> switch (m.getName()) {
                    case "reinit" -> {
                        res.events.add("REINIT");
                        yield null;
                    }
                    case "notifyActivePersonChanged" -> {
                        res.events.add("ACTIVE_PERSON_CHANGED");
                        yield null;
                    }
                    default -> null;
                });

        InteractionDialogAPI dialog = proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getTextPanel" -> textPanel;
            case "getOptionPanel" -> optionPanel;
            case "getVisualPanel" -> visualPanel;
            case "getInteractionTarget" -> targetEntity;
            case "getPlugin" -> plugin;
            case "setOptionColor" -> {
                res.optionColors.add(a[0] + "=" + ((Color) a[1]).getRGB());
                yield null;
            }
            case "dismiss" -> {
                res.events.add("DISMISS");
                yield null;
            }
            default -> throw new AssertionError("InteractionDialogAPI." + m.getName());
        });

        // Step 1: select rh_joinLeague
        localMem.set("$option", "rh_joinLeague");
        RuleAPI r1 = (RuleAPI) bestM.invoke(null, null, "DialogOptionSelected", dialog, memoryMap);
        res.events.add("STEP1:" + (r1 == null ? "null" : r1.getId()));
        if (r1 != null) {
            String t1 = r1.pickText();
            if (t1 != null && !t1.isBlank()) res.texts.add(t1);
            r1.runScript(dialog, memoryMap);
            for (Option o : r1.getOptions()) res.step1Options.add(o.order + ":" + o.id + ":" + o.text);
        }

        // Step 2: select rh_joinLeagueNoMore
        localMem.set("$option", "rh_joinLeagueNoMore");
        RuleAPI r2 = (RuleAPI) bestM.invoke(null, null, "DialogOptionSelected", dialog, memoryMap);
        res.events.add("STEP2:" + (r2 == null ? "null" : r2.getId()));
        if (r2 != null) {
            String t2 = r2.pickText();
            if (t2 != null && !t2.isBlank()) res.texts.add(t2);
            r2.runScript(dialog, memoryMap);
            for (Option o : r2.getOptions()) res.step2Options.add(o.order + ":" + o.id + ":" + o.text);
        }

        // Step 3: follow selected step2Choice (if any)
        if (step2Choice != null) {
            localMem.set("$option", step2Choice);
            RuleAPI r3 = (RuleAPI) bestM.invoke(null, null, "DialogOptionSelected", dialog, memoryMap);
            res.events.add("STEP3:" + (r3 == null ? "null" : r3.getId()));
            if (r3 != null) {
                String t3 = r3.pickText();
                if (t3 != null && !t3.isBlank()) res.texts.add(t3);
                r3.runScript(dialog, memoryMap);
                for (Option o : r3.getOptions()) res.currentOptions.add(o.order + ":" + o.id + ":" + o.text);
            }
        }
        return res;
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 4, "usage: <stock.csv> <baseline.csv> <candidate.csv> <scratchDir>");
        Path stockCsv = Path.of(args[0]);
        Path baseCsv = Path.of(args[1]);
        Path candCsv = Path.of(args[2]);
        Path scratch = Path.of(args[3]);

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

        // Confirm deleted RC8 rule stays absent and new RC9 rules match exact parsed options.
        for (LoadResult lr : List.of(stockRes, baseRes, candRes)) {
            check(lr.byId.get("plReynardHannanJoinSelNoDev") == null,
                    "plReynardHannanJoinSelNoDev must not exist in RC9");
            check(optionSummary(lr.byId.get("plReynardHannanJoinSelNo"))
                            .equals(List.of("0.0:rh_joinLeagueNoMore:" + EN_CONTINUE)),
                    "plReynardHannanJoinSelNo options drifted");
        }
        check(optionSummary(stockRes.byId.get("plReynardHannanJoinSelNoMore"))
                        .equals(List.of("0.0:cutCommLinkNoText2:" + EN_SLAM, "0.0:cutCommLinkNoText:" + EN_CUT)),
                "stock plReynardHannanJoinSelNoMore options mismatch");
        check(optionSummary(baseRes.byId.get("plReynardHannanJoinSelNoMore"))
                        .equals(List.of("0.0:cutCommLinkNoText2:" + EN_SLAM, "0.0:cutCommLinkNoText:" + EN_CUT)),
                "base plReynardHannanJoinSelNoMore options mismatch");
        check(optionSummary(candRes.byId.get("plReynardHannanJoinSelNoMore"))
                        .equals(List.of("0.0:cutCommLinkNoText2:" + ZH_SLAM, "0.0:cutCommLinkNoText:" + ZH_CUT)),
                "cand plReynardHannanJoinSelNoMore options mismatch");

        check(optionSummary(stockRes.byId.get("plReynardHannanJoinSelNoMoreDEV"))
                        .equals(List.of("80.0:devReynardUseBrainWave:" + EN_DEV,
                                "0.0:cutCommLinkNoText2:" + EN_SLAM, "0.0:cutCommLinkNoText:" + EN_CUT)),
                "stock plReynardHannanJoinSelNoMoreDEV options mismatch");
        check(optionSummary(baseRes.byId.get("plReynardHannanJoinSelNoMoreDEV"))
                        .equals(List.of("80.0:devReynardUseBrainWave:" + EN_DEV,
                                "0.0:cutCommLinkNoText2:" + EN_SLAM, "0.0:cutCommLinkNoText:" + EN_CUT)),
                "base plReynardHannanJoinSelNoMoreDEV options mismatch");
        check(optionSummary(candRes.byId.get("plReynardHannanJoinSelNoMoreDEV"))
                        .equals(List.of("80.0:devReynardUseBrainWave:" + ZH_DEV,
                                "0.0:cutCommLinkNoText2:" + ZH_SLAM, "0.0:cutCommLinkNoText:" + ZH_CUT)),
                "cand plReynardHannanJoinSelNoMoreDEV options mismatch");

        // Positive control 1: non-Dev player with size 4 + size 3 (total 2 < 3) => cannot join!
        // Proves real HA_CMD.canJoinLeague requires 3 colonies total, not just (4, 3).
        List<String> baselineSmallTexts = null;
        List<String> baselineDevColors = null;
        for (var entry : List.of(
                Map.entry("stock", stockCsv),
                Map.entry("base", baseCsv),
                Map.entry("cand", candCsv))) {
            String mode = entry.getKey();
            Path csv = entry.getValue();
            TraceResult norm = runFlow(new int[]{4, 3}, false, "cutCommLinkNoText2", csv, scratch.resolve("norm-" + mode));
            check(norm.events.contains("STEP1:plReynardHannanJoinSelNo")
                            && norm.events.contains("STEP2:plReynardHannanJoinSelNoMore")
                            && norm.events.contains("STEP3:convEndNoText2")
                            && norm.events.contains("FIRE_BEST:DialogOptionSelected:convEndNoText")
                            && norm.events.contains("SET_ACTIVE_PERSON:null")
                            && norm.events.contains("FIRE_ALL:PopulateOptions"),
                    mode + " non-Dev dispatch trace mismatch: " + norm.events);
            check(norm.step1Options.equals(List.of("0.0:rh_joinLeagueNoMore:" + EN_CONTINUE)),
                    mode + " step1 options mismatch: " + norm.step1Options);
            List<String> expectedNormOpts = "cand".equals(mode)
                    ? List.of("0.0:cutCommLinkNoText2:" + ZH_SLAM, "0.0:cutCommLinkNoText:" + ZH_CUT)
                    : List.of("0.0:cutCommLinkNoText2:" + EN_SLAM, "0.0:cutCommLinkNoText:" + EN_CUT);
            check(norm.step2Options.equals(expectedNormOpts), mode + " step2 options mismatch: " + norm.step2Options);
            check(norm.optionColors.isEmpty(), mode + " non-Dev must not set option color");
            check(norm.smallTexts.size() == 1
                            && norm.smallTexts.get(0).startsWith(EXPECTED_ADD_TEXT_SMALL + "|color=java.awt.Color["),
                    mode + " AddTextSmall mismatch: " + norm.smallTexts);
            if (baselineSmallTexts == null) {
                baselineSmallTexts = norm.smallTexts;
            } else {
                check(norm.smallTexts.equals(baselineSmallTexts), mode + " AddTextSmall color/text drifted vs stock");
            }
            check(norm.texts.equals(List.of(EXPECTED_NO_TEXT, EXPECTED_NO_MORE_TEXT)),
                    mode + " held texts changed: " + norm.texts);

            // Positive control 2: DevMode + cutCommLinkNoText, then DevMode + devReynardUseBrainWave
            TraceResult devCut = runFlow(new int[]{4, 3}, true, "cutCommLinkNoText", csv, scratch.resolve("dev-cut-" + mode));
            check(devCut.events.contains("STEP1:plReynardHannanJoinSelNo")
                            && devCut.events.contains("STEP2:plReynardHannanJoinSelNoMoreDEV")
                            && devCut.events.contains("STEP3:convEndNoText")
                            && devCut.events.contains("SET_ACTIVE_PERSON:null")
                            && devCut.events.contains("FIRE_ALL:PopulateOptions"),
                    mode + " Dev cut dispatch trace mismatch: " + devCut.events);
            check(devCut.optionColors.size() == 1
                            && devCut.optionColors.get(0).startsWith("devReynardUseBrainWave="),
                    mode + " SetOptionColor mismatch: " + devCut.optionColors);
            if (baselineDevColors == null) {
                baselineDevColors = devCut.optionColors;
            } else {
                check(devCut.optionColors.equals(baselineDevColors), mode + " SetOptionColor drifted vs stock");
            }
            List<String> expectedDevOpts = "cand".equals(mode)
                    ? List.of("80.0:devReynardUseBrainWave:" + ZH_DEV,
                            "0.0:cutCommLinkNoText2:" + ZH_SLAM, "0.0:cutCommLinkNoText:" + ZH_CUT)
                    : List.of("80.0:devReynardUseBrainWave:" + EN_DEV,
                            "0.0:cutCommLinkNoText2:" + EN_SLAM, "0.0:cutCommLinkNoText:" + EN_CUT);
            check(devCut.step2Options.equals(expectedDevOpts), mode + " Dev step2 options mismatch: " + devCut.step2Options);

            TraceResult devMind = runFlow(new int[]{4, 3}, true, "devReynardUseBrainWave", csv, scratch.resolve("dev-mind-" + mode));
            check(devMind.events.contains("STEP3:plReynardHannanJoinSelYesDev")
                            && devMind.events.contains("ACTIVE_PERSON_CHANGED"),
                    mode + " Dev brainwave downstream mismatch: " + devMind.events);
            String expectedGoOn = "stock".equals(mode) ? "0.0:rh_joinLeague2:\"Go on...\"" : "0.0:rh_joinLeague2:\"" + ZH_GO_ON + "\"";
            check(devMind.currentOptions.equals(List.of(expectedGoOn)),
                    mode + " YesDev option mismatch: " + devMind.currentOptions);

            // Negative control: player has (4, 3, 3) => 3 colonies total => HA_CMD.canJoinLeague == true!
            // Proves both that HA_CMD passes (4,3,3) AND that rejection branches do NOT fire when eligible.
            TraceResult eligible = runFlow(new int[]{4, 3, 3}, true, null, csv, scratch.resolve("elig-" + mode));
            check(eligible.events.contains("STEP1:plReynardHannanJoinSelYes")
                            && eligible.events.contains("STEP2:null"),
                    mode + " eligible (4,3,3) negative control mismatch: " + eligible.events);
        }

        // Parser negative control: invalid $-prefixed option ID and invalid non-numeric priority
        String rawCand = Files.readString(candCsv, StandardCharsets.ISO_8859_1);
        String anchor = "plReynardHannanJoinSelNoMoreDEV,DialogOptionSelected,";
        check(rawCand.contains(anchor), "Missing DEV anchor in candidate rules.csv");

        Path badIdCsv = scratch.resolve("bad-opt-id.csv");
        Files.writeString(badIdCsv, rawCand.replace("80:devReynardUseBrainWave:", "80:$badDevOpt:"), StandardCharsets.ISO_8859_1);
        boolean rejectedId = false;
        try {
            loadRulesNative(badIdCsv, scratch.resolve("load-bad-id"));
        } catch (java.lang.reflect.InvocationTargetException ex) {
            Throwable cause = ex.getCause();
            while (cause.getCause() != null) cause = cause.getCause();
            check(String.valueOf(cause.getMessage()).contains("Option id starts with $ for rule [plReynardHannanJoinSelNoMoreDEV]"),
                    "Unexpected id parser error: " + cause);
            rejectedId = true;
        }
        check(rejectedId, "Parser accepted $-prefixed option id");

        Path badPrioCsv = scratch.resolve("bad-opt-prio.csv");
        Files.writeString(badPrioCsv, rawCand.replace("80:devReynardUseBrainWave:", "badprio:devReynardUseBrainWave:"), StandardCharsets.ISO_8859_1);
        boolean rejectedPrio = false;
        try {
            loadRulesNative(badPrioCsv, scratch.resolve("load-bad-prio"));
        } catch (java.lang.reflect.InvocationTargetException ex) {
            rejectedPrio = true;
        }
        check(rejectedPrio, "Parser accepted non-numeric priority prefix");

        // Confirm HA_CMD.canPlayerJoinTheLeague() directly returns false for (4,3) and true for (4,3,3)
        runFlow(new int[]{4, 3}, false, null, candCsv, scratch.resolve("hacmd-43"));
        check(!HA_CMD.canPlayerJoinTheLeague(), "HA_CMD.canPlayerJoinTheLeague must be false for (4,3)");
        runFlow(new int[]{4, 3, 3}, false, null, candCsv, scratch.resolve("hacmd-433"));
        check(HA_CMD.canPlayerJoinTheLeague(), "HA_CMD.canPlayerJoinTheLeague must be true for (4,3,3)");

        System.out.println("PASS VerifyReynardJoinNoNative: rules=10627, warnings="
                + stockRes.warnings.size()
                + ", norm+devCut+devMind+eligible(4,3,3)+parserNeg(id+prio)=OK");
    }
}
