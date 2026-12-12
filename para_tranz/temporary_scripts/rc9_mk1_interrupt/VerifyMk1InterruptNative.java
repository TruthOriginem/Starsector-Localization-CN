import com.fs.starfarer.api.FactoryAPI;
import com.fs.starfarer.api.GameState;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.InteractionDialogImageVisual;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.SoundPlayerAPI;
import com.fs.starfarer.api.campaign.CampaignClockAPI;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.CharacterDataAPI;
import com.fs.starfarer.api.campaign.FactionAPI;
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
import com.fs.starfarer.api.characters.FullName.Gender;
import com.fs.starfarer.api.characters.ImportantPeopleAPI;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.impl.campaign.missions.academy.GADetectHyperspaceOddity;
import com.fs.starfarer.api.impl.campaign.missions.hub.HubMissionWithTriggers;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.api.impl.campaign.world.NamelessRock;
import com.fs.starfarer.api.ui.LabelAPI;
import com.fs.starfarer.api.util.Misc.Token;
import com.fs.starfarer.campaign.rules.Memory;
import java.awt.Color;
import java.io.ByteArrayOutputStream;
import java.io.PrintStream;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.lwjgl.util.vector.Vector2f;

/**
 * Isolated RC9 native verification for mk1_wreckDetails,
 * gaDHO_mk1explore8interruptC, gaDHO_mk1explore8interruptD,
 * and gaDHO_mk1explore8interruptCalt.
 */
public final class VerifyMk1InterruptNative {
    private static final String RULES_REL = "data/campaign/rules.csv";

    private static final String EN_WRECK =
            "The ancient war machine drifts, it's hull battered and scarred by aeons-old war. Power signs are minimal.";
    private static final String ZH_WRECK =
            "这台战争机器漂流着，船体饱经沧桑，战痕累累。能源信号微乎其微。";

    private static final String EN_INTERRUPT_TEXT =
            "Academician Elek could not have possibly known his sensor data would lead to... this. Could he?\n\n"
                    + "It's too big, too dangerous for a pretentious, if bombastic, academic like Elek to have stumbled upon himself. And based on what you know from the sensor array data, it was someone else's project entirely around 200 cycles ago.\n\n"
                    + "Someone long dead. Probably.";

    private static final String EN_OPT_OUTB = "0.0:gaDHO_mk1continue8interruptOutB:Continue";
    private static final String ZH_OPT_OUTB = "0.0:gaDHO_mk1continue8interruptOutB:继续";

    private static void check(boolean ok, String msg) {
        VerifyAddTextSmall.check(ok, msg);
    }

    private static Object getStaticField(Class<?> cls, String name) throws Exception {
        Field f = cls.getDeclaredField(name);
        f.setAccessible(true);
        return f.get(null);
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

        void forceStage(Stage stage, InteractionDialogAPI dialog, Map<String, MemoryAPI> mem) {
            setCurrentStage(stage, dialog, mem);
        }

        void advanceStage(InteractionDialogAPI dialog, Map<String, MemoryAPI> mem) {
            checkStageChangesAndTriggers(dialog, mem);
        }

        @Override
        public boolean callEvent(
                String ruleId,
                InteractionDialogAPI dialog,
                List<Token> params,
                Map<String, MemoryAPI> mem) {
            boolean result = super.callEvent(ruleId, dialog, params, mem);
            check(result, "GADetectHyperspaceOddity action failed: " + params.get(0).getString(mem));
            return result;
        }
    }

    private static final class Fixture {
        final MemoryAPI globalMem = new Memory();
        final MemoryAPI playerMem = new Memory();
        final MemoryAPI entityMem = new Memory();
        final MemoryAPI localMem = entityMem;
        final MemoryAPI marketMem = new Memory();
        final MemoryAPI factionMem = new Memory();
        final Map<String, MemoryAPI> memoryMap = new LinkedHashMap<>();
        final Map<String, Object> persistentData = new HashMap<>();
        final List<String> events = new ArrayList<>();
        final List<String> texts = new ArrayList<>();
        final List<String> smallTexts = new ArrayList<>();
        final InteractionDialogAPI dialog;
        final Method bestM;
        final Method allM;
        Mission mission;

