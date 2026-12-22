import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.campaign.rules.Memory;
import com.fs.starfarer.campaign.rules.Rules;
import com.fs.util.C;
import java.awt.Color;
import java.lang.reflect.Method;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeSet;
import org.json.JSONArray;
import org.json.JSONObject;

/** Actual RC9 loader/matchers and rule commands; UI and campaign starting state are fixtures. */
public final class VerifySentinelDialogue {
    private static final String CLICK = "DialogOptionSelected", INTERCEPT = "FireAllIntercept";
    private static final String ID = "PKSentinel", OPT = "pk_sentinel";
    private static final Map<String, Integer> BUCKETS = Map.of(
        CLICK, 6546, INTERCEPT, 1, ID + "HubOptionsCheck", 5, ID + "HubOptions", 10,
        ID + "HubQuestions", 8, ID + "HubConfront", 11);
    private static final Set<String> COVERED = new TreeSet<>();
    private static final List<String> TRACE = new ArrayList<>();
    private static final List<String> BODIES = new ArrayList<>();
    private static Method best, all;
    private static JSONObject expect;
    private static Set<String> targets;

    private static void check(boolean ok, String context) {
        VerifyAddTextSmall.check(ok, context);
    }

    private static String substitute(String text) {
        var actual = text.replace("$playerSirOrMadam", "TEST-SIR")
            .replace("$PlayerSirOrMadam", "TEST-SIR")
            .replace("$PlayerName", "TEST-NAME").replace("$playerName", "TEST-NAME")
            .replace("$shipOrFleet", "TEST-SHIP");
        check(!actual.contains("$"), "unmodeled display token: " + text);
        return actual;
    }

    private static final class Scene {
        final Map<String, MemoryAPI> mem = new HashMap<>();
        final Map<String, Boolean> menu = new LinkedHashMap<>();
        final List<String> matches = new ArrayList<>(), text = new ArrayList<>();
        List<RuleAPI> publishers = List.of();
        final InteractionDialogAPI dialog;

