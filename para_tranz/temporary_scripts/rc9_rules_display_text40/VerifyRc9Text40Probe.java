import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.CampaignClockAPI;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.CharacterDataAPI;
import com.fs.starfarer.api.campaign.FactionAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.RepLevel;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.econ.MarketAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.characters.FullName;
import com.fs.starfarer.api.characters.ImportantPeopleAPI;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.impl.campaign.CoreRuleTokenReplacementGeneratorImpl;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireAll;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.api.util.Misc;
import com.fs.starfarer.campaign.CampaignEngine;
import com.fs.starfarer.campaign.rules.Memory;
import com.fs.starfarer.campaign.rules.Rules;
import com.thoughtworks.xstream.converters.reflection.SunUnsafeReflectionProvider;
import java.awt.Color;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Isolated RC9 native rule-engine, token-generator, highlight-renderer, and
 * full-script dispatch probe for the 9-row safe subset of the 40-item slice.
 */
public final class VerifyRc9Text40Probe {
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

    private static void check(boolean ok, String reason) {
        VerifyAddTextSmall.check(ok, reason);
    }

    private static <T> T proxy(Class<T> cls, java.lang.reflect.InvocationHandler h) {
        return VerifyAddTextSmall.proxy(cls, h);
    }

    private static List<String> highlightSpans(String body, String[] words) throws Exception {
        var renderer = RENDERER.getConstructor().newInstance();
        var textField = RENDERER.getDeclaredField("õo0000");
        textField.setAccessible(true);
        textField.set(renderer, body);
        var maskField = RENDERER.getDeclaredField("if.new");
        maskField.setAccessible(true);
        MATCHER.invoke(renderer, (Object) words);
        boolean[] mask = (boolean[]) maskField.get(renderer);
        var out = new ArrayList<String>();
        for (int i = 0; i < body.length(); ) {
            if (!mask[i]) {
                i++;
                continue;
            }
            int j = i + 1;
            while (j < body.length() && mask[j]) {
                j++;
            }
            out.add(body.substring(i, j));
            i = j;
        }
        return out;
    }

