import com.fs.starfarer.api.FactoryAPI;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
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
import com.fs.starfarer.api.campaign.ReputationActionResponsePlugin.ReputationAdjustmentResult;
import com.fs.starfarer.api.campaign.RuleBasedDialog;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.VisualPanelAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.characters.FullName;
import com.fs.starfarer.api.characters.FullName.Gender;
import com.fs.starfarer.api.characters.ImportantPeopleAPI;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.graphics.SpriteAPI;
import com.fs.starfarer.api.impl.campaign.CoreReputationPlugin.RepActionEnvelope;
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
 * Full-table Windows RC9 native dispatch & branch probe for rules.csv LKEvirens*.
 * Covers all 38 migrated keys (33 text, 3 AddTextSmall script, 2 options),
 * proves unreachable Cotton2a/2b/3 gating + RaidWalked hold, and verifies
 * zero non-target drift across neighbor LKEvirens* / lkeVirens* / LIKEvirens* rules.
 */
public final class VerifyLKEvirensRc9 {
    private static volatile boolean executionPhase = false;
    private static int executionWarnings = 0;
    private static void installGate() {
        org.apache.log4j.Logger.getRootLogger().addAppender(new org.apache.log4j.AppenderSkeleton() {
            protected void append(org.apache.log4j.spi.LoggingEvent e) {
                if (executionPhase && e.getLevel().isGreaterOrEqual(org.apache.log4j.Level.WARN)) executionWarnings++;
            }
            public void close() {}
            public boolean requiresLayout() { return false; }
        });
    }
    private static final String CLICK = "DialogOptionSelected";
    private static final String INTERCEPT = "FireAllIntercept";
    private static final List<String> TRACE = new ArrayList<>();
    private static final Map<String, String> BODIES = new LinkedHashMap<>();
    private static final Map<String, List<String>> MENUS = new LinkedHashMap<>();
    private static final Map<String, List<String>> SMALL_PARAS = new LinkedHashMap<>();

    private static JSONObject rows;
    private static Set<String> targets;
    private static Set<String> neighbors;
    private static Set<String> held;
    private static Method best;
    private static Method all;
    private static CoreRuleTokenReplacementGeneratorImpl tokenGen;
    private static int dispatches;

    private static void check(boolean ok, String detail) {
        if (!ok) throw new AssertionError(detail);
    }

    private static final class Scene {
        final String name;
        final Memory local = new Memory();
        final Memory entity = new Memory();
        final Memory global = new Memory();
        final Memory player = new Memory();
        final Memory marketMem = new Memory();
        final Memory factionMem = new Memory();
        final Memory personFactionMem = new Memory();
        final Map<String, MemoryAPI> mem = new HashMap<>();
        final Map<String, Object> persistentData = new HashMap<>();
        final Map<String, String> menu = new LinkedHashMap<>();
        final List<String> paragraphs = new ArrayList<>();
        final List<String> smallThisDispatch = new ArrayList<>();
        final List<RuleAPI> publishers = new ArrayList<>();
        final List<String> winners = new ArrayList<>();
        final PersonAPI[] activePerson = new PersonAPI[1];
        boolean virensHidden;
        boolean smallFont;
        final InteractionDialogAPI dialog;
        final SectorEntityToken target;

