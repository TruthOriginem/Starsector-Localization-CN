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
import com.fs.starfarer.api.campaign.ReputationActionResponsePlugin.ReputationAdjustmentResult;
import com.fs.starfarer.api.campaign.RuleBasedDialog;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.StarSystemAPI;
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
import com.fs.starfarer.api.combat.ShipVariantAPI;
import com.fs.starfarer.api.combat.StatBonus;
import com.fs.starfarer.api.fleet.FleetMemberAPI;
import com.fs.starfarer.api.fleet.FleetMemberType;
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
import org.lwjgl.util.vector.Vector2f;

/**
 * Isolated RC9 native verification for the 5 AddTextSmall $script batch8 keys
 * plus the 3 held rules (lcMakeDealSelAgainReview, lcMakeDealProposal2, mk1_explore7).
 */
public final class VerifyScript5Batch8Native {
    private static final String RULES_REL = "data/campaign/rules.csv";

    private static final List<String> TARGET_5_RIDS = List.of(
            "anhDiktatPatrolMixedEnd",
            "SDMakeDealSel",
            "SDMakeDealSelCom2",
            "SDHAmakeDealSelComReject2",
            "mk1_explore8"
    );

    private static final List<String> HELD_3_RIDS = List.of(
            "lcMakeDealSelAgainReview",
            "lcMakeDealProposal2",
            "mk1_explore7"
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
        loader.set(null, new JavaSourceClassLoader(VerifyScript5Batch8Native.class.getClassLoader()));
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

    private static PersonAPI mockPerson(String pid) {
        return proxy(PersonAPI.class, (pp, pm, pa) -> switch (pm.getName()) {
            case "getId" -> pid;
            case "getNameString" -> "Person:" + pid;
            case "getFaction" -> mockFaction("sindrian_diktat");
            default -> throw new AssertionError("PersonAPI(" + pid + ")." + pm.getName());
        });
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
        localMem.set("$personFaction.id", "sindrian_diktat");

        CallEvent.CallableEvent anhCallable = (ruleId, dialog, params, memoryMap) -> {
            events.add("CALL_EVENT:anh_ref:" + params.stream().map(t -> t.string).toList());
            return true;
        };
        entityMem.set("$anh_ref", anhCallable);

        switch (rid) {
            case "anhDiktatPatrolMixedEnd" -> {
                // Executes AddTextSmall, Call $entity.anh_ref makeUnimportant, AddCredits 8000, AdjustRep*, MakeOtherFleet*.
            }
            case "lcMakeDealSelAgainReview", "lcMakeDealProposal2" -> {
                // Held rules modifying SetTooltip/SetTooltipHighlights alongside AddTextSmall.
            }
            case "SDMakeDealSel" -> {
                // Single AddTextSmall highlight.
            }
            case "SDMakeDealSelCom2" -> {
                if (sc.mode == 1) {
                    localMem.set("$saidOptB", true);
                    localMem.set("$saidOptC", true);
                    localMem.set("$questionedDeal", true);
                }
            }
            case "SDHAmakeDealSelComReject2" -> {
                // Commission resignNoPenalty + AddTextSmall bad + AdjustRepActivePerson + AdjustRep.
            }
            case "mk1_explore7" -> {
                // Held rule modifying L4 AddText alongside 3 AddTextSmall bad lines.
            }
            case "mk1_explore8" -> {
                localMem.set("$canNotSalvage", true);
                localMem.set("$salvageLeaveText", "Leave");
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
                if (a.length == 2 && a[1] instanceof String[] arr) {
                    events.add("HIGHLIGHT_LAST_PARA:" + colorTag((Color) a[0]) + ":" + Arrays.toString(arr));
                } else if (a.length == 1 && a[0] instanceof String[] arr) {
                    events.add("HIGHLIGHT_LAST_PARA:" + Arrays.toString(arr));
                } else {
                    events.add("HIGHLIGHT_LAST_PARA:" + Arrays.toString(a));
                }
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
                // AddCredits calls AddRemoveCommodity.addCreditsGainText with posHighlight (0x223344).
                boolean isOwnAddTextSmall = inSmallFont[0] && !new Color(0x223344).equals(col);
                if (isOwnAddTextSmall) {
                    capturedOwnTexts.add(txt);
                }
                boolean mask = maskAllDisplayText || (maskOwnAddTextSmallOnly && isOwnAddTextSmall && !sc.held);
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
            default -> throw new AssertionError("OptionPanelAPI." + m.getName());
        });

        VisualPanelAPI visualPanel = proxy(VisualPanelAPI.class, (p, m, a) -> {
            throw new AssertionError("VisualPanelAPI." + m.getName());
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

        MutableCharacterStatsAPI playerStats = proxy(MutableCharacterStatsAPI.class, (p, m, a) -> {
            throw new AssertionError("MutableCharacterStatsAPI." + m.getName());
        });

        MutableValue credits = new MutableValue(0f);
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
                    case "getFaction" -> mockFaction("sindrian_diktat");
                    case "getActivePerson" -> activePerson;
                    case "getContainingLocation" -> null;
                    case "getBattle" -> null;
                    case "getNameWithFactionKeepCase" -> "Target Entity";
                    case "getAI" -> null;
                    case "getLocation" -> new Vector2f(100f, 100f);
                    case "isHostileTo" -> false;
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
                    default -> throw new AssertionError("CampaignFleetAPI." + m.getName());
                });

        MemoryAPI spawnedFleetMem = newNativeMemory();
        StatBonus spawnedDetectedRangeMod = new StatBonus();
        FleetDataAPI spawnedFleetData = proxy(FleetDataAPI.class, (fp, fm, fa) -> switch (fm.getName()) {
            case "addFleetMember" -> {
                events.add("SPAWN_FLEET_ADD_MEMBER");
                yield null;
            }
            case "setSyncNeeded", "syncIfNeeded", "sort" -> null;
            case "getMembersListCopy" -> List.of();
            default -> throw new AssertionError("FleetDataAPI." + fm.getName());
        });
        CampaignFleetAPI spawnedFleet = proxy(CampaignFleetAPI.class, (fp, fm, fa) -> switch (fm.getName()) {
            case "setInflater", "setName", "setTransponderOn" -> null;
            case "getMemoryWithoutUpdate" -> spawnedFleetMem;
            case "getFleetData" -> spawnedFleetData;
            case "getDetectedRangeMod" -> spawnedDetectedRangeMod;
            case "getCommanderStats" -> proxy(MutableCharacterStatsAPI.class, (sp, sm, sa) -> {
                throw new AssertionError("CommanderStats." + sm.getName());
            });
            case "forceSync" -> null;
            case "addScript" -> {
                events.add("SPAWN_FLEET_ADD_SCRIPT:" + aClassName(fa[0]));
                yield null;
            }
            case "addAssignmentAtStart" -> {
                events.add("SPAWN_FLEET_ASSIGN:" + fa[0]);
                yield null;
            }
            case "addAssignment" -> {
                events.add("SPAWN_FLEET_PATROL:" + fa[0]);
                yield null;
            }
            case "getAI" -> null;
            case "setLocation" -> {
                events.add("SPAWN_FLEET_LOC");
                yield null;
            }
            case "getLocation" -> new Vector2f(0f, 0f);
            default -> throw new AssertionError("SpawnedFleetAPI." + fm.getName());
        });

        StarSystemAPI mockSystem = proxy(StarSystemAPI.class, (sp, sm, sa) -> switch (sm.getName()) {
            case "createToken" -> {
                Vector2f tokLoc = new Vector2f((float) sa[0], (float) sa[1]);
                yield proxy(SectorEntityToken.class, (tp, tm, ta) -> switch (tm.getName()) {
                    case "getLocation" -> tokLoc;
                    default -> throw new AssertionError("SystemToken." + tm.getName());
                });
            }
            case "addEntity" -> {
                events.add("SYSTEM_ADD_ENTITY");
                yield null;
            }
            case "getEntityById" -> null;
            case "getAllEntities" -> List.of();
            default -> throw new AssertionError("StarSystemAPI." + sm.getName());
        });

        FactoryAPI factoryProxy = proxy(FactoryAPI.class, (fp, fm, fa) -> switch (fm.getName()) {
            case "createEmptyFleet" -> {
                events.add("CREATE_EMPTY_FLEET:" + fa[0] + ":" + fa[1]);
                yield spawnedFleet;
            }
            case "createFleetMember" -> proxy(FleetMemberAPI.class, (mp, mm, ma) -> switch (mm.getName()) {
                case "getRepairTracker" -> proxy(com.fs.starfarer.api.fleet.RepairTrackerAPI.class, (rp, rm, ra) -> switch (rm.getName()) {
                    case "setCR" -> null;
                    default -> throw new AssertionError("RepairTrackerAPI." + rm.getName());
                });
                case "getVariant" -> proxy(ShipVariantAPI.class, (vp, vm, va) -> switch (vm.getName()) {
                    case "getHullVariantId" -> "mock_variant";
                    default -> throw new AssertionError("ShipVariantAPI." + vm.getName());
                });
                default -> throw new AssertionError("FleetMemberAPI." + mm.getName());
            });
            default -> throw new AssertionError("FactoryAPI." + fm.getName());
        });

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
            case "getAllVariantIds" -> List.of();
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

    private static String aClassName(Object obj) {
        return obj == null ? "null" : obj.getClass().getSimpleName();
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
        List<String> allChecked = new ArrayList<>(TARGET_5_RIDS);
        allChecked.addAll(HELD_3_RIDS);
        for (String rid : allChecked) {
            boolean maskLiteral = !HELD_3_RIDS.contains(rid);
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
                new Scenario("anhDiktatPatrolMixedEnd", "anhDiktatPatrolMixedEnd", 0, false, 1),
                new Scenario("lcMakeDealSelAgainReview#held", "lcMakeDealSelAgainReview", 0, true, 1),
                new Scenario("lcMakeDealProposal2#held", "lcMakeDealProposal2", 0, true, 1),
                new Scenario("SDMakeDealSel", "SDMakeDealSel", 0, false, 1),
                new Scenario("SDMakeDealSelCom2#default", "SDMakeDealSelCom2", 0, false, 1),
                new Scenario("SDMakeDealSelCom2#questioned", "SDMakeDealSelCom2", 1, false, 1),
                new Scenario("SDHAmakeDealSelComReject2", "SDHAmakeDealSelComReject2", 0, false, 1),
                new Scenario("mk1_explore7#held", "mk1_explore7", 0, true, 3),
                new Scenario("mk1_explore8", "mk1_explore8", 0, false, 5)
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
            if (sc.held) {
                check(candOwnB.equals(sOwn), sc.label + ": held rule AddTextSmall must stay English");
            } else {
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
                aCls.getConstructor(String.class).newInstance("AddTextSmall \"Earmarks 50% of your fuel export gross profits for the Diktat\" highlight"),
                true);
        String badColorSig = exprSignature(
                aCls.getConstructor(String.class).newInstance("AddTextSmall \"将 50% 燃料产业毛利润交给 辛达强权\" bad"),
                true);
        check(!refSig.equals(badColorSig), "Negative control failed to detect color drift");

        String badRefSig = exprSignature(
                aCls.getConstructor(String.class).newInstance("AddTextSmall \"Sindrian Diktat commission lost\" bad"),
                true);
        String noColorSig = exprSignature(
                aCls.getConstructor(String.class).newInstance("AddTextSmall \"失去 辛达强权 的雇佣协议\""),
                true);
        check(!badRefSig.equals(noColorSig), "Negative control failed to detect removed color");

        Object leadingSpaceExpr = aCls.getConstructor(String.class).newInstance("AddTextSmall \" 将 50% 燃料产业毛利润交给 辛达强权\" highlight");
        @SuppressWarnings("unchecked")
        List<Misc.Token> leadingParams = (List<Misc.Token>) aCls.getMethod("getCommandParams").invoke(leadingSpaceExpr);
        check(leadingParams.get(0).string.startsWith(" "), "Negative control failed to detect leading space");

        String tipStock = exprSignature(
                aCls.getConstructor(String.class).newInstance("SetTooltip lcDealConfirm \"The Knights of Ludd will stop their interference.\""),
                false);
        String tipTamper = exprSignature(
                aCls.getConstructor(String.class).newInstance("SetTooltip lcDealConfirm \"卢德骑士团 将停止对你殖民地的介入。\""),
                false);
        check(!tipStock.equals(tipTamper), "Negative control failed to detect SetTooltip param change");

        String tipHlStock = exprSignature(
                aCls.getConstructor(String.class).newInstance("SetTooltipHighlights lcDealConfirm \"Knights of Ludd\" \"Luddic Majority\""),
                false);
        String tipHlTamper = exprSignature(
                aCls.getConstructor(String.class).newInstance("SetTooltipHighlights lcDealConfirm \"卢德骑士团\" \"卢德信众\""),
                false);
        check(!tipHlStock.equals(tipHlTamper), "Negative control failed to detect SetTooltipHighlights param change");

        String addTextStock = exprSignature(
                aCls.getConstructor(String.class).newInstance("AddText \"\\\"I think it's working.\\\" Their words are almost a whisper.\""),
                false);
        String addTextTamper = exprSignature(
                aCls.getConstructor(String.class).newInstance("AddText \"\\\"现在我觉得它起效了。\\\" 对方的声音近乎耳语。\""),
                false);
        check(!addTextStock.equals(addTextTamper), "Negative control failed to detect AddText param change");

        System.out.println("PASS VerifyScript5Batch8Native: rules=5(+3 held), addTextSmall=9, exprs="
                + totalExpressionsChecked + ", traces=" + totalTracesChecked
                + ", warnings=" + stockRes.warnings.size());
    }
}
