import com.fs.starfarer.api.FactoryAPI;
import com.fs.starfarer.api.GameState;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.SoundPlayerAPI;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.CargoAPI;
import com.fs.starfarer.api.campaign.CharacterDataAPI;
import com.fs.starfarer.api.campaign.FactionAPI;
import com.fs.starfarer.api.campaign.FleetDataAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.LocationAPI;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.RepLevel;
import com.fs.starfarer.api.campaign.ReputationActionResponsePlugin.ReputationAdjustmentResult;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.VisualPanelAPI;
import com.fs.starfarer.api.campaign.comm.IntelManagerAPI;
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
import com.fs.starfarer.api.impl.campaign.CoreRuleTokenReplacementGeneratorImpl;
import com.fs.starfarer.api.impl.campaign.intel.bar.events.BarEventManager;
import com.fs.starfarer.api.impl.campaign.rulecmd.CallEvent;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.api.impl.campaign.rulecmd.SetStoryOption;
import com.fs.starfarer.campaign.CampaignEngine;
import com.fs.starfarer.campaign.econ.Market;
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
 * Isolated RC9 native verification for the 52 changed_text_tiny_typo candidates:
 * 37 approved verbatim reuses and 15 held items kept at RC9 stock English.
 */
public final class VerifyCopyeditTypoNative {
    private static final String RULES_REL = "data/campaign/rules.csv";
    private static final int EXPECTED_RULE_COUNT = 10627;
    private static final int EXPECTED_WARNING_COUNT = 502;

    private static final List<String> APPROVED_RULES = List.of(
            "abyssalPlanetoidMiningOp2",
            "gh_activateSel",
            "gateHaulerStart4",
            "lppGileadShrineVisitAgainEndB2",
            "lkeSedgeEnd2Outside",
            "CMSNTextChangeMind_tritachyon",
            "CMSNTextChangeMind_persean",
            "CMSNResignConfirmed_persean",
            "dcall_openComms",
            "mercs_checkLeavingInDebt",
            "gaMeetHegLieutenantOnCoatlSel",
            "gaKAArroyoVisit4",
            "GAKABairdGreeting_RETREIVE_ARCHIVE_Sel",
            "gaATGgateJanusUseResult",
            "pwiOpenComm",
            "pwi2_accept1",
            "ttwiOpenComm",
            "gaIntro2returnSeb5",
            "LOCRPimprisonPiratesAristo",
            "LOCRLoffloadToChurchSecular2",
            "dhiOfferTextBarPirate",
            "hijackOperation3Bar",
            "RaoPitchTestTooSoon",
            "RaoPitchAccept",
            "ZGRstartPitch4",
            "sdtuHyderTalk2BattleLieC2",
            "sdtuHyderTalk3LeadershipCaden",
            "sdtuPostHyderHateRespE",
            "sdtuPostHyderLieBacksCaden",
            "sdtuPostHyderLieBacksMacario",
            "sdtuCadenTalk1",
            "sdtuCadenPledgeVsMacarioText",
            "sdtuReturnNewsEnd",
            "ImoinuKatoSDcomConfront2",
            "ImoinuKantoUmbraMother1liar",
            "plReynardHannanJoinSelYesDev",
            "plReynardHannanJoinSelYes"
    );

    private static final List<String> HELD_RULES = List.of(
            "abyssalLight_maxSensorsSel",
            "StrandedInDeepSpace2",
            "BFFIpsDestroyed3",
            "goToGA_barEvent1a",
            "goToGA_barEvent1b",
            "GAFCSiyavongFikenhildLongEnough",
            "GAFCSiyavongFikenhildLongEnoPL",
            "gaFCLaicaileVisitStartAlamangYes",
            "gaTJMissionText5",
            "CBPather1Aristo",
            "dhiOfferTextBar",
            "sdtuPatrolAgainDidWarrantOpen",
            "sdtuHyderTalkBossPromotionA",
            "sdtuHyderTalk3Leadership",
            "PKGiveToDiktat3"
    );

    private static final Class<?> RENDERER;
    private static final Method RENDERER_MATCH;

