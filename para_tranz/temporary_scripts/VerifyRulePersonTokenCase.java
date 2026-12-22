import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.CharacterDataAPI;
import com.fs.starfarer.api.campaign.FleetDataAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.VisualPanelAPI;
import com.fs.starfarer.api.campaign.ai.ModularFleetAIAPI;
import com.fs.starfarer.api.campaign.ai.TacticalModulePlugin;
import com.fs.starfarer.api.campaign.econ.MarketAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.characters.FullName;
import com.fs.starfarer.api.characters.ImportantPeopleAPI;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.impl.campaign.CoreRuleTokenReplacementGeneratorImpl;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.api.util.Misc;
import com.fs.starfarer.campaign.CampaignEngine;
import com.fs.starfarer.campaign.rules.Memory;
import com.thoughtworks.xstream.converters.reflection.SunUnsafeReflectionProvider;
import java.awt.Color;
import java.lang.reflect.Constructor;
import java.lang.reflect.Method;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Base64;
import java.util.Collection;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.json.JSONArray;
import org.json.JSONObject;

import static java.nio.charset.StandardCharsets.UTF_8;

/** Isolated stock RC9 display and full-script replay for person-token case repairs. */
public final class VerifyRulePersonTokenCase {
    private static final String TRIGGER = "FixtureTokenCase";
    private static final List<String> PERSON = List.of(
            "$heOrShe", "$HeOrShe", "$hisOrHer", "$HisOrHer",
            "$playerSirOrMadam", "$PlayerSirOrMadam");
    private static final Pattern VARIABLE = Pattern.compile("\\$[a-zA-Z0-9_]+(?:\\.[a-zA-Z0-9_]+)*");
    private final RulesAPI engine;
    private final Constructor<?> rule;
    private final Constructor<?> expression;
    private final Method script;

    private static void check(boolean ok, String detail) { VerifyAddTextSmall.check(ok, detail); }

