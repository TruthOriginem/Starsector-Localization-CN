import com.fs.starfarer.api.EveryFrameScript;
import com.fs.starfarer.api.GameState;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.CargoAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.LocationAPI;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.StoryPointActionDelegate;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.VisualPanelAPI;
import com.fs.starfarer.api.campaign.econ.MarketAPI;
import com.fs.starfarer.api.campaign.listeners.ListenerManagerAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.characters.MutableCharacterStatsAPI;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.graphics.SpriteAPI;
import com.fs.starfarer.api.impl.campaign.graid.GroundRaidObjectivePlugin;
import com.fs.starfarer.api.impl.campaign.rulecmd.CallEvent;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireAll;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.api.impl.campaign.rulecmd.SetStoryOption;
import com.fs.starfarer.api.impl.campaign.rulecmd.salvage.AddRaidObjective;
import com.fs.starfarer.api.impl.campaign.rulecmd.salvage.MarketCMD;
import com.fs.starfarer.api.ui.LabelAPI;
import com.fs.starfarer.api.util.Misc;
import com.fs.starfarer.api.util.Misc.Token;
import com.fs.starfarer.api.util.MutableValue;
import java.awt.Color;
import java.io.ByteArrayOutputStream;
import java.io.PrintStream;
import java.lang.reflect.Field;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.*;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Isolated RC9 native verification for AddRaidObjective and mixed AddRaidObjective+SetStoryOption:
 * - Full 10,627-rule CSV load parity & zero new warnings across stock, base, and candidate
 * - Condition & script AST signature parity (including extrOpenMarket2 no-space literal+var token)
 * - Real RC9 AddRaidObjective (CustomRaidObjectiveAdder + CustomRaidObjective), SetStoryOption,
 *   and FireBest/FireAll positive & negative dispatch controls comparing stock vs candidate
 */
public final class VerifyRaidObjectiveScriptsNative {
    private static final String RULES_REL = "data/campaign/rules.csv";
    private static final String ADD_RAID_CMD =
            "com.fs.starfarer.api.impl.campaign.rulecmd.salvage.AddRaidObjective";
    private static final String SET_STORY_CMD =
            "com.fs.starfarer.api.impl.campaign.rulecmd.SetStoryOption";
    private static final Pattern VARIABLE =
            Pattern.compile("\\$[A-Za-z_][A-Za-z_0-9]*(?:\\.[A-Za-z_][A-Za-z_0-9]*)*");

    private record ManifestRow(
            String status,
            String holdKind,
            int index,
            String rid,
            String subcat,
            String trigger,
            String icon,
            String danger,
            String xp,
            String raidTrigger,
            String showInCustomOnly,
            String sourceLabel,
            String targetLabel,
            List<String> raidVars,
            String optionId,
            String numPoints,
            String bonusXpId,
            String soundId,
            String sourceLogText,
            String targetLogText,
            List<String> storyVars) {}

    private record LoadResult(Map<String, RuleAPI> byId, List<String> warnings) {}

    private record CapturedStory(
            String optionId,
            int numPoints,
            String bonusXpId,
            String soundId,
            String paramsLogText,
            String delegateLogText) {}

    private static Path registeredRoot = null;

    private static void check(boolean ok, String msg) {
        VerifyAddTextSmall.check(ok, msg);
    }

    private static <T> T proxy(Class<T> type, java.lang.reflect.InvocationHandler h) {
        return VerifyAddTextSmall.proxy(type, h);
    }

    private static Object getStaticField(Class<?> cls, String name) throws Exception {
        Field f = cls.getDeclaredField(name);
        f.setAccessible(true);
        return f.get(null);
    }

