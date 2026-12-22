import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.CargoAPI;
import com.fs.starfarer.api.campaign.FactionAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.InteractionDialogPlugin;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.RuleBasedDialog;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.VisualPanelAPI;
import com.fs.starfarer.api.campaign.econ.MarketAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.campaign.CharacterDataAPI;
import com.fs.starfarer.api.characters.ImportantPeopleAPI;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.impl.campaign.RuleBasedInteractionDialogPluginImpl;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireAll;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.campaign.rules.Memory;
import java.awt.Color;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Collection;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.json.JSONArray;
import org.json.JSONObject;

/** Isolated native RC9 Standfast dispatch probe comparing stock, baseline, and candidate. */
public final class VerifyStandfastDispatch {
    private static Method bestMethod, allMethod;

    private static void check(boolean ok, String msg) {
        VerifyAddTextSmall.check(ok, msg);
    }

    private static <T> T proxy(Class<T> type, java.lang.reflect.InvocationHandler h) {
        return VerifyAddTextSmall.proxy(type, h);
    }

    private static final class Scene {
        final MemoryAPI globalMem = new Memory();
        final MemoryAPI playerMem = new Memory();
        final MemoryAPI marketMem = new Memory();
        final MemoryAPI entityMem = new Memory();
        final MemoryAPI factionMem = new Memory();
        final MemoryAPI standfastMem = new Memory();
        final MemoryAPI standfastFactionMem = new Memory();
        final Map<String, MemoryAPI> scope = new HashMap<>();
        final List<String> trace = new ArrayList<>();
        final List<String> paragraphs = new ArrayList<>();
        final Map<String, String> options = new LinkedHashMap<>();
        final Map<String, Boolean> enabled = new LinkedHashMap<>();
        final Map<String, String> tooltips = new LinkedHashMap<>();
        final List<String> initialOptionsBeforeClear = new ArrayList<>();
        final Map<String, Object> persistentData = new HashMap<>();
        PersonAPI activePerson = null;
        boolean hasWeapons = false;
        float credits = 0f;
        boolean hasSupplies = false;
        final InteractionDialogAPI dialog;
        final RuleBasedDialog plugin;

        Scene(boolean metStandfast, boolean diktatComm, boolean reynardTalk, boolean raoAgreed, boolean hasCargo) throws Exception {
            this.hasWeapons = hasCargo;
            this.credits = hasCargo ? 200000f : 0f;
            this.hasSupplies = hasCargo;

            playerMem.set("$metStandfast", metStandfast);
            if (diktatComm) {
                playerMem.set("$commissionFactionId", "sindrian_diktat");
                playerMem.set("$fcm_faction", "sindrian_diktat");
            }
            if (reynardTalk) {
                globalMem.set("$sdr_reynardDoneSDRTalk", true);
                globalMem.set("$sdr_proReynard", true);
            }
            if (raoAgreed) {
                globalMem.set("$sdse_agreedToHelpRao", true);
            }
            entityMem.set("$id", "volturn_entity");
            entityMem.set("$hasMarket", true);
            standfastMem.set("$id", "standfast");
            standfastMem.set("$isPerson", true);
            marketMem.set("$id", "volturn");
            factionMem.set("$id", "sindrian_diktat");
            standfastFactionMem.set("$id", "luddic_church");

            scope.put("global", globalMem);
            scope.put("player", playerMem);
            scope.put("market", marketMem);
            scope.put("faction", factionMem);
            scope.put("entity", entityMem);
            scope.put("local", entityMem);

            var playerFaction = proxy(FactionAPI.class, (fp, fm, fa) -> switch (fm.getName()) {
                case "getId" -> "player";
                case "getCustomBoolean" -> false;
                case "getCustomFloat" -> 0f;
                case "isHostileTo" -> false;
                default -> throw new AssertionError("playerFaction:" + fm);
            });

            var standfastPerson = proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "standfast";
                case "getPostId" -> "shrine_priest";
                case "getMarket" -> null;
                case "hasTag" -> false;
                case "getMemory", "getMemoryWithoutUpdate" -> standfastMem;
                case "getFaction" -> proxy(FactionAPI.class, (fp, fm, fa) -> switch (fm.getName()) {
                    case "getId" -> "luddic_church";
                    case "getCustomBoolean" -> false;
                    case "getCustomFloat" -> 0f;
                    case "isHostileTo" -> false;
                    case "getMemory", "getMemoryWithoutUpdate" -> standfastFactionMem;
                    default -> throw new AssertionError("standfastFaction:" + fm);
                });
                default -> throw new AssertionError("standfast:" + m);
            });

