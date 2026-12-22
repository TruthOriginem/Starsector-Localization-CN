import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.FactionAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.InteractionDialogPlugin;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.RuleBasedDialog;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.impl.campaign.FleetInteractionDialogPluginImpl;
import com.fs.starfarer.api.impl.campaign.rulecmd.CallEvent;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.campaign.rules.Memory;
import com.fs.starfarer.campaign.rules.Rules;
import com.fs.util.C;
import java.awt.Color;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;
import org.codehaus.janino.JavaSourceClassLoader;
import org.json.JSONArray;
import org.json.JSONObject;

/** Isolated native dispatch probe for RC9 defaultCaden* & OpenCommLink/PopulateOptions/DialogOptionSelected. */
public final class VerifyCadenGreetings {
    private static Method getBest;
    private static Method getAll;

    private static void check(boolean ok, String msg) {
        if (!ok) throw new AssertionError(msg);
    }

    private static <T> T proxy(Class<T> iface, InvocationHandler handler) {
        return iface.cast(Proxy.newProxyInstance(iface.getClassLoader(), new Class<?>[] {iface}, handler));
    }

    private static void bootParser() throws Exception {
        var settings = Class.forName("com.fs.starfarer.settings.StarfarerSettings");
        var config = settings.getDeclaredField("öØ0000");
        config.setAccessible(true);
        var packages = new JSONArray();
        for (String suffix : List.of("", ".salvage", ".newgame", ".missions", ".academy")) {
            packages.put("com.fs.starfarer.api.impl.campaign.rulecmd" + suffix);
        }
        config.set(null, new JSONObject()
                .put("ruleCommandPackages", packages)
                .put("rules", new JSONArray())
                .put("devMode", false));
        var store = Class.forName("com.fs.starfarer.loading.scripts.ScriptStore");
        var loader = store.getDeclaredField("ø00000");
        loader.setAccessible(true);
        loader.set(null, new JavaSourceClassLoader(VerifyCadenGreetings.class.getClassLoader()));
    }

    private static final class Scene {
        final Map<String, MemoryAPI> mem = new LinkedHashMap<>();
        final List<String> paragraphs = new ArrayList<>();
        final Map<String, String> options = new LinkedHashMap<>();
        final Map<String, String> shortcuts = new LinkedHashMap<>();
        final List<String> trace = new ArrayList<>();
        final InteractionDialogAPI dialog;
        String openCommWinner;
        String secondaryWinner;
        String downstreamWinner;
        String endMode = "none";

