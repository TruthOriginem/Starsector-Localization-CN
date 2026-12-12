import com.fs.starfarer.api.GameState;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.SoundPlayerAPI;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.CharacterDataAPI;
import com.fs.starfarer.api.campaign.FactionAPI;
import com.fs.starfarer.api.campaign.FleetDataAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.InteractionDialogPlugin;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.RuleBasedDialog;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.VisualPanelAPI;
import com.fs.starfarer.api.campaign.rules.MemKeys;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RuleTokenReplacementGeneratorPlugin;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.characters.FullName;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.impl.campaign.CoreRuleTokenReplacementGeneratorImpl;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireAll;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.api.ui.LabelAPI;
import com.fs.starfarer.campaign.CampaignEngine;
import com.fs.starfarer.campaign.rules.Memory;
import com.thoughtworks.xstream.converters.reflection.SunUnsafeReflectionProvider;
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
 * Isolated RC9 native verification for rules.csv#andradaOfficeBook1sd$text
 * and its canonical source rules.csv#andradaOfficeBook1$text, including
 * real CampaignEngine$3 token replacement when $heOrShe precedes a Hanzi character.
 */
public final class VerifyAndradaOfficeBookNative {
    private static final String RULES_REL = "data/campaign/rules.csv";
    private static final String EN_TEXT = "\"Excellent,\" $heOrShe says with a decisive nod.";
    private static final String ZH_TEXT = "\"很好。\" $heOrShe坚定地点了点头。";
    private static final Color HIGHLIGHT_COLOR = new Color(0x112233);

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
        loader.set(null, new JavaSourceClassLoader(VerifyAndradaOfficeBookNative.class.getClassLoader()));

        Global.setSettings(proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCurrentState" -> GameState.CAMPAIGN;
            case "isDevMode" -> false;
            case "isInGame" -> false;
            case "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getBonusXP" -> 0f;
            case "getColor" -> "buttonShortcut".equals(a[0])
                    ? HIGHLIGHT_COLOR
                    : new Color(((String) a[0]).hashCode());
            case "getHighlightColor" -> HIGHLIGHT_COLOR;
            case "getNegativeHighlightColor" -> new Color(0x445566);
            case "getPositiveHighlightColor" -> new Color(0x223344);
            case "getString" -> "";
            case "getCodeFor" -> 1;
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

    private static final class TraceResult {
        final List<String> options = new ArrayList<>();
        final List<String> paragraphs = new ArrayList<>();
        final List<String> smallTexts = new ArrayList<>();
        final List<String> smallColors = new ArrayList<>();
        final List<String> tooltips = new ArrayList<>();
        final List<String> events = new ArrayList<>();
        int sdTrueBeliever;
        boolean askedServeAndrada;
    }

    private static FactionAPI makeDiktatFaction() {
        return proxy(FactionAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getId" -> "sindrian_diktat";
            case "getDisplayName" -> "Sindrian Diktat";
            case "getDisplayNameLong" -> "the Sindrian Diktat";
            case "getDisplayNameWithArticle" -> "the Sindrian Diktat";
            case "getDisplayNameLongWithArticle" -> "the Sindrian Diktat";
            case "getDisplayNameIsOrAre" -> "is";
            case "getEntityNamePrefix" -> "Diktat";
            case "getPersonNamePrefixAOrAn" -> "a";
            case "getRelationship" -> 0f;
            case "getBaseUIColor" -> Color.MAGENTA;
            case "getLogo" -> "graphics/factions/sindrian_diktat.png";
            default -> throw new AssertionError("FactionAPI." + m.getName());
        });
    }

