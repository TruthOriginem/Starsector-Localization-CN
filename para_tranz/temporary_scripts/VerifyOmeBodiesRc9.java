import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.InteractionDialogImageVisual;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.*;
import com.fs.starfarer.api.campaign.econ.MarketAPI;
import com.fs.starfarer.api.campaign.listeners.ListenerManagerAPI;
import com.fs.starfarer.api.campaign.rules.*;
import com.fs.starfarer.api.characters.*;
import com.fs.starfarer.api.combat.MutableStat;
import com.fs.starfarer.api.impl.campaign.CoreRuleTokenReplacementGeneratorImpl;
import com.fs.starfarer.api.impl.campaign.FleetInteractionDialogPluginImpl;
import com.fs.starfarer.api.impl.campaign.RuleBasedInteractionDialogPluginImpl;
import com.fs.starfarer.api.impl.campaign.events.OfficerManagerEvent;
import com.fs.starfarer.api.impl.campaign.rulecmd.CallEvent;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireAll;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.api.util.Misc;
import com.fs.starfarer.api.util.MutableValue;
import com.fs.starfarer.campaign.CampaignEngine;
import com.fs.starfarer.campaign.rules.Memory;
import com.fs.starfarer.campaign.rules.Rules;
import com.fs.util.C;
import com.thoughtworks.xstream.converters.reflection.SunUnsafeReflectionProvider;
import java.awt.Color;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * RC9 native verification for the 7 active ome_* bodies:
 * - Extends retired-publisher & PopulateOptionsHire / HireOptionSet branches
 * - Executes FireBest PickGreeting across all OR variants & NPC genders with real token replacement
 * - Executes FireBest DialogOptionSelected + ShowDefaultVisual + EndConversation across all 3 exit rules
 */
public final class VerifyOmeBodiesRc9 {
    static final String HIRE = "PopulateOptionsHire";
    static final String PICK = "DialogOptionSelected";
    static final String INTERCEPT = "FireAllIntercept";
    static final String GREET = "PickGreeting";
    static final String HIRE_OPT = "HireOptionSet";
    static final String ASK = "ome_askHire";
    static final String END = "ome_convEnd";
    static final String END2 = "ome_convEnd2";
    static final String SKILLS = "ome_askSkills";
    static final String GENERIC = "ome_wontHire";
    static final Color STORY = Color.CYAN;
    static final Pattern VAR_PATTERN = Pattern.compile("\\$[A-Za-z0-9_]+(?:\\.[A-Za-z0-9_]+)*");

    static final List<String> TRACE = new ArrayList<>();
    static final Map<String, Object> BODIES = new LinkedHashMap<>();
    static final Map<String, List<String>> DISPLAYS = new TreeMap<>();

    static Method best;
    static Method all;
    static RulesAPI tokenEngine;
    static JSONObject manifest;
    static JSONObject expectedOptions;
    static String mode;

    static void eq(Object actual, Object expected, String test) {
        if (!Objects.equals(actual, expected)) {
            throw new AssertionError(test + ": " + actual + " != " + expected);
        }
    }

    static void check(boolean ok, String test) {
        if (!ok) {
            throw new AssertionError(test);
        }
    }

    static String id(RuleAPI r) {
        return r == null ? "none" : r.getId();
    }

    static List<String> ids(Collection<? extends RuleAPI> list) {
        return list.stream().map(RuleAPI::getId).toList();
    }

    static List<String> jsonList(JSONArray arr) throws Exception {
        var out = new ArrayList<String>(arr.length());
        for (int i = 0; i < arr.length(); i++) {
            out.add(arr.getString(i));
        }
        return out;
    }

    static void seed(Class<?> type, Object obj, String field, Object val) throws Exception {
        Field f = type.getDeclaredField(field);
        f.setAccessible(true);
        f.set(obj, val);
    }

    static final class SeededEvent extends OfficerManagerEvent {
        SeededEvent(PersonAPI person, boolean admin) {
            (admin ? availableAdmins : available).add(new AvailableOfficer(person, "test", 5000, 1000));
        }
    }

    record OptionIn(String id, String caption) {}

    static final class Scene {
        final String kind;
        final String key;
        final boolean merc;
        final boolean admin;
        final boolean limit;
        final boolean asked;
        final boolean hireable;
        final boolean male;
        final boolean hasMarket;

        final Map<String, MemoryAPI> mem = new LinkedHashMap<>();
        final List<OptionIn> options = new ArrayList<>();
        final List<String> textParas = new ArrayList<>();
        final List<String> visualEvents = new ArrayList<>();
        final List<String> lifecycleEvents = new ArrayList<>();
        final MutableValue credits = new MutableValue(10000f);

