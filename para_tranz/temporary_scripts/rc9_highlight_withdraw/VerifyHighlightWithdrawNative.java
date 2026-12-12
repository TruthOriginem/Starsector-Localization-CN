import com.fs.starfarer.api.GameState;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.econ.CommoditySpecAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.impl.campaign.rulecmd.BaseCommandPlugin;
import com.fs.starfarer.api.impl.campaign.rulecmd.SetTextHighlights;
import com.fs.starfarer.api.util.Misc;
import com.fs.starfarer.api.util.Misc.Token;
import com.fs.starfarer.campaign.rules.Memory;
import java.awt.Color;
import java.io.ByteArrayOutputStream;
import java.io.PrintStream;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.regex.Matcher;
import org.lwjgl.opengl.Pbuffer;
import org.lwjgl.opengl.PixelFormat;

/**
 * Isolated RC9 native verification for rc9_highlight_withdraw:
 * 1) Full Rules.o00000 load & 10,627-rule structural diff (only 3 $text cells changed).
 * 2) Real Memory + StarSystem + Misc.getWithDGS + SetTextHighlights + oO0o/C.o00000
 *    positive/negative controls and RSOM homonym edge case.
 */
public final class VerifyHighlightWithdrawNative {
    private static final String RULES_REL = "data/campaign/rules.csv";
    private static final int EXPECTED_TRIGGERS = 853;
    private static final int EXPECTED_RULES = 10627;
    private static final int EXPECTED_WARNINGS = 502;

    private static final Set<String> TARGET_RULES =
            Set.of("BFFIulmusSedge8", "cpmOfferTextBarUW2", "RSOMofferTextContact");

    private record Span(int start, int end, String text) {}

    private record DispatchOut(
            String renderedBody,
            List<String> hlArgs,
            List<Span> spans,
            List<String> showMapArgs) {}

    private record LoadResult(Map<String, RuleAPI> byId, int triggers, int warnings) {}

    private static void check(boolean ok, String msg) {
        if (!ok) throw new AssertionError(msg);
    }

    @SuppressWarnings("unchecked")
    private static void clearPaths(Class<?> pathsCls, Object pathResolver) throws Exception {
        for (Field f : pathsCls.getDeclaredFields()) {
            if (List.class.isAssignableFrom(f.getType())) {
                f.setAccessible(true);
                ((List<?>) f.get(pathResolver)).clear();
                return;
            }
        }
        throw new AssertionError("No List field on com.fs.util.C");
    }

    private static void bootSettings() throws Exception {
        VerifyAddTextSmall.bootParser();
        Global.setSettings(
                VerifyAddTextSmall.proxy(
                        SettingsAPI.class,
                        (p, m, a) ->
                                switch (m.getName()) {
                                    case "getCurrentState" -> GameState.CAMPAIGN;
                                    case "isDevMode", "isInGame", "getBoolean" -> false;
                                    case "getFloat" -> 1f;
                                    case "getInt" -> 1;
                                    case "getBonusXP" -> 0f;
                                    case "getColor" -> Color.GRAY;
                                    case "getHighlightColor" -> new Color(0x112233);
                                    case "getPositiveHighlightColor" -> new Color(0x223344);
                                    case "getNegativeHighlightColor" -> new Color(0x445566);
                                    case "getString" -> "";
                                    case "getAllBarEventSpecs" -> List.of();
                                    case "getCommoditySpec" -> VerifyAddTextSmall.proxy(
                                            CommoditySpecAPI.class,
                                            (cp, cm, ca) ->
                                                    switch (cm.getName()) {
                                                        case "getId" -> "crew";
                                                        case "getName" -> "Crew";
                                                        case "getLowerCaseName" -> "crew";
                                                        case "getIconName" -> "";
                                                        default -> null;
                                                    });
                                    default -> null;
                                }));
    }

