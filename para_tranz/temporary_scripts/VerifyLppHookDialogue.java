import com.fs.starfarer.api.FactoryAPI;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.InteractionDialogImageVisual;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.SoundPlayerAPI;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.CharacterDataAPI;
import com.fs.starfarer.api.campaign.FactionAPI;
import com.fs.starfarer.api.campaign.FleetDataAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.PersonImportance;
import com.fs.starfarer.api.campaign.PlanetAPI;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.StarSystemAPI;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.VisualPanelAPI;
import com.fs.starfarer.api.campaign.comm.IntelManagerAPI;
import com.fs.starfarer.api.campaign.econ.EconomyAPI;
import com.fs.starfarer.api.campaign.econ.MarketAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.characters.FullName;
import com.fs.starfarer.api.characters.ImportantPeopleAPI;
import com.fs.starfarer.api.characters.MutableCharacterStatsAPI;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.characters.RelationshipAPI;
import com.fs.starfarer.api.graphics.SpriteAPI;
import com.fs.starfarer.api.impl.SharedUnlockData;
import com.fs.starfarer.api.impl.campaign.CoreRuleTokenReplacementGeneratorImpl;
import com.fs.starfarer.api.impl.campaign.FleetInteractionDialogPluginImpl;
import com.fs.starfarer.api.impl.campaign.RuleBasedInteractionDialogPluginImpl;
import com.fs.starfarer.api.impl.campaign.intel.bar.events.BarEventManager;
import com.fs.starfarer.api.impl.campaign.intel.misc.LuddicShrineIntel;
import com.fs.starfarer.api.impl.campaign.missions.hub.HubMission;
import com.fs.starfarer.api.impl.campaign.missions.luddic.LuddicPilgrimsPath;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.api.loading.PersonMissionSpec;
import com.fs.starfarer.api.util.Misc.Token;
import com.fs.starfarer.campaign.CampaignEngine;
import com.fs.starfarer.campaign.rules.Memory;
import com.fs.starfarer.campaign.rules.Rules;
import com.fs.util.C;
import com.thoughtworks.xstream.converters.reflection.SunUnsafeReflectionProvider;
import java.awt.Color;
import java.lang.reflect.Method;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.json.JSONArray;
import org.json.JSONObject;

/** Full-table Windows RC9 dispatch for lppHook / lppHookCurate dialogue cluster. */
public final class VerifyLppHookDialogue {
    private static final String CLICK = "DialogOptionSelected", INTERCEPT = "FireAllIntercept";
    private static final Pattern TOKEN = Pattern.compile("\\$[A-Za-z0-9_]+(?:\\.[A-Za-z0-9_]+)*");
    private static final List<String> SHRINES = List.of(
        "gilead", "jangala", "hesperus", "volturn", "killa", "beholder_station"
    );
    private static final List<String> TRACE = new ArrayList<>();
    private static final Map<String, String> BODIES = new TreeMap<>();
    private static JSONObject rows;
    private static List<String> targets;
    private static RulesAPI tokenEngine;
    private static Method best, all;

    private static void check(boolean ok, String message) {
        VerifyAddTextSmall.check(ok, message);
    }

    private static void seed(Class<?> type, Object instance, String name, Object value) throws Exception {
        var f = type.getDeclaredField(name);
        f.setAccessible(true);
        f.set(instance, value);
    }

    private static final class Mission extends LuddicPilgrimsPath {
        @Override public boolean callAction(String action, String ruleId, InteractionDialogAPI dialog,
                                            List<Token> params, Map<String, MemoryAPI> mem) {
            boolean result = super.callAction(action, ruleId, dialog, params, mem);
            TRACE.add("mission-action:" + action + ":" + result + ":" + getCurrentStage());
            return result;
        }
    }

    private static final class Site {
        final String id;
        final MemoryAPI orbit = new Memory(), surface = new Memory(), marketMemory = new Memory();
        final MarketAPI market;
        final SectorEntityToken primary;
        final PlanetAPI planet;

        MarketAPI market() { return market; }

