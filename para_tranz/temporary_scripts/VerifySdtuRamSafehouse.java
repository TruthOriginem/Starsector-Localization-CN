import com.fs.starfarer.api.FactoryAPI;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.CargoAPI;
import com.fs.starfarer.api.campaign.CharacterDataAPI;
import com.fs.starfarer.api.campaign.CommDirectoryAPI;
import com.fs.starfarer.api.campaign.CommDirectoryEntryAPI;
import com.fs.starfarer.api.campaign.FactionAPI;
import com.fs.starfarer.api.campaign.FleetDataAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.InteractionDialogPlugin;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.PlanetAPI;
import com.fs.starfarer.api.campaign.RepLevel;
import com.fs.starfarer.api.campaign.RuleBasedDialog;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.VisualPanelAPI;
import com.fs.starfarer.api.campaign.econ.CommoditySpecAPI;
import com.fs.starfarer.api.campaign.econ.MarketAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.characters.FullName;
import com.fs.starfarer.api.characters.FullName.Gender;
import com.fs.starfarer.api.characters.ImportantPeopleAPI;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.impl.campaign.CoreRuleTokenReplacementGeneratorImpl;
import com.fs.starfarer.api.impl.campaign.rulecmd.CallEvent.CallableEvent;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.api.util.Misc.Token;
import com.fs.starfarer.campaign.rules.Memory;
import com.fs.starfarer.campaign.rules.Rules;
import com.fs.util.C;
import java.awt.Color;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.regex.Matcher;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Full-table Windows RC9 native dispatch & branch probe for sdtuRamSafehouse*.
 * Covers SDTURamPrepOptions/SDTURamMarineCheck, SDTURamSafehouseFlavor,
 * SDTURamSafehouseReactions + SDTURamWeaponCheck (D1..D6) + held Safehouse5,
 * Raid/Execution/Macario entry ($playerName), Revenge1..3 + SDTURamMacarioWeaponCheck
 * (None1..2, A..F, F1..F3) + SDTURamMacarioWepDropOpt (RemoveCommodity marines),
 * hyphenated Sit/Stand options (10-2/10-3), and Safehouse11 -> SDTUMacarioIntroHub.
 */
public final class VerifySdtuRamSafehouse {
    private static final String CLICK = "DialogOptionSelected";
    private static final String INTERCEPT = "FireAllIntercept";
    private static final String PREP_OPTS = "SDTURamPrepOptions";
    private static final List<String> TRACE = new ArrayList<>();
    private static final Map<String, String> BODIES = new TreeMap<>();
    private static final Map<String, List<String>> MENUS = new TreeMap<>();
    private static final Map<String, Object> CARGO_LOG = new TreeMap<>();
    private static JSONObject rows;
    private static Set<String> targets, neighbors, held;
    private static Method best, all;
    private static int dispatches;

    private static void check(boolean ok, String message) {
        VerifyAddTextSmall.check(ok, message);
    }

    private static final class Scene {
        final String name;
        final MemoryAPI local = new Memory(), entity = new Memory(), global = new Memory(), player = new Memory();
        final MemoryAPI marketMem = new Memory(), factionMem = new Memory(), personFactionMem = new Memory();
        final Map<String, MemoryAPI> mem = new HashMap<>();
        final Map<String, Object> persistentData = new HashMap<>();
        final Map<String, String> menu = new LinkedHashMap<>();
        final List<String> winners = new ArrayList<>(), paragraphs = new ArrayList<>();
        final List<RuleAPI> publishers = new ArrayList<>();
        final CoreRuleTokenReplacementGeneratorImpl tokenGen = new CoreRuleTokenReplacementGeneratorImpl();
        final SectorEntityToken target;
        final InteractionDialogAPI dialog;
        final PersonAPI[] activePerson = new PersonAPI[1];
        float marines;
        boolean smallFont;
        boolean macarioHidden = true;

