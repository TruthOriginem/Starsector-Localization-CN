import com.fs.starfarer.api.GameState;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.SoundPlayerAPI;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.CargoAPI;
import com.fs.starfarer.api.campaign.CharacterDataAPI;
import com.fs.starfarer.api.campaign.FactionAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.VisualPanelAPI;
import com.fs.starfarer.api.campaign.comm.IntelInfoPlugin;
import com.fs.starfarer.api.campaign.comm.IntelManagerAPI;
import com.fs.starfarer.api.campaign.econ.EconomyAPI;
import com.fs.starfarer.api.campaign.econ.MarketAPI;
import com.fs.starfarer.api.campaign.listeners.ListenerManagerAPI;
import com.fs.starfarer.api.campaign.rules.ExpressionAPI;
import com.fs.starfarer.api.campaign.rules.MemKeys;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.impl.campaign.intel.events.BaseEventIntel;
import com.fs.starfarer.api.impl.campaign.intel.events.EventFactor;
import com.fs.starfarer.api.impl.campaign.intel.events.sd.SDDInsurgentACAFactor;
import com.fs.starfarer.api.impl.campaign.intel.events.sd.SDDInsurgentARCFactor;
import com.fs.starfarer.api.impl.campaign.intel.events.sd.SDDInsurgentVSDCFactor;
import com.fs.starfarer.api.impl.campaign.intel.events.sd.SDDPoints;
import com.fs.starfarer.api.impl.campaign.intel.events.sd.SDDevastation;
import com.fs.starfarer.api.impl.campaign.intel.events.sd.SDRInsurgentACAFactor;
import com.fs.starfarer.api.impl.campaign.intel.events.sd.SDRPoints;
import com.fs.starfarer.api.impl.campaign.intel.events.sd.SDResolution;
import com.fs.starfarer.api.impl.campaign.intel.events.sd.SDRVolturnVSDCFactor;
import com.fs.starfarer.api.impl.campaign.missions.ANewHope;
import com.fs.starfarer.api.impl.campaign.rulecmd.CallEvent;
import com.fs.starfarer.api.ui.LabelAPI;
import com.fs.starfarer.api.ui.TooltipMakerAPI;
import com.fs.starfarer.api.util.Misc;
import com.fs.starfarer.api.util.MutableValue;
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
 * Isolated RC9 native verification for anhDiktatPatrolQuestEnd$script (#11223),
 * anhCheckCompletionOnlyKid2$script, anhCompleteDelivery$script, and ANHcheckSDRupdate.
 */
public final class VerifyAnhDeliveryNative {
    private static final String RULES_REL = "data/campaign/rules.csv";

    private static final String EN_QUEST_SMALL =
            "Delivered possible Volturnian Resistance members to the Sindrian Diktat";
    private static final String ZH_QUEST_SMALL =
            "把可能是 Volturn 反抗军的人员交给了 辛达强权";
    private static final String EN_REWARD_SMALL =
            "Delivered reinforcements to the Volturnian Resistance?";
    private static final String ZH_REWARD_SMALL =
            "给 Volturn 反抗军提供支援？";

    private static void check(boolean ok, String msg) {
        if (!ok) throw new AssertionError(msg);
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
        loader.set(null, new JavaSourceClassLoader(VerifyAnhDeliveryNative.class.getClassLoader()));

        Global.setSettings(proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCurrentState" -> GameState.CAMPAIGN;
            case "isDevMode" -> false;
            case "isInGame" -> false;
            case "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getBonusXP" -> 0f;
            case "getColor" -> switch ((String) a[0]) {
                case "buttonShortcut", "highlight" -> new Color(0x112233);
                case "textFriendColor" -> new Color(0x223344);
                case "textNeutralColor", "textGrayColor" -> new Color(0x556677);
                default -> new Color(((String) a[0]).hashCode());
            };
            case "getHighlightColor" -> new Color(0x112233);
            case "getNegativeHighlightColor" -> new Color(0x445566);
            case "getPositiveHighlightColor" -> new Color(0x223344);
            case "getBasePlayerColor" -> new Color(0x334455);
            case "getDesignTypeColor" -> new Color(0x667788);
            case "getString" -> "";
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

    private static String exprSignature(Object exprObj, boolean maskAddTextSmallLiteral) throws Exception {
        Class<?> aCls = exprObj.getClass();
        String cmdClass = (String) aCls.getMethod("getCommandClass").invoke(exprObj);
        Object opEnum = aCls.getMethod("getOperatorEnum").invoke(exprObj);
        Misc.Token first = (Misc.Token) aCls.getMethod("getFirst").invoke(exprObj);
        Misc.Token second = (Misc.Token) aCls.getMethod("getSecond").invoke(exprObj);
        @SuppressWarnings("unchecked")
        List<Misc.Token> params = (List<Misc.Token>) aCls.getMethod("getCommandParams").invoke(exprObj);
        String rawStr = (String) aCls.getMethod("getString").invoke(exprObj);

        if ("com.fs.starfarer.api.impl.campaign.rulecmd.AddTextSmall".equals(cmdClass)) {
            check(params != null && params.size() == 2 && params.get(0).isLiteral(),
                    "Unexpected AddTextSmall params: " + rawStr);
            String textPart = maskAddTextSmallLiteral ? "<TEXT>" : params.get(0).string;
            return "CMD[" + cmdClass + "|text=" + textPart + "|color=" + params.get(1).type + ":" + params.get(1).string + "]";
        }
        return "EXPR[raw=" + rawStr + "|cmd=" + cmdClass + "|op=" + opEnum
                + "|first=" + (first == null ? "null" : first.type + ":" + first.string)
                + "|second=" + (second == null ? "null" : second.type + ":" + second.string)
                + "|params=" + tokenSummary(params) + "]";
    }

    private static List<String> scriptSignatures(RuleAPI rule, boolean maskAddTextSmallLiteral) throws Exception {
        List<String> out = new ArrayList<>();
        for (ExpressionAPI expr : rule.getScriptCopy()) {
            out.add(exprSignature(expr, maskAddTextSmallLiteral));
        }
        return out;
    }

    private static MemoryAPI newNativeMemory() throws Exception {
        Class<?> memCls = Class.forName("com.fs.starfarer.campaign.rules.Memory");
        return (MemoryAPI) memCls.getConstructor().newInstance();
    }

    private static MarketAPI makeMarket(String id, String factionId) {
        return proxy(MarketAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getId" -> id;
            case "getFactionId" -> factionId;
            case "isInEconomy" -> true;
            case "hasCondition" -> false;
            default -> throw new AssertionError("MarketAPI." + m.getName());
        });
    }

    private static final class TraceResult {
        final List<String> events = new ArrayList<>();
        final List<String> ownSmallTexts = new ArrayList<>();
        final List<String> rewardSmallTexts = new ArrayList<>();
        final List<String> texts = new ArrayList<>();
        final List<String> devastationFactorClasses = new ArrayList<>();
        final List<String> resolutionFactorClasses = new ArrayList<>();
        int arcDevProgress;
        int acaDevProgress;
        int acaResProgress;
        int vsdcDevProgress;
        int vsdcResProgress;
        final List<String> arcTooltipParas = new ArrayList<>();
        final List<String> acaDevTooltipParas = new ArrayList<>();
        final List<String> acaResTooltipParas = new ArrayList<>();
        final List<String> vsdcDevTooltipParas = new ArrayList<>();
        final List<String> vsdcResTooltipParas = new ArrayList<>();
        float credits;
        boolean anhCompleted;
        boolean anhMissionCompleted;
    }

    private static List<String> captureTooltip(EventFactor factor, BaseEventIntel intel) {
        List<String> paras = new ArrayList<>();
        TooltipMakerAPI.TooltipCreator creator = factor.getMainRowTooltip(intel);
        if (creator == null) return paras;
        LabelAPI dummyLabel = proxy(LabelAPI.class, (p, m, a) -> null);
        TooltipMakerAPI maker = proxy(TooltipMakerAPI.class, (p, m, a) -> switch (m.getName()) {
            case "addPara" -> {
                paras.add(String.valueOf(a[0]));
                yield dummyLabel;
            }
            default -> null;
        });
        creator.createTooltip(maker, false, null);
        return paras;
    }

    private static TraceResult runScenario(
            String optionId,
            boolean askoniaStandoff,
            boolean askoniaStandoffCompleted,
            boolean handedOverEveryone,
            boolean handedOverRobedMan,
            boolean chargeMore,
            String volturnOwnerFaction,
            Path csvPath,
            Path scratchRoot
    ) throws Exception {
        loadRulesNative(csvPath, scratchRoot);
        var rulesCls = Class.forName("com.fs.starfarer.campaign.rules.Rules");
        var bestM = rulesCls.getMethod("o00000", String.class, String.class, InteractionDialogAPI.class, Map.class);
        var allM = rulesCls.getMethod("Ò00000", String.class, String.class, InteractionDialogAPI.class, Map.class);

        TraceResult res = new TraceResult();
        MemoryAPI globalMem = newNativeMemory();
        MemoryAPI playerMem = newNativeMemory();
        MemoryAPI entityMem = newNativeMemory();
        MemoryAPI marketMem = newNativeMemory();
        MemoryAPI localMem = newNativeMemory();

        globalMem.set("$askoniaStandoff", askoniaStandoff);
        globalMem.set("$askoniaStandoffCompleted", askoniaStandoffCompleted);
        globalMem.set("$anh_handedOverEveryone", handedOverEveryone);
        globalMem.set("$anh_handedOverRobedMan", handedOverRobedMan);
        globalMem.set("$anh_chargeMore", chargeMore);

        CallEvent.CallableEvent anhCallable = (ruleId, dialog, params, memoryMap) -> {
            List<String> argsList = params.stream().map(t -> t.string).toList();
            res.events.add("CALL_ANH_REF:" + argsList);
            if (argsList.equals(List.of("updateStage")) && globalMem.getBoolean("$anh_completed")) {
                globalMem.set("$anh_missionCompleted", true);
            }
            return true;
        };
        globalMem.set("$anh_ref", anhCallable);

        Map<String, MemoryAPI> memoryMap = new LinkedHashMap<>();
        memoryMap.put(MemKeys.GLOBAL, globalMem);
        memoryMap.put(MemKeys.PLAYER, playerMem);
        memoryMap.put(MemKeys.ENTITY, entityMem);
        memoryMap.put(MemKeys.MARKET, marketMem);
        memoryMap.put(MemKeys.LOCAL, localMem);

        MarketAPI umbra = makeMarket("umbra", "sindrian_diktat");
        MarketAPI nortia = makeMarket("nortia", "sindrian_diktat");
        MarketAPI volturn = makeMarket("volturn", volturnOwnerFaction);

        EconomyAPI economy = proxy(EconomyAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getMarket" -> switch ((String) a[0]) {
                case "umbra" -> umbra;
                case "nortia" -> nortia;
                case "volturn" -> volturn;
                default -> null;
            };
            default -> throw new AssertionError("EconomyAPI." + m.getName());
        });

        List<IntelInfoPlugin> intels = new ArrayList<>();
        IntelManagerAPI intelManager = proxy(IntelManagerAPI.class, (p, m, a) -> switch (m.getName()) {
            case "addIntel" -> {
                intels.add((IntelInfoPlugin) a[0]);
                yield null;
            }
            case "hasIntel" -> intels.contains(a[0]);
            default -> null;
        });
        ListenerManagerAPI listenerManager = proxy(ListenerManagerAPI.class, (p, m, a) -> null);

        MutableValue credits = new MutableValue(0f);
        CargoAPI cargo = proxy(CargoAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCredits" -> credits;
            default -> throw new AssertionError("CargoAPI." + m.getName());
        });

        CampaignFleetAPI playerFleet = proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCargo" -> cargo;
            default -> throw new AssertionError("CampaignFleetAPI." + m.getName());
        });

        RulesAPI rulesProxy = proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getBestMatching" -> {
                String trig = (String) a[1];
                if ("MarketPostDock".equals(trig)) {
                    res.events.add("FIRE_BEST:" + trig + ":SKIPPED");
                    yield null;
                }
                RuleAPI matched = (RuleAPI) bestM.invoke(null, a[0], a[1], a[2], a[3]);
                String id = matched == null ? "null" : matched.getId();
                res.events.add("FIRE_BEST:" + trig + ":" + id);
                yield matched;
            }
            case "getAllMatching" -> {
                String trig = (String) a[1];
                @SuppressWarnings("unchecked")
                List<RuleAPI> matched = (List<RuleAPI>) allM.invoke(null, a[0], a[1], a[2], a[3]);
                res.events.add("FIRE_ALL:" + trig + ":" + matched.stream().map(RuleAPI::getId).toList());
                yield matched;
            }
            case "performTokenReplacement" -> a[1];
            default -> throw new AssertionError("RulesAPI." + m.getName());
        });

        CharacterDataAPI charData = proxy(CharacterDataAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getMemoryWithoutUpdate" -> playerMem;
            default -> throw new AssertionError("CharacterDataAPI." + m.getName());
        });

        SectorAPI sector = proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getRules" -> rulesProxy;
            case "getPlayerFleet" -> playerFleet;
            case "getCharacterData" -> charData;
            case "getEconomy" -> economy;
            case "getIntelManager" -> intelManager;
            case "getListenerManager" -> listenerManager;
            case "getMemoryWithoutUpdate" -> globalMem;
            case "getPlayerMemoryWithoutUpdate" -> playerMem;
            case "addTransientScript", "removeTransientScript", "addScript", "removeScriptsOfClass" -> null;
            default -> throw new AssertionError("SectorAPI." + m.getName());
        });
        Global.setSector(sector);

        try {
            Field spField = Global.class.getDeclaredField("soundPlayer");
            spField.setAccessible(true);
            spField.set(null, proxy(SoundPlayerAPI.class, (p, m, a) -> null));
        } catch (NoSuchFieldException ignored) {
        }

        SDResolution sdr = new SDResolution(null, false);
        SDDevastation sdd = new SDDevastation(null, false);

        final boolean[] smallFont = {false};
        LabelAPI dummyLabel = proxy(LabelAPI.class, (p, m, a) -> null);
        TextPanelAPI textPanel = proxy(TextPanelAPI.class, (p, m, a) -> switch (m.getName()) {
            case "setFontSmallInsignia" -> {
                smallFont[0] = true;
                yield null;
            }
            case "setFontInsignia" -> {
                smallFont[0] = false;
                yield null;
            }
            case "addParagraph" -> {
                String txt = String.valueOf(a[0]);
                Color col = a.length > 1 ? (Color) a[1] : null;
                if (smallFont[0]) {
                    if (new Color(0x223344).equals(col)) {
                        res.rewardSmallTexts.add(txt);
                    } else {
                        res.ownSmallTexts.add(txt + "|color=" + Integer.toHexString(col.getRGB()));
                    }
                } else {
                    res.texts.add(txt);
                }
                yield dummyLabel;
            }
            default -> null;
        });

        OptionPanelAPI optionPanel = proxy(OptionPanelAPI.class, (p, m, a) -> null);
        VisualPanelAPI visualPanel = proxy(VisualPanelAPI.class, (p, m, a) -> {
            res.events.add("VISUAL:" + m.getName());
            return null;
        });

        SectorEntityToken targetEntity = proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
            case "getContainingLocation", "getCustomInteractionDialogImageVisual", "getMarket" -> null;
            case "getMemoryWithoutUpdate" -> entityMem;
            default -> throw new AssertionError("SectorEntityToken." + m.getName());
        });

        InteractionDialogAPI dialog = proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getTextPanel" -> textPanel;
            case "getOptionPanel" -> optionPanel;
            case "getVisualPanel" -> visualPanel;
            case "getInteractionTarget" -> targetEntity;
            default -> throw new AssertionError("InteractionDialogAPI." + m.getName());
        });

        localMem.set("$option", optionId);
        RuleAPI rule = (RuleAPI) bestM.invoke(null, null, "DialogOptionSelected", dialog, memoryMap);
        check(rule != null, "Expected rule for option=" + optionId);
        res.events.add("SELECTED:" + rule.getId());
        String pickedText = rule.pickText();
        if (pickedText != null && !pickedText.isBlank()) {
            res.texts.add(pickedText);
        }
        rule.runScript(dialog, memoryMap);

        res.credits = credits.get();
        res.anhCompleted = globalMem.getBoolean("$anh_completed");
        res.anhMissionCompleted = globalMem.getBoolean("$anh_missionCompleted");

        for (EventFactor f : sdd.getFactors()) {
            res.devastationFactorClasses.add(f.getClass().getSimpleName());
            if (f instanceof SDDInsurgentARCFactor) {
                res.arcDevProgress = f.getProgress(sdd);
                res.arcTooltipParas.addAll(captureTooltip(f, sdd));
            } else if (f instanceof SDDInsurgentACAFactor) {
                res.acaDevProgress = f.getProgress(sdd);
                res.acaDevTooltipParas.addAll(captureTooltip(f, sdd));
            } else if (f instanceof SDDInsurgentVSDCFactor) {
                res.vsdcDevProgress = f.getProgress(sdd);
                res.vsdcDevTooltipParas.addAll(captureTooltip(f, sdd));
            }
        }
        for (EventFactor f : sdr.getFactors()) {
            res.resolutionFactorClasses.add(f.getClass().getSimpleName());
            if (f instanceof SDRInsurgentACAFactor) {
                res.acaResProgress = f.getProgress(sdr);
                res.acaResTooltipParas.addAll(captureTooltip(f, sdr));
            } else if (f instanceof SDRVolturnVSDCFactor) {
                res.vsdcResProgress = f.getProgress(sdr);
                res.vsdcResTooltipParas.addAll(captureTooltip(f, sdr));
            }
        }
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

        // Verify AST structure of all 4 rules across stock / baseline / candidate.
        for (String rid : List.of("anhCheckCompletionOnlyKid2", "anhCompleteDelivery", "ANHcheckSDRupdate")) {
            List<String> sSig = scriptSignatures(stockRes.byId.get(rid), false);
            List<String> bSig = scriptSignatures(baseRes.byId.get(rid), false);
            List<String> cSig = scriptSignatures(candRes.byId.get(rid), false);
            check(sSig.equals(bSig) && bSig.equals(cSig), rid + " AST drifted: " + sSig + " vs " + cSig);
        }
        List<String> qStockMasked = scriptSignatures(stockRes.byId.get("anhDiktatPatrolQuestEnd"), true);
        List<String> qBaseMasked = scriptSignatures(baseRes.byId.get("anhDiktatPatrolQuestEnd"), true);
        List<String> qCandMasked = scriptSignatures(candRes.byId.get("anhDiktatPatrolQuestEnd"), true);
        check(qStockMasked.equals(qBaseMasked) && qBaseMasked.equals(qCandMasked),
                "anhDiktatPatrolQuestEnd masked AST drifted");
        check(scriptSignatures(stockRes.byId.get("anhDiktatPatrolQuestEnd"), false).get(0)
                .contains("text=" + EN_QUEST_SMALL + "|"), "stock QuestEnd AddTextSmall mismatch");
        check(scriptSignatures(baseRes.byId.get("anhDiktatPatrolQuestEnd"), false).get(0)
                .contains("text=" + EN_QUEST_SMALL + "|"), "base QuestEnd AddTextSmall mismatch");
        check(scriptSignatures(candRes.byId.get("anhDiktatPatrolQuestEnd"), false).get(0)
                .contains("text=" + ZH_QUEST_SMALL + "|"), "cand QuestEnd AddTextSmall mismatch");

        // Verify ANewHope class still defines GO_TO_VOLTURN -> COMPLETED stages.
        check(ANewHope.Stage.values().length == 2
                && ANewHope.Stage.GO_TO_VOLTURN.name().equals("GO_TO_VOLTURN")
                && ANewHope.Stage.COMPLETED.name().equals("COMPLETED"),
                "ANewHope.Stage changed unexpectedly");

        for (var entry : List.of(
                Map.entry("stock", stockCsv),
                Map.entry("base", baseCsv),
                Map.entry("cand", candCsv))) {
            String mode = entry.getKey();
            Path csv = entry.getValue();

            // 1. anhDiktatPatrolQuestEnd with active Askonian Standoff (handedOverEveryone=true).
            TraceResult qActive = runScenario(
                    "anh_diktatPatrolQuestEnd", true, false, true, false, false, "sindrian_diktat",
                    csv, scratch.resolve("quest-active-" + mode));
            check(qActive.events.contains("SELECTED:anhDiktatPatrolQuestEnd")
                    && qActive.events.contains("CALL_ANH_REF:[updateStage]")
                    && qActive.events.contains("FIRE_ALL:ANHcheckSDRupdate:[ANHcheckSDRupdate]"),
                    mode + " QuestEnd trace mismatch: " + qActive.events);
            check(qActive.anhCompleted && qActive.anhMissionCompleted, mode + " ANH completion flags missing");
            String expectedSmall = "cand".equals(mode) ? ZH_QUEST_SMALL : EN_QUEST_SMALL;
            check(qActive.ownSmallTexts.equals(List.of(expectedSmall + "|color=ff112233")),
                    mode + " QuestEnd AddTextSmall mismatch: " + qActive.ownSmallTexts);
            check(qActive.devastationFactorClasses.equals(List.of(
                    "SDDInstabilityFactor", "SDDFuelFactor", "SDDHighCommandFactor",
                    "SDDInsurgentARCFactor", "SDDInsurgentACAFactor", "SDDInsurgentVSDCFactor"))
                    && qActive.resolutionFactorClasses.equals(List.of(
                            "SDRMacarioFactor", "SDRInsurgentACAFactor", "SDRVolturnVSDCFactor")),
                    mode + " SDR factor installation mismatch: dev=" + qActive.devastationFactorClasses
                            + " res=" + qActive.resolutionFactorClasses);
            check(qActive.arcDevProgress == SDDPoints.ARC_BASE
                    && qActive.acaResProgress == SDRPoints.ACA_BASE
                    && qActive.vsdcDevProgress == SDDPoints.VSDC_BASE
                    && qActive.vsdcResProgress == -(SDRPoints.VSDC_HINDER_ACHILLES * 2),
                    mode + " QuestEnd must not grant ANH bonus when handedOverEveryone=true");
            check(qActive.arcTooltipParas.size() == 1
                    && qActive.acaResTooltipParas.size() == 2
                    && qActive.vsdcDevTooltipParas.size() == 1
                    && qActive.vsdcResTooltipParas.size() == 1,
                    mode + " QuestEnd must not show ANH rebel tooltips");

            // 2. anhCheckCompletionOnlyKid2 with active Standoff (handedOverRobedMan=true, chargeMore=true).
            TraceResult onlyKid = runScenario(
                    "anh_completeDeliveryOnlyKidDone", true, false, false, true, true, "sindrian_diktat",
                    csv, scratch.resolve("onlykid-" + mode));
            check(onlyKid.events.contains("SELECTED:anhCheckCompletionOnlyKid2")
                    && onlyKid.events.contains("FIRE_ALL:ANHRewardTrigger:[anhRewardHigh]")
                    && onlyKid.events.contains("FIRE_BEST:DialogOptionSelected:genericMarketArrivalEventContion")
                    && onlyKid.events.contains("FIRE_ALL:ANHcheckSDRupdate:[ANHcheckSDRupdate]"),
                    mode + " OnlyKid2 trace mismatch: " + onlyKid.events);
            check(onlyKid.credits == 17000f && onlyKid.anhCompleted && onlyKid.anhMissionCompleted,
                    mode + " OnlyKid2 reward/flags mismatch");
            String expectedReward = "stock".equals(mode) ? EN_REWARD_SMALL : ZH_REWARD_SMALL;
            check(onlyKid.ownSmallTexts.equals(List.of(expectedReward + "|color=ff112233")),
                    mode + " OnlyKid2 reward AddTextSmall mismatch: " + onlyKid.ownSmallTexts);
            check(onlyKid.arcDevProgress == SDDPoints.ARC_BASE + SDDPoints.ARC_EFFECT
                    && onlyKid.acaResProgress == SDRPoints.ACA_BASE
                    && onlyKid.vsdcDevProgress == SDDPoints.VSDC_BASE
                    && onlyKid.vsdcResProgress == -(SDRPoints.VSDC_HINDER_ACHILLES * 2),
                    mode + " OnlyKid2 must boost only ARC factor");
            check(onlyKid.arcTooltipParas.size() == 2
                    && onlyKid.arcTooltipParas.get(1).contains("talented young pilot")
                    && onlyKid.acaResTooltipParas.size() == 2
                    && onlyKid.vsdcDevTooltipParas.size() == 1
                    && onlyKid.vsdcResTooltipParas.size() == 1,
                    mode + " OnlyKid2 tooltip mismatch");

            // 3. anhCompleteDelivery with active Standoff (both delivered, chargeMore=false, Volturn owned by diktat_achilles).
            TraceResult bothDeliv = runScenario(
                    "anh_completeDelivery", true, false, false, false, false, "diktat_achilles",
                    csv, scratch.resolve("both-" + mode));
            check(bothDeliv.events.contains("SELECTED:anhCompleteDelivery")
                    && bothDeliv.events.contains("FIRE_ALL:ANHRewardTrigger:[anhRewardLow]")
                    && bothDeliv.events.contains("FIRE_BEST:DialogOptionSelected:genericMarketArrivalEventContion")
                    && bothDeliv.events.contains("FIRE_ALL:ANHcheckSDRupdate:[ANHcheckSDRupdate]"),
                    mode + " CompleteDelivery trace mismatch: " + bothDeliv.events);
            check(bothDeliv.credits == 10000f && bothDeliv.anhCompleted && bothDeliv.anhMissionCompleted,
                    mode + " CompleteDelivery reward/flags mismatch");
            check(bothDeliv.arcDevProgress == SDDPoints.ARC_BASE
                    && bothDeliv.acaResProgress == SDRPoints.ACA_BASE + SDRPoints.ACA_EFFECT
                    && bothDeliv.vsdcDevProgress == SDDPoints.VSDC_BASE + SDDPoints.VSDC_EFFECT
                    && bothDeliv.vsdcResProgress == (SDRPoints.VSDC_HINDER_ACHILLES * 2) * 2,
                    mode + " CompleteDelivery must boost ACA + VSDC factors");
            check(bothDeliv.arcTooltipParas.size() == 1
                    && bothDeliv.acaResTooltipParas.size() == 3
                    && bothDeliv.acaResTooltipParas.get(2).contains("talented young pilot")
                    && bothDeliv.vsdcDevTooltipParas.size() == 2
                    && bothDeliv.vsdcDevTooltipParas.get(1).contains("retired general")
                    && bothDeliv.vsdcResTooltipParas.size() == 2
                    && bothDeliv.vsdcResTooltipParas.get(1).contains("experienced officer"),
                    mode + " CompleteDelivery tooltip mismatch");

            // 4. Negative controls: standoff inactive OR already completed -> ANHcheckSDRupdate must NOT fire.
            TraceResult noStandoff = runScenario(
                    "anh_diktatPatrolQuestEnd", false, false, true, false, false, "sindrian_diktat",
                    csv, scratch.resolve("neg-no-standoff-" + mode));
            check(noStandoff.events.contains("FIRE_ALL:ANHcheckSDRupdate:[]")
                    && noStandoff.devastationFactorClasses.equals(List.of(
                            "SDDInstabilityFactor", "SDDFuelFactor", "SDDHighCommandFactor"))
                    && noStandoff.resolutionFactorClasses.equals(List.of("SDRMacarioFactor")),
                    mode + " ANHcheckSDRupdate fired when askoniaStandoff=false");

            TraceResult doneStandoff = runScenario(
                    "anh_completeDelivery", true, true, false, false, false, "sindrian_diktat",
                    csv, scratch.resolve("neg-done-standoff-" + mode));
            check(doneStandoff.events.contains("FIRE_ALL:ANHcheckSDRupdate:[]")
                    && doneStandoff.devastationFactorClasses.equals(List.of(
                            "SDDInstabilityFactor", "SDDFuelFactor", "SDDHighCommandFactor"))
                    && doneStandoff.resolutionFactorClasses.equals(List.of("SDRMacarioFactor")),
                    mode + " ANHcheckSDRupdate fired when askoniaStandoffCompleted=true");
        }

        System.out.println("PASS VerifyAnhDeliveryNative: rules=10627, warnings="
                + stockRes.warnings.size()
                + ", questEnd(#11223)+onlyKid2+completeDelivery+ANHcheckSDRupdate(pos+neg)=OK");
    }
}
