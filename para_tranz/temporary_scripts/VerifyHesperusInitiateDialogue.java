import com.fs.starfarer.api.FactoryAPI;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.FactionAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.VisualPanelAPI;
import com.fs.starfarer.api.campaign.econ.MarketAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.characters.ImportantPeopleAPI;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.graphics.SpriteAPI;
import com.fs.starfarer.api.impl.SharedUnlockData;
import com.fs.starfarer.api.impl.campaign.FleetInteractionDialogPluginImpl;
import com.fs.starfarer.api.impl.campaign.RuleBasedInteractionDialogPluginImpl;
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
import java.util.Set;
import java.util.TreeSet;
import org.json.JSONArray;
import org.json.JSONObject;

/** Loads the full Windows RC9 table. UI, shrine actor and codex persistence are fixtures. */
public final class VerifyHesperusInitiateDialogue {
    private static final String CLICK = "DialogOptionSelected", INTERCEPT = "FireAllIntercept";
    private static final String OPEN = "HesperusInitiateResponses", PATH = "LPPHesperusPatherReplies";
    private static final String OPT = "lpp_hesperus", RID = "lppHesperus";
    private static final Map<String, Integer> BUCKETS = Map.of(CLICK, 6546, INTERCEPT, 1, OPEN, 5, PATH, 2);
    private static final List<String> TRACE = new ArrayList<>(), BODIES = new ArrayList<>();
    private static final Set<String> COVERED = new TreeSet<>(), TARGETS = new TreeSet<>();
    private static JSONObject expected;
    private static Method best, all;

    private static void check(boolean ok, String reason) {
        VerifyAddTextSmall.check(ok, reason);
    }

    private static void seed(Class<?> type, Object instance, String name, Object value) throws Exception {
        var f = type.getDeclaredField(name);
        f.setAccessible(true);
        f.set(instance, value);
    }

    private static final class Scene {
        final Map<String, MemoryAPI> mem = new HashMap<>();
        final Map<String, String> menu = new LinkedHashMap<>();
        final List<String> matches = new ArrayList<>(), winners = new ArrayList<>(), text = new ArrayList<>();
        final List<String> allCalls = new ArrayList<>();
        final InteractionDialogAPI dialog;
        final MemoryAPI personMemory = new Memory(), entityMemory = new Memory(), factionMemory = new Memory();
        final PersonAPI person;
        PersonAPI active;
        List<RuleAPI> publishers = List.of();
        int portraits, shrineImages, unlocks;

