import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.InteractionDialogImageVisual;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.CargoAPI;
import com.fs.starfarer.api.campaign.FleetDataAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.InteractionDialogPlugin;
import com.fs.starfarer.api.campaign.RuleBasedDialog;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.VisualPanelAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.Option;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireAll;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.campaign.Relationship;
import com.fs.starfarer.campaign.rules.Memory;
import com.fs.starfarer.campaign.rules.Rules;
import com.fs.util.C;
import java.awt.Color;
import java.io.InputStream;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Isolated RC9 native probe for #9806 (YaribayFollowupNotDone$options -> not_loaded).
 * Verifies full 10,627-rule load, absence of YaribayFollowupNotDone across all buckets,
 * empty options on HorusPostGAATGnoDealNag, and real PickGreeting -> PopulateOptions ->
 * convOptionLeave / convOptionLeavePolite -> convEnd / convEndPolite exit flows.
 */
public final class VerifyYaribayFollowupNotDoneNative {
    private static final String RULES_REL = "data/campaign/rules.csv";
    private static final String PICK_GREET = "PickGreeting";
    private static final String POP = "PopulateOptions";
    private static final String PICK_OPT = "DialogOptionSelected";
    private static final int EXPECTED_RULE_COUNT = 10627;

    private static final Set<String> POP_FOCUS = Set.of(
            "HorusPostGAATGnoDealNag",
            "YaribayDaudFollowup",
            "HorusTalkAboutFortunaOption",
            "HorusTalkAboutReynardOption",
            "convOptionLeave",
            "convOptionLeavePolite",
            "DEVYaribayOptions"
    );

    private static Method nativeBest;
    private static Method nativeAll;

    private static void check(boolean ok, String msg) {
        if (!ok) throw new AssertionError(msg);
    }

    private static void eq(Object actual, Object expected, String msg) {
        if (!Objects.equals(actual, expected)) {
            throw new AssertionError(msg + ": got=" + actual + ", expected=" + expected);
        }
    }

    private static String idOf(RuleAPI r) {
        return r == null ? "none" : r.getId();
    }

    private static List<String> optionSummaries(RuleAPI r) {
        List<String> out = new ArrayList<>();
        for (Option o : r.getOptions()) {
            out.add(o.order + ":" + o.id + ":" + o.text);
        }
        return out;
    }

    private static final class Scene {
        final String name;
        final Map<String, MemoryAPI> mem = new LinkedHashMap<>();
        final Map<String, String> menu = new LinkedHashMap<>();
        final List<String> shortcuts = new ArrayList<>();
        final List<String> paragraphs = new ArrayList<>();
        final List<String> trace = new ArrayList<>();
        final Map<String, List<String>> matchedPopRuns = new LinkedHashMap<>();
        final Relationship rel = new Relationship(null);
        final InteractionDialogAPI dialog;
        PersonAPI activePerson;
        int notifyActivePersonChangedCount = 0;
        boolean postEndPopulateFired = false;
        int popRunIndex = 0;

        Scene(String name) {
            this.name = name;
            for (String s : List.of(
                    "local", "entity", "global", "player", "market", "faction",
                    "personFaction", "person", "target", "sourceMarket", "ship")) {
                mem.put(s, new Memory());
            }

            activePerson = VerifyAddTextSmall.proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> mem.get("local").getString("$id");
                case "getRelToPlayer" -> rel;
                case "getMarket" -> null;
                case "getMemoryWithoutUpdate", "getMemory" -> mem.get("person");
                default -> throw new AssertionError("unmodeled PersonAPI: " + m);
            });

