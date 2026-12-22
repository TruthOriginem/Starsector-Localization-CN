import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.BattleAPI;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.CargoAPI;
import com.fs.starfarer.api.campaign.CharacterDataAPI;
import com.fs.starfarer.api.campaign.FactionAPI;
import com.fs.starfarer.api.campaign.FleetDataAPI;
import com.fs.starfarer.api.campaign.GenericPluginManagerAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.LocationAPI;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.SectorEntityToken.VisibilityLevel;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.ai.CampaignFleetAIAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.Option;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.impl.campaign.procgen.SalvageEntityGenDataSpec;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireAll;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.api.util.Misc;
import com.fs.starfarer.api.util.Misc.Token;
import java.awt.Color;
import java.io.ByteArrayOutputStream;
import java.io.PrintStream;
import java.lang.reflect.Constructor;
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
import org.lwjgl.util.vector.Vector2f;

/**
 * Isolated RC9 native verification for 16 script display-variable assignments:
 * - Full 10,627-rule CSV load parity & zero new warnings across stock, base, and candidate
 * - Native expression AST & assignment structure parity for all 16 rules
 * - Real Misc.replaceTokensFromMemory + Rules + FireBest/FireAll + HostileFleetNearbyAndAware
 *   + SalvageGenFromSeed positive & negative dispatch controls comparing stock vs candidate
 * - Explicit negative equality check proving $salvageLeaveText/$gaOp_bizarreProjectStr do not drive routing
 */
public final class VerifyDisplayAssignmentsRc9Native {
    private static final String RULES_REL = "data/campaign/rules.csv";
    private static final Pattern VARIABLE =
            Pattern.compile("\\$[A-Za-z_][A-Za-z_0-9]*(?:\\.[A-Za-z_][A-Za-z_0-9]*)*");

    private record ManifestRow(
            String status,
            int index,
            String rid,
            String subcat,
            String variable,
            String trigger,
            String source,
            String target,
            String expectedDisplayValue,
            String expectedExpire) {}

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

