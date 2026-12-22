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
import com.fs.starfarer.api.campaign.RepLevel;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.VisualPanelAPI;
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
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Isolated RC9 native probe for the third 40-item rules.csv $text slice:
 * - 12 safe candidates (8 exact + 4 person_case_repaired) in main mode (23 scenarios)
 * - Focused negative controls (#3781, #3168, #3163/#3164, #2570/#2696/#2703/#3197/#3213, #3669, #2889, mixed-case tokens)
 * - Isolated followup_preview mode for the 7 clean CN-omission candidates (14 scenarios)
 */
public final class VerifyRc9Third40Probe {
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
        boolean perseanHostile = false;
        float playerCredits = 5000f;
        String factionId = "luddic_path";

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
            reset("luddic_path", true, true, 5000f, false);

            var faction = proxy(FactionAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> factionId;
                case "getDisplayName" -> "Luddic Path";
                case "getDisplayNameLong" -> "the Luddic Path";
                case "getDisplayNameWithArticle" -> "the Luddic Path";
                case "getDisplayNameLongWithArticle" -> "the Luddic Path";
                case "getDisplayNameIsOrAre" -> "is";
                case "getEntityNamePrefix" -> "Luddic Path";
                case "getPersonNamePrefixAOrAn" -> "a";
                case "getRelationship" -> perseanHostile ? -0.6f : 0f;
                case "isAtBest" -> {
                    if (a.length == 2 && a[1] instanceof RepLevel lvl) {
                        yield perseanHostile && lvl == RepLevel.HOSTILE;
                    }
                    yield false;
                }
                case "isAtWorst" -> false;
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
                case "getPost" -> "commander";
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
                case "getId" -> "mazalot";
                case "getName" -> "Mazalot";
                case "getMarket" -> marketRef;
                case "getMemoryWithoutUpdate" -> scope.get("entity");
                case "getFaction" -> faction;
                case "getContainingLocation" -> emptyLocation;
                case "hasTag" -> false;
                default -> throw new AssertionError(m);
            });

            var market = proxy(MarketAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getName" -> "Mazalot";
                case "getId" -> "mazalot";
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
                case "getName" -> "Mazalot";
                case "getMarket" -> market;
                case "getFaction" -> faction;
                case "getActivePerson" -> npc;
                case "setActivePerson" -> {
                    events.add("setActivePerson:" + (a[0] == null ? "null" : "person"));
                    yield null;
                }
                case "getCustomInteractionDialogImageVisual" -> null;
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
                    for (String ns : List.of("local", "entity", "market")) {
                        if (memMap.get(ns) != null) {
                            for (String mk : memMap.get(ns).getKeys()) {
                                if (mk.startsWith("$")) {
                                    out = out.replace(mk, String.valueOf(memMap.get(ns).get(mk)));
                                }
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
                    String[] words = (a.length == 1) ? (String[]) a[0] : (String[]) a[1];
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
                case "setTooltip", "setShortcut", "setEnabled", "addOptionTooltipAppender", "removeOption" -> {
                    events.add(m.getName() + ":" + a[0] + (m.getName().equals("setEnabled") ? "=" + a[1] : ""));
                    yield null;
                }
                case "hasOption" -> true;
                default -> throw new AssertionError(m);
            });

            var visualPanel = proxy(VisualPanelAPI.class, (p, m, a) -> {
                events.add("visual:" + m.getName());
                return null;
            });

            dialog = proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getInteractionTarget" -> targetEntity;
                case "getTextPanel" -> textPanel;
                case "getOptionPanel" -> optionPanel;
                case "getVisualPanel" -> visualPanel;
                case "getPlugin" -> null;
                default -> throw new AssertionError(m);
            });
        }

        void reset(String faction, boolean pMale, boolean nMale, float credits, boolean pHostile) {
            this.factionId = faction;
            this.playerMale = pMale;
            this.npcMale = nMale;
            this.playerCredits = credits;
            this.perseanHostile = pHostile;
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
            scope.get("local").set("$post", "commander");
            scope.get("local").set("$rank", "commander");
            scope.get("local").set("$marketName", "Mazalot");
            scope.get("faction").set("$id", faction);
            scope.get("global").set("$lke_ref", (CallEvent.CallableEvent) (ruleId, dlg, params, mem) -> {
                List<String> args = new ArrayList<>();
                for (var t : params) args.add(t.getString(mem));
                events.add("callable:lke_ref:" + args);
                return true;
            });
            scope.get("entity").set("$lke_ref", (CallEvent.CallableEvent) (ruleId, dlg, params, mem) -> {
                List<String> args = new ArrayList<>();
                for (var t : params) args.add(t.getString(mem));
                events.add("callable:entity_lke_ref:" + args);
                return true;
            });
            scope.get("global").set("$bffi_ref", (CallEvent.CallableEvent) (ruleId, dlg, params, mem) -> {
                List<String> args = new ArrayList<>();
                for (var t : params) args.add(t.getString(mem));
                events.add("callable:bffi_ref:" + args);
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
                    if (k.equals("$lke_ref") || k.equals("$bffi_ref")) continue;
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

    private static void verifyNegativeControls(RulesAPI engine, Harness h) throws Exception {
        // 1. #3781 BFFItalkToEngineer12: "10,000" in EN vs "10000" in legacy ZH
        String en3781 = "\"That's all I got, captain,\" she says, reversing the specimen insertion procedure and returning your containment vessel. \"Good mystery. Hope it doesn't get you shot.\"\n\nShe hands the vessel to Bornanew, then claps her hands together. \"That'll be 10,000 credits.\"";
        String zh3781 = "\"我这边能查到的就这些了，舰长。\" 她说着，将样本取出装置恢复至初始状态，随即将你的密封容器递了回来。\"这案子可真是够离奇的。但愿你别因此惹祸上身，落得个被灭口的下场。\"\n\n她把容器交给 Bornanew，随后拍了拍手。\"承惠 10000 星币。\"";
        check(highlightSpans(en3781, new String[]{"10,000"}).equals(List.of("10,000")), "#3781 EN positive");
        check(highlightSpans(zh3781, new String[]{"10,000"}).isEmpty(), "#3781 ZH missing comma negative");

        // 2. #3168 BFINaskConflicts: "Persean League", "Church" in EN vs CN
        String en3168 = "\"A reasonable concern.\" Bornanew rubs his chin. \"First and without doubt, a notable member of a Persean League gens is involved.\" \n\n\"The rest are deduction and speculation.\" He starts counting off fingers, \"The Cathedral of Holy Exodus has much to lose if corruption is revealed in their house; I suspect an insider or an infiltrator.\"\n\nNext finger, \"Within the greater Church, there is a loosely organized sect who, ah, back the theological legitimacy of relics. They would doubtless have forceful opinions on the subject of a duplicate relic, and that in secular hands.\"";
        String zh3168 = "\"是个合理的担忧。\" Bornanew 摸着下巴。\"首先，毫无疑问，有一位 英仙座联盟 旗下氏族中的名人牵涉其中。\"\n\n\"其余的都是推断和猜测。\" 他掰着手指头数道，\"如果 Exodus 神圣大教堂内部被揭露存在腐败行为，那他们将损失惨重；而我怀疑是泄密者或间谍。\"\n\n他伸出下一根手指，\"在更广义的 教会 内部，有一个组织松散的教派，他们，嗯，坚定支持圣物的神学合法性质。面对一件圣物复制品，更别提还是落入世俗之手的复制品，他们无疑会有强烈意见。\"";
        check(highlightSpans(en3168, new String[]{"Persean League", "Church"}).equals(List.of("Persean League", "Church")), "#3168 EN positive");
        check(highlightSpans(zh3168, new String[]{"Persean League", "Church"}).isEmpty(), "#3168 ZH translated target negative");

        // 3. #3163/#3164 brace-stripped comma boundary loses first 50,000
        String zh3163NoBrace = "\"抱歉，\" 他说着，翻开了一本破旧的笔记本。\"我不太习惯做这种，这种记账的事。\"\n\n\"对的，先付 50,000，问题解决后再付 50,000 星币。不管通过何种方式，我们希望这件虚假圣物能被排除出人们的视线之外。\"\n\n他用探询的目光看着你。\"也就是说，不能引发势力间的冲突。\"";
        check(highlightSpans(zh3163NoBrace, new String[]{"50,000", "50,000"}).equals(List.of("50,000")), "#3163/#3164 brace-stripped loses first 50,000");

        // 4. #2570/#2696/#2703/#3197/#3213 brace-stripped CJK boundary negative
        check(highlightSpans("谁是老大呢？Nile Virens。", new String[]{"Nile Virens"}).isEmpty(), "#2570 brace-stripped CJK boundary negative");
        check(highlightSpans("你准确无误地找到了你要的东西 —— Nile Virens，本地左径分子中的铁腕人物。", new String[]{"Nile Virens"}).isEmpty(), "#2696 brace-stripped CJK boundary negative");
        check(highlightSpans("确实，正如你的通讯军官所说，Nile Virens 在 Mazalot 上扮演的一个重要角色", new String[]{"Nile Virens"}).isEmpty(), "#2703 brace-stripped CJK boundary negative");
        check(highlightSpans("现在拥有这件复制圣物的收藏家名叫Menes Yaribay，是 Kazeron 上", new String[]{"Menes Yaribay"}).isEmpty(), "#3197 brace-stripped CJK boundary negative");
        String zh3213NoBrace = "\"不久前，Menes Yaribay 被指派到 Kumari Kandam 星系的 Olinadu 担任统领，实际上就是行政总管。这不算是个显赫的职位。Olinadu 是一个小型矿业殖民地，而且那个星系里 卢德左径 活动猖獗。是个危险、腐败的地方。\"";
        check(highlightSpans(zh3213NoBrace, new String[]{"Olinadu"}).equals(List.of("Olinadu")), "#3213 brace-stripped loses second Olinadu");

        // 5. #3669 BFFImpBuyerCallRaid: rule exists in rules.csv, but bffi_mpBuyerCallRaid has no active publisher in BFFImpBuyerHub
        h.reset("persean", true, true, 5000f, false);
        h.scope.get("local").set("$option", "bffi_mpBuyerCallRaid");
        boolean found3669 = false;
        for (RuleAPI r : engine.getAllMatching(null, "DialogOptionSelected", h.dialog, h.scope)) {
            if ("BFFImpBuyerCallRaid".equals(r.getId())) found3669 = true;
        }
        check(found3669, "#3669 rule exists in rules.csv");
        boolean foundPublisher = false;
        for (RuleAPI r : engine.getAllMatching(null, "BFFImpBuyerHub", h.dialog, h.scope)) {
            for (var opt : r.getOptions()) {
                if (opt.id != null && opt.id.contains("bffi_mpBuyerCallRaid")) foundPublisher = true;
            }
        }
        check(!foundPublisher, "#3669 bffi_mpBuyerCallRaid must have no active publisher in BFFImpBuyerHub");

        // 6. #2889 LKEvirensRaidWalked & #4073/#4074/#4076/#4081/#4083 case-sensitive token supply
        h.reset("luddic_path", true, true, 5000f, false);
        var repMale = h.tokenGen.getTokenReplacements("LKEvirensRaidWalked", h.targetEntity, h.scope);
        check("Alex Mercer".equals(repMale.get("$playerName")) && "Alex Mercer".equals(repMale.get("$PlayerName")), "#2889 both $playerName and $PlayerName supplied");
        check("He".equals(repMale.get("$HeOrShe")) && "he".equals(repMale.get("$heOrShe")), "male $HeOrShe/$heOrShe case distinction");
        check("His".equals(repMale.get("$HisOrHer")) && "his".equals(repMale.get("$hisOrHer")), "male $HisOrHer/$hisOrHer case distinction");
        h.reset("luddic_path", true, false, 5000f, false);
        var repFemale = h.tokenGen.getTokenReplacements("BFFIstationBuyer1", h.targetEntity, h.scope);
        check("She".equals(repFemale.get("$HeOrShe")) && "she".equals(repFemale.get("$heOrShe")), "female $HeOrShe/$heOrShe case distinction");
        check("Her".equals(repFemale.get("$HisOrHer")) && "her".equals(repFemale.get("$hisOrHer")), "female $HisOrHer/$hisOrHer case distinction");
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 4, "usage: VerifyRc9Third40Probe <mode:main|followup> <isolated-data-root> <rules-csv> <out-json>");
        String mode = args[0];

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
        verifyNegativeControls(engine, h);

        var results = new JSONArray();

        if ("main".equals(mode)) {
            // 1. #2514 LKEpatherFleetServeFaithB1 (male/female NPC, wontAttack=false/true)
            for (boolean npcMale : List.of(true, false)) {
                for (boolean wontAttack : List.of(false, true)) {
                    h.reset("luddic_path", true, npcMale, 5000f, false);
                    h.scope.get("local").set("$option", "lke_patherFleetServeFaithB1");
                    if (wontAttack) h.scope.get("local").set("$wontAttack", true);
                    check(FireBest.fire("probe", h.dialog, h.scope, "DialogOptionSelected"), "#2514 failed");
                    results.put(h.snapshot("2514_faithB1_npcMale=" + npcMale + "_wont=" + wontAttack));
                }
            }

            // 2. #2522 LKEpatherFleetSPOpt3 (male/female NPC)
            for (boolean npcMale : List.of(true, false)) {
                h.reset("luddic_path", true, npcMale, 5000f, false);
                h.scope.get("local").set("$option", "lke_patherFleetSP3");
                check(FireBest.fire("probe", h.dialog, h.scope, "DialogOptionSelected"), "#2522 failed");
                results.put(h.snapshot("2522_sp3_npcMale=" + npcMale));
            }

            // 3. #3001 LKEjethroAngelsTalkTellGates (gaATG_missionCompleted=false/true)
            for (boolean atgDone : List.of(false, true)) {
                h.reset("luddic_church", true, true, 5000f, false);
                h.scope.get("local").set("$option", "lke_jethroAngelsTalkTellGates");
                if (atgDone) h.scope.get("global").set("$gaATG_missionCompleted", true);
                check(FireBest.fire("probe", h.dialog, h.scope, "DialogOptionSelected"), "#3001 failed");
                results.put(h.snapshot("3001_gates_atg=" + atgDone));
            }

            // 4. #3011 LKEjethroA (didMarines=false/true)
            for (boolean didMarines : List.of(false, true)) {
                h.reset("luddic_church", true, true, 5000f, false);
                h.scope.get("local").set("$option", "lke_jethroA");
                if (didMarines) h.scope.get("market").set("$lke_didMarines", true);
                check(FireBest.fire("probe", h.dialog, h.scope, "DialogOptionSelected"), "#3011 failed");
                results.put(h.snapshot("3011_jethroA_marines=" + didMarines));
            }

            // 5. #3150 BFINstart5 (SetTextHighlights 50,000 50,000 + FireAll BFINconvOpts)
            h.reset("luddic_church", true, true, 5000f, false);
            h.scope.get("local").set("$option", "BFIN_start5");
            check(FireBest.fire("probe", h.dialog, h.scope, "DialogOptionSelected"), "#3150 failed");
            results.put(h.snapshot("3150_bfinStart5"));

            // 6. #3249 BFFIonBoardPlanOptsBuy (perseanHostile=false/true)
            for (boolean hostile : List.of(false, true)) {
                h.reset("luddic_church", true, true, 5000f, hostile);
                h.scope.get("local").set("$option", "bffi_onBoardPlanBuy");
                check(FireBest.fire("probe", h.dialog, h.scope, "DialogOptionSelected"), "#3249 failed");
                results.put(h.snapshot("3249_onBoardBuy_plHostile=" + hostile));
            }

            // 7. #3255 BFFIonBoardEndHostilePL2
            h.reset("luddic_church", true, true, 5000f, true);
            h.scope.get("local").set("$option", "BFFI_onBoardEndPLhostile2");
            check(FireBest.fire("probe", h.dialog, h.scope, "DialogOptionSelected"), "#3255 failed");
            results.put(h.snapshot("3255_onBoardHostilePL2"));

            // 8. #3431 BFFIattendParty3a
            h.reset("persean", true, true, 5000f, false);
            h.scope.get("local").set("$option", "BFFI_attendParty3a");
            check(FireBest.fire("probe", h.dialog, h.scope, "DialogOptionSelected"), "#3431 failed");
            results.put(h.snapshot("3431_attendParty3a"));

            // 9-12. #4054, #4055, #4056, #4070 person_case_repaired_for_isolated (male/female NPC)
            for (boolean npcMale : List.of(true, false)) {
                h.reset("luddic_path", true, npcMale, 5000f, false);
                h.scope.get("local").set("$option", "bffi_stationBuyer");
                check(FireBest.fire("probe", h.dialog, h.scope, "DialogOptionSelected"), "#4054 failed");
                results.put(h.snapshot("4054_stationBuyer1_npcMale=" + npcMale));

                h.reset("luddic_path", true, npcMale, 5000f, false);
                h.scope.get("local").set("$option", "bffi_stationConfront");
                check(FireBest.fire("probe", h.dialog, h.scope, "DialogOptionSelected"), "#4055 failed");
                results.put(h.snapshot("4055_stationConfront1_npcMale=" + npcMale));

                h.reset("luddic_path", true, npcMale, 5000f, false);
                h.scope.get("local").set("$option", "bffi_stationConcerns");
                check(FireBest.fire("probe", h.dialog, h.scope, "DialogOptionSelected"), "#4056 failed");
                results.put(h.snapshot("4056_stationConcerns1_npcMale=" + npcMale));

                h.reset("luddic_path", true, npcMale, 5000f, false);
                h.scope.get("local").set("$option", "bffi_stationTalk1sin");
                h.scope.get("local").set("$madeCase", 0);
                check(FireBest.fire("probe", h.dialog, h.scope, "DialogOptionSelected"), "#4070 failed");
                results.put(h.snapshot("4070_stationTalk1sin_npcMale=" + npcMale));
            }
        } else if ("followup".equals(mode)) {
            // Test all 7 clean CN-omission candidates (#2502, #2551, #2581, #2612, #2617, #2619, #3870)
            for (boolean gender : List.of(true, false)) {
                h.reset("luddic_path", gender, gender, 5000f, false);
                h.scope.get("local").set("$option", "lke_patherFleetAskCottonSay");
                check(FireBest.fire("probe", h.dialog, h.scope, "DialogOptionSelected"), "#2502 failed");
                results.put(h.snapshot("2502_askCottonSay_male=" + gender));

                h.reset("persean", gender, gender, 5000f, false);
                h.scope.get("local").set("$option", "lke_mazalotAskPMresp1Opt");
                check(FireBest.fire("probe", h.dialog, h.scope, "DialogOptionSelected"), "#2551 failed");
                results.put(h.snapshot("2551_askPMresp1Opt_male=" + gender));

                h.reset("persean", gender, gender, 5000f, false);
                h.scope.get("local").set("$option", "lke_mazalotAskPathQM2b");
                check(FireBest.fire("probe", h.dialog, h.scope, "DialogOptionSelected"), "#2581 failed");
                results.put(h.snapshot("2581_askQMPath2b_male=" + gender));

                h.reset("persean", gender, gender, 5000f, false);
                h.scope.get("local").set("$option", "lke_mazalotAskPath");
                h.scope.get("local").set("$postId", "administrator");
                check(FireBest.fire("probe", h.dialog, h.scope, "DialogOptionSelected"), "#2612 failed");
                results.put(h.snapshot("2612_adminAskPath1_male=" + gender));

                h.reset("persean", gender, gender, 5000f, false);
                h.scope.get("local").set("$option", "LKE_mazAdminAskBugB");
                check(FireBest.fire("probe", h.dialog, h.scope, "DialogOptionSelected"), "#2617 failed");
                results.put(h.snapshot("2617_adminAskBugB_male=" + gender));

                h.reset("persean", gender, gender, 5000f, false);
                h.scope.get("local").set("$option", "LKE_mazAdminAskBugC");
                check(FireBest.fire("probe", h.dialog, h.scope, "DialogOptionSelected"), "#2619 failed");
                results.put(h.snapshot("2619_adminAskBugC_male=" + gender));

                h.reset("persean", gender, gender, 5000f, false);
                h.scope.get("local").set("$option", "bffi_ulmusTalkBad2b");
                check(FireBest.fire("probe", h.dialog, h.scope, "DialogOptionSelected"), "#3870 failed");
                results.put(h.snapshot("3870_ulmusTalkPcBad2b_male=" + gender));
            }
        } else {
            throw new IllegalArgumentException("Unknown mode: " + mode);
        }

        Files.writeString(Path.of(args[3]), results.toString(2) + "\n", StandardCharsets.UTF_8);
        System.out.println("PASS VerifyRc9Third40Probe mode=" + mode + " scenarios=" + results.length());
    }
}
