import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.CampaignClockAPI;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.CargoAPI;
import com.fs.starfarer.api.campaign.CharacterDataAPI;
import com.fs.starfarer.api.campaign.FactionAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.PlanetAPI;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.comm.IntelManagerAPI;
import com.fs.starfarer.api.campaign.econ.MarketAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.characters.FullName;
import com.fs.starfarer.api.characters.ImportantPeopleAPI;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.impl.campaign.CoreRuleTokenReplacementGeneratorImpl;
import com.fs.starfarer.api.impl.campaign.rulecmd.CallEvent;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireAll;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.api.ui.LabelAPI;
import com.fs.starfarer.api.util.MutableValue;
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
 * Isolated RC9 native probe for the second 40-item rules.csv $text slice:
 * - 4 safe candidates (#1211, #1212, #1677, #2132)
 * - oO0o highlight negative controls (#1580, #1582, #1416, #2353)
 * - optional followup_preview mode for the 7 CN-omission items (#1959, #1969, #2249, #2271, #2308, #2310, #2316)
 */
public final class VerifyRc9Second40Probe {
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
        final MutableValue creditsVal = new MutableValue();
        SectorEntityToken targetEntity;
        MarketAPI marketRef;
        boolean playerMale = true;
        boolean npcMale = true;
        float playerCredits = 5000f;
        String factionId = "hegemony";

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
            reset("hegemony", true, true, 5000f);

            var faction = proxy(FactionAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> factionId;
                case "getDisplayName" -> "Hegemony";
                case "getDisplayNameLong" -> "the Hegemony";
                case "getDisplayNameWithArticle" -> "the Hegemony";
                case "getDisplayNameLongWithArticle" -> "the Hegemony";
                case "getDisplayNameIsOrAre" -> "is";
                case "getEntityNamePrefix" -> "Hegemony";
                case "getPersonNamePrefixAOrAn" -> "a";
                case "getRelationship" -> 0f;
                case "isAtBest" -> false;
                case "isAtWorst" -> true;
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

            var charData = proxy(CharacterDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getName" -> "Alex Mercer";
                case "getPerson" -> makePerson("player", "Alex", "Mercer", playerMale, "commander", "captain", faction, null);
                case "getHonorific" -> null;
                default -> throw new AssertionError(m);
            });

            var emptyLocation = proxy(com.fs.starfarer.api.campaign.LocationAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getFleets", "getAllEntities", "getEntitiesWithTag" -> List.of();
                default -> throw new AssertionError(m);
            });

            var fleetData = proxy(com.fs.starfarer.api.campaign.FleetDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getOfficersCopy", "getMembersListCopy" -> List.of();
                default -> throw new AssertionError(m);
            });

            var cargo = proxy(CargoAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getCredits" -> creditsVal;
                default -> throw new AssertionError(m);
            });

            var planet = proxy(PlanetAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "jangala";
                case "getName" -> "Jangala";
                case "getMarket" -> marketRef;
                case "getMemoryWithoutUpdate" -> scope.get("entity");
                case "getFaction" -> faction;
                case "getContainingLocation" -> emptyLocation;
                case "hasTag" -> false;
                default -> throw new AssertionError(m);
            });

            var market = proxy(MarketAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getName" -> "Jangala";
                case "getId" -> "jangala";
                case "getFaction" -> faction;
                case "getSize" -> 5;
                case "isHidden", "isPlayerOwned", "isPlanetConditionMarketOnly" -> false;
                case "getPeopleCopy" -> List.of();
                case "getCommDirectory" -> null;
                case "getMemoryWithoutUpdate" -> scope.get("market");
                case "getPrimaryEntity" -> targetEntity;
                case "getPlanetEntity" -> planet;
                default -> throw new AssertionError(m);
            });
            marketRef = market;

            targetEntity = proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "entity_fixture";
                case "getName" -> "Jangala";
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
                case "getCargo" -> cargo;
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
                    if (memMap.get("entity") != null) {
                        for (String mk : memMap.get("entity").getKeys()) {
                            if (mk.startsWith("$")) {
                                out = out.replace(mk, String.valueOf(memMap.get("entity").get(mk)));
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

            var intelMgr = proxy(IntelManagerAPI.class, (ip, im, ia) -> switch (im.getName()) {
                case "getIntel" -> List.of();
                case "addIntel" -> {
                    events.add("addIntel:" + ia[0].getClass().getSimpleName() + ":" + ia[1]);
                    yield null;
                }
                default -> throw new AssertionError(im);
            });

            var clock = proxy(CampaignClockAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getMonth" -> 5;
                default -> throw new AssertionError(m);
            });

            var importantPeople = proxy(ImportantPeopleAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getData", "getPerson" -> null;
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
                case "getIntelManager" -> intelMgr;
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

            var labelProxy = proxy(LabelAPI.class, (lp, lm, la) -> switch (lm.getName()) {
                case "setHighlightColors" -> {
                    events.add("paraHlColors:" + ((Color[]) la[0]).length);
                    yield null;
                }
                case "setHighlight" -> {
                    events.add("paraHl:" + Arrays.toString((String[]) la[0]));
                    yield null;
                }
                default -> throw new AssertionError(lm);
            });

            var textPanel = proxy(TextPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "addParagraph" -> {
                    paragraphs.add((String) a[0]);
                    events.add("addParagraph");
                    yield null;
                }
                case "addPara" -> {
                    String s = (String) a[0];
                    if (a.length == 1) {
                        paragraphs.add(s);
                        events.add("addPara1");
                        yield null;
                    } else if (a.length == 2 && a[1] instanceof Color) {
                        smallTexts.add(s);
                        events.add("addSmall:" + s);
                        yield null;
                    } else if (a.length == 3 && a[1] instanceof Color && a[2] instanceof String[]) {
                        String fmt = s;
                        for (String arg : (String[]) a[2]) {
                            fmt = fmt.replaceFirst("%s", java.util.regex.Matcher.quoteReplacement(arg));
                        }
                        paragraphs.add(fmt);
                        events.add("addParaFmt");
                        yield labelProxy;
                    }
                    throw new AssertionError(m);
                }
                case "setFontSmallInsignia", "setFontInsignia" -> null;
                case "setHighlightColorsInLastPara" -> {
                    events.add("hlColors:" + ((Color[]) a[0]).length);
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
                case "setTooltip", "setShortcut", "setEnabled", "addOptionTooltipAppender" -> {
                    events.add(m.getName() + ":" + a[0] + (m.getName().equals("setEnabled") ? "=" + a[1] : ""));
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
                default -> throw new AssertionError(m);
            });
        }

        void reset(String faction, boolean pMale, boolean nMale, float credits) {
            this.factionId = faction;
            this.playerMale = pMale;
            this.npcMale = nMale;
            this.playerCredits = credits;
            this.creditsVal.set(credits);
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
            scope.get("local").set("$marketName", "Jangala");
            scope.get("faction").set("$id", faction);
            scope.get("global").set("$lke_ref", (CallEvent.CallableEvent) (ruleId, dlg, params, mem) -> {
                List<String> args = new ArrayList<>();
                for (var t : params) args.add(t.getString(mem));
                events.add("callable:lke_ref:" + args);
                return true;
            });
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
            var memOut = new TreeMap<String, Object>();
            for (var e : scope.entrySet()) {
                var sub = new TreeMap<String, String>();
                for (String k : new TreeSet<>(e.getValue().getKeys())) {
                    if (k.equals("$lke_ref")) continue;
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

    private static void verifyNegativeControls() throws Exception {
        // #1580 / #1582 SetTextHighlights 10 fails without space after CJK comma/period
        String en1580 = "You inquire with the subcurate about the possibility of contributing to the maintenance of this holy site. With a warm smile, the subcurate explains that an offering of 10 units of supplies would do much to assist the Church in its observance of sacred duties.";
        String zh1580 = "你询问助理祭司是否可以为这片圣迹的维护提供捐助。助理祭司带着热情的微笑解释说，10 单位的补给便可大大助于教会履行其神圣的职责。";
        String zh1580Space = "你询问助理祭司是否可以为这片圣迹的维护提供捐助。助理祭司带着热情的微笑解释说， 10 单位的补给便可大大助于教会履行其神圣的职责。";
        check(highlightSpans(en1580, new String[]{"10"}).equals(List.of("10")), "#1580 EN positive");
        check(highlightSpans(zh1580, new String[]{"10"}).isEmpty(), "#1580 ZH missing boundary negative");
        check(highlightSpans(zh1580Space, new String[]{"10"}).equals(List.of("10")), "#1580 ZH space-fixed positive");

        String en1582 = "You inquire with the subcurate about the possibility of contributing to the maintenance of this holy site. An offering of 10 units of supplies would do much to assist the Church in its observance of sacred duties. Unfortunately you do not have enough supplies on hand.\n\nThe subcurate gives a sad smile. \"I see that your intent is good. Perhaps you would like to partake of the charity meal we offer each shift?\"";
        String zh1582 = "你询问助理祭司是否可以为这片圣迹的维护提供捐助。10 单位的补给便可大大助于教会履行其神圣的职责。不幸的是，你手头没有足够的补给。\n\n助理祭司向你回以一个黯然的微笑，\"你的好意我心领了。也许你可能会需要一份我们每天提供的布施餐？\"";
        String zh1582Space = "你询问助理祭司是否可以为这片圣迹的维护提供捐助。 10 单位的补给便可大大助于教会履行其神圣的职责。不幸的是，你手头没有足够的补给。\n\n助理祭司向你回以一个黯然的微笑，\"你的好意我心领了。也许你可能会需要一份我们每天提供的布施餐？\"";
        check(highlightSpans(en1582, new String[]{"10"}).equals(List.of("10")), "#1582 EN positive");
        check(highlightSpans(zh1582, new String[]{"10"}).isEmpty(), "#1582 ZH missing boundary negative");
        check(highlightSpans(zh1582Space, new String[]{"10"}).equals(List.of("10")), "#1582 ZH space-fixed positive");

        // #1416 CJK comma boundary negative when $ise_bribeAmountDGS matches $igr_bribeAmountDGS
        String en1416 = "\"Your interest in the matter is duly noted, but it doesn't sound like you're really ready to help me resolve this misunderstanding. Something more like, oh, 10,000 credits? That could facilitate a proper investigation.\" \n\n\"Now I have some fascinating reports about you to review, so come back when you're serious.\"";
        String zh1416 = "\"我非常理解你对事态的关切，但听上去你似乎还没做好协助我解决这个误会的准备。这还需要大概，嗯，10,000 星币左右？才能促成一次合理的调查。\"\n\n\"然后现在我还有一堆关于你的精彩报告要读，所以下次你认真决定要做这件事的时候再来找我。\"";
        check(highlightSpans(en1416, new String[]{"10,000"}).equals(List.of("10,000")), "#1416 EN positive");
        check(highlightSpans(zh1416, new String[]{"10,000"}).isEmpty(), "#1416 ZH missing boundary negative");

        // #2353 SetTextHighlights "2,000 credits" negative control
        String en2353 = "The Mammonite laughs, and calls out to you, almost pleading. \"Wait, wait! 2,000 credits. Final offer. It is charity, almost! Very Luddic!\"";
        String zh2353 = "玛门之仆大笑起来，几乎是恳求地冲你喊道：\"等等，等等！{2,000 星币}。最终报价。这简直是慈善了！非常有卢德精神！\"";
        check(highlightSpans(en2353, new String[]{"2,000 credits"}).equals(List.of("2,000 credits")), "#2353 EN positive");
        check(highlightSpans(zh2353, new String[]{"2,000 credits"}).isEmpty(), "#2353 ZH negative");
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 4, "usage: VerifyRc9Second40Probe <mode:main|followup> <isolated-data-root> <rules-csv> <out-json>");
        String mode = args[0];
        verifyNegativeControls();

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

        Path isoRoot = Path.of(args[1]);
        Path targetCsv = isoRoot.resolve("data/campaign/rules.csv");
        Files.createDirectories(targetCsv.getParent());
        Files.copy(Path.of(args[2]), targetCsv, java.nio.file.StandardCopyOption.REPLACE_EXISTING);

        var paths = Class.forName("com.fs.util.C");
        paths.getMethod("o00000", String.class, boolean.class, Object.class)
                .invoke(paths.getMethod("Object").invoke(null), isoRoot.toString(), false, null);
        Rules.class.getMethod("o00000", String.class, Class.forName("com.fs.starfarer.loading.ResourceLoaderState"))
                .invoke(null, "data/campaign/rules.csv", null);

        var shell = (CampaignEngine) new SunUnsafeReflectionProvider().newInstance(CampaignEngine.class);
        var engine = shell.getRules();
        var h = new Harness(engine);
        var results = new JSONArray();

        if ("main".equals(mode)) {
            // 1. #1211 customsInspectionResultToll & #1212 customsInspectionResultTollFine
            for (String resType : List.of("TOLL", "TOLL_AND_FINE")) {
                for (boolean npcMale : List.of(true, false)) {
                    for (boolean afford : List.of(true, false)) {
                        String amt = afford ? "1234" : "500";
                        h.reset("hegemony", true, npcMale, 5000f);
                        h.scope.get("entity").set("$doingCustomsInspection", true);
                        h.scope.get("entity").set("$inspectionResultType", resType);
                        h.scope.get("entity").set("$tollAmount", amt);
                        h.scope.get("entity").set("$playerCanAffordPayment", afford);
                        check(FireBest.fire("probe", h.dialog, h.scope, "InspectionResultResponse"), resType + " failed");
                        results.put(h.snapshot((resType.equals("TOLL") ? "1211_" : "1212_") + "npcMale=" + npcMale + "_afford=" + afford));
                    }
                }
            }

            // 2. #1677 lppEnding4d -> lppEnding4makeTea -> lppEnding5blind -> LPPEnding5blindOptions
            for (boolean wantedWater : List.of(false, true)) {
                h.reset("luddic_church", true, false, 5000f);
                h.scope.get("local").set("$option", "lpp_ending4Speak");
                if (wantedWater) {
                    h.scope.get("local").set("$waterThen", true);
                    h.scope.get("local").set("$playerWantedWater", true);
                }
                check(FireBest.fire("probe", h.dialog, h.scope, "DialogOptionSelected"), "#1677 failed");
                results.put(h.snapshot("1677_lppEnding4d_water=" + wantedWater));
            }

            // 3. #2132 lppHesperusBarEventSel (affordable and unaffordable)
            for (float credits : List.of(5000f, 500f)) {
                h.reset("luddic_church", true, true, credits);
                h.scope.get("local").set("$option", "lpp_hesperusShrine_barEvent");
                check(FireBest.fire("probe", h.dialog, h.scope, "DialogOptionSelected"), "#2132 failed");
                results.put(h.snapshot("2132_lppHesperusBarEventSel_credits=" + (int) credits));
            }
        } else if ("followup".equals(mode)) {
            // Test all 7 CN-omission follow-up candidates (#1959, #1969, #2249, #2271, #2308, #2310, #2316)
            for (boolean npcMale : List.of(true, false)) {
                // #1959 lppJangalaProtestInfo
                h.reset("hegemony", true, npcMale, 5000f);
                h.scope.get("local").set("$option", "lpp_jangalaProtestInfo");
                check(FireBest.fire("probe", h.dialog, h.scope, "DialogOptionSelected"), "#1959 failed");
                results.put(h.snapshot("1959_lppJangalaProtestInfo_npcMale=" + npcMale));

                // #1969 lppJangalaProtestJoin
                h.reset("hegemony", true, npcMale, 5000f);
                h.scope.get("local").set("$option", "lpp_jangalaProtestJoin");
                check(FireBest.fire("probe", h.dialog, h.scope, "DialogOptionSelected"), "#1969 failed");
                results.put(h.snapshot("1969_lppJangalaProtestJoin_npcMale=" + npcMale));

                // #2249 lkeChalcedonGreetJangalaCrush (both OR branches via RuleAPI)
                h.reset("luddic_path", true, npcMale, 5000f);
                h.scope.get("global").set("$jangalaProtestIncident", true);
                check(FireBest.fire("probe", h.dialog, h.scope, "LKEChalcedonVIPStart"), "#2249 failed");
                var snap2249 = h.snapshot("2249_lkeChalcedonGreetJangalaCrush_npcMale=" + npcMale);
                RuleAPI r2249 = null;
                for (RuleAPI r : engine.getAllMatching(null, "LKEChalcedonVIPStart", h.dialog, h.scope)) {
                    if ("lkeChalcedonGreetJangalaCrush".equals(r.getId())) { r2249 = r; break; }
                }
                check(r2249 != null && r2249.getText().size() == 2, "#2249 OR count");
                var or2249 = new JSONArray();
                for (String t : r2249.getText()) {
                    or2249.put(Global.getSector().getRules().performTokenReplacement("lkeChalcedonGreetJangalaCrush", t, h.targetEntity, h.scope));
                }
                snap2249.put("allOrRendered", or2249);
                results.put(snap2249);

                // #2271 lkeChalcedonVIPoptHostileSP3
                h.reset("luddic_path", true, npcMale, 5000f);
                h.scope.get("local").set("$option", "lke_chalcedonVIPoptHostileSP3");
                check(FireBest.fire("probe", h.dialog, h.scope, "DialogOptionSelected"), "#2271 failed");
                results.put(h.snapshot("2271_lkeChalcedonVIPoptHostileSP3_npcMale=" + npcMale));

                // #2308 lkeChalcedonLookingRecruiterC2b
                h.reset("luddic_path", true, npcMale, 5000f);
                h.scope.get("local").set("$option", "lke_chalcedonLookingRecC2b");
                check(FireBest.fire("probe", h.dialog, h.scope, "DialogOptionSelected"), "#2308 failed");
                results.put(h.snapshot("2308_lkeChalcedonLookingRecruiterC2b_npcMale=" + npcMale));

                // #2310 lkeChalcedonVIPstartNeutral (all 5 OR branches via RuleAPI)
                h.reset("luddic_path", true, npcMale, 5000f);
                check(FireBest.fire("probe", h.dialog, h.scope, "LKEChalcedonVIPStart"), "#2310 failed");
                var snap2310 = h.snapshot("2310_lkeChalcedonVIPstartNeutral_npcMale=" + npcMale);
                RuleAPI r2310 = null;
                for (RuleAPI r : engine.getAllMatching(null, "LKEChalcedonVIPStart", h.dialog, h.scope)) {
                    if ("lkeChalcedonVIPstartNeutral".equals(r.getId())) { r2310 = r; break; }
                }
                check(r2310 != null && r2310.getText().size() == 5, "#2310 OR count");
                var or2310 = new JSONArray();
                for (String t : r2310.getText()) {
                    or2310.put(Global.getSector().getRules().performTokenReplacement("lkeChalcedonVIPstartNeutral", t, h.targetEntity, h.scope));
                }
                snap2310.put("allOrRendered", or2310);
                results.put(snap2310);

                // #2316 lkeChalcedonLookingRecD2c (both OR branches via RuleAPI)
                h.reset("luddic_path", true, npcMale, 5000f);
                h.scope.get("local").set("$option", "lke_chalcedonLookingRecD2c");
                check(FireBest.fire("probe", h.dialog, h.scope, "DialogOptionSelected"), "#2316 failed");
                var snap2316 = h.snapshot("2316_lkeChalcedonLookingRecD2c_npcMale=" + npcMale);
                RuleAPI r2316 = null;
                for (RuleAPI r : engine.getAllMatching(null, "DialogOptionSelected", h.dialog, h.scope)) {
                    if ("lkeChalcedonLookingRecD2c".equals(r.getId())) { r2316 = r; break; }
                }
                check(r2316 != null && r2316.getText().size() == 2, "#2316 OR count");
                var or2316 = new JSONArray();
                for (String t : r2316.getText()) {
                    or2316.put(Global.getSector().getRules().performTokenReplacement("lkeChalcedonLookingRecD2c", t, h.targetEntity, h.scope));
                }
                snap2316.put("allOrRendered", or2316);
                results.put(snap2316);
            }
        } else {
            throw new IllegalArgumentException("Unknown mode: " + mode);
        }

        Files.writeString(Path.of(args[3]), results.toString(2) + "\n", StandardCharsets.UTF_8);
        System.out.println("PASS VerifyRc9Second40Probe mode=" + mode + " scenarios=" + results.length());
    }
}
