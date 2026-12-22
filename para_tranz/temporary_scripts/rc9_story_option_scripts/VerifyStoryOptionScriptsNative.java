import com.fs.starfarer.api.EveryFrameScript;
import com.fs.starfarer.api.FactoryAPI;
import com.fs.starfarer.api.GameState;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.SoundPlayerAPI;
import com.fs.starfarer.api.campaign.CampaignClockAPI;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.CargoAPI;
import com.fs.starfarer.api.campaign.CharacterDataAPI;
import com.fs.starfarer.api.campaign.CommDirectoryAPI;
import com.fs.starfarer.api.campaign.FactionAPI;
import com.fs.starfarer.api.campaign.FleetDataAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.InteractionDialogPlugin;
import com.fs.starfarer.api.campaign.LocationAPI;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.RuleBasedDialog;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.StarSystemAPI;
import com.fs.starfarer.api.campaign.StoryPointActionDelegate;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.VisualPanelAPI;
import com.fs.starfarer.api.campaign.econ.EconomyAPI;
import com.fs.starfarer.api.campaign.econ.MarketAPI;
import com.fs.starfarer.api.campaign.listeners.ListenerManagerAPI;
import com.fs.starfarer.api.campaign.rules.ExpressionAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.Option;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.characters.ImportantPeopleAPI;
import com.fs.starfarer.api.characters.MutableCharacterStatsAPI;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.graphics.SpriteAPI;
import com.fs.starfarer.api.impl.campaign.FleetInteractionDialogPluginImpl;
import com.fs.starfarer.api.impl.campaign.rulecmd.CallEvent;
import com.fs.starfarer.api.impl.campaign.rulecmd.SetStoryOption;
import com.fs.starfarer.api.ui.LabelAPI;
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
import org.lwjgl.util.vector.Vector2f;

/**
 * Isolated RC9 native verification for the 39 approved and 3 held B4 SetStoryOption scripts.
 */
public final class VerifyStoryOptionScriptsNative {
    private static final String RULES_REL = "data/campaign/rules.csv";
    private static final String SET_STORY_CMD =
            "com.fs.starfarer.api.impl.campaign.rulecmd.SetStoryOption";

    private record ManifestRow(
            String rid,
            boolean held,
            String optionId,
            String optionOwnerId,
            int numPoints,
            String bonusXpId,
            String soundId,
            String enLogText,
            String zhLogText,
            List<String> variables
    ) {}

    private record CapturedStoryOption(
            String optionId,
            int numPoints,
            float bonusXpFraction,
            String soundId,
            String paramsBonusXpId,
            String paramsSoundId,
            String paramsLogText,
            String delegateLogText
    ) {}

    private static void check(boolean ok, String msg) {
        if (!ok) throw new AssertionError(msg);
    }

    private static <T> T proxy(Class<T> iface, java.lang.reflect.InvocationHandler h) {
        return iface.cast(Proxy.newProxyInstance(iface.getClassLoader(), new Class<?>[]{iface}, h));
    }

