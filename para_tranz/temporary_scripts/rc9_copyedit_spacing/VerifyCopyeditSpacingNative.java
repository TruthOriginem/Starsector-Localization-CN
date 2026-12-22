import com.fs.starfarer.api.FactoryAPI;
import com.fs.starfarer.api.GameState;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.InteractionDialogImageVisual;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.SoundPlayerAPI;
import com.fs.starfarer.api.campaign.CampaignEngineLayers;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.CharacterDataAPI;
import com.fs.starfarer.api.campaign.CommDirectoryAPI;
import com.fs.starfarer.api.campaign.CommDirectoryEntryAPI;
import com.fs.starfarer.api.campaign.FactionAPI;
import com.fs.starfarer.api.campaign.FleetDataAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.InteractionDialogPlugin;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.RepLevel;
import com.fs.starfarer.api.campaign.ReputationActionResponsePlugin.ReputationAdjustmentResult;
import com.fs.starfarer.api.campaign.RuleBasedDialog;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.VisualPanelAPI;
import com.fs.starfarer.api.campaign.econ.MarketAPI;
import com.fs.starfarer.api.campaign.listeners.ListenerManagerAPI;
import com.fs.starfarer.api.campaign.rules.MemKeys;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.Option;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.characters.FullName;
import com.fs.starfarer.api.characters.ImportantPeopleAPI;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.characters.RelationshipAPI;
import com.fs.starfarer.api.graphics.SpriteAPI;
import com.fs.starfarer.api.impl.campaign.CoreRuleTokenReplacementGeneratorImpl;
import com.fs.starfarer.api.impl.campaign.intel.bar.events.BarEventManager;
import com.fs.starfarer.api.impl.campaign.rulecmd.CallEvent;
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
import org.json.JSONArray;
import org.json.JSONObject;
import org.lwjgl.util.vector.Vector2f;

/**
 * Isolated RC9 native readback and runtime dispatch/command positive & negative
 * verification for B8_pending_changed_text_whitespace_case (23 approved + 3 held).
 */
public final class VerifyCopyeditSpacingNative {
    private static final String RULES_REL = "data/campaign/rules.csv";
    private static final int EXPECTED_RULE_COUNT = 10627;
    private static final int EXPECTED_WARNING_COUNT = 502;

    private static final Set<String> APPROVED_RULES = Set.of(
            "gaMeetingScholarship",
            "gaKAArroyoProvostSel2",
            "gaATGcontactYaribayStart",
            "gaATGcontactYaribayA3",
            "gaATGcontactYaribayA4",
            "soeDuelPrepLeaveDatingSim",
            "raoNerieneConvOut3",
            "raoAskDiktatMerc2",
            "kdSKConvoStart",
            "kdLandingDeniedTransponder",
            "kdLandingDeniedStopMe",
            "kdKantaFirstIntro4stand",
            "RHannanMsgFollowupHub",
            "sdtuHyderOfficerSmuggling",
            "sdtuHyderTalk1DontApprove",
            "sdtuHyderTalk3Start2",
            "sdtuHyderTalkBossPromotionB",
            "sdtuPostHyderUsefulnessCheckA",
            "sdtuPostHyderMission2a",
            "sdtuPostHyderMission2b",
            "sdtuPostHyderMission2c",
            "sdtuUmbraAskAgentQM2",
            "kpAudience1StoleZal2"
    );

