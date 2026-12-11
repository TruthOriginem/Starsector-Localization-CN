import com.fs.starfarer.api.FactoryAPI;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.SoundPlayerAPI;
import com.fs.starfarer.api.campaign.CommDirectoryAPI;
import com.fs.starfarer.api.campaign.CommDirectoryEntryAPI;
import com.fs.starfarer.api.campaign.FactionAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.InteractionDialogPlugin;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.PlanetAPI;
import com.fs.starfarer.api.campaign.RuleBasedDialog;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.StarSystemAPI;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.VisualPanelAPI;
import com.fs.starfarer.api.campaign.comm.IntelInfoPlugin;
import com.fs.starfarer.api.campaign.comm.IntelManagerAPI;
import com.fs.starfarer.api.campaign.econ.EconomyAPI;
import com.fs.starfarer.api.campaign.econ.MarketAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.Option;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.characters.FullName;
import com.fs.starfarer.api.characters.ImportantPeopleAPI;
import com.fs.starfarer.api.characters.MutableCharacterStatsAPI;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.graphics.SpriteAPI;
import com.fs.starfarer.api.impl.SharedUnlockData;
import com.fs.starfarer.api.impl.campaign.CoreReputationPlugin.RepActionEnvelope;
import com.fs.starfarer.api.campaign.ReputationActionResponsePlugin.ReputationAdjustmentResult;
import com.fs.starfarer.api.impl.campaign.intel.misc.LuddicShrineIntel;
import com.fs.starfarer.api.impl.campaign.missions.luddic.LuddicPilgrimsPath;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireAll;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.api.impl.campaign.rulecmd.SetEnabled;
import com.fs.starfarer.api.impl.campaign.rulecmd.SetTooltip;
import com.fs.starfarer.api.impl.campaign.rulecmd.missions.ShrineCMD;
import com.fs.starfarer.api.util.Misc;
import com.fs.starfarer.api.util.MutableValue;
import com.fs.starfarer.campaign.rules.Memory;
import com.fs.starfarer.campaign.rules.Rules;
import com.fs.util.C;
import java.awt.Color;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Full RC9 3-mode native dispatch probe for lppVolturnShrine* pending migration,
 * exercising real LuddicPilgrimsPath, ShrineCMD, Standfast unlock/conversation,
 * option IDs/priorities, and post-Askonia-Standoff razed revisit paths.
 */
public final class VerifyLppVolturnShrineRc9 {
    private static final String CLICK = "DialogOptionSelected";
    private static final String POPULATE = "PopulateOptions";
    private static final String INTERCEPT = "FireAllIntercept";

    private static final List<String> TRACE = new ArrayList<>();
    private static final Map<String, Object> DISPLAYS = new LinkedHashMap<>();
    private static final Set<String> HIT_RULES = new TreeSet<>();

    private static Method bestMethod;
    private static Method allMethod;
    private static String mode;

    private static void check(boolean ok, String msg) {
        if (!ok) throw new AssertionError(msg);
    }

    private static void eq(Object actual, Object expected, String msg) {
        if (!Objects.equals(actual, expected)) {
            throw new AssertionError(msg + ": actual=" + actual + " != expected=" + expected);
        }
    }

    private static String substituteTokens(String val) {
        String out = val
                .replace("$playerSirOrMadam", "sir")
                .replace("$PlayerSirOrMadam", "Sir")
                .replace("$playerName", "TestCaptain")
                .replace("$PlayerName", "TestCaptain")
                .replace("$personName", "Moyra Standfast");
        check(!out.contains("$"), "unresolved token in display: " + out);
        return out;
    }

    interface RuleDialogPlugin extends InteractionDialogPlugin, RuleBasedDialog {}

    static final class TestLppMission extends LuddicPilgrimsPath {
        boolean initReal(MarketAPI volturnMarket) {
            return create(volturnMarket, false);
        }

        void completeReal(InteractionDialogAPI dialog, Map<String, MemoryAPI> mem) {
            setCurrentStage(Stage.COMPLETED, dialog, mem);
            callAction("postMissionCleanup", "lppGileadShrineLeave0", dialog, List.of(), mem);
        }
    }

    static final class Scene {
        final String name;
        final Map<String, MemoryAPI> mem = new LinkedHashMap<>();
        final MemoryAPI global = new Memory();
        final MemoryAPI local = new Memory();
        final MemoryAPI playerMem = new Memory();
        final MemoryAPI marketMem = new Memory();
        final MemoryAPI volturnEntityMem = new Memory();
        final MemoryAPI standfastMem = new Memory();
        final MemoryAPI factionMem = new Memory();
        final MutableValue credits = new MutableValue(50000f);