    private static LoadResult loadFullRules(Path csvPath, Path scratchDir, String tag) throws Exception {
        Path isolated = scratchDir.resolve("rules-load-" + tag);
        Files.createDirectories(isolated.resolve(RULES_REL).getParent());
        Files.copy(csvPath, isolated.resolve(RULES_REL), StandardCopyOption.REPLACE_EXISTING);

        var pathsCls = Class.forName("com.fs.util.C");
        Object pathResolver = pathsCls.getMethod("Object").invoke(null);
        clearPaths(pathsCls, pathResolver);
        pathsCls.getMethod("\u00d500000", String.class).invoke(pathResolver, isolated.toString());

        var rulesCls = Class.forName("com.fs.starfarer.campaign.rules.Rules");
        org.apache.log4j.Logger.getLogger(rulesCls).setLevel(org.apache.log4j.Level.ERROR);
        Field mapField = rulesCls.getDeclaredField("\u00f400000");
        mapField.setAccessible(true);
        ((Map<?, ?>) mapField.get(null)).clear();

        PrintStream origOut = System.out;
        ByteArrayOutputStream baos = new ByteArrayOutputStream();
        try {
            System.setOut(new PrintStream(baos, true, StandardCharsets.UTF_8));
            rulesCls.getMethod("o00000", String.class, Class.forName("com.fs.starfarer.loading.ResourceLoaderState"))
                    .invoke(null, RULES_REL, null);
        } finally {
            System.setOut(origOut);
        }
        Map<?, ?> byTrigger = (Map<?, ?>) mapField.get(null);
        Map<String, RuleAPI> byId = new LinkedHashMap<>();
        for (Object val : byTrigger.values()) {
            if (val instanceof Iterable<?> bucket) {
                for (Object item : bucket) {
                    if (item instanceof RuleAPI r) {
                        check(byId.put(r.getId(), r) == null, tag + ": duplicate rule " + r.getId());
                    }
                }
            }
        }
        String outStr = baos.toString(StandardCharsets.UTF_8);
        Files.writeString(scratchDir.resolve("rules_warnings_" + tag + ".txt"), outStr, StandardCharsets.UTF_8);
        int warnings = 0;
        for (String ln : outStr.split("\\R")) {
            if (!ln.isBlank()) warnings++;
        }
        check(byTrigger.size() == EXPECTED_TRIGGERS, tag + ": triggers=" + byTrigger.size());
        check(byId.size() == EXPECTED_RULES, tag + ": rules=" + byId.size());
        check(warnings == EXPECTED_WARNINGS, tag + ": warnings=" + warnings);
        System.out.println("RULES_LOAD|" + tag + "|triggers=" + byTrigger.size()
                + "|rules=" + byId.size() + "|warnings=" + warnings);
        return new LoadResult(byId, byTrigger.size(), warnings);
    }

    private static String optionSignature(RuleAPI r) {
        if (r.getOptions() == null) return "";
        StringBuilder sb = new StringBuilder();
        for (var opt : r.getOptions()) {
            sb.append(opt.order).append('|').append(opt.id).append('|').append(opt.text).append('\n');
        }
        return sb.toString();
    }

    private static String scriptSignature(RuleAPI r) throws ReflectiveOperationException {
        if (r.getScriptCopy() == null) return "";
        Class<?> exprClass = Class.forName("com.fs.starfarer.campaign.rules.A");
        Method getStr = exprClass.getMethod("getString");
        StringBuilder sb = new StringBuilder();
        for (var expr : r.getScriptCopy()) {
            if (exprClass.isInstance(expr)) {
                sb.append((String) getStr.invoke(expr)).append('\n');
            } else {
                // Non-A expression (e.g. Janino-compiled script): compare implementation class prefix.
                String clsName = expr.getClass().getName();
                sb.append(clsName.replaceFirst("_\\d+$", "")).append('\n');
            }
        }
        return sb.toString();
    }

