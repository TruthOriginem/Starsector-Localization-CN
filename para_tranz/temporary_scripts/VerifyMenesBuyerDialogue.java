import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.CargoAPI;
import com.fs.starfarer.api.campaign.CharacterDataAPI;
import com.fs.starfarer.api.campaign.StoryPointActionDelegate;
import com.fs.starfarer.api.characters.MutableCharacterStatsAPI;
import com.fs.starfarer.api.impl.campaign.rulecmd.SetStoryOption.StoryOptionParams;
import com.fs.starfarer.api.util.MutableValue;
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
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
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

/** Full-table Windows RC9 dispatch, starting at the Menes banquet vault entrance. */
public final class VerifyMenesBuyerDialogue {
    private static final String CLICK = "DialogOptionSelected", INTERCEPT = "FireAllIntercept";
    private static final String FIRST = "BFFImpBuyerHubOpts", NEXT = "BFFImpBuyerHub2Opts";
    private static final String OPT = "bffi_mpBuyer", RID = "BFFImpBuyer";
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
        final MutableValue credits = new MutableValue(1_000_000f);
        final InteractionDialogAPI dialog;
        final String story = OPT + "ConArroyo";
        StoryPointActionDelegate confirmation;
        boolean disabled, smallFont;
        int points, creditMessages, tooltips, repRequests;

