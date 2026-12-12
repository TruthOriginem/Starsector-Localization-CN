import com.fs.starfarer.api.FactoryAPI;
import com.fs.starfarer.api.GameState;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.InteractionDialogImageVisual;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.SoundPlayerAPI;
import com.fs.starfarer.api.campaign.FactionAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.InteractionDialogPlugin;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.RuleBasedDialog;
import com.fs.starfarer.api.campaign.ReputationActionResponsePlugin.ReputationAdjustmentResult;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.VisualPanelAPI;
import com.fs.starfarer.api.campaign.CargoAPI;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.CharacterDataAPI;
import com.fs.starfarer.api.campaign.FleetDataAPI;
import com.fs.starfarer.api.campaign.econ.MarketAPI;
import com.fs.starfarer.api.campaign.rules.MemKeys;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.Option;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.characters.FullName;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.impl.campaign.CoreRuleTokenReplacementGeneratorImpl;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireAll;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.api.ui.LabelAPI;
import com.fs.starfarer.api.util.MutableValue;
import com.fs.starfarer.campaign.CampaignEngine;
import com.fs.starfarer.campaign.rules.Memory;
import com.fs.starfarer.campaign.rules.Rules;
import com.fs.util.C;
import java.awt.Color;
import java.lang.reflect.Field;
import java.lang.reflect.Proxy;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Isolated RC9 native verification for the 10 approved Imoinu cluster legacy
 * extensions and 1 held item (imoinuARCofferBack$options).
 */
public final class VerifyImoinuExtensionsNative {
    private static final String RULES_REL = "data/campaign/rules.csv";
    private static final int EXPECTED_RULE_COUNT = 10627;

    private static final String SALUTE_TEXT_EN =
            "\"A pathetic attempt to ingratiate yourself after your previous blunder. "
                    + "Your ruse wouldn't work on a child.\" Her eyes narrow.\n\n"
                    + "\"Tell me, are you another freelancer hired by my grandmother to come "
                    + "admonish me? Tell her she's wasted her credits.\"";
    private static final String SALUTE_TEXT_ZH =
            "\"在搞砸了之后，现在又想讨好我，真是可悲的尝试。你这套把戏连小孩子都骗不了。\" 她眯起了眼睛。\n\n"
                    + "\"告诉我，你也是我祖母雇来训诫我的自由佣兵吗？转告她，她的星币白花了。\"";

    private static final List<String> SALUTE_OPTS_EN = List.of(
            "imoinuKato_sayMother:\"I truly have no idea what you're talking about.\"",
            "imoinuKato_sayMotherB:\"Are you telling me I could have been paid for this?\"");
    private static final List<String> SALUTE_OPTS_ZH = List.of(
            "imoinuKato_sayMother:\"我真的不明白你在说什么。\"",
            "imoinuKato_sayMotherB:\"你是说我本可以为此拿到报酬？\"");

    private static final String NODS_EN = "She nods.";
    private static final String NODS_ZH = "她点了点头。";

    private static final String OFFER_BACK_EN =
            "imoinuUmbra_offerHelpDoneCheck:\"Maybe another time.\"";

    private static void check(boolean ok, String msg) {
        VerifyAddTextSmall.check(ok, msg);
    }

    private static Object defaultValue(Class<?> type) {
        if (type == boolean.class) return false;
        if (type == int.class) return 0;
        if (type == float.class) return 0f;
        if (type == double.class) return 0d;
        if (type == long.class) return 0L;
        if (type == List.class || type == Collection.class) return List.of();
        if (type == Set.class) return Set.of();
        if (type == Map.class) return Map.of();
        if (type == String.class) return "";
        return null;
    }

    private static Object getStaticField(Class<?> cls, String name) throws Exception {
        Field f = cls.getDeclaredField(name);
        f.setAccessible(true);
        return f.get(null);
    }

    private static List<String> formatRuleOptions(RuleAPI rule) {
        List<String> out = new ArrayList<>();
        for (Option o : rule.getOptions()) {
            out.add(o.id + ":" + o.text);
        }
        return out;
    }

    private static final class Scene {
        final MemoryAPI globalMem = new Memory();
        final MemoryAPI playerMem = new Memory();
        final MemoryAPI localMem = new Memory();
        final MemoryAPI marketMem = new Memory();
        final MemoryAPI entityMem = new Memory();
        final MemoryAPI factionMem = new Memory();
        final MemoryAPI personFactionMem = new Memory();
        final Map<String, MemoryAPI> memoryMap = new LinkedHashMap<>();
        final List<String> options = new ArrayList<>();
        final Map<String, Boolean> enabled = new LinkedHashMap<>();
        final Map<String, String> tooltips = new LinkedHashMap<>();
        final List<String> paragraphs = new ArrayList<>();
        final List<String> trace = new ArrayList<>();
        final InteractionDialogAPI dialog;
        int repDelta = 0;
        boolean ended = false;
        boolean defaultVisualShown = false;

