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
import com.fs.starfarer.api.campaign.CommDirectoryEntryAPI;
import com.fs.starfarer.api.campaign.FactionAPI;
import com.fs.starfarer.api.campaign.FleetDataAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.LocationAPI;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.ReputationActionResponsePlugin.ReputationAdjustmentResult;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.VisualPanelAPI;
import com.fs.starfarer.api.campaign.ai.ModularFleetAIAPI;
import com.fs.starfarer.api.campaign.ai.TacticalModulePlugin;
import com.fs.starfarer.api.campaign.comm.IntelManagerAPI;
import com.fs.starfarer.api.campaign.econ.EconomyAPI;
import com.fs.starfarer.api.campaign.econ.MarketAPI;
import com.fs.starfarer.api.campaign.econ.MarketImmigrationModifier;
import com.fs.starfarer.api.campaign.listeners.ListenerManagerAPI;
import com.fs.starfarer.api.campaign.rules.ExpressionAPI;
import com.fs.starfarer.api.campaign.rules.MemKeys;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.characters.CharacterCreationData;
import com.fs.starfarer.api.characters.FullName;
import com.fs.starfarer.api.characters.ImportantPeopleAPI;
import com.fs.starfarer.api.characters.ImportantPeopleAPI.PersonDataAPI;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.combat.ShipHullSpecAPI;
import com.fs.starfarer.api.combat.ShipVariantAPI;
import com.fs.starfarer.api.fleet.FleetMemberType;
import com.fs.starfarer.api.impl.campaign.CoreRuleTokenReplacementGeneratorImpl;
import com.fs.starfarer.api.impl.campaign.TempImmigrationModifier;
import com.fs.starfarer.api.impl.campaign.missions.hub.BaseHubMission;
import com.fs.starfarer.api.impl.campaign.population.PopulationComposition;
import com.fs.starfarer.api.impl.campaign.rulecmd.AddPopGrowth;
import com.fs.starfarer.api.impl.campaign.rulecmd.AddTextSmall;
import com.fs.starfarer.api.impl.campaign.rulecmd.CallEvent;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireAll;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.api.impl.campaign.rulecmd.Highlight;
import com.fs.starfarer.api.impl.campaign.rulecmd.SetTextHighlights;
import com.fs.starfarer.api.impl.campaign.rulecmd.SetTooltip;
import com.fs.starfarer.api.ui.SectorMapAPI;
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
import java.lang.reflect.InvocationTargetException;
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
 * Isolated RC9 native verification for the 15 reused $script clues:
 * full Rules.o00000 load, AST/token parity, runtime execution (AddTextSmall,
 * SetTextHighlights, Highlight, SetTooltip, AddPopGrowth + TempImmigrationModifier,
 * Call showMap, FireBest/FireAll), oO0o highlight rendering, and negative controls.
 */
public final class VerifyRevisedScriptReuseNative {
    private static final String RULES_REL = "data/campaign/rules.csv";
    private static final Color HIGHLIGHT_COLOR = new Color(0x112233);
    private static final Color GOOD_COLOR = new Color(0x223344);
    private static final Color FACTION_COLOR = new Color(0x336699);

    private static final List<String> TARGET_IDS = List.of(
            "ngcMercPicked",
            "ngcKitePicked",
            "BFFImmBornBuyerOptHubD",
            "gaFCFikenhildBioneB2",
            "gaFCFikenhildSiyavongInterruptEnd",
            "gaFCFikenhildCavinLeave3End",
            "gaFCScavengerWait3",
            "gaFCScavengerThreaten2",
            "gaTJMissionText4",
            "LOCRPremoveBecauseColony2",
            "LOCRLremoveBecauseColonyA2",
            "LOCRLremoveBecauseColonyB2",
            "locrlfOfferTextBar2",
            "locrlfOfferTextContact2",
            "sdtuPostHyderPrisonerRespA"
    );

    private static final Set<String> DISPLAY_CMD_CLASSES = Set.of(
            AddTextSmall.class.getName(),
            SetTextHighlights.class.getName(),
            SetTooltip.class.getName(),
            AddPopGrowth.class.getName(),
            com.fs.starfarer.api.impl.campaign.rulecmd.Call.class.getName()
    );

    private static void check(boolean ok, String msg) {
        if (!ok) throw new AssertionError(msg);
    }