        Scene(String name, int pather, int cynical, boolean met) throws Exception {
            TRACE.add("scene:" + name);
            for (var scope : List.of("global", "player", "market", "faction")) mem.put(scope, new Memory());
            mem.put("local", entityMemory);
            mem.put("entity", entityMemory);
            set("player", "$luddicAttitudePather", pather);
            set("player", "$luddicAttitudeCynical", cynical);
            set("player", "$metBrotherCotton", met);
            for (var attitude : List.of("Agnostic", "Faithful", "Atheistic")) {
                set("player", "$luddicAttitude" + attitude, 0);
            }
            set("market", "$hasMarket", true);
            var faction = VerifyAddTextSmall.proxy(FactionAPI.class, (p, m, a) -> {
                check(m.getName().equals("getMemory"), m.toString());
                return factionMemory;
            });
            person = VerifyAddTextSmall.proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getMemory" -> personMemory;
                case "getId" -> "initiate";
                case "getFaction" -> faction;
                default -> throw new AssertionError(m);
            });
            var market = VerifyAddTextSmall.proxy(MarketAPI.class, (p, m, a) -> {
                check(m.getName().equals("getPeopleCopy"), m.toString());
                return List.of(person);
            });
            var target = VerifyAddTextSmall.proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getActivePerson" -> active;
                case "getMemory" -> entityMemory;
                case "getMarket" -> market;
                case "setActivePerson" -> {
                    check(a[0] == person && active == null || a[0] == null && active == person, "actor transition");
                    active = (PersonAPI) a[0];
                    TRACE.add(active == null ? "person:clear" : "person:initiate");
                    yield null;
                }
                default -> throw new AssertionError(m);
            });
            var textPanel = VerifyAddTextSmall.proxy(TextPanelAPI.class, (p, m, a) -> {
                check(m.getName().equals("addParagraph") && a[0] instanceof String, m.toString());
                text.add((String) a[0]);
                return null;
            });
            var optionPanel = VerifyAddTextSmall.proxy(OptionPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "clearOptions" -> { menu.clear(); TRACE.add("clear"); yield null; }
                case "addOption" -> {
                    String id = (String) a[1], label = (String) a[0];
                    check(id.startsWith(OPT), "out-of-scope option: " + id);
                    check(publishers.stream().flatMap(r -> r.getOptions().stream())
                        .anyMatch(opt -> opt.id.equals(id) && opt.text.equals(label)), "wrong option text: " + id);
                    check(menu.put(id, label) == null, "duplicate option " + id);
                    TRACE.add("add:" + id);
                    yield null;
                }
                default -> throw new AssertionError(m);
            });
            var visualPanel = VerifyAddTextSmall.proxy(VisualPanelAPI.class, (p, m, a) -> {
                switch (m.getName()) {
                    case "showPersonInfo" -> {
                        check(a[0] == person && a[1].equals(false) && a[2].equals(false)
                            && mem.get("local") == personMemory && mem.get("personFaction") == factionMemory,
                            "portrait must follow active person's memory change");
                        ++portraits;
                        TRACE.add("visual:portrait:initiate:false:false");
                    }
                    case "showImagePortion" -> {
                        check(a[0].equals("illustrations") && a[1].equals("hesperus_shrine")
                            && active == null && mem.get("local") == entityMemory, "shrine after EndConversation");
                        ++shrineImages;
                        TRACE.add("visual:illustrations:hesperus_shrine");
                    }
                    default -> throw new AssertionError(m);
                }
                return null;
            });
            var plugin = new RuleBasedInteractionDialogPluginImpl();
            dialog = VerifyAddTextSmall.proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getTextPanel" -> textPanel;
                case "getOptionPanel" -> optionPanel;
                case "getVisualPanel" -> visualPanel;
                case "getInteractionTarget" -> target;
                case "getPlugin" -> plugin;
                default -> throw new AssertionError(m);
            });
            seed(RuleBasedInteractionDialogPluginImpl.class, plugin, "dialog", dialog);
            seed(RuleBasedInteractionDialogPluginImpl.class, plugin, "memoryMap", mem);
            var people = VerifyAddTextSmall.proxy(ImportantPeopleAPI.class, (p, m, a) -> {
                check(m.getName().equals("getData") && a[0].equals("initiate"), m.toString());
                TRACE.add("lookup:market-person:initiate");
                return null; // The actor is provided by the local market lookup.
            });
            var rules = VerifyAddTextSmall.proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getBestMatching" -> {
                    check(a[3] == mem, "unexpected memory scopes");
                    String t = (String) a[1];
                    var r = (RuleAPI) best.invoke(null, a);
                    if (t.equals(INTERCEPT)) {
                        check(r == null, "unexpected global intercept"); TRACE.add("intercept:none");
                    } else {
                        check(t.equals(CLICK) && r != null, "missing click winner: " + t);
                        winners.add(r.getId());
                        record("best:", List.of(r));
                    }
                    yield r;
                }
                case "getAllMatching" -> {
                    String t = (String) a[1];
                    check(a[3] == mem && (t.equals(OPEN) || t.equals(PATH))
                        && t.equals(entityMemory.getString("$fireAllTrigger")), "unexpected FireAll " + t);
                    @SuppressWarnings("unchecked") var found = (List<RuleAPI>) all.invoke(null, a);
                    allCalls.add(t);
                    record("all:" + t + ":", found);
                    yield found;
                }
                case "performTokenReplacement" -> {
                    String value = (String) a[1];
                    check(!value.contains("$"), "unmodeled display token " + value);
                    yield value;
                }
                default -> throw new AssertionError(m);
            });
            Global.setSector(VerifyAddTextSmall.proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getRules" -> rules;
                case "getImportantPeople" -> people;
                default -> throw new AssertionError(m);
            }));
            seed(SharedUnlockData.class, null, "instance", new SharedUnlockData() {
                @Override public boolean reportPlayerAwareOfIllustration(String id, boolean save) {
                    check(id.equals("hesperus_shrine") && save, "wrong codex unlock");
                    ++unlocks;
                    TRACE.add("codex-fixture:" + id);
                    return false;
                }
                @Override public void saveIfNeeded() {} // Never access a user's shared unlock data.
            });
            FleetInteractionDialogPluginImpl.inConversation = false;
        }

        void record(String label, List<RuleAPI> rules) {
            var ids = rules.stream().map(RuleAPI::getId).toList();
            for (var id : ids) check(expected.has(id), "out-of-scope rule: " + id);
            matches.addAll(ids);
            TRACE.add(label + ids);
            publishers = rules;
        }
        void set(String scope, String key, Object value) { mem.get(scope).set(key, value, 0f); }
        void click(String suffix, String... expectedWinners) throws Exception {
            var option = OPT + suffix;
            check(menu.containsKey(option), "unavailable click: " + option + " / " + menu.keySet());
            set("local", "$option", option);
            int m = matches.size(), w = winners.size(), t = text.size();
            check(FireBest.fire(null, dialog, mem, CLICK), "no native dispatch: " + option);
            var actualWinners = winners.subList(w, winners.size());
            check(actualWinners.equals(List.of(expectedWinners)), "unexpected winners: " + actualWinners);
            var wantedText = new ArrayList<String>();
            var bodyIds = new ArrayList<String>();
            for (var id : matches.subList(m, matches.size())) {
                var body = expected.getJSONObject(id).getString("text").trim();
                if (body.isEmpty()) continue;
                check(!body.contains("\nOR\n"), "unexpected variant: " + id);
                wantedText.add(body);
                bodyIds.add(id);
            }
            var actual = text.subList(t, text.size());
            check(wantedText.equals(actual), "wrong emitted body for " + option + ": " + actual);
            for (int i = 0; i < bodyIds.size(); ++i) {
                var id = bodyIds.get(i);
                if (TARGETS.contains(id)) {
                    COVERED.add(id);
                    BODIES.add(id + ": " + actual.get(i));
                }
            }
        }
        void menu(String... suffixes) {
            var ids = java.util.Arrays.stream(suffixes).map(s -> OPT + s).toList();
            check(menu.keySet().equals(Set.copyOf(ids)), "menu " + menu.keySet() + " expected " + ids);
            TRACE.add("menu:" + menu.keySet());
        }
        void start(boolean pather, boolean cynical) throws Exception {
            menu.put(OPT + "ShrineVisit2", "fixture starts at shrine entry option");
            click("ShrineVisit2", RID + "ShrineVisit2");
            var initial = new ArrayList<>(List.of("InitiateReplyAgnostic", "InitiateReplyFaithful", "InitiateReplyAtheistic"));
            if (pather) initial.add("InitiateReplyPather");
            if (cynical) initial.add("InitiateReplyCynical");
            menu(initial.toArray(String[]::new));
            check(active == person && portraits == 1 && shrineImages == 0 && unlocks == 0
                && allCalls.equals(List.of(OPEN)), "wrong conversation entry");
        }
        void attitude(String key, int count) {
            int actual = mem.get("player").getInt("$luddicAttitude" + key);
            check(count == actual, "wrong attitude: " + key + "=" + actual);
            TRACE.add("attitude:" + key + ":" + actual);
        }
        void radicalized(boolean expectedFlag) {
            boolean flag = mem.get("global").getBoolean("$lpp_radicalizedKnightInitiate");
            check(flag == expectedFlag, "wrong radicalization: " + flag);
            TRACE.add("radicalized:" + flag);
        }
        void ended() {
            check(active == null && mem.get("local") == entityMemory && !mem.containsKey("personFaction")
                && !FleetInteractionDialogPluginImpl.inConversation && portraits == 1
                && shrineImages == 1 && unlocks == 1, "wrong conversation exit");
        }
    }

    private static void scenarios() throws Exception {
        var blocked = new Scene("Pather and Cynical not eligible", 0, 0, false);
        blocked.start(false, false);
        for (var attitude : List.of("Agnostic", "Faithful", "Atheistic")) {
            var s = new Scene(attitude, 0, 1, false);
            s.start(false, true);
            s.click("InitiateReply" + attitude, RID + "InitiateReply" + attitude, RID + "InitiateContinue1");
            s.menu("InitiateContinue2a", "InitiateContinue2b");
            s.ended();
            check(s.allCalls.equals(List.of(OPEN)), "unexpected non-Pather FireAll");
            for (var key : List.of("Agnostic", "Faithful", "Atheistic")) s.attitude(key, key.equals(attitude) ? 1 : 0);
            s.attitude("Pather", 0);
            s.radicalized(false);
        }
        for (boolean met : List.of(false, true)) {
            for (var answer : List.of("Maybe", "Yes", "No")) {
                var s = new Scene("Cotton met=" + met + " / " + answer, 1, 0, met);
                s.start(true, false);
                s.click("InitiateReplyPather", RID + "InitiateReplyPather");
                var stem = met ? "MetCotton" : "NotMetCotton";
                s.menu("InitiateCottonMaybe", "Initiate" + stem + "Yes", "Initiate" + stem + "No");
                check(s.allCalls.equals(List.of(OPEN, PATH))
                    && s.matches.contains(RID + "InitiateReplyPather" + (met ? "A" : "B"))
                    && !s.matches.contains(RID + "InitiateReplyPather" + (met ? "B" : "A")), "A/B publisher wrong");
                s.attitude("Pather", 2);
                s.radicalized(false);
                var response = "Initiate" + (answer.equals("Maybe") ? "CottonMaybe" : stem + answer);
                s.click(response, RID + response, RID + "InitiateCottonOut");
                s.menu("ShrineWrapUp");
                s.ended();
                check(s.allCalls.equals(List.of(OPEN, PATH)), "unexpected Cotton exit FireAll");
                s.attitude("Pather", switch (answer) { case "Yes" -> 3; case "No" -> 1; default -> 2; });
                s.radicalized(answer.equals("Yes"));
            }
        }
    }

    public static void main(String[] args) throws Exception {
        VerifyAddTextSmall.bootParser();
        var sprite = VerifyAddTextSmall.proxy(SpriteAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getWidth" -> 480f;
            case "getHeight" -> 300f;
            default -> throw new AssertionError(m);
        });
        Global.setSettings(VerifyAddTextSmall.proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "isDevMode", "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getColor" -> Color.WHITE;
            case "getSprite" -> {
                check(a.length == 2 && a[0].equals("illustrations") && a[1].equals("hesperus_shrine"), m.toString());
                yield sprite;
            }
            default -> throw new AssertionError(m);
        }));
        Global.setFactory(VerifyAddTextSmall.proxy(FactoryAPI.class, (p, m, a) -> {
            check(m.getName().equals("createCargo"), m.toString());
            return null;
        }));
        var input = new JSONObject(Files.readString(Path.of(args[1])));
        expected = input.getJSONObject("rows");
        var ids = input.getJSONArray("targets");
        for (int i = 0; i < ids.length(); ++i) TARGETS.add(ids.getString(i));
        C.Object().Õ00000(Path.of(args[0]).toString());
        Rules.class.getMethod("o00000", String.class, Class.forName("com.fs.starfarer.loading.ResourceLoaderState"))
            .invoke(null, "data/campaign/rules.csv", null);
        var sig = new Class<?>[] {String.class, String.class, InteractionDialogAPI.class, Map.class};
        best = Rules.class.getMethod("o00000", sig);
        all = Rules.class.getMethod("Ò00000", sig);
        for (var e : BUCKETS.entrySet()) {
            check(Rules.o00000(e.getKey()).size() == e.getValue(), "full RC9 bucket " + e.getKey());
        }
        scenarios();
        check(TARGETS.size() == 10 && TARGETS.equals(COVERED), "target coverage " + COVERED);
        Files.writeString(Path.of(args[2]), new JSONArray(TRACE).toString(2) + "\n");
        Files.writeString(Path.of(args[3]), new JSONArray(BODIES).toString(2) + "\n");
        System.out.println("PASS " + COVERED.size() + " target bodies; 10 scenarios; " + TRACE.size() + " control events");
    }
}
