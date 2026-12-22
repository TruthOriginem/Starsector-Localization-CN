import com.fs.starfarer.api.GameState;
import com.fs.starfarer.api.campaign.FactionAPI;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.rules.MemKeys;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.characters.ImportantPeopleAPI;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireAll;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.campaign.CampaignEngine;
import com.fs.starfarer.campaign.rules.Memory;
import com.thoughtworks.xstream.converters.reflection.SunUnsafeReflectionProvider;
import java.awt.Color;
import java.io.ByteArrayOutputStream;
import java.io.PrintStream;
import java.lang.reflect.Field;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.*;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.codehaus.janino.JavaSourceClassLoader;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Isolated RC9 native Rules loading, dispatch, highlight rendering, and negative-control
 * verification for the 102 changed_text_substantive audit items.
 */
public final class VerifyRevisedTextNative {
    private static final String RULES_REL = "data/campaign/rules.csv";
    private static final Pattern VARIABLE =
            Pattern.compile("\\$[A-Za-z_][A-Za-z_0-9]*(?:\\.[A-Za-z_][A-Za-z_0-9]*)*");
    private static final Class<?> RENDERER;
    private static final Method MATCHER;

    static {
        try {
            RENDERER = Class.forName("com.fs.starfarer.ui.oO0o")
                    .getMethod("getRenderer")
                    .getReturnType();
            MATCHER = RENDERER.getMethod("o00000", String[].class);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    private record LoadResult(Map<String, RuleAPI> byId, List<String> warnings) {}

    private static void check(boolean ok, String reason) {
        if (!ok) {
            throw new AssertionError(reason);
        }
    }

    @SuppressWarnings("unchecked")
    private static <T> T proxy(Class<T> type, InvocationHandler handler) {
        return (T) Proxy.newProxyInstance(
                type.getClassLoader(), new Class<?>[]{type}, handler);
    }

    private static void bootParser() throws Exception {
        Global.setSettings(proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCurrentState" -> GameState.CAMPAIGN;
            case "isDevMode", "isInGame", "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt", "getCodeFor" -> 1;
            case "getBonusXP" -> 0f;
            case "getColor", "getHighlightColor", "getNegativeHighlightColor",
                    "getPositiveHighlightColor", "getTooltipTitleAndLightHighlightColor" -> new Color(0xFFAA00);
            case "getString" -> "";
            default -> null;
        }));
        var settings = Class.forName("com.fs.starfarer.settings.StarfarerSettings");
        Field config = settings.getDeclaredField("öØ0000");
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
        Field loader = store.getDeclaredField("ø00000");
        loader.setAccessible(true);
        loader.set(null, new JavaSourceClassLoader(VerifyRevisedTextNative.class.getClassLoader()));
    }

    @SuppressWarnings("unchecked")
    private static LoadResult loadRulesNative(Path csvPath, Path isolatedRoot) throws Exception {
        Path dest = isolatedRoot.resolve(RULES_REL);
        Files.createDirectories(dest.getParent());
        Files.copy(csvPath, dest, StandardCopyOption.REPLACE_EXISTING);

        var pathsCls = Class.forName("com.fs.util.C");
        Object pathResolver = pathsCls.getMethod("Object").invoke(null);
        pathsCls.getMethod("o00000", String.class, boolean.class, Object.class)
                .invoke(pathResolver, isolatedRoot.toString(), false, null);

        var rulesCls = Class.forName("com.fs.starfarer.campaign.rules.Rules");
        org.apache.log4j.Logger.getLogger(rulesCls).setLevel(org.apache.log4j.Level.ERROR);
        org.apache.log4j.Logger.getLogger(FireBest.class).setLevel(org.apache.log4j.Level.ERROR);
        org.apache.log4j.Logger.getLogger(FireAll.class).setLevel(org.apache.log4j.Level.ERROR);

        Field byTrigField = rulesCls.getDeclaredField("ô00000");
        byTrigField.setAccessible(true);
        Map<String, LinkedHashSet<?>> byTrigger = (Map<String, LinkedHashSet<?>>) byTrigField.get(null);
        byTrigger.clear();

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

        Map<String, RuleAPI> byId = new LinkedHashMap<>();
        for (var bucket : byTrigger.values()) {
            for (Object obj : bucket) {
                RuleAPI r = (RuleAPI) obj;
                check(byId.put(r.getId(), r) == null, "Duplicate rule id: " + r.getId());
            }
        }
        return new LoadResult(byId, warnings);
    }