            var target = VerifyAddTextSmall.proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getActivePerson" -> activePerson;
                case "setActivePerson" -> {
                    activePerson = (PersonAPI) a[0];
                    trace.add("setActivePerson:" + (activePerson == null ? "null" : activePerson.getId()));
                    yield null;
                }
                case "getCustomInteractionDialogImageVisual" -> (InteractionDialogImageVisual) null;
                case "getMarket", "getFaction", "getBattle" -> null;
                case "getMemoryWithoutUpdate", "getMemory" -> mem.get("entity");
                default -> throw new AssertionError("unmodeled SectorEntityToken: " + m);
            });

            var visual = VerifyAddTextSmall.proxy(VisualPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "showPersonInfo" -> {
                    trace.add("visual:showPersonInfo");
                    yield null;
                }
                case "showImageVisual", "showFleetInfo" -> {
                    trace.add("visual:" + m.getName());
                    yield null;
                }
                default -> throw new AssertionError("unmodeled VisualPanelAPI: " + m);
            });

            var text = VerifyAddTextSmall.proxy(TextPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "addParagraph" -> {
                    String s = (String) a[0];
                    paragraphs.add(s);
                    trace.add("addParagraph:" + paragraphs.size());
                    yield null;
                }
                case "setFontInsignia", "setFontVictor", "setFontSmallInsignia" -> null;
                default -> throw new AssertionError("unmodeled TextPanelAPI: " + m);
            });

            var opts = VerifyAddTextSmall.proxy(OptionPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "clearOptions" -> {
                    menu.clear();
                    trace.add("clearOptions");
                    yield null;
                }
                case "hasOption" -> menu.containsKey(a[0]);
                case "addOption" -> {
                    String caption = (String) a[0];
                    String oid = (String) a[1];
                    check(menu.put(oid, caption) == null, name + ": duplicate option " + oid);
                    trace.add("addOption:" + oid);
                    yield null;
                }
                case "setShortcut" -> {
                    String entry = a[0] + ":" + a[1];
                    shortcuts.add(entry);
                    trace.add("setShortcut:" + entry);
                    yield null;
                }
                case "setEnabled", "setTooltip" -> {
                    trace.add(m.getName() + ":" + a[0]);
                    yield null;
                }
                default -> throw new AssertionError("unmodeled OptionPanelAPI: " + m);
            });

            var plugin = (InteractionDialogPlugin) Proxy.newProxyInstance(
                    InteractionDialogPlugin.class.getClassLoader(),
                    new Class<?>[] {InteractionDialogPlugin.class, RuleBasedDialog.class},
                    (p, m, a) -> switch (m.getName()) {
                        case "notifyActivePersonChanged" -> {
                            notifyActivePersonChangedCount++;
                            if (activePerson == null) {
                                mem.get("local").set("$isPerson", false, 0f);
                                mem.get("local").unset("$id");
                            }
                            trace.add("notifyActivePersonChanged");
                            yield null;
                        }
                        case "updateMemory" -> {
                            trace.add("updateMemory");
                            yield null;
                        }
                        default -> throw new AssertionError("unmodeled RuleBasedDialog: " + m);
                    });

            dialog = VerifyAddTextSmall.proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getOptionPanel" -> opts;
                case "getTextPanel" -> text;
                case "getVisualPanel" -> visual;
                case "getInteractionTarget" -> target;
                case "getPlugin" -> plugin;
                case "setOptionColor" -> {
                    trace.add("setOptionColor:" + a[0]);
                    yield null;
                }
                default -> throw new AssertionError("unmodeled InteractionDialogAPI: " + m);
            });

            var rules = VerifyAddTextSmall.proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getAllMatching" -> {
                    String trigger = (String) a[1];
                    List<RuleAPI> selected;
                    if (trigger.equals(POP)) {
                        popRunIndex++;
                        if (activePerson == null) {
                            postEndPopulateFired = true;
                        }
                        // Evaluate real parsed RC9 Condition objects on POP_FOCUS
                        // (full 371-rule PopulateOptions invokes unrelated HA_CMD/BarCMD/mission plugins).
                        selected = new ArrayList<>();
                        for (var r : Rules.o00000(POP)) {
                            if (!POP_FOCUS.contains(r.getId())) continue;
                            boolean ok = true;
                            for (var cond : r.getConditions()) {
                                if (!cond.isTrueFor(r.getId(), dialog, mem)) {
                                    ok = false;
                                    break;
                                }
                            }
                            if (ok) selected.add(r);
                        }
                        List<String> ids = selected.stream().map(RuleAPI::getId).toList();
                        matchedPopRuns.put("run" + popRunIndex, ids);
                        trace.add("getAllMatching:" + trigger + ":" + ids);
                    } else {
                        @SuppressWarnings("unchecked")
                        List<RuleAPI> all = (List<RuleAPI>) nativeAll.invoke(null, a[0], trigger, dialog, mem);
                        selected = all;
                        List<String> ids = selected.stream().map(RuleAPI::getId).toList();
                        trace.add("getAllMatching:" + trigger + ":" + ids);
                    }
                    yield selected;
                }
                case "getBestMatching" -> {
                    String trigger = (String) a[1];
                    var hit = (RuleAPI) nativeBest.invoke(null, a[0], trigger, dialog, mem);
                    trace.add("getBestMatching:" + trigger + ":" + idOf(hit));
                    yield hit;
                }
                case "performTokenReplacement" -> {
                    String raw = (String) a[1];
                    String out = raw;
                    for (String k : List.of("$titlePL", "$TitlePL")) {
                        if (mem.get("local").contains(k)) {
                            out = out.replace(k, mem.get("local").getString(k));
                        }
                    }
                    yield out;
                }
                default -> throw new AssertionError("unmodeled RulesAPI: " + m);
            });

            var emptyCargo = VerifyAddTextSmall.proxy(CargoAPI.class, (p, m, a) -> {
                Class<?> rt = m.getReturnType();
                if (rt == float.class) return 0f;
                if (rt == int.class) return 0;
                if (rt == boolean.class) return false;
                if (rt == List.class) return List.of();
                return null;
            });

            var playerFleet = VerifyAddTextSmall.proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getCargo" -> emptyCargo;
                case "getFleetData" -> VerifyAddTextSmall.proxy(FleetDataAPI.class, (p2, m2, a2) -> List.of());
                default -> {
                    Class<?> rt = m.getReturnType();
                    if (rt == float.class) yield 0f;
                    if (rt == int.class) yield 0;
                    if (rt == boolean.class) yield false;
                    if (rt == List.class) yield List.of();
                    yield null;
                }
            });

            Global.setSector(VerifyAddTextSmall.proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getRules" -> rules;
                case "getPlayerFleet" -> playerFleet;
                default -> throw new AssertionError("unmodeled SectorAPI: " + m);
            }));
        }

        Scene put(String scope, String key, Object val) {
            mem.get(scope).set(key, val, 0f);
            return this;
        }

        RuleAPI matchBest(String trigger) throws Exception {
            return (RuleAPI) nativeBest.invoke(null, null, trigger, dialog, mem);
        }

        void fireBest(String trigger) {
            check(FireBest.fire(null, dialog, mem, trigger), name + ": FireBest failed for " + trigger);
        }

        void fireAll(String trigger) {
            FireAll.fire(null, dialog, mem, trigger);
        }

        String selectOption(String oid, String expectedRule) throws Exception {
            check(menu.containsKey(oid), name + ": unpublished option " + oid);
            put("local", "$option", oid);
            var hit = matchBest(PICK_OPT);
            eq(idOf(hit), expectedRule, name + ": dispatch " + oid);
            int before = paragraphs.size();
            fireBest(PICK_OPT);
            check(paragraphs.size() > before, name + ": expected paragraph after " + oid);
            return paragraphs.get(before);
        }
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 5,
                "usage: <mode: stock|baseline|candidate> <rules_csv> <expected_rules_jar> <out_json> <scratch_dir>");
        String mode = args[0];
        Path rulesCsv = Path.of(args[1]).toRealPath();
        Path expectedJar = Path.of(args[2]).toRealPath();
        Path outJson = Path.of(args[3]).toAbsolutePath();
        Path scratchRoot = Path.of(args[4]).toAbsolutePath();

        eq(Path.of(Rules.class.getProtectionDomain().getCodeSource().getLocation().toURI()).toRealPath(),
                expectedJar, "Rules jar provenance");

        VerifyAddTextSmall.bootParser();
        Global.setSettings(VerifyAddTextSmall.proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "isDevMode", "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt", "getCodeFor" -> 1;
            case "getColor" -> Color.GRAY;
            default -> throw new AssertionError("unmodeled SettingsAPI: " + m);
        }));

        Path isolated = scratchRoot.resolve("isolated-data");
        Files.createDirectories(isolated.resolve(RULES_REL).getParent());
        Files.copy(rulesCsv, isolated.resolve(RULES_REL), StandardCopyOption.REPLACE_EXISTING);

        C.Object().Õ00000(isolated.toString());
        if (!"stock".equals(mode)) {
            var loading = Class.forName("com.fs.starfarer.loading.LoadingUtils");
            loading.getDeclaredMethod("fossic$readCampaignRulesText", InputStream.class, String.class);
        }
        Rules.class.getMethod("o00000", String.class, Class.forName("com.fs.starfarer.loading.ResourceLoaderState"))
                .invoke(null, RULES_REL, null);
        nativeBest = Rules.class.getMethod("o00000", String.class, String.class, InteractionDialogAPI.class, Map.class);
        nativeAll = Rules.class.getMethod("Ò00000", String.class, String.class, InteractionDialogAPI.class, Map.class);

        Field byTriggerField = Rules.class.getDeclaredField("ô00000");
        byTriggerField.setAccessible(true);
        @SuppressWarnings("unchecked")
        Map<String, java.util.Collection<RuleAPI>> byTrigger =
                (Map<String, java.util.Collection<RuleAPI>>) byTriggerField.get(null);

        Map<String, RuleAPI> allLoaded = new LinkedHashMap<>();
        for (var bucket : byTrigger.values()) {
            for (RuleAPI r : bucket) {
                check(allLoaded.put(r.getId(), r) == null, "Duplicate rule id: " + r.getId());
            }
        }
        eq(allLoaded.size(), EXPECTED_RULE_COUNT, "Total loaded RC9 rule count");
        check(!allLoaded.containsKey("YaribayFollowupNotDone"),
                "Retired rule YaribayFollowupNotDone must not load in any bucket");
        for (var r : Rules.o00000(POP)) {
            boolean mentionsHorus = r.getConditions() != null
                    && r.getConditions().stream().anyMatch(c -> String.valueOf(c).contains("horus_yaribay"));
            if (mentionsHorus) {
                for (Option o : r.getOptions()) {
                    check(!"cutCommLink".equals(o.id) && !"cutCommLinkPolite".equals(o.id),
                            "Horus-specific PopulateOptions rule must not own cutCommLink: " + r.getId());
                }
            }
        }

        RuleAPI nagRule = allLoaded.get("HorusPostGAATGnoDealNag");
        check(nagRule != null, "HorusPostGAATGnoDealNag missing");
        check(nagRule.getOptions().isEmpty(), "HorusPostGAATGnoDealNag options must parse as empty");
        RuleAPI leaveRule = allLoaded.get("convOptionLeave");
        RuleAPI leavePoliteRule = allLoaded.get("convOptionLeavePolite");
        check(leaveRule != null && leavePoliteRule != null, "Generic leave rules missing");

        boolean expectZh = !"stock".equals(mode);
        String expectedLeaveOpt = expectZh ? "100.0:cutCommLink:切断通讯链接" : "100.0:cutCommLink:Cut the comm link";
        String expectedPoliteOpt = expectZh ? "100.0:cutCommLinkPolite:切断通讯链接" : "100.0:cutCommLinkPolite:Cut the comm link";
        eq(optionSummaries(leaveRule), List.of(expectedLeaveOpt), "convOptionLeave parsed option");
        eq(optionSummaries(leavePoliteRule), List.of(expectedPoliteOpt), "convOptionLeavePolite parsed option");

        Map<String, Object> sceneResults = new LinkedHashMap<>();

        // Scene 1: Standard leave (HorusGreetingDefault -> PopulateOptions -> HorusPostGAATGnoDealNag + convOptionLeave -> convEnd)
        Scene s1 = new Scene("horus-nag-standard-leave")
                .put("local", "$id", "horus_yaribay")
                .put("local", "$isPerson", true)
                .put("local", "$hasMarket", true)
                .put("local", "$menuState", "main")
                .put("global", "$gaATG_returnWithDeal", true)
                .put("player", "$metDaud", true);
        eq(idOf(s1.matchBest(PICK_GREET)), "HorusGreetingDefault", "Scene 1 PickGreeting");
        s1.fireBest(PICK_GREET);
        eq(s1.paragraphs.size(), 2, "Scene 1 greeting + nag paragraphs");
        check(s1.matchedPopRuns.get("run1").contains("HorusPostGAATGnoDealNag"), "Scene 1 nag matched");
        check(s1.matchedPopRuns.get("run1").contains("convOptionLeave"), "Scene 1 convOptionLeave matched");
        check(!s1.matchedPopRuns.get("run1").contains("convOptionLeavePolite"), "Scene 1 polite leave absent");
        eq(s1.mem.get("local").getBoolean("$buggedAboutNoDeal"), true, "Scene 1 cooldown set");
        eq(s1.mem.get("local").getExpire("$buggedAboutNoDeal"), 3f, "Scene 1 cooldown 3 days");
        String leaveCap = s1.menu.get("cutCommLink");
        eq(leaveCap, expectZh ? "切断通讯链接" : "Cut the comm link", "Scene 1 leave caption");
        eq(s1.shortcuts, List.of("cutCommLink:1"), "Scene 1 shortcut");

        // Second PopulateOptions in same convo: nag blocked by cooldown, convOptionLeave remains
        s1.fireAll(POP);
        check(!s1.matchedPopRuns.get("run2").contains("HorusPostGAATGnoDealNag"), "Scene 1 cooldown suppresses repeat nag");
        check(s1.matchedPopRuns.get("run2").contains("convOptionLeave"), "Scene 1 convOptionLeave persists");
        String endText1 = s1.selectOption("cutCommLink", "convEnd");
        eq(endText1, expectZh ? "你切断了通讯链接。" : "You cut the comm link.", "Scene 1 convEnd text");
        check(s1.activePerson == null && s1.notifyActivePersonChangedCount == 1 && s1.postEndPopulateFired,
                "Scene 1 EndConversation cleared active person and returned to menu");
        sceneResults.put(s1.name, Map.of(
                "greeting_winner", "HorusGreetingDefault",
                "nag_text", s1.paragraphs.get(1),
                "leave_caption", leaveCap,
                "end_rule", "convEnd",
                "end_text", endText1,
                "shortcuts", s1.shortcuts,
                "matched_pop_runs", s1.matchedPopRuns,
                "trace", s1.trace
        ));

        // Scene 2: Polite leave (HorusGreetingDefault -> PopulateOptions -> HorusPostGAATGnoDealNag + convOptionLeavePolite -> convEndPolite)
        Scene s2 = new Scene("horus-nag-polite-leave")
                .put("local", "$id", "horus_yaribay")
                .put("local", "$isPerson", true)
                .put("local", "$hasMarket", true)
                .put("local", "$menuState", "main")
                .put("local", "$cutCommLinkPolite", true)
                .put("global", "$gaATG_returnWithDeal", true)
                .put("player", "$metDaud", true);
        eq(idOf(s2.matchBest(PICK_GREET)), "HorusGreetingDefault", "Scene 2 PickGreeting");
        s2.fireBest(PICK_GREET);
        check(s2.matchedPopRuns.get("run1").contains("HorusPostGAATGnoDealNag"), "Scene 2 nag matched");
        check(s2.matchedPopRuns.get("run1").contains("convOptionLeavePolite"), "Scene 2 polite leave matched");
        check(!s2.matchedPopRuns.get("run1").contains("convOptionLeave"), "Scene 2 standard leave absent");
        String politeCap = s2.menu.get("cutCommLinkPolite");
        eq(politeCap, expectZh ? "切断通讯链接" : "Cut the comm link", "Scene 2 polite caption");
        // Note RC9 stock typo in convOptionLeavePolite script: SetShortcut cutCommLinkPolit "ESCAPE"
        eq(s2.shortcuts, List.of("cutCommLinkPolit:1"), "Scene 2 shortcut matches RC9 stock SetShortcut");
        String endText2 = s2.selectOption("cutCommLinkPolite", "convEndPolite");
        eq(endText2,
                expectZh ? "你在寒暄了几句后切断了通讯链接。" : "You cut the comm link after exchanging a few pleasantries.",
                "Scene 2 convEndPolite text");
        check(s2.activePerson == null && s2.notifyActivePersonChangedCount == 1 && s2.postEndPopulateFired,
                "Scene 2 EndConversation cleared active person and returned to menu");
        sceneResults.put(s2.name, Map.of(
                "greeting_winner", "HorusGreetingDefault",
                "polite_leave_caption", politeCap,
                "end_rule", "convEndPolite",
                "end_text", endText2,
                "shortcuts", s2.shortcuts,
                "matched_pop_runs", s2.matchedPopRuns,
                "trace", s2.trace
        ));

        // Scene 3: askoniaStandoff suppresses HorusPostGAATGnoDealNag while convOptionLeave still exits
        Scene s3 = new Scene("horus-nag-standoff-suppressed")
                .put("local", "$id", "horus_yaribay")
                .put("local", "$isPerson", true)
                .put("local", "$hasMarket", true)
                .put("local", "$menuState", "main")
                .put("global", "$gaATG_returnWithDeal", true)
                .put("player", "$metDaud", true)
                .put("global", "$askoniaStandoff", true);
        eq(idOf(s3.matchBest(PICK_GREET)), "HorusGreetingDefault", "Scene 3 PickGreeting");
        s3.fireBest(PICK_GREET);
        check(!s3.matchedPopRuns.get("run1").contains("HorusPostGAATGnoDealNag"), "Scene 3 standoff suppresses nag");
        check(s3.matchedPopRuns.get("run1").contains("convOptionLeave"), "Scene 3 convOptionLeave still active");
        String endText3 = s3.selectOption("cutCommLink", "convEnd");
        sceneResults.put(s3.name, Map.of(
                "greeting_winner", "HorusGreetingDefault",
                "end_rule", "convEnd",
                "end_text", endText3,
                "matched_pop_runs", s3.matchedPopRuns,
                "trace", s3.trace
        ));

        // Scene 4: All other HorusGreeting* PickGreeting variants route through FireAll PopulateOptions
        Map<String, String> variantWinners = new LinkedHashMap<>();
        for (String[] spec : new String[][]{
                {"HorusGreetingDefaultAgain", "again", "false", "false"},
                {"HorusGreetingKnown", "favorable", "false", "false"},
                {"HorusGreetingContact", "contact", "true", "false"},
                {"HorusGreetingContactAgain", "contact_again", "true", "true"}
        }) {
            String expectedGreet = spec[0];
            Scene sv = new Scene("variant-" + spec[1])
                    .put("local", "$id", "horus_yaribay")
                    .put("local", "$isPerson", true)
                    .put("global", "$gaATG_returnWithDeal", true)
                    .put("player", "$metDaud", true);
            if ("again".equals(spec[1])) {
                sv.put("local", "$contact_printedFirstReturnGreeting", true);
            }
            if ("favorable".equals(spec[1])) {
                sv.rel.setRel(0.30f);
            }
            if ("true".equals(spec[2])) {
                sv.put("local", "$isContact", true);
            }
            if ("true".equals(spec[3])) {
                sv.put("local", "$contact_printedFirstReturnGreeting", true);
            }
            String actualGreet = idOf(sv.matchBest(PICK_GREET));
            eq(actualGreet, expectedGreet, "Greeting variant " + spec[1]);
            sv.fireBest(PICK_GREET);
            check(sv.matchedPopRuns.get("run1").contains("HorusPostGAATGnoDealNag"),
                    expectedGreet + " triggers PopulateOptions nag");
            check(sv.matchedPopRuns.get("run1").contains("convOptionLeave"),
                    expectedGreet + " triggers convOptionLeave");
            variantWinners.put(spec[1], actualGreet);
        }
        sceneResults.put("horus-greeting-variants", variantWinners);

        Map<String, Object> report = new LinkedHashMap<>();
        report.put("mode", mode);
        report.put("rule_count", allLoaded.size());
        report.put("bucket_count", byTrigger.size());
        report.put("unloaded_rule_absent", !allLoaded.containsKey("YaribayFollowupNotDone"));
        report.put("nag_options_empty", nagRule.getOptions().isEmpty());
        report.put("nag_text", nagRule.getText());
        report.put("convOptionLeave_parsed", optionSummaries(leaveRule));
        report.put("convOptionLeavePolite_parsed", optionSummaries(leavePoliteRule));
        report.put("scenes", sceneResults);

        Files.writeString(outJson, new JSONObject(report).toString(2) + "\n", StandardCharsets.UTF_8);
        System.out.printf("PASS %s: %d rules across %d buckets, YaribayFollowupNotDone absent, "
                        + "HorusPostGAATGnoDealNag options empty, 2 exit flows verified.%n",
                mode, allLoaded.size(), byTrigger.size());
    }
}
