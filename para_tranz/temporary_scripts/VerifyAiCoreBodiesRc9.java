import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.*;
import com.fs.starfarer.api.campaign.rules.*;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.impl.campaign.ids.Ranks;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.campaign.rules.Rules;
import com.fs.starfarer.loading.ResourceLoaderState;
import com.fs.util.C;
import java.awt.Color;
import java.lang.reflect.Method;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Real RC9 rule loading, ranking, dispatch and option presentation for an isolated family. */
public final class VerifyAiCoreBodiesRc9 {
    private static final String PREFIX = "aiCores_";
    private static final String CLICK = "DialogOptionSelected";
    private static final String OFFER = "PopulateCoresTurnInOptions";
    private static final String RECEIPT = "AICoresTurnedIn";
    private static final String ROOT_MENU = "PopulateOptions";
    private static final Map<String,String> TOKENS = Map.of(
            "$PersonRank", "舰长", "$personLastName", "测试姓", "$personName", "测试全名",
            "$PersonPost", "执事", "$HisOrHer", "Her", "$heOrShe", "she");
    private static final Pattern TOKEN = Pattern.compile("\\$[A-Za-z][A-Za-z0-9]*");
    private static final String[][] CASES = {
            {"independent", "elsewhere", "Generic", "Default"},
            {"luddic_church", "elsewhere", "Luddic", "LuddicChurch"},
            {"luddic_path", "elsewhere", "Path", "Path"},
            {"hegemony", "elsewhere", "Hegemony", "Hegemony"},
            {"sindrian_diktat", "elsewhere", "Diktat", "Diktat"},
            {"tritachyon", "elsewhere", "TriTachyon", "TriTachyon"},
            {"persean", "kazeron", "PerseanKazeron", "LeagueKazeron"},
            {"persean", "elsewhere", "PerseanNotKazeron", "LeagueOther"},
            {"independent", "kazeron", "Generic", "Default"},
    };
    private static Method best;
    private static Method all;
    private static void ck(boolean ok, String s) { VerifyAddTextSmall.check(ok, s); }

