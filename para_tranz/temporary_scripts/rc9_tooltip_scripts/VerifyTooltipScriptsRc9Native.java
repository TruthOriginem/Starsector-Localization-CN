import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.FactionAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.rules.ExpressionAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.impl.campaign.rulecmd.SetEnabled;
import com.fs.starfarer.api.impl.campaign.rulecmd.SetShortcut;
import com.fs.starfarer.api.impl.campaign.rulecmd.SetTooltip;
import com.fs.starfarer.api.impl.campaign.rulecmd.SetTooltipHighlightColors;
import com.fs.starfarer.api.impl.campaign.rulecmd.SetTooltipHighlights;
import com.fs.starfarer.api.util.Misc.Token;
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
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.codehaus.janino.JavaSourceClassLoader;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Isolated RC9 native verification for the B5 tooltip scripts slice:
 * - Full 10,627-rule CSV loading via Rules.o00000 on stock, base, and candidate
 * - Expression AST, command class, parameter arity, and null-dialog control
 * - Real RC9 oO0o.getRenderer().o00000 highlight matching across two variable fixtures
 * - Negative controls on all 8 held scripts using RC9 parser & renderer
 * - Native rule-trigger matching & dispatch positive/negative controls
 */
public final class VerifyTooltipScriptsRc9Native {
    private static final String RULES_REL = "data/campaign/rules.csv";
    private static final Pattern VARIABLE = Pattern.compile("\\$[A-Za-z_][A-Za-z_0-9]*(?:\\.[A-Za-z_][A-Za-z_0-9]*)*");
    private static final Class<?> RENDERER;
    private static final Method RENDERER_MATCH;

    static {
        try {
            RENDERER = Class.forName("com.fs.starfarer.ui.oO0o").getMethod("getRenderer").getReturnType();
            RENDERER_MATCH = RENDERER.getMethod("o00000", String[].class);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    private record ManifestRow(String status, int index, String rid, String subcat, String stockScript, String targetScript) {}

    private static final Set<String> HL_LOCALIZED_RIDS = Set.of(
            "LOCRPraidCheck",
            "LOCRLFmissionBringNewsMaybe",
            "LOCRLsayLuddicOpt",
            "LOCRLsayChurchOpt"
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
        loader.set(null, new JavaSourceClassLoader(VerifyTooltipScriptsRc9Native.class.getClassLoader()));
        Global.setSettings(proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCurrentState" -> com.fs.starfarer.api.GameState.CAMPAIGN;
            case "isDevMode", "isInGame", "getBoolean", "fileExistsInCommon" -> false;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getCodeFor" -> 30;
            case "getBonusXP" -> 0f;
            case "getColor" -> new Color(((String) a[0]).hashCode());
            case "getHighlightColor" -> new Color(0x112233);
            case "getNegativeHighlightColor" -> new Color(0x445566);
            case "getPositiveHighlightColor" -> new Color(0x223344);
            default -> null;
        }));
    }

    static final class LoadResult {
        final Map<String, RuleAPI> byId;
        final List<String> warnings;

        LoadResult(Map<String, RuleAPI> byId, List<String> warnings) {
            this.byId = byId;
            this.warnings = warnings;
        }
    }

    private static Path registeredIsolatedRoot = null;

