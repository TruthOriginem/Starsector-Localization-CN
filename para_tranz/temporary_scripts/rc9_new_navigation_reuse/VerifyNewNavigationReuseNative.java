import com.fs.starfarer.api.GameState;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.CharacterDataAPI;
import com.fs.starfarer.api.campaign.FactionAPI;
import com.fs.starfarer.api.campaign.FleetDataAPI;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.RepLevel;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.rules.MemKeys;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.Option;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.characters.FullName;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.impl.campaign.CoreRuleTokenReplacementGeneratorImpl;
import com.fs.starfarer.campaign.CampaignEngine;
import com.fs.starfarer.campaign.rules.Memory;
import com.thoughtworks.xstream.converters.reflection.SunUnsafeReflectionProvider;
import java.awt.Color;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.PrintStream;
import java.lang.reflect.Field;
import java.lang.reflect.Proxy;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import org.codehaus.janino.JavaSourceClassLoader;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Isolated RC9 native readback and runtime verification for rc9_new_navigation_reuse:
 * 104 approved option reuses + 5 historically locked + 15 held items.
 */
public final class VerifyNewNavigationReuseNative {
    private static final String RULES_REL = "data/campaign/rules.csv";
    private static final int EXPECTED_RULE_COUNT = 10627;
    private static final int EXPECTED_WARNING_COUNT = 502;

    private static Path registeredIsolatedRoot = null;

    private static final class LoadResult {
        final Map<String, RuleAPI> byId;
        final List<String> warnings;

        LoadResult(Map<String, RuleAPI> byId, List<String> warnings) {
            this.byId = byId;
            this.warnings = warnings;
        }
    }

