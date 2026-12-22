import com.fs.starfarer.api.GameState;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.rules.ExpressionAPI;
import com.fs.starfarer.api.campaign.rules.Option;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.util.Misc;
import java.awt.Color;
import java.io.InputStream;
import java.lang.reflect.Field;
import java.lang.reflect.Proxy;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.codehaus.janino.JavaSourceClassLoader;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Isolated native joint-load and readback verification for RC9 askoniaCrisis2.csv
 * Tier 2 standard navigation reuse candidates.
 */
public final class VerifyAskoniaNavNative {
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
                    case "getColor", "getHighlightColor", "getNegativeHighlightColor",
                            "getPositiveHighlightColor" -> new Color(0x112233);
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
        loader.set(null, new JavaSourceClassLoader(VerifyAskoniaNavNative.class.getClassLoader()));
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
                "usage: VerifyAskoniaNavNative <stock-core> <isolated-core> <reusable-json> <review-json>");
        Path stockCore = Path.of(args[0]);
        Path isolatedCore = Path.of(args[1]);
        Path reusableJson = Path.of(args[2]);
        Path reviewJson = Path.of(args[3]);

        bootParser();

        // 1. Verify settings.json in isolatedCore registers both rules.csv and askoniaCrisis2.csv
        var pathsCls = Class.forName("com.fs.util.C");
        Object pathResolver = pathsCls.getMethod("Object").invoke(null);
        pathsCls.getMethod("o00000", String.class, boolean.class, Object.class)
                .invoke(pathResolver, isolatedCore.toString(), false, null);
        var loadingCls = Class.forName("com.fs.starfarer.loading.LoadingUtils");
        JSONObject settingsJson = (JSONObject) loadingCls
                .getMethod("o00000", String.class, InputStream.class)
                .invoke(null, "data/config/settings.json",
                        Files.newInputStream(isolatedCore.resolve("data/config/settings.json")));
        JSONArray rulesCfg = settingsJson.getJSONArray("rules");
        List<String> loadedRulePaths = new ArrayList<>();
        for (int i = 0; i < rulesCfg.length(); i++) {
            loadedRulePaths.add(rulesCfg.getString(i));
        }
        check(loadedRulePaths.equals(List.of(RULES_MAIN, RULES_ASKONIA)),
                "Unexpected settings.json rules array: " + loadedRulePaths);

        // 2. Parse CSVs via native LoadingUtils + G.super
        Map<String, JSONObject> stockAskCsv = parseCsvNative(stockCore.resolve(RULES_ASKONIA));
        Map<String, JSONObject> isoMainCsv = parseCsvNative(isolatedCore.resolve(RULES_MAIN));
        Map<String, JSONObject> isoAskCsv = parseCsvNative(isolatedCore.resolve(RULES_ASKONIA));
        check(isoMainCsv.size() == 10627, "Expected 10627 rules.csv IDs, got " + isoMainCsv.size());
        check(stockAskCsv.size() == 5514, "Expected 5514 stock askonia IDs, got " + stockAskCsv.size());
        check(isoAskCsv.size() == 5514, "Expected 5514 isolated askonia IDs, got " + isoAskCsv.size());

        // 3. Jointly load isolated rules.csv + askoniaCrisis2.csv via native Rules
        Map<String, RuleAPI> combined = loadRulesBucket(isolatedCore, RULES_MAIN, true);
        combined = loadRulesBucket(isolatedCore, RULES_ASKONIA, false);
        check(combined.size() == 16141, "Expected 16141 combined rules, got " + combined.size());

        // 4. Load standalone stock vs isolated askonia Rules for exact per-rule readback comparison
        Map<String, RuleAPI> stockAskRules = loadRulesBucket(stockCore, RULES_ASKONIA, true);
        Map<String, RuleAPI> isoAskRules = loadRulesBucket(isolatedCore, RULES_ASKONIA, true);
        check(stockAskRules.size() == 5514 && isoAskRules.size() == 5514,
                "Standalone askonia Rules count mismatch");

        // 5. Index reusable & review checklists
        JSONArray reusableArr = new JSONArray(Files.readString(reusableJson, StandardCharsets.UTF_8));
        JSONArray reviewArr = new JSONArray(Files.readString(reviewJson, StandardCharsets.UTF_8));
        Map<String, JSONObject> reusableById = new HashMap<>();
        for (int i = 0; i < reusableArr.length(); i++) {
            JSONObject obj = reusableArr.getJSONObject(i);
            String rid = obj.getString("rule_id");
            check(reusableById.put(rid, obj) == null, "Duplicate reusable rule_id: " + rid);
        }
        Set<String> reviewIds = new HashSet<>();
        for (int i = 0; i < reviewArr.length(); i++) {
            String rid = reviewArr.getJSONObject(i).getString("rule_id");
            check(reviewIds.add(rid), "Duplicate review rule_id: " + rid);
            check(!reusableById.containsKey(rid), "Overlap between reusable and review: " + rid);
        }

        // 6. Verify every rule in isolated askoniaCrisis2.csv against stock
        int verifiedReusable = 0;
        int verifiedReview = 0;
        for (String rid : stockAskCsv.keySet()) {
            JSONObject stockRow = stockAskCsv.get(rid);
            JSONObject isoRow = isoAskCsv.get(rid);
            check(isoRow != null, "Missing row in isolated CSV: " + rid);
            for (String field : List.of("trigger", "conditions", "script", "text")) {
                check(stockRow.optString(field).equals(isoRow.optString(field)),
                        rid + "$" + field + " changed unexpectedly");
            }

            RuleAPI stockRule = stockAskRules.get(rid);
            RuleAPI isoRule = isoAskRules.get(rid);
            check(stockRule != null && isoRule != null, "Missing RuleAPI for " + rid);
            check(stockRule.getTrigger().equals(isoRule.getTrigger()), rid + ": trigger changed");
            check(stockRule.getText().equals(isoRule.getText()), rid + ": getText() changed");

            List<Option> stockOpts = stockRule.getOptions();
            List<Option> isoOpts = isoRule.getOptions();

            if (reusableById.containsKey(rid)) {
                JSONObject spec = reusableById.get(rid);
                String expectedCand = spec.getString("candidate_translation");
                String expectedOptId = spec.getString("option_id");
                String isoCsvOpt = isoRow.optString("options");
                check(isoCsvOpt.equals(expectedCand),
                        rid + ": isolated CSV options mismatch: " + isoCsvOpt + " vs " + expectedCand);
                check(stockOpts.size() == 1 && isoOpts.size() == 1,
                        rid + ": expected 1 parsed Option, got " + stockOpts.size() + "/" + isoOpts.size());
                Option sOpt = stockOpts.get(0);
                Option iOpt = isoOpts.get(0);
                check(sOpt.id.equals(expectedOptId) && iOpt.id.equals(expectedOptId),
                        rid + ": option.id mismatch: " + iOpt.id + " vs " + expectedOptId);
                check(Float.compare(sOpt.order, iOpt.order) == 0,
                        rid + ": option.order mismatch: " + iOpt.order + " vs " + sOpt.order);
                String expectedZhLabel = expectedCand.trim();
                int colon = expectedZhLabel.indexOf(':');
                String expectedText = expectedZhLabel.substring(colon + 1);
                if (!spec.getString("priority").isEmpty()) {
                    expectedText = expectedText.substring(expectedText.indexOf(':') + 1);
                }
                check(iOpt.text.equals(expectedText),
                        rid + ": option.text mismatch: " + iOpt.text + " vs " + expectedText);
                verifiedReusable++;
            } else {
                check(stockRow.optString("options").equals(isoRow.optString("options")),
                        rid + "$options changed unexpectedly");
                check(stockOpts.size() == isoOpts.size(),
                        rid + ": options size changed");
                for (int i = 0; i < stockOpts.size(); i++) {
                    Option sOpt = stockOpts.get(i);
                    Option iOpt = isoOpts.get(i);
                    check(sOpt.id.equals(iOpt.id)
                            && Float.compare(sOpt.order, iOpt.order) == 0
                            && sOpt.text.equals(iOpt.text),
                            rid + ": non-target Option[" + i + "] changed");
                }
                if (reviewIds.contains(rid)) {
                    verifiedReview++;
                }
            }
        }
        check(verifiedReusable == reusableArr.length(),
                "Reusable count mismatch: " + verifiedReusable + " vs " + reusableArr.length());
        check(verifiedReview == reviewArr.length(),
                "Review count mismatch: " + verifiedReview + " vs " + reviewArr.length());

        // 7. Verify control-character preservation, case collision pair, and ^n literal newline
        check(isoAskCsv.get("SD7SgaEndTalkHercHubBairdBsel").getString("options")
                        .equals("sd7s_gaEndTalkHercOut1:继续\n"),
                "Trailing newline control character lost on SD7SgaEndTalkHercHubBairdBsel");
        check(isoAskRules.containsKey("SD7SstartHackHubPLNo")
                        && isoAskRules.containsKey("SD7SstartHackHubPLno"),
                "Case-colliding pair missing in isolated Rules");
        var getParams = Class.forName("com.fs.starfarer.campaign.rules.A")
                .getMethod("getCommandParams");
        RuleAPI hubC = isoAskRules.get("SD7SstartHubC");
        @SuppressWarnings("unchecked")
        List<Misc.Token> hubCParams = (List<Misc.Token>) getParams.invoke(hubC.getScriptCopy().get(0));
        check(hubCParams.get(1).string.contains("\n\n"),
                "SetTooltip literal \\n did not preserve newline in isolated Rules");

        System.out.printf(
                "PASS VerifyAskoniaNavNative: settings=2 files; combined=%d; askonia=%d; reusable=%d; review=%d; readback=OK%n",
                combined.size(), isoAskRules.size(), verifiedReusable, verifiedReview);
    }
}
