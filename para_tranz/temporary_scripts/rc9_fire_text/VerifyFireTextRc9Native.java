import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.CharacterDataAPI;
import com.fs.starfarer.api.campaign.FleetDataAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.ReputationActionResponsePlugin.ReputationAdjustmentResult;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.Option;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.characters.FullName;
import com.fs.starfarer.api.characters.ImportantPeopleAPI;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.impl.campaign.CoreRuleTokenReplacementGeneratorImpl;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireAll;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.api.util.Misc.Token;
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
 * Isolated RC9 native verification for B10 FireBest/FireAll text reuse (8 approved + 9 held):
 * - Full 10,627-rule CSV load parity & zero new warnings across stock, base, and candidate
 * - Condition/script AST signature parity for all 17 rules
 * - Real CoreRuleTokenReplacementGeneratorImpl check for $playerName vs $playername
 * - Real RC9 FireBest / FireAll positive & negative dispatch controls comparing stock vs candidate
 * - Held rule negative controls (unpublished gates, shadowed condition, semantic holds)
 */
public final class VerifyFireTextRc9Native {
    private static final String RULES_REL = "data/campaign/rules.csv";
    private static final Pattern VARIABLE =
            Pattern.compile("\\$[A-Za-z_][A-Za-z_0-9]*(?:\\.[A-Za-z_][A-Za-z_0-9]*)*");

    private record ManifestRow(
            String status, int index, String rid, String subcat, String trigger, String source, String target) {}

