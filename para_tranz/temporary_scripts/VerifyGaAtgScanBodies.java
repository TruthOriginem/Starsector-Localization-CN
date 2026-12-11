import com.fs.starfarer.api.FactoryAPI;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.CharacterDataAPI;
import com.fs.starfarer.api.campaign.CustomCampaignEntityPlugin;
import com.fs.starfarer.api.campaign.FleetDataAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.characters.FullName;
import com.fs.starfarer.api.characters.FullName.Gender;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.fleet.FleetMemberAPI;
import com.fs.starfarer.api.impl.campaign.CoreRuleTokenReplacementGeneratorImpl;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.campaign.rules.Memory;
import com.fs.starfarer.campaign.rules.Rules;
import com.fs.util.C;
import java.awt.Color;
import java.lang.reflect.Method;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.regex.Matcher;
import org.json.JSONArray;
import org.json.JSONObject;

/** Full-table Windows RC9 dispatch for gaATG jammer branches and tripwire alarm. */
public final class VerifyGaAtgScanBodies {
    private static final String OPEN = "OpenInteractionDialog", CLICK = "DialogOptionSelected";
    private static final String INTERCEPT = "FireAllIntercept", POPULATE = "PopulateGateOptions";
    private static final List<String> TRACE = new ArrayList<>();
    private static final Map<String, String> BODIES = new TreeMap<>();
    private static final Map<String, List<String>> MENUS = new TreeMap<>();
    private static JSONObject rows;
    private static Set<String> targets, neighbors;
    private static Method best, all;
    private static int dispatches;

    private static void check(boolean ok, String message) {
        VerifyAddTextSmall.check(ok, message);
    }

    private static final class Scene {
        final String name;
        final MemoryAPI local = new Memory(), global = new Memory(), player = new Memory();
        final Map<String, MemoryAPI> mem = new HashMap<>();
        final Map<String, Object> persistentData = new HashMap<>();
        final Map<String, String> menu = new LinkedHashMap<>();
        final List<String> winners = new ArrayList<>(), paragraphs = new ArrayList<>();
        final List<RuleAPI> publishers = new ArrayList<>();
        final CoreRuleTokenReplacementGeneratorImpl tokenGen = new CoreRuleTokenReplacementGeneratorImpl();
        final SectorEntityToken target;
        final InteractionDialogAPI dialog;
        String pendingClearedFlag;
        boolean sawClearedBeforePopulate;