    private static void initSettings() throws Exception {
        SalvageEntityGenDataSpec[] cleanSpecRef = new SalvageEntityGenDataSpec[1];

        Global.setSettings(proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCurrentState" -> com.fs.starfarer.api.GameState.CAMPAIGN;
            case "isDevMode", "isInGame", "getBoolean", "fileExistsInCommon" -> false;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getCodeFor" -> "ESCAPE".equals(a[0]) ? 1 : 30;
            case "getBonusXP" -> 0f;
            case "getColor" -> new Color(((String) a[0]).hashCode());
            case "getHighlightColor", "getNegativeHighlightColor", "getPositiveHighlightColor" -> Color.WHITE;
            case "getString" -> "";
            case "getSpec" -> a[0] == SalvageEntityGenDataSpec.class ? cleanSpecRef[0] : null;
            default -> null;
        }));

        SalvageEntityGenDataSpec cleanSpec = new SalvageEntityGenDataSpec(
                new org.json.JSONObject().put("id", "ruins_probe").put("stationRole", ""));
        cleanSpec.setProbDefenders(0f);
        cleanSpec.setMinStr(0f);
        cleanSpec.setMaxStr(0f);
        cleanSpec.setProbStation(0f);
        cleanSpecRef[0] = cleanSpec;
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
        Method opM = exprCls.getMethod("getOperatorEnum");
        Method firstM = exprCls.getMethod("getFirst");
        Method secondM = exprCls.getMethod("getSecond");
        Field expireF = exprCls.getDeclaredField("o00000");
        expireF.setAccessible(true);

        int approved = 0;
        int held = 0;
        for (ManifestRow row : rows) {
            RuleAPI sRule = stockById.get(row.rid);
            RuleAPI bRule = baseById.get(row.rid);
            RuleAPI cRule = candById.get(row.rid);
            check(sRule != null && bRule != null && cRule != null, "Missing rule: " + row.rid);
            check(row.trigger.equals(sRule.getTrigger()) && row.trigger.equals(cRule.getTrigger()),
                    row.rid + ": trigger mismatch");

            check(exprSignatures((Collection<?>) condM.invoke(sRule))
                            .equals(exprSignatures((Collection<?>) condM.invoke(cRule))),
                    row.rid + ": conditions AST drift");

            List<Object> sScript = new ArrayList<>((Collection<?>) scriptM.invoke(sRule));
            List<Object> bScript = new ArrayList<>((Collection<?>) scriptM.invoke(bRule));
            List<Object> cScript = new ArrayList<>((Collection<?>) scriptM.invoke(cRule));
            check(sScript.size() == bScript.size() && sScript.size() == cScript.size(),
                    row.rid + ": script expression count mismatch");

            List<String> sSigs = exprSignatures(sScript);
            List<String> bSigs = exprSignatures(bScript);
            List<String> cSigs = exprSignatures(cScript);
            check(sSigs.equals(bSigs), row.rid + ": base script must still equal stock");

            if (!"approved".equals(row.status)) {
                check(sSigs.equals(cSigs), row.rid + ": held rule script modified in candidate");
                held++;
                continue;
            }

            int changedExprs = 0;
            for (int i = 0; i < sScript.size(); i++) {
                if (sSigs.get(i).equals(cSigs.get(i))) {
                    continue;
                }
                changedExprs++;
                Object sExpr = sScript.get(i);
                Object cExpr = cScript.get(i);
                check("ASSIGNMENT".equals(String.valueOf(opM.invoke(sExpr)))
                                && "ASSIGNMENT".equals(String.valueOf(opM.invoke(cExpr))),
                        row.rid + ": changed expression must be assignment (=): " + opM.invoke(cExpr));
                Token cFirst = (Token) firstM.invoke(cExpr);
                Token cSecond = (Token) secondM.invoke(cExpr);
                Token cExpire = (Token) expireF.get(cExpr);
                check(cFirst != null && row.variable.equals(cFirst.string),
                        row.rid + ": target LHS variable mismatch");
                check(cSecond != null && cSecond.isLiteral() && row.expectedDisplayValue.equals(cSecond.string),
                        row.rid + ": parsed display value mismatch: " + (cSecond == null ? "null" : cSecond.string));
                String actualExpire = cExpire == null ? "" : cExpire.string;
                check(row.expectedExpire.equals(actualExpire),
                        row.rid + ": expire mismatch: expected=" + row.expectedExpire + ", actual=" + actualExpire);
            }
            check(changedExprs == 1, row.rid + ": expected exactly 1 modified script expression, got " + changedExprs);
            approved++;
        }
        check(approved == 16 && held == 0, "Expected 16 approved + 0 held, got " + approved + "+" + held);
        System.out.println("  PASS native AST & assignment parity: approved=16, held=0");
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
            List<String> events) {
        Map<String, MemoryAPI> scopes = new HashMap<>();
        MemoryAPI local = memory(localInit, events, "local");
        MemoryAPI entity = entityInit == localInit ? local : memory(entityInit, events, "entity");
        scopes.put("local", local);
        scopes.put("entity", entity);
        scopes.put("faction", memory(Map.of(), events, "faction"));
        scopes.put("global", memory(Map.of(), events, "global"));
        scopes.put("player", memory(Map.of(), events, "player"));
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
            Map<String, String> extraTokens,
            boolean hostileNearby,
            String customEntityType)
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
            switch (m.getName()) {
                case "addOption" -> options.add(a[1] + ":" + a[0]);
                case "clearOptions" -> options.clear();
                case "setShortcut" -> events.add("shortcut:" + a[0] + ":" + a[1]);
                case "setEnabled" -> events.add("enabled:" + a[0] + ":" + a[1]);
                default -> {}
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
                Map<String, MemoryAPI> memMap = (Map<String, MemoryAPI>) a[3];
                if (memMap != null) {
                    txt = Misc.replaceTokensFromMemory(txt, memMap);
                }
                if (!extraTokens.isEmpty()) {
                    txt = VARIABLE.matcher(txt).replaceAll(
                            mt -> Matcher.quoteReplacement(extraTokens.getOrDefault(mt.group(), mt.group())));
                }
                yield txt;
            }
            default -> null;
        });

        FactionAPI neutralFaction = proxy(FactionAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getId" -> "neutral";
            case "isPlayerFaction" -> false;
            case "getCustomBoolean" -> false;
            default -> null;
        });
        FactionAPI hostileFaction = proxy(FactionAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getId" -> "pirates";
            case "isPlayerFaction" -> false;
            default -> null;
        });

        List<CampaignFleetAPI> locationFleets = new ArrayList<>();
        LocationAPI location = proxy(LocationAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getFleets" -> locationFleets;
            default -> null;
        });

        FleetDataAPI emptyFleetData = proxy(FleetDataAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getMembersListCopy" -> List.of();
            default -> null;
        });
        CampaignFleetAPI playerFleet = proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getContainingLocation" -> location;
            case "getVisibilityLevelTo" -> VisibilityLevel.COMPOSITION_AND_FACTION_DETAILS;
            case "getLocation" -> new Vector2f(0f, 0f);
            case "getFleetData" -> emptyFleetData;
            case "getFleetSizeCount" -> 1;
            default -> null;
        });

        if (hostileNearby) {
            CampaignFleetAIAPI ai = proxy(CampaignFleetAIAPI.class, (p, m, a) ->
                    "pickEncounterOption".equals(m.getName())
                            ? CampaignFleetAIAPI.EncounterOption.ENGAGE
                            : null);
            FleetDataAPI nonEmptyFleetData = proxy(FleetDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getMembersListCopy" -> List.of(new Object());
                default -> null;
            });
            MemoryAPI hostileMem = new com.fs.starfarer.campaign.rules.Memory();
            CampaignFleetAPI hostileFleet = proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getAI" -> ai;
                case "getFaction" -> hostileFaction;
                case "isStationMode" -> false;
                case "isHostileTo" -> true;
                case "getBattle" -> (BattleAPI) null;
                case "getMemoryWithoutUpdate" -> hostileMem;
                case "getFleetPoints" -> 50;
                case "getFleetSizeCount" -> 10;
                case "getFleetData" -> nonEmptyFleetData;
                case "getLocation" -> new Vector2f(100f, 0f);
                default -> null;
            });
            locationFleets.add(hostileFleet);
        }

        GenericPluginManagerAPI plugins = proxy(GenericPluginManagerAPI.class, (p, m, a) -> null);
        CharacterDataAPI charData = proxy(CharacterDataAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getName" -> "Kestrel";
            case "isMale" -> true;
            default -> null;
        });
        SectorAPI sector = proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getRules" -> rulesApi;
            case "getPlayerFleet" -> playerFleet;
            case "getGenericPlugins" -> plugins;
            case "getCharacterData" -> charData;
            default -> null;
        });
        Global.setSector(sector);

        SectorEntityToken interactionTarget = proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
            case "getCustomEntityType" -> customEntityType;
            case "getMemoryWithoutUpdate", "getMemory" -> scopes.get("entity");
            case "getFaction" -> neutralFaction;
            case "getLocation" -> new Vector2f(0f, 0f);
            case "getActivePerson" -> null;
            default -> null;
        });

        InteractionDialogAPI dialog = proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getTextPanel" -> textPanel;
            case "getOptionPanel" -> optPanel;
            case "getInteractionTarget" -> interactionTarget;
            case "dismiss" -> {
                events.add("dialog:dismiss");
                yield null;
            }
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

    private static void runDispatchSuite(
            Path stockCsv, Path candCsv, Path scratch, Class<?> rulesCls, List<ManifestRow> rows)
            throws Exception {
        Map<String, String> extraTokens = Map.of(
                "$PlayerSirOrMadam", "先生",
                "$playerSirOrMadam", "先生");

        Constructor<?> exprCtor = Class.forName("com.fs.starfarer.campaign.rules.A").getConstructor(String.class);
        Method isTrueForM = Class.forName("com.fs.starfarer.campaign.rules.A")
                .getMethod("isTrueFor", String.class, InteractionDialogAPI.class, Map.class);
        Object eqLeaveExpr = exprCtor.newInstance("$salvageLeaveText == Leave");

        Map<String, ManifestRow> byId = new LinkedHashMap<>();
        for (ManifestRow r : rows) {
            byId.put(r.rid, r);
        }

        List<List<String>> ghostCases = List.of(
                List.of("GS_AI_CORES_cont2Sel", "GS_AI_CORES_cont2"),
                List.of("GS_TRI_TACHYON_cont3Sel", "GS_TRI_TACHYON_cont3"),
                List.of("GS_ADVENTURERS_cont2Sel", "GS_ADVENTURERS_cont2"),
                List.of("GS_OPIS_cont3Sel", "GS_OPIS_cont3"),
                List.of("GS_PIRATES_cont2Sel", "GS_PIRATES_cont2"),
                List.of("GS_ZGR_MERC_cont5Sel", "GS_ZGR_MERC_cont5"),
                List.of("GS_ACADEMY_cont7Sel", "GS_ACADEMY_cont7"));

        for (int pass = 0; pass < 2; pass++) {
            boolean isCand = pass == 1;
            loadRulesNative(isCand ? candCsv : stockCsv, scratch.resolve(isCand ? "suite-cand" : "suite-stock"));

            // 1. All 7 Ghost Ships: script sets $salvageLeaveText -> PopulateSalvageOptions1 & BeginSalvage display + equality negative control
            for (List<String> gc : ghostCases) {
                String rid = gc.get(0);
                String opt = gc.get(1);
                String expectedLeave = isCand ? "离开" : "Leave";
                List<String> ev = new ArrayList<>();
                var scopes = buildScopes(Map.of("$option", opt), Map.of(), ev);
                DispatchTrace t = runDispatch(rulesCls, "best", "DialogOptionSelected", scopes, extraTokens, false, "wreck");
                check(t.events.contains("best:DialogOptionSelected->" + rid), "Ghost dispatch failed: " + rid);
                check(expectedLeave.equals(scopes.get("local").getString("$salvageLeaveText")),
                        rid + " $salvageLeaveText mismatch");
                check(t.options.contains("defaultLeave:" + expectedLeave),
                        rid + " options missing defaultLeave: " + t.options);

                boolean eqResult = (boolean) isTrueForM.invoke(eqLeaveExpr, rid, null, scopes);
                check(eqResult == !isCand, rid + " equality probe unexpected: " + eqResult);

                // Downstream PopulateSalvageOptions1 (sal_defaultLeave1)
                DispatchTrace tPop1 = runDispatch(
                        rulesCls, "all", "PopulateSalvageOptions1", scopes, extraTokens, false, "wreck");
                check(tPop1.options.contains("defaultLeave:" + expectedLeave),
                        rid + " PopulateSalvageOptions1 failed: " + tPop1.options);
                check(tPop1.events.contains("shortcut:defaultLeave:1"),
                        rid + " SetShortcut defaultLeave ESCAPE missing");

                // Downstream BeginSalvage ($canNotSalvage = true -> sal_showRatingAndCostUnable)
                scopes.get("local").set("$canNotSalvage", true);
                DispatchTrace tUnable = runDispatch(
                        rulesCls, "best", "BeginSalvage", scopes, extraTokens, false, "wreck");
                check(tUnable.options.contains("defaultLeave:" + expectedLeave),
                        rid + " BeginSalvage($canNotSalvage) failed: " + tUnable.options);

                // Clicking defaultLeave triggers DismissDialog regardless of Chinese/English label
                scopes.get("local").set("$option", "defaultLeave");
                DispatchTrace tLeave = runDispatch(
                        rulesCls, "best", "DialogOptionSelected", scopes, extraTokens, false, "wreck");
                check(tLeave.events.contains("best:DialogOptionSelected->defaultLeave")
                                && tLeave.events.contains("dialog:dismiss"),
                        rid + " defaultLeave dismiss failed: " + tLeave.events);
            }

            // 2. sal_noHostileNearby positive & hostile negative control
            {
                String expectedLeave = isCand ? "离开" : "Leave";
                List<String> ev = new ArrayList<>();
                var scopes = buildScopes(Map.of("$customType", "wreck"), Map.of(), ev);
                DispatchTrace t = runDispatch(
                        rulesCls, "best", "SalvageCheckHostile", scopes, extraTokens, false, "wreck");
                check(t.events.contains("best:SalvageCheckHostile->sal_noHostileNearby"),
                        "sal_noHostileNearby failed: " + t.events);
                check(t.events.stream().anyMatch(e -> e.startsWith("all:PopulateSalvageOptions1->")),
                        "sal_noHostileNearby FireAll PopulateSalvageOptions1 missing");
                check(expectedLeave.equals(scopes.get("local").getString("$salvageLeaveText")),
                        "sal_noHostileNearby $salvageLeaveText mismatch");
                check(t.options.contains("defaultLeave:" + expectedLeave),
                        "sal_noHostileNearby option label mismatch: " + t.options);

                var hostileScopes = buildScopes(Map.of(), Map.of(), ev);
                DispatchTrace tHostile = runDispatch(
                        rulesCls, "best", "SalvageCheckHostile", hostileScopes, extraTokens, true, "wreck");
                check(tHostile.events.contains("best:SalvageCheckHostile->sal_hostileNearby"),
                        "sal_hostileNearby negative control failed: " + tHostile.events);
                check(!hostileScopes.get("local").contains("$salvageLeaveText"),
                        "sal_hostileNearby must not set $salvageLeaveText");
            }

            // 3. salRuins_noHostileNearby positive (real SalvageGenFromSeed + salRuins_leaveToMenu) & negative controls
            {
                String expectedBack = isCand ? "返回" : "Go back";
                List<String> ev = new ArrayList<>();
                Map<String, Object> sharedMem = new LinkedHashMap<>();
                sharedMem.put("$salvageSpecId", "ruins_scattered");
                sharedMem.put("$salvageSeed", 12345L);
                var scopes = buildScopes(sharedMem, sharedMem, ev);
                DispatchTrace t = runDispatch(
                        rulesCls, "best", "DisableRuinsExploreIfNeeded", scopes, extraTokens, false, "planet");
                check(t.events.contains("best:DisableRuinsExploreIfNeeded->salRuins_noHostileNearby"),
                        "salRuins_noHostileNearby failed: " + t.events);
                check(scopes.get("local").getBoolean("$leaveGoesToMenu")
                                && scopes.get("local").getBoolean("$doNotDismissDialogAfterSalvage")
                                && expectedBack.equals(scopes.get("local").getString("$salvageLeaveText")),
                        "salRuins_noHostileNearby memory state mismatch");

                DispatchTrace tPop2 = runDispatch(
                        rulesCls, "all", "PopulateSalvageOptions2", scopes, extraTokens, false, "planet");
                check(tPop2.options.contains("defaultLeave:" + expectedBack),
                        "salRuins PopulateSalvageOptions2 label mismatch: " + tPop2.options);

                // Clicking defaultLeave with $leaveGoesToMenu=true hits salRuins_leaveToMenu -> PopulateOptions (not DismissDialog)
                scopes.get("local").set("$option", "defaultLeave");
                DispatchTrace tMenu = runDispatch(
                        rulesCls, "best", "DialogOptionSelected", scopes, extraTokens, false, "planet");
                check(tMenu.events.contains("best:DialogOptionSelected->salRuins_leaveToMenu")
                                && tMenu.events.stream().anyMatch(e -> e.startsWith("all:PopulateOptions->"))
                                && !tMenu.events.contains("dialog:dismiss"),
                        "salRuins_leaveToMenu routing failed: " + tMenu.events);
                check(!scopes.get("local").contains("$leaveGoesToMenu"),
                        "salRuins_leaveToMenu must unset $leaveGoesToMenu");

                // Negative control 1: once $leaveGoesToMenu is unset, defaultLeave dismisses dialog
                scopes.get("local").set("$option", "defaultLeave");
                DispatchTrace tDismiss = runDispatch(
                        rulesCls, "best", "DialogOptionSelected", scopes, extraTokens, false, "planet");
                check(tDismiss.events.contains("best:DialogOptionSelected->defaultLeave")
                                && tDismiss.events.contains("dialog:dismiss"),
                        "defaultLeave fallback negative control failed: " + tDismiss.events);

                // Negative control 2: hostile nearby hits salRuins_hostileNearby
                var hostileScopes = buildScopes(Map.of("$salvageSpecId", "ruins_scattered"), Map.of(), ev);
                DispatchTrace tHostile = runDispatch(
                        rulesCls, "best", "DisableRuinsExploreIfNeeded", hostileScopes, extraTokens, true, "planet");
                check(tHostile.events.contains("best:DisableRuinsExploreIfNeeded->salRuins_hostileNearby")
                                && tHostile.events.contains("enabled:salExplore:false"),
                        "salRuins_hostileNearby negative control failed: " + tHostile.events);
            }

            // 4. All 7 gaOpPlanetRogueAIProject0..6 positive controls + out-of-range negative control
            for (int proj = 0; proj < 7; proj++) {
                String rid = "gaOpPlanetRogueAIProject" + proj;
                ManifestRow mr = byId.get(rid);
                check(mr != null, "Missing manifest row: " + rid);
                List<String> ev = new ArrayList<>();
                var scopes = buildScopes(
                        Map.of("$option", "gaOp_rogueCont", "$gaOp_bizarreProject", proj), Map.of(), ev);
                DispatchTrace t1 = runDispatch(
                        rulesCls, "best", "DialogOptionSelected", scopes, extraTokens, false, null);
                check(t1.events.contains("best:DialogOptionSelected->gaOpPlanetRogueAICont")
                                && t1.events.contains("best:GAOpUpdateBizarreProject->" + rid),
                        rid + " dispatch failed: " + t1.events);

                String assigned = scopes.get("local").getString("$gaOp_bizarreProjectStr");
                check(assigned != null, rid + " did not assign $gaOp_bizarreProjectStr");
                if (isCand) {
                    check(mr.expectedDisplayValue.equals(assigned),
                            rid + " assigned mismatch: " + assigned);
                }

                scopes.get("local").set("$option", "gaOp_rogueCont2");
                DispatchTrace t2 = runDispatch(
                        rulesCls, "best", "DialogOptionSelected", scopes, extraTokens, false, null);
                check(t2.events.contains("best:DialogOptionSelected->gaOpPlanetRogueAICont2"),
                        rid + " Cont2 dispatch failed: " + t2.events);
                check(t2.paragraphs.size() == 1, rid + " Cont2 expected 1 paragraph");
                String rendered = t2.paragraphs.get(0);
                check(!rendered.contains("$gaOp_bizarreProjectStr"),
                        rid + " unreplaced token in rendered paragraph: " + rendered);
                check(rendered.contains(assigned), rid + " rendered paragraph missing assigned string");
                if (isCand) {
                    check(rendered.contains("它正强迫研究人员" + mr.expectedDisplayValue),
                            rid + " candidate splice mismatch: " + rendered);
                    if (proj == 6) {
                        check(!rendered.contains("\\\"")
                                        && rendered.contains("\"看起来它在寻找什么我们不知道的东西。"),
                                "Project6 quote unescape failed: " + rendered);
                    }
                }
            }

            {
                List<String> ev = new ArrayList<>();
                var negScopes = buildScopes(Map.of("$gaOp_bizarreProject", 7), Map.of(), ev);
                DispatchTrace tNeg = runDispatch(
                        rulesCls, "best", "GAOpUpdateBizarreProject", negScopes, extraTokens, false, null);
                check(tNeg.events.equals(List.of("best:GAOpUpdateBizarreProject->none"))
                                && !negScopes.get("local").contains("$gaOp_bizarreProjectStr"),
                        "GAOpUpdateBizarreProject negative control failed: " + tNeg.events);
            }
        }
        System.out.println("  PASS native FireBest/FireAll/SalvageGenFromSeed/Misc.replaceTokensFromMemory suite: 16 approved + negative controls");
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 5,
                "usage: VerifyDisplayAssignmentsRc9Native <stock.csv> <base.csv> <cand.csv> <manifest.tsv> <scratch-dir>");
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
            rows.add(new ManifestRow(
                    cols[0],
                    Integer.parseInt(cols[1]),
                    cols[2],
                    cols[3],
                    cols[4],
                    cols[5],
                    cols[6],
                    cols[7],
                    cols[8],
                    cols[9]));
        }
        check(rows.size() == 16, "Expected 16 manifest rows, got " + rows.size());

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
        runDispatchSuite(stockCsv, candCsv, scratch, rulesCls, rows);

        System.out.println("PASS VerifyDisplayAssignmentsRc9Native: total=10627, approved=16, held=0, stockWarnings="
                + stockRes.warnings.size() + ", newWarnings=0");
    }
}
