import com.fs.starfarer.api.FactoryAPI;
import com.fs.starfarer.api.GameState;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.SoundPlayerAPI;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.CharacterDataAPI;
import com.fs.starfarer.api.campaign.FactionAPI;
import com.fs.starfarer.api.campaign.FleetAssignment;
import com.fs.starfarer.api.campaign.FleetDataAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.StoryPointActionDelegate;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.VisualPanelAPI;
import com.fs.starfarer.api.campaign.ai.ModularFleetAIAPI;
import com.fs.starfarer.api.campaign.ai.TacticalModulePlugin;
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
import com.fs.starfarer.api.impl.campaign.CoreRuleTokenReplacementGeneratorImpl;
import com.fs.starfarer.api.impl.campaign.intel.bar.events.BarEventManager;
import com.fs.starfarer.api.impl.campaign.missions.hub.HubMission;
import com.fs.starfarer.api.impl.campaign.rulecmd.CallEvent;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.api.impl.campaign.rulecmd.SetStoryOption;
import com.fs.starfarer.api.loading.PersonMissionSpec;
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
 * Isolated RC9 native verification for the 8 B1 simple-text candidates:
 * 7 approved reuses (#4976, #7404, #7420, #7444, #7447, #7569, #7930) and
 * 1 held item (#10166 ZGRstartPitch7$text).
 */
public final class VerifySimpleText8Native {
    private static final String RULES_REL = "data/campaign/rules.csv";
    private static final int EXPECTED_RULE_COUNT = 10627;
    private static final int EXPECTED_WARNING_COUNT = 502;
    private static final List<String> APPROVED_RULES = List.of(
            "gaRequestMeeting",
            "asebAskedForWorkBairdTalk",
            "gaDataMissionTextRemnants2",
            "gaDataPirateConvAfterGotData",
            "gaDataGiveCoordsSel",
            "gaCOPatherOpenComm",
            "pwi2Bluff"
    );
    private static final String HELD_RULE = "ZGRstartPitch7";
    private static final String HELD_BAD_PHRASE = "早于 人之领 时期";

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
        loader.set(null, new JavaSourceClassLoader(VerifySimpleText8Native.class.getClassLoader()));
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

    private static PersonAPI makePerson(String first, String last, boolean male, MemoryAPI mem) {
        FullName fullName = new FullName(first, last, male ? FullName.Gender.MALE : FullName.Gender.FEMALE);
        FactionAPI faction = proxy(FactionAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getId" -> "independent";
            case "getEntityNamePrefix" -> "";
            case "getDisplayName" -> "Independent";
            case "getDisplayNameIsOrAre" -> "is";
            case "getDisplayNameWithArticle" -> "the Independents";
            case "getDisplayNameLong" -> "Independents";
            case "getDisplayNameLongWithArticle" -> "the Independents";
            case "getRelationship" -> 0f;
            default -> throw new AssertionError("FactionAPI." + m.getName());
        });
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
            case "getPost" -> "Academician";
            case "getRank" -> "Captain";
            case "getMemoryWithoutUpdate" -> mem;
            default -> throw new AssertionError("PersonAPI." + m.getName());
        });
    }

    private static final class SceneEnv {
        final Map<String, MemoryAPI> scope = new LinkedHashMap<>();
        final List<String> paragraphs = new ArrayList<>();
        final List<String> highlightCalls = new ArrayList<>();
        final List<String> options = new ArrayList<>();
        final List<String> storyOptions = new ArrayList<>();
        final List<String> effects = new ArrayList<>();
        final InteractionDialogAPI dialog;
        final CampaignFleetAPI playerFleet;
        final RulesAPI rulesProxy;
        final RulesAPI tokenEngine;
        PersonAPI activePerson;
        SectorEntityToken interactionTarget;

        SceneEnv(RulesAPI tokenEngine, Method bestM, Method allM, boolean maleNpc, String lastName) throws Exception {
            this.tokenEngine = tokenEngine;
            for (String ns : List.of(
                    MemKeys.LOCAL, MemKeys.PLAYER, MemKeys.ENTITY, MemKeys.MARKET, MemKeys.FACTION, MemKeys.GLOBAL)) {
                scope.put(ns, new Memory());
            }
            activePerson = makePerson("Test", lastName, maleNpc, new Memory());
            PersonAPI playerPerson = makePerson("Player", "Spacer", !maleNpc, scope.get(MemKeys.PLAYER));

            FactionAPI playerFaction = proxy(FactionAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "player";
                case "getEntityNamePrefix" -> "";
                case "getDisplayName" -> "Player";
                case "getDisplayNameIsOrAre" -> "is";
                case "getDisplayNameWithArticle" -> "the player";
                case "getDisplayNameLong" -> "Player";
                case "getDisplayNameLongWithArticle" -> "the player";
                case "getMemoryWithoutUpdate" -> scope.get(MemKeys.PLAYER);
                case "isAtBest", "isAtWorst" -> false;
                default -> throw new AssertionError("PlayerFaction." + m.getName());
            });
            CharacterDataAPI charData = proxy(CharacterDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getName" -> "Player Spacer";
                case "getPerson" -> playerPerson;
                case "getHonorific" -> "Captain";
                default -> throw new AssertionError("CharacterDataAPI." + m.getName());
            });
            SectorEntityToken planetEntity = proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "ruins_planet_id";
                case "getName" -> "Ancyra Ruins";
                default -> throw new AssertionError("PlanetEntity." + m.getName());
            });
            MarketAPI sourceMarket = proxy(MarketAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "source_market";
                case "getName" -> "Source Market";
                case "getPrimaryEntity" -> planetEntity;
                case "getMemoryWithoutUpdate" -> scope.get(MemKeys.MARKET);
                default -> throw new AssertionError("MarketAPI." + m.getName());
            });
            scope.get(MemKeys.ENTITY).set("$sourceMarket", sourceMarket);

            FleetDataAPI fleetData = proxy(FleetDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getMembersListCopy" -> List.of();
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
            CampaignFleetAPI targetFleet = proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getName" -> "Target Fleet";
                case "getLocation" -> new Vector2f();
                case "getActivePerson", "getCommander" -> activePerson;
                case "getMarket" -> sourceMarket;
                case "getFaction", "getCustomEntitySpec", "getCustomEntityType" -> null;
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
                case "getCommander" -> playerPerson;
                case "getActivePerson" -> playerPerson;
                case "getMarket" -> null;
                case "getFleetData" -> fleetData;
                case "getMemoryWithoutUpdate" -> scope.get(MemKeys.PLAYER);
                default -> throw new AssertionError("PlayerFleet." + m.getName());
            });

            TextPanelAPI textPanel = proxy(TextPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "addPara", "addParagraph" -> { paragraphs.add((String) a[0]); yield null; }
                case "highlightInLastPara" -> {
                    highlightCalls.add(Arrays.toString((String[]) a[0]));
                    yield null;
                }
                default -> throw new AssertionError("TextPanelAPI." + m.getName());
            });
            OptionPanelAPI optionPanel = proxy(OptionPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "clearOptions" -> { options.clear(); yield null; }
                case "setEnabled", "addOptionTooltipAppender" -> null;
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
            this.dialog = proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getTextPanel" -> textPanel;
                case "getOptionPanel" -> optionPanel;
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
                case "createPerson" -> makePerson("Created", "Officer", true, new Memory());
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
            Global.setSector(proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getRules" -> rulesProxy;
                case "getPlayerFleet" -> playerFleet;
                case "getCharacterData" -> charData;
                case "getPlayerPerson" -> playerPerson;
                case "getPlayerStats" -> playerStats;
                case "getImportantPeople" -> importantPeople;
                case "getFaction" -> "player".equals(a[0]) ? playerFaction : null;
                case "getMemoryWithoutUpdate" -> scope.get(MemKeys.GLOBAL);
                case "getEntityById" -> "ruins_planet_id".equals(a[0]) ? planetEntity : null;
                default -> throw new AssertionError("SectorAPI." + m.getName());
            }));
            Global.setFactory(factory);

            HubMission ttbMission = proxy(HubMission.class, (p, m, a) -> switch (m.getName()) {
                case "setPersonOverride" -> { effects.add("gaTTB:personOverride"); yield null; }
                case "setGenRandom" -> { effects.add("gaTTB:seed"); yield null; }
                case "createAndAbortIfFailed" -> { effects.add("gaTTB:create"); yield null; }
                case "isMissionCreationAborted" -> false;
                case "getMissionId" -> "gaTTB";
                case "accept" -> { effects.add("gaTTB:accept"); yield null; }
                default -> throw new AssertionError("HubMission." + m.getName());
            });
            PersonMissionSpec ttbSpec = new PersonMissionSpec(new JSONObject()
                    .put("mission id", "gaTTB")
                    .put("plugin", "com.fs.starfarer.api.impl.campaign.missions.hub.BaseHubMission")) {
                @Override
                public HubMission createMission() {
                    effects.add("gaTTB:new");
                    return ttbMission;
                }
            };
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
                case "getMissionSpec" -> {
                    check("gaTTB".equals(a[0]), "Unexpected mission spec: " + a[0]);
                    effects.add("gaTTB:spec");
                    yield ttbSpec;
                }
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

        // 1. gaRequestMeeting
        {
            SceneEnv env = new SceneEnv(tokenEngine, bestM, allM, true, "Agent");
            env.scope.get(MemKeys.LOCAL).set("$option", "gaRequestMeeting");
            env.scope.get(MemKeys.GLOBAL).set("$gaIntro_ref", callable(env.effects, "gaIntro"));
            check(FireBest.fire(null, env.dialog, env.scope, "DialogOptionSelected"), mode + " gaRequestMeeting fire");
            check(env.paragraphs.size() == 1 && !env.paragraphs.get(0).contains("$"), mode + " gaRequestMeeting body");
            check(env.highlightCalls.isEmpty(), mode + " gaRequestMeeting highlights");
            check(env.scope.get(MemKeys.PLAYER).getBoolean("$metBaird"), mode + " $player.metBaird");
            check(env.scope.get(MemKeys.MARKET).getBoolean("$gaIntro_completed"), mode + " $market.gaIntro_completed");
            check(env.effects.equals(List.of("gaIntro:updateStage")), mode + " gaIntro effects");
            check(env.options.size() == 1 && env.options.get(0).startsWith("gaRequestMeeting1:"), mode + " gaRequestMeeting options");
            report.put("gaRequestMeeting", new JSONObject().put("text", env.paragraphs.get(0)).put("options", new JSONArray(env.options)));
        }

        // 2. asebAskedForWorkBairdTalk (+ negative when already asked)
        {
            SceneEnv env = new SceneEnv(tokenEngine, bestM, allM, true, "Sebestyen");
            env.scope.get(MemKeys.LOCAL).set("$option", "mh_open");
            env.scope.get(MemKeys.LOCAL).set("$id", "sebestyen");
            env.scope.get(MemKeys.ENTITY).set("$id", "sebestyen");
            env.scope.get(MemKeys.GLOBAL).set("$asebSayBairdWantsToTalk", true);
            RuleAPI picked = (RuleAPI) bestM.invoke(null, null, "DialogOptionSelected", env.dialog, env.scope);
            check(picked != null && "asebAskedForWorkBairdTalk".equals(picked.getId()), mode + " expected asebAskedForWorkBairdTalk, got " + (picked == null ? null : picked.getId()));
            check(FireBest.fire(null, env.dialog, env.scope, "DialogOptionSelected"), mode + " asebAskedForWorkBairdTalk fire");
            check(env.paragraphs.size() == 1 && !env.paragraphs.get(0).contains("$"), mode + " asebAskedForWorkBairdTalk body");
            check(env.highlightCalls.isEmpty(), mode + " asebAskedForWorkBairdTalk highlights");
            check(env.scope.get(MemKeys.LOCAL).getBoolean("$gaTTB_askedAlready"), mode + " $gaTTB_askedAlready");
            check(env.scope.get(MemKeys.GLOBAL).getBoolean("$bairdWillTalk"), mode + " $global.bairdWillTalk");
            check(env.effects.equals(List.of("gaTTB:spec", "gaTTB:new", "gaTTB:personOverride", "gaTTB:seed", "gaTTB:create", "gaTTB:accept")),
                    mode + " gaTTB effects=" + env.effects);
            check(env.options.size() == 2 && env.options.get(0).startsWith("gaTTB_howAbout:") && env.options.get(1).startsWith("cutCommLink:"),
                    mode + " aseb options=" + env.options);

            // Negative control: second mh_open hits asebAskedForWorkBairdTalk2, not asebAskedForWorkBairdTalk.
            RuleAPI second = (RuleAPI) bestM.invoke(null, null, "DialogOptionSelected", env.dialog, env.scope);
            check(second != null && "asebAskedForWorkBairdTalk2".equals(second.getId()), mode + " negative aseb second match");
            report.put("asebAskedForWorkBairdTalk", new JSONObject().put("text", env.paragraphs.get(0)).put("options", new JSONArray(env.options)));
        }

        // 3. gaDataMissionTextRemnants2 (both male & female NPC)
        {
            JSONObject genders = new JSONObject();
            for (boolean male : new boolean[]{true, false}) {
                SceneEnv env = new SceneEnv(tokenEngine, bestM, allM, male, male ? "Sebestyen" : "Kanta");
                env.scope.get(MemKeys.LOCAL).set("$option", "gaData_remCont");
                env.scope.get(MemKeys.LOCAL).set("$gaData_planetName", "Ancyra IV");
                env.scope.get(MemKeys.GLOBAL).set("$gaData_ref", callable(env.effects, "gaData"));
                check(FireBest.fire(null, env.dialog, env.scope, "DialogOptionSelected"), mode + " gaDataRemnants2 fire");
                check(env.paragraphs.size() == 1 && !env.paragraphs.get(0).contains("$"), mode + " gaDataRemnants2 unresolved var");
                check(env.highlightCalls.isEmpty(), mode + " gaDataRemnants2 highlights");
                check(env.effects.equals(List.of("gaData:showMap|Target: $gaData_planetName")), mode + " gaData showMap=" + env.effects);
                check(env.paragraphs.get(0).contains(male ? "Sebestyen" : "Kanta"), mode + " $personLastName missing");
                check(env.options.size() == 2 && env.options.get(0).startsWith("aseb_accept:") && env.options.get(1).startsWith("aseb_decline:"),
                        mode + " gaDataRemnants2 options");
                genders.put(male ? "male" : "female", env.paragraphs.get(0));
            }
            report.put("gaDataMissionTextRemnants2", genders);
        }

        // 4. gaDataPirateConvAfterGotData (+ negative when !$global.gaData_gotData)
        {
            SceneEnv env = new SceneEnv(tokenEngine, bestM, allM, true, "Raider");
            env.scope.get(MemKeys.GLOBAL).set("$gaData_gotData", true);
            check(FireBest.fire(null, env.dialog, env.scope, "GADataPirateConvStart"), mode + " gaDataPirateAfter fire");
            check(env.paragraphs.size() == 1 && !env.paragraphs.get(0).contains("$"), mode + " gaDataPirateAfter body");
            check(env.highlightCalls.isEmpty(), mode + " gaDataPirateAfter highlights");
            check("this data".equals(env.scope.get(MemKeys.LOCAL).getString("$transmitNoun")), mode + " $transmitNoun");
            check(env.storyOptions.size() == 2 && env.storyOptions.get(0).startsWith("confirm:gaData_bluff:"), mode + " story option");
            check(env.options.size() == 4, mode + " gaDataPirateAfter options");

            SceneEnv neg = new SceneEnv(tokenEngine, bestM, allM, true, "Raider");
            neg.scope.get(MemKeys.GLOBAL).set("$gaData_gotData", false);
            RuleAPI beforeRule = (RuleAPI) bestM.invoke(null, null, "GADataPirateConvStart", neg.dialog, neg.scope);
            check(beforeRule != null && "gaDataPirateConvBeforeGotData".equals(beforeRule.getId()), mode + " negative gotData=false");
            report.put("gaDataPirateConvAfterGotData", new JSONObject().put("text", env.paragraphs.get(0)).put("options", new JSONArray(env.options)));
        }

        // 5. gaDataGiveCoordsSel
        {
            SceneEnv env = new SceneEnv(tokenEngine, bestM, allM, true, "Raider");
            env.scope.get(MemKeys.LOCAL).set("$option", "gaData_transmitCoords");
            env.scope.get(MemKeys.LOCAL).set("$gaData_planetId", "ruins_planet_id");
            env.scope.get(MemKeys.GLOBAL).set("$gaData_ref", callable(env.effects, "gaData"));
            check(FireBest.fire(null, env.dialog, env.scope, "DialogOptionSelected"), mode + " gaDataGiveCoordsSel fire");
            check(env.paragraphs.size() == 1 && !env.paragraphs.get(0).contains("$"), mode + " gaDataGiveCoordsSel body");
            check(env.highlightCalls.isEmpty(), mode + " gaDataGiveCoordsSel highlights");
            check(env.scope.get(MemKeys.GLOBAL).getBoolean("$gaData_gaveCoordsToPirates"), mode + " $global.gaData_gaveCoordsToPirates");
            check(env.effects.contains("gaData:updateStage") && env.effects.contains("clearAssignments"), mode + " fleet assignment effects=" + env.effects);
            check(env.options.size() == 2 && env.options.get(0).startsWith("cutCommLink:") && env.options.get(1).startsWith("gaDataCutCommAngry:"),
                    mode + " gaDataGiveCoordsSel options");
            report.put("gaDataGiveCoordsSel", new JSONObject().put("text", env.paragraphs.get(0)).put("options", new JSONArray(env.options)));
        }

        // 6. gaCOPatherOpenComm (both male & female + negative when ignorePlayerCommRequests)
        {
            JSONObject genders = new JSONObject();
            for (boolean male : new boolean[]{true, false}) {
                SceneEnv env = new SceneEnv(tokenEngine, bestM, allM, male, "Zealot");
                env.scope.get(MemKeys.ENTITY).set("$gaCO_patherMissionInProgress", true);
                env.scope.get(MemKeys.ENTITY).set("$ignorePlayerCommRequests", false);
                env.scope.get(MemKeys.GLOBAL).set("$gaCO_ref", callable(env.effects, "gaCO"));
                check(FireBest.fire(null, env.dialog, env.scope, "OpenCommLink"), mode + " gaCOPatherOpenComm fire");
                check(env.paragraphs.size() == 1 && !env.paragraphs.get(0).contains("$"), mode + " gaCOPatherOpenComm unresolved var");
                check(env.highlightCalls.isEmpty(), mode + " gaCOPatherOpenComm highlights");
                check(env.scope.get(MemKeys.ENTITY).getBoolean("$ignorePlayerCommRequests"), mode + " $entity.ignorePlayerCommRequests");
                check(env.effects.equals(List.of("gaCO:updateData")), mode + " gaCO effects");
                check(env.storyOptions.size() == 2 && env.storyOptions.get(0).startsWith("confirm:gaCO_convince:"), mode + " gaCO story option");
                check(env.options.size() == 3, mode + " gaCO options");
                genders.put(male ? "male" : "female", env.paragraphs.get(0));

                // Negative: repeated OpenCommLink does not match gaCOPatherOpenComm.
                RuleAPI after = (RuleAPI) bestM.invoke(null, null, "OpenCommLink", env.dialog, env.scope);
                check(after == null || !"gaCOPatherOpenComm".equals(after.getId()), mode + " negative ignorePlayerCommRequests");
            }
            report.put("gaCOPatherOpenComm", genders);
        }

        // 7. pwi2Bluff (both male & female + negative null-person token check)
        {
            JSONObject genders = new JSONObject();
            for (boolean male : new boolean[]{true, false}) {
                SceneEnv env = new SceneEnv(tokenEngine, bestM, allM, male, "Pather");
                env.scope.get(MemKeys.LOCAL).set("$option", "pwi2_bluff");
                check(FireBest.fire(null, env.dialog, env.scope, "DialogOptionSelected"), mode + " pwi2Bluff fire");
                check(env.paragraphs.size() == 1, mode + " pwi2Bluff para count");
                String para = env.paragraphs.get(0);
                check(!para.contains("$"), mode + " pwi2Bluff unresolved var in " + para);
                check(env.highlightCalls.isEmpty(), mode + " pwi2Bluff highlights");
                check(para.contains(male ? "Brother" : "Sister") || para.contains(male ? "兄弟" : "姐妹"),
                        mode + " pwi2Bluff missing $BrotherOrSister resolution: " + para);
                check(env.options.size() == 1 && env.options.get(0).startsWith("pwi2_bluff1:"), mode + " pwi2Bluff options");
                genders.put(male ? "male" : "female", para);
            }
            // Negative control: without activePerson, CoreRuleTokenReplacementGeneratorImpl leaves $heOrShe & $BrotherOrSister unresolved.
            SceneEnv noPersonEnv = new SceneEnv(tokenEngine, bestM, allM, true, "Pather");
            noPersonEnv.interactionTarget = null;
            String rawWithTokens = load.byId.get("pwi2Bluff").getText().get(0);
            String unreplaced = tokenEngine.performTokenReplacement("pwi2Bluff", rawWithTokens, null, noPersonEnv.scope);
            check(unreplaced.contains("$BrotherOrSister"), mode + " negative null-person must leave $BrotherOrSister");
            if ("candidate".equals(mode)) {
                check(unreplaced.contains("$heOrShe") && !unreplaced.contains("$HeOrShe"),
                        mode + " candidate pwi2Bluff must repair $HeOrShe -> $heOrShe");
            }
            report.put("pwi2Bluff", genders);
        }

        // 8. ZGRstartPitch7 (held item: script sets $global.gaDHO_zgrHintedButDidNotNameThreat, text stays RC9 English)
        {
            SceneEnv env = new SceneEnv(tokenEngine, bestM, allM, false, "Rao");
            env.scope.get(MemKeys.LOCAL).set("$option", "zgr_makePitch7");
            check(FireBest.fire(null, env.dialog, env.scope, "DialogOptionSelected"), mode + " ZGRstartPitch7 fire");
            check(env.paragraphs.size() == 1 && !env.paragraphs.get(0).contains("$"), mode + " ZGRstartPitch7 body");
            check(env.highlightCalls.isEmpty(), mode + " ZGRstartPitch7 highlights");
            check(env.scope.get(MemKeys.GLOBAL).getBoolean("$gaDHO_zgrHintedButDidNotNameThreat"),
                    mode + " $global.gaDHO_zgrHintedButDidNotNameThreat");
            String para = env.paragraphs.get(0);
            check(para.contains("Early Domain") && !para.contains(HELD_BAD_PHRASE),
                    mode + " ZGRstartPitch7 must stay English stock without mistranslation: " + para);
            check(env.options.size() == 1 && env.options.get(0).startsWith("zgr_makePitch8:"), mode + " ZGRstartPitch7 options");

            // Positive downstream check: ArroyoAskAboutZGR4noOMKI matches when flag is true.
            env.scope.get(MemKeys.LOCAL).set("$option", "arroyo_askAboutZGR4");
            env.scope.get(MemKeys.GLOBAL).set("$foundOneslaught", false);
            RuleAPI arroyoYes = (RuleAPI) bestM.invoke(null, null, "DialogOptionSelected", env.dialog, env.scope);
            check(arroyoYes != null && "ArroyoAskAboutZGR4noOMKI".equals(arroyoYes.getId()), mode + " Arroyo downstream positive");

            // Negative downstream check: clearing the flag prevents ArroyoAskAboutZGR4noOMKI from matching.
            env.scope.get(MemKeys.GLOBAL).unset("$gaDHO_zgrHintedButDidNotNameThreat");
            RuleAPI arroyoNo = (RuleAPI) bestM.invoke(null, null, "DialogOptionSelected", env.dialog, env.scope);
            check(arroyoNo == null || !"ArroyoAskAboutZGR4noOMKI".equals(arroyoNo.getId()), mode + " Arroyo downstream negative");
            report.put("ZGRstartPitch7", new JSONObject().put("text", para).put("options", new JSONArray(env.options)));
        }

        // Negative control: bogus option ID matches none of the DialogOptionSelected rules.
        {
            SceneEnv env = new SceneEnv(tokenEngine, bestM, allM, true, "None");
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
        check(Objects.equals(stockLoad.byId.get(HELD_RULE).getText(), candLoad.byId.get(HELD_RULE).getText())
                && stockLoad.byId.get(HELD_RULE).getScriptCopy().size() == 1
                && candLoad.byId.get(HELD_RULE).getScriptCopy().size() == 1,
                "ZGRstartPitch7 must match stock text and script size");

        JSONObject stockReport = exerciseAll("stock", stockCsv, scratch.resolve("run-stock"), tokenEngine);
        JSONObject baseReport = exerciseAll("base", baseCsv, scratch.resolve("run-base"), tokenEngine);
        JSONObject candReport = exerciseAll("candidate", candCsv, scratch.resolve("run-cand"), tokenEngine);

        for (String rid : APPROVED_RULES) {
            String baseStr = baseReport.get(rid).toString();
            String candStr = candReport.get(rid).toString();
            check(!baseStr.equals(candStr), rid + " candidate body did not change from base");
        }
        check(stockReport.getJSONObject(HELD_RULE).getString("text")
                        .equals(candReport.getJSONObject(HELD_RULE).getString("text")),
                "ZGRstartPitch7 text drifted from stock");

        System.out.println("PASS VerifySimpleText8Native: rules=" + EXPECTED_RULE_COUNT
                + " warnings=" + EXPECTED_WARNING_COUNT + " writes=7 held=1");
        System.out.println(new JSONObject()
                .put("approved", APPROVED_RULES)
                .put("held", HELD_RULE)
                .put("candidate", candReport)
                .toString(2));
    }
}