    private static MemoryAPI memory(Map<String, Object> initial) {
        var data = new HashMap<>(initial);
        return VerifyAddTextSmall.proxy(MemoryAPI.class, (p, m, a) -> switch (m.getName()) {
            case "get" -> data.get(a[0]);
            case "getString" -> (String) data.get(a[0]);
            case "getBoolean" -> Boolean.TRUE.equals(data.get(a[0]));
            case "contains" -> data.containsKey(a[0]);
            case "set" -> { data.put((String) a[0], a[1]); yield null; }
            case "unset" -> { data.remove(a[0]); yield null; }
            default -> throw new AssertionError(m);
        });
    }
    private static Map<String, MemoryAPI> scope(String action, String faction, String market) {
        return new HashMap<>(Map.of("local", memory(Map.of("$option", action)), "entity", memory(Map.of()),
                      "market", memory(Map.of("$id", market)), "faction", memory(Map.of("$id", faction))));
    }
    private static String substitute(String s) {
        return TOKEN.matcher(s).replaceAll(m -> {
            String val = TOKENS.get(m.group());
            ck(val != null, "unapproved/unresolved display token " + m.group());
            return Matcher.quoteReplacement(val);
        });
    }
    private static List<RuleAPI> bucket(String trigger) {
        return new ArrayList<>(Rules.o00000(trigger));
    }
    private static RuleAPI named(String trigger, String id) {
        return bucket(trigger).stream().filter(r -> r.getId().equals(id)).findFirst().orElseThrow();
    }
    private record Observation(String winner, List<String> bits, List<String> body, List<String> actions) {}
    private static Observation fire(String trigger, String expected, String dest, Map<String, MemoryAPI> mem) {
        var trace = new ArrayList<String>();
        var shown = new ArrayList<String>();
        var labels = new ArrayList<String>();
        var replacements = new ArrayList<String>();
        var routes = VerifyAddTextSmall.proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getBestMatching" -> {
                ck(a[3] == mem, "best matcher changed memory scope");
                var hit = (RuleAPI) best.invoke(null, a);
                if (a[1].equals(trigger)) {
                    ck(hit != null && hit.getId().equals(expected), "wrong " + trigger + ": " + hit + " expected " + expected);
                    trace.add(hit.getId());
                } else ck(a[1].equals("FireAllIntercept") && hit == null, "unexpected intercept");
                yield hit;
            }
            case "getAllMatching" -> {
                ck(a[3] == mem && dest.equals(a[1]), "wrong FireAll destination " + a[1]);
                ck(dest.equals(mem.get("entity").getString("$fireAllTrigger")), "FireAll routing flag missing");
                ck(dest.equals(ROOT_MENU) && expected.endsWith("neverMindOptionSelected") || !shown.isEmpty(), "ran FireAll before text");
                trace.add(dest);
                // ROOT_MENU is outside the 22-rule family, intentionally a no-op sink.
                yield dest.equals(ROOT_MENU) ? List.of() : all.invoke(null, a);
            }
            case "performTokenReplacement" -> {
                ck(a[3] == mem, "text replaced under different scopes");
                var s = (String) a[1];
                replacements.add(s);
                yield substitute(s);
            }
            default -> throw new AssertionError(m);
        });
        Global.setSector(VerifyAddTextSmall.proxy(SectorAPI.class, (p, m, a) -> {
            ck(m.getName().equals("getRules"), "unexpected sector method " + m);
            return routes;
        }));
        var panel = VerifyAddTextSmall.proxy(TextPanelAPI.class, (p,m,a) -> {
            ck(m.getName().equals("addParagraph") && a.length == 1, "unexpected panel method " + m + " " + Arrays.toString(a));
            shown.add((String) a[0]);
            return null;
        });
        var opts = VerifyAddTextSmall.proxy(OptionPanelAPI.class, (p,m,a) -> switch (m.getName()) {
            case "clearOptions" -> null;
            case "addOption" -> { labels.add(a[1] + ":" + a[0]); yield null; }
            default -> throw new AssertionError(m);
        });
        var dialog = VerifyAddTextSmall.proxy(InteractionDialogAPI.class, (p,m,a) -> switch (m.getName()) {
            case "getInteractionTarget" -> null;
            case "getTextPanel" -> panel;
            case "getOptionPanel" -> opts;
            default -> throw new AssertionError(m);
        });
        ck(FireBest.fire(null, dialog, mem, trigger), "unfired " + trigger);
        ck(trace.equals(List.of(expected,dest)), "dispatch trace " + trace);
        ck(dest.equals(OFFER) ? labels.size() == 2 && labels.get(0).startsWith(PREFIX + "selectCores:") &&
                labels.get(1).startsWith(PREFIX + "neverMind:") : labels.isEmpty(), "action labels " + labels);
        if (!expected.endsWith("neverMindOptionSelected")) {
            // Includes a two-paragraph Path result; tokens may be supplied per paragraph.
            var rendered = named(trigger, expected).getText().stream()
                    .map(String::trim).map(VerifyAiCoreBodiesRc9::substitute)
                    .map(List::of).toList();
            ck(rendered.contains(shown), "display does not equal any native variant " + expected + " " + shown + " tokens=" + replacements);
        }
        return new Observation(expected, List.copyOf(trace), List.copyOf(shown), List.copyOf(labels));
    }
    private static void checkEntry(String label) throws Exception {
        for (boolean[] scenario : new boolean[][]{
                {true,true,true,false}, {true,true,true,true}, {false,true,true,false},
                {true,false,true,false}, {true,true,false,false}}) {
            boolean personOn = scenario[0], buys = scenario[1], eligiblePost = scenario[2], blocked = scenario[3];
            var faction = VerifyAddTextSmall.proxy(FactionAPI.class, (p,m,a) -> switch (m.getName()) {
                case "getCustomBoolean" -> { ck(a[0].equals("buysAICores"), "wrong faction switch"); yield buys; }
                case "getCustomFloat" -> { ck(List.of("AICoreValueMult", "AICoreRepMult").contains(a[0]), "wrong faction parameter"); yield 1f; }
                default -> throw new AssertionError(m);
            });
            var person = VerifyAddTextSmall.proxy(PersonAPI.class, (p,m,a) -> switch (m.getName()) {
                case "getFaction" -> faction;
                case "getPostId" -> eligiblePost ? Ranks.POST_ADMINISTRATOR : "fixture_non_buyer";
                default -> throw new AssertionError(m);
            });
            var target = VerifyAddTextSmall.proxy(SectorEntityToken.class, (p,m,a) -> switch (m.getName()) {
                case "getFaction" -> faction;
                case "getActivePerson" -> person;
                default -> throw new AssertionError(m);
            });
            var fleet = VerifyAddTextSmall.proxy(CampaignFleetAPI.class, (p,m,a) -> {
                ck(m.getName().equals("getCargo"), m.toString());
                return null; // Predicate only; it must never open or mutate cargo.
            });
            Global.setSector(VerifyAddTextSmall.proxy(SectorAPI.class, (p,m,a) -> switch (m.getName()) {
                case "getPlayerFleet" -> fleet;
                case "getPlayerFaction" -> faction;
                default -> throw new AssertionError(m);
            }));
            var dialog = VerifyAddTextSmall.proxy(InteractionDialogAPI.class, (p,m,a) -> switch (m.getName()) {
                case "getInteractionTarget" -> target;
                case "getTextPanel", "getOptionPanel" -> null;
                default -> throw new AssertionError(m);
            });
            var mem = new HashMap<String,MemoryAPI>();
            mem.put("local", memory(Map.of("$isPerson", personOn, "$tag:dont_take_ai_cores", blocked)));
            mem.put("entity", memory(Map.of()));
            var matching = (List<?>) all.invoke(null, null, ROOT_MENU, dialog, mem);
            var expected = personOn && buys && eligiblePost && !blocked
                    ? List.of(PREFIX + "turnInOption") : List.of();
            var actual = matching.stream().map(r -> ((RuleAPI) r).getId()).toList();
            ck(actual.equals(expected), "entry condition " + Arrays.toString(scenario) + " " + actual);
            System.out.println("PASS " + label + " entry persona/buys/post/blocked " + Arrays.toString(scenario) + " " + actual);
        }
    }

    private static void examine(Path source, Path target, String label) throws Exception {
        Files.copy(source, target, java.nio.file.StandardCopyOption.REPLACE_EXISTING);
        Rules.o00000("data/campaign/rules.csv", new ResourceLoaderState());
        ck(bucket(CLICK).size() == 10 && bucket(RECEIPT).size() == 8 && bucket(OFFER).size() == 2, "local bucket count");
        checkEntry(label);
        var diktat = named(CLICK, PREFIX + "turnInOptionSelDiktat");
        ck(diktat.getText().size() == 2 && diktat.getText().stream().noneMatch(s -> s.contains("\nOR\n")), "native Diktat alternatives");
        System.out.println("VARIANTS " + label + " " + diktat.getText());
        for (var c : CASES) {
            var start = fire(CLICK, PREFIX + "turnInOptionSel" + c[2], OFFER, scope(PREFIX + "startTurnIn", c[0], c[1]));
            var end = fire(RECEIPT, PREFIX + "turnInResponse" + c[3], ROOT_MENU, scope(PREFIX + "selectCores", c[0], c[1]));
            System.out.println("PASS " + label + " " + c[0] + "/" + c[1] + " " + start + " " + end);
        }
        var variants = List.copyOf(diktat.getText());
        for (int i = 0; i < variants.size(); i++) {
            String variant = variants.get(i);
            diktat.getText().clear();
            diktat.getText().add(variant);
            var obs = fire(CLICK, PREFIX + "turnInOptionSelDiktat", OFFER,
                           scope(PREFIX + "startTurnIn", "sindrian_diktat", "elsewhere"));
            ck(obs.body().equals(List.of(variant.trim())), "variant was altered or skipped");
            System.out.println("PASS " + label + " forced native Diktat slot " + (i + 1));
        }
        diktat.getText().clear();
        diktat.getText().addAll(variants);
        var close = fire(CLICK, PREFIX + "neverMindOptionSelected", ROOT_MENU, scope(PREFIX + "neverMind", "independent", "elsewhere"));
        ck(close.body().isEmpty(), "unexpected cancel body");
        var select = (RuleAPI) best.invoke(null, null, CLICK, null, scope(PREFIX + "selectCores", "persean", "kazeron"));
        ck(select != null && select.getId().equals(PREFIX + "turnInOptionSelected"), "wrong cargo picker receiver");
        var unrelated = best.invoke(null, null, CLICK, null, scope("unrelated", "persean", "kazeron"));
        ck(unrelated == null, "unrelated action entered chain");
        System.out.println("PASS " + label + " cancel receiver, cargo picker receiver (not executed), unrelated action");
    }
    public static void main(String[] args) throws Exception {
        VerifyAddTextSmall.bootParser();
        Global.setSettings(VerifyAddTextSmall.proxy(SettingsAPI.class, (p,m,a) -> switch (m.getName()) {
            case "isDevMode", "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getColor" -> Color.WHITE;
            default -> throw new AssertionError(m);
        }));
        var sig = new Class<?>[]{String.class, String.class, InteractionDialogAPI.class, Map.class};
        best = Rules.class.getMethod("o00000", sig);
        all = Rules.class.getMethod("Ò00000", sig);
        Path root = Path.of(args[0]);
        Path local = root.resolve("data/campaign/rules.csv");
        Files.createDirectories(local.getParent());
        C.Object().Õ00000(root.toString());
        for (String label : List.of("stock", "baseline", "overlay")) examine(root.resolve(label + ".csv"), local, label);
    }
}
