import com.fs.starfarer.api.EveryFrameScript;
import com.fs.starfarer.api.GameState;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.CargoAPI;
import com.fs.starfarer.api.campaign.CharacterDataAPI;
import com.fs.starfarer.api.campaign.CommDirectoryAPI;
import com.fs.starfarer.api.campaign.CommDirectoryEntryAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.InteractionDialogPlugin;
import com.fs.starfarer.api.campaign.LocationAPI;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.ReputationActionResponsePlugin.ReputationAdjustmentResult;
import com.fs.starfarer.api.campaign.RuleBasedDialog;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.VisualPanelAPI;
import com.fs.starfarer.api.campaign.econ.MarketAPI;
import com.fs.starfarer.api.campaign.rules.ExpressionAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.characters.ImportantPeopleAPI;
import com.fs.starfarer.api.characters.MutableCharacterStatsAPI;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.impl.campaign.FleetInteractionDialogPluginImpl;
import com.fs.starfarer.api.impl.campaign.intel.bar.events.BarEventManager;
import com.fs.starfarer.api.impl.campaign.rulecmd.CallEvent;
import com.fs.starfarer.api.util.Misc;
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
 * Isolated RC9 native verification for the 9 AddTextSmall $script batch4 keys
 * plus the 1 held rule (gaATGgetScanner5).
 */
public final class VerifyScript9Batch4Native {
    private static final String RULES_REL = "data/campaign/rules.csv";

    private static final List<String> TARGET_9_RIDS = List.of(
            "gaFCProbe2InvestigationStart",
            "gaATGcontactYaribay4",
            "gaATGdaudMeetingHubA1",
            "gaATGhegFleetScanTransmit3",
            "gaATGttScanFleet2accept",
            "gaATGjanusPrototype4",
            "gaATGzalMissionHubD2",
            "gaATGkantaRaidFinishedB",
            "gaATGcottonRaidFinishedB"
    );

    private static final String HELD_RID = "gaATGgetScanner5";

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
        loader.set(null, new JavaSourceClassLoader(VerifyScript9Batch4Native.class.getClassLoader()));
        Global.setSettings(proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCurrentState" -> GameState.CAMPAIGN;
            case "isDevMode" -> false;
            case "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getBonusXP" -> 0f;
            case "getColor" -> new Color(((String) a[0]).hashCode());
            case "getHighlightColor" -> new Color(0x112233);
            case "getNegativeHighlightColor" -> new Color(0x445566);
            case "getPositiveHighlightColor" -> new Color(0x223344);
            case "getSpriteName" -> "graphics/portraits/" + a[0] + "_" + a[1] + ".png";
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
        if (c.equals(new Color(0x223344))) return "posHighlight";
        return "rgb:" + Integer.toHexString(c.getRGB());
    }

    private record Scenario(String label, String rid, int seedInt, boolean flag, boolean held) {}