        final List<String> paras = new ArrayList<>();
        final List<String> optionsOrder = new ArrayList<>();
        final Map<String, String> optionCaptions = new LinkedHashMap<>();
        final Map<String, Float> optionOrders = new LinkedHashMap<>();
        final Map<String, Boolean> optionEnabled = new LinkedHashMap<>();
        final Map<String, String> optionTooltips = new LinkedHashMap<>();
        final Map<String, Option> publishedOptionSpecs = new LinkedHashMap<>();
        final List<RuleAPI> matchedRules = new ArrayList<>();
        final List<IntelInfoPlugin> intels = new ArrayList<>();

        boolean standfastHidden = true;
        String factionId = "sindrian_diktat";
        PersonAPI activePerson = null;
        PersonAPI standfastPerson;
        PlanetAPI volturnPlanet;
        MarketAPI volturnMarket;
        SectorEntityToken volturnEntity;
        InteractionDialogAPI dialog;
        TestLppMission mission;

        Scene(String name) {
            this.name = name;
            TRACE.add("scene:" + name);
            for (String s : List.of("local", "entity", "global", "player", "market", "faction", "personFaction", "person")) {
                mem.put(s, new Memory());
            }
            mem.put("global", global);
            mem.put("local", local);
            mem.put("player", playerMem);
            mem.put("market", marketMem);
            mem.put("entity", volturnEntityMem);
            mem.put("faction", factionMem);

            set("player", "$credits", credits.get());
            set("player", "$name", "TestCaptain");
            set("player", "$sirOrMadam", "sir");
            set("player", "$SirOrMadam", "Sir");
            set("player", "$fcm_faction", "independent");
            set("market", "$id", "volturn");
            set("market", "$tag:luddic_shrine", true);
            set("entity", "$id", "volturn");
            set("entity", "$tag:luddic_shrine", true);
            set("faction", "$id", factionId);
            set("local", "$id", "volturn");
            set("local", "$menuState", "main");

            standfastMem.set("$id", "standfast", 0f);

            var sfName = new FullName("Moyra", "Standfast", FullName.Gender.FEMALE);
            standfastPerson = VerifyAddTextSmall.proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "standfast";
                case "getMemoryWithoutUpdate", "getMemory" -> standfastMem;
                case "getName" -> sfName;
                case "getNameString" -> "Moyra Standfast";
                case "getMarket" -> volturnMarket;
                case "getFaction" -> null;
                case "getPostId" -> "curate";
                default -> throw new AssertionError("unmodeled standfastPerson: " + m);
            });

