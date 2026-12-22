import com.fs.starfarer.api.EveryFrameScript;
import com.fs.starfarer.api.GameState;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.SoundPlayerAPI;
import com.fs.starfarer.api.campaign.CampaignClockAPI;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.CargoAPI;
import com.fs.starfarer.api.campaign.CharacterDataAPI;
import com.fs.starfarer.api.campaign.CommDirectoryAPI;
import com.fs.starfarer.api.campaign.CommDirectoryEntryAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.InteractionDialogPlugin;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.ReputationActionResponsePlugin.ReputationAdjustmentResult;
import com.fs.starfarer.api.campaign.RuleBasedDialog;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.VisualPanelAPI;
import com.fs.starfarer.api.campaign.econ.CommoditySpecAPI;
import com.fs.starfarer.api.campaign.econ.EconomyAPI;
import com.fs.starfarer.api.campaign.econ.MarketAPI;
import com.fs.starfarer.api.campaign.listeners.ListenerManagerAPI;
import com.fs.starfarer.api.campaign.rules.ExpressionAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.characters.ImportantPeopleAPI;
import com.fs.starfarer.api.characters.MutableCharacterStatsAPI;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.graphics.SpriteAPI;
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
 * Isolated RC9 native verification for the 9 AddTextSmall $script batch6 keys
 * plus the held commented-out rule (lptPostAccept).
 */
public final class VerifyScript9Batch6Native {
    private static final String RULES_REL = "data/campaign/rules.csv";

    private static final List<String> TARGET_9_RIDS = List.of(
            "rdsmFinishedRaid",
            "rdsmPlanetGetDataDistraction2",
            "rdsmreturnToContact2",
            "RSOMfakeAccept",
            "rsomDidRaidOutro",
            "rsomAvoidCombatOutro",
            "defaultDaudHolo2",
            "ZGRmakePitch9both2",
            "ZGRstartPitch9threat2"
    );