        Scene(
                String name,
                boolean gotMarines,
                boolean gotWire,
                boolean gotWeapon,
                String weaponFlag,
                boolean sworeRevenge,
                boolean lostDuel,
                boolean wonDuel,
                float initialMarines,
                int marineLosses) {
            this.name = name;
            this.marines = initialMarines;
            TRACE.add("scene:" + name);
            mem.put("local", local);
            mem.put("entity", entity);
            mem.put("global", global);
            mem.put("player", player);
            mem.put("market", marketMem);
            mem.put("faction", factionMem);
            mem.put("personFaction", personFactionMem);

            global.set("$isDevMode", false, 0f);
            global.set("$sdtu_stage", "MEET_RAM", 0f);
            global.set("$sdtu_marineLosses", marineLosses, 0f);
            player.set("$marines", (int) initialMarines, 0f);
            player.set("$sdtu_gotMarines", gotMarines, 0f);
            player.set("$sdtu_gotWire", gotWire, 0f);
            player.set("$sdtu_gotWeapon", gotWeapon, 0f);
            if (weaponFlag != null) {
                player.set(weaponFlag, true, 0f);
            }
            player.set("$sworeRevengeOnRam", sworeRevenge, 0f);
            player.set("$soe_lostDuel", lostDuel, 0f);
            player.set("$soe_wonDuel", wonDuel, 0f);
            player.set("$fcm_faction", "independent", 0f);
            player.set("$commissionFactionId", "independent", 0f);
            player.set("$sd_trueBeliever", 0, 0f);

            var ref = VerifyAddTextSmall.proxy(CallableEvent.class, (p, m, a) -> {
                check(m.getName().equals("callEvent"), m.toString());
                var ruleId = (String) a[0];
                @SuppressWarnings("unchecked") var tokens = (List<Token>) a[2];
                var action = tokens.get(0).getString(mem);
                TRACE.add("call:" + ruleId + ":" + action);
                if ("updateData".equals(action)) {
                    mem.get("local").set("$sdtu_marineLosses", marineLosses, 0f);
                }
                return true;
            });
            global.set("$sdtu_ref", ref, 0f);

            var fullName = new FullName("Alex", "Fixture", Gender.MALE);
            var playerPerson = VerifyAddTextSmall.proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
                case "isMale" -> true;
                case "getName" -> fullName;
                case "getFaction", "getRank", "getPost" -> null;
                default -> throw new AssertionError(m);
            });
            var charData = VerifyAddTextSmall.proxy(CharacterDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getName" -> "Alex Fixture";
                case "getPerson" -> playerPerson;
                case "getHonorific" -> null;
                case "getMemoryWithoutUpdate" -> player;
                default -> throw new AssertionError(m);
            });

            factionMem.set("$id", "sindrian_diktat", 0f);
            var macarioMem = new Memory();
            var macarioFaction = VerifyAddTextSmall.proxy(FactionAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getMemory" -> factionMem;
                case "getId" -> "sindrian_diktat";
                case "getDisplayName", "getDisplayNameLong" -> "Sindrian Diktat";
                case "getDisplayNameWithArticle", "getDisplayNameLongWithArticle" -> "the Sindrian Diktat";
                case "getEntityNamePrefix" -> "Sindrian";
                case "getPersonNamePrefixAOrAn" -> "a";
                case "getDisplayNameIsOrAre" -> "is";
                case "getRelationship" -> 0f;
                case "isAtWorst" -> RepLevel.NEUTRAL.isAtWorst((RepLevel) a[1]);
                case "isAtBest" -> RepLevel.NEUTRAL.isAtBest((RepLevel) a[1]);
                default -> throw new AssertionError(m);
            });
            var macarioCommEntry = VerifyAddTextSmall.proxy(CommDirectoryEntryAPI.class, (p, m, a) -> switch (m.getName()) {
                case "setHidden" -> {
                    macarioHidden = (Boolean) a[0];
                    TRACE.add("personHidden:macario:" + macarioHidden);
                    yield null;
                }
                default -> throw new AssertionError(m);
            });
            var macarioCommDir = VerifyAddTextSmall.proxy(CommDirectoryAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getEntryForPerson" -> {
                    check("macario".equals(a[0]), "unexpected getEntryForPerson: " + a[0]);
                    yield macarioCommEntry;
                }
                case "getEntriesCopy" -> List.of();
                default -> throw new AssertionError(m);
            });
            var macarioMarket = VerifyAddTextSmall.proxy(MarketAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getCommDirectory" -> macarioCommDir;
                case "getName" -> "Sindria";
                case "getMemoryWithoutUpdate" -> marketMem;
                default -> throw new AssertionError(m);
            });
            var ramMem = new Memory();
            var ramPerson = VerifyAddTextSmall.proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "ram";
                case "getMemory" -> ramMem;
                case "getFaction" -> macarioFaction;
                case "getMarket" -> macarioMarket;
                case "isMale" -> true;
                case "getName" -> new FullName("Yannick", "Ram", Gender.MALE);
                case "getRank" -> "Captain";
                case "getPost" -> "Internal Security";
                default -> throw new AssertionError(m);
            });
            var ramData = VerifyAddTextSmall.proxy(ImportantPeopleAPI.PersonDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getPerson" -> ramPerson;
                default -> throw new AssertionError(m);
            });
            var macarioPerson = VerifyAddTextSmall.proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "macario";
                case "getMemory" -> macarioMem;
                case "getFaction" -> macarioFaction;
                case "getMarket" -> macarioMarket;
                case "isMale" -> true;
                case "getName" -> new FullName("Dolos", "Macario", Gender.MALE);
                case "getRank" -> "Chief High Inspector-General";
                case "getPost" -> "Internal Security";
                default -> throw new AssertionError(m);
            });
            var macarioData = VerifyAddTextSmall.proxy(ImportantPeopleAPI.PersonDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getPerson" -> macarioPerson;
                default -> throw new AssertionError(m);
            });
            var people = VerifyAddTextSmall.proxy(ImportantPeopleAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getData" -> switch ((String) a[0]) {
                    case "macario" -> macarioData;
                    case "ram" -> ramData;
                    default -> throw new AssertionError("unexpected important person: " + a[0]);
                };
                case "getPerson" -> switch ((String) a[0]) {
                    case "macario" -> macarioPerson;
                    case "ram" -> ramPerson;
                    default -> null;
                };
                default -> throw new AssertionError(m);
            });

            var volturnPlanet = VerifyAddTextSmall.proxy(PlanetAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getName" -> "Volturn";
                default -> throw new AssertionError(m);
            });
            var volturnMarket = VerifyAddTextSmall.proxy(MarketAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getPlanetEntity" -> volturnPlanet;
                case "getCommDirectory" -> macarioCommDir;
                case "getPeopleCopy" -> List.of();
                case "getName" -> "Volturn";
                case "getMemoryWithoutUpdate" -> marketMem;
                default -> throw new AssertionError(m);
            });

            target = VerifyAddTextSmall.proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getMarket" -> volturnMarket;
                case "getFaction" -> macarioFaction;
                case "getActivePerson" -> activePerson[0];
                case "setActivePerson" -> {
                    activePerson[0] = (PersonAPI) a[0];
                    TRACE.add("activePerson:" + (activePerson[0] == null ? "null" : activePerson[0].getId()));
                    yield null;
                }
                case "getCustomInteractionDialogImageVisual", "getCustomEntityType",
                     "getLocation", "getContainingLocation" -> null;
                case "getName" -> "Volturn";
                case "getMemoryWithoutUpdate", "getMemory" -> entity;
                case "hashCode" -> System.identityHashCode(p);
                case "equals" -> p == a[0];
                case "toString" -> "VolturnFixture";
                default -> throw new AssertionError(m);
            });

            var cargo = VerifyAddTextSmall.proxy(CargoAPI.class, (p, m, a) -> switch (m.getName()) {
                case "removeCommodity" -> {
                    check("marines".equals(a[0]), "unexpected commodity removed: " + a[0]);
                    float qty = (Float) a[1];
                    marines = Math.max(0f, marines - qty);
                    TRACE.add("cargo:remove:marines:" + (int) qty + "->left:" + (int) marines);
                    yield null;
                }
                case "getCommodityQuantity" -> {
                    check("marines".equals(a[0]), "unexpected commodity query: " + a[0]);
                    yield marines;
                }
                default -> throw new AssertionError(m);
            });
            var fleetData = VerifyAddTextSmall.proxy(FleetDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getMembersListCopy" -> List.of();
                default -> throw new AssertionError(m);
            });
            var fleet = VerifyAddTextSmall.proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getFleetData" -> fleetData;
                case "getCommander" -> playerPerson;
                case "getName" -> "Player Fleet Fixture";
                case "getCargo" -> cargo;
                case "getMarket", "getFaction", "getActivePerson" -> null;
                default -> throw new AssertionError(m);
            });
            var factory = VerifyAddTextSmall.proxy(FactoryAPI.class, (p, m, a) -> switch (m.getName()) {
                case "createMemory" -> new Memory();
                default -> throw new AssertionError(m);
            });
            var panel = VerifyAddTextSmall.proxy(TextPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "setFontSmallInsignia" -> { smallFont = true; yield null; }
                case "setFontInsignia" -> { smallFont = false; yield null; }
                case "addParagraph" -> {
                    check(a[0] instanceof String, m.toString());
                    if (!smallFont) {
                        paragraphs.add((String) a[0]);
                    } else {
                        TRACE.add("smallPara");
                    }
                    yield null;
                }
                case "addPara" -> {
                    check(a[0] instanceof String, m.toString());
                    if (smallFont) {
                        TRACE.add("smallAddPara");
                        CARGO_LOG.put("lastLossPara", a[0]);
                    } else {
                        paragraphs.add((String) a[0]);
                    }
                    yield null;
                }
                case "highlightInLastPara" -> {
                    String[] hl = (String[]) a[a.length - 1];
                    if (!smallFont) {
                        check(!paragraphs.isEmpty(), "highlightInLastPara with empty paragraphs");
                        String last = paragraphs.get(paragraphs.size() - 1);
                        for (String token : hl) {
                            check(last.contains(token),
                                    name + ": highlight target '" + token + "' not found in paragraph: " + last);
                        }
                        TRACE.add("highlight:" + Arrays.toString(hl));
                    } else {
                        TRACE.add("smallHighlight:" + Arrays.toString(hl));
                    }
                    yield null;
                }
                default -> throw new AssertionError(m);
            });
            var options = VerifyAddTextSmall.proxy(OptionPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "clearOptions" -> { menu.clear(); TRACE.add("clear"); yield null; }
                case "addOption" -> {
                    var label = (String) a[0];
                    var id = (String) a[1];
                    check(publishers.stream().flatMap(r -> r.getOptions().stream())
                            .anyMatch(o -> o.id.equals(id) && (o.text.equals(label) || tokens(null, o.text).equals(label))),
                            "unexpected option: " + id + " " + label);
                    check(menu.put(id, label) == null, "duplicate menu option: " + id);
                    TRACE.add("add:" + id);
                    yield null;
                }
                case "setTooltip" -> {
                    TRACE.add("tooltip:" + a[0] + ":" + a[1]);
                    yield null;
                }
                case "setTooltipHighlights" -> {
                    TRACE.add("tooltipHl:" + a[0]);
                    yield null;
                }
                case "setTooltipHighlightColors" -> null;
                case "setEnabled" -> {
                    TRACE.add("enabled:" + a[0] + ":" + a[1]);
                    yield null;
                }
                default -> throw new AssertionError(m);
            });
            var visual = VerifyAddTextSmall.proxy(VisualPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "showLargePlanet" -> { TRACE.add("visual:largePlanet"); yield null; }
                case "showPlanetInfo" -> { TRACE.add("visual:planetInfo"); yield null; }
                case "showPersonInfo" -> {
                    var person = (PersonAPI) a[0];
                    TRACE.add("visual:person:" + person.getId());
                    yield null;
                }
                case "fadeVisualOut" -> { TRACE.add("visual:fadeOut"); yield null; }
                default -> throw new AssertionError(m);
            });
            var plugin = (InteractionDialogPlugin) Proxy.newProxyInstance(
                    InteractionDialogPlugin.class.getClassLoader(),
                    new Class<?>[] {InteractionDialogPlugin.class, RuleBasedDialog.class},
                    (p, m, a) -> switch (m.getName()) {
                        case "notifyActivePersonChanged" -> {
                            TRACE.add("notifyActivePersonChanged");
                            if (activePerson[0] != null) {
                                mem.put("local", activePerson[0].getMemory());
                                mem.put("personFaction", activePerson[0].getFaction().getMemory());
                            } else {
                                mem.put("local", local);
                            }
                            yield null;
                        }
                        default -> throw new AssertionError(m);
                    });
            dialog = VerifyAddTextSmall.proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getTextPanel" -> panel;
                case "getOptionPanel" -> options;
                case "getVisualPanel" -> visual;
                case "getInteractionTarget" -> target;
                case "getPlugin" -> plugin;
                case "showCustomVisualDialog" -> null;
                default -> throw new AssertionError(m);
            });
            var rules = VerifyAddTextSmall.proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getBestMatching" -> {
                    check(a[3] == mem, "wrong scopes");
                    var trigger = (String) a[1];
                    var rule = (RuleAPI) best.invoke(null, a);
                    if (trigger.equals(INTERCEPT)) {
                        check(rule == null, "unexpected global intercept");
                        TRACE.add("intercept:none");
                    } else {
                        check(rule != null, "missing winner for " + trigger);
                        winners.add(rule.getId());
                        record("best:", List.of(rule));
                    }
                    yield rule;
                }
                case "getAllMatching" -> {
                    var trigger = (String) a[1];
                    check(a[3] == mem && trigger.equals(mem.get("entity").getString("$fireAllTrigger")),
                            "wrong FireAll: " + trigger);
                    @SuppressWarnings("unchecked") var found = (List<RuleAPI>) all.invoke(null, a);
                    record("all:" + trigger + ":", found);
                    yield found;
                }
                case "performTokenReplacement" -> tokens((String) a[0], (String) a[1]);
                default -> throw new AssertionError(m);
            });
            Global.setSector(VerifyAddTextSmall.proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getRules" -> rules;
                case "getPlayerFleet" -> fleet;
                case "getPlayerPerson" -> playerPerson;
                case "getCharacterData" -> charData;
                case "getFactory" -> factory;
                case "getMemory" -> global;
                case "getPersistentData" -> persistentData;
                case "getImportantPeople" -> people;
                case "getFaction" -> macarioFaction;
                default -> throw new AssertionError(m);
            }));
        }

        String tokens(String ruleId, String value) {
            var map = tokenGen.getTokenReplacements(ruleId, target, mem);
            var keys = new ArrayList<>(map.keySet());
            keys.sort(Comparator.comparingInt(String::length).reversed());
            String result = value;
            for (var key : keys) {
                var val = map.get(key);
                if (val == null) val = "null";
                result = result.replaceAll("(?s)\\" + key, Matcher.quoteReplacement(val));
            }
            check(!result.contains("$"), "unresolved token in " + ruleId + ": " + result);
            return result;
        }

        void record(String label, List<RuleAPI> rules) {
            var ids = rules.stream().map(RuleAPI::getId).toList();
            for (var id : ids) check(rows.has(id), "unexpected rule: " + id);
            publishers.addAll(rules);
            TRACE.add(label + ids);
        }

        void dispatch(String trigger, String keyTag, List<String> expectedWinners, List<String> expectedMenu)
                throws Exception {
            TRACE.add("dispatch:" + trigger + ":" + keyTag);
            ++dispatches;
            winners.clear();
            paragraphs.clear();
            publishers.clear();
            check(FireBest.fire(null, dialog, mem, trigger), "no native dispatch: " + trigger);
            check(winners.equals(expectedWinners),
                    name + "@" + keyTag + " expected winners " + expectedWinners + " but got " + winners);

            var expectedBodies = new LinkedHashMap<String, String>();
            for (var rule : publishers) {
                var id = rule.getId();
                var cell = rows.getString(id);
                var variants = rule.getText();
                if (cell.isBlank()) {
                    check(variants.stream().allMatch(String::isBlank), "unexpected native text: " + id);
                    continue;
                }
                check(variants.size() == 1, "not a single native body: " + id);
                var body = variants.get(0);
                check(body.strip().equals(cell.strip()), "parser changed body content: " + id);
                check(expectedBodies.put(id, tokens(id, body)) == null, "duplicate body publisher: " + id);
            }
            var rendered = new ArrayList<String>();
            for (var actual : paragraphs) {
                var id = expectedBodies.entrySet().stream().filter(e -> e.getValue().equals(actual))
                        .map(Map.Entry::getKey).findFirst().orElseThrow(
                                () -> new AssertionError("unexpected paragraph for " + name + "@" + keyTag + ": " + actual
                                        + " / " + expectedBodies));
                expectedBodies.remove(id);
                rendered.add(id);
                if (targets.contains(id) || neighbors.contains(id) || held.contains(id)) {
                    var bodyKey = id + "@" + keyTag;
                    var prior = BODIES.put(bodyKey, actual);
                    check(prior == null || prior.equals(actual), "inconsistent repeat: " + bodyKey);
                }
            }
            check(expectedBodies.isEmpty(), "missing actual paragraphs for " + name + "@" + keyTag + ": " + expectedBodies);
            if (expectedMenu != null) {
                check(List.copyOf(menu.keySet()).equals(expectedMenu),
                        name + "@" + keyTag + " menu order mismatch: expected " + expectedMenu + " got " + menu.keySet());
                var menuPairs = new ArrayList<String>();
                for (var entry : menu.entrySet()) menuPairs.add(entry.getKey() + ":" + entry.getValue());
                MENUS.put(name + "@" + keyTag, menuPairs);
            }
            TRACE.add("body-order:" + rendered);
            TRACE.add("menu:" + menu.keySet());
            for (var scope : List.of("local", "player", "global")) {
                var state = new TreeMap<String, Object>();
                var memory = mem.get(scope);
                for (var key : memory.getKeys()) {
                    if (!key.equals("$sdtu_ref")) {
                        state.put(key, memory.get(key));
                    }
                }
                TRACE.add(scope + ":" + state);
            }
        }

        void click(String option, String keyTag, List<String> expectedWinners, List<String> expectedMenu)
                throws Exception {
            check(menu.containsKey(option), name + " unavailable click: " + option + " / " + menu.keySet());
            mem.get("local").set("$option", option, 0f);
            dispatch(CLICK, keyTag, expectedWinners, expectedMenu);
        }
    }

    private static void runFullWalk(
            String name,
            boolean gotMarines,
            boolean gotWire,
            boolean gotWeapon,
            String weaponFlag,
            boolean sworeRevenge,
            boolean lostDuel,
            boolean wonDuel,
            float initialMarines,
            int marineLosses,
            String prepWeaponRuleId,
            String revengeClick,
            String revengeRuleId,
            List<String> wepCheckWinners,
            List<String> dropMenuBeforeMarine,
            boolean tryMarines,
            List<String> dropMenuAfterMarine,
            String dropClick,
            String dropRuleId,
            String sitOrStandClick,
            String sitOrStandRuleId) throws Exception {
        var s = new Scene(name, gotMarines, gotWire, gotWeapon, weaponFlag, sworeRevenge, lostDuel, wonDuel, initialMarines, marineLosses);
        s.menu.put("sdtu_ramPrepareHub", "hub");
        s.click("sdtu_ramPrepareHub", name + "_prep", List.of("sdtuRamPrepareHub"), null);
        s.click("sdtu_ramSafehouse0", name + "_s0", List.of("sdtuRamSafehouse0"), List.of("sdtu_ramSafehouse1"));
        s.click("sdtu_ramSafehouse1", name + "_s1", List.of("sdtuRamSafehouse1"), List.of("sdtu_ramSafehouse2"));
        s.click("sdtu_ramSafehouse2", name + "_s2", List.of("sdtuRamSafehouse2"), List.of("sdtu_ramSafehouse3"));
        s.click("sdtu_ramSafehouse3", name + "_s3", List.of("sdtuRamSafehouse3"), List.of("sdtu_ramSafehouse4"));
        s.click("sdtu_ramSafehouse4", name + "_s4", List.of("sdtuRamSafehouse4"), null);

        if (gotWeapon && !"sdtu_weaponNone".equals(weaponFlag) && prepWeaponRuleId != null) {
            if (sworeRevenge) {
                s.click("sdtu_ramSafehouse4prepWeaponRevenge", name + "_prepWep",
                        List.of("sdtuRamSafehouseReactionD", prepWeaponRuleId, "sdtuRamSafehouseReactionDto5"),
                        List.of("sdtu_ramSafehouse5"));
            } else {
                s.click("sdtu_ramSafehouse4prepWeapon", name + "_prepWep",
                        List.of("sdtuRamSafehouseReactionA", "sdtuRamSafehouseReactionD", prepWeaponRuleId, "sdtuRamSafehouseReactionDto5"),
                        List.of("sdtu_ramSafehouse5"));
            }
        }
        s.click("sdtu_ramSafehouse5", name + "_s5", List.of("sdtuRamSafehouse5"), null);
        s.click("sdtu_ramSafehouse6", name + "_s6", List.of("sdtuRamSafehouse6"), List.of("sdtu_ramSafehouse7"));
        s.click("sdtu_ramSafehouse7", name + "_s7", List.of("sdtuRamSafehouse7"), List.of("sdtu_ramSafehouse8"));
        s.click("sdtu_ramSafehouse8", name + "_s8", List.of("sdtuRamSafehouse8"), List.of("sdtu_ramSafehouse9"));
        s.click("sdtu_ramSafehouse9", name + "_s9",
                List.of("sdtuRamSafehouse9", sworeRevenge ? "sdtuRamMacarioResponseA" : "sdtuRamMacarioResponseB"),
                null);

        if (revengeClick != null) {
            var expected = new ArrayList<String>();
            expected.add(revengeRuleId);
            expected.addAll(wepCheckWinners);
            if (!gotWeapon || "sdtu_weaponNone".equals(weaponFlag)) {
                expected.add("sdtuRamSafehouse10");
                s.click(revengeClick, name + "_revWep", expected, List.of("sdtu_ramSafehouse10-2", "sdtu_ramSafehouse10-3"));
            } else {
                s.click(revengeClick, name + "_revWep", expected, dropMenuBeforeMarine);
                if (tryMarines) {
                    float beforeMarines = s.marines;
                    s.click("sdtu_ramMacarioMarineTry", name + "_marineTry",
                            List.of("sdtuRamMacarioMarineTry"), dropMenuAfterMarine);
                    check((int) s.marines == (int) beforeMarines - marineLosses,
                            name + " marine deduction mismatch: before=" + beforeMarines + " after=" + s.marines);
                    CARGO_LOG.put(name, (int) s.marines);
                }
                s.click(dropClick, name + "_drop", List.of(dropRuleId, "sdtuRamSafehouse10"),
                        List.of("sdtu_ramSafehouse10-2", "sdtu_ramSafehouse10-3"));
            }
        } else {
            var expected = new ArrayList<String>();
            expected.add("sdtuRamMacarioResponseC");
            expected.addAll(wepCheckWinners);
            if (!gotWeapon || "sdtu_weaponNone".equals(weaponFlag)) {
                expected.add("sdtuRamSafehouse10");
                s.click("sdtu_ramSafehouse9wepCheck", name + "_wep", expected, List.of("sdtu_ramSafehouse10-2", "sdtu_ramSafehouse10-3"));
            } else {
                s.click("sdtu_ramSafehouse9wepCheck", name + "_wep", expected, dropMenuBeforeMarine);
                if (tryMarines) {
                    float beforeMarines = s.marines;
                    s.click("sdtu_ramMacarioMarineTry", name + "_marineTry",
                            List.of("sdtuRamMacarioMarineTry"), dropMenuAfterMarine);
                    check((int) s.marines == (int) beforeMarines - marineLosses,
                            name + " marine deduction mismatch: before=" + beforeMarines + " after=" + s.marines);
                    CARGO_LOG.put(name, (int) s.marines);
                }
                s.click(dropClick, name + "_drop", List.of(dropRuleId, "sdtuRamSafehouse10"),
                        List.of("sdtu_ramSafehouse10-2", "sdtu_ramSafehouse10-3"));
            }
        }
        s.click(sitOrStandClick, name + "_sitStand", List.of(sitOrStandRuleId), null);
        check(s.publishers.stream().anyMatch(r -> r.getId().equals("sdtuRamSafehouse11")),
                name + " did not fire SDTURamSafehouse11");
    }

    private static void scenarios() throws Exception {
        // 1. Prep MarineCheck low (< 6) vs sufficient (>= 6)
        var lowMarines = new Scene("prep_low_marines", false, false, false, null, false, false, false, 5f, 2);
        lowMarines.menu.put("sdtu_ramPrepareHub", "hub");
        lowMarines.click("sdtu_ramPrepareHub", "prep_low", List.of("sdtuRamPrepareHub"),
                List.of("sdtu_ramSafehouse0", "sdtu_prepWeapon", "sdtu_prepWire", "sdtu_prepMarines", "sdtu_abortSafehouse"));

        // 2. Grenade + Revenge1 + Marines try (deducts 4 from 20 -> 16) + 10a + Sit (10-2)
        runFullWalk(
                "grenade_rev1_marines_sit",
                true, true, true, "$sdtu_weaponGrenade", true, false, false, 20f, 4,
                "sdtuRamSafehouseReactionD1",
                "sdtu_ramSafehouseRevenge1", "sdtuRamSafehouse9checkRevA1",
                List.of("sdtuRamSafehouse10wepCheckA", "sdtuRamSafehouse10wepCheck2"),
                List.of("sdtu_ramMacarioMarineTry", "sdtu_ramSafehouse10b"),
                true,
                List.of("sdtu_ramSafehouse10a"),
                "sdtu_ramSafehouse10a", "sdtuRamSafehouse10a",
                "sdtu_ramSafehouse10-2", "sdtuRamSafehouse10-2");

        // 3. Pistol + Revenge2 + Stand (10-3)
        runFullWalk(
                "pistol_rev2_stand",
                false, true, true, "$sdtu_weaponPistol", true, false, false, 10f, 0,
                "sdtuRamSafehouseReactionD2",
                "sdtu_ramSafehouseRevenge2", "sdtuRamSafehouse9checkRevA2",
                List.of("sdtuRamSafehouse10wepCheckB", "sdtuRamSafehouse10wepCheck2"),
                List.of("sdtu_ramSafehouse10b"),
                false, null,
                "sdtu_ramSafehouse10b", "sdtuRamSafehouse10b",
                "sdtu_ramSafehouse10-3", "sdtuRamSafehouse10-3");

        // 4. Knife + Revenge3 + Sit (10-2)
        runFullWalk(
                "knife_rev3_sit",
                true, false, true, "$sdtu_weaponKnife", true, false, false, 12f, 3,
                "sdtuRamSafehouseReactionD3",
                "sdtu_ramSafehouseRevenge3", "sdtuRamSafehouse9checkRevA3",
                List.of("sdtuRamSafehouse10wepCheckC", "sdtuRamSafehouse10wepCheck2"),
                List.of("sdtu_ramMacarioMarineTry", "sdtu_ramSafehouse10b"),
                false, null,
                "sdtu_ramSafehouse10b", "sdtuRamSafehouse10b",
                "sdtu_ramSafehouse10-2", "sdtuRamSafehouse10-2");

        // 5. Spray + non-revenge + Marines try (deducts 5 from 15 -> 10) + 10a + Stand (10-3)
        runFullWalk(
                "spray_norev_marines_stand",
                true, false, true, "$sdtu_weaponSpray", false, false, false, 15f, 5,
                "sdtuRamSafehouseReactionD4",
                null, null,
                List.of("sdtuRamSafehouse10wepCheckD", "sdtuRamSafehouse10wepCheck2"),
                List.of("sdtu_ramMacarioMarineTry", "sdtu_ramSafehouse10b"),
                true,
                List.of("sdtu_ramSafehouse10a"),
                "sdtu_ramSafehouse10a", "sdtuRamSafehouse10a",
                "sdtu_ramSafehouse10-3", "sdtuRamSafehouse10-3");

        // 6. Wire + non-revenge + Sit (10-2)
        runFullWalk(
                "wire_norev_sit",
                false, false, true, "$sdtu_weaponWire", false, false, false, 0f, 0,
                "sdtuRamSafehouseReactionD5",
                null, null,
                List.of("sdtuRamSafehouse10wepCheckE", "sdtuRamSafehouse10wepCheck2"),
                List.of("sdtu_ramSafehouse10b"),
                false, null,
                "sdtu_ramSafehouse10b", "sdtuRamSafehouse10b",
                "sdtu_ramSafehouse10-2", "sdtuRamSafehouse10-2");

        // 7. Sword (lostDuel) + non-revenge + 10c + Stand (10-3)
        runFullWalk(
                "sword_lost_duel_stand",
                false, true, true, "$sdtu_weaponSword", false, true, false, 0f, 0,
                "sdtuRamSafehouseReactionD6",
                null, null,
                List.of("sdtuRamSafehouse10wepCheckF", "sdtuRamSafehouse10wepCheckF1"),
                List.of("sdtu_ramSafehouse10b", "sdtu_ramSafehouse10c"),
                false, null,
                "sdtu_ramSafehouse10c", "sdtuRamSafehouse10c",
                "sdtu_ramSafehouse10-3", "sdtuRamSafehouse10-3");

        // 8. Sword (wonDuel) + revenge (9wepCheck) + 10c + Sit (10-2)
        runFullWalk(
                "sword_won_duel_sit",
                false, false, true, "$sdtu_weaponSword", true, false, true, 0f, 0,
                "sdtuRamSafehouseReactionD6",
                "sdtu_ramSafehouse9wepCheck", "sdtuRamMacarioResponseC",
                List.of("sdtuRamSafehouse10wepCheckF", "sdtuRamSafehouse10wepCheckF2"),
                List.of("sdtu_ramSafehouse10b", "sdtu_ramSafehouse10c"),
                false, null,
                "sdtu_ramSafehouse10c", "sdtuRamSafehouse10c",
                "sdtu_ramSafehouse10-2", "sdtuRamSafehouse10-2");

        // 9. No weapon (None1: !sdtu_gotWeapon) + Sit (10-2)
        runFullWalk(
                "no_weapon_none1_sit",
                false, false, false, null, false, false, false, 0f, 0,
                null,
                null, null,
                List.of("sdtuRamSafehouse10wepCheckNone1"),
                null, false, null, null, null,
                "sdtu_ramSafehouse10-2", "sdtuRamSafehouse10-2");

        // 10. WeaponNone (None2: gotWeapon + sdtu_weaponNone) + ReactionDto6 & ReactionC check
        var dto6 = new Scene("weapon_none2_dto6", false, true, true, "$sdtu_weaponNone", false, false, false, 0f, 0);
        dto6.menu.put("sdtu_ramSafehouse4", "s4");
        dto6.click("sdtu_ramSafehouse4", "dto6_s4", List.of("sdtuRamSafehouse4"),
                List.of("sdtu_ramSafehouse5", "sdtu_ramSafehouse4holorecCheck"));
        dto6.click("sdtu_ramSafehouse5", "dto6_s5", List.of("sdtuRamSafehouse5"),
                List.of("sdtu_ramSafehouse6", "sdtu_ramSafehouse4holorecCheck"));
        dto6.click("sdtu_ramSafehouse4holorecCheck", "dto6_holorec", List.of("sdtuRamSafehouseReactionC"),
                List.of("sdtu_ramSafehouseHolorecOn", "sdtu_ramSafehouseHolorecOff"));
        dto6.click("sdtu_ramSafehouseHolorecOn", "dto6_holorec_on",
                List.of("sdtuRamSafehouseReactionC3", "sdtuRamSafehouse6"), List.of("sdtu_ramSafehouse7"));
        dto6.menu.clear();
        dto6.menu.put("sdtu_ramSafehouse9wepCheck", "wep");
        dto6.click("sdtu_ramSafehouse9wepCheck", "dto6_none2",
                List.of("sdtuRamMacarioResponseC", "sdtuRamSafehouse10wepCheckNone2", "sdtuRamSafehouse10"),
                List.of("sdtu_ramSafehouse10-2", "sdtu_ramSafehouse10-3"));
        dto6.click("sdtu_ramSafehouse10-3", "dto6_stand",
                List.of("sdtuRamSafehouse10-3"), null);
        check(dto6.publishers.stream().anyMatch(r -> r.getId().equals("sdtuRamSafehouse11")),
                "dto6 did not fire SDTURamSafehouse11");

        // 11. ReactionD -> ReactionDto6 (after $did_ramSafehouse5 = true)
        var reac6 = new Scene("reaction_dto6_weapon", false, true, true, "$sdtu_weaponPistol", false, false, false, 0f, 0);
        reac6.menu.put("sdtu_ramSafehouse5", "s5");
        reac6.click("sdtu_ramSafehouse5", "reac6_s5", List.of("sdtuRamSafehouse5"),
                List.of("sdtu_ramSafehouse6", "sdtu_ramSafehouse4prepWeapon", "sdtu_ramSafehouse4holorecCheck"));
        reac6.click("sdtu_ramSafehouse4prepWeapon", "reac6_prep",
                List.of("sdtuRamSafehouseReactionA", "sdtuRamSafehouseReactionD", "sdtuRamSafehouseReactionD2", "sdtuRamSafehouseReactionDto6"),
                List.of("sdtu_ramSafehouse6"));
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 6, "usage: <rules root> <oracle> <trace> <bodies> <menus> <cargo>");
        VerifyAddTextSmall.bootParser();
        final CommoditySpecAPI[] commoditySpecHolder = new CommoditySpecAPI[1];
        Global.setSettings(VerifyAddTextSmall.proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "isDevMode", "getBoolean" -> false;
            case "getCurrentState" -> com.fs.starfarer.api.GameState.TITLE;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getColor" -> Color.WHITE;
            case "getCommoditySpec" -> commoditySpecHolder[0];
            default -> throw new AssertionError(m);
        }));
        commoditySpecHolder[0] = VerifyAddTextSmall.proxy(CommoditySpecAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getName" -> "Marines";
            case "getLowerCaseName" -> "marines";
            case "getIconName" -> "graphics/icons/cargo/marines.png";
            case "getId" -> "marines";
            default -> throw new AssertionError(m);
        });
        var oracle = new JSONObject(Files.readString(Path.of(args[1]), StandardCharsets.UTF_8));
        rows = oracle.getJSONObject("rows");
        var targetSet = new TreeSet<String>();
        var ids = oracle.getJSONArray("targets");
        for (int i = 0; i < ids.length(); ++i) targetSet.add(ids.getString(i));
        targets = Set.copyOf(targetSet);
        var neighborSet = new TreeSet<String>();
        var nIds = oracle.getJSONArray("neighbors");
        for (int i = 0; i < nIds.length(); ++i) neighborSet.add(nIds.getString(i));
        neighbors = Set.copyOf(neighborSet);
        var heldSet = new TreeSet<String>();
        var hIds = oracle.getJSONArray("held");
        for (int i = 0; i < hIds.length(); ++i) heldSet.add(hIds.getString(i));
        held = Set.copyOf(heldSet);

        C.Object().Õ00000(Path.of(args[0]).toString());
        Rules.class.getMethod("o00000", String.class, Class.forName("com.fs.starfarer.loading.ResourceLoaderState"))
                .invoke(null, "data/campaign/rules.csv", null);
        var sig = new Class<?>[] {String.class, String.class, InteractionDialogAPI.class, Map.class};
        best = Rules.class.getMethod("o00000", sig);
        all = Rules.class.getMethod("Ò00000", sig);

        var buckets = oracle.getJSONObject("buckets");
        for (var it = buckets.keys(); it.hasNext();) {
            var trigger = (String) it.next();
            check(Rules.o00000(trigger).size() == buckets.getInt(trigger), "full RC9 bucket mismatch: " + trigger);
        }
        scenarios();
        for (var t : targets) {
            check(BODIES.keySet().stream().anyMatch(k -> k.startsWith(t + "@")), "missing target coverage: " + t);
        }
        Files.writeString(Path.of(args[2]), new JSONArray(TRACE).toString(2) + "\n", StandardCharsets.UTF_8);
        Files.writeString(Path.of(args[3]), new JSONObject(BODIES).toString(2) + "\n", StandardCharsets.UTF_8);
        Files.writeString(Path.of(args[4]), new JSONObject(MENUS).toString(2) + "\n", StandardCharsets.UTF_8);
        Files.writeString(Path.of(args[5]), new JSONObject(CARGO_LOG).toString(2) + "\n", StandardCharsets.UTF_8);
        System.out.println("PASS " + BODIES.size() + " rendered bodies (" + targets.size() + " text targets); "
                + dispatches + " dispatches; " + TRACE.size() + " control events; cargo=" + CARGO_LOG);
    }
}