        Scene(RulesAPI engineRules) {
            localMem.set("$id", "imoinu_kato", 0f);
            localMem.set("$postId", "supplyOfficer", 0f);
            localMem.set("$isPerson", true, 0f);
            marketMem.set("$id", "umbra", 0f);
            entityMem.set("$id", "umbra_station", 0f);
            factionMem.set("$id", "pirates", 0f);
            personFactionMem.set("$id", "pirates", 0f);
            playerMem.set("$playerName", "TestCaptain", 0f);

            memoryMap.put(MemKeys.GLOBAL, globalMem);
            memoryMap.put(MemKeys.PLAYER, playerMem);
            memoryMap.put(MemKeys.LOCAL, localMem);
            memoryMap.put("person", localMem);
            memoryMap.put(MemKeys.MARKET, marketMem);
            memoryMap.put(MemKeys.ENTITY, entityMem);
            memoryMap.put(MemKeys.FACTION, factionMem);
            memoryMap.put(MemKeys.PERSON_FACTION, personFactionMem);

            FactionAPI pirateFaction = VerifyAddTextSmall.proxy(FactionAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "pirates";
                case "getDisplayName", "getDisplayNameLong" -> "Pirates";
                case "getDisplayNameWithArticle", "getDisplayNameLongWithArticle" -> "the Pirates";
                case "getDisplayNameIsOrAre" -> "are";
                case "getEntityNamePrefix" -> "pirate";
                case "getPersonNamePrefixAOrAn" -> "a";
                case "getRelationship" -> 0f;
                case "getRelationshipLevel" -> com.fs.starfarer.api.campaign.RepLevel.NEUTRAL;
                case "getColor", "getBaseUIColor" -> Color.WHITE;
                case "getMemory" -> personFactionMem;
                default -> defaultValue(m.getReturnType());
            });
            FullName imoinuName = new FullName("Imoinu", "Kato", FullName.Gender.FEMALE);
            PersonAPI imoinu = VerifyAddTextSmall.proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "imoinu_kato";
                case "getPostId" -> "supplyOfficer";
                case "getName" -> imoinuName;
                case "getNameString" -> "Imoinu Kato";
                case "getRank", "getPost" -> "";
                case "getMemory", "getMemoryWithoutUpdate" -> localMem;
                case "getFaction" -> pirateFaction;
                case "isFemale" -> true;
                case "isMale" -> false;
                default -> defaultValue(m.getReturnType());
            });

            MarketAPI market = VerifyAddTextSmall.proxy(MarketAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "umbra";
                case "getName" -> "Umbra";
                case "getSize" -> 5;
                case "isHidden" -> false;
                case "getMemory", "getMemoryWithoutUpdate" -> marketMem;
                case "getFaction" -> pirateFaction;
                case "getPlanetEntity" -> null;
                default -> defaultValue(m.getReturnType());
            });
            InteractionDialogImageVisual defaultVisual =
                    new InteractionDialogImageVisual("illustrations", "pirate_station", 640, 400);
            SectorEntityToken target = VerifyAddTextSmall.proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "umbra_station";
                case "getName", "getFullName" -> "Umbra Station";
                case "getActivePerson" -> imoinu;
                case "getMarket" -> market;
                case "getFaction" -> pirateFaction;
                case "getContainingLocation" -> null;
                case "getCustomInteractionDialogImageVisual" -> defaultVisual;
                case "getMemory", "getMemoryWithoutUpdate" -> entityMem;
                default -> defaultValue(m.getReturnType());
            });

            RulesAPI trackedRules = VerifyAddTextSmall.proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getBestMatching" -> {
                    @SuppressWarnings("unchecked")
                    RuleAPI win = engineRules.getBestMatching(
                            (String) a[0], (String) a[1], (InteractionDialogAPI) a[2], (Map<String, MemoryAPI>) a[3]);
                    trace.add("BEST:" + a[1] + ":" + (win == null ? "null" : win.getId()));
                    yield win;
                }
                case "getAllMatching" -> {
                    @SuppressWarnings("unchecked")
                    List<RuleAPI> all = engineRules.getAllMatching(
                            (String) a[0], (String) a[1], (InteractionDialogAPI) a[2], (Map<String, MemoryAPI>) a[3]);
                    List<String> ids = new ArrayList<>();
                    for (RuleAPI r : all) ids.add(r.getId());
                    trace.add("ALL:" + a[1] + ":" + ids);
                    yield all;
                }
                case "performTokenReplacement" -> {
                    @SuppressWarnings("unchecked")
                    String out = engineRules.performTokenReplacement(
                            (String) a[0], (String) a[1], (SectorEntityToken) a[2], (Map<String, MemoryAPI>) a[3]);
                    yield out;
                }
                default -> throw new AssertionError("RulesAPI." + m.getName());
            });

            MutableValue credits = new MutableValue(10000f);
            CargoAPI cargo = VerifyAddTextSmall.proxy(CargoAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getCredits" -> credits;
                default -> defaultValue(m.getReturnType());
            });
            FleetDataAPI fleetData = VerifyAddTextSmall.proxy(FleetDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getMembersListCopy" -> List.of();
                default -> defaultValue(m.getReturnType());
            });
            CampaignFleetAPI fleet = VerifyAddTextSmall.proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getCargo" -> cargo;
                case "getFleetData" -> fleetData;
                case "getName" -> "Player Fleet";
                default -> defaultValue(m.getReturnType());
            });
            FullName playerName = new FullName("Test", "Captain", FullName.Gender.MALE);
            PersonAPI playerPerson = VerifyAddTextSmall.proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getName" -> playerName;
                case "isMale" -> true;
                case "getRank", "getPost" -> "";
                case "getFaction" -> null;
                case "getMemory", "getMemoryWithoutUpdate" -> playerMem;
                default -> defaultValue(m.getReturnType());
            });
            CharacterDataAPI charData = VerifyAddTextSmall.proxy(CharacterDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getName" -> "Test Captain";
                case "getPerson" -> playerPerson;
                case "getMemory", "getMemoryWithoutUpdate" -> playerMem;
                default -> null;
            });
            SectorAPI sector = VerifyAddTextSmall.proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getRules" -> trackedRules;
                case "getPlayerFleet" -> fleet;
                case "getCharacterData" -> charData;
                case "getPlayerPerson" -> playerPerson;
                case "getPlayerMemoryWithoutUpdate" -> playerMem;
                case "getMemoryWithoutUpdate" -> globalMem;
                case "getFaction" -> pirateFaction;
                case "isExtMode" -> false;
                case "adjustPlayerReputation" -> {
                    trace.add("REP:" + (a[0] == null ? "null" : a[0].getClass().getSimpleName()) + ":" + a[1]);
                    yield new ReputationAdjustmentResult(0f);
                }
                case "getPersistentData" -> new HashMap<String, Object>();
                default -> null;
            });
            Global.setSector(sector);

            LabelAPI dummyLabel = VerifyAddTextSmall.proxy(LabelAPI.class, (p, m, a) -> null);
            TextPanelAPI textPanel = VerifyAddTextSmall.proxy(TextPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "addParagraph", "addPara" -> {
                    paragraphs.add(String.valueOf(a[0]));
                    yield dummyLabel;
                }
                default -> null;
            });
            OptionPanelAPI optionPanel = VerifyAddTextSmall.proxy(OptionPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "clearOptions" -> {
                    options.clear();
                    enabled.clear();
                    tooltips.clear();
                    yield null;
                }
                case "addOption" -> {
                    String optId = String.valueOf(a[1]);
                    String optLabel = String.valueOf(a[0]);
                    for (String existing : options) {
                        check(!existing.startsWith(optId + ":"),
                                "Duplicate option id added in same menu: " + optId + " -> " + options);
                    }
                    options.add(optId + ":" + optLabel);
                    enabled.put(optId, true);
                    yield null;
                }
                case "setEnabled" -> {
                    enabled.put(String.valueOf(a[0]), (Boolean) a[1]);
                    yield null;
                }
                case "setTooltip" -> {
                    tooltips.put(String.valueOf(a[0]), String.valueOf(a[1]));
                    yield null;
                }
                default -> null;
            });
            VisualPanelAPI visualPanel = VerifyAddTextSmall.proxy(VisualPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "showImageVisual" -> {
                    defaultVisualShown = true;
                    trace.add("VISUAL:default");
                    yield null;
                }
                default -> null;
            });
            InteractionDialogPlugin plugin = (InteractionDialogPlugin) Proxy.newProxyInstance(
                    RuleBasedDialog.class.getClassLoader(),
                    new Class<?>[] {InteractionDialogPlugin.class, RuleBasedDialog.class},
                    (p, m, a) -> switch (m.getName()) {
                        case "notifyActivePersonChanged" -> {
                            ended = true;
                            trace.add("END_CONVERSATION");
                            yield null;
                        }
                        default -> null;
                    });

            dialog = VerifyAddTextSmall.proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getTextPanel" -> textPanel;
                case "getOptionPanel" -> optionPanel;
                case "getVisualPanel" -> visualPanel;
                case "getInteractionTarget" -> target;
                case "getPlugin" -> plugin;
                case "dismiss" -> {
                    ended = true;
                    trace.add("DISMISS");
                    yield null;
                }
                default -> null;
            });
        }

        void selectOption(String optId) {
            paragraphs.clear();
            localMem.set("$option", optId, 0f);
            check(FireBest.fire("probe", dialog, memoryMap, "DialogOptionSelected"),
                    "DialogOptionSelected returned false for $option=" + optId);
        }

        void fireAll(String trigger) {
            paragraphs.clear();
            FireAll.fire("probe", dialog, memoryMap, trigger);
        }
    }

    private static void verifyLoadedRules(
            Map<String, RuleAPI> byId,
            boolean isBaseOrCand,
            boolean isCand) {
        String contLabel = isCand ? "继续" : "Continue";
        String donorCont = isBaseOrCand ? "继续" : "Continue";
        String cutLabel = isCand ? "切断通讯链接" : "Cut the comm link";
        String donorCut = isBaseOrCand ? "切断通讯链接" : "Cut the comm link";

        RuleAPI saluteSrc = byId.get("ImoinuKantoUmbraSaluteLiar");
        RuleAPI saluteB = byId.get("ImoinuKantoUmbraSaluteLiarB");
        check(saluteSrc != null && saluteB != null, "Missing SaluteLiar rules");
        check(saluteSrc.getText().equals(List.of(isBaseOrCand ? SALUTE_TEXT_ZH : SALUTE_TEXT_EN)),
                "SaluteLiar text mismatch: " + saluteSrc.getText());
        check(saluteB.getText().equals(List.of(isCand ? SALUTE_TEXT_ZH : SALUTE_TEXT_EN)),
                "SaluteLiarB text mismatch: " + saluteB.getText());
        check(formatRuleOptions(saluteSrc).equals(isBaseOrCand ? SALUTE_OPTS_ZH : SALUTE_OPTS_EN),
                "SaluteLiar options mismatch");
        check(formatRuleOptions(saluteB).equals(isCand ? SALUTE_OPTS_ZH : SALUTE_OPTS_EN),
                "SaluteLiarB options mismatch");

        RuleAPI goBackB = byId.get("imoinuUmbraGoBackB");
        RuleAPI doneA = byId.get("imoinuUmbraOfferHelpDoneCheckA");
        RuleAPI doneC = byId.get("imoinuUmbraOfferHelpDoneCheckC");
        check(goBackB != null && doneA != null && doneC != null, "Missing Nods rules");
        check(goBackB.getText().equals(List.of(isBaseOrCand ? NODS_ZH : NODS_EN)),
                "imoinuUmbraGoBackB text mismatch");
        check(doneA.getText().equals(List.of(isCand ? NODS_ZH : NODS_EN)),
                "DoneCheckA text mismatch");
        check(doneC.getText().equals(List.of(isCand ? NODS_ZH : NODS_EN)),
                "DoneCheckC text mismatch");

        RuleAPI offerBack = byId.get("imoinuARCofferBack");
        check(offerBack != null && formatRuleOptions(offerBack).equals(List.of(OFFER_BACK_EN)),
                "Held imoinuARCofferBack must stay English: " + (offerBack == null ? null : formatRuleOptions(offerBack)));

        RuleAPI macarioA = byId.get("ImoinuUmbraMacarioHubSelA");
        RuleAPI doneB = byId.get("imoinuUmbraOfferHelpDoneCheckB");
        RuleAPI doneD = byId.get("imoinuUmbraOfferHelpDoneCheckD");
        RuleAPI check2 = byId.get("ImoinuUmbraOfferHelpDoneCheck2");
        RuleAPI check2d = byId.get("ImoinuUmbOfferHelpDoneCheck2during");
        check(macarioA != null && doneB != null && doneD != null && check2 != null && check2d != null,
                "Missing Continue rules");
        check(formatRuleOptions(macarioA).equals(List.of("imoinuUmbra_sayAndrada4b:" + donorCont)),
                "MacarioHubSelA options mismatch");
        check(formatRuleOptions(doneB).equals(List.of("imoinuUmbra_offerHelpDoneCheck2:" + contLabel)),
                "DoneCheckB options mismatch");
        check(formatRuleOptions(doneD).equals(List.of("imoinuUmbra_offerHelpDoneCheck2:" + contLabel)),
                "DoneCheckD options mismatch");
        check(formatRuleOptions(check2).equals(List.of("imoinuUmbra_offerHelpDone2:" + contLabel)),
                "DoneCheck2 options mismatch");
        check(formatRuleOptions(check2d).equals(List.of("imoinuUmbra_offerHelpDone2:" + contLabel)),
                "DoneCheck2during options mismatch");

        RuleAPI sdtu3b = byId.get("sdtuUmbraImoinu3b");
        RuleAPI all3a = byId.get("imoinuUmbraOfferHelpAllDone3a");
        RuleAPI all3b = byId.get("imoinuUmbraOfferHelpAllDone3b");
        check(sdtu3b != null && all3a != null && all3b != null, "Missing cutCommLink rules");
        check(formatRuleOptions(sdtu3b).equals(List.of("cutCommLink:" + donorCut)),
                "sdtuUmbraImoinu3b options mismatch");
        check(formatRuleOptions(all3a).equals(List.of("cutCommLink:" + cutLabel)),
                "AllDone3a options mismatch");
        check(formatRuleOptions(all3b).equals(List.of("cutCommLink:" + cutLabel)),
                "AllDone3b options mismatch");
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 4, "mode input output expected-rules-jar");
        String mode = args[0];
        check(List.of("stock", "base", "cand").contains(mode), "invalid mode: " + mode);
        Path expectedJar = Path.of(args[3]).toRealPath();
        Path actualJar = Path.of(Rules.class.getProtectionDomain().getCodeSource().getLocation().toURI()).toRealPath();
        check(actualJar.equals(expectedJar), "Rules jar mismatch: " + actualJar + " vs " + expectedJar);

        VerifyAddTextSmall.bootParser();
        Global.setFactory(VerifyAddTextSmall.proxy(FactoryAPI.class, (p, m, a) -> switch (m.getName()) {
            case "createMemory" -> new Memory();
            default -> null;
        }));
        Global.setSettings(VerifyAddTextSmall.proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "isDevMode", "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt", "getCodeFor" -> 1;
            case "getColor" -> Color.WHITE;
            case "getString" -> "";
            default -> null;
        }));
        try {
            Field spField = Global.class.getDeclaredField("soundPlayer");
            spField.setAccessible(true);
            spField.set(null, VerifyAddTextSmall.proxy(SoundPlayerAPI.class, (p, m, a) -> null));
        } catch (NoSuchFieldException ignored) {
        }

        C.Object().o00000(Path.of(args[1]).toRealPath().toString(), false, null);
        Rules.class
                .getMethod("o00000", String.class, Class.forName("com.fs.starfarer.loading.ResourceLoaderState"))
                .invoke(null, RULES_REL, null);

        @SuppressWarnings("unchecked")
        Map<String, LinkedHashSet<?>> byTrigger = (Map<String, LinkedHashSet<?>>)
                getStaticField(Rules.class, "ô00000");
        Map<String, RuleAPI> byId = new LinkedHashMap<>();
        for (var bucket : byTrigger.values()) {
            for (Object obj : bucket) {
                RuleAPI r = (RuleAPI) obj;
                check(byId.put(r.getId(), r) == null, "Duplicate rule id: " + r.getId());
            }
        }
        check(byId.size() == EXPECTED_RULE_COUNT, "Unexpected rule count: " + byId.size());

        CampaignEngine engineShell = (CampaignEngine) new com.thoughtworks.xstream.converters.reflection
                .SunUnsafeReflectionProvider().newInstance(CampaignEngine.class);
        RulesAPI engineRules = engineShell.getRules();
        engineRules.addTokenReplacementGenerator(new CoreRuleTokenReplacementGeneratorImpl());

        System.out.println("RUNTIME_BEGIN");
        boolean isBaseOrCand = !mode.equals("stock");
        boolean isCand = mode.equals("cand");
        verifyLoadedRules(byId, isBaseOrCand, isCand);

        List<String> traces = new ArrayList<>();
        Map<String, Object> displays = new TreeMap<>();

        // 1. Positive control: ImoinuKantoUmbraSaluteLiarB ($liedAboutSDTUagent=true) -> Mother1b -> Mother1
        Scene sSaluteB = new Scene(engineRules);
        sSaluteB.localMem.set("$liedAboutSDTUagent", true, 0f);
        sSaluteB.selectOption("imoinuKato_askWhatUmbra");
        check(sSaluteB.options.stream().anyMatch(o -> o.startsWith("imoinuKato_saySalute:")),
                "Expected saySalute option in AskWhat2liar menu: " + sSaluteB.options);
        sSaluteB.selectOption("imoinuKato_saySalute");
        check(sSaluteB.trace.contains("BEST:DialogOptionSelected:ImoinuKantoUmbraSaluteLiarB"),
                "Expected ImoinuKantoUmbraSaluteLiarB, got " + sSaluteB.trace);
        check(sSaluteB.localMem.getBoolean("$judged"), "Expected $judged=true");
        check(sSaluteB.paragraphs.equals(List.of(isCand ? SALUTE_TEXT_ZH : SALUTE_TEXT_EN)),
                "SaluteLiarB runtime paragraph mismatch: " + sSaluteB.paragraphs);
        check(sSaluteB.options.equals(isCand ? SALUTE_OPTS_ZH : SALUTE_OPTS_EN),
                "SaluteLiarB runtime options mismatch: " + sSaluteB.options);
        displays.put("SaluteLiarB_text", new ArrayList<>(sSaluteB.paragraphs));
        displays.put("SaluteLiarB_options", new ArrayList<>(sSaluteB.options));
        sSaluteB.selectOption("imoinuKato_sayMotherB");
        check(sSaluteB.trace.contains("BEST:DialogOptionSelected:ImoinuKantoUmbraMother1b")
                        && sSaluteB.trace.contains("BEST:DialogOptionSelected:ImoinuKantoUmbraMother1"),
                "Expected Mother1b -> Mother1 chain: " + sSaluteB.trace);
        traces.add("salute_liar_b:" + sSaluteB.trace);

        // 2. Negative control: Salute1 (!$liedAboutSDTUagent && !$player.sdtu_liedToImoinuAboutAgent)
        Scene sSalute1 = new Scene(engineRules);
        sSalute1.selectOption("imoinuKato_saySalute");
        check(sSalute1.trace.contains("BEST:DialogOptionSelected:ImoinuKatoUmbraSalute1"),
                "Expected Salute1 negative control, got " + sSalute1.trace);
        check(sSalute1.localMem.getBoolean("$expressedSupport"), "Expected $expressedSupport=true");
        traces.add("salute_1_neg:" + sSalute1.trace);

        // 3. Existing donor control: SaluteLiar ($player.sdtu_liedToImoinuAboutAgent=true)
        Scene sSaluteDonor = new Scene(engineRules);
        sSaluteDonor.playerMem.set("$sdtu_liedToImoinuAboutAgent", true, 0f);
        sSaluteDonor.selectOption("imoinuKato_saySalute");
        check(sSaluteDonor.trace.contains("BEST:DialogOptionSelected:ImoinuKantoUmbraSaluteLiar"),
                "Expected SaluteLiar donor, got " + sSaluteDonor.trace);
        displays.put("SaluteLiar_donor_text", new ArrayList<>(sSaluteDonor.paragraphs));
        displays.put("SaluteLiar_donor_options", new ArrayList<>(sSaluteDonor.options));
        traces.add("salute_liar_donor:" + sSaluteDonor.trace);

        // 4. Held imoinuARCofferBack + DoneCheckA (incomplete, non-standoff)
        Scene sDoneA = new Scene(engineRules);
        sDoneA.localMem.set("$expressedSupport", true, 0f);
        sDoneA.playerMem.set("$offeredHelpUmbraARC", true, 0f);
        sDoneA.fireAll("ImoinuKatoOfferCheck");
        check(sDoneA.options.contains(OFFER_BACK_EN),
                "Expected held English imoinuARCofferBack option, got " + sDoneA.options);
        displays.put("Held_offerBack_options", new ArrayList<>(sDoneA.options));
        sDoneA.selectOption("imoinuUmbra_offerHelpDoneCheck");
        check(sDoneA.trace.contains("BEST:DialogOptionSelected:imoinuUmbraOfferHelpDoneCheckA"),
                "Expected DoneCheckA, got " + sDoneA.trace);
        check(sDoneA.paragraphs.equals(List.of(isCand ? NODS_ZH : NODS_EN)),
                "DoneCheckA runtime text mismatch: " + sDoneA.paragraphs + " trace=" + sDoneA.trace);
        displays.put("DoneCheckA_text", new ArrayList<>(sDoneA.paragraphs));
        traces.add("done_check_a:" + sDoneA.trace);

        // 5. DoneCheckC (incomplete, standoff=true)
        Scene sDoneC = new Scene(engineRules);
        sDoneC.globalMem.set("$askoniaStandoff", true, 0f);
        sDoneC.selectOption("imoinuUmbra_offerHelpDoneCheck");
        check(sDoneC.trace.contains("BEST:DialogOptionSelected:imoinuUmbraOfferHelpDoneCheckC"),
                "Expected DoneCheckC, got " + sDoneC.trace);
        check(sDoneC.paragraphs.equals(List.of(isCand ? NODS_ZH : NODS_EN)),
                "DoneCheckC runtime text mismatch");
        displays.put("DoneCheckC_text", new ArrayList<>(sDoneC.paragraphs));
        traces.add("done_check_c:" + sDoneC.trace);

        // 6. Full completion chain non-standoff: DoneCheckB -> DoneCheck2 -> AllDone2 -> AllDone3a -> convEnd
        Scene sChainA = new Scene(engineRules);
        sChainA.localMem.set("$expressedSupport", true, 0f);
        sChainA.globalMem.set("$sdse_playerGaveWeaponsARC", true, 0f);
        sChainA.globalMem.set("$sdse_playerGaveFuelARC", true, 0f);
        sChainA.globalMem.set("$sdse_playerGaveSuppliesARC", true, 0f);
        sChainA.selectOption("imoinuUmbra_offerHelpDoneCheck");
        check(sChainA.trace.contains("BEST:DialogOptionSelected:imoinuUmbraOfferHelpDoneCheckB"),
                "Expected DoneCheckB, got " + sChainA.trace);
        check(sChainA.options.equals(List.of("imoinuUmbra_offerHelpDoneCheck2:" + (isCand ? "继续" : "Continue"))),
                "DoneCheckB runtime options mismatch: " + sChainA.options);
        displays.put("DoneCheckB_text_untouched", new ArrayList<>(sChainA.paragraphs));
        displays.put("DoneCheckB_options", new ArrayList<>(sChainA.options));

        sChainA.selectOption("imoinuUmbra_offerHelpDoneCheck2");
        check(sChainA.trace.contains("BEST:DialogOptionSelected:ImoinuUmbraOfferHelpDoneCheck2"),
                "Expected DoneCheck2, got " + sChainA.trace);
        check(sChainA.options.equals(List.of("imoinuUmbra_offerHelpDone2:" + (isCand ? "继续" : "Continue"))),
                "DoneCheck2 runtime options mismatch: " + sChainA.options);
        displays.put("DoneCheck2_text_untouched", new ArrayList<>(sChainA.paragraphs));
        displays.put("DoneCheck2_options", new ArrayList<>(sChainA.options));

        sChainA.selectOption("imoinuUmbra_offerHelpDone2");
        check(sChainA.trace.contains("BEST:DialogOptionSelected:imoinuUmbraOfferHelpAllDone2")
                        && sChainA.playerMem.getBoolean("$imoinuCalledComrade"),
                "Expected AllDone2 + $player.imoinuCalledComrade");

        sChainA.selectOption("imoinuUmbra_offerHelpDone3a");
        check(sChainA.trace.contains("BEST:DialogOptionSelected:imoinuUmbraOfferHelpAllDone3a"),
                "Expected AllDone3a, got " + sChainA.trace);
        check(sChainA.options.equals(List.of("cutCommLink:" + (isCand ? "切断通讯链接" : "Cut the comm link"))),
                "AllDone3a runtime options mismatch: " + sChainA.options);
        displays.put("AllDone3a_text_untouched", new ArrayList<>(sChainA.paragraphs));
        displays.put("AllDone3a_options", new ArrayList<>(sChainA.options));

        sChainA.selectOption("cutCommLink");
        check(sChainA.trace.contains("BEST:DialogOptionSelected:convEnd") && sChainA.ended,
                "Expected convEnd dismissal");
        // Negative control: imoinuCalledComrade suppresses offerHelp in PopulateOptions.
        sChainA.fireAll("PopulateOptions");
        check(sChainA.options.stream().noneMatch(o -> o.startsWith("imoinuUmbra_offerHelp:")),
                "offerHelp must not reappear after $player.imoinuCalledComrade");
        traces.add("chain_b_2_3a:" + sChainA.trace);

        // 7. Full completion chain standoff+hector: DoneCheckD -> DoneCheck2during -> AllDone2during -> AllDone3b -> convEnd
        Scene sChainB = new Scene(engineRules);
        sChainB.globalMem.set("$sdse_playerGaveWeaponsARC", true, 0f);
        sChainB.globalMem.set("$sdse_playerGaveFuelARC", true, 0f);
        sChainB.globalMem.set("$sdse_playerGaveSuppliesARC", true, 0f);
        sChainB.globalMem.set("$askoniaStandoff", true, 0f);
        sChainB.globalMem.set("$sdse_hectorDeclared", true, 0f);
        sChainB.selectOption("imoinuUmbra_offerHelpDoneCheck");
        check(sChainB.trace.contains("BEST:DialogOptionSelected:imoinuUmbraOfferHelpDoneCheckD"),
                "Expected DoneCheckD, got " + sChainB.trace);
        check(sChainB.options.equals(List.of("imoinuUmbra_offerHelpDoneCheck2:" + (isCand ? "继续" : "Continue"))),
                "DoneCheckD runtime options mismatch: " + sChainB.options);
        displays.put("DoneCheckD_text_untouched", new ArrayList<>(sChainB.paragraphs));
        displays.put("DoneCheckD_options", new ArrayList<>(sChainB.options));

        sChainB.selectOption("imoinuUmbra_offerHelpDoneCheck2");
        check(sChainB.trace.contains("BEST:DialogOptionSelected:ImoinuUmbOfferHelpDoneCheck2during"),
                "Expected DoneCheck2during, got " + sChainB.trace);
        check(sChainB.options.equals(List.of("imoinuUmbra_offerHelpDone2:" + (isCand ? "继续" : "Continue"))),
                "DoneCheck2during runtime options mismatch: " + sChainB.options);
        displays.put("DoneCheck2during_text_untouched", new ArrayList<>(sChainB.paragraphs));
        displays.put("DoneCheck2during_options", new ArrayList<>(sChainB.options));

        sChainB.selectOption("imoinuUmbra_offerHelpDone2");
        check(sChainB.trace.contains("BEST:DialogOptionSelected:imoinuUmbraOfferHelpAllDone2during"),
                "Expected AllDone2during, got " + sChainB.trace);

        sChainB.selectOption("imoinuUmbra_offerHelpDone3b");
        check(sChainB.trace.contains("BEST:DialogOptionSelected:imoinuUmbraOfferHelpAllDone3b"),
                "Expected AllDone3b, got " + sChainB.trace);
        check(sChainB.options.equals(List.of("cutCommLink:" + (isCand ? "切断通讯链接" : "Cut the comm link"))),
                "AllDone3b runtime options mismatch: " + sChainB.options);
        displays.put("AllDone3b_text_untouched", new ArrayList<>(sChainB.paragraphs));
        displays.put("AllDone3b_options", new ArrayList<>(sChainB.options));

        sChainB.selectOption("cutCommLink");
        check(sChainB.trace.contains("BEST:DialogOptionSelected:convEnd") && sChainB.ended,
                "Expected convEnd dismissal for 3b");
        traces.add("chain_d_2during_3b:" + sChainB.trace);

        // 8. Donor controls: imoinuUmbraGoBackB, ImoinuUmbraMacarioHubSelA, sdtuUmbraImoinu3b
        Scene sDonors = new Scene(engineRules);
        sDonors.playerMem.set("$offeredHelpUmbraARC", true, 0f);
        sDonors.selectOption("imoinuUmbra_goBack");
        check(sDonors.trace.contains("BEST:DialogOptionSelected:imoinuUmbraGoBackB"),
                "Expected imoinuUmbraGoBackB");
        displays.put("Donor_goBackB_text", new ArrayList<>(sDonors.paragraphs));

        sDonors.selectOption("imoinuUmbra_macarioHubSelA");
        check(sDonors.trace.contains("BEST:DialogOptionSelected:ImoinuUmbraMacarioHubSelA"),
                "Expected MacarioHubSelA");
        displays.put("Donor_MacarioHubSelA_options", new ArrayList<>(sDonors.options));

        sDonors.selectOption("sdtuUmbra_imoinu3b");
        check(sDonors.trace.contains("BEST:DialogOptionSelected:sdtuUmbraImoinu3b"),
                "Expected sdtuUmbraImoinu3b");
        displays.put("Donor_sdtuImoinu3b_options", new ArrayList<>(sDonors.options));
        traces.add("donors:" + sDonors.trace);

        Path outDir = Path.of(args[2]);
        Files.writeString(outDir.resolve("trace-" + mode + ".json"),
                new JSONArray(traces).toString(2) + "\n", StandardCharsets.UTF_8);
        Files.writeString(outDir.resolve("displays-" + mode + ".json"),
                new JSONObject(displays).toString(2) + "\n", StandardCharsets.UTF_8);
        System.out.printf("PASS VerifyImoinuExtensionsNative (%s): rules=%d traces=%d%n",
                mode, byId.size(), traces.size());
    }
}
