import com.fs.starfarer.api.EveryFrameScript;
import com.fs.starfarer.api.FactoryAPI;
import com.fs.starfarer.api.GameState;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.SoundPlayerAPI;
import com.fs.starfarer.api.campaign.CampaignClockAPI;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.CampaignProgressIndicatorAPI;
import com.fs.starfarer.api.campaign.CargoAPI;
import com.fs.starfarer.api.campaign.CharacterDataAPI;
import com.fs.starfarer.api.campaign.FactionAPI;
import com.fs.starfarer.api.campaign.FleetAssignment;
import com.fs.starfarer.api.campaign.FleetDataAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.LocationAPI;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.RepLevel;
import com.fs.starfarer.api.campaign.ReputationActionResponsePlugin.ReputationAdjustmentResult;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.StoryPointActionDelegate;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.VisualPanelAPI;
import com.fs.starfarer.api.campaign.ai.CampaignFleetAIAPI;
import com.fs.starfarer.api.campaign.comm.IntelManagerAPI;
import com.fs.starfarer.api.campaign.econ.EconomyAPI;
import com.fs.starfarer.api.campaign.listeners.ListenerManagerAPI;
import com.fs.starfarer.api.campaign.rules.ExpressionAPI;
import com.fs.starfarer.api.campaign.rules.MemKeys;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.characters.FullName;
import com.fs.starfarer.api.characters.ImportantPeopleAPI;
import com.fs.starfarer.api.characters.ImportantPeopleAPI.PersonDataAPI;
import com.fs.starfarer.api.characters.MutableCharacterStatsAPI;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.characters.RelationshipAPI;
import com.fs.starfarer.api.combat.ShipAPI;
import com.fs.starfarer.api.combat.ShipHullSpecAPI;
import com.fs.starfarer.api.combat.ShipVariantAPI;
import com.fs.starfarer.api.fleet.FleetMemberAPI;
import com.fs.starfarer.api.fleet.RepairTrackerAPI;
import com.fs.starfarer.api.graphics.SpriteAPI;
import com.fs.starfarer.api.impl.campaign.CoreRuleTokenReplacementGeneratorImpl;
import com.fs.starfarer.api.impl.campaign.missions.hub.BaseMissionHub;
import com.fs.starfarer.api.impl.campaign.rulecmd.AddText;
import com.fs.starfarer.api.impl.campaign.rulecmd.ApplyCRDamage;
import com.fs.starfarer.api.impl.campaign.rulecmd.CallEvent;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireAll;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.api.impl.campaign.rulecmd.GiveOtherFleetAssignment;
import com.fs.starfarer.api.impl.campaign.rulecmd.MakeOtherFleetDoThing;
import com.fs.starfarer.api.impl.campaign.rulecmd.SetOptionText;
import com.fs.starfarer.api.impl.campaign.rulecmd.SetStoryOption;
import com.fs.starfarer.api.impl.campaign.rulecmd.ShowMapMarker;
import com.fs.starfarer.api.impl.campaign.rulecmd.Wait;
import com.fs.starfarer.api.ui.LabelAPI;
import com.fs.starfarer.api.util.Misc;
import com.fs.starfarer.api.util.Misc.Token;
import com.fs.starfarer.api.util.MutableValue;
import com.fs.starfarer.api.util.RuleException;
import com.fs.starfarer.campaign.CampaignEngine;
import com.fs.starfarer.campaign.rules.Memory;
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
import org.lwjgl.util.vector.Vector2f;

/**
 * Isolated RC9 native verification for the 19 followup $script clues (15 approved, 4 held):
 * full Rules.o00000 load, AST/Misc.tokenize parity, real rule dispatch & command execution,
 * and positive/negative controls across all 7 command families + 4 held locks.
 */
public final class VerifyScriptFollowupReuseNative {
    private static final String RULES_REL = "data/campaign/rules.csv";

    private static final List<String> APPROVED_IDS = List.of(
            "customsInspectionAgree",
            "tOffPatrolOpenComm",
            "tOffPatrolOpenCommUnknown",
            "tOffPatrolOpenCommTOn",
            "cargoScanFirstComms",
            "asebOpenMHOptionText",
            "gaDataGiveDataNegotiateAcceptCoords",
            "anhDiktatPatrolGreeting",
            "anhDiktatPatrolAgainOptionC",
            "anhDiktatPatrolRights",
            "anhDiktatPatrolSearch",
            "plEnforcerComplySel",
            "plArmadaComms",
            "hegInvestigatorComplySelWk",
            "hegInvestigatorComplySel"
    );

    private static final List<String> HELD_IDS = List.of(
            "tOffPatrolOpenCommNotFirstTime",
            "gaDataPirateConvBeforeGotData",
            "gaDataPirateConvAfterGotData",
            "gaDataGiveCoordsSel"
    );

