import com.fs.starfarer.api.GameState;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.rules.ExpressionAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.util.Misc;
import com.fs.util.C;
import java.awt.Color;
import java.io.InputStream;
import java.lang.reflect.Field;
import java.lang.reflect.Proxy;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;
import org.codehaus.janino.JavaSourceClassLoader;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Isolated RC9 native loader & parser verification for data/campaign/rules/askoniaCrisis2.csv
 * and its exported stage:0 ParaTranz JSON draft.
 */
public final class VerifyAskoniaNative {
    private static final String RULES_MAIN = "data/campaign/rules.csv";
    private static final String RULES_ASKONIA = "data/campaign/rules/askoniaCrisis2.csv";

    private static void check(boolean ok, String reason) {
        if (!ok) throw new AssertionError(reason);
    }

    private static void bootParser() throws Exception {
        Global.setSettings((SettingsAPI) Proxy.newProxyInstance(
                SettingsAPI.class.getClassLoader(),
                new Class<?>[]{SettingsAPI.class},
                (p, m, a) -> switch (m.getName()) {
                    case "getCurrentState" -> GameState.CAMPAIGN;
                    case "isDevMode", "isInGame", "getBoolean" -> false;
                    case "getFloat" -> 1f;
                    case "getInt", "getCodeFor" -> 1;
                    case "getBonusXP" -> 0f;
                    case "getColor", "getHighlightColor", "getNegativeHighlightColor", "getPositiveHighlightColor" -> new Color(0x112233);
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
        loader.set(null, new JavaSourceClassLoader(VerifyAskoniaNative.class.getClassLoader()));
    }

    private static Map<String, JSONObject> parseCsvNative(Path path) throws Exception {
        var loading = Class.forName("com.fs.starfarer.loading.LoadingUtils");
        var normalize = Class.forName("com.fs.starfarer.loading.SpecStore")
                .getMethod("Ó00000", String.class);
        var csv = Class.forName("com.fs.starfarer.loading.G").getMethod("super", String.class);
        String joined = new String(Files.readAllBytes(path), StandardCharsets.UTF_8).replace("\r", "");
        if (joined.startsWith("\ufeff")) joined = joined.substring(1);
        String expected = (String) normalize.invoke(null, joined);
        var read = loading.getMethod("o00000", InputStream.class);
        String nativeText = (String) normalize.invoke(null, read.invoke(null, Files.newInputStream(path)));
        check(nativeText.equals(expected), "UTF-8 read boundary disagrees with contiguous decoding: " + path);
        JSONArray rows = (JSONArray) csv.invoke(null, nativeText);
        Map<String, JSONObject> indexed = new LinkedHashMap<>();
        for (int i = 0; i < rows.length(); i++) {
            JSONObject row = rows.getJSONObject(i);
            String id = row.optString("id");
            if (!id.isEmpty() && !id.startsWith("#")) {
                check(indexed.put(id, row) == null, "Duplicate rule id in CSV: " + id);
            }
        }
        return indexed;
    }

    @SuppressWarnings("unchecked")
    private static Map<String, RuleAPI> loadRulesBucket(
            Path coreRoot, String relPath, boolean clearFirst) throws Exception {
        var pathsCls = Class.forName("com.fs.util.C");
        Object pathResolver = pathsCls.getMethod("Object").invoke(null);
        pathsCls.getMethod("o00000", String.class, boolean.class, Object.class)
                .invoke(pathResolver, coreRoot.toString(), false, null);

        var rulesCls = Class.forName("com.fs.starfarer.campaign.rules.Rules");
        org.apache.log4j.Logger.getLogger(rulesCls).setLevel(org.apache.log4j.Level.ERROR);
        Field f = rulesCls.getDeclaredField("ô00000");
        f.setAccessible(true);
        Map<String, LinkedHashSet<?>> byTrigger = (Map<String, LinkedHashSet<?>>) f.get(null);
        if (clearFirst) {
            byTrigger.clear();
        }
        rulesCls.getMethod("o00000", String.class, Class.forName("com.fs.starfarer.loading.ResourceLoaderState"))
                .invoke(null, relPath, null);

        Map<String, RuleAPI> byId = new LinkedHashMap<>();
        for (var bucket : byTrigger.values()) {
            for (Object obj : bucket) {
                RuleAPI r = (RuleAPI) obj;
                check(byId.put(r.getId(), r) == null, "Duplicate rule id in Rules: " + r.getId());
            }
        }
        return byId;
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 4,
                "usage: VerifyAskoniaNative <rc9-core> <exported-json> <roundtrip-csv> <expected-export-count>");
        Path coreRoot = Path.of(args[0]);
        Path exportedJson = Path.of(args[1]);
        Path roundtripCsv = Path.of(args[2]);
        int expectedExportCount = Integer.parseInt(args[3]);

        bootParser();

        // 1. Verify settings.json loads both rules.csv and askoniaCrisis2.csv via native LoadingUtils
        var pathsCls = Class.forName("com.fs.util.C");
        Object pathResolver = pathsCls.getMethod("Object").invoke(null);
        pathsCls.getMethod("o00000", String.class, boolean.class, Object.class)
                .invoke(pathResolver, coreRoot.toString(), false, null);
        var loadingCls = Class.forName("com.fs.starfarer.loading.LoadingUtils");
        JSONObject settingsJson = (JSONObject) loadingCls
                .getMethod("o00000", String.class, InputStream.class)
                .invoke(null, "data/config/settings.json",
                        Files.newInputStream(coreRoot.resolve("data/config/settings.json")));
        JSONArray rulesCfg = settingsJson.getJSONArray("rules");
        List<String> loadedRulePaths = new ArrayList<>();
        for (int i = 0; i < rulesCfg.length(); i++) {
            loadedRulePaths.add(rulesCfg.getString(i));
        }
        check(loadedRulePaths.equals(List.of(RULES_MAIN, RULES_ASKONIA)),
                "Unexpected settings.json rules array: " + loadedRulePaths);

        // 2. Parse CSVs via native LoadingUtils + G.super
        Map<String, JSONObject> mainCsv = parseCsvNative(coreRoot.resolve(RULES_MAIN));
        Map<String, JSONObject> askCsv = parseCsvNative(coreRoot.resolve(RULES_ASKONIA));
        check(mainCsv.size() == 10627, "Expected 10627 rules.csv IDs, got " + mainCsv.size());
        check(askCsv.size() == 5514, "Expected 5514 askoniaCrisis2.csv IDs, got " + askCsv.size());

        // 3. Load combined Rules (rules.csv + askoniaCrisis2.csv) and standalone askoniaCrisis2.csv
        Map<String, RuleAPI> combined = loadRulesBucket(coreRoot, RULES_MAIN, true);
        combined = loadRulesBucket(coreRoot, RULES_ASKONIA, false);
        check(combined.size() == 16141, "Expected 16141 combined rules, got " + combined.size());

        Map<String, RuleAPI> askRules = loadRulesBucket(coreRoot, RULES_ASKONIA, true);
        check(askRules.size() == 5514, "Expected 5514 askonia Rules, got " + askRules.size());

        // 4. Verify case-colliding pair SD7SstartHackHubPLNo vs SD7SstartHackHubPLno
        check(askRules.containsKey("SD7SstartHackHubPLNo") && askRules.containsKey("SD7SstartHackHubPLno"),
                "Case-colliding pair missing in native Rules");
        check(!askRules.get("SD7SstartHackHubPLNo").getTrigger().equals(askRules.get("SD7SstartHackHubPLno").getTrigger()),
                "Case-colliding pair collapsed");

        // 5. Verify special script & text parsing
        var exprCls = Class.forName("com.fs.starfarer.campaign.rules.A");
        var getCmd = exprCls.getMethod("getCommandClass");
        var getParams = exprCls.getMethod("getCommandParams");

        for (String rid : List.of("SD7ScaTalkAskLeo", "SD7ScaTalkAskLeo2")) {
            boolean foundAddText = false;
            for (ExpressionAPI expr : askRules.get(rid).getScriptCopy()) {
                if ("com.fs.starfarer.api.impl.campaign.rulecmd.AddText".equals(getCmd.invoke(expr))) {
                    foundAddText = true;
                }
            }
            check(foundAddText, rid + ": AddText\"...\" did not parse as AddText");
        }
        for (String rid : List.of("SD7SqarasVisitAgentComms2", "SD7SqarasVisitAgentComms3")) {
            int smallCount = 0;
            for (ExpressionAPI expr : askRules.get(rid).getScriptCopy()) {
                if ("com.fs.starfarer.api.impl.campaign.rulecmd.AddTextSmall".equals(getCmd.invoke(expr))) {
                    smallCount++;
                }
            }
            check(smallCount == 5, rid + ": expected 5 AddTextSmall expressions, got " + smallCount);
        }
        check(askRules.get("greetingDiktatReformerWeaker").getText().size() == 3,
                "Expected 3 OR alternatives in greetingDiktatReformerWeaker");
        check(askRules.get("PostSDRhectorTantrumOut1-1").getOptions().size() == 3,
                "Expected 3 hyphenated options in PostSDRhectorTantrumOut1-1");

        // Verify non-standard display commands resolve to expected command classes
        Map<String, String> expectedCmds = Map.of(
                "SD7SaskQarasBarStart", "com.fs.starfarer.api.impl.campaign.rulecmd.salvage.AddBarEvent",
                "SD7SqarasAskPermKantaLie", "com.fs.starfarer.api.impl.campaign.rulecmd.SetStoryOption",
                "SD7SelyRaidOptionA", "com.fs.starfarer.api.impl.campaign.rulecmd.salvage.AddRaidObjective",
                "IscareACAOfferDoneUprising", "com.fs.starfarer.api.impl.campaign.rulecmd.SDR_CMD"
        );
        for (var e : expectedCmds.entrySet()) {
            boolean hit = false;
            for (ExpressionAPI expr : askRules.get(e.getKey()).getScriptCopy()) {
                if (e.getValue().equals(getCmd.invoke(expr))) hit = true;
            }
            check(hit, e.getKey() + ": missing command " + e.getValue());
        }

        // Verify ^n literal \n in SetTooltip (SD7SstartHubC)
        RuleAPI hubC = askRules.get("SD7SstartHubC");
        @SuppressWarnings("unchecked")
        List<Misc.Token> hubCParams = (List<Misc.Token>) getParams.invoke(hubC.getScriptCopy().get(0));
        check(hubCParams.get(1).string.contains("\n\n"), "SetTooltip literal \\n did not decode to newline in Rules");

        // 6. Verify every entry in exported JSON against native CSV & Rules
        JSONArray exported = new JSONArray(Files.readString(exportedJson, StandardCharsets.UTF_8));
        check(exported.length() == expectedExportCount,
                "Exported JSON count mismatch: " + exported.length() + " vs " + expectedExportCount);
        Set<String> seenKeys = new HashSet<>();
        for (int i = 0; i < exported.length(); i++) {
            JSONObject item = exported.getJSONObject(i);
            String key = item.getString("key");
            check(seenKeys.add(key), "Duplicate key in JSON: " + key);
            check(item.getInt("stage") == 0, key + ": expected stage=0");
            check(item.getString("translation").isEmpty(), key + ": expected empty translation");
            check(item.getString("context").startsWith("版本：0.98.5a-RC9 "), key + ": bad context prefix");
            int hashIdx = key.indexOf('#');
            int dollarIdx = key.lastIndexOf('$');
            String rid = key.substring(hashIdx + 1, dollarIdx);
            String col = key.substring(dollarIdx + 1);
            check(askRules.containsKey(rid), key + ": rule ID missing in native Rules");
            String csvVal = askCsv.get(rid).optString(col);
            String orig = item.getString("original");
            String restored = "script".equals(col) ? orig.replace("^n", "\\n") : orig;
            check(restored.equals(csvVal), key + ": original roundtrip mismatch vs native CSV");
        }
        check(seenKeys.contains("askoniaCrisis2.csv#SD7SstartHackHubPLNo$script")
                && seenKeys.contains("askoniaCrisis2.csv#SD7SstartHackHubPLno$text"),
                "Exported JSON missing case-colliding pair");

        // 7. Verify roundtripped CSV copy parses identically in native LoadingUtils
        Map<String, JSONObject> rtCsv = parseCsvNative(roundtripCsv);
        check(rtCsv.size() == 5514, "Roundtrip CSV size mismatch: " + rtCsv.size());
        for (String id : askCsv.keySet()) {
            JSONObject origRow = askCsv.get(id);
            JSONObject rtRow = rtCsv.get(id);
            check(rtRow != null, "Missing row in roundtrip CSV: " + id);
            for (String field : List.of("trigger", "conditions", "script", "text", "options")) {
                if ("SD7SstartHubC".equals(id) && "script".equals(field)) continue;
                check(origRow.optString(field).equals(rtRow.optString(field)),
                        id + "$" + field + " changed unexpectedly in roundtrip CSV");
            }
        }
        check(rtCsv.get("SD7SstartHubC").getString("script").contains("\\n\\n"),
                "Roundtrip CSV lost literal \\n in SD7SstartHubC$script");
        check(rtCsv.get("SD7SstartHubC").getString("script").contains("你手中握着这些文件中的导火索吗？"),
                "Roundtrip CSV did not apply UTF-8 Chinese translation to SD7SstartHubC$script");

        System.out.printf(
                "PASS VerifyAskoniaNative: settings=2 files; combined=%d; askonia=%d; exported=%d; roundtrip=OK%n",
                combined.size(), askRules.size(), exported.length());
    }
}