    private static Object throwAssertion(String msg) {
        throw new AssertionError(msg);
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
            case "getColor" -> switch ((String) a[0]) {
                case "highlight" -> HIGHLIGHT_COLOR;
                case "textFriendColor", "good" -> GOOD_COLOR;
                default -> new Color(((String) a[0]).hashCode());
            };
            case "getHighlightColor" -> HIGHLIGHT_COLOR;
            case "getPositiveHighlightColor" -> GOOD_COLOR;
            case "getNegativeHighlightColor" -> Color.RED;
            case "getSpriteName" -> "graphics/portraits/portrait.png";
            case "getString" -> "";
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
        loader.set(null, new JavaSourceClassLoader(VerifyRevisedScriptReuseNative.class.getClassLoader()));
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

    private static boolean isMutableDisplayExpr(ExpressionAPI expr) throws Exception {
        String cmd = commandClass(expr);
        if (cmd == null || !DISPLAY_CMD_CLASSES.contains(cmd)) return false;
        if (com.fs.starfarer.api.impl.campaign.rulecmd.Call.class.getName().equals(cmd)) {
            List<Token> ps = commandParams(expr);
            return ps.size() == 3 && "showMap".equals(ps.get(1).string);
        }
        return true;
    }

    private static void verifyAstParity(String rid, RuleAPI stockRule, RuleAPI candRule) throws Exception {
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
            if (!isMutableDisplayExpr(se)) {
                check(exprString(se).equals(exprString(ce)),
                        rid + ": non-display expression drifted: " + exprString(ce));
                continue;
            }
            check(sp.size() == cp.size(), rid + ": display token count changed at " + i);
            for (int j = 0; j < sp.size(); j++) {
                check(sp.get(j).type == cp.get(j).type, rid + ": token type drifted at " + i + ":" + j);
            }
            if (AddTextSmall.class.getName().equals(sCmd) && sp.size() == 2) {
                check(sp.get(1).string.equals(cp.get(1).string), rid + ": AddTextSmall color drifted");
            } else if (SetTooltip.class.getName().equals(sCmd)) {
                check(sp.get(0).string.equals(cp.get(0).string), rid + ": SetTooltip optionId drifted");
            } else if (AddPopGrowth.class.getName().equals(sCmd)) {
                check(sp.get(0).string.equals(cp.get(0).string)
                        && sp.get(1).string.equals(cp.get(1).string),
                        rid + ": AddPopGrowth numbers drifted");
            } else if (com.fs.starfarer.api.impl.campaign.rulecmd.Call.class.getName().equals(sCmd)) {
                check(sp.get(0).string.equals(cp.get(0).string)
                        && sp.get(1).string.equals(cp.get(1).string),
                        rid + ": showMap $ref/action drifted");
            }
        }
    }

    private static List<String> renderOO0oSpans(
            String text,
            String[] words,
            Class<?> rendererCls,
            Method matchMethod,
            Field textField,
            Field maskField
    ) throws Exception {
        Object renderer = rendererCls.getConstructor().newInstance();
        textField.set(renderer, text);
        matchMethod.invoke(renderer, (Object) words);
        boolean[] mask = (boolean[]) maskField.get(renderer);
        List<String> spans = new ArrayList<>();
        for (int i = 0; i < text.length(); ) {
            if (!mask[i]) {
                i++;
                continue;
            }
            int j = i + 1;
            while (j < text.length() && mask[j]) j++;
            spans.add(text.substring(i, j));
            i = j;
        }
        return spans;
    }

    private static final class ProbeMission extends BaseHubMission {
        final SectorEntityToken targetLoc;
        final FactionAPI uiFaction;

        ProbeMission(SectorEntityToken targetLoc, FactionAPI uiFaction) {
            this.targetLoc = targetLoc;
            this.uiFaction = uiFaction;
            this.startingStage = new Object();
        }

        @Override
        protected boolean create(MarketAPI createdAt, boolean barEvent) {
            return true;
        }

        @Override
        public SectorEntityToken getMapLocation(SectorMapAPI map, Object stage) {
            return targetLoc;
        }

        @Override
        public String getIcon() {
            return "graphics/icons/intel/probe_marker.png";
        }

        @Override
        public Set<String> getIntelTags(SectorMapAPI map) {
            return new LinkedHashSet<>(List.of("Accepted", "Bar"));
        }

        @Override
        public FactionAPI getFactionForUIColors() {
            return uiFaction;
        }
    }

    private record ExecTrace(
            List<String> smallTexts,
            List<String> smallColors,
            List<String> highlightCalls,
            List<String> oO0oSpans,
            Map<String, String> tooltips,
            List<String> popGrowthDescs,
            List<String> mapTitles,
            List<String> events,
            Map<String, Object> memSnapshot
    ) {}

    private static String colorTag(Color c) {
        if (c == null) return "none";
        if (c.equals(HIGHLIGHT_COLOR)) return "highlight";
        if (c.equals(GOOD_COLOR)) return "good";
        return "rgb:" + Integer.toHexString(c.getRGB());
    }