    private static List<String> highlightSpans(String body, String... words) throws Exception {
        Object renderer = RENDERER.getConstructor().newInstance();
        Field textField = RENDERER.getDeclaredField("õo0000");
        textField.setAccessible(true);
        textField.set(renderer, body);
        Field maskField = RENDERER.getDeclaredField("if.new");
        maskField.setAccessible(true);
        MATCHER.invoke(renderer, (Object) words);
        boolean[] mask = (boolean[]) maskField.get(renderer);
        var out = new ArrayList<String>();
        for (int i = 0; i < body.length(); ) {
            if (!mask[i]) {
                i++;
                continue;
            }
            int j = i + 1;
            while (j < body.length() && mask[j]) {
                j++;
            }
            out.add(body.substring(i, j));
            i = j;
        }
        return out;
    }

    private static String replaceTokens(String template, Map<String, MemoryAPI> scope) {
        return VARIABLE.matcher(template).replaceAll(m -> {
            String key = m.group();
            String memKey;
            String varName;
            if (key.contains(".")) {
                int dot = key.indexOf('.');
                memKey = key.substring(1, dot);
                varName = "$" + key.substring(dot + 1);
            } else {
                memKey = MemKeys.LOCAL;
                varName = key;
            }
            MemoryAPI mem = scope.get(memKey);
            check(mem != null && mem.contains(varName), "Missing memory variable: " + key);
            return Matcher.quoteReplacement(mem.getString(varName));
        });
    }

    private static void clearScope(Map<String, MemoryAPI> scope) {
        for (MemoryAPI m : scope.values()) {
            m.clear();
        }
    }

