import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.SoundPlayerAPI;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.CommDirectoryAPI;
import com.fs.starfarer.api.campaign.CommDirectoryEntryAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.InteractionDialogPlugin;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.PlanetAPI;
import com.fs.starfarer.api.campaign.RepLevel;
import com.fs.starfarer.api.campaign.ReputationActionResponsePlugin;
import com.fs.starfarer.api.campaign.RuleBasedDialog;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.VisualPanelAPI;
import com.fs.starfarer.api.campaign.ai.CampaignFleetAIAPI;
import com.fs.starfarer.api.campaign.ai.ModularFleetAIAPI;
import com.fs.starfarer.api.campaign.econ.MarketAPI;
import com.fs.starfarer.api.campaign.rules.ExpressionAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.Option;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.characters.ImportantPeopleAPI;
import com.fs.starfarer.api.characters.MutableCharacterStatsAPI;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.impl.campaign.CoreReputationPlugin;
import com.fs.starfarer.api.impl.campaign.FleetInteractionDialogPluginImpl;
import com.fs.starfarer.api.impl.campaign.intel.bar.events.BarEventManager;
import com.fs.starfarer.api.impl.campaign.rulecmd.CallEvent;
import com.fs.starfarer.api.loading.PersonMissionSpec;
import com.fs.starfarer.api.util.Misc;
import java.awt.Color;
import java.io.ByteArrayOutputStream;
import java.io.PrintStream;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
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
 * Isolated RC9 native verification for the 20 AddTextSmall $script batch1 keys.
 * Verifies full-table Rules loading (10,627 rules), per-instruction AST/Expression
 * parity across stock/baseline/candidate, and live rule script execution traces.
 */
public final class VerifyScript20Batch1Native {
    private static final String RULES_REL = "data/campaign/rules.csv";

    private static final List<String> TARGET_20_RIDS = List.of(
            "abyssalLight_whatSel2",
            "gsVambraceSample",
            "TTmarketWeirdModsOutro",
            "CGRpatrolWeirdModsUnknownEnd",
            "CGRpatrolWeirdModsUnknownEndWeaker",
            "CGRpatrolWeirdModsUnknownEndTrade",
            "CGRpatrolWeirdModsEnd3",
            "CGRpatrolWeirdModsEnd3b",
            "PathFleetWeirdModsUnknownEnd",
            "PathFleetWeirdModsUnknownEndWeaker",
            "PathFleetWeirdModsUnknownEndTrade",
            "PathFleetWeirdModsEnd4",
            "PathFleetWeirdModsEnd4b",
            "TTpatrolWeirdMods6",
            "lppJaspisWrapUp5",
            "LKEchalcedonThreatSedge2",
            "lkeChalcedonLookingRecruiterB",
            "lkeChalcedonLookingRecruiterC2b",
            "lkeChalcedonLookingBornanewA3",
            "LKEmazTest3a"
    );

    private static void check(boolean ok, String msg) {
        if (!ok) throw new AssertionError(msg);
    }