    private static void verifyLoadedRulesDiff(
            Map<String, RuleAPI> stockById,
            Map<String, RuleAPI> baseById,
            Map<String, RuleAPI> candById)
            throws ReflectiveOperationException {
        check(stockById.keySet().equals(baseById.keySet()), "stock/base rule ID mismatch");
        check(baseById.keySet().equals(candById.keySet()), "base/cand rule ID mismatch");

        List<String> textChanged = new ArrayList<>();
        for (String rid : baseById.keySet()) {
            RuleAPI s = stockById.get(rid);
            RuleAPI b = baseById.get(rid);
            RuleAPI c = candById.get(rid);
            check(Objects.equals(b.getTrigger(), c.getTrigger()), rid + ": trigger changed");
            check(scriptSignature(b).equals(scriptSignature(c)), rid + ": script changed");
            check(optionSignature(b).equals(optionSignature(c)), rid + ": options changed");
            if (TARGET_RULES.contains(rid)) {
                check(!Objects.equals(b.getText(), c.getText()), rid + ": target text was not withdrawn");
                check(Objects.equals(s.getText(), c.getText()), rid + ": candidate text != stock text");
                textChanged.add(rid);
            } else {
                check(Objects.equals(b.getText(), c.getText()), rid + ": non-target text changed");
            }
        }
        check(textChanged.size() == 3 && Set.copyOf(textChanged).equals(TARGET_RULES),
                "unexpected text diff set: " + textChanged);
        // Witness check: RSOMofferTextContact2 stayed untouched & localized.
        check(!candById.get("RSOMofferTextContact2").getText().equals(stockById.get("RSOMofferTextContact2").getText()),
                "RSOMofferTextContact2 unexpectedly reverted");
    }

    private static List<Span> runRendererMatch(
            Class<?> rendererCls, Method matchMethod, Field textField, Field maskField, String body, String[] words)
            throws Exception {
        Object renderer = rendererCls.getConstructor().newInstance();
        textField.set(renderer, body);
        matchMethod.invoke(renderer, (Object) words);
        boolean[] mask = (boolean[]) maskField.get(renderer);
        List<Span> spans = new ArrayList<>();
        for (int i = 0; i < body.length(); ) {
            if (!mask[i]) {
                i++;
                continue;
            }
            int j = i + 1;
            while (j < body.length() && mask[j]) j++;
            spans.add(new Span(i, j, body.substring(i, j)));
            i = j;
        }
        return spans;
    }

    private static String substituteWithMemory(
            String input, Map<String, MemoryAPI> memMap, Map<String, String> extraGen) {
        String out = input;
        if (!extraGen.isEmpty()) {
            List<String> keys = new ArrayList<>(extraGen.keySet());
            keys.sort(Comparator.comparingInt(String::length).reversed());
            for (String k : keys) {
                out = out.replaceAll("(?s)\\" + k, Matcher.quoteReplacement(extraGen.get(k)));
            }
        }
        return Misc.replaceTokensFromMemory(out, memMap);
    }

