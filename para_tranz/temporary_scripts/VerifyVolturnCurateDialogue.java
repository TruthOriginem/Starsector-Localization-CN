import com.fs.starfarer.api.FactoryAPI;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.RepLevel;
import com.fs.starfarer.api.campaign.ReputationActionResponsePlugin.ReputationAdjustmentResult;
import com.fs.starfarer.api.characters.ImportantPeopleAPI;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.impl.campaign.CoreReputationPlugin.CustomRepImpact;
import com.fs.starfarer.api.impl.campaign.CoreReputationPlugin.RepActionEnvelope;
import com.fs.starfarer.api.impl.campaign.CoreReputationPlugin.RepActions;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.VisualPanelAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.graphics.SpriteAPI;
import com.fs.starfarer.api.impl.SharedUnlockData;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireAll;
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
import java.util.TreeMap;
import org.json.JSONArray;
import org.json.JSONObject;

/** Full-table Windows RC9 dispatch, starting after Standfast is introduced. */
public final class VerifyVolturnCurateDialogue {
    private static final String CLICK = "DialogOptionSelected", INTERCEPT = "FireAllIntercept";
    private static final String FIRST = "LPPVolturnCurateResponses1", NEXT = "LPPVolturnCurateResponses2";
    private static final String OPT = "lpp_volturn", RID = "lppVolturn";
    private static final List<String> TRACE = new ArrayList<>();
    private static final Map<String, String> BODIES = new TreeMap<>();
    private static JSONObject rows;
    private static List<String> targets;
    private static Method best, all;
    private static int clicks;

    private static void check(boolean ok, String message) {
        VerifyAddTextSmall.check(ok, message);
    }

    private static final class Scene {
        final MemoryAPI local = new Memory(), entity = new Memory();
        final Map<String, MemoryAPI> mem = new HashMap<>();
        final Map<String, String> menu = new LinkedHashMap<>();
        final List<String> winners = new ArrayList<>(), paragraphs = new ArrayList<>();
        final List<RuleAPI> publishers = new ArrayList<>();
        final List<String> illustrations = new ArrayList<>();
        final InteractionDialogAPI dialog;