    static {
        try {
            RENDERER = Class.forName("com.fs.starfarer.ui.oO0o").getMethod("getRenderer").getReturnType();
            RENDERER_MATCH = RENDERER.getMethod("o00000", String[].class);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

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

    private static List<String> matchHighlightSpans(String body, String... words) throws Exception {
        var renderer = RENDERER.getConstructor().newInstance();
        var textField = RENDERER.getDeclaredField("õo0000");
        textField.setAccessible(true);
        textField.set(renderer, body);
        var maskField = RENDERER.getDeclaredField("if.new");
        maskField.setAccessible(true);
        RENDERER_MATCH.invoke(renderer, (Object) words);
        boolean[] mask = (boolean[]) maskField.get(renderer);
        List<String> out = new ArrayList<>();
        for (int i = 0; i < body.length(); ) {
            if (!mask[i]) {
                i++;
                continue;
            }
            int j = i + 1;
            while (j < body.length() && mask[j]) j++;
            out.add(body.substring(i, j));
            i = j;
        }
        return out;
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
        loader.set(null, new JavaSourceClassLoader(VerifyCopyeditTypoNative.class.getClassLoader()));
        Global.setSettings(proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCurrentState" -> GameState.CAMPAIGN;
            case "isDevMode", "isInGame", "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getBonusXP" -> 0f;
            case "getColor" -> Color.GRAY;
            case "getHighlightColor" -> new Color(0x112233);
            case "getPositiveHighlightColor" -> new Color(0x223344);
            case "getNegativeHighlightColor" -> new Color(0x445566);
            case "getString" -> "";
            case "getAllBarEventSpecs" -> List.of();
            case "getCommoditySpec" -> proxy(CommoditySpecAPI.class, (cp, cm, ca) -> switch (cm.getName()) {
                case "getId" -> "crew";
                case "getName" -> "Crew";
                case "getLowerCaseName" -> "crew";
                case "getIconName" -> "";
                default -> null;
            });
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

    private static Path registeredIsolatedRoot = null;

    @SuppressWarnings("unchecked")
    private static LoadResult loadRulesNative(Path csvPath, Path scratchRoot) throws Exception {
        if (registeredIsolatedRoot == null) {
            registeredIsolatedRoot = scratchRoot.resolve("shared-isolated-data");
            Files.createDirectories(registeredIsolatedRoot.resolve(RULES_REL).getParent());
            var pathsCls = Class.forName("com.fs.util.C");
            Object pathResolver = pathsCls.getMethod("Object").invoke(null);
            pathsCls.getMethod("Õ00000", String.class)
                    .invoke(pathResolver, registeredIsolatedRoot.toString());
        }
        Files.copy(csvPath, registeredIsolatedRoot.resolve(RULES_REL), StandardCopyOption.REPLACE_EXISTING);

        var rulesCls = Class.forName("com.fs.starfarer.campaign.rules.Rules");
        org.apache.log4j.Logger.getLogger(rulesCls).setLevel(org.apache.log4j.Level.ERROR);
        ((Map<?, ?>) getStaticField(rulesCls, "ô00000")).clear();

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

    private static PersonAPI makePerson(String id, String first, String last, boolean male, FactionAPI faction, MemoryAPI mem) {
        FullName fullName = new FullName(first, last, male ? FullName.Gender.MALE : FullName.Gender.FEMALE);
        RelationshipAPI rel = proxy(RelationshipAPI.class, (p, m, a) -> switch (m.getName()) {
            case "isAtBest" -> false;
            case "isAtWorst" -> true;
            case "getRel" -> 0f;
            case "adjustRelationship" -> null;
            default -> null;
        });
        return proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getId" -> id;
            case "getName" -> fullName;
            case "getNameString" -> fullName.getFullName();
            case "isMale" -> male;
            case "getFaction" -> faction;
            case "getRelToPlayer" -> rel;
            case "getPost" -> "Executor";
            case "getRank" -> "Commander";
            case "getMemoryWithoutUpdate" -> mem;
            case "setId", "setFaction", "setRankId", "setPostId", "setImportance", "setPersonality", "setPortraitSprite" -> null;
            default -> null;
        });
    }

    private static final class SceneEnv {
        final Map<String, MemoryAPI> scope = new LinkedHashMap<>();
        final List<String> paragraphs = new ArrayList<>();
        final List<String> highlightCalls = new ArrayList<>();
        final List<String> options = new ArrayList<>();
        final List<String> effects = new ArrayList<>();
        final InteractionDialogAPI dialog;
        final RulesAPI rulesProxy;
        final RulesAPI tokenEngine;
        String factionId = "independent";
        PersonAPI activePerson;
        SectorEntityToken interactionTarget;

        SceneEnv(RulesAPI tokenEngine, Method bestM, Method allM, String factionId, boolean maleNpc) throws Exception {
            this.tokenEngine = tokenEngine;
            this.factionId = factionId;
            for (String ns : List.of(
                    MemKeys.LOCAL, MemKeys.PLAYER, MemKeys.ENTITY, MemKeys.MARKET, MemKeys.FACTION, MemKeys.GLOBAL)) {
                scope.put(ns, new Memory());
            }
            scope.get(MemKeys.FACTION).set("$id", factionId);

            FactionAPI faction = proxy(FactionAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> this.factionId;
                case "getEntityNamePrefix" -> "";
                case "getDisplayName" -> this.factionId;
                case "getDisplayNameIsOrAre" -> "is";
                case "getDisplayNameWithArticle" -> "the " + this.factionId;
                case "getDisplayNameLong" -> this.factionId;
                case "getDisplayNameLongWithArticle" -> "the " + this.factionId;
                case "getRelationship" -> 0f;
                case "isAtWorst" -> true;
                case "isAtBest", "isHostile", "isNeutralFaction", "isPlayerFaction", "getCustomBoolean" -> false;
                case "getMemoryWithoutUpdate" -> scope.get(MemKeys.FACTION);
                case "adjustRelationship" -> {
                    effects.add("adjRep:" + a[0] + ":" + a[1]);
                    yield null;
                }
                default -> null;
            });

            activePerson = makePerson("npc_test", "Test", "Vane", maleNpc, faction, new Memory());
            PersonAPI playerPerson = makePerson("player", "Player", "Spacer", true, faction, scope.get(MemKeys.PLAYER));
            scope.get(MemKeys.PLAYER).set("$playerName", "Player");

            CharacterDataAPI charData = proxy(CharacterDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getName" -> "Player Spacer";
                case "getPerson" -> playerPerson;
                case "getHonorific" -> "Captain";
                case "getMemoryWithoutUpdate", "getMemory" -> scope.get(MemKeys.PLAYER);
                default -> null;
            });

            SectorEntityToken planetEntity = proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "test_entity";
                case "getName" -> "Test Entity";
                case "getFullName" -> "Test Entity";
                case "getMarket" -> null;
                case "getFaction" -> faction;
                case "getMemoryWithoutUpdate", "getMemory" -> scope.get(MemKeys.ENTITY);
                case "getActivePerson" -> activePerson;
                case "getLocationInHyperspace", "getLocation" -> new Vector2f(10f, 20f);
                default -> null;
            });
            MarketAPI market = proxy(MarketAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "test_market";
                case "getName" -> "Test Market";
                case "getPrimaryEntity" -> planetEntity;
                case "getMemoryWithoutUpdate" -> scope.get(MemKeys.MARKET);
                case "getFaction" -> faction;
                case "getFactionId" -> this.factionId;
                case "getSize" -> 4;
                case "getOnOrAt" -> "";
                case "hasCondition", "isPlayerOwned", "isHidden", "isPlanetConditionMarketOnly" -> false;
                default -> null;
            });

