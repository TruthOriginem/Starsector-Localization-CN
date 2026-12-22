import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.InteractionDialogImageVisual;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.SoundPlayerAPI;
import com.fs.starfarer.api.campaign.*;
import com.fs.starfarer.api.campaign.ai.ModularFleetAIAPI;
import com.fs.starfarer.api.campaign.ai.TacticalModulePlugin;
import com.fs.starfarer.api.campaign.econ.MarketAPI;
import com.fs.starfarer.api.campaign.rules.*;
import com.fs.starfarer.api.characters.FullName;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.impl.campaign.CoreRuleTokenReplacementGeneratorImpl;
import com.fs.starfarer.api.impl.campaign.FleetInteractionDialogPluginImpl;
import com.fs.starfarer.api.impl.campaign.RuleBasedInteractionDialogPluginImpl;
import com.fs.starfarer.api.impl.campaign.rulecmd.CallEvent;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireAll;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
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
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Full-table Windows RC9 three-layer native dispatch & EndConversation probe
 * for the 4 direct-exit seeds.
 */
public final class VerifyDirectExitSeedsRc9 {
    static final String PICK = "DialogOptionSelected";
    static final List<String> TRACE = new ArrayList<>();
    static final Map<String, Object> BODIES = new LinkedHashMap<>();
    static final Map<String, Object> DISPLAYS = new LinkedHashMap<>();

    static Method best;
    static Method all;
    static RulesAPI tokenEngine;
    static JSONObject witness;
    static String mode;

    static void check(boolean ok, String msg) {
        if (!ok) throw new AssertionError(msg);
    }

