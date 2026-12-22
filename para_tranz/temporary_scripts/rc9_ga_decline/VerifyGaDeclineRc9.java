import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.*;
import com.fs.starfarer.api.campaign.econ.MarketAPI;
import com.fs.starfarer.api.campaign.rules.*;
import com.fs.starfarer.api.characters.ImportantPeopleAPI;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.impl.campaign.intel.bar.events.BarEventManager;
import com.fs.starfarer.api.impl.campaign.missions.hub.HubMission;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.api.loading.PersonMissionSpec;
import com.fs.starfarer.campaign.rules.Memory;
import com.fs.starfarer.campaign.rules.Rules;
import com.fs.util.C;
import java.awt.Color;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;
import org.json.JSONArray;
import org.json.JSONObject;

public final class VerifyGaDeclineRc9 {
    static final String TRIGGER = "DialogOptionSelected";
    static final String RULE = "gaMeetingDecline";
    static Method best;

    static void require(boolean ok, String what) {
        if (!ok) throw new AssertionError(what);
    }

    static void eq(Object a, Object b) {
        if (!Objects.equals(a, b)) throw new AssertionError(a + " != " + b);
    }

    static AssertionError unexpected(Method method) {
        return new AssertionError("Unmodeled native call: " + method);
    }

    static JSONObject exercise(String picked, boolean abort) throws Exception {
        Map<String, MemoryAPI> memory = new HashMap<>();
        for (String k : List.of("local", "entity", "player", "global", "market", "faction")) {
            memory.put(k, new Memory());
        }
        memory.get("local").set("$option", picked);
        memory.get("entity").set("$id", "station_galatia_academy");
        List<String> trace = new ArrayList<>();
        List<String> paragraphs = new ArrayList<>();
        Map<String, String> options = new LinkedHashMap<>();
        Map<String, Boolean> hidden = new TreeMap<>(Map.of("baird", true, "sebestyen", true));
        var directory = VerifyAddTextSmall.proxy(CommDirectoryAPI.class, (p, m, a) -> {
            if (!m.getName().equals("getEntryForPerson")) throw unexpected(m);
            String id = (String) a[0];
            require(hidden.containsKey(id), "unknown comm entry: " + id);
            return VerifyAddTextSmall.proxy(CommDirectoryEntryAPI.class, (ep, em, ea) -> {
                if (!em.getName().equals("setHidden")) throw unexpected(em);
                hidden.put(id, (Boolean) ea[0]);
                trace.add("hidden:" + id + ":" + ea[0]);
                return null;
            });
        });
        var market = VerifyAddTextSmall.proxy(MarketAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCommDirectory" -> directory;
            default -> throw unexpected(m);
        });
        var persons = new HashMap<String, PersonAPI>();
        for (String id : hidden.keySet()) {
            persons.put(id, VerifyAddTextSmall.proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> id;
                case "getMarket" -> market;
                default -> throw unexpected(m);
            }));
        }
        var important = VerifyAddTextSmall.proxy(ImportantPeopleAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getPerson" -> persons.get((String) a[0]);
            default -> throw unexpected(m);
        });
        var target = VerifyAddTextSmall.proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
            case "getActivePerson" -> null;
            case "getMarket" -> market;
            case "getMemoryWithoutUpdate", "getMemory" -> memory.get("entity");
            default -> throw unexpected(m);
        });
        var textPanel = VerifyAddTextSmall.proxy(TextPanelAPI.class, (p, m, a) -> switch (m.getName()) {
            case "addPara", "addParagraph" -> { paragraphs.add((String) a[0]); yield null; }
            default -> throw unexpected(m);
        });
        var optionPanel = VerifyAddTextSmall.proxy(OptionPanelAPI.class, (p, m, a) -> switch (m.getName()) {
            case "clearOptions" -> { options.clear(); yield null; }
            case "addOption" -> { options.put((String) a[1], (String) a[0]); yield null; }
            default -> throw unexpected(m);
        });
        var dialog = VerifyAddTextSmall.proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getTextPanel" -> textPanel;
            case "getOptionPanel" -> optionPanel;
            case "getInteractionTarget" -> target;
            default -> throw unexpected(m);
        });
        var rules = VerifyAddTextSmall.proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getBestMatching" -> best.invoke(null, a[0], a[1], dialog, memory);
            case "performTokenReplacement" -> a[1]; // This specific body and exit label contain no tokens.
            default -> throw unexpected(m);
        });
        Global.setSector(VerifyAddTextSmall.proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getRules" -> rules;
            case "getImportantPeople" -> important;
            case "getMemoryWithoutUpdate" -> memory.get("global");
            default -> throw unexpected(m);
        }));
        var mission = VerifyAddTextSmall.proxy(HubMission.class, (p, m, a) -> switch (m.getName()) {
            case "setGenRandom" -> { trace.add("gaTTS:seed"); yield null; }
            case "createAndAbortIfFailed" -> {
                require(a[0] == market && Boolean.FALSE.equals(a[1]), "mission market/flags");
                trace.add("gaTTS:create"); yield null;
            }
            case "isMissionCreationAborted" -> abort;
            case "getMissionId" -> "gaTTS";
            case "accept" -> { require(a[0] == dialog && a[1] == memory, "mission dialog/memory"); trace.add("gaTTS:accept"); yield null; }
            default -> throw unexpected(m);
        });
        var spec = new PersonMissionSpec(new JSONObject().put("mission id", "gaTTS")
                .put("plugin", "com.fs.starfarer.api.impl.campaign.missions.hub.BaseHubMission")) {
            @Override public HubMission createMission() { trace.add("gaTTS:new"); return mission; }
        };
        Global.setSettings(VerifyAddTextSmall.proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getMissionSpec" -> { eq(a[0], "gaTTS"); trace.add("gaTTS:spec"); yield spec; }
            case "isDevMode", "getBoolean" -> false;
            case "getInt" -> 1;
            case "getFloat" -> 1f;
            case "getColor" -> Color.GRAY;
            case "getAllBarEventSpecs" -> List.of();
            default -> throw unexpected(m);
        }));
        new BarEventManager();
        var matches = Rules.Ò00000(null, TRIGGER, dialog, memory).stream().map(RuleAPI::getId).toList();
        if (!RULE.equals(picked)) {
            require(!matches.contains(RULE), "wrong option selected target");
            return new JSONObject().put("negative", "target not selected");
        }
        eq(matches, List.of(RULE));
        require(FireBest.fire(null, dialog, memory, TRIGGER), "FireBest did not dispatch");
        eq(paragraphs.size(), 1);
        require(!paragraphs.get(0).contains("$"), "body unexpectedly requires variable substitution");
        eq(options.keySet(), Set.of("gaMeetingEnd"));
        eq(hidden, Map.of("baird", false, "sebestyen", false));
        eq(memory.get("entity").getBoolean("$declinedProvost"), true);
        eq(memory.get("player").getBoolean("$metBaird"), true);
        eq(memory.get("local").getString("$missionCreationFailed"), null);
        var expected = new ArrayList<>(List.of("hidden:baird:false", "hidden:sebestyen:false",
                "gaTTS:spec", "gaTTS:new", "gaTTS:seed", "gaTTS:create"));
        if (!abort) expected.add("gaTTS:accept");
        eq(trace, expected);
        return new JSONObject().put("paragraph", paragraphs.get(0)).put("option", options.get("gaMeetingEnd"))
                .put("effects", new JSONArray(trace)).put("aborted", abort);
    }

    public static void main(String[] args) throws Exception {
        require(args.length == 4, "csv-root expected-body-json obf api");
        for (Class<?> type : List.of(Rules.class, FireBest.class)) {
            var path = Path.of(type.getProtectionDomain().getCodeSource().getLocation().toURI());
            require(Files.isSameFile(path, Path.of(type == Rules.class ? args[2] : args[3])), "Jar provenance: " + type);
        }
        VerifyAddTextSmall.bootParser();
        Global.setSettings(VerifyAddTextSmall.proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getBoolean", "isDevMode", "isInGame" -> false;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getColor" -> Color.GRAY;
            default -> throw unexpected(m);
        }));
        Global.setFactory(VerifyAddTextSmall.proxy(com.fs.starfarer.api.FactoryAPI.class, (p, m, a) -> switch (m.getName()) {
            case "createMemory" -> new Memory();
            default -> throw unexpected(m);
        }));
        C.Object().Õ00000(Path.of(args[0]).toRealPath().toString());
        Rules.class.getMethod("o00000", String.class, Class.forName("com.fs.starfarer.loading.ResourceLoaderState"))
                .invoke(null, "data/campaign/rules.csv", null);
        best = Rules.class.getMethod("o00000", String.class, String.class, InteractionDialogAPI.class, Map.class);
        var expected = new JSONObject(Files.readString(Path.of(args[1]), StandardCharsets.UTF_8));
        var accept = exercise(RULE, false);
        var abort = exercise(RULE, true);
        for (var result : List.of(accept, abort)) {
            eq(result.getString("paragraph"), expected.getString("text"));
            eq(result.getString("option"), expected.getString("option"));
        }
        System.out.println("PASS gaMeetingDecline " + new JSONArray(List.of(accept, abort, exercise("gaMeetingAccept", false))));
    }
}
