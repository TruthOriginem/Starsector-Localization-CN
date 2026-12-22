import static java.nio.charset.StandardCharsets.UTF_8;

import com.fs.starfarer.api.EveryFrameScript;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.SoundPlayerAPI;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.CommDirectoryAPI;
import com.fs.starfarer.api.campaign.CommDirectoryEntryAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.VisualPanelAPI;
import com.fs.starfarer.api.campaign.ai.ModularFleetAIAPI;
import com.fs.starfarer.api.campaign.ai.TacticalModulePlugin;
import com.fs.starfarer.api.campaign.econ.MarketAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.characters.ImportantPeopleAPI;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.api.impl.campaign.shared.SharedData;
import com.fs.starfarer.api.util.Misc;
import com.fs.starfarer.campaign.rules.Memory;
import java.lang.reflect.Constructor;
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
import java.util.TreeMap;
import java.util.function.Supplier;
import org.json.JSONArray;
import org.json.JSONObject;

/** Replay individual, unchanged RC9 expressions in a one-command rule with either CSV body. */
public final class VerifyRuleBodyCommandFamilies {
    private static final String TRIGGER = "ProbeRuleBodyCommand";

    private static void check(boolean condition, String context) {
        VerifyAddTextSmall.check(condition, context);
    }

    private static Map<String, JSONObject> load(Path file) throws Exception {
        var read = Class.forName("com.fs.starfarer.loading.LoadingUtils")
                .getMethod("o00000", java.io.InputStream.class);
        var preprocess = Class.forName("com.fs.starfarer.loading.SpecStore")
                .getMethod("Ó00000", String.class);
        var parse = Class.forName("com.fs.starfarer.loading.G").getMethod("super", String.class);
        JSONArray rows;
        try (var input = Files.newInputStream(file)) {
            rows = (JSONArray) parse.invoke(null, preprocess.invoke(null, read.invoke(null, input)));
        }
        var result = new HashMap<String, JSONObject>();
        for (int i = 0; i < rows.length(); i++) {
            var row = rows.getJSONObject(i);
            var id = row.getString("id");
            if (!id.isEmpty() && !id.startsWith("#")) check(result.put(id, row) == null, id);
        }
        return result;
    }

    private static final class Fixture {
        final List<String> effects = new ArrayList<>();
        final List<String> text = new ArrayList<>();
        final List<EveryFrameScript> queued = new ArrayList<>();
        final Memory fleetMemory = new Memory();
        final Memory local = new Memory();
        final Map<String, Object> persistent = new HashMap<>();
        final String id;
        final CampaignFleetAPI fleet;
        final ImportantPeopleAPI people;
        final VisualPanelAPI visual;

