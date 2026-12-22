import com.fs.starfarer.api.FactoryAPI;
import com.fs.starfarer.api.GameState;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.InteractionDialogImageVisual;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.SoundPlayerAPI;
import com.fs.starfarer.api.campaign.BattleAPI;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.CargoAPI;
import com.fs.starfarer.api.campaign.CharacterDataAPI;
import com.fs.starfarer.api.campaign.FactionAPI;
import com.fs.starfarer.api.campaign.FleetDataAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.InteractionDialogPlugin;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.ReputationActionResponsePlugin;
import com.fs.starfarer.api.campaign.RuleBasedDialog;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.StoryPointActionDelegate;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.VisualPanelAPI;
import com.fs.starfarer.api.campaign.ai.ModularFleetAIAPI;
import com.fs.starfarer.api.campaign.ai.TacticalModulePlugin;
import com.fs.starfarer.api.campaign.econ.CommoditySpecAPI;
import com.fs.starfarer.api.campaign.econ.MarketAPI;
import com.fs.starfarer.api.campaign.rules.MemKeys;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.Option;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.characters.FullName;
import com.fs.starfarer.api.characters.ImportantPeopleAPI;
import com.fs.starfarer.api.characters.MutableCharacterStatsAPI;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.characters.RelationshipAPI;
import com.fs.starfarer.api.combat.ShipHullSpecAPI;
import com.fs.starfarer.api.fleet.FleetMemberAPI;
import com.fs.starfarer.api.impl.campaign.CoreCampaignPluginImpl;
import com.fs.starfarer.api.impl.campaign.CoreReputationPlugin;
import com.fs.starfarer.api.impl.campaign.CoreRuleTokenReplacementGeneratorImpl;
import com.fs.starfarer.api.impl.campaign.intel.bar.events.BarEventManager;
import com.fs.starfarer.api.impl.campaign.rulecmd.CallEvent;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.api.impl.campaign.rulecmd.SetStoryOption;
import com.fs.starfarer.api.ui.LabelAPI;
import com.fs.starfarer.api.util.MutableValue;
import com.fs.starfarer.campaign.CampaignEngine;
import com.fs.starfarer.campaign.rules.Memory;
import com.thoughtworks.xstream.converters.reflection.SunUnsafeReflectionProvider;
import java.awt.Color;
import java.io.ByteArrayOutputStream;
import java.io.PrintStream;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.*;
import org.codehaus.janino.JavaSourceClassLoader;
import org.json.JSONArray;
import org.json.JSONObject;
import org.lwjgl.util.vector.Vector2f;

/**
 * Isolated RC9 native verification for all 38 B6 candidates:
 * 32 token-case-aligned reuses and 6 held items across two held reason categories.
 */
public final class VerifyTextReorderNative {
    private static final String RULES_REL = "data/campaign/rules.csv";
    private static final int EXPECTED_RULE_COUNT = 10627;
    private static final int EXPECTED_WARNING_COUNT = 502;

    private static final List<String> APPROVED_RULES = List.of(
            "abyssalLight_dwellerContSel",
            "TTmarketWeirdModsOutro2a",
            "TTmarketWeirdModsOutro2c",
            "TTpatrolWeirdMods0",
            "BFFIstationTalk2sedge",
            "BFFIstationTalk2sedgeZ",
            "gaFCFikenhildBotherVIPoptDsel",
            "gaFCFikenhildBotherQM2",
            "gaFCarchonAskDemarchonAgainNo",
            "gaFCarchonAskDemOptsCsel2b",
            "gaFCarchBeatReynard",
            "postGAFCretiredArchonPL1",
            "gaPZ_adminAstraia7",
            "gaPZ_rkAgree",
            "gaPZmercOpenComm",
            "gaCOPatherOpenCommAfter",
            "gaProbeDenyAid",
            "gaProbeScavCommBefore",
            "gaVIPPirateOpenComm",
            "gaVIPConMerc",
            "gaBAPirateAccept1",
            "gaBAPirateAccept2",
            "gaBAPirateBluff",
            "ttwi_accept",
            "RSOMofferTextContact2",
            "fwt_acceptSelPay",
            "fwtOpenCommPatherAggroNoPay",
            "fwt_acceptPather",
            "fwt_acceptTriTach",
            "ttContactBribeRep500kAccept",
            "ttContactBribeRep1mAccept",
            "sdPunExCommsHostile"
    );

    private static final Map<String, String> HELD_BAD_PHRASES = Map.of(
            "CMSNResignAskToConfirm_default", "信赖可靠的人",
            "gaProbeConfront", "这是为了我们的公平和公正",
            "gaProbeConfrontAfter", "这是为了我们的公平和公正",
            "gaProbeConfrontAfter3", "然后签了字",
            "gaVIPReturnToHubGoHostile", "终于，他崩溃了",
            "fwtAcceptPirates", "为什么要回到"
    );

    private static void check(boolean ok, String msg) {
        if (!ok) {
            throw new AssertionError(msg);
        }
    }