    @SuppressWarnings("unchecked")
    private static DispatchOut evaluateRule(
            RuleAPI rule,
            Map<String, MemoryAPI> memMap,
            Map<String, String> genTokens,
            Class<?> rendererCls,
            Method matchMethod,
            Field textField,
            Field maskField)
            throws Exception {
        String ruleId = rule.getId();
        List<String> hlArgs = new ArrayList<>();
        List<String> showMapArgs = new ArrayList<>();

        TextPanelAPI panel = VerifyAddTextSmall.proxy(TextPanelAPI.class, (p, m, a) -> {
            if ("highlightInLastPara".equals(m.getName())) {
                for (String s : (String[]) a[0]) hlArgs.add(s);
            } else if (!m.getName().startsWith("setFont")) {
                throw new AssertionError("Unexpected TextPanelAPI call: " + m);
            }
            return null;
        });
        OptionPanelAPI optionPanel = VerifyAddTextSmall.proxy(OptionPanelAPI.class, (p, m, a) -> null);
        RulesAPI rulesApi = VerifyAddTextSmall.proxy(RulesAPI.class, (p, m, a) -> {
            if ("performTokenReplacement".equals(m.getName())) {
                return substituteWithMemory((String) a[1], memMap, genTokens);
            }
            throw new AssertionError("Unexpected RulesAPI call: " + m);
        });
        Global.setSector(VerifyAddTextSmall.proxy(SectorAPI.class, (p, m, a) -> {
            if ("getRules".equals(m.getName())) return rulesApi;
            throw new AssertionError("Unexpected SectorAPI call: " + m);
        }));
        InteractionDialogAPI dialog = VerifyAddTextSmall.proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getTextPanel" -> panel;
            case "getOptionPanel" -> optionPanel;
            case "getInteractionTarget" -> (SectorEntityToken) null;
            default -> throw new AssertionError("Unexpected InteractionDialogAPI call: " + m);
        });

        Class<?> exprClass = Class.forName("com.fs.starfarer.campaign.rules.A");
        Method getStr = exprClass.getMethod("getString");
        Method getCmd = exprClass.getMethod("getCommandClass");
        Method getParams = exprClass.getMethod("getCommandParams");
        BaseCommandPlugin setHlPlugin = new SetTextHighlights();
        for (var exprObj : rule.getScriptCopy()) {
            if (!exprClass.isInstance(exprObj)) continue;
            String rawExpr = ((String) getStr.invoke(exprObj)).trim();
            if (rawExpr.startsWith("Call ")) {
                List<Token> cparams = Misc.tokenize(rawExpr);
                if (cparams.size() >= 4 && "showMap".equals(cparams.get(2).string)) {
                    showMapArgs.add(cparams.get(3).getStringWithTokenReplacement(ruleId, dialog, memMap));
                }
                continue;
            }
            Object cmdObj = getCmd.invoke(exprObj);
            if (SetTextHighlights.class.getName().equals(cmdObj)) {
                List<Token> params = (List<Token>) getParams.invoke(exprObj);
                check(setHlPlugin.execute(ruleId, dialog, params, memMap), ruleId + ": SetTextHighlights false");
            }
        }

        List<String> alts = rule.getText();
        check(alts.size() == 1, ruleId + ": expected single text alternative, got " + alts.size());
        String rendered = substituteWithMemory(alts.get(0), memMap, genTokens);
        List<Span> spans = runRendererMatch(
                rendererCls, matchMethod, textField, maskField, rendered, hlArgs.toArray(String[]::new));
        return new DispatchOut(rendered, hlArgs, spans, showMapArgs);
    }

    private static Map<String, MemoryAPI> buildMemoryMap(Memory local) {
        Map<String, MemoryAPI> mmap = new LinkedHashMap<>();
        mmap.put("local", local);
        mmap.put("global", new Memory());
        mmap.put("player", new Memory());
        return mmap;
    }

    private static List<String> spanTexts(List<Span> spans) {
        return spans.stream().map(Span::text).toList();
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 4, "usage: VerifyHighlightWithdrawNative <stockCsv> <baseCsv> <candCsv> <outDir>");
        Path stockCsv = Path.of(args[0]);
        Path baseCsv = Path.of(args[1]);
        Path candCsv = Path.of(args[2]);
        Path outDir = Path.of(args[3]);
        Files.createDirectories(outDir);

        Pbuffer pb = new Pbuffer(800, 600, new PixelFormat(), null, null);
        try {
            pb.makeCurrent();
            bootSettings();

            LoadResult stockLoad = loadFullRules(stockCsv, outDir, "stock");
            LoadResult baseLoad = loadFullRules(baseCsv, outDir, "base");
            LoadResult candLoad = loadFullRules(candCsv, outDir, "cand");
            verifyLoadedRulesDiff(stockLoad.byId(), baseLoad.byId(), candLoad.byId());

            Class<?> rendererCls = Class.forName("com.fs.starfarer.ui.oO0o").getMethod("getRenderer").getReturnType();
            Method matchMethod = rendererCls.getMethod("o00000", String[].class);
            Field textField = rendererCls.getDeclaredField("\u00f5o0000");
            textField.setAccessible(true);
            Field maskField = rendererCls.getDeclaredField("if.new");
            maskField.setAccessible(true);

            // Real StarSystem & Misc.getWithDGS values from formal Jar
            Class<?> starSysCls = Class.forName("com.fs.starfarer.campaign.StarSystem");
            Field unsafeF = Class.forName("sun.misc.Unsafe").getDeclaredField("theUnsafe");
            unsafeF.setAccessible(true);
            Object unsafe = unsafeF.get(null);
            Object aelurusSys = unsafe.getClass().getMethod("allocateInstance", Class.class).invoke(unsafe, starSysCls);
            starSysCls.getMethod("setBaseName", String.class).invoke(aelurusSys, "Aelurus");
            String realSysName = (String) starSysCls.getMethod("getName").invoke(aelurusSys);
            String realSysLower = (String) starSysCls.getMethod("getNameWithLowercaseType").invoke(aelurusSys);
            String realMonthly = Misc.getWithDGS(12500f);
            String realTotal = Misc.getWithDGS(750000f);

            List<String> tsv = new ArrayList<>();

            // 1. BFFIulmusSedge8: base negative control (0/1) vs cand positive control (1/1 CN & EN)
            Memory bffiLocal = new Memory();
            bffiLocal.set("$bffi_patherStationSystem", realSysName);
            DispatchOut bffiBase = evaluateRule(
                    baseLoad.byId().get("BFFIulmusSedge8"),
                    buildMemoryMap(bffiLocal),
                    Map.of(),
                    rendererCls,
                    matchMethod,
                    textField,
                    maskField);
            check(bffiBase.hlArgs().equals(List.of(realSysName + ".")) && bffiBase.spans().isEmpty(),
                    "BFFI base negative control expected 0/1, got " + spanTexts(bffiBase.spans()));
            tsv.add(String.join("\t", "BFFIulmusSedge8", "NEG_BASE", "0/1",
                    String.join("|", bffiBase.hlArgs()), String.join("|", spanTexts(bffiBase.spans()))));

            DispatchOut bffiCandCn = evaluateRule(
                    candLoad.byId().get("BFFIulmusSedge8"),
                    buildMemoryMap(bffiLocal),
                    Map.of(),
                    rendererCls,
                    matchMethod,
                    textField,
                    maskField);
            check(bffiCandCn.hlArgs().equals(List.of(realSysName + "."))
                            && spanTexts(bffiCandCn.spans()).equals(List.of(realSysName + ".")),
                    "BFFI cand CN positive control expected 1/1, got " + spanTexts(bffiCandCn.spans()));
            tsv.add(String.join("\t", "BFFIulmusSedge8", "POS_CAND_CN_SYS", "1/1",
                    String.join("|", bffiCandCn.hlArgs()), String.join("|", spanTexts(bffiCandCn.spans()))));

            Memory bffiEnLocal = new Memory();
            bffiEnLocal.set("$bffi_patherStationSystem", "Aelurus Star System");
            DispatchOut bffiCandEn = evaluateRule(
                    candLoad.byId().get("BFFIulmusSedge8"),
                    buildMemoryMap(bffiEnLocal),
                    Map.of(),
                    rendererCls,
                    matchMethod,
                    textField,
                    maskField);
            check(spanTexts(bffiCandEn.spans()).equals(List.of("Aelurus Star System.")),
                    "BFFI cand EN control failed: " + spanTexts(bffiCandEn.spans()));

            // Synthetic negative control on withdrawn text (Chinese period breaks suffix match)
            List<Span> bffiBadArgs = runRendererMatch(
                    rendererCls, matchMethod, textField, maskField, bffiCandCn.renderedBody(),
                    new String[] {realSysName + "\u3002"});
            check(bffiBadArgs.isEmpty(), "BFFI synthetic negative control failed to reject");

            // 2. cpmOfferTextBarUW2: base negative control (4/5) vs cand positive control (5/5)
            Memory cpmLocal = new Memory();
            cpmLocal.set("$cpm_needed", Integer.valueOf(200));
            cpmLocal.set("$cpm_commodityName", "\u8865\u7ed9");
            cpmLocal.set("$cpm_missionCycles", Integer.valueOf(3));
            cpmLocal.set("$cpm_monthlyPayment", realMonthly);
            cpmLocal.set("$cpm_contractCycles", Integer.valueOf(5));
            cpmLocal.set("$cpm_totalPayment", realTotal);
            Map<String, String> cpmGen = Map.of("$HeOrShe", "\u4ed6", "$hisOrHer", "\u4ed6", "$playerName", "\u8230\u957f");

            DispatchOut cpmBase = evaluateRule(
                    baseLoad.byId().get("cpmOfferTextBarUW2"),
                    buildMemoryMap(cpmLocal),
                    cpmGen,
                    rendererCls,
                    matchMethod,
                    textField,
                    maskField);
            check(cpmBase.hlArgs().equals(List.of("200", "3", realMonthly, "5", realTotal))
                            && spanTexts(cpmBase.spans()).equals(List.of("200", "3", realMonthly, realTotal)),
                    "CPM base negative control expected 4/5 missing 5, got " + spanTexts(cpmBase.spans()));
            tsv.add(String.join("\t", "cpmOfferTextBarUW2", "NEG_BASE", "4/5",
                    String.join("|", cpmBase.hlArgs()), String.join("|", spanTexts(cpmBase.spans()))));

            DispatchOut cpmCand = evaluateRule(
                    candLoad.byId().get("cpmOfferTextBarUW2"),
                    buildMemoryMap(cpmLocal),
                    cpmGen,
                    rendererCls,
                    matchMethod,
                    textField,
                    maskField);
            check(spanTexts(cpmCand.spans()).equals(List.of("200", "3", realMonthly, "5", realTotal)),
                    "CPM cand positive control expected 5/5, got " + spanTexts(cpmCand.spans()));
            check(optionSignature(candLoad.byId().get("cpmOfferTextBarUW2")).contains("contact_acceptBar|\u63a5\u53d7"),
                    "CPM sibling localized options drifted");
            tsv.add(String.join("\t", "cpmOfferTextBarUW2", "POS_CAND", "5/5",
                    String.join("|", cpmCand.hlArgs()), String.join("|", spanTexts(cpmCand.spans()))));

            // 3. RSOMofferTextContact: base negative controls (normal 3/4 + homonym edge 3/4 wrong span)
            //    vs cand positive controls (normal 4/4 + homonym edge 4/4 right spans + preserved showMap title)
            Memory rsomLocal = new Memory();
            rsomLocal.set("$rsom_planetName", "Aelurus II");
            rsomLocal.set("$rsom_systemName", realSysLower);
            rsomLocal.set("$rsom_dist", Integer.valueOf(12));
            rsomLocal.set("$rsom_product", "\u6bd2\u54c1");
            rsomLocal.set("$rsom_marinesReq", Integer.valueOf(24));
            Map<String, String> rsomGen = Map.of("$heOrShe", "\u5979");

            DispatchOut rsomBase = evaluateRule(
                    baseLoad.byId().get("RSOMofferTextContact"),
                    buildMemoryMap(rsomLocal),
                    rsomGen,
                    rendererCls,
                    matchMethod,
                    textField,
                    maskField);
            check(rsomBase.hlArgs().equals(List.of("Aelurus II", realSysLower, "12", "24"))
                            && spanTexts(rsomBase.spans()).equals(List.of("Aelurus II", "12", "24"))
                            && rsomBase.showMapArgs().equals(List.of("\u76ee\u6807\uff1aAelurus II")),
                    "RSOM base negative control expected 3/4, got " + spanTexts(rsomBase.spans()));
            tsv.add(String.join("\t", "RSOMofferTextContact", "NEG_BASE", "3/4",
                    String.join("|", rsomBase.hlArgs()), String.join("|", spanTexts(rsomBase.spans()))));

            DispatchOut rsomCand = evaluateRule(
                    candLoad.byId().get("RSOMofferTextContact"),
                    buildMemoryMap(rsomLocal),
                    rsomGen,
                    rendererCls,
                    matchMethod,
                    textField,
                    maskField);
            check(spanTexts(rsomCand.spans()).equals(List.of("Aelurus II", realSysLower, "12", "24"))
                            && rsomCand.showMapArgs().equals(List.of("\u76ee\u6807\uff1aAelurus II")),
                    "RSOM cand positive control expected 4/4, got " + spanTexts(rsomCand.spans()));
            check(optionSignature(candLoad.byId().get("RSOMofferTextContact")).contains("contact_decline|\u62d2\u7edd"),
                    "RSOM sibling localized options drifted");
            tsv.add(String.join("\t", "RSOMofferTextContact", "POS_CAND", "4/4",
                    String.join("|", rsomCand.hlArgs()), String.join("|", spanTexts(rsomCand.spans()))));

            // Homonym edge case: planetName == system base name ("Aelurus" in "Aelurus 星系")
            rsomLocal.set("$rsom_planetName", "Aelurus");
            DispatchOut rsomBaseEdge = evaluateRule(
                    baseLoad.byId().get("RSOMofferTextContact"),
                    buildMemoryMap(rsomLocal),
                    rsomGen,
                    rendererCls,
                    matchMethod,
                    textField,
                    maskField);
            check(spanTexts(rsomBaseEdge.spans()).equals(List.of("Aelurus", "12", "24")),
                    "RSOM base homonym edge expected 3/4, got " + spanTexts(rsomBaseEdge.spans()));
            // Confirm false early match inside system name before "中的 Aelurus 上"
            int sysIdxBase = rsomBaseEdge.renderedBody().indexOf(realSysLower);
            check(rsomBaseEdge.spans().get(0).start() == sysIdxBase,
                    "RSOM base homonym edge should falsely match inside system name");
            tsv.add(String.join("\t", "RSOMofferTextContact", "NEG_BASE_HOMONYM_EDGE", "3/4",
                    String.join("|", rsomBaseEdge.hlArgs()), String.join("|", spanTexts(rsomBaseEdge.spans()))));

            DispatchOut rsomCandEdge = evaluateRule(
                    candLoad.byId().get("RSOMofferTextContact"),
                    buildMemoryMap(rsomLocal),
                    rsomGen,
                    rendererCls,
                    matchMethod,
                    textField,
                    maskField);
            check(spanTexts(rsomCandEdge.spans()).equals(List.of("Aelurus", realSysLower, "12", "24"))
                            && rsomCandEdge.showMapArgs().equals(List.of("\u76ee\u6807\uff1aAelurus")),
                    "RSOM cand homonym edge expected 4/4, got " + spanTexts(rsomCandEdge.spans()));
            int planetIdxCand = rsomCandEdge.renderedBody().indexOf("on the planet Aelurus in the ");
            int sysIdxCand = rsomCandEdge.renderedBody().indexOf("in the " + realSysLower);
            check(planetIdxCand >= 0 && sysIdxCand > planetIdxCand
                            && rsomCandEdge.spans().get(0).start() == planetIdxCand + "on the planet ".length()
                            && rsomCandEdge.spans().get(1).start() == sysIdxCand + "in the ".length()
                            && rsomCandEdge.spans().get(0).end() < rsomCandEdge.spans().get(1).start(),
                    "RSOM cand homonym edge span order/offsets mismatch");
            tsv.add(String.join("\t", "RSOMofferTextContact", "POS_CAND_HOMONYM_EDGE", "4/4",
                    String.join("|", rsomCandEdge.hlArgs()), String.join("|", spanTexts(rsomCandEdge.spans()))));

            // Synthetic negative control on RSOM withdrawn text with swapped args
            List<Span> rsomBadOrder = runRendererMatch(
                    rendererCls, matchMethod, textField, maskField, rsomCandEdge.renderedBody(),
                    new String[] {realSysLower, "Aelurus", "12", "24"});
            check(rsomBadOrder.size() < 4, "RSOM synthetic negative control failed to reject reversed args");

            Files.write(outDir.resolve("probe-results.tsv"), tsv, StandardCharsets.UTF_8);
            System.out.println(
                    "PASS VerifyHighlightWithdrawNative: rules=" + EXPECTED_RULES
                            + " warnings=" + EXPECTED_WARNINGS
                            + " withdrawn=3 neg_ctrl=4 pos_ctrl=4 edge_homonym=FULL");
        } finally {
            pb.destroy();
        }
    }
}
