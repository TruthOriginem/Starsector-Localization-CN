import com.fs.starfarer.api.FactoryAPI;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.PlanetAPI;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.StarSystemAPI;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.comm.IntelManagerAPI;
import com.fs.starfarer.api.campaign.econ.EconomyAPI;
import com.fs.starfarer.api.campaign.econ.MarketAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.characters.MutableCharacterStatsAPI;
import com.fs.starfarer.api.impl.campaign.intel.misc.LuddicShrineIntel;
import com.fs.starfarer.api.impl.campaign.missions.luddic.LuddicPilgrimsPath;
import com.fs.starfarer.api.impl.campaign.missions.luddic.LuddicPilgrimsPath.Stage;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.api.util.Misc.Token;
import com.fs.starfarer.campaign.rules.Memory;
import com.fs.starfarer.campaign.rules.Rules;
import com.fs.util.C;
import java.awt.Color;
import java.lang.reflect.Method;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.json.JSONArray;
import org.json.JSONObject;

/** The real pilgrimage mission and full RC9 table; campaign storage and UI are in-memory fixtures. */
public final class VerifyHesperusWrapup {
    private static final String CLICK = "DialogOptionSelected", XP = "LPPShrineVisitXP";
    private static final String INTERCEPT = "FireAllIntercept", RID = "lppHesperusShrineWrapUp";
    private static final String ACTION = "lpp_hesperusShrineWrapUp", VISIT = "$lpp_visitedShrineHesperus";
    private static final String ALL_VISITED = "$lpp_visitedAllShrines", STAGE = "$lpp_stage";
    private static final List<String> OTHER = List.of("volturn", "gilead", "jangala", "killa", "beholder_station");
    private static final List<String> TRACE = new ArrayList<>(), BODIES = new ArrayList<>();
    private static Method best, all;
    private static String body, leave;

    private static void check(boolean ok, String message) {
        VerifyAddTextSmall.check(ok, message);
    }

    private static final class Mission extends LuddicPilgrimsPath {
        final List<String> calls = new ArrayList<>();

        void start(MarketAPI hesperus, InteractionDialogAPI dialog, Map<String, MemoryAPI> mem, int history) {
            check(super.create(hesperus, false), "real LuddicPilgrimsPath.create returned false");
            setCurrentStage(Stage.VISIT_SHRINES, dialog, mem);
            // A sixth-visit save already contains five paid rewards. No reward method is overridden.
            num_rewards_given = history;
        }

        int rewardCount() { return num_rewards_given; }

        @Override public boolean callEvent(String ruleId, InteractionDialogAPI dialog, List<Token> params,
                                          Map<String, MemoryAPI> mem) {
            var action = params.get(0).getString(mem);
            boolean result = super.callEvent(ruleId, dialog, params, mem);
            check(result, "real mission action failed: " + action);
            calls.add(action);
            TRACE.add("call:" + action + ":" + getCurrentStage());
            return result;
        }
    }

    private static final class Site {
        final MemoryAPI orbit = new Memory(), surface = new Memory(), marketMemory = new Memory();
        final MarketAPI market;
        final SectorEntityToken primary;
        final PlanetAPI planet;

        MarketAPI market() { return market; }

