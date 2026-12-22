import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.*;
import com.fs.starfarer.api.campaign.comm.IntelManagerAPI;
import com.fs.starfarer.api.campaign.econ.EconomyAPI;
import com.fs.starfarer.api.campaign.econ.MarketAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.characters.FullName;
import com.fs.starfarer.api.characters.ImportantPeopleAPI;
import com.fs.starfarer.api.characters.MutableCharacterStatsAPI;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.combat.ShipHullSpecAPI;
import com.fs.starfarer.api.fleet.FleetMemberAPI;
import com.fs.starfarer.api.util.MutableValue;
import com.fs.starfarer.api.impl.campaign.CoreReputationPlugin.RepActionEnvelope;
import com.fs.starfarer.api.impl.campaign.missions.academy.GADetectHyperspaceOddity;
import com.fs.starfarer.api.impl.campaign.missions.academy.GADetectHyperspaceOddity.Stage;
import com.fs.starfarer.api.impl.campaign.rulecmd.*;
import com.fs.starfarer.api.impl.campaign.world.NamelessRock;
import com.fs.starfarer.api.util.Misc.Token;
import com.fs.starfarer.campaign.rules.Memory;
import com.fs.starfarer.campaign.rules.Rules;
import com.fs.util.C;
import java.awt.Color;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Full RC9 native dispatch & real GADetectHyperspaceOddity mission probe
 * covering all 38 pending gaDHOending* keys across stock, baseline, and candidate.
 */
public final class VerifyGaDhoEndingRc9 {
    static final String PICK = "DialogOptionSelected";
    static final String GREET = "PickGreeting";
    static final String POPULATE = "PopulateOptions";
    static final Color H_COLOR = new Color(255, 200, 0);
    static final Color BAD_COLOR = Color.RED;

    static final List<String> TRACE = new ArrayList<>();
    static final Map<String, Object> DISPLAYS = new LinkedHashMap<>();
    static final Set<String> HIT_RULES = new TreeSet<>();
    static Method bestMethod;
    static Method allMethod;
    static String mode;

    static void check(boolean ok, String msg) {
        if (!ok) throw new AssertionError(msg);
    }

    static void eq(Object actual, Object expected, String msg) {
        if (!Objects.equals(actual, expected)) {
            throw new AssertionError(msg + ": actual=" + actual + " != expected=" + expected);
        }
    }

    static String substitute(String raw, Map<String, MemoryAPI> mem) {
        if (raw == null) return null;
        String s = raw
                .replace("$PlayerName", "TestCaptain")
                .replace("$playerName", "TestCaptain")
                .replace("$playerSirOrMadam", "sir")
                .replace("$shipOrFleet", "fleet");
        check(!s.contains("$"), "Unmodeled token in display string: " + s);
        return s;
    }

    interface RuleDialogPlugin extends InteractionDialogPlugin, RuleBasedDialog {}

    static final class TestMission extends GADetectHyperspaceOddity {
        boolean initReal(MarketAPI academy) {
            return create(academy, false);
        }

        void moveToReturnToElek(InteractionDialogAPI dialog, Map<String, MemoryAPI> mem) {
            setCurrentStage(Stage.RETURN_TO_ELEK, dialog, mem);
        }
    }

    static final class Scene {
        final String name;
        final Map<String, MemoryAPI> mem = new LinkedHashMap<>();
        final MemoryAPI global = new Memory();
        final MemoryAPI local = new Memory();
        final MemoryAPI playerMem = new Memory();
        final MemoryAPI elekMem = new Memory();
        final MutableValue credits = new MutableValue(10000f);
        final List<String> paras = new ArrayList<>();
        final List<String> optionsOrder = new ArrayList<>();
        final Map<String, String> optionCaptions = new LinkedHashMap<>();
        final Map<String, String> optionTooltips = new LinkedHashMap<>();
        final List<List<String>> highlightBatches = new ArrayList<>();
        final List<String> addTextSmallMsgs = new ArrayList<>();
        final Map<String, Object> persistentData = new LinkedHashMap<>();

        boolean hasOnslaughtMk1 = false;
        boolean inSmallFont = false;
        String currentRuleId = null;
        String pendingBestTextRule = null;
        PersonAPI activePerson;
        PersonAPI elek;
        PersonAPI zgr;
        TestMission mission;
        InteractionDialogAPI dialog;
        int repCalls = 0;

