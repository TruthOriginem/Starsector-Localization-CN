import com.fs.starfarer.api.FactoryAPI;
import com.fs.starfarer.api.GameState;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.InteractionDialogImageVisual;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.CargoAPI;
import com.fs.starfarer.api.campaign.CharacterDataAPI;
import com.fs.starfarer.api.campaign.CustomCampaignEntityPlugin;
import com.fs.starfarer.api.campaign.FactionAPI;
import com.fs.starfarer.api.campaign.FleetDataAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.ReputationActionResponsePlugin.ReputationAdjustmentResult;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.StarSystemAPI;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.VisualPanelAPI;
import com.fs.starfarer.api.campaign.comm.IntelManagerAPI;
import com.fs.starfarer.api.campaign.econ.MarketAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.Option;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.characters.FullName;
import com.fs.starfarer.api.characters.FullName.Gender;
import com.fs.starfarer.api.characters.ImportantPeopleAPI;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.fleet.FleetMemberAPI;
import com.fs.starfarer.api.impl.campaign.CoreReputationPlugin.CustomRepImpact;
import com.fs.starfarer.api.impl.campaign.CoreReputationPlugin.RepActionEnvelope;
import com.fs.starfarer.api.impl.campaign.CoreRuleTokenReplacementGeneratorImpl;
import com.fs.starfarer.api.impl.campaign.RuleBasedInteractionDialogPluginImpl;
import com.fs.starfarer.api.impl.campaign.missions.academy.GADetectHyperspaceOddity;
import com.fs.starfarer.api.impl.campaign.missions.academy.GADetectHyperspaceOddity.Stage;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireAll;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.api.impl.campaign.world.NamelessRock;
import com.fs.starfarer.api.util.Misc.Token;
import com.fs.starfarer.api.util.MutableValue;
import com.fs.starfarer.campaign.rules.Memory;
import com.fs.starfarer.campaign.rules.Rules;
import com.fs.util.C;
import java.awt.Color;
import java.io.ByteArrayOutputStream;
import java.io.PrintStream;
import java.lang.reflect.Field;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.*;
import java.util.regex.Matcher;
import org.codehaus.janino.JavaSourceClassLoader;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Isolated RC9 native verification for the 8 Elek comms/intro rules:
 * positive controls for the 3 reachable rules and negative controls for
 * the 5 unreachable rules plus PickGreeting gating and parser rejection.
 */
public final class VerifyElekCommsNative {
    private static final String RULES_REL = "data/campaign/rules.csv";

    private static final String EN_REJECTED_OPT =
            "I'm $playerName, remember? I've found your sensor array on the Fringe.";
    private static final String EN_MET_COMMS_OPT =
            "I'm $playerName. I tried to contact you via comms...";
    private static final String EN_COMMS_START_OPT =
            "I found your modified sensor array on the Fringe...";
    private static final String EN_COMMS_START_B_OPT =
            "Elek. I found your sensor array. There were strange readings.";
    private static final String EN_CUT_COMMS = "Cut the comms";
    private static final String EN_ARRAY_FIRST_OPT =
            "I'm $playerName. I found your modified sensor array on the Fringe.";
    private static final String ZH_ARRAY_FIRST_OPT =
            "我是 $playerName，我在边缘星区找到了你那个改装过的传感器阵列。";

    private static final String GREETING_V1 =
            "The comms take a moment to connect.\n\n"
                    + "\"I'm very busy,\" says Elek. You can see the back of his head as he "
                    + "configures something on a secondary interface. \"TriOS, end comms.\" "
                    + "A pause. \"End. Comms. Stupid-\"\n\n"
                    + "The comms cut.";
    private static final String GREETING_V2 =
            "After a moment, the comms flicker into a stable connection. "
                    + "Elek's attention appears to be focused on his datapad; he doesn't "
                    + "even look into the feed.\n\n"
                    + "\"Is the comms buffer insufficient for your purposes? My mind is fully "
                    + "occupied and I shall bear no interruption. Good day!\"\n\n"
                    + "The comms cut.";
    private static final String GREETING_AGAIN_TEXT =
            "After a moment the comms connect.\n\n"
                    + "\"What?\" A holographic planetoid whizzes past Elek's head. "
                    + "\"Did we not just speak? I'm in the middle of calibrating my model, "
                    + "good-bye. TriOS, end-\"\n\n"
                    + "The comms cut.\n\n"
                    + "You may need to visit Elek's office directly in order to initiate "
                    + "a proper conversation.";

    private static void check(boolean ok, String msg) {
        if (!ok) {
            throw new AssertionError(msg);
        }
    }

    private static <T> T proxy(Class<T> iface, java.lang.reflect.InvocationHandler h) {
        return iface.cast(Proxy.newProxyInstance(iface.getClassLoader(), new Class<?>[]{iface}, h));
    }

    private static void seed(Class<?> type, Object object, String field, Object value)
            throws ReflectiveOperationException {
        var member = type.getDeclaredField(field);
        member.setAccessible(true);
        member.set(object, value);
    }