        Scene(String name, boolean trust, boolean commission, int crew) {
            TRACE.add("scene:" + name);
            for (var scope : List.of("local", "entity", "global", "player", "market", "faction", "personFaction")) {
                mem.put(scope, new Memory());
            }
            set("local", "$gainedSomeTrust", trust);
            set("local", "$showedHegCommission", commission);
            set("player", "$crew", (float) crew);
            if (commission) set("player", "$fcm_faction", "hegemony");
            set("entity", "$option", "wrong-scope");
            var panel = VerifyAddTextSmall.proxy(TextPanelAPI.class, (p, m, a) -> {
                check(m.getName().equals("addParagraph") && a[0] instanceof String, "text API: " + m);
                text.add((String) a[0]);
                return null;
            });
            var options = VerifyAddTextSmall.proxy(OptionPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "clearOptions" -> { menu.clear(); TRACE.add("clear"); yield null; }
                case "addOption" -> {
                    String id = (String) a[1], shown = (String) a[0];
                    check(id.startsWith(OPT), "out-of-family option " + id);
                    check(publishers.stream().flatMap(r -> r.getOptions().stream())
                        .anyMatch(opt -> opt.id.equals(id) && substitute(opt.text).equals(shown)),
                        "wrong display for " + id + ": " + shown);
                    menu.put(id, true);
                    TRACE.add("add:" + id);
                    yield null;
                }
                case "removeOption" -> { menu.remove(a[0]); TRACE.add("remove:" + a[0]); yield null; }
                case "setEnabled" -> {
                    if (menu.containsKey(a[0])) menu.put((String) a[0], (Boolean) a[1]);
                    TRACE.add("enabled:" + a[0] + ":" + a[1]);
                    yield null;
                }
                case "setTooltip" -> { TRACE.add("tooltip:" + a[0] + ":" + a[1]); yield null; }
                default -> throw new AssertionError("unmodeled option API " + m);
            });
            dialog = VerifyAddTextSmall.proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getTextPanel" -> panel;
                case "getOptionPanel" -> options;
                case "getInteractionTarget" -> null;
                default -> throw new AssertionError("unmodeled dialog API " + m);
            });
            var rules = VerifyAddTextSmall.proxy(RulesAPI.class, (p, m, a) -> {
                check(a.length >= 4 && a[3] == mem, "memory scopes rebound: " + m);
                String trigger = (String) a[1];
                return switch (m.getName()) {
                    case "getBestMatching" -> {
                        check(trigger.equals(CLICK) || trigger.equals(INTERCEPT), "unexpected best " + trigger);
                        var winner = (RuleAPI) best.invoke(null, a);
                        if (trigger.equals(CLICK)) {
                            check(winner != null, "no click winner");
                            record("best:", List.of(winner));
                        } else {
                            check(winner == null, "unplanned global intercept");
                        }
                        yield winner;
                    }
                    case "getAllMatching" -> {
                        check(!trigger.equals(CLICK) && !trigger.equals(INTERCEPT) && BUCKETS.containsKey(trigger),
                            "out-of-scope FireAll: " + trigger);
                        check(trigger.equals(mem.get("entity").getString("$fireAllTrigger")), "wrong callback scope");
                        @SuppressWarnings("unchecked") var active = (List<RuleAPI>) all.invoke(null, a);
                        record("all:" + trigger + ":", active);
                        yield active;
                    }
                    case "performTokenReplacement" -> substitute((String) a[1]);
                    default -> throw new AssertionError("unmodeled rules API " + m);
                };
            });
            Global.setSector(VerifyAddTextSmall.proxy(SectorAPI.class, (p, m, a) -> {
                check(m.getName().equals("getRules"), "campaign side effect " + m);
                return rules;
            }));
        }

        void record(String label, List<RuleAPI> rules) {
            var ids = rules.stream().map(RuleAPI::getId).toList();
            for (var id : ids) check(expect.has(id), "out-of-family winner: " + id);
            matches.addAll(ids);
            publishers = rules;
            TRACE.add(label + ids);
        }
        void set(String scope, String key, Object value) { mem.get(scope).set(key, value, 0f); }
        void state(String key, boolean expected) {
            boolean flag = mem.get("local").getBoolean("$" + key);
            check(flag == expected, "wrong local flag " + key + ": " + flag);
            TRACE.add("flag:" + key + ":" + flag);
        }
        void option(String suffix, Boolean expected) {
            check(Objects.equals(menu.get(OPT + suffix), expected), "wrong menu " + suffix + "=" + expected + ": " + menu);
            TRACE.add("menu:" + suffix + ":" + expected);
        }
        // The only seeded click is the already-open audience's first Continue.
        // All subsequent clicks must have been published and enabled by RC9 itself.
        void start() throws Exception {
            fire("2", "pkSentinel2");
            fire("3", "pkSentinel3");
            fire("4", "pkSentinel4");
        }
        void fire(String action, String... winners) throws Exception {
            var id = OPT + action;
            check(action.equals("2") || Boolean.TRUE.equals(menu.get(id)), "unavailable click " + id + ": " + menu);
            set("local", "$option", id);
            int before = matches.size(), beforeText = text.size();
            check(FireBest.fire(null, dialog, mem, CLICK), "no handler " + id);
            var selected = matches.subList(before, matches.size());
            int prev = -1;
            for (var expected : winners) {
                var exact = expected.startsWith("pkSentinel") ? expected : ID + expected;
                int pos = selected.indexOf(exact);
                check(pos > prev && (prev != -1 || pos == 0),
                    "wrong selection/order: wanted " + exact + " for " + id + ", got " + selected);
                prev = pos;
            }
            var expectedBodies = new ArrayList<String>();
            var bodyIds = new ArrayList<String>();
            for (var winner : selected) {
                var wanted = expect.getJSONObject(winner).getString("text").trim();
                if (wanted.isEmpty()) continue;
                check(!wanted.contains("\nOR\n"), "unexpected alternative " + winner);
                expectedBodies.add(substitute(wanted));
                bodyIds.add(winner);
            }
            var actual = text.subList(beforeText, text.size());
            check(expectedBodies.equals(actual), "body mismatch " + id + " expected=" + expectedBodies + ", got=" + actual);
            for (int i = 0; i < bodyIds.size(); ++i) {
                var winner = bodyIds.get(i);
                if (targets.contains(winner)) {
                    COVERED.add(winner);
                    BODIES.add(winner + ": " + actual.get(i));
                }
            }
        }
    }

    private static void questions() throws Exception {
        var cold = new Scene("ordinary audience / vague danger", false, false, 200);
        cold.start();
        cold.option("HubConfront", null);
        cold.fire("HubQuestions", "HubQuestionsInA");
        cold.fire("AskProtocols", "AskProtocols"); cold.option("AskProtocols", null);
        cold.fire("AskWhereFrom", "AskWhereFromNotTrust");
        cold.fire("AskWhereFrom2", "AskWhereFromNotTrust2");
        cold.option("AskDangerVague", true); cold.option("AskDangerSpecific", null);
        cold.fire("AskDangerVague", "AskDangerVague");
        cold.fire("AskDangerVague2", "AskDangerVague2"); cold.state("saidDanger", true);
        cold.fire("AskAboutStarships", "AskAboutStarships");
        cold.fire("AskStayHere", "StayHere"); cold.option("HubQuestions", null);

        var trusted = new Scene("prior trust / medical offer only", true, false, 200);
        trusted.start();
        trusted.fire("HubQuestions", "HubQuestionsInB");
        trusted.fire("AskWhereFrom", "AskWhereFromTrust");
        trusted.fire("AskWhereFrom2", "AskWhereFromTrust2");
        trusted.fire("AskAboutStarships", "AskAboutStarshipsTrust"); trusted.state("moreToIt", true);
        trusted.fire("AskStayHere", "StayHereTrust"); trusted.state("offerToTakeMedicalCasesMade", true);
        trusted.fire("HubReturn", "HubReturn"); trusted.option("HubMedicalCases", true);

        var heg = new Scene("commission / specific danger / 199 crew", true, true, 199);
        heg.start(); heg.option("LeaveCrew", false);
        heg.fire("HubQuestions", "HubQuestionsInC");
        heg.fire("AskWhereFrom", "AskWhereFromTrust"); heg.fire("AskWhereFrom2", "AskWhereFromTrust2");
        heg.fire("AskAboutStarships", "AskAboutStarshipsHeg");
        heg.fire("AskAboutStarships2", "AskAboutStarshipsHeg2");
        heg.fire("AskAboutStarships3", "AskAboutStarshipsHeg3"); heg.state("gotAIWarfleetStory", true);
        heg.option("AskDangerVague", null); heg.option("AskDangerSpecific", true);
        heg.fire("AskDangerSpecific", "AskDangerSpecific");
        heg.fire("AskDangerSpecific2", "AskDangerSpecific2"); heg.state("saidDanger", true);
    }

    private static void confrontation() throws Exception {
        var gantry = new Scene("gantry only / published return", false, false, 200);
        gantry.set("global", "$pk_exploredSentinelGantry", true);
        gantry.start(); gantry.fire("HubConfront", "HubConfInA");
        gantry.fire("AskGantry", "ConfrontGantry", "ConfrontGantryOutA");
        gantry.state("confrontedAboutGantry", true); gantry.option("AskGantry", null);
        gantry.fire("HubReturn", "HubReturn"); gantry.option("HubConfront", null);

        for (int profile = 0; profile < 3; ++profile) {
            boolean trust = profile != 0, heg = profile == 2;
            var s = new Scene("gantry + planetkiller + fleet / profile " + profile, trust, heg, 200);
            s.set("global", "$pk_exploredSentinelGantry", true);
            s.set("global", "$pk_recovered", true);
            s.set("player", "$encounteredPKDefenderFleet", true);
            s.set("global", "$pkCacheDefendersDefeated", heg);
            s.start();
            if (heg) s.option("LeaveCrew", true);
            s.fire("HubConfront", heg ? "HubConfInC" : trust ? "HubConfInB" : "HubConfInA");
            s.fire("AskGantry", heg ? "ConfrontGantryHegCom" : trust ? "ConfrontGantryTrust" : "ConfrontGantry",
                heg ? "ConfrontGantryOutB2" : "ConfrontGantryOutB");
            s.option("AskGantry", null);
            s.fire("FoundPK", heg ? "ConfrontPKHegCom" : trust ? "ConfrontPKTrust" : "ConfrontPK");
            if (heg) s.fire("FoundPKHegCom2", "ConfrontPKHegCom2");
            s.state("confrontedAboutPK", true);
            s.fire("FoundYourFleet", heg ? "ConfrontAIFleetHegCom" : trust ? "ConfrontAIFleetTrust" : "ConfrontAIFleet");
            if (heg) s.fire("FoundYourFleetHegCom2", "ConfrontAIFleetHegCom2");
            s.state("confrontedAboutAIFleet", true);
            s.option(heg ? "FoundFleetAI" : "HubConfront", heg ? true : null);
        }
    }

    public static void main(String[] args) throws Exception {
        VerifyAddTextSmall.bootParser();
        Global.setSettings(VerifyAddTextSmall.proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "isDevMode", "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getColor" -> Color.WHITE;
            default -> throw new AssertionError(m);
        }));
        var input = new JSONObject(Files.readString(Path.of(args[1])));
        expect = input.getJSONObject("rows");
        var wanted = input.getJSONArray("targets");
        targets = new TreeSet<>();
        for (int i = 0; i < wanted.length(); ++i) targets.add(wanted.getString(i));
        C.Object().Õ00000(Path.of(args[0]).toString());
        Rules.class.getMethod("o00000", String.class, Class.forName("com.fs.starfarer.loading.ResourceLoaderState"))
            .invoke(null, "data/campaign/rules.csv", null);
        var sig = new Class<?>[] {String.class, String.class, InteractionDialogAPI.class, Map.class};
        best = Rules.class.getMethod("o00000", sig);
        all = Rules.class.getMethod("Ò00000", sig);
        for (var e : BUCKETS.entrySet()) {
            check(Rules.o00000(e.getKey()).size() == e.getValue(), "full RC9 bucket " + e.getKey());
        }
        questions();
        confrontation();
        var missing = new TreeSet<>(targets); missing.removeAll(COVERED);
        check(targets.size() == 28 && missing.isEmpty(), "coverage missing " + missing);
        Files.writeString(Path.of(args[2]), new JSONArray(TRACE).toString(2) + "\n");
        Files.writeString(Path.of(args[3]), new JSONArray(BODIES).toString(2) + "\n");
        System.out.println("PASS " + COVERED.size() + " target bodies; 7 scenarios; " + TRACE.size() + " control events");
    }
}