    private static void verifyDispatch(
            String label,
            RulesAPI engine,
            InteractionDialogAPI dialog,
            Map<String, MemoryAPI> scope,
            MemoryAPI globalMem,
            MemoryAPI playerMem,
            MemoryAPI entityMem,
            MemoryAPI factionMem) {
        // 1. Leading-space ID: " gaFCReturnHubLeague"
        clearScope(scope);
        entityMem.set("$option", "gaFC_returnHubLeague", 0f);
        RuleAPI w = engine.getBestMatching(null, "DialogOptionSelected", dialog, scope);
        check(w != null && " gaFCReturnHubLeague".equals(w.getId()),
                label + ": leading-space rule dispatch failed: " + (w == null ? "null" : w.getId()));

        // 2. CMSNTextSuitedPart1 reusable vs negative control
        for (String fac : List.of("hegemony", "persean", "sindrian_diktat")) {
            clearScope(scope);
            factionMem.set("$id", fac, 0f);
            w = engine.getBestMatching(null, "CMSNTextSuitedPart1", dialog, scope);
            check(w != null && ("CMSNTextSuitedPart1_" + fac).equals(w.getId()),
                    label + ": CMSN dispatch failed for " + fac);
        }
        clearScope(scope);
        factionMem.set("$id", "no_such_faction", 0f);
        w = engine.getBestMatching(null, "CMSNTextSuitedPart1", dialog, scope);
        check(w != null && "CMSNTextSuitedPart1_default".equals(w.getId()),
                label + ": negative control unknown faction should fall back to CMSNTextSuitedPart1_default");

        // 3. gaFCFikenhildCavinStartInterruptPL vs fallback gaFCFikenhildCavinStartInterrupt
        clearScope(scope);
        entityMem.set("$option", "gaFC_fikenhildCavinStartInterrupt", 0f);
        playerMem.set("$isLeagueMember", true, 0f);
        globalMem.set("$gaFC_calledFavorFromVIP", true, 0f);
        w = engine.getBestMatching(null, "DialogOptionSelected", dialog, scope);
        check(w != null && "gaFCFikenhildCavinStartInterruptPL".equals(w.getId()),
                label + ": PL interrupt positive dispatch failed");

        clearScope(scope);
        entityMem.set("$option", "gaFC_fikenhildCavinStartInterrupt", 0f);
        playerMem.set("$isLeagueMember", true, 0f);
        w = engine.getBestMatching(null, "DialogOptionSelected", dialog, scope);
        check(w != null && "gaFCFikenhildCavinStartInterrupt".equals(w.getId()),
                label + ": interrupt fallback negative control failed: " + (w == null ? "null" : w.getId()));

        // 4. gaATGdaudMeeting8a positive vs negative control
        clearScope(scope);
        entityMem.set("$option", "gaATG_daudMeeting8", 0f);
        playerMem.set("$discussedHegemonyDefeat", true, 0f);
        w = engine.getBestMatching(null, "DialogOptionSelected", dialog, scope);
        check(w != null && "gaATGdaudMeeting8a".equals(w.getId()),
                label + ": gaATGdaudMeeting8a positive failed");

        clearScope(scope);
        entityMem.set("$option", "gaATG_daudMeeting8", 0f);
        w = engine.getBestMatching(null, "DialogOptionSelected", dialog, scope);
        check(w != null && !"gaATGdaudMeeting8a".equals(w.getId()),
                label + ": gaATGdaudMeeting8a negative control matched unexpectedly");

        // 5. ZGRtechTurnInResponseFirst positive vs negative control
        clearScope(scope);
        entityMem.set("$id", "glamor_rotanev", 0f);
        w = engine.getBestMatching(null, "ZGRItemsTurnedIn", dialog, scope);
        check(w != null && "ZGRtechTurnInResponseFirst".equals(w.getId()),
                label + ": ZGRtechTurnInResponseFirst positive failed");

        clearScope(scope);
        entityMem.set("$id", "glamor_rotanev", 0f);
        playerMem.set("$gotInesisContactFromZGR", true, 0f);
        w = engine.getBestMatching(null, "ZGRItemsTurnedIn", dialog, scope);
        check(w == null || !"ZGRtechTurnInResponseFirst".equals(w.getId()),
                label + ": ZGRtechTurnInResponseFirst negative control matched unexpectedly");

        // 6. kpAudience1StoleZal vs kpAudience1StoleZalRaid
        clearScope(scope);
        globalMem.set("$gaATG_missionCompleted", true, 0f);
        w = engine.getBestMatching(null, "KDaudienceIntro", dialog, scope);
        check(w != null && "kpAudience1StoleZal".equals(w.getId()),
                label + ": kpAudience1StoleZal positive failed");

        globalMem.set("$gaATG_gotZalViaRaid", true, 0f);
        w = engine.getBestMatching(null, "KDaudienceIntro", dialog, scope);
        check(w != null && "kpAudience1StoleZalRaid".equals(w.getId()),
                label + ": kpAudience1StoleZalRaid positive failed");

        // 7. lppVolturnShrineRevisit2 vs lppVolturnShrineRevisitRazed
        clearScope(scope);
        entityMem.set("$option", "lpp_volturnShrineRevisit1", 0f);
        w = engine.getBestMatching(null, "DialogOptionSelected", dialog, scope);
        check(w != null && "lppVolturnShrineRevisit2".equals(w.getId()),
                label + ": lppVolturnShrineRevisit2 positive failed");

        clearScope(scope);
        entityMem.set("$option", "lpp_volturnShrineRevisit1", 0f);
        globalMem.set("$askoniaStandoffCompleted", true, 0f);
        factionMem.set("$id", "sindrian_diktat", 0f);
        w = engine.getBestMatching(null, "DialogOptionSelected", dialog, scope);
        check(w != null && "lppVolturnShrineRevisitRazed".equals(w.getId()),
                label + ": lppVolturnShrineRevisitRazed positive failed");

        // 8. defaultCadenGreetPostSDTUbacker vs defaultCadenGreetHostile
        clearScope(scope);
        entityMem.set("$id", "caden", 0f);
        globalMem.set("$sdtu_missionCompleted", true, 0f);
        globalMem.set("$sdtu_toldCadenPlayerBacksHim", true, 0f);
        w = engine.getBestMatching(null, "OpenCommLink", dialog, scope);
        check(w != null && "defaultCadenGreetPostSDTUbacker".equals(w.getId()),
                label + ": defaultCadenGreetPostSDTUbacker positive failed");

        factionMem.set("$isHostile", true, 0f);
        w = engine.getBestMatching(null, "OpenCommLink", dialog, scope);
        check(w != null && "defaultCadenGreetHostile".equals(w.getId()),
                label + ": defaultCadenGreetHostile positive failed");
    }

    private static String ruleText(RuleAPI rule) {
        return String.join("\nOR\n", rule.getText());
    }