        Scene(String name, boolean male, int fleetSize, boolean canScan, boolean gatesActive,
              boolean playerCanUse, boolean useJanus, String flagKey) {
            this.name = name;
            TRACE.add("scene:" + name);
            for (var scope : List.of("market", "faction", "personFaction")) {
                mem.put(scope, new Memory());
            }
            // RuleBasedInteractionDialogPluginImpl binds local and entity to the target entity's memory.
            mem.put("local", local);
            mem.put("entity", local);
            mem.put("global", global);
            mem.put("player", player);
            local.set("$tag:gate", true, 0f);
            if (flagKey != null) {
                local.set(flagKey, true, 0f);
                pendingClearedFlag = flagKey;
            }
            global.set("$canScanGates", canScan, 0f);
            global.set("$gatesActive", gatesActive, 0f);
            global.set("$playerCanUseGates", playerCanUse, 0f);
            global.set("$gaATG_useJanusPrototype", useJanus, 0f);
            global.set("$gaATG_inProgress", false, 0f);
            global.set("$numGatesScanned", 0, 0f);
            global.set("$isDevMode", false, 0f);

            var customPlugin = VerifyAddTextSmall.proxy(CustomCampaignEntityPlugin.class, (p, m, a) -> {
                check(m.getName().equals("advance"), m.toString());
                return null;
            });
            target = VerifyAddTextSmall.proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getMarket", "getFaction", "getActivePerson",
                     "getCustomInteractionDialogImageVisual", "getCustomEntityType" -> null;
                case "getName" -> "Inactive Gate";
                case "getMemoryWithoutUpdate", "getMemory" -> local;
                case "getCustomPlugin" -> customPlugin;
                case "hashCode" -> System.identityHashCode(p);
                case "equals" -> p == a[0];
                case "toString" -> "GateFixture";
                default -> throw new AssertionError(m);
            });
            var fullName = new FullName("Player", "Fixture", male ? Gender.MALE : Gender.FEMALE);
            var person = VerifyAddTextSmall.proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
                case "isMale" -> male;
                case "getName" -> fullName;
                case "getFaction", "getRank", "getPost" -> null;
                default -> throw new AssertionError(m);
            });
            var charData = VerifyAddTextSmall.proxy(CharacterDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getName" -> "Player Fixture";
                case "getPerson" -> person;
                case "getHonorific" -> null;
                case "getMemoryWithoutUpdate" -> player;
                default -> throw new AssertionError(m);
            });
            var member = VerifyAddTextSmall.proxy(FleetMemberAPI.class, (p, m, a) -> switch (m.getName()) {
                case "isFighterWing" -> false;
                default -> throw new AssertionError(m);
            });
            var members = new ArrayList<FleetMemberAPI>();
            for (int i = 0; i < fleetSize; ++i) members.add(member);
            var fleetData = VerifyAddTextSmall.proxy(FleetDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getMembersListCopy" -> members;
                default -> throw new AssertionError(m);
            });
            var fleet = VerifyAddTextSmall.proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getFleetData" -> fleetData;
                case "getCommander" -> person;
                case "getName" -> "Player Fleet Fixture";
                case "getMarket", "getFaction", "getActivePerson", "getCargo" -> null;
                default -> throw new AssertionError(m);
            });
            var factory = VerifyAddTextSmall.proxy(FactoryAPI.class, (p, m, a) -> switch (m.getName()) {
                case "createMemory" -> new Memory();
                default -> throw new AssertionError(m);
            });
            var panel = VerifyAddTextSmall.proxy(TextPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "addParagraph" -> {
                    check(a[0] instanceof String, m.toString());
                    paragraphs.add((String) a[0]);
                    yield null;
                }
                default -> throw new AssertionError(m);
            });
            var options = VerifyAddTextSmall.proxy(OptionPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "clearOptions" -> { menu.clear(); TRACE.add("clear"); yield null; }
                case "addOption" -> {
                    var label = (String) a[0];
                    var id = (String) a[1];
                    check(publishers.stream().flatMap(r -> r.getOptions().stream())
                        .anyMatch(o -> o.id.equals(id) && (o.text.equals(label) || tokens(null, o.text).equals(label))),
                        "unexpected option: " + id + " " + label);
                    check(menu.put(id, label) == null, "duplicate menu option: " + id);
                    TRACE.add("add:" + id);
                    yield null;
                }
                default -> throw new AssertionError(m);
            });
            dialog = VerifyAddTextSmall.proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getTextPanel" -> panel;
                case "getOptionPanel" -> options;
                case "getInteractionTarget" -> target;
                default -> throw new AssertionError(m);
            });
            var rules = VerifyAddTextSmall.proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getBestMatching" -> {
                    check(a[3] == mem, "wrong scopes");
                    var trigger = (String) a[1];
                    var rule = (RuleAPI) best.invoke(null, a);
                    if (trigger.equals(INTERCEPT)) {
                        check(rule == null, "unexpected global intercept");
                        TRACE.add("intercept:none");
                    } else {
                        check((trigger.equals(OPEN) || trigger.equals(CLICK)) && rule != null,
                            "missing winner for " + trigger);
                        winners.add(rule.getId());
                        record("best:", List.of(rule));
                    }
                    yield rule;
                }
                case "getAllMatching" -> {
                    var trigger = (String) a[1];
                    check(a[3] == mem && trigger.equals(POPULATE)
                        && trigger.equals(local.getString("$fireAllTrigger")),
                        "wrong FireAll: " + trigger);
                    if (pendingClearedFlag != null) {
                        check(!local.contains(pendingClearedFlag) && !mem.get("entity").contains(pendingClearedFlag),
                            "flag not cleared before FireAll PopulateGateOptions: " + pendingClearedFlag);
                        sawClearedBeforePopulate = true;
                    }
                    @SuppressWarnings("unchecked") var found = (List<RuleAPI>) all.invoke(null, a);
                    record("all:" + trigger + ":", found);
                    yield found;
                }
                case "performTokenReplacement" -> tokens((String) a[0], (String) a[1]);
                default -> throw new AssertionError(m);
            });
            Global.setSector(VerifyAddTextSmall.proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getRules" -> rules;
                case "getPlayerFleet" -> fleet;
                case "getPlayerPerson" -> person;
                case "getCharacterData" -> charData;
                case "getFactory" -> factory;
                case "getMemory" -> global;
                case "getPersistentData" -> persistentData;
                default -> throw new AssertionError(m);
            }));
        }

        String tokens(String ruleId, String value) {
            var map = tokenGen.getTokenReplacements(ruleId, target, mem);
            var keys = new ArrayList<>(map.keySet());
            keys.sort(Comparator.comparingInt(String::length).reversed());
            String result = value;
            for (var key : keys) {
                var val = map.get(key);
                if (val == null) val = "null";
                result = result.replaceAll("(?s)\\" + key, Matcher.quoteReplacement(val));
            }
            check(!result.contains("$"), "unresolved token in " + ruleId + ": " + result);
            return result;
        }

        void record(String label, List<RuleAPI> rules) {
            var ids = rules.stream().map(RuleAPI::getId).toList();
            for (var id : ids) check(rows.has(id), "unexpected rule: " + id);
            publishers.addAll(rules);
            TRACE.add(label + ids);
        }

        void dispatch(String trigger, String keyTag, String expectedWinner, List<String> expectedMenu)
                throws Exception {
            TRACE.add("dispatch:" + trigger + ":" + keyTag);
            ++dispatches;
            winners.clear();
            paragraphs.clear();
            publishers.clear();
            sawClearedBeforePopulate = false;
            check(FireBest.fire(null, dialog, mem, trigger), "no native dispatch: " + trigger);
            check(winners.equals(List.of(expectedWinner)),
                name + " expected winner " + expectedWinner + " but got " + winners);

            var expectedBodies = new LinkedHashMap<String, String>();
            for (var rule : publishers) {
                var id = rule.getId();
                var cell = rows.getString(id);
                var variants = rule.getText();
                if (cell.isBlank()) {
                    check(variants.stream().allMatch(String::isBlank), "unexpected native text: " + id);
                    continue;
                }
                check(variants.size() == 1, "not a single native body: " + id);
                var body = variants.get(0);
                check(body.strip().equals(cell.strip()), "parser changed body content: " + id);
                check(expectedBodies.put(id, tokens(id, body)) == null, "duplicate body publisher: " + id);
            }
            var rendered = new ArrayList<String>();
            for (var actual : paragraphs) {
                var id = expectedBodies.entrySet().stream().filter(e -> e.getValue().equals(actual))
                    .map(Map.Entry::getKey).findFirst().orElseThrow(
                        () -> new AssertionError("unexpected paragraph for " + keyTag + ": " + actual
                            + " / " + expectedBodies));
                expectedBodies.remove(id);
                rendered.add(id);
                if (targets.contains(id) || neighbors.contains(id)) {
                    var bodyKey = id + "@" + keyTag;
                    var prior = BODIES.put(bodyKey, actual);
                    check(prior == null || prior.equals(actual), "inconsistent repeat: " + bodyKey);
                }
            }
            check(expectedBodies.isEmpty(), "missing actual paragraphs: " + expectedBodies);
            if (expectedMenu != null) {
                check(List.copyOf(menu.keySet()).equals(expectedMenu),
                    name + " menu order mismatch: expected " + expectedMenu + " got " + menu.keySet());
                var menuPairs = new ArrayList<String>();
                for (var entry : menu.entrySet()) menuPairs.add(entry.getKey() + ":" + entry.getValue());
                MENUS.put(name + "@" + keyTag, menuPairs);
            }
            TRACE.add("body-order:" + rendered);
            TRACE.add("menu:" + menu.keySet());
            for (var scope : List.of("local", "global")) {
                var state = new TreeMap<String, Object>();
                var memory = mem.get(scope);
                for (var key : memory.getKeys()) state.put(key, memory.get(key));
                TRACE.add(scope + ":" + state);
            }
        }

        void open(String keyTag, String expectedWinner, List<String> expectedMenu) throws Exception {
            dispatch(OPEN, keyTag, expectedWinner, expectedMenu);
        }

        void click(String option, String keyTag, String expectedWinner, List<String> expectedMenu)
                throws Exception {
            check(menu.containsKey(option), name + " unavailable click: " + option + " / " + menu.keySet());
            local.set("$option", option, 0f);
            dispatch(CLICK, keyTag, expectedWinner, expectedMenu);
        }
    }

    private static void scenarios() throws Exception {
        // 1. Microsat Jammer -> Destroy branch (male sir, multi-ship fleet)
        var destroySir = new Scene("jammer_destroy_sir", true, 2, true, false, false, false, "$GAATGscanJammer");
        destroySir.open("open", "gaATGscanJammerOpenDialog", List.of("gaATG_scanJammer1", "defaultLeave"));
        destroySir.click("gaATG_scanJammer1", "step1", "gaATGscanJammer1",
            List.of("gaATG_scanJammerDestroy1", "gaATG_scanJammerRecover1"));
        destroySir.click("gaATG_scanJammerDestroy1", "destroy1", "gaATGscanJammerDestroy1",
            List.of("gaATG_scanJammerDestroy2"));
        destroySir.click("gaATG_scanJammerDestroy2", "destroy2_sir", "gaATGscanJammerDestroy2",
            List.of("gateScan", "gateFlyThrough", "defaultLeave"));
        check(destroySir.sawClearedBeforePopulate, "destroy2 did not clear $GAATGscanJammer before PopulateGateOptions");
        destroySir.pendingClearedFlag = null;
        // Re-opening gate after jammer destroyed must route to normal gateOpenDialogCanScan1, not jammer.
        destroySir.open("reopen", "gateOpenDialogCanScan1", List.of("gateScan", "gateFlyThrough", "defaultLeave"));
        // Scanning gate removes gateScan and leaves flyThrough + defaultLeave.
        destroySir.click("gateScan", "scan", "gateScanSel", List.of("gateFlyThrough", "defaultLeave"));

        // 2. Microsat Jammer -> Destroy branch (female ma'am)
        var destroyMaam = new Scene("jammer_destroy_maam", false, 1, true, false, false, false, "$GAATGscanJammer");
        destroyMaam.open("open", "gaATGscanJammerOpenDialog", List.of("gaATG_scanJammer1", "defaultLeave"));
        destroyMaam.click("gaATG_scanJammer1", "step1", "gaATGscanJammer1",
            List.of("gaATG_scanJammerDestroy1", "gaATG_scanJammerRecover1"));
        destroyMaam.click("gaATG_scanJammerDestroy1", "destroy1", "gaATGscanJammerDestroy1",
            List.of("gaATG_scanJammerDestroy2"));
        destroyMaam.click("gaATG_scanJammerDestroy2", "destroy2_maam", "gaATGscanJammerDestroy2",
            List.of("gateScan", "gateFlyThrough", "defaultLeave"));
        check(destroyMaam.sawClearedBeforePopulate, "destroy2_maam flag not cleared");

        // 3. Microsat Jammer -> Recover branch (male sir)
        var recoverSir = new Scene("jammer_recover_sir", true, 2, true, false, false, false, "$GAATGscanJammer");
        recoverSir.open("open", "gaATGscanJammerOpenDialog", List.of("gaATG_scanJammer1", "defaultLeave"));
        recoverSir.click("gaATG_scanJammer1", "step1", "gaATGscanJammer1",
            List.of("gaATG_scanJammerDestroy1", "gaATG_scanJammerRecover1"));
        recoverSir.click("gaATG_scanJammerRecover1", "recover1", "gaATGscanJammerRecover1",
            List.of("gaATG_scanJammerRecover2"));
        recoverSir.click("gaATG_scanJammerRecover2", "recover2", "gaATGscanJammerRecover2",
            List.of("gaATG_scanJammerRecover3"));
        recoverSir.click("gaATG_scanJammerRecover3", "recover3_sir", "gaATGscanJammerRecover3",
            List.of("gateScan", "gateFlyThrough", "defaultLeave"));
        check(recoverSir.sawClearedBeforePopulate, "recover3 did not clear $GAATGscanJammer before PopulateGateOptions");
        recoverSir.pendingClearedFlag = null;
        recoverSir.open("reopen", "gateOpenDialogCanScan1", List.of("gateScan", "gateFlyThrough", "defaultLeave"));

        // 4. Microsat Jammer -> Recover branch (female ma'am, Janus prototype active -> verify priority 1 option after scan)
        var recoverMaam = new Scene("jammer_recover_maam_janus", false, 1, true, false, false, true, "$GAATGscanJammer");
        recoverMaam.open("open", "gaATGscanJammerOpenDialog", List.of("gaATG_scanJammer1", "defaultLeave"));
        recoverMaam.click("gaATG_scanJammer1", "step1", "gaATGscanJammer1",
            List.of("gaATG_scanJammerDestroy1", "gaATG_scanJammerRecover1"));
        recoverMaam.click("gaATG_scanJammerRecover1", "recover1", "gaATGscanJammerRecover1",
            List.of("gaATG_scanJammerRecover2"));
        recoverMaam.click("gaATG_scanJammerRecover2", "recover2", "gaATGscanJammerRecover2",
            List.of("gaATG_scanJammerRecover3"));
        recoverMaam.click("gaATG_scanJammerRecover3", "recover3_maam", "gaATGscanJammerRecover3",
            List.of("gateScan", "gateFlyThrough", "defaultLeave"));
        check(recoverMaam.sawClearedBeforePopulate, "recover3_maam flag not cleared");
        recoverMaam.pendingClearedFlag = null;
        recoverMaam.click("gateScan", "scan", "gateScanSel",
            List.of("gaATC_useJanusPrototype", "gateFlyThrough", "defaultLeave"));

        // 5. Tripwire Alarm path (multi-ship fleet -> "fleet", canScanGates=true)
        var alarmFleet = new Scene("tripwire_alarm_fleet", true, 3, true, false, false, false, "$GAATGscanAlarm");
        alarmFleet.open("alarm_fleet", "gaATGscanTripwireAlarm",
            List.of("gateScan", "gateFlyThrough", "defaultLeave"));
        check(alarmFleet.sawClearedBeforePopulate, "tripwire_alarm_fleet did not clear $GAATGscanAlarm before PopulateGateOptions");
        alarmFleet.pendingClearedFlag = null;
        alarmFleet.open("reopen", "gateOpenDialogCanScan1", List.of("gateScan", "gateFlyThrough", "defaultLeave"));

        // 6. Tripwire Alarm path (single-ship -> "ship", active usable gate already scanned -> PopulateGateOptions priority 10/100)
        var alarmShip = new Scene("tripwire_alarm_ship_active", false, 1, false, true, true, false, "$GAATGscanAlarm");
        alarmShip.local.set("$gateScanned", true, 0f);
        alarmShip.open("alarm_ship", "gaATGscanTripwireAlarm", List.of("gateUse", "defaultLeave"));
        check(alarmShip.sawClearedBeforePopulate, "tripwire_alarm_ship flag not cleared");
        alarmShip.pendingClearedFlag = null;
        alarmShip.open("reopen", "gateOpenDialogActive", List.of("gateUse", "defaultLeave"));
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 5, "usage: <rules root> <oracle> <trace> <bodies> <menus>");
        VerifyAddTextSmall.bootParser();
        Global.setSettings(VerifyAddTextSmall.proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "isDevMode", "getBoolean" -> false;
            case "getCurrentState" -> com.fs.starfarer.api.GameState.TITLE;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getColor" -> Color.WHITE;
            default -> throw new AssertionError(m);
        }));
        var oracle = new JSONObject(Files.readString(Path.of(args[1])));
        rows = oracle.getJSONObject("rows");
        var targetSet = new TreeSet<String>();
        var ids = oracle.getJSONArray("targets");
        for (int i = 0; i < ids.length(); ++i) targetSet.add(ids.getString(i));
        targets = Set.copyOf(targetSet);
        var neighborSet = new TreeSet<String>();
        var nIds = oracle.getJSONArray("neighbors");
        for (int i = 0; i < nIds.length(); ++i) neighborSet.add(nIds.getString(i));
        neighbors = Set.copyOf(neighborSet);

        C.Object().Õ00000(Path.of(args[0]).toString());
        Rules.class.getMethod("o00000", String.class, Class.forName("com.fs.starfarer.loading.ResourceLoaderState"))
            .invoke(null, "data/campaign/rules.csv", null);
        var sig = new Class<?>[] {String.class, String.class, InteractionDialogAPI.class, Map.class};
        best = Rules.class.getMethod("o00000", sig);
        all = Rules.class.getMethod("Ò00000", sig);

        var buckets = oracle.getJSONObject("buckets");
        for (var it = buckets.keys(); it.hasNext();) {
            var trigger = (String) it.next();
            check(Rules.o00000(trigger).size() == buckets.getInt(trigger), "full RC9 bucket: " + trigger);
        }
        scenarios();
        for (var t : targets) {
            check(BODIES.keySet().stream().anyMatch(k -> k.startsWith(t + "@")), "missing target coverage: " + t);
        }
        Files.writeString(Path.of(args[2]), new JSONArray(TRACE).toString(2) + "\n");
        Files.writeString(Path.of(args[3]), new JSONObject(BODIES).toString(2) + "\n");
        Files.writeString(Path.of(args[4]), new JSONObject(MENUS).toString(2) + "\n");
        System.out.println("PASS " + BODIES.size() + " rendered bodies (" + targets.size() + " targets); "
            + dispatches + " dispatches; " + TRACE.size() + " control events");
    }
}
