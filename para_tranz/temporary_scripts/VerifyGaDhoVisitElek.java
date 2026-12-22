import com.fs.starfarer.api.FactoryAPI;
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
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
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
import com.fs.starfarer.api.impl.campaign.FleetInteractionDialogPluginImpl;
import com.fs.starfarer.api.impl.campaign.RuleBasedInteractionDialogPluginImpl;
import com.fs.starfarer.api.impl.campaign.missions.academy.GADetectHyperspaceOddity;
import com.fs.starfarer.api.impl.campaign.missions.academy.GADetectHyperspaceOddity.Stage;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireAll;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.api.impl.campaign.world.NamelessRock;
import com.fs.starfarer.api.util.Misc;
import com.fs.starfarer.api.util.Misc.Token;
import com.fs.starfarer.api.util.MutableValue;
import com.fs.starfarer.campaign.rules.Memory;
import com.fs.starfarer.campaign.rules.Rules;
import com.fs.util.C;
import java.awt.Color;
import java.lang.reflect.Method;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.regex.Matcher;
import org.json.JSONArray;
import org.json.JSONObject;

/** Full-table Windows RC9 dispatch for gaDHOvisitElek* targets and junctions. */
public final class VerifyGaDhoVisitElek {
    private static final String OPEN = "OpenInteractionDialog", CLICK = "DialogOptionSelected";
    private static final String POPULATE = "PopulateOptions", INTERCEPT = "FireAllIntercept";
    private static final List<String> TRACE = new ArrayList<>();
    private static final Map<String, String> BODIES = new TreeMap<>();
    private static final Map<String, List<String>> MENUS = new TreeMap<>();
    private static final Map<String, List<String>> SMALL_TEXTS = new TreeMap<>();
    private static final Map<String, List<Map<String, List<String>>>> HIGHLIGHTS = new TreeMap<>();
    private static final Class<?> RENDERER;
    private static final Method MATCHER;
    private static JSONObject rows;
    private static Set<String> targets, neighbors;
    private static Method best, all;
    private static int dispatches;