    private static ExecTrace executeRule(
            String rid,
            RuleAPI rule,
            Map<String, RuleAPI> allRules,
            Class<?> rendererCls,
            Method matchMethod,
            Field textField,
            Field maskField
    ) throws Exception {
        List<String> smallTexts = new ArrayList<>();
        List<String> smallColors = new ArrayList<>();
        List<String> highlightCalls = new ArrayList<>();
        List<String> oO0oSpans = new ArrayList<>();
        Map<String, String> tooltips = new LinkedHashMap<>();
        List<String> popGrowthDescs = new ArrayList<>();
        List<String> mapTitles = new ArrayList<>();
        List<String> events = new ArrayList<>();

        MemoryAPI globalMem = new Memory();
        MemoryAPI playerMem = new Memory();
        MemoryAPI entityMem = new Memory();
        MemoryAPI marketMem = new Memory();
        MemoryAPI factionMem = new Memory();
        MemoryAPI localMem = new Memory();

        Map<String, MemoryAPI> memMap = new LinkedHashMap<>();
        memMap.put(MemKeys.GLOBAL, globalMem);
        memMap.put(MemKeys.PLAYER, playerMem);
        memMap.put(MemKeys.ENTITY, entityMem);
        memMap.put(MemKeys.MARKET, marketMem);
        memMap.put(MemKeys.FACTION, factionMem);
        memMap.put(MemKeys.PERSON_FACTION, factionMem);
        memMap.put(MemKeys.LOCAL, localMem);

        FactionAPI indFaction = proxy(FactionAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getId" -> "independent";
            case "getDisplayName", "getDisplayNameLong" -> "Independents";
            case "getDisplayNameWithArticle", "getDisplayNameLongWithArticle" -> "the Independents";
            case "getDisplayNameIsOrAre" -> "are";
            case "getEntityNamePrefix", "getPersonNamePrefix" -> "Independent";
            case "getPersonNamePrefixAOrAn" -> "an";
            case "getBaseUIColor", "getColor" -> FACTION_COLOR;
            case "isNeutralFaction" -> false;
            case "getRelationship" -> 0f;
            case "getMemory" -> factionMem;
            default -> m.getReturnType() == String.class ? ""
                    : m.getReturnType() == boolean.class ? false
                    : m.getReturnType() == float.class ? 0f
                    : null;
        });

        MutableValue ngcCredits = new MutableValue(0f);
        CharacterCreationData charCreationData = proxy(CharacterCreationData.class, (p, m, a) -> switch (m.getName()) {
            case "addStartingFleetMember" -> {
                events.add("NGC_ADD_SHIP:" + a[0] + ":" + a[1]);
                yield null;
            }
            case "getStartingCargo" -> proxy(CargoAPI.class, (cp, cm, ca) -> switch (cm.getName()) {
                case "getCredits" -> ngcCredits;
                default -> throw new AssertionError("StartingCargo." + cm.getName());
            });
            default -> throw new AssertionError("CharacterCreationData." + m.getName());
        });
        localMem.set("$characterData", charCreationData);
        for (MemoryAPI m : List.of(globalMem, localMem)) {
            m.set("$gaTJ_dist", "12.4");
            m.set("$gaTJ_planetName", "Jangala");
            m.set("$gaTJ_systemName", "Corvus");
            m.set("$gaTJ_researcherName", "Coureuse");
            m.set("$gaTJ_HeOrShe", "She");
        }
        for (MemoryAPI m : List.of(entityMem, localMem)) {
            m.set("$locrlf_rewardAmount", "35,000");
            m.set("$locrlf_systemName", "Askonia");
            m.set("$locrlf_HeOrShe", "He");
            m.set("$locrlf_hisOrHer", "his");
        }