        Scene(
                String name,
                boolean shotSedge,
                boolean gotFreebie,
                boolean sedgeKilledMammonite,
                boolean sedgeSmashedTea,
                boolean sedgeDrankTea,
                String ethosFlag,
                boolean jaspisBook,
                boolean metCotton,
                int maxCombatHullSize,
                int marines) {
            this.name = name;
            TRACE.add("scene:" + name);
            mem.put("local", local);
            mem.put("entity", entity);
            mem.put("global", global);
            mem.put("player", player);
            mem.put("market", marketMem);
            mem.put("faction", factionMem);
            mem.put("personFaction", personFactionMem);

            global.set("$isDevMode", false, 0f);
            global.set("$lke_inProgress", true, 0f);
            global.set("$lke_contactVirens", true, 0f);
            if (gotFreebie) global.set("$lke_gotVirensContactFreebie", true, 0f);
            if (sedgeKilledMammonite) global.set("$lke_sedgeKilledMammonite", true, 0f);
            if (sedgeSmashedTea) global.set("$sedgeSmashedTea", true, 0f);
            if (sedgeDrankTea) global.set("$lke_sedgeDrankYourTea", true, 0f);

            marketMem.set("$id", "mazalot", 0f);
            marketMem.set("$lkeSetUpVirensMeeting", true, 0f);
            marketMem.set("$lke_contactVirens", true, 0f);
            entity.set("$id", "mazalot", 0f);
            local.set("$menuState", "main", 0f);

            player.set("$shotSedge", shotSedge, 0f);
            if (ethosFlag != null) player.set(ethosFlag, true, 0f);
            if ("$mostLuddicEthosFaithful".equals(ethosFlag) || "$mostLuddicEthosPather".equals(ethosFlag)) {
                player.set("$luddicAttitudeFaithfulOrPather", true, 0f);
            }
            if (jaspisBook) player.set("$jaspisCottonBook", true, 0f);
            if (metCotton) player.set("$metBrotherCotton", true, 0f);
            player.set("$maxCombatHullSize", maxCombatHullSize, 0f);
            player.set("$marines", marines, 0f);

            var ref = VerifyAddTextSmall.proxy(CallableEvent.class, (p, m, a) -> {
                check(m.getName().equals("callEvent"), m.toString());
                var ruleId = (String) a[0];
                @SuppressWarnings("unchecked") var tokens = (List<Token>) a[2];
                var action = tokens.get(0).getString(mem);
                TRACE.add("call:" + ruleId + ":" + action);
                return true;
            });
            global.set("$lke_ref", ref, 0f);

            var fullName = new FullName("Alex", "Fixture", Gender.MALE);
            var playerPerson = VerifyAddTextSmall.proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
                case "isMale" -> true;
                case "getName" -> fullName;
                case "getFaction", "getRank", "getPost" -> null;
                default -> { System.err.println("UNMODELED: " + m); throw new AssertionError(m); }
            });
            var charData = VerifyAddTextSmall.proxy(CharacterDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getName" -> "Alex Fixture";
                case "getPerson" -> playerPerson;
                case "getHonorific" -> null;
                case "getMemoryWithoutUpdate", "getMemory" -> player;
                default -> { System.err.println("UNMODELED: " + m); throw new AssertionError(m); }
            });

            factionMem.set("$id", "persean", 0f);
            personFactionMem.set("$id", "luddic_path", 0f);
            var patherFaction = VerifyAddTextSmall.proxy(FactionAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getMemory" -> personFactionMem;
                case "getId" -> "luddic_path";
                case "getDisplayName", "getDisplayNameLong" -> "Luddic Path";
                case "getDisplayNameWithArticle", "getDisplayNameLongWithArticle" -> "the Luddic Path";
                case "getEntityNamePrefix" -> "Pather";
                case "getPersonNamePrefixAOrAn" -> "a";
                case "getDisplayNameIsOrAre" -> "is";
                case "getRelationship" -> 0f;
                case "isAtWorst" -> RepLevel.NEUTRAL.isAtWorst((RepLevel) a[1]);
                case "isAtBest" -> RepLevel.NEUTRAL.isAtBest((RepLevel) a[1]);
                default -> { System.err.println("UNMODELED: " + m); throw new AssertionError(m); }
            });
            var virensCommEntry = VerifyAddTextSmall.proxy(CommDirectoryEntryAPI.class, (p, m, a) -> switch (m.getName()) {
                case "setHidden" -> {
                    virensHidden = (Boolean) a[0];
                    TRACE.add("personHidden:virens:" + virensHidden);
                    yield null;
                }
                default -> { System.err.println("UNMODELED: " + m); throw new AssertionError(m); }
            });
            var mazalotCommDir = VerifyAddTextSmall.proxy(CommDirectoryAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getEntryForPerson" -> {
                    check("virens".equals(a[0]), "unexpected getEntryForPerson: " + a[0]);
                    yield virensCommEntry;
                }
                case "getEntriesCopy" -> List.of();
                default -> { System.err.println("UNMODELED: " + m); throw new AssertionError(m); }
            });
            var mazalotPlanet = VerifyAddTextSmall.proxy(PlanetAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getName" -> "Mazalot";
                default -> { System.err.println("UNMODELED: " + m); throw new AssertionError(m); }
            });
            final com.fs.starfarer.api.campaign.econ.MarketAPI[] marketBox =
                    new com.fs.starfarer.api.campaign.econ.MarketAPI[1];
            var mazalotMarket = VerifyAddTextSmall.proxy(com.fs.starfarer.api.campaign.econ.MarketAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getPlanetEntity" -> mazalotPlanet;
                case "getCommDirectory" -> mazalotCommDir;
                case "getPeopleCopy" -> List.of();
                case "getName" -> "Mazalot";
                case "getMemoryWithoutUpdate" -> marketMem;
                default -> { System.err.println("UNMODELED: " + m); throw new AssertionError(m); }
            });
            marketBox[0] = mazalotMarket;

            var virensMem = new Memory();
            var virensPerson = VerifyAddTextSmall.proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "virens";
                case "getMemory" -> virensMem;
                case "getFaction" -> patherFaction;
                case "getMarket" -> marketBox[0];
                case "isMale" -> true;
                case "getName" -> new FullName("Nile", "Virens", Gender.MALE);
                case "getRank" -> "Brother";
                case "getPost" -> "Insurgent Leader";
                default -> { System.err.println("UNMODELED: " + m); throw new AssertionError(m); }
            });
            var virensData = VerifyAddTextSmall.proxy(ImportantPeopleAPI.PersonDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getPerson" -> virensPerson;
                default -> { System.err.println("UNMODELED: " + m); throw new AssertionError(m); }
            });
            var people = VerifyAddTextSmall.proxy(ImportantPeopleAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getData" -> {
                    check("virens".equals(a[0]), "unexpected getData: " + a[0]);
                    yield virensData;
                }
                case "getPerson" -> {
                    check("virens".equals(a[0]), "unexpected getPerson: " + a[0]);
                    yield virensPerson;
                }
                default -> { System.err.println("UNMODELED: " + m); throw new AssertionError(m); }
            });

            target = VerifyAddTextSmall.proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getMarket" -> mazalotMarket;
                case "getFaction" -> patherFaction;
                case "getActivePerson" -> activePerson[0];
                case "setActivePerson" -> {
                    activePerson[0] = (PersonAPI) a[0];
                    TRACE.add("activePerson:" + (activePerson[0] == null ? "null" : activePerson[0].getId()));
                    yield null;
                }
                case "getCustomInteractionDialogImageVisual", "getCustomEntityType",
                     "getLocation", "getContainingLocation" -> null;
                case "getName" -> "Mazalot";
                case "getMemoryWithoutUpdate", "getMemory" -> entity;
                case "hashCode" -> System.identityHashCode(p);
                case "equals" -> p == a[0];
                case "toString" -> "MazalotFixture";
                default -> { System.err.println("UNMODELED: " + m); throw new AssertionError(m); }
            });

            var fleetData = VerifyAddTextSmall.proxy(FleetDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getMembersListCopy" -> List.of();
                default -> { System.err.println("UNMODELED: " + m); throw new AssertionError(m); }
            });
            var fleetLocation = VerifyAddTextSmall.proxy(com.fs.starfarer.api.campaign.LocationAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getFleets" -> List.of();
                default -> { System.err.println("UNMODELED: " + m); throw new AssertionError(m); }
            });
            var fleet = VerifyAddTextSmall.proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getFleetData" -> fleetData;
                case "getCommander" -> playerPerson;
                case "getName" -> "Player Fleet Fixture";
                case "getContainingLocation" -> fleetLocation;
                case "getMarket", "getFaction", "getActivePerson" -> null;
                default -> { System.err.println("UNMODELED: " + m); throw new AssertionError(m); }
            });
            var factory = VerifyAddTextSmall.proxy(FactoryAPI.class, (p, m, a) -> switch (m.getName()) {
                case "createMemory" -> new Memory();
                default -> { System.err.println("UNMODELED: " + m); throw new AssertionError(m); }
            });
            var panel = VerifyAddTextSmall.proxy(TextPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "setFontSmallInsignia" -> { smallFont = true; yield null; }
                case "setFontInsignia" -> { smallFont = false; yield null; }
                case "addParagraph" -> {
                    check(a[0] instanceof String, m.toString());
                    if (!smallFont) {
                        paragraphs.add((String) a[0]);
                    } else {
                        String colorHex = a.length > 1 && a[1] instanceof Color c
                                ? String.format("#%08x", c.getRGB())
                                : "none";
                        String entry = (String) a[0] + "|color=" + colorHex;
                        smallThisDispatch.add(entry);
                        TRACE.add("smallParaColor:" + colorHex);
                    }
                    yield null;
                }
                case "addPara" -> {
                    check(a[0] instanceof String, m.toString());
                    if (!smallFont) {
                        paragraphs.add((String) a[0]);
                    } else {
                        smallThisDispatch.add((String) a[0]);
                        TRACE.add("smallAddPara");
                    }
                    yield null;
                }
                default -> { System.err.println("UNMODELED: " + m); throw new AssertionError(m); }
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
                case "removeOption" -> {
                    menu.remove((String) a[0]);
                    TRACE.add("remove:" + a[0]);
                    yield null;
                }
                case "setTooltip" -> {
                    TRACE.add("tooltip:" + a[0] + ":" + a[1]);
                    yield null;
                }
                case "setEnabled" -> {
                    TRACE.add("enabled:" + a[0] + ":" + a[1]);
                    yield null;
                }
                case "setShortcut" -> {
                    TRACE.add("shortcut:" + a[0] + ":" + a[1]);
                    yield null;
                }
                default -> { System.err.println("UNMODELED: " + m); throw new AssertionError(m); }
            });
            var visual = VerifyAddTextSmall.proxy(VisualPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "showLargePlanet" -> { TRACE.add("visual:largePlanet"); yield null; }
                case "showPlanetInfo" -> { TRACE.add("visual:planetInfo"); yield null; }
                case "showImagePortion" -> { TRACE.add("visual:image:" + a[0] + ":" + a[1]); yield null; }
                case "showPersonInfo" -> {
                    var person = (PersonAPI) a[0];
                    TRACE.add("visual:person:" + person.getId());
                    yield null;
                }
                default -> { System.err.println("UNMODELED: " + m); throw new AssertionError(m); }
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
                                mem.put("personFaction", personFactionMem);
                            }
                            yield null;
                        }
                        default -> { System.err.println("UNMODELED: " + m); throw new AssertionError(m); }
                    });
            dialog = VerifyAddTextSmall.proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getTextPanel" -> panel;
                case "getOptionPanel" -> options;
                case "getVisualPanel" -> visual;
                case "getInteractionTarget" -> target;
                case "getPlugin" -> plugin;
                default -> { System.err.println("UNMODELED: " + m); throw new AssertionError(m); }
            });
            var rules = VerifyAddTextSmall.proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getBestMatching" -> {
                    check(a[3] == mem, "wrong scopes");
                    var trigger = (String) a[1];
                    var rule = (RuleAPI) best.invoke(null, a);
                    if (trigger.equals(INTERCEPT)) {
                        check(rule == null, "unexpected global intercept");
                        TRACE.add("intercept:none");
                    } else if (rule == null && "LKEvirensRaidCheckHostilesNearby".equals(trigger)) {
                        TRACE.add("best:" + trigger + ":none");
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
                default -> { System.err.println("UNMODELED: " + m); throw new AssertionError(m); }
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
                case "getFaction" -> patherFaction;
                case "adjustPlayerReputation" -> {
                    var env = (RepActionEnvelope) a[0];
                    var person = (PersonAPI) a[1];
                    TRACE.add("adjustRep:" + env.action + ":" + (person == null ? "null" : person.getId()));
                    yield new ReputationAdjustmentResult(0f);
                }
                default -> { System.err.println("UNMODELED: " + m); throw new AssertionError(m); }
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
            System.out.println("PHASE EXECUTION SCENARIO " + name + " TAG " + keyTag + " TRIGGER " + trigger);
            System.out.flush();
            TRACE.add("dispatch:" + trigger + ":" + keyTag);
            ++dispatches;
            winners.clear();
            paragraphs.clear();
            smallThisDispatch.clear();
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
            if (!smallThisDispatch.isEmpty()) {
                SMALL_PARAS.put(name + "@" + keyTag, new ArrayList<>(smallThisDispatch));
            }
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
                    if (!key.equals("$lke_ref")) {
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

    private static void scenarios() throws Exception {
        // 1. Early Exit (shotSedge = true -> GunCheckD -> GunCheckE -> EarlyExit1)
        var s1 = new Scene("early_exit_shot_sedge", true, false, false, false, false, null, false, false, 3, 100);
        s1.menu.put("lke_shuttleToVirens", "shuttle");
        s1.click("lke_shuttleToVirens", "s1_shuttle1", List.of("LKEshuttleToVirens1"), List.of("lke_shuttleToVirens2"));
        s1.click("lke_shuttleToVirens2", "s1_shuttle2", List.of("LKEshuttleToVirens2", "LKEshuttleToVirens2a"),
                List.of("lke_virensGunCheckA", "lke_virensGunCheckB", "lke_virensGunCheckC", "lke_virensGunCheckD", "lke_virensGunCheckE"));
        s1.click("lke_virensGunCheckD", "s1_gund", List.of("LKEvirensGunCheckD"), List.of("lke_virensGunCheckE"));
        s1.click("lke_virensGunCheckE", "s1_gune", List.of("LKEvirensGunCheckE"), List.of("lke_virensEarlyExit"));
        s1.click("lke_virensEarlyExit", "s1_early_exit", List.of("LKEvirensEarlyExit1"), null);

        // 2. Shot Sedge -> Start -> Remain Standing -> AskSidearm -> WhyKillSedge -> Lies -> Truths -> BruteB -> B-A -> LookingBornanew -> IntentionsC -> Threat -> EndingOut1b
        var s2 = new Scene("visit_shot_sedge_lies_brute_ba_out1b", true, true, true, false, true, "$mostLuddicEthosPather", true, false, 3, 200);
        s2.menu.put("lke_shuttleToVirens3", "to3");
        s2.click("lke_shuttleToVirens3", "s2_shuttle3", List.of("LKEshuttleToVirens3"), List.of("lke_virensStart"));
        s2.click("lke_virensStart", "s2_start", List.of("LKEvirensStart", "LKEvirensStart0a"),
                List.of("lke_virensStartSit", "lke_virensStartStand"));
        s2.click("lke_virensStartStand", "s2_start_stand", List.of("LKEvirensStartB"),
                List.of("lke_virensWhyInvite", "lke_virensLookingBornanew", "lke_virensAskSidearm", "lke_virensPoliteSedge", "lke_virensSitForTea"));
        s2.click("lke_virensAskSidearm", "s2_ask_sidearm", List.of("LKEvirensAskSidearm", "LKEvirensWhyKillSedge"),
                List.of("lke_virensKillSedgeKilledMe", "lke_virensKillSedgeTea", "lke_virensKillSedgeBrute", "lke_virensKillSedgePurity", "lke_virensWhyKillSedgeLies"));
        s2.click("lke_virensWhyKillSedgeLies", "s2_lies", List.of("LKEvirensWhyKillSedgeLies"),
                List.of("lke_virensKillSedgeKilledMe", "lke_virensKillSedgeDidntLike", "lke_virensKillSedgeAntiAntiTech", "lke_virensKillSedgeBrute", "lke_virensKillSedgePurity", "lke_virensWhyKillSedgeTruths"));
        s2.click("lke_virensWhyKillSedgeTruths", "s2_truths", List.of("LKEvirensWhyKillSedgeTruths"),
                List.of("lke_virensKillSedgeKilledMe", "lke_virensKillSedgeTea", "lke_virensKillSedgeBrute", "lke_virensKillSedgePurity", "lke_virensWhyKillSedgeLies"));
        s2.click("lke_virensKillSedgeBrute", "s2_brute", List.of("LKEvirensKillSedgeBrute"),
                List.of("lke_virensKillSedgeBruteA", "lke_virensKillSedgeBruteB", "lke_virensKillSedgeBruteC", "lke_virensWhyKillSedgeOut"));
        // Prove deterministic 3-way tie on lke_virensKillSedgeBruteB and null winner on B-A / B-B
        s2.mem.get("local").set("$option", "lke_virensKillSedgeBruteB", 0f);
        @SuppressWarnings("unchecked")
        List<RuleAPI> tiedBrute = (List<RuleAPI>) all.invoke(null, null, CLICK, s2.dialog, s2.mem);
        List<String> tiedIds = tiedBrute.stream().map(RuleAPI::getId).toList();
        check(tiedIds.equals(List.of("LKEvirensKillSedgeBrute2B", "LKEvirensKillSedgeBrute2B-A", "LKEvirensKillSedgeBrute2B-B")),
                "expected 3-way hyphen collision on BruteB, got " + tiedIds);
        TRACE.add("hyphenCollision:" + tiedIds);
        for (String deadOpt : List.of("lke_virensKillSedgeBruteB-A", "lke_virensKillSedgeBruteB-B")) {
            s2.mem.get("local").set("$option", deadOpt, 0f);
            check(best.invoke(null, null, CLICK, s2.dialog, s2.mem) == null,
                    "expected null DialogOptionSelected winner for truncated hyphen option " + deadOpt);
            TRACE.add("deadOptionNull:" + deadOpt);
        }
        s2.click("lke_virensWhyKillSedgeOut", "s2_brute_out", List.of("LKEvirensKillSedgeOut"),
                List.of("lke_virensWhyInvite", "lke_virensLookingBornanew", "lke_virensAskSedgeAlly", "lke_virensSitForTea"));
        s2.click("lke_virensLookingBornanew", "s2_bornanew", List.of("LKEvirensLookingBornanew"),
                List.of("lke_virensLookingBornanewWhere", "lke_virensLookingBornanewWait"));
        s2.click("lke_virensLookingBornanewWait", "s2_wait", List.of("LKEvirensLookingBornanewWait", "LKEvirensLookingBornanew2"),
                List.of("lke_virensIntentionsA", "lke_virensIntentionsB", "lke_virensIntentionsC"));
        s2.click("lke_virensIntentionsC", "s2_intentions_c", List.of("LKEvirensIntentionsC"),
                List.of("lke_virensIntentionsCjoke", "lke_virensIntentionsCjob", "lke_virensThreatenWithFleet", "lke_virensThreatenWithMarines"));
        s2.click("lke_virensThreatenWithFleet", "s2_threat_fleet", List.of("LKEvirensThreatenWithFleet", "LKEvirensThreatenWithMarines"),
                List.of("lke_virensThreatenWithMarines2"));
        s2.click("lke_virensThreatenWithMarines2", "s2_threat_marines2", List.of("LKEvirensThreatenWithMarines2"),
                List.of("lke_virensEndingOptIResp1", "lke_virensEndingOptBResp1", "lke_virensEndingOptDResp1", "lke_virensEndingOptGResp1", "lke_virensEndingOptHResp1"));
        s2.click("lke_virensEndingOptIResp1", "s2_opt_i", List.of("LIKEvirensEndingOptIResp1"), List.of("lke_virensEndingOut1"));
        s2.click("lke_virensEndingOut1", "s2_out1b", List.of("LKEvirensEndingOut1b"), null);

        // 3. Didn't shoot Sedge -> PoliteSedgeDidntShoot -> MoreB -> MoreD -> IntentionsA -> EndingA1 -> EndingOut1
        var s3 = new Scene("visit_no_shoot_sedge_more_b_d_out1", false, false, false, true, false, "$mostLuddicEthosFaithful", false, false, 4, 400);
        s3.menu.put("lke_shuttleToVirens2", "to2");
        s3.click("lke_shuttleToVirens2", "s3_shuttle2b", List.of("LKEshuttleToVirens2", "LKEshuttleToVirens2b"), List.of("lke_shuttleToVirens3"));
        s3.click("lke_shuttleToVirens3", "s3_shuttle3", List.of("LKEshuttleToVirens3"), List.of("lke_virensStart"));
        s3.click("lke_virensStart", "s3_start", List.of("LKEvirensStart", "LKEvirensStart0a"), List.of("lke_virensStartSit", "lke_virensStartStand"));
        s3.click("lke_virensStartSit", "s3_sit", List.of("LKEvirensStartA"), List.of("lke_virensLookingBornanew", "lke_virensPoliteSedge"));
        s3.click("lke_virensPoliteSedge", "s3_polite_d", List.of("LKEvirensPoliteSedgeDidntShoot", "LKEvirensPoliteSedgeMoreB", "LKEvirensPoliteSedgeMoreD"),
                List.of("lke_virensLookingBornanew", "lke_virensAskSedgeAlly"));
        s3.click("lke_virensLookingBornanew", "s3_born", List.of("LKEvirensLookingBornanew"), List.of("lke_virensLookingBornanewWhere", "lke_virensLookingBornanewWait"));
        s3.click("lke_virensLookingBornanewWhere", "s3_where", List.of("LKEvirensLookingBornanewWhere", "LKEvirensLookingBornanew2"),
                List.of("lke_virensIntentionsA", "lke_virensIntentionsB", "lke_virensIntentionsC"));
        s3.click("lke_virensIntentionsA", "s3_intentions_a", List.of("LKEvirensIntentionsA", "LKEvirensEndingA1"),
                List.of("lke_virensEndingOptAResp1", "lke_virensEndingOptDResp1", "lke_virensEndingOptEResp1", "lke_virensEndingOptFResp1", "lke_virensEndingOptHResp1"));
        s3.click("lke_virensEndingOptAResp1", "s3_opt_a", List.of("LKEvirensEndingOptAResp1"), List.of("lke_virensEndingOut1"));
        s3.click("lke_virensEndingOut1", "s3_out1", List.of("LKEvirensEndingOut1"), null);

        // 4a. Shot Sedge -> PoliteSedge -> MoreA -> WhyKillSedge -> Purity -> Purity2b (truth!)
        var s4a = new Scene("visit_shot_sedge_more_a_purity2b", true, false, true, false, false, "$mostLuddicEthosPather", false, false, 3, 100);
        s4a.menu.put("lke_virensStart", "start");
        s4a.click("lke_virensStart", "s4a_start", List.of("LKEvirensStart", "LKEvirensStart0a"), List.of("lke_virensStartSit", "lke_virensStartStand"));
        s4a.click("lke_virensStartSit", "s4a_sit", List.of("LKEvirensStartA"), List.of("lke_virensLookingBornanew", "lke_virensAskSidearm", "lke_virensPoliteSedge"));
        s4a.click("lke_virensPoliteSedge", "s4a_polite_a", List.of("LKEvirensPoliteSedge", "LKEvirensPoliteSedgeMoreA", "LKEvirensWhyKillSedge"),
                List.of("lke_virensKillSedgeKilledMe", "lke_virensKillSedgeDidntLike", "lke_virensKillSedgeBrute", "lke_virensKillSedgePurity", "lke_virensWhyKillSedgeLies"));
        s4a.click("lke_virensKillSedgePurity", "s4a_purity", List.of("LKEvirensKillSedgePurity"),
                List.of("lke_virensKillSedgePurity2a", "lke_virensKillSedgePurity2b", "lke_virensWhyKillSedgeOut"));
        s4a.click("lke_virensKillSedgePurity2b", "s4a_purity2b", List.of("LKEvirensKillSedgePurity2b"),
                List.of("lke_virensLookingBornanew", "lke_virensAskSedgeAlly"));

        // 4b. Brute2C2 (and verify Brute2B again)
        var s4b = new Scene("visit_brute_c2", true, false, false, false, false, null, false, false, 3, 100);
        s4b.menu.put("lke_virensKillSedgeBruteC", "bc");
        s4b.click("lke_virensKillSedgeBruteC", "s4b_2c", List.of("LKEvirensKillSedgeBrute2C"),
                List.of("lke_virensKillSedgeBruteC2", "lke_virensWhyKillSedgeOut"));
        s4b.click("lke_virensKillSedgeBruteC2", "s4b_2c2", List.of("LKEvirensKillSedgeBrute2C2"),
                List.of("lke_virensLookingBornanew", "lke_virensAskSidearm", "lke_virensPoliteSedge"));

        // 5. PoliteSedgeMoreC (!$lke_sedgeKilledMammonite && !$sedgeSmashedTea)
        var s5 = new Scene("visit_more_c", false, false, false, false, false, null, false, false, 3, 100);
        s5.menu.put("lke_virensPoliteSedge", "polite");
        s5.click("lke_virensPoliteSedge", "s5_more_c", List.of("LKEvirensPoliteSedgeDidntShoot", "LKEvirensPoliteSedgeMoreC", "LKEvirensPoliteSedgeMoreD"),
                List.of("lke_virensLookingBornanew", "lke_virensAskSedgeAlly"));

        // 6. Raid Jethro Free Path + Cotton1 + Unreachable Cotton2/3 check + Held RaidWalked check
        var s6 = new Scene("raid_free_cotton_walked_held", true, false, false, false, false, null, true, true, 3, 100);
        s6.menu.put("lke_virensRaidFinished2", "rf2");
        s6.click("lke_virensRaidFinished2", "s6_rf2", List.of("lkeVirensRaidFinished2"),
                List.of("lke_virensRaidJethro", "lke_virensRaidGetTea", "lke_virensRaidWalked", "lke_virensRaidCotton"));
        s6.click("lke_virensRaidJethro", "s6_jethro", List.of("LKEvirensRaidJethro"),
                List.of("lke_virensRaidJethro2", "lke_virensRaidGetTea", "lke_virensRaidWalked", "lke_virensRaidCotton"));
        s6.click("lke_virensRaidCotton", "s6_cotton", List.of("LKEvirensRaidCotton"),
                List.of("lke_virensRaidJethro2", "lke_virensRaidGetTea", "lke_virensRaidWalked"));
        // Prove Cotton2 and Cotton3 are NOT published in native RC9 even with jaspisCottonBook=true & metBrotherCotton=true
        check(!s6.menu.containsKey("lke_virensRaidCotton2") && !s6.menu.containsKey("lke_virensRaidCotton3"),
                "Cotton2/Cotton3 unexpectedly reachable in stock RC9!");
        s6.click("lke_virensRaidWalked", "s6_walked_held", List.of("LKEvirensRaidWalked"),
                List.of("lke_virensRaidJethro2", "lke_virensRaidGetTea", "lke_virensRaidToBusiness"));
        s6.click("lke_virensRaidToBusiness", "s6_business", List.of("LKEvirensRaidToBusiness"),
                List.of("lke_virensRaidJethro2", "lke_virensRaidGetTea", "lke_virensRaidNotPather"));
        s6.click("lke_virensRaidNotPather", "s6_not_pather", List.of("LKEvirensRaidNotPather"),
                List.of("lke_virensRaidJethro2", "lke_virensRaidGetTea"));
        s6.click("lke_virensRaidJethro2", "s6_jethro2", List.of("LKEvirensRaidJethro2"),
                List.of("lke_virensRaidJethro2a", "lke_virensRaidJethro3"));
        s6.click("lke_virensRaidJethro2a", "s6_jethro2a", List.of("LKEvirensRaidJethro2b", "LKEvirensRaidJethro3a", "LKEvirensRaidJethro4"),
                List.of("lke_virensRaidJethro5"));
        s6.click("lke_virensRaidJethro5", "s6_jethro5", List.of("LKEvirensRaidJethro5"),
                List.of("lke_virensRaidJethroFree", "lke_virensRaidJethroLie"));
        s6.click("lke_virensRaidJethroFree", "s6_free_a", List.of("LKEvirensRaidJethroFreeA"),
                List.of("lke_virensRaidJethroFree"));
        s6.click("lke_virensRaidJethroFree", "s6_free_b", List.of("LKEvirensRaidJethroFreeB"),
                List.of("lke_virensRaidJethroFree2a", "lke_virensRaidJethroFree2b"));
        s6.click("lke_virensRaidJethroFree2b", "s6_free2b", List.of("LKEvirensRaidJethroFree2b", "LKEvirensRaidJethroFree3a"),
                List.of("lke_virensRaidJethroFreeEnd3", "lke_virensRaidJethroEndThanks", "lke_virensRaidJethroForAPather", "lke_virensRaidJethroNotSoBad"));
        s6.click("lke_virensRaidJethroFreeEnd3", "s6_free_end3", List.of("LKEvirensRaidJethroFreeEnd3"), null);

        // 7. Raid WhoTold + Lie + Shoot (Lie2a -> Finished3)
        var s7 = new Scene("raid_who_told_lie_shoot", false, false, false, false, false, null, false, false, 3, 100);
        s7.menu.put("lke_virensRaidFinished2", "rf2");
        s7.click("lke_virensRaidFinished2", "s7_rf2", List.of("lkeVirensRaidFinished2"),
                List.of("lke_virensRaidJethro", "lke_virensRaidGetTea", "lke_virensRaidWalked"));
        s7.click("lke_virensRaidWalked", "s7_walked", List.of("LKEvirensRaidWalked"),
                List.of("lke_virensRaidWhoTold", "lke_virensRaidGetTea", "lke_virensRaidToBusiness"));
        s7.click("lke_virensRaidWhoTold", "s7_who_told", List.of("LKEvirensRaidWhoTold"),
                List.of("lke_virensRaidJethro2", "lke_virensRaidGetTea", "lke_virensRaidToBusiness"));
        s7.click("lke_virensRaidJethro2", "s7_j2", List.of("LKEvirensRaidJethro2"),
                List.of("lke_virensRaidJethro2a", "lke_virensRaidJethro3"));
        s7.click("lke_virensRaidJethro3", "s7_j3", List.of("LKEvirensRaidJethro3a", "LKEvirensRaidJethro4"),
                List.of("lke_virensRaidJethro5"));
        s7.click("lke_virensRaidJethro5", "s7_j5", List.of("LKEvirensRaidJethro5"),
                List.of("lke_virensRaidJethroFree", "lke_virensRaidJethroLie"));
        s7.click("lke_virensRaidJethroLie", "s7_lie", List.of("LKEvirensRaidJethroLie", "LKEvirensRaidJethroFreeA"),
                List.of("lke_virensRaidJethroFree"));
        s7.click("lke_virensRaidJethroFree", "s7_free_b", List.of("LKEvirensRaidJethroFreeB"),
                List.of("lke_virensRaidJethroFree2a", "lke_virensRaidJethroFree2b"));
        s7.click("lke_virensRaidJethroFree2b", "s7_free2b", List.of("LKEvirensRaidJethroFree2b", "LKEvirensRaidJethroFree3b"),
                List.of("lke_virensRaidJethroLie2"));
        s7.click("lke_virensRaidJethroLie2", "s7_lie2", List.of("LKEvirensRaidJethroLie2"),
                List.of("lke_virensRaidJethroLie2a", "lke_virensRaidJethroLieMUA", "lke_virensRaidJethroLie2c"));
        s7.click("lke_virensRaidJethroLie2a", "s7_lie2a_finished3", List.of("LKEvirensRaidJethroLie2a", "LKEvirensRaidFinished3"), null);

        // 8. Raid Lie + wasNice > 1 -> Lie2b1 -> Lie2b2 ($options + MUAReconciliation) -> LieMUA
        var s8 = new Scene("raid_lie_was_nice_mua", false, false, false, false, false, null, false, false, 3, 100);
        s8.menu.put("lke_virensRaidFinished2", "rf2");
        s8.click("lke_virensRaidFinished2", "s8_rf2", List.of("lkeVirensRaidFinished2"),
                List.of("lke_virensRaidJethro", "lke_virensRaidGetTea", "lke_virensRaidWalked"));
        s8.click("lke_virensRaidGetTea", "s8_tea", List.of("LKEvirensRaidGetTea"),
                List.of("lke_virensRaidTeaA", "lke_virensRaidTeaB", "lke_virensRaidTeaC"));
        s8.click("lke_virensRaidTeaC", "s8_uncuff", List.of("lkeVirensRaidTeaC"),
                List.of("lke_virensRaidTeaA", "lke_virensRaidTeaB"));
        s8.click("lke_virensRaidTeaA", "s8_pour", List.of("lkeVirensRaidTeaA"),
                List.of("lke_virensRaidJethro", "lke_virensRaidDrinkTea", "lke_virensRaidWalked"));
        s8.click("lke_virensRaidJethro", "s8_jethro", List.of("LKEvirensRaidJethro"),
                List.of("lke_virensRaidJethro2", "lke_virensRaidDrinkTea", "lke_virensRaidWalked"));
        s8.click("lke_virensRaidJethro2", "s8_j2", List.of("LKEvirensRaidJethro2"),
                List.of("lke_virensRaidJethro2a", "lke_virensRaidJethro3"));
        s8.click("lke_virensRaidJethro3", "s8_j3", List.of("LKEvirensRaidJethro3c", "LKEvirensRaidJethro4"),
                List.of("lke_virensRaidJethro5"));
        s8.click("lke_virensRaidJethro5", "s8_j5", List.of("LKEvirensRaidJethro5"),
                List.of("lke_virensRaidJethroFree", "lke_virensRaidJethroLie"));
        s8.click("lke_virensRaidJethroLie", "s8_lie", List.of("LKEvirensRaidJethroLie", "LKEvirensRaidJethroFreeB"),
                List.of("lke_virensRaidJethroFree2a", "lke_virensRaidJethroFree2b"));
        s8.click("lke_virensRaidJethroFree2b", "s8_free2b", List.of("LKEvirensRaidJethroFree2b", "LKEvirensRaidJethroFree3b"),
                List.of("lke_virensRaidJethroLie2"));
        s8.click("lke_virensRaidJethroLie2", "s8_lie2", List.of("LKEvirensRaidJethroLie2"),
                List.of("lke_virensRaidJethroLie2a", "lke_virensRaidJethroLieMUA", "lke_virensRaidJethroLie2c"));
        s8.click("lke_virensRaidJethroLie2c", "s8_lie2c", List.of("LKEvirensRaidJethroLie2c"),
                List.of("lke_virensRaidJethroFreeEnd3", "lke_virensRaidJethroForAPather", "lke_virensRaidJethroNotSoBad", "lke_virensRaidJethroLie2b", "lke_virensRaidJethroLie2a"));
        s8.click("lke_virensRaidJethroLie2b", "s8_lie2b", List.of("LKEvirensRaidJethroLie2b"),
                List.of("lke_virensRaidJethroLie2b1", "lke_virensRaidJethroLie2b2"));
        s8.click("lke_virensRaidJethroLie2b1", "s8_lie2b1", List.of("LKEvirensRaidJethroLie2b1"),
                List.of("lke_virensRaidJethroLie2b2", "lke_virensRaidJethroLieMUA"));
        s8.click("lke_virensRaidJethroLie2b2", "s8_lie2b2", List.of("LKEvirensRaidJethroLie2b2"),
                List.of("lke_virensRaidJethroLieMUA"));
        s8.click("lke_virensRaidJethroLieMUA", "s8_lie_mua", List.of("LKEvirensRaidJethroLieMUA"), null);
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 7,
                "usage: <root> <oracle.json> <trace.json> <bodies.json> <menus.json> <small_paras.json> <jar_check>");
        Path root = Path.of(args[0]);
        JSONObject oracle = new JSONObject(Files.readString(Path.of(args[1]), StandardCharsets.UTF_8));
        rows = oracle.getJSONObject("rows");
        targets = toSet(oracle.getJSONArray("targets"));
        neighbors = toSet(oracle.getJSONArray("neighbors"));
        held = toSet(oracle.getJSONArray("held"));
        JSONObject expectedBuckets = oracle.getJSONObject("buckets");

        installGate();
        System.out.println("PHASE LOADING BEGIN");
        VerifyAddTextSmall.bootParser();
        Global.setFactory(VerifyAddTextSmall.proxy(FactoryAPI.class, (p, m, a) -> switch (m.getName()) {
            case "createMemory" -> new Memory();
            default -> { System.err.println("UNMODELED: " + m); throw new AssertionError(m); }
        }));
        Global.setSettings(VerifyAddTextSmall.proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "isDevMode", "getBoolean", "fileExistsInCommon" -> false;
            case "writeJSONToCommon" -> null;
            case "getCurrentState" -> com.fs.starfarer.api.GameState.TITLE;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getCodeFor" -> 1;
            case "getColor" -> "highlightColor".equals(a[0]) ? Color.ORANGE : new Color(a[0].hashCode());
            case "getSprite" -> VerifyAddTextSmall.proxy(SpriteAPI.class, (sp, sm, sa) -> switch (sm.getName()) {
                case "getWidth" -> 480f;
                case "getHeight" -> 300f;
                default -> { System.err.println("UNMODELED: " + sm); throw new AssertionError(sm); }
            });
            default -> { System.err.println("UNMODELED: " + m); throw new AssertionError(m); }
        }));

        if (!"stock".equals(args[6])) {
            var loading = Class.forName("com.fs.starfarer.loading.LoadingUtils");
            var fromJar = Path.of(loading.getProtectionDomain().getCodeSource().getLocation().toURI());
            check(Files.isSameFile(fromJar, Path.of(args[6])), "not loaded from expected obf jar: " + fromJar);
        }

        C.Object().Õ00000(root.toString());
        Rules.class.getMethod("o00000", String.class, Class.forName("com.fs.starfarer.loading.ResourceLoaderState"))
                .invoke(null, "data/campaign/rules.csv", null);
        var sig = new Class<?>[] {String.class, String.class, InteractionDialogAPI.class, Map.class};
        best = Rules.class.getMethod("o00000", sig);
        all = Rules.class.getMethod("Ò00000", sig);
        tokenGen = new CoreRuleTokenReplacementGeneratorImpl();

        for (var it = expectedBuckets.keys(); it.hasNext(); ) {
            String bucket = (String) it.next();
            int want = expectedBuckets.getInt(bucket);
            int got = Rules.o00000(bucket).size();
            check(got == want, "bucket " + bucket + " count mismatch: want " + want + " got " + got);
        }

        System.out.println("PHASE LOADING END");
        executionPhase = true;
        System.out.println("PHASE EXECUTION BEGIN");
        if ("1".equals(System.getenv("LKE_NEGATIVE_CONTROL"))) {
            org.apache.log4j.Logger.getLogger(VerifyLKEvirensRc9.class).warn("NEGATIVE CONTROL", new RuntimeException("injected captured exception"));
        }
        scenarios();
        System.out.println("PHASE EXECUTION END warnings=" + executionWarnings);
        check(executionWarnings == 0, "execution WARN/ERROR gate: " + executionWarnings);

        Files.writeString(Path.of(args[2]), new JSONArray(TRACE).toString(2) + "\n", StandardCharsets.UTF_8);
        Files.writeString(Path.of(args[3]), new JSONObject(BODIES).toString(2) + "\n", StandardCharsets.UTF_8);
        Files.writeString(Path.of(args[4]), new JSONObject(MENUS).toString(2) + "\n", StandardCharsets.UTF_8);
        Files.writeString(Path.of(args[5]), new JSONObject(SMALL_PARAS).toString(2) + "\n", StandardCharsets.UTF_8);
        System.out.printf("PASS VerifyLKEvirensRc9: %d dispatches, %d trace events, %d bodies, %d menus, %d AddTextSmall captures%n",
                dispatches, TRACE.size(), BODIES.size(), MENUS.size(), SMALL_PARAS.size());
    }

    private static Set<String> toSet(JSONArray arr) throws Exception {
        var set = new TreeSet<String>();
        for (int i = 0; i < arr.length(); i++) set.add(arr.getString(i));
        return set;
    }
}