    private static void verifyHighlightProbes(
            Map<String, RuleAPI> stockById, Map<String, RuleAPI> rtById) throws Exception {
        // Stock English highlight positive controls
        String zgrStock = ruleText(stockById.get("ZGRtechTurnInResponseFirst"));
        List<String> zgrSpans = highlightSpans(zgrStock, "Faro Inesis");
        check(zgrSpans.equals(List.of("Faro Inesis")), "Stock ZGR highlight failed: " + zgrSpans);

        String zgrRt = ruleText(rtById.get("ZGRtechTurnInResponseFirst"));
        List<String> zgrRtSpans = highlightSpans(zgrRt, "Faro Inesis");
        check(zgrRtSpans.equals(List.of("Faro Inesis")), "Roundtrip ZGR highlight failed: " + zgrRtSpans);

        // Negative control 1: removing surrounding spaces around Faro Inesis drops highlight
        List<String> zgrNoSpace = highlightSpans(zgrRt.replace(" Faro Inesis ", "Faro Inesis"), "Faro Inesis");
        check(zgrNoSpace.isEmpty(), "Negative control expected dropped highlight without spaces: " + zgrNoSpace);

        // Negative control 2: translating Faro Inesis drops highlight
        List<String> zgrTranslated = highlightSpans(zgrRt.replace("Faro Inesis", "替换哨兵"), "Faro Inesis");
        check(zgrTranslated.isEmpty(), "Negative control expected dropped highlight when translated: " + zgrTranslated);

        // CBPirateAristo highlight variables ($bcb_dist, $bcb_reward, $bcb_days)
        Map<String, MemoryAPI> scope = new LinkedHashMap<>();
        MemoryAPI local = new Memory();
        local.set("$HeOrShe", "He", 0f);
        local.set("$PersonName", "Lord Test", 0f);
        local.set("$hisOrHer", "his", 0f);
        local.set("$bcb_TargetHeOrShe", "he", 0f);
        local.set("$bcb_systemName", "Magec", 0f);
        local.set("$bcb_dist", "12", 0f);
        local.set("$bcb_reward", "50,000", 0f);
        local.set("$bcb_days", "60", 0f);
        scope.put(MemKeys.LOCAL, local);
        String cbRt = replaceTokens(ruleText(rtById.get("CBPirateAristo")), scope);
        List<String> cbSpans = highlightSpans(cbRt, "12", "50,000", "60");
        check(cbSpans.equals(List.of("12", "50,000", "60")), "Roundtrip CBPirateAristo highlight failed: " + cbSpans);

        // gaDataMissionTextBasicOrPirates highlight variables ($gaData_dist, $gaData_reward)
        local.clear();
        local.set("$gaData_planetName", "Jangala", 0f);
        local.set("$gaData_systemName", "Corvus", 0f);
        local.set("$heOrShe", "he", 0f);
        local.set("$gaData_dist", "14", 0f);
        local.set("$gaData_target", "probe", 0f);
        local.set("$gaData_reward", "25,000", 0f);
        String gaRt = replaceTokens(ruleText(rtById.get("gaDataMissionTextBasicOrPirates")), scope);
        List<String> gaSpans = highlightSpans(gaRt, "14", "25,000");
        check(gaSpans.equals(List.of("14", "25,000")), "Roundtrip gaData highlight failed: " + gaSpans);
        // Negative control: no space before CJK drops $gaData_reward highlight
        List<String> gaNoSpace = highlightSpans(gaRt.replace(" 25,000 ", "25,000"), "14", "25,000");
        check(gaNoSpace.equals(List.of("14")), "Negative control expected dropped 25,000 highlight: " + gaNoSpace);
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 7,
                "usage: VerifyRevisedTextNative <stock-csv> <overlay-csv> <rt-csv> "
                        + "<draft-json> <reusable-json> <excluded-json> <work-dir>");
        Path stockCsv = Path.of(args[0]);
        Path overlayCsv = Path.of(args[1]);
        Path rtCsv = Path.of(args[2]);
        Path draftJson = Path.of(args[3]);
        Path reusableJson = Path.of(args[4]);
        Path excludedJson = Path.of(args[5]);
        Path workDir = Path.of(args[6]);

        bootParser();

        Path isolatedRoot = workDir.resolve("isolated_root");

        LoadResult stockRes = loadRulesNative(stockCsv, isolatedRoot);
        LoadResult overlayRes = loadRulesNative(overlayCsv, isolatedRoot);
        LoadResult rtRes = loadRulesNative(rtCsv, isolatedRoot);

        check(stockRes.byId.size() == 10627, "stock rule count != 10627: " + stockRes.byId.size());
        check(overlayRes.byId.size() == 10627, "overlay rule count != 10627: " + overlayRes.byId.size());
        check(rtRes.byId.size() == 10627, "rt rule count != 10627: " + rtRes.byId.size());
        check(stockRes.byId.keySet().equals(overlayRes.byId.keySet()), "stock vs overlay IDs differ");
        check(stockRes.byId.keySet().equals(rtRes.byId.keySet()), "stock vs roundtrip IDs differ");
        check(rtRes.warnings.size() <= overlayRes.warnings.size(),
                "roundtrip introduced new rule load warnings: " + rtRes.warnings.size() + " > " + overlayRes.warnings.size());