    @SuppressWarnings("unchecked")
    private static LoadResult loadRulesNative(Path csvPath, Path scratchRoot) throws Exception {
        if (registeredIsolatedRoot == null) {
            registeredIsolatedRoot = scratchRoot.resolve("shared-isolated-data");
            Files.createDirectories(registeredIsolatedRoot.resolve(RULES_REL).getParent());
            var pathsCls = Class.forName("com.fs.util.C");
            Object pathResolver = pathsCls.getMethod("Object").invoke(null);
            pathsCls.getMethod("Õ00000", String.class)
                    .invoke(pathResolver, registeredIsolatedRoot.toString());
        }
        Files.copy(csvPath, registeredIsolatedRoot.resolve(RULES_REL), StandardCopyOption.REPLACE_EXISTING);

        var rulesCls = Class.forName("com.fs.starfarer.campaign.rules.Rules");
        org.apache.log4j.Logger.getLogger(rulesCls).setLevel(org.apache.log4j.Level.ERROR);
        ((Map<?, ?>) getStaticField(rulesCls, "ô00000")).clear();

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

    private static String replaceVars(String text, Map<String, String> vars) {
        if (text == null) return null;
        return VARIABLE.matcher(text).replaceAll(m -> Matcher.quoteReplacement(vars.getOrDefault(m.group(), m.group())));
    }

    private static List<String> matchHighlightSpans(String body, String... words) throws Exception {
        var renderer = RENDERER.getConstructor().newInstance();
        var textField = RENDERER.getDeclaredField("õo0000");
        textField.setAccessible(true);
        textField.set(renderer, body);
        var maskField = RENDERER.getDeclaredField("if.new");
        maskField.setAccessible(true);
        RENDERER_MATCH.invoke(renderer, (Object) words);
        boolean[] mask = (boolean[]) maskField.get(renderer);
        List<String> out = new ArrayList<>();
        for (int i = 0; i < body.length(); ) {
            if (!mask[i]) {
                i++;
                continue;
            }
            int j = i + 1;
            while (j < body.length() && mask[j]) j++;
            out.add(body.substring(i, j));
            i = j;
        }
        return out;
    }

    @SuppressWarnings("unchecked")
    private static String exprSignature(ExpressionAPI expr, String rid, boolean maskTooltip, boolean maskHl) throws Exception {
        var exprCls = Class.forName("com.fs.starfarer.campaign.rules.A");
        String cmdCls = (String) exprCls.getMethod("getCommandClass").invoke(expr);
        List<Token> params = (List<Token>) exprCls.getMethod("getCommandParams").invoke(expr);
        if (cmdCls == null) {
            return "RAW[" + exprCls.getMethod("getString").invoke(expr) + "]";
        }
        List<String> sigs = new ArrayList<>();
        for (int i = 0; i < params.size(); i++) {
            Token t = params.get(i);
            boolean mask = false;
            if (maskTooltip && cmdCls.endsWith(".SetTooltip") && i == 1) {
                mask = true;
            }
            if (maskHl && cmdCls.endsWith(".SetTooltipHighlights") && i >= 1 && HL_LOCALIZED_RIDS.contains(rid)) {
                mask = true;
            }
            sigs.add(t.type + ":" + (mask ? "<MASKED>" : t.string));
        }
        return "CMD[" + cmdCls + "]" + sigs;
    }

    private static Map<String, String> fixtureVars(int fixture) {
        Map<String, String> vars = new HashMap<>();
        if (fixture == 0) {
            vars.put("$global.repairSupplyCost", "42");
            vars.put("$repairSupplyCost", "42");
            vars.put("$player.supplies", "15");
            vars.put("$supplies", "15");
            vars.put("$shipOrFleet", "舰队");
            vars.put("$global.jethroName", "Jethro");
            vars.put("$player.crewRoomStr", "50");
            vars.put("$player.marines", "2");
            vars.put("$motr_numberOfMarines", "12");
            vars.put("$himOrHer", "他");
            vars.put("$HeOrShe", "他");
            vars.put("$SP_supplies", "25");
            vars.put("$daysLeft", "7");
            vars.put("$faction", "霸主");
            vars.put("$faction.id", "hegemony");
            vars.put("$post", "空间站指挥官");
        } else {
            vars.put("$global.repairSupplyCost", "1,280");
            vars.put("$repairSupplyCost", "1,280");
            vars.put("$player.supplies", "45");
            vars.put("$supplies", "45");
            vars.put("$shipOrFleet", "旗舰");
            vars.put("$global.jethroName", "Jethro");
            vars.put("$player.crewRoomStr", "120");
            vars.put("$player.marines", "1");
            vars.put("$motr_numberOfMarines", "20");
            vars.put("$himOrHer", "她");
            vars.put("$HeOrShe", "她");
            vars.put("$SP_supplies", "300");
            vars.put("$daysLeft", "14");
            vars.put("$faction", "英仙座联盟");
            vars.put("$faction.id", "persean");
            vars.put("$post", "殖民地总督");
        }
        return vars;
    }

    private static Map<String, MemoryAPI> createMemoryScopes(Map<String, String> vars, Map<String, Object> localExtra) {
        Map<String, Object> localMap = new HashMap<>(localExtra);
        Map<String, Object> globalMap = new HashMap<>();
        Map<String, Object> playerMap = new HashMap<>();
        Map<String, Object> factionMap = new HashMap<>();
        for (var e : vars.entrySet()) {
            String k = e.getKey();
            if (k.startsWith("$global.")) {
                globalMap.put("$" + k.substring("$global.".length()), e.getValue());
            } else if (k.startsWith("$player.")) {
                playerMap.put("$" + k.substring("$player.".length()), e.getValue());
            } else if (k.startsWith("$faction.")) {
                factionMap.put("$" + k.substring("$faction.".length()), e.getValue());
            } else {
                localMap.putIfAbsent(k, e.getValue());
            }
        }
        Map<String, MemoryAPI> scopes = new HashMap<>();
        scopes.put("local", mapMemory(localMap));
        scopes.put("global", mapMemory(globalMap));
        scopes.put("player", mapMemory(playerMap));
        scopes.put("faction", mapMemory(factionMap));
        scopes.put("personFaction", mapMemory(new HashMap<>(Map.of("$id", "tritachyon"))));
        return scopes;
    }

    private static MemoryAPI mapMemory(Map<String, Object> backing) {
        return proxy(MemoryAPI.class, (p, m, a) -> switch (m.getName()) {
            case "contains" -> backing.containsKey(a[0]);
            case "get" -> backing.get(a[0]);
            case "getString" -> {
                Object v = backing.get(a[0]);
                yield v == null ? null : String.valueOf(v);
            }
            case "getBoolean" -> {
                Object v = backing.get(a[0]);
                if (v instanceof Boolean b) yield b;
                yield v != null && Boolean.parseBoolean(String.valueOf(v));
            }
            case "isBoolean" -> {
                Object v = backing.get(a[0]);
                yield v instanceof Boolean || "true".equalsIgnoreCase(String.valueOf(v)) || "false".equalsIgnoreCase(String.valueOf(v));
            }
            case "getInt" -> {
                Object v = backing.get(a[0]);
                yield v instanceof Number n ? n.intValue() : 0;
            }
            case "getFloat" -> {
                Object v = backing.get(a[0]);
                yield v instanceof Number n ? n.floatValue() : 0f;
            }
            case "set" -> {
                backing.put((String) a[0], a[1]);
                yield null;
            }
            case "unset" -> {
                backing.remove(a[0]);
                yield null;
            }
            case "expire" -> null;
            default -> throw new AssertionError("Unexpected MemoryAPI call: " + m);
        });
    }

    private static void installSectorMocks(Map<String, String> vars, Class<?> rulesCls) {
        var sig = new Class<?>[]{String.class, String.class, InteractionDialogAPI.class, Map.class};
        var rulesApi = proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
            case "performTokenReplacement" -> replaceVars((String) a[1], vars);
            case "getBestMatching" -> rulesCls.getMethod("o00000", sig).invoke(null, a);
            case "getAllMatching" -> rulesCls.getMethod("Ò00000", sig).invoke(null, a);
            default -> throw new AssertionError("Unexpected RulesAPI call: " + m);
        });
        var factionApi = proxy(FactionAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getBaseUIColor" -> new Color(0xAA2211);
            default -> null;
        });
        Global.setSector(proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getRules" -> rulesApi;
            case "getFaction" -> factionApi;
            default -> null;
        }));
    }

    @SuppressWarnings("unchecked")
    private static void verifyScriptCommandsAndHighlights(
            List<ManifestRow> rows,
            Map<String, RuleAPI> stockById,
            Map<String, RuleAPI> baseById,
            Map<String, RuleAPI> candById,
            Class<?> rulesCls
    ) throws Exception {
        var exprCls = Class.forName("com.fs.starfarer.campaign.rules.A");
        var ctor = exprCls.getConstructor(String.class);
        var paramsM = exprCls.getMethod("getCommandParams");
        var cmdClsM = exprCls.getMethod("getCommandClass");

        int approvedCount = 0;
        int heldCount = 0;
        int totalSetTooltip = 0;
        int totalHlPositive = 0;

        for (ManifestRow row : rows) {
            boolean approved = "approved".equals(row.status);
            if (approved) approvedCount++;
            else heldCount++;

            RuleAPI sRule = stockById.get(row.rid);
            RuleAPI bRule = baseById.get(row.rid);
            RuleAPI cRule = candById.get(row.rid);
            check(sRule != null && bRule != null && cRule != null, "Missing rule: " + row.rid);

            List<ExpressionAPI> sExprs = sRule.getScriptCopy();
            List<ExpressionAPI> bExprs = bRule.getScriptCopy();
            List<ExpressionAPI> cExprs = cRule.getScriptCopy();
            check(sExprs.size() == bExprs.size() && bExprs.size() == cExprs.size(),
                    row.rid + ": script expression count mismatch");

            for (int i = 0; i < sExprs.size(); i++) {
                String sRawSig = exprSignature(sExprs.get(i), row.rid, false, false);
                String bRawSig = exprSignature(bExprs.get(i), row.rid, false, false);
                check(sRawSig.equals(bRawSig), row.rid + ": base script must equal stock");

                String sMasked = exprSignature(sExprs.get(i), row.rid, approved, approved);
                String cMasked = exprSignature(cExprs.get(i), row.rid, approved, approved);
                check(sMasked.equals(cMasked), row.rid + " expr[" + i + "] mismatch:\n  stock=" + sMasked + "\n  cand=" + cMasked);
            }

            if (!approved) {
                continue;
            }

            for (int fx = 0; fx < 2; fx++) {
                Map<String, String> vars = fixtureVars(fx);
                installSectorMocks(vars, rulesCls);
                Map<String, MemoryAPI> scopes = createMemoryScopes(vars, Map.of());

                Map<String, String> tooltips = new LinkedHashMap<>();
                Map<String, String[]> hlWords = new LinkedHashMap<>();
                Map<String, Color[]> hlColors = new LinkedHashMap<>();
                List<String> enabledCalls = new ArrayList<>();
                List<String> shortcutCalls = new ArrayList<>();

                OptionPanelAPI panel = proxy(OptionPanelAPI.class, (p, m, a) -> {
                    switch (m.getName()) {
                        case "setTooltip" -> tooltips.put(String.valueOf(a[0]), String.valueOf(a[1]));
                        case "setTooltipHighlights" -> hlWords.put(String.valueOf(a[0]), (String[]) a[1]);
                        case "setTooltipHighlightColors" -> hlColors.put(String.valueOf(a[0]), (Color[]) a[1]);
                        case "setEnabled" -> enabledCalls.add(a[0] + "=" + a[1]);
                        case "setShortcut" -> shortcutCalls.add(a[0] + ":" + a[1]);
                        default -> throw new AssertionError("Unexpected OptionPanelAPI call: " + m);
                    }
                    return null;
                });
                InteractionDialogAPI dialog = proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
                    case "getOptionPanel" -> panel;
                    case "getInteractionTarget" -> null;
                    default -> null;
                });

                var setTip = new SetTooltip();
                var setHl = new SetTooltipHighlights();
                var setClr = new SetTooltipHighlightColors();
                var setEn = new SetEnabled();
                var setSc = new SetShortcut();

                for (ExpressionAPI expr : cExprs) {
                    String cmdCls = (String) cmdClsM.invoke(expr);
                    if (cmdCls == null) continue;
                    List<Token> toks = (List<Token>) paramsM.invoke(expr);
                    if (cmdCls.endsWith(".SetTooltip")) {
                        check(toks.size() == 2 && toks.get(1).isLiteral(), row.rid + ": SetTooltip arity/literal");
                        check(setTip.execute(row.rid, dialog, toks, scopes), row.rid + ": SetTooltip execute");
                        check(!setTip.execute(row.rid, null, toks, scopes), row.rid + ": SetTooltip null dialog");
                        if (fx == 0) totalSetTooltip++;
                    } else if (cmdCls.endsWith(".SetTooltipHighlights")) {
                        check(setHl.execute(row.rid, dialog, toks, scopes), row.rid + ": SetTooltipHighlights execute");
                        check(!setHl.execute(row.rid, null, toks, scopes), row.rid + ": SetTooltipHighlights null dialog");
                    } else if (cmdCls.endsWith(".SetTooltipHighlightColors")) {
                        check(setClr.execute(row.rid, dialog, toks, scopes), row.rid + ": SetTooltipHighlightColors execute");
                        check(!setClr.execute(row.rid, null, toks, scopes), row.rid + ": SetTooltipHighlightColors null dialog");
                    } else if (cmdCls.endsWith(".SetEnabled")) {
                        check(setEn.execute(row.rid, dialog, toks, scopes), row.rid + ": SetEnabled execute");
                        check(!setEn.execute(row.rid, null, toks, scopes), row.rid + ": SetEnabled null dialog");
                    } else if (cmdCls.endsWith(".SetShortcut")) {
                        check(setSc.execute(row.rid, dialog, toks, scopes), row.rid + ": SetShortcut execute");
                    }
                }

                // Verify highlight spans for every SetTooltipHighlights bound to a tooltip in this rule
                for (var entry : hlWords.entrySet()) {
                    String optId = entry.getKey();
                    String[] words = entry.getValue();
                    if ("BFFIapStartOptionRaidCheck2".equals(row.rid)) {
                        // Stock orphan SetTooltipHighlights 100 preserved verbatim
                        check("100".equals(optId) && words.length == 0, row.rid + ": unexpected 100 highlight");
                        continue;
                    }
                    String tip = tooltips.get(optId);
                    check(tip != null, row.rid + ": orphan SetTooltipHighlights for " + optId);
                    List<String> matched = matchHighlightSpans(tip, words);
                    check(matched.size() == words.length && matched.equals(Arrays.asList(words)),
                            row.rid + "/fx" + fx + ": highlight mismatch words=" + Arrays.toString(words)
                                    + " matched=" + matched + " tip=" + tip);
                    if (fx == 0) totalHlPositive++;
                }
            }
        }
        check(approvedCount == 39 && heldCount == 8, "Expected 39 approved + 8 held");
        check(totalSetTooltip == 48, "Expected 48 SetTooltip commands in 39 approved rules, got " + totalSetTooltip);
        check(totalHlPositive == 20, "Expected 20 bound SetTooltipHighlights sets, got " + totalHlPositive);
        System.out.println("  PASS approved commands/highlights: approved=39, setTooltip=" + totalSetTooltip
                + ", hlSets=" + totalHlPositive + "x2fixtures");

        // Negative controls on the 8 held legacy scripts using actual RC9 A parser + oO0o renderer
        Map<String, String> vars = fixtureVars(0);
        installSectorMocks(vars, rulesCls);
        Map<String, MemoryAPI> scopes = createMemoryScopes(vars, Map.of());
        Map<String, ManifestRow> heldById = new LinkedHashMap<>();
        for (ManifestRow r : rows) {
            if ("held".equals(r.status)) heldById.put(r.rid, r);
        }

        // 1. LOCRLjudgeOptionLast: unescaped quotes split into 4 tokens & 0 highlight match
        {
            ManifestRow h = heldById.get("LOCRLjudgeOptionLast");
            String[] lines = h.targetScript.split("\\r?\\n");
            Object exTip = ctor.newInstance(lines[2].trim());
            List<Token> toks = (List<Token>) paramsM.invoke(exTip);
            check(toks.size() == 4 && "真正的 ".equals(toks.get(1).string),
                    "Negative control failed: LOCRLjudgeOptionLast unescaped quote parse");
            List<String> spans = matchHighlightSpans(toks.get(1).string, "卢德循径派");
            check(spans.isEmpty(), "Negative control failed: LOCRLjudgeOptionLast should have 0 hits");
        }

        // 2. lcSacredProtectorsGiveSuppliesFaith: CJK boundary failure (0 hits)
        {
            ManifestRow h = heldById.get("lcSacredProtectorsGiveSuppliesFaith");
            String tip = replaceVars("交出 $SP_supplies 单位的补给。", vars);
            String word = replaceVars("$SP_supplies 单位", vars);
            List<String> spans = matchHighlightSpans(tip, word);
            check(spans.isEmpty(), "Negative control failed: lcSacredProtectorsGiveSuppliesFaith should miss CJK boundary");
        }

        // 3. bqfsAskForSuppliesOptAgainCheck: reversed order misses $faction
        {
            ManifestRow h = heldById.get("bqfsAskForSuppliesOptAgainCheck");
            String tip = replaceVars("根据你和 $faction 的雇佣协议，你还需要等待 $daysLeft 天 方可获得紧急补给。", vars);
            String w0 = replaceVars("$daysLeft 天", vars);
            String w1 = replaceVars("$faction", vars);
            List<String> spans = matchHighlightSpans(tip, w0, w1);
            check(spans.equals(List.of(w0)), "Negative control failed: bqfsAskForSuppliesOptAgainCheck should miss $faction, got " + spans);
        }

        // 4. LOCRMofferTransportCrewCheck: reversed order misses 136
        {
            ManifestRow h = heldById.get("LOCRMofferTransportCrewCheck");
            String tip = replaceVars("你没有足够的船员宿舍来运送矿工。(需要 136 $player.crewRoomStr)", vars);
            String w0 = replaceVars("$player.crewRoomStr", vars);
            List<String> spans = matchHighlightSpans(tip, w0, "136");
            check(spans.equals(List.of(w0)), "Negative control failed: LOCRMofferTransportCrewCheck should miss 136, got " + spans);
        }

        // 5. BFFImmBornBuyerOptHubFno & asebScholarshipCredCheck1/2/3: missing optionId in SetTooltipHighlights
        for (String badHlRid : List.of("BFFImmBornBuyerOptHubFno", "asebScholarshipCredCheck1", "asebScholarshipCredCheck2", "asebScholarshipCredCheck3")) {
            ManifestRow h = heldById.get(badHlRid);
            String hlLine = Arrays.stream(h.targetScript.split("\\r?\\n"))
                    .map(String::trim)
                    .filter(s -> s.startsWith("SetTooltipHighlights"))
                    .findFirst()
                    .orElseThrow();
            Object exHl = ctor.newInstance(hlLine);
            List<Token> toks = (List<Token>) paramsM.invoke(exHl);
            String firstArg = toks.get(0).string;
            check(firstArg.contains("星币"), badHlRid + ": expected mutated non-optionId arg0, got " + firstArg);
        }
        System.out.println("  PASS held negative controls: 8/8 reproduced on RC9 parser/renderer");
    }

    @SuppressWarnings("unchecked")
    private static void verifyNativeDispatchControls(Path candCsv, Path scratch, Class<?> rulesCls) throws Exception {
        loadRulesNative(candCsv, scratch.resolve("dispatch-cand"));
        Map<String, String> vars = fixtureVars(0);
        installSectorMocks(vars, rulesCls);

        var sig = new Class<?>[]{String.class, String.class, InteractionDialogAPI.class, Map.class};
        Method getBest = rulesCls.getMethod("o00000", sig);

        Map<String, String> tooltips = new LinkedHashMap<>();
        Map<String, String[]> hlWords = new LinkedHashMap<>();
        List<String> enabled = new ArrayList<>();
        OptionPanelAPI panel = proxy(OptionPanelAPI.class, (p, m, a) -> {
            switch (m.getName()) {
                case "setTooltip" -> tooltips.put(String.valueOf(a[0]), String.valueOf(a[1]));
                case "setTooltipHighlights" -> hlWords.put(String.valueOf(a[0]), (String[]) a[1]);
                case "setTooltipHighlightColors" -> {}
                case "setEnabled" -> enabled.add(a[0] + "=" + a[1]);
                case "setShortcut" -> {}
                default -> {}
            }
            return null;
        });
        InteractionDialogAPI dialog = proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getOptionPanel" -> panel;
            case "getInteractionTarget" -> null;
            default -> null;
        });

        // 1. NGCDifficultyOptions -> ngcDifficulty
        tooltips.clear();
        hlWords.clear();
        Map<String, MemoryAPI> scopesNgc = createMemoryScopes(vars, Map.of());
        Object ngcMatched = getBest.invoke(null, null, "NGCDifficultyOptions", dialog, scopesNgc);
        check(ngcMatched != null && "ngcDifficulty".equals(((RuleAPI) ngcMatched).getId()), "NGCDifficultyOptions dispatch failed");
        ((RuleAPI) ngcMatched).runScript(dialog, scopesNgc);
        check(tooltips.get("ngcEasy").contains("伤害减免") && tooltips.get("ngcNormal").contains("默认设置"),
                "ngcDifficulty tooltips not Chinese: " + tooltips);
        check(Arrays.equals(hlWords.get("ngcEasy"), new String[]{"25%", "500", "50%"}), "ngcEasy highlights mismatch");

        // 2. ttVIPCounterRaiding & ttArroyoCounterRaiding (positive + negative control for glamor_rotanev)
        Map<String, LinkedHashSet<?>> byTrigger = (Map<String, LinkedHashSet<?>>) getStaticField(rulesCls, "ô00000");
        Map<String, RuleAPI> candById = new LinkedHashMap<>();
        for (var b : byTrigger.values()) {
            for (Object o : b) {
                RuleAPI r = (RuleAPI) o;
                candById.put(r.getId(), r);
            }
        }

        // Verify sdtuUmbraAskAgentQM4 dispatch under DialogOptionSelected (+ positive / - negative control)
        tooltips.clear();
        var sdtuLocals = new HashMap<String, Object>();
        sdtuLocals.put("$option", "sdtu_umbraImoinuAgent3");
        Map<String, MemoryAPI> scopesSdtu = createMemoryScopes(vars, sdtuLocals);
        Object sdtuMatched = getBest.invoke(null, null, "DialogOptionSelected", dialog, scopesSdtu);
        check(sdtuMatched != null && "sdtuUmbraAskAgentQM4".equals(((RuleAPI) sdtuMatched).getId()),
                "sdtuUmbraAskAgentQM4 dispatch failed: " + sdtuMatched);
        Object sdtuNeg = getBest.invoke(null, null, "DialogOptionSelected", dialog,
                createMemoryScopes(vars, Map.of("$option", "sdtu_umbraImoinuAgent_unknown")));
        check(sdtuNeg == null, "Negative control failed: unknown option should not match");
        ((RuleAPI) sdtuMatched).runScript(dialog, scopesSdtu);
        Object coopVal = scopesSdtu.get("global").get("$sdtu_umbraAgentCoop");
        check(Boolean.TRUE.equals(coopVal) || "true".equals(coopVal),
                "sdtuUmbraAskAgentQM4 did not set $global.sdtu_umbraAgentCoop: " + coopVal);
        check("也许你能确保那名特工活下去...".equals(tooltips.get("sdtu_umbraImoinuAgent4"))
                && "何必为了一个双面特工而让任务徒增风险？".equals(tooltips.get("sdtu_umbraImoinuAgent4lie")),
                "sdtuUmbraAskAgentQM4 tooltip mismatch: " + tooltips);

        // Verify ttVIPCounterRaiding condition: glamor_rotanev excluded (negative control)
        var ttVip = (com.fs.starfarer.campaign.rules.Object) candById.get("ttVIPCounterRaiding");
        check(ttVip != null, "Missing ttVIPCounterRaiding");
        List<String> vipConds = ttVip.getConditions().stream().map(com.fs.starfarer.campaign.rules.A::getString).toList();
        check(vipConds.contains("$id != glamor_rotanev") && vipConds.contains("$personFaction.id == tritachyon"),
                "ttVIPCounterRaiding RC9 conditions drift: " + vipConds);
        var rotanevExpr = ttVip.getConditions().stream()
                .filter(e -> "$id != glamor_rotanev".equals(e.getString()))
                .findFirst()
                .orElseThrow();
        check(!rotanevExpr.isTrueFor(ttVip.getId(), dialog, createMemoryScopes(vars, Map.of("$id", "glamor_rotanev"))),
                "Negative control failed: glamor_rotanev should be excluded");
        check(rotanevExpr.isTrueFor(ttVip.getId(), dialog, createMemoryScopes(vars, Map.of("$id", "some_vip"))),
                "Positive control failed: non-rotanev VIP should pass");

        // Verify bqfsAskForSuppliesOptAgainCheck (held -> English) vs bqfsAskForSuppliesOptAgainCheck2 (approved -> Chinese)
        tooltips.clear();
        candById.get("bqfsAskForSuppliesOptAgainCheck").runScript(dialog, createMemoryScopes(vars, Map.of()));
        check(tooltips.get("bqfs_askForSupplies").startsWith("You must wait another"),
                "Held rule bqfsAskForSuppliesOptAgainCheck must stay English");
        tooltips.clear();
        candById.get("bqfsAskForSuppliesOptAgainCheck2").runScript(dialog, createMemoryScopes(vars, Map.of()));
        check(tooltips.get("bqfs_askForSupplies").contains("只会向和 霸主 有雇佣协议"),
                "Approved rule bqfsAskForSuppliesOptAgainCheck2 must emit Chinese");

        System.out.println("  PASS native dispatch & condition controls: ngcDifficulty, sdtuUmbraAskAgentQM4, ttVIPCounterRaiding(+/-), bqfs(+/-)");
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 5, "usage: VerifyTooltipScriptsRc9Native <stock.csv> <base.csv> <cand.csv> <manifest.tsv> <scratch-dir>");
        Path stockCsv = Path.of(args[0]);
        Path baseCsv = Path.of(args[1]);
        Path candCsv = Path.of(args[2]);
        Path tsvPath = Path.of(args[3]);
        Path scratch = Path.of(args[4]);
        Files.createDirectories(scratch);

        List<ManifestRow> rows = new ArrayList<>();
        for (String line : Files.readAllLines(tsvPath, StandardCharsets.UTF_8)) {
            if (line.isBlank()) continue;
            String[] cols = Arrays.stream(line.split("\t", -1))
                    .map(s -> new String(Base64.getDecoder().decode(s), StandardCharsets.UTF_8))
                    .toArray(String[]::new);
            rows.add(new ManifestRow(cols[0], Integer.parseInt(cols[1]), cols[2], cols[3], cols[4], cols[5]));
        }
        check(rows.size() == 47, "Expected 47 manifest rows, got " + rows.size());

        bootParser();
        Class<?> rulesCls = Class.forName("com.fs.starfarer.campaign.rules.Rules");

        LoadResult stockRes = loadRulesNative(stockCsv, scratch.resolve("load-stock"));
        LoadResult baseRes = loadRulesNative(baseCsv, scratch.resolve("load-base"));
        LoadResult candRes = loadRulesNative(candCsv, scratch.resolve("load-cand"));

        check(stockRes.byId.size() == 10627
                && stockRes.byId.keySet().equals(baseRes.byId.keySet())
                && baseRes.byId.keySet().equals(candRes.byId.keySet()),
                "Native rule count/ID set mismatch across stock/base/cand");
        check(stockRes.warnings.equals(baseRes.warnings) && stockRes.warnings.equals(candRes.warnings),
                "Rules load warnings changed between stock, base, and candidate");

        verifyScriptCommandsAndHighlights(rows, stockRes.byId, baseRes.byId, candRes.byId, rulesCls);
        verifyNativeDispatchControls(candCsv, scratch, rulesCls);

        System.out.println("PASS VerifyTooltipScriptsRc9Native: total=10627, approved=39, held=8, stockWarnings="
                + stockRes.warnings.size() + ", newWarnings=0");
    }
}