    private VerifyRulePersonTokenCase() throws Exception {
        VerifyAddTextSmall.bootParser();
        Global.setSettings(VerifyAddTextSmall.proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "isDevMode", "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getColor" -> Color.WHITE;
            case "getCodeFor" -> { check(a[0].equals("ESCAPE"), m.toString()); yield 1; }
            default -> throw new AssertionError(m);
        }));
        // Use the shipped save-loader allocator to avoid booting the world/rendering.
        // Only getRules() is called on this shell; it exclusively uses the generator list.
        var shell = (CampaignEngine) new SunUnsafeReflectionProvider().newInstance(CampaignEngine.class);
        engine = shell.getRules();
        engine.addTokenReplacementGenerator(new CoreRuleTokenReplacementGeneratorImpl());
        var row = Class.forName("com.fs.starfarer.campaign.rules.Object");
        rule = row.getConstructor(String.class, String.class, String.class);
        expression = Class.forName("com.fs.starfarer.campaign.rules.A").getConstructor(String.class);
        script = row.getMethod("getScript");
    }

    private static Map<String, JSONObject> load(Path file) throws Exception {
        var read = Class.forName("com.fs.starfarer.loading.LoadingUtils").getMethod("o00000", java.io.InputStream.class);
        var preprocess = Class.forName("com.fs.starfarer.loading.SpecStore").getMethod("Ó00000", String.class);
        var parse = Class.forName("com.fs.starfarer.loading.G").getMethod("super", String.class);
        JSONArray rows;
        try (var stream = Files.newInputStream(file)) {
            rows = (JSONArray) parse.invoke(null, preprocess.invoke(null, read.invoke(null, stream)));
        }
        var result = new HashMap<String, JSONObject>();
        for (int i = 0; i < rows.length(); i++) {
            var row = rows.getJSONObject(i);
            var id = row.getString("id");
            if (!id.isEmpty() && !id.startsWith("#")) check(result.put(id, row) == null, id);
        }
        return result;
    }

    private static PersonAPI person(String first, boolean male) {
        var name = new FullName(first, "Fixture", male ? FullName.Gender.MALE : FullName.Gender.FEMALE);
        return VerifyAddTextSmall.proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getName" -> name;
            case "isMale" -> male;
            case "getFaction" -> null;
            case "getPost" -> "watch officer";
            case "getRank" -> "captain";
            default -> throw new AssertionError(m);
        });
    }

    private static final class Fixture {
        final List<String> effects = new ArrayList<>();
        final List<String> displayed = new ArrayList<>();
        final Memory fleetMem = new Memory();
        final Map<String, MemoryAPI> scope = new HashMap<>();
        final CampaignFleetAPI fleet;
        final InteractionDialogAPI dialog;

        Fixture(RulesAPI engine, RuleAPI row, boolean npcMale, String honorific) {
            var npc = person("Other", npcMale);
            var player = person("Player", !npcMale);
            var character = VerifyAddTextSmall.proxy(CharacterDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getName" -> "Player Fixture";
                case "getPerson" -> player;
                case "getHonorific" -> honorific;
                default -> throw new AssertionError(m);
            });
            for (var key : List.of("local", "player", "market", "global")) scope.put(key, new Memory());
            scope.put("entity", fleetMem);
            scope.get("local").set("$post", "watch officer");
            scope.get("local").set("$rank", "captain");
            scope.get("player").set("$luddicAttitudeSecular", 5);
            var destination = VerifyAddTextSmall.proxy(SectorEntityToken.class, (p, m, a) -> {
                check(m.getName().equals("getName"), m.toString()); return "Fixture Station";
            });
            var market = VerifyAddTextSmall.proxy(MarketAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getName" -> "Fixture Station";
                case "getPrimaryEntity" -> destination;
                case "getMemoryWithoutUpdate" -> scope.get("market");
                default -> throw new AssertionError(m);
            });
            var data = VerifyAddTextSmall.proxy(FleetDataAPI.class, (p, m, a) -> {
                check(m.getName().equals("getMembersListCopy"), m.toString()); return List.of();
            });
            var tactical = VerifyAddTextSmall.proxy(TacticalModulePlugin.class, (p, m, a) -> {
                check(m.getName().equals("forceTargetReEval"), m.toString()); return effect("reevaluate");
            });
            var ai = VerifyAddTextSmall.proxy(ModularFleetAIAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getTacticalModule" -> tactical;
                case "setActionTextOverride" -> { check(a[0] == null, m.toString()); yield effect("clear-action"); }
                default -> throw new AssertionError(m);
            });
            fleet = VerifyAddTextSmall.proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getName" -> "Fixture Squadron";
                case "getLocation" -> new org.lwjgl.util.vector.Vector2f();
                case "getActivePerson", "getCommander" -> npc;
                case "getMarket" -> market;
                case "getFleetData" -> data;
                case "getFaction", "getCustomEntitySpec", "getCustomEntityType" -> null;
                case "getMemoryWithoutUpdate" -> fleetMem;
                case "getAI" -> ai;
                case "clearAssignments" -> effect("clear-assignments");
                case "removeScriptsOfClass" -> effect("remove:" + ((Class<?>) a[0]).getSimpleName());
                case "isHostileTo" -> false;
                case "addAssignment" -> {
                    check(a[1] == destination, "assignment destination");
                    yield effect("assign:" + a[0]);
                }
                default -> throw new AssertionError(m);
            });
            fleetMem.set("$sourceMarket", market);
            var peopleRow = VerifyAddTextSmall.proxy(ImportantPeopleAPI.PersonDataAPI.class, (p, m, a) -> {
                check(m.getName().equals("getPerson"), m.toString()); return npc;
            });
            var people = VerifyAddTextSmall.proxy(ImportantPeopleAPI.class, (p, m, a) -> {
                check(m.getName().equals("getData") && a[0].equals("heg_ga_officer"), m.toString());
                return peopleRow;
            });
            var rules = VerifyAddTextSmall.proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getBestMatching" -> { check(a[1].equals(TRIGGER), "unexpected dispatch"); yield row; }
                case "performTokenReplacement" -> {
                    check(a[2] == fleet && a[3] == scope, "wrong display scope");
                    yield engine.performTokenReplacement((String) a[0], (String) a[1], fleet, scope);
                }
                default -> throw new AssertionError(m);
            });
            Global.setSector(VerifyAddTextSmall.proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getRules" -> rules;
                case "getPlayerFleet" -> fleet;
                case "getCharacterData" -> character;
                case "getPlayerPerson" -> player;
                case "getImportantPeople" -> people;
                default -> throw new AssertionError(m);
            }));
            var panel = VerifyAddTextSmall.proxy(TextPanelAPI.class, (p, m, a) -> {
                check(m.getName().equals("addParagraph") && a.length == 1, m.toString());
                check(effects.isEmpty(), "body printed after script effects");
                displayed.add((String) a[0]);
                return null;
            });
            var options = VerifyAddTextSmall.proxy(OptionPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "setShortcut", "removeOption" -> effect(m.getName() + ":" + Arrays.toString(a));
                default -> throw new AssertionError(m);
            });
            var visual = VerifyAddTextSmall.proxy(VisualPanelAPI.class, (p, m, a) -> {
                check(m.getName().equals("showPersonInfo") && a[0] == npc, m.toString());
                return effect("portrait:" + a[1]);
            });
            dialog = VerifyAddTextSmall.proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getTextPanel" -> panel;
                case "getVisualPanel" -> visual;
                case "getOptionPanel" -> options;
                case "getInteractionTarget" -> fleet;
                default -> throw new AssertionError(m);
            });
        }

        private Object effect(String e) { effects.add(e); return null; }

        List<String> snapshot() {
            var result = new ArrayList<>(effects);
            for (var entry : new TreeMap<>(scope).entrySet()) {
                for (var key : new TreeSet<>(entry.getValue().getKeys())) {
                    if (key.equals("$sourceMarket")) continue; // Fixture pointer, not a command effect.
                    var mem = entry.getValue();
                    result.add(entry.getKey() + ":" + key + "=" + mem.get(key) + "@" + mem.getExpire(key));
                }
            }
            return result;
        }
    }

    private static String[] alternatives(String value) {
        return value.replaceAll("\\s+$", "").split("\nOR\n", -1);
    }

    private static Map<String, Integer> tokens(String body) {
        var result = new TreeMap<String, Integer>();
        VARIABLE.matcher(body).results().forEach(m -> result.merge(m.group(), 1, Integer::sum));
        return result;
    }

    @SuppressWarnings("unchecked")
    private List<String> replay(String id, String commandText, String body, boolean male, String honorific)
            throws Exception {
        var row = (RuleAPI) rule.newInstance(id, TRIGGER, "");
        for (var raw : commandText.split("\n")) {
            var line = raw.strip();
            if (!line.isEmpty() && !line.startsWith("#")) {
                ((Collection<Object>) script.invoke(row)).add(expression.newInstance(line));
            }
        }
        row.getText().add(body);
        var fx = new Fixture(engine, row, male, honorific);
        var before = fx.snapshot();
        var replacements = engine.getTokenReplacements(id, fx.fleet, fx.scope);
        var values = List.of(male ? "he" : "she", male ? "He" : "She", male ? "his" : "her",
                male ? "His" : "Her", honorific == null ? (male ? "ma'am" : "sir") : "envoy",
                honorific == null ? (male ? "Ma'am" : "Sir") : "Envoy");
        for (int i = 0; i < PERSON.size(); i++) {
            check(values.get(i).equals(replacements.get(PERSON.get(i))), id + ": alias " + PERSON.get(i)
                    + " got " + replacements.get(PERSON.get(i)));
        }
        // Independently expand full variable tokens from the fixture, not by calling the dispatcher again.
        var expected = VARIABLE.matcher(body).replaceAll(match -> {
            var value = replacements.getOrDefault(match.group(), fx.scope.get("local").getString(match.group()));
            check(value != null, id + ": missing fixture value for " + match.group());
            return Matcher.quoteReplacement(value);
        });
        check(FireBest.fire(null, fx.dialog, fx.scope, TRIGGER), id + ": not fired");
        check(fx.displayed.equals(List.of(expected)), id + ": display mismatch " + fx.displayed);
        var after = fx.snapshot();
        check(commandText.isBlank() == before.equals(after), id + ": missing or unexpected script effect " + after);
        for (var raw : commandText.split("\n")) {
            var command = raw.strip();
            if (command.startsWith("ShowPersonVisual")) {
                check(fx.effects.stream().anyMatch(e -> e.startsWith("portrait:")), id + ": portrait not shown");
            } else if (command.startsWith("SetShortcut ")) {
                var option = command.split("\\s+")[1];
                check(fx.effects.contains("setShortcut:[" + option + ", 1, false, false, false, true]"),
                        id + ": missing shortcut " + fx.effects);
            } else if (command.startsWith("RemoveOption ")) {
                var option = command.split("\\s+")[1];
                check(fx.effects.contains("removeOption:[" + option + "]"), id + ": missing option removal");
            } else if (command.startsWith("$entity.ignorePlayerCommRequests =")) {
                check(fx.scope.get("entity").getBoolean("$ignorePlayerCommRequests"), id + ": entity flag not set");
            } else if (command.startsWith("$market.askedVIPaboutCoureuse =")) {
                check(fx.scope.get("market").getBoolean("$askedVIPaboutCoureuse"), id + ": market flag not set");
            } else if (command.startsWith("$askedAboutCoureuse =")) {
                check(fx.scope.get("local").getBoolean("$askedAboutCoureuse"), id + ": local flag not set");
            } else if (command.equals("$player.luddicAttitudeSecular++")) {
                check(fx.scope.get("player").getFloat("$luddicAttitudeSecular") == 6f, id + ": counter not incremented");
            }
        }
        if (commandText.contains("MakeOtherFleetGoAway")) {
            check(fx.fleetMem.getBoolean(Misc.FLEET_RETURNING_TO_DESPAWN)
                    && fx.fleetMem.getBoolean("$cfai_makeNonHostile"), id + ": incomplete fleet effects");
        }
        return after;
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 4, "usage: VerifyRulePersonTokenCase rc9.csv v10.csv candidate.csv witnesses.tsv");
        var verifier = new VerifyRulePersonTokenCase();
        var stock = load(Path.of(args[0]));
        var baseline = load(Path.of(args[1]));
        var revised = load(Path.of(args[2]));
        var ids = new HashSet<String>();
        int runs = 0;
        for (var line : Files.readAllLines(Path.of(args[3]), UTF_8)) {
            var f = Arrays.stream(line.split("\t", -1)).map(s -> new String(Base64.getDecoder().decode(s), UTF_8)).toList();
            check(f.size() == 4 && ids.add(f.get(0)), "invalid/duplicate witness");
            var id = f.get(0);
            var row = stock.get(id);
            for (var field : List.of("trigger", "conditions", "script")) {
                check(row.getString(field).equals(baseline.get(id).getString(field))
                        && row.getString(field).equals(revised.get(id).getString(field)), id + ": changed " + field);
            }
            var english = row.getString("text");
            var chinese = revised.get(id).getString("text");
            check(english.equals(f.get(1)) && english.equals(baseline.get(id).getString("text"))
                    && chinese.equals(f.get(3)) && !f.get(2).equals(chinese), id + ": divergent witness");
            var en = alternatives(english);
            var zh = alternatives(chinese);
            check(en.length == zh.length, id + ": alternative count");
            for (int i = 0; i < en.length; i++) {
                check(tokens(en[i]).equals(tokens(zh[i])), id + ": changed variable contract");
                for (boolean male : List.of(true, false)) {
                    for (String honorific : Arrays.asList(null, "Envoy")) {
                        var command = row.getString("script");
                        var a = verifier.replay(id, command, en[i], male, honorific);
                        var b = verifier.replay(id, command, zh[i], male, honorific);
                        check(a.equals(b), id + ": side effects diverged");
                        runs += 2;
                    }
                }
            }
        }
        check(stock.keySet().equals(baseline.keySet()) && stock.keySet().equals(revised.keySet()), "row IDs changed");
        var delta = new HashSet<String>();
        for (var id : baseline.keySet()) {
            var then = baseline.get(id);
            var now = revised.get(id);
            for (var field : List.of("trigger", "conditions", "script", "options")) {
                check(Objects.equals(then.optString(field), now.optString(field)), id + ": unexpected " + field);
            }
            if (!then.getString("text").equals(now.getString("text"))) delta.add(id);
        }
        check(!ids.isEmpty() && ids.equals(delta), "body delta and witnesses differ");
        System.out.println("Verified stock RC9 CSV, token generator and full scripts: " + ids.size()
                + " body edits, " + runs + " replay runs (both bodies, player/NPC genders, and custom honorific)");
    }
}