    private static void check(boolean ok, String reason) {
        if (!ok) {
            throw new AssertionError(reason);
        }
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
        loader.set(null, new JavaSourceClassLoader(VerifyNewNavigationReuseNative.class.getClassLoader()));
        Global.setSettings(proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCurrentState" -> GameState.CAMPAIGN;
            case "isDevMode", "isInGame", "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt", "getCodeFor" -> 1;
            case "getBonusXP" -> 0f;
            case "getColor" -> Color.GRAY;
            case "getHighlightColor", "getPositiveHighlightColor", "getNegativeHighlightColor" -> new Color(0x112233);
            case "getString" -> "";
            case "getAllBarEventSpecs" -> List.of();
            default -> null;
        }));
    }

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

    private static Map<String, JSONObject> parseCsvNative(Path path) throws Exception {
        var loading = Class.forName("com.fs.starfarer.loading.LoadingUtils");
        var normalize = Class.forName("com.fs.starfarer.loading.SpecStore")
                .getMethod("Ó00000", String.class);
        var csv = Class.forName("com.fs.starfarer.loading.G").getMethod("super", String.class);
        var read = loading.getMethod("o00000", InputStream.class);
        String nativeText = (String) normalize.invoke(null, read.invoke(null, Files.newInputStream(path)));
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

    private static List<String> optionSummary(RuleAPI r) {
        List<String> out = new ArrayList<>();
        for (Option o : r.getOptions()) {
            out.add(o.order + ":" + o.id + ":" + o.text);
        }
        return out;
    }

    private static List<String> diffRules(Map<String, RuleAPI> before, Map<String, RuleAPI> after) {
        check(before.keySet().equals(after.keySet()), "Rule keysets differ");
        List<String> diffs = new ArrayList<>();
        for (String id : before.keySet()) {
            RuleAPI a = before.get(id);
            RuleAPI b = after.get(id);
            if (!Objects.equals(a.getTrigger(), b.getTrigger())) diffs.add(id + ".trigger");
            if (a.getScriptCopy().size() != b.getScriptCopy().size()) diffs.add(id + ".scriptSize");
            if (!Objects.equals(a.getText(), b.getText())) diffs.add(id + ".text");
            if (!Objects.equals(optionSummary(a), optionSummary(b))) diffs.add(id + ".options");
        }
        return diffs;
    }

    private static void verifyTokenProbes(Map<String, RuleAPI> candRules) {
        Map<String, MemoryAPI> memMap = new LinkedHashMap<>();
        for (String ns : List.of(
                MemKeys.LOCAL, MemKeys.PLAYER, MemKeys.ENTITY, MemKeys.MARKET,
                MemKeys.FACTION, MemKeys.PERSON_FACTION, MemKeys.GLOBAL)) {
            memMap.put(ns, new Memory());
        }
        FactionAPI faction = proxy(FactionAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getId" -> "sindrian_diktat";
            case "getEntityNamePrefix" -> "";
            case "getDisplayName", "getDisplayNameLong" -> "辛达强权";
            case "getDisplayNameWithArticle", "getDisplayNameLongWithArticle" -> "辛达强权";
            case "getDisplayNameIsOrAre" -> "is";
            case "getRelationship" -> 0f;
            case "getRelationshipLevel" -> RepLevel.NEUTRAL;
            case "isPlayerFaction", "isNeutralFaction", "isHostile" -> false;
            case "getMemoryWithoutUpdate", "getMemory" -> memMap.get(MemKeys.FACTION);
            default -> null;
        });
        PersonAPI person = proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getId" -> "rao";
            case "getPost" -> "舰桥军官";
            case "getPostId" -> "officer";
            case "getRank" -> "Commander";
            case "getName" -> new FullName("Orcus", "Rao", FullName.Gender.MALE);
            case "getNameString" -> "Orcus Rao";
            case "isMale" -> true;
            case "getFaction" -> faction;
            case "getMemoryWithoutUpdate" -> memMap.get(MemKeys.LOCAL);
            default -> null;
        });
        PersonAPI playerPerson = proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getId" -> "player";
            case "getPost" -> "舰长";
            case "getRank" -> "Captain";
            case "getName" -> new FullName("Player", "Spacer", FullName.Gender.MALE);
            case "getNameString" -> "Player Spacer";
            case "isMale" -> true;
            case "getFaction" -> faction;
            case "getMemoryWithoutUpdate" -> memMap.get(MemKeys.PLAYER);
            default -> null;
        });
        CharacterDataAPI charData = proxy(CharacterDataAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getName" -> "Player Spacer";
            case "getPerson" -> playerPerson;
            case "getHonorific" -> "Captain";
            case "getMemoryWithoutUpdate", "getMemory" -> memMap.get(MemKeys.PLAYER);
            default -> null;
        });
        FleetDataAPI fleetData = proxy(FleetDataAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getMembersListCopy" -> List.of();
            default -> List.of();
        });
        CampaignFleetAPI playerFleet = proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getName", "getFullName" -> "Player Fleet";
            case "getCommander", "getActivePerson" -> playerPerson;
            case "getFaction" -> faction;
            case "getFleetData" -> fleetData;
            case "getMemoryWithoutUpdate", "getMemory" -> memMap.get(MemKeys.PLAYER);
            default -> null;
        });
        SectorEntityToken entityTarget = proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
            case "getId" -> "target_entity";
            case "getName", "getFullName" -> "Target Fleet";
            case "getActivePerson" -> person;
            case "getFaction" -> faction;
            case "getMemoryWithoutUpdate", "getMemory" -> memMap.get(MemKeys.ENTITY);
            default -> null;
        });
        Global.setSector(proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getPlayerFleet" -> playerFleet;
            case "getCharacterData" -> charData;
            case "getPlayerPerson" -> playerPerson;
            case "getPlayerFaction", "getFaction" -> faction;
            case "getMemoryWithoutUpdate", "getMemory" -> memMap.get(MemKeys.GLOBAL);
            case "getPlayerMemoryWithoutUpdate" -> memMap.get(MemKeys.PLAYER);
            default -> null;
        }));
        memMap.get(MemKeys.LOCAL).set("$post", "舰桥军官");
        memMap.get(MemKeys.FACTION).set("$theFaction", "辛达强权");

        CampaignEngine shell = (CampaignEngine) new SunUnsafeReflectionProvider().newInstance(CampaignEngine.class);
        RulesAPI tokenEngine = shell.getRules();
        tokenEngine.addTokenReplacementGenerator(new CoreRuleTokenReplacementGeneratorImpl());

        // Check defaultRaoCommissionWillHelp ($theFaction)
        RuleAPI raoRule = candRules.get("defaultRaoCommissionWillHelp");
        check(raoRule != null && raoRule.getOptions().size() == 1, "Missing defaultRaoCommissionWillHelp");
        Option raoOpt = raoRule.getOptions().get(0);
        check(Float.compare(raoOpt.order, 20f) == 0 && "rao_askCommission".equals(raoOpt.id),
                "defaultRaoCommissionWillHelp order/id drift");
        String raoResolved = tokenEngine.performTokenReplacement(raoRule.getId(), raoOpt.text, entityTarget, memMap);
        check("\"我想与 辛达强权 签订雇佣协议，担任军职。\"".equals(raoResolved),
                "Unexpected $theFaction substitution: " + raoResolved);

        // Check tOffPatrolOpenCommWeirdHulls ($post)
        RuleAPI weirdRule = candRules.get("tOffPatrolOpenCommWeirdHulls");
        check(weirdRule != null && weirdRule.getOptions().size() == 1, "Missing tOffPatrolOpenCommWeirdHulls");
        Option weirdOpt = weirdRule.getOptions().get(0);
        check("CGRpatrol_weirdModsEnd2unknown".equals(weirdOpt.id), "tOffPatrolOpenCommWeirdHulls id drift");
        String weirdResolved = tokenEngine.performTokenReplacement(weirdRule.getId(), weirdOpt.text, entityTarget, memMap);
        check("\"有什么问题吗，舰桥军官？\"".equals(weirdResolved),
                "Unexpected $post substitution: " + weirdResolved);

        // Check priority ordering & OptionPanelAPI addOption simulation
        List<String> added = new ArrayList<>();
        OptionPanelAPI panel = proxy(OptionPanelAPI.class, (p, m, a) -> {
            if ("addOption".equals(m.getName()) && a != null && a.length >= 2) {
                added.add(a[1] + ":" + a[0]);
            }
            return null;
        });
        RuleAPI salOpt = candRules.get("sal_forceRecoveryOptNo");
        RuleAPI aemOpt = candRules.get("aem_runSensorPackageOptionNoScan");
        RuleAPI zgrOpt = candRules.get("ZGRtechReturnDisableOMKIcheck");
        check(Float.compare(salOpt.getOptions().get(0).order, 10f) == 0, "sal_forceRecoveryOptNo priority != 10");
        check(Float.compare(aemOpt.getOptions().get(0).order, 100f) == 0, "aem_runSensorPackageOptionNoScan priority != 100");
        check(Float.compare(zgrOpt.getOptions().get(0).order, 1f) == 0, "ZGRtechReturnDisableOMKIcheck priority != 1");
        panel.addOption(salOpt.getOptions().get(0).text, salOpt.getOptions().get(0).id);
        panel.addOption(aemOpt.getOptions().get(0).text, aemOpt.getOptions().get(0).id);
        check(added.equals(List.of(
                "salMakeRecoverableNo:考虑是否采取特别措施来恢复这艘船",
                "defaultLeave:离开")), "OptionPanel simulation mismatch: " + added);

        // Check kdLandingDeniedTransponder 3-line options
        RuleAPI kdRule = candRules.get("kdLandingDeniedTransponder");
        check(kdRule.getOptions().size() == 3, "kdLandingDeniedTransponder options size != 3");
        check(optionSummary(kdRule).equals(List.of(
                "0.0:kd_landingDeniedMust:\"我真的必须跟 Kanta 谈谈\"",
                "0.0:kd_landingDeniedStopMe:\"你打算要阻止我？\"",
                "0.0:kd_landingDeniedOtherOptions:看看在 Kanta 之巢有什么值得买的")),
                "kdLandingDeniedTransponder options mismatch: " + optionSummary(kdRule));

        // Negative control: locked/unreachable rules remain stock English
        check(optionSummary(candRules.get("gaDHO_mk1explore8interruptCalt"))
                .equals(List.of("0.0:gaDHO_mk1continue8interruptOutB:Continue")),
                "gaDHO_mk1explore8interruptCalt must remain stock English");
        check(optionSummary(candRules.get("gaDHOvisitElekCommsStart2"))
                .equals(List.of("0.0:cutCommLink:Cut the comms")),
                "gaDHOvisitElekCommsStart2 must remain stock English");
        check(optionSummary(candRules.get("gaDHOvisitElekCommsStart2B"))
                .equals(List.of("0.0:cutCommLink:Cut the comms")),
                "gaDHOvisitElekCommsStart2B must remain stock English");
        check(optionSummary(candRules.get("standfastShrineLeave"))
                .equals(List.of("0.0:standfastShrineLeave:Leave")),
                "standfastShrineLeave must remain stock English");
        check(optionSummary(candRules.get("standfastVSDCOfferDoneB"))
                .equals(List.of("0.0:standfastVSDC_offerHelpDone2:Continue")),
                "standfastVSDCOfferDoneB must remain stock English");
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 5,
                "usage: VerifyNewNavigationReuseNative <stock-csv> <base-csv> <cand-csv> <manifest-json> <scratch>");
        Path stockCsv = Path.of(args[0]);
        Path baseCsv = Path.of(args[1]);
        Path candCsv = Path.of(args[2]);
        Path manifestPath = Path.of(args[3]);
        Path scratch = Path.of(args[4]);

        bootParser();

        Map<String, JSONObject> stockRawCsv = parseCsvNative(stockCsv);
        Map<String, JSONObject> candRawCsv = parseCsvNative(candCsv);
        check(stockRawCsv.size() == EXPECTED_RULE_COUNT && candRawCsv.size() == EXPECTED_RULE_COUNT,
                "Native CSV rule count mismatch");

        LoadResult stockRes = loadRulesNative(stockCsv, scratch);
        LoadResult baseRes = loadRulesNative(baseCsv, scratch);
        LoadResult candRes = loadRulesNative(candCsv, scratch);

        check(stockRes.byId.size() == EXPECTED_RULE_COUNT
                && baseRes.byId.size() == EXPECTED_RULE_COUNT
                && candRes.byId.size() == EXPECTED_RULE_COUNT,
                "Native Rules count mismatch");
        check(stockRes.warnings.size() == EXPECTED_WARNING_COUNT
                && baseRes.warnings.size() == EXPECTED_WARNING_COUNT
                && candRes.warnings.size() == EXPECTED_WARNING_COUNT,
                "Native Rules warnings mismatch: " + candRes.warnings.size());

        JSONObject manifest = new JSONObject(Files.readString(manifestPath, StandardCharsets.UTF_8));
        JSONArray approved = manifest.getJSONArray("approved");
        JSONArray locked = manifest.getJSONArray("locked");
        JSONArray held = manifest.getJSONArray("held");

        List<String> expectedDiffs = new ArrayList<>();
        Map<String, JSONObject> approvedById = new HashMap<>();
        for (int i = 0; i < approved.length(); i++) {
            JSONObject obj = approved.getJSONObject(i);
            String rid = obj.getString("rule_id");
            approvedById.put(rid, obj);
            expectedDiffs.add(rid + ".options");
        }
        List<String> actualDiffs = diffRules(baseRes.byId, candRes.byId);
        expectedDiffs.sort(String::compareTo);
        actualDiffs.sort(String::compareTo);
        check(actualDiffs.equals(expectedDiffs),
                "Base->Cand native Rules diff mismatch: " + actualDiffs.size() + " vs " + expectedDiffs.size());

        for (var entry : approvedById.entrySet()) {
            String rid = entry.getKey();
            JSONObject spec = entry.getValue();
            RuleAPI sRule = stockRes.byId.get(rid);
            RuleAPI cRule = candRes.byId.get(rid);
            check(sRule != null && cRule != null, "Missing approved RuleAPI: " + rid);

            String candCell = candRawCsv.get(rid).optString("options");
            check(candCell.equals(spec.getString("expected_translation")),
                    rid + ": native CSV options mismatch");

            List<Option> sOpts = sRule.getOptions();
            List<Option> cOpts = cRule.getOptions();
            JSONArray lines = spec.getJSONArray("line_mappings");
            check(sOpts.size() == lines.length() && cOpts.size() == lines.length(),
                    rid + ": parsed Option count mismatch");
            for (int j = 0; j < lines.length(); j++) {
                JSONObject lm = lines.getJSONObject(j);
                Option so = sOpts.get(j);
                Option co = cOpts.get(j);
                check(so.id.equals(lm.getString("option_id")) && co.id.equals(lm.getString("option_id")),
                        rid + ": Option.id mismatch");
                check(Float.compare(so.order, co.order) == 0,
                        rid + ": Option.order mismatch");
                check(co.text.equals(lm.getString("translated_label")),
                        rid + ": Option.text mismatch: " + co.text);
            }
        }

        for (JSONArray group : List.of(locked, held)) {
            for (int i = 0; i < group.length(); i++) {
                String rid = group.getJSONObject(i).getString("rule_id");
                check(optionSummary(stockRes.byId.get(rid)).equals(optionSummary(candRes.byId.get(rid))),
                        rid + ": locked/held RuleAPI options changed");
            }
        }

        verifyTokenProbes(candRes.byId);

        System.out.println("PASS VerifyNewNavigationReuseNative: rules="
                + candRes.byId.size() + " warnings=" + candRes.warnings.size()
                + " approved=" + approved.length()
                + " locked=" + locked.length()
                + " held=" + held.length());
    }
}