    private static final Set<String> DISPLAY_CMD_CLASSES = Set.of(
            Wait.class.getName(),
            GiveOtherFleetAssignment.class.getName(),
            AddText.class.getName(),
            SetStoryOption.class.getName(),
            SetOptionText.class.getName(),
            MakeOtherFleetDoThing.class.getName(),
            ApplyCRDamage.class.getName(),
            ShowMapMarker.class.getName()
    );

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
        Global.setSettings(proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCurrentState" -> GameState.CAMPAIGN;
            case "isDevMode", "isInGame", "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt", "getCodeFor" -> 1;
            case "getBonusXP" -> 0f;
            case "getColor" -> new Color(0x224466);
            case "getHighlightColor" -> new Color(0x112233);
            case "getPositiveHighlightColor" -> new Color(0x223344);
            case "getNegativeHighlightColor" -> Color.RED;
            case "getSpriteName" -> "graphics/icons/intel/discovered_entity.png";
            case "getSprite" -> proxy(SpriteAPI.class, (sp, sm, sa) -> switch (sm.getName()) {
                case "getWidth", "getHeight" -> 128f;
                default -> sm.getReturnType() == float.class ? 0f : null;
            });
            case "getString" -> "";
            case "fileExistsInCommon" -> false;
            case "writeJSONToCommon" -> null;
            default -> null;
        }));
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
        loader.set(null, new JavaSourceClassLoader(VerifyScriptFollowupReuseNative.class.getClassLoader()));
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
        org.apache.log4j.Logger.getLogger(FireBest.class).setLevel(org.apache.log4j.Level.ERROR);
        org.apache.log4j.Logger.getLogger(FireAll.class).setLevel(org.apache.log4j.Level.ERROR);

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

    @SuppressWarnings("unchecked")
    private static List<Token> commandParams(ExpressionAPI expr) throws Exception {
        Field f = expr.getClass().getDeclaredField("Ö00000");
        f.setAccessible(true);
        return (List<Token>) f.get(expr);
    }

    private static String commandClass(ExpressionAPI expr) throws Exception {
        Field f = expr.getClass().getDeclaredField("Ø00000");
        f.setAccessible(true);
        return (String) f.get(expr);
    }

    private static String exprString(ExpressionAPI expr) throws Exception {
        Field f = expr.getClass().getDeclaredField("õ00000");
        f.setAccessible(true);
        return (String) f.get(expr);
    }

    private static Object operatorEnum(ExpressionAPI expr) throws Exception {
        return expr.getClass().getMethod("getOperatorEnum").invoke(expr);
    }

    private static void verifyApprovedAstParity(String rid, RuleAPI stockRule, RuleAPI candRule) throws Exception {
        List<ExpressionAPI> sExprs = stockRule.getScriptCopy();
        List<ExpressionAPI> cExprs = candRule.getScriptCopy();
        check(sExprs.size() == cExprs.size(), rid + ": AST expression count changed");

        for (int i = 0; i < sExprs.size(); i++) {
            ExpressionAPI se = sExprs.get(i);
            ExpressionAPI ce = cExprs.get(i);
            String sCmd = commandClass(se);
            String cCmd = commandClass(ce);
            check(Objects.equals(sCmd, cCmd), rid + ": command class changed at " + i);
            check(Objects.equals(operatorEnum(se), operatorEnum(ce)), rid + ": operator changed at " + i);

            List<Token> sp = commandParams(se);
            List<Token> cp = commandParams(ce);
            if (sCmd == null || !DISPLAY_CMD_CLASSES.contains(sCmd)) {
                check(exprString(se).equals(exprString(ce)),
                        rid + ": non-display expression drifted: " + exprString(ce));
                continue;
            }
            check(sp.size() == cp.size(), rid + ": token count changed at " + i);
            for (int j = 0; j < sp.size(); j++) {
                check(sp.get(j).type == cp.get(j).type, rid + ": token type drifted at " + i + ":" + j);
            }
            if (Wait.class.getName().equals(sCmd)) {
                for (int j = 0; j < 5; j++) {
                    check(sp.get(j).string.equals(cp.get(j).string), rid + ": Wait control arg drifted at " + j);
                }
                check(!sp.get(5).string.equals(cp.get(5).string), rid + ": Wait display arg unchanged");
            } else if (GiveOtherFleetAssignment.class.getName().equals(sCmd)) {
                check(sp.get(0).string.equals(cp.get(0).string) && sp.get(1).string.equals(cp.get(1).string),
                        rid + ": GiveOtherFleetAssignment mode/days drifted");
                check(!sp.get(2).string.equals(cp.get(2).string), rid + ": GiveOtherFleetAssignment text unchanged");
            } else if (SetStoryOption.class.getName().equals(sCmd)) {
                for (int j = 0; j < sp.size() - 1; j++) {
                    check(sp.get(j).string.equals(cp.get(j).string), rid + ": SetStoryOption param drifted at " + j);
                }
                check(!sp.get(sp.size() - 1).string.equals(cp.get(cp.size() - 1).string),
                        rid + ": SetStoryOption logText unchanged");
            } else if (SetOptionText.class.getName().equals(sCmd)) {
                check(sp.get(0).string.equals(cp.get(0).string), rid + ": SetOptionText optionId drifted");
                check(!sp.get(1).string.equals(cp.get(1).string), rid + ": SetOptionText display text unchanged");
            } else if (MakeOtherFleetDoThing.class.getName().equals(sCmd)) {
                check(sp.get(0).string.equals(cp.get(0).string)
                                && sp.get(1).string.equals(cp.get(1).string)
                                && (sp.size() <= 3 || sp.get(3).string.equals(cp.get(3).string)),
                        rid + ": MakeOtherFleetDoThing control params drifted");
                check(!sp.get(2).string.equals(cp.get(2).string), rid + ": MakeOtherFleetDoThing text unchanged");
            } else if (ApplyCRDamage.class.getName().equals(sCmd)) {
                for (int j = 0; j < 3; j++) {
                    check(sp.get(j).string.equals(cp.get(j).string), rid + ": ApplyCRDamage numeric arg drifted at " + j);
                }
                check(!sp.get(3).string.equals(cp.get(3).string), rid + ": ApplyCRDamage reason unchanged");
            } else if (ShowMapMarker.class.getName().equals(sCmd)) {
                check(sp.get(0).string.equals(cp.get(0).string) && sp.get(1).string.equals(cp.get(1).string),
                        rid + ": ShowMapMarker entityId/title drifted");
                check(!sp.get(2).string.equals(cp.get(2).string), rid + ": ShowMapMarker desc unchanged");
            } else if (AddText.class.getName().equals(sCmd)) {
                check(!sp.get(0).string.equals(cp.get(0).string), rid + ": AddText unchanged");
            }
        }
    }

    private static void verifyHeldUnchanged(String rid, RuleAPI stockRule, RuleAPI candRule) throws Exception {
        List<ExpressionAPI> sExprs = stockRule.getScriptCopy();
        List<ExpressionAPI> cExprs = candRule.getScriptCopy();
        check(sExprs.size() == cExprs.size(), rid + ": held AST expression count drifted");
        for (int i = 0; i < sExprs.size(); i++) {
            check(exprString(sExprs.get(i)).equals(exprString(cExprs.get(i))),
                    rid + ": held rule expression drifted at " + i);
        }
    }

    private static final class ProbeEnv {
        final MemoryAPI globalMem = new Memory();
        final MemoryAPI playerMem = new Memory();
        final MemoryAPI entityMem = new Memory();
        final MemoryAPI marketMem = new Memory();
        final MemoryAPI factionMem = new Memory();
        final MemoryAPI localMem = new Memory();
        final MemoryAPI personMem = new Memory();
        final Map<String, MemoryAPI> memMap = new LinkedHashMap<>();

        final List<String> progressIndicators = new ArrayList<>();
        final List<String> fleetAssignments = new ArrayList<>();
        final List<String> addTextLines = new ArrayList<>();
        final Map<String, String> storyOptionLogs = new LinkedHashMap<>();
        final Map<String, String> addedOptions = new LinkedHashMap<>();
        final Map<String, String> updatedOptionTexts = new LinkedHashMap<>();
        final List<String> crEvents = new ArrayList<>();
        final List<String> mapMarkers = new ArrayList<>();
        final List<String> events = new ArrayList<>();

        boolean allowKazeronEntity = true;
        boolean allowPlanetEntity = true;
        boolean interactionTargetIsFleet = true;
        final Map<String, Object[]> pendingStory = new LinkedHashMap<>();

        final InteractionDialogAPI dialog;
        final RulesAPI rulesProxy;

        ProbeEnv(Map<String, RuleAPI> allRules) throws Exception {
            memMap.put(MemKeys.GLOBAL, globalMem);
            memMap.put(MemKeys.PLAYER, playerMem);
            memMap.put(MemKeys.ENTITY, entityMem);
            memMap.put(MemKeys.MARKET, marketMem);
            memMap.put(MemKeys.FACTION, factionMem);
            memMap.put(MemKeys.PERSON_FACTION, factionMem);
            memMap.put(MemKeys.LOCAL, localMem);

            FactionAPI indFaction = proxy(FactionAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "hegemony";
                case "getDisplayName", "getDisplayNameLong" -> "Hegemony";
                case "getDisplayNameWithArticle", "getDisplayNameLongWithArticle" -> "the Hegemony";
                case "getDisplayNameIsOrAre" -> "is";
                case "getEntityNamePrefix", "getPersonNamePrefix" -> "Hegemony";
                case "getPersonNamePrefixAOrAn" -> "a";
                case "getBaseUIColor", "getColor" -> new Color(0xAA4422);
                case "isNeutralFaction" -> false;
                case "getRelationship" -> 0f;
                case "getMemory" -> factionMem;
                case "getFaction" -> null;
                default -> m.getReturnType() == boolean.class ? false
                        : m.getReturnType() == float.class ? 0f
                        : m.getReturnType() == String.class ? ""
                        : null;
            });

            CampaignEngine engineShell = (CampaignEngine) new com.thoughtworks.xstream.converters.reflection.SunUnsafeReflectionProvider()
                    .newInstance(CampaignEngine.class);
            RulesAPI engineRules = engineShell.getRules();
            engineRules.addTokenReplacementGenerator(new CoreRuleTokenReplacementGeneratorImpl());

            var rulesCls = Class.forName("com.fs.starfarer.campaign.rules.Rules");
            var bestM = rulesCls.getMethod("o00000", String.class, String.class, InteractionDialogAPI.class, Map.class);
            var allM = rulesCls.getMethod("Ò00000", String.class, String.class, InteractionDialogAPI.class, Map.class);

            rulesProxy = proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getBestMatching" -> {
                    String trig = (String) a[1];
                    if ("FireAllIntercept".equals(trig)) yield null;
                    RuleAPI matched = (RuleAPI) bestM.invoke(null, a[0], a[1], a[2], a[3]);
                    events.add("FIRE_BEST:" + trig + ":" + (matched == null ? "null" : matched.getId()));
                    yield matched;
                }
                case "getAllMatching" -> {
                    String trig = (String) a[1];
                    @SuppressWarnings("unchecked")
                    List<RuleAPI> matched = (List<RuleAPI>) allM.invoke(null, a[0], a[1], a[2], a[3]);
                    events.add("FIRE_ALL:" + trig + ":" + matched.stream().map(RuleAPI::getId).toList());
                    yield matched;
                }
                case "getRuleById" -> allRules.get(a[0]);
                case "performTokenReplacement" ->
                        engineRules.performTokenReplacement((String) a[0], (String) a[1], (SectorEntityToken) a[2], memMap);
                default -> throw new AssertionError("RulesAPI." + m.getName());
            });

            TextPanelAPI textPanel = proxy(TextPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "setFontSmallInsignia", "setFontInsignia" -> null;
                case "addParagraph" -> {
                    addTextLines.add(String.valueOf(a[0]));
                    yield null;
                }
                case "addPara" -> proxy(LabelAPI.class, (lp, lm, la) -> null);
                case "highlightInLastPara" -> null;
                default -> m.getReturnType() == void.class ? null : null;
            });

            OptionPanelAPI optionPanel = proxy(OptionPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "clearOptions" -> {
                    addedOptions.clear();
                    yield null;
                }
                case "addOption" -> {
                    addedOptions.put(String.valueOf(a[1]), String.valueOf(a[0]));
                    yield null;
                }
                case "setOptionText" -> {
                    String text = String.valueOf(a[0]);
                    String optId = String.valueOf(a[1]);
                    check(addedOptions.containsKey(optId), "SetOptionText called before option added: " + optId);
                    updatedOptionTexts.put(optId, text);
                    addedOptions.put(optId, text);
                    yield null;
                }
                case "makeStoryOption" -> {
                    pendingStory.put(String.valueOf(a[0]), a);
                    yield null;
                }
                case "setStoryOptionParams" -> {
                    String oid = String.valueOf(a[0]);
                    SetStoryOption.StoryOptionParams params = (SetStoryOption.StoryOptionParams) a[1];
                    StoryPointActionDelegate del = (StoryPointActionDelegate) a[2];
                    check(pendingStory.containsKey(oid), "Missing makeStoryOption for " + oid);
                    check(Objects.equals(params.logText, del.getLogText()),
                            "StoryOptionParams.logText != delegate.getLogText()");
                    storyOptionLogs.put(oid, params.logText);
                    yield null;
                }
                case "setTooltip", "setTooltipHighlights", "setTooltipHighlightColors",
                        "setEnabled", "setShortcut", "addOptionTooltipAppender", "addOptionConfirmation" -> null;
                default -> m.getReturnType() == void.class ? null : null;
            });

            VisualPanelAPI visualPanel = proxy(VisualPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "showMapMarker" -> {
                    SectorEntityToken tok = (SectorEntityToken) a[0];
                    String title = (String) a[1];
                    String desc = (String) a[5];
                    mapMarkers.add(tok.getId() + "|" + title + "|" + desc);
                    yield null;
                }
                case "showPersonInfo", "showImagePortion" -> null;
                default -> m.getReturnType() == void.class ? null : null;
            });

            LocationAPI containingLoc = proxy(LocationAPI.class, (p, m, a) -> null);

            CampaignFleetAIAPI fleetAi = proxy(CampaignFleetAIAPI.class, (p, m, a) -> switch (m.getName()) {
                case "addAssignmentAtStart" -> {
                    FleetAssignment assign = (FleetAssignment) a[0];
                    float days = (Float) a[2];
                    String action = (String) a[3];
                    fleetAssignments.add("START:" + assign.name() + ":" + days + ":" + action);
                    yield null;
                }
                default -> m.getReturnType() == boolean.class ? false : null;
            });

            RepairTrackerAPI repairTracker = proxy(RepairTrackerAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getBaseCR" -> 0.7f;
                case "applyCREvent" -> {
                    crEvents.add(a[0] + "|" + a[1]);
                    yield null;
                }
                default -> m.getReturnType() == float.class ? 0.7f : null;
            });

            ShipHullSpecAPI hullSpec = proxy(ShipHullSpecAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getHullNameWithDashClass" -> "Hammerhead-class";
                case "getDesignation" -> "Destroyer";
                case "getHullSize" -> ShipAPI.HullSize.DESTROYER;
                default -> null;
            });
            ShipVariantAPI variant = proxy(ShipVariantAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getHullSpec" -> hullSpec;
                case "isFighter" -> false;
                default -> null;
            });
            FleetMemberAPI member = proxy(FleetMemberAPI.class, (p, m, a) -> switch (m.getName()) {
                case "isMothballed", "isFighterWing" -> false;
                case "getRepairTracker" -> repairTracker;
                case "getFleetPointCost" -> 10;
                case "getDeployCost" -> 0.2f;
                case "getShipName" -> "ISS Probe";
                case "getVariant" -> variant;
                default -> m.getReturnType() == boolean.class ? false
                        : m.getReturnType() == int.class ? 0
                        : m.getReturnType() == float.class ? 0f
                        : m.getReturnType() == String.class ? ""
                        : null;
            });
            FleetDataAPI playerFleetData = proxy(FleetDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getMembersListCopy" -> List.of(member);
                default -> Collections.emptyList();
            });
            FleetDataAPI emptyFleetData = proxy(FleetDataAPI.class, (p, m, a) -> Collections.emptyList());

            RelationshipAPI relToPlayer = proxy(RelationshipAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getLevel" -> RepLevel.NEUTRAL;
                case "getRel" -> 0f;
                default -> m.getReturnType() == boolean.class ? false
                        : m.getReturnType() == float.class ? 0f
                        : null;
            });

            FullName personName = new FullName("Alviss", "Sebestyen", FullName.Gender.MALE);
            PersonAPI activePerson = proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "sebestyen";
                case "getName" -> personName;
                case "getNameString" -> "Alviss Sebestyen";
                case "getRank" -> "Academician";
                case "getRankArticle" -> "an";
                case "getPost" -> "Assistant";
                case "getPostArticle" -> "an";
                case "getGender" -> FullName.Gender.MALE;
                case "isMale" -> true;
                case "isFemale", "isPlayer", "isDefault", "isAICore" -> false;
                case "getHisOrHer" -> "his";
                case "getHeOrShe" -> "he";
                case "getHimOrHer" -> "him";
                case "getManOrWoman" -> "man";
                case "getFaction" -> indFaction;
                case "getRelToPlayer" -> relToPlayer;
                case "getMemoryWithoutUpdate", "getMemory" -> personMem;
                case "getStats" -> proxy(MutableCharacterStatsAPI.class, (sp, sm, sa) ->
                        sm.getReturnType() == float.class ? 0f : null);
                default -> m.getReturnType() == boolean.class ? false
                        : m.getReturnType() == float.class ? 0f
                        : m.getReturnType() == String.class ? ""
                        : null;
            });

            CampaignFleetAPI otherFleet = proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "other_fleet";
                case "getName" -> "Patrol Fleet";
                case "getFaction" -> indFaction;
                case "getActivePerson", "getCommander" -> activePerson;
                case "getFleetData" -> emptyFleetData;
                case "getMemory", "getMemoryWithoutUpdate" -> entityMem;
                case "getAI" -> fleetAi;
                case "getContainingLocation" -> containingLoc;
                case "getLocation" -> new Vector2f(10f, 0f);
                case "getRadius" -> 30f;
                case "clearAssignments" -> {
                    fleetAssignments.add("CLEAR");
                    yield null;
                }
                case "addAssignment" -> {
                    FleetAssignment assign = (FleetAssignment) a[0];
                    SectorEntityToken tgt = (SectorEntityToken) a[1];
                    float days = (Float) a[2];
                    String action = a.length >= 4 ? (String) a[3] : null;
                    fleetAssignments.add("ADD:" + assign.name() + ":" + tgt.getId() + ":" + days + ":" + action);
                    yield null;
                }
                case "getMarket" -> null;
                default -> m.getReturnType() == boolean.class ? false
                        : m.getReturnType() == float.class ? 0f
                        : m.getReturnType() == String.class ? ""
                        : null;
            });

            SectorEntityToken nonFleetTarget = proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "non_fleet_target";
                case "getName" -> "Station";
                case "getFaction" -> indFaction;
                case "getActivePerson" -> activePerson;
                case "getMemory", "getMemoryWithoutUpdate" -> entityMem;
                case "getContainingLocation" -> containingLoc;
                case "getLocation" -> new Vector2f(10f, 0f);
                case "getRadius" -> 30f;
                case "getMarket" -> null;
                default -> m.getReturnType() == boolean.class ? false
                        : m.getReturnType() == float.class ? 0f
                        : m.getReturnType() == String.class ? ""
                        : null;
            });

            SectorEntityToken kazeronEntity = proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "kazeron";
                case "getName" -> "Kazeron";
                case "getFaction" -> indFaction;
                default -> null;
            });
            SectorEntityToken ruPlanetEntity = proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "ruins_planet_1";
                case "getName" -> "Ruined Planet";
                case "getFaction" -> indFaction;
                default -> null;
            });

            CampaignFleetAPI playerFleet = proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "player_fleet";
                case "getName" -> "Player Fleet";
                case "getFaction" -> indFaction;
                case "getFleetData" -> playerFleetData;
                case "getCargo" -> proxy(CargoAPI.class, (cp, cm, ca) -> switch (cm.getName()) {
                    case "getCredits" -> new MutableValue(50000f);
                    default -> cm.getReturnType() == float.class ? 0f
                            : cm.getReturnType() == boolean.class ? false
                            : cm.getReturnType() == int.class ? 0
                            : null;
                });
                case "getMemory", "getMemoryWithoutUpdate" -> playerMem;
                case "getLocation" -> new Vector2f(0f, 0f);
                case "getRadius" -> 30f;
                case "setInteractionTarget" -> null;
                case "getCommander" -> activePerson;
                default -> m.getReturnType() == boolean.class ? false
                        : m.getReturnType() == float.class ? 0f
                        : null;
            });

            CharacterDataAPI charData = proxy(CharacterDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getName" -> "Alex Mercer";
                case "getPerson" -> activePerson;
                case "getHonorific" -> "Captain";
                case "isMale" -> true;
                case "isFemale" -> false;
                case "getMemoryWithoutUpdate" -> playerMem;
                default -> m.getReturnType() == boolean.class ? false
                        : m.getReturnType() == String.class ? ""
                        : null;
            });

            PersonDataAPI personData = proxy(PersonDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getPerson" -> activePerson;
                default -> null;
            });
            ImportantPeopleAPI importantPeople = proxy(ImportantPeopleAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getPerson" -> activePerson;
                case "getData" -> personData;
                default -> null;
            });
            IntelManagerAPI intelManager = proxy(IntelManagerAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getIntel", "getCommQueue" -> Collections.emptyList();
                case "hasIntel", "hasIntelQueued", "unqueueIntel", "hasIntelOfClass",
                        "isPlayerInRangeOfCommRelay" -> false;
                case "getIntelCount" -> 0;
                default -> null;
            });
            ListenerManagerAPI listenerMgr = proxy(ListenerManagerAPI.class, (p, m, a) -> null);
            LocationAPI hyperspace = proxy(LocationAPI.class, (p, m, a) -> switch (m.getName()) {
                case "createToken" -> nonFleetTarget;
                case "isHyperspace" -> true;
                case "getEntitiesWithTag", "getAllEntities", "getFleets" -> Collections.emptyList();
                default -> m.getReturnType() == boolean.class ? false : null;
            });
            Map<String, Object> persistentData = new LinkedHashMap<>();

            MutableCharacterStatsAPI playerStats = proxy(MutableCharacterStatsAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getStoryPoints" -> 5;
                case "getLevel" -> 10;
                default -> m.getReturnType() == float.class ? 0f
                        : m.getReturnType() == int.class ? 0
                        : m.getReturnType() == boolean.class ? false
                        : null;
            });

            SectorAPI sector = proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getRules" -> rulesProxy;
                case "getImportantPeople" -> importantPeople;
                case "getListenerManager" -> listenerMgr;
                case "getIntelManager" -> intelManager;
                case "getPersistentData" -> persistentData;
                case "getPlayerFleet" -> playerFleet;
                case "getPlayerPerson" -> activePerson;
                case "getPlayerStats" -> playerStats;
                case "getPlayerFaction", "getFaction" -> indFaction;
                case "getPlayerMemoryWithoutUpdate" -> playerMem;
                case "getMemory", "getMemoryWithoutUpdate" -> globalMem;
                case "getEntityById" -> {
                    String eid = String.valueOf(a[0]);
                    if ("kazeron".equals(eid) && allowKazeronEntity) yield kazeronEntity;
                    if ("ruins_planet_1".equals(eid) && allowPlanetEntity) yield ruPlanetEntity;
                    yield null;
                }
                case "getEconomy" -> proxy(EconomyAPI.class, (ep, em, ea) -> null);
                case "getClock" -> proxy(CampaignClockAPI.class, (cp, cm, ca) -> switch (cm.getName()) {
                    case "getMonth" -> 3;
                    case "getTimestamp" -> 1000L;
                    default -> 0;
                });
                case "getCharacterData" -> charData;
                case "getHyperspace" -> hyperspace;
                case "getScripts", "getStarSystems", "getAllMarkets" -> Collections.emptyList();
                case "adjustPlayerReputation" -> new ReputationAdjustmentResult(0.1f);
                case "isExtMode", "isInNewGameAdvance", "isPaused" -> false;
                case "setPaused", "addScript", "removeScript" -> null;
                default -> null;
            });
            Global.setSector(sector);

            Global.setFactory(proxy(FactoryAPI.class, (p, m, a) -> switch (m.getName()) {
                case "createProgressIndicator" -> {
                    String txt = (String) a[0];
                    float dur = (Float) a[2];
                    progressIndicators.add(txt + "|" + dur);
                    yield proxy(CampaignProgressIndicatorAPI.class, (ip, im, ia) -> null);
                }
                case "createMemory" -> new Memory();
                default -> null;
            }));
            Global.setSoundPlayer(proxy(SoundPlayerAPI.class, (p, m, a) -> null));

            dialog = proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getInteractionTarget" -> interactionTargetIsFleet ? otherFleet : nonFleetTarget;
                case "getTextPanel" -> textPanel;
                case "getOptionPanel" -> optionPanel;
                case "getVisualPanel" -> visualPanel;
                case "getPlugin" -> null;
                case "makeStoryOption" -> {
                    pendingStory.put(String.valueOf(a[0]), a);
                    yield null;
                }
                case "dismiss" -> {
                    events.add("DISMISS");
                    yield null;
                }
                default -> null;
            });
        }

        void resetMemories() {
            globalMem.clear();
            playerMem.clear();
            entityMem.clear();
            marketMem.clear();
            factionMem.clear();
            localMem.clear();
            personMem.clear();
            progressIndicators.clear();
            fleetAssignments.clear();
            addTextLines.clear();
            storyOptionLogs.clear();
            addedOptions.clear();
            updatedOptionTexts.clear();
            crEvents.clear();
            mapMarkers.clear();
            events.clear();
            pendingStory.clear();
            allowKazeronEntity = true;
            allowPlanetEntity = true;
            interactionTargetIsFleet = true;
        }
    }

    private static void runProbes(Map<String, RuleAPI> candRules, Map<String, RuleAPI> stockRules) throws Exception {
        ProbeEnv env = new ProbeEnv(candRules);

        // 1. #1207 customsInspectionAgree: positive & negative controls
        env.resetMemories();
        env.entityMem.set("$doingCustomsInspection", true);
        env.localMem.set("$option", "ciAgree");
        check(FireBest.fire(null, env.dialog, env.memMap, "DialogOptionSelected"),
                "#1207 DialogOptionSelected ciAgree failed");
        check(env.events.contains("FIRE_BEST:DialogOptionSelected:customsInspectionAgree"),
                "#1207 did not match customsInspectionAgree: " + env.events);
        check(env.progressIndicators.equals(List.of("扫描中...|0.5")),
                "#1207 Wait indicator mismatch: " + env.progressIndicators);
        check(env.fleetAssignments.equals(List.of("START:HOLD:3.0:执行海关检查中")),
                "#1207 GiveOtherFleetAssignment mismatch: " + env.fleetAssignments);
        check("1".equals(String.valueOf(env.localMem.get("$customsInspectionStage"))),
                "#1207 stage not set");

        // Negative control: missing $entity.doingCustomsInspection should not dispatch customsInspectionAgree
        env.resetMemories();
        env.localMem.set("$option", "ciAgree");
        check(!FireBest.fire(null, env.dialog, env.memMap, "DialogOptionSelected"),
                "#1207 negative control matched without doingCustomsInspection");

        // Negative control: Wait with wrong arg count throws RuleException
        boolean threwWait = false;
        try {
            new Wait().execute("test", env.dialog, Misc.tokenize("$global.ciWait 0.5 $a $b $c"), env.memMap);
        } catch (RuleException expected) {
            threwWait = true;
        }
        check(threwWait, "Wait 5-arg negative control did not throw RuleException");

        // 2. #1351 / #1353 / #1355 / #1379: OpenCommLink priority & negative control
        env.resetMemories();
        env.entityMem.set("$transponderOffConv", true);
        env.entityMem.set("$knowsWhoPlayerIs", true);
        env.factionMem.set("$id", "hegemony");
        check(FireBest.fire(null, env.dialog, env.memMap, "OpenCommLink"), "#1351 failed");
        check(env.events.contains("FIRE_BEST:OpenCommLink:tOffPatrolOpenComm"), "#1351 wrong rule: " + env.events);
        check(env.addTextLines.size() == 1 && env.addTextLines.get(0).startsWith("\"在 Hegemony 疆域内"),
                "#1351 AddText mismatch: " + env.addTextLines);
        check("说服对方以避免货物扫描".equals(env.storyOptionLogs.get("avoid_scan")),
                "#1351 SetStoryOption mismatch: " + env.storyOptionLogs);

        env.resetMemories();
        env.entityMem.set("$transponderOffConv", true);
        env.entityMem.set("$knowsWhoPlayerIs", false);
        check(FireBest.fire(null, env.dialog, env.memMap, "OpenCommLink"), "#1353 failed");
        check(env.events.contains("FIRE_BEST:OpenCommLink:tOffPatrolOpenCommUnknown"), "#1353 wrong rule: " + env.events);
        check(env.addTextLines.size() == 1 && env.addTextLines.get(0).startsWith("\"不明"),
                "#1353 AddText mismatch: " + env.addTextLines);
        check("说服对方以避免货物扫描".equals(env.storyOptionLogs.get("avoid_scan")), "#1353 story log mismatch");

        env.resetMemories();
        env.entityMem.set("$transponderOffConv", true);
        env.entityMem.set("$knowsWhoPlayerIs", true);
        env.playerMem.set("$transponderOn", true);
        check(FireBest.fire(null, env.dialog, env.memMap, "OpenCommLink"), "#1355 failed");
        check(env.events.contains("FIRE_BEST:OpenCommLink:tOffPatrolOpenCommTOn"), "#1355 wrong rule: " + env.events);
        check(env.addTextLines.size() == 1 && env.addTextLines.get(0).contains("别以为你们可以就凭重新打开它"),
                "#1355 AddText mismatch: " + env.addTextLines);
        check("说服对方以避免货物扫描".equals(env.storyOptionLogs.get("avoid_scan")), "#1355 story log mismatch");

        // Negative control: patrolAllowTOff blocks tOffPatrol*
        env.resetMemories();
        env.entityMem.set("$transponderOffConv", true);
        env.entityMem.set("$patrolAllowTOff", true);
        FireBest.fire(null, env.dialog, env.memMap, "OpenCommLink");
        check(!env.events.stream().anyMatch(e -> e.contains("tOffPatrolOpenComm")),
                "tOffPatrol negative control fired despite patrolAllowTOff=true: " + env.events);

        env.resetMemories();
        env.entityMem.set("$cargoScanConv", true);
        env.localMem.set("$marketName", "Chicomoztoc");
        check(FireBest.fire(null, env.dialog, env.memMap, "OpenCommLink"), "#1379 failed");
        check(env.events.contains("FIRE_BEST:OpenCommLink:cargoScanFirstComms"), "#1379 wrong rule: " + env.events);
        check(env.addTextLines.size() == 1 && env.addTextLines.get(0).contains("Chicomoztoc 当局"),
                "#1379 AddText mismatch: " + env.addTextLines);
        check("说服对方以避免货物扫描".equals(env.storyOptionLogs.get("avoid_scan")), "#1379 story log mismatch");

        // 3. #7353 asebOpenMHOptionText: addMHubOption -> FireBest UpdateMHOpenOptionText -> SetOptionText
        env.resetMemories();
        PersonAPI sebestyen = ((CampaignFleetAPI) env.dialog.getInteractionTarget()).getActivePerson();
        BaseMissionHub hub = new BaseMissionHub(sebestyen);
        BaseMissionHub.set(sebestyen, hub);
        env.localMem.set("$isPerson", true);
        env.localMem.set("$mHub", hub);
        env.localMem.set("$id", "sebestyen");
        check(FireAll.fire(null, env.dialog, env.memMap, "PopulateOptions"), "#7353 PopulateOptions failed");
        check(env.events.contains("FIRE_BEST:UpdateMHOpenOptionText:asebOpenMHOptionText"),
                "#7353 did not fire asebOpenMHOptionText: " + env.events);
        check("询问可提供的任务".equals(env.updatedOptionTexts.get("mh_open")),
                "#7353 SetOptionText did not update mh_open: " + env.updatedOptionTexts);

        // Negative control: $id != sebestyen should not trigger asebOpenMHOptionText
        env.resetMemories();
        BaseMissionHub.set(sebestyen, hub);
        env.localMem.set("$isPerson", true);
        env.localMem.set("$mHub", hub);
        env.localMem.set("$id", "other_contact");
        FireAll.fire(null, env.dialog, env.memMap, "PopulateOptions");
        check(!env.events.contains("FIRE_BEST:UpdateMHOpenOptionText:asebOpenMHOptionText"),
                "#7353 negative control matched non-sebestyen");
        check(!env.updatedOptionTexts.containsKey("mh_open"),
                "#7353 negative control updated mh_open unexpectedly");

        // 4. #7454 gaDataGiveDataNegotiateAcceptCoords: positive & negative controls
        env.resetMemories();
        env.localMem.set("$option", "gaData_acceptOffer");
        env.globalMem.set("$gaData_gotData", false);
        env.localMem.set("$gaData_piratePayment", 12000);
        env.localMem.set("$gaData_planetId", "ruins_planet_1");
        env.globalMem.set("$gaData_ref", (CallEvent.CallableEvent) (r, d, ps, mm) -> true);
        check(FireBest.fire(null, env.dialog, env.memMap, "DialogOptionSelected"), "#7454 failed");
        check(env.events.contains("FIRE_BEST:DialogOptionSelected:gaDataGiveDataNegotiateAcceptCoords"),
                "#7454 wrong rule: " + env.events);
        check(env.fleetAssignments.contains("ADD:ORBIT_PASSIVE:ruins_planet_1:2.0:从残骸获取数据"),
                "#7454 MakeOtherFleetDoThing mismatch: " + env.fleetAssignments);

        // Negative control: $global.gaData_gotData=true routes to gaDataGiveDataNegotiateAcceptData
        env.resetMemories();
        env.localMem.set("$option", "gaData_acceptOffer");
        env.globalMem.set("$gaData_gotData", true);
        env.localMem.set("$gaData_piratePayment", 12000);
        check(FireBest.fire(null, env.dialog, env.memMap, "DialogOptionSelected"), "#7454 neg branch failed");
        check(env.events.contains("FIRE_BEST:DialogOptionSelected:gaDataGiveDataNegotiateAcceptData"),
                "#7454 negative control routed wrong: " + env.events);

        // Negative control: MakeOtherFleetDoThing with missing entity returns false
        env.allowPlanetEntity = false;
        check(!new MakeOtherFleetDoThing().execute("test", env.dialog,
                Misc.tokenize("missing_planet 2 \"test\" true"), env.memMap),
                "MakeOtherFleetDoThing missing entity should return false");

        // 5. #11176, #11195, #11198 anhDiktatPatrol*
        env.resetMemories();
        env.entityMem.set("$anh_diktatPatrol", true);
        env.globalMem.set("$anh_ref", (CallEvent.CallableEvent) (r, d, ps, mm) -> true);
        check(FireBest.fire(null, env.dialog, env.memMap, "OpenCommLink"), "#11176 failed");
        check(env.events.contains("FIRE_BEST:OpenCommLink:anhDiktatPatrolGreeting"), "#11176 wrong rule");
        check("用搭载 Asharu 沙漠农夫做慈善为借口糊弄 辛达强权 巡逻队。".equals(
                env.storyOptionLogs.get("anh_diktatPatrolBluff")),
                "#11176 SetStoryOption mismatch: " + env.storyOptionLogs);

        env.resetMemories();
        check(FireAll.fire(null, env.dialog, env.memMap, "ANHDiktatPatrolAgainOptions"), "#11195 failed");
        check("用搭载 Asharu 沙漠农夫做慈善为借口糊弄过了 辛达强权 巡逻队。".equals(
                env.storyOptionLogs.get("anh_diktatPatrolBluff")),
                "#11195 SetStoryOption mismatch: " + env.storyOptionLogs);

        env.resetMemories();
        env.localMem.set("$option", "anh_diktatPatrolRights");
        check(FireBest.fire(null, env.dialog, env.memMap, "DialogOptionSelected"), "#11198 failed");
        check("糊弄 辛达强权 巡逻队，说你在为慈善事业帮忙运输 Asharu 的沙漠农夫们。".equals(
                env.storyOptionLogs.get("anh_diktatPatrolBluff")),
                "#11198 SetStoryOption mismatch: " + env.storyOptionLogs);

        // 6. #11201, #11523, #11980, #11985 ApplyCRDamage
        for (var tc : List.of(
                new String[]{"anh_diktatPatrolSearch", "0", "anhDiktatPatrolSearch", "报复性搜查"},
                new String[]{"plEnforcerComply", "0", "plEnforcerComplySel", "英仙座联盟 检查"},
                new String[]{"hegInvestigationComply", "-1", "hegInvestigatorComplySelWk", "霸主调查"},
                new String[]{"hegInvestigationComply", "1", "hegInvestigatorComplySel", "霸主调查"}
        )) {
            env.resetMemories();
            env.localMem.set("$option", tc[0]);
            env.entityMem.set("$fleetPoints", 20f);
            env.entityMem.set("$relativeStrength", Float.parseFloat(tc[1]));
            check(FireBest.fire(null, env.dialog, env.memMap, "DialogOptionSelected"), tc[2] + " failed");
            check(env.events.contains("FIRE_BEST:DialogOptionSelected:" + tc[2]),
                    tc[2] + " wrong rule: " + env.events);
            check(env.crEvents.size() == 1 && env.crEvents.get(0).endsWith("|" + tc[3]),
                    tc[2] + " ApplyCRDamage reason mismatch: " + env.crEvents);
        }
        // Negative control: ApplyCRDamage on non-fleet target returns false
        env.resetMemories();
        env.interactionTargetIsFleet = false;
        env.entityMem.set("$fleetPoints", 20f);
        check(!new ApplyCRDamage().execute("test", env.dialog,
                Misc.tokenize("$entity.fleetPoints 0.2 1 \"test\""), env.memMap),
                "ApplyCRDamage non-fleet target should return false");

        // 7. #11545 plArmadaComms ShowMapMarker: positive & negative controls
        env.resetMemories();
        env.entityMem.set("$PLB_isBlockading", true);
        env.entityMem.set("$PLB_armada", true);
        check(FireBest.fire(null, env.dialog, env.memMap, "OpenCommLink"), "#11545 failed");
        check(env.events.contains("FIRE_BEST:OpenCommLink:plArmadaComms"), "#11545 wrong rule");
        check(env.mapMarkers.equals(List.of(
                "kazeron|Kazeron|你可以去 Kazeron 与联盟谈判，商讨加入联盟以及解除封锁的事宜。")),
                "#11545 ShowMapMarker mismatch: " + env.mapMarkers);

        // Negative control: missing $PLB_armada does not match plArmadaComms
        env.resetMemories();
        env.entityMem.set("$PLB_isBlockading", true);
        FireBest.fire(null, env.dialog, env.memMap, "OpenCommLink");
        check(!env.events.contains("FIRE_BEST:OpenCommLink:plArmadaComms"),
                "#11545 negative control matched without PLB_armada");

        // Negative control: ShowMapMarker with missing entity returns false
        env.allowKazeronEntity = false;
        check(!new ShowMapMarker().execute("test", env.dialog,
                Misc.tokenize("kazeron Kazeron \"desc\""), env.memMap),
                "ShowMapMarker missing entity should return false");

        // Held English payloads are player-facing. Check both noun assignments and story logs.
        for (boolean gotData : new boolean[] {false, true}) {
            env.resetMemories();
            env.globalMem.set("$gaData_gotData", gotData);
            String branch = gotData ? "After" : "Before";
            check(FireBest.fire(null, env.dialog, env.memMap, "GADataPirateConvStart"), "pirate greeting failed");
            check(env.events.contains("FIRE_BEST:GADataPirateConvStart:gaDataPirateConv" + branch + "GotData"),
                    "wrong pirate branch: " + env.events);
            check((gotData ? "this data" : "these coordinates").equals(env.localMem.get("$transmitNoun")),
                    "wrong transmission noun: " + env.localMem.get("$transmitNoun"));
            check("Bluffed pirates into giving you supplies and fuel".equals(env.storyOptionLogs.get("gaData_bluff")),
                    "unexpected bluff log: " + env.storyOptionLogs);
        }
        env.resetMemories();
        env.entityMem.set("$transponderOffConv", true);
        env.entityMem.set("$sawPlayerWithTOffCount", 2f);
        env.entityMem.set("$relativeStrength", 1f);
        env.factionMem.set("$id", "hegemony");
        check(FireBest.fire(null, env.dialog, env.memMap, "OpenCommLink"), "#1357 failed");
        check(env.events.contains("FIRE_BEST:OpenCommLink:tOffPatrolOpenCommNotFirstTime"),
                "#1357 wrong rule: " + env.events);
        check(env.addTextLines.size() == 2 && env.addTextLines.get(0).contains("I told you last time"),
                "#1357 missing repeat warning: " + env.addTextLines);

        // 8. Held controls stay RC9 stock verbatim (including AddText"..." tokenization on #1357)
        for (String heldId : HELD_IDS) {
            RuleAPI cand = candRules.get(heldId);
            RuleAPI stock = stockRules.get(heldId);
            verifyHeldUnchanged(heldId, stock, cand);
        }
        List<Token> noSpaceToks = Misc.tokenize("AddText\"\\\"I told you last time to keep your transponder on.\\\"\"");
        check(noSpaceToks.size() == 2 && "AddText".equals(noSpaceToks.get(0).string),
                "#1357 stock AddText\"...\" tokenization check failed: " + noSpaceToks);
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 4) {
            throw new IllegalArgumentException(
                    "Usage: VerifyScriptFollowupReuseNative <stockCsv> <baseCsv> <candCsv> <scratchDir>");
        }
        Path stockCsv = Path.of(args[0]);
        Path baseCsv = Path.of(args[1]);
        Path candCsv = Path.of(args[2]);
        Path scratch = Path.of(args[3]);
        Files.createDirectories(scratch);

        bootParser();
        LoadResult stockRes = loadRulesNative(stockCsv, scratch.resolve("stock"));
        LoadResult baseRes = loadRulesNative(baseCsv, scratch.resolve("base"));
        LoadResult candRes = loadRulesNative(candCsv, scratch.resolve("cand"));

        check(stockRes.byId.size() == 10627 && baseRes.byId.size() == 10627 && candRes.byId.size() == 10627,
                "Unexpected rule counts: stock=" + stockRes.byId.size()
                        + " base=" + baseRes.byId.size() + " cand=" + candRes.byId.size());
        check(stockRes.warnings.size() == 502 && stockRes.warnings.size() == baseRes.warnings.size()
                        && stockRes.warnings.size() == candRes.warnings.size(),
                "Load warning count drifted: stock=" + stockRes.warnings.size()
                        + " base=" + baseRes.warnings.size()
                        + " cand=" + candRes.warnings.size());

        for (String rid : APPROVED_IDS) {
            verifyApprovedAstParity(rid, stockRes.byId.get(rid), candRes.byId.get(rid));
        }

        // Load candidate rules into Rules static map before firing rules
        loadRulesNative(candCsv, scratch.resolve("cand-live"));
        runProbes(candRes.byId, stockRes.byId);

        System.out.println("PASS VerifyScriptFollowupReuseNative: rules=" + candRes.byId.size()
                + " approved=" + APPROVED_IDS.size()
                + " held=" + HELD_IDS.size()
                + " warnings=" + candRes.warnings.size());
    }
}