        Scene(boolean diktat) throws Exception {
            TRACE.add("scene:" + (diktat ? "Diktat commission" : "independent visitor"));
            for (var scope : List.of("global", "player", "market", "faction", "personFaction")) {
                mem.put(scope, new Memory());
            }
            mem.put("local", local);
            mem.put("entity", entity);
            set("player", "$fcm_faction", diktat ? "sindrian_diktat" : "independent");
            set("player", "$metStandfast", true);
            for (var name : List.of("Cynical", "Atheistic", "Agnostic")) set("player", "$luddicAttitude" + name, 0);
            var panel = VerifyAddTextSmall.proxy(TextPanelAPI.class, (p, m, a) -> {
                check(m.getName().equals("addParagraph") && a[0] instanceof String, m.toString());
                paragraphs.add((String) a[0]);
                return null;
            });
            var options = VerifyAddTextSmall.proxy(OptionPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "clearOptions" -> { menu.clear(); TRACE.add("clear"); yield null; }
                case "addOption" -> {
                    var id = (String) a[1];
                    var label = (String) a[0];
                    check(id.startsWith(OPT) && publishers.stream().flatMap(r -> r.getOptions().stream())
                        .anyMatch(o -> o.id.equals(id) && o.text.equals(label)), "unexpected option: " + id + " " + label);
                    check(menu.put(id, label) == null, "duplicate menu option: " + id);
                    TRACE.add("add:" + id);
                    yield null;
                }
                default -> throw new AssertionError(m);
            });
            var visual = VerifyAddTextSmall.proxy(VisualPanelAPI.class, (p, m, a) -> {
                switch (m.getName()) {
                    case "hideFirstPerson" -> TRACE.add("visual:hideFirstPerson");
                    case "showImagePortion" -> {
                        check(a[0].equals("illustrations"), "not a shrine illustration");
                        illustrations.add((String) a[1]);
                        TRACE.add("visual:" + a[1]);
                    }
                    default -> throw new AssertionError(m);
                }
                return null;
            });
            dialog = VerifyAddTextSmall.proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getTextPanel" -> panel;
                case "getOptionPanel" -> options;
                case "getVisualPanel" -> visual;
                case "getInteractionTarget" -> null;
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
                        check(trigger.equals(CLICK) && rule != null, "missing click winner");
                        winners.add(rule.getId());
                        record("best:", List.of(rule));
                    }
                    yield rule;
                }
                case "getAllMatching" -> {
                    var trigger = (String) a[1];
                    check(a[3] == mem && List.of(FIRST, NEXT, NEXT + "SD").contains(trigger)
                        && trigger.equals(entity.getString("$fireAllTrigger")), "wrong FireAll: " + trigger);
                    @SuppressWarnings("unchecked") var found = (List<RuleAPI>) all.invoke(null, a);
                    record("all:" + trigger + ":", found);
                    yield found;
                }
                case "performTokenReplacement" -> {
                    var value = (String) a[1];
                    check(!value.contains("$"), "out-of-scope token replacement: " + value);
                    yield value;
                }
                default -> throw new AssertionError(m);
            });
            var standfast = VerifyAddTextSmall.proxy(PersonAPI.class, (p, m, a) -> {
                check(m.getName().equals("getId"), m.toString());
                return "standfast";
            });
            var people = VerifyAddTextSmall.proxy(ImportantPeopleAPI.class, (p, m, a) -> {
                check(m.getName().equals("getPerson") && a[0].equals("standfast"), m.toString());
                return standfast;
            });
            Global.setSector(VerifyAddTextSmall.proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getRules" -> rules;
                case "getImportantPeople" -> people;
                case "adjustPlayerReputation" -> {
                    var envelope = (RepActionEnvelope) a[0];
                    var impact = (CustomRepImpact) envelope.param;
                    check(diktat && a[1] == standfast && envelope.action == RepActions.CUSTOM
                        && envelope.textPanel == panel && envelope.withMessage
                        && impact.limit == RepLevel.SUSPICIOUS && Math.abs(impact.delta + .1f) < .00001f,
                        "wrong reputation service request");
                    TRACE.add("rep-service:standfast:SUSPICIOUS:-10");
                    yield new ReputationAdjustmentResult(impact.delta);
                }
                default -> throw new AssertionError(m);
            }));
        }

        void record(String label, List<RuleAPI> rules) {
            var ids = rules.stream().map(RuleAPI::getId).toList();
            for (var id : ids) check(rows.has(id), "unexpected rule: " + id);
            publishers.addAll(rules);
            TRACE.add(label + ids);
        }

        void set(String scope, String key, Object value) { mem.get(scope).set(key, value, 0f); }

        void start() {
            check(FireAll.fire(RID + "ShrineFirstVisit3a", dialog, mem, FIRST), "no native opening menu");
            check(paragraphs.isEmpty(), "opening publisher is not menu-only");
            TRACE.add("menu:" + menu.keySet());
        }

        void click(String suffix, String... expected) throws Exception {
            var option = OPT + suffix;
            check(menu.containsKey(option), "unavailable click: " + option + " / " + menu.keySet());
            TRACE.add("click:" + option);
            ++clicks;
            set("local", "$option", option);
            winners.clear(); paragraphs.clear(); publishers.clear();
            check(FireBest.fire(null, dialog, mem, CLICK), "no native dispatch: " + option);
            var want = java.util.Arrays.stream(expected).map(s -> RID + s).toList();
            check(winners.equals(want), "unexpected winners for " + option + ": " + winners);
            int index = 0;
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
                // Compare the table oracle independently, then require the actual
                // UI call to receive the exact native parsed body, whitespace included.
                check(body.trim().equals(cell.trim()), "parser changed body content: " + id);
                check(index < paragraphs.size() && body.equals(paragraphs.get(index)),
                    "unexpected paragraph for " + id + " at " + option + ": " + paragraphs);
                if (targets.contains(id)) {
                    var prior = BODIES.put(id, paragraphs.get(index));
                    check(prior == null || prior.equals(body), "inconsistent repeat: " + id);
                }
                index++;
            }
            check(index == paragraphs.size(), "extra paragraph(s) at " + option + ": " + paragraphs);
            TRACE.add("menu:" + menu.keySet());
            for (var scope : List.of("local", "entity", "global", "player", "market")) {
                var state = new TreeMap<String, Object>();
                var memory = mem.get(scope);
                for (var key : memory.getKeys()) state.put(key, memory.get(key));
                TRACE.add(scope + ":" + state);
            }
        }

        void curate(String suffix) throws Exception { click("Curate" + suffix, "Curate" + suffix); }

        void absent(String... suffixes) {
            for (var suffix : suffixes) check(!menu.containsKey(OPT + suffix), "should not publish " + suffix);
            TRACE.add("blocked:" + List.of(suffixes));
        }

        void flag(String scope, String key, boolean expected) {
            check(mem.get(scope).getBoolean(key) == expected, "wrong flag: " + scope + ":" + key);
        }
    }

    private static void independent() throws Exception {
        var s = new Scene(false);
        s.start();
        s.absent("CurateSDReport", "CurateAskInsurgency", "CurateAskInsurgencySD");
        s.curate("AskArmed");
        s.absent("CurateAskArmed", "CurateAskInsurgencySD");
        s.curate("AskInsurgency");
        s.curate("AskInsurgency2");
        s.flag("global", "$lpp_askedVolturnCurateAboutInsurgency", true);
        s.absent("CurateAskInsurgency", "CurateAskInsurgencySD");
        s.curate("AskBlessing");
        s.flag("global", "$lpp_receivedVolturnCurateBlessing", true);
        s.absent("CurateAskBlessing");
        s.curate("AskSeeShrine");
        s.click("ShrineFirstVisit4", "ShrineFirstVisit4");
        check(s.illustrations.equals(List.of("volturn_shrine")), "wrong independent shrine");
        s.absent("CurateAreYouPath", "CurateChurchThink", "CurateIsJustCandle", "ShrineFirstLeave1");
        s.curate("Confirmed");
        s.curate("ChurchThink");
        s.curate("Troubling");
        s.click("CurateTroubleShrine", "CurateTroublingShrine");
        s.flag("player", "$heardRumorsAboutCruor", true);
        s.click("CurateAreYouPath", "CurateLuddicPath");
        s.click("CurateCandle", "CurateLightTheCandle");
        s.curate("IsJustCandle");
        for (var name : List.of("Atheistic", "Cynical")) {
            check(s.mem.get("player").getInt("$luddicAttitude" + name) == 1, "missing attitude: " + name);
        }
        s.click("CurateWindow", "ShrineWindow");
        s.absent("CurateWindow", "CurateAreYouPath", "CurateIsJustCandle");
        check(s.menu.containsKey(OPT + "ShrineFirstLeave1"), "missing leave option");
    }

    private static void diktat() throws Exception {
        var s = new Scene(true);
        s.start();
        s.curate("SDReport");
        s.absent("CurateSDReport");
        s.curate("AskArmed");
        s.absent("CurateAskInsurgency");
        s.curate("AskInsurgencySD");
        s.flag("global", "$lpp_askedVolturnCurateAboutInsurgency", true);
        s.click("CurateAskBlessing", "CurateAskBlessingSD");
        s.flag("global", "$lpp_receivedVolturnCurateBlessing", false);
        s.absent("CurateAskBlessing");
        s.click("CurateAskPilgrim", "CurateAskPilgrimSD", "CurateAskSeeShrineSD");
        s.curate("SeeShrineSDjustDoIt");
        s.click("ShrineFirstVisit4", "ShrineFirstVisit4SD");
        check(s.illustrations.equals(List.of("volturn_shrine_fake")), "wrong Diktat shrine");
        s.absent("CurateConfirmed", "CurateCandle", "CurateSDcriticism", "CurateSDstubborn");
        s.click("CurateSDdisappointing", "CurateSDdisappointing", "CurateSDhumble");
        s.curate("SDcriticism");
        s.click("CurateSDchurch", "CurateSDcriticism2");
        s.curate("SDcompromise");
        s.curate("SDaccepted");
        s.curate("SDstubborn");
        s.flag("player", "$heardRumorsAboutCruor", true);
        s.absent("CurateSDdisappointing", "CurateSDcriticism", "CurateSDstubborn");
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 4, "usage: <rules root> <oracle> <trace> <bodies>");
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
                check(a.length == 2 && a[0].equals("illustrations")
                    && List.of("volturn_shrine", "volturn_shrine_fake").contains(a[1]), m.toString());
                yield sprite;
            }
            default -> throw new AssertionError(m);
        }));
        Global.setFactory(VerifyAddTextSmall.proxy(FactoryAPI.class, (p, m, a) -> {
            check(m.getName().equals("createCargo"), m.toString());
            return null;
        }));
        var field = SharedUnlockData.class.getDeclaredField("instance");
        field.setAccessible(true);
        field.set(null, new SharedUnlockData() {
            @Override public boolean reportPlayerAwareOfIllustration(String id, boolean save) {
                TRACE.add("codex-fixture:" + id + ":" + save);
                return false;
            }
            @Override public void saveIfNeeded() {}
        });
        var oracle = new JSONObject(Files.readString(Path.of(args[1])));
        rows = oracle.getJSONObject("rows");
        var ids = oracle.getJSONArray("targets");
        var targetList = new ArrayList<String>();
        for (int i = 0; i < ids.length(); ++i) targetList.add(ids.getString(i));
        targets = List.copyOf(targetList);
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
        independent();
        diktat();
        check(targets.size() == 21 && BODIES.keySet().equals(new java.util.TreeSet<>(targets)),
            "target coverage: " + BODIES.keySet());
        Files.writeString(Path.of(args[2]), new JSONArray(TRACE).toString(2) + "\n");
        Files.writeString(Path.of(args[3]), new JSONObject(BODIES).toString(2) + "\n");
        System.out.println("PASS " + BODIES.size() + " target bodies; " + clicks + " clicks; "
            + TRACE.size() + " control events");
    }
}
