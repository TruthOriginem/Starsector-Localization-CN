import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.CargoAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.Option;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.impl.campaign.rulecmd.DismissDialog;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireAll;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.api.ui.LabelAPI;
import com.fs.starfarer.api.util.MutableValue;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.*;
import org.codehaus.janino.JavaSourceClassLoader;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Isolated RC9 native verification for the 20 review_rule_action_or_markup same-source $options keys.
 * Uses RC9's actual Rules CSV merger/loader, FireAll/FireBest, SetTextHighlights/Highlight,
 * DismissDialog, and C text renderer (highlightInLastPara matcher + literal text setter).
 */
public final class Verify20OptionsNative {
    private static final String RULES_REL = "data/campaign/rules.csv";

    private static void check(boolean ok, String msg) {
        if (!ok) throw new AssertionError(msg);
    }

    private static <T> T proxy(Class<T> iface, java.lang.reflect.InvocationHandler h) {
        return iface.cast(Proxy.newProxyInstance(iface.getClassLoader(), new Class<?>[]{iface}, h));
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
        loader.set(null, new JavaSourceClassLoader(Verify20OptionsNative.class.getClassLoader()));
    }

    private static MemoryAPI memory(Map<String, Object> backing) {
        return proxy(MemoryAPI.class, (p, m, a) -> switch (m.getName()) {
            case "get" -> backing.get(a[0]);
            case "set" -> { backing.put((String) a[0], a[1]); yield null; }
            case "getString" -> {
                Object v = backing.get(a[0]);
                yield v == null ? null : String.valueOf(v);
            }
            case "getFloat" -> {
                Object v = backing.get(a[0]);
                yield v instanceof Number n ? n.floatValue() : 0f;
            }
            case "getBoolean" -> {
                Object v = backing.get(a[0]);
                yield v instanceof Boolean b ? b : false;
            }
            case "contains" -> backing.containsKey(a[0]);
            case "is" -> Objects.equals(backing.get(a[0]), a[1]);
            case "unset" -> { backing.remove(a[0]); yield null; }
            case "expire" -> null;
            default -> throw new AssertionError("MemoryAPI." + m.getName());
        });
    }

    private static Map<String, RuleAPI> loadRulesNative(Path csvPath, Path scratchRoot) throws Exception {
        Path isolated = scratchRoot.resolve("isolated-data");
        Files.createDirectories(isolated.resolve(RULES_REL).getParent());
        Files.copy(csvPath, isolated.resolve(RULES_REL), StandardCopyOption.REPLACE_EXISTING);

        var pathsCls = Class.forName("com.fs.util.C");
        Object pathResolver = pathsCls.getMethod("Object").invoke(null);
        pathsCls.getMethod("o00000", String.class, boolean.class, Object.class)
                .invoke(pathResolver, isolated.toString(), false, null);

        var rulesCls = Class.forName("com.fs.starfarer.campaign.rules.Rules");
        org.apache.log4j.Logger.getLogger(rulesCls).setLevel(org.apache.log4j.Level.ERROR);
        rulesCls.getMethod("o00000", String.class, Class.forName("com.fs.starfarer.loading.ResourceLoaderState"))
                .invoke(null, RULES_REL, null);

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
        return byId;
    }

    private static Object getStaticField(Class<?> cls, String name) throws Exception {
        Field f = cls.getDeclaredField(name);
        f.setAccessible(true);
        return f.get(null);
    }

    private static List<String> optionSummary(RuleAPI r) {
        List<String> out = new ArrayList<>();
        for (Option o : r.getOptions()) {
            out.add(o.order + ":" + o.id + ":" + o.text);
        }
        return out;
    }

    private static boolean[] matchRendererHighlights(String body, String... words) throws Exception {
        Class<?> rendererCls = Class.forName("com.fs.starfarer.ui.oO0o").getMethod("getRenderer").getReturnType();
        Object renderer = rendererCls.getConstructor().newInstance();
        Field textField = rendererCls.getDeclaredField("õo0000");
        textField.setAccessible(true);
        textField.set(renderer, body);
        Field maskField = rendererCls.getDeclaredField("if.new");
        maskField.setAccessible(true);
        Method matcher = rendererCls.getMethod("o00000", String[].class);
        matcher.invoke(renderer, (Object) words);
        return (boolean[]) maskField.get(renderer);
    }

