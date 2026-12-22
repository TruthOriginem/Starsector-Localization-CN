import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.SoundPlayerAPI;
import com.fs.starfarer.api.campaign.*;
import com.fs.starfarer.api.campaign.comm.IntelInfoPlugin;
import com.fs.starfarer.api.campaign.comm.IntelManagerAPI;
import com.fs.starfarer.api.campaign.econ.EconomyAPI;
import com.fs.starfarer.api.campaign.econ.MarketAPI;
import com.fs.starfarer.api.campaign.listeners.ListenerManagerAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.characters.FullName;
import com.fs.starfarer.api.characters.ImportantPeopleAPI;
import com.fs.starfarer.api.characters.MutableCharacterStatsAPI;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.characters.RelationshipAPI;
import com.fs.starfarer.api.combat.ShipHullSpecAPI;
import com.fs.starfarer.api.combat.ShipVariantAPI;
import com.fs.starfarer.api.fleet.FleetMemberAPI;
import com.fs.starfarer.api.impl.campaign.CoreReputationPlugin.RepActionEnvelope;
import com.fs.starfarer.api.impl.campaign.CoreRuleTokenReplacementGeneratorImpl;
import com.fs.starfarer.api.impl.campaign.RuleBasedInteractionDialogPluginImpl;
import com.fs.starfarer.api.impl.campaign.ids.Factions;
import com.fs.starfarer.api.impl.campaign.ids.MemFlags;
import com.fs.starfarer.api.impl.campaign.ids.Ranks;
import com.fs.starfarer.api.impl.campaign.missions.DelayedFleetEncounter;
import com.fs.starfarer.api.impl.campaign.missions.academy.GAPZPostEncounters;
import com.fs.starfarer.api.impl.campaign.missions.academy.GAProjectZiggurat;
import com.fs.starfarer.api.impl.campaign.procgen.SalvageEntityGenDataSpec;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireAll;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.api.impl.campaign.rulecmd.salvage.ZigguratCMD;
import com.fs.starfarer.api.util.Misc;
import com.fs.starfarer.api.util.Misc.Token;
import com.fs.starfarer.api.util.MutableValue;
import com.fs.starfarer.campaign.CampaignEngine;
import com.fs.starfarer.campaign.rules.Memory;
import com.fs.starfarer.campaign.rules.Rules;
import com.fs.util.C;
import com.thoughtworks.xstream.converters.reflection.SunUnsafeReflectionProvider;
import java.awt.Color;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.json.JSONArray;
import org.json.JSONObject;
import org.lwjgl.util.vector.Vector2f;

/**
 * Full-table RC9 native dispatch & real GAProjectZiggurat / ZigguratCMD / oO0o renderer probe
 * covering all 33 approved rules.csv#gaPZ keys and verifying all 25 held keys remain unchanged.
 */
public final class VerifyGaPzRc9 {
    private static final String PICK = "DialogOptionSelected";
    private static final String GREET = "PickGreeting";
    private static final String OPEN = "OpenInteractionDialog";
    private static final String COMM = "OpenCommLink";
    private static final String POPULATE = "PopulateOptions";
    private static final Pattern VARIABLE = Pattern.compile("\\$[A-Za-z0-9_]+(?:\\.[A-Za-z0-9_]+)*");

    private static final List<String> TRACE = new ArrayList<>();
    private static final Map<String, Object> DISPLAYS = new LinkedHashMap<>();
    private static final Map<String, List<String>> HIGHLIGHT_SPANS = new LinkedHashMap<>();
    private static final Set<String> HIT_RULES = new TreeSet<>();

    private static Method bestMethod;
    private static Method allMethod;
    private static RulesAPI tokenEngine;
    private static Class<?> rendererClass;
    private static Method rendererMatchMethod;

    static void check(boolean ok, String msg) {
        if (!ok) throw new AssertionError(msg);
    }

    static void eq(Object a, Object b, String msg) {
        if (!Objects.equals(a, b)) {
            throw new AssertionError(msg + ": actual=" + a + " != expected=" + b);
        }
    }

    static List<String> renderHighlightSpans(String body, String... words) throws Exception {
        var r = rendererClass.getConstructor().newInstance();
        var fText = rendererClass.getDeclaredField("õo0000");
        fText.setAccessible(true);
        fText.set(r, body);
        var fMask = rendererClass.getDeclaredField("if.new");
        fMask.setAccessible(true);
        rendererMatchMethod.invoke(r, (Object) words);
        boolean[] mask = (boolean[]) fMask.get(r);
        List<String> spans = new ArrayList<>();
        for (int i = 0; i < body.length();) {
            if (!mask[i]) { i++; continue; }
            int j = i + 1;
            while (j < body.length() && mask[j]) j++;
            spans.add(body.substring(i, j));
            i = j;
        }
        return spans;
    }

    static final class TestMission extends GAProjectZiggurat {
        void seedFields(
                PersonAPI baird, PersonAPI callisto, PersonAPI gargoyle, PersonAPI arroyo, PersonAPI culannAdmin,
                MarketAPI culann, MarketAPI donn, StarSystemAPI relaySystem, SectorEntityToken relay,
                PlanetAPI baseRuins, SectorEntityToken hamatsu) {
            this.baird = baird;
            this.callisto = callisto;
            this.gargoyle = gargoyle;
            this.arroyo = arroyo;
            this.culannAdmin = culannAdmin;
            this.culann = culann;
            this.donn = donn;
            this.relaySystem = relaySystem;
            this.relay = relay;
            this.baseRuins = baseRuins;
            try {
                var hf = GAProjectZiggurat.class.getDeclaredField("hamatsu");
                hf.setAccessible(true);
                hf.set(this, hamatsu);
            } catch (ReflectiveOperationException e) {
                throw new RuntimeException(e);
            }
            this.culannBribe = 25000;
            this.paymentForCommFakes = 12000;
            this.paymentForCommFakesHigh = 50000;
            this.rkTithe = 100000;
            setStartingStage(Stage.GET_KELISE_LEAD);
            setCurrentStage(Stage.GET_KELISE_LEAD, null, null);
            Global.getSector().getMemoryWithoutUpdate().set("$gaPZ_ref", this, 0);
            Global.getSector().getMemoryWithoutUpdate().set("$gaPZ_inProgress", true, 0);
        }

        void forceStage(Stage st) {
            setCurrentStage(st, null, null);
        }

        @Override
        public boolean callAction(String action, String ruleId, InteractionDialogAPI dialog, List<Token> params, Map<String, MemoryAPI> mem) {
            if ("makeArroyoImportant".equals(action) || "makeCulannAdminImportant".equals(action)) {
                TRACE.add("mission-call:" + action);
                return true;
            }
            if ("updateData".equals(action)) {
                boolean ok = super.callAction(action, ruleId, dialog, params, mem);
                TRACE.add("mission-call:updateData:" + getCurrentStage());
                return ok;
            }
            if ("updateStage".equals(action)) {
                boolean ok = super.callAction(action, ruleId, dialog, params, mem);
                TRACE.add("mission-call:updateStage:" + getCurrentStage());
                return ok;
            }
            if ("makeUnimportant".equals(action)) {
                TRACE.add("mission-call:makeUnimportant");
                return true;
            }
            return super.callAction(action, ruleId, dialog, params, mem);
        }
    }

