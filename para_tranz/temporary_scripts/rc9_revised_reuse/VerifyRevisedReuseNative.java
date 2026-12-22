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
import com.fs.starfarer.api.campaign.InteractionDialogPlugin;
import com.fs.starfarer.api.campaign.LocationAPI;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.RepLevel;
import com.fs.starfarer.api.campaign.ReputationActionResponsePlugin.ReputationAdjustmentResult;
import com.fs.starfarer.api.campaign.RuleBasedDialog;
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
import com.fs.starfarer.api.impl.campaign.rulecmd.CallEvent.CallableEvent;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireAll;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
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
 * Isolated RC9 native verification for rc9_revised_reuse:
 * 7 approved verbatim reuses + 2 held (#4551 markup, #12920 lock) + D/Calt controls.
 */
public final class VerifyRevisedReuseNative {
    private static final String RULES_REL = "data/campaign/rules.csv";
    private static final int EXPECTED_RULE_COUNT = 10627;
    private static final int EXPECTED_WARNING_COUNT = 502;

    private static final List<String> APPROVED_RULES = List.of(
            "CMSNTextSuitedPart1_hegemony",
            "CMSNTextSuitedPart1_sindrian_diktat",
            "gaATGdaudMeeting3c",
            "defaultJaspisGreeting",
            "raoWarHero1",
            "sdtuUmbraAskAgentSD",
            "sdtuPostCaden1"
    );

    private static final List<String> HELD_RULES = List.of(
            "CMSNTextSuitedPart1_persean",
            "gaDHO_mk1explore8interruptC",
            "gaDHO_mk1explore8interruptD",
            "gaDHO_mk1explore8interruptCalt"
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
        loader.set(null, new JavaSourceClassLoader(VerifyRevisedReuseNative.class.getClassLoader()));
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

    private static FactionAPI makeFaction(String id, MemoryAPI mem, RepLevel fixedRep, List<String> effects) {
        return proxy(FactionAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getId" -> id;
            case "getEntityNamePrefix" -> "";
            case "getDisplayName", "getDisplayNameLong" -> id;
            case "getDisplayNameIsOrAre" -> "is";
            case "getDisplayNameWithArticle", "getDisplayNameLongWithArticle" -> "the " + id;
            case "getRelationship" -> 0f;
            case "getRelationshipLevel" -> fixedRep;
            case "isAtWorst" -> {
                RepLevel lvl = (RepLevel) (a.length == 2 ? a[1] : a[0]);
                yield fixedRep.isAtWorst(lvl);
            }
            case "isAtBest" -> {
                RepLevel lvl = (RepLevel) (a.length == 2 ? a[1] : a[0]);
                yield fixedRep.isAtBest(lvl);
            }
            case "isHostile", "isNeutralFaction", "isPlayerFaction", "getCustomBoolean" -> false;
            case "getMemoryWithoutUpdate" -> mem;
            case "adjustRelationship" -> {
                effects.add("adjRep:" + a[0] + ":" + a[1]);
                yield null;
            }
            default -> null;
        });
    }

    private static PersonAPI makePerson(
            String id, String first, String last, String postId, boolean male, FactionAPI faction, MemoryAPI mem) {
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
            case "getPostId" -> postId;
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

    private static CampaignFleetAPI makeFleet(
            String name, Vector2f loc, LocationAPI containingLoc, PersonAPI commander,
            MarketAPI market, FactionAPI faction, MemoryAPI mem, FleetDataAPI fleetData, CargoAPI cargo) {
        return proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getName", "getFullName" -> name;
            case "getLocation", "getLocationInHyperspace" -> loc;
            case "getContainingLocation" -> containingLoc;
            case "getActivePerson", "getCommander" -> commander;
            case "getMarket" -> market;
            case "getFaction" -> faction;
            case "getMemoryWithoutUpdate", "getMemory" -> mem;
            case "getFleetData" -> fleetData;
            case "getCargo" -> cargo;
            case "isHostileTo" -> false;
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
        final Memory nearbyPirateMem = new Memory();
        final Memory nearbyOtherMem = new Memory();
        PersonAPI activePerson;
        SectorEntityToken interactionTarget;

        SceneEnv(
                RulesAPI tokenEngine,
                Method bestM,
                Method allM,
                String factionId,
                String marketId,
                String postId,
                RepLevel factionRep,
                boolean maleNpc) throws Exception {
            this.tokenEngine = tokenEngine;
            for (String ns : List.of(
                    MemKeys.LOCAL, MemKeys.PLAYER, MemKeys.ENTITY, MemKeys.MARKET, MemKeys.FACTION, MemKeys.PERSON_FACTION, MemKeys.GLOBAL)) {
                scope.put(ns, new Memory());
            }
            scope.get(MemKeys.FACTION).set("$id", factionId);
            scope.get(MemKeys.PERSON_FACTION).set("$id", factionId);
            scope.get(MemKeys.MARKET).set("$id", marketId);

            FactionAPI faction = makeFaction(factionId, scope.get(MemKeys.FACTION), factionRep, effects);
            FactionAPI pirateFaction = makeFaction("pirates", new Memory(), RepLevel.HOSTILE, effects);
            FactionAPI indepFaction = makeFaction("independent", new Memory(), RepLevel.NEUTRAL, effects);

            activePerson = makePerson("npc_test", "Test", "Vane", postId, maleNpc, faction, new Memory());
            PersonAPI jaspisPerson = makePerson("jaspis", "Archcurate", "Jaspis", "administrator", false, faction, new Memory());
            PersonAPI playerPerson = makePerson("player", "Player", "Spacer", "captain", true, faction, scope.get(MemKeys.PLAYER));
            scope.get(MemKeys.PLAYER).set("$playerName", "Player");

            CharacterDataAPI charData = proxy(CharacterDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getName" -> "Player Spacer";
                case "getPerson" -> playerPerson;
                case "getHonorific" -> "Captain";
                case "getMemoryWithoutUpdate", "getMemory" -> scope.get(MemKeys.PLAYER);
                default -> null;
            });

            SectorEntityToken planetEntity = proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> marketId + "_entity";
                case "getName", "getFullName" -> marketId;
                case "getMarket" -> null;
                case "getFaction" -> faction;
                case "getMemoryWithoutUpdate", "getMemory" -> scope.get(MemKeys.ENTITY);
                case "getActivePerson" -> activePerson;
                case "setActivePerson" -> { activePerson = (PersonAPI) a[0]; yield null; }
                case "getLocationInHyperspace", "getLocation" -> new Vector2f(10f, 20f);
                default -> null;
            });
            MarketAPI market = proxy(MarketAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> marketId;
                case "getName" -> marketId;
                case "getPrimaryEntity" -> planetEntity;
                case "getMemoryWithoutUpdate" -> scope.get(MemKeys.MARKET);
                case "getFaction" -> faction;
                case "getFactionId" -> factionId;
                case "getSize" -> 4;
                case "getOnOrAt" -> "";
                case "hasCondition", "isPlayerOwned", "isHidden", "isPlanetConditionMarketOnly" -> false;
                default -> null;
            });

            CargoAPI cargo = proxy(CargoAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getQuantity", "getCommodityQuantity" -> 1000f;
                default -> null;
            });
            FleetDataAPI fleetData = proxy(FleetDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getMembersListCopy" -> List.of();
                default -> List.of();
            });
            List<CampaignFleetAPI> nearbyFleets = new ArrayList<>();
            LocationAPI location = proxy(LocationAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getFleets" -> nearbyFleets;
                case "getAllEntities", "getEntitiesWithTag" -> List.of();
                default -> null;
            });
            nearbyFleets.add(makeFleet("Pirate Patrol", new Vector2f(12f, 20f), location, activePerson, null, pirateFaction, nearbyPirateMem, fleetData, cargo));
            nearbyFleets.add(makeFleet("Indep Trader", new Vector2f(14f, 20f), location, activePerson, null, indepFaction, nearbyOtherMem, fleetData, cargo));

            CampaignFleetAPI targetFleet = makeFleet(
                    "Target Fleet", new Vector2f(10f, 20f), location, activePerson, market, faction, scope.get(MemKeys.ENTITY), fleetData, cargo);
            this.interactionTarget = proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
                case "setActivePerson" -> { activePerson = (PersonAPI) a[0]; yield null; }
                default -> m.invoke(targetFleet, a);
            });

            CampaignFleetAPI playerFleet = makeFleet(
                    "Player Fleet", new Vector2f(0f, 0f), location, playerPerson, null, faction, scope.get(MemKeys.PLAYER), fleetData, cargo);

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
            Object dialogPlugin = Proxy.newProxyInstance(
                    InteractionDialogPlugin.class.getClassLoader(),
                    new Class<?>[]{InteractionDialogPlugin.class, RuleBasedDialog.class},
                    (p, m, a) -> switch (m.getName()) {
                        case "getMemoryMap" -> scope;
                        case "notifyActivePersonChanged", "updateMemory" -> null;
                        default -> null;
                    });
            this.dialog = proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getTextPanel" -> textPanel;
                case "getOptionPanel" -> optionPanel;
                case "getVisualPanel" -> visualPanel;
                case "getPlugin" -> dialogPlugin;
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
            ImportantPeopleAPI.PersonDataAPI jaspisData = proxy(ImportantPeopleAPI.PersonDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getPerson" -> jaspisPerson;
                default -> null;
            });
            ImportantPeopleAPI importantPeople = proxy(ImportantPeopleAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getData" -> "jaspis".equals(a[0]) ? jaspisData : null;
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
                case "createPerson" -> makePerson("created", "Created", "Officer", "officer", true, faction, new Memory());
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

    private static String renderText(RuleAPI rule, RulesAPI tokenEngine, SceneEnv env) {
        String raw = String.join("\n\n", rule.getText());
        return tokenEngine.performTokenReplacement(rule.getId(), raw, env.interactionTarget, env.scope);
    }

    @SuppressWarnings("unchecked")
    private static JSONObject verifyRuntime(
            String mode, Path csvPath, Path scratchRoot, RulesAPI tokenEngine) throws Exception {
        LoadResult load = loadRulesNative(csvPath, scratchRoot);
        check(load.byId.size() == EXPECTED_RULE_COUNT, mode + " rule count=" + load.byId.size());
        check(load.warnings.size() == EXPECTED_WARNING_COUNT, mode + " warning count=" + load.warnings.size());

        var rulesCls = Class.forName("com.fs.starfarer.campaign.rules.Rules");
        var bestM = rulesCls.getMethod("o00000", String.class, String.class, InteractionDialogAPI.class, Map.class);
        var allM = rulesCls.getMethod("Ò00000", String.class, String.class, InteractionDialogAPI.class, Map.class);

        JSONObject rendered = new JSONObject();
        for (String rid : APPROVED_RULES) {
            RuleAPI rule = load.byId.get(rid);
            check(rule != null, mode + " missing approved rule " + rid);
            SceneEnv env = new SceneEnv(tokenEngine, bestM, allM, "independent", "test_market", "captain", RepLevel.NEUTRAL, true);
            String body = renderText(rule, tokenEngine, env);
            check(!body.contains("$"), mode + " " + rid + " unresolved $ in: " + body);
            rendered.put(rid, body);
        }

        // 1. CMSNTextSuitedPart1 positive + negative controls
        for (String fac : List.of("hegemony", "sindrian_diktat", "persean")) {
            SceneEnv env = new SceneEnv(tokenEngine, bestM, allM, fac, "test_market", "captain", RepLevel.NEUTRAL, true);
            RuleAPI w = (RuleAPI) bestM.invoke(null, null, "CMSNTextSuitedPart1", env.dialog, env.scope);
            check(w != null && ("CMSNTextSuitedPart1_" + fac).equals(w.getId()),
                    mode + " CMSN positive failed for " + fac);
        }
        {
            SceneEnv neg = new SceneEnv(tokenEngine, bestM, allM, "unknown_fac", "test_market", "captain", RepLevel.NEUTRAL, true);
            RuleAPI w = (RuleAPI) bestM.invoke(null, null, "CMSNTextSuitedPart1", neg.dialog, neg.scope);
            check(w != null && "CMSNTextSuitedPart1_default".equals(w.getId()),
                    mode + " CMSN negative fallback failed");
        }

        // 2. #6685 gaATGdaudMeeting3c positive (SUSPICIOUS score:2 beats 3b) + FireBest chain to 4 + negative (FRIENDLY)
        {
            SceneEnv pos = new SceneEnv(tokenEngine, bestM, allM, "hegemony", "test_market", "captain", RepLevel.SUSPICIOUS, true);
            RuleAPI w = (RuleAPI) bestM.invoke(null, null, "GAATGdaudMeetingFirearm", pos.dialog, pos.scope);
            check(w != null && "gaATGdaudMeeting3c".equals(w.getId()),
                    mode + " gaATGdaudMeeting3c positive failed: " + (w == null ? null : w.getId()));
            check(FireBest.fire(null, pos.dialog, pos.scope, "GAATGdaudMeetingFirearm"),
                    mode + " gaATGdaudMeeting3c FireBest failed");
            check(pos.paragraphs.size() == 2 && pos.highlightCalls.isEmpty(),
                    mode + " gaATGdaudMeeting3c unexpected paras/highlights: " + pos.paragraphs.size() + " / " + pos.highlightCalls);
            String expectedDaudOpt = "stock".equals(mode)
                    ? "gaATG_daudMeeting5:Follow Rivas"
                    : "gaATG_daudMeeting5:跟随 Rivas";
            check(pos.options.equals(List.of(expectedDaudOpt)),
                    mode + " gaATGdaudMeeting3c downstream options=" + pos.options);

            SceneEnv neg = new SceneEnv(tokenEngine, bestM, allM, "hegemony", "test_market", "captain", RepLevel.FRIENDLY, true);
            RuleAPI wNeg = (RuleAPI) bestM.invoke(null, null, "GAATGdaudMeetingFirearm", neg.dialog, neg.scope);
            check(wNeg != null && "gaATGdaudMeeting3b".equals(wNeg.getId()),
                    mode + " gaATGdaudMeeting3c negative expected 3b, got " + (wNeg == null ? null : wNeg.getId()));
        }

        // 3. #9435 defaultJaspisGreeting positive + FireBest (BeginConversation + PopulateOptions) + negative
        {
            SceneEnv pos = new SceneEnv(tokenEngine, bestM, allM, "luddic_church", "gilead", "administrator", RepLevel.NEUTRAL, false);
            pos.scope.get(MemKeys.LOCAL).set("$id", "jaspis");
            RuleAPI w = (RuleAPI) bestM.invoke(null, null, "PickGreeting", pos.dialog, pos.scope);
            check(w != null && "defaultJaspisGreeting".equals(w.getId()), mode + " defaultJaspisGreeting positive failed");
            check(FireBest.fire(null, pos.dialog, pos.scope, "PickGreeting"), mode + " defaultJaspisGreeting FireBest failed");
            check(pos.paragraphs.size() == 1 && pos.highlightCalls.isEmpty(),
                    mode + " defaultJaspisGreeting unexpected paras/highlights");
            String expectedJaspisOpt = "stock".equals(mode)
                    ? "cutCommLinkPolite:Cut the comm link"
                    : "cutCommLinkPolite:切断通讯链接";
            check(pos.options.contains(expectedJaspisOpt),
                    mode + " defaultJaspisGreeting options=" + pos.options);

            SceneEnv neg = new SceneEnv(tokenEngine, bestM, allM, "luddic_church", "gilead", "administrator", RepLevel.NEUTRAL, false);
            neg.scope.get(MemKeys.LOCAL).set("$id", "not_jaspis");
            RuleAPI wNeg = (RuleAPI) bestM.invoke(null, null, "PickGreeting", neg.dialog, neg.scope);
            check(wNeg == null || !"defaultJaspisGreeting".equals(wNeg.getId()),
                    mode + " defaultJaspisGreeting negative matched unexpectedly");
        }

        // 4. #9486 raoWarHero1 positive + $saidWarHero hides raoWarHero negative
        {
            SceneEnv pos = new SceneEnv(tokenEngine, bestM, allM, "hegemony", "chicomoztoc", "administrator", RepLevel.NEUTRAL, true);
            pos.scope.get(MemKeys.LOCAL).set("$id", "rao");
            List<RuleAPI> beforeOpts = (List<RuleAPI>) allM.invoke(null, null, "PopulateOptions", pos.dialog, pos.scope);
            check(beforeOpts.stream().anyMatch(r -> "raoWarHero".equals(r.getId())),
                    mode + " expected raoWarHero before asking");
            pos.scope.get(MemKeys.LOCAL).set("$option", "rao_warHero1");
            check(FireBest.fire(null, pos.dialog, pos.scope, "DialogOptionSelected"), mode + " raoWarHero1 FireBest failed");
            check(pos.scope.get(MemKeys.LOCAL).getBoolean("$saidWarHero"), mode + " $saidWarHero not set");
            check(pos.paragraphs.size() == 1 && pos.highlightCalls.isEmpty(),
                    mode + " raoWarHero1 unexpected paras/highlights");
            List<RuleAPI> afterOpts = (List<RuleAPI>) allM.invoke(null, null, "PopulateOptions", pos.dialog, pos.scope);
            check(afterOpts.stream().noneMatch(r -> "raoWarHero".equals(r.getId())),
                    mode + " raoWarHero negative control: should be hidden after $saidWarHero");
        }

        // 5. #10861 sdtuUmbraAskAgentSD positive (SD commission, MakeNearbyFleetsHostile + PopulateOptions) + negative
        {
            SceneEnv pos = new SceneEnv(tokenEngine, bestM, allM, "pirates", "umbra", "baseCommander", RepLevel.NEUTRAL, false);
            pos.scope.get(MemKeys.PLAYER).set("$fcm_faction", "sindrian_diktat");
            pos.scope.get(MemKeys.GLOBAL).set("$sdtu_ref", (CallableEvent) (rid, d, t, m) -> {
                m.get(MemKeys.LOCAL).set("$sdtu_stage", "EXTRACT_AGENT", 0f);
                return true;
            });
            List<RuleAPI> prePop = (List<RuleAPI>) allM.invoke(null, null, "PopulateOptions", pos.dialog, pos.scope);
            check(prePop.stream().anyMatch(r -> "sdtuUmbraVIPoptA".equals(r.getId()))
                            && prePop.stream().anyMatch(r -> "sdtuUmbraVIPoptB".equals(r.getId())),
                    mode + " Umbra VIP options missing before sdtuUmbraAskAgentSD");

            pos.scope.get(MemKeys.LOCAL).set("$option", "sdtu_umbraAskAgent");
            RuleAPI w = (RuleAPI) bestM.invoke(null, null, "DialogOptionSelected", pos.dialog, pos.scope);
            check(w != null && "sdtuUmbraAskAgentSD".equals(w.getId()),
                    mode + " sdtuUmbraAskAgentSD positive failed: " + (w == null ? null : w.getId()));
            check(FireBest.fire(null, pos.dialog, pos.scope, "DialogOptionSelected"),
                    mode + " sdtuUmbraAskAgentSD FireBest failed");
            check(pos.paragraphs.size() == 1 && pos.highlightCalls.isEmpty(),
                    mode + " sdtuUmbraAskAgentSD unexpected paras/highlights");
            check(!pos.paragraphs.get(0).contains("$"),
                    mode + " sdtuUmbraAskAgentSD unresolved token in: " + pos.paragraphs.get(0));
            check(pos.scope.get(MemKeys.MARKET).getBoolean("$sdtu_askedAgentWithSDcom"),
                    mode + " $market.sdtu_askedAgentWithSDcom not set");
            check(pos.nearbyPirateMem.getBoolean("$cfai_makeHostile")
                            && pos.nearbyPirateMem.getBoolean("$sawPlayerTransponderOn"),
                    mode + " MakeNearbyFleetsHostile failed to mark pirate fleet");
            check(!pos.nearbyOtherMem.getBoolean("$cfai_makeHostile"),
                    mode + " MakeNearbyFleetsHostile leaked to non-pirate fleet");

            List<RuleAPI> postPop = (List<RuleAPI>) allM.invoke(null, null, "PopulateOptions", pos.dialog, pos.scope);
            check(postPop.stream().noneMatch(r -> "sdtuUmbraVIPoptA".equals(r.getId()) || "sdtuUmbraVIPoptB".equals(r.getId())),
                    mode + " Umbra VIP options must hide after $market.sdtu_askedAgentWithSDcom");

            // Negative control: without SD commission, falls back to sdtuUmbraAskAgent
            SceneEnv neg = new SceneEnv(tokenEngine, bestM, allM, "pirates", "umbra", "baseCommander", RepLevel.NEUTRAL, false);
            neg.scope.get(MemKeys.PLAYER).set("$fcm_faction", "hegemony");
            neg.scope.get(MemKeys.LOCAL).set("$option", "sdtu_umbraAskAgent");
            RuleAPI wNeg = (RuleAPI) bestM.invoke(null, null, "DialogOptionSelected", neg.dialog, neg.scope);
            check(wNeg != null && "sdtuUmbraAskAgent".equals(wNeg.getId()),
                    mode + " sdtuUmbraAskAgentSD negative fallback expected sdtuUmbraAskAgent");
        }

        // 6. #11061 sdtuPostCaden1 positive + negative
        {
            SceneEnv pos = new SceneEnv(tokenEngine, bestM, allM, "sindrian_diktat", "sindria", "administrator", RepLevel.NEUTRAL, true);
            pos.scope.get(MemKeys.LOCAL).set("$option", "sdtu_postCaden1");
            check(FireBest.fire(null, pos.dialog, pos.scope, "DialogOptionSelected"),
                    mode + " sdtuPostCaden1 FireBest failed");
            check(pos.scope.get(MemKeys.PLAYER).getBoolean("$macarioMentionedOrcusRao"),
                    mode + " $player.macarioMentionedOrcusRao not set");
            check(pos.paragraphs.size() == 1 && pos.highlightCalls.isEmpty(),
                    mode + " sdtuPostCaden1 unexpected paras/highlights");
            String expectedCadenOpt = "stock".equals(mode)
                    ? "sdtu_postCaden2:Continue"
                    : "sdtu_postCaden2:继续";
            check(pos.options.equals(List.of(expectedCadenOpt)),
                    mode + " sdtuPostCaden1 options=" + pos.options);
        }

        // 7. Held negative controls: #4551 & #12920/D/Calt stay stock EN, plus D/Calt dispatch check
        JSONObject heldTexts = new JSONObject();
        for (String rid : HELD_RULES) {
            RuleAPI rule = load.byId.get(rid);
            check(rule != null, mode + " missing held rule " + rid);
            heldTexts.put(rid, String.join("\n\n", rule.getText()));
        }
        check(heldTexts.getString("CMSNTextSuitedPart1_persean").contains("with a veto"),
                mode + " #4551 must remain RC9 stock EN");
        for (String rid : List.of("gaDHO_mk1explore8interruptC", "gaDHO_mk1explore8interruptD", "gaDHO_mk1explore8interruptCalt")) {
            check(heldTexts.getString(rid).contains("someone else's project"),
                    mode + " " + rid + " must remain RC9 stock EN");
        }
        check(optionSummary(load.byId.get("gaDHO_mk1explore8interruptCalt"))
                        .equals(List.of("0.0:gaDHO_mk1continue8interruptOutB:Continue")),
                mode + " Calt$options must stay RC9 stock EN");

        // mk1 interrupt dispatch: declinedTwice2 -> D wins; playerMadeElekMad + ABYSS_NO_ELEK -> C wins
        {
            SceneEnv dec = new SceneEnv(tokenEngine, bestM, allM, "independent", "test_market", "captain", RepLevel.NEUTRAL, true);
            dec.scope.get(MemKeys.LOCAL).set("$option", "mk1_continue8");
            dec.scope.get(MemKeys.GLOBAL).set("$gaDHO_inProgress", true);
            dec.scope.get(MemKeys.GLOBAL).set("$gaDHO_declinedTwice2", true);
            dec.scope.get(MemKeys.GLOBAL).set("$gaDHO_ref", (CallableEvent) (rid, d, t, m) -> {
                m.get(MemKeys.LOCAL).set("$gaDHO_stage", "ARRAY_THEN_ABYSS", 0f);
                return true;
            });
            RuleAPI dWin = (RuleAPI) bestM.invoke(null, null, "DialogOptionSelected", dec.dialog, dec.scope);
            check(dWin != null && "gaDHO_mk1explore8interruptD".equals(dWin.getId()),
                    mode + " expected D to win for declinedTwice2");

            SceneEnv mad = new SceneEnv(tokenEngine, bestM, allM, "independent", "test_market", "captain", RepLevel.NEUTRAL, true);
            mad.scope.get(MemKeys.LOCAL).set("$option", "mk1_continue8");
            mad.scope.get(MemKeys.GLOBAL).set("$gaDHO_inProgress", true);
            mad.scope.get(MemKeys.GLOBAL).set("$gaDHO_playerMadeElekMad", true);
            mad.scope.get(MemKeys.GLOBAL).set("$gaDHO_ref", (CallableEvent) (rid, d, t, m) -> {
                m.get(MemKeys.LOCAL).set("$gaDHO_stage", "ABYSS_NO_ELEK", 0f);
                return true;
            });
            RuleAPI cWin = (RuleAPI) bestM.invoke(null, null, "DialogOptionSelected", mad.dialog, mad.scope);
            check(cWin != null && "gaDHO_mk1explore8interruptC".equals(cWin.getId()),
                    mode + " expected C to win for ABYSS_NO_ELEK");
        }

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

        System.out.println("PASS VerifyRevisedReuseNative: rules=" + EXPECTED_RULE_COUNT
                + " warnings=" + EXPECTED_WARNING_COUNT + " writes=7 held=2+D/Calt");
    }
}