        int callbacks;
        int shortcuts;
        int colors;
        int listeners;
        List<String> matched;
        PersonAPI activePerson;
        final PersonAPI candidate;
        final InteractionDialogImageVisual defaultImage = new InteractionDialogImageVisual("ome_default", 1, 1);
        final InteractionDialogAPI dialog;
        final OfficerManagerEvent event;

        Scene(String kind, boolean limit, boolean asked, boolean hireable) throws Exception {
            this(kind, limit, asked, hireable, true, false);
        }

        Scene(String kind, boolean limit, boolean asked, boolean hireable, boolean male, boolean hasMarket)
                throws Exception {
            this.kind = kind;
            this.limit = limit;
            this.asked = asked;
            this.hireable = hireable;
            this.male = male;
            this.hasMarket = hasMarket;
            this.merc = kind.equals("merc");
            this.admin = kind.equals("admin");
            this.key = kind + ":limit=" + limit + ":asked=" + asked + ":hireable=" + hireable
                    + ":male=" + male + ":market=" + hasMarket;
            for (String s : List.of(
                    "local", "entity", "global", "player", "market",
                    "faction", "personFaction", "person", "target", "sourceMarket", "ship")) {
                mem.put(s, new Memory());
            }
            var l = mem.get("local");
            l.set("$id", "candidate", 0);
            l.set("$isMercenary", merc, 0);
            l.set("$ome_isAdmin", admin, 0);
            l.set("$ome_hireable", hireable, 0);
            l.set("$askedSkills", asked, 0);
            l.set("$ome_adminTier", admin ? 1 : 0, 0);
            l.set("$postId", merc ? "mercenary" : admin ? "freelanceAdmin" : "officer_for_hire", 0);
            if (hasMarket) {
                l.set("$hasMarket", true, 0);
            }

            var candidateName = male
                    ? new FullName("Alex", "Vance", FullName.Gender.MALE)
                    : new FullName("Elena", "Reyes", FullName.Gender.FEMALE);
            candidate = person("candidate", candidateName, male, merc, null);
            activePerson = candidate;

            var playerName = new FullName("Captain", "Fixture", FullName.Gender.MALE);
            var playerPerson = person("player", playerName, true, false, null);

            var stat = new MutableStat(1f);
            var stats = VerifyAddTextSmall.proxy(MutableCharacterStatsAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getOfficerNumber", "getAdminNumber" -> stat;
                default -> throw new AssertionError("unmodeled stat " + m);
            });
            var commander = person("commander", new FullName("Cmdr", "Fixture", FullName.Gender.MALE), true, false, stats);
            var hiredMerc = officer(person("hiredMerc", new FullName("Hired", "Merc", FullName.Gender.MALE), true, true, null), true);
            var hiredNormal = officer(person("hiredNormal", new FullName("Hired", "Off", FullName.Gender.FEMALE), false, false, null), true);