    static void eq(Object actual, Object expected, String msg) {
        if (!Objects.equals(actual, expected)) {
            throw new AssertionError(msg + ": actual=" + actual + " != expected=" + expected);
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
        for (int i = 0; i < arr.length(); i++) out.add(arr.getString(i));
        return out;
    }

    static void seed(Class<?> type, Object obj, String field, Object val) throws Exception {
        Field f = type.getDeclaredField(field);
        f.setAccessible(true);
        f.set(obj, val);
    }

    static PersonAPI makePerson(String pid, String first, String last, FullName.Gender gender, MemoryAPI pMem, FactionAPI faction, int wantsCount) {
        FullName fn = new FullName(first, last, gender);
        int[] wants = new int[] { wantsCount };
        return VerifyAddTextSmall.proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getId" -> pid;
            case "getName" -> fn;
            case "getNameString" -> fn.getFullName();
            case "isMale" -> gender == FullName.Gender.MALE;
            case "isFemale" -> gender == FullName.Gender.FEMALE;
            case "getGender" -> gender;
            case "getPost" -> "officer";
            case "getPostId" -> "officer";
            case "getRank" -> "officer";
            case "getRankId" -> "officer";
            case "getFaction" -> faction;
            case "getMemory", "getMemoryWithoutUpdate" -> pMem;
            case "wantsToContactPlayer" -> wants[0] > 0;
            case "getContactWeight" -> 1.0f;
            case "incrWantsToContactReasons" -> { wants[0]++; yield null; }
            case "decrWantsToContactReasons" -> { wants[0]--; yield null; }
            default -> throw new AssertionError("unmodeled person " + m);
        });
    }

    static FactionAPI makeFaction(String fid, String disp, MemoryAPI fMem) {
        return VerifyAddTextSmall.proxy(FactionAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getId" -> fid;
            case "getDisplayName", "getDisplayNameWithArticle", "getEntityNamePrefix", "getDisplayNameLong", "getDisplayNameLongWithArticle" -> disp;
            case "getDisplayNameIsOrAre" -> "is";
            case "getPersonNamePrefixAOrAn" -> "an";
            case "getMemory", "getMemoryWithoutUpdate" -> fMem;
            case "getBaseUIColor" -> Color.WHITE;
            case "isNeutralFaction" -> false;
            case "isHostile", "isHostileTo" -> false;
            case "isPlayerFaction" -> false;
            case "getRelationship" -> 0f;
            case "getRelationshipLevel" -> RepLevel.NEUTRAL;
            case "isAtWorst" -> true;
            case "isAtBest" -> false;
            default -> throw new AssertionError("unmodeled faction " + m);
        });
    }

    static final class StationHarness {
        final Map<String, MemoryAPI> mem = new LinkedHashMap<>();
        final List<String> paras = new ArrayList<>();
        final List<String> events = new ArrayList<>();
        final Map<String, String> options = new LinkedHashMap<>();
        final InteractionDialogImageVisual defaultVisual = new InteractionDialogImageVisual("ga_default", 1, 1);
        final RuleBasedInteractionDialogPluginImpl plugin = new RuleBasedInteractionDialogPluginImpl();
        final InteractionDialogAPI dialog;
        PersonAPI activePerson;
        boolean forwardMarketPostOpenToRules = false;
        boolean forwardPopulateOptionsToRules = false;

        StationHarness(String entityId, boolean customOptions, boolean hasMarketFlag, List<PersonAPI> peopleCopy) throws Exception {
            for (String s : List.of("local", "entity", "global", "player", "market", "faction", "personFaction", "person")) {
                mem.put(s, new Memory());
            }
            var entityMem = mem.get("entity");
            entityMem.set("$id", entityId);
            entityMem.set("$entityName", "Fixture Station");
            if (hasMarketFlag) entityMem.set("$hasMarket", true);
            mem.put("local", entityMem);

            var marketMem = mem.get("market");
            marketMem.set("$id", entityId, 0);
            if (customOptions) marketMem.set("$hasCustomInteractionOptions", true, 0);

            var factionMem = mem.get("faction");
            factionMem.set("$id", "independent", 0);
            factionMem.set("$isNeutralFaction", false, 0);
            factionMem.set("$isHostile", false, 0);
            var faction = makeFaction("independent", "Independent", factionMem);

            var market = VerifyAddTextSmall.proxy(MarketAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> entityId;
                case "getName" -> "Fixture Market";
                case "getMemory", "getMemoryWithoutUpdate" -> marketMem;
                case "getFaction" -> faction;
                case "getFactionId" -> "independent";
                case "getPeopleCopy" -> peopleCopy;
                default -> throw new AssertionError("unmodeled market " + m);
            });

            var target = VerifyAddTextSmall.proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> entityId;
                case "getName" -> "Fixture Station";
                case "getMarket" -> market;
                case "getFaction" -> faction;
                case "getMemory", "getMemoryWithoutUpdate" -> entityMem;
                case "getActivePerson" -> activePerson;
                case "setActivePerson" -> {
                    activePerson = (PersonAPI) a[0];
                    events.add("setActivePerson:" + (activePerson == null ? "null" : activePerson.getId()));
                    yield null;
                }
                case "getCustomInteractionDialogImageVisual" -> defaultVisual;
                case "getCustomEntityType", "getCustomEntitySpec", "getStarSystem", "getContainingLocation" -> null;
                case "getTags" -> Set.of();
                case "hasTag" -> false;
                case "getLocation" -> new org.lwjgl.util.vector.Vector2f();
                default -> throw new AssertionError("unmodeled target " + m);
            });

            var textPanel = VerifyAddTextSmall.proxy(TextPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "addParagraph", "addPara" -> {
                    paras.add((String) a[0]);
                    yield null;
                }
                default -> throw new AssertionError("unmodeled textPanel " + m);
            });
            var visualPanel = VerifyAddTextSmall.proxy(VisualPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "showImageVisual" -> {
                    check(a[0] == defaultVisual, "expected defaultVisual");
                    events.add("visual:showImageVisual");
                    yield null;
                }
                case "showPersonInfo" -> {
                    events.add("visual:showPersonInfo:" + ((PersonAPI) a[0]).getId());
                    yield null;
                }
                default -> throw new AssertionError("unmodeled visualPanel " + m);
            });
            var optionPanel = VerifyAddTextSmall.proxy(OptionPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "clearOptions" -> { options.clear(); events.add("opt:clear"); yield null; }
                case "addOption" -> {
                    options.put((String) a[1], (String) a[0]);
                    events.add("opt:add:" + a[1]);
                    yield null;
                }
                case "setShortcut" -> { events.add("opt:shortcut:" + a[0]); yield null; }
                default -> throw new AssertionError("unmodeled optionPanel " + m);
            });

            dialog = VerifyAddTextSmall.proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getTextPanel" -> textPanel;
                case "getVisualPanel" -> visualPanel;
                case "getOptionPanel" -> optionPanel;
                case "getInteractionTarget" -> target;
                case "getPlugin" -> plugin;
                default -> throw new AssertionError("unmodeled dialog " + m);
            });

            var rules = VerifyAddTextSmall.proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getBestMatching" -> {
                    String trig = (String) a[1];
                    if ("MarketPostOpen".equals(trig) && !forwardMarketPostOpenToRules) {
                        events.add("trigger:best:MarketPostOpen");
                        yield null;
                    }
                    var hit = (RuleAPI) best.invoke(null, a[0], trig, dialog, mem);
                    events.add("best:" + trig + ":" + id(hit));
                    yield hit;
                }
                case "getAllMatching" -> {
                    String trig = (String) a[1];
                    if ("PopulateOptions".equals(trig) && !forwardPopulateOptionsToRules) {
                        events.add("trigger:all:PopulateOptions");
                        yield List.of();
                    }
                    var hits = Rules.Ò00000((String) a[0], trig, dialog, mem);
                    events.add("all:" + trig + ":" + ids(hits));
                    yield hits;
                }
                case "performTokenReplacement" ->
                    tokenEngine.performTokenReplacement((String) a[0], (String) a[1], (SectorEntityToken) a[2], mem);
                default -> throw new AssertionError("unmodeled rules " + m);
            });

            var importantPeople = VerifyAddTextSmall.proxy(com.fs.starfarer.api.characters.ImportantPeopleAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getPerson", "getData" -> null;
                default -> throw new AssertionError("unmodeled importantPeople " + m);
            });
            var economy = VerifyAddTextSmall.proxy(com.fs.starfarer.api.campaign.econ.EconomyAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getMarket" -> null;
                case "getMarketsCopy" -> List.of();
                default -> throw new AssertionError("unmodeled economy " + m);
            });
            var playerStats = VerifyAddTextSmall.proxy(com.fs.starfarer.api.characters.MutableCharacterStatsAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getStoryPoints" -> 1;
                case "getLevel" -> 1;
                case "getSkillLevel" -> 0f;
                default -> throw new AssertionError("unmodeled playerStats " + m);
            });
            var playerPerson = makePerson("player", "Player", "Captain", FullName.Gender.MALE, mem.get("player"), faction, 0);
            var charData = VerifyAddTextSmall.proxy(CharacterDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getName" -> "Player Captain";
                case "getPerson" -> playerPerson;
                case "getHonorific" -> null;
                case "getMemoryWithoutUpdate" -> mem.get("player");
                default -> throw new AssertionError("unmodeled charData " + m);
            });
            var emptyLoc = VerifyAddTextSmall.proxy(LocationAPI.class, (p2, m2, a2) -> switch (m2.getName()) {
                case "getFleets" -> List.of();
                default -> throw new AssertionError("unmodeled location " + m2);
            });
            var playerFleet = VerifyAddTextSmall.proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getCommander" -> playerPerson;
                case "getName" -> "Player Fleet";
                case "getFaction" -> faction;
                case "getContainingLocation" -> emptyLoc;
                case "getStarSystem", "getFlagship", "getBattle" -> null;
                case "getFleetData" -> VerifyAddTextSmall.proxy(FleetDataAPI.class, (p2, m2, a2) -> List.of());
                case "getMemoryWithoutUpdate", "getMemory" -> mem.get("player");
                default -> throw new AssertionError("unmodeled playerFleet " + m);
            });
            Global.setSector(VerifyAddTextSmall.proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getRules" -> rules;
                case "getPlayerFleet" -> playerFleet;
                case "getCharacterData" -> charData;
                case "getPlayerPerson" -> playerPerson;
                case "getPlayerStats" -> playerStats;
                case "getImportantPeople" -> importantPeople;
                case "getEconomy" -> economy;
                case "getMemoryWithoutUpdate", "getMemory" -> mem.get("global");
                case "getFaction" -> faction;
                case "getAllFactions" -> List.of(faction);
                case "getPlayerFaction" -> faction;
                case "getIntelManager" -> VerifyAddTextSmall.proxy(com.fs.starfarer.api.campaign.comm.IntelManagerAPI.class, (p2, m2, a2) -> List.of());
                default -> throw new AssertionError("unmodeled sector " + m);
            }));

            seed(RuleBasedInteractionDialogPluginImpl.class, plugin, "dialog", dialog);
            seed(RuleBasedInteractionDialogPluginImpl.class, plugin, "memoryMap", mem);
            seed(RuleBasedInteractionDialogPluginImpl.class, plugin, "memory", mem.get("local"));
        }

        void setActivePerson(PersonAPI person) {
            activePerson = person;
            if (person != null) {
                mem.put("local", person.getMemoryWithoutUpdate());
                mem.put("person", person.getMemoryWithoutUpdate());
            } else {
                mem.put("local", mem.get("entity"));
                mem.remove("person");
            }
        }
    }

    static final class TestFleetPlugin extends FleetInteractionDialogPluginImpl {
        final List<String> fleetEvents = new ArrayList<>();
        @Override
        public void reinit(boolean cont) {
            fleetEvents.add("fleet-reinit:" + cont);
            super.reinit(cont);
        }
        @Override
        public void reinitPostContinue() {
            fleetEvents.add("fleet-reinitPostContinue");
            super.reinitPostContinue();
        }
        @Override
        public void optionSelected(String text, Object data) {
            fleetEvents.add("fleet-optionSelected:" + data);
            if (data == OptionId.INIT || data == OptionId.REINIT_CONTINUE) {
                return;
            }
            super.optionSelected(text, data);
        }
    }

    static void verifyGaMeetingEnd() throws Exception {
        var bairdMem = new Memory();
        bairdMem.set("$id", "baird", 0);
        var baird = makePerson("baird", "Anahita", "Baird", FullName.Gender.FEMALE, bairdMem, null, 0);

        var h = new StationHarness("station_galatia_academy", true, true, List.of());
        h.forwardPopulateOptionsToRules = true;
        h.mem.get("player").set("$metBaird", false, 0);
        h.mem.get("player").set("$finishedTutorial", true, 0);

        eq(id((RuleAPI) best.invoke(null, null, "OpenInteractionDialog", h.dialog, h.mem)), "gaOpenDialog", "gaOpenDialog");
        eq(id((RuleAPI) best.invoke(null, null, "GAPostOpen", h.dialog, h.mem)), "gaDefaultDescription", "gaDefaultDescription");
        FireAll.fire(null, h.dialog, h.mem, "PopulateOptions");
        check(h.options.containsKey("gaRequestMeeting"), "gaAddOptionMeetProvost must publish gaRequestMeeting");
        DISPLAYS.put("gaAddOptionMeetProvost", h.options.get("gaRequestMeeting"));

        var g5 = ids(Rules.Ò00000(null, "GARequestMeeting5extras", h.dialog, h.mem));
        eq(g5, List.of("gaRequestMeeting5a"), "GARequestMeeting5extras baseline");
        FireAll.fire(null, h.dialog, h.mem, "GARequestMeeting5extras");
        check(h.options.containsKey("gaMeetingAccept") && h.options.containsKey("gaMeetingDecline"), "gaRequestMeeting5a options");

        for (String opt : List.of("gaMeetingAccept", "gaMeetingDecline")) {
            h.setActivePerson(baird);
            h.mem.get("local").set("$option", opt, 0);
            h.options.clear();
            var r = (RuleAPI) best.invoke(null, null, PICK, h.dialog, h.mem);
            eq(id(r), opt, "match " + opt);
            check(r.getOptions().stream().anyMatch(o -> o.id.equals("gaMeetingEnd")), opt + " must publish gaMeetingEnd");
        }

        h.setActivePerson(baird);
        h.mem.get("player").set("$metBaird", true, 0);
        h.mem.get("local").set("$option", "gaMeetingEnd", 0);
        h.paras.clear();
        h.events.clear();
        h.options.clear();
        var allDos = ids(Rules.Ò00000(null, PICK, h.dialog, h.mem));
        eq(allDos, List.of("gaMeetingEnd"), "unique DOS match for gaMeetingEnd");
        check(FireBest.fire(null, h.dialog, h.mem, PICK), "FireBest gaMeetingEnd");
        eq(h.paras.size(), 1, "gaMeetingEnd paragraph added");
        BODIES.put("gaMeetingEnd", h.paras.get(0));
        check(h.activePerson == null, "gaMeetingEnd EndConversation cleared activePerson");
        check(h.events.contains("visual:showImageVisual"), "gaMeetingEnd NO_CONTINUE called ShowDefaultVisual");
        check(h.events.contains("setActivePerson:null"), "gaMeetingEnd cleared activePerson");
        check(h.events.stream().anyMatch(e -> e.startsWith("all:PopulateOptions:")), "gaMeetingEnd fired PopulateOptions");
        check(!h.events.stream().anyMatch(e -> e.contains("MarketPostOpen")), "gaMeetingEnd skipped MarketPostOpen due to customOptions");
        check(h.options.containsKey("gaCommDir") && h.options.containsKey("defaultLeave"), "gaMeetingEnd restored station options");
        TRACE.add("scene:gaMeetingEnd:dos=" + allDos + ":events=" + h.events + ":opts=" + h.options.keySet());
    }

    static void verifyBairdIntroOutro2() throws Exception {
        var bairdMem = new Memory();
        bairdMem.set("$id", "baird", 0);
        var baird = makePerson("baird", "Anahita", "Baird", FullName.Gender.FEMALE, bairdMem, null, 0);

        var sebMem = new Memory();
        sebMem.set("$id", "sebestyen", 0);

        var h = new StationHarness("station_galatia_academy", true, true, List.of());
        h.forwardPopulateOptionsToRules = true;
        h.mem.get("player").set("$metBaird", true, 0);
        h.mem.get("global").set("$asebSayBairdWantsToTalk", true, 0);

        h.mem.put("local", sebMem);
        sebMem.set("$option", "mh_open", 0);
        eq(id((RuleAPI) best.invoke(null, null, PICK, h.dialog, h.mem)), "asebAskedForWorkBairdTalk", "aseb entry");

        h.setActivePerson(null);
        h.mem.get("global").set("$bairdWantsToTalk", true, 0);
        FireAll.fire(null, h.dialog, h.mem, "PopulateOptions");
        check(h.options.containsKey("gaBairdShuttle"), "gaBairdShuttleOption published");

        h.setActivePerson(baird);
        bairdMem.set("$bairdIntro_scylla", false, 0);
        bairdMem.set("$bairdIntro_archive", false, 0);
        eq(ids(Rules.Ò00000(null, "BairdIntroCheckOutro", h.dialog, h.mem)),
            List.of("bairdIntro_archiveCheckOutro1", "bairdIntro_archiveCheckOutro2"), "checkOutro both false");
        bairdMem.set("$bairdIntro_scylla", false, 0);
        bairdMem.set("$bairdIntro_archive", true, 0);
        eq(id((RuleAPI) best.invoke(null, null, "BairdIntroCheckOutro", h.dialog, h.mem)), "bairdIntro_archiveCheckOutro1", "checkOutro1");
        bairdMem.set("$bairdIntro_scylla", true, 0);
        bairdMem.set("$bairdIntro_archive", false, 0);
        eq(id((RuleAPI) best.invoke(null, null, "BairdIntroCheckOutro", h.dialog, h.mem)), "bairdIntro_archiveCheckOutro2", "checkOutro2");
        bairdMem.set("$bairdIntro_archive", true, 0);
        eq(id((RuleAPI) best.invoke(null, null, "BairdIntroCheckOutro", h.dialog, h.mem)), "bairdIntro_archiveCheckOutro3", "checkOutro3");

        bairdMem.set("$option", "bairdIntro_outro1", 0);
        var rOutro1 = (RuleAPI) best.invoke(null, null, PICK, h.dialog, h.mem);
        eq(id(rOutro1), "bairdIntro_outro1", "outro1");
        check(rOutro1.getOptions().stream().anyMatch(o -> o.id.equals("bairdIntro_outro2"))
            && rOutro1.getOptions().stream().anyMatch(o -> o.id.equals("bairdIntro_project")), "outro1 options");

        bairdMem.set("$option", "bairdIntro_project", 0);
        var rProj = (RuleAPI) best.invoke(null, null, PICK, h.dialog, h.mem);
        eq(id(rProj), "bairdIntro_outroProject", "outroProject");
        check(rProj.getOptions().stream().anyMatch(o -> o.id.equals("bairdIntro_outro2")), "outroProject option");

        bairdMem.set("$option", "bairdIntro_outro2", 0);
        h.paras.clear();
        h.events.clear();
        h.options.clear();
        var allDos = ids(Rules.Ò00000(null, PICK, h.dialog, h.mem));
        eq(allDos, List.of("bairdIntro_outro2"), "unique DOS match for bairdIntro_outro2");
        check(FireBest.fire(null, h.dialog, h.mem, PICK), "FireBest bairdIntro_outro2");
        eq(h.paras.size(), 1, "bairdIntro_outro2 paragraph added");
        BODIES.put("bairdIntro_outro2", h.paras.get(0));
        check(h.activePerson == null, "bairdIntro_outro2 cleared activePerson");
        check(h.events.contains("visual:showImageVisual"), "bairdIntro_outro2 NO_CONTINUE called ShowDefaultVisual");
        check(h.events.stream().anyMatch(e -> e.startsWith("all:PopulateOptions:")), "bairdIntro_outro2 fired PopulateOptions");
        check(!h.events.stream().anyMatch(e -> e.contains("MarketPostOpen")), "bairdIntro_outro2 skipped MarketPostOpen");
        TRACE.add("scene:bairdIntro_outro2:dos=" + allDos + ":events=" + h.events);
    }

    static void verifySdtuMercSeeRao() throws Exception {
        var mem = new LinkedHashMap<String, MemoryAPI>();
        for (String s : List.of("local", "entity", "global", "player", "faction", "personFaction", "person")) {
            mem.put(s, new Memory());
        }
        var entityMem = mem.get("entity");
        var globalMem = mem.get("global");
        var playerMem = mem.get("player");
        var factionMem = mem.get("faction");
        factionMem.set("$id", "independent", 0);
        var faction = makeFaction("independent", "Independent", factionMem);

        var mercMem = new Memory();
        mercMem.set("$id", "sdtu_merc_cmdr", 0);
        var mercCmdr = makePerson("sdtu_merc_cmdr", "Merc", "Commander", FullName.Gender.FEMALE, mercMem, faction, 0);

        entityMem.set("$sdtu_merc", true, 0);
        entityMem.set("$sdtu_stage", "DELIVER_NEWS", 0);
        entityMem.set("$shownFleetDescAlready", true, 0);
        playerMem.set("$fcm_faction", "hegemony", 0);
        globalMem.set("$sdtu_ref", (CallEvent.CallableEvent) (rid, d, params, mm) -> true, 0);

        var events = new ArrayList<String>();
        var paras = new ArrayList<String>();
        var options = new LinkedHashMap<String, String>();

        var tac = VerifyAddTextSmall.proxy(TacticalModulePlugin.class, (p, m, a) -> {
            events.add("tac:" + m.getName());
            return null;
        });
        var ai = VerifyAddTextSmall.proxy(ModularFleetAIAPI.class, (p, m, a) -> switch (m.getName()) {
            case "setActionTextOverride" -> { events.add("ai:setActionTextOverride:" + a[0]); yield null; }
            case "getTacticalModule" -> tac;
            case "getAssignmentModule" -> VerifyAddTextSmall.proxy(com.fs.starfarer.api.campaign.ai.AssignmentModulePlugin.class,
                (p2, m2, a2) -> { events.add("assign:" + m2.getName()); return null; });
            case "clearAssignments", "addAssignment" -> { events.add("ai:" + m.getName()); yield null; }
            default -> throw new AssertionError("unmodeled ai " + m);
        });
        var fleetData = VerifyAddTextSmall.proxy(FleetDataAPI.class, (p, m, a) -> List.of());

        final PersonAPI[] active = new PersonAPI[] { null };
        final CampaignFleetAPI mercFleet = VerifyAddTextSmall.proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getId" -> "sdtu_merc_fleet";
            case "getName" -> "Mercenary Bounty Hunter";
            case "getFaction" -> faction;
            case "getMemory", "getMemoryWithoutUpdate" -> entityMem;
            case "getMarket" -> null;
            case "getCustomInteractionDialogImageVisual" -> null;
            case "getCustomEntityType", "getCustomEntitySpec", "getBattle", "getFlagship" -> null;
            case "getTags" -> Set.of();
            case "hasTag" -> false;
            case "getFleetData" -> fleetData;
            case "getCommander" -> mercCmdr;
            case "getAI" -> ai;
            case "isHostileTo" -> false;
            case "getActivePerson" -> active[0];
            case "setActivePerson" -> {
                active[0] = (PersonAPI) a[0];
                events.add("setActivePerson:" + (active[0] == null ? "null" : active[0].getId()));
                yield null;
            }
            case "getCustomData" -> new HashMap<String, Object>();
            case "getLocation" -> new org.lwjgl.util.vector.Vector2f();
            case "getContainingLocation" -> null;
            case "getStarSystem" -> null;
            default -> throw new AssertionError("unmodeled mercFleet " + m);
        });

        var playerPerson = makePerson("player", "Player", "Captain", FullName.Gender.MALE, playerMem, faction, 0);
        var playerFleet = VerifyAddTextSmall.proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCommander" -> playerPerson;
            case "getName" -> "Player Fleet";
            case "getFleetData" -> fleetData;
            case "getFaction" -> faction;
            case "getFlagship", "getBattle" -> null;
            case "getMemoryWithoutUpdate", "getMemory" -> playerMem;
            default -> throw new AssertionError("unmodeled playerFleet " + m);
        });

        var textPanel = VerifyAddTextSmall.proxy(TextPanelAPI.class, (p, m, a) -> switch (m.getName()) {
            case "addParagraph", "addPara" -> { paras.add((String) a[0]); yield null; }
            default -> throw new AssertionError("unmodeled textPanel " + m);
        });
        var visualPanel = VerifyAddTextSmall.proxy(VisualPanelAPI.class, (p, m, a) -> {
            events.add("visual:" + m.getName());
            return null;
        });
        var optionPanel = VerifyAddTextSmall.proxy(OptionPanelAPI.class, (p, m, a) -> switch (m.getName()) {
            case "clearOptions" -> { options.clear(); events.add("opt:clear"); yield null; }
            case "addOption" -> { options.put((String) a[1], (String) a[0]); events.add("opt:add:" + a[1]); yield null; }
            default -> throw new AssertionError("unmodeled optionPanel " + m);
        });

        final TestFleetPlugin[] fleetPluginRef = new TestFleetPlugin[1];
        var dialog = VerifyAddTextSmall.proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getTextPanel" -> textPanel;
            case "getVisualPanel" -> visualPanel;
            case "getOptionPanel" -> optionPanel;
            case "getInteractionTarget" -> mercFleet;
            case "getPlugin" -> fleetPluginRef[0];
            default -> throw new AssertionError("unmodeled dialog " + m);
        });

        var rules = VerifyAddTextSmall.proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getBestMatching" -> {
                var hit = (RuleAPI) best.invoke(null, a[0], (String) a[1], dialog, mem);
                events.add("best:" + a[1] + ":" + id(hit));
                yield hit;
            }
            case "getAllMatching" -> {
                var hits = Rules.Ò00000((String) a[0], (String) a[1], dialog, mem);
                events.add("all:" + a[1] + ":" + ids(hits));
                yield hits;
            }
            case "performTokenReplacement" ->
                tokenEngine.performTokenReplacement((String) a[0], (String) a[1], (SectorEntityToken) a[2], mem);
            default -> throw new AssertionError("unmodeled rules " + m);
        });
        var charData = VerifyAddTextSmall.proxy(CharacterDataAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getName" -> "Player Captain";
            case "getPerson" -> playerPerson;
            case "getHonorific" -> null;
            case "getMemoryWithoutUpdate" -> playerMem;
            default -> throw new AssertionError("unmodeled charData " + m);
        });
        var importantPeople = VerifyAddTextSmall.proxy(com.fs.starfarer.api.characters.ImportantPeopleAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getPerson", "getData" -> null;
            default -> throw new AssertionError("unmodeled importantPeople " + m);
        });
        var economy = VerifyAddTextSmall.proxy(com.fs.starfarer.api.campaign.econ.EconomyAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getMarket" -> null;
            case "getMarketsCopy" -> List.of();
            default -> throw new AssertionError("unmodeled economy " + m);
        });
        var playerStats = VerifyAddTextSmall.proxy(com.fs.starfarer.api.characters.MutableCharacterStatsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getStoryPoints" -> 1;
            case "getLevel" -> 1;
            case "getSkillLevel" -> 0f;
            default -> throw new AssertionError("unmodeled playerStats " + m);
        });
        Global.setSector(VerifyAddTextSmall.proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getRules" -> rules;
            case "getPlayerFleet" -> playerFleet;
            case "getCharacterData" -> charData;
            case "getPlayerPerson" -> playerPerson;
            case "getPlayerStats" -> playerStats;
            case "getImportantPeople" -> importantPeople;
            case "getEconomy" -> economy;
            case "getMemoryWithoutUpdate", "getMemory" -> globalMem;
            case "getFaction" -> faction;
            case "getAllFactions" -> List.of(faction);
            case "getPlayerFaction" -> faction;
            case "getIntelManager" -> VerifyAddTextSmall.proxy(com.fs.starfarer.api.campaign.comm.IntelManagerAPI.class, (p2, m2, a2) -> List.of());
            default -> throw new AssertionError("unmodeled sector " + m);
        }));

        var fleetPlugin = new TestFleetPlugin();
        fleetPluginRef[0] = fleetPlugin;
        var convDelegate = new RuleBasedInteractionDialogPluginImpl();
        seed(RuleBasedInteractionDialogPluginImpl.class, convDelegate, "dialog", dialog);
        seed(RuleBasedInteractionDialogPluginImpl.class, convDelegate, "memoryMap", mem);
        seed(RuleBasedInteractionDialogPluginImpl.class, convDelegate, "memory", mercMem);
        seed(FleetInteractionDialogPluginImpl.class, fleetPlugin, "dialog", dialog);
        seed(FleetInteractionDialogPluginImpl.class, fleetPlugin, "options", optionPanel);
        seed(FleetInteractionDialogPluginImpl.class, fleetPlugin, "conversationDelegate", convDelegate);

        mem.put("local", entityMem);
        eq(id((RuleAPI) best.invoke(null, null, "BeginFleetEncounter", dialog, mem)), "sdtuMercEncounterGotDebris", "BeginFleetEncounter initial");
        entityMem.set("$encounteredAlready", true, 0);

        var openCommAll = ids(Rules.Ò00000(null, "OpenCommLink", dialog, mem));
        check(openCommAll.contains("sdtuMercGreetingGotDebris") && openCommAll.contains("sdtuMercGreetingGotDebrisHeg"), "both OpenCommLink rules match");
        eq(id((RuleAPI) best.invoke(null, null, "OpenCommLink", dialog, mem)), "sdtuMercGreetingGotDebrisHeg", "Heg beats default");

        mem.put("local", mercMem);
        active[0] = mercCmdr;
        mercMem.set("$option", "sdtu_mercGotDebrisHeg2", 0);
        globalMem.set("$metOrcusRao", true, 0);
        eq(id((RuleAPI) best.invoke(null, null, PICK, dialog, mem)), "sdtuMercGreetingGotDebrisHeg2", "metOrcusRao=true skips 2b");

        globalMem.set("$metOrcusRao", false, 0);
        var heg2All = ids(Rules.Ò00000(null, PICK, dialog, mem));
        eq(heg2All, List.of("sdtuMercGreetingGotDebrisHeg2", "sdtuMercGreetingGotDebrisHeg2b"), "heg2 matches");
        var r2b = (RuleAPI) best.invoke(null, null, PICK, dialog, mem);
        eq(id(r2b), "sdtuMercGreetingGotDebrisHeg2b", "2b beats 2");
        check(r2b.getOptions().stream().anyMatch(o -> o.id.equals("sdtu_mercSeeRao")), "2b publishes sdtu_mercSeeRao");

        FleetInteractionDialogPluginImpl.inConversation = true;
        mercMem.set("$option", "sdtu_mercSeeRao", 0);
        paras.clear();
        events.clear();
        fleetPlugin.fleetEvents.clear();
        var seeRaoAll = ids(Rules.Ò00000(null, PICK, dialog, mem));
        eq(seeRaoAll, List.of("sdtuMercSeeRao"), "unique DOS match for sdtu_mercSeeRao");
        check(FireBest.fire(null, dialog, mem, PICK), "FireBest sdtuMercSeeRao");
        eq(paras.size(), 1, "sdtuMercSeeRao paragraph added");
        BODIES.put("sdtuMercSeeRao", paras.get(0));
        check(!FleetInteractionDialogPluginImpl.inConversation, "sdtuMercSeeRao EndConversation cleared inConversation");
        check(active[0] == null, "sdtuMercSeeRao cleared activePerson");
        check(events.contains("visual:showFleetInfo"), "sdtuMercSeeRao NO_CONTINUE called ShowDefaultVisual -> showFleetInfo");
        check(fleetPlugin.fleetEvents.equals(List.of("fleet-reinit:false", "fleet-reinitPostContinue", "fleet-optionSelected:INIT")),
            "sdtuMercSeeRao EndConversation NO_CONTINUE must call reinit(false) -> reinitPostContinue -> INIT: " + fleetPlugin.fleetEvents);
        check(!events.contains("best:BeginFleetEncounter:sdtuMercEncounterGotDebris"), "reinitPostContinue must not re-hail merc");
        TRACE.add("scene:sdtuMercSeeRao:dos=" + seeRaoAll + ":fleet=" + fleetPlugin.fleetEvents + ":events=" + events);
    }

    static void verifyNpcCommsDeclineControls() throws Exception {
        var npcMem = new Memory();
        npcMem.set("$id", "npc_contact", 0);
        var npcFacMem = new Memory();
        npcFacMem.set("$id", "independent", 0);
        var npcFaction = makeFaction("independent", "Independent", npcFacMem);
        var npcVanilla = makePerson("npc_contact", "Vera", "Sol", FullName.Gender.FEMALE, npcMem, npcFaction, 0);
        var hVanilla = new StationHarness("station_vanilla", false, true, List.of(npcVanilla));
        hVanilla.forwardMarketPostOpenToRules = true;
        hVanilla.mem.get("player").set("$transponderOn", true, 0);
        eq(id((RuleAPI) best.invoke(null, null, "MarketPostOpen", hVanilla.dialog, hVanilla.mem)), "marketPostOpenDefault",
            "Vanilla RC9 MarketPostOpen must NOT match checkNPCWantingToTalk when wantsToContactPlayer=false");

        npcVanilla.incrWantsToContactReasons();
        eq(id((RuleAPI) best.invoke(null, null, "MarketPostOpen", hVanilla.dialog, hVanilla.mem)), "checkNPCWantingToTalk",
            "Legacy/mod wantsToContactPlayer=true matches checkNPCWantingToTalk");

        hVanilla.setActivePerson(npcVanilla);
        eq(id((RuleAPI) best.invoke(null, null, "ConfirmNPCWantsToTalk", hVanilla.dialog, hVanilla.mem)), "playerOptionsVSContactingNPC",
            "ConfirmNPCWantsToTalk publishes accept/decline");
        npcMem.set("$contactedPlayerRecently", true, 2);
        eq(id((RuleAPI) best.invoke(null, null, "ConfirmNPCWantsToTalk", hVanilla.dialog, hVanilla.mem)), "abortNPCWantsToTalk",
            "ConfirmNPCWantsToTalk aborts if contactedPlayerRecently");

        hVanilla.mem.get("global").set("$initiatedCommsAlready", true, 0);
        npcMem.set("$option", "declineNPCComm", 0);
        hVanilla.paras.clear();
        hVanilla.events.clear();
        var dosAll = ids(Rules.Ò00000(null, PICK, hVanilla.dialog, hVanilla.mem));
        eq(dosAll, List.of("npcCommsDecline"), "unique DOS match for declineNPCComm");
        check(FireBest.fire(null, hVanilla.dialog, hVanilla.mem, PICK), "FireBest npcCommsDecline");
        check(hVanilla.paras.size() >= 1, "npcCommsDecline paragraph added");
        BODIES.put("npcCommsDecline", hVanilla.paras.get(0));
        check(!hVanilla.events.contains("visual:showImageVisual"), "plain EndConversation does NOT call ShowDefaultVisual");
        check(hVanilla.events.contains("best:MarketPostOpen:marketPostOpenDefault"), "plain EndConversation re-fired MarketPostOpen -> marketPostOpenDefault");
        TRACE.add("scene:npcCommsDecline:dos=" + dosAll + ":events=" + hVanilla.events);
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 7, "usage: mode csv-root witness trace bodies expected-obf expected-api");
        mode = args[0];
        check(Set.of("stock", "baseline", "candidate").contains(mode), "invalid mode " + mode);
        for (var clazz : List.of(Rules.class, FireAll.class, FleetInteractionDialogPluginImpl.class, CoreRuleTokenReplacementGeneratorImpl.class)) {
            var onDisk = Path.of(clazz.getProtectionDomain().getCodeSource().getLocation().toURI());
            check(Files.isSameFile(onDisk, Path.of(clazz == Rules.class ? args[5] : args[6])), "Jar provenance mismatch: " + clazz);
        }

        witness = new JSONObject(Files.readString(Path.of(args[2]), StandardCharsets.UTF_8));
        VerifyAddTextSmall.bootParser();
        Global.setSettings(VerifyAddTextSmall.proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getBoolean", "isDevMode", "isInGame" -> false;
            case "getFloat" -> 1.0f;
            case "getInt" -> 1;
            case "getColor" -> Color.GRAY;
            case "getCodeFor" -> 1;
            default -> throw new AssertionError("unmodeled settings " + m);
        }));

        Global.setFactory(VerifyAddTextSmall.proxy(com.fs.starfarer.api.FactoryAPI.class, (p, m, a) -> switch (m.getName()) {
            case "createCargo" -> VerifyAddTextSmall.proxy(CargoAPI.class, (p2, m2, a2) -> null);
            case "createMemory" -> new Memory();
            default -> throw new AssertionError("unmodeled factory " + m);
        }));
        var shell = (CampaignEngine) new SunUnsafeReflectionProvider().newInstance(CampaignEngine.class);
        tokenEngine = shell.getRules();
        tokenEngine.addTokenReplacementGenerator(new CoreRuleTokenReplacementGeneratorImpl());

        C.Object().Õ00000(Path.of(args[1]).toRealPath().toString());
        Rules.class.getMethod("o00000", String.class, Class.forName("com.fs.starfarer.loading.ResourceLoaderState"))
                .invoke(null, "data/campaign/rules.csv", null);
        best = Rules.class.getMethod("o00000", String.class, String.class, InteractionDialogAPI.class, Map.class);
        all = Rules.class.getMethod("Ò00000", String.class, String.class, InteractionDialogAPI.class, Map.class);

        var buckets = witness.getJSONObject("buckets");
        for (var it = buckets.keys(); it.hasNext(); ) {
            String bucket = (String) it.next();
            var got = ids(Rules.o00000(bucket));
            var want = jsonList(buckets.getJSONArray(bucket));
            eq(got, want, "full native bucket " + bucket);
            TRACE.add("bucket:" + bucket + ":" + got.size());
        }

        verifyGaMeetingEnd();
        verifyBairdIntroOutro2();
        verifySdtuMercSeeRao();
        verifyNpcCommsDeclineControls();

        var expected = witness.getJSONObject("expected_texts").getJSONObject(mode);
        for (var it = expected.keys(); it.hasNext(); ) {
            String k = (String) it.next();
            eq(BODIES.get(k), expected.getString(k), "expected body mismatch for " + k + " in " + mode);
        }

        Files.writeString(Path.of(args[3]), new JSONArray(TRACE).toString(2) + "\n", StandardCharsets.UTF_8);
        Files.writeString(Path.of(args[4]), new JSONObject(BODIES).toString(2) + "\n", StandardCharsets.UTF_8);
        Files.writeString(Path.of(args[4] + ".displays.json"), new JSONObject(DISPLAYS).toString(2) + "\n", StandardCharsets.UTF_8);
        System.out.printf("PASS %s: %d buckets, 4 seed chains, %d native trace events%n", mode, buckets.length(), TRACE.size());
    }
}