    static FactionAPI makeFaction(String id, String prefix, String disp, String dispArt, String longName, String longArt) {
        var rel = VerifyAddTextSmall.proxy(RelationshipAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getRel" -> 0f;
            case "isAtWorst" -> true;
            case "isAtBest" -> false;
            default -> throw new AssertionError("unmodeled rel " + m);
        });
        return VerifyAddTextSmall.proxy(FactionAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getId" -> id;
            case "getEntityNamePrefix" -> prefix;
            case "getDisplayName" -> disp;
            case "getDisplayNameIsOrAre" -> "is";
            case "getDisplayNameWithArticle" -> dispArt;
            case "getDisplayNameLong" -> longName;
            case "getDisplayNameLongWithArticle" -> longArt;
            case "getPersonNamePrefixAOrAn" -> "a";
            case "getRelationship" -> 0f;
            case "getRelToPlayer" -> rel;
            case "isPlayerFaction" -> "player".equals(id);
            case "isHostileTo" -> false;
            case "getBarSound" -> "bar_ambience";
            case "getCustomBoolean", "isNeutralFaction" -> false;
            case "getCustomFloat" -> 1f;
            case "getApproximateMaxFPPerFleet" -> 100f;
            case "getCustomString" -> null;
            case "getMemoryWithoutUpdate", "getMemory" -> new Memory();
            default -> throw new AssertionError("unmodeled faction " + id + " " + m);
        });
    }

    static PersonAPI makePerson(String id, String first, String last, FullName.Gender gender, String rank, String post, FactionAPI faction) {
        var mem = new Memory();
        var name = new FullName(first, last, gender);
        return VerifyAddTextSmall.proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getId" -> id;
            case "getMemoryWithoutUpdate", "getMemory" -> mem;
            case "getName" -> name;
            case "getNameString" -> name.getFullName();
            case "isMale" -> gender == FullName.Gender.MALE;
            case "getRank" -> rank;
            case "getPost" -> post;
            case "getPostId" -> post;
            case "getFaction" -> faction;
            case "getMarket" -> null;
            case "hasTag" -> false;
            case "getTags" -> Set.of();
            case "setImportance", "setImportanceAndVoice", "addTag", "setFaction" -> null;
            default -> throw new AssertionError("unmodeled person " + id + " " + m);
        });
    }

    interface RuleDialogPlugin extends InteractionDialogPlugin, RuleBasedDialog {}

    static final class World {
        final Map<String, MemoryAPI> mem = new LinkedHashMap<>();
        final MemoryAPI global = new Memory();
        final MemoryAPI local = new Memory();
        final MemoryAPI entityMem = new Memory();
        final MemoryAPI playerMem = new Memory();
        final MemoryAPI marketMem = new Memory();
        final MemoryAPI factionMem = new Memory();
        final MemoryAPI personMem = new Memory();
        final MemoryAPI personFactionMem = new Memory();

        final MutableValue credits = new MutableValue(500000f);
        final List<FleetMemberAPI> playerShips = new ArrayList<>();
        final List<FleetMemberAPI> otherShips = new ArrayList<>();
        final List<String> paras = new ArrayList<>();
        final List<String> optionsOrder = new ArrayList<>();
        final Map<String, String> optionCaptions = new LinkedHashMap<>();
        final Map<String, String> optionTooltips = new LinkedHashMap<>();

        boolean inSmallFont = false;
        String currentRuleId = null;
        String activeTopRuleId = null;
        String pendingBestTextRule = null;
        String currentTargetId = "station_galatia_academy";
        String currentCustomType = null;
        boolean targetIsFleet = false;
        boolean targetHasMarket = false;
        PersonAPI activePerson = null;
        MarketAPI currentMarket = null;
        FactionAPI currentFaction = null;
        StarSystemAPI currentSystem = null;
        InteractionDialogAPI dialog;
        TestMission mission;

        final FactionAPI hegemony = makeFaction(Factions.HEGEMONY, "Hegemony", "Hegemony", "the Hegemony", "Hegemony", "the Hegemony");
        final FactionAPI tritachyon = makeFaction(Factions.TRITACHYON, "Tri-Tachyon", "Tri-Tachyon", "Tri-Tachyon", "Tri-Tachyon Corporation", "the Tri-Tachyon Corporation");
        final FactionAPI diktat = makeFaction(Factions.DIKTAT, "Diktat", "Sindrian Diktat", "the Sindrian Diktat", "Sindrian Diktat", "the Sindrian Diktat");
        final FactionAPI church = makeFaction(Factions.LUDDIC_CHURCH, "Luddic Church", "Luddic Church", "the Luddic Church", "Church of Galactic Redemption", "the Church of Galactic Redemption");
        final FactionAPI pirates = makeFaction(Factions.PIRATES, "pirate", "Pirates", "the Pirates", "Pirate", "the Pirates");
        final FactionAPI independent = makeFaction(Factions.INDEPENDENT, "independent", "Independent", "the Independents", "Independent", "the Independents");
        final FactionAPI playerFaction = makeFaction("player", "player", "Player", "the Player", "Player", "the Player");

        final PersonAPI baird = makePerson("baird", "Anahita", "Baird", FullName.Gender.FEMALE, "provost", "provost", independent);
        final PersonAPI arroyo = makePerson("arroyo", "Rayan", "Arroyo", FullName.Gender.MALE, "executive", "executive", tritachyon);
        final PersonAPI gargoyle = makePerson("gargoyle", "Gargoyle", "", FullName.Gender.MALE, "hacker", "hacker", independent);
        final PersonAPI callisto = makePerson("ibrahim", "Callisto", "Ibrahim", FullName.Gender.FEMALE, "captain", "captain", independent);
        final PersonAPI culannAdmin = makePerson("culann_admin", "Zara", "Vance", FullName.Gender.FEMALE, "administrator", Ranks.POST_ADMINISTRATOR, tritachyon);
        final PersonAPI ttOfficer = makePerson("tt_off", "Lira", "Kerr", FullName.Gender.FEMALE, "commander", "commander", tritachyon);
        final PersonAPI diktatOfficer = makePerson("diktat_off", "Corvin", "Drax", FullName.Gender.MALE, "commander", "commander", diktat);
        final PersonAPI hegOfficer = makePerson("heg_off", "Marek", "Voss", FullName.Gender.MALE, "commander", "commander", hegemony);
        final PersonAPI rkOfficer = makePerson("rk_off", "Jude", "Vale", FullName.Gender.MALE, "knight", "knight", church);
        final PersonAPI pirateOfficer = makePerson("pirate_off", "Vex", "Crow", FullName.Gender.FEMALE, "boss", "baseCommander", pirates);
        final PersonAPI cotton = makePerson("cotton", "Livewell", "Cotton", FullName.Gender.MALE, "brother", "brother", church);

        final FleetMemberAPI zigMember;
        final FleetMemberAPI otherMember;
        final MarketAPI culannMarket;
        final MarketAPI donnMarket;
        final MarketAPI jangalaMarket;
        final StarSystemAPI relaySystem;
        final StarSystemAPI localSystem;
        final SectorEntityToken genericTarget;

        World() {
            for (String k : List.of("local", "entity", "global", "player", "market", "faction", "personFaction", "person", "target")) {
                mem.put(k, new Memory());
            }
            mem.put("global", global);
            mem.put("local", local);
            mem.put("entity", entityMem);
            mem.put("player", playerMem);
            mem.put("market", marketMem);
            mem.put("faction", factionMem);
            mem.put("person", personMem);
            mem.put("personFaction", personFactionMem);

            var zigHull = VerifyAddTextSmall.proxy(ShipHullSpecAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getBaseHullId" -> "ziggurat";
                case "getHullNameWithDashClass" -> "Ziggurat-class";
                default -> throw new AssertionError("unmodeled zigHull " + m);
            });
            var zigVar = VerifyAddTextSmall.proxy(ShipVariantAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getFullDesignationWithHullNameForShip" -> "TTS Xenorphica, Ziggurat-class";
                case "getHullSpec" -> zigHull;
                default -> throw new AssertionError("unmodeled zigVar " + m);
            });
            zigMember = VerifyAddTextSmall.proxy(FleetMemberAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getHullSpec" -> zigHull;
                case "getVariant" -> zigVar;
                case "getShipName" -> "TTS Xenorphica";
                case "isFighterWing" -> false;
                case "equals" -> p == a[0];
                case "hashCode" -> System.identityHashCode(p);
                default -> throw new AssertionError("unmodeled zigMember " + m);
            });
            var otherHull = VerifyAddTextSmall.proxy(ShipHullSpecAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getBaseHullId" -> "hammerhead";
                default -> throw new AssertionError("unmodeled otherHull " + m);
            });
            otherMember = VerifyAddTextSmall.proxy(FleetMemberAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getHullSpec" -> otherHull;
                case "isFighterWing" -> false;
                case "equals" -> p == a[0];
                case "hashCode" -> System.identityHashCode(p);
                default -> throw new AssertionError("unmodeled otherMember " + m);
            });
            playerShips.add(zigMember);
            playerShips.add(otherMember);

            var playerFleetData = VerifyAddTextSmall.proxy(FleetDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getMembersListCopy" -> new ArrayList<>(playerShips);
                case "removeFleetMember" -> {
                    playerShips.remove((FleetMemberAPI) a[0]);
                    TRACE.add("playerFleet.remove:" + ((FleetMemberAPI) a[0]).getShipName());
                    yield null;
                }
                default -> throw new AssertionError("unmodeled playerFleetData " + m);
            });
            var otherFleetData = VerifyAddTextSmall.proxy(FleetDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getMembersListCopy" -> new ArrayList<>(otherShips);
                case "addFleetMember" -> {
                    if (a[0] instanceof FleetMemberAPI fm) {
                        otherShips.add(fm);
                        TRACE.add("otherFleet.add:" + fm.getShipName());
                    }
                    yield null;
                }
                default -> throw new AssertionError("unmodeled otherFleetData " + m);
            });
            var cargo = VerifyAddTextSmall.proxy(CargoAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getCredits" -> credits;
                case "getCommodityQuantity", "getQuantity" -> 0f;
                case "getNumFighters", "getNumWeapons" -> 0;
                default -> throw new AssertionError("unmodeled cargo " + m);
            });

            localSystem = VerifyAddTextSmall.proxy(StarSystemAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getBaseName" -> "Galatia";
                case "getNameWithNoType" -> "Galatia";
                case "getFleets" -> List.of();
                default -> throw new AssertionError("unmodeled localSystem " + m);
            });
            relaySystem = VerifyAddTextSmall.proxy(StarSystemAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getBaseName" -> "Duzahk";
                case "getNameWithNoType" -> "Duzahk";
                case "getNameWithLowercaseTypeShort" -> "Duzahk star system";
                default -> throw new AssertionError("unmodeled relaySystem " + m);
            });
            currentSystem = localSystem;

            var playerFleet = VerifyAddTextSmall.proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getFleetData" -> playerFleetData;
                case "getCargo" -> cargo;
                case "getContainingLocation" -> currentSystem;
                case "getLocation" -> new Vector2f(0f, 0f);
                case "getLocationInHyperspace" -> new Vector2f(0f, 0f);
                case "getBattle" -> null;
                case "getMemoryWithoutUpdate", "getMemory" -> playerMem;
                case "getFaction" -> playerFaction;
                case "getName" -> "Player Fleet";
                case "isValidPlayerFleet" -> true;
                default -> throw new AssertionError("unmodeled playerFleet " + m);
            });

            var marketMemory = new Memory();
            culannMarket = VerifyAddTextSmall.proxy(MarketAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "culann";
                case "getName" -> "Culann";
                case "getFaction" -> tritachyon;
                case "getMemoryWithoutUpdate", "getMemory" -> marketMemory;
                case "getLocationInHyperspace" -> new Vector2f(10f, 10f);
                case "getStarSystem" -> localSystem;
                case "getContainingLocation" -> localSystem;
                case "getPlanetEntity" -> null;
                case "isPlanetConditionMarketOnly", "isPlayerOwned" -> false;
                default -> throw new AssertionError("unmodeled culannMarket " + m);
            });
            donnMarket = VerifyAddTextSmall.proxy(MarketAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "donn";
                case "getName" -> "Donn";
                case "getFaction" -> pirates;
                case "getMemoryWithoutUpdate", "getMemory" -> marketMemory;
                default -> throw new AssertionError("unmodeled donnMarket " + m);
            });
            jangalaMarket = VerifyAddTextSmall.proxy(MarketAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "jangala";
                case "getName" -> "Jangala";
                case "getFaction" -> hegemony;
                case "getMemoryWithoutUpdate", "getMemory" -> marketMemory;
                case "getPlanetEntity" -> null;
                case "isPlanetConditionMarketOnly", "isPlayerOwned" -> false;
                default -> throw new AssertionError("unmodeled jangalaMarket " + m);
            });
            currentMarket = jangalaMarket;
            currentFaction = hegemony;

            var labelProxy = VerifyAddTextSmall.proxy(com.fs.starfarer.api.ui.LabelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "setHighlightColors", "setHighlight" -> null;
                default -> throw new AssertionError("unmodeled label " + m);
            });
            var textPanel = VerifyAddTextSmall.proxy(TextPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "addParagraph" -> {
                    String txt = (String) a[0];
                    paras.add(txt);
                    if (pendingBestTextRule != null) {
                        if (pendingBestTextRule.startsWith("gaPZ")) {
                            DISPLAYS.put(pendingBestTextRule + "$text", txt);
                        }
                        pendingBestTextRule = null;
                    } else if (activeTopRuleId != null && activeTopRuleId.startsWith("gaPZ")) {
                        if (inSmallFont && activeTopRuleId.equals("gaPZ_cottonLight")) {
                            DISPLAYS.put(activeTopRuleId + "$script:AddTextSmall", txt);
                        } else if (!inSmallFont && activeTopRuleId.equals("gaPZ_cotton")) {
                            DISPLAYS.put(activeTopRuleId + "$script:AddText", txt);
                        }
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
                case "setHighlightColorsInLastPara" -> { TRACE.add("hlColors"); yield null; }
                case "highlightInLastPara" -> {
                    String[] toks = (a.length == 2 && a[0] instanceof Color) ? (String[]) a[1] : (String[]) a[0];
                    String last = paras.get(paras.size() - 1);
                    List<String> nonEmpty = new ArrayList<>();
                    for (String t : toks) {
                        if (t != null && !t.isEmpty()) nonEmpty.add(t);
                    }
                    if (!nonEmpty.isEmpty() && currentRuleId != null && currentRuleId.startsWith("gaPZ")) {
                        // Run real RC9 renderer highlight matcher!
                        try {
                            List<String> spans = renderHighlightSpans(last, nonEmpty.toArray(String[]::new));
                            String hlKey = inSmallFont ? (currentRuleId + ":small") : currentRuleId;
                            HIGHLIGHT_SPANS.put(hlKey, spans);
                            TRACE.add("hlRenderedCount:" + hlKey + ":" + spans.size());
                        } catch (Exception ex) {
                            throw new RuntimeException(ex);
                        }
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
                case "setEnabled" -> { TRACE.add("setEnabled:" + a[0] + ":" + a[1]); yield null; }
                case "addOptionTooltipAppender" -> { TRACE.add("tooltipAppender:" + a[0]); yield null; }
                case "addOptionConfirmation" -> { TRACE.add("optConfirm:" + a[0]); yield null; }
                case "setStoryOptionParams" -> { TRACE.add("storyOptParams:" + a[0]); yield null; }
                case "setShortcut" -> { TRACE.add("shortcut:" + a[0]); yield null; }
                default -> throw new AssertionError("unmodeled optionPanel " + m);
            });
            var visualPanel = VerifyAddTextSmall.proxy(VisualPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "showPersonInfo" -> { TRACE.add("showPersonInfo:" + ((PersonAPI) a[0]).getId()); yield null; }
                case "showImageVisual", "showImagePortion" -> { TRACE.add("showImageVisual"); yield null; }
                case "saveCurrentVisual" -> { TRACE.add("saveCurrentVisual"); yield null; }
                case "restoreSavedVisual" -> { TRACE.add("restoreSavedVisual"); yield null; }
                case "showFleetInfo" -> { TRACE.add("showFleetInfo"); yield null; }
                case "showPlanetInfo" -> { TRACE.add("showPlanetInfo"); yield null; }
                default -> throw new AssertionError("unmodeled visualPanel " + m);
            });

            var targetInvocationHandler = new java.lang.reflect.InvocationHandler() {
                @Override
                public Object invoke(Object proxy, Method m, Object[] a) {
                    return switch (m.getName()) {
                        case "getId" -> currentTargetId;
                        case "getName" -> targetIsFleet ? "Target Fleet" : currentTargetId;
                        case "getNameWithFactionKeepCase" -> "Target Fleet";
                        case "getCustomEntityType" -> currentCustomType;
                        case "getCustomInteractionDialogImageVisual", "getCustomEntitySpec", "getOrbitFocus" -> null;
                        case "getMemoryWithoutUpdate", "getMemory" -> entityMem;
                        case "getActivePerson" -> activePerson;
                        case "setActivePerson" -> {
                            activePerson = (PersonAPI) a[0];
                            TRACE.add("setActivePerson:" + (activePerson == null ? "null" : activePerson.getId()));
                            yield null;
                        }
                        case "getCommander" -> activePerson;
                        case "getMarket" -> targetHasMarket ? currentMarket : null;
                        case "getFaction" -> currentFaction;
                        case "getContainingLocation" -> currentSystem;
                        case "getStarSystem" -> currentSystem;
                        case "getLocation" -> new Vector2f(0f, 0f);
                        case "getFleetData" -> otherFleetData;
                        case "getBattle" -> null;
                        case "getAI" -> null;
                        case "isHostileTo", "hasTag", "isInHyperspace" -> false;
                        case "getTags" -> Set.of();
                        case "getLocationInHyperspace" -> new Vector2f(0f, 0f);
                        case "clearAssignments", "addAssignment", "setActionTextOverride", "removeScriptsOfClass" -> null;
                        default -> throw new AssertionError("unmodeled target " + m);
                    };
                }
            };
            genericTarget = (SectorEntityToken) Proxy.newProxyInstance(
                    CampaignFleetAPI.class.getClassLoader(),
                    new Class<?>[] {CampaignFleetAPI.class},
                    targetInvocationHandler);

            var plugin = (RuleDialogPlugin) Proxy.newProxyInstance(
                    RuleDialogPlugin.class.getClassLoader(),
                    new Class<?>[] {RuleDialogPlugin.class},
                    (p, m, a) -> switch (m.getName()) {
                        case "notifyActivePersonChanged" -> { TRACE.add("notifyActivePersonChanged"); yield null; }
                        case "updateMemory" -> { TRACE.add("updateMemory"); yield null; }
                        case "setActiveMission" -> { TRACE.add("setActiveMission"); yield null; }
                        default -> throw new AssertionError("unmodeled plugin " + m);
                    });

            dialog = VerifyAddTextSmall.proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getTextPanel" -> textPanel;
                case "getOptionPanel" -> optionPanel;
                case "getVisualPanel" -> visualPanel;
                case "getInteractionTarget" -> genericTarget;
                case "getPlugin" -> plugin;
                case "setPlugin" -> { TRACE.add("dialog.setPlugin"); yield null; }
                case "setPromptText" -> { TRACE.add("dialog.setPromptText"); yield null; }
                case "makeStoryOption" -> { TRACE.add("dialog.makeStoryOption:" + a[0] + ":" + a[1]); yield null; }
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
                case "performTokenReplacement" -> replaceTokens((String) a[0], (String) a[1]);
                default -> throw new AssertionError("unmodeled rulesApi " + m);
            });

            var charData = VerifyAddTextSmall.proxy(CharacterDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getName" -> "Alex Mercer";
                case "getPerson" -> makePerson("player", "Alex", "Mercer", FullName.Gender.MALE, "captain", "captain", independent);
                case "getHonorific" -> "Sir";
                case "getMemoryWithoutUpdate", "getMemory" -> playerMem;
                default -> throw new AssertionError("unmodeled charData " + m);
            });
            var playerStats = VerifyAddTextSmall.proxy(MutableCharacterStatsAPI.class, (p, m, a) -> switch (m.getName()) {
                case "addStoryPoints" -> { TRACE.add("addStoryPoints:" + a[0]); yield null; }
                case "getStoryPoints" -> 5;
                default -> throw new AssertionError("unmodeled playerStats " + m);
            });
            var intelMgr = VerifyAddTextSmall.proxy(IntelManagerAPI.class, (p, m, a) -> switch (m.getName()) {
                case "hasIntelOfClass", "isPlayerInRangeOfCommRelay" -> false;
                case "getIntel" -> List.<IntelInfoPlugin>of();
                case "getFirstIntel" -> null;
                case "addIntel", "addIntelToTextPanel" -> { TRACE.add("intel:" + m.getName()); yield null; }
                default -> throw new AssertionError("unmodeled intelMgr " + m);
            });
            var economy = VerifyAddTextSmall.proxy(EconomyAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getMarket" -> switch ((String) a[0]) {
                    case "culann" -> culannMarket;
                    case "donn" -> donnMarket;
                    case "jangala" -> jangalaMarket;
                    default -> null;
                };
                default -> throw new AssertionError("unmodeled economy " + m);
            });
            var importantPeople = VerifyAddTextSmall.proxy(ImportantPeopleAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getPerson" -> switch ((String) a[0]) {
                    case "baird" -> baird;
                    case "arroyo" -> arroyo;
                    case "gargoyle" -> gargoyle;
                    case "ibrahim" -> callisto;
                    case "cotton" -> cotton;
                    default -> null;
                };
                case "getData" -> {
                    String pid = (String) a[0];
                    PersonAPI personObj = switch (pid) {
                        case "baird" -> baird;
                        case "arroyo" -> arroyo;
                        case "gargoyle" -> gargoyle;
                        case "ibrahim" -> callisto;
                        case "cotton" -> cotton;
                        default -> null;
                    };
                    if (personObj == null) yield null;
                    yield VerifyAddTextSmall.proxy(ImportantPeopleAPI.PersonDataAPI.class, (p2, m2, a2) -> switch (m2.getName()) {
                        case "getPerson" -> personObj;
                        default -> throw new AssertionError("unmodeled PersonData " + m2);
                    });
                }
                default -> throw new AssertionError("unmodeled importantPeople " + m);
            });
            var genericPlugins = VerifyAddTextSmall.proxy(GenericPluginManagerAPI.class, (p, m, a) -> switch (m.getName()) {
                case "pickPlugin" -> null;
                default -> throw new AssertionError("unmodeled genericPlugins " + m);
            });
            var listenerMgr = VerifyAddTextSmall.proxy(ListenerManagerAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getListeners" -> List.of();
                case "addListener", "removeListener" -> null;
                default -> throw new AssertionError("unmodeled listenerMgr " + m);
            });
            var clock = VerifyAddTextSmall.proxy(CampaignClockAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getTimestamp" -> 123456L;
                case "getMonth", "getDay" -> 1;
                case "getCycle" -> 206;
                case "convertToDays" -> 1f;
                default -> throw new AssertionError("unmodeled clock " + m);
            });
            var soundPlayer = VerifyAddTextSmall.proxy(SoundPlayerAPI.class, (p, m, a) -> switch (m.getName()) {
                case "playUILoop", "playSound", "restartCurrentMusic" -> null;
                default -> throw new AssertionError("unmodeled sound " + m);
            });
            var campaignUi = VerifyAddTextSmall.proxy(CampaignUIAPI.class, (p, m, a) -> switch (m.getName()) {
                case "suppressMusic" -> null;
                default -> throw new AssertionError("unmodeled campaignUI " + m);
            });

            var persistentData = new LinkedHashMap<String, Object>();
            Global.setSector(VerifyAddTextSmall.proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getRules" -> rulesApi;
                case "getMemoryWithoutUpdate", "getMemory" -> global;
                case "getPlayerMemoryWithoutUpdate" -> playerMem;
                case "getPersistentData" -> persistentData;
                case "getCharacterData" -> charData;
                case "getPlayerPerson" -> charData.getPerson();
                case "getPlayerStats" -> playerStats;
                case "getPlayerFleet" -> playerFleet;
                case "getPlayerFaction" -> playerFaction;
                case "getAllFactions" -> List.of(hegemony, tritachyon, diktat, church, pirates, independent, playerFaction);
                case "getIntelManager" -> intelMgr;
                case "getEconomy" -> economy;
                case "getImportantPeople" -> importantPeople;
                case "getGenericPlugins" -> genericPlugins;
                case "getListenerManager" -> listenerMgr;
                case "getClock" -> clock;
                case "getCampaignUI" -> campaignUi;
                case "getFaction" -> switch ((String) a[0]) {
                    case Factions.HEGEMONY -> hegemony;
                    case Factions.TRITACHYON -> tritachyon;
                    case Factions.DIKTAT -> diktat;
                    case Factions.LUDDIC_CHURCH -> church;
                    case Factions.PIRATES -> pirates;
                    default -> independent;
                };
                case "hasTransientScript" -> false;
                case "addTransientScript" -> { TRACE.add("addTransientScript:" + a[0].getClass().getSimpleName()); yield null; }
                case "adjustPlayerReputation" -> {
                    var env = (RepActionEnvelope) a[0];
                    TRACE.add("adjustRep:" + env.action + ":" + a[1]);
                    yield new com.fs.starfarer.api.campaign.ReputationActionResponsePlugin.ReputationAdjustmentResult(0f);
                }
                case "getScripts" -> List.of();
                case "genUID" -> "uid-1";
                case "addScript" -> { TRACE.add("sector.addScript:" + a[0].getClass().getSimpleName()); yield null; }
                case "getHyperspace" -> VerifyAddTextSmall.proxy(LocationAPI.class, (p2, m2, a2) -> switch (m2.getName()) {
                    case "createToken" -> genericTarget;
                    default -> throw new AssertionError("unmodeled hyperspace " + m2);
                });
                default -> throw new AssertionError("unmodeled sector " + m);
            }));
            Global.setSoundPlayer(soundPlayer);

            var baseRuins = VerifyAddTextSmall.proxy(PlanetAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "base_ruins_planet";
                case "getStarSystem" -> relaySystem;
                default -> throw new AssertionError("unmodeled baseRuins " + m);
            });
            var relay = VerifyAddTextSmall.proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "gaPZ_relay_probe";
                default -> throw new AssertionError("unmodeled relay " + m);
            });
            var hamatsu = VerifyAddTextSmall.proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "hamatsu_wreck";
                default -> throw new AssertionError("unmodeled hamatsu " + m);
            });
            mission = new TestMission();
            mission.seedFields(baird, callisto, gargoyle, arroyo, culannAdmin, culannMarket, donnMarket, relaySystem, relay, baseRuins, hamatsu);
            mission.callAction("updateData", null, dialog, null, mem);
        }

        String replaceTokens(String ruleId, String input) {
            if (input == null || !input.contains("$")) return input;
            var map = new LinkedHashMap<String, String>();
            map.putAll(tokenEngine.getTokenReplacements(ruleId, genericTarget, mem));
            for (var scopeEntry : mem.entrySet()) {
                String ns = scopeEntry.getKey();
                MemoryAPI m = scopeEntry.getValue();
                for (String key : m.getKeys()) {
                    Object v = m.get(key);
                    if (v != null && !(v instanceof DelayedFleetEncounter) && !(v instanceof FleetMemberAPI)) {
                        String val = String.valueOf(v);
                        if ("local".equals(ns)) {
                            map.put(key, val);
                        } else {
                            map.put("$" + ns + "." + key.substring(1), val);
                        }
                    }
                }
            }
            // Also expose $rank/$Rank and $post/$Post matching activePerson
            if (activePerson != null) {
                map.put("$rank", activePerson.getRank().toLowerCase());
                map.put("$Rank", Misc.ucFirst(activePerson.getRank()));
                map.put("$post", activePerson.getPost().toLowerCase());
                map.put("$Post", Misc.ucFirst(activePerson.getPost()));
            }
            return VARIABLE.matcher(input).replaceAll(mr -> Matcher.quoteReplacement(map.getOrDefault(mr.group(), mr.group())));
        }

        void resetDialogueScope() {
            local.clear();
            entityMem.clear();
            targetIsFleet = false;
            targetHasMarket = false;
            currentCustomType = null;
            activePerson = null;
            inSmallFont = false;
            pendingBestTextRule = null;
            currentRuleId = null;
        }

        RuleAPI runTrigger(String trigger, String expectedRule) throws Exception {
            var hit = (RuleAPI) bestMethod.invoke(null, null, trigger, dialog, mem);
            check(hit != null, "Expected hit for trigger " + trigger + " (expected " + expectedRule + ")");
            if (expectedRule != null) {
                eq(hit.getId(), expectedRule, "Winner for " + trigger);
            }
            executeRule(hit);
            return hit;
        }

        RuleAPI pickOption(String optionId, String expectedRule) throws Exception {
            local.set("$option", optionId, 0);
            return runTrigger(PICK, expectedRule);
        }

        void executeRule(RuleAPI hit) {
            String rid = hit.getId();
            currentRuleId = rid;
            HIT_RULES.add(rid);
            TRACE.add("execRule:" + rid);
            String txt = hit.pickText();
            if (txt != null && !txt.isEmpty()) {
                String rendered = replaceTokens(rid, txt);
                paras.add(rendered);
                if (rid.startsWith("gaPZ")) {
                    DISPLAYS.put(rid + "$text", rendered);
                }
                TRACE.add("ruleText:" + rid);
            }
            activeTopRuleId = rid;
            hit.runScript(dialog, mem);
            activeTopRuleId = null;
            List<com.fs.starfarer.api.campaign.rules.Option> opts = hit.getOptions();
            if (opts != null && !opts.isEmpty()) {
                List<String> renderedOpts = new ArrayList<>();
                for (var opt : opts) {
                    String cap = replaceTokens(rid, opt.text);
                    optionsOrder.add(opt.id);
                    optionCaptions.put(opt.id, cap);
                    renderedOpts.add(opt.id + ":" + cap);
                    TRACE.add("ruleOpt:" + rid + ":" + opt.id);
                }
                if (rid.startsWith("gaPZ")) {
                    DISPLAYS.put(rid + "$options", renderedOpts);
                }
            }
        }
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 5, "usage: VerifyGaPzRc9 <mode> <root> <traceOut> <obfJar> <apiJar>");
        String mode = args[0];
        Path root = Path.of(args[1]).toAbsolutePath();
        Path traceOut = Path.of(args[2]).toAbsolutePath();

        // Confirm jars came from requested mode
        var rulesLoadedFrom = Path.of(Rules.class.getProtectionDomain().getCodeSource().getLocation().toURI());
        check(Files.isSameFile(rulesLoadedFrom, Path.of(args[3])), "Rules class not loaded from expected obf jar: " + rulesLoadedFrom);
        var zigLoadedFrom = Path.of(GAProjectZiggurat.class.getProtectionDomain().getCodeSource().getLocation().toURI());
        check(Files.isSameFile(zigLoadedFrom, Path.of(args[4])), "GAProjectZiggurat not loaded from expected api jar: " + zigLoadedFrom);

        rendererClass = Class.forName("com.fs.starfarer.ui.oO0o").getMethod("getRenderer").getReturnType();
        rendererMatchMethod = rendererClass.getMethod("o00000", String[].class);

        var sprite = VerifyAddTextSmall.proxy(com.fs.starfarer.api.graphics.SpriteAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getWidth", "getHeight" -> 100f;
            default -> throw new AssertionError("unmodeled sprite " + m);
        });
        VerifyAddTextSmall.bootParser();
        Global.setSettings(VerifyAddTextSmall.proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "isDevMode", "getBoolean", "fileExistsInCommon" -> false;
            case "isInGame", "isInCampaignState" -> true;
            case "getMissionSpec" -> null;
            case "getAllBarEventSpecs" -> List.of();
            case "getSpriteName" -> "fixture_sprite";
            case "getSprite" -> sprite;
            case "getFloat" -> 1f;
            case "getBonusXP" -> 0f;
            case "getInt" -> 1;
            case "getColor" -> new Color(255, 200, 0);
            case "getCodeFor" -> 1;
            case "getCurrentState" -> com.fs.starfarer.api.GameState.CAMPAIGN;
            case "getSpec" -> {
                var s = (SalvageEntityGenDataSpec) new SunUnsafeReflectionProvider().newInstance(SalvageEntityGenDataSpec.class);
                s.setProbDefenders(0f);
                s.setProbStation(0f);
                yield s;
            }
            default -> throw new AssertionError("unmodeled settings " + m);
        }));

        Global.setFactory(VerifyAddTextSmall.proxy(com.fs.starfarer.api.FactoryAPI.class, (p, m, a) -> switch (m.getName()) {
            case "createCargo" -> VerifyAddTextSmall.proxy(CargoAPI.class, (p2, m2, a2) -> switch (m2.getName()) {
                case "sort", "clear" -> null;
                case "getStacksCopy" -> List.of();
                default -> throw new AssertionError("unmodeled mission cargo " + m2);
            });
            default -> throw new AssertionError("unmodeled factory " + m);
        }));

        var unlockField = com.fs.starfarer.api.impl.SharedUnlockData.class.getDeclaredField("instance");
        unlockField.setAccessible(true);
        unlockField.set(null, new com.fs.starfarer.api.impl.SharedUnlockData() {
            @Override public boolean reportPlayerAwareOfIllustration(String id, boolean save) { return false; }
            @Override public void saveIfNeeded() {}
        });

        var shell = (CampaignEngine) new SunUnsafeReflectionProvider().newInstance(CampaignEngine.class);
        tokenEngine = shell.getRules();
        tokenEngine.addTokenReplacementGenerator(new CoreRuleTokenReplacementGeneratorImpl());

        var w = new World();
        // Load all 10,627 rules from the isolated root
        var paths = Class.forName("com.fs.util.C");
        paths.getMethod("o00000", String.class, boolean.class, Object.class)
                .invoke(paths.getMethod("Object").invoke(null), root.toString(), false, null);
        Rules.class.getMethod("o00000", String.class, Class.forName("com.fs.starfarer.loading.ResourceLoaderState"))
                .invoke(null, "data/campaign/rules.csv", null);
        Rules.class.getField("super").set(null, new Random(0));
        bestMethod = Rules.class.getMethod("o00000", String.class, String.class, InteractionDialogAPI.class, Map.class);
        allMethod = Rules.class.getMethod("o00000", String.class, String.class, InteractionDialogAPI.class, Map.class);
        // Find getAllMatching vs getBestMatching reliably: inspect Rules.getAllMatching = o00000(String, String, InteractionDialogAPI, Map) or check Rules.class methods
        for (Method rm : Rules.class.getMethods()) {
            if (rm.getParameterCount() == 4
                    && rm.getParameterTypes()[0] == String.class
                    && rm.getParameterTypes()[1] == String.class
                    && rm.getParameterTypes()[2] == InteractionDialogAPI.class
                    && rm.getParameterTypes()[3] == Map.class) {
                if (rm.getReturnType() == RuleAPI.class) bestMethod = rm;
                if (rm.getReturnType() == List.class) allMethod = rm;
            }
        }
        check(bestMethod != null && allMethod != null, "Missing Rules matching methods");

        // === C1: Academy Intro & Gargoyle ===
        w.resetDialogueScope();
        w.currentTargetId = "station_galatia_academy";
        w.local.set("$id", "station_galatia_academy", 0);
        w.global.set("$gaKA_missionCompleted", true, 0);
        w.global.set("$gaFC_missionCompleted", true, 0);
        w.runTrigger(OPEN, "gaPZIntro");
        w.pickOption("gaPZ_introCont1", "gaPZIntro1");
        w.pickOption("gaPZ_introCont5", "gaPZIntro5");      // held
        w.pickOption("gaPZ_introCont6b", "gaPZIntro6b");    // held

        w.resetDialogueScope();
        w.activePerson = w.gargoyle;
        w.local.set("$isPerson", true, 0);
        w.local.set("$id", "gargoyle", 0);
        w.mission.forceStage(GAProjectZiggurat.Stage.GET_KELISE_LEAD);
        w.local.set("$askedAboutZig", true, 0);
        w.runTrigger(POPULATE, "gaPZAskGargoyleKelise");
        w.pickOption("gaPZ_gargKelise", "gaPZAskGargoyleKeliseSel");
        w.pickOption("gaPZ_gargKelise1", "gaPZAskGargoyleKeliseSel1"); // APPROVED #1

        // === C2 & C3: Arroyo Lead, Pirate Fakes (held), Return to Arroyo ===
        for (String opt : List.of("gaPZ_arroyoAskKelise2a", "gaPZ_arroyoAskKelise2b", "gaPZ_arroyoAskKelise2c")) {
            w.resetDialogueScope();
            w.activePerson = w.arroyo;
            w.local.set("$id", "arroyo", 0);
            w.mission.forceStage(GAProjectZiggurat.Stage.GET_KELISE_LEAD);
            w.pickOption(opt, opt.replace("gaPZ_arroyo", "gaPZ_arroyo")); // APPROVED #2, #3, #4
        }

        // C3 pirate fakes (all 7 held)
        w.resetDialogueScope();
        w.activePerson = w.pirateOfficer;
        w.currentFaction = w.pirates;
        w.mission.forceStage(GAProjectZiggurat.Stage.SELL_BLACKMAIL_MATERIAL);
        w.local.set("$isPerson", true, 0);
        w.local.set("$postId", "baseCommander", 0);
        w.personFactionMem.set("$id", "pirates", 0);
        w.mission.callAction("updateData", null, w.dialog, null, w.mem);
        w.pickOption("gaPZ_sellFakes", "gaPZ_sellFakes");
        w.pickOption("gaPZSellFakes1a", "gaPZSellFakes1a");
        w.pickOption("gaPZSellFakes1b", "gaPZSellFakes1b");
        w.pickOption("gaPZSellFakes2", "gaPZSellFakes2");
        w.pickOption("gaPZSellFakes3a", "gaPZSellFakes3a");
        w.pickOption("gaPZSellFakes3b", "gaPZSellFakes3b");
        w.pickOption("gaPZSellFakes3c", "gaPZSellFakes3c");

        // C2 return to Arroyo
        w.resetDialogueScope();
        w.activePerson = w.arroyo;
        w.currentFaction = w.tritachyon;
        w.local.set("$id", "arroyo", 0);
        w.mission.forceStage(GAProjectZiggurat.Stage.SOLD_BLACKMAIL_MATERIAL);
        w.runTrigger(GREET, "gaPZReturnToArroyo");       // APPROVED #5
        w.pickOption("gaPZ_returnArroyo3", "gaPZ_returnArroyo3"); // held
        w.pickOption("gaPZ_returnArroyo4", "gaPZ_returnArroyo4"); // APPROVED #6

        // === C4: Culann Bar Event & Admin ===
        w.resetDialogueScope();
        w.activePerson = w.culannAdmin;
        w.currentMarket = w.culannMarket;
        w.currentFaction = w.tritachyon;
        w.targetHasMarket = true;
        w.mission.forceStage(GAProjectZiggurat.Stage.GET_KELISE_LEAD);
        w.pickOption("gaPZ_keliseBarEvent1", "gaPZ_keliseBarEvent1"); // APPROVED #7
        w.local.set("$gaPZ_culannAdmin", true, 0);
        w.runTrigger(GREET, "gaPZTalkCulannAdmin");      // held
        w.pickOption("gaPZ_adminAstraia1", "gaPZ_adminAstraia1");     // held
        w.pickOption("gaPZ_adminAstraia3a", "gaPZ_adminAstraia3a");   // APPROVED #8 + Highlight
        w.pickOption("gaPZ_adminAstraia6", "gaPZ_adminAstraia6");     // held
        w.pickOption("gaPZ_adminAstraia7", "gaPZ_adminAstraia7");     // held

        // === C5: Rogue Knight & Church ===
        w.resetDialogueScope();
        w.targetIsFleet = true;
        w.activePerson = w.rkOfficer;
        w.currentFaction = w.church;
        w.entityMem.set("$gaPZ_rogueKnight", true, 0);
        w.runTrigger(COMM, "gaPZKnightOpenComm");
        w.pickOption("gaPZ_rkFollowPath", "gaPZ_rkFollowPath");       // APPROVED #9 + Highlight
        w.pickOption("gaPZ_rkAgree", "gaPZ_rkAgree");                 // held
        w.pickOption("gaPZ_lcReceived", "gaPZ_lcReceived");           // held

        // === C6, C7, C8, C9: Callisto, Hamatsu Wreck, Merc, Relay, Ruins, Baird ===
        w.resetDialogueScope();
        w.activePerson = w.callisto;
        w.currentFaction = w.independent;
        w.pickOption("gaPZ_calHamatsu4", "gaPZ_calHamatsu4");         // held
        w.pickOption("gaPZ_calHamatsu6", "gaPZ_calHamatsu6");         // APPROVED #10

        w.resetDialogueScope();
        w.targetIsFleet = true;
        w.activePerson = w.ttOfficer;
        w.currentFaction = w.tritachyon;
        w.entityMem.set("$gaPZ_ttMerc", true, 0);
        w.runTrigger(COMM, "gaPZmercOpenComm");                       // held

        w.resetDialogueScope();
        w.pickOption("gaPZ_investigateRelay3", "gaPZ_investigateRelay3"); // APPROVED #11
        w.pickOption("gaPZ_baseRuins4", "gaPZ_baseRuins4");           // APPROVED #12

        // Hamatsu wreck OpenInteractionDialog (both with and without metCallisto)
        w.resetDialogueScope();
        w.currentTargetId = "hamatsu_wreck";
        w.currentCustomType = "wreck";
        w.currentFaction = w.independent;
        w.local.set("$customType", "wreck", 0);
        w.local.set("$hamatsu", true, 0);
        w.entityMem.set("$customType", "wreck", 0);
        w.entityMem.set("$hamatsu", true, 0);
        w.global.set("$metCallisto", true, 0);
        w.runTrigger(OPEN, "gaPZ_hamatsuWreckOpen");                  // APPROVED #13

        w.resetDialogueScope();
        w.currentTargetId = "hamatsu_wreck";
        w.currentCustomType = "wreck";
        w.currentFaction = w.independent;
        w.local.set("$customType", "wreck", 0);
        w.local.set("$hamatsu", true, 0);
        w.entityMem.set("$customType", "wreck", 0);
        w.entityMem.set("$hamatsu", true, 0);
        w.global.unset("$metCallisto");
        w.runTrigger(OPEN, "gaPZ_hamatsuWreckOpenNIP");               // APPROVED #14

        w.resetDialogueScope();
        w.activePerson = w.baird;
        w.pickOption("gaPZ_return7", "gaPZ_return7");                 // APPROVED #15
        w.pickOption("gaPZ_tellBairdRuins2", "gaPZ_tellBairdRuins2"); // APPROVED #16

        // === C10: Hegemony Post-Encounter ===
        w.resetDialogueScope();
        w.targetIsFleet = true;
        w.activePerson = w.hegOfficer;
        w.currentFaction = w.hegemony;
        w.pickOption("gaPZ_heg2", "gaPZ_heg2");                       // APPROVED #17
        w.pickOption("gaPZ_hegHub1c", "gaPZ_hegHub1c");               // APPROVED #18
        w.pickOption("gaPZ_hegHub3", "gaPZ_hegHub3");                 // held
        w.pickOption("gaPZ_hegHubVanish2", "gaPZ_hegHubVanish2");     // held

        // === C11: Tri-Tachyon Post-Encounter ===
        w.resetDialogueScope();
        w.targetIsFleet = true;
        w.activePerson = w.ttOfficer;
        w.currentFaction = w.tritachyon;
        w.entityMem.set("$gaPZ_tritachyon", true, 0);
        w.runTrigger(COMM, "gaPZTriTachEncounterComm"); // fires GAPZTTInitial -> gaPZTriTachEncounterStandard (APPROVED #19)
        w.pickOption("gaPZ_ttHubSal", "gaPZ_ttHubSal");               // APPROVED #20
        w.pickOption("gaPZ_ttHubPayAccept", "gaPZ_ttHubPayAccept");   // APPROVED #21
        // Restore ziggurat for gaPZ_ttHubAccept & NoZig probe
        w.playerShips.clear();
        w.playerShips.add(w.zigMember);
        w.playerShips.add(w.otherMember);
        new ZigguratCMD().execute("test", w.dialog, List.of(new Token("updateData", Misc.TokenType.LITERAL)), w.mem);
        w.pickOption("gaPZ_ttHubAccept", "gaPZ_ttHubAccept");         // APPROVED #22 + Highlight

        // Held NoZig probe
        w.resetDialogueScope();
        w.targetIsFleet = true;
        w.activePerson = w.ttOfficer;
        w.currentFaction = w.tritachyon;
        w.playerShips.clear();
        w.playerShips.add(w.otherMember);
        w.entityMem.set("$gaPZ_tritachyon", true, 0);
        w.runTrigger(COMM, "gaPZTriTachEncounterComm"); // fires GAPZTTInitial -> gaPZTriTachEncounterNoZig (held)

        // === C12: Sindrian Diktat Post-Encounter & Second Encounter ===
        w.resetDialogueScope();
        w.targetIsFleet = true;
        w.activePerson = w.diktatOfficer;
        w.currentFaction = w.diktat;
        w.playerShips.clear();
        w.playerShips.add(w.zigMember);
        w.playerShips.add(w.otherMember);
        DelayedFleetEncounter dfe = GAPZPostEncounters.createSecondDiktatEncounter();
        check(dfe != null, "GAPZPostEncounters.createSecondDiktatEncounter returned null");
        w.entityMem.set("$gaPZ_secondDiktatEncounter", dfe, 0);
        w.entityMem.set("$gaPZ_diktat", true, 0);
        w.runTrigger(COMM, "gaPZDiktatEncounterComm"); // fires GAPZDiktatInitial -> gaPZDiktatEncounterStandard (APPROVED #23)

        // OnlyZig held probe
        w.playerShips.clear();
        w.playerShips.add(w.zigMember);
        w.entityMem.unset("$ignorePlayerCommRequests");
        w.runTrigger(COMM, "gaPZDiktatEncounterComm"); // fires gaPZDiktatEncounterOnlyZig
        w.pickOption("gaPZ_diktatEncounterOnlyZig2", "gaPZDiktatEncounterOnlyZig2"); // held changed_source

        // Diktat hub options (APPROVED #24..#29 + held Vanish1)
        w.playerShips.clear();
        w.playerShips.add(w.zigMember);
        w.playerShips.add(w.otherMember);
        new ZigguratCMD().execute("test", w.dialog, List.of(new Token("updateData", Misc.TokenType.LITERAL)), w.mem);
        w.pickOption("gaPZ_diktatComAccept", "gaPZ_diktatComAccept");                 // APPROVED #24
        w.pickOption("gaPZ_diktatComRefuse", "gaPZ_diktatComRefuse");                 // APPROVED #25
        w.pickOption("gaPZ_diktatComAcceptAfterRefuse", "gaPZ_diktatComAcceptAfterRefuse"); // APPROVED #26
        w.pickOption("gaPZ_diktatComComp", "gaPZ_diktatComComp");                     // APPROVED #27
        w.pickOption("gaPZ_diktatIfRefuse", "gaPZ_diktatIfRefuse");                   // APPROVED #28
        w.pickOption("gaPZ_diktatVanish1", "gaPZ_diktatVanish1");                     // held
        w.pickOption("gaPZ_diktatSurrender", "gaPZ_diktatSurrender");                 // APPROVED #29

        // Diktat second encounter (held)
        w.resetDialogueScope();
        w.targetIsFleet = true;
        w.activePerson = w.diktatOfficer;
        w.currentFaction = w.diktat;
        w.entityMem.set("$gaPZ_diktatSecond", true, 0);
        w.runTrigger(COMM, "gaPZDiktatEncounterComm2");                               // held
        w.pickOption("gaPZ_diktatSecondCont", "gaPZ_diktatSecondCont");               // held

        // === C13: Brother Cotton Bar & Tea (cross-cluster gaKA_cotton* + gaPZ_cotton* scripts & texts) ===
        w.resetDialogueScope();
        w.currentTargetId = "jangala";
        w.currentMarket = w.jangalaMarket;
        w.currentFaction = w.hegemony;
        w.targetHasMarket = true;
        w.local.set("$id", "jangala", 0);
        w.marketMem.set("$id", "jangala", 0);
        w.factionMem.set("$id", Factions.HEGEMONY, 0);
        w.global.set("$lpp_didJangalaProtest", true, 0);
        w.global.set("$gaPZ_brotherCottonEncounter", true, 0);
        w.pickOption("marketVisitBar", "gaPZ_cotton");                                // APPROVED #30 ($script)
        check(!w.global.getBoolean("$gaPZ_brotherCottonEncounter"), "gaPZ_cotton must unset global flag");

        // Cross-cluster cotton conversation
        w.activePerson = w.cotton;
        w.pickOption("gaPZ_cottonFollow", "gaKA_cotton2");
        w.pickOption("gaPZ_cottonEnter", "gaKA_cotton3");
        w.pickOption("gaPZ_cottonLight", "gaPZ_cottonLight");                         // APPROVED #31 ($script) & #32 ($text)
        check(w.playerMem.getBoolean("$gotBookOfLuddFromCotton"), "gaPZ_cottonLight must set gotBookOfLuddFromCotton");
        w.pickOption("gaPZ_cottonTeacup", "gaPZ_cottonTeacup");                       // APPROVED #33 ($text)

        // Verify Highlight spans in candidate vs stock/baseline
        check(HIGHLIGHT_SPANS.get("gaPZ_adminAstraia3a").equals(List.of("25,000")),
                "gaPZ_adminAstraia3a highlight spans: " + HIGHLIGHT_SPANS.get("gaPZ_adminAstraia3a"));
        check(HIGHLIGHT_SPANS.get("gaPZ_rkFollowPath").equals(List.of("100,000")),
                "gaPZ_rkFollowPath highlight spans: " + HIGHLIGHT_SPANS.get("gaPZ_rkFollowPath"));
        check(HIGHLIGHT_SPANS.get("gaPZ_ttHubAccept").equals(List.of("100,000")),
                "gaPZ_ttHubAccept highlight spans: " + HIGHLIGHT_SPANS.get("gaPZ_ttHubAccept"));

        Files.writeString(traceOut, new JSONArray(TRACE).toString(2) + "\n", StandardCharsets.UTF_8);
        var displaysJson = new JSONObject();
        for (var e : DISPLAYS.entrySet()) {
            displaysJson.put(e.getKey(), e.getValue());
        }
        Files.writeString(Path.of(traceOut + ".displays.json"), displaysJson.toString(2) + "\n", StandardCharsets.UTF_8);
        var hlJson = new JSONObject();
        for (var e : HIGHLIGHT_SPANS.entrySet()) {
            hlJson.put(e.getKey(), e.getValue());
        }
        Files.writeString(Path.of(traceOut + ".highlights.json"), hlJson.toString(2) + "\n", StandardCharsets.UTF_8);

        System.out.printf("OK [%s]: traceEvents=%d, hitRules=%d, gaPZDisplays=%d, highlightChecks=%d%n",
                mode, TRACE.size(), HIT_RULES.size(), DISPLAYS.size(), HIGHLIGHT_SPANS.size());
    }
}