    private static String renderTextViaC(String text) throws Exception {
        Class<?> rendererCls = Class.forName("com.fs.starfarer.ui.oO0o").getMethod("getRenderer").getReturnType();
        Object renderer = rendererCls.getConstructor().newInstance();
        Method setText = rendererCls.getMethod("Object", String.class);
        setText.invoke(renderer, text);
        Method getText = rendererCls.getMethod("public");
        return (String) getText.invoke(renderer);
    }

    private static List<String> extractSpans(String body, boolean[] mask) {
        List<String> out = new ArrayList<>();
        if (mask == null) return out;
        for (int i = 0; i < body.length(); ) {
            if (!mask[i]) { i++; continue; }
            int j = i + 1;
            while (j < body.length() && mask[j]) j++;
            out.add(body.substring(i, j));
            i = j;
        }
        return out;
    }

    private static final class ProbeCapture {
        final List<String> paragraphs = new ArrayList<>();
        final List<List<String>> highlightCalls = new ArrayList<>();
        final List<String> addedOptions = new ArrayList<>();
        final List<String> disabledOptions = new ArrayList<>();
        final List<String> tooltipsSet = new ArrayList<>();
        boolean cleared = false;
    }

    private static void setupGlobals(Map<String, RuleAPI> rulesById, ProbeCapture cap, boolean devMode,
                                     Map<String, String> tokenMap) throws Exception {
        var rulesCls = Class.forName("com.fs.starfarer.campaign.rules.Rules");
        var bestM = rulesCls.getMethod("o00000", String.class, String.class, InteractionDialogAPI.class, Map.class);
        var allM = rulesCls.getMethod("Ò00000", String.class, String.class, InteractionDialogAPI.class, Map.class);

        RulesAPI rulesProxy = proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getBestMatching" -> bestM.invoke(null, a);
            case "getAllMatching" -> allM.invoke(null, a);
            case "performTokenReplacement" -> {
                String s = (String) a[1];
                for (var e : tokenMap.entrySet()) {
                    s = s.replace(e.getKey(), e.getValue());
                }
                yield s;
            }
            default -> throw new AssertionError("RulesAPI." + m.getName());
        });

        MutableValue creditsVal = new MutableValue(500000f);
        CargoAPI cargoProxy = proxy(CargoAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCredits" -> creditsVal;
            default -> throw new AssertionError("CargoAPI." + m.getName());
        });
        CampaignFleetAPI fleetProxy = proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCargo" -> cargoProxy;
            default -> throw new AssertionError("CampaignFleetAPI." + m.getName());
        });

        MemoryAPI sectorMem = memory(new HashMap<>());
        Global.setSector(proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getRules" -> rulesProxy;
            case "getPlayerFleet" -> fleetProxy;
            case "getMemoryWithoutUpdate" -> sectorMem;
            default -> throw new AssertionError("SectorAPI." + m.getName());
        }));

        Global.setSettings(proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "isDevMode" -> devMode;
            case "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getColor" -> java.awt.Color.WHITE;
            default -> throw new AssertionError("SettingsAPI." + m.getName());
        }));
    }

    private static InteractionDialogAPI createDialog(ProbeCapture cap) {
        LabelAPI labelProxy = proxy(LabelAPI.class, (p, m, a) -> switch (m.getName()) {
            case "setHighlightColors", "setHighlight" -> null;
            default -> throw new AssertionError("LabelAPI." + m.getName());
        });
        TextPanelAPI textPanel = proxy(TextPanelAPI.class, (p, m, a) -> switch (m.getName()) {
            case "addParagraph" -> { cap.paragraphs.add((String) a[0]); yield null; }
            case "highlightInLastPara" -> {
                String[] arr = (String[]) a[0];
                cap.highlightCalls.add(Arrays.asList(arr));
                yield null;
            }
            case "addPara" -> labelProxy;
            default -> throw new AssertionError("TextPanelAPI." + m.getName());
        });
        OptionPanelAPI optionPanel = proxy(OptionPanelAPI.class, (p, m, a) -> switch (m.getName()) {
            case "clearOptions" -> { cap.cleared = true; cap.addedOptions.clear(); yield null; }
            case "addOption" -> { cap.addedOptions.add(a[1] + "::" + a[0]); yield null; }
            case "setEnabled" -> {
                if (Boolean.FALSE.equals(a[1])) cap.disabledOptions.add(String.valueOf(a[0]));
                yield null;
            }
            case "setTooltip" -> { cap.tooltipsSet.add(a[0] + "::" + a[1]); yield null; }
            case "addOptionTooltipAppender" -> null;
            case "getSavedOptionList" -> List.of();
            case "restoreSavedOptions", "setShortcut" -> null;
            case "hasOption" -> false;
            default -> throw new AssertionError("OptionPanelAPI." + m.getName());
        });
        return proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getTextPanel" -> textPanel;
            case "getOptionPanel" -> optionPanel;
            case "getInteractionTarget" -> null;
            case "dismiss" -> null;
            default -> throw new AssertionError("InteractionDialogAPI." + m.getName());
        });
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 3, "Usage: Verify20OptionsNative <stock.csv> <cand.csv> <scratchDir>");
        Path candCsv = Path.of(args[1]);
        Path scratch = Path.of(args[2]);
        Files.createDirectories(scratch);

        bootParser();
        Global.setSettings(proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "isDevMode", "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getColor" -> java.awt.Color.WHITE;
            default -> throw new AssertionError("SettingsAPI." + m.getName());
        }));

        // 1. Load CAND_CSV natively with RC9 Rules
        Map<String, RuleAPI> rules = loadRulesNative(candCsv, scratch.resolve("cand-load"));
        check(rules.size() == 10627, "Expected 10627 rule IDs, got " + rules.size());
        System.out.println("PASS native Rules load: " + rules.size() + " rule IDs");

        // 2. Verify # comments & trailing newlines in RC9 Rules (and confirm retired rules stay active)
        for (String id : List.of("gaIntro2returnSeb7", "sdtuCadenAgentMacarioLieB", "kpZigguratSel")) {
            RuleAPI r = rules.get(id);
            check(r != null, "Missing rule " + id);
            check("DialogOptionSelected".equals(r.getTrigger()), id + " expected active trigger DialogOptionSelected");
            check(r.getOptions().isEmpty(), id + " expected 0 parsed options due to # comments, got " + optionSummary(r));
            System.out.println("PASS #comment-only active rule " + id + " -> parsed options = []");
        }
        {
            RuleAPI r = rules.get("tOffPatrolOpenCommNotFirstTime");
            check(r.getOptions().size() == 1 && r.getOptions().get(0).id.equals("cutCommLinkNoText")
                    && r.getOptions().get(0).text.equals("继续"),
                    "Unexpected options for tOffPatrolOpenCommNotFirstTime: " + optionSummary(r));
            System.out.println("PASS mixed #comment rule tOffPatrolOpenCommNotFirstTime -> " + optionSummary(r));
        }
        {
            RuleAPI r = rules.get("lppHesperusExcubitorDenied1");
            List<String> ids = r.getOptions().stream().map(o -> o.id).toList();
            check(ids.equals(List.of("lpp_hesperusExcubitorRisk", "lpp_hesperusExcubitorCrime", "lpp_hesperusExcubitorBribe")),
                    "Unexpected options for lppHesperusExcubitorDenied1: " + ids);
            System.out.println("PASS mixed #comment rule lppHesperusExcubitorDenied1 -> parsed 3 active options, skipped #lpp_hesperusExcubitorForce");
        }
        {
            RuleAPI r5572 = rules.get("GAFCSiyavongFikenhildHubB4");
            check(r5572.getOptions().size() == 1 && r5572.getOptions().get(0).id.equals("gaFC_fikenhildSiyavongBaird"),
                    "Unexpected 5572 options: " + optionSummary(r5572));
            RuleAPI r8062 = rules.get("gaTJPlanetContact4response2");
            check(r8062.getOptions().size() == 2 && r8062.getOptions().get(0).id.equals("gaTJ_takeChip")
                    && r8062.getOptions().get(1).id.equals("gaTJ_NN"), "Unexpected 8062 options: " + optionSummary(r8062));
            System.out.println("PASS trailing-newline rules #5572 (1 opt) and #8062 (2 opts) trimmed cleanly by RC9 Rules");
        }

        // 3. Verify #4713 RACA_force devMode=false vs devMode=true + (dev)RACA_override -> DismissDialog("override")
        {
            RuleAPI raca = rules.get("RACA_force");
            check(raca.getOptions().size() == 3, "RACA_force should have 3 parsed options");
            check(raca.getOptions().get(2).id.equals("(dev)RACA_override"), "RACA_force 3rd id");

            ProbeCapture capNoDev = new ProbeCapture();
            setupGlobals(rules, capNoDev, false, Map.of());
            var scopeNoDev = new HashMap<String, MemoryAPI>(Map.of(
                "local", memory(new HashMap<>(Map.of("$option", "RACA_force"))),
                "global", memory(new HashMap<>())
            ));
            check(FireBest.fire(null, createDialog(capNoDev), scopeNoDev, "DialogOptionSelected"), "RACA_force fire (dev=false)");
            check(capNoDev.addedOptions.size() == 2
                    && capNoDev.addedOptions.get(0).startsWith("RACA_confirm::")
                    && capNoDev.addedOptions.get(1).startsWith("RACA_ignore::"),
                    "devMode=false options mismatch: " + capNoDev.addedOptions);

            ProbeCapture capDev = new ProbeCapture();
            setupGlobals(rules, capDev, true, Map.of());
            var scopeDev = new HashMap<String, MemoryAPI>(Map.of(
                "local", memory(new HashMap<>(Map.of("$option", "RACA_force"))),
                "global", memory(new HashMap<>())
            ));
            check(FireBest.fire(null, createDialog(capDev), scopeDev, "DialogOptionSelected"), "RACA_force fire (dev=true)");
            check(capDev.addedOptions.size() >= 3
                    && capDev.addedOptions.get(2).startsWith("(dev)RACA_override::"),
                    "devMode=true options mismatch: " + capDev.addedOptions);

            ProbeCapture capOverride = new ProbeCapture();
            setupGlobals(rules, capOverride, true, Map.of());
            var scopeOverride = new HashMap<String, MemoryAPI>(Map.of(
                "local", memory(new HashMap<>(Map.of("$option", "(dev)RACA_override")))
            ));
            check(FireBest.fire(null, createDialog(capOverride), scopeOverride, "DialogOptionSelected"), "(dev)RACA_override fire");
            check("override".equals(DismissDialog.getDismissParam()), "DismissDialog param mismatch: " + DismissDialog.getDismissParam());
            System.out.println("PASS #4713 RACA_force devMode gating (false->2 opts, true->3+ opts, override->DismissDialog('override'))");
        }

        // 4. Verify #2089 lppHesperusExcubitorDenied1 FireBest LPPCheckCanThreatenExcubitor with SetEnabled/SetTooltip on absent #lpp_hesperusExcubitorForce
        {
            ProbeCapture cap = new ProbeCapture();
            setupGlobals(rules, cap, false, Map.of());
            var scope = new HashMap<String, MemoryAPI>(Map.of(
                "local", memory(new HashMap<>(Map.of("$option", "lpp_hesperusExcubitorDenied1"))),
                "player", memory(new HashMap<>(Map.of("$maxCombatHullSize", 3f))),
                "entity", memory(new HashMap<>())
            ));
            check(FireBest.fire(null, createDialog(cap), scope, "DialogOptionSelected"), "lppHesperusExcubitorDenied1 fire");
            check(cap.addedOptions.size() == 3, "lppHesperusExcubitorDenied1 active options count != 3: " + cap.addedOptions);
            check(cap.disabledOptions.equals(List.of("lpp_hesperusExcubitorForce")), "expected SetEnabled on commented id");
            System.out.println("PASS #2089 lppHesperusExcubitorDenied1: 3 active options added; LPPCheckCanThreatenExcubitor SetEnabled/SetTooltip on absent #lpp_hesperusExcubitorForce is safe no-op");
        }

        // 5. Verify #13109 & #13112 Highlight "50,000" "100k" / Highlight "100k" and payment/receiver logic
        {
            ProbeCapture cap109 = new ProbeCapture();
            setupGlobals(rules, cap109, false, Map.of());
            var scope109 = new HashMap<String, MemoryAPI>(Map.of(
                "local", memory(new HashMap<>(Map.of("$option", "gaDHO_visitElekAltIntroBusiness")))
            ));
            check(FireBest.fire(null, createDialog(cap109), scope109, "DialogOptionSelected"), "13109 fire");
            check(cap109.paragraphs.size() == 1, "13109 paragraph count");
            check(cap109.highlightCalls.equals(List.of(List.of("50,000", "100k"))), "13109 highlight args: " + cap109.highlightCalls);
            String body109 = cap109.paragraphs.get(0);
            List<String> hits109 = extractSpans(body109, matchRendererHighlights(body109, "50,000", "100k"));
            check(hits109.equals(List.of("50,000")), "13109 expected only '50,000' highlighted in $text, got " + hits109);
            check(cap109.addedOptions.size() == 2 && cap109.addedOptions.get(1).equals("gaDHO_visitElekAltIntroBusiness100k::\"不够，要 100,000。\""),
                    "13109 options: " + cap109.addedOptions);

            ProbeCapture cap112 = new ProbeCapture();
            setupGlobals(rules, cap112, false, Map.of());
            var scope112 = new HashMap<String, MemoryAPI>(Map.of(
                "local", memory(new HashMap<>(Map.of("$option", "gaDHO_visitElekAltIntroBusiness100k")))
            ));
            check(FireBest.fire(null, createDialog(cap112), scope112, "DialogOptionSelected"), "13112 fire");
            check(cap112.paragraphs.size() == 1, "13112 paragraph count");
            check(cap112.highlightCalls.equals(List.of(List.of("100k"))), "13112 highlight args: " + cap112.highlightCalls);
            String body112 = cap112.paragraphs.get(0);
            List<String> hits112 = extractSpans(body112, matchRendererHighlights(body112, "100k"));
            check(hits112.isEmpty(), "13112 expected 0 highlight hits in $text for '100k', got " + hits112);
            check(cap112.addedOptions.size() == 2 && cap112.addedOptions.get(1).equals("gaDHO_visitElekAltIntroPiracy::\"100,000，否则我就走人。\""),
                    "13112 options: " + cap112.addedOptions);

            RuleAPI piracy = rules.get("gaDHOvisitElekAltIntroPiracy");
            RuleAPI pay50k = rules.get("gaDHOvisitElekAltPayment50k");
            RuleAPI pay75k = rules.get("gaDHOvisitElekAltPayment75k");
            check(piracy != null && piracy.getScriptCopy().size() == 4, "13112 receiver gaDHOvisitElekAltIntroPiracy altered");
            check(pay50k != null && pay50k.getScriptCopy().size() == 4, "gaDHOvisitElekAltPayment50k altered");
            check(pay75k != null && pay75k.getScriptCopy().size() == 4, "gaDHOvisitElekAltPayment75k altered");

            String dirtyBtn = renderTextViaC("\"不够，要 100,000}。\"");
            String cleanBtn109 = renderTextViaC("\"不够，要 100,000。\"");
            String cleanBtn112 = renderTextViaC("\"100,000，否则我就走人。\"");
            check(dirtyBtn.contains("}") && !cleanBtn109.contains("}") && !cleanBtn112.contains("}"), "C renderer brace check");
            System.out.println("PASS #13109 & #13112: Highlight '100k' calls TextPanelAPI.highlightInLastPara ONLY (13109 hits ['50,000'] in $text, 13112 hits [] in $text); OptionPanelAPI unaffected; receivers/payment intact; C renderer renders stray '}' literally unless cleaned");
        }

        // 6. Verify #2634, #7371, #7374, #11610 highlight isolation too
        {
            ProbeCapture cap7371 = new ProbeCapture();
            setupGlobals(rules, cap7371, false, Map.of("$player.creditsStrC", "500,000¢"));
            var scope7371 = new HashMap<String, MemoryAPI>(Map.of(
                "local", memory(new HashMap<>(Map.of("$option", "aseb_scholarShipPitch"))),
                "player", memory(new HashMap<>(Map.of("$credits", 500000f, "$creditsStrC", "500,000¢"))),
                "entity", memory(new HashMap<>())
            ));
            check(FireBest.fire(null, createDialog(cap7371), scope7371, "DialogOptionSelected"), "7371 fire");
            check(cap7371.highlightCalls.equals(List.of(List.of("100,000", "500,000¢"))), "7371 highlight calls: " + cap7371.highlightCalls);
            check(cap7371.addedOptions.size() == 4, "7371 options count");

            ProbeCapture cap11610 = new ProbeCapture();
            setupGlobals(rules, cap11610, false, Map.of());
            var scope11610 = new HashMap<String, MemoryAPI>(Map.of(
                "local", memory(new HashMap<>()),
                "player", memory(new HashMap<>()),
                "entity", memory(new HashMap<>())
            ));
            RuleAPI r11610 = rules.get("PLDealArgumentsHannanNanoforge");
            check(r11610.getScriptCopy().size() == 1, "11610 script count");
            r11610.runScript(createDialog(cap11610), scope11610);
            check(cap11610.paragraphs.isEmpty() && cap11610.highlightCalls.equals(List.of(List.of("pristine nanoforge"))),
                    "11610 highlight calls: " + cap11610.highlightCalls);

            ProbeCapture cap7374 = new ProbeCapture();
            setupGlobals(rules, cap7374, false, Map.of("$player.creditsStrC", "500,000¢"));
            var scope7374 = new HashMap<String, MemoryAPI>(Map.of(
                "local", memory(new HashMap<>(Map.of("$option", "aseb_scholarShipPitch", "$gotFirstScholarshipPitch", true))),
                "player", memory(new HashMap<>(Map.of("$credits", 500000f, "$creditsStrC", "500,000¢"))),
                "entity", memory(new HashMap<>())
            ));
            check(FireBest.fire(null, createDialog(cap7374), scope7374, "DialogOptionSelected"), "7374 fire");
            check(cap7374.highlightCalls.equals(List.of(List.of("100,000", "500,000¢"))), "7374 highlight calls: " + cap7374.highlightCalls);
            check(cap7374.addedOptions.size() == 4, "7374 options count");
            System.out.println("PASS #7371, #7374, #11610: Highlight only invokes TextPanelAPI.highlightInLastPara, never OptionPanelAPI");

            ProbeCapture cap2634 = new ProbeCapture();
            setupGlobals(rules, cap2634, false, Map.of("$player.creditsStrC", "500,000¢"));
            var scope2634 = new HashMap<String, MemoryAPI>(Map.of(
                "local", memory(new HashMap<>(Map.of("$option", "lke_askMazalotBar2"))),
                "player", memory(new HashMap<>(Map.of("$creditsStrC", "500,000¢"))),
                "entity", memory(new HashMap<>())
            ));
            check(FireBest.fire(null, createDialog(cap2634), scope2634, "DialogOptionSelected"), "2634 fire");
            check(cap2634.addedOptions.size() == 3, "2634 options count");
            check(cap2634.highlightCalls.equals(List.of(List.of("3,000"), List.of("1,000"), List.of("500,000¢"))),
                    "2634 highlight calls: " + cap2634.highlightCalls);

            ProbeCapture cap2645 = new ProbeCapture();
            setupGlobals(rules, cap2645, false, Map.of());
            var scope2645 = new HashMap<String, MemoryAPI>(Map.of(
                "local", memory(new HashMap<>()),
                "player", memory(new HashMap<>()),
                "entity", memory(new HashMap<>())
            ));
            check(FireAll.fire(null, createDialog(cap2645), scope2645, "LKEMazBarAgentOpts"), "2645 FireAll");
            check(cap2645.highlightCalls.equals(List.of(List.of("6,000"))), "2645 highlight calls: " + cap2645.highlightCalls);
            check(cap2645.addedOptions.stream().anyMatch(s -> s.startsWith("lke_mazBarAgentRespBribe::")),
                    "2645 option added");
            System.out.println("PASS #2634 & #2645: SetTextHighlights only invokes TextPanelAPI.highlightInLastPara, never OptionPanelAPI");
        }

        System.out.println("ALL NATIVE PROBES PASSED");
    }
}
