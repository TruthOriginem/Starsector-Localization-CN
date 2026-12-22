import com.fs.starfarer.api.FactoryAPI;
import com.fs.starfarer.api.GameState;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.SoundPlayerAPI;
import com.fs.starfarer.api.campaign.CampaignClockAPI;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.CargoAPI;
import com.fs.starfarer.api.campaign.CharacterDataAPI;
import com.fs.starfarer.api.campaign.CommDirectoryAPI;
import com.fs.starfarer.api.campaign.FactionAPI;
import com.fs.starfarer.api.campaign.FleetDataAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.InteractionDialogPlugin;
import com.fs.starfarer.api.campaign.LocationAPI;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.ReputationActionResponsePlugin.ReputationAdjustmentResult;
import com.fs.starfarer.api.campaign.RuleBasedDialog;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.StarSystemAPI;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.VisualPanelAPI;
import com.fs.starfarer.api.campaign.econ.CommoditySpecAPI;
import com.fs.starfarer.api.campaign.econ.EconomyAPI;
import com.fs.starfarer.api.campaign.econ.MarketAPI;
import com.fs.starfarer.api.campaign.listeners.ListenerManagerAPI;
import com.fs.starfarer.api.campaign.rules.ExpressionAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.characters.ImportantPeopleAPI;
import com.fs.starfarer.api.characters.MutableCharacterStatsAPI;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.combat.ShipVariantAPI;
import com.fs.starfarer.api.combat.StatBonus;
import com.fs.starfarer.api.fleet.FleetMemberAPI;
import com.fs.starfarer.api.impl.campaign.FleetInteractionDialogPluginImpl;
import com.fs.starfarer.api.impl.campaign.intel.bar.events.BarEventManager;
import com.fs.starfarer.api.impl.campaign.rulecmd.CallEvent;
import com.fs.starfarer.api.util.Misc;
import com.fs.starfarer.api.util.MutableValue;
import com.fs.starfarer.api.util.RuleException;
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
 * Isolated RC9 native verification for the B2 54-key AddText paragraph group
 * (51 migrated + 3 held). Never executed or packaged by the project build.
 */
public final class VerifyAddTextParagraphsNative {
    private static final String RULES_REL = "data/campaign/rules.csv";
    private static final Class<?> RENDERER;
    private static final Method MATCHER;

    static {
        try {
            RENDERER = Class.forName("com.fs.starfarer.ui.oO0o").getMethod("getRenderer").getReturnType();
            MATCHER = RENDERER.getMethod("o00000", String[].class);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    private record RuleSpec(String rid, boolean held, int expectedChangedAddText) {}

    private record Scenario(
            String label,
            String rid,
            int expectedChangedParas,
            boolean held,
            List<String> expectedHighlights
    ) {}

    private record ParagraphCapture(String text, Color color) {}

    private static void check(boolean ok, String msg) {
        if (!ok) throw new AssertionError(msg);
    }

    private static <T> T proxy(Class<T> iface, java.lang.reflect.InvocationHandler h) {
        return iface.cast(Proxy.newProxyInstance(iface.getClassLoader(), new Class<?>[]{iface}, h));
    }

    static List<String> highlightSpans(String body, String[] words) throws Exception {
        var renderer = RENDERER.getConstructor().newInstance();
        var textField = RENDERER.getDeclaredField("õo0000");
        textField.setAccessible(true);
        textField.set(renderer, body);
        var maskField = RENDERER.getDeclaredField("if.new");
        maskField.setAccessible(true);
        maskField.set(renderer, new boolean[body.length()]);
        MATCHER.invoke(renderer, new Object[]{words});
        boolean[] mask = (boolean[]) maskField.get(renderer);
        var spans = new ArrayList<String>();
        int start = -1;
        for (int i = 0; i <= body.length(); i++) {
            boolean on = i < body.length() && mask[i];
            if (on && start < 0) start = i;
            if (!on && start >= 0) {
                spans.add(body.substring(start, i));
                start = -1;
            }
        }
        return spans;
    }

    static void bootParser() throws Exception {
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
        loader.set(null, new JavaSourceClassLoader(VerifyAddTextParagraphsNative.class.getClassLoader()));
        Global.setSettings(proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCurrentState" -> GameState.CAMPAIGN;
            case "isDevMode" -> false;
            case "isInGame" -> false;
            case "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt", "getCodeFor" -> 1;
            case "getBonusXP" -> 0f;
            case "getColor" -> switch ((String) a[0]) {
                case "buttonShortcut", "highlight" -> new Color(0x112233);
                case "textFriendColor" -> new Color(0x223344);
                case "negativeHighlightColor", "bad" -> new Color(0x445566);
                case "buttonText" -> new Color(0x556677);
                case "textEnemyColor" -> new Color(0x772211);
                default -> new Color(((String) a[0]).hashCode());
            };
            case "getHighlightColor" -> new Color(0x112233);
            case "getNegativeHighlightColor" -> new Color(0x445566);
            case "getPositiveHighlightColor" -> new Color(0x223344);
            case "getSpriteName" -> "graphics/portraits/" + a[0] + "_" + a[1] + ".png";
            case "getSprite" -> proxy(com.fs.starfarer.api.graphics.SpriteAPI.class, (sp, sm, sa) -> switch (sm.getName()) {
                case "getWidth", "getHeight" -> 64f;
                default -> null;
            });
            case "fileExistsInCommon" -> false;
            case "writeJSONToCommon" -> null;
            default -> null;
        }));
    }

    private static Object getStaticField(Class<?> cls, String name) throws Exception {
        Field f = cls.getDeclaredField(name);
        f.setAccessible(true);
        return f.get(null);
    }

    static final class LoadResult {
        final Map<String, RuleAPI> byId;
        final List<String> warnings;

        LoadResult(Map<String, RuleAPI> byId, List<String> warnings) {
            this.byId = byId;
            this.warnings = warnings;
        }
    }