        // Check draft (82), reusable (8), and excluded (12) against loaded Rules
        JSONArray draftArr = new JSONArray(Files.readString(draftJson, StandardCharsets.UTF_8));
        JSONArray reusableArr = new JSONArray(Files.readString(reusableJson, StandardCharsets.UTF_8));
        JSONArray excludedArr = new JSONArray(Files.readString(excludedJson, StandardCharsets.UTF_8));
        check(draftArr.length() == 82, "expected 82 draft items, got " + draftArr.length());
        check(reusableArr.length() == 8, "expected 8 reusable items, got " + reusableArr.length());
        check(excludedArr.length() == 12, "expected 12 excluded items, got " + excludedArr.length());

        for (int i = 0; i < draftArr.length(); i++) {
            JSONObject obj = draftArr.getJSONObject(i);
            String key = obj.getString("key");
            String csvId = key.substring("rules.csv#".length(), key.length() - "$text".length());
            check(obj.getString("translation").isEmpty() && obj.getInt("stage") == 0,
                    "draft entry must be stage:0 empty translation: " + key);
            RuleAPI sRule = stockRes.byId.get(csvId);
            RuleAPI oRule = overlayRes.byId.get(csvId);
            check(sRule != null && oRule != null, "missing rule in Rules: " + csvId);
            check(!ruleText(sRule).isEmpty(), "active rule has empty text in Rules: " + csvId);
            check(ruleText(sRule).equals(ruleText(oRule)),
                    "overlay unexpectedly modified pending rule: " + csvId);
        }
        for (int i = 0; i < reusableArr.length(); i++) {
            JSONObject obj = reusableArr.getJSONObject(i);
            String csvId = obj.getString("csv_id");
            RuleAPI sRule = stockRes.byId.get(csvId);
            RuleAPI oRule = overlayRes.byId.get(csvId);
            check(sRule != null && oRule != null, "missing reusable rule: " + csvId);
            check(ruleText(sRule).equals(ruleText(oRule)),
                    "reusable rule should not have overlay written: " + csvId);
        }
        for (int i = 0; i < excludedArr.length(); i++) {
            JSONObject obj = excludedArr.getJSONObject(i);
            if ("excluded_obsolete".equals(obj.getString("disposition"))) {
                String csvId = obj.getString("csv_id");
                RuleAPI sRule = stockRes.byId.get(csvId);
                check(sRule != null && ruleText(sRule).isEmpty(),
                        "obsolete rule expected empty text in Rules: " + csvId);
            }
        }

        // Dispatch checks on stock Rules and round-tripped Rules
        var shell = (CampaignEngine) new SunUnsafeReflectionProvider().newInstance(CampaignEngine.class);
        RulesAPI engine = shell.getRules();
        Map<String, MemoryAPI> scope = new LinkedHashMap<>();
        MemoryAPI globalMem = new Memory();
        MemoryAPI playerMem = new Memory();
        MemoryAPI entityMem = new Memory();
        MemoryAPI factionMem = new Memory();
        scope.put(MemKeys.GLOBAL, globalMem);
        scope.put(MemKeys.PLAYER, playerMem);
        scope.put(MemKeys.ENTITY, entityMem);
        scope.put(MemKeys.FACTION, factionMem);
        scope.put(MemKeys.LOCAL, entityMem);

        var textPanel = proxy(TextPanelAPI.class, (p, m, a) -> null);
        var optionPanel = proxy(OptionPanelAPI.class, (p, m, a) -> null);
        var dialog = proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getTextPanel" -> textPanel;
            case "getOptionPanel" -> optionPanel;
            case "getInteractionTarget" -> null;
            default -> null;
        });
        var importantPeople = proxy(ImportantPeopleAPI.class, (p, m, a) -> null);
        var playerFaction = proxy(FactionAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getId" -> "player";
            case "isAtWorst", "isAtBest" -> false;
            default -> null;
        });
        var sector = proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getRules" -> engine;
            case "getPlayerFaction", "getFaction" -> playerFaction;
            case "getImportantPeople" -> importantPeople;
            default -> null;
        });
        Global.setSector(sector);

        // Reload overlay (matching stock) and test dispatch, then reload roundtrip and test dispatch
        loadRulesNative(overlayCsv, isolatedRoot);
        verifyDispatch("overlay", engine, dialog, scope, globalMem, playerMem, entityMem, factionMem);
        loadRulesNative(rtCsv, isolatedRoot);
        verifyDispatch("roundtrip", engine, dialog, scope, globalMem, playerMem, entityMem, factionMem);

        verifyHighlightProbes(stockRes.byId, rtRes.byId);
        System.out.println(
                "PASS VerifyRevisedTextNative: stock/overlay/rt=10627 rules, "
                        + "draft=82 reusable=8 excluded=12, dispatch+oO0o pos/neg passed.");
    }
}