    private static final Set<String> HELD_RULES = Set.of(
            "sdtuHyderTalk1DServeHeg",
            "lppJaspisBaird1",
            "sdtuUmbraRaidStart"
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

    private static Set<String> diffRules(Map<String, RuleAPI> before, Map<String, RuleAPI> after) {
        check(before.keySet().equals(after.keySet()), "Rule keysets differ");
        Set<String> diffs = new LinkedHashSet<>();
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

    private static PersonAPI makePerson(String id, String first, String last, boolean male, String postId, MemoryAPI mem) {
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
            case "isAtBest", "isAtWorst" -> false;
            default -> throw new AssertionError("FactionAPI." + m.getName());
        });
        RelationshipAPI rel = proxy(RelationshipAPI.class, (p, m, a) -> switch (m.getName()) {
            case "isAtBest", "isAtWorst" -> false;
            case "getRel" -> 0f;
            default -> throw new AssertionError("RelationshipAPI." + m.getName());
        });
        return proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getId" -> id;
            case "getName" -> fullName;
            case "getNameString" -> fullName.getFullName();
            case "isMale" -> male;
            case "getFaction" -> faction;
            case "getRelToPlayer" -> rel;
            case "getPost" -> postId;
            case "getPostId" -> postId;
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
        final List<String> effects = new ArrayList<>();
        final InteractionDialogAPI dialog;
        final CampaignFleetAPI playerFleet;
        final RulesAPI rulesProxy;
        final RulesAPI tokenEngine;
        final Map<String, PersonAPI> people = new LinkedHashMap<>();
        PersonAPI activePerson;
        SectorEntityToken interactionTarget;
        float pirateRep = -0.9f;

        SceneEnv(RulesAPI tokenEngine, Method bestM, Method allM, boolean maleNpc, String personId, String lastName) throws Exception {
            this.tokenEngine = tokenEngine;
            for (String ns : List.of(
                    MemKeys.LOCAL, MemKeys.PLAYER, MemKeys.ENTITY, MemKeys.MARKET, MemKeys.FACTION, MemKeys.GLOBAL)) {
                scope.put(ns, new Memory());
            }
            activePerson = makePerson(personId, "Test", lastName, maleNpc, "stationCommander", new Memory());
            people.put(personId, activePerson);
            people.put("horus_yaribay", makePerson("horus_yaribay", "Horus", "Yaribay", true, "official", new Memory()));
            people.put("neriene_rao", makePerson("neriene_rao", "Neriene", "Rao", false, "noble", new Memory()));
            people.put("macario", makePerson("macario", "Dolos", "Macario", true, "director", new Memory()));
            PersonAPI stationCmd = makePerson("kd_sk", "Port", "King", true, "stationCommander", new Memory());
            people.put("kd_sk", stationCmd);

            PersonAPI playerPerson = makePerson("player", "Player", "Spacer", !maleNpc, "captain", scope.get(MemKeys.PLAYER));

            FactionAPI playerFaction = proxy(FactionAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "player";
                case "getEntityNamePrefix" -> "";
                case "getDisplayName" -> "Player";
                case "getDisplayNameIsOrAre" -> "is";
                case "getDisplayNameWithArticle" -> "the player";
                case "getDisplayNameLong" -> "Player";
                case "getDisplayNameLongWithArticle" -> "the player";
                case "getMemoryWithoutUpdate" -> scope.get(MemKeys.PLAYER);
                case "isAtBest" -> "pirates".equals(a[0]) && pirateRep <= ((RepLevel) a[1]).getMin();
                case "isAtWorst" -> false;
                default -> throw new AssertionError("PlayerFaction." + m.getName());
            });
            FactionAPI piratesFaction = proxy(FactionAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "pirates";
                case "isAtBest" -> {
                    RepLevel level = (RepLevel) a[1];
                    yield pirateRep <= level.getMin();
                }
                case "isAtWorst" -> {
                    RepLevel level = (RepLevel) a[1];
                    yield pirateRep >= level.getMin();
                }
                case "getRelationshipLevel" -> pirateRep <= -0.5f ? RepLevel.HOSTILE : RepLevel.NEUTRAL;
                default -> throw new AssertionError("PiratesFaction." + m.getName());
            });
            CharacterDataAPI charData = proxy(CharacterDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getName" -> "Player Spacer";
                case "getPerson" -> playerPerson;
                case "getHonorific" -> "Captain";
                default -> throw new AssertionError("CharacterDataAPI." + m.getName());
            });

            CommDirectoryEntryAPI skEntry = proxy(CommDirectoryEntryAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getType" -> CommDirectoryEntryAPI.EntryType.PERSON;
                case "getEntryData" -> stationCmd;
                default -> throw new AssertionError("CommDirectoryEntryAPI." + m.getName());
            });
            CommDirectoryAPI commDir = proxy(CommDirectoryAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getEntriesCopy" -> List.of(skEntry);
                default -> throw new AssertionError("CommDirectoryAPI." + m.getName());
            });
            MarketAPI sourceMarket = proxy(MarketAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "source_market";
                case "getName" -> "Source Market";
                case "getPrimaryEntity" -> interactionTarget;
                case "getPlanetEntity" -> null;
                case "getCommDirectory" -> commDir;
                case "getMemoryWithoutUpdate" -> scope.get(MemKeys.MARKET);
                default -> throw new AssertionError("MarketAPI." + m.getName());
            });
            scope.get(MemKeys.ENTITY).set("$sourceMarket", sourceMarket);

            FleetDataAPI fleetData = proxy(FleetDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getMembersListCopy" -> List.of();
                default -> throw new AssertionError("FleetDataAPI." + m.getName());
            });
            SectorEntityToken entityTarget = proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "target_entity";
                case "getName" -> "Target Entity";
                case "getLocation" -> new Vector2f();
                case "getContainingLocation" -> null;
                case "getActivePerson" -> activePerson;
                case "setActivePerson" -> {
                    activePerson = (PersonAPI) a[0];
                    effects.add("setActivePerson:" + (activePerson == null ? "null" : activePerson.getId()));
                    yield null;
                }
                case "getMarket" -> sourceMarket;
                case "getFaction", "getCustomEntitySpec", "getCustomEntityType",
                        "getCustomInteractionDialogImageVisual" -> null;
                case "getMemoryWithoutUpdate", "getMemory" -> scope.get(MemKeys.ENTITY);
                default -> throw new AssertionError("SectorEntityToken." + m.getName());
            });
            this.interactionTarget = entityTarget;

            this.playerFleet = proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getName" -> "Player Fleet";
                case "getLocation" -> new Vector2f();
                case "getContainingLocation" -> null;
                case "getFaction" -> playerFaction;
                case "getCommander", "getActivePerson" -> playerPerson;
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
                case "removeOption" -> {
                    effects.add("removeOption:" + a[0]);
                    options.removeIf(s -> s.startsWith(a[0] + ":"));
                    yield null;
                }
                default -> throw new AssertionError("OptionPanelAPI." + m.getName());
            });
            VisualPanelAPI visualPanel = proxy(VisualPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "showPersonInfo" -> {
                    PersonAPI who = (PersonAPI) a[0];
                    effects.add("showPersonInfo:" + (who == null ? "null" : who.getId()));
                    yield null;
                }
                case "showImagePortion" -> {
                    effects.add("showImagePortion:" + a[0] + ":" + a[1]);
                    yield null;
                }
                default -> throw new AssertionError("VisualPanelAPI." + m.getName());
            });
            InteractionDialogPlugin plugin = (InteractionDialogPlugin) Proxy.newProxyInstance(
                    InteractionDialogPlugin.class.getClassLoader(),
                    new Class<?>[]{InteractionDialogPlugin.class, RuleBasedDialog.class},
                    (p, m, a) -> switch (m.getName()) {
                        case "notifyActivePersonChanged" -> { effects.add("notifyActivePersonChanged"); yield null; }
                        case "reinit" -> { effects.add("reinit:" + a[0]); yield null; }
                        case "updateMemory" -> null;
                        case "getMemoryMap" -> scope;
                        default -> throw new AssertionError("RuleBasedDialog." + m.getName());
                    });
            this.dialog = proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getTextPanel" -> textPanel;
                case "getOptionPanel" -> optionPanel;
                case "getVisualPanel" -> visualPanel;
                case "getInteractionTarget" -> interactionTarget;
                case "getPlugin" -> plugin;
                case "setPromptText" -> null;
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
                case "createPerson" -> makePerson("created", "Created", "Officer", true, "officer", new Memory());
                default -> throw new AssertionError("FactoryAPI." + m.getName());
            });
            ImportantPeopleAPI importantPeople = proxy(ImportantPeopleAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getPerson" -> people.get(a[0]);
                case "getData" -> {
                    PersonAPI found = people.get(a[0]);
                    if (found == null) yield null;
                    yield proxy(ImportantPeopleAPI.PersonDataAPI.class, (dp, dm, da) -> switch (dm.getName()) {
                        case "getPerson" -> found;
                        default -> throw new AssertionError("PersonDataAPI." + dm.getName());
                    });
                }
                default -> throw new AssertionError("ImportantPeopleAPI." + m.getName());
            });
            Global.setSector(proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getRules" -> rulesProxy;
                case "getPlayerFleet" -> playerFleet;
                case "getCharacterData" -> charData;
                case "getPlayerPerson" -> playerPerson;
                case "getImportantPeople" -> importantPeople;
                case "getFaction" -> {
                    String fid = (String) a[0];
                    if ("player".equals(fid)) yield playerFaction;
                    if ("pirates".equals(fid)) yield piratesFaction;
                    yield null;
                }
                case "adjustPlayerReputation" -> {
                    effects.add("adjustRep:" + a[0].getClass().getSimpleName());
                    yield new ReputationAdjustmentResult(0.05f);
                }
                case "getMemoryWithoutUpdate" -> scope.get(MemKeys.GLOBAL);
                case "getListenerManager" -> proxy(ListenerManagerAPI.class, (lp, lm, la) -> switch (lm.getName()) {
                    case "getListeners" -> List.of();
                    case "addListener" -> {
                        effects.add("addListener:" + la[0].getClass().getSimpleName());
                        yield null;
                    }
                    default -> throw new AssertionError("ListenerManagerAPI." + lm.getName());
                });
                case "addScript" -> {
                    effects.add("addScript:" + a[0].getClass().getSimpleName());
                    yield null;
                }
                default -> throw new AssertionError("SectorAPI." + m.getName());
            }));
            Global.setFactory(factory);

            SpriteAPI sprite = proxy(SpriteAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getWidth" -> 480f;
                case "getHeight" -> 300f;
                default -> throw new AssertionError("SpriteAPI." + m.getName());
            });
            Global.setSettings(proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getCurrentState" -> GameState.CAMPAIGN;
                case "isDevMode", "isInGame", "getBoolean", "fileExistsInCommon" -> false;
                case "writeJSONToCommon" -> null;
                case "getFloat" -> 1f;
                case "getInt" -> 1;
                case "getBonusXP" -> 0f;
                case "getColor" -> Color.GRAY;
                case "getHighlightColor" -> new Color(0x112233);
                case "getString" -> "";
                case "getAllBarEventSpecs" -> List.of();
                case "getSprite" -> sprite;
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

        // Check kdSKConvoStart trailing \n\n stripped at Rules load time.
        RuleAPI kdStart = load.byId.get("kdSKConvoStart");
        check(kdStart != null && kdStart.getText().size() == 1, mode + " kdSKConvoStart text size");
        check(!kdStart.getText().get(0).endsWith("\n"), mode + " kdSKConvoStart trailing newline must be trimmed by Rules");

        // Check held rules remain untouched English without legacy bad phrases.
        RuleAPI jaspis = load.byId.get("lppJaspisBaird1");
        check(jaspis != null && jaspis.getText().size() == 1, mode + " jaspis");
        check(jaspis.getText().get(0).contains("I hold not your work for her against your character."),
                mode + " jaspis must stay English");
        check(!jaspis.getText().get(0).contains("不符合你的性格") && !jaspis.getText().get(0).contains("印证我的想法"),
                mode + " jaspis mistranslation leaked");

        RuleAPI umbra = load.byId.get("sdtuUmbraRaidStart");
        check(umbra != null && umbra.getText().size() == 1, mode + " umbra");
        check(umbra.getText().get(0).contains("Umbran ARC/ANTI-affiliated insurrectionists"),
                mode + " umbra must stay English with ANTI");
        check(!umbra.getText().get(0).contains("在 Umbra 的革命者委员会"),
                mode + " umbra omission leaked");

        var rulesCls = Class.forName("com.fs.starfarer.campaign.rules.Rules");
        var bestM = rulesCls.getMethod("o00000", String.class, String.class, InteractionDialogAPI.class, Map.class);
        var allM = rulesCls.getMethod("Ò00000", String.class, String.class, InteractionDialogAPI.class, Map.class);

        JSONObject report = new JSONObject();
        report.put("warningCount", load.warnings.size());

        // 1. #1711 lppJaspisBaird1 (HELD)
        {
            SceneEnv env = new SceneEnv(tokenEngine, bestM, allM, false, "jaspis", "Jaspis");
            env.scope.get(MemKeys.LOCAL).set("$option", "lpp_jaspisRemindBaird");
            env.scope.get(MemKeys.PLAYER).set("$metBaird", true);
            check(FireBest.fire(null, env.dialog, env.scope, "DialogOptionSelected"), mode + " lppJaspisBaird1");
            check(env.paragraphs.size() == 1 && env.paragraphs.get(0).contains("I hold not your work"), mode + " jaspis fire text");
            check(env.scope.get(MemKeys.LOCAL).getInt("$askedJaspis") == 1, mode + " $askedJaspis");
            check(env.scope.get(MemKeys.LOCAL).getBoolean("$askedBaird"), mode + " $askedBaird");
            check(env.options.stream().noneMatch(o -> o.startsWith("lpp_jaspisRemindBaird:")), mode + " jaspis hub option removed");
            report.put("lppJaspisBaird1", new JSONObject().put("text", env.paragraphs.get(0)).put("options", env.options));
        }

        // 2. #4993 gaMeetingScholarship
        {
            SceneEnv env = new SceneEnv(tokenEngine, bestM, allM, false, "baird", "Baird");
            env.scope.get(MemKeys.LOCAL).set("$option", "gaMeetingScholarship");
            env.scope.get(MemKeys.GLOBAL).set("$playerReceivingGAStipend", true);
            check(FireBest.fire(null, env.dialog, env.scope, "DialogOptionSelected"), mode + " gaMeetingScholarship");
            check(env.paragraphs.size() == 1 && env.highlightCalls.isEmpty(), mode + " gaMeetingScholarship body");
            check(env.scope.get(MemKeys.PLAYER).getBoolean("$askedScholarship"), mode + " $player.askedScholarship");
            check(env.options.stream().anyMatch(o -> o.startsWith("gaMeetingAccept:")), mode + " scholarship accept");
            check(env.options.stream().noneMatch(o -> o.startsWith("gaMeetingScholarship:")), mode + " scholarship hidden");
            report.put("gaMeetingScholarship", new JSONObject().put("text", env.paragraphs.get(0)).put("options", env.options));
        }

        // 3. #5081 gaKAArroyoProvostSel2
        {
            SceneEnv env = new SceneEnv(tokenEngine, bestM, allM, true, "arroyo", "Arroyo");
            env.scope.get(MemKeys.LOCAL).set("$option", "gaKA_arroyoProvost2");
            env.scope.get(MemKeys.GLOBAL).set("$gaKA_ref", callable(env.effects, "gaKA"));
            check(FireBest.fire(null, env.dialog, env.scope, "DialogOptionSelected"), mode + " gaKAArroyoProvostSel2");
            check(env.paragraphs.size() == 1 && env.highlightCalls.isEmpty(), mode + " gaKAArroyoProvostSel2 body");
            check(env.scope.get(MemKeys.LOCAL).getBoolean("$toldToVisitChalet"), mode + " $toldToVisitChalet");
            check(env.scope.get(MemKeys.GLOBAL).getBoolean("$gaKA_visitArroyo"), mode + " $global.gaKA_visitArroyo");
            check(env.effects.equals(List.of("gaKA:updateStage")), mode + " gaKA effects");
            check(env.options.size() == 1 && env.options.get(0).startsWith("cutCommLinkNoText:"), mode + " gaKA options");
            report.put("gaKAArroyoProvostSel2", new JSONObject().put("text", env.paragraphs.get(0)).put("options", env.options));
        }

        // 4. #6601 gaATGcontactYaribayStart (+ negative when gotYaribayCredentials == true)
        {
            SceneEnv env = new SceneEnv(tokenEngine, bestM, allM, true, "horus_yaribay", "Yaribay");
            env.scope.get(MemKeys.LOCAL).set("$id", "horus_yaribay");
            env.scope.get(MemKeys.ENTITY).set("$id", "horus_yaribay");
            env.scope.get(MemKeys.GLOBAL).set("$gaATG_goTalkToYaribay", true);
            env.scope.get(MemKeys.PLAYER).set("$isLeagueMember", true);
            RuleAPI picked = (RuleAPI) bestM.invoke(null, null, "PickGreeting", env.dialog, env.scope);
            check(picked != null && "gaATGcontactYaribayStart".equals(picked.getId()), mode + " pick gaATGcontactYaribayStart");
            check(FireBest.fire(null, env.dialog, env.scope, "PickGreeting"), mode + " fire gaATGcontactYaribayStart");
            check(env.paragraphs.size() == 1 && env.effects.contains("showPersonInfo:horus_yaribay"),
                    mode + " yaribay visual effects=" + env.effects + " paras=" + env.paragraphs);
            check(env.options.stream().anyMatch(o -> o.startsWith("gaATG_contactYaribay1:")), mode + " yaribay optA");
            check(env.options.stream().anyMatch(o -> o.startsWith("gaATG_contactYaribay1PL:")), mode + " yaribay optB");

            env.scope.get(MemKeys.PLAYER).set("$gotYaribayCredentials", true);
            RuleAPI neg = (RuleAPI) bestM.invoke(null, null, "PickGreeting", env.dialog, env.scope);
            check(neg == null || !"gaATGcontactYaribayStart".equals(neg.getId()), mode + " negative yaribay credentials");
            report.put("gaATGcontactYaribayStart", new JSONObject().put("text", env.paragraphs.get(0)).put("options", env.options));
        }

        // 5 & 6. #6630 gaATGcontactYaribayA3 & #6631 gaATGcontactYaribayA4
        for (String opt : List.of("gaATG_contactYaribayA3", "gaATG_contactYaribayA4")) {
            SceneEnv env = new SceneEnv(tokenEngine, bestM, allM, true, "horus_yaribay", "Yaribay");
            env.scope.get(MemKeys.LOCAL).set("$option", opt);
            check(FireBest.fire(null, env.dialog, env.scope, "DialogOptionSelected"), mode + " " + opt);
            check(env.paragraphs.size() == 1 && env.highlightCalls.isEmpty(), mode + " " + opt + " body");
            check(env.options.size() == 4, mode + " " + opt + " hub options");
            if ("gaATG_contactYaribayA4".equals(opt)) {
                check(env.effects.stream().anyMatch(e -> e.startsWith("adjustRep:")), mode + " A4 rep");
            }
            report.put(opt, new JSONObject().put("text", env.paragraphs.get(0)).put("options", env.options));
        }

        // 7. #8337 soeDuelPrepLeaveDatingSim
        {
            SceneEnv env = new SceneEnv(tokenEngine, bestM, allM, false, "neriene_rao", "Rao");
            env.scope.get(MemKeys.LOCAL).set("$option", "soe_duelPrepLeaveDatingSim");
            check(FireBest.fire(null, env.dialog, env.scope, "DialogOptionSelected"), mode + " soeDuelPrepLeaveDatingSim");
            check(env.paragraphs.size() == 1 && env.scope.get(MemKeys.PLAYER).getBoolean("$soe_wasNiceToNeriene"), mode + " soe flag");
            check(env.effects.stream().anyMatch(e -> e.startsWith("adjustRep:")), mode + " soe rep");
            check(env.options.size() == 1 && env.options.get(0).startsWith("soe_duelPrepLeaveEnd:"), mode + " soe option");
            report.put("soeDuelPrepLeaveDatingSim", new JSONObject().put("text", env.paragraphs.get(0)).put("options", env.options));
        }

        // 8. #9581 raoNerieneConvOut3 (dispatches to raoNerieneConvOutPitchCheck)
        {
            SceneEnv env = new SceneEnv(tokenEngine, bestM, allM, true, "orcus_rao", "Rao");
            env.scope.get(MemKeys.LOCAL).set("$option", "rao_nerieneConvOut4");
            env.scope.get(MemKeys.LOCAL).set("$noPitch", true);
            check(FireBest.fire(null, env.dialog, env.scope, "DialogOptionSelected"), mode + " raoNerieneConvOut3");
            check(env.paragraphs.size() == 2 && env.highlightCalls.isEmpty(), mode + " raoNerieneConvOut3 paragraphs=" + env.paragraphs.size());
            check(env.scope.get(MemKeys.LOCAL).getBoolean("$gotAnOpening"), mode + " $gotAnOpening");
            check(env.scope.get(MemKeys.PLAYER).getBoolean("$talkedToOrcusAboutNeriene"), mode + " $player.talkedToOrcusAboutNeriene");
            report.put("raoNerieneConvOut3", new JSONObject().put("paragraphs", env.paragraphs));
        }

        // 9. #9585 raoAskDiktatMerc2
        {
            SceneEnv env = new SceneEnv(tokenEngine, bestM, allM, true, "orcus_rao", "Rao");
            env.scope.get(MemKeys.LOCAL).set("$option", "rao_askDiktatMerc2");
            check(FireBest.fire(null, env.dialog, env.scope, "DialogOptionSelected"), mode + " raoAskDiktatMerc2");
            check(env.paragraphs.size() == 1 && env.scope.get(MemKeys.LOCAL).getBoolean("$askedAboutDiktatMerc"), mode + " $askedAboutDiktatMerc");
            check(env.options.size() == 1 && env.options.get(0).startsWith("rao_askDiktatMerc3:"), mode + " rao_askDiktatMerc3 option");
            report.put("raoAskDiktatMerc2", new JSONObject().put("text", env.paragraphs.get(0)).put("options", env.options));
        }

        // 10. #9713 kdSKConvoStart (deterministic kdSKHelloFirstTimeA via $player.fleetPoints >= 70)
        {
            SceneEnv env = new SceneEnv(tokenEngine, bestM, allM, true, "kanta", "Kanta");
            env.scope.get(MemKeys.PLAYER).set("$fleetPoints", 70);
            check(FireAll.fire(null, env.dialog, env.scope, "KDSKConvoStart"), mode + " kdSKConvoStart");
            check(env.paragraphs.size() >= 2, mode + " kdSKConvoStart + greeting paragraphs=" + env.paragraphs + " effects=" + env.effects);
            check(!env.paragraphs.get(0).endsWith("\n"), mode + " kdSKConvoStart runtime text has no trailing newline");
            check("10,000".equals(env.scope.get(MemKeys.LOCAL).getString("$kpBribeAmount")), mode + " $kpBribeAmount");
            check(env.effects.contains("setActivePerson:kd_sk"), mode + " BeginConversation POST:stationCommander");
            report.put("kdSKConvoStart", new JSONObject().put("paragraphs", env.paragraphs).put("options", env.options));
        }

        // 11. #9767 kdLandingDeniedTransponder (+ negative when transponderOff)
        {
            SceneEnv env = new SceneEnv(tokenEngine, bestM, allM, true, "pirate", "Pirate");
            env.scope.get(MemKeys.LOCAL).set("$option", "kd_landing1");
            env.scope.get(MemKeys.PLAYER).set("$numColonies", 0);
            env.scope.get(MemKeys.PLAYER).set("$transponderOn", true);
            RuleAPI picked = (RuleAPI) bestM.invoke(null, null, "DialogOptionSelected", env.dialog, env.scope);
            check(picked != null && "kdLandingDeniedTransponder".equals(picked.getId()), mode + " pick kdLandingDeniedTransponder");
            check(FireBest.fire(null, env.dialog, env.scope, "DialogOptionSelected"), mode + " fire kdLandingDeniedTransponder");
            check(env.paragraphs.size() == 1 && env.options.size() == 3, mode + " kdLandingDeniedTransponder options");
            check(env.options.get(0).startsWith("kd_landingDeniedMust:")
                    && env.options.get(1).startsWith("kd_landingDeniedStopMe:")
                    && env.options.get(2).startsWith("kd_landingDeniedOtherOptions:"),
                    mode + " kdLandingDeniedTransponder option ids");

            // Negative control: transponder off picks kdLandingDenied.
            SceneEnv negEnv = new SceneEnv(tokenEngine, bestM, allM, true, "pirate", "Pirate");
            negEnv.scope.get(MemKeys.LOCAL).set("$option", "kd_landing1");
            negEnv.scope.get(MemKeys.PLAYER).set("$numColonies", 0);
            negEnv.scope.get(MemKeys.PLAYER).set("$transponderOn", false);
            RuleAPI neg = (RuleAPI) bestM.invoke(null, null, "DialogOptionSelected", negEnv.dialog, negEnv.scope);
            check(neg != null && "kdLandingDenied".equals(neg.getId()), mode + " negative transponder off picks kdLandingDenied");
            report.put("kdLandingDeniedTransponder", new JSONObject().put("text", env.paragraphs.get(0)).put("options", env.options));
        }

        // 12. #9769 kdLandingDeniedStopMe
        {
            SceneEnv env = new SceneEnv(tokenEngine, bestM, allM, true, "pirate", "Pirate");
            env.options.add("kd_landingDeniedStopMe:Stop me");
            env.scope.get(MemKeys.LOCAL).set("$option", "kd_landingDeniedStopMe");
            check(FireBest.fire(null, env.dialog, env.scope, "DialogOptionSelected"), mode + " kdLandingDeniedStopMe");
            check(env.paragraphs.size() == 1 && env.effects.contains("removeOption:kd_landingDeniedStopMe"), mode + " removeOption stopMe");
            report.put("kdLandingDeniedStopMe", new JSONObject().put("text", env.paragraphs.get(0)));
        }

        // 13. #9786 kdKantaFirstIntro4stand
        {
            SceneEnv env = new SceneEnv(tokenEngine, bestM, allM, false, "kanta", "Kanta");
            env.scope.get(MemKeys.LOCAL).set("$option", "kd_kantaIntro4stand");
            check(FireBest.fire(null, env.dialog, env.scope, "DialogOptionSelected"), mode + " kdKantaFirstIntro4stand");
            check(env.paragraphs.size() == 1 && env.effects.stream().anyMatch(e -> e.startsWith("adjustRep:")), mode + " kanta rep");
            check(env.options.size() == 1 && env.options.get(0).startsWith("kd_kantaIntro5:"), mode + " kantaIntro5");
            report.put("kdKantaFirstIntro4stand", new JSONObject().put("text", env.paragraphs.get(0)).put("options", env.options));
        }

        // 14. #9869 RHannanMsgFollowupHub
        {
            SceneEnv env = new SceneEnv(tokenEngine, bestM, allM, true, "reynard_hannan", "Hannan");
            env.scope.get(MemKeys.LOCAL).set("$option", "RHannan_msgFollowup");
            check(FireBest.fire(null, env.dialog, env.scope, "DialogOptionSelected"), mode + " RHannanMsgFollowupHub");
            check(env.paragraphs.size() == 1 && env.scope.get(MemKeys.LOCAL).getBoolean("$followedUpOnAnyMessage"), mode + " $followedUpOnAnyMessage");
            check(env.options.stream().anyMatch(o -> o.startsWith("RHannan_msgDoYouEven:")), mode + " RHannan_msgDoYouEven published");
            report.put("RHannanMsgFollowupHub", new JSONObject().put("text", env.paragraphs.get(0)).put("options", env.options));
        }

        // 15. #10626 sdtuHyderOfficerSmuggling
        {
            SceneEnv env = new SceneEnv(tokenEngine, bestM, allM, false, "hyder", "Hyder");
            env.scope.get(MemKeys.LOCAL).set("$option", "sdtu_hyderOfficerSmuggling");
            check(FireBest.fire(null, env.dialog, env.scope, "DialogOptionSelected"), mode + " sdtuHyderOfficerSmuggling");
            check(env.paragraphs.size() == 1 && env.scope.get(MemKeys.GLOBAL).getBoolean("$sdtu_HyderSaidMacarioOpsTreason"), mode + " Hyder treason flag");
            check(env.options.size() == 3 && env.options.get(0).startsWith("sdtu_hyderTalk1DontApprove:"), mode + " hyderTalk1Responses options");
            report.put("sdtuHyderOfficerSmuggling", new JSONObject().put("text", env.paragraphs.get(0)).put("options", env.options));
        }

        // 16 & 17. #10631 sdtuHyderTalk1DServeHeg & #10632 sdtuHyderTalk1DontApprove
        {
            List<String> firstParas = new ArrayList<>();
            for (String opt : List.of("sdtu_hyderTalk1ServeHeg", "sdtu_hyderTalk1DontApprove")) {
                SceneEnv env = new SceneEnv(tokenEngine, bestM, allM, false, "hyder", "Hyder");
                env.scope.get(MemKeys.LOCAL).set("$option", opt);
                check(FireBest.fire(null, env.dialog, env.scope, "DialogOptionSelected"), mode + " " + opt);
                check(env.paragraphs.size() == 2, mode + " " + opt + " 2 paras");
                check(env.options.size() == 1 && env.options.get(0).startsWith("sdtu_hyderTalkRound2startLaw:"), mode + " " + opt + " round2 option");
                firstParas.add(env.paragraphs.get(0));
            }
            check(firstParas.get(0).contains("without a shred of honor"), mode + " unpublished ServeHeg changed");
            check(firstParas.get(0).equals(firstParas.get(1)) != mode.equals("candidate"), mode + " only DontApprove may change");
            report.put("sdtuHyderTalk1Pair", firstParas.get(0));
        }

        // 18. #10698 sdtuHyderTalk3Start2
        {
            SceneEnv env = new SceneEnv(tokenEngine, bestM, allM, false, "hyder", "Hyder");
            env.scope.get(MemKeys.LOCAL).set("$option", "sdtu_hyderTalk3start2");
            env.scope.get(MemKeys.LOCAL).set("$trust", 2);
            env.scope.get(MemKeys.LOCAL).set("$answersDone", 0);
            check(FireBest.fire(null, env.dialog, env.scope, "DialogOptionSelected"), mode + " sdtuHyderTalk3Start2");
            check(env.paragraphs.size() == 2 && env.highlightCalls.isEmpty(), mode + " sdtuHyderTalk3Start2 paras");
            check(env.options.stream().anyMatch(o -> o.startsWith("sdtu_hyderTalk3Boss:")), mode + " Talk3 options=" + env.options);
            report.put("sdtuHyderTalk3Start2", new JSONObject().put("paragraphs", env.paragraphs));
        }

        // 19. #10733 sdtuHyderTalkBossPromotionB (+ negative when $saidAndrada == true)
        {
            SceneEnv env = new SceneEnv(tokenEngine, bestM, allM, false, "hyder", "Hyder");
            env.scope.get(MemKeys.LOCAL).set("$option", "sdtu_hyderTalk3BossPromotion");
            env.scope.get(MemKeys.LOCAL).set("$trust", 2);
            check(FireBest.fire(null, env.dialog, env.scope, "DialogOptionSelected"), mode + " sdtuHyderTalkBossPromotionB");
            check(env.paragraphs.size() == 2 && env.scope.get(MemKeys.LOCAL).getBoolean("$saidPromotion"), mode + " $saidPromotion");
            check(env.options.stream().anyMatch(o -> o.startsWith("sdtu_hyderTalk3BossTalkAndrada:")), mode + " BossPromotionOpts");

            env.scope.get(MemKeys.LOCAL).set("$saidAndrada", true);
            RuleAPI neg = (RuleAPI) bestM.invoke(null, null, "DialogOptionSelected", env.dialog, env.scope);
            check(neg == null || !"sdtuHyderTalkBossPromotionB".equals(neg.getId()), mode + " negative saidAndrada");
            report.put("sdtuHyderTalkBossPromotionB", new JSONObject().put("paragraphs", env.paragraphs));
        }

        // 20. #10815 sdtuPostHyderUsefulnessCheckA (+ negative when $saidStuff == 2)
        {
            SceneEnv env = new SceneEnv(tokenEngine, bestM, allM, true, "macario", "Macario");
            env.scope.get(MemKeys.LOCAL).set("$saidStuff", 1);
            RuleAPI picked = (RuleAPI) bestM.invoke(null, null, "SDTUPostHyderUsefulnessCheck", env.dialog, env.scope);
            check(picked != null && "sdtuPostHyderUsefulnessCheckA".equals(picked.getId()), mode + " pick usefulnessA");
            check(FireBest.fire(null, env.dialog, env.scope, "SDTUPostHyderUsefulnessCheck"), mode + " fire usefulnessA");
            check(env.paragraphs.size() == 1 && env.effects.stream().anyMatch(e -> e.startsWith("adjustRep:")), mode + " usefulnessA rep");

            env.scope.get(MemKeys.LOCAL).set("$saidStuff", 2);
            RuleAPI neg = (RuleAPI) bestM.invoke(null, null, "SDTUPostHyderUsefulnessCheck", env.dialog, env.scope);
            check(neg != null && !"sdtuPostHyderUsefulnessCheckA".equals(neg.getId()), mode + " negative saidStuff=2");
            report.put("sdtuPostHyderUsefulnessCheckA", env.paragraphs.get(0));
        }

        // 21 & 22. #10821 sdtuPostHyderMission2a & #10822 sdtuPostHyderMission2b
        for (String opt : List.of("sdtu_postHyderMission2a", "sdtu_postHyderMission2b")) {
            SceneEnv env = new SceneEnv(tokenEngine, bestM, allM, true, "macario", "Macario");
            env.scope.get(MemKeys.LOCAL).set("$option", opt);
            env.scope.get(MemKeys.GLOBAL).set("$sdtu_ref", callable(env.effects, "sdtu"));
            env.scope.get(MemKeys.GLOBAL).set("$sdtu_reportToMacario1", true);
            check(FireBest.fire(null, env.dialog, env.scope, "DialogOptionSelected"), mode + " " + opt);
            check(env.paragraphs.size() == 2 && env.scope.get(MemKeys.GLOBAL).getBoolean("$sdtu_extractAgent"), mode + " " + opt + " extractAgent");
            check(!env.scope.get(MemKeys.GLOBAL).contains("$sdtu_reportToMacario1"), mode + " " + opt + " unset reportToMacario1");
            check(env.effects.equals(List.of("sdtu:updateStage")), mode + " " + opt + " effects");
            report.put(opt, new JSONObject().put("paragraphs", env.paragraphs));
        }

        // 23. #10823 sdtuPostHyderMission2c
        {
            SceneEnv env = new SceneEnv(tokenEngine, bestM, allM, true, "macario", "Macario");
            env.options.add("sdtu_postHyderMission2c:Ask");
            env.scope.get(MemKeys.LOCAL).set("$option", "sdtu_postHyderMission2c");
            check(FireBest.fire(null, env.dialog, env.scope, "DialogOptionSelected"), mode + " sdtuPostHyderMission2c");
            check(env.paragraphs.size() == 1 && env.effects.contains("removeOption:sdtu_postHyderMission2c"), mode + " removeOption 2c");
            report.put("sdtuPostHyderMission2c", env.paragraphs.get(0));
        }

        // 24. #10831 sdtuUmbraRaidStart (HELD)
        {
            SceneEnv env = new SceneEnv(tokenEngine, bestM, allM, true, "caden", "Caden");
            env.scope.get(MemKeys.LOCAL).set("$option", "sdtu_umbraRaidStart");
            env.scope.get(MemKeys.LOCAL).set("$sdtu_extractAgentRaidDifficulty", 1.0f);
            check(FireBest.fire(null, env.dialog, env.scope, "DialogOptionSelected"), mode + " sdtuUmbraRaidStart");
            check(env.paragraphs.size() == 1 && env.paragraphs.get(0).contains("ARC/ANTI-affiliated"), mode + " raidStart ANTI text");
            check(env.effects.contains("showImagePortion:illustrations:raid_prepare"), mode + " raid_prepare image");
            check(env.options.size() == 1 && env.options.get(0).startsWith("mktRaidNonMarket:"), mode + " raidStart option");
            report.put("sdtuUmbraRaidStart", new JSONObject().put("text", env.paragraphs.get(0)).put("options", env.options));
        }

        // 25. #10851 sdtuUmbraAskAgentQM2 (+ negative when !$player.helpedUmbraARC)
        {
            SceneEnv env = new SceneEnv(tokenEngine, bestM, allM, false, "imoinu_kato", "Kato");
            env.scope.get(MemKeys.LOCAL).set("$option", "sdtu_umbraAskAgent");
            env.scope.get(MemKeys.LOCAL).set("$id", "imoinu_kato");
            env.scope.get(MemKeys.ENTITY).set("$id", "imoinu_kato");
            env.scope.get(MemKeys.PLAYER).set("$helpedUmbraARC", true);
            RuleAPI picked = (RuleAPI) bestM.invoke(null, null, "DialogOptionSelected", env.dialog, env.scope);
            check(picked != null && "sdtuUmbraAskAgentQM2".equals(picked.getId()), mode + " pick sdtuUmbraAskAgentQM2");
            check(FireBest.fire(null, env.dialog, env.scope, "DialogOptionSelected"), mode + " fire sdtuUmbraAskAgentQM2");
            check(env.paragraphs.size() == 1 && env.options.size() == 3, mode + " sdtuUmbraAskAgentQM2 options");

            env.scope.get(MemKeys.PLAYER).set("$helpedUmbraARC", false);
            RuleAPI neg = (RuleAPI) bestM.invoke(null, null, "DialogOptionSelected", env.dialog, env.scope);
            check(neg == null || !"sdtuUmbraAskAgentQM2".equals(neg.getId()), mode + " negative helpedUmbraARC=false");
            report.put("sdtuUmbraAskAgentQM2", new JSONObject().put("text", env.paragraphs.get(0)).put("options", env.options));
        }

        // 26. #11385 kpAudience1StoleZal2
        {
            SceneEnv env = new SceneEnv(tokenEngine, bestM, allM, false, "kanta", "Kanta");
            env.scope.get(MemKeys.LOCAL).set("$option", "kp_stoleZal2");
            check(FireBest.fire(null, env.dialog, env.scope, "DialogOptionSelected"), mode + " kpAudience1StoleZal2");
            check(env.paragraphs.size() == 1 && env.scope.get(MemKeys.LOCAL).getBoolean("$didZalResponse"), mode + " $didZalResponse");
            check(env.scope.get(MemKeys.LOCAL).getBoolean("$assumeGift")
                    && env.scope.get(MemKeys.LOCAL).getBoolean("$presumedVisitPurpose")
                    && env.scope.get(MemKeys.GLOBAL).getInt("$kantaPettyRevenge") == 1,
                    mode + " kpAudience1StoleZal2 flags");
            check(env.options.size() == 1 && env.options.get(0).startsWith("kpAudienceStart:"), mode + " kpAudienceStart option");
            report.put("kpAudience1StoleZal2", new JSONObject().put("text", env.paragraphs.get(0)).put("options", env.options));
        }

        return report;
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 4, "stock.csv base.csv candidate.csv scratch-dir");
        Path stockCsv = Path.of(args[0]);
        Path baseCsv = Path.of(args[1]);
        Path candCsv = Path.of(args[2]);
        Path scratch = Path.of(args[3]);

        VerifyAddTextSmall.bootParser();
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
        CampaignEngine shell = (CampaignEngine) new SunUnsafeReflectionProvider().newInstance(CampaignEngine.class);
        RulesAPI tokenEngine = shell.getRules();
        tokenEngine.addTokenReplacementGenerator(new CoreRuleTokenReplacementGeneratorImpl());

        LoadResult stockLoad = loadRulesNative(stockCsv, scratch.resolve("load-stock"));
        LoadResult baseLoad = loadRulesNative(baseCsv, scratch.resolve("load-base"));
        LoadResult candLoad = loadRulesNative(candCsv, scratch.resolve("load-cand"));

        Set<String> expectedDiffs = new LinkedHashSet<>();
        for (String id : APPROVED_RULES) {
            expectedDiffs.add(id + ".text");
        }
        Set<String> actualDiffs = diffRules(baseLoad.byId, candLoad.byId);
        check(actualDiffs.equals(expectedDiffs), "Base->Cand native diff mismatch: " + actualDiffs);
        for (String id : HELD_RULES) {
            check(!actualDiffs.contains(id + ".text"), "Held rule must not change: " + id);
        }

        JSONObject out = new JSONObject();
        out.put("stock", exerciseAll("stock", stockCsv, scratch.resolve("run-stock"), tokenEngine));
        out.put("base", exerciseAll("base", baseCsv, scratch.resolve("run-base"), tokenEngine));
        out.put("candidate", exerciseAll("candidate", candCsv, scratch.resolve("run-cand"), tokenEngine));
        Files.writeString(scratch.resolve("probe-report.json"), out.toString(2) + "\n", StandardCharsets.UTF_8);

        System.out.printf("PASS VerifyCopyeditSpacingNative: rules=%d warnings=%d writes=%d held=%d%n",
                stockLoad.byId.size(), stockLoad.warnings.size(), APPROVED_RULES.size(), HELD_RULES.size());
    }
}