            CargoAPI cargo = proxy(CargoAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getQuantity" -> 1000f;
                case "getCommodityQuantity" -> 1000f;
                case "removeCommodity", "addCommodity", "removeFuel", "removeSupplies", "removeCrew" -> null;
                case "getCredits" -> null;
                default -> null;
            });
            FleetDataAPI fleetData = proxy(FleetDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getMembersListCopy" -> List.of();
                default -> List.of();
            });
            LocationAPI location = proxy(LocationAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getFleets", "getAllEntities", "getEntitiesWithTag" -> List.of();
                default -> null;
            });
            CampaignFleetAPI targetFleet = proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getName", "getFullName" -> "Target Fleet";
                case "getLocation", "getLocationInHyperspace" -> new Vector2f(10f, 20f);
                case "getContainingLocation" -> location;
                case "getActivePerson", "getCommander" -> activePerson;
                case "getMarket" -> market;
                case "getFaction" -> faction;
                case "getMemoryWithoutUpdate", "getMemory" -> scope.get(MemKeys.ENTITY);
                case "getFleetData" -> fleetData;
                case "getCargo" -> cargo;
                case "isHostileTo" -> false;
                default -> null;
            });
            this.interactionTarget = targetFleet;

            CampaignFleetAPI playerFleet = proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getName" -> "Player Fleet";
                case "getLocation", "getLocationInHyperspace" -> new Vector2f(0f, 0f);
                case "getContainingLocation" -> location;
                case "getFaction" -> faction;
                case "getCommander", "getActivePerson" -> playerPerson;
                case "getMarket" -> null;
                case "getFleetData" -> fleetData;
                case "getCargo" -> cargo;
                case "getMemoryWithoutUpdate" -> scope.get(MemKeys.PLAYER);
                default -> null;
            });

            TextPanelAPI textPanel = proxy(TextPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "addPara", "addParagraph" -> {
                    paragraphs.add((String) a[0]);
                    yield null;
                }
                case "highlightInLastPara" -> {
                    String[] hlArgs = a.length == 2 ? (String[]) a[1] : (String[]) a[0];
                    highlightCalls.add(Arrays.toString(hlArgs));
                    yield null;
                }
                default -> null;
            });
            OptionPanelAPI optionPanel = proxy(OptionPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "clearOptions" -> { options.clear(); yield null; }
                case "addOption" -> { options.add(a[1] + ":" + a[0]); yield null; }
                default -> null;
            });
            VisualPanelAPI visualPanel = proxy(VisualPanelAPI.class, (p, m, a) -> null);
            this.dialog = proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getTextPanel" -> textPanel;
                case "getOptionPanel" -> optionPanel;
                case "getVisualPanel" -> visualPanel;
                case "getInteractionTarget" -> interactionTarget;
                default -> null;
            });
            this.rulesProxy = proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getBestMatching" -> bestM.invoke(null, a[0], a[1], a[2], a[3]);
                case "getAllMatching" -> allM.invoke(null, a[0], a[1], a[2], a[3]);
                case "performTokenReplacement" ->
                        tokenEngine.performTokenReplacement((String) a[0], (String) a[1], (SectorEntityToken) a[2], (Map) a[3]);
                default -> null;
            });

            MutableCharacterStatsAPI playerStats = proxy(MutableCharacterStatsAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getStoryPoints" -> 10;
                default -> null;
            });
            ImportantPeopleAPI importantPeople = proxy(ImportantPeopleAPI.class, (p, m, a) -> switch (m.getName()) {
                case "containsPerson", "isPersonInPool", "isExcludedFromAnyPerson" -> false;
                default -> null;
            });
            IntelManagerAPI intelManager = proxy(IntelManagerAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getIntel" -> List.of();
                case "hasIntelOfClass", "isPlayerInRangeOfAny" -> false;
                default -> null;
            });
            SoundPlayerAPI soundPlayer = proxy(SoundPlayerAPI.class, (p, m, a) -> null);
            FactoryAPI factory = proxy(FactoryAPI.class, (p, m, a) -> switch (m.getName()) {
                case "createPerson" -> makePerson("created", "Created", "Officer", true, faction, new Memory());
                default -> null;
            });
            List<Object> sectorScripts = new ArrayList<>();
            Map<String, Object> persistentData = new HashMap<>();
            Global.setSector(proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getRules" -> rulesProxy;
                case "getPlayerFleet" -> playerFleet;
                case "getCharacterData" -> charData;
                case "getPlayerPerson" -> playerPerson;
                case "getPlayerStats" -> playerStats;
                case "getImportantPeople" -> importantPeople;
                case "getIntelManager" -> intelManager;
                case "getFaction" -> faction;
                case "getMemoryWithoutUpdate", "getMemory" -> scope.get(MemKeys.GLOBAL);
                case "getPlayerMemoryWithoutUpdate" -> scope.get(MemKeys.PLAYER);
                case "getScripts" -> sectorScripts;
                case "getPersistentData" -> persistentData;
                case "adjustPlayerReputation" -> new ReputationAdjustmentResult(0f);
                default -> null;
            }));
            Global.setFactory(factory);
            new BarEventManager();
            Global.setSoundPlayer(soundPlayer);
        }
    }

    private static String renderText(
            RuleAPI rule,
            RulesAPI tokenEngine,
            SceneEnv env
    ) {
        String raw = String.join("\n\n", rule.getText());
        return tokenEngine.performTokenReplacement(rule.getId(), raw, env.interactionTarget, env.scope);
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

    private static JSONObject verifyRuntime(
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

        // Verify formal Market.getOnOrAt() returns "" as witnessed.
        Market formalMarket = (Market) new SunUnsafeReflectionProvider().newInstance(Market.class);
        String onOrAt = formalMarket.getOnOrAt();
        check("".equals(onOrAt), "Formal Market.getOnOrAt() expected empty string, got " + onOrAt);

        JSONObject rendered = new JSONObject();

        // 1. Render all 37 approved rules with realistic memory tokens and assert zero unresolved $.
        for (String rid : APPROVED_RULES) {
            RuleAPI rule = load.byId.get(rid);
            check(rule != null, mode + " missing approved rule " + rid);
            SceneEnv env = new SceneEnv(tokenEngine, bestM, allM, "independent", true);
            env.scope.get(MemKeys.LOCAL).set("$Post", "Administrator");
            env.scope.get(MemKeys.LOCAL).set("$Rank", "Commander");
            env.scope.get(MemKeys.LOCAL).set("$faction", "Sindrian Diktat");
            env.scope.get(MemKeys.LOCAL).set("$rank", "Officer");
            env.scope.get(MemKeys.LOCAL).set("$entity.ttwi_credits", "50,000");
            env.scope.get(MemKeys.ENTITY).set("$ttwi_credits", "50,000");
            env.scope.get(MemKeys.LOCAL).set("$dhi_industry", "Heavy Industry");
            env.scope.get(MemKeys.LOCAL).set("$dhi_marketOnOrAt", onOrAt);
            env.scope.get(MemKeys.LOCAL).set("$dhi_marketName", "Sindria");
            env.scope.get(MemKeys.LOCAL).set("$dhi_disruptDays", "30");
            env.scope.get(MemKeys.LOCAL).set("$dhi_dist", "12");
            env.scope.get(MemKeys.LOCAL).set("$dhi_reward", "45,000");
            env.scope.get(MemKeys.LOCAL).set("$dhi_marines", "250");
            String body = renderText(rule, tokenEngine, env);
            check(!body.contains("$"), mode + " " + rid + " has unresolved $ in: " + body);
            rendered.put(rid, body);
        }

        // 2. Real RC9 oO0o highlight checks on candidate for the 3 approved rules with Highlight/SetTextHighlights.
        if ("candidate".equals(mode)) {
            List<String> arroyoSpans = matchHighlightSpans(rendered.getString("gaKAArroyoVisit4"), "Gargoyle");
            check(arroyoSpans.equals(List.of("Gargoyle")),
                    "gaKAArroyoVisit4 Gargoyle highlight mismatch: " + arroyoSpans);

            List<String> ttwiSpans = matchHighlightSpans(rendered.getString("ttwiOpenComm"), "50,000");
            check(ttwiSpans.equals(List.of("50,000")),
                    "ttwiOpenComm highlight mismatch: " + ttwiSpans);

            List<String> dhiSpans = matchHighlightSpans(
                    rendered.getString("dhiOfferTextBarPirate"), "30", "12", "45,000", "250");
            check(dhiSpans.equals(List.of("30", "12", "45,000", "250")),
                    "dhiOfferTextBarPirate highlight mismatch: " + dhiSpans);
        }

        // 3. Branch & FireBest dispatch positive/negative controls on key migrated/coupled rules.
        // 3a. dcall_openComms (non-pirate matches dcall_openComms, pirate does NOT match dcall_openComms).
        {
            SceneEnv nonPirate = new SceneEnv(tokenEngine, bestM, allM, "hegemony", true);
            nonPirate.scope.get(MemKeys.ENTITY).set("$distressResponse", true);
            RuleAPI m1 = (RuleAPI) bestM.invoke(null, null, "OpenCommLink", nonPirate.dialog, nonPirate.scope);
            check(m1 != null && "dcall_openComms".equals(m1.getId()),
                    mode + " expected dcall_openComms for hegemony, got " + (m1 == null ? null : m1.getId()));

            SceneEnv pirate = new SceneEnv(tokenEngine, bestM, allM, "pirates", true);
            pirate.scope.get(MemKeys.ENTITY).set("$distressResponse", true);
            RuleAPI m2 = (RuleAPI) bestM.invoke(null, null, "OpenCommLink", pirate.dialog, pirate.scope);
            check(m2 != null && !"dcall_openComms".equals(m2.getId()),
                    mode + " pirate must not match dcall_openComms");
        }

        // 3b. ZGRstartPitch4 (!$foundOneslaught) vs ZGRstartPitch4OMKI ($foundOneslaught).
        {
            SceneEnv noOmki = new SceneEnv(tokenEngine, bestM, allM, "tritachyon", false);
            noOmki.scope.get(MemKeys.LOCAL).set("$option", "zgr_makePitch4");
            RuleAPI r1 = (RuleAPI) bestM.invoke(null, null, "DialogOptionSelected", noOmki.dialog, noOmki.scope);
            check(r1 != null && "ZGRstartPitch4".equals(r1.getId()), mode + " expected ZGRstartPitch4");
            check(FireBest.fire(null, noOmki.dialog, noOmki.scope, "DialogOptionSelected"),
                    mode + " ZGRstartPitch4 fire");
            check(noOmki.paragraphs.size() == 2, mode + " ZGRstartPitch4 + 4b para count=" + noOmki.paragraphs.size());

            SceneEnv omki = new SceneEnv(tokenEngine, bestM, allM, "tritachyon", false);
            omki.scope.get(MemKeys.LOCAL).set("$option", "zgr_makePitch4");
            omki.scope.get(MemKeys.GLOBAL).set("$foundOneslaught", true);
            RuleAPI r2 = (RuleAPI) bestM.invoke(null, null, "DialogOptionSelected", omki.dialog, omki.scope);
            check(r2 != null && "ZGRstartPitch4OMKI".equals(r2.getId()), mode + " expected ZGRstartPitch4OMKI");
        }

        // 3c. RaoPitchTestTooSoon & RaoPitchAccept dispatch cleanly without FireAllIntercept hijacking.
        {
            SceneEnv raoSoon = new SceneEnv(tokenEngine, bestM, allM, "hegemony", true);
            raoSoon.scope.get(MemKeys.LOCAL).set("$option", "rao_pitchTest");
            check(FireBest.fire(null, raoSoon.dialog, raoSoon.scope, "DialogOptionSelected"),
                    mode + " RaoPitchTestTooSoon fire");
            check(raoSoon.scope.get(MemKeys.LOCAL).getBoolean("$pitchNope"), mode + " $pitchNope");
            check(raoSoon.paragraphs.size() == 1, mode + " RaoPitchTestTooSoon unexpected extra para");

            SceneEnv raoAcc = new SceneEnv(tokenEngine, bestM, allM, "hegemony", true);
            raoAcc.scope.get(MemKeys.LOCAL).set("$option", "rao_pitchAccept");
            check(FireBest.fire(null, raoAcc.dialog, raoAcc.scope, "DialogOptionSelected"),
                    mode + " RaoPitchAccept fire");
            check(raoAcc.scope.get(MemKeys.GLOBAL).getBoolean("$orcusRaoAcceptPitch"),
                    mode + " $global.orcusRaoAcceptPitch");
            check(raoAcc.paragraphs.size() >= 1 && !raoAcc.paragraphs.get(0).contains("$"),
                    mode + " RaoPitchAccept missing or unresolved para");
        }

        // 3d. gaKAArroyoVisit4 executes SetTextHighlights + AddTextSmall + FireAll GAKAArroyoHub1.
        {
            SceneEnv arroyo = new SceneEnv(tokenEngine, bestM, allM, "tritachyon", true);
            arroyo.scope.get(MemKeys.LOCAL).set("$option", "gaKA_arroyoVisit4");
            check(FireBest.fire(null, arroyo.dialog, arroyo.scope, "DialogOptionSelected"),
                    mode + " gaKAArroyoVisit4 fire");
            check(arroyo.paragraphs.size() == 2, mode + " gaKAArroyoVisit4 body + AddTextSmall");
            check(arroyo.options.size() == 3, mode + " gaKAArroyoVisit4 options=" + arroyo.options);
        }

        // 3e. LOCRLoffloadToChurchSecular2 executes MarketPostDock cleanly.
        {
            SceneEnv church = new SceneEnv(tokenEngine, bestM, allM, "luddic_church", true);
            church.scope.get(MemKeys.LOCAL).set("$option", "locrl_offloadLuddics2");
            church.scope.get(MemKeys.GLOBAL).set("$locrl_ref", callable(church.effects, "locrl"));
            check(FireBest.fire(null, church.dialog, church.scope, "DialogOptionSelected"),
                    mode + " LOCRLoffloadToChurchSecular2 fire");
            check(church.paragraphs.size() >= 1 && !church.paragraphs.get(0).contains("$"),
                    mode + " LOCRLoffloadToChurchSecular2 para=" + church.paragraphs);
        }

        // 4. Held negative controls: verify all 15 held rules keep RC9 stock text.
        JSONObject heldTexts = new JSONObject();
        for (String rid : HELD_RULES) {
            RuleAPI rule = load.byId.get(rid);
            check(rule != null, mode + " missing held rule " + rid);
            heldTexts.put(rid, String.join("\n\n", rule.getText()));
        }
        check(heldTexts.getString("abyssalLight_maxSensorsSel").contains("drive bubble")
                        && !heldTexts.getString("abyssalLight_maxSensorsSel").contains("护盾泡"),
                mode + " held #500 must keep RC9 drive bubble");
        check(heldTexts.getString("sdtuHyderTalkBossPromotionA").contains("emphatically")
                        && !heldTexts.getString("sdtuHyderTalkBossPromotionA").contains("同情"),
                mode + " held #10732 must keep RC9 emphatically");
        check(heldTexts.getString("sdtuHyderTalk3Leadership").contains("joyless, cynical laugh")
                        && !heldTexts.getString("sdtuHyderTalk3Leadership").contains("大笑"),
                mode + " held #10744 must keep RC9 joyless");
        check(heldTexts.getString("PKGiveToDiktat3").contains("100,000 credits")
                        && !heldTexts.getString("PKGiveToDiktat3").contains("10,000"),
                mode + " held #12270 must keep RC9 100,000 credits");

        return new JSONObject().put("rendered", rendered).put("held", heldTexts);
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

        LoadResult stockLoad = loadRulesNative(stockCsv, scratch.resolve("diff"));
        LoadResult baseLoad = loadRulesNative(baseCsv, scratch.resolve("diff"));
        LoadResult candLoad = loadRulesNative(candCsv, scratch.resolve("diff"));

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

        for (String heldId : HELD_RULES) {
            check(Objects.equals(stockLoad.byId.get(heldId).getText(), candLoad.byId.get(heldId).getText())
                            && stockLoad.byId.get(heldId).getScriptCopy().size()
                            == candLoad.byId.get(heldId).getScriptCopy().size(),
                    "Held rule drifted from stock: " + heldId);
        }

        JSONObject stockRes = verifyRuntime("stock", stockCsv, scratch.resolve("run"), tokenEngine);
        JSONObject baseRes = verifyRuntime("base", baseCsv, scratch.resolve("run"), tokenEngine);
        JSONObject candRes = verifyRuntime("candidate", candCsv, scratch.resolve("run"), tokenEngine);

        JSONObject baseRendered = baseRes.getJSONObject("rendered");
        JSONObject candRendered = candRes.getJSONObject("rendered");
        for (String rid : APPROVED_RULES) {
            check(!baseRendered.getString(rid).equals(candRendered.getString(rid)),
                    rid + " candidate text did not change from base");
        }
        JSONObject stockHeld = stockRes.getJSONObject("held");
        JSONObject candHeld = candRes.getJSONObject("held");
        for (String rid : HELD_RULES) {
            check(stockHeld.getString(rid).equals(candHeld.getString(rid)),
                    rid + " held text drifted from stock");
        }

        System.out.println("PASS VerifyCopyeditTypoNative: rules=" + EXPECTED_RULE_COUNT
                + " warnings=" + EXPECTED_WARNING_COUNT + " writes=37 held=15");
    }
}