        Site(String id) {
            planet = VerifyAddTextSmall.proxy(PlanetAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getMemoryWithoutUpdate", "getMemory" -> surface;
                case "getMarket" -> market();
                case "getId" -> id;
                default -> throw new AssertionError(m);
            });
            primary = VerifyAddTextSmall.proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getMemoryWithoutUpdate", "getMemory" -> orbit;
                case "getMarket" -> market();
                case "getId" -> id + "_orbit";
                default -> throw new AssertionError(m);
            });
            market = VerifyAddTextSmall.proxy(MarketAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> id;
                case "getMemoryWithoutUpdate", "getMemory" -> marketMemory;
                case "isPlanetConditionMarketOnly" -> false;
                case "getPlanetEntity" -> planet;
                case "getPrimaryEntity" -> primary;
                default -> throw new AssertionError(m);
            });
        }
    }

    private static final class Scene {
        final Map<String, Site> sites = new HashMap<>();
        final Map<String, MemoryAPI> scopes = new HashMap<>();
        final MemoryAPI global = new Memory(), local = new Memory();
        final List<LuddicShrineIntel> intel = new ArrayList<>();
        final List<String> text = new ArrayList<>(), menu = new ArrayList<>(), xpRows = new ArrayList<>();
        final List<Long> awards = new ArrayList<>();
        final Site site = new Site("hesperus");
        final InteractionDialogAPI dialog;
        final Mission mission;
        int intelAdds, intelNotices;

        Scene(String label, boolean active, int history) {
            TRACE.add("scene:" + label);
            sites.put("hesperus", site);
            for (var id : OTHER) sites.put(id, new Site(id));
            scopes.put("global", global);
            scopes.put("local", local);
            scopes.put("entity", site.orbit);
            scopes.put("market", site.marketMemory);
            scopes.put("player", new Memory());
            site.marketMemory.set("$id", "hesperus");
            local.set("$id", "hesperus");
            if (history == 5) {
                var flags = List.of("Volturn", "Gilead", "Jangala", "Killa", "BeholderStation");
                for (int i = 0; i < OTHER.size(); ++i) {
                    var other = sites.get(OTHER.get(i));
                    other.surface.set("$visitedShrine", true);
                    intel.add(new LuddicShrineIntel(other.planet));
                    global.set("$lpp_visitedShrine" + flags.get(i), true);
                }
            }
            var panel = VerifyAddTextSmall.proxy(TextPanelAPI.class, (p, m, a) -> {
                check(m.getName().equals("addParagraph") && a[0] instanceof String, m.toString());
                text.add((String) a[0]);
                return null;
            });
            var options = VerifyAddTextSmall.proxy(OptionPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "clearOptions" -> { menu.clear(); TRACE.add("menu:clear"); yield null; }
                case "addOption" -> {
                    check(a[0].equals(leave) && a[1].equals("shrineDoLeave"), "unexpected leave option");
                    menu.add((String) a[1]);
                    TRACE.add("menu:shrineDoLeave");
                    yield null;
                }
                default -> throw new AssertionError(m);
            });
            dialog = VerifyAddTextSmall.proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getInteractionTarget" -> site.primary;
                case "getTextPanel" -> panel;
                case "getOptionPanel" -> options;
                default -> throw new AssertionError(m);
            });
            var manager = VerifyAddTextSmall.proxy(IntelManagerAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getIntel" -> {
                    check(a[0] == LuddicShrineIntel.class, "unexpected intel query");
                    yield List.copyOf(intel);
                }
                case "addIntel" -> {
                    var entry = (LuddicShrineIntel) a[0];
                    check(entry.getEntity() == site.planet && a[1].equals(true) && a[2] == panel,
                        "wrong shrine intel target");
                    intel.add(entry);
                    ++intelAdds;
                    TRACE.add("intel:add:hesperus-planet");
                    yield null;
                }
                case "addIntelToTextPanel" -> {
                    if (a[0] instanceof Mission updated) {
                        check(a[1] == panel, "unexpected mission update panel");
                        TRACE.add("intel:mission-stage:" + updated.getCurrentStage());
                        yield null;
                    }
                    check(a[0] == intel.get(intel.size() - 1) && a[1] == panel
                        && LuddicShrineIntel.isVisited(site.planet), "visited intel notification");
                    ++intelNotices;
                    TRACE.add("intel:visited-notice");
                    yield null;
                }
                default -> throw new AssertionError(m);
            });
            var stats = VerifyAddTextSmall.proxy(MutableCharacterStatsAPI.class, (p, m, a) -> {
                check(m.getName().equals("addXP") && a.length == 2 && a[1] == panel,
                    "unexpected statistics call " + m);
                check(site.surface.getBoolean("$visitedShrine") && !global.getBoolean(VISIT),
                    "reward must follow shrine intel and precede mission visited flag");
                awards.add((Long) a[0]);
                TRACE.add("xp:add:" + a[0]);
                return null;
            });
            var economy = VerifyAddTextSmall.proxy(EconomyAPI.class, (p, m, a) -> {
                check(m.getName().equals("getMarket") && sites.containsKey(a[0]), m.toString());
                return sites.get(a[0]).market;
            });
            var rules = VerifyAddTextSmall.proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getBestMatching" -> {
                    check(a[3] == scopes, "memory rebound");
                    var rule = (RuleAPI) best.invoke(null, a);
                    if (a[1].equals(INTERCEPT)) {
                        check(rule == null, "unexpected intercept");
                        TRACE.add("intercept:none");
                    } else {
                        check(a[1].equals(CLICK) && rule != null && rule.getId().equals(RID), "click winner");
                        TRACE.add("winner:" + rule.getId());
                    }
                    yield rule;
                }
                case "getAllMatching" -> {
                    check(a[1].equals(XP) && a[3] == scopes && XP.equals(site.orbit.getString("$fireAllTrigger")),
                        "unexpected XP trigger or memory");
                    @SuppressWarnings("unchecked") var selected = (List<RuleAPI>) all.invoke(null, a);
                    var ids = selected.stream().map(RuleAPI::getId).toList();
                    xpRows.addAll(ids);
                    TRACE.add("reward-bucket:" + ids);
                    yield selected;
                }
                case "performTokenReplacement" -> {
                    check(!((String) a[1]).contains("$"), "unexpected display token");
                    yield a[1];
                }
                default -> throw new AssertionError(m);
            });
            Global.setSector(VerifyAddTextSmall.proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getRules" -> rules;
                case "getIntelManager" -> manager;
                case "getPlayerStats" -> stats;
                case "getMemoryWithoutUpdate", "getMemory" -> global;
                case "getEconomy" -> economy;
                case "getStarSystem" -> {
                    var id = a[0].equals("yma") ? "killa" : "beholder_station";
                    check(a[0].equals("yma") || a[0].equals("kumari kandam"), "unexpected system lookup");
                    yield VerifyAddTextSmall.proxy(StarSystemAPI.class, (q, n, v) -> {
                        check(n.getName().equals("getEntitiesWithTag") && v[0].equals("luddic_shrine"), n.toString());
                        return List.of(sites.get(id).primary);
                    });
                }
                default -> throw new AssertionError(m);
            }));
            mission = active ? new Mission() : null;
            if (active) {
                mission.start(site.market, dialog, scopes, history);
                check(global.get("$lpp_ref") == mission && global.getBoolean("$lpp_inProgress"), "mission setup");
            }
        }

        void wrap(String label, boolean reward, int history, boolean initialized, boolean finalVisit) {
            local.set("$option", ACTION);
            site.marketMemory.set("$bribedIntoHesperus", true);
            global.set("$lpp_hesperusWait", true);
            int beforeTexts = text.size(), beforeXP = awards.size(), beforeRows = xpRows.size();
            int beforeCalls = mission == null ? 0 : mission.calls.size();
            TRACE.add("click:" + label);
            check(FireBest.fire(null, dialog, scopes, CLICK), "no native wrap-up winner");
            check(text.subList(beforeTexts, text.size()).equals(List.of(body)), "body drift: " + text);
            BODIES.add(text.get(beforeTexts));
            check(menu.equals(List.of("shrineDoLeave")), "leave menu missing");
            check(site.surface.getBoolean("$visitedShrine") && !site.orbit.contains("$visitedShrine")
                && !site.marketMemory.contains("$visitedShrine"), "visit scope must be planet memory");
            check(!global.contains("$lpp_hesperusWait") && !site.marketMemory.contains("$bribedIntoHesperus"),
                "visit cleanup failed");
            check(intelAdds == 1 && intelNotices == 1 && intel.size() == history + 1, "duplicate shrine intel");
            var newAwards = awards.subList(beforeXP, awards.size());
            check(newAwards.equals(reward ? List.of(12000L + history * 2000L) : List.of()), "wrong XP " + newAwards);
            check(xpRows.subList(beforeRows, xpRows.size()).equals(reward ? List.of("lppShrineGiveXPHesperus") : List.of()),
                "wrong XP bucket winner");
            check(global.getBoolean(VISIT) == initialized && global.getBoolean(ALL_VISITED) == finalVisit,
                "mission visit flags");
            if (mission != null) {
                check(mission.calls.subList(beforeCalls, mission.calls.size()).equals(reward
                    ? List.of("giveVisitXP", "checkShrinesVisited", "updateStage", "updateData") : List.of()),
                    "wrong mission callbacks");
                Stage stage = finalVisit ? Stage.RETURN_TO_GILEAD : Stage.VISIT_SHRINES;
                check(mission.getCurrentStage() == stage && stage.name().equals(local.getString(STAGE)),
                    "stage or interaction memory not updated: " + mission.getCurrentStage() + "/" + local.get(STAGE));
                check(mission.rewardCount() == history + 1, "mission reward counter");
                check(sites.get("gilead").marketMemory.getBoolean("$lpp_finishPilgrimage") == finalVisit,
                    "Gilead handoff flag");
            }
            TRACE.add("state:planet-visited,mission-visited=" + initialized + ",all=" + finalVisit + ",cleanup=true");
        }
    }

    public static void main(String[] args) throws Exception {
        VerifyAddTextSmall.bootParser();
        Global.setSettings(VerifyAddTextSmall.proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "isDevMode", "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getColor" -> Color.WHITE;
            default -> throw new AssertionError(m);
        }));
        Global.setFactory(VerifyAddTextSmall.proxy(FactoryAPI.class, (p, m, a) -> {
            check(m.getName().equals("createCargo"), m.toString());
            return null; // Mission setup creates cargo containers which this route never uses.
        }));
        var oracle = new JSONObject(Files.readString(Path.of(args[1])));
        body = oracle.getString("text").trim();
        leave = oracle.getString("leave");
        C.Object().Õ00000(Path.of(args[0]).toString());
        Rules.class.getMethod("o00000", String.class, Class.forName("com.fs.starfarer.loading.ResourceLoaderState"))
            .invoke(null, "data/campaign/rules.csv", null);
        var sig = new Class<?>[] {String.class, String.class, InteractionDialogAPI.class, Map.class};
        best = Rules.class.getMethod("o00000", sig);
        all = Rules.class.getMethod("Ò00000", sig);
        check(Rules.o00000(CLICK).size() == 6546 && Rules.o00000(INTERCEPT).size() == 1
            && Rules.o00000(XP).size() == 6, "full RC9 dispatch buckets");
        var first = new Scene("active:first-site", true, 0);
        first.wrap("first", true, 0, true, false);
        first.wrap("replayed", false, 0, true, false);
        new Scene("inactive:no-reward", false, 0).wrap("inactive", false, 0, false, false);
        new Scene("active:sixth-site", true, 5).wrap("sixth", true, 5, true, true);
        Files.writeString(Path.of(args[2]), new JSONArray(TRACE).toString(2) + "\n");
        Files.writeString(Path.of(args[3]), new JSONArray(BODIES).toString(2) + "\n");
        System.out.println("PASS 4 clicks, " + TRACE.size() + " control events, real shrine state and XP 12000/22000");
    }
}