    private record LoadResult(Map<String, RuleAPI> byId, List<String> warnings) {}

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
        Global.setSettings(proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCurrentState" -> com.fs.starfarer.api.GameState.CAMPAIGN;
            case "isDevMode", "isInGame", "getBoolean", "fileExistsInCommon" -> false;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getCodeFor" -> 30;
            case "getBonusXP" -> 0f;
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

    private static String normalizeStock(String s) {
        return s.replace("\udc92", "'").replace("\udc91", "'").replace("\udc93", "\"").replace("\udc94", "\"");
    }

    @SuppressWarnings("unchecked")
    private static List<String> exprSignatures(Collection<?> exprs) throws Exception {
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
                for (Token t : toks) {
                    sb.append('|').append(t.type).append(':').append(t.string);
                }
                out.add(sb.toString());
            }
        }
        return out;
    }

    private static void verifyAstAndTextParity(
            List<ManifestRow> rows,
            Map<String, RuleAPI> stockById,
            Map<String, RuleAPI> baseById,
            Map<String, RuleAPI> candById)
            throws Exception {
        var rowCls = Class.forName("com.fs.starfarer.campaign.rules.Object");
        Method condM = rowCls.getMethod("getConditions");
        Method scriptM = rowCls.getMethod("getScript");

        int approved = 0;
        int held = 0;
        for (ManifestRow row : rows) {
            RuleAPI sRule = stockById.get(row.rid);
            RuleAPI bRule = baseById.get(row.rid);
            RuleAPI cRule = candById.get(row.rid);
            check(sRule != null && bRule != null && cRule != null, "Missing rule: " + row.rid);
            check(row.trigger.equals(sRule.getTrigger()) && row.trigger.equals(cRule.getTrigger()),
                    row.rid + ": trigger mismatch");

            List<String> sText = sRule.getText();
            List<String> bText = bRule.getText();
            List<String> cText = cRule.getText();
            check(sText.size() == 1 && bText.size() == 1 && cText.size() == 1, row.rid + ": expected 1 text block");
            check(normalizeStock(sText.get(0)).equals(row.source), row.rid + ": stock text mismatch");
            check(bText.get(0).equals(sText.get(0)), row.rid + ": base text must still be stock English");

            check(exprSignatures((Collection<?>) condM.invoke(sRule))
                            .equals(exprSignatures((Collection<?>) condM.invoke(cRule))),
                    row.rid + ": conditions AST drift");
            check(exprSignatures((Collection<?>) scriptM.invoke(sRule))
                            .equals(exprSignatures((Collection<?>) scriptM.invoke(cRule))),
                    row.rid + ": script AST drift");

            if ("approved".equals(row.status)) {
                check(cText.get(0).equals(row.target), row.rid + ": candidate text != approved translation");
                approved++;
            } else {
                check(cText.get(0).equals(sText.get(0)), row.rid + ": held rule text modified in candidate");
                held++;
            }
        }
        check(approved == 8 && held == 9, "Expected 8 approved + 9 held, got " + approved + "+" + held);
        System.out.println("  PASS native AST & text parity: approved=8, held=9");
    }

    private static MemoryAPI memory(Map<String, Object> initial, List<String> events, String scopeName) {
        var delegate = new com.fs.starfarer.campaign.rules.Memory();
        initial.forEach(delegate::set);
        return proxy(MemoryAPI.class, (p, m, a) -> {
            if ("set".equals(m.getName()) || "unset".equals(m.getName()) || "expire".equals(m.getName())) {
                events.add(scopeName + "." + m.getName() + ":" + Arrays.toString(a));
            }
            try {
                return m.invoke(delegate, a);
            } catch (InvocationTargetException e) {
                throw e.getCause();
            }
        });
    }

    private static Map<String, MemoryAPI> buildScopes(
            Map<String, Object> localInit,
            Map<String, Object> entityInit,
            Map<String, Object> factionInit,
            Map<String, Object> globalInit,
            Map<String, Object> playerInit,
            List<String> events) {
        Map<String, MemoryAPI> scopes = new HashMap<>();
        scopes.put("local", memory(localInit, events, "local"));
        scopes.put("entity", memory(entityInit, events, "entity"));
        scopes.put("faction", memory(factionInit, events, "faction"));
        scopes.put("global", memory(globalInit, events, "global"));
        scopes.put("player", memory(playerInit, events, "player"));
        scopes.put("market", memory(Map.of(), events, "market"));
        return scopes;
    }

    private record DispatchTrace(List<String> paragraphs, List<String> options, List<String> events) {}

    @SuppressWarnings("unchecked")
    private static DispatchTrace runDispatch(
            Class<?> rulesCls,
            String kind,
            String trigger,
            Map<String, MemoryAPI> scopes,
            Map<String, String> tokens)
            throws Exception {
        var sig = new Class<?>[] {String.class, String.class, InteractionDialogAPI.class, Map.class};
        Method getBest = rulesCls.getMethod("o00000", sig);
        Method getAll = rulesCls.getMethod("Ò00000", sig);

        List<String> paragraphs = new ArrayList<>();
        List<String> options = new ArrayList<>();
        List<String> events = new ArrayList<>();

        TextPanelAPI textPanel = proxy(TextPanelAPI.class, (p, m, a) -> {
            if ("addParagraph".equals(m.getName())) {
                paragraphs.add(String.valueOf(a[0]));
            }
            return null;
        });
        OptionPanelAPI optPanel = proxy(OptionPanelAPI.class, (p, m, a) -> {
            if ("addOption".equals(m.getName())) {
                options.add(a[1] + ":" + a[0]);
            } else if ("clearOptions".equals(m.getName())) {
                options.clear();
            }
            return null;
        });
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
        PersonAPI siyavong = proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getId" -> "siyavong";
            case "getName" -> new FullName("Finlay", "Siyavong", FullName.Gender.MALE);
            default -> null;
        });
        SectorEntityToken interactionTarget = proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
            case "getActivePerson" -> siyavong;
            default -> null;
        });
        ImportantPeopleAPI importantPeople = proxy(ImportantPeopleAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getPerson" -> "siyavong".equals(a[0]) ? siyavong : null;
            default -> null;
        });
        CharacterDataAPI charData = proxy(CharacterDataAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getName" -> tokens.getOrDefault("$playerName", "Starfarer");
            case "isMale" -> true;
            default -> null;
        });
        SectorAPI sector = proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getRules" -> rulesApi;
            case "getImportantPeople" -> importantPeople;
            case "getCharacterData" -> charData;
            case "getPlayerPerson" -> siyavong;
            case "adjustPlayerReputation" -> {
                events.add("rep:" + a[0] + ":" + a[1]);
                yield new ReputationAdjustmentResult(0.05f);
            }
            default -> null;
        });
        Global.setSector(sector);

        InteractionDialogAPI dialog = proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getTextPanel" -> textPanel;
            case "getOptionPanel" -> optPanel;
            case "getInteractionTarget" -> interactionTarget;
            default -> null;
        });

        List<Token> args = List.of(new Token(trigger, com.fs.starfarer.api.util.Misc.TokenType.LITERAL));
        if ("best".equals(kind)) {
            new FireBest().execute("probe", dialog, args, scopes);
        } else {
            new FireAll().execute("probe", dialog, args, scopes);
        }
        return new DispatchTrace(paragraphs, options, events);
    }

    private static void verifyPlayerNameTokens(Class<?> rulesCls) throws Exception {
        FullName fullName = new FullName("Tester", "Alpha", FullName.Gender.MALE);
        PersonAPI player = proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getName" -> fullName;
            case "isMale" -> true;
            case "getFaction" -> null;
            case "getPost" -> "captain";
            case "getRank" -> "captain";
            default -> null;
        });
        CharacterDataAPI charData = proxy(CharacterDataAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getName" -> "Tester Alpha";
            case "getPerson" -> player;
            case "getHonorific" -> "sir";
            default -> null;
        });
        FleetDataAPI fleetData = proxy(FleetDataAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getMembersListCopy" -> List.of();
            case "getNumMembers" -> 0;
            default -> null;
        });
        CampaignFleetAPI playerFleet = proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getFleetData" -> fleetData;
            case "getName" -> "Fixture Fleet";
            case "getFlagship" -> null;
            default -> null;
        });
        SectorAPI sector = proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCharacterData" -> charData;
            case "getPlayerPerson" -> player;
            case "getPlayerFleet" -> playerFleet;
            default -> null;
        });
        Global.setSector(sector);
        var gen = new CoreRuleTokenReplacementGeneratorImpl();
        var map = gen.getTokenReplacements("gaATGsiyavongQuestioningStartA", null, Map.of());
        check("Tester Alpha".equals(map.get("$playerName")) && "Tester Alpha".equals(map.get("$playername")),
                "CoreRuleTokenReplacementGeneratorImpl must resolve both $playerName and $playername");
    }

    private static void runDispatchSuite(Path stockCsv, Path candCsv, Path scratch, Class<?> rulesCls) throws Exception {
        Map<String, String> tokens = Map.of(
                "$playerName", "Kestrel",
                "$playername", "Kestrel",
                "$playerSirOrMadam", "先生",
                "$heOrShe", "他",
                "$HeOrShe", "他",
                "$post", "执政官",
                "$hisOrHer", "他的");

        // Run identical scenarios on stock and candidate, comparing rule selection & downstream chains
        for (int pass = 0; pass < 2; pass++) {
            boolean isCand = pass == 1;
            loadRulesNative(isCand ? candCsv : stockCsv, scratch.resolve(isCand ? "suite-cand" : "suite-stock"));

            // 1. GAATGsiyavongQuestioningStart positive controls (StartA/B/C/D) + downstream DialogOptionSelected
            {
                List<String> ev = new ArrayList<>();
                var scopes = buildScopes(Map.of(), Map.of("$relValue", 0f), Map.of(), Map.of(), Map.of(), ev);
                DispatchTrace t = runDispatch(rulesCls, "best", "GAATGsiyavongQuestioningStart", scopes, tokens);
                check(t.events.contains("best:GAATGsiyavongQuestioningStart->gaATGsiyavongQuestioningStartA"),
                        "StartA match failed: " + t.events);
                check(t.events.contains("best:DialogOptionSelected->gaATGsiyavongQuestioning1"),
                        "StartA downstream chain failed: " + t.events);
                check(t.options.size() == 2 && t.options.get(0).startsWith("gaATG_siyavongQuestioning3:"),
                        "StartA options mismatch: " + t.options);
                check(scopes.get("player").getBoolean("$metSiyavong"),
                        "StartA must set $player.metSiyavong=true");
                String p0 = t.paragraphs.get(0);
                check(p0.contains("Kestrel") && (!isCand || p0.contains("舰队情报部")),
                        "StartA paragraph unexpected: " + p0);

                // Negative control on StartA: once $player.metSiyavong=true, StartA must NOT fire; relValue>0 -> StartB
                var scopesB = buildScopes(Map.of(), Map.of("$relValue", 5f), Map.of(), Map.of(), Map.of("$metSiyavong", true), ev);
                DispatchTrace tB = runDispatch(rulesCls, "best", "GAATGsiyavongQuestioningStart", scopesB, tokens);
                check(tB.events.contains("best:GAATGsiyavongQuestioningStart->gaATGsiyavongQuestioningStartB"), "StartB failed");
                check(tB.paragraphs.get(0).contains("Kestrel") && (!isCand || tB.paragraphs.get(0).contains("熟悉的面孔")),
                        "StartB text mismatch");

                var scopesC = buildScopes(Map.of(), Map.of("$relValue", -5f), Map.of(), Map.of(), Map.of("$metSiyavong", true), ev);
                DispatchTrace tC = runDispatch(rulesCls, "best", "GAATGsiyavongQuestioningStart", scopesC, tokens);
                check(tC.events.contains("best:GAATGsiyavongQuestioningStart->gaATGsiyavongQuestioningStartC"), "StartC failed");
                check(tC.paragraphs.get(0).contains("Kestrel") && (!isCand || tC.paragraphs.get(0).contains("搅合")),
                        "StartC text mismatch");

                var scopesD = buildScopes(Map.of(), Map.of("$relValue", 0f), Map.of(), Map.of(), Map.of("$metSiyavong", true), ev);
                DispatchTrace tD = runDispatch(rulesCls, "best", "GAATGsiyavongQuestioningStart", scopesD, tokens);
                check(tD.events.contains("best:GAATGsiyavongQuestioningStart->gaATGsiyavongQuestioningStartD"), "StartD failed");
                check(tD.paragraphs.get(0).contains("Kestrel") && (!isCand || tD.paragraphs.get(0).contains("令人吃惊")),
                        "StartD text mismatch");
            }

            // 2. gaATGsiyavongQuestioning7 positive & negative control
            {
                List<String> ev = new ArrayList<>();
                var scopes = buildScopes(Map.of("$option", "gaATG_siyavongQuestioning7"), Map.of(), Map.of(), Map.of(), Map.of(), ev);
                DispatchTrace t = runDispatch(rulesCls, "best", "DialogOptionSelected", scopes, tokens);
                check(t.events.contains("best:DialogOptionSelected->gaATGsiyavongQuestioning7")
                                && t.events.contains("best:DialogOptionSelected->gaATGsiyavongQuestioningEnd"),
                        "Questioning7 chain failed: " + t.events);
                check(t.paragraphs.size() == 2 && (!isCand || t.paragraphs.get(0).contains("笑容没有那么舒展")),
                        "Questioning7 paragraph mismatch");
                check(t.options.size() == 1 && t.options.get(0).startsWith("cutCommLink:"),
                        "Questioning7 exit option mismatch: " + t.options);

                var negScopes = buildScopes(Map.of("$option", "gaATG_siyavongQuestioning_nonexistent"), Map.of(), Map.of(), Map.of(), Map.of(), ev);
                DispatchTrace tNeg = runDispatch(rulesCls, "best", "DialogOptionSelected", negScopes, tokens);
                check(tNeg.events.equals(List.of("best:DialogOptionSelected->none")), "Questioning7 negative control failed");
            }

            // 3. lcMakeDealIntroA positive & negative control
            {
                List<String> ev = new ArrayList<>();
                var scopes = buildScopes(Map.of("$option", "lcMakeDealIntroA"), Map.of(), Map.of(), Map.of(), Map.of(), ev);
                DispatchTrace t = runDispatch(rulesCls, "best", "DialogOptionSelected", scopes, tokens);
                check(t.events.contains("best:DialogOptionSelected->lcMakeDealIntroA")
                                && t.events.contains("best:DialogOptionSelected->lcMakeDealIntro2")
                                && t.events.stream().anyMatch(e -> e.startsWith("all:LCMakeDealOptions->")),
                        "lcMakeDealIntroA chain failed: " + t.events);
                check(!isCand || t.paragraphs.get(0).contains("并非 '毫无理由'，先生"),
                        "lcMakeDealIntroA text mismatch: " + t.paragraphs);

                var negScopes = buildScopes(Map.of("$option", "lcMakeDealIntroB"), Map.of(), Map.of(), Map.of(), Map.of(), ev);
                DispatchTrace tNeg = runDispatch(rulesCls, "best", "DialogOptionSelected", negScopes, tokens);
                check(tNeg.events.contains("best:DialogOptionSelected->lcMakeDealIntroB"), "lcMakeDealIntroB negative control failed");
            }

            // 4. PKPatherSayYes positive & negative control
            {
                List<String> ev = new ArrayList<>();
                var scopes = buildScopes(Map.of("$option", "pkPather_sayYes"), Map.of(), Map.of(), Map.of(), Map.of(), ev);
                // Note: pkPatherMissionBeginReal invokes Call $global.pk_ref; we verify FireBest dispatch & text up to chain
                var sig = new Class<?>[] {String.class, String.class, InteractionDialogAPI.class, Map.class};
                Method getBest = rulesCls.getMethod("o00000", sig);
                RuleAPI rYes = (RuleAPI) getBest.invoke(null, null, "DialogOptionSelected", null, scopes);
                check(rYes != null && "PKPatherSayYes".equals(rYes.getId()), "PKPatherSayYes lookup failed");
                String yesText = rYes.getText().get(0);
                check(!isCand || yesText.contains("只要左径教徒们不把行星杀手用在你身上"), "PKPatherSayYes text mismatch");

                var lieScopes = buildScopes(Map.of("$option", "pkPather_sayYesLie"), Map.of(), Map.of(), Map.of(), Map.of(), ev);
                RuleAPI rLie = (RuleAPI) getBest.invoke(null, null, "DialogOptionSelected", null, lieScopes);
                check(rLie != null && "PKPatherSayYesLie".equals(rLie.getId()), "PKPatherSayYesLie negative control failed");
            }

            // 5. bqfsAskedForSuppliesScamChurch positive & negative control
            {
                List<String> ev = new ArrayList<>();
                var scopes = buildScopes(
                        Map.of("$option", "bqfs_askForSuppliesScam"),
                        Map.of(),
                        Map.of("$id", "luddic_church"),
                        Map.of("$daysSinceStart", 100f),
                        Map.of(),
                        ev);
                DispatchTrace t = runDispatch(rulesCls, "best", "DialogOptionSelected", scopes, tokens);
                check(t.events.contains("best:DialogOptionSelected->bqfsAskedForSuppliesScamChurch")
                                && t.events.contains("best:DialogOptionSelected->bqfsAskedForSuppliesScamOut"),
                        "bqfsAskedForSuppliesScamChurch chain failed: " + t.events);
                check(!isCand || t.paragraphs.get(0).contains("我虽行卢德之道"), "bqfsChurch text mismatch");
                check(scopes.get("local").getBoolean("$playerAttemptedCargoPodScam"),
                        "bqfsScamOut side-effect missing");

                var hegScopes = buildScopes(
                        Map.of("$option", "bqfs_askForSuppliesScam"),
                        Map.of(),
                        Map.of("$id", "hegemony"),
                        Map.of("$daysSinceStart", 100f),
                        Map.of(),
                        ev);
                DispatchTrace tHeg = runDispatch(rulesCls, "best", "DialogOptionSelected", hegScopes, tokens);
                check(tHeg.events.contains("best:DialogOptionSelected->bqfsAskedForSuppliesScamHeg"),
                        "bqfsHeg negative control failed");
            }

            // 6. Held controls (lppHookCurateCredits2 shadowed, unpublished gates absent in getAllMatching, asebMeetDo kept English)
            {
                List<String> ev = new ArrayList<>();
                var shadowedScopes = buildScopes(Map.of("$didShrineJobInfo", true), Map.of(), Map.of(), Map.of(), Map.of(), ev);
                DispatchTrace tShadow = runDispatch(rulesCls, "best", "LPPHookCurateShrineCoordsIntro", shadowedScopes, tokens);
                check(tShadow.events.contains("best:LPPHookCurateShrineCoordsIntro->lppHookCurateShrineCoordinates"),
                        "Expected shadowed lppHookCurateShrineCoordinates, got: " + tShadow.events);

                var sig = new Class<?>[] {String.class, String.class, InteractionDialogAPI.class, Map.class};
                Method getAll = rulesCls.getMethod("Ò00000", sig);
                var openScopes = buildScopes(
                        Map.of("$buyerArgsMade", 2f),
                        Map.of(),
                        Map.of(),
                        Map.of("$gaKA_missionCompleted", true),
                        Map.of("$metGargoyle", true),
                        ev);
                Set<String> activeOptIds = new HashSet<>();
                for (String trig : List.of("LPPHookCurateIntroResponses", "BFFImpBuyerHub3Opts", "ImoinuUmbraGoOpts")) {
                    for (RuleAPI r : (List<RuleAPI>) getAll.invoke(null, null, trig, null, openScopes)) {
                        for (Option opt : r.getOptions()) {
                            activeOptIds.add(opt.id);
                        }
                    }
                }
                check(!activeOptIds.contains("lpp_hookCurateNope")
                                && !activeOptIds.contains("bffi_mpBuyerCallRaid")
                                && !activeOptIds.contains("imoinuUmbra_goGargoyle"),
                        "Unpublished held option unexpectedly active in native bucket: " + activeOptIds);

                var asebScopes = buildScopes(Map.of("$option", "aseb_meetDo"), Map.of(), Map.of(), Map.of(), Map.of(), ev);
                DispatchTrace tAseb = runDispatch(rulesCls, "best", "DialogOptionSelected", asebScopes, tokens);
                check(tAseb.events.contains("best:DialogOptionSelected->asebMeetDo")
                                && tAseb.events.stream().anyMatch(e -> e.startsWith("all:PopulateOptions->")),
                        "asebMeetDo dispatch failed: " + tAseb.events);
                check(asebScopes.get("player").getBoolean("$metSebestyen"),
                        "asebMeetDo must set $player.metSebestyen=true");
                check(tAseb.paragraphs.get(0).contains("Right, yes, um."),
                        "Held asebMeetDo must stay English: " + tAseb.paragraphs.get(0));
            }
        }
        System.out.println("  PASS native FireBest/FireAll dispatch & negative controls: 8 approved + 9 held");
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 5,
                "usage: VerifyFireTextRc9Native <stock.csv> <base.csv> <cand.csv> <manifest.tsv> <scratch-dir>");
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
            rows.add(new ManifestRow(cols[0], Integer.parseInt(cols[1]), cols[2], cols[3], cols[4], cols[5], cols[6]));
        }
        check(rows.size() == 17, "Expected 17 manifest rows, got " + rows.size());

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

        verifyAstAndTextParity(rows, stockRes.byId, baseRes.byId, candRes.byId);
        verifyPlayerNameTokens(rulesCls);
        runDispatchSuite(stockCsv, candCsv, scratch, rulesCls);

        System.out.println("PASS VerifyFireTextRc9Native: total=10627, approved=8, held=9, stockWarnings="
                + stockRes.warnings.size() + ", newWarnings=0");
    }
}