        Fixture(String id) {
            this.id = id;
            var destination = VerifyAddTextSmall.proxy(SectorEntityToken.class, (p, m, a) -> {
                check(m.getName().equals("getName"), m.toString());
                return "Fixture Station";
            });
            var market = VerifyAddTextSmall.proxy(MarketAPI.class, (p, m, a) -> {
                if (m.getName().equals("getName")) return "Fixture Station";
                check(m.getName().equals("getPrimaryEntity"), m.toString());
                return destination;
            });
            fleetMemory.set("$sourceMarket", market);
            var tactical = VerifyAddTextSmall.proxy(TacticalModulePlugin.class, (p, m, a) -> {
                check(m.getName().equals("forceTargetReEval"), m.toString());
                effects.add("reevaluate");
                return null;
            });
            var ai = VerifyAddTextSmall.proxy(ModularFleetAIAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getTacticalModule" -> tactical;
                case "setActionTextOverride" -> { check(a[0] == null, m.toString()); yield effect("clear-action"); }
                default -> throw new AssertionError(m);
            });
            fleet = VerifyAddTextSmall.proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getMemoryWithoutUpdate" -> fleetMemory;
                case "getAI" -> ai;
                case "clearAssignments" -> effect("clear-assignments");
                case "removeScriptsOfClass" -> effect("remove:" + ((Class<?>) a[0]).getSimpleName());
                case "isHostileTo" -> hostile();
                case "addAssignment" -> {
                    check(a[1] == destination, "assignment destination");
                    yield effect("assign:" + a[0]);
                }
                default -> throw new AssertionError(m);
            });

            var entry = VerifyAddTextSmall.proxy(CommDirectoryEntryAPI.class, (p, m, a) -> {
                check(m.getName().equals("setHidden"), m.toString());
                return effect("hidden:" + a[0]);
            });
            var directory = VerifyAddTextSmall.proxy(CommDirectoryAPI.class, (p, m, a) -> {
                check(m.getName().equals("getEntryForPerson") && a[0].equals(id), m.toString());
                return entry;
            });
            var personMarket = VerifyAddTextSmall.proxy(MarketAPI.class, (p, m, a) -> {
                check(m.getName().equals("getCommDirectory"), m.toString());
                return directory;
            });
            var person = VerifyAddTextSmall.proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> id;
                case "getMarket" -> personMarket;
                case "setPortraitSprite" -> effect("portrait:" + a[0]);
                default -> throw new AssertionError(m);
            });
            var data = VerifyAddTextSmall.proxy(ImportantPeopleAPI.PersonDataAPI.class, (p, m, a) -> {
                check(m.getName().equals("getPerson"), m.toString());
                return person;
            });
            people = VerifyAddTextSmall.proxy(ImportantPeopleAPI.class, (p, m, a) -> {
                check(a[0].equals(id), "person id: " + a[0]);
                return switch (m.getName()) {
                    case "getData" -> data;
                    case "getPerson" -> person;
                    default -> throw new AssertionError(m);
                };
            });
            visual = VerifyAddTextSmall.proxy(VisualPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "showThirdPerson" -> { check(a[0] == person, m.toString()); yield effect("show-third:" + id); }
                case "hideThirdPerson" -> effect("hide-third");
                default -> throw new AssertionError(m);
            });
        }

        private boolean hostile() {
            return fleetMemory.getBoolean("$cfai_makeHostile") && !fleetMemory.getBoolean("$cfai_makeNonHostile");
        }

        private Object effect(String value) { effects.add(value); return null; }

        InteractionDialogAPI dialog(RuleAPI row) {
            var rules = VerifyAddTextSmall.proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getBestMatching" -> { check(a[1].equals(TRIGGER), "unexpected dispatch"); yield row; }
                case "performTokenReplacement" -> a[1]; // Display boundary, pre-substitution.
                default -> throw new AssertionError(m);
            });
            var player = VerifyAddTextSmall.proxy(CampaignFleetAPI.class, (p, m, a) -> {
                check(m.getName().equals("isHostileTo") && a[0] == fleet, m.toString());
                return hostile();
            });
            Global.setSector(VerifyAddTextSmall.proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getRules" -> rules;
                case "getPlayerFleet" -> player;
                case "getImportantPeople" -> people;
                case "getPersistentData" -> persistent;
                case "addScript" -> { queued.add((EveryFrameScript) a[0]); yield effect("queued"); }
                default -> throw new AssertionError(m);
            }));
            Global.setSoundPlayer(VerifyAddTextSmall.proxy(SoundPlayerAPI.class, (p, m, a) -> switch (m.getName()) {
                case "restartCurrentMusic" -> effect("restart-music");
                case "setSuspendDefaultMusicPlayback" -> effect("suspend-music:" + a[0]);
                default -> throw new AssertionError(m);
            }));
            var panel = VerifyAddTextSmall.proxy(TextPanelAPI.class, (p, m, a) -> {
                check(m.getName().equals("addParagraph") && a.length == 1, m.toString());
                check(effects.isEmpty(), "body printed after command effects");
                text.add((String) a[0]);
                return null;
            });
            return VerifyAddTextSmall.proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getTextPanel" -> panel;
                case "getVisualPanel" -> visual;
                case "getInteractionTarget" -> fleet;
                default -> throw new AssertionError(m);
            });
        }
    }

    private final Constructor<?> row;
    private final Constructor<?> expression;

    private VerifyRuleBodyCommandFamilies() throws Exception {
        VerifyAddTextSmall.bootParser();
        row = Class.forName("com.fs.starfarer.campaign.rules.Object")
                .getConstructor(String.class, String.class, String.class);
        expression = Class.forName("com.fs.starfarer.campaign.rules.A").getConstructor(String.class);
        Global.setSettings(VerifyAddTextSmall.proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getSpriteName" -> { check(a[0].equals("characters"), m.toString()); yield "fixture/" + a[1]; }
            case "isDevMode", "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getColor" -> java.awt.Color.WHITE;
            default -> throw new AssertionError(m);
        }));
    }

    private static String flag(String kind) {
        return switch (kind) {
            case "MakeOtherFleetImportant" -> "$missionImportant";
            case "MakeOtherFleetPreventDisengage" -> "$cfai_makePreventDisengage";
            case "MakeOtherFleetNoRepImpact" -> "$noRepImpact";
            case "MakeOtherFleetAggressive" -> "$cfai_makeAggressive";
            case "MakeOtherFleetHostile" -> "$cfai_makeHostile";
            case "MakeOtherFleetNonHostile" -> "$cfai_makeNonHostile";
            default -> "";
        };
    }

    @SuppressWarnings("unchecked")
    private List<String> replay(String id, String line, String body) throws Exception {
        var args = line.strip().split("[ \t]+");
        var kind = args[0];
        var expr = expression.newInstance(line.strip());
        var parsedClass = expression.getDeclaringClass().getMethod("getCommandClass").invoke(expr);
        if (!kind.startsWith("$")) {
            check(("com.fs.starfarer.api.impl.campaign.rulecmd." + kind).equals(parsedClass), line);
        }
        var rule = (RuleAPI) row.newInstance(id, TRIGGER, "");
        ((Collection<Object>) row.getDeclaringClass().getMethod("getScript").invoke(rule)).add(expr);
        rule.getText().add(body);
        var fx = new Fixture(args.length > 1 ? args[1] : "fixture");
        var dialog = fx.dialog(rule);
        var key = flag(kind);
        var reason = args.length >= 3 ? args[1] : "generic";
        var set = args[args.length - 1].equals("true");
        Memory counter = fx.local;
        String var = "";
        var scope = new HashMap<String, com.fs.starfarer.api.campaign.rules.MemoryAPI>();
        scope.put("local", fx.local);
        if (kind.startsWith("$")) {
            var = kind.substring(0, kind.length() - 2);
            int dot = var.indexOf('.');
            if (dot >= 0) {
                counter = new Memory();
                scope.put(var.substring(1, dot), counter);
                var = "$" + var.substring(dot + 1);
            }
            counter.set(var, 2f);
        }
        if (!key.isEmpty() && !set) Misc.setFlagWithReason(fx.fleetMemory, key, reason, true, -1f);
        if (kind.equals("MakeOtherFleetNonHostile")) {
            Misc.setFlagWithReason(fx.fleetMemory, "$cfai_makeHostile", reason, true, -1f);
        }
        check(FireBest.fire(null, dialog, scope, TRIGGER), line + ": dispatch");
        check(fx.text.equals(List.of(body)), line + ": exactly one unchanged body paragraph");
        if (!key.isEmpty()) {
            check(Misc.flagHasReason(fx.fleetMemory, key, reason) == set, line + ": flag reason");
        }
        List<String> expected = switch (kind) {
            case "MakeOtherFleetGoAway" -> {
                check(fx.fleetMemory.getBoolean(Misc.FLEET_RETURNING_TO_DESPAWN) == set, line + ": despawn flag");
                var events = new ArrayList<String>();
                if (set) events.addAll(List.of("clear-action", "reevaluate", "clear-assignments",
                        "remove:EconomyFleetAssignmentAI", "remove:PatrolAssignmentAIV4"));
                else events.add("reevaluate");
                events.addAll(List.of("assign:GO_TO_LOCATION", "assign:ORBIT_PASSIVE", "assign:GO_TO_LOCATION_AND_DESPAWN"));
                yield events;
            }
            case "MakeOtherFleetAvoidContact" -> {
                check(fx.fleetMemory.getBoolean("$cfai_avoidPlayerSlowly") == set, line + ": avoidance");
                yield List.of();
            }
            case "MakeOtherFleetHostile" -> set ? List.of("restart-music") : List.of("reevaluate", "restart-music");
            case "MakeOtherFleetNonHostile" -> set ? List.of("reevaluate", "restart-music") : List.of("restart-music");
            case "MakeOtherFleetAggressive" -> List.of("reevaluate");
            case "SetPersonHidden" -> List.of("hidden:" + args[2]);
            case "SetPersonPortrait" -> List.of("portrait:fixture/" + args[2].substring(1, args[2].length() - 1));
            case "ShowThirdPerson" -> List.of("show-third:" + args[1]);
            case "HideThirdPerson" -> List.of("hide-third");
            case "ResumeNormalMusic" -> List.of("suspend-music:false", "restart-music");
            case "SetHistorianBlurbShownAfterDelay" -> {
                check(fx.queued.size() == 1, line + ": queued script");
                var blurb = fx.queued.get(0);
                Supplier<List<String>> shown = () -> SharedData.getData().getUniqueEncounterData().historianBlurbsShown;
                check(!blurb.runWhilePaused() && shown.get().isEmpty(), line + ": no early effect");
                blurb.advance(300f);
                check(!blurb.isDone() && shown.get().isEmpty(), line + ": threshold");
                blurb.advance(1f);
                blurb.advance(1f);
                check(blurb.isDone() && shown.get().equals(List.of(args[1])), line + ": delayed effect exactly once");
                yield List.of("queued");
            }
            default -> {
                if (kind.startsWith("$")) {
                    check(counter.getFloat(var) == 3f && counter.getExpire(var) == 0f, line + ": increment/expiry");
                } else check(!key.isEmpty(), line + ": unexpected command");
                yield List.of();
            }
        };
        check(fx.effects.equals(expected), line + ": effects " + fx.effects + ", expected " + expected);
        return fx.effects;
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 4, "usage: VerifyRuleBodyCommandFamilies rc9.csv v9.csv patched.csv witnesses.tsv");
        var verifier = new VerifyRuleBodyCommandFamilies();
        var rc9 = load(Path.of(args[0]));
        var baseline = load(Path.of(args[1]));
        var patched = load(Path.of(args[2]));
        var witnesses = Files.readAllLines(Path.of(args[3]), UTF_8);
        var covered = new HashSet<String>();
        var forms = new TreeMap<String, HashSet<String>>();
        for (String witness : witnesses) {
            var f = Arrays.stream(witness.split("\t", -1))
                    .map(s -> new String(Base64.getDecoder().decode(s), UTF_8)).toArray(String[]::new);
            check(f.length == 4, "witness fields");
            var id = f[0];
            var owner = f[1];
            var line = f[3].strip();
            var en = baseline.get(id);
            var zh = patched.get(id);
            for (var field : List.of("trigger", "conditions", "script", "options")) {
                check(en.getString(field).equals(zh.getString(field)), id + ": changed " + field);
            }
            check(Arrays.stream(rc9.get(owner).getString("script").split("\n"))
                    .map(String::strip).anyMatch(line::equals), owner + ": command not in RC9 CSV");
            check(rc9.get(owner).getString("script").equals(patched.get(owner).getString("script")),
                    owner + ": changed command script");
            var a = en.getString("text");
            var b = zh.getString("text");
            check(a.equals(rc9.get(id).getString("text")) && !a.equals(b), id + ": not a new body");
            check(verifier.replay(owner, line, a).equals(verifier.replay(owner, line, b)), id + ": display-coupled effects");
            covered.add(id);
            forms.computeIfAbsent(f[2], k -> new HashSet<>()).add(line);
        }
        var changed = new HashSet<String>();
        for (var entry : baseline.entrySet()) {
            if (!entry.getValue().getString("text").equals(patched.get(entry.getKey()).getString("text"))) {
                changed.add(entry.getKey());
            }
        }
        check(!covered.isEmpty() && changed.equals(covered), "body delta not fully covered by witnesses");
        var variants = List.of(
                "MakeOtherFleetGoAway false", "MakeOtherFleetAvoidContact false",
                "MakeOtherFleetImportant fixture true", "MakeOtherFleetPreventDisengage fixture true",
                "MakeOtherFleetNoRepImpact fixture false", "MakeOtherFleetAggressive fixture false",
                "MakeOtherFleetHostile fixture false", "MakeOtherFleetNonHostile fixture false",
                "SetPersonHidden fixture true", "$player.fixture++ 0");
        for (var line : variants) {
            check(verifier.replay("fixture", line, "English body")
                    .equals(verifier.replay("fixture", line, "中文正文")), line);
        }
        var counts = new TreeMap<String, Integer>();
        forms.forEach((key, value) -> counts.put(key, value.size()));
        System.out.println("Verified RC9: " + covered.size() + " body edits, " + witnesses.size()
                + " rule/command witnesses and " + variants.size() + " fixture variants, both languages; distinct forms " + counts);
    }
}