    private static final String HELD_RID = "lptPostAccept";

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
        loader.set(null, new JavaSourceClassLoader(VerifyScript9Batch6Native.class.getClassLoader()));
        Global.setSettings(proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCurrentState" -> GameState.CAMPAIGN;
            case "isDevMode" -> false;
            case "isInGame" -> false;
            case "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getBonusXP" -> 0f;
            case "getColor" -> switch ((String) a[0]) {
                case "buttonShortcut", "highlight" -> new Color(0x112233);
                case "textFriendColor" -> new Color(0x223344);
                case "negativeHighlightColor", "bad" -> new Color(0x445566);
                default -> new Color(((String) a[0]).hashCode());
            };
            case "getHighlightColor" -> new Color(0x112233);
            case "getNegativeHighlightColor" -> new Color(0x445566);
            case "getPositiveHighlightColor" -> new Color(0x223344);
            case "getSpriteName" -> "graphics/portraits/" + a[0] + "_" + a[1] + ".png";
            case "fileExistsInCommon" -> false;
            case "writeJSONToCommon" -> null;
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

    private record Scenario(
            String label,
            String rid,
            int mode,
            boolean held,
            int expectedOwnAddTextSmall
    ) {}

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
        globalMem.set("$rdsm_ref", (CallEvent.CallableEvent) (ruleId, dialog, params, memoryMap) -> {
            events.add("CALL_EVENT:rdsm_ref:" + params.stream().map(t -> t.string).toList());
            return true;
        });
        globalMem.set("$rsom_ref", (CallEvent.CallableEvent) (ruleId, dialog, params, memoryMap) -> {
            events.add("CALL_EVENT:rsom_ref:" + params.stream().map(t -> t.string).toList());
            return true;
        });
        localMem.set("$mHub", (CallEvent.CallableEvent) (ruleId, dialog, params, memoryMap) -> {
            events.add("CALL_EVENT:mHub:" + params.stream().map(t -> t.string).toList());
            return true;
        });

        switch (rid) {
            case HELD_RID -> {
                localMem.set("$missionId", "lpt");
                playerMem.set("$shipOrFleet", "ship");
            }
            case "rdsmFinishedRaid", "rdsmPlanetGetDataDistraction2" ->
                    localMem.set("$rdsm_megacorpName", "Tri-Tachyon");
            case "rdsmreturnToContact2" -> {
                localMem.set("$personName", "Contact");
                localMem.set("$heOrShe", "she");
            }
            case "RSOMfakeAccept" -> {
                localMem.set("$missionId", "rsom");
                localMem.set("$heOrShe", "she");
                localMem.set("$HeOrShe", "She");
                localMem.set("$hisOrHer", "her");
            }
            case "rsomDidRaidOutro", "rsomAvoidCombatOutro" -> {
                localMem.set("$rsom_productID", "luxury_goods");
                localMem.set("$rsom_quantity", 10);
                localMem.set("$rsom_contactName", "Broker");
                localMem.set("$rsom_product", "luxury goods");
            }
            case "defaultDaudHolo2" -> {
                // Uses FireAllIntercept for PopulateOptions.
            }
            case "ZGRmakePitch9both2" -> {
                if (sc.mode >= 1) globalMem.set("$foundOneslaught", true);
                if (sc.mode >= 2) globalMem.set("$gaveZGRoneslaughtAccess", true);
                if (sc.mode == 3) globalMem.set("$foundZGRabyssMercs", true);
            }
            case "ZGRstartPitch9threat2" -> {
                if (sc.mode == 1) globalMem.set("$foundZGRabyssMercs", true);
            }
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

        final RuleAPI[] pendingRandomOrRule = {null};
        RulesAPI rulesProxy = proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getBestMatching" -> {
                String trig = (String) a[1];
                if ("FireAllIntercept".equals(trig)) {
                    String firedTrig = localMem.getString("$fireAllTrigger");
                    if ("PopulateOptions".equals(firedTrig)) {
                        events.add("FIRE_ALL_INTERCEPT:" + firedTrig);
                        RuleAPI synth = proxy(RuleAPI.class, (rp, rm, ra) -> switch (rm.getName()) {
                            case "getId" -> "SYNTH_INTERCEPT";
                            case "pickText" -> null;
                            case "runScript" -> {
                                events.add("SYNTH_INTERCEPT_RUN:" + firedTrig);
                                yield null;
                            }
                            default -> throw new AssertionError("SynthRule." + rm.getName());
                        });
                        yield synth;
                    }
                }
                RuleAPI matched = (RuleAPI) bestM.invoke(null, a[0], a[1], a[2], a[3]);
                events.add("FIRE_BEST:" + trig + ":" + (matched == null ? "null" : matched.getId()));
                if (matched != null && matched.getText().size() > 1) {
                    pendingRandomOrRule[0] = matched;
                }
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
                events.add("HIGHLIGHT_LAST_PARA:" + colorTag((Color) a[0]));
                yield null;
            }
            case "addPara" -> {
                String txt = (String) a[0];
                Color col = a.length >= 2 && a[1] instanceof Color c ? c : null;
                events.add("ADD_PARA_CALL:" + colorTag(col) + ":" + txt);
                yield null;
            }
            case "addParagraph" -> {
                String txt = (String) a[0];
                Color col = a.length >= 2 ? (Color) a[1] : null;
                boolean isOwnAddTextSmall = inSmallFont[0]
                        && !new Color(0x223344).equals(col)
                        && !new Color(0x445566).equals(col);
                if (isOwnAddTextSmall) {
                    capturedOwnTexts.add(txt);
                }
                if (!isOwnAddTextSmall && pendingRandomOrRule[0] != null) {
                    RuleAPI orRule = pendingRandomOrRule[0];
                    pendingRandomOrRule[0] = null;
                    boolean validChoice = orRule.getText().stream()
                            .map(choice -> Misc.replaceTokensFromMemory(choice, memoryMap))
                            .anyMatch(txt::equals);
                    check(validChoice, orRule.getId() + ": unexpected random OR text: " + txt);
                    events.add("ADD_PARA:" + colorTag(col) + ":<OR_CHOICE:" + orRule.getId() + ">");
                    yield null;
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
            case "showPersonInfo" -> {
                PersonAPI person = (PersonAPI) a[0];
                events.add("SHOW_PERSON_INFO:" + person.getId() + ":" + a[1] + ":" + a[2]);
                yield null;
            }
            case "showFleetInfo" -> { events.add("SHOW_FLEET_INFO"); yield null; }
            case "showImagePortion" -> {
                events.add("SHOW_IMAGE_PORTION:" + a[0] + ":" + a[1]);
                yield null;
            }
            default -> throw new AssertionError("VisualPanelAPI." + m.getName());
        });

        CommDirectoryAPI commDir = proxy(CommDirectoryAPI.class, (p, m, a) -> {
            throw new AssertionError("CommDirectoryAPI." + m.getName());
        });

        MarketAPI mockMarket = proxy(MarketAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCommDirectory" -> commDir;
            case "getPlanetEntity" -> null;
            default -> throw new AssertionError("MarketAPI." + m.getName());
        });