        Fixture(Path csvPath, Path scratchRoot) throws Exception {
            loadRulesNative(csvPath, scratchRoot);
            var rulesCls = Class.forName("com.fs.starfarer.campaign.rules.Rules");
            bestM = rulesCls.getMethod("o00000", String.class, String.class, InteractionDialogAPI.class, Map.class);
            allM = rulesCls.getMethod("Ò00000", String.class, String.class, InteractionDialogAPI.class, Map.class);

            memoryMap.put(MemKeys.GLOBAL, globalMem);
            memoryMap.put(MemKeys.PLAYER, playerMem);
            memoryMap.put(MemKeys.ENTITY, entityMem);
            memoryMap.put(MemKeys.MARKET, marketMem);
            memoryMap.put(MemKeys.LOCAL, localMem);

            globalMem.set("$isDevMode", false);

            var elekName = new FullName("Cornelius", "Elek", Gender.MALE);
            var elek = VerifyAddTextSmall.proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "elek";
                case "getName" -> elekName;
                case "getNameString" -> "Cornelius Elek";
                case "getMemory", "getMemoryWithoutUpdate" -> new Memory();
                case "getMarket" -> null;
                default -> throw new AssertionError("PersonAPI." + m.getName());
            });
            var elekData = VerifyAddTextSmall.proxy(ImportantPeopleAPI.PersonDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getPerson" -> elek;
                default -> throw new AssertionError("PersonDataAPI." + m.getName());
            });
            var people = VerifyAddTextSmall.proxy(ImportantPeopleAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getPerson" -> "elek".equals(a[0]) ? elek : null;
                case "getData" -> "elek".equals(a[0]) ? elekData : null;
                default -> throw new AssertionError("ImportantPeopleAPI." + m.getName());
            });

            var arrayMem = new Memory();
            var rockMem = new Memory();
            var mk1Mem = new Memory();
            mk1Mem.set("$onslaughtMkI", true);

            var arraySystem = VerifyAddTextSmall.proxy(StarSystemAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getNameWithNoType" -> "Penelope";
                case "getNameWithLowercaseTypeShort" -> "Penelope star system";
                case "getLocation" -> new Vector2f(1000f, 1000f);
                case "getStar", "getCenter" -> null;
                case "getJumpPoints", "getEntitiesWithTag", "getAllEntities" -> List.of();
                case "getLightColor" -> Color.WHITE;
                default -> throw new AssertionError("ArraySystem." + m.getName());
            });
            var arrayEntity = VerifyAddTextSmall.proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getStarSystem", "getContainingLocation" -> arraySystem;
                case "getMemoryWithoutUpdate", "getMemory" -> arrayMem;
                case "getLocationInHyperspace" -> new Vector2f(1000f, 1000f);
                default -> throw new AssertionError("ArrayEntity." + m.getName());
            });
            var rockEntity = VerifyAddTextSmall.proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getMemoryWithoutUpdate", "getMemory" -> rockMem;
                case "getId" -> "nameless_rock";
                default -> throw new AssertionError("RockEntity." + m.getName());
            });
            var mk1Entity = VerifyAddTextSmall.proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getMemoryWithoutUpdate", "getMemory" -> mk1Mem;
                case "getId" -> "onslaught_mk1_entity";
                default -> throw new AssertionError("Mk1Entity." + m.getName());
            });
            var oneslaughtSystem = VerifyAddTextSmall.proxy(StarSystemAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getAllEntities" -> List.of(rockEntity, mk1Entity);
                case "getEntityById" -> "nameless_rock".equals(a[0]) ? rockEntity : null;
                default -> throw new AssertionError("OneslaughtSystem." + m.getName());
            });
            persistentData.put(NamelessRock.ONESLAUGHT_SENSOR_ARRAY, arrayEntity);

            var rulesProxy = VerifyAddTextSmall.proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getBestMatching" -> {
                    RuleAPI matched = (RuleAPI) bestM.invoke(null, a[0], a[1], a[2], a[3]);
                    events.add("FIRE_BEST:" + a[1] + ":" + (matched == null ? "null" : matched.getId()));
                    yield "SalvageSpecialFinishedNoContinue".equals(a[1]) ? null : matched;
                }
                case "getAllMatching" -> allM.invoke(null, a[0], a[1], a[2], a[3]);
                case "performTokenReplacement" -> a[1];
                default -> throw new AssertionError("RulesAPI." + m.getName());
            });

            var clock = VerifyAddTextSmall.proxy(CampaignClockAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getTimestamp" -> 0L;
                default -> throw new AssertionError("CampaignClockAPI." + m.getName());
            });
            var intel = VerifyAddTextSmall.proxy(IntelManagerAPI.class, (p, m, a) -> switch (m.getName()) {
                case "hasIntelOfClass", "hasIntel" -> false;
                case "addIntel", "removeIntel", "addIntelToTextPanel", "addCommMessage" -> null;
                default -> throw new AssertionError("IntelManagerAPI." + m.getName());
            });
            var playerFleet = VerifyAddTextSmall.proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getLocationInHyperspace" -> new Vector2f(0f, 0f);
                case "getContainingLocation", "getStarSystem" -> null;
                default -> throw new AssertionError("CampaignFleetAPI." + m.getName());
            });
            var factory = VerifyAddTextSmall.proxy(FactoryAPI.class, (p, m, a) -> switch (m.getName()) {
                case "createMemory" -> new Memory();
                case "createCargo" -> null;
                default -> throw new AssertionError("FactoryAPI." + m.getName());
            });
            Global.setFactory(factory);
            var sector = VerifyAddTextSmall.proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getRules" -> rulesProxy;
                case "getFactory" -> factory;
                case "getMemoryWithoutUpdate", "getMemory" -> globalMem;
                case "getPlayerMemoryWithoutUpdate" -> playerMem;
                case "getPersistentData" -> persistentData;
                case "getImportantPeople" -> people;
                case "getStarSystem" -> NamelessRock.NAMELESS_ROCK_LOCATION_ID.equals(a[0]) ? oneslaughtSystem : null;
                case "getIntelManager" -> intel;
                case "getPlayerFleet" -> playerFleet;
                case "getClock" -> clock;
                default -> throw new AssertionError("SectorAPI." + m.getName());
            });
            Global.setSector(sector);
            Global.setSettings(VerifyAddTextSmall.proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getCurrentState" -> GameState.CAMPAIGN;
                case "isDevMode" -> false;
                case "isInGame" -> false;
                case "getBoolean" -> false;
                case "getFloat" -> 1f;
                case "getInt" -> 1;
                case "getBonusXP" -> 0f;
                case "getColor" -> "bad".equals(a[0]) ? Color.RED : ("highlight".equals(a[0]) ? Color.YELLOW : Color.WHITE);
                case "getHighlightColor" -> Color.YELLOW;
                case "getNegativeHighlightColor" -> Color.RED;
                case "getPositiveHighlightColor" -> Color.GREEN;
                case "getString" -> "";
                default -> null;
            }));
            try {
                Field spField = Global.class.getDeclaredField("soundPlayer");
                spField.setAccessible(true);
                spField.set(null, VerifyAddTextSmall.proxy(SoundPlayerAPI.class, (p, m, a) -> null));
            } catch (NoSuchFieldException ignored) {
            }

            var defaultVisual = new InteractionDialogImageVisual("illustrations", "ship_hull", 640, 400);
            var target = VerifyAddTextSmall.proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getCustomInteractionDialogImageVisual" -> defaultVisual;
                case "getMarket" -> null;
                case "getMemoryWithoutUpdate", "getMemory" -> entityMem;
                default -> throw new AssertionError("TargetEntity." + m.getName());
            });

            final boolean[] smallMode = {false};
            LabelAPI dummyLabel = VerifyAddTextSmall.proxy(LabelAPI.class, (p, m, a) -> null);
            var textPanel = VerifyAddTextSmall.proxy(TextPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "setFontSmallInsignia" -> {
                    smallMode[0] = true;
                    yield null;
                }
                case "setFontInsignia" -> {
                    smallMode[0] = false;
                    yield null;
                }
                case "addParagraph" -> {
                    if (smallMode[0]) {
                        smallTexts.add(String.valueOf(a[0]));
                    } else {
                        texts.add(String.valueOf(a[0]));
                    }
                    yield dummyLabel;
                }
                default -> null;
            });
            var optionPanel = VerifyAddTextSmall.proxy(OptionPanelAPI.class, (p, m, a) -> null);
            var visualPanel = VerifyAddTextSmall.proxy(VisualPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "showImageVisual", "showPlanetInfo", "showPersonInfo" -> {
                    events.add("VISUAL:" + m.getName());
                    yield null;
                }
                default -> null;
            });
            var plugin = VerifyAddTextSmall.proxy(InteractionDialogPlugin.class, (p, m, a) -> null);
            dialog = VerifyAddTextSmall.proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getTextPanel" -> textPanel;
                case "getOptionPanel" -> optionPanel;
                case "getVisualPanel" -> visualPanel;
                case "getInteractionTarget" -> target;
                case "getPlugin" -> plugin;
                default -> throw new AssertionError("InteractionDialogAPI." + m.getName());
            });
        }

        void startRealMission() {
            mission = new Mission();
            check(mission.create(null, false), "GADetectHyperspaceOddity.create returned false");
            mission.forceStage(GADetectHyperspaceOddity.Stage.VISIT_ELEK, dialog, memoryMap);
            check(globalMem.getBoolean("$gaDHO_inProgress"), "GADetectHyperspaceOddity failed to start");
        }

        void syncLocalData() {
            mission.callEvent(
                    "sync",
                    dialog,
                    List.of(new Token("updateData", com.fs.starfarer.api.util.Misc.TokenType.LITERAL)),
                    memoryMap);
        }

        RuleAPI best(String trigger) throws Exception {
            return (RuleAPI) bestM.invoke(null, null, trigger, dialog, memoryMap);
        }

        @SuppressWarnings("unchecked")
        List<String> allIds(String trigger) throws Exception {
            List<RuleAPI> list = (List<RuleAPI>) allM.invoke(null, null, trigger, dialog, memoryMap);
            List<String> ids = new ArrayList<>();
            for (RuleAPI r : list) ids.add(r.getId());
            return ids;
        }
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 4, "usage: <stock.csv> <base.csv> <cand.csv> <scratchDir>");
        Path stockCsv = Path.of(args[0]);
        Path baseCsv = Path.of(args[1]);
        Path candCsv = Path.of(args[2]);
        Path scratch = Path.of(args[3]);

        VerifyAddTextSmall.bootParser();
        Global.setSettings(VerifyAddTextSmall.proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCurrentState" -> GameState.CAMPAIGN;
            case "isDevMode" -> false;
            case "isInGame" -> false;
            case "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getBonusXP" -> 0f;
            case "getColor" -> "bad".equals(a[0]) ? Color.RED : ("highlight".equals(a[0]) ? Color.YELLOW : Color.WHITE);
            case "getHighlightColor" -> Color.YELLOW;
            case "getNegativeHighlightColor" -> Color.RED;
            case "getPositiveHighlightColor" -> Color.GREEN;
            case "getString" -> "";
            default -> null;
        }));
        LoadResult stockRes = loadRulesNative(stockCsv, scratch.resolve("load-stock"));
        LoadResult baseRes = loadRulesNative(baseCsv, scratch.resolve("load-base"));
        LoadResult candRes = loadRulesNative(candCsv, scratch.resolve("load-cand"));

        check(stockRes.byId.size() == 10627
                        && baseRes.byId.size() == 10627
                        && candRes.byId.size() == 10627,
                "Expected 10627 rules across stock/base/cand");
        check(stockRes.warnings.equals(baseRes.warnings)
                        && baseRes.warnings.equals(candRes.warnings),
                "Load warnings drifted across stock/base/cand");

        // Verify parsed text & options across stock/base/cand.
        check(stockRes.byId.get("mk1_wreckDetails").pickText().equals(EN_WRECK), "stock mk1_wreckDetails$text mismatch");
        check(baseRes.byId.get("mk1_wreckDetails").pickText().equals(EN_WRECK), "base mk1_wreckDetails$text mismatch");
        check(candRes.byId.get("mk1_wreckDetails").pickText().equals(ZH_WRECK), "cand mk1_wreckDetails$text mismatch");

        for (LoadResult lr : List.of(stockRes, baseRes, candRes)) {
            for (String rid : List.of(
                    "gaDHO_mk1explore8interruptC",
                    "gaDHO_mk1explore8interruptD",
                    "gaDHO_mk1explore8interruptCalt")) {
                check(lr.byId.get(rid).pickText().equals(EN_INTERRUPT_TEXT), rid + "$text must stay RC9 stock EN");
            }
            check(optionSummary(lr.byId.get("gaDHO_mk1explore8interruptCalt")).equals(List.of(EN_OPT_OUTB)),
                    "gaDHO_mk1explore8interruptCalt$options must stay RC9 stock EN");
        }
        check(optionSummary(stockRes.byId.get("gaDHO_mk1explore8interruptC")).equals(List.of(EN_OPT_OUTB)), "stock C$options");
        check(optionSummary(baseRes.byId.get("gaDHO_mk1explore8interruptC")).equals(List.of(ZH_OPT_OUTB)), "base C$options");
        check(optionSummary(candRes.byId.get("gaDHO_mk1explore8interruptC")).equals(List.of(ZH_OPT_OUTB)), "cand C$options");
        check(optionSummary(stockRes.byId.get("gaDHO_mk1explore8interruptD")).equals(List.of(EN_OPT_OUTB)), "stock D$options");
        check(optionSummary(baseRes.byId.get("gaDHO_mk1explore8interruptD")).equals(List.of(EN_OPT_OUTB)), "base D$options");
        check(optionSummary(candRes.byId.get("gaDHO_mk1explore8interruptD")).equals(List.of(ZH_OPT_OUTB)), "cand D$options");

        for (var entry : List.of(
                Map.entry("stock", stockCsv),
                Map.entry("base", baseCsv),
                Map.entry("cand", candCsv))) {
            String mode = entry.getKey();
            Path csv = entry.getValue();

            // 1. Wreck details: first encounter sets $encountered, second hits mk1_wreckDetails.
            Fixture wreckFx = new Fixture(csv, scratch.resolve("wreck-" + mode));
            wreckFx.entityMem.set("$customType", "wreck");
            wreckFx.entityMem.set("$onslaughtMkI", true);
            RuleAPI firstWreck = wreckFx.best("ShowSalvageEntityDetails");
            check(firstWreck != null && firstWreck.getId().equals("mk1_wreckDetailsFirstTime"),
                    mode + " first visit expected mk1_wreckDetailsFirstTime");
            firstWreck.runScript(wreckFx.dialog, wreckFx.memoryMap);
            check(wreckFx.entityMem.getBoolean("$encountered"), mode + " $encountered not set");

            wreckFx.events.clear();
            RuleAPI secondWreck = wreckFx.best("ShowSalvageEntityDetails");
            check(secondWreck != null && secondWreck.getId().equals("mk1_wreckDetails"),
                    mode + " second visit expected mk1_wreckDetails, got " + (secondWreck == null ? "null" : secondWreck.getId()));
            check(secondWreck.pickText().equals("cand".equals(mode) ? ZH_WRECK : EN_WRECK),
                    mode + " mk1_wreckDetails text mismatch");
            secondWreck.runScript(wreckFx.dialog, wreckFx.memoryMap);
            check(wreckFx.events.equals(List.of("VISUAL:showImageVisual")),
                    mode + " mk1_wreckDetails script events mismatch: " + wreckFx.events);

            // Negative control: generic wreck without $onslaughtMkI hits sal_wreckDetails.
            wreckFx.entityMem.unset("$onslaughtMkI");
            RuleAPI genericWreck = wreckFx.best("ShowSalvageEntityDetails");
            check(genericWreck != null && genericWreck.getId().equals("sal_wreckDetails"),
                    mode + " generic wreck expected sal_wreckDetails");

            // 2. mk1_continue8 without mission -> mk1_explore8.
            Fixture noMission = new Fixture(csv, scratch.resolve("nomission-" + mode));
            noMission.localMem.set("$option", "mk1_continue8");
            check(noMission.best("DialogOptionSelected").getId().equals("mk1_explore8"),
                    mode + " expected mk1_explore8 when no mission");

            // 3. mk1_continue8 normal inProgress -> interruptA.
            Fixture normalFx = new Fixture(csv, scratch.resolve("normal-" + mode));
            normalFx.startRealMission();
            normalFx.localMem.set("$option", "mk1_continue8");
            check(normalFx.best("DialogOptionSelected").getId().equals("gaDHO_mk1explore8interruptA"),
                    mode + " expected interruptA");

            // 4. mk1_continue8 with playerMadeElekMad -> ABYSS_NO_ELEK -> interruptC (score 5).
            Fixture madFx = new Fixture(csv, scratch.resolve("mad-" + mode));
            madFx.startRealMission();
            madFx.globalMem.set("$gaDHO_playerMadeElekMad", true);
            madFx.mission.advanceStage(madFx.dialog, madFx.memoryMap);
            madFx.localMem.set("$option", "mk1_continue8");
            madFx.mission.callEvent("mk1_continue8", madFx.dialog, List.of(new Token("updateData", com.fs.starfarer.api.util.Misc.TokenType.LITERAL)), madFx.memoryMap);
            check(String.valueOf(madFx.localMem.get("$gaDHO_stage")).equals("ABYSS_NO_ELEK"),
                    mode + " mad stage must be ABYSS_NO_ELEK");
            RuleAPI madWin = madFx.best("DialogOptionSelected");
            check(madWin.getId().equals("gaDHO_mk1explore8interruptC"),
                    mode + " expected interruptC, got " + madWin.getId());

            // 5. Real RC9 declinedTwice2 flow:
            // decline twice -> endFailure -> find array -> gaDHOjustFoundArray5alt2 -> BeginMission ->
            // gaDHO_justFoundArrayEndAbyss (ARRAY_THEN_ABYSS) -> mk1_continue8 -> interruptD wins!
            Fixture decFx = new Fixture(csv, scratch.resolve("declined-" + mode));
            decFx.startRealMission();
            decFx.localMem.set("$option", "gaDHO_visitElekAgainDecline");
            RuleAPI declineRule = decFx.best("DialogOptionSelected");
            check(declineRule.getId().equals("gaDHOvisitElekAgainDecline"), mode + " declineRule");
            // Execute decline side effects safely on native memory (without needing activePerson market).
            decFx.globalMem.set("$gaDHO_declinedTwice", true);
            decFx.globalMem.set("$gaDHO_declinedTwice2", true);
            decFx.mission.advanceStage(decFx.dialog, decFx.memoryMap);
            decFx.globalMem.set("$gaDHO_inProgress", false);
            decFx.globalMem.unset("$gaDHO_ref");

            // Find sensor array -> gaDHO_justFoundArray5 picks gaDHOjustFoundArray5alt2!
            decFx.localMem.set("$option", "gaDHO_justFoundArray5");
            RuleAPI arr5 = decFx.best("DialogOptionSelected");
            check(arr5.getId().equals("gaDHOjustFoundArray5alt2"),
                    mode + " expected gaDHOjustFoundArray5alt2, got " + arr5.getId());
            // Start new mission (as BeginMission gaDHO does) and click gaDHO_justFoundArrayEndAbyss.
            decFx.globalMem.set("$gaDHO_foundArrayFirst", true);
            decFx.startRealMission();
            decFx.localMem.set("$option", "gaDHO_justFoundArrayEndAbyss");
            RuleAPI endAbyss = decFx.best("DialogOptionSelected");
            check(endAbyss.getId().equals("gaDHOjustFoundArrayEndAbyss"), mode + " endAbyss");
            endAbyss.runScript(decFx.dialog, decFx.memoryMap);
            decFx.mission.advanceStage(decFx.dialog, decFx.memoryMap);
            decFx.syncLocalData();
            check(String.valueOf(decFx.localMem.get("$gaDHO_stage")).equals("ARRAY_THEN_ABYSS"),
                    mode + " expected ARRAY_THEN_ABYSS");

            // Check Elek post-abyss return is blocked by !$global.gaDHO_declinedTwice2.
            decFx.entityMem.set("$id", "station_galatia_academy");
            check(!decFx.allIds("PopulateOptions").contains("gaDHOabyssEndElekStart"),
                    mode + " gaDHOabyssEndElekStart must be blocked when declinedTwice2");

            // Reach mk1_continue8 in ARRAY_THEN_ABYSS stage: D must win, Calt & C must NOT match!
            decFx.localMem.set("$option", "mk1_continue8");
            List<String> matchesAbyss = decFx.allIds("DialogOptionSelected");
            check(matchesAbyss.contains("gaDHO_mk1explore8interruptD")
                            && !matchesAbyss.contains("gaDHO_mk1explore8interruptCalt")
                            && !matchesAbyss.contains("gaDHO_mk1explore8interruptC"),
                    mode + " ARRAY_THEN_ABYSS matches mismatch: " + matchesAbyss);
            RuleAPI dWin = decFx.best("DialogOptionSelected");
            check(dWin.getId().equals("gaDHO_mk1explore8interruptD"),
                    mode + " expected interruptD, got " + dWin.getId());
            check(dWin.pickText().equals(EN_INTERRUPT_TEXT), mode + " D$text mismatch");
            check(optionSummary(dWin).equals(List.of("cand".equals(mode) ? ZH_OPT_OUTB : EN_OPT_OUTB)),
                    mode + " D$options mismatch");

            // Also verify if player interacted with Nameless Rock first (stage -> INVESTIGATE_SHIP), D still wins!
            decFx.globalMem.set("$gaDHO_foundRock", true);
            decFx.mission.advanceStage(decFx.dialog, decFx.memoryMap);
            decFx.syncLocalData();
            check(String.valueOf(decFx.localMem.get("$gaDHO_stage")).equals("INVESTIGATE_SHIP"),
                    mode + " expected INVESTIGATE_SHIP");
            check(decFx.best("DialogOptionSelected").getId().equals("gaDHO_mk1explore8interruptD"),
                    mode + " expected interruptD in INVESTIGATE_SHIP");

            // Execute downstream gaDHO_mk1continue8interruptOutB -> completes mission!
            decFx.localMem.set("$option", "gaDHO_mk1continue8interruptOutB");
            RuleAPI outB = decFx.best("DialogOptionSelected");
            check(outB.getId().equals("gaDHO_mk1explore8interruptOutB"), mode + " expected outB");
            outB.runScript(decFx.dialog, decFx.memoryMap);
            check(decFx.mission.getCurrentStage() == GADetectHyperspaceOddity.Stage.COMPLETED
                            && decFx.globalMem.getBoolean("$gaDHO_missionCompleted")
                            && decFx.localMem.getBoolean("$didGADHOinterrupt")
                            && decFx.events.contains("FIRE_BEST:SalvageSpecialFinishedNoContinue:sal_specialFinishedNoContinue"),
                    mode + " outB execution mismatch: stage=" + decFx.mission.getCurrentStage()
                            + " completedFlag=" + decFx.globalMem.getBoolean("$gaDHO_missionCompleted")
                            + " didInt=" + decFx.localMem.getBoolean("$didGADHOinterrupt")
                            + " events=" + decFx.events);

            // 6. Forced impossible dual-flag negative/tie check:
            // Even if $gaDHO_declinedTwice2 AND ABYSS_NO_ELEK were forced together,
            // D (1+1+4=6) and Calt (1+1+2+1+1=6) have EQUAL score 6 (random 50/50 tie, no higher-score shadowing).
            Fixture tieFx = new Fixture(csv, scratch.resolve("tie-" + mode));
            tieFx.startRealMission();
            tieFx.globalMem.set("$gaDHO_declinedTwice2", true);
            tieFx.globalMem.set("$gaDHO_playerMadeElekMad", true);
            tieFx.mission.advanceStage(tieFx.dialog, tieFx.memoryMap);
            tieFx.localMem.set("$option", "mk1_continue8");
            List<String> tieMatches = tieFx.allIds("DialogOptionSelected");
            check(tieMatches.contains("gaDHO_mk1explore8interruptD")
                            && tieMatches.contains("gaDHO_mk1explore8interruptCalt")
                            && tieMatches.contains("gaDHO_mk1explore8interruptC"),
                    mode + " forced dual-flag allIds mismatch: " + tieMatches);
            Set<String> seenWinners = new LinkedHashSet<>();
            for (int i = 0; i < 64 && seenWinners.size() < 2; i++) {
                seenWinners.add(tieFx.best("DialogOptionSelected").getId());
            }
            check(seenWinners.equals(Set.of("gaDHO_mk1explore8interruptD", "gaDHO_mk1explore8interruptCalt")),
                    mode + " expected equal-score 6 tie between D and Calt, saw " + seenWinners);
        }

        // 7. Parser negative controls on gaDHO_mk1explore8interruptD$options.
        String rawCand = Files.readString(candCsv, StandardCharsets.ISO_8859_1);
        String dAnchor = "gaDHO_mk1explore8interruptD,DialogOptionSelected,";
        int dPos = rawCand.indexOf(dAnchor);
        check(dPos >= 0, "Missing interruptD anchor in candidate rules.csv");
        String optToken = "gaDHO_mk1continue8interruptOutB:";
        int optPos = rawCand.indexOf(optToken, dPos);
        check(optPos > dPos, "Missing interruptD option token in candidate rules.csv");

        Path badIdCsv = scratch.resolve("bad-opt-id.csv");
        String badIdText = rawCand.substring(0, optPos) + "$badOptId:" + rawCand.substring(optPos + optToken.length());
        check(!badIdText.equals(rawCand), "Failed to inject bad option id into candidate rules.csv");
        Files.writeString(badIdCsv, badIdText, StandardCharsets.ISO_8859_1);
        boolean rejectedId = false;
        try {
            loadRulesNative(badIdCsv, scratch.resolve("load-bad-id"));
        } catch (java.lang.reflect.InvocationTargetException ex) {
            Throwable cause = ex.getCause();
            while (cause.getCause() != null) cause = cause.getCause();
            check(String.valueOf(cause.getMessage()).contains("Option id starts with $ for rule [gaDHO_mk1explore8interruptD]"),
                    "Unexpected id parser error: " + cause);
            rejectedId = true;
        }
        check(rejectedId, "Parser accepted $-prefixed option id");

        Path badPrioCsv = scratch.resolve("bad-opt-prio.csv");
        String badPrioText = rawCand.substring(0, optPos) + "badprio:" + rawCand.substring(optPos);
        check(!badPrioText.equals(rawCand), "Failed to inject bad priority into candidate rules.csv");
        Files.writeString(badPrioCsv, badPrioText, StandardCharsets.ISO_8859_1);
        boolean rejectedPrio = false;
        try {
            loadRulesNative(badPrioCsv, scratch.resolve("load-bad-prio"));
        } catch (java.lang.reflect.InvocationTargetException ex) {
            rejectedPrio = true;
        }
        check(rejectedPrio, "Parser accepted non-numeric priority prefix");

        System.out.println("PASS VerifyMk1InterruptNative: rules=10627, warnings="
                + stockRes.warnings.size()
                + ", wreck(1st+2nd+generic)+mk1_continue8(none+A+C+D[abyss+ship]+outB)+tie6(D=Calt)+parserNeg(id+prio)=OK");
    }
}