    private static List<String> executeScenarioTrace(
            Scenario sc,
            RuleAPI rule,
            Map<String, RuleAPI> allRules,
            boolean maskAllDisplayText,
            boolean maskOwnAddTextSmallOnly,
            List<String> capturedOwnTexts
    ) throws Exception {
        List<String> events = new ArrayList<>();
        String rid = sc.rid;

        MemoryAPI globalMem = newNativeMemory();
        MemoryAPI playerMem = newNativeMemory();
        MemoryAPI entityMem = newNativeMemory();
        MemoryAPI marketMem = newNativeMemory();
        MemoryAPI localMem = newNativeMemory();

        playerMem.set("$name", "Tester");
        CallEvent.CallableEvent gaAtgRef = (ruleId, dialog, params, memoryMap) -> {
            events.add("CALL_EVENT:gaATG_ref:" + params.stream().map(t -> t.string).toList());
            return true;
        };
        globalMem.set("$gaATG_ref", gaAtgRef);

        switch (rid) {
            case "gaFCProbe2InvestigationStart" -> globalMem.set("$gaFC_probesDone", 1.0f);
            case "gaATGgetScanner5" -> globalMem.set("$gaATG_numDummy", 0.0f);
            case "gaATGcontactYaribay4" -> globalMem.set("$gaATG_goTalkToYaribay", true);
            case "gaATGdaudMeetingHubA1" -> {
                localMem.set("$answered", (float) sc.seedInt);
                localMem.set("$askedB", false);
                localMem.set("$askedC", false);
                localMem.set("$askedD", false);
                localMem.set("$askedE", false);
            }
            case "gaATGhegFleetScanTransmit3" -> {
                localMem.set("$GAATGhegSendScan", true);
                localMem.set("$gateScanned", true);
                globalMem.set("$canScanGates", true);
                globalMem.set("$gatesActive", sc.flag);
                globalMem.set("$playerCanUseGates", sc.flag);
            }
            case "gaATGttScanFleet2accept" -> {
                localMem.set("$gaATG_ttScanCost", 50000.0f);
                globalMem.set("$numGatesScanned", (float) sc.seedInt);
                entityMem.set("$gaATG_ttScanFleet", true);
            }
            case "gaATGjanusPrototype4" -> {
                globalMem.set("$gaATG_returnWithScans", true);
                globalMem.set("$gaATG_returnWithDeal", true);
                globalMem.set("$gaATG_nowGoScan", true);
            }
            case "gaATGzalMissionHubD2" -> {
                globalMem.set("$gaATG_getMissionFromCoureuse", true);
                localMem.set("$askNicely", sc.flag);
                localMem.set("$creditsHelp", false);
                localMem.set("$intuition", false);
                localMem.set("$shoot", false);
            }
            case "gaATGkantaRaidFinishedB" -> globalMem.set("$gaATG_workingForKanta", true);
            case "gaATGcottonRaidFinishedB" -> globalMem.set("$bairdWillTalk", true);
            default -> throw new AssertionError("Unknown scenario rid: " + rid);
        }

        Map<String, MemoryAPI> memoryMap = new LinkedHashMap<>();
        memoryMap.put("global", globalMem);
        memoryMap.put("player", playerMem);
        memoryMap.put("entity", entityMem);
        memoryMap.put("market", marketMem);
        memoryMap.put("local", localMem);

        var rulesCls = Class.forName("com.fs.starfarer.campaign.rules.Rules");
        var bestM = rulesCls.getMethod("o00000", String.class, String.class, InteractionDialogAPI.class, Map.class);
        var allM = rulesCls.getMethod("Ò00000", String.class, String.class, InteractionDialogAPI.class, Map.class);

        RulesAPI rulesProxy = proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getBestMatching" -> {
                String trig = (String) a[1];
                RuleAPI matched = (RuleAPI) bestM.invoke(null, a[0], a[1], a[2], a[3]);
                events.add("FIRE_BEST:" + trig + ":" + (matched == null ? "null" : matched.getId()));
                yield matched;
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

        final boolean[] inSmallFont = {false};
        TextPanelAPI textPanel = proxy(TextPanelAPI.class, (p, m, a) -> switch (m.getName()) {
            case "setFontSmallInsignia" -> { inSmallFont[0] = true; events.add("FONT_SMALL"); yield null; }
            case "setFontInsignia" -> { inSmallFont[0] = false; events.add("FONT_NORMAL"); yield null; }
            case "highlightInLastPara" -> {
                if (a.length == 2 && a[0] instanceof Color col && a[1] instanceof String[] args) {
                    events.add("HIGHLIGHT_LAST_PARA:" + colorTag(col) + ":" + Arrays.toString(args));
                } else if (a[0] instanceof Color[] cols) {
                    events.add("HIGHLIGHT_COLORS:" + cols.length);
                } else {
                    String[] args = (String[]) a[0];
                    events.add("HIGHLIGHT_LAST_PARA:" + Arrays.toString(args));
                }
                yield null;
            }
            case "setHighlightColorsInLastPara" -> {
                events.add("HIGHLIGHT_COLORS_LAST_PARA:" + Arrays.toString((Color[]) a[0]));
                yield null;
            }
            case "addParagraph" -> {
                String txt = (String) a[0];
                Color col = a.length >= 2 ? (Color) a[1] : null;
                boolean isOwnAddTextSmall = inSmallFont[0] && col != null && !txt.startsWith("失去了 ");
                if (isOwnAddTextSmall) {
                    capturedOwnTexts.add(txt);
                }
                boolean mask = maskAllDisplayText || (maskOwnAddTextSmallOnly && isOwnAddTextSmall);
                events.add("ADD_PARA:" + colorTag(col) + ":" + (mask ? "<TEXT>" : txt));
                yield null;
            }
            default -> throw new AssertionError("TextPanelAPI." + m.getName());
        });

        OptionPanelAPI optionPanel = proxy(OptionPanelAPI.class, (p, m, a) -> switch (m.getName()) {
            case "clearOptions" -> { events.add("CLEAR_OPTIONS"); yield null; }
            case "addOption" -> {
                String optText = a[0] == null ? "" : a[0].toString();
                events.add("ADD_OPTION:" + a[1] + ":" + (maskAllDisplayText ? (!optText.isEmpty()) : optText));
                yield null;
            }
            case "setTooltip" -> { events.add("SET_TOOLTIP:" + a[0]); yield null; }
            case "setEnabled" -> { events.add("SET_ENABLED:" + a[0] + ":" + a[1]); yield null; }
            default -> throw new AssertionError("OptionPanelAPI." + m.getName());
        });

        VisualPanelAPI visualPanel = proxy(VisualPanelAPI.class, (p, m, a) -> switch (m.getName()) {
            case "hideSecondPerson" -> { events.add("HIDE_SECOND_PERSON"); yield null; }
            case "showFleetInfo" -> { events.add("SHOW_FLEET_INFO"); yield null; }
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
            default -> throw new AssertionError("MarketAPI." + m.getName());
        });

        PersonAPI activePerson = proxy(PersonAPI.class, (pp, pm, pa) -> switch (pm.getName()) {
            case "getId" -> "tt_commander";
            case "getNameString" -> "Commander";
            default -> throw new AssertionError("ActivePersonAPI." + pm.getName());
        });

        ImportantPeopleAPI importantPeople = proxy(ImportantPeopleAPI.class, (p, m, a) -> {
            if ("getPerson".equals(m.getName())) {
                String pid = (String) a[0];
                return proxy(PersonAPI.class, (pp, pm, pa) -> switch (pm.getName()) {
                    case "getId" -> pid;
                    case "getMarket" -> mockMarket;
                    case "setPortraitSprite" -> {
                        events.add("SET_PORTRAIT:" + pid + ":" + pa[0]);
                        yield null;
                    }
                    default -> throw new AssertionError("PersonAPI." + pm.getName());
                });
            }
            throw new AssertionError("ImportantPeopleAPI." + m.getName());
        });

        MutableCharacterStatsAPI playerStats = proxy(MutableCharacterStatsAPI.class, (p, m, a) -> {
            throw new AssertionError("MutableCharacterStatsAPI." + m.getName());
        });

        MutableValue creditsMutable = new MutableValue(100000.0f);

        CargoAPI playerCargo = proxy(CargoAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCredits" -> creditsMutable;
            default -> throw new AssertionError("CargoAPI." + m.getName());
        });