        Scene(
                String name,
                boolean sdtuDone,
                boolean hostile,
                float fleetPoints,
                boolean sdCom,
                boolean enraged,
                boolean backer,
                boolean transponderOn,
                boolean ignoreComms,
                boolean meetCadenStage) {
            for (String s : List.of("local", "entity", "global", "player", "faction", "personFaction", "market", "sourceMarket")) {
                mem.put(s, new Memory());
            }
            // Mirrors CoreCampaignPluginImpl.updatePersonMemory + RuleBasedInteractionDialogPluginImpl.updateMemory + People.CADEN
            mem.get("local").set("$id", "caden", 0f);
            mem.get("local").set("$isPerson", true, 0f);
            mem.get("local").set("$postId", "guardLeader", 0f);
            mem.get("local").set("$rankId", "guardHighDeputyExecutor", 0f);
            mem.get("faction").set("$id", "sindrian_diktat", 0f);
            mem.get("faction").set("$isHostile", hostile, 0f);
            mem.get("faction").set("$friendlyToPlayer", !hostile && sdCom, 0f);
            mem.get("faction").set("$neutralToPlayer", !hostile && !sdCom, 0f);
            mem.get("personFaction").set("$id", "sindrian_diktat", 0f);
            mem.get("global").set("$isDevMode", false, 0f);
            mem.get("player").set("$fleetPoints", fleetPoints, 0f);
            mem.get("player").set("$transponderOn", transponderOn, 0f);
            mem.get("entity").set("$relativeStrength", 1.0f, 0f);
            mem.get("entity").set("$isHostile", hostile, 0f);
            if (ignoreComms) mem.get("entity").set("$ignorePlayerCommRequests", true, 0f);
            if (sdtuDone) mem.get("global").set("$sdtu_missionCompleted", true, 0f);
            if (sdCom) mem.get("player").set("$fcm_faction", "sindrian_diktat", 0f);
            if (enraged) mem.get("global").set("$sdtu_enragedCaden", true, 0f);
            if (backer) mem.get("global").set("$sdtu_toldCadenPlayerBacksHim", true, 0f);
            if (meetCadenStage) {
                var callable = proxy(CallEvent.CallableEvent.class, (p, m, a) -> {
                    if ("callEvent".equals(m.getName())) {
                        @SuppressWarnings("unchecked")
                        List<com.fs.starfarer.api.util.Misc.Token> toks = (List<com.fs.starfarer.api.util.Misc.Token>) a[2];
                        String cmd = toks.get(0).getString(mem);
                        trace.add("callSdtu:" + cmd);
                        if ("updateData".equals(cmd)) {
                            mem.get("local").set("$sdtu_stage", "MEET_CADEN", 0f);
                        }
                        return true;
                    }
                    throw new AssertionError("callable: " + m);
                });
                mem.get("global").set("$sdtu_ref", callable, 0f);
            }

            var factionStub = proxy(FactionAPI.class, (fp, fm, fa) -> switch (fm.getName()) {
                case "getId" -> "sindrian_diktat";
                case "getCustomBoolean" -> "offersCommissions".equals(fa[0]) || "buysAICores".equals(fa[0]);
                case "getCustomFloat" -> 0f;
                case "isPlayerFaction" -> false;
                case "isHostileTo" -> hostile;
                case "isAtBest" -> hostile;
                case "isAtWorst" -> !hostile;
                case "getRelToPlayer" -> proxy(com.fs.starfarer.api.characters.RelationshipAPI.class, (rp, rm, ra) -> switch (rm.getName()) {
                    case "getRel" -> hostile ? -1.0f : 0.0f;
                    case "getLevel" -> hostile ? com.fs.starfarer.api.campaign.RepLevel.HOSTILE : com.fs.starfarer.api.campaign.RepLevel.NEUTRAL;
                    default -> throw new AssertionError("rel: " + rm);
                });
                default -> throw new AssertionError("factionStub: " + fm);
            });
            var person = proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "caden";
                case "getPostId" -> "guardLeader";
                case "getFaction" -> factionStub;
                case "getMemory", "getMemoryWithoutUpdate" -> mem.get("local");
                default -> throw new AssertionError("person: " + m);
            });
            var cargoStub = proxy(com.fs.starfarer.api.campaign.CargoAPI.class, (cp, cm, ca) -> switch (cm.getName()) {
                case "getCommodityQuantity", "getQuantity" -> 0f;
                case "getNumFighters", "getNumWeapons" -> 0;
                default -> throw new AssertionError("cargo: " + cm);
            });
            var fleet = proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "caden_fleet_fixture";
                case "getActivePerson" -> person;
                case "setActivePerson" -> { trace.add("setActivePerson:" + a[0]); yield null; }
                case "getMemory", "getMemoryWithoutUpdate" -> mem.get("entity");
                case "getFaction" -> factionStub;
                case "getCargo" -> cargoStub;
                case "getAI", "getFleetData", "getMarket", "getContainingLocation", "getStarSystem", "getCustomPlugin", "getCustomInteractionDialogImageVisual", "getBattle" -> null;
                default -> throw new AssertionError("fleet: " + m);
            });
            var textPanel = proxy(TextPanelAPI.class, (p, m, a) -> {
                if (m.getName().equals("addParagraph")) {
                    paragraphs.add((String) a[0]);
                    trace.add("addParagraph:" + paragraphs.size());
                    return null;
                }
                if (m.getName().startsWith("setFont")) return null;
                throw new AssertionError("text: " + m);
            });
            var optionPanel = proxy(OptionPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "clearOptions" -> { options.clear(); shortcuts.clear(); trace.add("clearOptions"); yield null; }
                case "addOption" -> {
                    String text = (String) a[0];
                    String id = (String) a[1];
                    options.put(id, text);
                    trace.add("addOption:" + id + "=" + text);
                    yield null;
                }
                case "setShortcut" -> {
                    shortcuts.put((String) a[0], a[1].toString());
                    trace.add("shortcut:" + a[0] + ":" + a[1]);
                    yield null;
                }
                case "hasOption" -> options.containsKey((String) a[0]);
                default -> throw new AssertionError("option: " + m);
            });
            var plugin = (InteractionDialogPlugin) Proxy.newProxyInstance(
                    InteractionDialogPlugin.class.getClassLoader(),
                    new Class<?>[] {InteractionDialogPlugin.class, RuleBasedDialog.class},
                    (p, m, a) -> switch (m.getName()) {
                        case "notifyActivePersonChanged" -> { trace.add("notifyActivePersonChanged"); yield null; }
                        case "updateMemory" -> { trace.add("updateMemory"); yield null; }
                        case "reinit" -> {
                            endMode = "reinit(" + a[0] + ")";
                            trace.add(endMode);
                            yield null;
                        }
                        default -> throw new AssertionError("plugin: " + m);
                    });
            var visual = proxy(com.fs.starfarer.api.campaign.VisualPanelAPI.class, (p, m, a) -> {
                trace.add("visual:" + m.getName());
                return null;
            });
            dialog = proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getInteractionTarget" -> fleet;
                case "getTextPanel" -> textPanel;
                case "getOptionPanel" -> optionPanel;
                case "getVisualPanel" -> visual;
                case "getPlugin" -> plugin;
                default -> throw new AssertionError("dialog: " + m);
            });
            var rules = proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getBestMatching" -> {
                    RuleAPI win = (RuleAPI) getBest.invoke(null, a[0], a[1], a[2], a[3]);
                    String trig = (String) a[1];
                    String wid = win == null ? "none" : win.getId();
                    trace.add("best:" + trig + ":" + wid);
                    if (trig.equals("OpenCommLink")) openCommWinner = wid;
                    else if (trig.equals("DialogOptionSelected")) downstreamWinner = wid;
                    else secondaryWinner = trig + "=" + wid;
                    yield win;
                }
                case "getAllMatching" -> {
                    @SuppressWarnings("unchecked")
                    List<RuleAPI> all = (List<RuleAPI>) getAll.invoke(null, a[0], a[1], a[2], a[3]);
                    String trig = (String) a[1];
                    trace.add("all:" + trig + ":" + all.stream().map(RuleAPI::getId).toList());
                    yield all;
                }
                case "performTokenReplacement" -> {
                    String s = (String) a[1];
                    yield s.replace("$playerName", "TestCaptain");
                }
                default -> throw new AssertionError("rules: " + m);
            });
            var people = proxy(com.fs.starfarer.api.characters.ImportantPeopleAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getPerson", "getData" -> null;
                default -> throw new AssertionError("people: " + m);
            });
            var clock = proxy(com.fs.starfarer.api.campaign.CampaignClockAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getMonth" -> 5;
                default -> throw new AssertionError("clock: " + m);
            });
            var econ = proxy(com.fs.starfarer.api.campaign.econ.EconomyAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getMarket" -> null;
                case "getMarketsCopy" -> List.of();
                default -> throw new AssertionError("econ: " + m);
            });
            Global.setSector(proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getRules" -> rules;
                case "getImportantPeople" -> people;
                case "getFaction", "getPlayerFaction" -> factionStub;
                case "getClock" -> clock;
                case "getEconomy" -> econ;
                case "getPlayerFleet" -> fleet;
                case "getMemoryWithoutUpdate" -> mem.get("global");
                case "getPlayerMemoryWithoutUpdate" -> mem.get("player");
                default -> throw new AssertionError("sector: " + m);
            }));

            // Seed a pre-existing fleet menu option to detect whether OpenCommLink/PopulateOptions clears options.
            options.put("PRE_EXISTING_FLEET_OPT", "Pre-existing fleet menu");
        }

        Map<String, Object> runOpenComm(String expectedWinner, String expectedOptionId, String expectedLabel, String expectedDownstream, String optionExpectation) throws Exception {
            boolean ok = FireBest.fire(null, dialog, mem, "OpenCommLink");
            check(ok, "OpenCommLink did not match");
            check(expectedWinner.equals(openCommWinner), "Expected OpenCommLink=" + expectedWinner + ", got " + openCommWinner);
            switch (optionExpectation) {
                case "single_option" -> {
                    check(!options.containsKey("PRE_EXISTING_FLEET_OPT"), "Expected prior option cleared for " + expectedWinner);
                    check(options.size() == 1 && options.containsKey(expectedOptionId),
                            "Expected single option " + expectedOptionId + ", got " + options);
                    check(expectedLabel.equals(options.get(expectedOptionId)),
                            "Expected label '" + expectedLabel + "', got '" + options.get(expectedOptionId) + "'");
                }
                case "no_comms_end" -> {
                    check(trace.contains("notifyActivePersonChanged"), "Expected EndConversation notifyActivePersonChanged for " + expectedWinner);
                }
                case "preserve_prior_options" -> {
                    check(options.containsKey("PRE_EXISTING_FLEET_OPT"), "Expected prior option preserved when no PopulateOptions/options for " + expectedWinner);
                }
                default -> throw new AssertionError("Unknown optionExpectation: " + optionExpectation);
            }

            List<String> greetingParas = new ArrayList<>(paragraphs);
            Map<String, String> greetingOpts = new LinkedHashMap<>(options);
            Map<String, String> greetingShortcuts = new LinkedHashMap<>(shortcuts);

            if (expectedDownstream != null && expectedOptionId != null) {
                mem.get("local").set("$option", expectedOptionId, 0f);
                boolean clicked = FireBest.fire(null, dialog, mem, "DialogOptionSelected");
                check(clicked, "DialogOptionSelected failed for " + expectedOptionId);
                check(expectedDownstream.equals(downstreamWinner),
                        "Expected downstream=" + expectedDownstream + ", got " + downstreamWinner);
            }

            Map<String, Object> out = new LinkedHashMap<>();
            out.put("winner", openCommWinner);
            out.put("secondaryWinner", secondaryWinner == null ? "" : secondaryWinner);
            out.put("greetingParagraphs", greetingParas);
            out.put("greetingOptions", greetingOpts);
            out.put("shortcuts", greetingShortcuts);
            out.put("downstream", downstreamWinner == null ? "" : downstreamWinner);
            out.put("endMode", endMode);
            out.put("trace", trace);
            return out;
        }
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 5, "usage: VerifyCadenGreetings <mode:stock|baseline> <inputDir> <outJson> <reviewedJarsDir> <rc9CoreDir>");
        String mode = args[0];
        Path inputDir = Path.of(args[1]).toRealPath();
        Path outJson = Path.of(args[2]);
        Path reviewedDir = Path.of(args[3]).toRealPath();
        Path coreDir = Path.of(args[4]).toRealPath();

        Path rulesJar = Path.of(Rules.class.getProtectionDomain().getCodeSource().getLocation().toURI()).toRealPath();
        Path apiJar = Path.of(FleetInteractionDialogPluginImpl.class.getProtectionDomain().getCodeSource().getLocation().toURI()).toRealPath();
        if (mode.equals("stock")) {
            check(rulesJar.equals(coreDir.resolve("starfarer_obf.jar").toRealPath()), "stock rules jar mismatch: " + rulesJar);
            check(apiJar.equals(coreDir.resolve("starfarer.api.jar").toRealPath()), "stock api jar mismatch: " + apiJar);
        } else {
            check(rulesJar.equals(reviewedDir.resolve("starfarer_obf.jar").toRealPath()), "reviewed rules jar mismatch: " + rulesJar);
            check(apiJar.equals(reviewedDir.resolve("starfarer.api.jar").toRealPath()), "reviewed api jar mismatch: " + apiJar);
        }

        bootParser();
        Global.setSettings(proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "isDevMode", "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt", "getCodeFor" -> 1;
            case "getColor" -> Color.WHITE;
            default -> throw new AssertionError("settings: " + m);
        }));

        C.Object().Õ00000(inputDir.toString());
        Rules.class.getMethod("o00000", String.class, Class.forName("com.fs.starfarer.loading.ResourceLoaderState"))
                .invoke(null, "data/campaign/rules.csv", null);
        getBest = Rules.class.getMethod("o00000", String.class, String.class, InteractionDialogAPI.class, Map.class);
        getAll = Rules.class.getMethod("Ò00000", String.class, String.class, InteractionDialogAPI.class, Map.class);

        Collection<?> openCommBucket = (Collection<?>) Rules.o00000("OpenCommLink");
        Collection<?> popBucket = (Collection<?>) Rules.o00000("PopulateOptions");
        Collection<?> pickBucket = (Collection<?>) Rules.o00000("PickGreeting");
        check(openCommBucket.size() == 185, "OpenCommLink bucket size != 185: " + openCommBucket.size());
        check(popBucket.size() == 371, "PopulateOptions bucket size != 371: " + popBucket.size());
        check(pickBucket.size() == 231, "PickGreeting bucket size != 231: " + pickBucket.size());

        List<String> loadedCadenOpenComm = openCommBucket.stream()
                .map(o -> ((RuleAPI) o).getId())
                .filter(id -> id.toLowerCase().contains("caden"))
                .toList();
        check(loadedCadenOpenComm.equals(List.of(
                "defaultCadenGreeting",
                "defaultCadenGreetHostile",
                "defaultCadenGreetPostSDTU",
                "defaultCadenGreetPostSDTUcom",
                "defaultCadenGreetPostSDTUbacker",
                "sdtuCadenAngryGreeting")),
                "Unexpected loaded Caden OpenCommLink rules: " + loadedCadenOpenComm);

        // Verify none of the commented-out / retired RC8 IDs exist in any loaded bucket
        Set<String> allLoadedIds = new LinkedHashSet<>();
        for (String trig : List.of("OpenCommLink", "PopulateOptions", "PickGreeting")) {
            Collection<?> col = (Collection<?>) Rules.o00000(trig);
            col.forEach(o -> allLoadedIds.add(((RuleAPI) o).getId()));
        }
        for (String absent : List.of(
                "defaultCadenGreetingPreSDTU",
                "defaultCadenGreetPreSDTUWeakPlayer",
                "defaultCadenGreetPreSDTUWeak",
                "#defaultCadenGreetPreSDTUWeak",
                "defaultCadenGreetPostSDTUWeakPlayer",
                "#defaultCadenGreetPostSDTUWeakPlayer",
                "defaultCadenGreetPostSDTUcommission")) {
            check(!allLoadedIds.contains(absent), "Unexpectedly loaded retired/commented rule: " + absent);
        }

        String cutLabel = mode.equals("stock") ? "Cut the comm link" : "切断通讯链接";
        String contLabel = mode.equals("stock") ? "Continue" : "继续";

        var scenes = new LinkedHashMap<String, Object>();

        scenes.put("pre_sdtu_default",
                new Scene("pre_sdtu_default", false, false, 150f, false, false, false, true, false, false)
                        .runOpenComm("defaultCadenGreeting", "cutCommLink", cutLabel, "convEnd", "single_option"));

        scenes.put("pre_sdtu_weak_player_fp50",
                new Scene("pre_sdtu_weak_player_fp50", false, false, 50f, false, false, false, true, false, false)
                        .runOpenComm("defaultCadenGreeting", "cutCommLink", cutLabel, "convEnd", "single_option"));

        scenes.put("pre_sdtu_transponder_off",
                new Scene("pre_sdtu_transponder_off", false, false, 150f, false, false, false, false, false, false)
                        .runOpenComm("defaultCadenGreeting", "cutCommLink", cutLabel, "convEnd", "single_option"));

        scenes.put("pre_sdtu_ignore_comms",
                new Scene("pre_sdtu_ignore_comms", false, false, 150f, false, false, false, true, true, false)
                        .runOpenComm("greetingNoComms", null, null, null, "no_comms_end"));

        scenes.put("hostile",
                new Scene("hostile", false, true, 150f, false, false, false, true, false, false)
                        .runOpenComm("defaultCadenGreetHostile", "cutCommLinkNoText", contLabel, "convEndNoText", "single_option"));

        scenes.put("post_sdtu_default",
                new Scene("post_sdtu_default", true, false, 150f, false, false, false, true, false, false)
                        .runOpenComm("defaultCadenGreetPostSDTU", "cutCommLink", cutLabel, "convEnd", "single_option"));

        scenes.put("post_sdtu_weak_player_fp50",
                new Scene("post_sdtu_weak_player_fp50", true, false, 50f, false, false, false, true, false, false)
                        .runOpenComm("defaultCadenGreetPostSDTU", "cutCommLink", cutLabel, "convEnd", "single_option"));

        scenes.put("post_sdtu_sd_commission",
                new Scene("post_sdtu_sd_commission", true, false, 150f, true, false, false, true, false, false)
                        .runOpenComm("defaultCadenGreetPostSDTUcom", "cutCommLink", cutLabel, "convEnd", "single_option"));

        scenes.put("post_sdtu_sd_commission_enraged",
                new Scene("post_sdtu_sd_commission_enraged", true, false, 150f, true, true, false, true, false, false)
                        .runOpenComm("defaultCadenGreetPostSDTU", "cutCommLink", cutLabel, "convEnd", "single_option"));

        scenes.put("post_sdtu_backer_with_sd_commission",
                new Scene("post_sdtu_backer_with_sd_commission", true, false, 150f, true, false, true, true, false, false)
                        .runOpenComm("defaultCadenGreetPostSDTUbacker", null, null, null, "preserve_prior_options"));

        scenes.put("post_sdtu_backer_enraged",
                new Scene("post_sdtu_backer_enraged", true, false, 150f, false, true, true, true, false, false)
                        .runOpenComm("defaultCadenGreetPostSDTU", "cutCommLink", cutLabel, "convEnd", "single_option"));

        scenes.put("meet_caden_sdtu_quest",
                new Scene("meet_caden_sdtu_quest", false, false, 150f, true, false, false, true, false, true)
                        .runOpenComm("sdtuCadenAngryGreeting", "sdtu_cadenTalk1", contLabel, "sdtuCadenTalk1", "single_option"));

        var payload = new JSONObject();
        payload.put("mode", mode);
        payload.put("rulesJar", rulesJar.toString());
        payload.put("apiJar", apiJar.toString());
        payload.put("loadedCadenOpenComm", loadedCadenOpenComm);
        payload.put("scenes", scenes);
        Files.writeString(outJson, payload.toString(2) + "\n", StandardCharsets.UTF_8);
        System.out.printf("PASS %s: 12 scenes verified via %s%n", mode, rulesJar);
    }
}
