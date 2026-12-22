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
public final class VerifyAdonyaDialogue {
    private static final String CLICK = "DialogOptionSelected", INTERCEPT = "FireAllIntercept";
    private static final String OPT = "adonya_";
    private static final Map<String, Integer> BUCKETS = Map.of(
        CLICK, 6546, INTERCEPT, 1, "PopulateOptions", 371,
        "AdonyaOptions", 7, "PickGreeting", 231);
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

        Scene(String name) {
            TRACE.add("scene:" + name);
            for (var scope : List.of("local", "entity", "global", "player", "market", "faction", "personFaction")) {
                mem.put(scope, new Memory());
            }
            set("local", "$id", "adonya_coureuse");
            set("entity", "$option", "wrong-scope");
            var panel = VerifyAddTextSmall.proxy(TextPanelAPI.class, (p, m, a) -> {
                switch (m.getName()) {
                    case "addParagraph" -> {
                        check(a[0] instanceof String, "text API: " + m);
                        text.add((String) a[0]);
                    }
                    case "highlightInLastPara" -> {
                        var phrases = List.of((String[]) a[0]);
                        check(phrases.equals(List.of("traverse the Gates")),
                            "unexpected highlight: " + phrases);
                        check(text.get(text.size() - 1).contains(phrases.get(0)),
                            "missing English highlight in held body");
                        TRACE.add("highlight:" + phrases);
                    }
                    default -> throw new AssertionError("unmodeled text API " + m);
                }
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
        void state(String scope, String key, boolean expected) {
            boolean flag = mem.get(scope).getBoolean("$" + key);
            check(flag == expected, "wrong flag " + scope + ":" + key + ": " + flag);
            TRACE.add("flag:" + scope + ":" + key + ":" + flag);
        }
        void option(String suffix, Boolean expected) {
            check(Objects.equals(menu.get(OPT + suffix), expected), "wrong menu " + suffix + "=" + expected + ": " + menu);
            TRACE.add("menu:" + suffix + ":" + expected);
        }
        // Probe the unmodified full game's matching for the initial comms option.
        // Only its option is put in our fixture; unrelated PopulateOptions scripts
        // and the prior NPC portrait rendering are not invoked.
        RuleAPI opening(boolean expected) throws Exception {
            @SuppressWarnings("unchecked")
            var matching = (List<RuleAPI>) all.invoke(null, null, "PopulateOptions", dialog, mem);
            var rows = matching.stream().filter(r -> r.getId().equals("adonyaAboutScyllaOpt")).toList();
            check(rows.size() == (expected ? 1 : 0), "opening match: " + rows.size());
            TRACE.add("opening:" + expected);
            return expected ? rows.get(0) : null;
        }
        void start() throws Exception {
            opening(false);
            set("global", "$gaATG_missionCompleted", true);
            var r = opening(true);
            set("local", "$id", "wrong-person");
            opening(false);
            set("local", "$id", "adonya_coureuse");
            var options = r.getOptions();
            check(options.size() == 1 && options.get(0).id.equals("adonya_aboutScylla1"),
                "opening option changed");
            menu.put(options.get(0).id, true);
            fire("aboutScylla1", "adonyaAboutScylla1");
        }
        void fire(String action, String... winners) throws Exception {
            var id = OPT + action;
            check(Boolean.TRUE.equals(menu.get(id)), "unavailable click " + id + ": " + menu);
            set("local", "$option", id);
            int before = matches.size(), beforeText = text.size();
            check(FireBest.fire(null, dialog, mem, CLICK), "no handler " + id);
            var selected = matches.subList(before, matches.size());
            // FireAll publishers are also recorded. Filter to actual click winners.
            var clicks = selected.stream().filter(r -> !r.startsWith("adonyaOpt")
                && !r.startsWith("adonyaMoreHolosOut")).toList();
            check(clicks.equals(List.of(winners)), "wrong click winner/order for " + id + ": " + clicks);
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

    private static void conversation() throws Exception {
        for (var branch : List.of("a", "b", "c")) {
            var s = new Scene("call about Scylla / response " + branch);
            s.start();
            s.option("notFleet", true);
            s.option("outA", null);
            s.option("outB", true);
            if (!branch.equals("b")) {
                s.fire("notFleet", "adonyaNotFleet");
                s.state("local", "toldNotFleet", true);
                s.option("notFleet", null);
            }
            s.fire("tell", "adonyaTell", "adonyaTell2");
            s.fire("tell3", "adonyaTell3");
            s.state("global", "talkedtoAdonyaAfterGAATG", true);
            s.opening(false);
            s.fire("tell4" + branch, "adonyaTell4" + branch, "adonyaTell5");
            s.state("local", "didTell", true);
            s.option("tell", null);
            s.option("outA", true);
            s.option("outB", true);
            s.option("importantToFind2", null);
            if (branch.equals("a")) {
                s.fire("moreHolos", "adonyaMoreHolos");
                s.state("local", "moreHolos", true);
                s.option("moreHolos", null);
            }
            if (branch.equals("c")) {
                s.fire("importantToFind", "adonyaImportantToFind");
                s.state("local", "saidImportant", true);
                s.option("importantToFind", null);
                s.option("importantToFind2", true);
                s.fire("importantToFind2", "adonyaImportantToFind2");
                s.state("local", "saidImportant2", true);
                s.state("global", "knowSiyavongIsLookingForSyZal", true);
                s.option("importantToFind2", null);
            }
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
        conversation();
        var missing = new TreeSet<>(targets); missing.removeAll(COVERED);
        check(targets.size() == 10 && missing.isEmpty(), "coverage missing " + missing);
        Files.writeString(Path.of(args[2]), new JSONArray(TRACE).toString(2) + "\n");
        Files.writeString(Path.of(args[3]), new JSONArray(BODIES).toString(2) + "\n");
        System.out.println("PASS " + COVERED.size() + " target bodies; 3 scenarios; " + TRACE.size() + " control events");
    }
}
