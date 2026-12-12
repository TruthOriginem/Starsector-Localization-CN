import com.fs.starfarer.api.GameState;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.rules.ExpressionAPI;
import com.fs.starfarer.api.campaign.rules.MemKeys;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.Option;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.util.Misc;
import com.fs.starfarer.campaign.CampaignEngine;
import com.fs.starfarer.campaign.rules.Memory;
import com.thoughtworks.xstream.converters.reflection.SunUnsafeReflectionProvider;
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
 * Isolated RC9 native combined-rules readback & positive/negative control probes
 * for askoniaCrisis2.csv Tier-1 exact & homologous script reuse.
 */
public final class VerifyAskoniaExactNative {
    private static final String RULES_MAIN = "data/campaign/rules.csv";
    private static final String RULES_ASKONIA = "data/campaign/rules/askoniaCrisis2.csv";

    private static void check(boolean ok, String reason) {
        if (!ok) {
            throw new AssertionError(reason);
        }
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
        loader.set(null, new JavaSourceClassLoader(VerifyAskoniaExactNative.class.getClassLoader()));
    }

    private static Map<String, JSONObject> parseCsvNative(Path path) throws Exception {
        var loading = Class.forName("com.fs.starfarer.loading.LoadingUtils");
        var normalize = Class.forName("com.fs.starfarer.loading.SpecStore")
                .getMethod("Ó00000", String.class);
        var csv = Class.forName("com.fs.starfarer.loading.G").getMethod("super", String.class);
        String joined = new String(Files.readAllBytes(path), StandardCharsets.UTF_8).replace("\r", "");
        if (joined.startsWith("\ufeff")) {
            joined = joined.substring(1);
        }
        String expected = (String) normalize.invoke(null, joined);
        var read = loading.getMethod("o00000", InputStream.class);
        String nativeText = (String) normalize.invoke(null, read.invoke(null, Files.newInputStream(path)));
        check(nativeText.equals(expected), "UTF-8 read boundary mismatch: " + path);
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
    private static Map<String, RuleAPI> loadRulesFromRoots(
            Path mainRoot, Path askoniaRoot) throws Exception {
        var pathsCls = Class.forName("com.fs.util.C");
        Object pathResolver = pathsCls.getMethod("Object").invoke(null);
        var setRoot = pathsCls.getMethod("o00000", String.class, boolean.class, Object.class);

        var rulesCls = Class.forName("com.fs.starfarer.campaign.rules.Rules");
        org.apache.log4j.Logger.getLogger(rulesCls).setLevel(org.apache.log4j.Level.ERROR);
        Field f = rulesCls.getDeclaredField("ô00000");
        f.setAccessible(true);
        Map<String, LinkedHashSet<?>> byTrigger = (Map<String, LinkedHashSet<?>>) f.get(null);
        byTrigger.clear();

        var loadMethod = rulesCls.getMethod(
                "o00000", String.class, Class.forName("com.fs.starfarer.loading.ResourceLoaderState"));

        setRoot.invoke(pathResolver, mainRoot.toString(), false, null);
        loadMethod.invoke(null, RULES_MAIN, null);
        int mainCount = 0;
        for (var bucket : byTrigger.values()) {
            mainCount += bucket.size();
        }
        check(mainCount == 10627, "Expected 10627 main rules before askonia load, got " + mainCount);

        setRoot.invoke(pathResolver, askoniaRoot.toString(), false, null);
        loadMethod.invoke(null, RULES_ASKONIA, null);

        Map<String, RuleAPI> byId = new LinkedHashMap<>();
        for (var bucket : byTrigger.values()) {
            for (Object obj : bucket) {
                RuleAPI r = (RuleAPI) obj;
                check(byId.put(r.getId(), r) == null, "Duplicate rule id in combined Rules: " + r.getId());
            }
        }
        return byId;
    }

    private static Map<String, MemoryAPI> freshMemory() {
        Map<String, MemoryAPI> memory = new HashMap<>();
        for (String k : List.of(MemKeys.LOCAL, MemKeys.PLAYER, MemKeys.GLOBAL, MemKeys.MARKET)) {
            memory.put(k, new Memory());
        }
        return memory;
    }

    private static List<String> optionSummary(RuleAPI rule) {
        List<String> out = new ArrayList<>();
        for (Option opt : rule.getOptions()) {
            out.add(opt.id + ":" + opt.text);
        }
        return out;
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 5,
                "usage: VerifyAskoniaExactNative <rc9-core> <overlay-root> <mergeable-json> <hold-json> <main-root>");
        Path coreRoot = Path.of(args[0]);
        Path overlayRoot = Path.of(args[1]);
        Path mergeableJsonPath = Path.of(args[2]);
        Path holdJsonPath = Path.of(args[3]);

        bootParser();

        // 1. Confirm settings.json registers both rules.csv and askoniaCrisis2.csv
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

        // 2. Native CSV comparison between stock askoniaCrisis2.csv and overlay askoniaCrisis2.csv
        Map<String, JSONObject> stockMainCsv = parseCsvNative(coreRoot.resolve(RULES_MAIN));
        Map<String, JSONObject> stockAskCsv = parseCsvNative(coreRoot.resolve(RULES_ASKONIA));
        Map<String, JSONObject> overlayAskCsv = parseCsvNative(overlayRoot.resolve(RULES_ASKONIA));
        check(stockMainCsv.size() == 10627, "Expected 10627 stock main CSV rows");
        check(stockAskCsv.size() == 5514, "Expected 5514 stock askonia CSV rows");
        check(overlayAskCsv.size() == 5514, "Expected 5514 overlay askonia CSV rows");

        JSONArray mergeableArr = new JSONArray(Files.readString(mergeableJsonPath, StandardCharsets.UTF_8));
        JSONArray holdArr = new JSONArray(Files.readString(holdJsonPath, StandardCharsets.UTF_8));

        Map<String, JSONObject> mergeableByKey = new LinkedHashMap<>();
        for (int i = 0; i < mergeableArr.length(); i++) {
            JSONObject item = mergeableArr.getJSONObject(i);
            mergeableByKey.put(item.getString("target_key"), item);
        }
        Map<String, JSONObject> holdByKey = new LinkedHashMap<>();
        for (int i = 0; i < holdArr.length(); i++) {
            JSONObject item = holdArr.getJSONObject(i);
            holdByKey.put(item.getString("target_key"), item);
        }

        int diffCount = 0;
        Set<String> diffKeys = new LinkedHashSet<>();
        for (String rid : stockAskCsv.keySet()) {
            JSONObject sRow = stockAskCsv.get(rid);
            JSONObject oRow = overlayAskCsv.get(rid);
            check(oRow != null, "Missing row in overlay CSV: " + rid);
            for (String col : List.of("trigger", "conditions", "script", "text", "options")) {
                String sv = sRow.optString(col);
                String ov = oRow.optString(col);
                String key = "askoniaCrisis2.csv#" + rid + "$" + col;
                if (!sv.equals(ov)) {
                    diffCount++;
                    diffKeys.add(key);
                    check(mergeableByKey.containsKey(key), "Unexpected CSV diff: " + key);
                    String expectedZh = mergeableByKey.get(key).getString("candidate_translation");
                    if ("script".equals(col)) {
                        expectedZh = expectedZh.replace("^n", "\\n");
                    }
                    check(ov.equals(expectedZh), key + ": overlay CSV mismatch vs candidate_translation");
                }
            }
        }
        check(diffCount == mergeableByKey.size() && diffKeys.equals(mergeableByKey.keySet()),
                "CSV diff mismatch: " + diffCount + " vs " + mergeableByKey.size());
        for (String hKey : holdByKey.keySet()) {
            check(!diffKeys.contains(hKey), "Hold key was modified in overlay: " + hKey);
        }

        // 3. Load stock combined Rules first to snapshot stock behavior, then load overlay combined Rules
        Map<String, RuleAPI> stockCombined = loadRulesFromRoots(coreRoot, coreRoot);
        check(stockCombined.size() == 16141, "Expected 16141 stock combined rules");

        Map<String, RuleAPI> overlayCombined = loadRulesFromRoots(Path.of(args[4]), overlayRoot);
        check(overlayCombined.size() == 16141, "Expected 16141 overlay combined rules");

        var exprCls = Class.forName("com.fs.starfarer.campaign.rules.A");
        var getCmd = exprCls.getMethod("getCommandClass");
        var getParams = exprCls.getMethod("getCommandParams");

        // 4. Verify every merged rule in native RuleAPI
        int mergedOptsVerified = 0, mergedTextsVerified = 0;
        int mergedScriptVerified = 0;
        Set<String> notices = new HashSet<>();
        for (JSONObject item : mergeableByKey.values()) {
            String rid = item.getString("rule_id");
            String field = item.getString("field");
            RuleAPI stockRule = stockCombined.get(rid);
            RuleAPI overlayRule = overlayCombined.get(rid);
            check(stockRule != null && overlayRule != null, "Missing rule in Rules: " + rid);

            if ("options".equals(field)) {
                List<Option> sOpts = stockRule.getOptions();
                List<Option> oOpts = overlayRule.getOptions();
                check(sOpts.size() == 1 && oOpts.size() == 1,
                        rid + ": expected 1 option, got " + oOpts.size());
                check(sOpts.get(0).id.equals(oOpts.get(0).id),
                        rid + ": option id changed: " + sOpts.get(0).id + " -> " + oOpts.get(0).id);
                String expectedLine = item.getString("candidate_translation").trim();
                check(Float.compare(sOpts.get(0).order, oOpts.get(0).order) == 0, rid + ": option order changed");
                String delimiter = oOpts.get(0).id + ":";
                check(expectedLine.contains(delimiter), rid + ": option id not in candidate");
                String expectedLabel = expectedLine.substring(expectedLine.indexOf(delimiter) + delimiter.length());
                check(oOpts.get(0).text.equals(expectedLabel),
                        rid + ": option label mismatch: " + oOpts.get(0).text + " vs " + expectedLabel);
                mergedOptsVerified++;
            } else if ("text".equals(field)) {
                List<String> variants = List.of(item.getString("candidate_translation"));
                check(overlayRule.getText().equals(variants), rid + ": text mismatch: " + overlayRule.getText());
                mergedTextsVerified++;
            } else if ("script".equals(field)) {
                List<ExpressionAPI> exprs = overlayRule.getScriptCopy();
                if (Set.of("SD7SPLdecryptionSel2a", "SD7SdecryptionPLreynard2", "SD7SdecryptionPLhorus3").contains(rid)) {
                    List<ExpressionAPI> before = stockRule.getScriptCopy();
                    check(before.size() == exprs.size(), rid + ": dispatch length changed");
                    for (int i = 0; i < before.size(); i++) {
                        Object cmd = getCmd.invoke(before.get(i));
                        check(Objects.equals(cmd, getCmd.invoke(exprs.get(i))), rid + ": command changed");
                        if (!"com.fs.starfarer.api.impl.campaign.rulecmd.AddTextSmall".equals(cmd)) continue;
                        @SuppressWarnings("unchecked")
                        List<Misc.Token> old = (List<Misc.Token>) getParams.invoke(before.get(i));
                        @SuppressWarnings("unchecked")
                        List<Misc.Token> now = (List<Misc.Token>) getParams.invoke(exprs.get(i));
                        check(old.size() == 2 && now.size() == 2 && notices.add(rid)
                                && "Received comms ID for Finlay Siyavong".equals(old.get(0).string)
                                && "获得了 Finlay Siyavong 的通讯 ID".equals(now.get(0).string)
                                && "highlight".equals(old.get(1).string) && "highlight".equals(now.get(1).string),
                                rid + ": invalid comms notice");
                    }
                    check(notices.contains(rid), rid + ": comms notice missing");
                    continue;
                }
                check(exprs.size() == 1, rid + ": expected 1 AddBarEvent expression, got " + exprs.size());
                ExpressionAPI expr = exprs.get(0);
                check("com.fs.starfarer.api.impl.campaign.rulecmd.salvage.AddBarEvent"
                        .equals(getCmd.invoke(expr)), rid + ": unexpected command class");
                @SuppressWarnings("unchecked")
                List<Misc.Token> params = (List<Misc.Token>) getParams.invoke(expr);
                check(params.size() == 4, rid + ": expected 4 AddBarEvent tokens, got " + params.size());
                check("iscare_barEvent".equals(params.get(0).string),
                        rid + ": bar event ID must stay iscare_barEvent, got " + params.get(0).string);
                check("和院士对话".equals(params.get(1).string),
                        rid + ": unexpected bar title: " + params.get(1).string);
                check("几位看起来十分成功的舰船军官正倾听着一位穿着制服的著名院士讲话。".equals(params.get(2).string),
                        rid + ": unexpected bar blurb: " + params.get(2).string);
                check("highlight".equals(params.get(3).string),
                        rid + ": lost highlight token: " + params.get(3).string);
                mergedScriptVerified++;
            } else {
                throw new AssertionError("Unexpected merged field: " + field);
            }
        }
        check(notices.isEmpty() || notices.size() == 3, "Incomplete comms notices");
        check(mergedOptsVerified + mergedTextsVerified + mergedScriptVerified + notices.size() == mergeableArr.length(),
                "Unverified or duplicate candidate field");
        check(holdByKey.size() == holdArr.length(), "Duplicate hold field");
        check(mergedScriptVerified == 2, "Expected 2 merged scripts verified, got " + mergedScriptVerified);

        // 5. Verify all hold items remain untouched in native RuleAPI
        for (JSONObject hItem : holdByKey.values()) {
            String rid = hItem.getString("rule_id");
            String field = hItem.getString("field");
            RuleAPI sRule = stockCombined.get(rid);
            RuleAPI oRule = overlayCombined.get(rid);
            if ("options".equals(field)) {
                check(optionSummary(sRule).equals(optionSummary(oRule)),
                        "Hold options changed in RuleAPI: " + rid);
            } else if ("text".equals(field)) {
                check(sRule.getText().equals(oRule.getText()),
                        "Hold text changed in RuleAPI: " + rid);
            } else if ("script".equals(field)) {
                check(sRule.getScriptCopy().size() == oRule.getScriptCopy().size(),
                        "Hold script expr count changed: " + rid);
            }
        }

        // 6. Live Rules.getBestMatching dispatch probes (positive & negative controls)
        var engineRules = ((CampaignEngine) new SunUnsafeReflectionProvider()
                .newInstance(CampaignEngine.class)).getRules();

        // Positive probe A: SD7SsiyavongDecryptUploadEndA (leading \n option)
        var memA = freshMemory();
        memA.get(MemKeys.LOCAL).set("$option", "sd7s_siyavongUploadFilesEnd");
        memA.get(MemKeys.MARKET).set("$id", "kazeron");
        RuleAPI hitA = engineRules.getBestMatching(null, "DialogOptionSelected", null, memA);
        check(hitA != null && "SD7SsiyavongDecryptUploadEndA".equals(hitA.getId()),
                "Probe A expected SD7SsiyavongDecryptUploadEndA, got " + (hitA == null ? null : hitA.getId()));
        check(optionSummary(hitA).equals(List.of("cutCommLink:切断通讯链接")),
                "Probe A options mismatch: " + optionSummary(hitA));

        // Positive probe B: SD7SqarasRaidStart (mktRaidNonMarket:Continue)
        var memB = freshMemory();
        memB.get(MemKeys.LOCAL).set("$option", "sd7s_qarasRaidStart");
        RuleAPI hitB = engineRules.getBestMatching(null, "DialogOptionSelected", null, memB);
        check(hitB != null && "SD7SqarasRaidStart".equals(hitB.getId()),
                "Probe B expected SD7SqarasRaidStart, got " + (hitB == null ? null : hitB.getId()));
        check(optionSummary(hitB).equals(List.of("mktRaidNonMarket:继续")),
                "Probe B options mismatch: " + optionSummary(hitB));

        // Positive probe C: SDSEtalkSiyavongFakeCommsOut (cutCommLinkNoText:Continue)
        var memC = freshMemory();
        memC.get(MemKeys.LOCAL).set("$option", "sdse_talkSiyavongFakeCommsOut");
        RuleAPI hitC = engineRules.getBestMatching(null, "DialogOptionSelected", null, memC);
        check(hitC != null && "SDSEtalkSiyavongFakeCommsOut".equals(hitC.getId()),
                "Probe C expected SDSEtalkSiyavongFakeCommsOut");
        check(optionSummary(hitC).equals(List.of("cutCommLinkNoText:继续")),
                "Probe C options mismatch: " + optionSummary(hitC));

        // Negative control probe D: SD7SaskNomiosBarCyd4 (stage5 conflict hold -> remains English)
        var memD = freshMemory();
        memD.get(MemKeys.LOCAL).set("$option", "sd7s_askNomiosBarCyd4");
        RuleAPI hitD = engineRules.getBestMatching(null, "DialogOptionSelected", null, memD);
        check(hitD != null && "SD7SaskNomiosBarCyd4".equals(hitD.getId()),
                "Probe D expected SD7SaskNomiosBarCyd4");
        check(optionSummary(hitD).equals(List.of("backToBar:Return to the bar")),
                "Probe D hold leaked translation: " + optionSummary(hitD));

        // Negative control probe E: SDRrao2BriefingHyderDeal4b (context ambiguity hold -> remains "\"No.\"")
        var memE = freshMemory();
        memE.get(MemKeys.LOCAL).set("$option", "sdr_rao2BriefingHyderDeal4b");
        RuleAPI hitE = engineRules.getBestMatching(null, "DialogOptionSelected", null, memE);
        check(hitE != null && "SDRrao2BriefingHyderDeal4b".equals(hitE.getId()),
                "Probe E expected SDRrao2BriefingHyderDeal4b");
        check(hitE.getText().equals(List.of("\"No.\"")),
                "Probe E hold leaked translation: " + hitE.getText());

        // Negative control probe F: NomiosFormerSO3a (stage1 Burn bright hold -> remains English)
        var memF = freshMemory();
        memF.get(MemKeys.LOCAL).set("$option", "nomios_formerSO3a");
        RuleAPI hitF = engineRules.getBestMatching(null, "DialogOptionSelected", null, memF);
        check(hitF != null && "NomiosFormerSO3a".equals(hitF.getId()),
                "Probe F expected NomiosFormerSO3a");
        check(optionSummary(hitF).equals(List.of("cutCommLink:\"Burn bright.\"")),
                "Probe F hold leaked translation: " + optionSummary(hitF));

        System.out.printf(
                "PASS VerifyAskoniaExactNative: settings=2 files; combined=%d; askonia=%d; "
                        + "mergeable=%d; hold=%d; diff=%d; probes=OK%n",
                overlayCombined.size(),
                overlayAskCsv.size(),
                mergeableByKey.size(),
                holdByKey.size(),
                diffCount);
    }
}