        Site(String id, boolean hasMarket) {
            this.id = id;
            orbit.set("$id", id);
            orbit.set("$entity.id", id);
            orbit.set("$menuState", "main");
            orbit.set("$hasMarket", hasMarket);
            orbit.set("$tradeMode", "NONE");
            marketMemory.set("$id", id);
            marketMemory.set("$knowAboutShrine", true);
            marketMemory.set("$tag:luddic_shrine", true);
            if (!hasMarket) {
                orbit.set("$tag:luddic_shrine", true);
            }
            planet = VerifyAddTextSmall.proxy(PlanetAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getMemoryWithoutUpdate", "getMemory" -> surface;
                case "getMarket" -> market();
                case "getId", "getName" -> id;
                case "getCustomInteractionDialogImageVisual", "getCustomEntitySpec", "getCustomEntityType", "getFaction", "getStarSystem" -> null;
                case "getLocation" -> new org.lwjgl.util.vector.Vector2f();
                default -> throw new AssertionError(m);
            });
            primary = VerifyAddTextSmall.proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getMemoryWithoutUpdate", "getMemory" -> orbit;
                case "getMarket" -> market();
                case "getId", "getName" -> id;
                case "getCustomInteractionDialogImageVisual", "getCustomEntitySpec", "getCustomEntityType", "getFaction" -> null;
                case "getLocation" -> new org.lwjgl.util.vector.Vector2f();
                default -> throw new AssertionError(m);
            });
            market = VerifyAddTextSmall.proxy(MarketAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> id;
                case "getName" -> id;
                case "getMemoryWithoutUpdate", "getMemory" -> marketMemory;
                case "isPlanetConditionMarketOnly" -> !hasMarket;
                case "getPlanetEntity" -> hasMarket ? planet : null;
                case "getPrimaryEntity" -> primary;
                case "getFactionId" -> "luddic_church";
                default -> throw new AssertionError(m);
            });
        }
    }

    private static final class Scene {
        final String siteId;
        final Map<String, Site> sites = new HashMap<>();
        final Map<String, MemoryAPI> mem = new HashMap<>();
        final MemoryAPI global = new Memory(), player = new Memory(), factionMem = new Memory();
        final MemoryAPI churchFactionMem = new Memory(), curateMem = new Memory();
        final Map<String, String> menu = new LinkedHashMap<>();
        final Map<String, String> replacedAtEmit = new HashMap<>();
        final List<String> winners = new ArrayList<>(), paragraphs = new ArrayList<>();
        final List<RuleAPI> publishers = new ArrayList<>();
        final List<LuddicShrineIntel> intel = new ArrayList<>();
        final List<Long> xpAwards = new ArrayList<>();
        final InteractionDialogAPI dialog;
        final PersonAPI curate;
        PersonAPI activePerson;
        SectorEntityToken activeTarget;
        Mission activeMission;
        boolean dismissed;

        Scene(String label, String siteId, FullName.Gender gender, boolean didHookStart,
              boolean inProgress, boolean missionCompleted, boolean metCotton) throws Exception {
            this.siteId = siteId;
            TRACE.add("scene:" + label + ":" + siteId + ":" + gender);
            for (var id : SHRINES) {
                sites.put(id, new Site(id, !id.equals("killa") && !id.equals("beholder_station")));
            }
            var site = sites.get(siteId);
            mem.put("global", global);
            mem.put("player", player);
            mem.put("faction", factionMem);
            mem.put("market", site.marketMemory);
            mem.put("local", site.orbit);
            mem.put("entity", site.orbit);
            factionMem.set("$id", "luddic_church");
            if (didHookStart) global.set("$lpp_didHookStart", true);
            if (inProgress) global.set("$lpp_inProgress", true);
            if (missionCompleted) global.set("$lpp_missionCompleted", true);
            if (metCotton) player.set("$metBrotherCotton", true);
            for (var k : List.of("Faithful", "Cynical", "Agnostic", "Atheistic", "Pather")) {
                player.set("$luddicAttitude" + k, 0);
            }
            player.set("$luddicAttitudeLPPHookDone", false);

            var churchFaction = VerifyAddTextSmall.proxy(FactionAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "luddic_church";
                case "getMemory", "getMemoryWithoutUpdate" -> churchFactionMem;
                case "getDisplayName", "getDisplayNameWithArticle", "getDisplayNameLong", "getDisplayNameLongWithArticle" -> "Luddic Church";
                case "getDisplayNameIsOrAre" -> "is";
                case "getEntityNamePrefix" -> "Luddic Church";
                case "getPersonNamePrefixAOrAn" -> "a";
                case "getRelationship" -> 0f;
                default -> throw new AssertionError(m);
            });
            var playerPersonName = new FullName("Player", "Fixture", FullName.Gender.MALE);
            var playerPerson = VerifyAddTextSmall.proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getName" -> playerPersonName;
                case "isMale" -> true;
                case "getFaction" -> null;
                case "getPost" -> "captain";
                case "getRank" -> "captain";
                default -> throw new AssertionError(m);
            });
            var characterData = VerifyAddTextSmall.proxy(CharacterDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getName" -> "Player Fixture";
                case "getPerson" -> playerPerson;
                case "getHonorific" -> null;
                default -> throw new AssertionError(m);
            });
            var fleetData = VerifyAddTextSmall.proxy(FleetDataAPI.class, (p, m, a) -> {
                check(m.getName().equals("getMembersListCopy"), m.toString());
                return List.of();
            });
            var playerFleet = VerifyAddTextSmall.proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getName" -> "Fixture Fleet";
                case "getCommander" -> playerPerson;
                case "getFleetData" -> fleetData;
                case "getFaction" -> null;
                default -> throw new AssertionError(m);
            });
            var curateName = new FullName("Gabriel", "Ash", gender);
            var rankId = gender == FullName.Gender.MALE ? "father"
                : (gender == FullName.Gender.FEMALE ? "mother" : "elder");
            var rel = VerifyAddTextSmall.proxy(RelationshipAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getRel" -> 0f;
                default -> throw new AssertionError(m);
            });
            curate = VerifyAddTextSmall.proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "shrine_curate";
                case "getName" -> curateName;
                case "getNameString" -> curateName.getFullName();
                case "isMale" -> gender == FullName.Gender.MALE;
                case "isFemale" -> gender == FullName.Gender.FEMALE;
                case "getGender" -> gender;
                case "getPostId" -> "shrine_priest";
                case "getPost" -> "Shrine Curate";
                case "getPostArticle" -> "a";
                case "getRankId" -> rankId;
                case "getRank" -> rankId;
                case "getRankArticle" -> "a";
                case "getVoice" -> "faithful";
                case "getMemory", "getMemoryWithoutUpdate" -> curateMem;
                case "getFaction" -> churchFaction;
                case "getRelToPlayer" -> rel;
                case "getImportance" -> PersonImportance.MEDIUM;
                default -> throw new AssertionError(m);
            });
            var curateData = VerifyAddTextSmall.proxy(ImportantPeopleAPI.PersonDataAPI.class, (p, m, a) -> {
                check(m.getName().equals("getPerson"), m.toString());
                return curate;
            });
            var people = VerifyAddTextSmall.proxy(ImportantPeopleAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getData" -> {
                    check(a[0].equals("shrine_curate"), "unexpected person lookup: " + a[0]);
                    yield curateData;
                }
                default -> throw new AssertionError(m);
            });

            var target = VerifyAddTextSmall.proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getId", "getName" -> siteId;
                case "getMemory", "getMemoryWithoutUpdate" -> site.orbit;
                case "getMarket" -> site.market;
                case "getFaction" -> churchFaction;
                case "getLocation" -> new org.lwjgl.util.vector.Vector2f();
                case "getCustomEntitySpec", "getCustomEntityType", "getCustomInteractionDialogImageVisual" -> null;
                case "getActivePerson" -> activePerson;
                case "setActivePerson" -> {
                    activePerson = (PersonAPI) a[0];
                    TRACE.add("active-person:" + (activePerson == null ? "none" : activePerson.getId()));
                    yield null;
                }
                default -> throw new AssertionError(m);
            });
            activeTarget = target;

            var panel = VerifyAddTextSmall.proxy(TextPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "addParagraph" -> {
                    paragraphs.add((String) a[0]);
                    yield null;
                }
                case "highlightInLastPara" -> {
                    TRACE.add("highlight:" + Arrays.toString((String[]) a[0]));
                    yield null;
                }
                case "setHighlightColorsInLastPara" -> {
                    TRACE.add("highlightColors:" + ((Color[]) a[0]).length);
                    yield null;
                }
                default -> throw new AssertionError(m);
            });
            var optionPanel = VerifyAddTextSmall.proxy(OptionPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "clearOptions" -> { menu.clear(); TRACE.add("menu:clear"); yield null; }
                case "addOption" -> {
                    var labelText = (String) a[0];
                    var optId = (String) a[1];
                    check(publishers.stream().anyMatch(r -> r.getOptions().stream()
                        .anyMatch(o -> o.id.equals(optId) && expectedTokenReplacement(o.text, r.getId()).equals(labelText))),
                        "unexpected option: " + optId + " -> " + labelText);
                    check(menu.put(optId, labelText) == null, "duplicate option: " + optId);
                    TRACE.add("menu:add:" + optId);
                    yield null;
                }
                case "removeOption" -> {
                    menu.remove((String) a[0]);
                    TRACE.add("menu:remove:" + a[0]);
                    yield null;
                }
                case "setTooltip" -> {
                    TRACE.add("tooltip:" + a[0] + ":" + a[1]);
                    yield null;
                }
                case "setShortcut" -> {
                    TRACE.add("shortcut:" + a[0] + ":" + a[1]);
                    yield null;
                }
                case "setEnabled" -> {
                    TRACE.add("enabled:" + a[0] + ":" + a[1]);
                    yield null;
                }
                default -> throw new AssertionError(m);
            });
            var visual = VerifyAddTextSmall.proxy(VisualPanelAPI.class, (p, m, a) -> {
                switch (m.getName()) {
                    case "showPersonInfo" -> TRACE.add("visual:person:" + ((PersonAPI) a[0]).getId() + ":" + a[1] + ":" + a[2]);
                    case "showImagePortion" -> TRACE.add("visual:image:" + a[0] + ":" + a[1]);
                    case "showPlanetInfo" -> TRACE.add("visual:planet:" + ((SectorEntityToken) a[0]).getId());
                    default -> throw new AssertionError(m);
                }
                return null;
            });

            var plugin = new RuleBasedInteractionDialogPluginImpl();
            dialog = VerifyAddTextSmall.proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getTextPanel" -> panel;
                case "getOptionPanel" -> optionPanel;
                case "getVisualPanel" -> visual;
                case "getInteractionTarget" -> activeTarget;
                case "getPlugin" -> plugin;
                case "makeOptionOpenCore" -> {
                    TRACE.add("openCore:" + a[0] + ":" + a[1] + ":" + a[2]);
                    yield null;
                }
                case "dismiss" -> { dismissed = true; TRACE.add("dialog:dismiss"); yield null; }
                default -> throw new AssertionError(m);
            });
            seed(RuleBasedInteractionDialogPluginImpl.class, plugin, "dialog", dialog);
            seed(RuleBasedInteractionDialogPluginImpl.class, plugin, "memoryMap", mem);

            var intelManager = VerifyAddTextSmall.proxy(IntelManagerAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getIntel" -> {
                    var cls = (Class<?>) a[0];
                    if (cls == LuddicShrineIntel.class) yield List.copyOf(intel);
                    yield List.of();
                }
                case "hasIntelOfClass" -> false;
                case "addIntel" -> {
                    if (a[0] instanceof LuddicShrineIntel entry) {
                        intel.add(entry);
                        TRACE.add("intel:add:shrine:" + entry.getEntity().getId() + ":" + a[1]);
                    } else if (a[0] instanceof Mission mis) {
                        activeMission = mis;
                        TRACE.add("intel:add:mission:" + mis.getMissionId() + ":" + a[1]);
                    } else {
                        throw new AssertionError("unexpected intel: " + a[0]);
                    }
                    yield null;
                }
                case "addIntelToTextPanel" -> {
                    TRACE.add("intel:notice:" + a[0].getClass().getSimpleName());
                    yield null;
                }
                default -> throw new AssertionError(m);
            });
            var stats = VerifyAddTextSmall.proxy(MutableCharacterStatsAPI.class, (p, m, a) -> {
                check(m.getName().equals("addXP"), m.toString());
                xpAwards.add((Long) a[0]);
                TRACE.add("xp:" + a[0]);
                return null;
            });
            var economy = VerifyAddTextSmall.proxy(EconomyAPI.class, (p, m, a) -> {
                check(m.getName().equals("getMarket") && sites.containsKey(a[0]), m.toString());
                return sites.get(a[0]).market;
            });
            var sound = VerifyAddTextSmall.proxy(SoundPlayerAPI.class, (p, m, a) -> {
                check(m.getName().equals("restartCurrentMusic"), m.toString());
                TRACE.add("sound:restartCurrentMusic");
                return null;
            });
            var rules = VerifyAddTextSmall.proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getBestMatching" -> {
                    check(a[3] == mem, "wrong memory map");
                    var trigger = (String) a[1];
                    var rule = (RuleAPI) best.invoke(null, a);
                    if (trigger.equals(INTERCEPT)) {
                        check(rule == null, "unexpected global intercept");
                        TRACE.add("intercept:none");
                    } else if (trigger.equals("ShrineMainOptions")) {
                        check(rule == null, "unexpected ShrineMainOptions rule");
                        TRACE.add("best:ShrineMainOptions:none");
                    } else {
                        check(rule != null, "missing best match for " + trigger);
                        winners.add(rule.getId());
                        record("best:" + trigger + ":", List.of(rule));
                    }
                    yield rule;
                }
                case "getAllMatching" -> {
                    var trigger = (String) a[1];
                    check(a[3] == mem, "wrong memory map");
                    @SuppressWarnings("unchecked") var found = (List<RuleAPI>) all.invoke(null, a);
                    record("all:" + trigger + ":", found);
                    yield found;
                }
                case "performTokenReplacement" -> {
                    String ruleId = (String) a[0];
                    String raw = (String) a[1];
                    SectorEntityToken targetObj = a[2] != null ? (SectorEntityToken) a[2] : activeTarget;
                    String replaced = tokenEngine.performTokenReplacement(ruleId, raw, targetObj, mem);
                    check(!replaced.contains("$"), "unresolved token in output: " + replaced);
                    String independent = expectedTokenReplacement(raw, ruleId, targetObj);
                    check(replaced.trim().equals(independent), "token replacement divergence for " + ruleId + ": " + replaced + " vs " + independent);
                    replacedAtEmit.put(raw.trim(), replaced.trim());
                    yield replaced;
                }
                default -> throw new AssertionError(m);
            });

            Global.setSector(VerifyAddTextSmall.proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getRules" -> rules;
                case "getImportantPeople" -> people;
                case "getIntelManager" -> intelManager;
                case "getPlayerStats" -> stats;
                case "getPlayerFleet" -> playerFleet;
                case "getCharacterData" -> characterData;
                case "getPlayerPerson" -> playerPerson;
                case "getFaction" -> churchFaction;
                case "getMemoryWithoutUpdate", "getMemory" -> global;
                case "getEconomy" -> economy;
                case "getStarSystem" -> {
                    var id = a[0].equals("yma") ? "killa" : "beholder_station";
                    check(a[0].equals("yma") || a[0].equals("kumari kandam"), "unexpected system: " + a[0]);
                    yield VerifyAddTextSmall.proxy(StarSystemAPI.class, (q, n, v) -> {
                        check(n.getName().equals("getEntitiesWithTag") && v[0].equals("luddic_shrine"), n.toString());
                        return List.of(sites.get(id).primary);
                    });
                }
                case "addScript" -> {
                    TRACE.add("sector:addScript:" + a[0].getClass().getSimpleName());
                    yield null;
                }
                case "getPersistentData" -> new HashMap<String, Object>();
                default -> throw new AssertionError(m);
            }));
            Global.setSoundPlayer(sound);
            var barMgr = new BarEventManager();
            seed(BarEventManager.class, barMgr, "seed", 12345L);
            global.set(BarEventManager.KEY, barMgr, 0f);
            FleetInteractionDialogPluginImpl.inConversation = false;
        }

        void record(String prefix, List<RuleAPI> rules) {
            var ids = rules.stream().map(RuleAPI::getId).toList();
            for (var id : ids) check(rows.has(id), "unexpected rule: " + id);
            publishers.addAll(rules);
            TRACE.add(prefix + ids);
        }

        String expectedTokenReplacement(String raw, String ruleId, SectorEntityToken targetObj) {
            var map = tokenEngine.getTokenReplacements(ruleId, targetObj, mem);
            var m = TOKEN.matcher(raw);
            var sb = new StringBuffer();
            while (m.find()) {
                var tok = m.group();
                var val = map.get(tok);
                check(val != null, "missing token replacement for " + tok + " in " + ruleId);
                m.appendReplacement(sb, Matcher.quoteReplacement(val));
            }
            m.appendTail(sb);
            return sb.toString().trim();
        }

        String expectedTokenReplacement(String raw, String ruleId) {
            return expectedTokenReplacement(raw, ruleId, activeTarget);
        }

        void dispatchOption(String optionId, String... expectedWinners) throws Exception {
            dispatchOption(optionId, true, expectedWinners);
        }

        void dispatchOption(String optionId, boolean requirePublished, String... expectedWinners) throws Exception {
            if (requirePublished) {
                check(menu.containsKey(optionId), "option not in menu: " + optionId + " / " + menu.keySet());
            }
            TRACE.add("click:" + optionId);
            mem.get("local").set("$option", optionId, 0f);
            winners.clear();
            paragraphs.clear();
            publishers.clear();
            replacedAtEmit.clear();
            check(FireBest.fire(null, dialog, mem, CLICK), "FireBest failed for " + optionId);
            if (expectedWinners.length > 0) {
                check(winners.equals(List.of(expectedWinners)),
                    "winners mismatch for " + optionId + ": got " + winners + ", expected " + List.of(expectedWinners));
            }
            int idx = 0;
            for (var rule : publishers) {
                var id = rule.getId();
                var cell = rows.getString(id);
                var variants = rule.getText();
                if (cell.isBlank()) {
                    check(variants.stream().allMatch(String::isBlank), "unexpected text on " + id);
                    continue;
                }
                check(variants.size() == 1, "expected single variant on " + id);
                var parsed = variants.get(0);
                check(parsed.trim().equals(cell.trim()), "parser changed body content: " + id);
                var expectedText = replacedAtEmit.containsKey(parsed.trim())
                    ? replacedAtEmit.get(parsed.trim())
                    : expectedTokenReplacement(parsed, id);
                check(idx < paragraphs.size() && paragraphs.get(idx).trim().equals(expectedText),
                    "paragraph mismatch for " + id + ": got=" + (idx < paragraphs.size() ? paragraphs.get(idx) : "<none>")
                        + " expected=" + expectedText);
                if (targets.contains(id)) {
                    // Key by id + gender when person tokens appear, and also record canonical BODIES.
                    BODIES.put(id + ":" + curate.getGender(), paragraphs.get(idx));
                }
                idx++;
            }
            check(idx == paragraphs.size(), "extra paragraphs for " + optionId + ": " + paragraphs);
            TRACE.add("menu:" + menu.keySet());
            for (var scope : List.of("local", "entity", "global", "player", "market")) {
                var m = mem.get(scope);
                if (m == null) continue;
                var snap = new TreeMap<String, Object>();
                for (var key : m.getKeys()) {
                    if (key.equals("$lpp_ref")) {
                        snap.put(key, "<Mission:lpp>");
                    } else if (key.equals(BarEventManager.KEY)) {
                        snap.put(key, "<BarEventManager>");
                    } else {
                        snap.put(key, m.get(key));
                    }
                }
                TRACE.add(scope + ":" + snap);
            }
        }
    }

    private static void runScenarios() throws Exception {
        // 1. Gilead: nope -> shrineDoLeave -> lppHookShrineLeave
        {
            var s = new Scene("1_gilead_nope", "gilead", FullName.Gender.MALE, false, false, false, false);
            s.dispatchOption("lpp_gileadShrineLeave1", false, "lppGileadShrineLeave1", "lppHookStart");
            s.dispatchOption("lpp_hookNope", "lppHookNope", "lppHookShrineLeave");
            check(s.global.getBoolean("$lpp_didHookStart"), "didHookStart not set");
            check(s.sites.get("gilead").orbit.getBoolean("$justVisitedShrine"), "justVisitedShrine not set");
            check(!s.menu.containsKey("lpp_gileadShrineVisitStart"), "justVisitedShrine must suppress revisit option");
        }

        // 2. Jangala: polite -> walkAlready -> leaveA -> lppHookShrineLeave
        {
            var s = new Scene("2_jangala_leaveA", "jangala", FullName.Gender.FEMALE, false, false, false, false);
            s.dispatchOption("lpp_jangalaShrineLeave", false, "lppJangalaShrineLeave", "lppHookStart");
            s.dispatchOption("lpp_hookPolite", "lppHookPolite");
            s.dispatchOption("lpp_hookWalkAlready", "lppHookWalkAlready");
            s.dispatchOption("lpp_hookLeaveA", "lppHookLeaveA", "lppHookShrineLeave");
        }

        // 3. Gilead: learn -> leaveB -> lppHookShrineLeave
        {
            var s = new Scene("3_gilead_leaveB", "gilead", FullName.Gender.MALE, false, false, false, false);
            s.dispatchOption("lpp_gileadShrineLeave1", false, "lppGileadShrineLeave1", "lppHookStart");
            s.dispatchOption("lpp_hookPolite", "lppHookPolite");
            s.dispatchOption("lpp_hookLearn", "lppHookLearn");
            s.dispatchOption("lpp_hookLeaveB", "lppHookLeaveB", "lppHookShrineLeave");
        }

        // 4. Gilead (MALE Father, metCotton=false): joinPrayer -> CurateStart (IntroB) -> Adult -> Segue -> StartPilgrimage -> InfoDump -> Credits -> Upload -> Upload2 (BeginMission lpp) -> SeeyaAgnostic -> lppHookShrineLeave
        {
            var s = new Scene("4_gilead_joinPrayer_full_male", "gilead", FullName.Gender.MALE, false, false, false, false);
            s.dispatchOption("lpp_gileadShrineLeave1", false, "lppGileadShrineLeave1", "lppHookStart");
            s.dispatchOption("lpp_hookYesAnd", "lppHookYesAnd");
            s.dispatchOption("lpp_hookJoinPrayer", "lppHookJoinPrayer");
            check(s.player.getInt("$luddicAttitudeFaithful") == 1, "Faithful not incremented");
            s.dispatchOption("lpp_hookCurateStart", "lppHookCurateStart", "lppHookCurateStartIntroB");
            check(s.menu.containsKey("lpp_hookCurateBlessing"), "Blessing should be published for Faithful");
            s.dispatchOption("lpp_hookCurateBlessing", "lppHookCurateBlessing", "lppHookCurateSegue");
            s.dispatchOption("lpp_hookCurateStartPilgrimage", "lppHookCurateStartPilgrimage", "lppHookCurateInfoDump");
            s.dispatchOption("lpp_hookCurateCredits", "lppHookCurateCredits", "lppHookCurateShrineCoordinates", "lppHookCurateShrineCoordinates1");
            s.dispatchOption("lpp_hookCurateUpload", "lppHookCurateUpload");
            check(s.intel.size() == 6, "expected 6 shrine intels added: " + s.intel.size());
            s.dispatchOption("lpp_hookCurateUpload2", "lppHookCurateUpload2");
            check(s.global.getBoolean("$lpp_inProgress") && s.activeMission != null, "mission lpp not started");
            check(!s.menu.containsKey("lpp_hookCurateCottonAsk"), "CottonAsk should be removed when !metBrotherCotton");
            s.dispatchOption("lpp_hookCurateSeeyaAgnostic", "lppHookCurateSeeyaAgnostic", "lppHookCurateSeeya", "lppHookShrineLeave");
            check(s.xpAwards.equals(List.of(12000L)), "expected 12000 XP for Gilead visit, got " + s.xpAwards);
        }

        // 5. Jangala (FEMALE Mother, metCotton=true): pretendPrayer -> CurateStart -> UseLine -> Segue -> HowKnow -> InfoDump -> Charity -> Upload -> Upload2 -> CottonAsk -> SeeyaFaithful -> lppHookShrineLeave
        {
            var s = new Scene("5_jangala_pretendPrayer_female", "jangala", FullName.Gender.FEMALE, false, false, false, true);
            s.dispatchOption("lpp_jangalaShrineLeave", false, "lppJangalaShrineLeave", "lppHookStart");
            s.dispatchOption("lpp_hookLearn", "lppHookLearn");
            s.dispatchOption("lpp_hookPretendPrayer", "lppHookPretendPrayer");
            check(s.player.getInt("$luddicAttitudeCynical") == 1, "Cynical not incremented");
            s.dispatchOption("lpp_hookCurateStart", "lppHookCurateStart", "lppHookCurateStartIntroB");
            s.dispatchOption("lpp_hookCurateUseLine", "lppHookCurateUseLine", "lppHookCurateSegue");
            s.dispatchOption("lpp_hookCurateHowKnow", "lppHookCurateHowKnow", "lppHookCurateInfoDump");
            s.dispatchOption("lpp_hookCurateCharity", "lppHookCurateCharity", "lppHookCurateShrineCoordinates", "lppHookCurateShrineCoordinates1");
            s.dispatchOption("lpp_hookCurateUpload", "lppHookCurateUpload");
            s.dispatchOption("lpp_hookCurateUpload2", "lppHookCurateUpload2");
            check(s.menu.containsKey("lpp_hookCurateCottonAsk"), "CottonAsk should stay when metBrotherCotton");
            s.dispatchOption("lpp_hookCurateSeeyaFaithful", "lppHookCurateSeeyaFaithful", "lppHookCurateSeeya", "lppHookShrineLeave");
        }

        // 6. Beholder (ANY Elder): pretendPolite -> CurateStart -> Blessing -> Segue -> NotPilgrim -> AgnosticOut -> InfoDump -> Visit -> Upload -> Upload2 -> SeeyaCynical -> lppHookShrineLeaveBeholder -> Beholder2
        {
            var s = new Scene("6_beholder_pretendPolite_any", "beholder_station", FullName.Gender.ANY, false, false, false, false);
            s.dispatchOption("beholderShrineLeave1", false, "lppBeholderShrineLeave1", "lppHookStart");
            s.dispatchOption("lpp_hookPolite", "lppHookPolite");
            s.dispatchOption("lpp_hookWalkAlready", "lppHookWalkAlready");
            s.dispatchOption("lpp_hookPretendPolite", "lppHookPretendPolite");
            check(s.player.getInt("$luddicAttitudeAgnostic") == 1, "Agnostic not incremented");
            s.dispatchOption("lpp_hookCurateStart", "lppHookCurateStart", "lppHookCurateStartIntroB");
            check(!s.menu.containsKey("lpp_hookCurateBlessing"), "Blessing must not be published when !Faithful");
            s.dispatchOption("lpp_hookCurateAdult", "lppHookCurateAdult", "lppHookCurateSegue");
            check(s.player.getInt("$ethosSarcastic") == 1, "ethosSarcastic");
            s.dispatchOption("lpp_hookCurateNotPilgrim", "lppHookCurateNotPilgrim", "lppHookCurateAgnosticOut", "lppHookCurateInfoDump");
            s.dispatchOption("lpp_hookCurateVisit", "lppHookCurateVisit", "lppHookCurateShrineCoordinates", "lppHookCurateShrineCoordinates1");
            s.dispatchOption("lpp_hookCurateUpload", "lppHookCurateUpload");
            s.dispatchOption("lpp_hookCurateUpload2", "lppHookCurateUpload2");
            s.dispatchOption("lpp_hookCurateSeeyaCynical", "lppHookCurateSeeyaCynical", "lppHookCurateSeeya", "lppHookShrineLeaveBeholder");
            s.dispatchOption("shrineDoLeaveBeholder2", "lppHookShrineLeaveBeholder2");
            check(s.dismissed, "expected DismissDialog on beholder leave");
        }

        // 7. Beholder (MALE): troll -> CurateStart -> Thanks -> Segue -> Secular -> AgnosticOut -> InfoDump -> HowManyA -> Pilgrimage -> Upload -> Upload2 -> SeeyaPather -> lppHookShrineLeaveBeholder
        {
            var s = new Scene("7_beholder_troll_pather", "beholder_station", FullName.Gender.MALE, false, false, false, false);
            s.dispatchOption("beholderShrineLeave1", false, "lppBeholderShrineLeave1", "lppHookStart");
            s.dispatchOption("lpp_hookTroll", "lppHookTroll");
            check(s.player.getInt("$luddicAttitudeCynical") == 1 && s.player.getInt("$ethosSarcastic") == 1, "troll stats");
            s.dispatchOption("lpp_hookCurateStart", "lppHookCurateStart", "lppHookCurateStartIntroB");
            s.dispatchOption("lpp_hookCurateThanks", "lppHookCurateThanks", "lppHookCurateSegue");
            s.dispatchOption("lpp_hookCurateSecular", "lppHookCurateSecular", "lppHookCurateAgnosticOut", "lppHookCurateInfoDump");
            s.dispatchOption("lpp_hookCurateHowMany", "lppHookCurateHowManyA");
            s.dispatchOption("lpp_hookCuratePilgrimage", "lppHookCuratePilgrimage", "lppHookCurateShrineCoordinates", "lppHookCurateShrineCoordinates1");
            s.dispatchOption("lpp_hookCurateUpload", "lppHookCurateUpload");
            s.dispatchOption("lpp_hookCurateUpload2", "lppHookCurateUpload2");
            s.dispatchOption("lpp_hookCurateSeeyaPather", "lppHookCurateSeeyaPather", "lppHookCurateSeeya", "lppHookShrineLeaveBeholder");
        }

        // 8. AntiTech -> CurateStartIntroA ($do_contrition on local/curateMem vs entity) + Thanks1 -> SegueNot boundary check
        {
            var s = new Scene("8_antitech_introA_and_thanks1_boundary", "gilead", FullName.Gender.FEMALE, false, false, false, false);
            s.dispatchOption("lpp_gileadShrineLeave1", false, "lppGileadShrineLeave1", "lppHookStart");
            s.dispatchOption("lpp_hookPolite", "lppHookPolite");
            s.dispatchOption("lpp_hookAntiTech1", "lppHookAntiTech1");
            s.dispatchOption("lpp_hookAntiTech2", "lppHookAntiTech2");
            // In vanilla RuleBasedInteractionDialogPluginImpl, BeginConversation switches local to curateMem;
            // seed $do_contrition on curateMem to exercise the LPPHookCurateIntro == $do_contrition branch A.
            s.curateMem.set("$do_contrition", true, 0f);
            s.dispatchOption("lpp_hookCurateStart", "lppHookCurateStart", "lppHookCurateStartIntroA");
            // Verify RC9 held Thanks1 -> SegueNot control flow stays intact across all 3 trees.
            s.dispatchOption("lpp_hookCurateThanks1", "lppHookCurateThanks1", "lppHookCurateSegueNot");
        }

        // 9. Beholder when lpp_inProgress=true: lppBeholderShrineLeave1 -> lppHookDoneBeholder -> BeholderShrineMainOptions
        {
            var s = new Scene("9_beholder_inProgress_done", "beholder_station", FullName.Gender.MALE, false, true, false, false);
            s.dispatchOption("beholderShrineLeave1", false, "lppBeholderShrineLeave1", "lppHookDoneBeholder");
            check(s.menu.containsKey("lpp_beholderShrineVisit") && s.menu.containsKey("lpp_beholderShrineRealLeave"),
                "expected BeholderShrineMainOptions");
        }
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 4, "usage: <rules root> <oracle> <trace> <bodies>");
        VerifyAddTextSmall.bootParser();
        var sprite = VerifyAddTextSmall.proxy(SpriteAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getWidth" -> 480f;
            case "getHeight" -> 300f;
            default -> throw new AssertionError(m);
        });
        PersonMissionSpec[] lppSpecHolder = new PersonMissionSpec[1];
        Global.setSettings(VerifyAddTextSmall.proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "isDevMode", "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt", "getCodeFor" -> 1;
            case "getColor" -> Color.WHITE;
            case "getSpriteName" -> "fixture_sprite";
            case "getSprite" -> sprite;
            case "getAllBarEventSpecs" -> List.of();
            case "getMissionSpec" -> {
                check(a[0].equals("lpp"), "unexpected mission spec: " + a[0]);
                yield lppSpecHolder[0];
            }
            default -> throw new AssertionError(m);
        }));
        var specJson = new JSONObject();
        specJson.put("mission id", "lpp");
        specJson.put("person id", "");
        specJson.put("min rep", "");
        specJson.put("max rep", "");
        specJson.put("freq", 0.0);
        specJson.put("min timeout", 0.0);
        specJson.put("max timeout", 0.0);
        specJson.put("importance", "");
        specJson.put("plugin", "");
        specJson.put("icon", "");
        specJson.put("tagsAll", "");
        specJson.put("tagsAny", "");
        specJson.put("tagsNotAny", "");
        specJson.put("tags", "");
        specJson.put("reqMissionAny", "");
        specJson.put("reqMissionAll", "");
        specJson.put("reqMissionNone", "");
        lppSpecHolder[0] = new PersonMissionSpec(specJson) {
            @Override public HubMission createMission() {
                return new Mission();
            }
        };
        Global.setFactory(VerifyAddTextSmall.proxy(FactoryAPI.class, (p, m, a) -> {
            check(m.getName().equals("createCargo"), m.toString());
            return null;
        }));
        seed(SharedUnlockData.class, null, "instance", new SharedUnlockData() {
            @Override public boolean reportPlayerAwareOfIllustration(String id, boolean save) { return false; }
            @Override public void saveIfNeeded() {}
        });
        var shell = (CampaignEngine) new SunUnsafeReflectionProvider().newInstance(CampaignEngine.class);
        tokenEngine = shell.getRules();
        tokenEngine.addTokenReplacementGenerator(new CoreRuleTokenReplacementGeneratorImpl());

        var oracle = new JSONObject(Files.readString(Path.of(args[1])));
        rows = oracle.getJSONObject("rows");
        var targetsJson = oracle.getJSONArray("targets");
        targets = new ArrayList<>();
        for (int i = 0; i < targetsJson.length(); i++) {
            targets.add(targetsJson.getString(i));
        }

        C.Object().Õ00000(Path.of(args[0]).toString());
        Rules.class.getMethod("o00000", String.class, Class.forName("com.fs.starfarer.loading.ResourceLoaderState"))
            .invoke(null, "data/campaign/rules.csv", null);

        var buckets = oracle.getJSONObject("buckets");
        for (var it = buckets.keys(); it.hasNext();) {
            var key = (String) it.next();
            check(Rules.o00000(key).size() == buckets.getInt(key),
                "bucket size drift for " + key + ": got " + Rules.o00000(key).size());
        }
        var sig = new Class<?>[] {String.class, String.class, InteractionDialogAPI.class, Map.class};
        best = Rules.class.getMethod("o00000", sig);
        all = Rules.class.getMethod("Ò00000", sig);

        runScenarios();

        for (var id : targets) {
            boolean covered = BODIES.keySet().stream().anyMatch(k -> k.startsWith(id + ":"));
            check(covered, "target rule not reached in dispatch scenarios: " + id);
        }
        Files.writeString(Path.of(args[2]), new JSONArray(TRACE).toString(2) + "\n");
        Files.writeString(Path.of(args[3]), new JSONObject(BODIES).toString(2) + "\n");
        System.out.println("PASS 9 scenarios, " + targets.size() + " targets covered, "
            + TRACE.size() + " trace events");
    }
}