    static {
        try {
            RENDERER = Class.forName("com.fs.starfarer.ui.oO0o").getMethod("getRenderer").getReturnType();
            MATCHER = RENDERER.getMethod("o00000", String[].class);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    private static void check(boolean ok, String message) {
        VerifyAddTextSmall.check(ok, message);
    }

    private static void seed(Class<?> type, Object object, String field, Object value)
            throws ReflectiveOperationException {
        var member = type.getDeclaredField(field);
        member.setAccessible(true);
        member.set(object, value);
    }

    private static List<String> rendererSpans(String body, String[] words) throws Exception {
        var renderer = RENDERER.getConstructor().newInstance();
        var textField = RENDERER.getDeclaredField("õo0000");
        textField.setAccessible(true);
        textField.set(renderer, body);
        var maskField = RENDERER.getDeclaredField("if.new");
        maskField.setAccessible(true);
        MATCHER.invoke(renderer, (Object) words);
        var mask = (boolean[]) maskField.get(renderer);
        var out = new ArrayList<String>();
        for (int i = 0; i < body.length(); ) {
            if (!mask[i]) {
                i++;
                continue;
            }
            int j = i + 1;
            while (j < body.length() && mask[j]) {
                j++;
            }
            out.add(body.substring(i, j));
            i = j;
        }
        return out;
    }

    private static final class Mission extends GADetectHyperspaceOddity {
        @Override
        protected boolean create(com.fs.starfarer.api.campaign.econ.MarketAPI market, boolean barEvent) {
            return super.create(market, barEvent);
        }

        // Skip spawning the background pirate patrol at the array; keep all stage transitions and triggers real.
        @Override
        public void triggerCreateFleet(
                com.fs.starfarer.api.impl.campaign.missions.hub.HubMissionWithTriggers.FleetSize size,
                com.fs.starfarer.api.impl.campaign.missions.hub.HubMissionWithTriggers.FleetQuality quality,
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
            var action = params.get(0).getString(mem);
            boolean result = super.callEvent(ruleId, dialog, params, mem);
            check(result, "GADetectHyperspaceOddity action failed: " + action);
            TRACE.add("call:" + ruleId + ":" + action + ":" + getCurrentStage());
            return result;
        }
    }

    private static final class Scene {
        final String name;
        final MemoryAPI entityMem = new Memory(), global = new Memory(), player = new Memory();
        final MemoryAPI elekMem = new Memory(), factionMem = new Memory(), marketMem = new Memory();
        final Map<String, MemoryAPI> mem = new HashMap<>();
        final Map<String, Object> persistentData = new HashMap<>();
        final Map<String, String> menu = new LinkedHashMap<>();
        final List<String> winners = new ArrayList<>();
        final List<String> normalParas = new ArrayList<>();
        final List<String> smallParas = new ArrayList<>();
        final List<String[]> highlightCalls = new ArrayList<>();
        final List<RuleAPI> publishers = new ArrayList<>();
        final CoreRuleTokenReplacementGeneratorImpl tokenGen = new CoreRuleTokenReplacementGeneratorImpl();
        final SectorEntityToken target;
        final PersonAPI elek;
        final PersonAPI[] activePerson = new PersonAPI[1];
        final InteractionDialogAPI dialog;
        final Mission mission;
        final MutableValue credits = new MutableValue(10000f) {
            @Override
            public void add(float amount) {
                super.add(amount);
                TRACE.add("credits:+" + (int) amount + "=" + (int) get());
            }
        };
        boolean fontSmall;
        String lastNormalPara;

        Scene(String name, boolean male, int fleetSize, Stage startStage, boolean metElek,
              boolean rejectedOffer, boolean arrayFirstThenElek, boolean arrayFirstThenAbyss,
              boolean foundOneslaught, boolean elekRevealedZGR) throws Exception {
            this.name = name;
            TRACE.add("scene:" + name);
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
            global.set("$isDevMode", false, 0f);
            global.set("$gaDHO_rejectedOffer", rejectedOffer, 0f);
            global.set("$gaDHO_elekRevealedZGRasPatron", elekRevealedZGR, 0f);
            if (arrayFirstThenElek || arrayFirstThenAbyss) {
                global.set("$gaDHO_foundArrayFirst", true, 0f);
            }

            var elekFaction = VerifyAddTextSmall.proxy(FactionAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "independent";
                case "getMemory" -> factionMem;
                case "getEntityNamePrefix" -> "independent";
                case "getDisplayName", "getDisplayNameLong" -> "Independents";
                case "getPersonNamePrefixAOrAn" -> "an";
                case "getDisplayNameIsOrAre" -> "are";
                case "getDisplayNameWithArticle", "getDisplayNameLongWithArticle" -> "the Independents";
                case "getRelationship" -> 0f;
                case "getColor", "getBaseUIColor", "getBrightUIColor", "getDarkUIColor" -> Color.WHITE;
                default -> throw new AssertionError(m);
            });
            var elekFullName = new FullName("Cornelius", "Elek", Gender.MALE);
            elek = VerifyAddTextSmall.proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "elek";
                case "getName" -> elekFullName;
                case "getNameString" -> "Cornelius Elek";
                case "getMemory", "getMemoryWithoutUpdate" -> elekMem;
                case "getFaction" -> elekFaction;
                case "getMarket" -> null;
                case "getPortraitSprite" -> "graphics/portraits/portrait_generic.png";
                case "isMale" -> true;
                case "getRank", "getPost" -> "";
                default -> throw new AssertionError(m);
            });
            var elekData = VerifyAddTextSmall.proxy(ImportantPeopleAPI.PersonDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getPerson" -> elek;
                default -> throw new AssertionError(m);
            });
            var people = VerifyAddTextSmall.proxy(ImportantPeopleAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getData" -> "elek".equals(a[0]) ? elekData : null;
                case "getPerson" -> "elek".equals(a[0]) ? elek : null;
                default -> throw new AssertionError(m);
            });

            var arrayMem = new Memory();
            var rockMem = new Memory();
            var mk1Mem = new Memory();
            mk1Mem.set("$onslaughtMkI", true, 0f);
            var arraySystem = VerifyAddTextSmall.proxy(StarSystemAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getNameWithNoType" -> "Penelope";
                case "getNameWithLowercaseTypeShort" -> "Penelope star system";
                case "getLocation" -> new org.lwjgl.util.vector.Vector2f(1000f, 1000f);
                case "getStar", "getCenter" -> null;
                case "getJumpPoints", "getEntitiesWithTag", "getAllEntities" -> List.of();
                case "getLightColor" -> Color.WHITE;
                default -> throw new AssertionError(m);
            });
            var arrayEntity = VerifyAddTextSmall.proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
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
            var rockEntity = VerifyAddTextSmall.proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getMemoryWithoutUpdate", "getMemory" -> rockMem;
                case "getId" -> "nameless_rock";
                case "getContainingLocation", "getStarSystem" -> oneslaughtSystemRef[0];
                case "getLocationInHyperspace" -> new org.lwjgl.util.vector.Vector2f(2000f, 2000f);
                case "isInHyperspace", "isExpired" -> false;
                case "isAlive" -> true;
                default -> throw new AssertionError(m);
            });
            var mk1Entity = VerifyAddTextSmall.proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getMemoryWithoutUpdate", "getMemory" -> mk1Mem;
                case "getId" -> "onslaught_mk1_entity";
                case "getContainingLocation", "getStarSystem" -> oneslaughtSystemRef[0];
                case "getLocationInHyperspace" -> new org.lwjgl.util.vector.Vector2f(2000f, 2000f);
                case "isInHyperspace", "isExpired" -> false;
                case "isAlive" -> true;
                default -> throw new AssertionError(m);
            });
            var oneslaughtSystem = VerifyAddTextSmall.proxy(StarSystemAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getAllEntities" -> List.of(rockEntity, mk1Entity);
                case "getEntityById" -> "nameless_rock".equals(a[0]) ? rockEntity : null;
                default -> throw new AssertionError(m);
            });
            oneslaughtSystemRef[0] = oneslaughtSystem;
            persistentData.put(NamelessRock.ONESLAUGHT_SENSOR_ARRAY, arrayEntity);

            var defaultImage = new InteractionDialogImageVisual("illustrations", "galatia_academy", 640, 400);
            var customPlugin = VerifyAddTextSmall.proxy(CustomCampaignEntityPlugin.class, (p, m, a) -> {
                check(m.getName().equals("advance"), m.toString());
                return null;
            });
            target = VerifyAddTextSmall.proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getMarket", "getFaction", "getCustomEntityType" -> null;
                case "getName" -> "Galatia Academy";
                case "getActivePerson" -> activePerson[0];
                case "setActivePerson" -> {
                    activePerson[0] = (PersonAPI) a[0];
                    TRACE.add("activePerson:" + (activePerson[0] == null ? "null" : activePerson[0].getId()));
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

            var playerName = new FullName("Player", "Fixture", male ? Gender.MALE : Gender.FEMALE);
            var playerPerson = VerifyAddTextSmall.proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
                case "isMale" -> male;
                case "getName" -> playerName;
                case "getFaction", "getRank", "getPost" -> null;
                default -> throw new AssertionError(m);
            });
            var charData = VerifyAddTextSmall.proxy(CharacterDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getName" -> "Player Fixture";
                case "getPerson" -> playerPerson;
                case "getHonorific" -> null;
                case "getMemoryWithoutUpdate" -> player;
                default -> throw new AssertionError(m);
            });
            var member = VerifyAddTextSmall.proxy(FleetMemberAPI.class, (p, m, a) -> switch (m.getName()) {
                case "isFighterWing" -> false;
                default -> throw new AssertionError(m);
            });
            var members = new ArrayList<FleetMemberAPI>();
            for (int i = 0; i < fleetSize; ++i) {
                members.add(member);
            }
            var fleetData = VerifyAddTextSmall.proxy(FleetDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getMembersListCopy" -> members;
                default -> throw new AssertionError(m);
            });
            var cargo = VerifyAddTextSmall.proxy(CargoAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getCredits" -> credits;
                default -> throw new AssertionError(m);
            });
            var fleet = VerifyAddTextSmall.proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getFleetData" -> fleetData;
                case "getCargo" -> cargo;
                case "getCommander" -> playerPerson;
                case "getName" -> "Player Fleet Fixture";
                case "getFlagship" -> null;
                case "getLocationInHyperspace" -> new org.lwjgl.util.vector.Vector2f(0f, 0f);
                case "getMarket", "getFaction", "getActivePerson" -> null;
                default -> throw new AssertionError(m);
            });
            var factory = VerifyAddTextSmall.proxy(FactoryAPI.class, (p, m, a) -> switch (m.getName()) {
                case "createMemory" -> new Memory();
                case "createCargo" -> null;
                default -> throw new AssertionError(m);
            });
            Global.setFactory(factory);
            var intel = VerifyAddTextSmall.proxy(IntelManagerAPI.class, (p, m, a) -> switch (m.getName()) {
                case "hasIntelOfClass", "hasIntel" -> false;
                case "addIntel", "removeIntel", "addIntelToTextPanel", "addCommMessage" -> { yield null; }
                default -> throw new AssertionError(m);
            });
            var panel = VerifyAddTextSmall.proxy(TextPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "setFontSmallInsignia" -> { fontSmall = true; yield null; }
                case "setFontInsignia" -> { fontSmall = false; yield null; }
                case "addParagraph" -> {
                    check(a[0] instanceof String, m.toString());
                    var str = (String) a[0];
                    if (a.length == 2 || fontSmall) {
                        var color = a.length == 2 ? (Color) a[1] : null;
                        smallParas.add(str + "|color=" + (color == null ? "null" : Integer.toHexString(color.getRGB())));
                    } else {
                        normalParas.add(str);
                        lastNormalPara = str;
                    }
                    yield null;
                }
                case "highlightInLastPara" -> {
                    if (a.length == 1 && a[0] instanceof String[] arr) {
                        highlightCalls.add(arr);
                    }
                    yield null;
                }
                default -> throw new AssertionError(m);
            });
            var options = VerifyAddTextSmall.proxy(OptionPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "clearOptions" -> { menu.clear(); TRACE.add("clear"); yield null; }
                case "setShortcut" -> { TRACE.add("shortcut:" + a[0]); yield null; }
                case "addOption" -> {
                    var label = (String) a[0];
                    var id = (String) a[1];
                    check(publishers.stream().flatMap(r -> r.getOptions().stream())
                        .anyMatch(o -> o.id.equals(id) && (o.text.equals(label) || tokens(null, o.text).equals(label))),
                        "unexpected option: " + id + " " + label);
                    check(menu.put(id, label) == null, "duplicate menu option: " + id);
                    TRACE.add("add:" + id);
                    yield null;
                }
                default -> throw new AssertionError(m);
            });
            var visual = VerifyAddTextSmall.proxy(VisualPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "showPersonInfo" -> {
                    TRACE.add("visual:person:" + ((PersonAPI) a[0]).getId());
                    yield null;
                }
                case "showImageVisual" -> {
                    TRACE.add("visual:default");
                    yield null;
                }
                default -> throw new AssertionError(m);
            });

            var delegate = new RuleBasedInteractionDialogPluginImpl();
            dialog = VerifyAddTextSmall.proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getTextPanel" -> panel;
                case "getOptionPanel" -> options;
                case "getVisualPanel" -> visual;
                case "getInteractionTarget" -> target;
                case "getPlugin" -> delegate;
                default -> throw new AssertionError(m);
            });
            seed(RuleBasedInteractionDialogPluginImpl.class, delegate, "dialog", dialog);
            seed(RuleBasedInteractionDialogPluginImpl.class, delegate, "memoryMap", mem);

            var rules = VerifyAddTextSmall.proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getBestMatching" -> {
                    check(a[3] == mem, "wrong scopes");
                    var trigger = (String) a[1];
                    var rule = (RuleAPI) best.invoke(null, a);
                    if (trigger.equals(INTERCEPT)) {
                        check(rule == null, "unexpected global intercept");
                        TRACE.add("intercept:none");
                    } else if (rule != null) {
                        winners.add(rule.getId());
                        record("best:" + trigger + ":", List.of(rule));
                    } else {
                        TRACE.add("best:" + trigger + ":null");
                    }
                    yield rule;
                }
                case "getAllMatching" -> {
                    var trigger = (String) a[1];
                    check(a[3] == mem && trigger.equals(entityMem.getString("$fireAllTrigger")),
                        "wrong FireAll: " + trigger);
                    @SuppressWarnings("unchecked") var found = (List<RuleAPI>) all.invoke(null, a);
                    record("all:" + trigger + ":", found);
                    yield found;
                }
                case "performTokenReplacement" -> tokens((String) a[0], (String) a[1]);
                default -> throw new AssertionError(m);
            });

            Global.setSector(VerifyAddTextSmall.proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getRules" -> rules;
                case "getPlayerFleet" -> fleet;
                case "getPlayerPerson" -> playerPerson;
                case "getCharacterData" -> charData;
                case "getFactory" -> factory;
                case "getMemoryWithoutUpdate", "getMemory" -> global;
                case "getPersistentData" -> persistentData;
                case "getImportantPeople" -> people;
                case "getIntelManager" -> intel;
                case "getStarSystem" -> NamelessRock.NAMELESS_ROCK_LOCATION_ID.equals(a[0]) ? oneslaughtSystem : null;
                case "adjustPlayerReputation" -> {
                    var env = (RepActionEnvelope) a[0];
                    var who = (PersonAPI) a[1];
                    if (env.param instanceof CustomRepImpact impact) {
                        TRACE.add("rep:" + (who == null ? "null" : who.getId()) + ":" + impact.limit + ":" + impact.delta);
                    } else {
                        TRACE.add("rep:" + (who == null ? "null" : who.getId()) + ":" + env.action);
                    }
                    yield new ReputationAdjustmentResult(0.01f);
                }
                default -> throw new AssertionError(m);
            }));

            mission = new Mission();
            check(mission.create(null, false), "GADetectHyperspaceOddity.create returned false");
            mission.forceStage(Stage.VISIT_ELEK, dialog, mem);
            if (startStage == Stage.ARRAY_THEN_ELEK) {
                global.set("$gaDHO_arrayFirstThenElek", true, 0f);
                mission.advanceStage(dialog, mem);
            } else if (startStage == Stage.RETURN_TO_ELEK) {
                global.set("$gaDHO_arrayFirstThenAbyss", true, 0f);
                mission.advanceStage(dialog, mem);
                global.set("$gaDHO_foundOneslaught", true, 0f);
                mission.advanceStage(dialog, mem);
            }
            check(mission.getCurrentStage() == startStage, "failed to reach startStage " + startStage);
        }

        String tokens(String ruleId, String value) {
            var map = tokenGen.getTokenReplacements(ruleId, target, mem);
            var keys = new ArrayList<>(map.keySet());
            keys.sort(Comparator.comparingInt(String::length).reversed());
            String result = value;
            for (var key : keys) {
                var val = map.get(key);
                if (val == null) val = "null";
                result = result.replaceAll("(?s)\\" + key, Matcher.quoteReplacement(val));
            }
            check(!result.contains("$"), "unresolved token in " + ruleId + ": " + result);
            return result;
        }

        void record(String label, List<RuleAPI> rules) {
            var ids = rules.stream().map(RuleAPI::getId).toList();
            for (var id : ids) check(rows.has(id), "unexpected rule: " + id);
            publishers.addAll(rules);
            TRACE.add(label + ids);
        }

        void populate(String keyTag, List<String> expectedMenu) throws Exception {
            TRACE.add("populate:" + keyTag);
            ++dispatches;
            winners.clear();
            normalParas.clear();
            smallParas.clear();
            highlightCalls.clear();
            publishers.clear();
            check(FireAll.fire(null, dialog, mem, POPULATE), "PopulateOptions failed");
            verifyMenusAndBodies(keyTag, expectedMenu);
        }

        void click(String option, String keyTag, String expectedWinner, List<String> expectedMenu)
                throws Exception {
            check(menu.containsKey(option), name + " unavailable click: " + option + " / " + menu.keySet());
            mem.get("local").set("$option", option, 0f);
            TRACE.add("click:" + option + ":" + keyTag);
            ++dispatches;
            winners.clear();
            normalParas.clear();
            smallParas.clear();
            highlightCalls.clear();
            publishers.clear();
            lastNormalPara = null;
            check(FireBest.fire(null, dialog, mem, CLICK), "no native dispatch for option: " + option);
            check(winners.contains(expectedWinner),
                name + " expected winner " + expectedWinner + " in " + winners);
            verifyMenusAndBodies(keyTag, expectedMenu);
        }

        private void verifyMenusAndBodies(String keyTag, List<String> expectedMenu) throws Exception {
            var expectedBodies = new LinkedHashMap<String, String>();
            for (var rule : publishers) {
                var id = rule.getId();
                var cell = rows.getString(id);
                var variants = rule.getText();
                if (cell.isBlank()) {
                    check(variants.stream().allMatch(String::isBlank), "unexpected native text: " + id);
                    continue;
                }
                check(variants.size() == 1, "not a single native body: " + id);
                var body = variants.get(0);
                check(body.strip().equals(cell.strip()), "parser changed body content: " + id);
                check(expectedBodies.put(id, tokens(id, body)) == null, "duplicate body publisher: " + id);
            }
            var rendered = new ArrayList<String>();
            for (var actual : normalParas) {
                var id = expectedBodies.entrySet().stream().filter(e -> e.getValue().equals(actual))
                    .map(Map.Entry::getKey).findFirst().orElseThrow(
                        () -> new AssertionError("unexpected paragraph for " + name + "@" + keyTag + ": " + actual
                            + " / " + expectedBodies));
                expectedBodies.remove(id);
                rendered.add(id);
                if (targets.contains(id) || neighbors.contains(id)) {
                    var bodyKey = id + "@" + name + "_" + keyTag;
                    var prior = BODIES.put(bodyKey, actual);
                    check(prior == null || prior.equals(actual), "inconsistent repeat: " + bodyKey);
                }
            }
            check(expectedBodies.isEmpty(), "missing actual paragraphs for " + name + "@" + keyTag + ": " + expectedBodies);
            if (!smallParas.isEmpty()) {
                SMALL_TEXTS.put(name + "@" + keyTag, List.copyOf(smallParas));
            }
            if (!highlightCalls.isEmpty()) {
                var hlInfo = new ArrayList<Map<String, List<String>>>();
                for (var arr : highlightCalls) {
                    var spans = lastNormalPara == null ? List.<String>of() : rendererSpans(lastNormalPara, arr);
                    var item = new LinkedHashMap<String, List<String>>();
                    item.put("args", Arrays.asList(arr));
                    item.put("spans", spans);
                    hlInfo.add(item);
                }
                HIGHLIGHTS.put(name + "@" + keyTag, hlInfo);
            }
            if (expectedMenu != null) {
                check(List.copyOf(menu.keySet()).equals(expectedMenu),
                    name + "@" + keyTag + " menu mismatch: expected " + expectedMenu + " got " + menu.keySet());
                var menuPairs = new ArrayList<String>();
                for (var entry : menu.entrySet()) {
                    menuPairs.add(entry.getKey() + ":" + entry.getValue());
                }
                MENUS.put(name + "@" + keyTag, menuPairs);
            }
            TRACE.add("body-order:" + rendered);
            TRACE.add("menu:" + menu.keySet());
            TRACE.add("stage:" + mission.getCurrentStage());
        }

        void enterElekFromStation(String tag, boolean arrayFirst) throws Exception {
            populate("station_open", null);
            click("gaDHO_visitElekStart2", "start2", arrayFirst ? "gaDHOvisitElekStart2b" : "gaDHOvisitElekStart2",
                List.of("gaDHO_visitElekStart3"));
            click("gaDHO_visitElekStart3", "start3", "gaDHOvisitElekStart3", List.of("gaDHO_visitElekStart4"));
            click("gaDHO_visitElekStart4", "start4", "gaDHOvisitElekStart4", List.of("gaDHO_visitElek"));
            click("gaDHO_visitElek", tag, "gaDHOvisitElek", null);
        }

        void walkIntroToHub() throws Exception {
            enterElekFromStation("enter", false);
            click("gaDHO_visitElekIntro2", "intro2", "gaDHOvisitElekIntro2",
                List.of("gaDHO_visitElekIntro3", "gaDHO_visitElekIntro3c", "gaDHO_visitElekIntro3b"));
            click("gaDHO_visitElekIntro3", "intro3", "gaDHOvisitElekIntro3", List.of("gaDHO_visitElekIntro4"));
            click("gaDHO_visitElekIntro4", "intro4", "gaDHOvisitElekIntro4",
                List.of("gaDHO_visitElekIntro5c", "gaDHO_visitElekIntro5b", "gaDHO_visitElekIntro6"));
            click("gaDHO_visitElekIntro6", "intro6", "gaDHOvisitElekIntro6", List.of("gaDHO_visitElekIntro7"));
            click("gaDHO_visitElekIntro7", "intro7", "gaDHOvisitElekIntro7",
                List.of("gaDHO_visitElekIntro8", "gaDHO_visitElekIntro8b"));
            click("gaDHO_visitElekIntro8", "intro8", "gaDHOvisitElekIntro8",
                List.of("gaDHO_visitElekHubSelC", "gaDHO_visitElekHubSelA", "gaDHO_visitElekHubSelB",
                    "gaDHO_visitElekAccept", "gaDHO_visitElekNotInterested"));
        }

        void enterAltIntro3FromArray() throws Exception {
            enterElekFromStation("enter_alt", true);
            click("gaDHO_visitElekIntro2z", "intro2z", "gaDHOvisitElekIntro2z", List.of("gaDHO_visitElekIntro2y"));
            click("gaDHO_visitElekIntro2y", "intro2y", "gaDHOvisitElekIntro2y",
                List.of("gaDHO_visitElekAltIntro2a", "gaDHO_visitElekAltIntro2b", "gaDHO_visitElekAltIntro2c"));
            click("gaDHO_visitElekAltIntro2c", "alt_a2c", "gaDHOvisitElekAltIntroA2c", List.of("gaDHO_visitElekAltIntro3"));
            click("gaDHO_visitElekAltIntro3", "alt_intro3", "gaDHOvisitElekAltIntro3",
                List.of("gaDHO_visitElekAltIntro4", "gaDHO_visitElekAltIntroPayment"));
        }
    }

    private static void scenarios() throws Exception {
        // 1. VISIT_ELEK full path -> Hub C2a/C2c -> Hub A -> A2 -> A2b -> A4b -> A5a -> A6b -> Accept (fleet) -> End
        var s1 = new Scene("visit_accept_fleet", true, 2, Stage.VISIT_ELEK, false, false, false, false, false, false);
        s1.walkIntroToHub();
        s1.click("gaDHO_visitElekHubSelC", "sel_c", "gaDHOvisitElekHubSelC",
            List.of("gaDHO_visitElekHubSelC2a", "gaDHO_visitElekHubSelC2b"));
        s1.click("gaDHO_visitElekHubSelC2a", "sel_c2a", "gaDHOvisitElekHubSelC2a",
            List.of("gaDHO_visitElekHubSelA", "gaDHO_visitElekHubSelB", "gaDHO_visitElekAccept", "gaDHO_visitElekNotInterested"));
        s1.click("gaDHO_visitElekHubSelA", "sel_a", "gaDHOvisitElekHubSelA",
            List.of("gaDHO_visitElekHubSelA2", "gaDHO_visitElekHubSelB", "gaDHO_visitElekAccept", "gaDHO_visitElekNotInterested"));
        s1.click("gaDHO_visitElekHubSelA2", "sel_a2", "gaDHOvisitElekHubSelA2",
            List.of("gaDHO_visitElekHubSelA2b", "gaDHO_visitElekHubSelA2a", "gaDHO_visitElekHubSelA2c"));
        s1.click("gaDHO_visitElekHubSelA2b", "sel_a2b", "gaDHOvisitElekHubSelA2b",
            List.of("gaDHO_visitElekHubSelA4b", "gaDHO_visitElekHubSelA4a"));
        s1.click("gaDHO_visitElekHubSelA4b", "sel_a4b", "gaDHOvisitElekHubSelA4b",
            List.of("gaDHO_visitElekHubSelA5a", "gaDHO_visitElekHubSelA5b"));
        s1.click("gaDHO_visitElekHubSelA5a", "sel_a5a", "gaDHOvisitElekHubSelA5a",
            List.of("gaDHO_visitElekHubSelA6a", "gaDHO_visitElekHubSelA6b"));
        s1.click("gaDHO_visitElekHubSelA6b", "sel_a6b", "gaDHOvisitElekHubSelA6b",
            List.of("gaDHO_visitElekAccept", "gaDHO_visitElekNotInterested"));
        s1.click("gaDHO_visitElekAccept", "accept", "gaDHOvisitElekAccept",
            List.of("gaDHO_visitElekAccept2a", "gaDHO_visitElekAccept2b"));
        check(s1.mission.getCurrentStage() == Stage.GO_TO_ARRAY, "Accept did not advance to GO_TO_ARRAY");
        s1.click("gaDHO_visitElekAccept2a", "accept2a", "gaDHOvisitElekAccept2a", List.of("gaDHO_visitElekLeave"));
        s1.click("gaDHO_visitElekLeave", "end", "gaDHOvisitElekEnd", null);

        // 2. Hub C2b + A2a
        var s2 = new Scene("hub_c2b_a2a", false, 1, Stage.VISIT_ELEK, false, false, false, false, false, false);
        s2.walkIntroToHub();
        s2.click("gaDHO_visitElekHubSelC", "sel_c", "gaDHOvisitElekHubSelC",
            List.of("gaDHO_visitElekHubSelC2a", "gaDHO_visitElekHubSelC2b"));
        s2.click("gaDHO_visitElekHubSelC2b", "sel_c2b", "gaDHOvisitElekHubSelC2b", null);
        s2.click("gaDHO_visitElekHubSelA", "sel_a", "gaDHOvisitElekHubSelA", null);
        s2.click("gaDHO_visitElekHubSelA2", "sel_a2", "gaDHOvisitElekHubSelA2", null);
        s2.click("gaDHO_visitElekHubSelA2a", "sel_a2a", "gaDHOvisitElekHubSelA2a", null);

        // 3. Hub A4a
        var s3 = new Scene("hub_a4a", true, 2, Stage.VISIT_ELEK, false, false, false, false, false, false);
        s3.walkIntroToHub();
        s3.click("gaDHO_visitElekHubSelA", "sel_a", "gaDHOvisitElekHubSelA", null);
        s3.click("gaDHO_visitElekHubSelA2", "sel_a2", "gaDHOvisitElekHubSelA2", null);
        s3.click("gaDHO_visitElekHubSelA2b", "sel_a2b", "gaDHOvisitElekHubSelA2b", null);
        s3.click("gaDHO_visitElekHubSelA4a", "sel_a4a", "gaDHOvisitElekHubSelA4a", null);

        // 4. Hub A5b
        var s4 = new Scene("hub_a5b", true, 2, Stage.VISIT_ELEK, false, false, false, false, false, false);
        s4.walkIntroToHub();
        s4.click("gaDHO_visitElekHubSelA", "sel_a", "gaDHOvisitElekHubSelA", null);
        s4.click("gaDHO_visitElekHubSelA2", "sel_a2", "gaDHOvisitElekHubSelA2", null);
        s4.click("gaDHO_visitElekHubSelA2b", "sel_a2b", "gaDHOvisitElekHubSelA2b", null);
        s4.click("gaDHO_visitElekHubSelA4b", "sel_a4b", "gaDHOvisitElekHubSelA4b", null);
        s4.click("gaDHO_visitElekHubSelA5b", "sel_a5b", "gaDHOvisitElekHubSelA5b", null);

        // 5. Hub A6a
        var s5 = new Scene("hub_a6a", true, 2, Stage.VISIT_ELEK, false, false, false, false, false, false);
        s5.walkIntroToHub();
        s5.click("gaDHO_visitElekHubSelA", "sel_a", "gaDHOvisitElekHubSelA", null);
        s5.click("gaDHO_visitElekHubSelA2", "sel_a2", "gaDHOvisitElekHubSelA2", null);
        s5.click("gaDHO_visitElekHubSelA2b", "sel_a2b", "gaDHOvisitElekHubSelA2b", null);
        s5.click("gaDHO_visitElekHubSelA4b", "sel_a4b", "gaDHOvisitElekHubSelA4b", null);
        s5.click("gaDHO_visitElekHubSelA5a", "sel_a5a", "gaDHOvisitElekHubSelA5a", null);
        s5.click("gaDHO_visitElekHubSelA6a", "sel_a6a", "gaDHOvisitElekHubSelA6a", null);

        // 6-8. Hub ZGR a / b / c (AskPatron -> 2b -> 3 reveals ZGR, then A4bKnow -> ZGRa / ZGRb / ZGRc with score 0)
        for (var opt : List.of("gaDHO_visitElekHubSelZGRa", "gaDHO_visitElekHubSelZGRb", "gaDHO_visitElekHubSelZGRc")) {
            var sz = new Scene("hub_" + opt.substring("gaDHO_visitElekHubSel".length()).toLowerCase(),
                true, 2, Stage.VISIT_ELEK, false, false, false, false, false, false);
            sz.walkIntroToHub();
            sz.click("gaDHO_visitElekHubSelB", "sel_b", "gaDHOvisitElekAskPatron",
                List.of("gaDHO_visitElekAskPatron2a", "gaDHO_visitElekAskPatron2b"));
            sz.click("gaDHO_visitElekAskPatron2b", "patron2b", "gaDHOvisitElekAskPatron2b",
                List.of("gaDHO_visitElekAskPatron3"));
            sz.click("gaDHO_visitElekAskPatron3", "patron3", "gaDHOvisitElekAskPatron3", null);
            sz.click("gaDHO_visitElekHubSelA", "sel_a", "gaDHOvisitElekHubSelA", null);
            sz.click("gaDHO_visitElekHubSelA2", "sel_a2", "gaDHOvisitElekHubSelA2", null);
            sz.click("gaDHO_visitElekHubSelA2b", "sel_a2b", "gaDHOvisitElekHubSelA2b",
                List.of("gaDHO_visitElekHubSelA4b", "gaDHO_visitElekHubSelA4a"));
            sz.click("gaDHO_visitElekHubSelA4b", "sel_a4b_know", "gaDHOvisitElekHubSelA4bKnow",
                List.of("gaDHO_visitElekHubSelZGRa", "gaDHO_visitElekHubSelZGRb", "gaDHO_visitElekHubSelZGRc"));
            String expectedRule = "gaDHOvisitElekHubSel" + opt.substring("gaDHO_visitElekHubSel".length());
            sz.click(opt, "zgr", expectedRule, null);
        }

        // 9. Decline -> Talk to Elek again -> AgainAccept (single ship -> "ship")
        var s9 = new Scene("again_accept_ship", false, 1, Stage.VISIT_ELEK, false, false, false, false, false, false);
        s9.walkIntroToHub();
        s9.click("gaDHO_visitElekNotInterested", "decline1", "gaDHOvisitElekNotInterested", List.of("gaDHO_visitElekLeave"));
        s9.click("gaDHO_visitElekLeave", "leave", "gaDHOvisitElekEnd", null);
        // Simulate re-opening comms with Elek directly (entity == elek)
        s9.entityMem.set("$id", "elek", 0f);
        s9.populate("elek_again_pop", null);
        s9.click("gaDHO_visitElekAgainAccept", "again_accept", "gaDHOvisitElekAgainAccept",
            List.of("gaDHO_visitElekAgainAccept2a", "gaDHO_visitElekAgainAccept2b"));
        check(s9.mission.getCurrentStage() == Stage.GO_TO_ARRAY, "AgainAccept did not advance to GO_TO_ARRAY");

        // 10. ARRAY_THEN_ELEK -> AltIntroBusiness -> AltIntroBusiness100k -> AltIntroPiracy -> AltIntroPiracyOutA
        var s10 = new Scene("alt_business_piracy_out_a", true, 2, Stage.ARRAY_THEN_ELEK, true, false, true, false, false, false);
        s10.enterAltIntro3FromArray();
        s10.click("gaDHO_visitElekAltIntroPayment", "alt_pay", "gaDHOvisitElekAltIntroPayment",
            List.of("gaDHO_visitElekAltIntro4", "gaDHO_visitElekAltIntroPayment2a", "gaDHO_visitElekAltIntroPayment2b"));
        s10.click("gaDHO_visitElekAltIntroPayment2b", "alt_pay2b", "gaDHOvisitElekAltIntroPayment2b",
            List.of("gaDHO_visitElekAltIntroBusiness", "gaDHO_visitElekAltIntroPiracy"));
        s10.click("gaDHO_visitElekAltIntroBusiness", "alt_biz", "gaDHOvisitElekAltIntroBusiness",
            List.of("gaDHO_visitElekAltTransferData", "gaDHO_visitElekAltIntroBusiness100k"));
        s10.click("gaDHO_visitElekAltIntroBusiness100k", "alt_biz100", "gaDHOvisitElekAltIntroBusiness100k",
            List.of("gaDHO_visitElekAltTransferData", "gaDHO_visitElekAltIntroPiracy"));
        s10.click("gaDHO_visitElekAltIntroPiracy", "alt_piracy", "gaDHOvisitElekAltIntroPiracy", null);
        check(s10.mission.getCurrentStage() == Stage.ABYSS_NO_ELEK, "AltIntroPiracyOutA did not set ABYSS_NO_ELEK");

        // 11. RETURN_TO_ELEK (with arrayFirstThenAbyss): verify gaDHOabyssEndElekAltIntro3 shadows
        // gaDHOvisitElekAltIntro3, proving gaDHOvisitElekAltIntroPiracyOutB is unreachable from RETURN_TO_ELEK.
        var s11 = new Scene("return_shadows_piracy_out_b", true, 2, Stage.RETURN_TO_ELEK, false, false, false, true, true, false);
        s11.enterElekFromStation("enter_return", true);
        s11.click("gaDHO_visitElekAltIntro3", "alt_intro3", "gaDHOabyssEndElekAltIntro3",
            List.of("gaDHO_abyssEndElekIntro1", "gaDHO_abyssEndIntroPayment"));

        // 12. ARRAY_THEN_ELEK -> AltAboutThatPayment -> AltPayment50k -> AltWhatIsIt -> AltTransferData -> AltWrapupTT2a -> AltEnd -> AltEnd2
        var s12 = new Scene("alt_pay50k_tt2a_end", true, 2, Stage.ARRAY_THEN_ELEK, true, false, true, false, false, false);
        s12.enterAltIntro3FromArray();
        s12.click("gaDHO_visitElekAltIntro4", "alt_intro4", "gaDHOvisitElekAltIntro4",
            List.of("gaDHO_visitElekAltTransferData", "gaDHO_visitElekAltAboutThatPayment"));
        s12.click("gaDHO_visitElekAltAboutThatPayment", "alt_about_pay", "gaDHOvisitElekAltAboutThatPayment",
            List.of("gaDHO_visitElekAltPayment50k", "gaDHO_visitElekAltPayment100k",
                "gaDHO_visitElekAltNoPayment", "gaDHO_visitElekAltNoPaymentLie"));
        s12.click("gaDHO_visitElekAltPayment50k", "alt_pay50k", "gaDHOvisitElekAltPayment50k",
            List.of("gaDHO_visitElekAltWhatIsIt"));
        check((int) s12.credits.get() == 60000, "AddCredits 50000 failed");
        s12.click("gaDHO_visitElekAltWhatIsIt", "alt_what", "gaDHOvisitElekAltWhatIsIt",
            List.of("gaDHO_visitElekAltWhatIsIt2"));
        s12.click("gaDHO_visitElekAltWhatIsIt2", "alt_what2", "gaDHOvisitElekAltWhatIsIt3b",
            List.of("gaDHO_visitElekAltTransferData"));
        s12.click("gaDHO_visitElekAltTransferData", "alt_xfer", "gaDHOvisitElekAltTransferData",
            List.of("gaDHO_visitElekAltWhatIsIt"));
        s12.click("gaDHO_visitElekAltWhatIsIt", "alt_what_again", "gaDHOvisitElekAltWrapup0",
            List.of("gaDHO_visitElekAltWrapup1"));
        s12.click("gaDHO_visitElekAltWrapup1", "alt_w1", "gaDHOvisitElekAltWrapup1", List.of("gaDHO_visitElekAltWrapup2"));
        s12.click("gaDHO_visitElekAltWrapup2", "alt_w2", "gaDHOvisitElekAltWrapup2",
            List.of("gaDHO_visitElekAltWrapup3", "gaDHO_visitElekAltWrapup3z"));
        s12.click("gaDHO_visitElekAltWrapup3z", "alt_w3z", "gaDHOvisitElekAltWrapup3z",
            List.of("gaDHO_visitElekAltWrapupTT2a", "gaDHO_visitElekAltWrapupTT2b"));
        s12.click("gaDHO_visitElekAltWrapupTT2a", "alt_tt2a", "gaDHOvisitElekAltWrapupTT2a",
            List.of("gaDHO_visitElekAltEnd"));
        s12.click("gaDHO_visitElekAltEnd", "alt_end", "gaDHOvisitElekAltEnd", List.of("gaDHO_visitElekAltEnd2"));
        check(s12.mission.getCurrentStage() == Stage.GO_TO_LOCATION, "AltEnd did not advance to GO_TO_LOCATION");
        s12.click("gaDHO_visitElekAltEnd2", "alt_end2", "gaDHOvisitElekAltEnd2", null);

        // 13. ARRAY_THEN_ELEK -> AltAboutThatPayment -> AltPayment100k -> AltPayment75k
        var s13 = new Scene("alt_pay75k", true, 2, Stage.ARRAY_THEN_ELEK, true, false, true, false, false, false);
        s13.enterAltIntro3FromArray();
        s13.click("gaDHO_visitElekAltIntro4", "alt_intro4", "gaDHOvisitElekAltIntro4", null);
        s13.click("gaDHO_visitElekAltAboutThatPayment", "alt_about_pay", "gaDHOvisitElekAltAboutThatPayment", null);
        s13.click("gaDHO_visitElekAltPayment100k", "alt_pay100k", "gaDHOvisitElekAltPayment100k", null);
        s13.click("gaDHO_visitElekAltPayment75k", "alt_pay75k", "gaDHOvisitElekAltPayment75k", null);
        check((int) s13.credits.get() == 85000, "AddCredits 75000 failed");

        // 14. ARRAY_THEN_ELEK -> AltAboutThatPayment -> AltNoPayment -> ... -> AltWrapup3b -> AltWrapUp0
        var s14 = new Scene("alt_nopay_wrapup0", true, 2, Stage.ARRAY_THEN_ELEK, true, false, true, false, false, false);
        s14.enterAltIntro3FromArray();
        s14.click("gaDHO_visitElekAltIntro4", "alt_intro4", "gaDHOvisitElekAltIntro4", null);
        s14.click("gaDHO_visitElekAltAboutThatPayment", "alt_about_pay", "gaDHOvisitElekAltAboutThatPayment", null);
        s14.click("gaDHO_visitElekAltNoPayment", "alt_nopay", "gaDHOvisitElekAltNoPayment",
            List.of("gaDHO_visitElekAltWhatIsIt"));
        s14.click("gaDHO_visitElekAltWhatIsIt", "alt_what", "gaDHOvisitElekAltWhatIsIt", null);
        s14.click("gaDHO_visitElekAltWhatIsIt2", "alt_what2", "gaDHOvisitElekAltWhatIsIt3b", null);
        s14.click("gaDHO_visitElekAltTransferData", "alt_xfer", "gaDHOvisitElekAltTransferData", null);
        s14.click("gaDHO_visitElekAltWhatIsIt", "alt_what_again", "gaDHOvisitElekAltWrapup0", null);
        s14.click("gaDHO_visitElekAltWrapup1", "alt_w1", "gaDHOvisitElekAltWrapup1", null);
        s14.click("gaDHO_visitElekAltWrapup2", "alt_w2", "gaDHOvisitElekAltWrapup2", null);
        s14.click("gaDHO_visitElekAltWrapup3", "alt_w3b", "gaDHOvisitElekAltWrapup3b",
            List.of("gaDHO_visitElekAltWrapUp0"));
        s14.click("gaDHO_visitElekAltWrapUp0", "alt_wrapup0", "gaDHOvisitElekAltWrapUp0",
            List.of("gaDHO_visitElekAltEnd"));
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 7, "usage: <rules root> <oracle> <trace> <bodies> <menus> <smallTexts> <highlights>");
        VerifyAddTextSmall.bootParser();
        Global.setSettings(VerifyAddTextSmall.proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "isDevMode", "getBoolean" -> false;
            case "getCurrentState" -> com.fs.starfarer.api.GameState.TITLE;
            case "getFloat" -> 1f;
            case "getInt", "getCodeFor" -> 1;
            case "getSpriteName" -> "graphics/" + a[0] + "/" + a[1] + ".png";
            case "getColor" -> new Color(a[0].hashCode());
            default -> throw new AssertionError(m);
        }));
        var oracle = new JSONObject(Files.readString(Path.of(args[1])));
        rows = oracle.getJSONObject("rows");
        var targetSet = new TreeSet<String>();
        var ids = oracle.getJSONArray("targets");
        for (int i = 0; i < ids.length(); ++i) targetSet.add(ids.getString(i));
        targets = Set.copyOf(targetSet);
        var neighborSet = new TreeSet<String>();
        var nIds = oracle.getJSONArray("neighbors");
        for (int i = 0; i < nIds.length(); ++i) neighborSet.add(nIds.getString(i));
        neighbors = Set.copyOf(neighborSet);

        C.Object().Õ00000(Path.of(args[0]).toString());
        Rules.class.getMethod("o00000", String.class, Class.forName("com.fs.starfarer.loading.ResourceLoaderState"))
            .invoke(null, "data/campaign/rules.csv", null);
        var sig = new Class<?>[] {String.class, String.class, InteractionDialogAPI.class, Map.class};
        best = Rules.class.getMethod("o00000", sig);
        all = Rules.class.getMethod("Ò00000", sig);

        var buckets = oracle.getJSONObject("buckets");
        for (var it = buckets.keys(); it.hasNext();) {
            var trigger = (String) it.next();
            check(Rules.o00000(trigger).size() == buckets.getInt(trigger), "full RC9 bucket: " + trigger);
        }
        scenarios();
        for (var t : targets) {
            check(BODIES.keySet().stream().anyMatch(k -> k.startsWith(t + "@")), "missing target coverage: " + t);
        }
        Files.writeString(Path.of(args[2]), new JSONArray(TRACE).toString(2) + "\n");
        Files.writeString(Path.of(args[3]), new JSONObject(BODIES).toString(2) + "\n");
        Files.writeString(Path.of(args[4]), new JSONObject(MENUS).toString(2) + "\n");
        Files.writeString(Path.of(args[5]), new JSONObject(SMALL_TEXTS).toString(2) + "\n");
        Files.writeString(Path.of(args[6]), new JSONObject(HIGHLIGHTS).toString(2) + "\n");
        System.out.println("PASS " + BODIES.size() + " rendered bodies (" + targets.size() + " targets); "
            + dispatches + " dispatches; " + TRACE.size() + " control events; "
            + SMALL_TEXTS.size() + " smallTexts; " + HIGHLIGHTS.size() + " highlight checks");
    }
}