        PersonAPI activePerson = proxy(PersonAPI.class, (pp, pm, pa) -> switch (pm.getName()) {
            case "getId" -> "active_person";
            case "getNameString" -> "Active Person";
            default -> throw new AssertionError("ActivePersonAPI." + pm.getName());
        });

        ImportantPeopleAPI importantPeople = proxy(ImportantPeopleAPI.class, (p, m, a) -> {
            throw new AssertionError("ImportantPeopleAPI." + m.getName());
        });

        MutableCharacterStatsAPI playerStats = proxy(MutableCharacterStatsAPI.class, (p, m, a) -> {
            throw new AssertionError("MutableCharacterStatsAPI." + m.getName());
        });

        MutableValue credits = new MutableValue(0f);
        CargoAPI playerCargo = proxy(CargoAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCredits" -> credits;
            case "addCommodity" -> {
                events.add("CARGO_ADD:" + a[0] + ":" + a[1]);
                yield null;
            }
            default -> throw new AssertionError("CargoAPI." + m.getName());
        });

        CampaignFleetAPI playerFleet = proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCargo" -> playerCargo;
            case "getMemoryWithoutUpdate" -> newNativeMemory();
            case "getBattle" -> null;
            case "getNameWithFactionKeepCase" -> "Player Fleet";
            case "isValidPlayerFleet" -> true;
            default -> throw new AssertionError("PlayerFleetAPI." + m.getName());
        });

        SectorEntityToken targetEntity = (SectorEntityToken) Proxy.newProxyInstance(
                CampaignFleetAPI.class.getClassLoader(),
                new Class<?>[]{CampaignFleetAPI.class},
                (p, m, a) -> switch (m.getName()) {
                    case "getMemoryWithoutUpdate" -> entityMem;
                    case "getCustomInteractionDialogImageVisual" -> null;
                    case "getMarket" -> mockMarket;
                    case "getActivePerson" -> activePerson;
                    case "getContainingLocation" -> null;
                    case "getBattle" -> null;
                    case "getNameWithFactionKeepCase" -> "Target Entity";
                    case "getAI" -> null;
                    default -> throw new AssertionError("CampaignFleetAPI." + m.getName());
                });

        CharacterDataAPI charData = proxy(CharacterDataAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getMemoryWithoutUpdate" -> playerMem;
            default -> throw new AssertionError("CharacterDataAPI." + m.getName());
        });

        CampaignClockAPI clock = proxy(CampaignClockAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getTimestamp" -> 123456L;
            default -> throw new AssertionError("CampaignClockAPI." + m.getName());
        });

        ListenerManagerAPI listenerMgr = proxy(ListenerManagerAPI.class, (p, m, a) -> {
            throw new AssertionError("ListenerManagerAPI." + m.getName());
        });

        EconomyAPI economy = proxy(EconomyAPI.class, (p, m, a) -> {
            throw new AssertionError("EconomyAPI." + m.getName());
        });

        SoundPlayerAPI soundPlayer = proxy(SoundPlayerAPI.class, (p, m, a) -> {
            throw new AssertionError("SoundPlayerAPI." + m.getName());
        });

        SectorAPI sector = proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getRules" -> rulesProxy;
            case "getImportantPeople" -> importantPeople;
            case "getPlayerFleet" -> playerFleet;
            case "getPlayerStats" -> playerStats;
            case "getCharacterData" -> charData;
            case "getPlayerMemoryWithoutUpdate" -> playerMem;
            case "getMemoryWithoutUpdate" -> globalMem;
            case "getClock" -> clock;
            case "getListenerManager" -> listenerMgr;
            case "getEconomy" -> economy;
            case "adjustPlayerReputation" -> {
                Object target = a[1];
                String targetDesc = target instanceof PersonAPI per ? per.getId() : String.valueOf(target);
                events.add("ADJUST_REP:" + targetDesc + ":" + a[0].getClass().getSimpleName());
                yield new ReputationAdjustmentResult(0.1f);
            }
            default -> throw new AssertionError("SectorAPI." + m.getName());
        });
        Global.setSector(sector);

        try {
            Field spField = Global.class.getDeclaredField("soundPlayer");
            spField.setAccessible(true);
            spField.set(null, soundPlayer);
        } catch (NoSuchFieldException ignored) {
            for (Field f : Global.class.getDeclaredFields()) {
                if (f.getType().equals(SoundPlayerAPI.class)) {
                    f.setAccessible(true);
                    f.set(null, soundPlayer);
                }
            }
        }

        Global.setSettings(proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCurrentState" -> GameState.CAMPAIGN;
            case "isDevMode" -> false;
            case "isInGame" -> false;
            case "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getBonusXP" -> 0f;
            case "getColor" -> switch ((String) a[0]) {
                case "buttonShortcut", "highlight" -> new Color(0x112233);
                case "textFriendColor" -> new Color(0x223344);
                case "negativeHighlightColor", "bad" -> new Color(0x445566);
                default -> new Color(((String) a[0]).hashCode());
            };
            case "getHighlightColor" -> new Color(0x112233);
            case "getNegativeHighlightColor" -> new Color(0x445566);
            case "getPositiveHighlightColor" -> new Color(0x223344);
            case "getSpriteName" -> "graphics/portraits/" + a[0] + "_" + a[1] + ".png";
            case "fileExistsInCommon" -> false;
            case "writeJSONToCommon" -> null;
            case "getSprite" -> proxy(SpriteAPI.class, (sp, sm, sa) -> switch (sm.getName()) {
                case "getWidth" -> 480f;
                case "getHeight" -> 300f;
                default -> throw new AssertionError("SpriteAPI." + sm.getName());
            });
            case "getCommoditySpec" -> {
                String cid = (String) a[0];
                yield proxy(CommoditySpecAPI.class, (cp2, cm, ca) -> switch (cm.getName()) {
                    case "getId" -> cid;
                    case "getName" -> "Commodity:" + cid;
                    case "getLowerCaseName" -> "commodity:" + cid;
                    case "isMeta" -> false;
                    default -> throw new AssertionError("CommoditySpecAPI." + cm.getName());
                });
            }
            default -> throw new AssertionError("SettingsAPI." + m.getName());
        }));

        InteractionDialogPlugin plugin = (InteractionDialogPlugin) Proxy.newProxyInstance(
                RuleBasedDialog.class.getClassLoader(),
                new Class<?>[]{InteractionDialogPlugin.class, RuleBasedDialog.class},
                (p, m, a) -> {
                    throw new AssertionError("RuleBasedDialog." + m.getName());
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
        events.add("CREDITS_AFTER:" + credits.get());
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
        check(baseRes.byId.get("contactPrintAcceptTextGeneric").getText()
                        .equals(candRes.byId.get("contactPrintAcceptTextGeneric").getText()),
                "contactPrintAcceptTextGeneric OR variants changed between baseline and candidate");
        System.out.println("Loaded rules: 10627 across stock/baseline/candidate; warnings identical: "
                + stockRes.warnings.size());

        int totalExpressionsChecked = 0;
        int totalAddTextSmall = 0;
        List<String> allChecked = new ArrayList<>(TARGET_9_RIDS);
        allChecked.add(HELD_RID);
        for (String rid : allChecked) {
            boolean maskLiteral = !HELD_RID.equals(rid);
            RuleAPI sRule = stockRes.byId.get(rid);
            RuleAPI bRule = baseRes.byId.get(rid);
            RuleAPI cRule = candRes.byId.get(rid);
            check(sRule != null && bRule != null && cRule != null, "Missing rule: " + rid);

            List<ExpressionAPI> sExprs = sRule.getScriptCopy();
            List<ExpressionAPI> bExprs = bRule.getScriptCopy();
            List<ExpressionAPI> cExprs = cRule.getScriptCopy();
            check(sExprs.size() == bExprs.size() && bExprs.size() == cExprs.size(),
                    rid + ": script expression count changed");
            if (rid.equals(HELD_RID)) {
                // #AddTextSmall comment line is skipped by Rules, leaving 0 active expressions.
                check(sExprs.isEmpty(), rid + ": expected 0 active expressions, got " + sExprs.size());
            }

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
        check(totalAddTextSmall == 10, "Expected 10 target AddTextSmall commands, got " + totalAddTextSmall);

        List<Scenario> scenarios = List.of(
                new Scenario("lptPostAccept#held", HELD_RID, 0, true, 0),
                new Scenario("rdsmFinishedRaid", "rdsmFinishedRaid", 0, false, 1),
                new Scenario("rdsmPlanetGetDataDistraction2", "rdsmPlanetGetDataDistraction2", 0, false, 1),
                new Scenario("rdsmreturnToContact2", "rdsmreturnToContact2", 0, false, 1),
                new Scenario("RSOMfakeAccept", "RSOMfakeAccept", 0, false, 1),
                new Scenario("rsomDidRaidOutro", "rsomDidRaidOutro", 0, false, 1),
                new Scenario("rsomAvoidCombatOutro", "rsomAvoidCombatOutro", 0, false, 1),
                new Scenario("defaultDaudHolo2", "defaultDaudHolo2", 0, false, 1),
                new Scenario("ZGRmakePitch9both2#default", "ZGRmakePitch9both2", 0, false, 2),
                new Scenario("ZGRmakePitch9both2#omki", "ZGRmakePitch9both2", 1, false, 2),
                new Scenario("ZGRmakePitch9both2#omkiGave", "ZGRmakePitch9both2", 2, false, 2),
                new Scenario("ZGRmakePitch9both2#abyssMercs", "ZGRmakePitch9both2", 3, false, 2),
                new Scenario("ZGRstartPitch9threat2#default", "ZGRstartPitch9threat2", 0, false, 1),
                new Scenario("ZGRstartPitch9threat2#abyssMercs", "ZGRstartPitch9threat2", 1, false, 1)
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
            check(sOwn.size() == candOwnB.size(), sc.label + ": own AddTextSmall count mismatch");
            check(candOwnB.size() == sc.expectedOwnAddTextSmall,
                    sc.label + ": expected " + sc.expectedOwnAddTextSmall + " AddTextSmall, got " + candOwnB.size());
            if (sc.expectedOwnAddTextSmall > 0) {
                for (int i = 0; i < candOwnB.size(); i++) {
                    check(!candOwnB.get(i).equals(sOwn.get(i)),
                            sc.label + ": AddTextSmall[" + i + "] stayed English: sOwn=" + sOwn + " candOwn=" + candOwnB);
                    check(!candOwnB.get(i).startsWith(" "),
                            sc.label + ": AddTextSmall[" + i + "] unexpected leading space");
                }
            }
            totalTracesChecked++;
            System.out.println("  PASS [" + sc.label + "] ownParas=" + candOwnB.size()
                    + " events=" + candSemiMasked.size());
        }

        // Native negative controls on RC9 A parser
        var aCls = Class.forName("com.fs.starfarer.campaign.rules.A");
        String refSig = exprSignature(
                aCls.getConstructor(String.class).newInstance("AddTextSmall \"Transferred datacore\" highlight"),
                true);
        String badColorSig = exprSignature(
                aCls.getConstructor(String.class).newInstance("AddTextSmall \"已移交数据核心\" bad"),
                true);
        check(!refSig.equals(badColorSig), "Negative control failed to detect color drift");

        String noColorSig = exprSignature(
                aCls.getConstructor(String.class).newInstance("AddTextSmall \"已移交数据核心\""),
                true);
        check(!refSig.equals(noColorSig), "Negative control failed to detect removed color");

        Object leadingSpaceExpr = aCls.getConstructor(String.class).newInstance("AddTextSmall \" 已移交数据核心\" highlight");
        @SuppressWarnings("unchecked")
        List<Misc.Token> leadingParams = (List<Misc.Token>) aCls.getMethod("getCommandParams").invoke(leadingSpaceExpr);
        check(leadingParams.get(0).string.startsWith(" "), "Negative control failed to detect leading space");

        System.out.println("PASS VerifyScript9Batch6Native: rules=9(+1 held), addTextSmall=10, exprs="
                + totalExpressionsChecked + ", traces=" + totalTracesChecked
                + ", warnings=" + stockRes.warnings.size());
    }
}