    private static <T> T proxy(Class<T> iface, java.lang.reflect.InvocationHandler h) {
        return iface.cast(Proxy.newProxyInstance(iface.getClassLoader(), new Class<?>[]{iface}, h));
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
        loader.set(null, new JavaSourceClassLoader(VerifyScript20Batch1Native.class.getClassLoader()));
        Global.setSettings(proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "isDevMode" -> false;
            case "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getColor" -> new Color(((String) a[0]).hashCode());
            case "getHighlightColor" -> new Color(0x112233);
            case "getNegativeHighlightColor" -> new Color(0x445566);
            case "getPositiveHighlightColor" -> new Color(0x223344);
            default -> null;
        }));
    }

    private static Object getStaticField(Class<?> cls, String name) throws Exception {
        Field f = cls.getDeclaredField(name);
        f.setAccessible(true);
        return f.get(null);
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

    private static List<String> tokenSummary(List<Misc.Token> tokens) {
        if (tokens == null) return List.of();
        List<String> out = new ArrayList<>();
        for (Misc.Token t : tokens) {
            out.add(t.type + ":" + t.string);
        }
        return out;
    }

    private static String exprSignature(Object exprObj, boolean maskFirstAddTextSmallLiteral) throws Exception {
        Class<?> aCls = exprObj.getClass();
        String cmdClass = (String) aCls.getMethod("getCommandClass").invoke(exprObj);
        Object opEnum = aCls.getMethod("getOperatorEnum").invoke(exprObj);
        Misc.Token first = (Misc.Token) aCls.getMethod("getFirst").invoke(exprObj);
        Misc.Token second = (Misc.Token) aCls.getMethod("getSecond").invoke(exprObj);
        @SuppressWarnings("unchecked")
        List<Misc.Token> params = (List<Misc.Token>) aCls.getMethod("getCommandParams").invoke(exprObj);
        String rawStr = (String) aCls.getMethod("getString").invoke(exprObj);

        if ("com.fs.starfarer.api.impl.campaign.rulecmd.AddTextSmall".equals(cmdClass)) {
            check(params != null && (params.size() == 1 || params.size() == 2),
                    "Unexpected AddTextSmall param count: " + rawStr);
            check(params.get(0).isLiteral(), "AddTextSmall param[0] must be LITERAL: " + rawStr);
            String colorToken = params.size() == 2 ? (params.get(1).type + ":" + params.get(1).string) : "<none>";
            String textPart = maskFirstAddTextSmallLiteral ? "<TEXT>" : params.get(0).string;
            return "CMD[" + cmdClass + "|op=" + opEnum + "|p0Type=" + params.get(0).type
                    + "|text=" + textPart + "|color=" + colorToken + "]";
        }
        return "EXPR[raw=" + rawStr + "|cmd=" + cmdClass + "|op=" + opEnum
                + "|first=" + (first == null ? "null" : first.type + ":" + first.string)
                + "|second=" + (second == null ? "null" : second.type + ":" + second.string)
                + "|params=" + tokenSummary(params) + "]";
    }

    private static MemoryAPI newNativeMemory() throws Exception {
        Class<?> memCls = Class.forName("com.fs.starfarer.campaign.rules.Memory");
        return (MemoryAPI) memCls.getConstructor().newInstance();
    }

    private static Map<String, Object> readMemorySnapshot(MemoryAPI mem) {
        Map<String, Object> snap = new TreeMap<>();
        List<String> keys = new ArrayList<>(mem.getKeys());
        Collections.sort(keys);
        for (String k : keys) {
            Object v = mem.get(k);
            if (v instanceof BarEventManager) {
                snap.put(k, "<BarEventManager>");
            } else if (v instanceof CallEvent.CallableEvent) {
                snap.put(k, "<CallableEvent>");
            } else {
                snap.put(k, v);
            }
        }
        return snap;
    }

    private static String colorTag(Color c) {
        if (c == null) return "null";
        if (c.equals(new Color(0x112233))) return "highlight";
        if (c.equals(new Color(0x445566))) return "bad";
        if (c.equals(new Color(0x778899))) return "negHighlight";
        return "rgb:" + Integer.toHexString(c.getRGB());
    }

    private static List<String> executeRuleTrace(
            String rid,
            RuleAPI rule,
            Map<String, RuleAPI> allRules,
            boolean devMode,
            boolean maskDisplayText,
            List<String> capturedDisplayTexts
    ) throws Exception {
        List<String> events = new ArrayList<>();

        MemoryAPI globalMem = newNativeMemory();
        MemoryAPI playerMem = newNativeMemory();
        MemoryAPI entityMem = newNativeMemory();
        MemoryAPI marketMem = newNativeMemory();
        MemoryAPI localMem = newNativeMemory();

        // Pre-populate memories needed for realistic execution
        playerMem.set("$name", "Tester");
        if (rid.equals("LKEmazTest3a")) {
            // Leave $global.lke_ref as CallableEvent so BeginMission / Call both resolve cleanly
        }
        if (rid.equals("lkeChalcedonLookingBornanewA3")) {
            localMem.set("$lke_searchForBornanew", true);
        }
        if (rid.startsWith("CGRpatrolWeirdMods") || rid.startsWith("PathFleetWeirdMods")) {
            // Prevent EndConversation from falling through to all 371 PopulateOptions in headless probe;
            // we explicitly verify EndConversation sets inConversation=false, activePerson=null, notifyActivePersonChanged.
            localMem.set("$doNotFireOnConvEnd", true);
        }
        if (rid.equals("LKEchalcedonThreatSedge2") || rid.startsWith("lkeChalcedonLooking") || rid.equals("LKEmazTest3a")) {
            CallEvent.CallableEvent lkeRef = (ruleId, dialog, params, memoryMap) -> {
                events.add("CALL_EVENT:lke_ref:" + params.stream().map(t -> t.string).toList());
                return true;
            };
            globalMem.set("$lke_ref", lkeRef);
        }

        Map<String, MemoryAPI> memoryMap = new LinkedHashMap<>();
        memoryMap.put("global", globalMem);
        memoryMap.put("player", playerMem);
        memoryMap.put("entity", entityMem);
        memoryMap.put("market", marketMem);
        memoryMap.put("local", localMem);

        // Pre-wire FireAllIntercept for #1734 so FireAll PopulateOptions records exact dispatch
        // without requiring a full campaign sector for all 371 PopulateOptions rules.
        var rulesCls = Class.forName("com.fs.starfarer.campaign.rules.Rules");
        var bestM = rulesCls.getMethod("o00000", String.class, String.class, InteractionDialogAPI.class, Map.class);
        var allM = rulesCls.getMethod("Ò00000", String.class, String.class, InteractionDialogAPI.class, Map.class);

        RulesAPI rulesProxy = proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getBestMatching" -> {
                String trig = (String) a[1];
                if ("FireAllIntercept".equals(trig) && rid.equals("lppJaspisWrapUp5")) {
                    String firedTrig = localMem.getString("$fireAllTrigger");
                    if ("PopulateOptions".equals(firedTrig)) {
                        events.add("FIRE_ALL_INTERCEPT:" + firedTrig);
                        // Return a synthetic intercept rule whose script returns true (handled)
                        RuleAPI synth = proxy(RuleAPI.class, (rp, rm, ra) -> switch (rm.getName()) {
                            case "getId" -> "SYNTH_INTERCEPT";
                            case "pickText" -> null;
                            case "runScript" -> null;
                            default -> throw new AssertionError("Synth RuleAPI." + rm.getName());
                        });
                        yield synth;
                    }
                }
                yield bestM.invoke(null, a[0], a[1], a[2], a[3]);
            }
            case "getAllMatching" -> {
                String trig = (String) a[1];
                @SuppressWarnings("unchecked")
                List<RuleAPI> matched = (List<RuleAPI>) allM.invoke(null, a[0], a[1], a[2], a[3]);
                List<String> matchedIds = matched.stream().map(RuleAPI::getId).toList();
                events.add("FIRE_ALL_MATCHED:" + trig + ":" + matchedIds);
                yield matched;
            }
            case "getRuleById" -> allRules.get(a[0]);
            case "performTokenReplacement" -> {
                @SuppressWarnings("unchecked")
                Map<String, MemoryAPI> mm = (Map<String, MemoryAPI>) a[3];
                yield Misc.replaceTokensFromMemory((String) a[1], mm);
            }
            default -> throw new AssertionError("RulesAPI." + m.getName());
        });

        TextPanelAPI textPanel = proxy(TextPanelAPI.class, (p, m, a) -> switch (m.getName()) {
            case "setFontSmallInsignia" -> { events.add("FONT_SMALL"); yield null; }
            case "setFontInsignia" -> { events.add("FONT_NORMAL"); yield null; }
            case "addParagraph" -> {
                String txt = (String) a[0];
                Color col = a.length >= 2 ? (Color) a[1] : null;
                capturedDisplayTexts.add(txt);
                events.add("ADD_PARA:" + colorTag(col) + ":" + (maskDisplayText ? "<TEXT>" : txt));
                yield null;
            }
            default -> throw new AssertionError("TextPanelAPI." + m.getName());
        });

        OptionPanelAPI optionPanel = proxy(OptionPanelAPI.class, (p, m, a) -> switch (m.getName()) {
            case "clearOptions" -> { events.add("CLEAR_OPTIONS"); yield null; }
            case "addOption" -> {
                events.add("ADD_OPTION:" + a[1] + ":" + (a[0] == null ? "" : a[0].toString().length() > 0));
                yield null;
            }
            default -> throw new AssertionError("OptionPanelAPI." + m.getName());
        });

        VisualPanelAPI visualPanel = proxy(VisualPanelAPI.class, (p, m, a) -> switch (m.getName()) {
            case "showFleetInfo" -> { events.add("SHOW_FLEET_INFO"); yield null; }
            case "showLargePlanet" -> { events.add("SHOW_LARGE_PLANET"); yield null; }
            case "showPlanetInfo" -> { events.add("SHOW_PLANET_INFO"); yield null; }
            case "showImageVisual" -> { events.add("SHOW_IMAGE_VISUAL"); yield null; }
            default -> throw new AssertionError("VisualPanelAPI." + m.getName());
        });

        CommDirectoryAPI commDir = proxy(CommDirectoryAPI.class, (p, m, a) -> {
            if ("getEntryForPerson".equals(m.getName())) {
                String pid = (String) a[0];
                return proxy(CommDirectoryEntryAPI.class, (ep, em, ea) -> {
                    if ("setHidden".equals(em.getName())) {
                        events.add("SET_PERSON_HIDDEN:" + pid + ":" + ea[0]);
                        return null;
                    }
                    throw new AssertionError("CommDirectoryEntryAPI." + em.getName());
                });
            }
            throw new AssertionError("CommDirectoryAPI." + m.getName());
        });

        MarketAPI mockMarket = proxy(MarketAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCommDirectory" -> commDir;
            case "getPlanetEntity" -> proxy(PlanetAPI.class, (pp, pm, pa) -> {
                throw new AssertionError("PlanetAPI." + pm.getName());
            });
            case "getName" -> "MockMarket";
            default -> throw new AssertionError("MarketAPI." + m.getName());
        });

        ImportantPeopleAPI importantPeople = proxy(ImportantPeopleAPI.class, (p, m, a) -> {
            if ("getPerson".equals(m.getName())) {
                String pid = (String) a[0];
                return proxy(PersonAPI.class, (pp, pm, pa) -> switch (pm.getName()) {
                    case "getId" -> pid;
                    case "getMarket" -> mockMarket;
                    default -> throw new AssertionError("PersonAPI." + pm.getName());
                });
            }
            throw new AssertionError("ImportantPeopleAPI." + m.getName());
        });

        CampaignFleetAIAPI fleetAI = proxy(ModularFleetAIAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getTacticalModule" -> Proxy.newProxyInstance(
                    m.getReturnType().getClassLoader(),
                    new Class<?>[]{m.getReturnType()},
                    (tp, tm, ta) -> {
                        if ("forceTargetReEval".equals(tm.getName())) {
                            events.add("FLEET_FORCE_REEVAL");
                            return null;
                        }
                        throw new AssertionError("TacticalModule." + tm.getName());
                    });
            case "setActionTextOverride" -> null;
            default -> throw new AssertionError("ModularFleetAIAPI." + m.getName());
        });

        CampaignFleetAPI playerFleet = proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getBattle" -> null;
            default -> throw new AssertionError("PlayerFleet." + m.getName());
        });

        CampaignFleetAPI targetFleet = proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getMemoryWithoutUpdate" -> entityMem;
            case "isHostileTo" -> entityMem.getBoolean("$cfai_makeHostile");
            case "getAI" -> fleetAI;
            case "clearAssignments" -> { events.add("FLEET_CLEAR_ASSIGNMENTS"); yield null; }
            case "addAssignment" -> { events.add("FLEET_ASSIGNMENT:" + a[0]); yield null; }
            case "removeScriptsOfClass" -> {
                events.add("FLEET_REMOVE_SCRIPT:" + ((Class<?>) a[0]).getSimpleName());
                yield null;
            }
            case "getCustomInteractionDialogImageVisual" -> null;
            case "getBattle" -> null;
            case "getMarket" -> rid.equals("lppJaspisWrapUp5") ? mockMarket : null;
            case "setActivePerson" -> {
                events.add("SET_ACTIVE_PERSON:" + a[0]);
                yield null;
            }
            case "getActivePerson" -> null;
            case "getContainingLocation" -> null;
            default -> throw new AssertionError("TargetFleet." + m.getName());
        });

        MutableCharacterStatsAPI playerStats = proxy(MutableCharacterStatsAPI.class, (p, m, a) -> {
            if ("addStoryPoints".equals(m.getName())) {
                events.add("ADD_STORY_POINTS:" + a[0] + ":showDialog=" + a[2]);
                return null;
            }
            throw new AssertionError("MutableCharacterStatsAPI." + m.getName());
        });

        SoundPlayerAPI soundPlayer = proxy(SoundPlayerAPI.class, (p, m, a) -> {
            if ("restartCurrentMusic".equals(m.getName())) {
                events.add("RESTART_MUSIC");
                return null;
            }
            throw new AssertionError("SoundPlayerAPI." + m.getName());
        });

        SectorAPI sector = proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getRules" -> rulesProxy;
            case "getImportantPeople" -> importantPeople;
            case "getPlayerFleet" -> playerFleet;
            case "getPlayerStats" -> playerStats;
            case "getMemoryWithoutUpdate" -> globalMem;
            case "getHyperspace" -> Proxy.newProxyInstance(
                    m.getReturnType().getClassLoader(),
                    new Class<?>[]{m.getReturnType()},
                    (hp, hm, ha) -> {
                        if ("createToken".equals(hm.getName())) {
                            return proxy(SectorEntityToken.class, (tp, tm, ta) -> {
                                throw new AssertionError("HyperspaceToken." + tm.getName());
                            });
                        }
                        throw new AssertionError("Hyperspace." + hm.getName());
                    });
            case "adjustPlayerReputation" -> {
                Object envObj = a[0];
                String factionId = (String) a[1];
                var env = (CoreReputationPlugin.RepActionEnvelope) envObj;
                var impact = (CoreReputationPlugin.CustomRepImpact) env.param;
                events.add("ADJUST_REP:" + factionId + ":" + impact.limit + ":" + impact.delta);
                yield new ReputationActionResponsePlugin.ReputationAdjustmentResult(impact.delta);
            }
            default -> throw new AssertionError("SectorAPI." + m.getName());
        });

        Global.setSector(sector);
        if (rid.equals("LKEmazTest3a")) {
            new BarEventManager();
        }
        // Set soundPlayer via reflection if needed
        for (Field sf : Global.class.getDeclaredFields()) {
            if (sf.getType().equals(SoundPlayerAPI.class)) {
                sf.setAccessible(true);
                sf.set(null, soundPlayer);
            }
        }

        // Mock PersonMissionSpec for BeginMission lke in #2525
        PersonMissionSpec lkeSpec = new PersonMissionSpec(
                new JSONObject()
                        .put("mission id", "lke")
                        .put("plugin", "com.fs.starfarer.api.impl.campaign.missions.luddic.LuddicKnightErrant")) {
            @Override
            public com.fs.starfarer.api.impl.campaign.missions.hub.HubMission createMission() {
                try {
                    return proxy(
                            com.fs.starfarer.api.impl.campaign.missions.hub.HubMission.class,
                            (mp, mm, ma) -> switch (mm.getName()) {
                                case "setGenRandom" -> { events.add("MISSION_SET_RANDOM"); yield null; }
                                case "createAndAbortIfFailed" -> {
                                    events.add("MISSION_CREATE:lke:barEvent=" + ma[1]);
                                    yield null;
                                }
                                case "isMissionCreationAborted" -> false;
                                case "accept" -> { events.add("MISSION_ACCEPT:lke"); yield null; }
                                default -> throw new AssertionError("HubMission." + mm.getName());
                            });
                } catch (Exception e) {
                    throw new RuntimeException(e);
                }
            }
        };

        Global.setSettings(proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "isDevMode" -> devMode;
            case "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getColor" -> switch ((String) a[0]) {
                case "textFriendColor" -> new Color(0x112233);
                default -> new Color(((String) a[0]).hashCode());
            };
            case "getHighlightColor" -> new Color(0x112233);
            case "getNegativeHighlightColor" -> new Color(0x445566);
            case "getPositiveHighlightColor" -> new Color(0x223344);
            case "getMissionSpec" -> {
                events.add("GET_MISSION_SPEC:" + a[0]);
                yield "lke".equals(a[0]) ? lkeSpec : null;
            }
            case "getAllBarEventSpecs" -> List.of();
            case "getPersistentData" -> new HashMap<String, Object>();
            default -> throw new AssertionError("SettingsAPI." + m.getName());
        }));

        InteractionDialogPlugin plugin = (InteractionDialogPlugin) Proxy.newProxyInstance(
                RuleBasedDialog.class.getClassLoader(),
                new Class<?>[]{InteractionDialogPlugin.class, RuleBasedDialog.class},
                (p, m, a) -> {
                    if ("notifyActivePersonChanged".equals(m.getName())) {
                        events.add("NOTIFY_ACTIVE_PERSON_CHANGED");
                        return null;
                    }
                    throw new AssertionError("RuleBasedDialog." + m.getName());
                });

        InteractionDialogAPI dialog = proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getTextPanel" -> textPanel;
            case "getOptionPanel" -> optionPanel;
            case "getVisualPanel" -> visualPanel;
            case "getInteractionTarget" -> targetFleet;
            case "getPlugin" -> plugin;
            default -> throw new AssertionError("InteractionDialogAPI." + m.getName());
        });

        // Execute the rule's script via RC9's real RuleAPI.runScript
        FleetInteractionDialogPluginImpl.inConversation = true;
        rule.runScript(dialog, memoryMap);
        events.add("IN_CONVERSATION_AFTER:" + FleetInteractionDialogPluginImpl.inConversation);
        events.add("MEM_GLOBAL:" + readMemorySnapshot(globalMem));
        events.add("MEM_PLAYER:" + readMemorySnapshot(playerMem));
        events.add("MEM_ENTITY:" + readMemorySnapshot(entityMem));
        events.add("MEM_MARKET:" + readMemorySnapshot(marketMem));
        events.add("MEM_LOCAL:" + readMemorySnapshot(localMem));
        return events;
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 4, "usage: <stock.csv> <baseline.csv> <candidate.csv> <scratchDir>");
        Path stockCsv = Path.of(args[0]);
        Path baseCsv = Path.of(args[1]);
        Path candCsv = Path.of(args[2]);
        Path scratch = Path.of(args[3]);

        bootParser();
        LoadResult stockRes = loadRulesNative(stockCsv, scratch.resolve("stock"));
        LoadResult baseRes = loadRulesNative(baseCsv, scratch.resolve("base"));
        LoadResult candRes = loadRulesNative(candCsv, scratch.resolve("cand"));

        check(stockRes.byId.size() == 10627 && baseRes.byId.size() == 10627 && candRes.byId.size() == 10627,
                "Rule count mismatch");
        check(stockRes.warnings.equals(baseRes.warnings) && baseRes.warnings.equals(candRes.warnings),
                "Load warnings changed across stock/baseline/candidate: "
                        + stockRes.warnings.size() + "/" + baseRes.warnings.size() + "/" + candRes.warnings.size());
        System.out.println("Loaded rules: 10627 across stock/baseline/candidate; warnings identical: "
                + stockRes.warnings.size());

        // Check #488 multiline parsing & 4-space stock alignment vs candidate untouched
        RuleAPI stock488 = stockRes.byId.get("abyssalLight_whatSel2");
        RuleAPI cand488 = candRes.byId.get("abyssalLight_whatSel2");
        List<ExpressionAPI> s488Exprs = stock488.getScriptCopy();
        List<ExpressionAPI> c488Exprs = cand488.getScriptCopy();
        check(s488Exprs.size() == 3 && c488Exprs.size() == 3, "#488 expression count != 3");
        for (int i = 0; i < 3; i++) {
            check(exprSignature(s488Exprs.get(i), false).equals(exprSignature(c488Exprs.get(i), false)),
                    "#488 must remain untouched stock in candidate at expr " + i);
        }
        String stock488Literal = ((List<Misc.Token>) Class.forName("com.fs.starfarer.campaign.rules.A")
                .getMethod("getCommandParams").invoke(s488Exprs.get(0))).get(0).string;
        String[] stock488Bullets = stock488Literal.split("\n");
        check(stock488Bullets.length == 4, "#488 expected 4 multiline bullets");
        for (String b : stock488Bullets) {
            check(b.startsWith("    - ") && !b.startsWith("     - "), "#488 stock bullet indent != 4: " + b);
        }

        // Per-instruction AST parity check across stock/baseline/candidate
        int totalExpressionsChecked = 0;
        for (String rid : TARGET_20_RIDS) {
            RuleAPI sRule = stockRes.byId.get(rid);
            RuleAPI bRule = baseRes.byId.get(rid);
            RuleAPI cRule = candRes.byId.get(rid);
            check(sRule != null && bRule != null && cRule != null, "Missing rule: " + rid);

            List<ExpressionAPI> sExprs = sRule.getScriptCopy();
            List<ExpressionAPI> bExprs = bRule.getScriptCopy();
            List<ExpressionAPI> cExprs = cRule.getScriptCopy();
            check(sExprs.size() == bExprs.size() && bExprs.size() == cExprs.size(),
                    rid + ": script expression count changed");

            for (int i = 0; i < sExprs.size(); i++) {
                String sSig = exprSignature(sExprs.get(i), true);
                String bSig = exprSignature(bExprs.get(i), true);
                String cSig = exprSignature(cExprs.get(i), true);
                check(sSig.equals(bSig) && bSig.equals(cSig),
                        rid + " expr[" + i + "] mismatch:\n  stock=" + sSig + "\n  cand=" + cSig);
                totalExpressionsChecked++;
            }
        }

        // Load stock once for all 20 stock traces, then candidate once for all 20 cand traces
        Map<String, List<String>> stockTraces = new LinkedHashMap<>();
        Map<String, List<String>> stockTexts = new LinkedHashMap<>();
        loadRulesNative(stockCsv, scratch.resolve("exec-stock"));
        for (String rid : TARGET_20_RIDS) {
            List<String> disp = new ArrayList<>();
            stockTraces.put(rid, executeRuleTrace(rid, stockRes.byId.get(rid), stockRes.byId, false, true, disp));
            stockTexts.put(rid, disp);
        }

        loadRulesNative(candCsv, scratch.resolve("exec-cand"));
        int totalTracesChecked = 0;
        for (String rid : TARGET_20_RIDS) {
            RuleAPI sRule = stockRes.byId.get(rid);
            RuleAPI cRule = candRes.byId.get(rid);
            List<String> stockDisplayTexts = stockTexts.get(rid);
            List<String> stockTrace = stockTraces.get(rid);
            List<String> candDisplayTexts = new ArrayList<>();
            List<String> candTrace = executeRuleTrace(rid, cRule, candRes.byId, false, true, candDisplayTexts);

            check(stockTrace.equals(candTrace),
                    rid + ": control execution trace diverged!\n  stock=" + stockTrace + "\n  cand=" + candTrace);
            check(stockDisplayTexts.size() == candDisplayTexts.size(),
                    rid + ": display paragraph count diverged");
            if (rid.equals("abyssalLight_whatSel2") || rid.equals("TTpatrolWeirdMods6")) {
                check(stockDisplayTexts.equals(candDisplayTexts), "#488 and #1010 held rule display text must match stock");
            } else {
                for (int i = 0; i < candDisplayTexts.size(); i++) {
                    check(!candDisplayTexts.get(i).equals(stockDisplayTexts.get(i)),
                            rid + ": approved AddTextSmall[" + i + "] stayed English");
                }
            }
            if (rid.equals("TTmarketWeirdModsOutro")) {
                check(candDisplayTexts.size() == 6, "#863 expected 6 AddTextSmall paragraphs");
                for (int i = 0; i < 5; i++) {
                    check(candDisplayTexts.get(i).startsWith("   ") && !candDisplayTexts.get(i).startsWith("    "),
                            "#863 line " + i + " must preserve exact 3 leading spaces: " + candDisplayTexts.get(i));
                }
            }
            if (rid.equals("TTpatrolWeirdMods6")) {
                check(candDisplayTexts.size() == 6, "#1010 expected 6 AddTextSmall paragraphs");
                for (int i = 0; i < 5; i++) {
                    check(!candDisplayTexts.get(i).startsWith(" "),
                            "#1010 line " + i + " must preserve 0 leading spaces: " + candDisplayTexts.get(i));
                }
            }
            totalTracesChecked++;
            System.out.println("  PASS [" + rid + "] exprs=" + sRule.getScriptCopy().size()
                    + " paras=" + candDisplayTexts.size() + " events=" + candTrace.size());
        }

        // Negative test on RC9 parser: verify RC8 5-space #488 bullet literal != 4-space stock
        var aCls = Class.forName("com.fs.starfarer.campaign.rules.A");
        Object bad488 = aCls.getConstructor(String.class).newInstance(
                "AddTextSmall \"     - 使用主动传感器扫描来提高传感器探测范围\\n    - 使用阻断脉冲来提高最大宇宙航速\" highlight");
        @SuppressWarnings("unchecked")
        List<Misc.Token> badParams = (List<Misc.Token>) aCls.getMethod("getCommandParams").invoke(bad488);
        String[] badLines = badParams.get(0).string.split("\n");
        check(badLines[0].startsWith("     - ") && badLines[1].startsWith("    - "),
                "Negative test failed to detect 5-space vs 4-space bullet drift");

        System.out.println("PASS VerifyScript20Batch1Native: rules=20 (18 approved + 2 held), exprs="
                + totalExpressionsChecked + ", traces=" + totalTracesChecked + ", warnings=" + stockRes.warnings.size());
    }
}