    private static PersonAPI makePerson(String id, String first, String last, boolean male, String post, String rank, FactionAPI faction, MarketAPI market) {
        var name = new FullName(first, last, male ? FullName.Gender.MALE : FullName.Gender.FEMALE);
        return proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getId" -> id;
            case "getName" -> name;
            case "isMale" -> male;
            case "getFaction" -> faction;
            case "getMarket" -> market;
            case "getPost" -> post;
            case "getRank" -> rank;
            default -> throw new AssertionError(m);
        });
    }

    private static final class Harness {
        final RulesAPI rulesEngine;
        final CoreRuleTokenReplacementGeneratorImpl tokenGen = new CoreRuleTokenReplacementGeneratorImpl();
        final List<String> events = new ArrayList<>();
        final List<String> paragraphs = new ArrayList<>();
        final List<String> smallTexts = new ArrayList<>();
        final List<String> highlightCalls = new ArrayList<>();
        final List<String> options = new ArrayList<>();
        final Map<String, MemoryAPI> scope = new LinkedHashMap<>();
        final InteractionDialogAPI dialog;
        final CampaignFleetAPI playerFleet;
        SectorEntityToken targetEntity;
        MarketAPI marketRef;
        boolean playerMale = true;
        boolean npcMale = true;
        String honorific = null;
        boolean hasOmki = false;
        boolean isAtBestInhospitable = false;
        String factionId = "tritachyon";
        boolean glamorHidden = true;

        private MemoryAPI trackedMemory(String ns) {
            MemoryAPI m = new Memory();
            return proxy(MemoryAPI.class, (o, method, a) -> {
                if (Set.of("set", "unset", "expire", "clear", "removeAllRequired").contains(method.getName())) {
                    events.add("mem:" + ns + ":" + method.getName() + ":" + Arrays.toString(a));
                }
                try {
                    return method.invoke(m, a);
                } catch (InvocationTargetException e) {
                    throw e.getCause();
                }
            });
        }

        Harness(RulesAPI engine) {
            this.rulesEngine = engine;
            reset("tritachyon", true, true, null, false, false);
            var faction = proxy(FactionAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> factionId;
                case "getDisplayName" -> "Tri-Tachyon";
                case "getDisplayNameLong" -> "the Tri-Tachyon Corporation";
                case "getDisplayNameWithArticle" -> "the Tri-Tachyon";
                case "getDisplayNameLongWithArticle" -> "the Tri-Tachyon Corporation";
                case "getDisplayNameIsOrAre" -> "is";
                case "getEntityNamePrefix" -> "Tri-Tachyon";
                case "getPersonNamePrefixAOrAn" -> "a";
                case "getRelationship" -> 0f;
                case "isAtBest" -> isAtBestInhospitable && a[1] == RepLevel.INHOSPITABLE;
                case "isAtWorst" -> !isAtBestInhospitable;
                case "isNeutralFaction", "isHostile", "isPlayerFaction" -> false;
                case "adjustRelationship" -> {
                    events.add("factionRep:" + Arrays.toString(a));
                    yield null;
                }
                default -> throw new AssertionError(m);
            });
            var npc = proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getName" -> new FullName("Officer", "Vane", npcMale ? FullName.Gender.MALE : FullName.Gender.FEMALE);
                case "isMale" -> npcMale;
                case "getFaction" -> faction;
                case "getPost" -> "patrol commander";
                case "getRank" -> "commander";
                case "getRelToPlayer" -> proxy(com.fs.starfarer.api.characters.RelationshipAPI.class, (rp, rm, ra) -> {
                    if ("adjustRelationship".equals(rm.getName())) {
                        events.add("personRep:" + Arrays.toString(ra));
                        return null;
                    }
                    throw new AssertionError(rm);
                });
                default -> throw new AssertionError(m);
            });
            var commEntry = proxy(com.fs.starfarer.api.campaign.CommDirectoryEntryAPI.class, (p, m, a) -> switch (m.getName()) {
                case "setHidden" -> {
                    glamorHidden = (Boolean) a[0];
                    events.add("setHidden:glamor_rotanev:" + glamorHidden);
                    yield null;
                }
                default -> throw new AssertionError(m);
            });
            var commDir = proxy(com.fs.starfarer.api.campaign.CommDirectoryAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getEntryForPerson" -> "glamor_rotanev".equals(a[0]) ? commEntry : null;
                default -> throw new AssertionError(m);
            });
            var glamorPerson = makePerson("glamor_rotanev", "Zunya", "Glamor-Rotanev", false, "director", "VP", faction, null);
            var glamorWithMarket = proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getMarket" -> marketRef;
                default -> {
                    try {
                        yield m.invoke(glamorPerson, a);
                    } catch (InvocationTargetException e) {
                        throw e.getCause();
                    }
                }
            });
            var glamorData = proxy(ImportantPeopleAPI.PersonDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getPerson" -> glamorWithMarket;
                case "getCheckedOutForInteraction" -> false;
                default -> throw new AssertionError(m);
            });
            var importantPeople = proxy(ImportantPeopleAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getData" -> {
                    events.add("people:getData:" + a[0]);
                    yield "glamor_rotanev".equals(a[0]) ? glamorData : null;
                }
                case "getPerson" -> "glamor_rotanev".equals(a[0]) ? glamorWithMarket : null;
                case "returnPerson" -> {
                    events.add("people:return:" + a[1]);
                    if ("hidden".equals(String.valueOf(a[1]))) {
                        glamorHidden = true;
                    }
                    yield null;
                }
                case "excludeFromGetPerson" -> {
                    events.add("people:exclude:" + a[0]);
                    glamorHidden = true;
                    yield null;
                }
                case "resetExcludeFromGetPerson" -> {
                    events.add("people:unhide:" + a[0]);
                    glamorHidden = false;
                    yield null;
                }
                default -> throw new AssertionError(m);
            });
            var charData = proxy(CharacterDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getName" -> "Alex Mercer";
                case "getPerson" -> makePerson("player", "Alex", "Mercer", playerMale, "commander", "captain", faction, null);
                case "getHonorific" -> honorific;
                default -> throw new AssertionError(m);
            });
            var emptyLocation = proxy(com.fs.starfarer.api.campaign.LocationAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getFleets", "getAllEntities", "getEntitiesWithTag" -> List.of();
                default -> throw new AssertionError(m);
            });
            var fleetData = proxy(com.fs.starfarer.api.campaign.FleetDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getOfficersCopy" -> List.of();
                case "getMembersListCopy" -> {
                    if (!hasOmki) {
                        yield List.of();
                    }
                    var hull = proxy(com.fs.starfarer.api.combat.ShipHullSpecAPI.class, (hp, hm, ha) -> switch (hm.getName()) {
                        case "getBaseHullId", "getHullId" -> "onslaught_mk1";
                        default -> throw new AssertionError(hm);
                    });
                    var member = proxy(com.fs.starfarer.api.fleet.FleetMemberAPI.class, (mp, mm, ma) -> switch (mm.getName()) {
                        case "getHullSpec" -> hull;
                        case "isFighterWing" -> false;
                        default -> throw new AssertionError(mm);
                    });
                    yield List.of(member);
                }
                default -> throw new AssertionError(m);
            });
            var market = proxy(MarketAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getName" -> "Eochu Bres";
                case "getId" -> "eochu_bres";
                case "getFaction" -> faction;
                case "getSize" -> 5;
                case "isHidden", "isPlayerOwned", "isPlanetConditionMarketOnly" -> false;
                case "getPeopleCopy" -> List.of();
                case "getCommDirectory" -> commDir;
                case "getMemoryWithoutUpdate" -> scope.get("market");
                case "getPrimaryEntity" -> targetEntity();
                default -> throw new AssertionError(m);
            });
            marketRef = market;
            targetEntity = proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "entity_fixture";
                case "getName" -> "Eochu Bres";
                case "getMarket" -> market;
                case "getFaction" -> faction;
                case "getActivePerson" -> npc;
                case "getMemoryWithoutUpdate", "getMemory" -> scope.get("entity");
                case "getCustomEntitySpec", "getCustomEntityType", "getStarSystem" -> null;
                case "getContainingLocation" -> emptyLocation;
                case "getLocation" -> new org.lwjgl.util.vector.Vector2f(0f, 0f);
                default -> throw new AssertionError(m);
            });
            playerFleet = proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getName" -> "Mercer Fleet";
                case "getLocation" -> new org.lwjgl.util.vector.Vector2f(0f, 0f);
                case "getContainingLocation" -> emptyLocation;
                case "getCargo" -> null;
                case "getCommander" -> npc;
                case "getFleetData" -> fleetData;
                case "getMemoryWithoutUpdate" -> scope.get("player");
                case "getFaction" -> faction;
                default -> throw new AssertionError(m);
            });

            var rulesProxy = proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getBestMatching" -> {
                    @SuppressWarnings("unchecked")
                    var row = rulesEngine.getBestMatching(
                            (String) a[0], (String) a[1], (InteractionDialogAPI) a[2], (Map<String, MemoryAPI>) a[3]);
                    events.add("best:" + a[1] + ":" + (row == null ? "<none>" : row.getId()));
                    yield row;
                }
                case "getAllMatching" -> {
                    String trig = (String) a[1];
                    @SuppressWarnings("unchecked")
                    var rows = rulesEngine.getAllMatching(
                            (String) a[0], trig, (InteractionDialogAPI) a[2], (Map<String, MemoryAPI>) a[3]);
                    List<String> ids = new ArrayList<>();
                    for (RuleAPI r : rows) {
                        ids.add(r.getId());
                    }
                    events.add("all:" + trig + ":" + ids);
                    yield rows;
                }
                case "performTokenReplacement" -> {
                    String ruleId = (String) a[0];
                    String text = (String) a[1];
                    @SuppressWarnings("unchecked")
                    var memMap = (Map<String, MemoryAPI>) a[3];
                    var replacements = tokenGen.getTokenReplacements(ruleId, targetEntity, memMap);
                    String out = text;
                    // Expand generated tokens longest-first, then memory tokens.
                    List<String> keys = new ArrayList<>(replacements.keySet());
                    keys.sort((x, y) -> Integer.compare(y.length(), x.length()));
                    for (String k : keys) {
                        out = out.replace(k, replacements.get(k));
                    }
                    if (memMap.get("local") != null) {
                        for (String mk : memMap.get("local").getKeys()) {
                            if (mk.startsWith("$")) {
                                out = out.replace(mk, String.valueOf(memMap.get("local").get(mk)));
                            }
                        }
                    }
                    if (memMap.get("market") != null) {
                        for (String mk : memMap.get("market").getKeys()) {
                            if (mk.startsWith("$")) {
                                out = out.replace(mk, String.valueOf(memMap.get("market").get(mk)));
                            }
                        }
                    }
                    yield out;
                }
                case "getTokenReplacements" -> tokenGen.getTokenReplacements((String) a[0], a[1], (Map<String, MemoryAPI>) a[2]);
                default -> throw new AssertionError(m);
            });

            var clock = proxy(CampaignClockAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getMonth" -> 5;
                default -> throw new AssertionError(m);
            });

            Global.setSector(proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getRules" -> rulesProxy;
                case "getPlayerFleet" -> playerFleet;
                case "getCharacterData" -> charData;
                case "getPlayerPerson" -> charData.getPerson();
                case "getImportantPeople" -> importantPeople;
                case "getFaction", "getPlayerFaction" -> faction;
                case "getClock" -> clock;
                case "getIntelManager" -> proxy(com.fs.starfarer.api.campaign.comm.IntelManagerAPI.class, (ip, im, ia) -> switch (im.getName()) {
                    case "getIntel" -> List.of();
                    default -> throw new AssertionError(im);
                });
                case "adjustPlayerReputation" -> {
                    var env = (com.fs.starfarer.api.impl.campaign.CoreReputationPlugin.RepActionEnvelope) a[0];
                    if (env.param instanceof com.fs.starfarer.api.impl.campaign.CoreReputationPlugin.CustomRepImpact imp) {
                        events.add("adjustRep:" + imp.limit + ":" + imp.delta);
                    } else {
                        events.add("adjustRep:" + env.action);
                    }
                    yield new com.fs.starfarer.api.campaign.ReputationActionResponsePlugin.ReputationAdjustmentResult(0.03f);
                }
                case "getCampaignUI" -> null;
                default -> throw new AssertionError(m);
            }));

            var textPanel = proxy(TextPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "addParagraph", "addPara" -> {
                    String s = (String) a[0];
                    if (a.length == 1) {
                        paragraphs.add(s);
                        events.add("addPara");
                    } else {
                        smallTexts.add(s);
                        events.add("addSmall:" + s);
                    }
                    yield null;
                }
                case "setFontSmallInsignia", "setFontInsignia" -> null;
                case "setHighlightColorsInLastPara" -> {
                    events.add("hlColors:" + Arrays.toString((Color[]) a[0]));
                    yield null;
                }
                case "highlightInLastPara" -> {
                    String[] words;
                    if (a.length == 1) {
                        words = (String[]) a[0];
                    } else {
                        words = (String[]) a[1];
                    }
                    highlightCalls.addAll(Arrays.asList(words));
                    events.add("hlCall:" + Arrays.toString(words));
                    if (!paragraphs.isEmpty()) {
                        try {
                            String lastPara = paragraphs.get(paragraphs.size() - 1);
                            List<String> matched = highlightSpans(lastPara, words);
                            events.add("hlRendered:" + matched);
                        } catch (Exception e) {
                            throw new RuntimeException(e);
                        }
                    }
                    yield null;
                }
                default -> throw new AssertionError(m);
            });

            var optionPanel = proxy(OptionPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "clearOptions" -> {
                    options.clear();
                    events.add("clearOptions");
                    yield null;
                }
                case "addOption" -> {
                    options.add(a[1] + ":" + a[0]);
                    events.add("addOption:" + a[1]);
                    yield null;
                }
                case "setTooltip", "setShortcut", "setEnabled" -> {
                    events.add(m.getName() + ":" + a[0]);
                    yield null;
                }
                case "hasOption" -> true;
                default -> throw new AssertionError(m);
            });

            dialog = proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getInteractionTarget" -> targetEntity;
                case "getTextPanel" -> textPanel;
                case "getOptionPanel" -> optionPanel;
                case "getVisualPanel", "getPlugin" -> null;
                case "makeOptionOpenCore" -> {
                    events.add("makeOptionOpenCore:" + a[0] + ":" + a[1] + ":" + a[2]);
                    yield null;
                }
                default -> throw new AssertionError(m);
            });
        }

        private SectorEntityToken targetEntity() {
            return targetEntity;
        }

        void reset(String faction, boolean pMale, boolean nMale, String hon, boolean omki, boolean inhospitable) {
            this.factionId = faction;
            this.playerMale = pMale;
            this.npcMale = nMale;
            this.honorific = hon;
            this.hasOmki = omki;
            this.isAtBestInhospitable = inhospitable;
            this.glamorHidden = true;
            events.clear();
            paragraphs.clear();
            smallTexts.clear();
            highlightCalls.clear();
            options.clear();
            scope.clear();
            for (String ns : List.of("local", "entity", "faction", "player", "global", "market", "sourceMarket", "person")) {
                scope.put(ns, trackedMemory(ns));
            }
            scope.get("local").set("$post", "patrol commander");
            scope.get("local").set("$rank", "commander");
            scope.get("local").set("$marketName", "Eochu Bres");
            scope.get("faction").set("$id", faction);
            events.clear();
        }

        JSONObject snapshot(String name) throws org.json.JSONException {
            var obj = new JSONObject();
            obj.put("scenario", name);
            obj.put("paragraphs", new JSONArray(paragraphs));
            obj.put("smallTexts", new JSONArray(smallTexts));
            obj.put("highlightCalls", new JSONArray(highlightCalls));
            obj.put("options", new JSONArray(options));
            obj.put("events", new JSONArray(events));
            obj.put("glamorHidden", glamorHidden);
            var memOut = new TreeMap<String, Object>();
            for (var e : scope.entrySet()) {
                var sub = new TreeMap<String, String>();
                for (String k : new TreeSet<>(e.getValue().getKeys())) {
                    sub.put(k, String.valueOf(e.getValue().get(k)));
                }
                if (!sub.isEmpty()) {
                    memOut.put(e.getKey(), sub);
                }
            }
            obj.put("memory", memOut);
            return obj;
        }
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 3, "usage: VerifyRc9Text40Probe <isolated-data-root> <rules-csv> <out-json>");
        // Negative controls on oO0o highlight renderer before engine tests.
        check(highlightSpans("约47舰", new String[]{"47"}).isEmpty(), "CJK highlight negative control");
        check(highlightSpans("可用的渊幕基质：47 单位。", new String[]{"47"}).isEmpty(), "#531/#535 no-brace highlight negative control");
        check(highlightSpans("视为 真正的恶魔行径}。", new String[]{"literally demonic"}).isEmpty(), "#551 broken highlight negative control");

        VerifyAddTextSmall.bootParser();
        Global.setSettings(proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "isDevMode", "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getColor" -> Color.WHITE;
            case "getCodeFor" -> 1;
            default -> throw new AssertionError(m);
        }));
        org.apache.log4j.Logger.getLogger(Rules.class).setLevel(org.apache.log4j.Level.ERROR);
        org.apache.log4j.Logger.getLogger(FireBest.class).setLevel(org.apache.log4j.Level.ERROR);
        org.apache.log4j.Logger.getLogger(FireAll.class).setLevel(org.apache.log4j.Level.ERROR);

        Path isoRoot = Path.of(args[0]);
        Path targetCsv = isoRoot.resolve("data/campaign/rules.csv");
        Files.createDirectories(targetCsv.getParent());
        Files.copy(Path.of(args[1]), targetCsv, java.nio.file.StandardCopyOption.REPLACE_EXISTING);

        var paths = Class.forName("com.fs.util.C");
        paths.getMethod("o00000", String.class, boolean.class, Object.class)
                .invoke(paths.getMethod("Object").invoke(null), isoRoot.toString(), false, null);
        Rules.class.getMethod("o00000", String.class, Class.forName("com.fs.starfarer.loading.ResourceLoaderState"))
                .invoke(null, "data/campaign/rules.csv", null);

        var shell = (CampaignEngine) new SunUnsafeReflectionProvider().newInstance(CampaignEngine.class);
        var h = new Harness(shell.getRules());
        var results = new JSONArray();

        // 1. #493 abyssalLightAskOpsOutB (default honorific male/female + custom Envoy)
        for (boolean male : List.of(true, false)) {
            for (String hon : Arrays.asList(null, "Envoy")) {
                h.reset("tritachyon", male, true, hon, false, false);
                h.scope.get("local").set("$option", "abyssalLight_askOpsOutB");
                check(FireBest.fire("probe", h.dialog, h.scope, "DialogOptionSelected"), "#493 failed");
                results.put(h.snapshot("493_abyssalLightAskOpsOutB_male=" + male + "_hon=" + hon));
            }
        }

        // 2. #806 marketPostOpenNoTradeHostile & #807 marketPostOpenNoTradeHostileTOn
        for (boolean transponderOn : List.of(false, true)) {
            for (var entry : List.of(
                    Map.entry(3f, "几天"), Map.entry(7f, "至少一周"), Map.entry(150f, "许多个月"))) {
                h.reset("hegemony", true, true, null, false, false);
                h.scope.get("local").set("$hasMarket", true);
                h.scope.get("player").set("$transponderOn", transponderOn);
                h.scope.get("market").set("$playerHostileTimeout", true, entry.getKey());
                h.scope.get("market").set("$id", "jangala");
                check(FireBest.fire("probe", h.dialog, h.scope, "MarketPostOpen"), "#806/#807 failed");
                results.put(h.snapshot((transponderOn ? "807_" : "806_") + "timeout=" + entry.getValue()));
            }
        }

        // 3. #844 TTmarketWeirdMods1a & #846 TTmarketWeirdMods1c -> TTmarketWeirdMods2 / 2OMKI
        for (String opt : List.of("TTmarket_weirdMods1a", "TTmarket_weirdMods1c")) {
            for (boolean npcMale : List.of(true, false)) {
                for (boolean omki : List.of(false, true)) {
                    h.reset("tritachyon", true, npcMale, null, omki, false);
                    h.scope.get("local").set("$option", opt);
                    check(FireBest.fire("probe", h.dialog, h.scope, "DialogOptionSelected"), opt + " failed");
                    results.put(h.snapshot(opt + "_npcMale=" + npcMale + "_omki=" + omki));
                }
            }
        }

        // 4. #1000 TTpatrolWeirdMods3a -> 4 -> Hub -> #1008 5a -> #1009 5b -> #1011 6
        for (boolean npcMale : List.of(true, false)) {
            h.reset("tritachyon", true, npcMale, null, false, false);
            h.scope.get("local").set("$option", "TTpatrol_weirdMods3a");
            check(FireBest.fire("probe", h.dialog, h.scope, "DialogOptionSelected"), "#1000 failed");
            results.put(h.snapshot("1000_TTpatrolWeirdMods3a_npcMale=" + npcMale));

            h.reset("tritachyon", true, npcMale, null, false, false);
            h.scope.get("local").set("$option", "TTpatrol_weirdMods5a");
            check(FireBest.fire("probe", h.dialog, h.scope, "DialogOptionSelected"), "#1008 failed");
            h.scope.get("local").set("$option", "TTpatrol_weirdMods5b");
            check(FireBest.fire("probe", h.dialog, h.scope, "DialogOptionSelected"), "#1009/#1011 failed");
            results.put(h.snapshot("1008_1009_1011_TTpatrolChain_npcMale=" + npcMale));
        }

        Files.writeString(Path.of(args[2]), results.toString(2) + "\n", StandardCharsets.UTF_8);
        System.out.println("PASS VerifyRc9Text40Probe scenarios=" + results.length());
    }
}