    private static Object getStaticField(Class<?> cls, String name) throws Exception {
        Field f = cls.getDeclaredField(name);
        f.setAccessible(true);
        return f.get(null);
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
        loader.set(null, new JavaSourceClassLoader(VerifyElekCommsNative.class.getClassLoader()));

        Global.setSettings(proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCurrentState" -> GameState.CAMPAIGN;
            case "isDevMode", "isInGame", "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt", "getCodeFor" -> 1;
            case "getBonusXP" -> 0f;
            case "getSpriteName" -> "graphics/" + a[0] + "/" + a[1] + ".png";
            case "getColor" -> "highlight".equals(a[0])
                    ? new Color(0x112233)
                    : new Color(String.valueOf(a[0]).hashCode());
            case "getHighlightColor" -> new Color(0x112233);
            case "getNegativeHighlightColor" -> new Color(0x445566);
            case "getPositiveHighlightColor" -> new Color(0x223344);
            case "getString" -> "";
            default -> null;
        }));
    }

    private static final class LoadResult {
        final Map<String, RuleAPI> byId;
        final List<String> warnings;

        LoadResult(Map<String, RuleAPI> byId, List<String> warnings) {
            this.byId = byId;
            this.warnings = warnings;
        }
    }

    private static LoadResult loadRulesNative(Path csvPath, Path scratchRoot) throws Exception {
        Path isolated = scratchRoot.resolve("isolated-data");
        Files.createDirectories(isolated.resolve(RULES_REL).getParent());
        Files.copy(csvPath, isolated.resolve(RULES_REL), StandardCopyOption.REPLACE_EXISTING);

        var pathsCls = Class.forName("com.fs.util.C");
        Object pathResolver = pathsCls.getMethod("Object").invoke(null);
        pathsCls.getMethod("o00000", String.class, boolean.class, Object.class)
                .invoke(pathResolver, isolated.toString(), false, null);

        var rulesCls = Class.forName("com.fs.starfarer.campaign.rules.Rules");
        org.apache.log4j.Logger.getLogger(rulesCls).setLevel(org.apache.log4j.Level.ERROR);

        PrintStream origOut = System.out;
        ByteArrayOutputStream baos = new ByteArrayOutputStream();
        try {
            System.setOut(new PrintStream(baos, true, StandardCharsets.UTF_8));
            rulesCls.getMethod("o00000", String.class, Class.forName("com.fs.starfarer.loading.ResourceLoaderState"))
                    .invoke(null, RULES_REL, null);
        } finally {
            System.setOut(origOut);
        }

        List<String> warnings = Arrays.stream(baos.toString(StandardCharsets.UTF_8).split("\\R"))
                .filter(s -> !s.isBlank())
                .toList();

        @SuppressWarnings("unchecked")
        Map<String, LinkedHashSet<?>> byTrigger = (Map<String, LinkedHashSet<?>>)
                getStaticField(rulesCls, "ô00000");

        Map<String, RuleAPI> byId = new LinkedHashMap<>();
        for (var bucket : byTrigger.values()) {
            for (Object obj : bucket) {
                RuleAPI r = (RuleAPI) obj;
                check(byId.put(r.getId(), r) == null, "Duplicate rule id: " + r.getId());
            }
        }
        return new LoadResult(byId, warnings);
    }

    private static List<String> optionSummary(RuleAPI r) {
        List<String> out = new ArrayList<>();
        for (Option o : r.getOptions()) {
            out.add(o.order + ":" + o.id + ":" + o.text);
        }
        return out;
    }

    private static final class Mission extends GADetectHyperspaceOddity {
        @Override
        protected boolean create(MarketAPI market, boolean barEvent) {
            return super.create(market, barEvent);
        }

        @Override
        public void triggerCreateFleet(FleetSize size, FleetQuality quality,
                String factionId, String type, StarSystemAPI system) {}

        @Override
        public void triggerPickLocationAtClosestToPlayerJumpPoint(StarSystemAPI system) {}

        @Override
        public void triggerSpawnFleetAtPickedLocation(String memFlag, String otherFlag) {}

        @Override
        public void triggerOrderFleetPatrol(boolean orbit, SectorEntityToken... entities) {}

        @Override
        public void triggerMakeHostileAndAggressive() {}

        void forceStage(Stage stage, InteractionDialogAPI dialog, Map<String, MemoryAPI> mem) {
            setCurrentStage(stage, dialog, mem);
        }

        void advanceStage(InteractionDialogAPI dialog, Map<String, MemoryAPI> mem) {
            checkStageChangesAndTriggers(dialog, mem);
        }

        @Override
        public boolean callEvent(String ruleId, InteractionDialogAPI dialog, List<Token> params,
                Map<String, MemoryAPI> mem) {
            return super.callEvent(ruleId, dialog, params, mem);
        }
    }

    private static final class Fixture {
        final MemoryAPI entityMem = new Memory(), global = new Memory(), player = new Memory();
        final MemoryAPI elekMem = new Memory(), factionMem = new Memory(), marketMem = new Memory();
        final Map<String, MemoryAPI> mem = new HashMap<>();
        final Map<String, Object> persistentData = new HashMap<>();
        final Map<String, String> menu = new LinkedHashMap<>();
        final List<String> events = new ArrayList<>();
        final List<String> normalParas = new ArrayList<>();
        final List<RuleAPI> publishers = new ArrayList<>();
        final CoreRuleTokenReplacementGeneratorImpl tokenGen = new CoreRuleTokenReplacementGeneratorImpl();
        final PersonAPI[] activePerson = new PersonAPI[1];
        final SectorEntityToken target;
        final PersonAPI elek;
        final InteractionDialogAPI dialog;
        final Mission mission;
        final Method bestM;
        final Method allM;
        final MutableValue credits = new MutableValue(10000f);
        boolean fontSmall;

        Fixture(Path csvPath, Path scratch, Stage startStage, boolean metElek,
                boolean gaIntro2Done, boolean rejectedOfferChangedMind) throws Exception {
            loadRulesNative(csvPath, scratch);

            var sig = new Class<?>[]{String.class, String.class, InteractionDialogAPI.class, Map.class};
            bestM = Rules.class.getMethod("o00000", sig);
            allM = Rules.class.getMethod("Ò00000", sig);

            mem.put("local", entityMem);
            mem.put("entity", entityMem);
            mem.put("market", marketMem);
            mem.put("faction", factionMem);
            mem.put("personFaction", factionMem);
            mem.put("global", global);
            mem.put("player", player);

            entityMem.set("$id", "station_galatia_academy", 0f);
            elekMem.set("$id", "elek", 0f);
            player.set("$metElek", metElek, 0f);
            player.set("$transponderOn", true, 0f);
            global.set("$isDevMode", false, 0f);
            global.set("$gaIntro2_missionCompleted", gaIntro2Done, 0f);

            var playerFactionMem = new Memory();
            var playerFaction = proxy(FactionAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "player";
                case "getMemory", "getMemoryWithoutUpdate" -> playerFactionMem;
                case "getDisplayName", "getDisplayNameLong" -> "Player";
                case "getDisplayNameWithArticle", "getDisplayNameLongWithArticle" -> "the player";
                case "isPlayerFaction" -> true;
                case "getCustomBoolean", "isHostileTo", "isAtBest", "isAtWorst" -> false;
                case "getRelationship", "getCustomFloat" -> 0f;
                case "getCustomString" -> "";
                case "getColor", "getBaseUIColor", "getBrightUIColor", "getDarkUIColor" -> Color.WHITE;
                default -> null;
            });
            var elekFaction = proxy(FactionAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "independent";
                case "getMemory", "getMemoryWithoutUpdate" -> factionMem;
                case "getEntityNamePrefix" -> "independent";
                case "getDisplayName", "getDisplayNameLong" -> "Independents";
                case "getPersonNamePrefixAOrAn" -> "an";
                case "getDisplayNameIsOrAre" -> "are";
                case "getDisplayNameWithArticle", "getDisplayNameLongWithArticle" -> "the Independents";
                case "isPlayerFaction", "getCustomBoolean", "isHostileTo", "isAtBest", "isAtWorst" -> false;
                case "getRelationship", "getCustomFloat" -> 0f;
                case "getCustomString" -> "";
                case "getColor", "getBaseUIColor", "getBrightUIColor", "getDarkUIColor" -> Color.WHITE;
                default -> null;
            });
            var elekFullName = new FullName("Cornelius", "Elek", Gender.MALE);
            elek = proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "elek";
                case "getName" -> elekFullName;
                case "getNameString" -> "Cornelius Elek";
                case "getMemory", "getMemoryWithoutUpdate" -> elekMem;
                case "getFaction" -> elekFaction;
                case "getMarket" -> null;
                case "getPortraitSprite" -> "graphics/portraits/portrait_generic.png";
                case "isMale" -> true;
                case "getRank", "getPost", "getPostId", "getRankId" -> "";
                case "getTags" -> Set.of();
                case "hasTag" -> false;
                default -> throw new AssertionError(m);
            });
            var elekData = proxy(ImportantPeopleAPI.PersonDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getPerson" -> elek;
                default -> throw new AssertionError(m);
            });
            var people = proxy(ImportantPeopleAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getData" -> "elek".equals(a[0]) ? elekData : null;
                case "getPerson" -> "elek".equals(a[0]) ? elek : null;
                default -> throw new AssertionError(m);
            });

            var arrayMem = new Memory();
            var rockMem = new Memory();
            var mk1Mem = new Memory();
            mk1Mem.set("$onslaughtMkI", true, 0f);
            var arraySystem = proxy(StarSystemAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getNameWithNoType" -> "Penelope";
                case "getNameWithLowercaseTypeShort" -> "Penelope star system";
                case "getLocation" -> new org.lwjgl.util.vector.Vector2f(1000f, 1000f);
                case "getStar", "getCenter" -> null;
                case "getJumpPoints", "getEntitiesWithTag", "getAllEntities" -> List.of();
                case "getLightColor" -> Color.WHITE;
                default -> throw new AssertionError(m);
            });
            var arrayEntity = proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getStarSystem", "getContainingLocation" -> arraySystem;
                case "getMemoryWithoutUpdate", "getMemory" -> arrayMem;
                case "getLocationInHyperspace" -> new org.lwjgl.util.vector.Vector2f(1000f, 1000f);
                case "getId" -> "gaDHO_array";
                case "isInHyperspace", "isExpired" -> false;
                case "isAlive" -> true;
                case "getLocation" -> new org.lwjgl.util.vector.Vector2f(100f, 100f);
                default -> throw new AssertionError(m);
            });
            var oneslaughtSystemRef = new StarSystemAPI[1];
            var rockEntity = proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getMemoryWithoutUpdate", "getMemory" -> rockMem;
                case "getId" -> "nameless_rock";
                case "getContainingLocation", "getStarSystem" -> oneslaughtSystemRef[0];
                case "getLocationInHyperspace" -> new org.lwjgl.util.vector.Vector2f(2000f, 2000f);
                case "isInHyperspace", "isExpired" -> false;
                case "isAlive" -> true;
                default -> throw new AssertionError(m);
            });
            var mk1Entity = proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getMemoryWithoutUpdate", "getMemory" -> mk1Mem;
                case "getId" -> "onslaught_mk1_entity";
                case "getContainingLocation", "getStarSystem" -> oneslaughtSystemRef[0];
                case "getLocationInHyperspace" -> new org.lwjgl.util.vector.Vector2f(2000f, 2000f);
                case "isInHyperspace", "isExpired" -> false;
                case "isAlive" -> true;
                default -> throw new AssertionError(m);
            });
            var oneslaughtSystem = proxy(StarSystemAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getAllEntities" -> List.of(rockEntity, mk1Entity);
                case "getEntityById" -> "nameless_rock".equals(a[0]) ? rockEntity : null;
                default -> throw new AssertionError(m);
            });
            oneslaughtSystemRef[0] = oneslaughtSystem;
            persistentData.put(NamelessRock.ONESLAUGHT_SENSOR_ARRAY, arrayEntity);

            var defaultImage = new InteractionDialogImageVisual("illustrations", "galatia_academy", 640, 400);
            var customPlugin = proxy(CustomCampaignEntityPlugin.class, (p, m, a) -> null);
            target = proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getMarket", "getFaction", "getCustomEntityType", "getContainingLocation", "getStarSystem" -> null;
                case "getId" -> "station_galatia_academy";
                case "getName" -> "Galatia Academy";
                case "getActivePerson" -> activePerson[0];
                case "setActivePerson" -> {
                    activePerson[0] = (PersonAPI) a[0];
                    events.add("ACTIVE:" + (activePerson[0] == null ? "null" : activePerson[0].getId()));
                    yield null;
                }
                case "getCustomInteractionDialogImageVisual" -> defaultImage;
                case "getMemoryWithoutUpdate", "getMemory" -> entityMem;
                case "getCustomPlugin" -> customPlugin;
                case "hashCode" -> System.identityHashCode(p);
                case "equals" -> p == a[0];
                case "toString" -> "GalatiaFixture";
                default -> throw new AssertionError(m);
            });

            var playerName = new FullName("Player", "Fixture", Gender.MALE);
            var playerPerson = proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
                case "isMale" -> true;
                case "getName" -> playerName;
                case "getFaction", "getRank", "getPost" -> null;
                default -> throw new AssertionError(m);
            });
            var charData = proxy(CharacterDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getName" -> "Player Fixture";
                case "getPerson" -> playerPerson;
                case "getHonorific" -> null;
                case "getMemoryWithoutUpdate" -> player;
                default -> throw new AssertionError(m);
            });
            var member = proxy(FleetMemberAPI.class, (p, m, a) -> switch (m.getName()) {
                case "isFighterWing" -> false;
                default -> throw new AssertionError(m);
            });
            var members = List.of(member, member);
            var fleetData = proxy(FleetDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getMembersListCopy", "getMembersWithFightersCopy" -> members;
                case "getNumMembers" -> members.size();
                case "getFleetPointsUsed" -> 10;
                default -> throw new AssertionError(m);
            });
            var cargo = proxy(CargoAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getCredits" -> credits;
                case "getCommodityQuantity", "getQuantity", "getFuel", "getSupplies" -> 0f;
                case "getNumStacks", "getNumFighters", "getNumWeapons", "getMarines", "getCrew" -> 0;
                case "getMothballedShips" -> fleetData;
                case "getStacksCopy" -> List.of();
                default -> throw new AssertionError(m);
            });
            var fleet = proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getFleetData" -> fleetData;
                case "getCargo" -> cargo;
                case "getCommander" -> playerPerson;
                case "getName" -> "Player Fleet Fixture";
                case "getFlagship", "getMarket", "getFaction", "getActivePerson",
                        "getContainingLocation", "getStarSystem" -> null;
                case "getLocationInHyperspace" -> new org.lwjgl.util.vector.Vector2f(0f, 0f);
                case "getFleetPoints" -> 10;
                case "getNumShips" -> members.size();
                default -> throw new AssertionError(m);
            });
            var factory = proxy(FactoryAPI.class, (p, m, a) -> switch (m.getName()) {
                case "createMemory" -> new Memory();
                case "createCargo" -> null;
                default -> throw new AssertionError(m);
            });
            Global.setFactory(factory);
            var intel = proxy(IntelManagerAPI.class, (p, m, a) -> switch (m.getName()) {
                case "hasIntelOfClass", "hasIntel" -> false;
                default -> null;
            });
            var panel = proxy(TextPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "setFontSmallInsignia" -> { fontSmall = true; yield null; }
                case "setFontInsignia" -> { fontSmall = false; yield null; }
                case "addParagraph" -> {
                    if (a.length == 1 && !fontSmall) {
                        normalParas.add((String) a[0]);
                    }
                    yield null;
                }
                default -> null;
            });
            var options = proxy(OptionPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "clearOptions" -> { menu.clear(); yield null; }
                case "setShortcut" -> null;
                case "addOption" -> {
                    menu.put((String) a[1], (String) a[0]);
                    yield null;
                }
                default -> null;
            });
            var visual = proxy(VisualPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "showPersonInfo" -> {
                    events.add("VISUAL:" + ((PersonAPI) a[0]).getId());
                    yield null;
                }
                case "showImageVisual" -> {
                    events.add("VISUAL:default");
                    yield null;
                }
                default -> null;
            });

            var delegate = new RuleBasedInteractionDialogPluginImpl();
            dialog = proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getTextPanel" -> panel;
                case "getOptionPanel" -> options;
                case "getVisualPanel" -> visual;
                case "getInteractionTarget" -> target;
                case "getPlugin" -> delegate;
                default -> throw new AssertionError(m);
            });
            seed(RuleBasedInteractionDialogPluginImpl.class, delegate, "dialog", dialog);
            seed(RuleBasedInteractionDialogPluginImpl.class, delegate, "memoryMap", mem);

            var rules = proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getBestMatching" -> {
                    var trigger = (String) a[1];
                    var rule = (RuleAPI) bestM.invoke(null, a);
                    if (rule != null && !"FireAllIntercept".equals(trigger)) {
                        events.add("BEST:" + trigger + ":" + rule.getId());
                    }
                    yield rule;
                }
                case "getAllMatching" -> {
                    var trigger = (String) a[1];
                    @SuppressWarnings("unchecked")
                    var found = (List<RuleAPI>) allM.invoke(null, a);
                    publishers.addAll(found);
                    events.add("ALL:" + trigger + ":" + found.stream().map(RuleAPI::getId).toList());
                    yield found;
                }
                case "performTokenReplacement" -> tokens((String) a[0], (String) a[1]);
                default -> throw new AssertionError(m);
            });

            var economy = proxy(com.fs.starfarer.api.campaign.econ.EconomyAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getMarketsCopy" -> List.of();
                case "getMarket" -> null;
                default -> null;
            });
            Global.setSector(proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getRules" -> rules;
                case "getPlayerFleet" -> fleet;
                case "getPlayerPerson" -> playerPerson;
                case "getPlayerFaction" -> playerFaction;
                case "getFaction" -> "player".equals(a[0]) ? playerFaction : ("independent".equals(a[0]) ? elekFaction : null);
                case "getCharacterData" -> charData;
                case "getFactory" -> factory;
                case "getMemoryWithoutUpdate", "getMemory" -> global;
                case "getPersistentData" -> persistentData;
                case "getImportantPeople" -> people;
                case "getIntelManager" -> intel;
                case "getEconomy" -> economy;
                case "getEntityById" -> null;
                case "getStarSystems" -> List.of();
                case "getStarSystem" -> NamelessRock.NAMELESS_ROCK_LOCATION_ID.equals(a[0]) ? oneslaughtSystem : null;
                case "adjustPlayerReputation" -> new ReputationAdjustmentResult(0.01f);
                default -> throw new AssertionError(m);
            }));

            mission = new Mission();
            check(mission.create(null, false), "GADetectHyperspaceOddity.create failed");
            mission.forceStage(Stage.VISIT_ELEK, dialog, mem);
            if (startStage == Stage.ARRAY_THEN_ELEK) {
                global.set("$gaDHO_foundArrayFirst", true, 0f);
                global.set("$gaDHO_arrayFirstThenElek", true, 0f);
                if (rejectedOfferChangedMind) {
                    global.set("$gaDHO_rejectedOfferChangedMind", true, 0f);
                }
                mission.advanceStage(dialog, mem);
            }
            check(mission.getCurrentStage() == startStage, "Unexpected stage: " + mission.getCurrentStage());
        }

        String tokens(String ruleId, String value) {
            var map = tokenGen.getTokenReplacements(ruleId, target, mem);
            var keys = new ArrayList<>(map.keySet());
            keys.sort(Comparator.comparingInt(String::length).reversed());
            String result = value;
            for (var key : keys) {
                var val = map.get(key);
                if (val == null) {
                    val = "null";
                }
                result = result.replaceAll("(?s)\\" + key, Matcher.quoteReplacement(val));
            }
            return result;
        }

        void openCommsToElek() {
            target.setActivePerson(elek);
            mem.put("local", elekMem);
            mem.put("entity", entityMem);
            entityMem.set("$id", "elek", 0f);
            elekMem.set("$id", "elek", 0f);
            elekMem.set("$isPerson", true, 0f);
        }

        RuleAPI fireBest(String trigger) throws Exception {
            normalParas.clear();
            menu.clear();
            publishers.clear();
            return (RuleAPI) bestM.invoke(null, null, trigger, dialog, mem);
        }

        void click(String option, String expectedWinner) throws Exception {
            check(menu.containsKey(option), "Unavailable option " + option + " in " + menu.keySet());
            mem.get("local").set("$option", option, 0f);
            RuleAPI winner = fireBest("DialogOptionSelected");
            check(winner != null && expectedWinner.equals(winner.getId()),
                    "Expected " + expectedWinner + " for option " + option + " got " + (winner == null ? "null" : winner.getId()));
            winner.runScript(dialog, mem);
            for (Option o : winner.getOptions()) {
                menu.put(o.id, tokens(winner.getId(), o.text));
            }
        }
    }

    private static void verifyParsedRules(LoadResult lr, boolean translatedNeighbor) {
        for (String id : List.of(
                "gaDHOvisitElekIntroRejected",
                "gaDHOvisitElekIntroMetComms",
                "gaDHOabyssEndElekStartComms",
                "gaDHOvisitElekCommsStart2",
                "gaDHOabyssEndElekStartCommsB",
                "gaDHOvisitElekCommsStart2B",
                "gaDHOelekGreeting",
                "gaDHOelekGreetingAgain")) {
            check(lr.byId.containsKey(id), "Missing RC9 rule: " + id);
        }
        check(lr.byId.get("gaDHOvisitElekIntroz") == null, "RC8 gaDHOvisitElekIntroz must not exist");

        check(optionSummary(lr.byId.get("gaDHOvisitElekIntroRejected"))
                        .equals(List.of("0.0:gaDHO_visitElekIntro2y:\"" + EN_REJECTED_OPT + "\"")),
                "gaDHOvisitElekIntroRejected options mismatch");
        check(optionSummary(lr.byId.get("gaDHOvisitElekIntroMetComms"))
                        .equals(List.of("0.0:gaDHO_visitElekIntro2:\"" + EN_MET_COMMS_OPT + "\"")),
                "gaDHOvisitElekIntroMetComms options mismatch");
        check(optionSummary(lr.byId.get("gaDHOabyssEndElekStartComms"))
                        .equals(List.of("0.0:gaDHO_visitElekCommsStart:\"" + EN_COMMS_START_OPT + "\"")),
                "gaDHOabyssEndElekStartComms options mismatch");
        check(optionSummary(lr.byId.get("gaDHOvisitElekCommsStart2"))
                        .equals(List.of("0.0:cutCommLink:" + EN_CUT_COMMS)),
                "gaDHOvisitElekCommsStart2 options mismatch");
        check(optionSummary(lr.byId.get("gaDHOabyssEndElekStartCommsB"))
                        .equals(List.of("0.0:gaDHO_visitElekCommsStartB:\"" + EN_COMMS_START_B_OPT + "\"")),
                "gaDHOabyssEndElekStartCommsB options mismatch");
        check(optionSummary(lr.byId.get("gaDHOvisitElekCommsStart2B"))
                        .equals(List.of("0.0:cutCommLink:" + EN_CUT_COMMS)),
                "gaDHOvisitElekCommsStart2B options mismatch");

        check(lr.byId.get("gaDHOelekGreeting").getText().equals(List.of(GREETING_V1, GREETING_V2)),
                "gaDHOelekGreeting text variants mismatch");
        check(lr.byId.get("gaDHOelekGreetingAgain").getText().equals(List.of(GREETING_AGAIN_TEXT)),
                "gaDHOelekGreetingAgain text mismatch");

        String expectedArrayFirst = translatedNeighbor ? ZH_ARRAY_FIRST_OPT : EN_ARRAY_FIRST_OPT;
        check(optionSummary(lr.byId.get("gaDHOvisitElekIntroArrayFirst"))
                        .equals(List.of("0.0:gaDHO_visitElekIntro2y:\"" + expectedArrayFirst + "\"")),
                "gaDHOvisitElekIntroArrayFirst options mismatch");
    }

    private static void runModeChecks(String mode, Path csvPath, Path scratch) throws Exception {
        boolean translatedNeighbor = !"stock".equals(mode);

        // Positive control 1: VISIT_ELEK -> $gaDHO_answerInvite -> PickGreeting wins gaDHOelekGreeting & Again.
        var g1 = new Fixture(csvPath, scratch.resolve("greet-" + mode), Stage.VISIT_ELEK, false, false, false);
        check(g1.elekMem.getBoolean("$gaDHO_answerInvite"), mode + ": VISIT_ELEK must set $gaDHO_answerInvite");
        g1.openCommsToElek();
        RuleAPI greet1 = g1.fireBest("PickGreeting");
        check(greet1 != null && "gaDHOelekGreeting".equals(greet1.getId()),
                mode + ": expected gaDHOelekGreeting, got " + (greet1 == null ? "null" : greet1.getId()));
        Set<String> seenVariants = new HashSet<>();
        for (int i = 0; i < 64; i++) {
            seenVariants.add(greet1.pickText());
        }
        check(seenVariants.equals(Set.of(GREETING_V1, GREETING_V2)),
                mode + ": expected both OR variants of gaDHOelekGreeting, saw " + seenVariants);
        greet1.runScript(g1.dialog, g1.mem);
        check(g1.elekMem.getBoolean("$contact_printedFirstReturnGreeting"),
                mode + ": gaDHOelekGreeting must set $contact_printedFirstReturnGreeting");
        check(g1.menu.containsKey("cutCommLink"),
                mode + ": FireAll PopulateOptions missing cutCommLink: " + g1.menu);

        // Second call while $contact_printedFirstReturnGreeting is active -> gaDHOelekGreetingAgain.
        g1.menu.clear();
        RuleAPI greet2 = g1.fireBest("PickGreeting");
        check(greet2 != null && "gaDHOelekGreetingAgain".equals(greet2.getId()),
                mode + ": expected gaDHOelekGreetingAgain, got " + (greet2 == null ? "null" : greet2.getId()));
        check(GREETING_AGAIN_TEXT.equals(greet2.pickText()),
                mode + ": gaDHOelekGreetingAgain pickText mismatch");
        greet2.runScript(g1.dialog, g1.mem);
        check(g1.menu.containsKey("cutCommLink"),
                mode + ": gaDHOelekGreetingAgain PopulateOptions missing cutCommLink");

        // Negative control 1: Without $gaDHO_answerInvite (e.g., ARRAY_THEN_ELEK), PickGreeting falls back to defaultElekGreeting*.
        var negGreet = new Fixture(csvPath, scratch.resolve("neg-greet-" + mode), Stage.ARRAY_THEN_ELEK, false, false, false);
        check(!negGreet.elekMem.getBoolean("$gaDHO_answerInvite"),
                mode + ": ARRAY_THEN_ELEK must not have $gaDHO_answerInvite");
        negGreet.openCommsToElek();
        RuleAPI def1 = negGreet.fireBest("PickGreeting");
        check(def1 != null && "defaultElekGreeting".equals(def1.getId()),
                mode + ": expected defaultElekGreeting fallback, got " + (def1 == null ? "null" : def1.getId()));
        def1.runScript(negGreet.dialog, negGreet.mem);
        RuleAPI def2 = negGreet.fireBest("PickGreeting");
        check(def2 != null && "defaultElekGreetingAgain".equals(def2.getId()),
                mode + ": expected defaultElekGreetingAgain fallback, got " + (def2 == null ? "null" : def2.getId()));

        // Negative control 2a: In ARRAY_THEN_ELEK before visiting office, PopulateOptions on elek never fires StartComms/StartCommsB.
        negGreet.menu.clear();
        check(FireAll.fire(null, negGreet.dialog, negGreet.mem, "PopulateOptions"), "PopulateOptions failed");
        check(negGreet.events.stream().noneMatch(e -> e.contains("gaDHOabyssEndElekStartComms")),
                mode + ": StartComms unexpectedly fired before office visit: " + negGreet.events);
        check(!negGreet.menu.containsKey("gaDHO_visitElekCommsStart")
                        && !negGreet.menu.containsKey("gaDHO_visitElekCommsStartB"),
                mode + ": StartComms options leaked into menu: " + negGreet.menu);

        // Positive control 2: ARRAY_THEN_ELEK + metElek + rejectedOfferChangedMind -> gaDHOvisitElekIntroRejected wins!
        var rej = new Fixture(csvPath, scratch.resolve("rejected-" + mode), Stage.ARRAY_THEN_ELEK, true, false, true);
        rej.menu.put("gaDHO_visitElekStart2", "station");
        rej.click("gaDHO_visitElekStart2", "gaDHOvisitElekStart2b");
        rej.click("gaDHO_visitElekStart3", "gaDHOvisitElekStart3");
        rej.click("gaDHO_visitElekStart4", "gaDHOvisitElekStart4");
        rej.events.clear();
        rej.click("gaDHO_visitElek", "gaDHOvisitElek");
        check(rej.events.contains("BEST:DialogOptionSelected:gaDHOvisitElekIntroRejected"),
                mode + ": expected gaDHOvisitElekIntroRejected via FireBest, events=" + rej.events);
        check("I'm Player Fixture, remember? I've found your sensor array on the Fringe.".equals(
                rej.menu.get("gaDHO_visitElekIntro2y").replaceAll("^\"|\"$", "")),
                mode + ": exact token replacement mismatch: " + rej.menu.get("gaDHO_visitElekIntro2y"));
        rej.events.clear();
        rej.click("gaDHO_visitElekIntro2y", "gaDHOvisitElekIntro2y");
        check(rej.events.contains("BEST:DialogOptionSelected:gaDHOvisitElekIntro2x"),
                mode + ": expected Intro2x downstream, events=" + rej.events);

        // Negative control 2b: Real office flow sets $gaDHO_arrayThenElekThenAbyss only inside visit,
        // and both exits advance stage out of ARRAY_THEN_ELEK -> StartComms/StartCommsB/MetComms remain unreachable.
        var af = new Fixture(csvPath, scratch.resolve("array-first-exit-" + mode), Stage.ARRAY_THEN_ELEK, false, false, false);
        af.menu.put("gaDHO_visitElekStart2", "station");
        af.click("gaDHO_visitElekStart2", "gaDHOvisitElekStart2b");
        af.click("gaDHO_visitElekStart3", "gaDHOvisitElekStart3");
        af.click("gaDHO_visitElekStart4", "gaDHOvisitElekStart4");
        af.events.clear();
        af.click("gaDHO_visitElek", "gaDHOvisitElek");
        check(af.events.contains("BEST:DialogOptionSelected:gaDHOvisitElekIntroArrayFirst"),
                mode + ": expected gaDHOvisitElekIntroArrayFirst via FireBest, events=" + af.events);
        check(af.elekMem.getBoolean("$gaDHO_arrayThenElekThenAbyss"),
                mode + ": gaDHOvisitElekIntroArrayFirst must set $gaDHO_arrayThenElekThenAbyss");
        af.events.clear();
        af.click("gaDHO_visitElekIntro2y", "gaDHOvisitElekIntro2y");
        check(af.events.contains("BEST:DialogOptionSelected:gaDHOvisitElekIntro2x"),
                mode + ": expected Intro2x, events=" + af.events);
        af.events.clear();
        af.click("gaDHO_visitElekAltIntro2a", "gaDHOvisitElekAltIntroA2a");
        check(af.events.contains("BEST:DialogOptionSelected:gaDHOvisitElekAltIntro3"),
                mode + ": expected AltIntro3, events=" + af.events);
        af.click("gaDHO_visitElekAltIntro4", "gaDHOvisitElekAltIntro4");
        af.click("gaDHO_visitElekAltTransferData", "gaDHOvisitElekAltTransferData");
        af.click("gaDHO_visitElekAltWhatIsIt", "gaDHOvisitElekAltWhatIsIt");
        af.events.clear();
        af.click("gaDHO_visitElekAltWhatIsIt2", "gaDHOvisitElekAltWhatIsIt2");
        check(af.events.contains("BEST:DialogOptionSelected:gaDHOvisitElekAltWhatIsIt3a"),
                mode + ": expected WhatIsIt3a, events=" + af.events);
        af.click("gaDHO_visitElekAltWhatIsItAgain", "gaDHOvisitElekAltWrapup0");
        af.click("gaDHO_visitElekAltWrapup1", "gaDHOvisitElekAltWrapup1");
        af.click("gaDHO_visitElekAltWrapup2", "gaDHOvisitElekAltWrapup2");
        af.click("gaDHO_visitElekAltWrapup3", "gaDHOvisitElekAltWrapup3a");
        af.events.clear();
        af.click("gaDHO_visitElekAltWrapup4a", "gaDHOvisitElekAltWrapup4a");
        check(af.events.contains("BEST:DialogOptionSelected:gaDHOvisitElekAltWrapUp1"),
                mode + ": expected WrapUp1, events=" + af.events);
        af.click("gaDHO_visitElekAltEnd", "gaDHOvisitElekAltEnd");
        check(af.mission.getCurrentStage() == Stage.GO_TO_LOCATION,
                mode + ": AltEnd must leave ARRAY_THEN_ELEK to GO_TO_LOCATION");
        af.openCommsToElek();
        af.menu.clear();
        check(FireAll.fire(null, af.dialog, af.mem, "PopulateOptions"), "PopulateOptions post-AltEnd failed");
        check(!af.menu.containsKey("gaDHO_visitElekCommsStart")
                        && !af.menu.containsKey("gaDHO_visitElekCommsStartB")
                        && !af.elekMem.getBoolean("$gaDHO_didFirstCommsAttempt"),
                mode + ": post-AltEnd leaked comms start or set didFirstCommsAttempt");

        // Negative control 2c: Piracy exit also leaves ARRAY_THEN_ELEK -> ABYSS_NO_ELEK, never exposing StartComms.
        var pir = new Fixture(csvPath, scratch.resolve("piracy-exit-" + mode), Stage.ARRAY_THEN_ELEK, true, false, false);
        pir.menu.put("gaDHO_visitElekStart2", "station");
        pir.click("gaDHO_visitElekStart2", "gaDHOvisitElekStart2b");
        pir.click("gaDHO_visitElekStart3", "gaDHOvisitElekStart3");
        pir.click("gaDHO_visitElekStart4", "gaDHOvisitElekStart4");
        pir.events.clear();
        pir.click("gaDHO_visitElek", "gaDHOvisitElek");
        check(pir.events.contains("BEST:DialogOptionSelected:gaDHOvisitElekIntroMetz"),
                mode + ": expected gaDHOvisitElekIntroMetz via FireBest, events=" + pir.events);
        pir.click("gaDHO_visitElekIntro2z", "gaDHOvisitElekIntro2z");
        pir.events.clear();
        pir.click("gaDHO_visitElekIntro2y", "gaDHOvisitElekIntro2y");
        check(pir.events.contains("BEST:DialogOptionSelected:gaDHOvisitElekIntro2x"),
                mode + ": expected Intro2x in piracy path");
        pir.events.clear();
        pir.click("gaDHO_visitElekAltIntro2c", "gaDHOvisitElekAltIntroA2c");
        pir.click("gaDHO_visitElekAltIntro3", "gaDHOvisitElekAltIntro3");
        pir.click("gaDHO_visitElekAltIntroPayment", "gaDHOvisitElekAltIntroPayment");
        pir.click("gaDHO_visitElekAltIntroPayment2b", "gaDHOvisitElekAltIntroPayment2b");
        pir.events.clear();
        pir.click("gaDHO_visitElekAltIntroPiracy", "gaDHOvisitElekAltIntroPiracy");
        check(pir.events.contains("BEST:DialogOptionSelected:gaDHOvisitElekAltIntroPiracyOutA"),
                mode + ": expected PiracyOutA via FireBest, events=" + pir.events);
        check(pir.mission.getCurrentStage() == Stage.ABYSS_NO_ELEK,
                mode + ": PiracyOutA must set ABYSS_NO_ELEK");
        pir.openCommsToElek();
        pir.menu.clear();
        check(FireAll.fire(null, pir.dialog, pir.mem, "PopulateOptions"), "PopulateOptions post-Piracy failed");
        check(!pir.menu.containsKey("gaDHO_visitElekCommsStart")
                        && !pir.menu.containsKey("gaDHO_visitElekCommsStartB"),
                mode + ": post-Piracy leaked comms start");

        // Negative control 2d: Even with counterfactual $gaDHO_didFirstCommsAttempt injected,
        // higher-scoring Met (score 4) in VISIT_ELEK and Metz (score 5) in ARRAY_THEN_ELEK shadow MetComms (score 3).
        var shadowVisit = new Fixture(csvPath, scratch.resolve("shadow-visit-" + mode), Stage.VISIT_ELEK, true, true, false);
        shadowVisit.openCommsToElek();
        shadowVisit.elekMem.set("$gaDHO_didFirstCommsAttempt", true, 0f);
        shadowVisit.elekMem.set("$option", "gaDHO_visitElekIntro", 0f);
        RuleAPI metWinner = shadowVisit.fireBest("DialogOptionSelected");
        check(metWinner != null && "gaDHOvisitElekIntroMet".equals(metWinner.getId()),
                mode + ": expected gaDHOvisitElekIntroMet to shadow MetComms, got " + metWinner.getId());

        var shadowArray = new Fixture(csvPath, scratch.resolve("shadow-array-" + mode), Stage.ARRAY_THEN_ELEK, true, true, false);
        shadowArray.openCommsToElek();
        shadowArray.elekMem.set("$gaDHO_didFirstCommsAttempt", true, 0f);
        shadowArray.elekMem.set("$option", "gaDHO_visitElekIntro", 0f);
        RuleAPI metzWinner = shadowArray.fireBest("DialogOptionSelected");
        check(metzWinner != null && "gaDHOvisitElekIntroMetz".equals(metzWinner.getId()),
                mode + ": expected gaDHOvisitElekIntroMetz to shadow MetComms, got " + metzWinner.getId());
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 4, "usage: <stock.csv> <baseline.csv> <candidate.csv> <scratchDir>");
        Path stockCsv = Path.of(args[0]);
        Path baseCsv = Path.of(args[1]);
        Path candCsv = Path.of(args[2]);
        Path scratch = Path.of(args[3]);

        bootParser();
        LoadResult stockRes = loadRulesNative(stockCsv, scratch.resolve("load-stock"));
        LoadResult baseRes = loadRulesNative(baseCsv, scratch.resolve("load-base"));
        LoadResult candRes = loadRulesNative(candCsv, scratch.resolve("load-cand"));

        check(stockRes.byId.size() == 10627
                        && baseRes.byId.size() == 10627
                        && candRes.byId.size() == 10627,
                "Expected 10627 rules across stock/baseline/candidate");
        check(stockRes.warnings.equals(baseRes.warnings)
                        && baseRes.warnings.equals(candRes.warnings),
                "Load warnings drifted across stock/baseline/candidate");

        verifyParsedRules(stockRes, false);
        verifyParsedRules(baseRes, true);
        verifyParsedRules(candRes, true);

        for (var entry : List.of(
                Map.entry("stock", stockCsv),
                Map.entry("base", baseCsv),
                Map.entry("cand", candCsv))) {
            runModeChecks(entry.getKey(), entry.getValue(), scratch);
        }

        // Negative control 3: parser rejects invalid $-prefixed option ID and non-numeric priority on target rule.
        String rawCand = Files.readString(candCsv, StandardCharsets.ISO_8859_1);
        String targetOpt = "gaDHO_visitElekIntro2y:\"\"I'm $playerName, remember? I've found your sensor array on the Fringe.\"\"";
        check(rawCand.contains(targetOpt), "Missing gaDHOvisitElekIntroRejected option anchor in candidate CSV");

        Path badIdCsv = scratch.resolve("bad-opt-id.csv");
        Files.writeString(badIdCsv, rawCand.replace("gaDHO_visitElekIntro2y:\"\"I'm $playerName, remember?", "$badElekOpt:\"\"I'm $playerName, remember?"), StandardCharsets.ISO_8859_1);
        boolean rejectedId = false;
        try {
            loadRulesNative(badIdCsv, scratch.resolve("load-bad-id"));
        } catch (InvocationTargetException ex) {
            Throwable cause = ex.getCause();
            while (cause.getCause() != null) cause = cause.getCause();
            check(String.valueOf(cause.getMessage()).contains("Option id starts with $ for rule [gaDHOvisitElekIntroRejected]"),
                    "Unexpected id parser error: " + cause);
            rejectedId = true;
        }
        check(rejectedId, "Parser accepted $-prefixed option id");

        Path badPrioCsv = scratch.resolve("bad-opt-prio.csv");
        Files.writeString(badPrioCsv, rawCand.replace("gaDHO_visitElekIntro2y:\"\"I'm $playerName, remember?", "badprio:gaDHO_visitElekIntro2y:\"\"I'm $playerName, remember?"), StandardCharsets.ISO_8859_1);
        boolean rejectedPrio = false;
        try {
            loadRulesNative(badPrioCsv, scratch.resolve("load-bad-prio"));
        } catch (InvocationTargetException ex) {
            rejectedPrio = true;
        }
        check(rejectedPrio, "Parser accepted non-numeric priority prefix");

        System.out.println("PASS VerifyElekCommsNative: rules=10627, warnings="
                + stockRes.warnings.size()
                + ", reachable(greeting+greetingAgain+rejected)+unreachable(commsStart+commsStartB+commsStart2+commsStart2B+metComms)+neg(fallback+exits+shadow+parser)=OK");
    }
}