    private static <T> T proxy(Class<T> iface, java.lang.reflect.InvocationHandler h) {
        return iface.cast(Proxy.newProxyInstance(iface.getClassLoader(), new Class<?>[]{iface}, h));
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
        loader.set(null, new JavaSourceClassLoader(VerifyTextReorderNative.class.getClassLoader()));
        Global.setSettings(proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCurrentState" -> GameState.CAMPAIGN;
            case "isDevMode", "isInGame", "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getBonusXP" -> 0f;
            case "getColor" -> Color.GRAY;
            case "getHighlightColor" -> new Color(0x112233);
            case "getString" -> "";
            case "getAllBarEventSpecs" -> List.of();
            default -> throw new AssertionError("Boot SettingsAPI." + m.getName());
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

    private static List<String> diffRules(Map<String, RuleAPI> before, Map<String, RuleAPI> after) {
        check(before.keySet().equals(after.keySet()), "Rule keysets differ");
        List<String> diffs = new ArrayList<>();
        for (String id : before.keySet()) {
            RuleAPI a = before.get(id);
            RuleAPI b = after.get(id);
            if (!Objects.equals(a.getTrigger(), b.getTrigger())) diffs.add(id + ".trigger");
            if (a.getScriptCopy().size() != b.getScriptCopy().size()) diffs.add(id + ".scriptSize");
            if (!Objects.equals(a.getText(), b.getText())) diffs.add(id + ".text");
            if (!Objects.equals(optionSummary(a), optionSummary(b))) diffs.add(id + ".options");
        }
        return diffs;
    }

    private static FactionAPI makeFaction(String id, String display, String withArticle) {
        return proxy(FactionAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getId" -> id;
            case "getEntityNamePrefix", "getPersonNamePrefixAOrAn" -> "";
            case "getDisplayName" -> display;
            case "getDisplayNameIsOrAre" -> "is";
            case "getDisplayNameWithArticle" -> withArticle;
            case "getDisplayNameLong" -> display;
            case "getDisplayNameLongWithArticle" -> withArticle;
            case "getRelationship" -> 0f;
            case "isAtBest", "isAtWorst" -> false;
            case "toString" -> "Faction(" + id + ")";
            default -> throw new AssertionError("FactionAPI." + m.getName());
        });
    }

    private static PersonAPI makePerson(
            String first,
            String last,
            boolean male,
            FactionAPI faction,
            String post,
            String rank,
            MemoryAPI mem
    ) {
        FullName fullName = new FullName(first, last, male ? FullName.Gender.MALE : FullName.Gender.FEMALE);
        RelationshipAPI rel = proxy(RelationshipAPI.class, (p, m, a) -> switch (m.getName()) {
            case "isAtBest", "isAtWorst" -> false;
            case "getRel" -> 0f;
            default -> throw new AssertionError("RelationshipAPI." + m.getName());
        });
        return proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getId" -> last.toLowerCase(Locale.ROOT);
            case "getName" -> fullName;
            case "getNameString" -> fullName.getFullName();
            case "isMale" -> male;
            case "getFaction" -> faction;
            case "getRelToPlayer" -> rel;
            case "getPost" -> post;
            case "getRank" -> rank;
            case "getMemoryWithoutUpdate" -> mem;
            case "toString" -> fullName.getFullName();
            default -> throw new AssertionError("PersonAPI." + m.getName());
        });
    }

    private static final class SceneEnv {
        final Map<String, MemoryAPI> scope = new LinkedHashMap<>();
        final List<String> paragraphs = new ArrayList<>();
        final List<String> smallSystemLines = new ArrayList<>();
        final List<String> highlightCalls = new ArrayList<>();
        final List<String> options = new ArrayList<>();
        final Map<String, Boolean> optionEnabled = new LinkedHashMap<>();
        final List<String> storyOptions = new ArrayList<>();
        final List<String> effects = new ArrayList<>();
        final MutableValue credits = new MutableValue(2_000_000f);
        final InteractionDialogAPI dialog;
        final CampaignFleetAPI playerFleet;
        final RulesAPI rulesProxy;
        final RulesAPI tokenEngine;
        PersonAPI activePerson;
        SectorEntityToken interactionTarget;
        boolean smallFontMode = false;

        SceneEnv(
                RulesAPI tokenEngine,
                Method bestM,
                Method allM,
                boolean maleNpc,
                boolean malePlayer,
                int fleetShipCount,
                String targetFactionId
        ) throws Exception {
            this.tokenEngine = tokenEngine;
            for (String ns : List.of(
                    MemKeys.LOCAL, MemKeys.PLAYER, MemKeys.ENTITY, MemKeys.MARKET, MemKeys.FACTION, MemKeys.GLOBAL)) {
                scope.put(ns, new Memory());
            }
            FactionAPI targetFaction = makeFaction(targetFactionId, "Independent", "the Independents");
            FactionAPI playerFaction = makeFaction("player", "Player", "the player");
            activePerson = makePerson("Test", "Agent", maleNpc, targetFaction, "Commander", "Captain", new Memory());
            PersonAPI playerPerson = makePerson("Player", "Spacer", malePlayer, playerFaction, "Commander", "Captain", scope.get(MemKeys.PLAYER));

            // Populate $post/$Post on local memory the same way CoreCampaignPluginImpl does.
            scope.get(MemKeys.LOCAL).set("$post", activePerson.getPost().toLowerCase(Locale.ROOT), 0f);
            scope.get(MemKeys.LOCAL).set("$Post", activePerson.getPost(), 0f);
            scope.get(MemKeys.LOCAL).set("$rank", activePerson.getRank().toLowerCase(Locale.ROOT), 0f);
            scope.get(MemKeys.LOCAL).set("$personRank", activePerson.getRank().toLowerCase(Locale.ROOT), 0f);
            scope.get(MemKeys.FACTION).set("$id", targetFactionId, 0f);

            CharacterDataAPI charData = proxy(CharacterDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getName" -> "Player Spacer";
                case "getPerson" -> playerPerson;
                case "getHonorific" -> malePlayer ? "Sir" : "Ma'am";
                case "getMemoryWithoutUpdate" -> scope.get(MemKeys.PLAYER);
                default -> throw new AssertionError("CharacterDataAPI." + m.getName());
            });
            SectorEntityToken planetEntity = proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "laicaille_planet";
                case "getName" -> "Laicaille Habitat";
                default -> throw new AssertionError("PlanetEntity." + m.getName());
            });
            MarketAPI sourceMarket = proxy(MarketAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "eochu_bres";
                case "getName" -> "Eochu Bres";
                case "getPrimaryEntity" -> planetEntity;
                case "getPlanetEntity" -> null;
                case "getMemoryWithoutUpdate" -> scope.get(MemKeys.MARKET);
                default -> throw new AssertionError("MarketAPI." + m.getName());
            });
            scope.get(MemKeys.ENTITY).set("$sourceMarket", sourceMarket);

            ShipHullSpecAPI dummyHullSpec = proxy(ShipHullSpecAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getBaseHullId", "getHullId" -> "lasher";
                default -> throw new AssertionError("ShipHullSpecAPI." + m.getName());
            });
            FleetMemberAPI nonFighter = proxy(FleetMemberAPI.class, (p, m, a) -> switch (m.getName()) {
                case "isFighterWing" -> false;
                case "getHullSpec" -> dummyHullSpec;
                default -> throw new AssertionError("FleetMemberAPI." + m.getName());
            });
            List<FleetMemberAPI> members = new ArrayList<>();
            for (int i = 0; i < fleetShipCount; i++) {
                members.add(nonFighter);
            }
            FleetDataAPI fleetData = proxy(FleetDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getMembersListCopy" -> members;
                default -> throw new AssertionError("FleetDataAPI." + m.getName());
            });
            TacticalModulePlugin tactical = proxy(TacticalModulePlugin.class, (p, m, a) -> switch (m.getName()) {
                case "forceTargetReEval" -> { effects.add("forceTargetReEval"); yield null; }
                default -> throw new AssertionError("TacticalModulePlugin." + m.getName());
            });
            ModularFleetAIAPI fleetAi = proxy(ModularFleetAIAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getTacticalModule" -> tactical;
                case "setActionTextOverride" -> { effects.add("setActionTextOverride:" + a[0]); yield null; }
                default -> throw new AssertionError("ModularFleetAIAPI." + m.getName());
            });
            CargoAPI cargo = proxy(CargoAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getCredits" -> credits;
                default -> throw new AssertionError("CargoAPI." + m.getName());
            });

            CampaignFleetAPI targetFleet = proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getName" -> "Target Fleet";
                case "getLocation" -> new Vector2f();
                case "getActivePerson", "getCommander" -> activePerson;
                case "setActivePerson" -> { activePerson = (PersonAPI) a[0]; effects.add("setActivePerson:" + a[0]); yield null; }
                case "getMarket" -> sourceMarket;
                case "getFaction" -> targetFaction;
                case "getCustomEntitySpec", "getCustomEntityType", "getCustomInteractionDialogImageVisual", "getBattle" -> null;
                case "getMemoryWithoutUpdate", "getMemory" -> scope.get(MemKeys.ENTITY);
                case "getFleetData" -> fleetData;
                case "getAI" -> fleetAi;
                case "isHostileTo" -> false;
                case "clearAssignments" -> { effects.add("clearAssignments"); yield null; }
                case "removeScriptsOfClass" -> { effects.add("removeScripts:" + ((Class<?>) a[0]).getSimpleName()); yield null; }
                case "addAssignment" -> {
                    effects.add("addAssignment:" + a[0] + ":" + (a.length >= 4 ? a[3] : ""));
                    yield null;
                }
                default -> throw new AssertionError("TargetFleet." + m.getName());
            });
            this.interactionTarget = targetFleet;

            this.playerFleet = proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getName" -> "Player Fleet";
                case "getLocation" -> new Vector2f();
                case "getFaction" -> playerFaction;
                case "getCommander", "getActivePerson" -> playerPerson;
                case "getMarket" -> null;
                case "getFleetData" -> fleetData;
                case "getCargo" -> cargo;
                case "getMemoryWithoutUpdate" -> scope.get(MemKeys.PLAYER);
                default -> throw new AssertionError("PlayerFleet." + m.getName());
            });

            LabelAPI dummyLabel = proxy(LabelAPI.class, (p, m, a) -> null);
            TextPanelAPI textPanel = proxy(TextPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "setFontSmallInsignia" -> { smallFontMode = true; yield null; }
                case "setFontInsignia" -> { smallFontMode = false; yield null; }
                case "addPara", "addParagraph" -> {
                    String msg = (String) a[0];
                    if (smallFontMode) {
                        smallSystemLines.add(msg);
                    } else {
                        paragraphs.add(msg);
                    }
                    yield dummyLabel;
                }
                case "highlightInLastPara" -> {
                    if (!smallFontMode) {
                        highlightCalls.add(Arrays.toString((String[]) a[0]));
                    }
                    yield null;
                }
                default -> throw new AssertionError("TextPanelAPI." + m.getName());
            });
            OptionPanelAPI optionPanel = proxy(OptionPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "clearOptions" -> { options.clear(); yield null; }
                case "setEnabled" -> { optionEnabled.put(String.valueOf(a[0]), (Boolean) a[1]); yield null; }
                case "addOptionTooltipAppender" -> null;
                case "addOption" -> { options.add(a[1] + ":" + a[0]); yield null; }
                case "addOptionConfirmation" -> {
                    storyOptions.add("confirm:" + a[0] + ":" + ((StoryPointActionDelegate) a[1]).getTitle());
                    yield null;
                }
                case "setStoryOptionParams" -> {
                    SetStoryOption.StoryOptionParams params = (SetStoryOption.StoryOptionParams) a[1];
                    storyOptions.add("params:" + a[0] + ":" + params.numPoints + ":" + params.logText);
                    yield null;
                }
                default -> throw new AssertionError("OptionPanelAPI." + m.getName());
            });
            VisualPanelAPI visualPanel = proxy(VisualPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "showPlanetInfo" -> { effects.add("showPlanetInfo"); yield null; }
                case "showFleetInfo" -> { effects.add("showFleetInfo"); yield null; }
                case "showImageVisual" -> { effects.add("showImageVisual"); yield null; }
                default -> throw new AssertionError("VisualPanelAPI." + m.getName());
            });
            Object dialogPlugin = Proxy.newProxyInstance(
                    InteractionDialogPlugin.class.getClassLoader(),
                    new Class<?>[]{InteractionDialogPlugin.class, RuleBasedDialog.class},
                    (p, m, a) -> switch (m.getName()) {
                        case "notifyActivePersonChanged" -> { effects.add("notifyActivePersonChanged"); yield null; }
                        case "reinit" -> { effects.add("reinit:" + a[0]); yield null; }
                        default -> throw new AssertionError("DialogPlugin." + m.getName());
                    });
            this.dialog = proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getTextPanel" -> textPanel;
                case "getOptionPanel" -> optionPanel;
                case "getVisualPanel" -> visualPanel;
                case "getPlugin" -> dialogPlugin;
                case "getInteractionTarget" -> interactionTarget;
                case "makeStoryOption" -> null;
                default -> throw new AssertionError("InteractionDialogAPI." + m.getName());
            });
            this.rulesProxy = proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getBestMatching" -> bestM.invoke(null, a[0], a[1], a[2], a[3]);
                case "getAllMatching" -> allM.invoke(null, a[0], a[1], a[2], a[3]);
                case "performTokenReplacement" ->
                        tokenEngine.performTokenReplacement((String) a[0], (String) a[1], (SectorEntityToken) a[2], (Map) a[3]);
                default -> throw new AssertionError("RulesAPI." + m.getName());
            });

            SoundPlayerAPI soundPlayer = proxy(SoundPlayerAPI.class, (p, m, a) -> switch (m.getName()) {
                case "playUISound", "restartCurrentMusic" -> null;
                default -> throw new AssertionError("SoundPlayerAPI." + m.getName());
            });
            FactoryAPI factory = proxy(FactoryAPI.class, (p, m, a) -> switch (m.getName()) {
                case "createPerson" -> makePerson("Created", "Officer", true, targetFaction, "Officer", "Captain", new Memory());
                default -> throw new AssertionError("FactoryAPI." + m.getName());
            });
            MutableCharacterStatsAPI playerStats = proxy(MutableCharacterStatsAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getStoryPoints" -> 10;
                default -> throw new AssertionError("MutableCharacterStatsAPI." + m.getName());
            });
            ImportantPeopleAPI importantPeople = proxy(ImportantPeopleAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getPerson" -> null;
                default -> throw new AssertionError("ImportantPeopleAPI." + m.getName());
            });
            ReputationActionResponsePlugin.ReputationAdjustmentResult repResult =
                    new ReputationActionResponsePlugin.ReputationAdjustmentResult(0f);
            Global.setSector(proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getRules" -> rulesProxy;
                case "getPlayerFleet" -> playerFleet;
                case "getCharacterData" -> charData;
                case "getPlayerPerson" -> playerPerson;
                case "getPlayerStats" -> playerStats;
                case "getImportantPeople" -> importantPeople;
                case "getFaction" -> "player".equals(a[0]) ? playerFaction : targetFaction;
                case "getMemoryWithoutUpdate" -> scope.get(MemKeys.GLOBAL);
                case "adjustPlayerReputation" -> {
                    CoreReputationPlugin.RepActionEnvelope env = (CoreReputationPlugin.RepActionEnvelope) a[0];
                    effects.add("rep:" + a[1]);
                    yield repResult;
                }
                default -> throw new AssertionError("SectorAPI." + m.getName());
            }));
            Global.setFactory(factory);

            CommoditySpecAPI commoditySpec = proxy(CommoditySpecAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "credits";
                case "getName" -> "Credits";
                case "getLowerCaseName" -> "credits";
                default -> throw new AssertionError("CommoditySpecAPI." + m.getName());
            });
            Global.setSettings(proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getCurrentState" -> GameState.CAMPAIGN;
                case "isDevMode", "isInGame", "getBoolean" -> false;
                case "getFloat" -> 1f;
                case "getInt" -> 1;
                case "getBonusXP" -> 0f;
                case "getColor" -> Color.GRAY;
                case "getHighlightColor" -> new Color(0x112233);
                case "getString" -> "";
                case "getAllBarEventSpecs" -> List.of();
                case "getCommoditySpec" -> commoditySpec;
                default -> throw new AssertionError("SettingsAPI." + m.getName());
            }));
            new BarEventManager();
            Global.setSoundPlayer(soundPlayer);
        }
    }

    private static CallEvent.CallableEvent callable(List<String> effects, String prefix) {
        return (ruleId, dialog, params, memoryMap) -> {
            List<String> resolved = new ArrayList<>();
            for (var tok : params) {
                resolved.add(tok.getString(memoryMap));
            }
            effects.add(prefix + ":" + String.join("|", resolved));
            return true;
        };
    }

    private static void setupScopeForRule(String rid, SceneEnv env) {
        MemoryAPI local = env.scope.get(MemKeys.LOCAL);
        MemoryAPI entity = env.scope.get(MemKeys.ENTITY);
        MemoryAPI player = env.scope.get(MemKeys.PLAYER);
        MemoryAPI global = env.scope.get(MemKeys.GLOBAL);
        switch (rid) {
            case "abyssalLight_dwellerContSel" -> {
                local.set("$option", "abyssalLight_dwellerCont");
                local.set("$juvenileDweller", false);
            }
            case "TTmarketWeirdModsOutro2a" -> local.set("$option", "TTmarket_weirdModsOutro2a");
            case "TTmarketWeirdModsOutro2c" -> local.set("$option", "TTmarket_weirdModsOutro2c");
            case "TTpatrolWeirdMods0" -> local.set("$option", "TTpatrol_weirdMods0");
            case "BFFIstationTalk2sedge" -> local.set("$option", "bffi_stationTalk2sedge");
            case "BFFIstationTalk2sedgeZ" -> {
                local.set("$option", "bffi_stationTalk2sedge");
                player.set("$bffi_playerKilledSedgeAfterPond", true);
            }
            case "CMSNResignAskToConfirm_default" -> {}
            case "gaFCFikenhildBotherVIPoptDsel" -> local.set("$option", "gaFC_fikenhildBotherVIPoptDsel");
            case "gaFCFikenhildBotherQM2" -> local.set("$option", "gaFC_fikenhildBotherQM2");
            case "gaFCarchonAskDemarchonAgainNo" -> {
                local.set("$option", "gaFC_archonAskDemarchon");
                local.set("$didGAFCarchonPLdislike", true);
            }
            case "gaFCarchonAskDemOptsCsel2b" -> local.set("$option", "gaFC_archonAskDemOptsCsel2b");
            case "gaFCarchBeatReynard" -> local.set("$option", "gaFCarch_beatReynard");
            case "postGAFCretiredArchonPL1" -> local.set("$option", "postGAFC_retiredArchonPL1");
            case "gaPZ_adminAstraia7" -> {
                local.set("$option", "gaPZ_adminAstraia7");
                global.set("$gaPZ_ref", callable(env.effects, "gaPZ"));
            }
            case "gaPZ_rkAgree" -> {
                local.set("$option", "gaPZ_rkAgree");
                local.set("$gaPZ_rkTithe", 5000);
                entity.set("$gaPZ_ref", callable(env.effects, "gaPZ"));
            }
            case "gaPZmercOpenComm" -> {
                entity.set("$gaPZ_ttMerc", true);
                global.set("$gaPZ_ref", callable(env.effects, "gaPZ"));
            }
            case "gaCOPatherOpenCommAfter" -> {
                entity.set("$gaCO_patherMissionInProgress", false);
                entity.set("$gaCO_patherPermanentFlag", true);
                entity.set("$gaCO_patherTithe", 15000);
            }
            case "gaProbeDenyAid" -> {
                local.set("$option", "gaProbe_denyAid");
                entity.set("$gaProbe_ref", callable(env.effects, "gaProbe"));
            }
            case "gaProbeScavCommBefore" -> {
                entity.set("$gaProbe_scavenger", true);
                entity.set("$gavePackageToPlayer", false);
                local.set("$gaProbe_stage", "GO_TO_PROBE");
                global.set("$gaProbe_ref", callable(env.effects, "gaProbe"));
            }
            case "gaProbeConfront" -> local.set("$option", "gaProbe_confront");
            case "gaProbeConfrontAfter" -> local.set("$option", "gaProbe_confrontAfter");
            case "gaProbeConfrontAfter3" -> {
                local.set("$option", "gaProbe_confrontAfter3");
                global.set("$gaProbe_ref", callable(env.effects, "gaProbe"));
            }
            case "gaVIPPirateOpenComm" -> {
                entity.set("$gaVIP_pirate", true);
                global.set("$gaVIP_ref", callable(env.effects, "gaVIP"));
            }
            case "gaVIPReturnToHubGoHostile" -> {
                local.set("$option", "gaVIP_mercHub");
                local.set("$askedWhatCrime", true);
                local.set("$askedWhatAuthority", true);
                local.set("$askedOrElse", true);
            }
            case "gaVIPConMerc" -> local.set("$option", "gaVIP_mercSendFake");
            case "gaBAPirateAccept1" -> {
                local.set("$option", "gaBA_acceptPirate");
                local.set("$gaBA_cost", 10000);
                global.set("$gaBA_ref", callable(env.effects, "gaBA"));
            }
            case "gaBAPirateAccept2" -> {
                local.set("$option", "gaBA_acceptPirate2");
                local.set("$gaBA_cost", 20000);
                global.set("$gaBA_ref", callable(env.effects, "gaBA"));
            }
            case "gaBAPirateBluff" -> local.set("$option", "gaBA_bluffPirate");
            case "ttwi_accept" -> {
                local.set("$option", "ttwi_accept");
                entity.set("$ttwi_credits", 12000);
            }
            case "RSOMofferTextContact2" -> local.set("$option", "rsom_offerAsk2");
            case "fwt_acceptSelPay" -> {
                local.set("$option", "fwt_accept");
                entity.set("$fwt_payment", 5000);
                entity.set("$fwt_missionFailTrigger", "FWTDefaultFailTrigger");
                entity.set("$fwt_ref", callable(env.effects, "fwt"));
            }
            case "fwtAcceptPirates" -> {
                local.set("$option", "fwt_acceptPirates");
                local.set("$fwt_itOrThem", "it");
                entity.set("$fwt_missionFailTrigger", "FWTDefaultFailTrigger");
                entity.set("$fwt_ref", callable(env.effects, "fwt"));
            }
            case "fwtOpenCommPatherAggroNoPay" -> {
                entity.set("$fwt_wantsThing", true);
                entity.set("$fwt_aggressive", true);
                entity.set("$fwt_payment", 0);
                entity.set("$fwt_theThing", "Alpha Core");
                entity.set("$fwt_TheThing", "Alpha Core");
                env.scope.get(MemKeys.FACTION).set("$id", "luddic_path");
            }
            case "fwt_acceptPather" -> {
                local.set("$option", "fwt_acceptPather");
                local.set("$fwt_theThing", "Alpha Core");
                entity.set("$fwt_missionFailTrigger", "FWTDefaultFailTrigger");
                entity.set("$fwt_ref", callable(env.effects, "fwt"));
            }
            case "fwt_acceptTriTach" -> {
                local.set("$option", "fwt_acceptTT");
                entity.set("$fwt_payment", 8000);
            }
            case "ttContactBribeRep500kAccept" -> local.set("$option", "ttContact_bribeRep500kAccept");
            case "ttContactBribeRep1mAccept" -> local.set("$option", "ttContact_bribeRep1mAccept");
            case "sdPunExCommsHostile" -> {
                entity.set("$SDPE_fleet", true);
                entity.set("$isHostile", true);
            }
            default -> throw new AssertionError("Unknown rule: " + rid);
        }
    }

    private static JSONObject exerciseAll(
            String mode,
            Path csvPath,
            Path scratchRoot,
            RulesAPI tokenEngine
    ) throws Exception {
        LoadResult load = loadRulesNative(csvPath, scratchRoot);
        check(load.byId.size() == EXPECTED_RULE_COUNT, mode + " rule count=" + load.byId.size());
        check(load.warnings.size() == EXPECTED_WARNING_COUNT, mode + " warning count=" + load.warnings.size());

        var rulesCls = Class.forName("com.fs.starfarer.campaign.rules.Rules");
        var bestM = rulesCls.getMethod("o00000", String.class, String.class, InteractionDialogAPI.class, Map.class);
        var allM = rulesCls.getMethod("Ò00000", String.class, String.class, InteractionDialogAPI.class, Map.class);

        JSONObject report = new JSONObject();
        report.put("warningCount", load.warnings.size());

        // Exercise all 32 approved rules across male & female NPCs.
        for (String rid : APPROVED_RULES) {
            RuleAPI rule = load.byId.get(rid);
            check(rule != null, mode + " missing rule " + rid);
            String trigger = rule.getTrigger();
            JSONObject perGender = new JSONObject();
            for (boolean maleNpc : new boolean[]{true, false}) {
                SceneEnv env = new SceneEnv(tokenEngine, bestM, allM, maleNpc, !maleNpc, maleNpc ? 1 : 2, "independent");
                setupScopeForRule(rid, env);
                RuleAPI picked = (RuleAPI) bestM.invoke(null, null, trigger, env.dialog, env.scope);
                check(picked != null && rid.equals(picked.getId()),
                        mode + " expected " + rid + ", got " + (picked == null ? null : picked.getId()));
                check(FireBest.fire(null, env.dialog, env.scope, trigger), mode + " fire failed for " + rid);
                check(!env.paragraphs.isEmpty(), mode + " no paragraphs for " + rid);
                check(env.highlightCalls.isEmpty(), mode + " unexpected highlights for " + rid + ": " + env.highlightCalls);
                String joined = String.join("\n\n", env.paragraphs);
                check(!joined.contains("$"), mode + " unresolved token in " + rid + ": " + joined);
                perGender.put(maleNpc ? "male" : "female", joined);

                if ("gaFCarchonAskDemOptsCsel2b".equals(rid)) {
                    check(env.scope.get(MemKeys.LOCAL).getBoolean("$didGAFCarchonPLdislike"),
                            mode + " gaFCarchonPLdislike flag not set");
                } else if ("gaFCarchBeatReynard".equals(rid)) {
                    check(env.scope.get(MemKeys.GLOBAL).getBoolean("$gaFC_archonPLin"),
                            mode + " gaFCarchPLexcuse chain did not fire");
                } else if ("gaCOPatherOpenCommAfter".equals(rid)) {
                    check(!env.optionEnabled.containsKey("gaCO_ejectAfter"),
                            mode + " gaCO_ejectAfter should remain enabled when credits >= tithe");
                } else if ("fwt_acceptSelPay".equals(rid)) {
                    check(env.effects.contains("fwt:endFailure"),
                            mode + " FWTDefaultFailTrigger did not fire");
                } else if ("ttContactBribeRep500kAccept".equals(rid) || "ttContactBribeRep1mAccept".equals(rid)) {
                    check(env.effects.contains("rep:tritachyon"),
                            mode + " AdjustRep did not target tritachyon: " + env.effects);
                    check(env.scope.get(MemKeys.GLOBAL).getFloat("$didTTrepBribe") == 1f,
                            mode + " $global.didTTrepBribe not incremented");
                } else if ("gaPZmercOpenComm".equals(rid) || "sdPunExCommsHostile".equals(rid)) {
                    if ("gaPZmercOpenComm".equals(rid)) {
                        check(joined.contains("Player Spacer"), mode + " $PlayerName missing in " + rid);
                    } else {
                        check(joined.contains("Commander"), mode + " $Post missing in " + rid);
                    }
                    RuleAPI rehit = (RuleAPI) bestM.invoke(null, null, "OpenCommLink", env.dialog, env.scope);
                    check(rehit == null || !rid.equals(rehit.getId()),
                            mode + " negative ignorePlayerCommRequests failed for " + rid);
                }
            }
            report.put(rid, perGender);
        }

        // Targeted positive/negative controls on key branches.
        // 1) #498 Ship vs Fleet & juvenileDweller negative control.
        {
            SceneEnv singleShip = new SceneEnv(tokenEngine, bestM, allM, true, true, 1, "independent");
            setupScopeForRule("abyssalLight_dwellerContSel", singleShip);
            check(FireBest.fire(null, singleShip.dialog, singleShip.scope, "DialogOptionSelected"),
                    mode + " #498 single ship fire");
            String body1 = String.join("\n", singleShip.paragraphs);
            check(body1.contains("Ship") || body1.contains("舰船"), mode + " #498 single ship token: " + body1);

            SceneEnv multiShip = new SceneEnv(tokenEngine, bestM, allM, false, false, 2, "independent");
            setupScopeForRule("abyssalLight_dwellerContSel", multiShip);
            check(FireBest.fire(null, multiShip.dialog, multiShip.scope, "DialogOptionSelected"),
                    mode + " #498 multi ship fire");
            String body2 = String.join("\n", multiShip.paragraphs);
            check(body2.contains("Fleet") || body2.contains("舰队"), mode + " #498 fleet token: " + body2);

            SceneEnv juv = new SceneEnv(tokenEngine, bestM, allM, true, true, 1, "independent");
            juv.scope.get(MemKeys.LOCAL).set("$option", "abyssalLight_dwellerCont");
            juv.scope.get(MemKeys.LOCAL).set("$juvenileDweller", true);
            RuleAPI juvRule = (RuleAPI) bestM.invoke(null, null, "DialogOptionSelected", juv.dialog, juv.scope);
            check(juvRule != null && "abyssalLight_dwellerContSelJuv".equals(juvRule.getId()),
                    mode + " #498 juvenile negative control failed");
        }

        // 2) #4074 vs #4076 condition override.
        {
            SceneEnv baseSedge = new SceneEnv(tokenEngine, bestM, allM, true, false, 2, "independent");
            baseSedge.scope.get(MemKeys.LOCAL).set("$option", "bffi_stationTalk2sedge");
            RuleAPI r1 = (RuleAPI) bestM.invoke(null, null, "DialogOptionSelected", baseSedge.dialog, baseSedge.scope);
            check(r1 != null && "BFFIstationTalk2sedge".equals(r1.getId()), mode + " #4074 positive failed");

            baseSedge.scope.get(MemKeys.PLAYER).set("$bffi_playerKilledSedgeAfterPond", true);
            RuleAPI r2 = (RuleAPI) bestM.invoke(null, null, "DialogOptionSelected", baseSedge.dialog, baseSedge.scope);
            check(r2 != null && "BFFIstationTalk2sedgeZ".equals(r2.getId()), mode + " #4076 positive failed");
        }

        // 3) #7587 DoCanAffordCheck negative control when credits < tithe.
        {
            SceneEnv poor = new SceneEnv(tokenEngine, bestM, allM, true, false, 2, "independent");
            poor.credits.set(1000f);
            setupScopeForRule("gaCOPatherOpenCommAfter", poor);
            check(FireBest.fire(null, poor.dialog, poor.scope, "OpenCommLink"), mode + " #7587 poor fire");
            check(Boolean.FALSE.equals(poor.optionEnabled.get("gaCO_ejectAfter")),
                    mode + " #7587 poor negative control must disable gaCO_ejectAfter");
        }

        // 4) #9380 fwt_payment <= 0 negative control hits fwt_acceptSelNoPay.
        {
            SceneEnv noPay = new SceneEnv(tokenEngine, bestM, allM, true, false, 2, "independent");
            noPay.scope.get(MemKeys.LOCAL).set("$option", "fwt_accept");
            noPay.scope.get(MemKeys.ENTITY).set("$fwt_payment", 0);
            RuleAPI picked = (RuleAPI) bestM.invoke(null, null, "DialogOptionSelected", noPay.dialog, noPay.scope);
            check(picked != null && "fwt_acceptSelNoPay".equals(picked.getId()),
                    mode + " #9380 no-pay negative control failed");
        }

        // 5) Null-person negative control + candidate exact source token verification.
        {
            SceneEnv nullPerson = new SceneEnv(tokenEngine, bestM, allM, true, true, 2, "independent");
            String rawPather = load.byId.get("gaCOPatherOpenCommAfter").getText().get(0);
            String unreplaced = tokenEngine.performTokenReplacement("gaCOPatherOpenCommAfter", rawPather, null, nullPerson.scope);
            check(unreplaced.contains("$heOrShe") && !unreplaced.contains("$HeOrShe"),
                    mode + " null-person negative control for gaCOPatherOpenCommAfter: " + unreplaced);
            if ("candidate".equals(mode)) {
                String rawMerc = load.byId.get("gaPZmercOpenComm").getText().get(0);
                check(rawMerc.contains("$PlayerName") && !rawMerc.contains("$playername"),
                        "candidate gaPZmercOpenComm must normalize $playername -> $PlayerName");
                String rawSdpe = load.byId.get("sdPunExCommsHostile").getText().get(0);
                check(rawSdpe.contains("$Post") && !rawSdpe.contains("$post"),
                        "candidate sdPunExCommsHostile must normalize $post -> $Post");
            }
        }

        // 6) Verify all 6 held rules remain stock English without defective Chinese phrases.
        for (var entry : HELD_BAD_PHRASES.entrySet()) {
            String rid = entry.getKey();
            String badPhrase = entry.getValue();
            RuleAPI rule = load.byId.get(rid);
            check(rule != null, mode + " missing held rule " + rid);
            String rawText = String.join("\n", rule.getText());
            check(!rawText.contains(badPhrase), mode + " held rule " + rid + " leaked bad phrase");
            SceneEnv env = new SceneEnv(tokenEngine, bestM, allM, false, true, 2, "independent");
            setupScopeForRule(rid, env);
            RuleAPI picked = (RuleAPI) bestM.invoke(null, null, rule.getTrigger(), env.dialog, env.scope);
            check(picked != null && rid.equals(picked.getId()), mode + " held rule dispatch failed: " + rid);
            check(FireBest.fire(null, env.dialog, env.scope, rule.getTrigger()), mode + " held fire failed: " + rid);
            String joined = String.join("\n\n", env.paragraphs);
            check(!joined.contains(badPhrase), mode + " held runtime leaked bad phrase: " + rid);
            report.put(rid, joined);
        }

        // 7) #4512 CMSNResignAskToConfirm_default negative control when faction == hegemony.
        {
            SceneEnv heg = new SceneEnv(tokenEngine, bestM, allM, false, true, 2, "hegemony");
            RuleAPI picked = (RuleAPI) bestM.invoke(null, null, "CMSNResignAskToConfirm", heg.dialog, heg.scope);
            check(picked != null && "CMSNResignAskToConfirm_hegemony".equals(picked.getId()),
                    mode + " #4512 hegemony negative control failed");
        }

        // 8) Bogus option negative control.
        {
            SceneEnv env = new SceneEnv(tokenEngine, bestM, allM, true, false, 2, "independent");
            env.scope.get(MemKeys.LOCAL).set("$option", "__nonexistent_option__");
            RuleAPI bogus = (RuleAPI) bestM.invoke(null, null, "DialogOptionSelected", env.dialog, env.scope);
            check(bogus == null, mode + " bogus option matched: " + bogus);
        }

        return report;
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 4, "stock-rules.csv base-rules.csv cand-rules.csv scratch-dir");
        Path stockCsv = Path.of(args[0]);
        Path baseCsv = Path.of(args[1]);
        Path candCsv = Path.of(args[2]);
        Path scratch = Path.of(args[3]);
        Files.createDirectories(scratch);

        bootParser();
        CampaignEngine shell = (CampaignEngine) new SunUnsafeReflectionProvider().newInstance(CampaignEngine.class);
        RulesAPI tokenEngine = shell.getRules();
        tokenEngine.addTokenReplacementGenerator(new CoreRuleTokenReplacementGeneratorImpl());

        LoadResult stockLoad = loadRulesNative(stockCsv, scratch.resolve("diff-stock"));
        LoadResult baseLoad = loadRulesNative(baseCsv, scratch.resolve("diff-base"));
        LoadResult candLoad = loadRulesNative(candCsv, scratch.resolve("diff-cand"));

        check(stockLoad.byId.size() == EXPECTED_RULE_COUNT
                && baseLoad.byId.size() == EXPECTED_RULE_COUNT
                && candLoad.byId.size() == EXPECTED_RULE_COUNT, "rule count drift");
        check(stockLoad.warnings.equals(baseLoad.warnings)
                && baseLoad.warnings.equals(candLoad.warnings)
                && stockLoad.warnings.size() == EXPECTED_WARNING_COUNT, "warning drift");

        List<String> expectedDiffs = APPROVED_RULES.stream().map(id -> id + ".text").toList();
        List<String> actualDiffs = diffRules(baseLoad.byId, candLoad.byId);
        check(actualDiffs.size() == expectedDiffs.size()
                && new HashSet<>(actualDiffs).equals(new HashSet<>(expectedDiffs)),
                "base->cand diffs=" + actualDiffs);

        for (String heldId : HELD_BAD_PHRASES.keySet()) {
            RuleAPI sRule = stockLoad.byId.get(heldId);
            RuleAPI cRule = candLoad.byId.get(heldId);
            check(Objects.equals(sRule.getText(), cRule.getText())
                    && sRule.getScriptCopy().size() == cRule.getScriptCopy().size(),
                    heldId + " must match stock text and script size");
        }

        JSONObject stockReport = exerciseAll("stock", stockCsv, scratch.resolve("run-stock"), tokenEngine);
        JSONObject baseReport = exerciseAll("base", baseCsv, scratch.resolve("run-base"), tokenEngine);
        JSONObject candReport = exerciseAll("candidate", candCsv, scratch.resolve("run-cand"), tokenEngine);

        for (String rid : APPROVED_RULES) {
            String baseStr = baseReport.get(rid).toString();
            String candStr = candReport.get(rid).toString();
            check(!baseStr.equals(candStr), rid + " candidate body did not change from base");
        }
        for (String heldId : HELD_BAD_PHRASES.keySet()) {
            check(stockReport.getString(heldId).equals(candReport.getString(heldId)),
                    heldId + " runtime text drifted from stock");
        }

        System.out.println("PASS VerifyTextReorderNative: rules=" + EXPECTED_RULE_COUNT
                + " warnings=" + EXPECTED_WARNING_COUNT + " writes=" + APPROVED_RULES.size()
                + " held=" + HELD_BAD_PHRASES.size());
        System.out.println(new JSONObject()
                .put("approved", APPROVED_RULES)
                .put("held", new ArrayList<>(HELD_BAD_PHRASES.keySet()))
                .put("candidate", candReport)
                .toString(2));
    }
}
