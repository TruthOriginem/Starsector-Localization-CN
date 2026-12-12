import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.impl.campaign.rulecmd.BaseCommandPlugin;
import com.fs.starfarer.api.impl.campaign.rulecmd.Highlight;
import com.fs.starfarer.api.impl.campaign.rulecmd.SetTextHighlights;
import com.fs.starfarer.api.util.Misc.Token;
import java.awt.Color;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Base64;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Native RC9 highlight command dispatch, AST parity, and oO0o span probe. */
public final class VerifyPairedHighlightNative {
    private static final Pattern VAR_PATTERN =
            Pattern.compile("\\$[A-Za-z0-9_]+(?:\\.[A-Za-z0-9_]+)*");

    private static final Set<String> ALLOW_STOCK_ZERO_CN_POSITIVE =
            Set.of("PLLeaveThreatsD");

    private record SpanResult(List<String> argValues, List<String> matchedSpans) {}

    private static String decodeB64(String b64) {
        return new String(Base64.getDecoder().decode(b64), StandardCharsets.UTF_8);
    }

    private static Map<String, String> buildTokenMap(List<String> sources) {
        Set<String> vars = new LinkedHashSet<>();
        for (String src : sources) {
            Matcher m = VAR_PATTERN.matcher(src);
            while (m.find()) {
                vars.add(m.group());
            }
        }
        Map<String, String> map = new LinkedHashMap<>();
        int idx = 0;
        for (String var : vars) {
            map.put(var, String.format("TOK%02dVAL", idx++));
        }
        return map;
    }

    private static String substituteVars(String input, Map<String, String> tokenMap) {
        if (tokenMap.isEmpty()) return input;
        List<String> keys = new ArrayList<>(tokenMap.keySet());
        keys.sort(Comparator.comparingInt(String::length).reversed());
        String out = input;
        for (String key : keys) {
            out = out.replace(key, tokenMap.get(key));
        }
        return out;
    }

    private static boolean isHighlightLine(String line) {
        String trimmed = line.trim();
        return trimmed.startsWith("Highlight ")
                || trimmed.startsWith("Highlight\t")
                || trimmed.startsWith("SetTextHighlights ")
                || trimmed.startsWith("SetTextHighlights\t");
    }

    private static List<String> highlightLines(String script) {
        List<String> out = new ArrayList<>();
        for (String line : script.split("\\R", -1)) {
            if (isHighlightLine(line)) {
                out.add(line.trim());
            }
        }
        return out;
    }

    @SuppressWarnings("unchecked")
    private static void verifyScriptAstParity(
            String ruleId,
            String stockScript,
            String candScript,
            Class<?> exprClass)
            throws ReflectiveOperationException {
        if (stockScript.equals(candScript)) return;
        String[] sLines = stockScript.split("\\R", -1);
        String[] cLines = candScript.split("\\R", -1);
        VerifyAddTextSmall.check(
                sLines.length == cLines.length, ruleId + ": script line count changed");
        var ctor = exprClass.getConstructor(String.class);
        var getCmd = exprClass.getMethod("getCommandClass");
        var getParams = exprClass.getMethod("getCommandParams");

        for (int i = 0; i < sLines.length; i++) {
            if (sLines[i].equals(cLines[i])) continue;
            VerifyAddTextSmall.check(
                    isHighlightLine(sLines[i]) && isHighlightLine(cLines[i]),
                    ruleId + ": non-highlight script line changed");
            Object oldExpr = ctor.newInstance(sLines[i].trim());
            Object newExpr = ctor.newInstance(cLines[i].trim());
            VerifyAddTextSmall.check(
                    getCmd.invoke(oldExpr).equals(getCmd.invoke(newExpr)),
                    ruleId + ": command class mismatch");
            List<Token> oldParams = (List<Token>) getParams.invoke(oldExpr);
            List<Token> newParams = (List<Token>) getParams.invoke(newExpr);
            VerifyAddTextSmall.check(
                    oldParams.size() == newParams.size() && !oldParams.isEmpty(),
                    ruleId + ": highlight token count mismatch");
            for (int j = 0; j < oldParams.size(); j++) {
                VerifyAddTextSmall.check(
                        oldParams.get(j).type == newParams.get(j).type,
                        ruleId + ": token type mismatch at " + j);
            }
        }
    }