            var playerFleetData = VerifyAddTextSmall.proxy(FleetDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getOfficersCopy" -> limit && !admin ? List.of(hiredMerc, hiredNormal) : List.of(hiredMerc);
                case "getMembersListCopy" -> List.of();
                default -> throw new AssertionError("unmodeled fleet data " + m);
            });
            var cargo = VerifyAddTextSmall.proxy(CargoAPI.class, (p, m, a) -> {
                eq(m.getName(), "getCredits", "cargo credits endpoint");
                return credits;
            });
            var playerFleet = VerifyAddTextSmall.proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getCommander" -> commander;
                case "getFleetData" -> playerFleetData;
                case "getCargo" -> cargo;
                case "getName" -> "Fixture Fleet";
                case "getLocation" -> new org.lwjgl.util.vector.Vector2f();
                case "getFlagship" -> null;
                default -> throw new AssertionError("unmodeled fleet " + m);
            });
            var charData = VerifyAddTextSmall.proxy(CharacterDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getAdmins" -> admin && limit
                        ? List.of(person("existingAdmin", new FullName("Old", "Admin", FullName.Gender.MALE), true, false, null))
                        : List.of();
                case "getName" -> "Captain Fixture";
                case "getPerson" -> playerPerson;
                case "getHonorific" -> null;
                case "getMemoryWithoutUpdate" -> mem.get("player");
                default -> throw new AssertionError("unmodeled charData " + m);
            });
            var lm = VerifyAddTextSmall.proxy(ListenerManagerAPI.class, (p, m, a) -> {
                eq(m.getName(), "addListener", "event registration path");
                check(a[0] instanceof OfficerManagerEvent, "wrong listener");
                listeners++;
                return null;
            });
            var textPanel = VerifyAddTextSmall.proxy(TextPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "addPara", "addParagraph" -> {
                    textParas.add((String) a[0]);
                    yield null;
                }
                default -> throw new AssertionError("unmodeled text panel " + m);
            });
            var visualPanel = VerifyAddTextSmall.proxy(VisualPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "showPersonInfo" -> {
                    check(a[0] == candidate && Boolean.FALSE.equals(a[1]), "unexpected showPersonInfo");
                    visualEvents.add("showPersonInfo:" + ((PersonAPI) a[0]).getId());
                    yield null;
                }
                case "showImageVisual" -> {
                    check(a[0] == defaultImage, "unexpected showImageVisual");
                    visualEvents.add("showImageVisual:default");
                    yield null;
                }
                default -> throw new AssertionError("unmodeled visual panel " + m);
            });
            var optionPanel = VerifyAddTextSmall.proxy(OptionPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "clearOptions" -> {
                    options.clear();
                    lifecycleEvents.add("clear");
                    yield null;
                }
                case "addOption" -> {
                    options.add(new OptionIn((String) a[1], (String) a[0]));
                    lifecycleEvents.add("add:" + a[1]);
                    yield null;
                }
                case "setShortcut" -> {
                    eq(Arrays.asList(a), List.of(END, 1, false, false, false, true), "native Escape shortcut");
                    shortcuts++;
                    lifecycleEvents.add("shortcut:" + END + ":ESCAPE");
                    yield null;
                }
                case "addOptionTooltipAppender", "addOptionConfirmation", "setStoryOptionParams" -> {
                    lifecycleEvents.add(m.getName() + ":" + a[0]);
                    yield null;
                }
                default -> throw new AssertionError("unmodeled option panel " + m);
            });
            var target = VerifyAddTextSmall.proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getActivePerson" -> activePerson;
                case "setActivePerson" -> {
                    activePerson = (PersonAPI) a[0];
                    lifecycleEvents.add("setActivePerson:" + (activePerson == null ? "null" : activePerson.getId()));
                    yield null;
                }
                case "getName" -> "Fixture Station";
                case "getLocation" -> new org.lwjgl.util.vector.Vector2f();
                case "getMarket", "getFaction", "getCustomEntitySpec", "getCustomEntityType" -> null;
                case "getMemory" -> mem.get("entity");
                case "getCustomInteractionDialogImageVisual" -> defaultImage;
                default -> throw new AssertionError("unmodeled target " + m);
            });

            var delegate = new RuleBasedInteractionDialogPluginImpl();
            dialog = VerifyAddTextSmall.proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getOptionPanel" -> optionPanel;
                case "getTextPanel" -> textPanel;
                case "getVisualPanel" -> visualPanel;
                case "getInteractionTarget" -> target;
                case "getPlugin" -> delegate;
                case "setOptionColor" -> {
                    eq(Arrays.asList(a), List.of(ASK, STORY), "native story color");
                    colors++;
                    lifecycleEvents.add("story-color:" + ASK);
                    yield null;
                }
                case "makeStoryOption" -> {
                    lifecycleEvents.add("make-story:" + a[0]);
                    yield null;
                }
                default -> throw new AssertionError("unmodeled dialog " + m);
            });
            var delegateScopes = new HashMap<>(mem);
            seed(RuleBasedInteractionDialogPluginImpl.class, delegate, "dialog", dialog);
            seed(RuleBasedInteractionDialogPluginImpl.class, delegate, "memoryMap", delegateScopes);

            var rules = VerifyAddTextSmall.proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getAllMatching" -> {
                    String trig = (String) a[1];
                    check(a[2] == dialog && a[3] == mem, "native matcher context");
                    var hits = Rules.Ò00000((String) a[0], trig, dialog, mem);
                    if (HIRE.equals(trig)) {
                        matched = ids(hits);
                        lifecycleEvents.add("matched:" + matched);
                        yield hits;
                    }
                    if ("PopulateOptions".equals(trig)) {
                        lifecycleEvents.add("end-fireAll:" + trig);
                        yield List.of();
                    }
                    throw new AssertionError("unexpected getAllMatching trigger " + trig);
                }
                case "getBestMatching" -> {
                    String trig = (String) a[1];
                    check(a[2] == dialog && a[3] == mem, "native best context");
                    if (INTERCEPT.equals(trig)) {
                        var hit = (RuleAPI) best.invoke(null, a[0], trig, dialog, mem);
                        eq(id(hit), "none", "intercept result");
                        lifecycleEvents.add("intercept:none");
                        yield hit;
                    }
                    if ("MarketPostOpen".equals(trig)) {
                        lifecycleEvents.add("end-fireBest:" + trig);
                        yield null;
                    }
                    var hit = (RuleAPI) best.invoke(null, a[0], trig, dialog, mem);
                    lifecycleEvents.add("best:" + trig + ":" + id(hit));
                    yield hit;
                }
                case "performTokenReplacement" -> {
                    check(a[3] == mem, "token readback context");
                    yield tokenEngine.performTokenReplacement((String) a[0], (String) a[1], (SectorEntityToken) a[2], mem);
                }
                default -> throw new AssertionError("unmodeled rules " + m);
            });
            var playerStats = VerifyAddTextSmall.proxy(MutableCharacterStatsAPI.class, (p, m, a) -> {
                eq(m.getName(), "getStoryPoints", "player story points endpoint");
                return 1;
            });
            Global.setSector(VerifyAddTextSmall.proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getRules" -> rules;
                case "getPlayerFleet" -> playerFleet;
                case "getListenerManager" -> lm;
                case "getCharacterData" -> charData;
                case "getPlayerPerson" -> playerPerson;
                case "getPlayerStats" -> playerStats;
                default -> throw new AssertionError("unmodeled sector " + m);
            }));
            event = new SeededEvent(candidate, admin);
            eq(listeners, 1, "native event constructed and registered");
            l.set("$ome_eventRef", (CallEvent.CallableEvent) (rid, d, params, mm) -> {
                check(d == dialog && mm == mem, "event scope changed");
                String op = params.get(0).getString(mem);
                boolean actual = event.callEvent(rid, d, params, mm);
                if ("atLimit".equals(op)) {
                    eq(params.size(), 2, "native atLimit arity");
                    eq(params.get(1).getString(mem), "candidate", "event candidate");
                    eq(actual, limit, "native atLimit result");
                    lifecycleEvents.add("atLimit:" + rid + ":" + actual);
                    callbacks++;
                } else {
                    lifecycleEvents.add("callEvent:" + op + ":" + rid + ":" + actual);
                }
                return actual;
            }, 0);
        }

        static PersonAPI person(String id, FullName name, boolean male, boolean merc, MutableCharacterStatsAPI stats) {
            var personMem = new Memory();
            personMem.set("$isMercenary", merc, 0);
            return VerifyAddTextSmall.proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> id;
                case "getName" -> name;
                case "isMale" -> male;
                case "getPost" -> merc ? "mercenary" : "officer";
                case "getRank" -> "officer";
                case "getFaction" -> null;
                case "getStats" -> stats;
                case "getMemoryWithoutUpdate" -> personMem;
                default -> throw new AssertionError("unmodeled person " + m);
            });
        }

        static OfficerDataAPI officer(PersonAPI person, boolean active) {
            return VerifyAddTextSmall.proxy(OfficerDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getPerson" -> person;
                case "isActivated" -> active;
                default -> throw new AssertionError("unmodeled officer " + m);
            });
        }

        void runHireMatrixScenario() throws Exception {
            TRACE.add("scene:" + key);
            eq(new CallEvent().execute("isolated-native-limit-check", dialog, Misc.tokenize("$ome_eventRef atLimit $id"), mem),
                    limit, "positive/negative native limit control");
            int before = callbacks;
            String caller = asked ? "ome_askSkillsSel" : merc ? "ome_greetingMerc" : admin ? "ome_greetingAdmin" : "ome_greeting";
            FireAll.fire(caller, dialog, mem, HIRE);
            var want = new ArrayList<String>();
            if (hireable) {
                if (!asked) want.add(SKILLS);
                want.add(merc ? "ome_askHireMerc" : ASK);
                if (limit && admin) want.add("ome_cantHireAdmin");
                want.add(GENERIC);
            }
            eq(matched, want, "complete native publisher matches " + key);
            eq(callbacks - before, !hireable ? 0 : 1, "atLimit calls inside RC9 native matcher");
            eq(shortcuts, want.contains(GENERIC) ? 1 : 0, "shortcut count");
            eq(colors, want.contains("ome_askHireMerc") ? 1 : 0, "story color count");

            record Expected(int order, OptionIn option) {}
            var expected = new ArrayList<Expected>();
            for (String r : want) {
                String[] f = expectedOptions.getString(r).split(":", 3);
                expected.add(new Expected(Integer.parseInt(f[0]), new OptionIn(f[1], expandTemplate(f[2], this, r))));
            }
            expected.sort(Comparator.comparingInt(Expected::order));
            eq(options, expected.stream().map(Expected::option).toList(), "native option-panel callbacks " + key);
            DISPLAYS.put(key, options.stream().map(o -> o.id() + ":" + o.caption()).toList());
            TRACE.addAll(lifecycleEvents);

            if (want.contains(ASK) || want.contains("ome_askHireMerc")) {
                pickBest(ASK, merc ? "ome_askHireSelMerc" : admin ? "ome_askHireSelAdmin" : "ome_askHireSel");
            }
            if (want.contains(GENERIC)) {
                pickBest(END, "ome_hireNoSel");
                if (merc) {
                    mem.get("player").set("$wasJerkToMerc", true, 0);
                    pickBest(END, "ome_hireNoSelJerk");
                }
            }
        }

        void pickBest(String opt, String expected) throws Exception {
            check(options.stream().anyMatch(o -> o.id().equals(opt)), "selection absent from native publications");
            mem.get("local").set("$option", opt, 0);
            var hit = (RuleAPI) best.invoke(null, null, PICK, dialog, mem);
            eq(id(hit), expected, "actual selection matcher " + opt);
            TRACE.add("pick:" + opt + ":" + id(hit));
        }
    }

    static String expandTemplate(String template, Scene scene, String ruleId) {
        var replacements = tokenEngine.getTokenReplacements(ruleId, scene.dialog.getInteractionTarget(), scene.mem);
        return VAR_PATTERN.matcher(template).replaceAll(m -> {
            String val = replacements.get(m.group());
            check(val != null, ruleId + ": unmodeled variable " + m.group());
            return Matcher.quoteReplacement(val);
        });
    }

    static void verifyGreetingVariants(Map<String, RuleAPI> rulesById) throws Exception {
        String lang = mode.equals("overlay") ? "zh" : "en";
        var variants = manifest.getJSONObject("variants");
        for (String rid : List.of("ome_greeting", "ome_greetingMerc", "ome_greetingMercPlayerWasJerk", "ome_greetingAdmin")) {
            var spec = variants.getJSONObject(rid);
            var altArr = spec.getJSONArray("alternatives");
            var expectedAlts = new ArrayList<String>();
            for (int i = 0; i < altArr.length(); i++) {
                expectedAlts.add(altArr.getJSONObject(i).getString(lang));
            }
            RuleAPI rule = rulesById.get(rid);
            check(rule != null, "missing rule " + rid);
            eq(rule.getText(), expectedAlts, rid + ": native rule.getText() OR alternatives mismatch");

            String kind = rid.equals("ome_greetingAdmin") ? "admin" : rid.equals("ome_greeting") ? "officer" : "merc";
            boolean jerk = rid.equals("ome_greetingMercPlayerWasJerk");
            var recordedForRule = new LinkedHashMap<String, Object>();

            for (boolean male : List.of(true, false)) {
                List<String> expectedRendered = new ArrayList<>();
                for (int i = 0; i < expectedAlts.size(); i++) {
                    var probeScene = new Scene(kind, false, false, true, male, true);
                    String expanded = expandTemplate(expectedAlts.get(i), probeScene, rid);
                    check(!expanded.contains("$"), rid + " alt " + i + ": unexpanded $ token in " + expanded);
                    eq(expanded.split("\n\n", -1).length, altArr.getJSONObject(i).getInt("paragraphs"),
                            rid + " alt " + i + ": paragraph count changed after token replacement");
                    expectedRendered.add(expanded);
                }

                Set<Integer> seenAltIndices = new TreeSet<>();
                List<String> firstEvents = null;
                List<String> firstVisuals = null;
                List<String> firstOptionIds = null;

                for (int attempt = 0; attempt < 256 && seenAltIndices.size() < expectedAlts.size(); attempt++) {
                    var s = new Scene(kind, false, false, true, male, true);
                    if (jerk) {
                        s.mem.get("player").set("$wasJerkToMerc", true, 0);
                        s.mem.get("local").set("$level", 3, 0);
                    }
                    check(FireBest.fire(null, s.dialog, s.mem, GREET), rid + ": FireBest failed");
                    eq(s.textParas.size(), 1, rid + ": greeting paragraph call count");
                    String actualText = s.textParas.get(0);
                    int matchedIdx = expectedRendered.indexOf(actualText);
                    check(matchedIdx >= 0, rid + " (male=" + male + "): rendered text did not match any expected variant: " + actualText);
                    seenAltIndices.add(matchedIdx);

                    List<String> optIds = s.options.stream().map(OptionIn::id).toList();
                    if (firstEvents == null) {
                        firstEvents = List.copyOf(s.lifecycleEvents);
                        firstVisuals = List.copyOf(s.visualEvents);
                        firstOptionIds = optIds;
                    } else {
                        eq(s.lifecycleEvents, firstEvents, rid + ": lifecycle events varied across OR alternatives");
                        eq(s.visualEvents, firstVisuals, rid + ": visual events varied across OR alternatives");
                        eq(optIds, firstOptionIds, rid + ": options varied across OR alternatives");
                    }
                    check(s.visualEvents.equals(List.of("showPersonInfo:candidate")), rid + ": missing ShowPersonVisual");
                    check(s.matched != null && s.matched.contains(GENERIC), rid + ": missing PopulateOptionsHire exit option");
                }
                eq(seenAltIndices.size(), expectedAlts.size(), rid + " (male=" + male + "): did not cover all OR variants");
                TRACE.add("greet-variants:" + rid + ":male=" + male + ":covered=" + seenAltIndices
                        + ":visual=" + firstVisuals + ":opts=" + firstOptionIds);
                recordedForRule.put(male ? "male" : "female", expectedRendered);
            }
            BODIES.put(rid, recordedForRule);
        }
    }

    static void verifyExitBodies(Map<String, RuleAPI> rulesById) throws Exception {
        String lang = mode.equals("overlay") ? "zh" : "en";
        var variants = manifest.getJSONObject("variants");
        for (String rid : List.of("ome_hireNoSel", "ome_hireNoSelJerk", "ome_hireNoSel2")) {
            var altArr = variants.getJSONObject(rid).getJSONArray("alternatives");
            eq(altArr.length(), 1, rid + " expected 1 variant");
            String expectedBody = altArr.getJSONObject(0).getString(lang);
            RuleAPI rule = rulesById.get(rid);
            check(rule != null, "missing exit rule " + rid);
            eq(rule.getText(), List.of(expectedBody), rid + ": native rule.getText() mismatch");

            for (boolean hasMarket : List.of(true, false)) {
                List<String> contexts = switch (rid) {
                    case "ome_hireNoSel" -> List.of("officer:wontHire", "admin:cantHireAdmin", "officer:affordable", "officer:cantAfford");
                    case "ome_hireNoSelJerk" -> List.of("mercJerk:wontHire", "mercJerk:affordable");
                    case "ome_hireNoSel2" -> List.of("mercJerkReject:nonJerkFlag", "mercJerkReject:jerkFlag");
                    default -> throw new AssertionError(rid);
                };
                for (String ctx : contexts) {
                    String kind = ctx.startsWith("admin") ? "admin" : ctx.startsWith("merc") ? "merc" : "officer";
                    boolean limit = ctx.equals("admin:cantHireAdmin");
                    var s = new Scene(kind, limit, false, true, true, hasMarket);
                    if (rid.equals("ome_hireNoSelJerk") || ctx.equals("mercJerkReject:jerkFlag")) {
                        s.mem.get("player").set("$wasJerkToMerc", true, 0);
                    }
                    String optId = rid.equals("ome_hireNoSel2") ? END2 : END;
                    if (ctx.endsWith(":affordable") || ctx.endsWith(":cantAfford")) {
                        s.credits.set(ctx.endsWith(":affordable") ? 10000f : 1000f);
                        check(FireBest.fire(null, s.dialog, s.mem, HIRE_OPT),
                                rid + " (" + ctx + "): HireOptionSet failed");
                        check(s.options.stream().anyMatch(o -> o.id().equals(optId)),
                                rid + " (" + ctx + "): exit option not published by HireOptionSet");
                    } else if (!rid.equals("ome_hireNoSel2")) {
                        // Publish PopulateOptionsHire options natively first so we confirm the exit option exists.
                        FireAll.fire("ome_greeting", s.dialog, s.mem, HIRE);
                        check(s.options.stream().anyMatch(o -> o.id().equals(optId)),
                                rid + " (" + ctx + "): exit option not published natively");
                    } else {
                        RuleAPI rejectRule = rulesById.get("ome_greetingMercPlayerWasJerkReject");
                        check(rejectRule.getOptions().stream().anyMatch(o -> o.id.equals(END2)),
                                "ome_greetingMercPlayerWasJerkReject missing ome_convEnd2");
                    }
                    s.textParas.clear();
                    s.visualEvents.clear();
                    s.lifecycleEvents.clear();
                    s.mem.get("local").set("$option", optId, 0);
                    FleetInteractionDialogPluginImpl.inConversation = true;
                    check(FireBest.fire(null, s.dialog, s.mem, PICK), rid + ": FireBest DialogOptionSelected failed");

                    check(!FleetInteractionDialogPluginImpl.inConversation, rid + ": inConversation not cleared");
                    check(s.activePerson == null, rid + ": activePerson not cleared");
                    eq(s.textParas, List.of(expectedBody), rid + " (" + ctx + "): rendered exit text mismatch");
                    eq(s.visualEvents, List.of("showImageVisual:default"), rid + ": ShowDefaultVisual mismatch");
                    String expectedEndDispatch = hasMarket ? "end-fireBest:MarketPostOpen" : "end-fireAll:PopulateOptions";
                    check(s.lifecycleEvents.contains("best:" + PICK + ":" + rid)
                            && s.lifecycleEvents.contains("setActivePerson:null")
                            && s.lifecycleEvents.contains(expectedEndDispatch),
                            rid + ": incomplete exit trace " + s.lifecycleEvents);
                    TRACE.add("exit:" + rid + ":" + ctx + ":market=" + hasMarket + ":" + s.lifecycleEvents);
                }
            }
            BODIES.put(rid, List.of(expectedBody));
        }
    }

    static void verifyActiveFlowControls() throws Exception {
        for (String kind : List.of("officer", "merc", "admin")) {
            var s = new Scene(kind, false, false, true);
            var g = (RuleAPI) best.invoke(null, null, GREET, s.dialog, s.mem);
            String wantGreet = kind.equals("merc") ? "ome_greetingMerc" : kind.equals("admin") ? "ome_greetingAdmin" : "ome_greeting";
            eq(id(g), wantGreet, "PickGreeting " + kind);
            TRACE.add("flow-greet:" + kind + ":" + id(g));
        }
        {
            var s = new Scene("merc", false, false, true);
            s.mem.get("player").set("$wasJerkToMerc", true, 0);
            s.mem.get("local").set("$level", 3, 0);
            eq(id((RuleAPI) best.invoke(null, null, GREET, s.dialog, s.mem)), "ome_greetingMercPlayerWasJerk", "jerk level 3");
            var allLow = ids(Rules.Ò00000(null, GREET, s.dialog, s.mem));
            check(!allLow.contains("ome_greetingMercPlayerWasJerkReject"), "jerk level 3 must exclude Reject");
            s.mem.get("local").set("$level", 6, 0);
            var allHigh = ids(Rules.Ò00000(null, GREET, s.dialog, s.mem));
            check(allHigh.contains("ome_greetingMercPlayerWasJerkReject"), "jerk level 6 must match Reject");
            var bestHigh = (RuleAPI) best.invoke(null, null, GREET, s.dialog, s.mem);
            TRACE.add("flow-greet:mercJerkHigh:all=" + allHigh + ":best=" + id(bestHigh));
        }
        {
            var s = new Scene("officer", false, false, true);
            s.mem.get("local").set("$option", SKILLS, 0);
            eq(id((RuleAPI) best.invoke(null, null, PICK, s.dialog, s.mem)), "ome_askSkillsSel", "askSkills standard");
            var a0 = new Scene("admin", false, false, true);
            a0.mem.get("local").set("$ome_adminTier", 0, 0);
            a0.mem.get("local").set("$option", SKILLS, 0);
            eq(id((RuleAPI) best.invoke(null, null, PICK, a0.dialog, a0.mem)), "ome_askSkillsSelNoSkillAdmin", "askSkills tier0");
            TRACE.add("flow-skills:ok");
        }
        {
            var off = new Scene("officer", true, false, true);
            off.credits.set(10000f);
            eq(id((RuleAPI) best.invoke(null, null, HIRE_OPT, off.dialog, off.mem)), "ome_hireOptionsNormal", "HireOptionSet officer");
            var merc = new Scene("merc", true, false, true);
            merc.credits.set(10000f);
            eq(id((RuleAPI) best.invoke(null, null, HIRE_OPT, merc.dialog, merc.mem)), "ome_hireOptionsNormalMerc", "HireOptionSet merc");
            var poor = new Scene("officer", true, false, true);
            poor.credits.set(1000f);
            eq(id((RuleAPI) best.invoke(null, null, HIRE_OPT, poor.dialog, poor.mem)), "ome_hireOptionsCantAfford", "HireOptionSet poor");
            TRACE.add("flow-hireOpt:ok");
        }
        {
            var s = new Scene("officer", true, false, true);
            check(new CallEvent().execute("native-printActive", s.dialog, Misc.tokenize("$ome_eventRef printActive"), s.mem), "printActive return");
            eq(s.textParas.size(), 2, "printActive paragraph count");
            TRACE.add("flow-printActive:2paras");
        }
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 7, "mode csv-root manifest trace bodies expected-obf expected-api");
        mode = args[0];
        check(Set.of("stock", "baseline", "overlay").contains(mode), "mode");
        for (var clazz : List.of(Rules.class, FireAll.class, OfficerManagerEvent.class, CoreRuleTokenReplacementGeneratorImpl.class)) {
            var onDisk = Path.of(clazz.getProtectionDomain().getCodeSource().getLocation().toURI());
            check(Files.isSameFile(onDisk, Path.of(clazz == Rules.class ? args[5] : args[6])), "Jar provenance " + clazz);
        }

        manifest = new JSONObject(Files.readString(Path.of(args[2]), StandardCharsets.UTF_8));
        expectedOptions = manifest.getJSONObject("expected_options").getJSONObject(mode);

        VerifyAddTextSmall.bootParser();
        Global.setSettings(VerifyAddTextSmall.proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getBoolean", "isDevMode", "isInGame" -> false;
            case "getCurrentState" -> com.fs.starfarer.api.GameState.TITLE;
            case "getFloat" -> a[0].equals("officerSalaryMultInPopulatedSystems") ? 0.5f : 1f;
            case "getInt" -> 1;
            case "getBonusXP" -> {
                eq(a[0], "hireMerc", "bonus XP id");
                yield 1f;
            }
            case "getColor" -> a[0].equals("storyOptionColor") ? STORY : Color.GRAY;
            case "getCodeFor" -> {
                eq(a[0], "ESCAPE", "shortcut key");
                yield 1;
            }
            default -> throw new AssertionError("unmodeled settings " + m);
        }));

        var shell = (CampaignEngine) new SunUnsafeReflectionProvider().newInstance(CampaignEngine.class);
        tokenEngine = shell.getRules();
        tokenEngine.addTokenReplacementGenerator(new CoreRuleTokenReplacementGeneratorImpl());

        C.Object().Õ00000(Path.of(args[1]).toRealPath().toString());
        Rules.class.getMethod("o00000", String.class, Class.forName("com.fs.starfarer.loading.ResourceLoaderState"))
                .invoke(null, "data/campaign/rules.csv", null);
        best = Rules.class.getMethod("o00000", String.class, String.class, InteractionDialogAPI.class, Map.class);
        all = Rules.class.getMethod("Ò00000", String.class, String.class, InteractionDialogAPI.class, Map.class);

        var buckets = manifest.getJSONObject("buckets");
        var rulesById = new LinkedHashMap<String, RuleAPI>();
        for (var it = buckets.keys(); it.hasNext(); ) {
            String bucket = (String) it.next();
            var loaded = Rules.o00000(bucket);
            var got = ids(loaded);
            var want = jsonList(buckets.getJSONArray(bucket));
            eq(got, want, "full native bucket " + bucket);
            for (var r : loaded) {
                rulesById.put(r.getId(), r);
            }
            TRACE.add("bucket:" + bucket + ":" + got.size());
        }
        for (String retired : jsonList(manifest.getJSONArray("retired_publishers"))) {
            check(!rulesById.containsKey(retired), "retired publisher loaded: " + retired);
        }

        int scenes = 0;
        for (String kind : List.of("officer", "merc", "admin")) {
            for (boolean limit : List.of(false, true)) {
                for (boolean asked : List.of(false, true)) {
                    new Scene(kind, limit, asked, true).runHireMatrixScenario();
                    scenes++;
                }
            }
            new Scene(kind, true, false, false).runHireMatrixScenario();
            scenes++;
        }
        verifyGreetingVariants(rulesById);
        verifyExitBodies(rulesById);
        verifyActiveFlowControls();

        // Record preexisting non-target ome_greetingMercPlayerWasJerkReject text separately for control sanity.
        eq(rulesById.get("ome_greetingMercPlayerWasJerkReject").getText().size(), 2, "reject alt count");
        check(BODIES.keySet().equals(Set.of(
                "ome_greeting", "ome_greetingMerc", "ome_greetingMercPlayerWasJerk", "ome_greetingAdmin",
                "ome_hireNoSel", "ome_hireNoSelJerk", "ome_hireNoSel2")),
                "unexpected body targets " + BODIES.keySet());

        Files.writeString(Path.of(args[3]), new JSONArray(TRACE).toString(2) + "\n", StandardCharsets.UTF_8);
        Files.writeString(Path.of(args[4]), new JSONObject(BODIES).toString(2) + "\n", StandardCharsets.UTF_8);
        Files.writeString(Path.of(args[4] + ".displays.json"), new JSONObject(DISPLAYS).toString(2) + "\n", StandardCharsets.UTF_8);
        System.out.printf("PASS %s: %d buckets, %d scenes, 7 targets (9 OR variants), %d native events%n",
                mode, buckets.length(), scenes, TRACE.size());
    }
}