    private static void initSettings() {
        SpriteAPI mockSprite = proxy(SpriteAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getWidth", "getHeight" -> 128f;
            default -> null;
        });
        Global.setSettings(proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCurrentState" -> GameState.CAMPAIGN;
            case "isDevMode", "isInGame", "getBoolean", "fileExistsInCommon" -> false;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getCodeFor" -> 30;
            case "getBonusXP" -> 0f;
            case "getSpriteName" -> a[0] + ":" + a[1];
            case "getSprite" -> mockSprite;
            case "getColor" -> new Color(((String) a[0]).hashCode());
            case "getHighlightColor", "getNegativeHighlightColor", "getPositiveHighlightColor" -> Color.WHITE;
            case "getString" -> "";
            default -> null;
        }));
    }

    @SuppressWarnings("unchecked")
    private static LoadResult loadRulesNative(Path csvPath, Path scratchRoot) throws Exception {
        if (registeredRoot == null) {
            registeredRoot = scratchRoot.resolve("shared-isolated-data");
            Files.createDirectories(registeredRoot.resolve(RULES_REL).getParent());
            var pathsCls = Class.forName("com.fs.util.C");
            Object pathResolver = pathsCls.getMethod("Object").invoke(null);
            pathsCls.getMethod("Õ00000", String.class).invoke(pathResolver, registeredRoot.toString());
        }
        Files.copy(csvPath, registeredRoot.resolve(RULES_REL), StandardCopyOption.REPLACE_EXISTING);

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

        Map<String, LinkedHashSet<?>> byTrigger = (Map<String, LinkedHashSet<?>>) getStaticField(rulesCls, "ô00000");
        Map<String, RuleAPI> byId = new LinkedHashMap<>();
        for (var bucket : byTrigger.values()) {
            for (Object obj : bucket) {
                RuleAPI r = (RuleAPI) obj;
                check(byId.put(r.getId(), r) == null, "Duplicate rule id: " + r.getId());
            }
        }
        return new LoadResult(byId, warnings);
    }

    @SuppressWarnings("unchecked")
    private static List<String> exprSignatures(Collection<?> exprs, boolean maskDisplay) throws Exception {
        var exprCls = Class.forName("com.fs.starfarer.campaign.rules.A");
        Method cmdM = exprCls.getMethod("getCommandClass");
        Method strM = exprCls.getMethod("getString");
        Method paramsM = exprCls.getMethod("getCommandParams");
        List<String> out = new ArrayList<>();
        for (Object e : exprs) {
            String cmd = (String) cmdM.invoke(e);
            if (cmd == null) {
                out.add("RAW:" + strM.invoke(e));
            } else {
                List<Token> toks = (List<Token>) paramsM.invoke(e);
                StringBuilder sb = new StringBuilder(cmd);
                for (int i = 0; i < toks.size(); i++) {
                    Token t = toks.get(i);
                    boolean masked = maskDisplay
                            && ((ADD_RAID_CMD.equals(cmd) && i == 1)
                                    || (SET_STORY_CMD.equals(cmd) && i == toks.size() - 1));
                    sb.append('|').append(t.type).append(':').append(masked ? "<DISPLAY>" : t.string);
                }
                out.add(sb.toString());
            }
        }
        return out;
    }

    @SuppressWarnings("unchecked")
    private static void verifyAstAndScriptParity(
            List<ManifestRow> rows,
            Map<String, RuleAPI> stockById,
            Map<String, RuleAPI> baseById,
            Map<String, RuleAPI> candById)
            throws Exception {
        var rowCls = Class.forName("com.fs.starfarer.campaign.rules.Object");
        Method condM = rowCls.getMethod("getConditions");
        Method scriptM = rowCls.getMethod("getScript");
        var exprCls = Class.forName("com.fs.starfarer.campaign.rules.A");
        Method cmdM = exprCls.getMethod("getCommandClass");
        Method paramsM = exprCls.getMethod("getCommandParams");

        int approved = 0;
        int held = 0;
        for (ManifestRow row : rows) {
            RuleAPI sRule = stockById.get(row.rid);
            RuleAPI bRule = baseById.get(row.rid);
            RuleAPI cRule = candById.get(row.rid);
            check(sRule != null && bRule != null && cRule != null, "Missing rule: " + row.rid);
            check(row.trigger.equals(sRule.getTrigger()) && row.trigger.equals(cRule.getTrigger()),
                    row.rid + ": trigger mismatch");

            check(exprSignatures((Collection<?>) condM.invoke(sRule), false)
                            .equals(exprSignatures((Collection<?>) condM.invoke(cRule), false)),
                    row.rid + ": conditions AST drift");

            List<String> sMasked = exprSignatures((Collection<?>) scriptM.invoke(sRule), true);
            List<String> cMasked = exprSignatures((Collection<?>) scriptM.invoke(cRule), true);
            check(sMasked.equals(cMasked), row.rid + ": script AST drift: " + sMasked + " vs " + cMasked);

            List<String> sRaw = exprSignatures((Collection<?>) scriptM.invoke(sRule), false);
            List<String> bRaw = exprSignatures((Collection<?>) scriptM.invoke(bRule), false);
            List<String> cRaw = exprSignatures((Collection<?>) scriptM.invoke(cRule), false);
            check(sRaw.equals(bRaw), row.rid + ": base script must equal stock English");

            // Check exact parsed AddRaidObjective & SetStoryOption tokens in candidate
            String capturedRaidLabel = null;
            String capturedStoryLog = null;
            for (Object e : (Collection<?>) scriptM.invoke(cRule)) {
                String cmd = (String) cmdM.invoke(e);
                List<Token> toks = (List<Token>) paramsM.invoke(e);
                if (ADD_RAID_CMD.equals(cmd)) {
                    check(toks.size() == 5 || toks.size() == 6, row.rid + ": unexpected AddRaidObjective argc=" + toks.size());
                    capturedRaidLabel = toks.get(1).string;
                    check(toks.get(0).string.equals(row.icon)
                                    && toks.get(2).string.equals(row.danger)
                                    && toks.get(3).string.equals(row.xp)
                                    && toks.get(4).string.equals(row.raidTrigger),
                            row.rid + ": AddRaidObjective non-display AST token mismatch");
                    if ("extrOpenMarket2".equals(row.rid)) {
                        check(toks.get(2).type == Misc.TokenType.VARIABLE
                                        && "$extr_danger".equals(toks.get(2).string),
                                "extrOpenMarket2: expected $extr_danger parsed as VARIABLE token");
                    }
                } else if (SET_STORY_CMD.equals(cmd)) {
                    capturedStoryLog = toks.get(toks.size() - 1).string;
                }
            }
            check(capturedRaidLabel != null, row.rid + ": AddRaidObjective AST node missing");
            if ("approved".equals(row.status)) {
                check(row.targetLabel.equals(capturedRaidLabel), row.rid + ": candidate raid label mismatch");
                if (!row.optionId.isEmpty()) {
                    check(row.targetLogText.equals(capturedStoryLog), row.rid + ": candidate SetStoryOption log mismatch");
                }
                approved++;
            } else {
                check(cRaw.equals(sRaw), row.rid + ": held rule script AST mutated in candidate");
                check(row.sourceLabel.equals(capturedRaidLabel), row.rid + ": held rule label must stay stock English");
                held++;
            }
        }
        check(approved == 14 && held == 5, "Expected 14 approved + 5 held, got " + approved + "+" + held);
        System.out.println("  PASS native AST & script parity (incl. extrOpenMarket2): approved=14, held=5");
    }

    private static MemoryAPI memory(Map<String, Object> initial) {
        var delegate = new com.fs.starfarer.campaign.rules.Memory();
        initial.forEach((k, v) -> delegate.set(k, v, 0f));
        return proxy(MemoryAPI.class, (p, m, a) -> {
            try {
                return m.invoke(delegate, a);
            } catch (InvocationTargetException e) {
                throw e.getCause();
            }
        });
    }

    private record DispatchResult(
            List<String> events,
            List<AddRaidObjective.CustomRaidObjectiveAdder> adders,
            List<CapturedStory> stories,
            Map<String, MemoryAPI> scopes) {}

    @SuppressWarnings("unchecked")
    private static DispatchResult executeDispatch(
            Class<?> rulesCls,
            String kind,
            String trigger,
            Map<String, Object> localInit,
            Map<String, Object> entityInit,
            Map<String, Object> marketInit,
            Map<String, Object> globalInit,
            Map<String, String> tokens)
            throws Exception {
        MemoryAPI localMem = memory(localInit);
        MemoryAPI entityMem = memory(entityInit);
        MemoryAPI marketMem = memory(marketInit);
        MemoryAPI globalMem = memory(globalInit);

        Map<String, MemoryAPI> scopes = new LinkedHashMap<>();
        scopes.put("local", localMem);
        scopes.put("entity", entityMem);
        scopes.put("market", marketMem);
        scopes.put("global", globalMem);
        scopes.put("player", memory(Map.of("$name", "Tester")));
        scopes.put("faction", memory(Map.of()));

        List<String> events = new ArrayList<>();
        List<AddRaidObjective.CustomRaidObjectiveAdder> adders = new ArrayList<>();
        List<CapturedStory> stories = new ArrayList<>();

        CallEvent.CallableEvent updateData = (ruleId, dialog, params, memoryMap) -> {
            events.add("CALL:" + params.stream().map(t -> t.string).toList());
            return true;
        };
        if (!marketMem.contains("$dcom_ref")) marketMem.set("$dcom_ref", updateData, 0f);
        if (!marketMem.contains("$extr_ref")) marketMem.set("$extr_ref", updateData, 0f);
        if (!marketMem.contains("$jabr_ref")) marketMem.set("$jabr_ref", updateData, 0f);
        if (!globalMem.contains("$bffi_ref")) globalMem.set("$bffi_ref", updateData, 0f);
        if (!globalMem.contains("$gaATG_ref")) globalMem.set("$gaATG_ref", updateData, 0f);
        if (!globalMem.contains("$sdtu_ref")) globalMem.set("$sdtu_ref", updateData, 0f);
        if (!globalMem.contains("$rsom_ref")) globalMem.set("$rsom_ref", updateData, 0f);

        var sig = new Class<?>[] {String.class, String.class, InteractionDialogAPI.class, Map.class};
        Method getBest = rulesCls.getMethod("o00000", sig);
        Method getAll = rulesCls.getMethod("Ò00000", sig);

        RulesAPI rulesApi = proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getBestMatching" -> {
                RuleAPI match = (RuleAPI) getBest.invoke(null, a);
                events.add("best:" + a[1] + "->" + (match == null ? "none" : match.getId()));
                yield match;
            }
            case "getAllMatching" -> {
                List<RuleAPI> matches = (List<RuleAPI>) getAll.invoke(null, a);
                events.add("all:" + a[1] + "->" + matches.stream().map(RuleAPI::getId).toList());
                yield matches;
            }
            case "performTokenReplacement" -> {
                String txt = (String) a[1];
                yield VARIABLE.matcher(txt)
                        .replaceAll(mt -> Matcher.quoteReplacement(tokens.getOrDefault(mt.group(), mt.group())));
            }
            default -> null;
        });

        ListenerManagerAPI listenerManager = proxy(ListenerManagerAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getListeners" -> new ArrayList<>(adders);
            case "addListener" -> {
                adders.add((AddRaidObjective.CustomRaidObjectiveAdder) a[0]);
                yield null;
            }
            case "removeListener" -> {
                adders.remove(a[0]);
                yield null;
            }
            default -> null;
        });
        MutableCharacterStatsAPI stats = proxy(MutableCharacterStatsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getStoryPoints" -> 10;
            default -> null;
        });
        MutableValue credits = new MutableValue(100000f);
        CargoAPI cargo = proxy(CargoAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCredits" -> credits;
            default -> null;
        });
        LocationAPI loc = proxy(LocationAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getFleets" -> List.of();
            default -> null;
        });
        CampaignFleetAPI playerFleet = proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCargo" -> cargo;
            case "getContainingLocation" -> loc;
            default -> null;
        });
        SectorAPI sector = proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getRules" -> rulesApi;
            case "getListenerManager" -> listenerManager;
            case "getPlayerStats" -> stats;
            case "getPlayerFleet" -> playerFleet;
            case "addScript" -> null;
            default -> null;
        });
        Global.setSector(sector);

        MarketAPI market = proxy(MarketAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getMemoryWithoutUpdate" -> marketMem;
            default -> null;
        });
        PersonAPI activePerson = proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getId" -> "active_person";
            default -> null;
        });
        SectorEntityToken entity = proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
            case "getMarket" -> market;
            case "getActivePerson" -> activePerson;
            case "getMemoryWithoutUpdate" -> entityMem;
            default -> null;
        });
        TextPanelAPI textPanel = proxy(TextPanelAPI.class, (p, m, a) -> switch (m.getName()) {
            case "addPara" -> proxy(LabelAPI.class, (lp, lm, la) -> null);
            default -> null;
        });
        VisualPanelAPI visualPanel = proxy(VisualPanelAPI.class, (p, m, a) -> null);
        OptionPanelAPI optionPanel = proxy(OptionPanelAPI.class, (p, m, a) -> switch (m.getName()) {
            case "setStoryOptionParams" -> {
                SetStoryOption.StoryOptionParams sp = (SetStoryOption.StoryOptionParams) a[1];
                StoryPointActionDelegate del = (StoryPointActionDelegate) a[2];
                stories.add(new CapturedStory(
                        String.valueOf(sp.optionId),
                        sp.numPoints,
                        sp.bonusXPID,
                        sp.soundId,
                        sp.logText,
                        del.getLogText()));
                yield null;
            }
            default -> null;
        });
        InteractionDialogAPI dialog = proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getInteractionTarget" -> entity;
            case "getTextPanel" -> textPanel;
            case "getVisualPanel" -> visualPanel;
            case "getOptionPanel" -> optionPanel;
            default -> null;
        });

        List<Token> args = List.of(new Token(trigger, Misc.TokenType.LITERAL));
        if ("best".equals(kind)) {
            new FireBest().execute("probe", dialog, args, scopes);
        } else {
            new FireAll().execute("probe", dialog, args, scopes);
        }
        return new DispatchResult(events, adders, stories, scopes);
    }

    private static void verifyCustomObjectiveBehavior(
            AddRaidObjective.CustomRaidObjectiveAdder adder,
            MemoryAPI entityMem,
            String expectedName,
            MarketCMD.RaidDangerLevel expectedDanger,
            int expectedXp,
            String expectedRestrictTrigger,
            boolean showInCustomOnly) {
        List<GroundRaidObjectivePlugin> objs = new ArrayList<>();
        entityMem.set("$raidRestrictToTrigger", expectedRestrictTrigger, 0f);
        adder.modifyRaidObjectives(adder.market, adder.entity, objs, MarketCMD.RaidType.CUSTOM_ONLY, 0, 0);
        check(objs.size() == 1, "Expected 1 CustomRaidObjective for " + expectedName);
        AddRaidObjective.CustomRaidObjective obj = (AddRaidObjective.CustomRaidObjective) objs.get(0);
        check(expectedName.equals(obj.getName()), "CustomRaidObjective name mismatch: " + obj.getName() + " vs " + expectedName);
        check(obj.getDangerLevel() == expectedDanger, "Danger level mismatch for " + expectedName);
        check(obj.performRaid(null, null, 0f, null) == expectedXp, "XP mismatch for " + expectedName);

        // Negative control 1: DISRUPT raid type must not add custom objective
        List<GroundRaidObjectivePlugin> disruptObjs = new ArrayList<>();
        adder.modifyRaidObjectives(adder.market, adder.entity, disruptObjs, MarketCMD.RaidType.DISRUPT, 0, 0);
        check(disruptObjs.isEmpty(), "DISRUPT must not expose custom raid objective");

        // Negative control 2: mismatched $raidRestrictToTrigger must filter out custom objective
        List<GroundRaidObjectivePlugin> wrongTrigObjs = new ArrayList<>();
        entityMem.set("$raidRestrictToTrigger", "WRONG_TRIGGER", 0f);
        adder.modifyRaidObjectives(adder.market, adder.entity, wrongTrigObjs, MarketCMD.RaidType.CUSTOM_ONLY, 0, 0);
        check(wrongTrigObjs.isEmpty(), "Mismatched $raidRestrictToTrigger must filter out objective");

        // Negative control 3: showInCustomOnly=true hides objective on standard VALUABLE raid
        if (showInCustomOnly) {
            List<GroundRaidObjectivePlugin> valObjs = new ArrayList<>();
            adder.modifyRaidObjectives(adder.market, adder.entity, valObjs, MarketCMD.RaidType.VALUABLE, 0, 0);
            check(valObjs.isEmpty(), "showInCustomOnly=true must hide objective from VALUABLE raid");
        }
    }

    private static void verifyNegativeParserControls() {
        RulesAPI minRules = proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
            case "performTokenReplacement" -> a[1];
            default -> null;
        });
        Global.setSector(proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getRules" -> minRules;
            default -> null;
        }));
        // Invalid RaidDangerLevel must fail in AddRaidObjective.execute
        MemoryAPI emptyMem = memory(Map.of());
        Map<String, MemoryAPI> scopes = Map.of("local", emptyMem);
        SectorEntityToken entity = proxy(SectorEntityToken.class, (p, m, a) -> null);
        InteractionDialogAPI dialog = proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getInteractionTarget" -> entity;
            default -> null;
        });
        boolean threwDanger = false;
        try {
            List<Token> badDanger = Misc.tokenize("genericIcon \"Bad danger\" BOGUS_DANGER 1000 DoneTrigger true");
            new AddRaidObjective().execute("neg", dialog, badDanger, scopes);
        } catch (IllegalArgumentException expected) {
            threwDanger = true;
        }
        check(threwDanger, "Invalid RaidDangerLevel must fail in AddRaidObjective");
    }

    private static Map<String, String> baseTokens() {
        Map<String, String> t = new HashMap<>();
        t.put("$gaData_target", "a datavault");
        t.put("$rdsm_target", "a library");
        t.put("$gaBA_item", "Domain-era forge components");
        t.put("$gaBA_aOrAnItem", "a small-scale momentum decoupling device");
        t.put("$gaBA_contactName", "Kira Vance");
        t.put("$gaRR_contactName", "Dax Morgan");
        t.put("$dcom_danger", "MEDIUM");
        t.put("$extr_danger", "HIGH");
        t.put("$jabr_danger", "HIGH");
        return t;
    }

    private static String resolveTemplate(String tmpl, Map<String, String> tokens) {
        return VARIABLE.matcher(tmpl)
                .replaceAll(mt -> Matcher.quoteReplacement(tokens.getOrDefault(mt.group(), mt.group())));
    }

    private static void runDispatchSuite(
            Path stockCsv, Path candCsv, List<ManifestRow> rows, Path scratch, Class<?> rulesCls) throws Exception {
        Map<String, String> tokens = baseTokens();
        Map<String, ManifestRow> byId = new LinkedHashMap<>();
        for (ManifestRow r : rows) byId.put(r.rid, r);

        for (int pass = 0; pass < 2; pass++) {
            boolean isCand = pass == 1;
            loadRulesNative(isCand ? candCsv : stockCsv, scratch.resolve(isCand ? "suite-cand" : "suite-stock"));

            // 1. DialogOptionSelected rules (8 rules: 8 approved)
            record OptCase(String rid, String opt, Map<String, Object> globalExtra) {}
            List<OptCase> optCases = List.of(
                    new OptCase("lkeVirensRaidStart", "lke_virensRaidStart", Map.of()),
                    new OptCase("BFFIpartyBeginRaid", "bffi_mpCallRaid", Map.of()),
                    new OptCase("BFFIpatherStationRaidStart", "bffi_stationRaidStart", Map.of()),
                    new OptCase("BFFIpatherStationRaidStartNoBorn", "bffi_stationRaidStart", Map.of("$bornanewWasShotBySedge", true)),
                    new OptCase("gaATGkantasDenRaidStart", "gaATG_kantasDenRaidStart", Map.of()),
                    new OptCase("gaATGcottonRaidStart", "gaATG_cottonRaidStart", Map.of()),
                    new OptCase("LOCRPraidStart", "locrp_raidStart", Map.of()),
                    new OptCase("sdtuUmbraRaidStart", "sdtu_umbraRaidStart", Map.of()));
            for (OptCase c : optCases) {
                ManifestRow row = byId.get(c.rid);
                DispatchResult res = executeDispatch(
                        rulesCls,
                        "best",
                        "DialogOptionSelected",
                        Map.of("$option", c.opt),
                        Map.of(),
                        Map.of(),
                        c.globalExtra,
                        tokens);
                check(res.events.contains("best:DialogOptionSelected->" + c.rid),
                        c.rid + " dispatch failed: " + res.events);
                check(res.adders.size() == 1, c.rid + ": expected 1 AddRaidObjective adder");
                String expectedLabel = (isCand && "approved".equals(row.status)) ? row.targetLabel : row.sourceLabel;
                verifyCustomObjectiveBehavior(
                        res.adders.get(0),
                        res.scopes.get("entity"),
                        expectedLabel,
                        MarketCMD.RaidDangerLevel.valueOf(row.danger),
                        Integer.parseInt(row.xp),
                        row.raidTrigger,
                        "true".equals(row.showInCustomOnly));
            }
            // Negative control on DialogOptionSelected
            DispatchResult negOpt = executeDispatch(
                    rulesCls, "best", "DialogOptionSelected",
                    Map.of("$option", "nonexistent_raid_option"), Map.of(), Map.of(), Map.of(), tokens);
            check(negOpt.events.equals(List.of("best:DialogOptionSelected->none")),
                    "DialogOptionSelected negative control failed");

            // 2. OpenInteractionDialog rules (5 rules: dcom held, extr1/2/3 approved, jabr approved)
            record MarketCase(String rid, Map<String, Object> marketInit, Map<String, Object> localInit, String dangerVar) {}
            List<MarketCase> mktCases = List.of(
                    new MarketCase("dcomOpenMarket", Map.of("$dcom_target", true), Map.of("$dcom_danger", "MEDIUM"), "MEDIUM"),
                    new MarketCase("extrOpenMarket1", Map.of("$extr_target", true), Map.of("$extr_variation", "COLONY", "$extr_danger", "HIGH"), "HIGH"),
                    new MarketCase("extrOpenMarket2", Map.of("$extr_target", true), Map.of("$extr_variation", "PIRATE_BASE", "$extr_danger", "HIGH"), "HIGH"),
                    new MarketCase("extrOpenMarket3", Map.of("$extr_target", true), Map.of("$extr_variation", "LUDDIC_PATH_BASE", "$extr_danger", "HIGH"), "HIGH"),
                    new MarketCase("jabrOpenMarket1", Map.of("$jabr_target", true), Map.of("$jabr_danger", "HIGH"), "HIGH"));
            for (MarketCase mc : mktCases) {
                ManifestRow row = byId.get(mc.rid);
                DispatchResult res = executeDispatch(
                        rulesCls, "best", "OpenInteractionDialog", mc.localInit, Map.of(), mc.marketInit, Map.of(), tokens);
                check(res.events.contains("best:OpenInteractionDialog->" + mc.rid),
                        mc.rid + " OpenInteractionDialog failed: " + res.events);
                check(res.adders.size() == 1, mc.rid + ": expected 1 AddRaidObjective adder");
                String expectedLabel = (isCand && "approved".equals(row.status)) ? row.targetLabel : row.sourceLabel;
                verifyCustomObjectiveBehavior(
                        res.adders.get(0),
                        res.scopes.get("entity"),
                        expectedLabel,
                        MarketCMD.RaidDangerLevel.valueOf(mc.dangerVar),
                        Integer.parseInt(row.xp),
                        row.raidTrigger,
                        false);
                // Re-firing with $xxx_addedRaidObjective=true must NOT re-trigger this rule
                Map<String, Object> blockedLocal = new HashMap<>(mc.localInit);
                String flagKey = mc.rid.startsWith("dcom") ? "$dcom_addedRaidObjective"
                        : mc.rid.startsWith("extr") ? "$extr_addedRaidObjective" : "$jabr_addedRaidObjective";
                blockedLocal.put(flagKey, true);
                DispatchResult negMkt = executeDispatch(
                        rulesCls, "best", "OpenInteractionDialog", blockedLocal, Map.of(), mc.marketInit, Map.of(), tokens);
                check(!negMkt.events.contains("best:OpenInteractionDialog->" + mc.rid),
                        mc.rid + " negative control failed when already added");
            }

            // 3. Mixed AddRaidObjective+SetStoryOption custom triggers (6 rules: 2 approved + 4 held)
            for (String rid : List.of(
                    "gaDataDecivInteractionRaidOptions",
                    "GABAPatherMainOptions",
                    "GABAPirateMainOptions",
                    "GARRPirateMainOptions",
                    "rdsmDecivInteractionRaidOptions",
                    "rsomRaidOptions")) {
                ManifestRow row = byId.get(rid);
                Map<String, Object> localInit = new HashMap<>();
                localInit.put("$gaData_raidDifficulty", 80f);
                localInit.put("$gaBA_raidDifficulty", 60f);
                localInit.put("$gaRR_raidDifficulty", 60f);
                localInit.put("$rdsm_raidDifficulty", 80f);
                localInit.put("$rsom_raidDifficulty", 80f);
                localInit.put("$gaBA_costHigh", 25000f);
                localInit.put("$gaBA_costVeryLow", 5000f);
                localInit.put("$gaRR_costHigh", 25000f);
                localInit.put("$gaRR_costVeryLow", 5000f);
                DispatchResult res = executeDispatch(
                        rulesCls, "all", row.trigger, localInit, Map.of(), Map.of(), Map.of(), tokens);
                check(res.events.stream().anyMatch(e -> e.startsWith("all:" + row.trigger + "->") && e.contains(rid)),
                        rid + " FireAll failed: " + res.events);
                check(res.adders.size() == 1 && res.stories.size() == 1,
                        rid + ": expected 1 adder + 1 story option, got " + res.adders.size() + "+" + res.stories.size());

                boolean useZh = isCand && "approved".equals(row.status);
                String expectedLabel = resolveTemplate(useZh ? row.targetLabel : row.sourceLabel, tokens);
                verifyCustomObjectiveBehavior(
                        res.adders.get(0),
                        res.scopes.get("entity"),
                        expectedLabel,
                        MarketCMD.RaidDangerLevel.valueOf(row.danger),
                        Integer.parseInt(row.xp),
                        row.raidTrigger,
                        "true".equals(row.showInCustomOnly));

                String expectedLog = resolveTemplate(useZh ? row.targetLogText : row.sourceLogText, tokens);
                CapturedStory cs = res.stories.get(0);
                check(row.optionId.equals(cs.optionId)
                                && Integer.parseInt(row.numPoints) == cs.numPoints
                                && row.bonusXpId.equals(cs.bonusXpId)
                                && row.soundId.equals(cs.soundId)
                                && expectedLog.equals(cs.paramsLogText)
                                && expectedLog.equals(cs.delegateLogText),
                        rid + ": SetStoryOption mismatch: got " + cs.paramsLogText + " expected " + expectedLog);
            }

            // Negative control on rsomRaidOptions when $global.rsom_raidedOutpost = true
            DispatchResult negRsom = executeDispatch(
                    rulesCls, "all", "rsomPlanetInteraction",
                    Map.of(), Map.of(), Map.of(), Map.of("$rsom_raidedOutpost", true), tokens);
            check(!negRsom.events.toString().contains("rsomRaidOptions"),
                    "rsomRaidOptions negative control failed when already raided");
        }
        System.out.println("  PASS native AddRaidObjective & SetStoryOption dispatch & negative controls: 14 approved + 5 held");
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 5,
                "usage: VerifyRaidObjectiveScriptsNative <stock.csv> <base.csv> <cand.csv> <manifest.tsv> <scratch-dir>");
        Path stockCsv = Path.of(args[0]);
        Path baseCsv = Path.of(args[1]);
        Path candCsv = Path.of(args[2]);
        Path tsvPath = Path.of(args[3]);
        Path scratch = Path.of(args[4]);
        Files.createDirectories(scratch);

        List<ManifestRow> rows = new ArrayList<>();
        for (String line : Files.readAllLines(tsvPath, StandardCharsets.UTF_8)) {
            if (line.isBlank()) continue;
            String[] cols = Arrays.stream(line.split("\t", -1))
                    .map(s -> new String(Base64.getDecoder().decode(s), StandardCharsets.UTF_8))
                    .toArray(String[]::new);
            List<String> raidVars = cols[13].isEmpty() ? List.of() : Arrays.asList(cols[13].split(","));
            List<String> storyVars = cols[20].isEmpty() ? List.of() : Arrays.asList(cols[20].split(","));
            rows.add(new ManifestRow(
                    cols[0], cols[1], Integer.parseInt(cols[2]), cols[3], cols[4], cols[5],
                    cols[6], cols[7], cols[8], cols[9], cols[10], cols[11], cols[12], raidVars,
                    cols[14], cols[15], cols[16], cols[17], cols[18], cols[19], storyVars));
        }
        check(rows.size() == 19, "Expected 19 manifest rows, got " + rows.size());

        VerifyAddTextSmall.bootParser();
        initSettings();
        Class<?> rulesCls = Class.forName("com.fs.starfarer.campaign.rules.Rules");

        LoadResult stockRes = loadRulesNative(stockCsv, scratch.resolve("load-stock"));
        LoadResult baseRes = loadRulesNative(baseCsv, scratch.resolve("load-base"));
        LoadResult candRes = loadRulesNative(candCsv, scratch.resolve("load-cand"));

        check(stockRes.byId.size() == 10627
                        && stockRes.byId.keySet().equals(baseRes.byId.keySet())
                        && baseRes.byId.keySet().equals(candRes.byId.keySet()),
                "Native rule count/ID set mismatch across stock/base/cand");
        check(stockRes.warnings.equals(baseRes.warnings) && stockRes.warnings.equals(candRes.warnings),
                "Rules load warnings changed between stock, base, and candidate");

        verifyAstAndScriptParity(rows, stockRes.byId, baseRes.byId, candRes.byId);
        verifyNegativeParserControls();
        runDispatchSuite(stockCsv, candCsv, rows, scratch, rulesCls);

        System.out.println("PASS VerifyRaidObjectiveScriptsNative: total=10627, approved=14, held=5, stockWarnings="
                + stockRes.warnings.size() + ", newWarnings=0");
    }
}