        ShipHullSpecAPI hullSpec = proxy(ShipHullSpecAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getHullNameWithDashClass" -> "Ship-class";
            case "getHullSize" -> com.fs.starfarer.api.combat.ShipAPI.HullSize.FRIGATE;
            case "getDesignation" -> "Ship";
            default -> null;
        });
        ShipVariantAPI shipVariant = proxy(ShipVariantAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getHullSpec" -> hullSpec;
            case "isFighter" -> false;
            default -> null;
        });

        Global.setSettings(proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCurrentState" -> GameState.CAMPAIGN;
            case "isDevMode", "isInGame", "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt", "getCodeFor" -> 1;
            case "getBonusXP" -> 0f;
            case "getColor" -> switch ((String) a[0]) {
                case "highlight", "textFriendColor" -> "highlight".equals(a[0]) ? HIGHLIGHT_COLOR : GOOD_COLOR;
                case "good" -> GOOD_COLOR;
                default -> new Color(((String) a[0]).hashCode());
            };
            case "getHighlightColor" -> HIGHLIGHT_COLOR;
            case "getPositiveHighlightColor" -> GOOD_COLOR;
            case "getNegativeHighlightColor" -> Color.RED;
            case "getVariant" -> shipVariant;
            case "getSpriteName" -> "graphics/portraits/portrait.png";
            case "getString" -> "";
            default -> null;
        }));

        CampaignEngine engineShell = (CampaignEngine) new com.thoughtworks.xstream.converters.reflection.SunUnsafeReflectionProvider()
                .newInstance(CampaignEngine.class);
        RulesAPI engineRules = engineShell.getRules();
        engineRules.addTokenReplacementGenerator(new CoreRuleTokenReplacementGeneratorImpl());

        var rulesCls = Class.forName("com.fs.starfarer.campaign.rules.Rules");
        var bestM = rulesCls.getMethod("o00000", String.class, String.class, InteractionDialogAPI.class, Map.class);
        var allM = rulesCls.getMethod("Ò00000", String.class, String.class, InteractionDialogAPI.class, Map.class);

        RulesAPI rulesProxy = proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getBestMatching" -> {
                String trig = (String) a[1];
                if ("FireAllIntercept".equals(trig)) {
                    yield null;
                }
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
            case "performTokenReplacement" -> engineRules.performTokenReplacement((String) a[0], (String) a[1], (SectorEntityToken) a[2], memMap);
            default -> throw new AssertionError("RulesAPI." + m.getName());
        });

        final String[] lastPara = {null};
        final boolean[] inSmallFont = {false};
        TextPanelAPI textPanel = proxy(TextPanelAPI.class, (p, m, a) -> switch (m.getName()) {
            case "setFontSmallInsignia" -> { inSmallFont[0] = true; yield null; }
            case "setFontInsignia" -> { inSmallFont[0] = false; yield null; }
            case "addPara" -> {
                String rawFmt = (String) a[0];
                lastPara[0] = rawFmt;
                yield null;
            }
            case "addParagraph" -> {
                String txt = (String) a[0];
                Color col = a.length >= 2 ? (Color) a[1] : null;
                lastPara[0] = txt;
                if (inSmallFont[0]) {
                    smallTexts.add(txt);
                    smallColors.add(colorTag(col));
                } else {
                    events.add("ADD_PARA:" + txt);
                }
                yield null;
            }
            case "highlightInLastPara" -> {
                String[] words = a.length == 2 ? (String[]) a[1] : (String[]) a[0];
                highlightCalls.addAll(Arrays.asList(words));
                if (lastPara[0] != null) {
                    oO0oSpans.addAll(renderOO0oSpans(lastPara[0], words, rendererCls, matchMethod, textField, maskField));
                }
                yield null;
            }
            default -> m.getReturnType() == void.class ? null : throwAssertion("TextPanelAPI." + m.getName());
        });

        OptionPanelAPI optionPanel = proxy(OptionPanelAPI.class, (p, m, a) -> switch (m.getName()) {
            case "setTooltip" -> {
                tooltips.put(String.valueOf(a[0]), String.valueOf(a[1]));
                yield null;
            }
            case "addOption" -> {
                events.add("ADD_OPT:" + a[1]);
                yield null;
            }
            case "clearOptions", "setEnabled" -> null;
            default -> m.getReturnType() == void.class ? null : throwAssertion("OptionPanelAPI." + m.getName());
        });

        VisualPanelAPI visualPanel = proxy(VisualPanelAPI.class, (p, m, a) -> switch (m.getName()) {
            case "showPersonInfo" -> {
                events.add("SHOW_PERSON_INFO:" + ((PersonAPI) a[0]).getId() + ":" + a[1]);
                yield null;
            }
            case "showMapMarker" -> {
                mapTitles.add((String) a[1]);
                events.add("SHOW_MAP:color=" + a[2] + ":icon=" + a[4]);
                yield null;
            }
            default -> m.getReturnType() == void.class ? null : throwAssertion("VisualPanelAPI." + m.getName());
        });

        final boolean[] entryHidden = {true};
        CommDirectoryEntryAPI commEntry = proxy(CommDirectoryEntryAPI.class, (p, m, a) -> switch (m.getName()) {
            case "setHidden" -> {
                entryHidden[0] = (Boolean) a[0];
                events.add("COMM_HIDDEN:" + a[0]);
                yield null;
            }
            case "isHidden" -> entryHidden[0];
            case "getType" -> CommDirectoryEntryAPI.EntryType.PERSON;
            default -> m.getReturnType() == void.class ? null : null;
        });

        Map<String, PersonAPI> personMap = new LinkedHashMap<>();
        Map<String, MarketAPI> personMarket = new LinkedHashMap<>();
        CommDirectoryAPI commDir = proxy(CommDirectoryAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getEntryForPerson" -> commEntry;
            case "removePerson" -> { events.add("COMM_REMOVE:" + ((PersonAPI) a[0]).getId()); yield null; }
            case "addPerson" -> { events.add("COMM_ADD:" + ((PersonAPI) a[0]).getId()); yield null; }
            case "getEntriesCopy" -> Collections.emptyList();
            default -> m.getReturnType() == boolean.class ? false : null;
        });

        List<MarketImmigrationModifier> immMods = new ArrayList<>();
        MarketAPI mockMarket = proxy(MarketAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getId" -> "fikenhild";
            case "getName" -> "Fikenhild";
            case "getFaction" -> indFaction;
            case "getFactionId" -> "independent";
            case "getMemoryWithoutUpdate", "getMemory" -> marketMem;
            case "getCommDirectory" -> commDir;
            case "addPerson" -> { events.add("MARKET_ADD_PERSON:" + ((PersonAPI) a[0]).getId()); yield null; }
            case "removePerson" -> { events.add("MARKET_REMOVE_PERSON:" + ((PersonAPI) a[0]).getId()); yield null; }
            case "addImmigrationModifier" -> {
                MarketImmigrationModifier mod = (MarketImmigrationModifier) a[0];
                immMods.add(mod);
                yield null;
            }
            case "getPlanetEntity", "getPrimaryEntity", "getStarSystem", "getContainingLocation" -> null;
            case "getPeopleCopy" -> Collections.emptyList();
            case "getSize" -> 4;
            default -> m.getReturnType() == boolean.class ? false
                    : m.getReturnType() == int.class ? 0
                    : m.getReturnType() == float.class ? 0f
                    : m.getReturnType() == String.class ? ""
                    : m.getReturnType() == List.class ? Collections.emptyList()
                    : null;
        });

        FullName siyavongName = new FullName("Finlay", "Siyavong", FullName.Gender.MALE);
        PersonAPI siyavong = proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getId" -> "siyavong";
            case "getName" -> siyavongName;
            case "getNameString" -> siyavongName.getFullName();
            case "getRank" -> "Commander";
            case "getRankArticle" -> "a";
            case "getPost" -> "Officer";
            case "getPostArticle" -> "an";
            case "getGender" -> FullName.Gender.MALE;
            case "isMale" -> true;
            case "isFemale", "isPlayer", "isDefault", "isAICore" -> false;
            case "getHisOrHer" -> "his";
            case "getHeOrShe" -> "he";
            case "getHimOrHer" -> "him";
            case "getManOrWoman" -> "man";
            case "getMarket" -> personMarket.getOrDefault("siyavong", mockMarket);
            case "setMarket" -> {
                MarketAPI mk = (MarketAPI) a[0];
                personMarket.put("siyavong", mk);
                events.add("PERSON_SET_MARKET:siyavong:" + (mk == null ? "null" : mk.getId()));
                yield null;
            }
            case "getMemoryWithoutUpdate", "getMemory" -> new Memory();
            case "getFaction" -> indFaction;
            default -> null;
        });
        personMap.put("siyavong", siyavong);
        personMarket.put("siyavong", mockMarket);

        PersonDataAPI siyavongData = proxy(PersonDataAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getPerson" -> siyavong;
            default -> throw new AssertionError("PersonDataAPI." + m.getName());
        });

        ImportantPeopleAPI importantPeople = proxy(ImportantPeopleAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getPerson" -> personMap.get(String.valueOf(a[0]));
            case "getData" -> "siyavong".equals(a[0]) ? siyavongData : null;
            default -> throw new AssertionError("ImportantPeopleAPI." + m.getName());
        });

        EconomyAPI economy = proxy(EconomyAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getMarket" -> mockMarket;
            default -> throw new AssertionError("EconomyAPI." + m.getName());
        });

        CampaignClockAPI clock = proxy(CampaignClockAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getTimestamp" -> 1000L;
            case "getElapsedDaysSince" -> 0f;
            default -> throw new AssertionError("CampaignClockAPI." + m.getName());
        });

        ListenerManagerAPI listenerMgr = proxy(ListenerManagerAPI.class, (p, m, a) -> switch (m.getName()) {
            case "addListener" -> null;
            default -> throw new AssertionError("ListenerManagerAPI." + m.getName());
        });

        TacticalModulePlugin tacticalModule = proxy(TacticalModulePlugin.class, (p, m, a) ->
                m.getReturnType() == boolean.class ? false : null);
        ModularFleetAIAPI fleetAi = proxy(ModularFleetAIAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getTacticalModule" -> tacticalModule;
            case "setActionTextOverride", "clearAssignments", "addAssignment" -> null;
            default -> m.getReturnType() == boolean.class ? false : null;
        });

        FleetDataAPI emptyFleetData = proxy(FleetDataAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getMembersListCopy", "getMembersInPriorityOrder", "getCombatReadyMembersListCopy" -> Collections.emptyList();
            case "getNumMembers" -> 0;
            default -> m.getReturnType() == List.class ? Collections.emptyList() : null;
        });

        CampaignFleetAPI targetFleet = proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getId" -> "scav_fleet";
            case "getName" -> "Scavenger Fleet";
            case "getFaction" -> indFaction;
            case "getMarket" -> mockMarket;
            case "getActivePerson" -> siyavong;
            case "getCommander" -> siyavong;
            case "getFleetData" -> emptyFleetData;
            case "getMemory", "getMemoryWithoutUpdate" -> entityMem;
            case "getAI" -> fleetAi;
            case "getStarSystem", "getContainingLocation", "getBattle", "getCustomEntityType", "getCustomEntitySpec" -> null;
            case "getLocation" -> new org.lwjgl.util.vector.Vector2f(0f, 0f);
            case "isPlayerFleet", "isValidPlayerFleet", "isHostileTo" -> false;
            default -> m.getReturnType() == boolean.class ? false
                    : m.getReturnType() == float.class ? 0f
                    : m.getReturnType() == String.class ? ""
                    : null;
        });

        CampaignFleetAPI playerFleet = proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getId" -> "player_fleet";
            case "getName" -> "Player Fleet";
            case "getFaction" -> indFaction;
            case "getCargo" -> proxy(CargoAPI.class, (cp, cm, ca) -> new MutableValue(10000f));
            case "getMemoryWithoutUpdate", "getMemory" -> new Memory();
            case "getCommander" -> siyavong;
            case "getFleetData" -> emptyFleetData;
            case "isHostileTo" -> false;
            case "isValidPlayerFleet", "isPlayerFleet" -> true;
            default -> m.getReturnType() == boolean.class ? false
                    : m.getReturnType() == float.class ? 0f
                    : m.getReturnType() == String.class ? ""
                    : null;
        });

        CharacterDataAPI charData = proxy(CharacterDataAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getName" -> "Alex Mercer";
            case "getPerson" -> siyavong;
            case "getMemoryWithoutUpdate" -> playerMem;
            default -> null;
        });

        FactoryAPI factory = proxy(FactoryAPI.class, (p, m, a) -> switch (m.getName()) {
            case "createMemory" -> new Memory();
            default -> null;
        });
        Global.setFactory(factory);

        SoundPlayerAPI soundPlayer = proxy(SoundPlayerAPI.class, (p, m, a) -> null);
        Field spField = Global.class.getDeclaredField("soundPlayer");
        spField.setAccessible(true);
        spField.set(null, soundPlayer);

        IntelManagerAPI intelManager = proxy(IntelManagerAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getIntel", "getCommQueue" -> Collections.emptyList();
            case "hasIntel", "hasIntelQueued", "unqueueIntel", "hasIntelOfClass", "isPlayerInRangeOfCommRelay" -> false;
            case "getIntelCount" -> 0;
            default -> null;
        });

        LocationAPI hyperspace = proxy(LocationAPI.class, (p, m, a) -> switch (m.getName()) {
            case "createToken" -> proxy(SectorEntityToken.class, (tp, tm, ta) -> switch (tm.getName()) {
                case "getLocation" -> new org.lwjgl.util.vector.Vector2f(0f, 0f);
                case "getContainingLocation" -> p;
                case "getMemoryWithoutUpdate", "getMemory" -> new Memory();
                default -> tm.getReturnType() == boolean.class ? false : null;
            });
            case "isHyperspace" -> true;
            case "getEntitiesWithTag", "getAllEntities", "getFleets" -> Collections.emptyList();
            default -> m.getReturnType() == boolean.class ? false : null;
        });

        Map<String, Object> persistentData = new LinkedHashMap<>();
        SectorAPI sector = proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getRules" -> rulesProxy;
            case "getImportantPeople" -> importantPeople;
            case "getEconomy" -> economy;
            case "getClock" -> clock;
            case "getListenerManager" -> listenerMgr;
            case "getIntelManager" -> intelManager;
            case "getPersistentData" -> persistentData;
            case "getPlayerFleet" -> playerFleet;
            case "getPlayerPerson" -> siyavong;
            case "getPlayerFaction", "getFaction" -> indFaction;
            case "getCharacterData" -> charData;
            case "getPlayerMemoryWithoutUpdate" -> playerMem;
            case "getMemory", "getMemoryWithoutUpdate" -> globalMem;
            case "isExtMode", "isInNewGameAdvance", "isPaused" -> false;
            case "adjustPlayerReputation" -> {
                events.add("ADJUST_REP:" + (a[1] instanceof PersonAPI per ? per.getId() : String.valueOf(a[1])));
                yield new ReputationAdjustmentResult(0.1f);
            }
            case "getHyperspace" -> hyperspace;
            case "getScripts", "getStarSystems", "getAllMarkets" -> Collections.emptyList();
            case "getEntityById", "getStarSystem" -> null;
            case "addScript", "removeScript" -> null;
            default -> throw new AssertionError("SectorAPI." + m.getName());
        });
        Global.setSector(sector);

        ProbeMission mission = new ProbeMission(targetFleet, indFaction);
        globalMem.set("$gaTJ_ref", mission, 0f);
        localMem.set("$gaTJ_ref", mission, 0f);
        entityMem.set("$locrlf_ref", mission, 0f);
        localMem.set("$locrlf_ref", mission, 0f);
        CallEvent.CallableEvent gaFcCallable = (ruleId, dialog, params, memoryMap) -> {
            events.add("CALL_GAFC:" + params.stream().map(t -> t.string).toList());
            return true;
        };
        globalMem.set("$global.gaFC_ref", gaFcCallable);
        globalMem.set("$gaFC_ref", gaFcCallable);

        InteractionDialogAPI dialog = proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getTextPanel" -> textPanel;
            case "getOptionPanel" -> optionPanel;
            case "getVisualPanel" -> visualPanel;
            case "getInteractionTarget" -> targetFleet;
            default -> throw new AssertionError("InteractionDialogAPI." + m.getName());
        });

        // Pre-seed same-row $text for Highlight $var rules (#8037, #9015, #9022)
        String rawText = rule.pickText();
        if (rawText != null && !rawText.isEmpty()) {
            lastPara[0] = engineRules.performTokenReplacement(rid, rawText, targetFleet, memMap);
        }

        rule.runScript(dialog, memMap);

        for (MarketImmigrationModifier mod : immMods) {
            if (mod instanceof TempImmigrationModifier tim) {
                PopulationComposition pop = new PopulationComposition();
                tim.modifyIncoming(mockMarket, pop);
                for (var stat : pop.getWeight().getFlatMods().values()) {
                    popGrowthDescs.add(stat.desc + ":" + stat.value);
                }
            }
        }

        Map<String, Object> memSnapshot = new TreeMap<>();
        for (var entry : memMap.entrySet()) {
            MemoryAPI mem = entry.getValue();
            List<String> keys = new ArrayList<>(mem.getKeys());
            Collections.sort(keys);
            for (String k : keys) {
                if (k.startsWith("$characterData") || k.endsWith("_ref")) continue;
                Object val = mem.get(k);
                Object norm = (val == null || val instanceof String || val instanceof Number || val instanceof Boolean)
                        ? val
                        : val.getClass().getName();
                memSnapshot.put(entry.getKey() + ":" + k, norm);
            }
        }
        memSnapshot.put("ngcCredits", ngcCredits.get());
        memSnapshot.put("siyavongHidden", entryHidden[0]);

        return new ExecTrace(
                smallTexts,
                smallColors,
                highlightCalls,
                oO0oSpans,
                tooltips,
                popGrowthDescs,
                mapTitles,
                events,
                memSnapshot
        );
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 4) {
            throw new AssertionError("usage: VerifyRevisedScriptReuseNative <stock.csv> <base.csv> <cand.csv> <scratch>");
        }
        Path stockCsv = Path.of(args[0]);
        Path baseCsv = Path.of(args[1]);
        Path candCsv = Path.of(args[2]);
        Path scratch = Path.of(args[3]);

        bootParser();
        LoadResult stock = loadRulesNative(stockCsv, scratch.resolve("stock"));
        LoadResult base = loadRulesNative(baseCsv, scratch.resolve("base"));
        LoadResult cand = loadRulesNative(candCsv, scratch.resolve("cand"));

        check(stock.byId.size() == 10627 && base.byId.size() == 10627 && cand.byId.size() == 10627,
                "Expected 10627 rules across stock/base/cand");
        check(cand.warnings.equals(base.warnings),
                "Candidate load warnings drifted from base: " + cand.warnings.size() + " vs " + base.warnings.size());

        Class<?> exprClass = Class.forName("com.fs.starfarer.campaign.rules.A");
        Class<?> rendererCls = Class.forName("com.fs.starfarer.ui.oO0o").getMethod("getRenderer").getReturnType();
        Method matchMethod = rendererCls.getMethod("o00000", String[].class);
        Field textField = rendererCls.getDeclaredField("õo0000");
        textField.setAccessible(true);
        Field maskField = rendererCls.getDeclaredField("if.new");
        maskField.setAccessible(true);

        int passedPositive = 0;
        for (String rid : TARGET_IDS) {
            RuleAPI sRule = stock.byId.get(rid);
            RuleAPI bRule = base.byId.get(rid);
            RuleAPI cRule = cand.byId.get(rid);
            check(sRule != null && bRule != null && cRule != null, "Missing rule: " + rid);

            verifyAstParity(rid, sRule, cRule);
            ExecTrace sTrace = executeRule(rid, sRule, stock.byId, rendererCls, matchMethod, textField, maskField);
            ExecTrace cTrace = executeRule(rid, cRule, cand.byId, rendererCls, matchMethod, textField, maskField);

            check(sTrace.events().equals(cTrace.events()),
                    rid + ": dispatch/side-effect events drifted: " + sTrace.events() + " vs " + cTrace.events());
            check(sTrace.memSnapshot().equals(cTrace.memSnapshot()),
                    rid + ": memory snapshot drifted: " + sTrace.memSnapshot() + " vs " + cTrace.memSnapshot());
            check(sTrace.smallColors().equals(cTrace.smallColors()),
                    rid + ": AddTextSmall colors drifted");

            switch (rid) {
                case "ngcMercPicked", "ngcKitePicked" -> {
                    int n = cTrace.smallTexts().size();
                    check(n >= 2 && sTrace.smallTexts().size() == n,
                            rid + ": unexpected smallText count: " + cTrace.smallTexts());
                    check(sTrace.smallTexts().subList(0, n - 1).equals(cTrace.smallTexts().subList(0, n - 1)),
                            rid + ": pre-officer smallText drifted: " + sTrace.smallTexts() + " vs " + cTrace.smallTexts());
                    check("获得一名 1 级军官".equals(cTrace.smallTexts().get(n - 1)),
                            rid + ": smallText mismatch: " + cTrace.smallTexts());
                    int h = cTrace.oO0oSpans().size();
                    check(h >= 1 && "1 级军官".equals(cTrace.oO0oSpans().get(h - 1)),
                            rid + ": oO0o span mismatch: " + cTrace.oO0oSpans());
                    check(cTrace.events().stream().anyMatch(e -> e.equals("FIRE_BEST:NGCSelectDifficulty:NGCSelectDifficulty")),
                            rid + ": missing NGCSelectDifficulty dispatch: " + cTrace.events());
                }
                case "BFFImmBornBuyerOptHubD" -> {
                    check(cTrace.tooltips().get("bffi_mmBornBuyerLeague").contains("民选统领"),
                            rid + ": tooltip missing 民选统领: " + cTrace.tooltips());
                    check(cTrace.tooltips().get("bffi_mmBornBuyerLeague").equals(
                            "Menes Yaribay 更可能相信一个 英仙座联盟 民选统领的话语 —— 以及星币。"),
                            rid + ": exact tooltip mismatch: " + cTrace.tooltips());
                }
                case "gaFCFikenhildBioneB2", "gaFCFikenhildSiyavongInterruptEnd", "gaFCFikenhildCavinLeave3End" -> {
                    check(cTrace.smallTexts().equals(List.of("获得了 Finlay Siyavong 的通讯 ID")),
                            rid + ": smallText mismatch: " + cTrace.smallTexts());
                }
                case "gaFCScavengerWait3", "gaFCScavengerThreaten2" -> {
                    check(cTrace.smallTexts().equals(List.of("探测到货仓离舰")),
                            rid + ": smallText mismatch: " + cTrace.smallTexts());
                }
                case "gaTJMissionText4" -> {
                    check(cTrace.oO0oSpans().equals(List.of("12.4")),
                            rid + ": English text highlight span mismatch: " + cTrace.oO0oSpans());
                    check(cTrace.mapTitles().equals(List.of("目标：Jangala ")),
                            rid + ": showMap title mismatch: " + cTrace.mapTitles());
                }
                case "LOCRPremoveBecauseColony2" -> {
                    check(cTrace.smallTexts().equals(List.of("被困海盗已获救")),
                            rid + ": smallText mismatch: " + cTrace.smallTexts());
                    check(cTrace.popGrowthDescs().size() == 1
                            && cTrace.popGrowthDescs().get(0).startsWith("获救的被困海盗 (90")
                            && cTrace.popGrowthDescs().get(0).endsWith(":2.0"),
                            rid + ": popGrowth mismatch: " + cTrace.popGrowthDescs());
                }
                case "LOCRLremoveBecauseColonyA2", "LOCRLremoveBecauseColonyB2" -> {
                    check(cTrace.smallTexts().equals(List.of("卢德异端获救")),
                            rid + ": smallText mismatch: " + cTrace.smallTexts());
                    check(cTrace.popGrowthDescs().size() == 1
                            && cTrace.popGrowthDescs().get(0).startsWith("被救回的卢德异端 (90")
                            && cTrace.popGrowthDescs().get(0).endsWith(":5.0"),
                            rid + ": popGrowth mismatch: " + cTrace.popGrowthDescs());
                }
                case "locrlfOfferTextBar2", "locrlfOfferTextContact2" -> {
                    check(cTrace.oO0oSpans().equals(List.of("35,000")),
                            rid + ": English text highlight span mismatch: " + cTrace.oO0oSpans());
                    check(cTrace.mapTitles().equals(List.of("目标：Askonia")),
                            rid + ": showMap title mismatch: " + cTrace.mapTitles());
                    String bucket = rid.equals("locrlfOfferTextBar2") ? "locrlfOfferTextBar2opts" : "locrlfOfferTextContact2opts";
                    check(cTrace.events().stream().anyMatch(e -> e.startsWith("FIRE_ALL:" + bucket + ":")),
                            rid + ": missing RC9 option bucket dispatch: " + cTrace.events());
                }
                case "sdtuPostHyderPrisonerRespA" -> {
                    check(cTrace.smallTexts().equals(List.of("'叛国' 的军官被转交给 辛达强权 INTSEC 羁押")),
                            rid + ": smallText mismatch: " + cTrace.smallTexts());
                }
                default -> throw new AssertionError("Unhandled rid: " + rid);
            }
            passedPositive++;
        }

        // Negative controls (no log4j errors or Exception: emitted)
        int negControls = 0;
        var aCtor = exprClass.getConstructor(String.class);
        var getParams = exprClass.getMethod("getCommandParams");

        // Neg 1: unescaped ASCII quote in SetTooltip splits into >2 params
        Object brokenTooltipExpr = aCtor.newInstance("SetTooltip opt_id \"所谓\"信徒\"的虔诚\"");
        @SuppressWarnings("unchecked")
        List<Token> brokenParams = (List<Token>) getParams.invoke(brokenTooltipExpr);
        check(brokenParams.size() > 2, "Neg1: unescaped quotes must split SetTooltip params");
        negControls++;

        // Neg 2: SetTextHighlights without word boundary fails oO0o on "获得一名 1 级军官"
        List<String> noBoundarySpans = renderOO0oSpans(
                "获得一名 1 级军官", new String[]{"1级军官"}, rendererCls, matchMethod, textField, maskField);
        check(noBoundarySpans.isEmpty(), "Neg2: missing space should fail oO0o match");
        negControls++;

        // Neg 3: Highlight variable glued to ASCII text fails oO0o
        List<String> gluedVarSpans = renderOO0oSpans(
                "which is 12.4ly from here; 35,000credits.", new String[]{"12.4", "35,000"}, rendererCls, matchMethod, textField, maskField);
        check(gluedVarSpans.isEmpty(), "Neg3: glued ASCII suffix should fail oO0o match");
        negControls++;

        // Neg 4: Unmatched quote in showMap throws RuleException at parse time
        boolean threwRuleExc = false;
        try {
            aCtor.newInstance("Call $global.gaTJ_ref showMap \"目标：$gaTJ_planetName");
        } catch (InvocationTargetException ite) {
            threwRuleExc = ite.getCause() instanceof RuleException;
        }
        check(threwRuleExc, "Neg4: unmatched quote must throw RuleException");
        negControls++;

        // Neg 5: Invalid numeric token in AddPopGrowth fails Float parsing cleanly
        Object badPopExpr = aCtor.newInstance("AddPopGrowth notANum 90 \"获救的被困海盗\"");
        @SuppressWarnings("unchecked")
        List<Token> badPopParams = (List<Token>) getParams.invoke(badPopExpr);
        boolean threwNumFmt = false;
        try {
            badPopParams.get(0).getFloat(Map.of());
        } catch (NumberFormatException nfe) {
            threwNumFmt = true;
        }
        check(threwNumFmt, "Neg5: invalid AddPopGrowth numeric arg must fail getFloat");
        negControls++;

        System.out.printf(
                "PASS VerifyRevisedScriptReuseNative: rules=%d warnings=%d positive=%d negative=%d%n",
                cand.byId.size(), cand.warnings.size(), passedPositive, negControls
        );
    }
}