        CampaignFleetAPI playerFleet = proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCargo" -> playerCargo;
            case "getMemoryWithoutUpdate" -> newNativeMemory();
            case "getBattle" -> null;
            case "getNameWithFactionKeepCase" -> "Player Fleet";
            default -> throw new AssertionError("PlayerFleetAPI." + m.getName());
        });

        Set<String> targetTags = new LinkedHashSet<>();
        SectorEntityToken targetEntity = (SectorEntityToken) Proxy.newProxyInstance(
                CampaignFleetAPI.class.getClassLoader(),
                new Class<?>[]{CampaignFleetAPI.class},
                (p, m, a) -> switch (m.getName()) {
                    case "getMemoryWithoutUpdate" -> entityMem;
                    case "getCustomInteractionDialogImageVisual" -> null;
                    case "getMarket" -> null;
                    case "getActivePerson" -> activePerson;
                    case "setActivePerson" -> {
                        events.add("SET_ACTIVE_PERSON:" + a[0]);
                        yield null;
                    }
                    case "getContainingLocation" -> null;
                    case "getBattle" -> null;
                    case "getNameWithFactionKeepCase" -> "Tri-Tachyon Detachment";
                    case "getAI" -> null;
                    case "clearAssignments" -> { events.add("FLEET_CLEAR_ASSIGNMENTS"); yield null; }
                    case "removeScriptsOfClass" -> {
                        events.add("FLEET_REMOVE_SCRIPTS:" + ((Class<?>) a[0]).getSimpleName());
                        yield null;
                    }
                    case "addAssignment" -> {
                        events.add("FLEET_ADD_ASSIGNMENT:" + a[0] + ":" + (a[1] == null ? "null" : "entity"));
                        yield null;
                    }
                    case "hasTag" -> targetTags.contains((String) a[0]);
                    case "addTag" -> {
                        targetTags.add((String) a[0]);
                        events.add("ENTITY_ADD_TAG:" + a[0]);
                        yield null;
                    }
                    case "addScript" -> {
                        EveryFrameScript efs = (EveryFrameScript) a[0];
                        events.add("ENTITY_ADD_SCRIPT:" + efs.getClass().getName());
                        yield null;
                    }
                    default -> throw new AssertionError("CampaignFleetAPI." + m.getName());
                });

        CharacterDataAPI charData = proxy(CharacterDataAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getMemoryWithoutUpdate" -> playerMem;
            default -> throw new AssertionError("CharacterDataAPI." + m.getName());
        });

        LocationAPI hyperspace = proxy(LocationAPI.class, (p, m, a) -> switch (m.getName()) {
            case "createToken" -> proxy(SectorEntityToken.class, (tp, tm, ta) -> {
                throw new AssertionError("HyperspaceToken." + tm.getName());
            });
            default -> throw new AssertionError("LocationAPI." + m.getName());
        });

        SectorAPI sector = proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getRules" -> rulesProxy;
            case "getImportantPeople" -> importantPeople;
            case "getPlayerFleet" -> playerFleet;
            case "getPlayerStats" -> playerStats;
            case "getCharacterData" -> charData;
            case "getHyperspace" -> hyperspace;
            case "getMemoryWithoutUpdate" -> globalMem;
            case "adjustPlayerReputation" -> {
                Object target = a[1];
                String targetDesc = target instanceof PersonAPI per ? per.getId() : String.valueOf(target);
                events.add("ADJUST_REP:" + targetDesc + ":" + a[0].getClass().getSimpleName());
                yield new ReputationAdjustmentResult(0.1f);
            }
            default -> throw new AssertionError("SectorAPI." + m.getName());
        });
        Global.setSector(sector);

        Global.setSettings(proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCurrentState" -> GameState.CAMPAIGN;
            case "isDevMode" -> false;
            case "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getBonusXP" -> 0f;
            case "getColor" -> new Color(((String) a[0]).hashCode());
            case "getHighlightColor" -> new Color(0x112233);
            case "getNegativeHighlightColor" -> new Color(0x445566);
            case "getPositiveHighlightColor" -> new Color(0x223344);
            case "getSpriteName" -> "graphics/portraits/" + a[0] + "_" + a[1] + ".png";
            default -> throw new AssertionError("SettingsAPI." + m.getName());
        }));

        InteractionDialogPlugin plugin = (InteractionDialogPlugin) Proxy.newProxyInstance(
                RuleBasedDialog.class.getClassLoader(),
                new Class<?>[]{InteractionDialogPlugin.class, RuleBasedDialog.class},
                (p, m, a) -> switch (m.getName()) {
                    case "notifyActivePersonChanged" -> { events.add("NOTIFY_ACTIVE_PERSON_CHANGED"); yield null; }
                    default -> throw new AssertionError("RuleBasedDialog." + m.getName());
                });

        InteractionDialogAPI dialog = proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getTextPanel" -> textPanel;
            case "getOptionPanel" -> optionPanel;
            case "getVisualPanel" -> visualPanel;
            case "getInteractionTarget" -> targetEntity;
            case "getPlugin" -> plugin;
            default -> throw new AssertionError("InteractionDialogAPI." + m.getName());
        });

        FleetInteractionDialogPluginImpl.inConversation = true;
        rule.runScript(dialog, memoryMap);
        events.add("CREDITS_AFTER:" + creditsMutable.get());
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
                "Load warnings changed across stock/baseline/candidate");
        System.out.println("Loaded rules: 10627 across stock/baseline/candidate; warnings identical: "
                + stockRes.warnings.size());

        int totalExpressionsChecked = 0;
        int totalAddTextSmall = 0;
        List<String> allChecked = new ArrayList<>(TARGET_9_RIDS);
        allChecked.add(HELD_RID);
        for (String rid : allChecked) {
            boolean maskLiteral = !rid.equals(HELD_RID);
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
                String sSig = exprSignature(sExprs.get(i), maskLiteral);
                String bSig = exprSignature(bExprs.get(i), maskLiteral);
                String cSig = exprSignature(cExprs.get(i), maskLiteral);
                check(sSig.equals(bSig) && bSig.equals(cSig),
                        rid + " expr[" + i + "] mismatch:\n  stock=" + sSig + "\n  cand=" + cSig);
                if (maskLiteral && sSig.startsWith("CMD[com.fs.starfarer.api.impl.campaign.rulecmd.AddTextSmall")) {
                    totalAddTextSmall++;
                }
                totalExpressionsChecked++;
            }
        }
        check(totalAddTextSmall == 9, "Expected 9 target AddTextSmall commands, got " + totalAddTextSmall);

        List<Scenario> scenarios = List.of(
                new Scenario("gaFCProbe2InvestigationStart", "gaFCProbe2InvestigationStart", 1, false, false),
                new Scenario("gaATGgetScanner5#held", "gaATGgetScanner5", 0, false, true),
                new Scenario("gaATGcontactYaribay4", "gaATGcontactYaribay4", 0, false, false),
                new Scenario("gaATGdaudMeetingHubA1#ans1to2", "gaATGdaudMeetingHubA1", 1, false, false),
                new Scenario("gaATGdaudMeetingHubA1#ans2to3", "gaATGdaudMeetingHubA1", 2, false, false),
                new Scenario("gaATGhegFleetScanTransmit3#gatesInactive", "gaATGhegFleetScanTransmit3", 0, false, false),
                new Scenario("gaATGhegFleetScanTransmit3#gatesActive", "gaATGhegFleetScanTransmit3", 0, true, false),
                new Scenario("gaATGttScanFleet2accept#scan1", "gaATGttScanFleet2accept", 0, false, false),
                new Scenario("gaATGttScanFleet2accept#scan6", "gaATGttScanFleet2accept", 5, false, false),
                new Scenario("gaATGjanusPrototype4", "gaATGjanusPrototype4", 0, false, false),
                new Scenario("gaATGzalMissionHubD2#askNicely", "gaATGzalMissionHubD2", 0, true, false),
                new Scenario("gaATGzalMissionHubD2#blunt", "gaATGzalMissionHubD2", 0, false, false),
                new Scenario("gaATGkantaRaidFinishedB", "gaATGkantaRaidFinishedB", 0, false, false),
                new Scenario("gaATGcottonRaidFinishedB", "gaATGcottonRaidFinishedB", 0, false, false)
        );

        Map<String, List<String>> stockMaskedTraces = new LinkedHashMap<>();
        Map<String, List<String>> stockOwnTexts = new LinkedHashMap<>();
        loadRulesNative(stockCsv, scratch.resolve("exec-stock"));
        for (Scenario sc : scenarios) {
            List<String> own = new ArrayList<>();
            stockMaskedTraces.put(sc.label,
                    executeScenarioTrace(sc, stockRes.byId.get(sc.rid), stockRes.byId, true, true, own));
            stockOwnTexts.put(sc.label, own);
        }

        Map<String, List<String>> baseSemiMaskedTraces = new LinkedHashMap<>();
        Map<String, List<String>> baseOwnTexts = new LinkedHashMap<>();
        loadRulesNative(baseCsv, scratch.resolve("exec-base"));
        for (Scenario sc : scenarios) {
            List<String> own = new ArrayList<>();
            baseSemiMaskedTraces.put(sc.label,
                    executeScenarioTrace(sc, baseRes.byId.get(sc.rid), baseRes.byId, false, true, own));
            baseOwnTexts.put(sc.label, own);
        }

        loadRulesNative(candCsv, scratch.resolve("exec-cand"));
        int totalTracesChecked = 0;
        for (Scenario sc : scenarios) {
            List<String> candOwnA = new ArrayList<>();
            List<String> candMasked = executeScenarioTrace(
                    sc, candRes.byId.get(sc.rid), candRes.byId, true, true, candOwnA);
            check(stockMaskedTraces.get(sc.label).equals(candMasked),
                    sc.label + ": stock vs cand masked control trace diverged");

            List<String> candOwnB = new ArrayList<>();
            List<String> candSemiMasked = executeScenarioTrace(
                    sc, candRes.byId.get(sc.rid), candRes.byId, false, true, candOwnB);
            check(baseSemiMaskedTraces.get(sc.label).equals(candSemiMasked),
                    sc.label + ": base vs cand cascaded display/control trace diverged\n  base="
                            + baseSemiMaskedTraces.get(sc.label) + "\n  cand=" + candSemiMasked);

            List<String> sOwn = stockOwnTexts.get(sc.label);
            List<String> bOwn = baseOwnTexts.get(sc.label);
            check(sOwn.equals(bOwn), sc.label + ": baseline AddTextSmall must match stock");
            check(sOwn.size() == candOwnB.size() && !sOwn.isEmpty(), sc.label + ": own AddTextSmall count mismatch");
            if (sc.held) {
                check(candOwnB.equals(sOwn), sc.label + ": held rule AddTextSmall must stay English");
            } else {
                for (int i = 0; i < candOwnB.size(); i++) {
                    check(!candOwnB.get(i).equals(sOwn.get(i)),
                            sc.label + ": AddTextSmall[" + i + "] stayed English: sOwn=" + sOwn + " candOwn=" + candOwnB);
                    check(!candOwnB.get(i).startsWith(" "), sc.label + ": AddTextSmall[" + i + "] unexpected leading space");
                }
            }
            totalTracesChecked++;
            System.out.println("  PASS [" + sc.label + "] ownParas=" + candOwnB.size()
                    + " events=" + candSemiMasked.size());
        }

        // Native negative controls on RC9 A parser
        var aCls = Class.forName("com.fs.starfarer.campaign.rules.A");
        String refSig = exprSignature(
                aCls.getConstructor(String.class).newInstance("AddTextSmall \"Found 2 of 3 probes\" highlight"),
                true);
        String badColorSig = exprSignature(
                aCls.getConstructor(String.class).newInstance("AddTextSmall \"找到了 3 个探测器中的 2 个\" bad"),
                true);
        check(!refSig.equals(badColorSig), "Negative control failed to detect color drift");

        Object leadingSpaceExpr = aCls.getConstructor(String.class).newInstance("AddTextSmall \" 找到了 3 个探测器中的 2 个\" highlight");
        @SuppressWarnings("unchecked")
        List<Misc.Token> leadingParams = (List<Misc.Token>) aCls.getMethod("getCommandParams").invoke(leadingSpaceExpr);
        check(leadingParams.get(0).string.startsWith(" "), "Negative control failed to detect leading space");

        String hlRefSig = exprSignature(
                aCls.getConstructor(String.class).newInstance("Highlight \"Janus Device\""),
                false);
        String hlBadSig = exprSignature(
                aCls.getConstructor(String.class).newInstance("Highlight \"'双面神' 装置\""),
                false);
        check(!hlRefSig.equals(hlBadSig), "Negative control failed to detect Highlight drift");

        System.out.println("PASS VerifyScript9Batch4Native: rules=9(+1 held), addTextSmall=9, exprs="
                + totalExpressionsChecked + ", traces=" + totalTracesChecked
                + ", warnings=" + stockRes.warnings.size());
    }
}