    static void bootParser() throws Exception {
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
        loader.set(null, new JavaSourceClassLoader(VerifyStoryOptionScriptsNative.class.getClassLoader()));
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

    static final class LoadResult {
        final Map<String, RuleAPI> byId;
        final List<String> warnings;

        LoadResult(Map<String, RuleAPI> byId, List<String> warnings) {
            this.byId = byId;
            this.warnings = warnings;
        }
    }

    static LoadResult loadRulesNative(Path csvPath, Path scratchRoot) throws Exception {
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

    static String exprSignature(Object exprObj, boolean maskSetStoryOptionLogText) throws Exception {
        Class<?> aCls = exprObj.getClass();
        String cmdClass = (String) aCls.getMethod("getCommandClass").invoke(exprObj);
        Object opEnum = aCls.getMethod("getOperatorEnum").invoke(exprObj);
        Misc.Token first = (Misc.Token) aCls.getMethod("getFirst").invoke(exprObj);
        Misc.Token second = (Misc.Token) aCls.getMethod("getSecond").invoke(exprObj);
        @SuppressWarnings("unchecked")
        List<Misc.Token> params = (List<Misc.Token>) aCls.getMethod("getCommandParams").invoke(exprObj);
        String rawStr = (String) aCls.getMethod("getString").invoke(exprObj);

        if (SET_STORY_CMD.equals(cmdClass)) {
            check(params != null && (params.size() == 3 || params.size() == 5),
                    "Unexpected SetStoryOption param count: " + rawStr);
            int lastIdx = params.size() - 1;
            check(params.get(lastIdx).isLiteral(), "SetStoryOption last param must be LITERAL: " + rawStr);
            List<String> head = new ArrayList<>();
            for (int i = 0; i < lastIdx; i++) {
                head.add(params.get(i).type + ":" + params.get(i).string);
            }
            String logPart = maskSetStoryOptionLogText ? "<LOG_TEXT>" : params.get(lastIdx).string;
            return "CMD[" + cmdClass + "|op=" + opEnum + "|argc=" + params.size()
                    + "|head=" + head + "|log=" + logPart + "]";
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
            if (v instanceof CallEvent.CallableEvent) {
                snap.put(k, "<CallableEvent>");
            } else {
                snap.put(k, v);
            }
        }
        return snap;
    }

    private static FactionAPI mockFaction(String fid) {
        return proxy(FactionAPI.class, (fp, fm, fa) -> switch (fm.getName()) {
            case "getId" -> fid;
            case "getColor", "getBaseUIColor" -> new Color(fid.hashCode());
            case "getCustomBoolean" -> false;
            case "isPlayerFaction" -> "player".equals(fid);
            case "pickShip" -> List.of();
            case "getFleetTypeName" -> String.valueOf(fa[0]);
            default -> throw new AssertionError("FactionAPI(" + fid + ")." + fm.getName());
        });
    }

    private static PersonAPI mockPerson(String pid) {
        return proxy(PersonAPI.class, (pp, pm, pa) -> switch (pm.getName()) {
            case "getId" -> pid;
            case "getNameString" -> "Person:" + pid;
            case "getFaction" -> mockFaction("independent");
            default -> throw new AssertionError("PersonAPI(" + pid + ")." + pm.getName());
        });
    }

    private record ExecTrace(List<String> events, List<CapturedStoryOption> storyOptions) {}

    private static ExecTrace executeRuleTrace(
            String rid,
            RuleAPI rule,
            Map<String, RuleAPI> allRules,
            boolean maskAllDisplayText,
            boolean maskStoryLogText,
            boolean held,
            float relativeStrength
    ) throws Exception {
        List<String> events = new ArrayList<>();
        List<CapturedStoryOption> storyOptions = new ArrayList<>();

        MemoryAPI globalMem = newNativeMemory();
        MemoryAPI playerMem = newNativeMemory();
        MemoryAPI entityMem = newNativeMemory();
        MemoryAPI marketMem = newNativeMemory();
        MemoryAPI localMem = newNativeMemory();

        playerMem.set("$name", "Tester");
        localMem.set("$gaDA_widget", "DATA_WIDGET_VAL");
        localMem.set("$gaRR_costNormal", 10000f);
        localMem.set("$extr_storyCost", 5000f);
        localMem.set("$jabr_storyCost", 5000f);
        localMem.set("$fwt_thingDesc", "FWT_THING_DESC_VAL");
        entityMem.set("$pwi_item", "PWI_ITEM_VAL");
        entityMem.set("$pwi2_item", "PWI2_ITEM_VAL");
        entityMem.set("$fwt_thing", "FWT_THING_VAL");
        entityMem.set("$relativeStrength", relativeStrength);

        CallEvent.CallableEvent gaFcRef = (ruleId, dialog, params, memoryMap) -> {
            events.add("CALL_EVENT:gaFC_ref:" + params.stream().map(t -> t.string).toList());
            return true;
        };
        entityMem.set("$gaFC_ref", gaFcRef);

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

        TextPanelAPI textPanel = proxy(TextPanelAPI.class, (p, m, a) -> switch (m.getName()) {
            case "setFontSmallInsignia" -> { events.add("FONT_SMALL"); yield null; }
            case "setFontInsignia" -> { events.add("FONT_NORMAL"); yield null; }
            case "highlightInLastPara" -> {
                if (a.length == 2 && a[1] instanceof String[] arr) {
                    events.add("HIGHLIGHT_LAST_PARA:" + Arrays.toString(arr));
                } else if (a.length == 1 && a[0] instanceof String[] arr) {
                    events.add("HIGHLIGHT_LAST_PARA:" + Arrays.toString(arr));
                } else {
                    events.add("HIGHLIGHT_LAST_PARA:" + Arrays.toString(a));
                }
                yield null;
            }
            case "addPara" -> {
                String txt = (String) a[0];
                events.add("ADD_PARA_CALL:" + (maskAllDisplayText ? "<TEXT>" : txt));
                yield proxy(LabelAPI.class, (lp, lm, la) -> switch (lm.getName()) {
                    case "setHighlightColors", "setHighlight" -> null;
                    default -> throw new AssertionError("LabelAPI." + lm.getName());
                });
            }
            case "addParagraph" -> {
                String txt = (String) a[0];
                events.add("ADD_PARA:" + (maskAllDisplayText ? "<TEXT>" : txt));
                yield null;
            }
            default -> throw new AssertionError("TextPanelAPI." + m.getName());
        });

        final Map<String, Object[]> pendingMakeStory = new LinkedHashMap<>();

        OptionPanelAPI optionPanel = proxy(OptionPanelAPI.class, (p, m, a) -> switch (m.getName()) {
            case "clearOptions" -> { events.add("CLEAR_OPTIONS"); yield null; }
            case "addOption" -> {
                String optText = a[0] == null ? "" : a[0].toString();
                events.add("ADD_OPTION:" + a[1] + ":" + (maskAllDisplayText ? (!optText.isEmpty()) : optText));
                yield null;
            }
            case "setTooltip" -> {
                events.add("SET_TOOLTIP:" + a[0] + ":" + (maskAllDisplayText ? (a[1] != null) : a[1]));
                yield null;
            }
            case "setTooltipHighlights" -> {
                String[] arr = (String[]) a[1];
                events.add("SET_TOOLTIP_HIGHLIGHTS:" + a[0] + ":" + (maskAllDisplayText ? arr.length : Arrays.toString(arr)));
                yield null;
            }
            case "setTooltipHighlightColors" -> {
                Color[] cols = (Color[]) a[1];
                events.add("SET_TOOLTIP_COLORS:" + a[0] + ":" + cols.length);
                yield null;
            }
            case "setEnabled" -> { events.add("SET_ENABLED:" + a[0] + ":" + a[1]); yield null; }
            case "addOptionTooltipAppender" -> {
                events.add("ADD_STORY_TOOLTIP:" + a[0]);
                yield null;
            }
            case "addOptionConfirmation" -> {
                events.add("ADD_STORY_CONFIRM:" + a[0] + ":" + (a[1] != null));
                yield null;
            }
            case "setStoryOptionParams" -> {
                String oid = String.valueOf(a[0]);
                SetStoryOption.StoryOptionParams params = (SetStoryOption.StoryOptionParams) a[1];
                StoryPointActionDelegate del = (StoryPointActionDelegate) a[2];
                Object[] mk = pendingMakeStory.get(oid);
                check(mk != null, rid + ": setStoryOptionParams without makeStoryOption for " + oid);
                float bonusFrac = (Float) mk[2];
                boolean mask = maskAllDisplayText || (maskStoryLogText && !held);
                events.add("SET_STORY_PARAMS:" + oid + ":" + params.numPoints + ":"
                        + params.bonusXPID + ":" + params.soundId + ":"
                        + (mask ? "<LOG_TEXT>" : params.logText));
                storyOptions.add(new CapturedStoryOption(
                        oid,
                        (Integer) mk[1],
                        bonusFrac,
                        (String) mk[3],
                        params.bonusXPID,
                        params.soundId,
                        params.logText,
                        del.getLogText()
                ));
                yield null;
            }
            default -> throw new AssertionError("OptionPanelAPI." + m.getName());
        });

        VisualPanelAPI visualPanel = proxy(VisualPanelAPI.class, (p, m, a) -> switch (m.getName()) {
            case "showImagePortion" -> {
                events.add("SHOW_IMAGE:" + a[0] + ":" + a[1]);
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

        PersonAPI activePerson = mockPerson("active_person");
        ImportantPeopleAPI importantPeople = proxy(ImportantPeopleAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getPerson" -> mockPerson((String) a[0]);
            default -> throw new AssertionError("ImportantPeopleAPI." + m.getName());
        });

        MutableCharacterStatsAPI playerStats = proxy(MutableCharacterStatsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getStoryPoints" -> 5;
            default -> throw new AssertionError("MutableCharacterStatsAPI." + m.getName());
        });

        MutableValue credits = new MutableValue(50000f);
        CargoAPI playerCargo = proxy(CargoAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCredits" -> credits;
            default -> throw new AssertionError("CargoAPI." + m.getName());
        });

        CampaignFleetAPI playerFleet = proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCargo" -> playerCargo;
            case "getMemoryWithoutUpdate" -> newNativeMemory();
            case "getBattle" -> null;
            case "getNameWithFactionKeepCase" -> "Player Fleet";
            case "isValidPlayerFleet" -> true;
            case "getLocation" -> new Vector2f(0f, 0f);
            default -> throw new AssertionError("PlayerFleetAPI." + m.getName());
        });

        Set<String> targetTags = new LinkedHashSet<>();
        SectorEntityToken targetEntity = (SectorEntityToken) Proxy.newProxyInstance(
                CampaignFleetAPI.class.getClassLoader(),
                new Class<?>[]{CampaignFleetAPI.class},
                (p, m, a) -> switch (m.getName()) {
                    case "getMemoryWithoutUpdate" -> entityMem;
                    case "getCustomInteractionDialogImageVisual" -> null;
                    case "getMarket" -> mockMarket;
                    case "getFaction" -> mockFaction("independent");
                    case "getActivePerson" -> activePerson;
                    case "getContainingLocation" -> null;
                    case "getBattle" -> null;
                    case "getNameWithFactionKeepCase" -> "Target Entity";
                    case "getAI" -> null;
                    case "getLocation" -> new Vector2f(100f, 100f);
                    case "isHostileTo" -> false;
                    case "hasTag" -> targetTags.contains((String) a[0]);
                    case "addTag" -> {
                        targetTags.add((String) a[0]);
                        events.add("ENTITY_ADD_TAG:" + a[0]);
                        yield null;
                    }
                    default -> throw new AssertionError("CampaignFleetAPI." + m.getName());
                });

        StarSystemAPI mockSystem = proxy(StarSystemAPI.class, (sp, sm, sa) -> {
            throw new AssertionError("StarSystemAPI." + sm.getName());
        });
        FactoryAPI factoryProxy = proxy(FactoryAPI.class, (fp, fm, fa) -> {
            throw new AssertionError("FactoryAPI." + fm.getName());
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
        LocationAPI hyperspace = proxy(LocationAPI.class, (p, m, a) -> {
            throw new AssertionError("LocationAPI." + m.getName());
        });

        SectorAPI sector = proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getRules" -> rulesProxy;
            case "getImportantPeople" -> importantPeople;
            case "getPlayerFleet" -> playerFleet;
            case "getPlayerStats" -> playerStats;
            case "getPlayerFaction" -> mockFaction("player");
            case "getCharacterData" -> charData;
            case "getHyperspace" -> hyperspace;
            case "getPlayerMemoryWithoutUpdate" -> playerMem;
            case "getMemoryWithoutUpdate" -> globalMem;
            case "getClock" -> clock;
            case "getListenerManager" -> listenerMgr;
            case "getEconomy" -> economy;
            case "getStarSystem" -> mockSystem;
            case "getFaction" -> mockFaction((String) a[0]);
            case "isExtMode" -> false;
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
        try {
            Field facField = Global.class.getDeclaredField("factory");
            facField.setAccessible(true);
            facField.set(null, factoryProxy);
        } catch (NoSuchFieldException ignored) {
            for (Field f : Global.class.getDeclaredFields()) {
                if (f.getType().equals(FactoryAPI.class)) {
                    f.setAccessible(true);
                    f.set(null, factoryProxy);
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
            case "getBonusXP" -> {
                String bxpId = (String) a[0];
                events.add("GET_BONUS_XP:" + bxpId);
                yield (float) (Math.abs(bxpId.hashCode() % 50) + 25) / 100f;
            }
            case "getSprite" -> proxy(SpriteAPI.class, (sp, sm, sa) -> switch (sm.getName()) {
                case "getWidth" -> 480f;
                case "getHeight" -> 300f;
                default -> throw new AssertionError("SpriteAPI." + sm.getName());
            });
            case "getColor" -> switch ((String) a[0]) {
                case "buttonShortcut", "highlight" -> new Color(0x112233);
                case "textFriendColor" -> new Color(0x223344);
                case "negativeHighlightColor", "bad" -> new Color(0x445566);
                default -> new Color(((String) a[0]).hashCode());
            };
            case "getHighlightColor" -> new Color(0x112233);
            case "getNegativeHighlightColor" -> new Color(0x445566);
            case "getPositiveHighlightColor" -> new Color(0x223344);
            case "fileExistsInCommon" -> false;
            case "writeJSONToCommon" -> null;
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
            case "makeStoryOption" -> {
                String oid = String.valueOf(a[0]);
                pendingMakeStory.put(oid, a);
                events.add("MAKE_STORY_OPTION:" + oid + ":" + a[1] + ":" + a[2] + ":" + a[3]);
                yield null;
            }
            case "setOptionColor" -> {
                events.add("SET_OPTION_COLOR:" + a[0]);
                yield null;
            }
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
        return new ExecTrace(events, storyOptions);
    }

    private static List<ManifestRow> loadManifestTsv(Path path) throws Exception {
        List<ManifestRow> rows = new ArrayList<>();
        for (String line : Files.readAllLines(path, StandardCharsets.UTF_8)) {
            if (line.isBlank()) continue;
            String[] cols = Arrays.stream(line.split("\t", -1))
                    .map(s -> new String(Base64.getDecoder().decode(s), StandardCharsets.UTF_8))
                    .toArray(String[]::new);
            check(cols.length == 10, "Invalid manifest row: " + line);
            List<String> vars = cols[9].isEmpty() ? List.of() : Arrays.asList(cols[9].split(","));
            rows.add(new ManifestRow(
                    cols[0],
                    Boolean.parseBoolean(cols[1]),
                    cols[2],
                    cols[3],
                    Integer.parseInt(cols[4]),
                    cols[5],
                    cols[6],
                    cols[7],
                    cols[8],
                    vars
            ));
        }
        return rows;
    }

    private static String replaceTestTokens(String text) {
        return text
                .replace("$gaDA_widget", "DATA_WIDGET_VAL")
                .replace("$entity.pwi_item", "PWI_ITEM_VAL")
                .replace("$entity.pwi2_item", "PWI2_ITEM_VAL")
                .replace("$entity.fwt_thing", "FWT_THING_VAL");
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 5, "usage: <stock.csv> <baseline.csv> <candidate.csv> <manifest.tsv> <scratchDir>");
        Path stockCsv = Path.of(args[0]);
        Path baseCsv = Path.of(args[1]);
        Path candCsv = Path.of(args[2]);
        List<ManifestRow> manifest = loadManifestTsv(Path.of(args[3]));
        Path scratch = Path.of(args[4]);

        long approvedCount = manifest.stream().filter(r -> !r.held).count();
        long heldCount = manifest.stream().filter(r -> r.held).count();
        check(approvedCount == 39 && heldCount == 3,
                "Expected 39 approved + 3 held rows, got " + approvedCount + " + " + heldCount);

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

        // 1. AST signatures + native option ownership check across stock/base/candidate.
        int totalExpressionsChecked = 0;
        int totalStoryOptionCmds = 0;
        for (ManifestRow row : manifest) {
            RuleAPI sRule = stockRes.byId.get(row.rid);
            RuleAPI bRule = baseRes.byId.get(row.rid);
            RuleAPI cRule = candRes.byId.get(row.rid);
            check(sRule != null && bRule != null && cRule != null, "Missing rule: " + row.rid);

            for (RuleAPI r : List.of(
                    stockRes.byId.get(row.optionOwnerId),
                    baseRes.byId.get(row.optionOwnerId),
                    candRes.byId.get(row.optionOwnerId))) {
                check(r != null, "Missing option owner rule: " + row.optionOwnerId);
                boolean foundOpt = r.getOptions().stream().anyMatch(opt -> row.optionId.equals(opt.id));
                check(foundOpt, row.rid + ": option " + row.optionId + " missing in " + row.optionOwnerId);
            }

            List<ExpressionAPI> sExprs = sRule.getScriptCopy();
            List<ExpressionAPI> bExprs = bRule.getScriptCopy();
            List<ExpressionAPI> cExprs = cRule.getScriptCopy();
            check(sExprs.size() == bExprs.size() && bExprs.size() == cExprs.size(),
                    row.rid + ": script expression count changed");

            boolean mask = !row.held;
            int foundSetStory = 0;
            for (int i = 0; i < sExprs.size(); i++) {
                String sSig = exprSignature(sExprs.get(i), mask);
                String bSig = exprSignature(bExprs.get(i), mask);
                String cSig = exprSignature(cExprs.get(i), mask);
                check(sSig.equals(bSig) && bSig.equals(cSig),
                        row.rid + " expr[" + i + "] mismatch:\n  stock=" + sSig + "\n  cand=" + cSig);
                if (sSig.startsWith("CMD[" + SET_STORY_CMD)) {
                    foundSetStory++;
                    totalStoryOptionCmds++;
                }
                totalExpressionsChecked++;
            }
            check(foundSetStory == 1, row.rid + ": expected 1 SetStoryOption command, got " + foundSetStory);
        }
        check(totalStoryOptionCmds == 42, "Expected 42 SetStoryOption commands, got " + totalStoryOptionCmds);

        // 2. Execute all 42 rules on stock, base, candidate and verify parameters + logText + traces.
        Map<String, ExecTrace> stockTraces = new LinkedHashMap<>();
        loadRulesNative(stockCsv, scratch.resolve("exec-stock"));
        for (ManifestRow row : manifest) {
            stockTraces.put(row.rid, executeRuleTrace(
                    row.rid, stockRes.byId.get(row.rid), stockRes.byId, true, true, row.held, 0f));
        }

        Map<String, ExecTrace> baseTraces = new LinkedHashMap<>();
        loadRulesNative(baseCsv, scratch.resolve("exec-base"));
        for (ManifestRow row : manifest) {
            baseTraces.put(row.rid, executeRuleTrace(
                    row.rid, baseRes.byId.get(row.rid), baseRes.byId, false, true, row.held, 0f));
        }

        loadRulesNative(candCsv, scratch.resolve("exec-cand"));
        int verifiedExecCount = 0;
        for (ManifestRow row : manifest) {
            ExecTrace candMasked = executeRuleTrace(
                    row.rid, candRes.byId.get(row.rid), candRes.byId, true, true, row.held, 0f);
            check(stockTraces.get(row.rid).events.equals(candMasked.events),
                    row.rid + ": stock vs cand masked control trace diverged");

            ExecTrace candSemi = executeRuleTrace(
                    row.rid, candRes.byId.get(row.rid), candRes.byId, false, true, row.held, 0f);
            check(baseTraces.get(row.rid).events.equals(candSemi.events),
                    row.rid + ": base vs cand semi-masked trace diverged");

            List<CapturedStoryOption> sOpts = stockTraces.get(row.rid).storyOptions;
            List<CapturedStoryOption> bOpts = baseTraces.get(row.rid).storyOptions;
            List<CapturedStoryOption> cOpts = candSemi.storyOptions;
            check(sOpts.size() == 1 && bOpts.size() == 1 && cOpts.size() == 1,
                    row.rid + ": expected 1 captured StoryOption");
            CapturedStoryOption sOpt = sOpts.get(0);
            CapturedStoryOption bOpt = bOpts.get(0);
            CapturedStoryOption cOpt = cOpts.get(0);

            check(sOpt.optionId.equals(row.optionId) && cOpt.optionId.equals(row.optionId),
                    row.rid + ": optionId mismatch");
            check(sOpt.numPoints == row.numPoints && cOpt.numPoints == row.numPoints,
                    row.rid + ": numPoints mismatch");
            check(Float.compare(sOpt.bonusXpFraction, cOpt.bonusXpFraction) == 0,
                    row.rid + ": bonusXPFraction mismatch");
            check(sOpt.paramsBonusXpId.equals(row.bonusXpId) && cOpt.paramsBonusXpId.equals(row.bonusXpId),
                    row.rid + ": bonusXPID mismatch");
            check(sOpt.paramsSoundId.equals(row.soundId) && cOpt.paramsSoundId.equals(row.soundId),
                    row.rid + ": soundId mismatch");

            String expectedEnResolved = replaceTestTokens(row.enLogText);
            String expectedZhResolved = replaceTestTokens(row.zhLogText);
            check(sOpt.paramsLogText.equals(expectedEnResolved) && sOpt.delegateLogText.equals(expectedEnResolved),
                    row.rid + ": stock resolved logText mismatch: " + sOpt.paramsLogText);
            check(bOpt.paramsLogText.equals(expectedEnResolved),
                    row.rid + ": base resolved logText must stay English");
            if (row.held) {
                check(cOpt.paramsLogText.equals(expectedEnResolved) && cOpt.delegateLogText.equals(expectedEnResolved),
                        row.rid + ": held rule must stay English in candidate");
            } else {
                check(cOpt.paramsLogText.equals(expectedZhResolved) && cOpt.delegateLogText.equals(expectedZhResolved),
                        row.rid + ": candidate resolved logText mismatch: " + cOpt.paramsLogText);
                for (String var : row.variables) {
                    String replaced = replaceTestTokens(var);
                    check(cOpt.paramsLogText.contains(replaced),
                            row.rid + ": candidate logText missing replaced variable " + replaced);
                }
            }
            verifiedExecCount++;
        }

        // 3. Dispatch positive and negative controls (GAVIPRevSetStoryOption & DialogOptionSelected).
        ExecTrace revNotWeaker = executeRuleTrace(
                "gaVIPRevengeOpenComm#notWeaker",
                candRes.byId.get("gaVIPRevengeOpenComm"),
                candRes.byId,
                false,
                true,
                false,
                0f);
        check(revNotWeaker.events.contains("FIRE_BEST:GAVIPRevSetStoryOption:gaVIPRevengeStoryNotWeaker"),
                "Positive dispatch failed for gaVIPRevengeStoryNotWeaker");
        check(revNotWeaker.storyOptions.size() == 1
                        && revNotWeaker.storyOptions.get(0).paramsLogText.equals("欺骗这个被 Kanta 派来消灭你的雇佣兵"),
                "Cascaded gaVIPRevengeStoryNotWeaker logText mismatch");

        ExecTrace revWeaker = executeRuleTrace(
                "gaVIPRevengeOpenComm#weaker",
                candRes.byId.get("gaVIPRevengeOpenComm"),
                candRes.byId,
                false,
                true,
                false,
                1.5f);
        check(revWeaker.events.contains("FIRE_BEST:GAVIPRevSetStoryOption:gaVIPRevengeStoryWeaker"),
                "Negative-branch dispatch failed for gaVIPRevengeStoryWeaker");
        check(revWeaker.storyOptions.isEmpty(),
                "Weaker branch must NOT register SetStoryOption");

        var rulesCls = Class.forName("com.fs.starfarer.campaign.rules.Rules");
        var bestM = rulesCls.getMethod("o00000", String.class, String.class, InteractionDialogAPI.class, Map.class);
        Map<String, MemoryAPI> optMem = new LinkedHashMap<>();
        optMem.put("global", newNativeMemory());
        optMem.put("player", newNativeMemory());
        optMem.put("entity", newNativeMemory());
        optMem.put("market", newNativeMemory());
        MemoryAPI optLocal = newNativeMemory();
        optMem.put("local", optLocal);
        for (String[] pair : new String[][]{
                {"shroudedSubstrateBegin", "shroudedSubstrateBegin2"},
                {"mercs_convince", "mercs_convincedOpt"},
                {"gaDA_kantaSentMe", "gaDAKantaSentMe"},
                {"gaVIP_revTrick", "gaVIPRevengeTrick"},
                {"pk_hackStory", "PKHackStorySel"},
        }) {
            optLocal.set("$option", pair[0]);
            RuleAPI matched = (RuleAPI) bestM.invoke(null, "", "DialogOptionSelected", null, optMem);
            check(matched != null && matched.getId().equals(pair[1]),
                    "DialogOptionSelected dispatch failed for " + pair[0] + " -> " + (matched == null ? "null" : matched.getId()));
        }
        optLocal.set("$option", "__nonexistent_story_opt__");
        RuleAPI bogus = (RuleAPI) bestM.invoke(null, "", "DialogOptionSelected", null, optMem);
        check(bogus == null, "Negative dispatch control failed: matched " + (bogus == null ? "null" : bogus.getId()));

        // 4. Native A parser negative controls for SetStoryOption parameters & control lines.
        var aCls = Class.forName("com.fs.starfarer.campaign.rules.A");
        String refSig = exprSignature(
                aCls.getConstructor(String.class).newInstance(
                        "SetStoryOption shroudedSubstrateBegin 1 analyzeSubstrate technology \"Analyzed Shrouded Substrate\""),
                true);
        for (String tampered : List.of(
                "SetStoryOption wrong_opt_id 1 analyzeSubstrate technology \"已分析渊幕基质\"",
                "SetStoryOption shroudedSubstrateBegin 2 analyzeSubstrate technology \"已分析渊幕基质\"",
                "SetStoryOption shroudedSubstrateBegin 1 wrongBonusId technology \"已分析渊幕基质\"",
                "SetStoryOption shroudedSubstrateBegin 1 analyzeSubstrate general \"已分析渊幕基质\"",
                "SetStoryOption shroudedSubstrateBegin technology \"已分析渊幕基质\"")) {
            String badSig = exprSignature(aCls.getConstructor(String.class).newInstance(tampered), true);
            check(!refSig.equals(badSig), "Negative control failed to reject: " + tampered);
        }

        String heldRefSig = exprSignature(
                aCls.getConstructor(String.class).newInstance(
                        "SetStoryOption gaVIP_mercSendFake 1 gaVIP_mercSendFake general \"Tricked mercenary looking to kidnap Kanta's relative\""),
                false);
        String heldTamperSig = exprSignature(
                aCls.getConstructor(String.class).newInstance(
                        "SetStoryOption gaVIP_mercSendFake 1 gaVIP_mercSendFake general \"欺骗雇佣兵说他试图绑架 Kanta 的亲属\""),
                false);
        check(!heldRefSig.equals(heldTamperSig), "Negative control failed to reject held rule tamper");

        System.out.println("PASS VerifyStoryOptionScriptsNative: approved=39(+3 held), exprs="
                + totalExpressionsChecked + ", executed=" + verifiedExecCount
                + ", warnings=" + stockRes.warnings.size());
    }
}