    @SuppressWarnings("unchecked")
    private static SpanResult dispatchAndRender(
            String ruleId,
            String rawText,
            String script,
            Map<String, String> tokenMap,
            Class<?> exprClass,
            Class<?> rendererCls,
            Method matchMethod,
            Field textField,
            Field maskField)
            throws ReflectiveOperationException {
        List<String> captured = new ArrayList<>();
        TextPanelAPI panel =
                VerifyAddTextSmall.proxy(
                        TextPanelAPI.class,
                        (p, m, a) -> {
                            if (m.getName().equals("highlightInLastPara")) {
                                String[] arr = (String[]) a[0];
                                for (String s : arr) captured.add(s);
                            } else {
                                throw new AssertionError("Unexpected TextPanelAPI call: " + m);
                            }
                            return null;
                        });
        RulesAPI rulesApi =
                VerifyAddTextSmall.proxy(
                        RulesAPI.class,
                        (p, m, a) -> {
                            if (m.getName().equals("performTokenReplacement")) {
                                return substituteVars((String) a[1], tokenMap);
                            }
                            throw new AssertionError("Unexpected RulesAPI call: " + m);
                        });
        MemoryAPI memoryApi =
                VerifyAddTextSmall.proxy(
                        MemoryAPI.class,
                        (p, m, a) -> {
                            String name = m.getName();
                            if (a != null && a.length == 1) {
                                String k = String.valueOf(a[0]);
                                String resolved = tokenMap.get(k);
                                if (resolved == null) {
                                    resolved = tokenMap.get("$" + k);
                                }
                                if (name.equals("contains")) {
                                    return resolved != null;
                                }
                                if (name.equals("getString") || name.equals("get")) {
                                    return resolved;
                                }
                            }
                            return null;
                        });
        SectorAPI sector =
                VerifyAddTextSmall.proxy(
                        SectorAPI.class,
                        (p, m, a) -> {
                            if (m.getName().equals("getRules")) return rulesApi;
                            throw new AssertionError("Unexpected SectorAPI call: " + m);
                        });
        Global.setSector(sector);
        Global.setSettings(
                VerifyAddTextSmall.proxy(
                        SettingsAPI.class,
                        (p, m, a) ->
                                switch (m.getName()) {
                                    case "getBoolean" -> false;
                                    case "getFloat" -> 1f;
                                    case "getInt" -> 1;
                                    case "getColor" -> new Color(a[0].hashCode());
                                    default -> throw new AssertionError(
                                            "Unexpected SettingsAPI call: " + m);
                                }));
        InteractionDialogAPI dialog =
                VerifyAddTextSmall.proxy(
                        InteractionDialogAPI.class,
                        (p, m, a) ->
                                switch (m.getName()) {
                                    case "getTextPanel" -> panel;
                                    case "getInteractionTarget" -> (SectorEntityToken) null;
                                    default -> throw new AssertionError(
                                            "Unexpected InteractionDialogAPI call: " + m);
                                });

        var ctor = exprClass.getConstructor(String.class);
        var getCmd = exprClass.getMethod("getCommandClass");
        var getParams = exprClass.getMethod("getCommandParams");
        Map<String, MemoryAPI> memMap = new HashMap<>();
        memMap.put("local", memoryApi);
        memMap.put("global", memoryApi);
        memMap.put("player", memoryApi);
        BaseCommandPlugin highlightPlugin = new Highlight();
        BaseCommandPlugin setHighlightsPlugin = new SetTextHighlights();

        for (String line : highlightLines(script)) {
            Object expr = ctor.newInstance(line);
            String cmdClass = (String) getCmd.invoke(expr);
            List<Token> params = (List<Token>) getParams.invoke(expr);
            BaseCommandPlugin plugin;
            if (cmdClass.equals(Highlight.class.getName())) {
                plugin = highlightPlugin;
            } else if (cmdClass.equals(SetTextHighlights.class.getName())) {
                plugin = setHighlightsPlugin;
            } else {
                throw new AssertionError(ruleId + ": unexpected cmd " + cmdClass);
            }
            VerifyAddTextSmall.check(
                    plugin.execute(ruleId, dialog, params, memMap),
                    ruleId + ": highlight plugin returned false");
        }

        String renderedText = substituteVars(rawText, tokenMap);
        Object renderer = rendererCls.getConstructor().newInstance();
        textField.set(renderer, renderedText);
        String[] wordArr = captured.toArray(String[]::new);
        matchMethod.invoke(renderer, (Object) wordArr);
        boolean[] mask = (boolean[]) maskField.get(renderer);
        List<String> spans = new ArrayList<>();
        for (int i = 0; i < renderedText.length(); ) {
            if (!mask[i]) {
                i++;
                continue;
            }
            int j = i + 1;
            while (j < renderedText.length() && mask[j]) j++;
            spans.add(renderedText.substring(i, j));
            i = j;
        }
        return new SpanResult(captured, spans);
    }