    private static PersonAPI makePerson(String id, String first, String last, boolean male, FactionAPI faction, MemoryAPI entityMem) {
        FullName fullName = new FullName(first, last, male ? FullName.Gender.MALE : FullName.Gender.FEMALE);
        return proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getId" -> id;
            case "getName" -> fullName;
            case "isMale" -> male;
            case "getFaction" -> faction;
            case "getMemoryWithoutUpdate" -> entityMem;
            case "getMarket" -> null;
            case "getRank" -> "Space Lieutenant";
            case "getPost" -> "Junior Officer";
            default -> throw new AssertionError("PersonAPI." + m.getName());
        });
    }

    private static RulesAPI newEngineRules(boolean chineseTokens) {
        CampaignEngine shell = (CampaignEngine) new SunUnsafeReflectionProvider().newInstance(CampaignEngine.class);
        RulesAPI realRules = shell.getRules();
        realRules.addTokenReplacementGenerator(new CoreRuleTokenReplacementGeneratorImpl());
        if (chineseTokens) {
            realRules.addTokenReplacementGenerator((trigger, param, memoryMap) -> Map.of(
                    "$heOrShe", ((SectorEntityToken) param).getActivePerson().isMale() ? "他" : "她",
                    "$HeOrShe", ((SectorEntityToken) param).getActivePerson().isMale() ? "他" : "她",
                    "$hisOrHer", ((SectorEntityToken) param).getActivePerson().isMale() ? "他" : "她",
                    "$HisOrHer", ((SectorEntityToken) param).getActivePerson().isMale() ? "他" : "她"
            ));
        }
        return realRules;
    }

    private static TraceResult runFlow(
            boolean npcMale,
            String choiceId,
            boolean chineseTokens
    ) throws Exception {
        RulesAPI engineRules = newEngineRules(chineseTokens);
        TraceResult res = new TraceResult();

        MemoryAPI globalMem = new Memory();
        MemoryAPI playerMem = new Memory();
        MemoryAPI entityMem = new Memory();
        MemoryAPI marketMem = new Memory();
        MemoryAPI localMem = new Memory();
        entityMem.set("$id", "sec_officer");
        localMem.set("$id", "sec_officer");

        Map<String, MemoryAPI> memoryMap = new LinkedHashMap<>();
        memoryMap.put(MemKeys.GLOBAL, globalMem);
        memoryMap.put(MemKeys.PLAYER, playerMem);
        memoryMap.put(MemKeys.ENTITY, entityMem);
        memoryMap.put(MemKeys.MARKET, marketMem);
        memoryMap.put(MemKeys.LOCAL, localMem);

        FactionAPI diktatFaction = makeDiktatFaction();
        PersonAPI secOfficer = makePerson("sec_officer", "Spender", "Vane", npcMale, diktatFaction, entityMem);
        PersonAPI playerPerson = makePerson("player", "Alex", "Mercer", true, diktatFaction, playerMem);

        SectorEntityToken targetEntity = proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
            case "getId" -> "sindria_office";
            case "getName" -> "Sindria";
            case "getActivePerson" -> secOfficer;
            case "getFaction" -> diktatFaction;
            case "getMemoryWithoutUpdate", "getMemory" -> entityMem;
            case "getMarket", "getCustomEntityType", "getCustomEntitySpec" -> null;
            case "getLocation" -> new org.lwjgl.util.vector.Vector2f(0f, 0f);
            default -> throw new AssertionError("SectorEntityToken." + m.getName());
        });

        FleetDataAPI fleetData = proxy(FleetDataAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getMembersListCopy" -> List.of();
            default -> throw new AssertionError("FleetDataAPI." + m.getName());
        });

        CampaignFleetAPI playerFleet = proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getFleetData" -> fleetData;
            default -> throw new AssertionError("CampaignFleetAPI." + m.getName());
        });

        CharacterDataAPI charData = proxy(CharacterDataAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getName" -> "Alex Mercer";
            case "getPerson" -> playerPerson;
            case "getHonorific" -> null;
            case "getMemoryWithoutUpdate" -> playerMem;
            default -> throw new AssertionError("CharacterDataAPI." + m.getName());
        });

        RulesAPI trackedRules = proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getBestMatching" -> {
                @SuppressWarnings("unchecked")
                RuleAPI matched = engineRules.getBestMatching(
                        (String) a[0], (String) a[1], (InteractionDialogAPI) a[2], (Map<String, MemoryAPI>) a[3]);
                res.events.add("FIRE_BEST:" + a[1] + ":" + (matched == null ? "null" : matched.getId()));
                yield matched;
            }
            case "getAllMatching" -> {
                @SuppressWarnings("unchecked")
                List<RuleAPI> rows = engineRules.getAllMatching(
                        (String) a[0], (String) a[1], (InteractionDialogAPI) a[2], (Map<String, MemoryAPI>) a[3]);
                List<String> ids = new ArrayList<>();
                for (RuleAPI r : rows) ids.add(r.getId());
                res.events.add("FIRE_ALL:" + a[1] + ":" + ids);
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
            case "getPlayerFleet" -> playerFleet;
            case "getPlayerFaction" -> diktatFaction;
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
                    res.smallTexts.add(text);
                    res.smallColors.add(String.valueOf(a[1]));
                } else {
                    res.paragraphs.add(text);
                }
                yield dummyLabel;
            }
            case "setFontSmallInsignia", "setFontInsignia" -> null;
            default -> null;
        });

        OptionPanelAPI optionPanel = proxy(OptionPanelAPI.class, (p, m, a) -> switch (m.getName()) {
            case "clearOptions" -> {
                res.options.clear();
                yield null;
            }
            case "addOption" -> {
                res.options.add(a[1] + ":" + a[0]);
                yield null;
            }
            case "setTooltip" -> {
                res.tooltips.add(a[0] + "=" + a[1]);
                yield null;
            }
            case "setShortcut" -> null;
            default -> null;
        });

        VisualPanelAPI visualPanel = proxy(VisualPanelAPI.class, (p, m, a) -> null);
        InteractionDialogPlugin plugin = (InteractionDialogPlugin) Proxy.newProxyInstance(
                RuleBasedDialog.class.getClassLoader(),
                new Class<?>[]{InteractionDialogPlugin.class, RuleBasedDialog.class},
                (p, m, a) -> null);

        InteractionDialogAPI dialog = proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getTextPanel" -> textPanel;
            case "getOptionPanel" -> optionPanel;
            case "getVisualPanel" -> visualPanel;
            case "getInteractionTarget" -> targetEntity;
            case "getPlugin" -> plugin;
            default -> throw new AssertionError("InteractionDialogAPI." + m.getName());
        });

        // Step 1: enter book presentation via andradaOffice_book
        localMem.set("$option", "andradaOffice_book");
        check(FireBest.fire(null, dialog, memoryMap, "DialogOptionSelected"),
                "andradaOffice_book failed");
        check(res.options.size() == 3
                && res.options.get(0).startsWith("andradaOffice_book2:")
                && res.options.get(1).startsWith("andradaOffice_book1:")
                && res.options.get(2).startsWith("andradaOffice_book1sd:"),
                "andradaOfficeBook options mismatch: " + res.options);
        check(res.tooltips.size() == 2
                && res.tooltips.get(0).startsWith("andradaOffice_book1=Let the man hear")
                && res.tooltips.get(1).startsWith("andradaOffice_book1sd=And you mean to;"),
                "andradaOfficeBook tooltips mismatch: " + res.tooltips);

        // Step 2: select either andradaOffice_book1 or andradaOffice_book1sd
        res.paragraphs.clear();
        res.smallTexts.clear();
        res.smallColors.clear();
        localMem.set("$option", choiceId);
        check(FireBest.fire(null, dialog, memoryMap, "DialogOptionSelected"),
                choiceId + " failed");

        res.sdTrueBeliever = playerMem.getInt("$sd_trueBeliever");
        res.askedServeAndrada = localMem.getBoolean("$askedServeAndrada");
        return res;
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

        check(stockRes.byId.get("andradaOfficeBook1").getText().equals(List.of(EN_TEXT)),
                "stock andradaOfficeBook1 text mismatch");
        check(baseRes.byId.get("andradaOfficeBook1").getText().equals(List.of(ZH_TEXT)),
                "base andradaOfficeBook1 text mismatch");
        check(candRes.byId.get("andradaOfficeBook1").getText().equals(List.of(ZH_TEXT)),
                "cand andradaOfficeBook1 text mismatch");

        check(stockRes.byId.get("andradaOfficeBook1sd").getText().equals(List.of(EN_TEXT)),
                "stock andradaOfficeBook1sd text mismatch");
        check(baseRes.byId.get("andradaOfficeBook1sd").getText().equals(List.of(EN_TEXT)),
                "base andradaOfficeBook1sd text mismatch");
        check(candRes.byId.get("andradaOfficeBook1sd").getText().equals(List.of(ZH_TEXT)),
                "cand andradaOfficeBook1sd text mismatch");

        // Positive runtime controls: stock/base/cand across both male and female NPCs
        // Note: loadRulesNative sets global Rules state, so run each CSV's flows after loading it.
        loadRulesNative(stockCsv, scratch.resolve("run-stock"));
        for (boolean npcMale : List.of(true, false)) {
            String enPronoun = npcMale ? "he" : "she";
            TraceResult stockSd = runFlow(npcMale, "andradaOffice_book1sd", false);
            check(stockSd.paragraphs.equals(List.of("\"Excellent,\" " + enPronoun + " says with a decisive nod.")),
                    "stock sd paragraph mismatch: " + stockSd.paragraphs);
        }

        loadRulesNative(baseCsv, scratch.resolve("run-base"));
        for (boolean npcMale : List.of(true, false)) {
            String enPronoun = npcMale ? "he" : "she";
            TraceResult baseSd = runFlow(npcMale, "andradaOffice_book1sd", false);
            check(baseSd.paragraphs.equals(List.of("\"Excellent,\" " + enPronoun + " says with a decisive nod.")),
                    "base sd paragraph mismatch: " + baseSd.paragraphs);
        }

        loadRulesNative(candCsv, scratch.resolve("run-cand"));
        for (boolean npcMale : List.of(true, false)) {
            String enPronoun = npcMale ? "he" : "she";
            String zhPronoun = npcMale ? "他" : "她";

            TraceResult candSdEnTok = runFlow(npcMale, "andradaOffice_book1sd", false);
            check(candSdEnTok.paragraphs.equals(List.of("\"很好。\" " + enPronoun + "坚定地点了点头。")),
                    "cand sd (CoreRuleToken) paragraph mismatch: " + candSdEnTok.paragraphs);
            check(!candSdEnTok.paragraphs.get(0).contains("$"),
                    "Unreplaced $ token remained: " + candSdEnTok.paragraphs);

            TraceResult candSdZhTok = runFlow(npcMale, "andradaOffice_book1sd", true);
            check(candSdZhTok.paragraphs.equals(List.of("\"很好。\" " + zhPronoun + "坚定地点了点头。")),
                    "cand sd (localized token) paragraph mismatch: " + candSdZhTok.paragraphs);
            check(candSdZhTok.sdTrueBeliever == 1
                    && candSdZhTok.askedServeAndrada
                    && candSdZhTok.smallTexts.equals(List.of("Pledged to study the wisdom of Philip Andrada"))
                    && candSdZhTok.smallColors.equals(List.of(HIGHLIGHT_COLOR.toString())),
                    "cand sd side-effects mismatch: bel=" + candSdZhTok.sdTrueBeliever
                            + " small=" + candSdZhTok.smallTexts);
            check(candSdZhTok.events.contains("FIRE_BEST:DialogOptionSelected:andradaOfficeBook1sd")
                    && candSdZhTok.events.contains("FIRE_ALL:AndradaOfficeReplies:[defaultAndradaOfficeReplies1, defaultAndradaOfficeReplies2, defaultAndradaOfficeReplies3, defaultAndradaOfficeReplies5]"),
                    "cand sd dispatch events mismatch: " + candSdZhTok.events);
            check(candSdZhTok.options.size() == 4
                    && candSdZhTok.options.stream().noneMatch(o -> o.startsWith("andradaOffice_serve2:")),
                    "cand sd post-replies options mismatch: " + candSdZhTok.options);

            // Lie branch (andradaOfficeBook1): identical dialogue line, NO sd_trueBeliever++, NO AddTextSmall
            TraceResult candLieZhTok = runFlow(npcMale, "andradaOffice_book1", true);
            check(candLieZhTok.paragraphs.equals(List.of("\"很好。\" " + zhPronoun + "坚定地点了点头。"))
                    && candLieZhTok.sdTrueBeliever == 0
                    && candLieZhTok.smallTexts.isEmpty()
                    && candLieZhTok.events.contains("FIRE_BEST:DialogOptionSelected:andradaOfficeBook1")
                    && candLieZhTok.options.equals(candSdZhTok.options),
                    "cand lie branch mismatch");
        }

        // Negative control 1: real CampaignEngine$3 token replacement must NOT corrupt when $he is in memory
        // and must NOT replace an unknown $ token before Hanzi.
        RulesAPI realRules = newEngineRules(true);
        MemoryAPI local = new Memory();
        local.set("$he", "CORRUPT");
        Map<String, MemoryAPI> mems = new LinkedHashMap<>();
        mems.put(MemKeys.LOCAL, local);
        FactionAPI diktat = makeDiktatFaction();
        PersonAPI officer = makePerson("sec_officer", "Spender", "Vane", true, diktat, new Memory());
        SectorEntityToken entity = proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
            case "getName" -> "Sindria";
            case "getActivePerson" -> officer;
            case "getFaction" -> diktat;
            case "getMarket", "getCustomEntityType", "getCustomEntitySpec" -> null;
            case "getLocation" -> new org.lwjgl.util.vector.Vector2f(0f, 0f);
            default -> null;
        });
        String negTok = realRules.performTokenReplacement("andradaOfficeBook1sd", "\"很好。\" $unknownVar坚定。", entity, mems);
        check(negTok.equals("\"很好。\" $unknownVar坚定。"), "Unexpected unknown token replacement: " + negTok);
        String exactTok = realRules.performTokenReplacement("andradaOfficeBook1sd", ZH_TEXT, entity, mems);
        check(exactTok.equals("\"很好。\" 他坚定地点了点头。"), "Exact ZH_TEXT token replacement failed: " + exactTok);

        // Negative control 2: unmatched option does not fire andradaOfficeBook1sd or mutate memory
        MemoryAPI negLocal = new Memory();
        MemoryAPI negPlayer = new Memory();
        negLocal.set("$option", "andradaOffice_bogus");
        Map<String, MemoryAPI> negMap = new LinkedHashMap<>();
        negMap.put(MemKeys.LOCAL, negLocal);
        negMap.put(MemKeys.PLAYER, negPlayer);
        negMap.put(MemKeys.ENTITY, new Memory());
        negMap.put(MemKeys.GLOBAL, new Memory());
        negMap.put(MemKeys.MARKET, new Memory());
        TextPanelAPI negTextPanel = proxy(TextPanelAPI.class, (p, m, a) -> null);
        InteractionDialogAPI negDialog = proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getTextPanel" -> negTextPanel;
            case "getInteractionTarget" -> entity;
            default -> null;
        });
        check(!FireBest.fire(null, negDialog, negMap, "DialogOptionSelected"),
                "Bogus option unexpectedly matched");
        check(negPlayer.getInt("$sd_trueBeliever") == 0, "Bogus option mutated $sd_trueBeliever");

        // Negative control 3: parser rejects $-prefixed option ID on andradaOfficeBook1sd
        Path badCsv = scratch.resolve("bad-rules.csv");
        String badRowPrefix = "andradaOfficeBook1sd,DialogOptionSelected,$option == andradaOffice_book1sd,";
        String rawIso = Files.readString(candCsv, StandardCharsets.ISO_8859_1);
        int rowStart = rawIso.indexOf(badRowPrefix);
        check(rowStart >= 0 && rowStart == rawIso.lastIndexOf(badRowPrefix),
                "Expected exactly one andradaOfficeBook1sd row to mutate");
        int rowEnd = rawIso.indexOf("\nandradaOfficeBook2,", rowStart);
        check(rowEnd > rowStart, "Could not locate andradaOfficeBook1sd row end");
        int tail = rawIso.lastIndexOf(",,", rowEnd);
        check(tail > rowStart && (rawIso.substring(tail, rowEnd).equals(",,")
                || rawIso.substring(tail, rowEnd).equals(",,\r")),
                "Unexpected andradaOfficeBook1sd trailing columns");
        Files.writeString(badCsv,
                rawIso.substring(0, tail) + ",$badOption:invalid," + rawIso.substring(tail + 2),
                StandardCharsets.ISO_8859_1);
        try {
            loadRulesNative(badCsv, scratch.resolve("load-bad"));
            throw new AssertionError("Parser accepted $-prefixed andradaOfficeBook1sd option id");
        } catch (java.lang.reflect.InvocationTargetException ex) {
            Throwable cause = ex.getCause();
            while (cause.getCause() != null) cause = cause.getCause();
            check(String.valueOf(cause.getMessage()).contains("Option id starts with $ for rule [andradaOfficeBook1sd]"),
                    "Unexpected parser rejection: " + cause);
            System.out.println("Parser negative control: " + cause.getMessage());
        }

        System.out.println("PASS VerifyAndradaOfficeBookNative: rules=10627, warnings="
                + stockRes.warnings.size()
                + ", Book1sd(male/female,en/zh)+Book1(lie)+negControls=OK");
    }
}
