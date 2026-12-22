import com.fs.starfarer.api.FactoryAPI;
import com.fs.starfarer.api.GameState;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.InteractionDialogImageVisual;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.SoundPlayerAPI;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.CargoAPI;
import com.fs.starfarer.api.campaign.CharacterDataAPI;
import com.fs.starfarer.api.campaign.FactionAPI;
import com.fs.starfarer.api.campaign.FleetDataAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.InteractionDialogPlugin;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.RuleBasedDialog;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.StarSystemAPI;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.VisualPanelAPI;
import com.fs.starfarer.api.campaign.comm.IntelManagerAPI;
import com.fs.starfarer.api.campaign.rules.MemKeys;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.Option;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.characters.FullName;
import com.fs.starfarer.api.characters.ImportantPeopleAPI;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.impl.campaign.CoreRuleTokenReplacementGeneratorImpl;
import com.fs.starfarer.api.impl.campaign.missions.academy.GADetectHyperspaceOddity;
import com.fs.starfarer.api.impl.campaign.missions.academy.GADetectHyperspaceOddity.Stage;
import com.fs.starfarer.api.impl.campaign.missions.hub.HubMissionWithTriggers;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireAll;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.api.impl.campaign.world.NamelessRock;
import com.fs.starfarer.api.loading.Description;
import com.fs.starfarer.api.ui.LabelAPI;
import com.fs.starfarer.api.util.Misc.Token;
import com.fs.starfarer.api.util.MutableValue;
import com.fs.starfarer.campaign.CampaignEngine;
import com.fs.starfarer.campaign.rules.Memory;
import com.fs.util.C;
import java.awt.Color;
import java.io.ByteArrayOutputStream;
import java.io.PrintStream;
import java.lang.reflect.Field;
import java.lang.reflect.Proxy;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.*;
import org.codehaus.janino.JavaSourceClassLoader;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Isolated RC9 native verification for gaDHOjustFoundArrayStartDeniedE ($script, $options)
 * and gaDHOjustFoundArrayEndElekB ($text, $options), alongside their canonical sources
 * gaDHOjustFoundArrayStart (#13017/13018) and gaDHOjustFoundArrayEndElek (#13036/13037).
 */
public final class VerifyDhoFollowupNative {
    private static final String RULES_REL = "data/campaign/rules.csv";
    private static final Color HIGHLIGHT_COLOR = new Color(0x112233);
    private static final String ARRAY_DESC_TEXT = "SENSOR_ARRAY_DESC_1";

    private static final String START_ADD_TEXT_EN = "A routine scan shows that this sensor array has been modified.";
    private static final String START_ADD_TEXT_ZH = "常规扫描显示该传感器阵列已被改装。";
    private static final List<String> START_OPTS_EN = List.of(
            "gaDHO_justFoundArray0:Investigate the modifications",
            "defaultLeave:Leave"
    );
    private static final List<String> START_OPTS_ZH = List.of(
            "gaDHO_justFoundArray0:调查改装部件",
            "defaultLeave:离开"
    );

    private static final String END_ELEK_TEXT_EN =
            "The Abyss is not a place to be trifled with. Better to get all the information "
                    + "you possibly can - to say nothing of stocking up on fuel and supplies - before "
                    + "finding out what lies in darkest hyperspace.";
    private static final String END_ELEK_TEXT_ZH =
            "深渊不容轻视。在探明超空间的最黑暗处究竟潜藏何物之前，"
                    + "最好尽可能收集所有情报 —— 更不用说还要储备充足的燃料与补给。";
    private static final List<String> END_ELEK_OPTS_EN = List.of("defaultLeave:Leave");
    private static final List<String> END_ELEK_OPTS_ZH = List.of("defaultLeave:离开");

    private static final String COORD_SMALL_EN = "Acquired coordinates for rogue planet in the Abyss";
    private static final String COORD_SMALL_ZH = "获得深渊中某颗流浪行星的坐标";

    private static void check(boolean ok, String msg) {
        VerifyAddTextSmall.check(ok, msg);
    }

    private static <T> T proxy(Class<T> iface, java.lang.reflect.InvocationHandler h) {
        return VerifyAddTextSmall.proxy(iface, h);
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
        loader.set(null, new JavaSourceClassLoader(VerifyDhoFollowupNative.class.getClassLoader()));

        Description arrayDesc = new Description("sensor_array", Description.Type.CUSTOM);
        arrayDesc.setText1(ARRAY_DESC_TEXT);

        Global.setSettings(proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCurrentState" -> GameState.CAMPAIGN;
            case "isDevMode", "isInGame", "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt", "getCodeFor" -> 1;
            case "getBonusXP" -> 0f;
            case "getColor" -> "buttonShortcut".equals(a[0])
                    ? HIGHLIGHT_COLOR
                    : new Color(((String) a[0]).hashCode());
            case "getHighlightColor" -> HIGHLIGHT_COLOR;
            case "getNegativeHighlightColor" -> new Color(0x445566);
            case "getPositiveHighlightColor" -> new Color(0x223344);
            case "getString" -> "";
            case "getDescription" -> "sensor_array".equals(a[0]) && a[1] == Description.Type.CUSTOM
                    ? arrayDesc
                    : null;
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
        org.apache.log4j.Logger.getLogger(FireBest.class).setLevel(org.apache.log4j.Level.ERROR);
        org.apache.log4j.Logger.getLogger(FireAll.class).setLevel(org.apache.log4j.Level.ERROR);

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

    private static final class Mission extends GADetectHyperspaceOddity {
        @Override
        protected boolean create(com.fs.starfarer.api.campaign.econ.MarketAPI market, boolean barEvent) {
            return super.create(market, barEvent);
        }

        @Override
        public void triggerCreateFleet(
                HubMissionWithTriggers.FleetSize size,
                HubMissionWithTriggers.FleetQuality quality,
                String factionId,
                String type,
                StarSystemAPI system) {}

        @Override
        public void triggerPickLocationAtClosestToPlayerJumpPoint(StarSystemAPI system) {}

        @Override
        public void triggerSpawnFleetAtPickedLocation(String memFlag, String otherFlag) {}

        @Override
        public void triggerOrderFleetPatrol(boolean orbit, SectorEntityToken... entities) {}

        @Override
        public void triggerMakeHostileAndAggressive() {}
    }

    private static final class Scene {
        final MemoryAPI globalMem = new Memory();
        final MemoryAPI playerMem = new Memory();
        final MemoryAPI entityMem = new Memory();
        final MemoryAPI marketMem = new Memory();
        final MemoryAPI factionMem = new Memory();
        final Map<String, MemoryAPI> memoryMap = new LinkedHashMap<>();
        final List<String> options = new ArrayList<>();
        final List<String> paragraphs = new ArrayList<>();
        final List<String> smallTexts = new ArrayList<>();
        final List<String> events = new ArrayList<>();
        boolean visualShown;
        final InteractionDialogAPI dialog;
        final Mission mission;

        Scene() throws Exception {
            entityMem.set("$id", "sensor_array_entity", 0f);
            memoryMap.put(MemKeys.GLOBAL, globalMem);
            memoryMap.put(MemKeys.PLAYER, playerMem);
            memoryMap.put(MemKeys.ENTITY, entityMem);
            memoryMap.put(MemKeys.MARKET, marketMem);
            memoryMap.put(MemKeys.FACTION, factionMem);
            memoryMap.put(MemKeys.PERSON_FACTION, factionMem);
            memoryMap.put(MemKeys.LOCAL, entityMem);

            CampaignEngine engineShell = (CampaignEngine) new com.thoughtworks.xstream.converters.reflection.SunUnsafeReflectionProvider()
                    .newInstance(CampaignEngine.class);
            RulesAPI engineRules = engineShell.getRules();
            engineRules.addTokenReplacementGenerator(new CoreRuleTokenReplacementGeneratorImpl());

            FactionAPI indFaction = proxy(FactionAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "independent";
                case "getDisplayName", "getDisplayNameLong" -> "Independents";
                case "getDisplayNameWithArticle", "getDisplayNameLongWithArticle" -> "the Independents";
                case "getDisplayNameIsOrAre" -> "are";
                case "getEntityNamePrefix" -> "independent";
                case "getPersonNamePrefixAOrAn" -> "an";
                case "getRelationship" -> 0f;
                case "getColor", "getBaseUIColor" -> Color.WHITE;
                case "getMemory" -> factionMem;
                default -> throw new AssertionError("FactionAPI." + m.getName());
            });
            FullName elekName = new FullName("Cornelius", "Elek", FullName.Gender.MALE);
            MemoryAPI elekMem = new Memory();
            elekMem.set("$id", "elek", 0f);
            PersonAPI elek = proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "elek";
                case "getName" -> elekName;
                case "getNameString" -> "Cornelius Elek";
                case "getMemory", "getMemoryWithoutUpdate" -> elekMem;
                case "getFaction" -> indFaction;
                case "getMarket" -> null;
                case "getPortraitSprite" -> "graphics/portraits/portrait_generic.png";
                case "isMale" -> true;
                case "getRank", "getPost" -> "";
                default -> throw new AssertionError("PersonAPI." + m.getName());
            });
            ImportantPeopleAPI.PersonDataAPI elekData = proxy(ImportantPeopleAPI.PersonDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getPerson" -> elek;
                default -> throw new AssertionError("PersonDataAPI." + m.getName());
            });
            ImportantPeopleAPI people = proxy(ImportantPeopleAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getData" -> "elek".equals(a[0]) ? elekData : null;
                case "getPerson" -> "elek".equals(a[0]) ? elek : null;
                default -> throw new AssertionError("ImportantPeopleAPI." + m.getName());
            });

            StarSystemAPI arraySystem = proxy(StarSystemAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getNameWithNoType" -> "Penelope";
                case "getNameWithLowercaseTypeShort" -> "Penelope star system";
                case "getLocation" -> new org.lwjgl.util.vector.Vector2f(1000f, 1000f);
                case "getStar", "getCenter" -> null;
                case "getJumpPoints", "getEntitiesWithTag", "getAllEntities" -> List.of();
                case "getLightColor" -> Color.WHITE;
                default -> throw new AssertionError("arraySystem." + m.getName());
            });
            MemoryAPI arrayMem = new Memory();
            SectorEntityToken arrayEntity = proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getStarSystem", "getContainingLocation" -> arraySystem;
                case "getMemoryWithoutUpdate", "getMemory" -> arrayMem;
                case "getLocationInHyperspace" -> new org.lwjgl.util.vector.Vector2f(1000f, 1000f);
                case "getId" -> "gaDHO_array";
                case "isInHyperspace", "isExpired" -> false;
                case "isAlive" -> true;
                case "getLocation" -> new org.lwjgl.util.vector.Vector2f(100f, 100f);
                default -> throw new AssertionError("arrayEntity." + m.getName());
            });

            StarSystemAPI[] oneslaughtSysRef = new StarSystemAPI[1];
            MemoryAPI rockMem = new Memory();
            SectorEntityToken rockEntity = proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getMemoryWithoutUpdate", "getMemory" -> rockMem;
                case "getId" -> "nameless_rock";
                case "getContainingLocation", "getStarSystem" -> oneslaughtSysRef[0];
                case "getLocationInHyperspace" -> new org.lwjgl.util.vector.Vector2f(2000f, 2000f);
                case "isInHyperspace", "isExpired" -> false;
                case "isAlive" -> true;
                default -> throw new AssertionError("rockEntity." + m.getName());
            });
            MemoryAPI mk1Mem = new Memory();
            mk1Mem.set("$onslaughtMkI", true, 0f);
            SectorEntityToken mk1Entity = proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getMemoryWithoutUpdate", "getMemory" -> mk1Mem;
                case "getId" -> "onslaught_mk1_entity";
                case "getContainingLocation", "getStarSystem" -> oneslaughtSysRef[0];
                case "getLocationInHyperspace" -> new org.lwjgl.util.vector.Vector2f(2000f, 2000f);
                case "isInHyperspace", "isExpired" -> false;
                case "isAlive" -> true;
                default -> throw new AssertionError("mk1Entity." + m.getName());
            });
            StarSystemAPI oneslaughtSystem = proxy(StarSystemAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getAllEntities" -> List.of(rockEntity, mk1Entity);
                case "getEntityById" -> "nameless_rock".equals(a[0]) ? rockEntity : null;
                default -> throw new AssertionError("oneslaughtSystem." + m.getName());
            });
            oneslaughtSysRef[0] = oneslaughtSystem;

            Map<String, Object> persistentData = new HashMap<>();
            persistentData.put(NamelessRock.ONESLAUGHT_SENSOR_ARRAY, arrayEntity);

            InteractionDialogImageVisual defaultVisual =
                    new InteractionDialogImageVisual("illustrations", "sensor_array", 640, 400);
            SectorEntityToken targetEntity = proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "sensor_array_entity";
                case "getName" -> "Sensor Array";
                case "getActivePerson", "getMarket", "getFaction", "getCustomEntityType", "getCustomEntitySpec" -> null;
                case "getCustomDescriptionId" -> "sensor_array";
                case "getCustomInteractionDialogImageVisual" -> defaultVisual;
                case "getMemoryWithoutUpdate", "getMemory" -> entityMem;
                case "getLocation" -> new org.lwjgl.util.vector.Vector2f(0f, 0f);
                default -> throw new AssertionError("targetEntity." + m.getName());
            });

            FullName playerFullName = new FullName("Alex", "Mercer", FullName.Gender.MALE);
            PersonAPI playerPerson = proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
                case "isMale" -> true;
                case "getName" -> playerFullName;
                case "getFaction", "getRank", "getPost" -> null;
                default -> throw new AssertionError("playerPerson." + m.getName());
            });
            CharacterDataAPI charData = proxy(CharacterDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getName" -> "Alex Mercer";
                case "getPerson" -> playerPerson;
                case "getHonorific" -> null;
                case "getMemoryWithoutUpdate" -> playerMem;
                default -> throw new AssertionError("CharacterDataAPI." + m.getName());
            });
            FleetDataAPI fleetData = proxy(FleetDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getMembersListCopy" -> List.of();
                default -> throw new AssertionError("FleetDataAPI." + m.getName());
            });
            MutableValue credits = new MutableValue(10000f);
            CargoAPI cargo = proxy(CargoAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getCredits" -> credits;
                default -> throw new AssertionError("CargoAPI." + m.getName());
            });
            CampaignFleetAPI playerFleet = proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getFleetData" -> fleetData;
                case "getCargo" -> cargo;
                case "getCommander" -> playerPerson;
                case "getName" -> "Player Fleet";
                case "getLocationInHyperspace" -> new org.lwjgl.util.vector.Vector2f(0f, 0f);
                default -> throw new AssertionError("CampaignFleetAPI." + m.getName());
            });
            FactoryAPI factory = proxy(FactoryAPI.class, (p, m, a) -> switch (m.getName()) {
                case "createMemory" -> new Memory();
                case "createCargo" -> null;
                default -> throw new AssertionError("FactoryAPI." + m.getName());
            });
            Global.setFactory(factory);

            IntelManagerAPI intel = proxy(IntelManagerAPI.class, (p, m, a) -> switch (m.getName()) {
                case "hasIntelOfClass", "hasIntel" -> false;
                case "addIntel", "removeIntel", "addIntelToTextPanel", "addCommMessage" -> null;
                default -> throw new AssertionError("IntelManagerAPI." + m.getName());
            });

            RulesAPI trackedRules = proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getBestMatching" -> {
                    @SuppressWarnings("unchecked")
                    RuleAPI matched = engineRules.getBestMatching(
                            (String) a[0], (String) a[1], (InteractionDialogAPI) a[2], (Map<String, MemoryAPI>) a[3]);
                    events.add("FIRE_BEST:" + a[1] + ":" + (matched == null ? "null" : matched.getId()));
                    yield matched;
                }
                case "getAllMatching" -> {
                    @SuppressWarnings("unchecked")
                    List<RuleAPI> rows = engineRules.getAllMatching(
                            (String) a[0], (String) a[1], (InteractionDialogAPI) a[2], (Map<String, MemoryAPI>) a[3]);
                    List<String> ids = new ArrayList<>();
                    for (RuleAPI r : rows) ids.add(r.getId());
                    events.add("FIRE_ALL:" + a[1] + ":" + ids);
                    yield rows;
                }
                case "performTokenReplacement" -> {
                    @SuppressWarnings("unchecked")
                    String replaced = engineRules.performTokenReplacement(
                            (String) a[0], (String) a[1], (SectorEntityToken) a[2], (Map<String, MemoryAPI>) a[3]);
                    yield replaced;
                }
                default -> throw new AssertionError("RulesAPI." + m.getName());
            });

            SectorAPI sector = proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getRules" -> trackedRules;
                case "isExtMode" -> false;
                case "getImportantPeople" -> people;
                case "getPersistentData" -> persistentData;
                case "getStarSystem" -> NamelessRock.NAMELESS_ROCK_LOCATION_ID.equals(a[0]) ? oneslaughtSystem : null;
                case "getIntelManager" -> intel;
                case "getPlayerFleet" -> playerFleet;
                case "getPlayerFaction" -> indFaction;
                case "getPlayerPerson" -> playerPerson;
                case "getPlayerMemoryWithoutUpdate" -> playerMem;
                case "getCharacterData" -> charData;
                case "getMemoryWithoutUpdate" -> globalMem;
                default -> throw new AssertionError("SectorAPI." + m.getName());
            });
            Global.setSector(sector);

            try {
                Field spField = Global.class.getDeclaredField("soundPlayer");
                spField.setAccessible(true);
                spField.set(null, proxy(SoundPlayerAPI.class, (p, m, a) -> null));
            } catch (NoSuchFieldException ignored) {
            }

            LabelAPI dummyLabel = proxy(LabelAPI.class, (p, m, a) -> null);
            TextPanelAPI textPanel = proxy(TextPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "addParagraph", "addPara" -> {
                    String text = String.valueOf(a[0]);
                    if (a.length == 2) {
                        smallTexts.add(text);
                    } else {
                        paragraphs.add(text);
                    }
                    yield dummyLabel;
                }
                case "setFontSmallInsignia", "setFontInsignia" -> null;
                default -> null;
            });

            OptionPanelAPI optionPanel = proxy(OptionPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "clearOptions" -> {
                    options.clear();
                    yield null;
                }
                case "addOption" -> {
                    options.add(a[1] + ":" + a[0]);
                    yield null;
                }
                default -> null;
            });

            VisualPanelAPI visualPanel = proxy(VisualPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "showImageVisual" -> {
                    visualShown = true;
                    yield null;
                }
                default -> null;
            });

            InteractionDialogPlugin plugin = (InteractionDialogPlugin) Proxy.newProxyInstance(
                    RuleBasedDialog.class.getClassLoader(),
                    new Class<?>[]{InteractionDialogPlugin.class, RuleBasedDialog.class},
                    (p, m, a) -> null);

            dialog = proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getTextPanel" -> textPanel;
                case "getOptionPanel" -> optionPanel;
                case "getVisualPanel" -> visualPanel;
                case "getInteractionTarget" -> targetEntity;
                case "getPlugin" -> plugin;
                default -> throw new AssertionError("InteractionDialogAPI." + m.getName());
            });

            mission = new Mission();
            mission.setMissionId("gaDHO");
            mission.setGenRandom(new Random(1L));
            check(mission.create(null, false), "Failed to initialize GADetectHyperspaceOddity mission");
            check(globalMem.getBoolean("$gaDHO_inProgress"), "Expected $gaDHO_inProgress after mission create");
            check(globalMem.get("$gaDHO_ref") == mission, "Expected $gaDHO_ref to point to mission");
        }
    }

    private static List<String> formatRuleOptions(RuleAPI rule) {
        List<String> out = new ArrayList<>();
        for (Option o : rule.getOptions()) {
            out.add(o.id + ":" + o.text);
        }
        return out;
    }

    private static void verifyLoadedRules(
            Map<String, RuleAPI> byId,
            boolean startCanonicalTranslated,
            boolean startDeniedTranslated,
            boolean endElekCanonicalTranslated,
            boolean endElekBTranslated,
            List<String> stockStartText
    ) {
        RuleAPI start = byId.get("gaDHOjustFoundArrayStart");
        RuleAPI startDenied = byId.get("gaDHOjustFoundArrayStartDeniedE");
        RuleAPI endElek = byId.get("gaDHOjustFoundArrayEndElek");
        RuleAPI endElekB = byId.get("gaDHOjustFoundArrayEndElekB");
        check(start != null && startDenied != null && endElek != null && endElekB != null,
                "Missing target rules");

        check(start.getText().equals(stockStartText),
                "gaDHOjustFoundArrayStart text lines drifted: " + start.getText());
        check(startDenied.getText().equals(stockStartText),
                "gaDHOjustFoundArrayStartDeniedE text lines drifted: " + startDenied.getText());

        check(formatRuleOptions(start).equals(startCanonicalTranslated ? START_OPTS_ZH : START_OPTS_EN),
                "gaDHOjustFoundArrayStart options mismatch: " + formatRuleOptions(start));
        check(formatRuleOptions(startDenied).equals(startDeniedTranslated ? START_OPTS_ZH : START_OPTS_EN),
                "gaDHOjustFoundArrayStartDeniedE options mismatch: " + formatRuleOptions(startDenied));

        check(start.getScriptCopy().size() == 3 && startDenied.getScriptCopy().size() == 3,
                "Expected 3 script expressions on Start/StartDeniedE");
        check(endElek.getScriptCopy().size() == 2 && endElekB.getScriptCopy().size() == 4,
                "Expected 2/4 script expressions on EndElek/EndElekB");

        check(endElek.getText().equals(List.of(endElekCanonicalTranslated ? END_ELEK_TEXT_ZH : END_ELEK_TEXT_EN)),
                "gaDHOjustFoundArrayEndElek text mismatch: " + endElek.getText());
        check(endElekB.getText().equals(List.of(endElekBTranslated ? END_ELEK_TEXT_ZH : END_ELEK_TEXT_EN)),
                "gaDHOjustFoundArrayEndElekB text mismatch: " + endElekB.getText());

        check(formatRuleOptions(endElek).equals(endElekCanonicalTranslated ? END_ELEK_OPTS_ZH : END_ELEK_OPTS_EN),
                "gaDHOjustFoundArrayEndElek options mismatch: " + formatRuleOptions(endElek));
        check(formatRuleOptions(endElekB).equals(endElekBTranslated ? END_ELEK_OPTS_ZH : END_ELEK_OPTS_EN),
                "gaDHOjustFoundArrayEndElekB options mismatch: " + formatRuleOptions(endElekB));
    }

    private static void exerciseLayer(
            String label,
            Path csvPath,
            Path scratch,
            boolean isBaseOrCand,
            boolean isCand,
            List<String> stockStartText
    ) throws Exception {
        LoadResult loaded = loadRulesNative(csvPath, scratch.resolve("run-" + label));
        verifyLoadedRules(
                loaded.byId,
                isBaseOrCand,
                isCand,
                isBaseOrCand,
                isCand,
                stockStartText
        );

        // 1. OpenInteractionDialog positive control: StartDeniedE ($gaDHO_inProgress && $gaDHO_rejectedOffer)
        Scene sDeniedOpen = new Scene();
        sDeniedOpen.entityMem.set("$oneslaughtSensorArray", true, 0f);
        sDeniedOpen.globalMem.set("$gaDHO_rejectedOffer", true, 0f);
        check(FireBest.fire(null, sDeniedOpen.dialog, sDeniedOpen.memoryMap, "OpenInteractionDialog"),
                label + ": StartDeniedE OpenInteractionDialog failed");
        check(sDeniedOpen.events.contains("FIRE_BEST:OpenInteractionDialog:gaDHOjustFoundArrayStartDeniedE"),
                label + ": expected gaDHOjustFoundArrayStartDeniedE, got " + sDeniedOpen.events);
        check(sDeniedOpen.visualShown, label + ": ShowDefaultVisual did not show visual");
        String expectedAddText = isCand ? START_ADD_TEXT_ZH : START_ADD_TEXT_EN;
        check(sDeniedOpen.paragraphs.contains(ARRAY_DESC_TEXT)
                && sDeniedOpen.paragraphs.contains(expectedAddText),
                label + ": StartDeniedE paragraphs mismatch: " + sDeniedOpen.paragraphs);
        check(sDeniedOpen.options.equals(isCand ? START_OPTS_ZH : START_OPTS_EN),
                label + ": StartDeniedE options mismatch: " + sDeniedOpen.options);

        // 2. OpenInteractionDialog positive control: canonical Start (!$gaDHO_inProgress)
        Scene sNormalOpen = new Scene();
        sNormalOpen.entityMem.set("$oneslaughtSensorArray", true, 0f);
        sNormalOpen.globalMem.unset("$gaDHO_inProgress");
        check(FireBest.fire(null, sNormalOpen.dialog, sNormalOpen.memoryMap, "OpenInteractionDialog"),
                label + ": canonical Start OpenInteractionDialog failed");
        check(sNormalOpen.events.contains("FIRE_BEST:OpenInteractionDialog:gaDHOjustFoundArrayStart"),
                label + ": expected gaDHOjustFoundArrayStart, got " + sNormalOpen.events);
        check(sNormalOpen.paragraphs.contains(ARRAY_DESC_TEXT)
                && sNormalOpen.paragraphs.contains(isBaseOrCand ? START_ADD_TEXT_ZH : START_ADD_TEXT_EN),
                label + ": canonical Start paragraphs mismatch: " + sNormalOpen.paragraphs);
        check(sNormalOpen.options.equals(isBaseOrCand ? START_OPTS_ZH : START_OPTS_EN),
                label + ": canonical Start options mismatch: " + sNormalOpen.options);

        // 3. OpenInteractionDialog positive control: gaDHOarrayStart ($gaDHO_object && stage == GO_TO_ARRAY) wins over StartDeniedE
        Scene sAcceptedOpen = new Scene();
        sAcceptedOpen.entityMem.set("$oneslaughtSensorArray", true, 0f);
        sAcceptedOpen.entityMem.set("$gaDHO_object", true, 0f);
        sAcceptedOpen.globalMem.set("$gaDHO_gotScanPackage", true, 0f);
        sAcceptedOpen.mission.checkStageChangesAndTriggers(sAcceptedOpen.dialog, sAcceptedOpen.memoryMap);
        check(FireBest.fire(null, sAcceptedOpen.dialog, sAcceptedOpen.memoryMap, "OpenInteractionDialog"),
                label + ": gaDHOarrayStart failed");
        check(sAcceptedOpen.events.contains("FIRE_BEST:OpenInteractionDialog:gaDHOarrayStart"),
                label + ": expected gaDHOarrayStart, got " + sAcceptedOpen.events);

        // 4. OpenInteractionDialog negative controls:
        //    (a) $global.foundOneslaught = true blocks both Start and StartDeniedE (falls back to defaultOpenDialog)
        Scene sNegFound = new Scene();
        sNegFound.entityMem.set("$oneslaughtSensorArray", true, 0f);
        sNegFound.globalMem.set("$foundOneslaught", true, 0f);
        sNegFound.globalMem.set("$gaDHO_rejectedOffer", true, 0f);
        RuleAPI negFoundHit = Global.getSector().getRules().getBestMatching(
                null, "OpenInteractionDialog", sNegFound.dialog, sNegFound.memoryMap);
        check(negFoundHit != null && "defaultOpenDialog".equals(negFoundHit.getId()),
                label + ": $foundOneslaught=true matched unexpected rule: "
                        + (negFoundHit == null ? "null" : negFoundHit.getId()));

        //    (b) $gaDHO_inProgress=true with !$gaDHO_rejectedOffer and !$gaDHO_object falls back to defaultOpenDialog
        Scene sNegInProgress = new Scene();
        sNegInProgress.entityMem.set("$oneslaughtSensorArray", true, 0f);
        RuleAPI negInProgHit = Global.getSector().getRules().getBestMatching(
                null, "OpenInteractionDialog", sNegInProgress.dialog, sNegInProgress.memoryMap);
        check(negInProgHit != null && "defaultOpenDialog".equals(negInProgHit.getId()),
                label + ": inProgress without rejectedOffer matched unexpected rule: "
                        + (negInProgHit == null ? "null" : negInProgHit.getId()));

        // Each specialized response wins alone. Do not assume a winner for tied conditions.
        for (String branch : List.of("3", "3e1", "3alt1")) {
            Scene investigation = new Scene();
            investigation.globalMem.set("$gaDHO_rejectedOffer", branch.equals("3alt1"), 0f);
            investigation.globalMem.set("$gaIntro2_missionCompleted", branch.equals("3e1"), 0f);
            investigation.entityMem.set("$option", "gaDHO_justFoundArray3", 0f);
            String rid = "gaDHOjustFoundArray" + branch;
            check(FireBest.fire(null, investigation.dialog, investigation.memoryMap, "DialogOptionSelected")
                    && investigation.events.contains("FIRE_BEST:DialogOptionSelected:" + rid),
                    label + ": wrong investigation branch: " + investigation.events);
            if (branch.equals("3")) continue;
            boolean translated = branch.equals("3alt1") ? isCand : isBaseOrCand;
            check(investigation.options.equals(List.of("gaDHO_justFoundArray3e2:" + (translated ? "继续" : "Continue"))),
                    label + ": investigation option drift: " + investigation.options);
            if (branch.equals("3alt1")) {
                check(String.join(" ", investigation.paragraphs).contains("and rejected his offer."),
                        label + ": rejected-offer paragraph missing");
            }
            investigation.entityMem.set("$option", "gaDHO_justFoundArray3e2", 0f);
            RuleAPI next = Global.getSector().getRules().getBestMatching(
                    null, "DialogOptionSelected", investigation.dialog, investigation.memoryMap);
            check(next != null && "gaDHOjustFoundArray3e2".equals(next.getId()), label + ": wrong Continue receiver");
        }

        // 5. DialogOptionSelected: gaDHO_justFoundArray5 ($rejectedOffer) -> gaDHOjustFoundArray5alt -> gaDHO_justFoundArrayEndElek -> gaDHOjustFoundArrayEndElekB
        Scene sEndElekB = new Scene();
        sEndElekB.globalMem.set("$gaDHO_rejectedOffer", true, 0f);
        sEndElekB.entityMem.set("$option", "gaDHO_justFoundArray5", 0f);
        RuleAPI r5alt = Global.getSector().getRules().getBestMatching(
                null, "DialogOptionSelected", sEndElekB.dialog, sEndElekB.memoryMap);
        check(r5alt != null && "gaDHOjustFoundArray5alt".equals(r5alt.getId()),
                label + ": expected gaDHOjustFoundArray5alt, got " + (r5alt == null ? "null" : r5alt.getId()));
        check(r5alt.getOptions().stream().map(o -> o.id).toList()
                .equals(List.of("gaDHO_justFoundArrayEndAbyss", "gaDHO_justFoundArrayEndElek")),
                label + ": gaDHOjustFoundArray5alt options mismatch");
        sEndElekB.smallTexts.clear();
        r5alt.getScriptCopy().get(0).execute(r5alt.getId(), sEndElekB.dialog, sEndElekB.memoryMap);
        r5alt.getScriptCopy().get(1).execute(r5alt.getId(), sEndElekB.dialog, sEndElekB.memoryMap);
        check(sEndElekB.smallTexts.equals(List.of(isBaseOrCand ? COORD_SMALL_ZH : COORD_SMALL_EN)),
                label + ": gaDHOjustFoundArray5alt AddTextSmall mismatch: " + sEndElekB.smallTexts);
        check(sEndElekB.globalMem.getBoolean("$gaDHO_foundArrayFirst"),
                label + ": $gaDHO_foundArrayFirst not set");

        sEndElekB.paragraphs.clear();
        sEndElekB.options.clear();
        sEndElekB.entityMem.set("$option", "gaDHO_justFoundArrayEndElek", 0f);
        check(FireBest.fire(null, sEndElekB.dialog, sEndElekB.memoryMap, "DialogOptionSelected"),
                label + ": gaDHOjustFoundArrayEndElekB failed");
        check(sEndElekB.events.contains("FIRE_BEST:DialogOptionSelected:gaDHOjustFoundArrayEndElekB"),
                label + ": expected gaDHOjustFoundArrayEndElekB, got " + sEndElekB.events);
        check(sEndElekB.paragraphs.equals(List.of(isCand ? END_ELEK_TEXT_ZH : END_ELEK_TEXT_EN)),
                label + ": EndElekB text mismatch: " + sEndElekB.paragraphs);
        check(sEndElekB.options.equals(isCand ? END_ELEK_OPTS_ZH : END_ELEK_OPTS_EN),
                label + ": EndElekB options mismatch: " + sEndElekB.options);
        // Critical control checks on EndElekB: unset $global.gaDHO_rejectedOffer, set ChangedMind, stage -> ARRAY_THEN_ELEK
        check(sEndElekB.globalMem.getBoolean("$gaDHO_arrayFirstThenElek"),
                label + ": $gaDHO_arrayFirstThenElek not set by EndElekB");
        check(!sEndElekB.globalMem.contains("$gaDHO_rejectedOffer"),
                label + ": $gaDHO_rejectedOffer was NOT unset by EndElekB");
        check(sEndElekB.globalMem.getBoolean("$gaDHO_rejectedOfferChangedMind"),
                label + ": $gaDHO_rejectedOfferChangedMind not set by EndElekB");
        check(sEndElekB.mission.getCurrentStage() == Stage.ARRAY_THEN_ELEK,
                label + ": stage did not advance to ARRAY_THEN_ELEK, got " + sEndElekB.mission.getCurrentStage());

        // 6. Canonical EndElek (!$gaDHO_rejectedOffer)
        Scene sEndElek = new Scene();
        sEndElek.entityMem.set("$option", "gaDHO_justFoundArrayEndElek", 0f);
        check(FireBest.fire(null, sEndElek.dialog, sEndElek.memoryMap, "DialogOptionSelected"),
                label + ": canonical gaDHOjustFoundArrayEndElek failed");
        check(sEndElek.events.contains("FIRE_BEST:DialogOptionSelected:gaDHOjustFoundArrayEndElek"),
                label + ": expected gaDHOjustFoundArrayEndElek, got " + sEndElek.events);
        check(sEndElek.paragraphs.equals(List.of(isBaseOrCand ? END_ELEK_TEXT_ZH : END_ELEK_TEXT_EN)),
                label + ": EndElek text mismatch: " + sEndElek.paragraphs);
        check(sEndElek.options.equals(isBaseOrCand ? END_ELEK_OPTS_ZH : END_ELEK_OPTS_EN),
                label + ": EndElek options mismatch: " + sEndElek.options);
        check(sEndElek.globalMem.getBoolean("$gaDHO_arrayFirstThenElek")
                && !sEndElek.globalMem.contains("$gaDHO_rejectedOfferChangedMind")
                && sEndElek.mission.getCurrentStage() == Stage.ARRAY_THEN_ELEK,
                label + ": canonical EndElek side-effects mismatch");

        // 7. Declined-twice negative gate ($gaDHO_declinedTwice2 = true): EndElek option is not offered
        Scene sDeclined2 = new Scene();
        sDeclined2.globalMem.set("$gaDHO_rejectedOffer", true, 0f);
        sDeclined2.globalMem.set("$gaDHO_declinedTwice2", true, 0f);
        sDeclined2.entityMem.set("$option", "gaDHO_justFoundArray5", 0f);
        RuleAPI r5alt2 = Global.getSector().getRules().getBestMatching(
                null, "DialogOptionSelected", sDeclined2.dialog, sDeclined2.memoryMap);
        check(r5alt2 != null && "gaDHOjustFoundArray5alt2".equals(r5alt2.getId()),
                label + ": expected gaDHOjustFoundArray5alt2");
        check(r5alt2.getOptions().stream().map(o -> o.id).toList().equals(List.of("gaDHO_justFoundArrayEndAbyss")),
                label + ": declinedTwice2 should only offer Abyss");

        // 8. Unmatched option negative control
        Scene sBogus = new Scene();
        sBogus.globalMem.set("$gaDHO_rejectedOffer", true, 0f);
        sBogus.entityMem.set("$option", "gaDHO_bogusOption", 0f);
        check(!FireBest.fire(null, sBogus.dialog, sBogus.memoryMap, "DialogOptionSelected"),
                label + ": bogus option unexpectedly matched");
        check(sBogus.globalMem.getBoolean("$gaDHO_rejectedOffer")
                && !sBogus.globalMem.contains("$gaDHO_arrayFirstThenElek")
                && !sBogus.globalMem.contains("$gaDHO_rejectedOfferChangedMind"),
                label + ": bogus option mutated global memory");
    }

    private static void verifyParserRejectsDollarOption(Path candCsv, Path scratch, String ruleId, String rowPrefix, String nextRowPrefix) throws Exception {
        Path badCsv = scratch.resolve("bad-" + ruleId + ".csv");
        String rawIso = Files.readString(candCsv, StandardCharsets.ISO_8859_1);
        int rowStart = rawIso.indexOf(rowPrefix);
        check(rowStart >= 0 && rowStart == rawIso.lastIndexOf(rowPrefix),
                "Expected exactly one row for " + ruleId);
        int rowEnd = rawIso.indexOf("\n" + nextRowPrefix, rowStart);
        check(rowEnd > rowStart, "Could not locate row end for " + ruleId);
        String row = rawIso.substring(rowStart, rowEnd);
        int lastComma = row.lastIndexOf(',');
        int secondLastComma = row.lastIndexOf(',', lastComma - 1);
        check(secondLastComma > 0 && row.substring(secondLastComma + 1, lastComma).contains("defaultLeave"),
                "Unexpected CSV columns in " + ruleId);
        String mutated = rawIso.substring(0, rowStart + secondLastComma + 1)
                + "$badOption:invalid"
                + rawIso.substring(rowStart + lastComma);
        Files.writeString(badCsv, mutated, StandardCharsets.ISO_8859_1);
        try {
            loadRulesNative(badCsv, scratch.resolve("load-bad-" + ruleId));
            throw new AssertionError("Parser accepted $-prefixed option id on " + ruleId);
        } catch (java.lang.reflect.InvocationTargetException ex) {
            Throwable cause = ex.getCause();
            while (cause.getCause() != null) cause = cause.getCause();
            check(String.valueOf(cause.getMessage()).contains("Option id starts with $ for rule [" + ruleId + "]"),
                    "Unexpected parser rejection for " + ruleId + ": " + cause);
            System.out.println("Parser negative control (" + ruleId + "): " + cause.getMessage());
        }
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

        List<String> stockStartText = stockRes.byId.get("gaDHOjustFoundArrayStart").getText();
        check(stockRes.byId.get("gaDHOjustFoundArrayStartDeniedE").getText().equals(stockStartText),
                "Stock StartDeniedE text lines differ from Start");

        exerciseLayer("stock", stockCsv, scratch, false, false, stockStartText);
        exerciseLayer("base", baseCsv, scratch, true, false, stockStartText);
        exerciseLayer("cand", candCsv, scratch, true, true, stockStartText);

        verifyParserRejectsDollarOption(
                candCsv,
                scratch,
                "gaDHOjustFoundArrayStartDeniedE",
                "gaDHOjustFoundArrayStartDeniedE,OpenInteractionDialog,",
                "gaDHOjustFoundArrayStart,");
        verifyParserRejectsDollarOption(
                candCsv,
                scratch,
                "gaDHOjustFoundArrayEndElekB",
                "gaDHOjustFoundArrayEndElekB,DialogOptionSelected,",
                "gaDHOjustFoundArrayEndAbyss,");

        System.out.println("PASS VerifyDhoFollowupNative: rules=10627, warnings="
                + stockRes.warnings.size()
                + ", StartDeniedE(open+negControls)+3alt1(continue+negControls)+EndElekB(unset+stage+negControls)=OK");
    }
}