    public static void main(String[] args) throws Exception {
        VerifyAddTextSmall.check(
                args.length == 1, "usage: VerifyPairedHighlightNative <paired-highlight.b64.tsv>");
        VerifyAddTextSmall.bootParser();

        Class<?> exprClass = Class.forName("com.fs.starfarer.campaign.rules.A");
        Class<?> rendererCls =
                Class.forName("com.fs.starfarer.ui.oO0o").getMethod("getRenderer").getReturnType();
        Method matchMethod = rendererCls.getMethod("o00000", String[].class);
        Field textField = rendererCls.getDeclaredField("õo0000");
        textField.setAccessible(true);
        Field maskField = rendererCls.getDeclaredField("if.new");
        maskField.setAccessible(true);

        int approvedChecked = 0;
        int heldControls = 0;
        int negativeControls = 0;

        for (String row : Files.readAllLines(Path.of(args[0]), StandardCharsets.UTF_8)) {
            if (row.isBlank()) continue;
            String[] cols = row.split("\t", -1);
            VerifyAddTextSmall.check(cols.length == 8, "Invalid TSV row");
            String status = decodeB64(cols[0]);
            String ruleId = decodeB64(cols[1]);
            String stockText = decodeB64(cols[2]);
            String stockScript = decodeB64(cols[3]);
            String baseText = decodeB64(cols[4]);
            String baseScript = decodeB64(cols[5]);
            String candText = decodeB64(cols[6]);
            String candScript = decodeB64(cols[7]);

            Map<String, String> tokenMap =
                    buildTokenMap(
                            List.of(
                                    stockText,
                                    stockScript,
                                    baseText,
                                    baseScript,
                                    candText,
                                    candScript));

            SpanResult stockRes =
                    dispatchAndRender(
                            ruleId,
                            stockText,
                            stockScript,
                            tokenMap,
                            exprClass,
                            rendererCls,
                            matchMethod,
                            textField,
                            maskField);
            SpanResult candRes =
                    dispatchAndRender(
                            ruleId,
                            candText,
                            candScript,
                            tokenMap,
                            exprClass,
                            rendererCls,
                            matchMethod,
                            textField,
                            maskField);

            if (status.equals("APPROVED")) {
                verifyScriptAstParity(ruleId, baseScript, candScript, exprClass);
                if (ALLOW_STOCK_ZERO_CN_POSITIVE.contains(ruleId)) {
                    VerifyAddTextSmall.check(
                            stockRes.matchedSpans().isEmpty()
                                    && candRes.matchedSpans().size()
                                            == candRes.argValues().size()
                                    && !candRes.matchedSpans().isEmpty(),
                            ruleId + ": expected CN fix over stock 0-hit");
                } else if (baseScript.equals(candScript)) {
                    VerifyAddTextSmall.check(
                            stockRes.matchedSpans().equals(candRes.matchedSpans()),
                            ruleId
                                    + ": CN oO0o spans "
                                    + candRes.matchedSpans()
                                    + " != stock "
                                    + stockRes.matchedSpans());
                } else {
                    VerifyAddTextSmall.check(
                            stockRes.matchedSpans().size() == candRes.matchedSpans().size()
                                    && !candRes.matchedSpans().isEmpty(),
                            ruleId
                                    + ": translated highlight span count mismatch "
                                    + stockRes.matchedSpans()
                                    + " vs "
                                    + candRes.matchedSpans());
                }
                approvedChecked++;
            } else if (status.equals("HELD_CONTROL")) {
                VerifyAddTextSmall.check(
                        baseText.equals(candText) && baseScript.equals(candScript),
                        ruleId + ": held control should remain untouched vs baseline");
                heldControls++;
            } else if (status.equals("HELD_NEGATIVE")) {
                VerifyAddTextSmall.check(
                        candRes.matchedSpans().isEmpty(),
                        ruleId
                                + ": negative control unexpectedly matched in oO0o: "
                                + candRes.matchedSpans());
                negativeControls++;
            } else {
                throw new AssertionError("Unknown status: " + status);
            }
            System.out.println(
                    status
                            + "\t"
                            + ruleId
                            + "\tstock="
                            + String.join("|", stockRes.matchedSpans())
                            + "\tcand="
                            + String.join("|", candRes.matchedSpans()));
        }

        VerifyAddTextSmall.check(approvedChecked == 12, "expected 12 approved rules");
        VerifyAddTextSmall.check(
                heldControls == 4 && negativeControls == 4,
                "expected 4 held and 4 negative controls");
        System.out.println(
                "Verified RC9 native Highlight AST + dispatch + oO0o render: approved="
                        + approvedChecked
                        + ", held_controls="
                        + heldControls
                        + ", negative_controls="
                        + negativeControls);
    }
}