            var personData = proxy(com.fs.starfarer.api.characters.ImportantPeopleAPI.PersonDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getPerson" -> standfastPerson;
                default -> throw new AssertionError("personData:" + m);
            });

            var people = proxy(ImportantPeopleAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getData" -> "standfast".equals(a[0]) ? personData : null;
                case "getPerson" -> "standfast".equals(a[0]) ? standfastPerson : null;
                default -> throw new AssertionError("people:" + m);
            });

            var cargo = proxy(CargoAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getCommodityQuantity" -> {
                    String cid = (String) a[0];
                    if ("hand_weapons".equals(cid)) yield hasWeapons ? 60f : 0f;
                    if ("supplies".equals(cid)) yield hasSupplies ? 300f : 0f;
                    yield 0f;
                }
                case "getCredits" -> new com.fs.starfarer.api.util.MutableValue(credits);
                case "getNumFighters", "getNumWeapons" -> 0;
                case "getQuantity" -> 0f;
                default -> throw new AssertionError("cargo:" + m);
            });

            var location = proxy(com.fs.starfarer.api.campaign.LocationAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getFleets", "getAllEntities" -> List.of();
                default -> throw new AssertionError("location:" + m);
            });

            var playerFleet = proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getCargo" -> cargo;
                case "getContainingLocation" -> location;
                default -> throw new AssertionError("fleet:" + m);
            });

            var charData = proxy(CharacterDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getMemory", "getMemoryWithoutUpdate" -> playerMem;
                default -> throw new AssertionError("charData:" + m);
            });

            var volturnMarket = proxy(MarketAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "volturn";
                case "getFactionId" -> "sindrian_diktat";
                case "getSize" -> 3;
                case "isPlayerOwned", "isInEconomy", "hasCondition", "isHidden" -> false;
                case "getMemory", "getMemoryWithoutUpdate" -> marketMem;
                case "getPlanetEntity", "getCommDirectory" -> null;
                case "getPeopleCopy" -> List.of();
                default -> throw new AssertionError("market:" + m);
            });

            var target = proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "volturn_entity";
                case "getMarket" -> volturnMarket;
                case "getCustomInteractionDialogImageVisual" -> null;
                case "getFaction" -> proxy(FactionAPI.class, (fp, fm, fa) -> switch (fm.getName()) {
                    case "getId" -> "sindrian_diktat";
                    case "getCustomBoolean" -> false;
                    case "getCustomFloat" -> 0f;
                    case "isHostileTo" -> false;
                    case "getMemory", "getMemoryWithoutUpdate" -> factionMem;
                    default -> throw new AssertionError("targetFaction:" + fm);
                });
                case "getMemory", "getMemoryWithoutUpdate" -> entityMem;
                case "getActivePerson" -> activePerson;
                case "setActivePerson" -> {
                    activePerson = (PersonAPI) a[0];
                    trace.add("setActivePerson:" + (activePerson == null ? "null" : activePerson.getId()));
                    yield null;
                }
                default -> throw new AssertionError("target:" + m);
            });

            var textPanel = proxy(TextPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "addParagraph" -> {
                    String para = (String) a[0];
                    check(!para.contains("Exception"), "runtime rule exception paragraph: " + para);
                    paragraphs.add(para);
                    trace.add("para:" + paragraphs.size());
                    yield null;
                }
                case "setFontSmallInsignia", "setFontInsignia", "highlightInLastPara", "setHighlightColorsInLastPara" -> null;
                default -> throw new AssertionError("textPanel:" + m);
            });

            var optionPanel = proxy(OptionPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "clearOptions" -> {
                    if (!options.isEmpty()) {
                        for (var e : options.entrySet()) {
                            initialOptionsBeforeClear.add(e.getKey() + "=" + e.getValue());
                        }
                    }
                    options.clear();
                    enabled.clear();
                    tooltips.clear();
                    trace.add("clearOptions");
                    yield null;
                }
                case "addOption" -> {
                    String label = (String) a[0];
                    String optId = (String) a[1];
                    options.put(optId, label);
                    enabled.put(optId, Boolean.TRUE);
                    trace.add("addOption:" + optId);
                    yield null;
                }
                case "setEnabled" -> {
                    String optId = (String) a[0];
                    boolean en = (Boolean) a[1];
                    enabled.put(optId, en);
                    trace.add("setEnabled:" + optId + "=" + en);
                    yield null;
                }
                case "setTooltip" -> {
                    String optId = (String) a[0];
                    String tip = (String) a[1];
                    tooltips.put(optId, tip);
                    trace.add("setTooltip:" + optId);
                    yield null;
                }
                case "setTooltipHighlights", "setShortcut", "setOptionColor", "removeOption" -> {
                    trace.add(m.getName() + ":" + a[0]);
                    yield null;
                }
                case "hasOptions" -> !options.isEmpty();
                default -> throw new AssertionError("optionPanel:" + m);
            });

            var visualPanel = proxy(VisualPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "showPersonInfo" -> {
                    trace.add("showPersonInfo:" + ((PersonAPI) a[0]).getId() + ":minimal=" + a[1] + ":rel=" + a[2]);
                    yield null;
                }
                case "showImagePortion", "showCore", "setVisualFade", "showLargePlanet" -> null;
                default -> {
                    trace.add("visual:" + m.getName());
                    yield null;
                }
            });

            var rulesProxy = proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getBestMatching" -> {
                    RuleAPI r = (RuleAPI) invokeStatic(bestMethod, a);
                    trace.add("best:" + a[1] + ":" + (r == null ? "none" : r.getId()));
                    yield r;
                }
                case "getAllMatching" -> {
                    @SuppressWarnings("unchecked")
                    List<RuleAPI> rs = (List<RuleAPI>) invokeStatic(allMethod, a);
                    List<String> rids = new ArrayList<>();
                    for (RuleAPI r : rs) rids.add(r.getId());
                    trace.add("all:" + a[1] + ":" + rids);
                    yield rs;
                }
                case "performTokenReplacement" -> a[1];
                default -> throw new AssertionError("rules:" + m);
            });

            var intelManager = proxy(com.fs.starfarer.api.campaign.comm.IntelManagerAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getIntel" -> List.of();
                default -> throw new AssertionError("intelManager:" + m);
            });

            Global.setSector(proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getRules" -> rulesProxy;
                case "getImportantPeople" -> people;
                case "getPlayerFleet" -> playerFleet;
                case "getCharacterData" -> charData;
                case "getMemory", "getMemoryWithoutUpdate" -> globalMem;
                case "getPlayerFaction" -> playerFaction;
                case "getFaction" -> null;
                case "getPersistentData" -> persistentData;
                case "getIntelManager" -> intelManager;
                default -> throw new AssertionError("sector:" + m);
            }));

            final RuleBasedDialog[] pluginHolder = new RuleBasedDialog[1];
            dialog = proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getInteractionTarget" -> target;
                case "getTextPanel" -> textPanel;
                case "getOptionPanel" -> optionPanel;
                case "getVisualPanel" -> visualPanel;
                case "getPlugin" -> pluginHolder[0];
                case "dismiss" -> { trace.add("dismiss"); yield null; }
                case "addOptionSelectedText", "makeOptionOpenCore", "setOptionOnEscape", "setOptionOnConfirm", "setPromptText" -> null;
                case "isCurrentOptionHadAConfirm" -> false;
                default -> throw new AssertionError("dialog:" + m);
            });
            plugin = (RuleBasedDialog) java.lang.reflect.Proxy.newProxyInstance(
                RuleBasedDialog.class.getClassLoader(),
                new Class<?>[] { com.fs.starfarer.api.campaign.InteractionDialogPlugin.class, RuleBasedDialog.class },
                (p, m, a) -> switch (m.getName()) {
                    case "notifyActivePersonChanged" -> {
                        if (activePerson != null) {
                            scope.put("local", activePerson.getMemory());
                            scope.put("personFaction", activePerson.getFaction().getMemory());
                            scope.put("entity", entityMem);
                        } else {
                            scope.put("local", entityMem);
                            scope.remove("entity");
                            scope.remove("personFaction");
                        }
                        trace.add("notifyActivePersonChanged");
                        yield null;
                    }
                    case "getMemoryMap" -> scope;
                    case "getContext" -> null;
                    default -> throw new AssertionError("plugin:" + m);
                }
            );
            pluginHolder[0] = plugin;
            // Mimic OpenCDE initial active person = standfast
            activePerson = standfastPerson;
            scope.put("local", standfastMem);
            scope.put("personFaction", standfastFactionMem);
        }
    }

    private static Object invokeStatic(Method m, Object[] a) throws Throwable {
        try {
            return m.invoke(null, a);
        } catch (InvocationTargetException e) {
            throw e.getCause();
        }
    }

    public static void main(String[] args) throws Throwable {
        check(args.length == 3, "usage: <mode> <dataRoot> <outJson>");
        String mode = args[0];
        String dataRoot = args[1];
        Path outJson = Path.of(args[2]);

        VerifyAddTextSmall.bootParser();
        Global.setSettings(proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getBoolean", "isDevMode" -> false;
            case "getFloat" -> 1f;
            case "getInt", "getCodeFor" -> 1;
            case "getColor" -> Color.WHITE;
            default -> throw new AssertionError("settings:" + m);
        }));

        var engine = Class.forName("com.fs.starfarer.campaign.rules.Rules");
        bestMethod = engine.getMethod("o00000", String.class, String.class, InteractionDialogAPI.class, Map.class);
        allMethod = engine.getMethod("\u00d200000", String.class, String.class, InteractionDialogAPI.class, Map.class);
        org.apache.log4j.Logger.getLogger(engine).setLevel(org.apache.log4j.Level.ERROR);

        var paths = Class.forName("com.fs.util.C");
        paths.getMethod("o00000", String.class, boolean.class, Object.class)
             .invoke(paths.getMethod("Object").invoke(null), dataRoot, false, null);
        engine.getMethod("o00000", String.class, Class.forName("com.fs.starfarer.loading.ResourceLoaderState"))
              .invoke(null, "data/campaign/rules.csv", null);

        // Verify retired rules are absent and expected Standfast PickGreeting bucket order holds
        @SuppressWarnings("unchecked")
        Collection<RuleAPI> pickGreetingRules = (Collection<RuleAPI>) engine.getMethod("o00000", String.class).invoke(null, "PickGreeting");
        List<String> standfastGreetings = new ArrayList<>();
        for (RuleAPI r : pickGreetingRules) {
            if (r.getId().toLowerCase().contains("standfast")) {
                standfastGreetings.add(r.getId());
            }
        }
        check(standfastGreetings.equals(List.of(
                "greetingStandfastDefault",
                "greetingStandfastSDcom",
                "SDRgreetingStandfastFromReynard",
                "SDRgreetingStandfastFromOrcus"
        )), mode + ": unexpected PickGreeting standfast order: " + standfastGreetings);

        for (String retiredTrig : List.of("StandfastOfferingOptionCheck")) {
            @SuppressWarnings("unchecked")
            Collection<RuleAPI> retiredBucket = (Collection<RuleAPI>) engine.getMethod("o00000", String.class).invoke(null, retiredTrig);
            check(retiredBucket == null || retiredBucket.isEmpty(), mode + ": retired trigger still loaded: " + retiredTrig);
        }

        JSONObject result = new JSONObject();
        result.put("mode", mode);
        result.put("standfastPickGreetingOrder", new JSONArray(standfastGreetings));

        // Branch 1: Met Standfast, non-Diktat, hasCargo=true
        Scene s1 = new Scene(true, false, false, false, true);
        check(FireBest.fire(null, s1.dialog, s1.scope, "OpenCDE"), mode + ": s1 OpenCDE failed");
        JSONObject b1 = new JSONObject();
        b1.put("trace", new JSONArray(s1.trace));
        b1.put("paragraphs", new JSONArray(s1.paragraphs));
        b1.put("options", new JSONObject(s1.options));
        b1.put("enabled", new JSONObject(s1.enabled));
        // Click standfastVSDC_offerHelp
        s1.scope.get("local").set("$option", "standfastVSDC_offerHelp", 0f);
        check(FireBest.fire(null, s1.dialog, s1.scope, "DialogOptionSelected"), mode + ": s1 offerHelp failed");
        b1.put("afterOfferHelpOptions", new JSONObject(s1.options));
        b1.put("afterOfferHelpEnabled", new JSONObject(s1.enabled));
        result.put("branch_default_non_diktat", b1);

        // Branch 2: Met Standfast, Diktat commission
        Scene s2 = new Scene(true, true, false, false, true);
        check(FireBest.fire(null, s2.dialog, s2.scope, "OpenCDE"), mode + ": s2 OpenCDE failed");
        JSONObject b2 = new JSONObject();
        b2.put("trace", new JSONArray(s2.trace));
        b2.put("initialOptionsBeforePopulateClear", new JSONArray(s2.initialOptionsBeforeClear));
        b2.put("paragraphs", new JSONArray(s2.paragraphs));
        b2.put("options", new JSONObject(s2.options));
        b2.put("enabled", new JSONObject(s2.enabled));
        b2.put("tooltips", new JSONObject(s2.tooltips));
        // Test cutCommLinkPolite direct route
        s2.scope.get("local").set("$option", "cutCommLinkPolite", 0f);
        check(FireBest.fire(null, s2.dialog, s2.scope, "DialogOptionSelected"), mode + ": s2 cutCommLinkPolite failed");
        b2.put("afterCutCommLinkPoliteTrace", new JSONArray(s2.trace.subList(s2.trace.size() - 2, s2.trace.size())));
        result.put("branch_sdcom_diktat", b2);

        // Branch 3: Unmet Standfast via Reynard (even if Diktat commissioned!)
        Scene s3 = new Scene(false, true, true, false, false);
        check(FireBest.fire(null, s3.dialog, s3.scope, "OpenCDE"), mode + ": s3 OpenCDE failed");
        JSONObject b3 = new JSONObject();
        b3.put("trace", new JSONArray(s3.trace));
        b3.put("options", new JSONObject(s3.options));
        result.put("branch_sdr_reynard", b3);

        // Branch 4: Unmet Standfast via Orcus Rao
        Scene s4 = new Scene(false, false, false, true, false);
        check(FireBest.fire(null, s4.dialog, s4.scope, "OpenCDE"), mode + ": s4 OpenCDE failed");
        JSONObject b4 = new JSONObject();
        b4.put("trace", new JSONArray(s4.trace));
        b4.put("options", new JSONObject(s4.options));
        result.put("branch_sdr_orcus", b4);

        Files.writeString(outJson, result.toString(2) + "\n", StandardCharsets.UTF_8);
        System.out.println("PASS " + mode + " native dispatch -> " + outJson);
    }
}