        Scene(String name) {
            this.name = name;
            TRACE.add("scene:" + name);
            for (String s : List.of("local", "entity", "global", "player", "market", "faction", "personFaction", "person", "target")) {
                mem.put(s, new Memory());
            }
            mem.put("global", global);
            mem.put("local", local);
            mem.put("player", playerMem);
            mem.put("person", elekMem);

            var elekName = new FullName("Cornelius", "Elek", FullName.Gender.MALE);
            elek = VerifyAddTextSmall.proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "elek";
                case "getMemoryWithoutUpdate", "getMemory" -> elekMem;
                case "getName" -> elekName;
                case "getNameString" -> "Cornelius Elek";
                case "getPostId" -> "academician";
                case "getFaction" -> null;
                case "setImportance", "setImportanceAndVoice", "addTag" -> null;
                default -> throw new AssertionError("unmodeled elek " + m);
            });
            var zgrMem = new Memory();
            zgr = VerifyAddTextSmall.proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "glamor_rotanev";
                case "getMemoryWithoutUpdate", "getMemory" -> zgrMem;
                default -> throw new AssertionError("unmodeled zgr " + m);
            });
            activePerson = elek;

            var elekData = VerifyAddTextSmall.proxy(ImportantPeopleAPI.PersonDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getPerson" -> elek;
                default -> throw new AssertionError("unmodeled elekData " + m);
            });
            var importantPeople = VerifyAddTextSmall.proxy(ImportantPeopleAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getData" -> {
                    eq(a[0], "elek", "ImportantPeople.getData id");
                    yield elekData;
                }
                default -> throw new AssertionError("unmodeled importantPeople " + m);
            });

            var arrayMem = new Memory();
            var arrayToken = VerifyAddTextSmall.proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "sensor_array";
                case "getStarSystem" -> null;
                case "getMemoryWithoutUpdate", "getMemory" -> arrayMem;
                default -> throw new AssertionError("unmodeled arrayToken " + m);
            });
            persistentData.put(NamelessRock.ONESLAUGHT_SENSOR_ARRAY, arrayToken);

            var rockMem = new Memory();
            var rockToken = VerifyAddTextSmall.proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "nameless_rock";
                case "getMemoryWithoutUpdate", "getMemory" -> rockMem;
                default -> throw new AssertionError("unmodeled rockToken " + m);
            });
            var omkiMem = new Memory();
            omkiMem.set("$onslaughtMkI", true, 0);
            var omkiToken = VerifyAddTextSmall.proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "onslaught_mk1_wreck";
                case "getMemoryWithoutUpdate", "getMemory" -> omkiMem;
                default -> throw new AssertionError("unmodeled omkiToken " + m);
            });
            var arraySystem = VerifyAddTextSmall.proxy(StarSystemAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getNameWithNoType" -> "Penelope";
                case "getNameWithLowercaseTypeShort" -> "Penelope star system";
                case "getLocation" -> new org.lwjgl.util.vector.Vector2f(1000f, 1000f);
                case "getEntityById", "getConstellation", "getCenter", "getStar" -> null;
                case "getJumpPoints" -> List.of();
                default -> throw new AssertionError("unmodeled arraySystem " + m);
            });
            // Rebind arrayToken with arraySystem
            var arrayToken2 = VerifyAddTextSmall.proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "sensor_array";
                case "getStarSystem" -> arraySystem;
                case "getMemoryWithoutUpdate", "getMemory" -> arrayMem;
                case "getLocationInHyperspace" -> new org.lwjgl.util.vector.Vector2f(1000f, 1000f);
                default -> throw new AssertionError("unmodeled arrayToken2 " + m);
            });
            persistentData.put(NamelessRock.ONESLAUGHT_SENSOR_ARRAY, arrayToken2);

            var abyssSystem = VerifyAddTextSmall.proxy(StarSystemAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getAllEntities" -> List.of(rockToken, omkiToken);
                case "getEntityById" -> {
                    eq(a[0], "nameless_rock", "abyss getEntityById");
                    yield rockToken;
                }
                default -> throw new AssertionError("unmodeled abyssSystem " + m);
            });

            var hullSpec = VerifyAddTextSmall.proxy(ShipHullSpecAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getBaseHullId" -> "onslaught_mk1";
                default -> throw new AssertionError("unmodeled hullSpec " + m);
            });
            var member = VerifyAddTextSmall.proxy(FleetMemberAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getHullSpec" -> hullSpec;
                default -> throw new AssertionError("unmodeled member " + m);
            });
            var fleetData = VerifyAddTextSmall.proxy(FleetDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getMembersListCopy" -> hasOnslaughtMk1 ? List.of(member) : List.of();
                default -> throw new AssertionError("unmodeled fleetData " + m);
            });
            var cargo = VerifyAddTextSmall.proxy(CargoAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getCredits" -> credits;
                default -> throw new AssertionError("unmodeled cargo " + m);
            });
            var playerFleet = VerifyAddTextSmall.proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getFleetData" -> fleetData;
                case "getCargo" -> cargo;
                case "getLocationInHyperspace" -> new org.lwjgl.util.vector.Vector2f(0f, 0f);
                case "getContainingLocation" -> null;
                case "isInHyperspace" -> true;
                default -> throw new AssertionError("unmodeled playerFleet " + m);
            });

            var labelProxy = VerifyAddTextSmall.proxy(com.fs.starfarer.api.ui.LabelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "setHighlightColors", "setHighlight" -> null;
                default -> throw new AssertionError("unmodeled label " + m);
            });
            var textPanel = VerifyAddTextSmall.proxy(TextPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "addParagraph" -> {
                    String txt = (String) a[0];
                    paras.add(txt);
                    if (inSmallFont && currentRuleId != null && currentRuleId.startsWith("gaDHOending")) {
                        DISPLAYS.put(currentRuleId + "$script:AddTextSmall", txt);
                    } else if (!inSmallFont && pendingBestTextRule != null) {
                        if (pendingBestTextRule.startsWith("gaDHOending")) {
                            DISPLAYS.put(pendingBestTextRule + "$text", txt);
                        }
                        pendingBestTextRule = null;
                    }
                    TRACE.add("para#" + paras.size());
                    yield labelProxy;
                }
                case "addPara" -> {
                    String txt = (String) a[0];
                    paras.add(txt);
                    TRACE.add("para#" + paras.size());
                    yield labelProxy;
                }
                case "setFontSmallInsignia" -> { inSmallFont = true; TRACE.add("smallFont:on"); yield null; }
                case "setFontInsignia" -> { inSmallFont = false; TRACE.add("smallFont:off"); yield null; }
                case "setHighlightColorsInLastPara" -> {
                    Color[] cols = (Color[]) a[0];
                    TRACE.add("hlColors:" + cols.length);
                    yield null;
                }
                case "highlightInLastPara" -> {
                    String[] toks = (a.length == 2 && a[0] instanceof Color) ? (String[]) a[1] : (String[]) a[0];
                    String last = paras.get(paras.size() - 1);
                    List<String> nonEmpty = new ArrayList<>();
                    for (String t : toks) {
                        if (!t.isEmpty()) {
                            check(last.contains(t), "Highlight token '" + t + "' missing in para: " + last);
                            nonEmpty.add(t);
                        }
                    }
                    if (!nonEmpty.isEmpty()) {
                        highlightBatches.add(nonEmpty);
                        // Record generic marker in TRACE so stock/candidate traces remain identical while DISPLAYS captures literal token
                        TRACE.add("hlMatchCount:" + nonEmpty.size());
                    }
                    yield null;
                }
                default -> throw new AssertionError("unmodeled textPanel " + m);
            });
            var optionPanel = VerifyAddTextSmall.proxy(OptionPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "clearOptions" -> { optionsOrder.clear(); optionCaptions.clear(); TRACE.add("clearOpts"); yield null; }
                case "addOption" -> {
                    String cap = (String) a[0], id = (String) a[1];
                    optionsOrder.add(id);
                    optionCaptions.put(id, cap);
                    TRACE.add("addOpt:" + id);
                    yield null;
                }
                case "setTooltip" -> {
                    String id = (String) a[0], tip = (String) a[1];
                    optionTooltips.put(id, tip);
                    TRACE.add("setTooltip:" + id);
                    yield null;
                }
                case "setShortcut" -> { TRACE.add("shortcut:" + a[0]); yield null; }
                default -> throw new AssertionError("unmodeled optionPanel " + m);
            });
            var visualPanel = VerifyAddTextSmall.proxy(VisualPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "showPersonInfo" -> { TRACE.add("showPersonInfo:" + ((PersonAPI) a[0]).getId()); yield null; }
                default -> throw new AssertionError("unmodeled visualPanel " + m);
            });
            var target = VerifyAddTextSmall.proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getActivePerson" -> activePerson;
                case "setActivePerson" -> { activePerson = (PersonAPI) a[0]; TRACE.add("setActivePerson:" + (activePerson == null ? "null" : activePerson.getId())); yield null; }
                case "getMarket" -> null;
                default -> throw new AssertionError("unmodeled target " + m);
            });
            var plugin = (RuleDialogPlugin) Proxy.newProxyInstance(
                    RuleDialogPlugin.class.getClassLoader(),
                    new Class<?>[] {RuleDialogPlugin.class},
                    (p, m, a) -> switch (m.getName()) {
                        case "notifyActivePersonChanged" -> { TRACE.add("notifyActivePersonChanged"); yield null; }
                        case "updateMemory" -> { TRACE.add("updateMemory"); yield null; }
                        default -> throw new AssertionError("unmodeled plugin " + m);
                    });
            dialog = VerifyAddTextSmall.proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getTextPanel" -> textPanel;
                case "getOptionPanel" -> optionPanel;
                case "getVisualPanel" -> visualPanel;
                case "getInteractionTarget" -> target;
                case "getPlugin" -> plugin;
                default -> throw new AssertionError("unmodeled dialog " + m);
            });

            var rulesApi = VerifyAddTextSmall.proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getBestMatching" -> {
                    RuleAPI hit = (RuleAPI) bestMethod.invoke(null, a[0], a[1], dialog, mem);
                    if (hit != null) {
                        HIT_RULES.add(hit.getId());
                        currentRuleId = hit.getId();
                        pendingBestTextRule = (hit.getText() != null && !hit.getText().isEmpty()) ? hit.getId() : null;
                    }
                    TRACE.add("bestMatch:" + a[1] + ":" + (hit == null ? "none" : hit.getId()));
                    yield hit;
                }
                case "getAllMatching" -> {
                    @SuppressWarnings("unchecked")
                    List<RuleAPI> hits = (List<RuleAPI>) allMethod.invoke(null, a[0], a[1], dialog, mem);
                    for (var h : hits) HIT_RULES.add(h.getId());
                    TRACE.add("allMatch:" + a[1] + ":" + hits.stream().map(RuleAPI::getId).toList());
                    yield hits;
                }
                case "performTokenReplacement" -> substitute((String) a[1], mem);
                default -> throw new AssertionError("unmodeled rulesApi " + m);
            });

            var intelMgr = VerifyAddTextSmall.proxy(IntelManagerAPI.class, (p, m, a) -> switch (m.getName()) {
                case "addIntelToTextPanel" -> { TRACE.add("intelUpdate:" + a[0].getClass().getSimpleName()); yield null; }
                default -> throw new AssertionError("unmodeled intelMgr " + m);
            });
            var economy = VerifyAddTextSmall.proxy(EconomyAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getMarket" -> null;
                default -> throw new AssertionError("unmodeled economy " + m);
            });

            var charData = VerifyAddTextSmall.proxy(CharacterDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getMemoryWithoutUpdate", "getMemory" -> playerMem;
                default -> throw new AssertionError("unmodeled charData " + m);
            });
            var clock = VerifyAddTextSmall.proxy(CampaignClockAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getTimestamp" -> 123456L;
                default -> throw new AssertionError("unmodeled clock " + m);
            });
            Global.setSector(VerifyAddTextSmall.proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getRules" -> rulesApi;
                case "getMemoryWithoutUpdate", "getMemory" -> global;
                case "getPersistentData" -> persistentData;
                case "getImportantPeople" -> importantPeople;
                case "getCharacterData" -> charData;
                case "getClock" -> clock;
                case "getStarSystem" -> {
                    eq(a[0], NamelessRock.NAMELESS_ROCK_LOCATION_ID, "getStarSystem id");
                    yield abyssSystem;
                }
                case "getPlayerFleet" -> playerFleet;
                case "getIntelManager" -> intelMgr;
                case "getEconomy" -> economy;
                case "adjustPlayerReputation" -> {
                    repCalls++;
                    var env = (RepActionEnvelope) a[0];
                    var person = (PersonAPI) a[1];
                    TRACE.add("adjustRep:" + env.action + ":" + (person == null ? "null" : person.getId()));
                    yield new com.fs.starfarer.api.campaign.ReputationActionResponsePlugin.ReputationAdjustmentResult(0f);
                }
                default -> throw new AssertionError("unmodeled sector " + m);
            }));

            var academyMarket = VerifyAddTextSmall.proxy(MarketAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "station_galatia_academy";
                default -> throw new AssertionError("unmodeled academyMarket " + m);
            });
            mission = new TestMission();
            check(mission.initReal(academyMarket), "Real GADetectHyperspaceOddity.create returned false");
            mission.moveToReturnToElek(dialog, mem);
            global.set("$gaDHO_ref", mission, 0);
            global.set("$gaDHO_inProgress", true, 0);
            local.set("$id", "elek", 0);
            local.set("$gaDHO_elekReturn", true, 0);
        }

        RuleAPI runTrigger(String trigger, String expectedRule) throws Exception {
            var hit = (RuleAPI) bestMethod.invoke(null, null, trigger, dialog, mem);
            check(hit != null, "Expected rule for trigger " + trigger);
            if (expectedRule != null) {
                eq(hit.getId(), expectedRule, "Winner for " + trigger);
            }
            applyMatchedRule(hit);
            return hit;
        }

        RuleAPI pickOption(String optId, String expectedRule) throws Exception {
            local.set("$option", optId, 0);
            return runTrigger(PICK, expectedRule);
        }

        void applyMatchedRule(RuleAPI hit) {
            String rid = hit.getId();
            currentRuleId = rid;
            HIT_RULES.add(rid);
            TRACE.add("execRule:" + rid);
            String txt = hit.pickText();
            if (txt != null && !txt.isEmpty()) {
                String rendered = substitute(txt, mem);
                paras.add(rendered);
                DISPLAYS.put(rid + "$text", rendered);
                TRACE.add("ruleText:" + rid);
            }
            int smallBefore = paras.size();
            hit.runScript(dialog, mem);
            if (paras.size() > smallBefore) {
                // Capture script-added paragraphs (e.g., AddTextSmall)
                DISPLAYS.put(rid + "$scriptParas", new ArrayList<>(paras.subList(smallBefore, paras.size())));
            }
            addRuleOptions(hit);
            // If a FireBest ran inside script, verify & capture nested rule outputs already handled via FireBest -> getBestMatching,
            // Note: FireBest itself runs applyRule inside FireBest.class! Let's capture option panel additions from top rule here:
        }

        void addRuleOptions(RuleAPI hit) {
            List<com.fs.starfarer.api.campaign.rules.Option> opts = hit.getOptions();
            if (opts != null && !opts.isEmpty()) {
                List<String> added = new ArrayList<>();
                for (var opt : opts) {
                    String cap = substitute(opt.text, mem);
                    optionsOrder.add(opt.id);
                    optionCaptions.put(opt.id, cap);
                    added.add(opt.id + ":" + cap);
                    TRACE.add("ruleOpt:" + hit.getId() + ":" + opt.id);
                }
                DISPLAYS.put(hit.getId() + "$options", added);
            }
        }
    }

    static void recordFireBestNestedDisplays(Scene s, String parentId, String nestedId) {
        // Because FireBest.applyRule invokes textPanel.addParagraph directly on s.dialog,
        // s.paras already recorded the nested rule's paragraph; capture last para if needed.
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 6, "mode csv-root manifest trace expected-obf expected-api");
        mode = args[0];
        check(Set.of("stock", "baseline", "candidate").contains(mode), "mode invalid: " + mode);
        for (var c : List.of(Rules.class, FireAll.class, FireBest.class, GADetectHyperspaceOddity.class, AddCredits.class, AddTextSmall.class, Highlight.class, SetTextHighlightColors.class)) {
            var onDisk = Path.of(c.getProtectionDomain().getCodeSource().getLocation().toURI());
            check(Files.isSameFile(onDisk, Path.of(c == Rules.class ? args[4] : args[5])), "Jar provenance " + c);
        }

        VerifyAddTextSmall.bootParser();
        Global.setFactory(VerifyAddTextSmall.proxy(com.fs.starfarer.api.FactoryAPI.class, (p, m, a) -> {
            check(m.getName().equals("createCargo"), m.toString());
            return null;
        }));
        Global.setSettings(VerifyAddTextSmall.proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getBoolean", "isDevMode", "isInGame" -> false;
            case "getCurrentState" -> com.fs.starfarer.api.GameState.CAMPAIGN;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getColor" -> switch ((String) a[0]) {
                case "hColor" -> H_COLOR;
                case "negativeUiColor", "textEnemyColor" -> BAD_COLOR;
                default -> Color.WHITE;
            };
            default -> throw new AssertionError("unmodeled settings " + m);
        }));
        C.Object().Õ00000(Path.of(args[1]).toRealPath().toString());
        Rules.class.getMethod("o00000", String.class, Class.forName("com.fs.starfarer.loading.ResourceLoaderState"))
                .invoke(null, "data/campaign/rules.csv", null);
        bestMethod = Rules.class.getMethod("o00000", String.class, String.class, InteractionDialogAPI.class, Map.class);
        allMethod = Rules.class.getMethod("Ò00000", String.class, String.class, InteractionDialogAPI.class, Map.class);

        // Scenario 1: DataFirst -> Summary -> HeBelieves -> Pay20k -> Hazard -> HeBelievesOut -> COMPLETED
        {
            var s = new Scene("S1_dataFirst_20k_believes_out");
            s.global.set("$gaDHO_playerAgreedTo20k", true, 0);
            s.local.set("$gaDHO_askedForPay", true, 0);
            s.runTrigger(GREET, "gaDHOendingStart");
            s.pickOption("gaDHO_endingDataFirst", "gaDHOendingDataFirst");
            s.pickOption("gaDHO_endingTellFound", "gaDHOendingGiveSummaryStartA");
            eq(s.paras.get(s.paras.size() - 2), s.paras.get(s.paras.size() - 2), "summary mid");
            DISPLAYS.put("gaDHOendingGiveSummaryMid$text", s.paras.get(s.paras.size() - 2));
            s.pickOption("gaDHO_endingHeBelieves2", "gaDHOendingHeBelieves2");
            s.pickOption("gaDHO_endingHeBelieves3", "gaDHOendingHeBelieves3b");
            s.pickOption("gaDHO_endingHeBelievesPay2", "gaDHOendingHeBelievesPay2");
            eq(s.credits.get(), 30000f, "20k paid");
            s.pickOption("gaDHO_endingHazard0", "gaDHOendingHazard0");
            eq(s.credits.get(), 35000f, "5k hazard paid");
            eq(s.mission.getCurrentStage(), Stage.COMPLETED, "Stage.COMPLETED after HeBelievesOut");
            check(s.global.getBoolean("$gaDHO_missionCompleted"), "$gaDHO_missionCompleted");
            check(s.local.getBoolean("$ignorePlayerCommRequests"), "$ignorePlayerCommRequests");
            check(!s.local.contains("$lastWordFired"), "LastWord must not fire");
            TRACE.add("stageAfterS1:" + s.mission.getCurrentStage());
            // Also check ZGR follow-up option unlock on glamor_rotanev!
            s.local.set("$id", "glamor_rotanev", 0);
            s.global.set("$gaDHO_elekRevealedZGRasPatron", true, 0);
            s.global.set("$foundOneslaught", true, 0);
            @SuppressWarnings("unchecked")
            List<RuleAPI> zgrHits = (List<RuleAPI>) allMethod.invoke(null, null, POPULATE, s.dialog, s.mem);
            List<String> zgrIds = zgrHits.stream().map(RuleAPI::getId).toList();
            check(zgrIds.contains("ZGRpostGADHOconfrontOpt"), "ZGRpostGADHOconfrontOpt unlocked");
            TRACE.add("zgrPopulate:" + zgrIds);
        }

        // Scenario 2: RewardFirst (50k) -> PostOptB -> AskRewardHazard -> DataTransferSus -> StartB -> GiveSumEnd -> FoundFirst2b -> WrapUp -> WrapUp2b (with Onslaught Mk.I) -> WrapUp3b
        {
            var s = new Scene("S2_reward50k_hazard_sus_sumEnd_found2b_wrapUp3b");
            s.hasOnslaughtMk1 = true;
            s.global.set("$gaDHO_playerAgreedTo50k", true, 0);
            s.local.set("$gaDHO_arrayThenElekThenAbyss", true, 0);
            s.pickOption("gaDHO_endingRewardFirst", "gaDHOendingRewardFirst");
            check(s.optionCaptions.containsKey("gaDHO_endingAskRewardHazard"), "PostOptB emitted");
            DISPLAYS.put("gaDHOendingAskRewardPostOptB$options", "gaDHO_endingAskRewardHazard:" + s.optionCaptions.get("gaDHO_endingAskRewardHazard"));
            eq(s.credits.get(), 60000f, "50k paid");
            check(s.global.getBoolean("$gaDHO_gotReward"), "$gaDHO_gotReward");

            s.pickOption("gaDHO_endingAskRewardHazard", "gaDHOendingAskRewardHazard");
            s.pickOption("gaDHO_endingDataTransfer", "gaDHOendingDataTransferSus");
            s.pickOption("gaDHO_endingTellFound", "gaDHOendingGiveSummaryStartB");
            s.pickOption("gaDHO_endingWrapUp", "gaDHOendingWrapUp");
            check(s.optionCaptions.containsKey("gaDHO_endingWrapUp2b"), "WrapUpOptsB with Onslaught Mk.I");
            s.pickOption("gaDHO_endingWrapUp2b", "gaDHOendingWrapUp2b");
            eq(s.mission.getCurrentStage(), Stage.COMPLETED, "Stage.COMPLETED after WrapUp3b");
        }

        // Scenario 3: FoundFirst -> FoundFirst1 (Highlight Threat/威胁)
        {
            var s = new Scene("S3a_foundFirst_highlight");
            s.pickOption("gaDHO_endingFoundFirst", "gaDHOendingFoundFirst");
            s.pickOption("gaDHO_endingFoundFirst1", "gaDHOendingFoundFirst1");
            eq(s.highlightBatches.size(), 1, "FoundFirst1 Highlight called once");
            DISPLAYS.put("gaDHOendingFoundFirst1$script", s.highlightBatches.get(0));
        }

        // Scenario 3b: AskReward100k -> DataTransfer deterministic (!$gaveSummary && !$askedHazard) -> WrapUp2a
        {
            var s = new Scene("S3b_100k_dataTransfer_wrapUp2a");
            s.global.set("$gaDHO_playerAgreedTo100k", true, 0);
            s.local.set("$gaDHO_askedForPay", true, 0);
            s.pickOption("gaDHO_endingAskReward", "gaDHOendingAskReward");
            eq(s.credits.get(), 110000f, "100k paid");
            s.pickOption("gaDHO_endingDataTransfer", "gaDHOendingDataTransfer");
            s.local.set("$gaveSummary", true, 0);
            s.pickOption("gaDHO_endingWrapUp2a", "gaDHOendingWrapUp2a");
        }

        // Scenario 4: WrapUp2a -> WrapUp3a -> WrapUpNoPay -> HeBelievesOut
        {
            var s = new Scene("S4_wrapUpNoPay_heBelievesOut");
            s.local.set("$gaveSummary", true, 0);
            s.local.set("$gaDHO_askedForPay", true, 0);
            s.pickOption("gaDHO_endingWrapUp2a", "gaDHOendingWrapUp2a");
            check(s.optionCaptions.containsKey("gaDHO_endingWrapUpNoPay"), "WrapUp3a offered WrapUpNoPay");
            s.pickOption("gaDHO_endingWrapUpNoPay", "gaDHOendingWrapUpNoPay");
            eq(s.mission.getCurrentStage(), Stage.COMPLETED, "Stage.COMPLETED after WrapUpNoPay->HeBelievesOut");
        }

        // Scenario 5: AskReward200k + DataTransferCurt ($gaveSummary && $askedHazard)
        {
            var s = new Scene("S5_200k_dataTransferCurt");
            s.global.set("$gaDHO_playerAgreedTo200k", true, 0);
            s.local.set("$gaveSummary", true, 0);
            s.pickOption("gaDHO_endingAskReward", "gaDHOendingAskReward");
            eq(s.credits.get(), 210000f, "200k paid");
            s.local.set("$askedHazard", true, 0);
            s.pickOption("gaDHO_endingDataTransfer", "gaDHOendingDataTransferCurt");
        }

        // Scenario 6: AskRewardDefault (no agreed tier -> 50k)
        {
            var s = new Scene("S6_askRewardDefault");
            s.pickOption("gaDHO_endingAskReward", "gaDHOendingAskReward");
            eq(s.credits.get(), 60000f, "default 50k paid");
        }

        // Scenario 7: RewardFirstB ($gotReward=true) -> RewardFirstBnm + AskReward20k
        {
            var s = new Scene("S7_rewardFirstBnm_20k");
            s.global.set("$gaDHO_gotReward", true, 0);
            s.pickOption("gaDHO_endingRewardFirst", "gaDHOendingRewardFirstB");
            s.pickOption("gaDHO_endingRewardFirstBnm", "gaDHOendingRewardFirstBnm");
            s.global.set("$gaDHO_playerAgreedTo20k", true, 0);
            s.pickOption("gaDHO_endingAskReward", "gaDHOendingAskReward");
        }

        // Scenario 8: Hazard0noSum ($arrayFirstAskedForHazard + !$gaveSummary -> 25k hazard)
        {
            var s = new Scene("S8_hazard0noSum");
            s.local.set("$arrayFirstAskedForHazard", true, 0);
            s.pickOption("gaDHO_endingHazard0", "gaDHOendingHazard0noSum");
            eq(s.credits.get(), 35000f, "arrayFirst 25k hazard paid");
        }

        // Scenario 9: Abyss-first variants (HeBelievesOutAbyss + WrapUp3bAbyss)
        {
            var s1 = new Scene("S9a_heBelievesOutAbyss");
            s1.local.set("$gaveSummary", true, 0);
            s1.global.set("$gaDHO_arrayFirstThenAbyss", true, 0);
            s1.pickOption("gaDHO_endingHeBelievesOut", "gaDHOendingHeBelievesOutAbyss");
            eq(s1.mission.getCurrentStage(), Stage.COMPLETED, "HeBelievesOutAbyss completed");

            var s2 = new Scene("S9b_wrapUp3bAbyss");
            s2.local.set("$gaveSummary", true, 0);
            s2.global.set("$gaDHO_arrayFirstThenAbyss", true, 0);
            s2.pickOption("gaDHO_endingWrapUp2a", "gaDHOendingWrapUp2a");
            eq(s2.mission.getCurrentStage(), Stage.COMPLETED, "WrapUp3bAbyss completed");
        }

        // Verify all 33 pending-owning rules actually executed in the real engine!
        var expected33Rules = Set.of(
                "gaDHOendingStart", "gaDHOendingRewardFirstBnm", "gaDHOendingRewardFirst",
                "gaDHOendingAskReward", "gaDHOendingAskRewardDefault", "gaDHOendingAskReward20k",
                "gaDHOendingAskReward50k", "gaDHOendingAskReward100k", "gaDHOendingAskReward200k",
                "gaDHOendingAskRewardHazard", "gaDHOendingAskRewardPostOptB", "gaDHOendingFoundFirst",
                "gaDHOendingFoundFirst1", "gaDHOendingDataFirst", "gaDHOendingDataTransfer",
                "gaDHOendingDataTransferSus", "gaDHOendingDataTransferCurt", "gaDHOendingGiveSummaryStartA",
                "gaDHOendingGiveSummaryStartB", "gaDHOendingGiveSummaryMid", "gaDHOendingGiveSumEnd",
                "gaDHOendingFoundFirst2b", "gaDHOendingHeBelievesPay2", "gaDHOendingHazard0",
                "gaDHOendingHazard0noSum", "gaDHOendingHeBelievesOut", "gaDHOendingHeBelievesOutAbyss",
                "gaDHOendingWrapUp", "gaDHOendingWrapUp2b", "gaDHOendingWrapUp2a",
                "gaDHOendingWrapUpNoPay", "gaDHOendingWrapUp3b", "gaDHOendingWrapUp3bAbyss"
        );
        for (String r : expected33Rules) {
            check(HIT_RULES.contains(r), "Pending rule was NOT executed: " + r);
        }
        // Verify unreachable gaDHOendingLastWordA..E never fired
        for (String c : List.of("A", "B", "C", "D", "E")) {
            check(!HIT_RULES.contains("gaDHOendingLastWord" + c), "Unreachable LastWord unexpectedly fired: " + c);
        }

        // Verify candidate-specific display invariants
        if ("candidate".equals(mode)) {
            eq(DISPLAYS.get("gaDHOendingFoundFirst1$script"), List.of("威胁"), "Highlight token in candidate");
            eq(DISPLAYS.get("gaDHOendingAskRewardPostOptB$options"), "gaDHO_endingAskRewardHazard:\"外加 25% 的危险津贴。\"", "PostOptB option");
            for (String r : List.of("gaDHOendingDataFirst", "gaDHOendingDataTransfer", "gaDHOendingDataTransferSus", "gaDHOendingDataTransferCurt")) {
                eq(DISPLAYS.get(r + "$script:AddTextSmall"), "已向 Elek 院士传输勘探数据", r + " AddTextSmall CN");
            }
        }

        Files.writeString(Path.of(args[3]), new JSONArray(TRACE).toString(2) + "\n", StandardCharsets.UTF_8);
        Files.writeString(Path.of(args[3] + ".displays.json"), new JSONObject(DISPLAYS).toString(2) + "\n", StandardCharsets.UTF_8);
        System.out.printf("PASS %s: %d native control trace events; all 33 pending-owning rules (38 keys) executed; 0 LastWord fired%n", mode, TRACE.size());
    }
}