    static LoadResult loadRulesNative(Path csvPath, Path scratchRoot) throws Exception {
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

    private static List<String> tokenSummary(List<Misc.Token> tokens) {
        if (tokens == null) return List.of();
        List<String> out = new ArrayList<>();
        for (Misc.Token t : tokens) {
            out.add(t.type + ":" + t.string);
        }
        return out;
    }

    static String exprSignature(Object exprObj, boolean maskFirstAddTextLiteral) throws Exception {
        Class<?> aCls = exprObj.getClass();
        String cmdClass = (String) aCls.getMethod("getCommandClass").invoke(exprObj);
        Object opEnum = aCls.getMethod("getOperatorEnum").invoke(exprObj);
        Misc.Token first = (Misc.Token) aCls.getMethod("getFirst").invoke(exprObj);
        Misc.Token second = (Misc.Token) aCls.getMethod("getSecond").invoke(exprObj);
        @SuppressWarnings("unchecked")
        List<Misc.Token> params = (List<Misc.Token>) aCls.getMethod("getCommandParams").invoke(exprObj);
        String rawStr = (String) aCls.getMethod("getString").invoke(exprObj);

        if ("com.fs.starfarer.api.impl.campaign.rulecmd.AddText".equals(cmdClass)) {
            check(params != null && (params.size() == 1 || params.size() == 2),
                    "Unexpected AddText param count: " + rawStr);
            check(params.get(0).isLiteral(), "AddText param[0] must be LITERAL: " + rawStr);
            String colorToken = params.size() == 2 ? (params.get(1).type + ":" + params.get(1).string) : "<none>";
            String textPart = maskFirstAddTextLiteral ? "<TEXT>" : params.get(0).string;
            return "CMD[" + cmdClass + "|op=" + opEnum + "|p0Type=" + params.get(0).type
                    + "|text=" + textPart + "|color=" + colorToken + "]";
        }
        return "EXPR[raw=" + rawStr + "|cmd=" + cmdClass + "|op=" + opEnum
                + "|first=" + (first == null ? "null" : first.type + ":" + first.string)
                + "|second=" + (second == null ? "null" : second.type + ":" + second.string)
                + "|params=" + tokenSummary(params) + "]";
    }

    private static MemoryAPI newNativeMemory() throws Exception {
        Class<?> memCls = Class.forName("com.fs.starfarer.campaign.rules.Memory");
        return (MemoryAPI) memCls.getConstructor().newInstance();
    }

    private static Map<String, Object> readMemorySnapshot(MemoryAPI mem) {
        Map<String, Object> snap = new TreeMap<>();
        List<String> keys = new ArrayList<>(mem.getKeys());
        Collections.sort(keys);
        for (String k : keys) {
            Object v = mem.get(k);
            if (v instanceof BarEventManager) {
                snap.put(k, "<BarEventManager>");
            } else if (v instanceof CallEvent.CallableEvent) {
                snap.put(k, "<CallableEvent>");
            } else if (v != null && v.getClass().getName().endsWith("$TempData")) {
                snap.put(k, "<" + v.getClass().getSimpleName() + ">");
            } else {
                snap.put(k, v);
            }
        }
        return snap;
    }

    private static String colorTag(Color c) {
        if (c == null) return "null";
        if (c.equals(new Color(0x112233))) return "highlight";
        if (c.equals(new Color(0x445566))) return "bad";
        if (c.equals(new Color(0x223344))) return "posHighlight";
        if (c.equals(new Color(0x556677))) return "buttonText";
        if (c.equals(new Color(0x772211))) return "textEnemyColor";
        return "rgb:" + Integer.toHexString(c.getRGB());
    }

    private static PersonAPI mockPerson(String pid) {
        MemoryAPI personMem;
        try {
            personMem = newNativeMemory();
        } catch (Exception e) {
            throw new RuntimeException(e);
        }
        return proxy(PersonAPI.class, (pp, pm, pa) -> switch (pm.getName()) {
            case "getId" -> pid;
            case "getNameString" -> "Person:" + pid;
            case "getFaction" -> mockFaction("independent");
            case "getMemoryWithoutUpdate" -> personMem;
            default -> throw new AssertionError("PersonAPI(" + pid + ")." + pm.getName());
        });
    }

    private static FactionAPI mockFaction(String fid) {
        return proxy(FactionAPI.class, (fp, fm, fa) -> switch (fm.getName()) {
            case "getId" -> fid;
            case "getColor", "getBaseUIColor" -> new Color(fid.hashCode());
            case "getCustomBoolean" -> false;
            case "isPlayerFaction" -> "player".equals(fid);
            case "pickShip" -> List.of();
            case "getFleetTypeName" -> String.valueOf(fa[0]);
            case "getDisplayName", "getDisplayNameWithArticle" -> "Faction:" + fid;
            case "getBarSound" -> null;
            default -> throw new AssertionError("FactionAPI(" + fid + ")." + fm.getName());
        });
    }

    private static List<String> executeScenarioTrace(
            Scenario sc,
            RuleAPI rule,
            Map<String, RuleAPI> allRules,
            boolean maskAllDisplayText,
            boolean maskRuleAddTextOnly,
            List<ParagraphCapture> capturedAddTexts,
            List<String> capturedHighlightSpans
    ) throws Exception {
        List<String> events = new ArrayList<>();
        String rid = sc.rid;

        MemoryAPI globalMem = newNativeMemory();
        MemoryAPI playerMem = newNativeMemory();
        MemoryAPI entityMem = newNativeMemory();
        MemoryAPI marketMem = newNativeMemory();
        MemoryAPI localMem = newNativeMemory();

        playerMem.set("$name", "Tester");
        playerMem.set("$creditsStr", "12,345");
        playerMem.set("$creditsStrC", "12,345¢");
        localMem.set("$faction", "Tri-Tachyon");
        localMem.set("$faction.id", "tritachyon");
        localMem.set("$faction.baseColor", new Color(0xABCDEF));
        localMem.set("$otherShipOrFleet", "舰队");
        localMem.set("$otherFleetName", "巡逻队");
        localMem.set("$personName", "TestPerson");
        localMem.set("$personFaction.id", "independent");
        localMem.set("$heOrShe", "he");
        localMem.set("$HeOrShe", "He");
        localMem.set("$hisOrHer", "his");
        localMem.set("$entityName", "Kanta's Den");
        localMem.set("$shipOrFleet", "舰队");
        localMem.set("$marketName", "Chicomoztoc");

        switch (rid) {
            case "LPTitheCheck" -> {
                localMem.set("$faction.id", "luddic_path");
                localMem.set("$faction", "卢德左径");
            }
            case "mpm_handOverOptionSel" -> {
                localMem.set("$mpm_quantity", "50");
                localMem.set("$mpm_commodityName", "补给");
                entityMem.set("$mpm_eventRef", (CallEvent.CallableEvent) (r, d, p, mm) -> {
                    events.add("CALL_EVENT:mpm_eventRef:" + p.stream().map(t -> t.string).toList());
                    return true;
                });
            }
            case "ise_offerBribeAmountSel" -> {
                localMem.set("$ise_bribeAmount", 5000);
                localMem.set("$ise_bribeAmountDGS", "5,000");
                entityMem.set("$ise_eventRef", (CallEvent.CallableEvent) (r, d, p, mm) -> {
                    events.add("CALL_EVENT:ise_eventRef:" + p.stream().map(t -> t.string).toList());
                    return true;
                });
            }
            case "igr_offerBribeAmountSel" -> {
                localMem.set("$igr_bribeAmount", 5000);
                localMem.set("$igr_bribeAmountDGS", "5,000");
                entityMem.set("$igr_eventRef", (CallEvent.CallableEvent) (r, d, p, mm) -> {
                    events.add("CALL_EVENT:igr_eventRef:" + p.stream().map(t -> t.string).toList());
                    return true;
                });
            }
            case "dstr_openComms", "dstr_openCommsLuddic", "dstr_openCommsRepeat" -> {
                entityMem.set("$distressFuel", "250");
                entityMem.set("$distressCredits", "15,000");
                entityMem.set("$ne_eventRef", (CallEvent.CallableEvent) (r, d, p, mm) -> {
                    events.add("CALL_EVENT:ne_eventRef:" + p.stream().map(t -> t.string).toList());
                    return true;
                });
            }
            case "dstr_scaredSel" -> {
                entityMem.set("$ne_eventRef", (CallEvent.CallableEvent) (r, d, p, mm) -> {
                    events.add("CALL_EVENT:ne_eventRef:" + p.stream().map(t -> t.string).toList());
                    return true;
                });
            }
            case "gaIntro2returnElekReward" -> {
                localMem.set("$gaIntro2_credits", 10000);
                globalMem.set("$gaIntro2_ref", (CallEvent.CallableEvent) (r, d, p, mm) -> {
                    events.add("CALL:gaIntro2_ref:" + p.stream().map(t -> t.string).toList());
                    return true;
                });
            }
            case "LOCRLFmissionFound" -> {
                globalMem.set("$locrlf_ref", (CallEvent.CallableEvent) (r, d, p, mm) -> {
                    events.add("CALL:locrlf_ref:" + p.stream().map(t -> t.string).toList());
                    return true;
                });
            }
            case "ttli_noRepaymentMessage", "ttli_noRepaymentMessageMajor" -> {
                globalMem.set("$ttli_unpaidEventRef", (CallEvent.CallableEvent) (r, d, p, mm) -> {
                    events.add("CALL_EVENT:ttli_unpaidEventRef:" + p.stream().map(t -> t.string).toList());
                    return true;
                });
            }
            case "ome_askHireSelMerc" -> {
                localMem.set("$mercContractDurStr", "365");
                localMem.set("$ome_hiringBonus", "5,000");
                localMem.set("$ome_salary", "1,500");
            }
            case "psi_disableIfCanNotPay" -> {
                localMem.set("$psi_credits", "10,000¢");
                localMem.set("$psi_playerCredits", "5,000¢");
            }
            default -> {}
        }

        Map<String, MemoryAPI> memoryMap = new LinkedHashMap<>();
        memoryMap.put("global", globalMem);
        memoryMap.put("player", playerMem);
        memoryMap.put("entity", entityMem);
        memoryMap.put("market", marketMem);
        memoryMap.put("local", localMem);

        var rulesCls = Class.forName("com.fs.starfarer.campaign.rules.Rules");
        var bestM = rulesCls.getMethod("o00000", String.class, String.class, InteractionDialogAPI.class, Map.class);
        var allM = rulesCls.getMethod("Ò00000", String.class, String.class, InteractionDialogAPI.class, Map.class);

        RulesAPI rulesProxy = proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getBestMatching" -> {
                String trig = (String) a[1];
                RuleAPI matched = (RuleAPI) bestM.invoke(null, a[0], a[1], a[2], a[3]);
                events.add("FIRE_BEST:" + trig + ":" + (matched == null ? "null" : matched.getId()));
                yield matched;
            }
            case "getAllMatching" -> {
                String trig = (String) a[1];
                @SuppressWarnings("unchecked")
                List<RuleAPI> matched = (List<RuleAPI>) allM.invoke(null, a[0], a[1], a[2], a[3]);
                List<String> matchedIds = matched.stream().map(RuleAPI::getId).toList();
                events.add("FIRE_ALL_MATCHED:" + trig + ":" + matchedIds);
                yield matched;
            }
            case "getRuleById" -> allRules.get(a[0]);
            case "performTokenReplacement" -> {
                @SuppressWarnings("unchecked")
                Map<String, MemoryAPI> mm = (Map<String, MemoryAPI>) a[3];
                yield Misc.replaceTokensFromMemory((String) a[1], mm);
            }
            default -> throw new AssertionError("RulesAPI." + m.getName());
        });

        final String[] lastPara = {""};
        final boolean[] inSmallFont = {false};
        TextPanelAPI textPanel = proxy(TextPanelAPI.class, (p, m, a) -> switch (m.getName()) {
            case "clear" -> { events.add("TEXT_CLEAR"); lastPara[0] = ""; yield null; }
            case "setFontSmallInsignia" -> { inSmallFont[0] = true; events.add("FONT_SMALL"); yield null; }
            case "setFontInsignia" -> { inSmallFont[0] = false; events.add("FONT_NORMAL"); yield null; }
            case "highlightInLastPara" -> {
                String[] words = null;
                if (a.length == 2 && a[1] instanceof String[] arr) {
                    words = arr;
                } else if (a.length == 1 && a[0] instanceof String[] arr) {
                    words = arr;
                }
                if (words != null) {
                    List<String> spans = highlightSpans(lastPara[0], words);
                    if (!inSmallFont[0]) {
                        capturedHighlightSpans.addAll(spans);
                    }
                    events.add(
                            maskAllDisplayText
                                    ? "HIGHLIGHT_LAST_PARA:args=" + words.length
                                    : "HIGHLIGHT_LAST_PARA:spans=" + spans);
                }
                yield null;
            }
            case "setHighlightColorsInLastPara" -> {
                Color[] cols = (Color[]) a[0];
                List<String> tags = Arrays.stream(cols).map(VerifyAddTextParagraphsNative::colorTag).toList();
                events.add("HIGHLIGHT_COLORS:" + tags);
                yield null;
            }
            case "addParagraph" -> {
                String txt = (String) a[0];
                Color col = a.length >= 2 ? (Color) a[1] : null;
                lastPara[0] = txt;
                if (!inSmallFont[0]) {
                    capturedAddTexts.add(new ParagraphCapture(txt, col));
                }
                boolean mask = maskAllDisplayText || (maskRuleAddTextOnly && !inSmallFont[0] && !sc.held);
                events.add("ADD_PARA:" + colorTag(col) + ":" + (mask ? "<TEXT>" : txt));
                yield null;
            }
            default -> throw new AssertionError("TextPanelAPI." + m.getName());
        });

        OptionPanelAPI optionPanel = proxy(OptionPanelAPI.class, (p, m, a) -> switch (m.getName()) {
            case "clearOptions" -> { events.add("CLEAR_OPTIONS"); yield null; }
            case "addOption" -> {
                events.add("ADD_OPTION:" + a[1]);
                yield null;
            }
            case "setEnabled" -> { events.add("SET_ENABLED:" + a[0] + ":" + a[1]); yield null; }
            case "setShortcut" -> { events.add("SET_SHORTCUT:" + a[0] + ":" + a[1]); yield null; }
            case "setTooltip" -> { events.add("SET_TOOLTIP:" + a[0]); yield null; }
            case "addOptionTooltipAppender" -> { events.add("TOOLTIP_APPENDER:" + a[0]); yield null; }
            default -> throw new AssertionError("OptionPanelAPI." + m.getName());
        });

        VisualPanelAPI visualPanel = proxy(VisualPanelAPI.class, (p, m, a) -> {
            events.add("VISUAL:" + m.getName());
            return null;
        });

        CommDirectoryAPI commDir = proxy(CommDirectoryAPI.class, (p, m, a) -> {
            throw new AssertionError("CommDirectoryAPI." + m.getName());
        });

        MarketAPI mockMarket = proxy(MarketAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCommDirectory" -> commDir;
            case "getPlanetEntity" -> null;
            case "getId" -> "kantas_den";
            case "getName" -> "Kanta's Den";
            case "getFactionId" -> "independent";
            case "getFaction" -> mockFaction("independent");
            case "getSize" -> 5;
            case "isHidden", "isPlayerOwned" -> false;
            case "getMemoryWithoutUpdate" -> marketMem;
            default -> throw new AssertionError("MarketAPI." + m.getName());
        });

        PersonAPI activePerson = mockPerson("active_person");

        ImportantPeopleAPI importantPeople = proxy(ImportantPeopleAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getPerson" -> mockPerson((String) a[0]);
            case "getData" -> {
                String pid = (String) a[0];
                yield proxy(ImportantPeopleAPI.PersonDataAPI.class, (dp, dm, da) -> switch (dm.getName()) {
                    case "getPerson" -> mockPerson(pid);
                    default -> null;
                });
            }
            default -> throw new AssertionError("ImportantPeopleAPI." + m.getName());
        });

        MutableCharacterStatsAPI playerStats = proxy(MutableCharacterStatsAPI.class, (p, m, a) -> {
            throw new AssertionError("MutableCharacterStatsAPI." + m.getName());
        });

        MutableValue credits = new MutableValue(50000f);
        CargoAPI playerCargo = proxy(CargoAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCredits" -> credits;
            default -> throw new AssertionError("CargoAPI." + m.getName());
        });

        FleetDataAPI playerFleetData = proxy(FleetDataAPI.class, (fp, fm, fa) -> switch (fm.getName()) {
            case "getOfficersCopy", "getMembersListCopy" -> List.of();
            default -> null;
        });

        CampaignFleetAPI playerFleet = proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCargo" -> playerCargo;
            case "getFleetData" -> playerFleetData;
            case "getMemoryWithoutUpdate" -> newNativeMemory();
            case "getBattle" -> null;
            case "getNameWithFactionKeepCase" -> "Player Fleet";
            case "isValidPlayerFleet" -> true;
            case "getLocation" -> new Vector2f(0f, 0f);
            default -> throw new AssertionError("PlayerFleetAPI." + m.getName());
        });

        SectorEntityToken targetEntity = (SectorEntityToken) Proxy.newProxyInstance(
                CampaignFleetAPI.class.getClassLoader(),
                new Class<?>[]{CampaignFleetAPI.class},
                (p, m, a) -> switch (m.getName()) {
                    case "getMemoryWithoutUpdate" -> entityMem;
                    case "getCustomInteractionDialogImageVisual" -> null;
                    case "getMarket" -> mockMarket;
                    case "getFaction" -> mockFaction("tritachyon");
                    case "getActivePerson" -> activePerson;
                    case "setActivePerson" -> {
                        events.add("SET_ACTIVE_PERSON:" + (a[0] == null ? "null" : ((PersonAPI) a[0]).getId()));
                        yield null;
                    }
                    case "getContainingLocation" -> null;
                    case "getBattle" -> null;
                    case "getNameWithFactionKeepCase" -> "Target Fleet";
                    case "getAI" -> null;
                    case "getLocation" -> new Vector2f(100f, 100f);
                    case "isHostileTo" -> false;
                    case "clearAssignments" -> { events.add("FLEET_CLEAR_ASSIGNMENTS"); yield null; }
                    case "removeScriptsOfClass" -> { events.add("FLEET_REMOVE_SCRIPTS"); yield null; }
                    case "addAssignment" -> { events.add("FLEET_ADD_ASSIGNMENT:" + a[0]); yield null; }
                    case "hasTag" -> false;
                    case "addTag" -> { events.add("ENTITY_ADD_TAG:" + a[0]); yield null; }
                    default -> throw new AssertionError("CampaignFleetAPI." + m.getName());
                });

        CharacterDataAPI charData = proxy(CharacterDataAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getMemoryWithoutUpdate" -> playerMem;
            default -> throw new AssertionError("CharacterDataAPI." + m.getName());
        });

        CampaignClockAPI clock = proxy(CampaignClockAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getTimestamp" -> 123456L;
            default -> throw new AssertionError("CampaignClockAPI." + m.getName());
        });

        ListenerManagerAPI listenerMgr = proxy(ListenerManagerAPI.class, (p, m, a) -> null);
        com.fs.starfarer.api.campaign.comm.IntelManagerAPI intelMgr = proxy(
                com.fs.starfarer.api.campaign.comm.IntelManagerAPI.class,
                (p, m, a) -> switch (m.getName()) {
                    case "getIntel" -> List.of();
                    case "hasIntelOfClass", "hasIntel" -> false;
                    default -> null;
                });
        EconomyAPI economy = proxy(EconomyAPI.class, (p, m, a) -> null);
        SoundPlayerAPI soundPlayer = proxy(SoundPlayerAPI.class, (p, m, a) -> null);
        LocationAPI hyperspace = proxy(LocationAPI.class, (p, m, a) -> null);
        FactoryAPI factoryProxy = proxy(FactoryAPI.class, (p, m, a) -> null);

        for (Field f : Global.class.getDeclaredFields()) {
            if (f.getType().equals(FactoryAPI.class)) {
                f.setAccessible(true);
                f.set(null, factoryProxy);
            } else if (f.getType().equals(SoundPlayerAPI.class)) {
                f.setAccessible(true);
                f.set(null, soundPlayer);
            }
        }

        SectorAPI sector = proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getRules" -> rulesProxy;
            case "getImportantPeople" -> importantPeople;
            case "getPlayerFleet" -> playerFleet;
            case "getPlayerStats" -> playerStats;
            case "getPlayerFaction" -> mockFaction("player");
            case "getCharacterData" -> charData;
            case "getHyperspace" -> hyperspace;
            case "getPlayerMemoryWithoutUpdate" -> playerMem;
            case "getMemoryWithoutUpdate" -> globalMem;
            case "getClock" -> clock;
            case "getListenerManager" -> listenerMgr;
            case "getIntelManager" -> intelMgr;
            case "getEconomy" -> economy;
            case "getFaction" -> mockFaction((String) a[0]);
            case "isExtMode", "hasTransientScript" -> false;
            case "addTransientScript" -> { events.add("ADD_TRANSIENT_SCRIPT"); yield null; }
            case "adjustPlayerReputation" -> {
                events.add("ADJUST_REP:" + a[0].getClass().getSimpleName());
                yield new ReputationAdjustmentResult(0.1f);
            }
            default -> throw new AssertionError("SectorAPI." + m.getName());
        });
        Global.setSector(sector);

        InteractionDialogPlugin plugin = (InteractionDialogPlugin) Proxy.newProxyInstance(
                RuleBasedDialog.class.getClassLoader(),
                new Class<?>[]{InteractionDialogPlugin.class, RuleBasedDialog.class},
                (p, m, a) -> {
                    events.add("PLUGIN:" + m.getName());
                    return null;
                });

        InteractionDialogAPI dialog = proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getTextPanel" -> textPanel;
            case "getOptionPanel" -> optionPanel;
            case "getVisualPanel" -> visualPanel;
            case "getInteractionTarget" -> targetEntity;
            case "getPlugin" -> plugin;
            case "setPromptText" -> null;
            default -> throw new AssertionError("InteractionDialogAPI." + m.getName());
        });

        FleetInteractionDialogPluginImpl.inConversation = true;
        rule.runScript(dialog, memoryMap);
        events.add("CREDITS_AFTER:" + (int) credits.get());
        events.add("IN_CONVERSATION_AFTER:" + FleetInteractionDialogPluginImpl.inConversation);
        events.add("MEM_GLOBAL:" + readMemorySnapshot(globalMem));
        events.add("MEM_PLAYER:" + readMemorySnapshot(playerMem));
        events.add("MEM_ENTITY:" + readMemorySnapshot(entityMem));
        events.add("MEM_MARKET:" + readMemorySnapshot(marketMem));
        events.add("MEM_LOCAL:" + readMemorySnapshot(localMem));
        return events;
    }

    private static void verifyAllAddTextCommands(Path tsvPath) throws Exception {
        var exprCls = Class.forName("com.fs.starfarer.campaign.rules.A");
        var ctor = exprCls.getConstructor(String.class);
        var paramsM = exprCls.getMethod("getCommandParams");
        var cmdM = exprCls.getMethod("getCommandClass");
        var addText = new com.fs.starfarer.api.impl.campaign.rulecmd.AddText();

        MemoryAPI localMem = newNativeMemory();
        localMem.set("$faction.baseColor", new Color(0xABCDEF));
        Map<String, MemoryAPI> memMap = Map.of("local", localMem);

        List<ParagraphCapture> output = new ArrayList<>();
        TextPanelAPI panel = proxy(TextPanelAPI.class, (p, m, a) -> {
            if ("addParagraph".equals(m.getName())) {
                output.add(new ParagraphCapture((String) a[0], a.length == 2 ? (Color) a[1] : null));
                return null;
            }
            throw new AssertionError("Unexpected TextPanelAPI." + m.getName());
        });
        RulesAPI rawRules = proxy(RulesAPI.class, (p, m, a) -> {
            if ("performTokenReplacement".equals(m.getName())) {
                return a[1];
            }
            throw new AssertionError("Unexpected RulesAPI." + m.getName());
        });
        Global.setSector(proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getRules" -> rawRules;
            case "getFaction" -> mockFaction((String) a[0]);
            default -> throw new AssertionError("Unexpected SectorAPI." + m.getName());
        }));
        InteractionDialogAPI dialog = proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getTextPanel" -> panel;
            case "getInteractionTarget" -> null;
            default -> throw new AssertionError("Unexpected InteractionDialogAPI." + m.getName());
        });

        int count = 0;
        for (String line : Files.readAllLines(tsvPath, StandardCharsets.UTF_8)) {
            if (line.isBlank()) continue;
            String[] cols = Arrays.stream(line.split("\t", -1))
                    .map(s -> new String(Base64.getDecoder().decode(s), StandardCharsets.UTF_8))
                    .toArray(String[]::new);
            check(cols.length == 4, "Invalid TSV row");
            String id = cols[0];
            Object oldExpr = ctor.newInstance(cols[1].trim());
            Object newExpr = ctor.newInstance(cols[2].trim());
            String expectedCls = addText.getClass().getName();
            check(expectedCls.equals(cmdM.invoke(oldExpr)) && expectedCls.equals(cmdM.invoke(newExpr)),
                    id + ": command class mismatch");
            @SuppressWarnings("unchecked") List<Misc.Token> a = (List<Misc.Token>) paramsM.invoke(oldExpr);
            @SuppressWarnings("unchecked") List<Misc.Token> b = (List<Misc.Token>) paramsM.invoke(newExpr);
            check(a.size() == b.size() && a.get(0).isLiteral() && b.get(0).isLiteral(),
                    id + ": parameter count or type mismatch");
            for (int i = 1; i < a.size(); i++) {
                check(a.get(i).type == b.get(i).type && a.get(i).string.equals(b.get(i).string),
                        id + ": parameter " + i + " mismatch");
            }
            output.clear();
            check(addText.execute(id, dialog, a, memMap) && output.size() == 1, id + ": old execute");
            ParagraphCapture before = output.get(0);
            output.clear();
            check(addText.execute(id, dialog, b, memMap) && output.size() == 1, id + ": new execute");
            ParagraphCapture after = output.get(0);
            check(b.get(0).string.equals(cols[3])
                    && after.equals(new ParagraphCapture(cols[3], before.color())),
                    id + ": rendered paragraph or color mismatch");
            count++;
        }
        check(count == 63, "Expected 63 AddText commands, got " + count);
        System.out.println("Verified actual RC9 parser + AddText commands: " + count);
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 6,
                "usage: <stock.csv> <baseline.csv> <candidate.csv> <rules.tsv> <addtext-commands.tsv> <scratchDir>");
        Path stockCsv = Path.of(args[0]);
        Path baseCsv = Path.of(args[1]);
        Path candCsv = Path.of(args[2]);
        Path rulesTsv = Path.of(args[3]);
        Path addTextTsv = Path.of(args[4]);
        Path scratch = Path.of(args[5]);

        List<RuleSpec> specs = new ArrayList<>();
        for (String line : Files.readAllLines(rulesTsv, StandardCharsets.UTF_8)) {
            if (line.isBlank()) continue;
            String[] cols = line.split("\t", -1);
            check(cols.length == 3, "Invalid rule spec row: " + line);
            specs.add(new RuleSpec(cols[0], Boolean.parseBoolean(cols[1]), Integer.parseInt(cols[2])));
        }
        long approvedCount = specs.stream().filter(s -> !s.held).count();
        long heldCount = specs.stream().filter(s -> s.held).count();
        check(approvedCount == 51 && heldCount == 3,
                "Expected 51 approved + 3 held specs, got " + approvedCount + " + " + heldCount);

        bootParser();
        verifyAllAddTextCommands(addTextTsv);
        LoadResult stockRes = loadRulesNative(stockCsv, scratch.resolve("stock"));
        LoadResult baseRes = loadRulesNative(baseCsv, scratch.resolve("base"));
        LoadResult candRes = loadRulesNative(candCsv, scratch.resolve("cand"));

        check(stockRes.byId.size() == 10627 && baseRes.byId.size() == 10627 && candRes.byId.size() == 10627,
                "Rule count mismatch");
        check(stockRes.warnings.equals(baseRes.warnings) && baseRes.warnings.equals(candRes.warnings),
                "Load warnings changed across stock/baseline/candidate");
        System.out.println("Loaded rules: 10627 across stock/baseline/candidate; warnings identical: "
                + stockRes.warnings.size());

        int totalExpressionsChecked = 0;
        int totalChangedAddText = 0;
        for (RuleSpec spec : specs) {
            RuleAPI sRule = stockRes.byId.get(spec.rid);
            RuleAPI bRule = baseRes.byId.get(spec.rid);
            RuleAPI cRule = candRes.byId.get(spec.rid);
            check(sRule != null && bRule != null && cRule != null, "Missing rule: " + spec.rid);

            List<ExpressionAPI> sExprs = sRule.getScriptCopy();
            List<ExpressionAPI> bExprs = bRule.getScriptCopy();
            List<ExpressionAPI> cExprs = cRule.getScriptCopy();
            check(sExprs.size() == bExprs.size() && bExprs.size() == cExprs.size(),
                    spec.rid + ": script expression count changed");

            int changedAddTextHere = 0;
            for (int i = 0; i < sExprs.size(); i++) {
                String sRaw = exprSignature(sExprs.get(i), false);
                String cRaw = exprSignature(cExprs.get(i), false);
                String sSig = exprSignature(sExprs.get(i), !spec.held);
                String bSig = exprSignature(bExprs.get(i), !spec.held);
                String cSig = exprSignature(cExprs.get(i), !spec.held);
                check(sSig.equals(bSig) && bSig.equals(cSig),
                        spec.rid + " expr[" + i + "] mismatch:\n  stock=" + sSig + "\n  cand=" + cSig);
                if (!spec.held && !sRaw.equals(cRaw)) {
                    check(sSig.startsWith("CMD[com.fs.starfarer.api.impl.campaign.rulecmd.AddText|"),
                            spec.rid + " changed non-AddText expr: " + sRaw);
                    changedAddTextHere++;
                }
                totalExpressionsChecked++;
            }
            check(changedAddTextHere == spec.expectedChangedAddText,
                    spec.rid + ": expected " + spec.expectedChangedAddText + " changed AddText, got " + changedAddTextHere);
            totalChangedAddText += changedAddTextHere;
        }
        check(totalChangedAddText == 63, "Expected 63 changed AddText commands, got " + totalChangedAddText);

        List<Scenario> scenarios = List.of(
                new Scenario("marketPostOpenToOffPatrols#bad", "marketPostOpenToOffPatrols", 1, false, List.of()),
                new Scenario("LPTitheCheck#factionColor", "LPTitheCheck", 1, false, List.of()),
                new Scenario("convDefault#buttonText", "convDefault", 1, false, List.of()),
                new Scenario("mpm_handOverOptionSel#enemyColor", "mpm_handOverOptionSel", 2, false, List.of()),
                new Scenario("ise_offerBribeAmountSel#enemyColor", "ise_offerBribeAmountSel", 2, false, List.of()),
                new Scenario("igr_offerBribeAmountSel#enemyColor", "igr_offerBribeAmountSel", 2, false, List.of()),
                new Scenario("LPTithePay#commentPlusAddText", "LPTithePay", 1, false, List.of()),
                new Scenario("lkeChalcedonAskBarRespC#creditsStrC", "lkeChalcedonAskBarRespC", 1, false, List.of("12,345¢")),
                new Scenario("lkeChalcedonAskBarRespD#creditsStrC", "lkeChalcedonAskBarRespD", 1, false, List.of("12,345¢")),
                new Scenario("lkeMazBarAgentRespArchcurate#creditsStrC", "lkeMazBarAgentRespArchcurate", 1, false, List.of("12,345¢")),
                new Scenario("dcall_paymentOptions#creditsStrC", "dcall_paymentOptions", 1, false, List.of("12,345¢")),
                new Scenario("dstr_openComms#twoParaQuoteAndHL", "dstr_openComms", 2, false, List.of("250", "15,000")),
                new Scenario("dstr_openCommsLuddic#twoParaQuoteAndHL", "dstr_openCommsLuddic", 2, false, List.of("250", "15,000")),
                new Scenario("dstr_openCommsRepeat#twoParaQuoteAndHL", "dstr_openCommsRepeat", 2, false, List.of("250", "15,000")),
                new Scenario("dstr_scaredSel#escapedQuotes", "dstr_scaredSel", 2, false, List.of()),
                new Scenario("gaATGmeetCottonStart#escapedApostrophe", "gaATGmeetCottonStart", 3, false, List.of()),
                new Scenario("gaATGkantasDenHostileOverride1#clearText", "gaATGkantasDenHostileOverride1", 3, false, List.of()),
                new Scenario("ZGRmakePitch9bothAsideDefault#dispatchToBoth3", "ZGRmakePitch9bothAsideDefault", 1, false, List.of()),
                new Scenario("ZGRstartPitch9both3z#direct", "ZGRstartPitch9both3z", 1, false, List.of()),
                new Scenario("gaIntro2returnElekReward#creditsCall", "gaIntro2returnElekReward", 1, false, List.of()),
                new Scenario("LOCRLFmissionFound#callStage", "LOCRLFmissionFound", 1, false, List.of()),
                new Scenario("ttli_noRepaymentMessage#callEvent", "ttli_noRepaymentMessage", 1, false, List.of()),
                new Scenario("ttli_noRepaymentMessageMajor#callEvent", "ttli_noRepaymentMessageMajor", 1, false, List.of()),
                new Scenario("sdtuMacarioPostHyderGreeting#beginConv", "sdtuMacarioPostHyderGreeting", 1, false, List.of()),
                new Scenario("ome_askSkillsSelNoSkillAdmin#held", "ome_askSkillsSelNoSkillAdmin", 0, true, List.of()),
                new Scenario("ome_askHireSelMerc#held", "ome_askHireSelMerc", 0, true, List.of("365", "5,000", "1,500", "12,345")),
                new Scenario("psi_disableIfCanNotPay#held", "psi_disableIfCanNotPay", 0, true, List.of("5,000¢"))
        );

        Map<String, List<String>> stockMaskedTraces = new LinkedHashMap<>();
        Map<String, List<ParagraphCapture>> stockParas = new LinkedHashMap<>();
        loadRulesNative(stockCsv, scratch.resolve("exec-stock"));
        for (Scenario sc : scenarios) {
            List<ParagraphCapture> paras = new ArrayList<>();
            List<String> hl = new ArrayList<>();
            stockMaskedTraces.put(sc.label,
                    executeScenarioTrace(sc, stockRes.byId.get(sc.rid), stockRes.byId, true, true, paras, hl));
            stockParas.put(sc.label, paras);
        }

        Map<String, List<String>> baseSemiTraces = new LinkedHashMap<>();
        Map<String, List<ParagraphCapture>> baseParas = new LinkedHashMap<>();
        loadRulesNative(baseCsv, scratch.resolve("exec-base"));
        for (Scenario sc : scenarios) {
            List<ParagraphCapture> paras = new ArrayList<>();
            List<String> hl = new ArrayList<>();
            baseSemiTraces.put(sc.label,
                    executeScenarioTrace(sc, baseRes.byId.get(sc.rid), baseRes.byId, false, true, paras, hl));
            baseParas.put(sc.label, paras);
        }

        loadRulesNative(candCsv, scratch.resolve("exec-cand"));
        int totalTraces = 0;
        for (Scenario sc : scenarios) {
            List<ParagraphCapture> candParasA = new ArrayList<>();
            List<String> candHlA = new ArrayList<>();
            List<String> candMasked = executeScenarioTrace(
                    sc, candRes.byId.get(sc.rid), candRes.byId, true, true, candParasA, candHlA);
            check(stockMaskedTraces.get(sc.label).equals(candMasked),
                    sc.label + ": stock vs cand masked control trace diverged\n  stock="
                            + stockMaskedTraces.get(sc.label) + "\n  cand=" + candMasked);

            List<ParagraphCapture> candParasB = new ArrayList<>();
            List<String> candHlB = new ArrayList<>();
            List<String> candSemi = executeScenarioTrace(
                    sc, candRes.byId.get(sc.rid), candRes.byId, false, true, candParasB, candHlB);
            check(baseSemiTraces.get(sc.label).equals(candSemi),
                    sc.label + ": base vs cand trace diverged");

            List<ParagraphCapture> sParas = stockParas.get(sc.label);
            List<ParagraphCapture> bParas = baseParas.get(sc.label);
            check(sParas.size() == bParas.size() && bParas.size() == candParasB.size() && !candParasB.isEmpty(),
                    sc.label + ": paragraph count mismatch");
            check(candHlB.equals(sc.expectedHighlights),
                    sc.label + ": expected highlights " + sc.expectedHighlights + ", got " + candHlB);

            int changedParas = 0;
            for (int i = 0; i < candParasB.size(); i++) {
                check(Objects.equals(sParas.get(i).color(), bParas.get(i).color())
                        && Objects.equals(bParas.get(i).color(), candParasB.get(i).color()),
                        sc.label + ": paragraph[" + i + "] color changed");
                if (!candParasB.get(i).text().equals(bParas.get(i).text())) {
                    changedParas++;
                }
            }
            if (sc.held) {
                check(changedParas == 0 && candParasB.equals(sParas),
                        sc.label + ": held rule text must match stock and baseline");
            } else {
                check(changedParas == sc.expectedChangedParas,
                        sc.label + ": expected " + sc.expectedChangedParas
                                + " changed paragraphs, got " + changedParas);
            }
            totalTraces++;
            System.out.println("  PASS [" + sc.label + "] paras=" + candParasB.size() + " hl=" + candHlB);
        }

        // Negative controls on RC9 A parser + oO0o highlight boundaries + Misc.getDGSCredits
        var aCls = Class.forName("com.fs.starfarer.campaign.rules.A");
        String colorRef = exprSignature(
                aCls.getConstructor(String.class).newInstance("AddText \"Your need...\" bad"),
                true);
        String colorDrift = exprSignature(
                aCls.getConstructor(String.class).newInstance("AddText \"必须打开应答器。\" highlight"),
                true);
        check(!colorRef.equals(colorDrift), "Negative control failed to detect color drift");

        String factionColorRef = exprSignature(
                aCls.getConstructor(String.class).newInstance("AddText \"You're being hailed.\" $faction.baseColor"),
                true);
        String factionColorDropped = exprSignature(
                aCls.getConstructor(String.class).newInstance("AddText \"你被呼叫了。\""),
                true);
        check(!factionColorRef.equals(factionColorDropped), "Negative control failed to detect dropped color");

        String hlRef = exprSignature(
                aCls.getConstructor(String.class).newInstance("SetTextHighlights $player.creditsStrC"),
                false);
        String hlTamper = exprSignature(
                aCls.getConstructor(String.class).newInstance("SetTextHighlights $player.creditsStr"),
                false);
        check(!hlRef.equals(hlTamper), "Negative control failed to detect SetTextHighlights drift");

        boolean caughtRuleException = false;
        try {
            aCls.getConstructor(String.class).newInstance("AddText \"broken\\");
        } catch (java.lang.reflect.InvocationTargetException ite) {
            caughtRuleException = ite.getCause() instanceof RuleException;
        }
        check(caughtRuleException, "Negative control failed to reject trailing backslash");

        List<String> noSpaceHl = highlightSpans("你有12,345¢可用。", new String[]{"12,345¢"});
        check(noSpaceHl.isEmpty(), "Negative control failed: missing spaces should yield empty highlight spans");
        List<String> withSpaceHl = highlightSpans("你有 12,345¢ 可用。", new String[]{"12,345¢"});
        check(withSpaceHl.equals(List.of("12,345¢")), "Positive oO0o control failed for creditsStrC");

        String dgsCredits = Misc.getDGSCredits(5000f);
        check("5,000¢".equals(dgsCredits), "Expected Misc.getDGSCredits(5000f) == 5,000¢, got " + dgsCredits);
        String renderedPsi = "不幸的是，你现在手头仅有 " + dgsCredits + " 星币";
        check(renderedPsi.contains("¢ 星币"), "Negative control failed to demonstrate #4864 duplicate currency unit");

        System.out.println("PASS VerifyAddTextParagraphsNative: rules=51(+3 held), addText=63, exprs="
                + totalExpressionsChecked + ", traces=" + totalTraces
                + ", warnings=" + stockRes.warnings.size());
    }
}