            var sfEntry = VerifyAddTextSmall.proxy(CommDirectoryEntryAPI.class, (p, m, a) -> switch (m.getName()) {
                case "setHidden" -> {
                    standfastHidden = (Boolean) a[0];
                    TRACE.add("comm-entry:standfast:hidden=" + standfastHidden);
                    yield null;
                }
                case "isHidden" -> standfastHidden;
                case "getEntryData" -> standfastPerson;
                case "getType" -> CommDirectoryEntryAPI.EntryType.PERSON;
                default -> throw new AssertionError("unmodeled sfEntry: " + m);
            });
            var commDir = VerifyAddTextSmall.proxy(CommDirectoryAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getEntryForPerson" -> {
                    eq(a[0], "standfast", "getEntryForPerson");
                    yield sfEntry;
                }
                default -> throw new AssertionError("unmodeled commDir: " + m);
            });
            var sfData = VerifyAddTextSmall.proxy(ImportantPeopleAPI.PersonDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getPerson" -> standfastPerson;
                default -> throw new AssertionError("unmodeled sfData: " + m);
            });
            var importantPeople = VerifyAddTextSmall.proxy(ImportantPeopleAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getPerson" -> {
                    eq(a[0], "standfast", "importantPeople.getPerson");
                    yield standfastPerson;
                }
                case "getData" -> {
                    eq(a[0], "standfast", "importantPeople.getData");
                    yield sfData;
                }
                default -> throw new AssertionError("unmodeled importantPeople: " + m);
            });

            var faction = VerifyAddTextSmall.proxy(FactionAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> factionId;
                default -> throw new AssertionError("unmodeled faction: " + m);
            });

            var starSystem = VerifyAddTextSmall.proxy(StarSystemAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getEntitiesWithTag" -> {
                    var dummy = VerifyAddTextSmall.proxy(SectorEntityToken.class, (p2, m2, a2) -> switch (m2.getName()) {
                        case "getId" -> "dummy_shrine";
                        default -> throw new AssertionError("unmodeled dummy shrine: " + m2);
                    });
                    yield List.of(dummy);
                }
                default -> throw new AssertionError("unmodeled starSystem: " + m);
            });

            volturnPlanet = VerifyAddTextSmall.proxy(PlanetAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "volturn";
                case "getName" -> "Volturn";
                case "getMarket" -> volturnMarket;
                case "getMemoryWithoutUpdate", "getMemory" -> volturnEntityMem;
                case "getFaction" -> faction;
                case "hasTag" -> "luddic_shrine".equals(a[0]);
                case "getContainingLocation", "getStarSystem" -> null;
                default -> throw new AssertionError("unmodeled volturnPlanet: " + m);
            });
            volturnMarket = VerifyAddTextSmall.proxy(MarketAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "volturn";
                case "getName" -> "Volturn";
                case "getMemoryWithoutUpdate", "getMemory" -> marketMem;
                case "getCommDirectory" -> commDir;
                case "getPrimaryEntity" -> volturnEntity;
                case "getPlanetEntity" -> volturnPlanet;
                case "isPlanetConditionMarketOnly" -> false;
                case "getFaction" -> faction;
                case "getFactionId" -> factionId;
                default -> throw new AssertionError("unmodeled volturnMarket: " + m);
            });
            var stubMarket = VerifyAddTextSmall.proxy(MarketAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "stub";
                case "getMemoryWithoutUpdate", "getMemory" -> new Memory();
                default -> throw new AssertionError("unmodeled stubMarket: " + m);
            });
            volturnEntity = VerifyAddTextSmall.proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "volturn";
                case "getName" -> "Volturn";
                case "getMarket" -> volturnMarket;
                case "getMemoryWithoutUpdate", "getMemory" -> volturnEntityMem;
                case "getActivePerson" -> activePerson;
                case "setActivePerson" -> {
                    activePerson = (PersonAPI) a[0];
                    TRACE.add("active-person:" + (activePerson == null ? "none" : activePerson.getId()));
                    yield null;
                }
                case "getFaction" -> faction;
                case "hasTag" -> "luddic_shrine".equals(a[0]);
                case "getCustomInteractionDialogImageVisual" -> null;
                default -> throw new AssertionError("unmodeled volturnEntity: " + m);
            });

            var economy = VerifyAddTextSmall.proxy(EconomyAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getMarket" -> "volturn".equals(a[0]) ? volturnMarket : stubMarket;
                default -> throw new AssertionError("unmodeled economy: " + m);
            });

            var intelManager = VerifyAddTextSmall.proxy(IntelManagerAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getIntel" -> {
                    List<IntelInfoPlugin> found = new ArrayList<>();
                    for (var ii : intels) {
                        if (((Class<?>) a[0]).isInstance(ii)) found.add(ii);
                    }
                    yield found;
                }
                case "addIntel" -> {
                    intels.add((IntelInfoPlugin) a[0]);
                    TRACE.add("intel:add:" + a[0].getClass().getSimpleName());
                    yield null;
                }
                case "addIntelToTextPanel" -> {
                    TRACE.add("intel:textPanel:" + a[0].getClass().getSimpleName());
                    yield null;
                }
                default -> throw new AssertionError("unmodeled intelManager: " + m);
            });

            var textPanel = VerifyAddTextSmall.proxy(TextPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "addParagraph" -> {
                    paras.add((String) a[0]);
                    yield null;
                }
                case "addPara" -> {
                    paras.add((String) a[0]);
                    yield null;
                }
                case "setFontSmallInsignia" -> {
                    TRACE.add("fontSmall");
                    yield null;
                }
                case "setFontInsignia" -> {
                    TRACE.add("fontNormal");
                    yield null;
                }
                default -> throw new AssertionError("unmodeled textPanel: " + m);
            });

            var optionPanel = VerifyAddTextSmall.proxy(OptionPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "clearOptions" -> {
                    optionsOrder.clear();
                    optionCaptions.clear();
                    optionOrders.clear();
                    optionEnabled.clear();
                    optionTooltips.clear();
                    TRACE.add("clearOptions");
                    yield null;
                }
                case "addOption" -> {
                    String label = (String) a[0];
                    String id = (String) a[1];
                    check(publishedOptionSpecs.containsKey(id), "option not in matched rules: " + id);
                    Option spec = publishedOptionSpecs.get(id);
                    eq(label, spec.text, "option caption mismatch for " + id);
                    if (!optionsOrder.contains(id)) {
                        optionsOrder.add(id);
                    }
                    optionCaptions.put(id, label);
                    optionOrders.put(id, spec.order);
                    optionEnabled.put(id, true);
                    TRACE.add("addOption:" + id + ":order=" + spec.order);
                    yield null;
                }
                case "removeOption" -> {
                    String id = (String) a[0];
                    optionsOrder.remove(id);
                    optionCaptions.remove(id);
                    optionOrders.remove(id);
                    optionEnabled.remove(id);
                    optionTooltips.remove(id);
                    TRACE.add("removeOption:" + id);
                    yield null;
                }
                case "setEnabled" -> {
                    String id = (String) a[0];
                    boolean en = (Boolean) a[1];
                    optionEnabled.put(id, en);
                    TRACE.add("setEnabled:" + id + "=" + en);
                    yield null;
                }
                case "setTooltip" -> {
                    String id = (String) a[0];
                    String tip = (String) a[1];
                    optionTooltips.put(id, tip);
                    TRACE.add("setTooltip:" + id);
                    yield null;
                }
                case "setStoryOptionParams" -> {
                    TRACE.add("storyOption:" + a[0]);
                    yield null;
                }
                case "addOptionTooltipAppender", "addOptionConfirmation" -> {
                    TRACE.add(m.getName() + ":" + a[0]);
                    yield null;
                }
                default -> throw new AssertionError("unmodeled optionPanel: " + m);
            });

            var visualPanel = VerifyAddTextSmall.proxy(VisualPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "showLargePlanet" -> { TRACE.add("visual:showLargePlanet"); yield null; }
                case "showPlanetInfo" -> { TRACE.add("visual:showPlanetInfo"); yield null; }
                case "showImagePortion" -> { TRACE.add("visual:image:" + a[0] + ":" + a[1]); yield null; }
                case "showPersonInfo" -> {
                    PersonAPI person = (PersonAPI) a[0];
                    TRACE.add("visual:showPerson:" + person.getId() + ":" + a[1] + ":" + a[2]);
                    yield null;
                }
                default -> throw new AssertionError("unmodeled visualPanel: " + m);
            });

            var plugin = VerifyAddTextSmall.proxy(RuleDialogPlugin.class, (p, m, a) -> switch (m.getName()) {
                case "notifyActivePersonChanged" -> {
                    if (activePerson != null) {
                        local.set("$id", activePerson.getId(), 0f);
                        mem.put("entity", activePerson.getMemoryWithoutUpdate());
                        mem.put("person", activePerson.getMemoryWithoutUpdate());
                    } else {
                        local.set("$id", "volturn", 0f);
                        mem.put("entity", volturnEntityMem);
                        mem.put("person", new Memory());
                    }
                    TRACE.add("notifyActivePersonChanged:" + (activePerson == null ? "volturn" : activePerson.getId()));
                    yield null;
                }
                case "getMemoryMap" -> mem;
                default -> throw new AssertionError("unmodeled plugin: " + m);
            });

            dialog = VerifyAddTextSmall.proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getTextPanel" -> textPanel;
                case "getOptionPanel" -> optionPanel;
                case "getVisualPanel" -> visualPanel;
                case "getInteractionTarget" -> volturnEntity;
                case "getPlugin" -> plugin;
                case "makeStoryOption" -> {
                    TRACE.add("makeStoryOption:" + a[0] + ":" + a[1]);
                    yield null;
                }
                default -> throw new AssertionError("unmodeled dialog: " + m);
            });

            var rulesApi = VerifyAddTextSmall.proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getBestMatching" -> {
                    String trigger = (String) a[1];
                    RuleAPI rule = (RuleAPI) bestMethod.invoke(null, a);
                    if (trigger.equals(INTERCEPT)) {
                        check(rule == null, "unexpected FireAllIntercept winner");
                        TRACE.add("intercept:none");
                    } else {
                        check(rule != null, "missing best winner for " + trigger);
                        recordMatched("best:" + trigger + ":", List.of(rule));
                    }
                    yield rule;
                }
                case "getAllMatching" -> {
                    String trigger = (String) a[1];
                    @SuppressWarnings("unchecked")
                    List<RuleAPI> found = (List<RuleAPI>) allMethod.invoke(null, a);
                    if (POPULATE.equals(trigger)) {
                        // Sort PopulateOptions deterministically in trace and isolate volturn/standfast hits
                        found.sort(Comparator.comparing(RuleAPI::getId));
                    }
                    recordMatched("all:" + trigger + ":", found);
                    yield found;
                }
                case "performTokenReplacement" -> substituteTokens((String) a[1]);
                default -> throw new AssertionError("unmodeled rulesApi: " + m);
            });

            var playerFleet = VerifyAddTextSmall.proxy(com.fs.starfarer.api.campaign.CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getCargo" -> VerifyAddTextSmall.proxy(com.fs.starfarer.api.campaign.CargoAPI.class, (p2, m2, a2) -> switch (m2.getName()) {
                    case "getCredits" -> credits;
                    default -> throw new AssertionError("unmodeled cargo: " + m2);
                });
                default -> throw new AssertionError("unmodeled playerFleet: " + m);
            });

            var playerStats = VerifyAddTextSmall.proxy(MutableCharacterStatsAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getStoryPoints" -> 10;
                default -> throw new AssertionError("unmodeled playerStats: " + m);
            });
            Global.setSector(VerifyAddTextSmall.proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getRules" -> rulesApi;
                case "getImportantPeople" -> importantPeople;
                case "getEconomy" -> economy;
                case "getStarSystem" -> starSystem;
                case "getIntelManager" -> intelManager;
                case "getMemoryWithoutUpdate" -> global;
                case "getPlayerFleet" -> playerFleet;
                case "getPlayerMemoryWithoutUpdate" -> playerMem;
                case "getPlayerStats" -> playerStats;
                case "getFaction" -> faction;
                case "adjustPlayerReputation" -> {
                    RepActionEnvelope env = (RepActionEnvelope) a[0];
                    TRACE.add("rep:" + env.action);
                    yield new ReputationAdjustmentResult(0f);
                }
                default -> throw new AssertionError("unmodeled sector: " + m);
            }));

            Global.setSoundPlayer(VerifyAddTextSmall.proxy(SoundPlayerAPI.class, (p, m, a) -> switch (m.getName()) {
                case "playCustomMusic" -> { TRACE.add("music:play:" + a[2]); yield null; }
                case "restartCurrentMusic" -> { TRACE.add("music:end"); yield null; }
                default -> throw new AssertionError("unmodeled soundPlayer: " + m);
            }));
        }

        void set(String scope, String key, Object val) {
            mem.get(scope).set(key, val, 0f);
        }

        void recordMatched(String prefix, List<RuleAPI> rules) {
            List<String> ids = new ArrayList<>();
            for (RuleAPI r : rules) {
                ids.add(r.getId());
                HIT_RULES.add(r.getId());
                matchedRules.add(r);
                for (Option o : r.getOptions()) {
                    publishedOptionSpecs.put(o.id, o);
                }
            }
            TRACE.add(prefix + ids);
        }

        void startMission() {
            mission = new TestLppMission();
            check(mission.initReal(volturnMarket), "LuddicPilgrimsPath.create failed");
            check(global.getBoolean("$lpp_inProgress"), "$lpp_inProgress not set by real LuddicPilgrimsPath");
            TRACE.add("mission:started");
        }

        void finishMission() {
            mission.completeReal(dialog, mem);
            check(!global.getBoolean("$lpp_inProgress"), "$lpp_inProgress should be unset on completion");
            check(global.getBoolean("$lpp_missionCompleted"), "$lpp_missionCompleted not set by real LuddicPilgrimsPath");
            TRACE.add("mission:completed");
        }

        void populateOptions() {
            matchedRules.clear();
            paras.clear();
            publishedOptionSpecs.clear();
            dialog.getOptionPanel().clearOptions();
            check(FireAll.fire("testPopulate", dialog, mem, POPULATE), "FireAll PopulateOptions returned false");
            capturePopulateDisplays();
            TRACE.add("menu:" + optionsOrder);
        }

        void capturePopulateDisplays() {
            for (RuleAPI r : matchedRules) {
                String rid = r.getId();
                if (!r.getOptions().isEmpty()) {
                    List<String> capLines = new ArrayList<>();
                    for (Option o : r.getOptions()) {
                        capLines.add((o.order > 0f && o.order < 1e6f ? ((int) o.order) + ":" : "") + o.id + ":" + o.text);
                    }
                    String joined = String.join("\n", capLines);
                    recordDisplay(rid + "$options", joined);
                }
            }
            for (String oid : optionsOrder) {
                if (optionTooltips.containsKey(oid)) {
                    recordDisplay("tooltip:" + oid, optionTooltips.get(oid));
                }
            }
        }

        void click(String optionId, String... expectedWinners) {
            check(optionsOrder.contains(optionId), "missing option: " + optionId + " in " + optionsOrder);
            check(Boolean.TRUE.equals(optionEnabled.get(optionId)), "disabled option clicked: " + optionId);
            TRACE.add("click:" + optionId);
            set("local", "$option", optionId);
            matchedRules.clear();
            paras.clear();
            publishedOptionSpecs.clear();
            check(FireBest.fire(null, dialog, mem, CLICK), "FireBest DialogOptionSelected failed for " + optionId);
            List<String> actualMatched = matchedRules.stream()
                    .map(RuleAPI::getId)
                    .toList();
            for (String want : expectedWinners) {
                check(actualMatched.contains(want), "expected matched rule " + want + " missing in " + actualMatched);
            }
            int paraIdx = 0;
            for (RuleAPI r : matchedRules) {
                String rid = r.getId();
                if (!r.getText().isEmpty()) {
                    String rawBody = r.getText().get(0);
                    if (!rawBody.isBlank()) {
                        String body = substituteTokens(rawBody);
                        check(paraIdx < paras.size(), "missing paragraph for " + rid);
                        eq(paras.get(paraIdx), body, "paragraph mismatch for " + rid);
                        recordDisplay(rid + "$text", body);
                        paraIdx++;
                    }
                }
                if (!r.getOptions().isEmpty()) {
                    List<String> capLines = new ArrayList<>();
                    for (Option o : r.getOptions()) {
                        capLines.add((o.order > 0f && o.order < 1e6f ? ((int) o.order) + ":" : "") + o.id + ":" + o.text);
                    }
                    recordDisplay(rid + "$options", String.join("\n", capLines));
                }
            }
            eq(paraIdx, paras.size(), "unmatched extra paragraphs at " + optionId);
            TRACE.add("menu:" + optionsOrder);
            TRACE.add("standfastHidden=" + standfastHidden + ";metStandfast=" + playerMem.getBoolean("$metStandfast")
                    + ";didShrineIntro=" + marketMem.getBoolean("$didShrineIntro")
                    + ";teapot=" + marketMem.getBoolean("$lpp_teapotCrunch")
                    + ";fromShrine=" + playerMem.getBoolean("$lpp_standfastFromShrine"));
        }

        void recordDisplay(String key, String value) {
            if (DISPLAYS.containsKey(key)) {
                eq(DISPLAYS.get(key), value, "inconsistent repeat display for " + key);
            } else {
                DISPLAYS.put(key, value);
            }
        }
    }

    private static void runFirstVisitBranch(String branchOption, String expectedRule) {
        Scene s = new Scene("first_visit_" + branchOption);
        s.playerMem.set("$fcm_faction", "sindrian_diktat", 0f);
        s.startMission();
        s.populateOptions();
        check(s.optionsOrder.contains("lpp_volturnVisitStart"), "missing lpp_volturnVisitStart during LPP");
        eq(s.optionOrders.get("lpp_volturnVisitStart"), 21f, "priority must be 21");

        s.click("lpp_volturnVisitStart", "lppVolturnVisit");
        s.click("lpp_volturnVisitStart2", "lppVolturnFirstVisit2Diktat");
        s.click("lpp_volturnOfficialCommission1", "lppVolturnOfficialCommission1");
        s.click("lpp_volturnOfficialCommission2", "lppVolturnOfficialCommission2", "lppVolturnShrineFirstVisit1");
        s.click("lpp_volturnShrineFirstVisit2", "lppVolturnShrineFirstVisit2");
        check(s.marketMem.getBoolean("$didShrineIntro"), "$didShrineIntro not set");
        s.click(branchOption, expectedRule);
        check(!s.standfastHidden, "Standfast must be unhidden after " + branchOption);
        check(s.playerMem.getBoolean("$metStandfast"), "$player.metStandfast must be true");
        check(s.activePerson == s.standfastPerson, "BeginConversation standfast must activate Standfast");
    }

    private static void runRevisitCommissionDiktat() {
        Scene s = new Scene("revisit_commission_sd");
        s.startMission();
        s.finishMission();
        // Simulate prior first visit via commission
        s.marketMem.set("$didShrineIntro", true, 0f);
        s.marketMem.set("$usedCommissionOnShrineOfficial", true, 0f);
        s.playerMem.set("$commissionFactionId", "sindrian_diktat", 0f);

        // Verify Askonia Standoff denial path on PopulateOptions
        s.global.set("$askoniaStandoff", true, 0f);
        s.populateOptions();
        check(Boolean.TRUE.equals(s.optionEnabled.get("lpp_volturnVisitStart")), "should be enabled before denial");
        s.click("lpp_volturnVisitStart", "lppVolturnVisitDenied");
        check(s.local.getBoolean("$deniedShrineVisit"), "$deniedShrineVisit should be set");
        check(Boolean.FALSE.equals(s.optionEnabled.get("lpp_volturnVisitStart")), "lppVolturnShrineDenied should disable option");
        s.global.unset("$askoniaStandoff");
        s.local.unset("$deniedShrineVisit");
        s.local.unset("$justVisitedShrine");

        s.populateOptions();
        check(s.optionsOrder.contains("lpp_volturnVisitStart"), "lppVolturnShrineOptionAgain must publish lpp_volturnVisitStart");
        eq(s.optionOrders.get("lpp_volturnVisitStart"), 21f, "revisit priority must be 21");
        s.click("lpp_volturnVisitStart", "lppVolturnVisit");
        s.click("lpp_volturnVisitStart2", "lppVolturnVisitUsedCommission");
        s.click("lpp_volturnShrineRevisit1", "lppVolturnShrineRevisitSD2");
        s.click("shrineDoLeave", "lppHookShrineLeave");
    }

    private static void runRevisitPreStandoffCandle() {
        Scene s = new Scene("revisit_pre_standoff_candle");
        s.startMission();
        s.finishMission();
        s.marketMem.set("$didShrineIntro", true, 0f);
        s.marketMem.set("$liedShrineOfficial", true, 0f);
        s.playerMem.set("$metStandfast", true, 0f);

        s.populateOptions();
        s.click("lpp_volturnVisitStart", "lppVolturnVisit");
        s.click("lpp_volturnVisitStart2", "lppVolturnRevisitLied");
        s.click("lpp_volturnShrineRevisit1", "lppVolturnShrineRevisit2");
        s.click("lpp_volturnShrineTalkStandfast", "lppVolturnShrineRevisitTalk");
        check(s.activePerson == s.standfastPerson, "RevisitTalk must enter Standfast conversation");
        check(s.playerMem.getBoolean("$lpp_standfastFromShrine"), "$player.lpp_standfastFromShrine must be true");
        check(s.optionsOrder.contains("lpp_volturnShrineRevisitCandle"), "lppVolturnShrineCandleOpt missing");
        check(s.optionsOrder.contains("standfastShrineLeave"), "standfastShrineLeave missing");
        check(!s.optionsOrder.contains("cutCommLink"), "cutCommLink should be removed");
        s.click("lpp_volturnShrineRevisitCandle", "lppVolturnShrineRevisitCandle");
        check(!s.optionsOrder.contains("lpp_volturnShrineRevisitCandle"), "candle option must vanish once lit");
        check(s.optionsOrder.contains("standfastShrineLeave"), "standfastShrineLeave must persist");
        s.click("standfastShrineLeave", "standfastShrineLeave2", "lppHookShrineLeave");
    }

    private static void runRevisitPostStandoffRazed() {
        Scene s = new Scene("revisit_post_standoff_razed");
        s.startMission();
        s.finishMission();
        s.marketMem.set("$didShrineIntro", true, 0f);
        s.playerMem.set("$metStandfast", true, 0f);
        s.global.set("$askoniaStandoffCompleted", true, 0f);
        s.global.set("$sdse_hectorWon", true, 0f);

        s.populateOptions();
        s.click("lpp_volturnVisitStart", "lppVolturnVisit");
        s.click("lpp_volturnVisitStart2", "PostSDRvolturnShrineRevisitSDhec");
        s.click("lpp_volturnShrineRevisit1", "lppVolturnShrineRevisitRazed", "lppVolturnShrineRazedTea");
        check(s.marketMem.getBoolean("$lpp_teapotCrunch"), "$market.lpp_teapotCrunch must be set");
        s.click("shrineRazedDoLeave", "lppVolturnShrineRazedLeave");
        s.click("lpp_volturnRazedAskWhat1", "lppVolturnRazedAskWhat1sd");
        s.click("lpp_volturnRazedAskWhatSD2", "lppVolturnRazedAskWhatSD2");
        s.click("lpp_volturnRazedDoLeave", "lppVolturnRazedDoLeave");
        check(s.marketMem.getBoolean("$didShrineIntroPostSDR"), "$market.didShrineIntroPostSDR must be set");

        // Second post-SDR revisit hits lppVolturnShrineRazedLeaveAgain and skips RazedTea
        s.local.unset("$justVisitedShrine");
        s.populateOptions();
        s.click("lpp_volturnVisitStart", "lppVolturnVisit");
        s.click("lpp_volturnVisitStart2", "PostSDRvolturnShrineRevisitSDhec");
        s.click("lpp_volturnShrineRevisit1", "lppVolturnShrineRevisitRazed");
        s.click("shrineRazedDoLeave", "lppVolturnShrineRazedLeaveAgain", "lppVolturnRazedDoLeave");
    }


    private static void checkPublishers(String scenario, boolean inProgress, boolean completed, String field, Object value, String expected) {
        Scene s = new Scene("gate_" + scenario);
        if (inProgress) s.global.set("$lpp_inProgress", true, 0f);
        if (completed) s.global.set("$lpp_missionCompleted", true, 0f);
        if (field != null) {
            String[] bits = field.split(":", 2);
            s.mem.get(bits[0]).set(bits[1], value, 0f);
        }
        s.matchedRules.clear(); s.paras.clear(); s.publishedOptionSpecs.clear(); s.dialog.getOptionPanel().clearOptions();
        FireAll.fire("testPopulate", s.dialog, s.mem, POPULATE);
        var actual = s.matchedRules.stream().map(RuleAPI::getId).filter(x -> x.equals("lppVolturnShrineOption") || x.equals("lppVolturnShrineOptionAgain")).toList();
        eq(actual, expected == null ? List.of() : List.of(expected), "publisher " + scenario);
        var id = "lpp_volturnVisitStart";
        if (expected == null) check(!s.optionCaptions.containsKey(id), "unexpected shrine option " + scenario);
        else {
            eq(s.optionOrders.get(id), 21f, "priority " + scenario);
            var label = mode.equals("candidate") ? "乘坐穿梭机前去拜访卢德圣地" : "Take a shuttle to visit the Luddic shrine";
            eq(s.optionCaptions.get(id), label, "label " + scenario);
            TRACE.add("verifiedPublisher:" + scenario + ":" + expected + ":" + id + ":21:" + label);
        }
    }
    private static void runPublisherGates() {
        checkPublishers("first", true, false, null, null, "lppVolturnShrineOption");
        checkPublishers("again", false, true, null, null, "lppVolturnShrineOptionAgain");
        checkPublishers("noMission", false, false, null, null, null);
        checkPublishers("visitedFirst", true, false, "local:$justVisitedShrine", true, null);
        checkPublishers("visitedAgain", false, true, "local:$justVisitedShrine", true, null);
        checkPublishers("wrongMarket", true, false, "market:$id", "jangala", null);
        checkPublishers("noShrine", false, true, "market:$tag:luddic_shrine", false, null);
        checkPublishers("wrongMenu", true, false, "local:$menuState", "other", null);
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 6, "usage: <mode> <root> <manifest.tsv> <traceOut> <obfJar> <apiJar>");
        mode = args[0];
        check(Set.of("stock", "baseline", "candidate").contains(mode), "invalid mode: " + mode);
        for (var c : List.of(Rules.class, FireAll.class, FireBest.class, LuddicPilgrimsPath.class, ShrineCMD.class, SetEnabled.class, SetTooltip.class)) {
            var onDisk = Path.of(c.getProtectionDomain().getCodeSource().getLocation().toURI());
            check(Files.isSameFile(onDisk, Path.of(c == Rules.class ? args[4] : args[5])), "Jar provenance mismatch: " + c);
        }
        Path root = Path.of(args[1]);
        Path manifestPath = Path.of(args[2]);
        Path traceOut = Path.of(args[3]);

        VerifyAddTextSmall.bootParser();
        var sprite = VerifyAddTextSmall.proxy(SpriteAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getWidth" -> 480f;
            case "getHeight" -> 300f;
            default -> throw new AssertionError("unmodeled sprite: " + m);
        });
        Global.setSettings(VerifyAddTextSmall.proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "isDevMode", "getBoolean" -> false;
            case "getFloat", "getBonusXP" -> 1f;
            case "getInt" -> 1;
            case "getColor" -> Color.WHITE;
            case "getSprite" -> sprite;
            default -> throw new AssertionError("unmodeled settings: " + m);
        }));
        Global.setFactory(VerifyAddTextSmall.proxy(FactoryAPI.class, (p, m, a) -> {
            check(m.getName().equals("createCargo"), m.toString());
            return null;
        }));
        var field = SharedUnlockData.class.getDeclaredField("instance");
        field.setAccessible(true);
        field.set(null, new SharedUnlockData() {
            @Override public boolean reportPlayerAwareOfIllustration(String id, boolean save) {
                TRACE.add("codex:" + id + ":" + save);
                return false;
            }
            @Override public void saveIfNeeded() {}
        });

        C.Object().Õ00000(root.toString());
        Rules.class.getMethod("o00000", String.class, Class.forName("com.fs.starfarer.loading.ResourceLoaderState"))
                .invoke(null, "data/campaign/rules.csv", null);
        var sig = new Class<?>[] {String.class, String.class, InteractionDialogAPI.class, Map.class};
        bestMethod = Rules.class.getMethod("o00000", sig);
        allMethod = Rules.class.getMethod("Ò00000", sig);

        runPublisherGates();
        runFirstVisitBranch("lpp_volturnShrineFirstVisit3a", "lppVolturnShrineFirstVisit3a");
        runFirstVisitBranch("lpp_volturnShrineFirstVisit3b", "lppVolturnShrineFirstVisit3b");
        runFirstVisitBranch("lpp_volturnShrineFirstVisit3c", "lppVolturnShrineFirstVisit3c");
        runFirstVisitBranch("lpp_volturnShrineFirstVisit3d", "lppVolturnShrineFirstVisit3d");
        runRevisitCommissionDiktat();
        runRevisitPreStandoffCandle();
        runRevisitPostStandoffRazed();

        List<String> lines = Files.readAllLines(manifestPath, StandardCharsets.UTF_8);
        for (int i = 1; i < lines.size(); i++) {
            String[] cols = lines.get(i).split("\t", -1);
            String dk = cols[1] + "$" + cols[2];
            check(DISPLAYS.containsKey(dk), "target display key not exercised in native dispatch: " + dk);
        }

        Files.writeString(traceOut, new JSONArray(TRACE).toString(2) + "\n", StandardCharsets.UTF_8);
        Files.writeString(Path.of(traceOut.toString() + ".displays.json"),
                new JSONObject(DISPLAYS).toString(2) + "\n", StandardCharsets.UTF_8);
        System.out.println("PASS VerifyLppVolturnShrineRc9 [" + mode + "]: "
                + TRACE.size() + " control events; " + DISPLAYS.size() + " captured display entries");
    }
}