        Scene(String name, boolean member, boolean commission, int colonies, boolean horus, boolean arroyo, int sp) {
            TRACE.add("scene:" + name);
            points = sp;
            for (var scope : List.of("global", "player", "market", "faction", "personFaction")) {
                mem.put(scope, new Memory());
            }
            mem.put("local", local);
            mem.put("entity", entity);
            set("global", "$bffi_intendToBeBuyer", true);
            set("global", "$jethroName", "JethroFixture");
            set("global", "$metArroyo", arroyo);
            set("player", "$isLeagueMember", member);
            set("player", "$fcm_faction", commission ? "persean" : "independent");
            set("player", "$numColonies", colonies);
            set("player", "$gotYaribayCredentials", horus);
            set("player", "$ethosLiar", 0);
            var panel = VerifyAddTextSmall.proxy(TextPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "setFontSmallInsignia" -> { check(!smallFont, "nested small font"); smallFont = true; yield null; }
                case "setFontInsignia" -> { check(smallFont, "unexpected font reset"); smallFont = false; yield null; }
                case "highlightInLastPara" -> { check(smallFont, "highlight outside credits"); yield null; }
                case "addParagraph", "addPara" -> {
                    check(a[0] instanceof String, m.toString());
                    if (smallFont) {
                        ++creditMessages;
                        TRACE.add("credit-ui:" + (int) credits.get());
                    } else paragraphs.add((String) a[0]);
                    yield null;
                }
                default -> throw new AssertionError(m);
            });
            var options = VerifyAddTextSmall.proxy(OptionPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "clearOptions" -> {
                    menu.clear(); confirmation = null; disabled = false; TRACE.add("clear"); yield null;
                }
                case "addOption" -> {
                    var id = (String) a[1];
                    var label = (String) a[0];
                    check(publishers.stream().flatMap(r -> r.getOptions().stream())
                        .anyMatch(o -> o.id.equals(id) && (o.text.equals(label) || tokens(o.text).equals(label))),
                        "unexpected option: " + id + " " + label);
                    check(menu.put(id, label) == null, "duplicate menu option: " + id);
                    TRACE.add("add:" + id);
                    yield null;
                }
                case "setTooltip" -> {
                    check((OPT + "ConChurchA").equals(a[0]) && a[1] instanceof String s && !s.isBlank(), m.toString());
                    ++tooltips;
                    TRACE.add("tooltip:" + a[0]);
                    yield null;
                }
                case "setEnabled" -> {
                    check(story.equals(a[0]) && Boolean.FALSE.equals(a[1]) && points == 0, m.toString());
                    disabled = true;
                    TRACE.add("disabled:" + a[0]);
                    yield null;
                }
                case "addOptionTooltipAppender" -> {
                    check(story.equals(a[0]) && a[1] != null, m.toString());
                    TRACE.add("story-tooltip:" + a[0]);
                    yield null;
                }
                case "addOptionConfirmation" -> {
                    check(story.equals(a[0]), m.toString());
                    confirmation = (StoryPointActionDelegate) a[1];
                    TRACE.add("story-confirmation:" + a[0]);
                    yield null;
                }
                case "setStoryOptionParams" -> {
                    var params = (StoryOptionParams) a[1];
                    check(story.equals(a[0]) && story.equals(params.optionId) && params.numPoints == 1
                        && "bffi_conArroyo".equals(params.bonusXPID) && a[2] == confirmation
                        && "ui_char_spent_story_point".equals(params.soundId)
                        && "Told Menes Yaribay that Rayan Arroyo is financing your purchase of the fake relic"
                            .equals(params.logText), "wrong story parameters");
                    TRACE.add("story-params:" + a[0] + ":1:bffi_conArroyo:ui_char_spent_story_point");
                    yield null;
                }
                default -> throw new AssertionError(m);
            });
            dialog = VerifyAddTextSmall.proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getTextPanel" -> panel;
                case "getOptionPanel" -> options;
                case "getInteractionTarget" -> null;
                case "makeStoryOption" -> {
                    check(story.equals(a[0]) && a[1].equals(1) && a[2].equals(1f)
                        && "ui_char_spent_story_point".equals(a[3]), m.toString());
                    TRACE.add("make-story:" + story);
                    yield null;
                }
                case "addOptionSelectedText" -> {
                    check(story.equals(a[0]) && Boolean.TRUE.equals(a[1]), m.toString());
                    TRACE.add("story-preconfirm:" + story);
                    yield null;
                }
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
                    check(a[3] == mem && List.of(FIRST, NEXT, RID + "Hub3Opts").contains(trigger)
                        && trigger.equals(entity.getString("$fireAllTrigger")), "wrong FireAll: " + trigger);
                    @SuppressWarnings("unchecked") var found = (List<RuleAPI>) all.invoke(null, a);
                    record("all:" + trigger + ":", found);
                    yield found;
                }
                case "performTokenReplacement" -> tokens((String) a[1]);
                default -> throw new AssertionError(m);
            });
            var menes = VerifyAddTextSmall.proxy(PersonAPI.class, (p, m, a) -> {
                check(m.getName().equals("getId"), m.toString());
                return "menes_yaribay";
            });
            var people = VerifyAddTextSmall.proxy(ImportantPeopleAPI.class, (p, m, a) -> {
                check(m.getName().equals("getPerson") && a[0].equals("menes_yaribay"), m.toString());
                return menes;
            });
            var cargo = VerifyAddTextSmall.proxy(CargoAPI.class, (p, m, a) -> {
                check(m.getName().equals("getCredits"), m.toString()); return credits;
            });
            var fleet = VerifyAddTextSmall.proxy(CampaignFleetAPI.class, (p, m, a) -> {
                check(m.getName().equals("getCargo"), m.toString()); return cargo;
            });
            var character = VerifyAddTextSmall.proxy(CharacterDataAPI.class, (p, m, a) -> {
                check(m.getName().equals("getMemoryWithoutUpdate"), m.toString()); return mem.get("player");
            });
            var stats = VerifyAddTextSmall.proxy(MutableCharacterStatsAPI.class, (p, m, a) -> {
                check(m.getName().equals("getStoryPoints"), m.toString()); return points;
            });
            Global.setSector(VerifyAddTextSmall.proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getRules" -> rules;
                case "getImportantPeople" -> people;
                case "getPlayerFleet" -> fleet;
                case "getCharacterData" -> character;
                case "getPlayerStats" -> stats;
                case "adjustPlayerReputation" -> {
                    var envelope = (RepActionEnvelope) a[0];
                    var impact = (CustomRepImpact) envelope.param;
                    check(a[1] == menes && envelope.action == RepActions.CUSTOM
                        && envelope.textPanel == panel && envelope.withMessage
                        && impact.limit == RepLevel.FRIENDLY && Math.abs(impact.delta - .01f) < .00001f,
                        "wrong reputation service request");
                    ++repRequests;
                    TRACE.add("rep-service:menes_yaribay:FRIENDLY:1");
                    yield new ReputationAdjustmentResult(impact.delta);
                }
                default -> throw new AssertionError(m);
            }));
        }

        String tokens(String value) {
            return value.replace("$global.jethroName", mem.get("global").getString("$jethroName"))
                .replace("$playerName", "CaptainFixture").replace("$playerHisOrHer", "their");
        }

        void record(String label, List<RuleAPI> rules) {
            var ids = rules.stream().map(RuleAPI::getId).toList();
            for (var id : ids) check(rows.has(id), "unexpected rule: " + id);
            publishers.addAll(rules);
            TRACE.add(label + ids);
        }

        void set(String scope, String key, Object value) { mem.get(scope).set(key, value, 0f); }

        void start() throws Exception {
            fire("bffi_mpEnterVault", "Start");
            for (var suffix : List.of("0", "1", "2", "3", "3b", "4")) click(suffix, suffix);
        }

        void click(String suffix, String... expected) throws Exception {
            var option = OPT + suffix;
            check(menu.containsKey(option), "unavailable click: " + option + " / " + menu.keySet());
            if (story.equals(option)) {
                check(confirmation != null && !disabled && points == 1, "story-point option unavailable");
                confirmation.preConfirm();
                --points; // Fixture for the UI payment boundary, not the campaign spending engine.
                confirmation.confirm();
                TRACE.add("story-fixture-spent:1");
            }
            fire(option, expected);
        }

        void fire(String option, String... expected) throws Exception {
            TRACE.add("click:" + option);
            ++clicks;
            set("local", "$option", option);
            winners.clear(); paragraphs.clear(); publishers.clear();
            check(FireBest.fire(null, dialog, mem, CLICK), "no native dispatch: " + option);
            var want = java.util.Arrays.stream(expected).map(s -> RID + s).toList();
            check(winners.equals(want), "unexpected winners for " + option + ": " + winners);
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
                check(expectedBodies.put(id, tokens(body)) == null, "duplicate body publisher: " + id);
            }
            var rendered = new ArrayList<String>();
            for (var actual : paragraphs) {
                var id = expectedBodies.entrySet().stream().filter(e -> e.getValue().equals(actual))
                    .map(Map.Entry::getKey).findFirst().orElseThrow(
                        () -> new AssertionError("unexpected paragraph for " + option + ": " + actual
                            + " / " + expectedBodies));
                expectedBodies.remove(id);
                rendered.add(id);
                if (targets.contains(id)) {
                    var prior = BODIES.put(id, actual);
                    check(prior == null || prior.equals(actual), "inconsistent repeat: " + id);
                }
            }
            check(expectedBodies.isEmpty() && !smallFont, "missing actual paragraphs: " + expectedBodies);
            TRACE.add("body-order:" + rendered);
            TRACE.add("menu:" + menu.keySet());
            for (var scope : List.of("local", "entity", "global", "player", "market")) {
                var state = new TreeMap<String, Object>();
                var memory = mem.get(scope);
                for (var key : memory.getKeys()) state.put(key, memory.get(key));
                TRACE.add(scope + ":" + state);
            }
        }

        void absent(String... suffixes) {
            for (var suffix : suffixes) check(!menu.containsKey(OPT + suffix), "should not publish " + suffix);
            TRACE.add("blocked:" + List.of(suffixes));
        }

        void flag(String scope, String key) {
            check(mem.get(scope).getBoolean(key), "wrong flag: " + scope + ":" + key);
        }

        void arguments(int expected) {
            check(local.getInt("$buyerArgsMade") == expected, "wrong argument count: " + local.get("$buyerArgsMade"));
        }

        void offer(String win) throws Exception {
            click("Credits700k", "Offer700k");
            click("Credits800k", win, "Offer800kJeffReact");
            flag("local", "$offered800k");
            click("Veracity2", "Veracity2");
        }

        void hub() throws Exception {
            click("WhoSold", "WhoSold");
            absent("WhoSold");
            click("WhoSold2", "WhoSold2");
            absent("WhoSold2");
            for (var step : List.of("NeedTested", "NeedTested2", "NeedTested3")) click(step, step);
            arguments(0);
            absent("ConChurch", "ConChurchA", "CallRaid");
        }

        void deposit(int amount, int args, boolean finish) throws Exception {
            var branch = "Hub3OptDep" + amount + "k";
            if (finish) click("Hub3Dep" + amount + "k", branch, "Hub3OptDepDone", "Hub3Sum4out");
            else click("Hub3Dep" + amount + "k", branch, "Hub3OptDepDone");
            check(credits.get() == 1_000_000 - amount * 1000 && creditMessages == 1
                && mem.get("player").getInt("$credits") == (int) credits.get(), "wrong deposit accounting");
            flag("local", "$madeArgDeposit");
            arguments(args);
            absent("Hub3Dep200k", "Hub3Dep225k", "Hub3Dep250k");
        }
    }

    private static void scenarios() throws Exception {
        var independent = new Scene("independent", false, false, 0, true, false, 0);
        independent.start();
        independent.offer("Offer800k");
        independent.hub();
        independent.absent("Hub3OptDemarch", "Hub3OptCommission", "ConArroyo", "Hub3Dep225k", "Hub3Dep250k");
        independent.deposit(200, 1, false);
        independent.click("Hub3OptHorus", "Hub3OptHorus");
        independent.flag("player", "$toldMenesYaribayAboutHorusCredentials");
        independent.arguments(2);
        independent.absent("Hub3OptHorus");
        independent.click("ConChurch", "ConChurch1");
        independent.click("ConChurchB", "ConChurch1backOff");
        independent.arguments(2);
        independent.flag("local", "$madeArgChurch");
        independent.absent("ConChurch");
        check(independent.tooltips == 1 && independent.menu.containsKey(OPT + "ConChurchA"), "missing retry tooltip");
        independent.click("Hub3OptE2", "Hub3OptE2");
        independent.click("Hub3OptE3", "Hub3OptE3", "Hub3Sum4out");
        independent.arguments(3);
        check(independent.menu.containsKey("bffi_buyerSumOut2"), "missing closeout option");

        var commission = new Scene("Persean commission, not a member", false, true, 0, false, true, 1);
        commission.start();
        commission.offer("Offer800kleague");
        commission.flag("local", "$offered900k");
        commission.hub();
        commission.absent("Hub3OptHorus", "Hub3OptDemarch");
        check(commission.menu.containsKey(OPT + "Hub3Dep200k"), "also expected the 200k offer");
        commission.click("Hub3OptCommission", "Hub3OptCommission");
        commission.flag("local", "$madeArgCommission");
        commission.click("ConArroyo", "Hub3OptArroyo");
        commission.flag("player", "$toldMenesYaribayArroyoBacksGlovePurchase");
        check(commission.mem.get("player").getInt("$ethosLiar") == 1 && commission.points == 0, "wrong story state");
        commission.absent("ConArroyo", "Hub3OptCommission");
        commission.deposit(225, 3, true);

        var member = new Scene("Persean member", true, true, 0, false, true, 0);
        member.start();
        member.offer("Offer800kdemarch");
        member.flag("local", "$offered900k");
        member.hub();
        member.absent("Hub3OptCommission");
        check(member.menu.containsKey(OPT + "ConArroyo") && member.disabled, "zero-point option must be disabled");
        member.click("Hub3OptDemarch", "Hub3OptDemarch");
        member.flag("local", "$madeArgDemarch");
        member.arguments(1);

        var colony = new Scene("independent colony executive", false, false, 1, false, false, 0);
        colony.start();
        colony.click("Credits1m", "OfferMillion", "Veracity2");
        check(colony.repRequests == 1, "missing native reputation call");
        colony.flag("local", "$madeOffer");
        colony.hub();
        colony.absent("Hub3Dep200k", "Hub3Dep225k", "Veracity");
        colony.click("Hub3OptDemarch", "Hub3OptDemarchB");
        colony.flag("local", "$madeArgDemarch");
        colony.deposit(250, 2, false);
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 4, "usage: <rules root> <oracle> <trace> <bodies>");
        VerifyAddTextSmall.bootParser();
        Global.setSettings(VerifyAddTextSmall.proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "isDevMode", "getBoolean" -> false;
            case "getCurrentState" -> com.fs.starfarer.api.GameState.TITLE;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getColor" -> Color.WHITE;
            case "getBonusXP" -> { check("bffi_conArroyo".equals(a[0]), m.toString()); yield 1f; }
            default -> throw new AssertionError(m);
        }));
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
        scenarios();
        check(targets.size() == 20 && BODIES.keySet().equals(new java.util.TreeSet<>(targets)),
            "target coverage: " + BODIES.keySet());
        Files.writeString(Path.of(args[2]), new JSONArray(TRACE).toString(2) + "\n");
        Files.writeString(Path.of(args[3]), new JSONObject(BODIES).toString(2) + "\n");
        System.out.println("PASS " + BODIES.size() + " target bodies; " + clicks + " dispatch entries; "
            + TRACE.size() + " control events");
    }
}
