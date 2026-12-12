import com.fs.starfarer.api.FactoryAPI;
import com.fs.starfarer.api.GameState;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.CargoAPI;
import com.fs.starfarer.api.campaign.CharacterDataAPI;
import com.fs.starfarer.api.campaign.FactionAPI;
import com.fs.starfarer.api.campaign.FleetDataAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.VisualPanelAPI;
import com.fs.starfarer.api.campaign.rules.ExpressionAPI;
import com.fs.starfarer.api.campaign.rules.MemKeys;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.characters.FullName;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.impl.campaign.CoreRuleTokenReplacementGeneratorImpl;
import com.fs.starfarer.api.impl.campaign.missions.hub.BaseHubMission;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireAll;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.api.ui.SectorMapAPI;
import com.fs.starfarer.api.util.Misc.Token;
import com.fs.starfarer.api.util.Misc.TokenType;
import com.fs.starfarer.api.util.MutableValue;
import com.fs.starfarer.api.util.RuleException;
import com.fs.starfarer.campaign.CampaignEngine;
import com.fs.starfarer.campaign.rules.Memory;
import java.awt.Color;
import java.io.ByteArrayOutputStream;
import java.io.PrintStream;
import java.lang.reflect.Field;
import java.lang.reflect.InvocationTargetException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.*;
import org.codehaus.janino.JavaSourceClassLoader;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Isolated RC9 native verification for the 56 approved Call <ref> showMap script entries,
 * held #9339 ddroOfferTextContact1, and excluded mixed entries (#7221/#7233/#8407/#9062).
 */
public final class VerifyShowMapTitlesNative {
    private static final String RULES_REL = "data/campaign/rules.csv";
    private static final Color FACTION_COLOR = new Color(0x336699);

    private static final List<String> TRAILING_OUTSIDE_SPACE_IDS = List.of(
            "psbOfferTextContact",
            "psbOfferTextBar2",
            "ssatOfferTextBarUW",
            "ssatOfferTextContactUW"
    );
    private static final String HELD_ID = "ddroOfferTextContact1";
    private static final List<String> EXCLUDED_IDS = List.of(
            "gaATGreturnLokeZalShows2",
            "gaATGkillLokeKantaCheck",
            "contactOpenMHOptionText",
            "lptPostAccept"
    );

    private static void check(boolean ok, String msg) {
        VerifyAddTextSmall.check(ok, msg);
    }

    private static <T> T proxy(Class<T> iface, java.lang.reflect.InvocationHandler h) {
        return VerifyAddTextSmall.proxy(iface, h);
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
        loader.set(null, new JavaSourceClassLoader(VerifyShowMapTitlesNative.class.getClassLoader()));

        Global.setSettings(proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCurrentState" -> GameState.CAMPAIGN;
            case "isDevMode", "isInGame", "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt", "getCodeFor" -> 1;
            case "getBonusXP" -> 0f;
            case "getColor" -> new Color(((String) a[0]).hashCode());
            case "getHighlightColor" -> Color.YELLOW;
            case "getNegativeHighlightColor" -> Color.RED;
            case "getPositiveHighlightColor" -> Color.GREEN;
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
        org.apache.log4j.Logger.getLogger(FireBest.class).setLevel(org.apache.log4j.Level.ERROR);
        org.apache.log4j.Logger.getLogger(FireAll.class).setLevel(org.apache.log4j.Level.ERROR);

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

    private static final class MapMarkerCapture {
        SectorEntityToken entity;
        String title;
        Color color;
        boolean showIntel;
        String icon;
        String text;
        Set<String> tags;
        int calls;
    }

    private static final class ShowMapProbeMission extends BaseHubMission {
        private final SectorEntityToken targetLoc;
        private final FactionAPI uiFaction;
        boolean allowMapLoc = true;

        ShowMapProbeMission(SectorEntityToken targetLoc, FactionAPI uiFaction) {
            this.targetLoc = targetLoc;
            this.uiFaction = uiFaction;
            this.startingStage = new Object();
        }

        @Override
        protected boolean create(com.fs.starfarer.api.campaign.econ.MarketAPI createdAt, boolean barEvent) {
            return true;
        }

        @Override
        public SectorEntityToken getMapLocation(SectorMapAPI map, Object stage) {
            return allowMapLoc ? targetLoc : null;
        }

        @Override
        public String getIcon() {
            return "graphics/icons/intel/probe_marker.png";
        }

        @Override
        public Set<String> getIntelTags(SectorMapAPI map) {
            return new LinkedHashSet<>(List.of("Accepted", "Bar"));
        }

        @Override
        public FactionAPI getFactionForUIColors() {
            return uiFaction;
        }
    }

    private static final class Scene {
        final MemoryAPI globalMem = new Memory();
        final MemoryAPI playerMem = new Memory();
        final MemoryAPI entityMem = new Memory();
        final MemoryAPI marketMem = new Memory();
        final MemoryAPI factionMem = new Memory();
        final Map<String, MemoryAPI> memoryMap = new LinkedHashMap<>();
        final MapMarkerCapture capture = new MapMarkerCapture();
        final InteractionDialogAPI dialog;
        final ShowMapProbeMission mission;

        Scene() {
            memoryMap.put(MemKeys.GLOBAL, globalMem);
            memoryMap.put(MemKeys.PLAYER, playerMem);
            memoryMap.put(MemKeys.ENTITY, entityMem);
            memoryMap.put(MemKeys.MARKET, marketMem);
            memoryMap.put(MemKeys.FACTION, factionMem);
            memoryMap.put(MemKeys.PERSON_FACTION, factionMem);
            memoryMap.put(MemKeys.LOCAL, entityMem);

            CampaignEngine engineShell = (CampaignEngine) new com.thoughtworks.xstream.converters.reflection.SunUnsafeReflectionProvider()
                    .newInstance(CampaignEngine.class);
            RulesAPI engineRules = engineShell.getRules();
            engineRules.addTokenReplacementGenerator(new CoreRuleTokenReplacementGeneratorImpl());

            FactoryAPI factory = proxy(FactoryAPI.class, (p, m, a) -> switch (m.getName()) {
                case "createMemory" -> new Memory();
                case "createCargo" -> null;
                default -> throw new AssertionError("FactoryAPI." + m.getName());
            });
            Global.setFactory(factory);

            FactionAPI indFaction = proxy(FactionAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "independent";
                case "getDisplayName", "getDisplayNameLong" -> "Independents";
                case "getDisplayNameWithArticle", "getDisplayNameLongWithArticle" -> "the Independents";
                case "getDisplayNameIsOrAre" -> "are";
                case "getEntityNamePrefix" -> "independent";
                case "getPersonNamePrefixAOrAn" -> "an";
                case "getBaseUIColor", "getColor" -> FACTION_COLOR;
                case "isNeutralFaction" -> false;
                case "getRelationship" -> 0f;
                case "getMemory" -> factionMem;
                default -> throw new AssertionError("FactionAPI." + m.getName());
            });

            FullName playerFullName = new FullName("Alex", "Mercer", FullName.Gender.MALE);
            PersonAPI playerPerson = proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
                case "isMale" -> true;
                case "getName" -> playerFullName;
                case "getFaction", "getRank", "getPost" -> null;
                default -> throw new AssertionError("PersonAPI." + m.getName());
            });
            CharacterDataAPI charData = proxy(CharacterDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getName" -> "Alex Mercer";
                case "getPerson" -> playerPerson;
                case "getHonorific" -> null;
                case "getMemoryWithoutUpdate" -> playerMem;
                default -> throw new AssertionError("CharacterDataAPI." + m.getName());
            });
            FleetDataAPI fleetData = proxy(FleetDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getMembersListCopy" -> List.of();
                default -> throw new AssertionError("FleetDataAPI." + m.getName());
            });
            MutableValue credits = new MutableValue(10000f);
            CargoAPI cargo = proxy(CargoAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getCredits" -> credits;
                default -> throw new AssertionError("CargoAPI." + m.getName());
            });
            CampaignFleetAPI playerFleet = proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getFleetData" -> fleetData;
                case "getCargo" -> cargo;
                case "getCommander" -> playerPerson;
                case "getName" -> "Player Fleet";
                default -> throw new AssertionError("CampaignFleetAPI." + m.getName());
            });

            SectorEntityToken mapLoc = proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "probe_target_loc";
                case "getName" -> "Probe Target";
                case "getFaction" -> indFaction;
                case "getActivePerson", "getMarket", "getStarSystem", "getCustomEntityType", "getCustomEntitySpec" -> null;
                case "getMemory", "getMemoryWithoutUpdate" -> entityMem;
                default -> throw new AssertionError("SectorEntityToken." + m.getName());
            });

            this.mission = new ShowMapProbeMission(mapLoc, indFaction);

            SectorAPI sector = proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getRules" -> engineRules;
                case "getPlayerFaction" -> indFaction;
                case "getPlayerFleet" -> playerFleet;
                case "getPlayerPerson" -> playerPerson;
                case "getPlayerMemoryWithoutUpdate" -> playerMem;
                case "getCharacterData" -> charData;
                case "getMemory", "getMemoryWithoutUpdate" -> globalMem;
                case "isExtMode" -> false;
                default -> throw new AssertionError("SectorAPI." + m.getName());
            });
            Global.setSector(sector);

            VisualPanelAPI visual = proxy(VisualPanelAPI.class, (p, m, a) -> {
                if ("showMapMarker".equals(m.getName())) {
                    capture.entity = (SectorEntityToken) a[0];
                    capture.title = (String) a[1];
                    capture.color = (Color) a[2];
                    capture.showIntel = (Boolean) a[3];
                    capture.icon = (String) a[4];
                    capture.text = (String) a[5];
                    @SuppressWarnings("unchecked")
                    Set<String> tags = (Set<String>) a[6];
                    capture.tags = tags;
                    capture.calls++;
                    return null;
                }
                throw new AssertionError("VisualPanelAPI." + m.getName());
            });

            TextPanelAPI textPanel = proxy(TextPanelAPI.class, (p, m, a) -> null);

            this.dialog = proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getInteractionTarget" -> mapLoc;
                case "getVisualPanel" -> visual;
                case "getTextPanel" -> textPanel;
                default -> throw new AssertionError("InteractionDialogAPI." + m.getName());
            });

            populateMemories();
        }

        private void populateMemories() {
            for (String gRef : List.of(
                    "$gaData_ref", "$gaDA_ref", "$gaCO_ref", "$gaProbe_ref",
                    "$gaVIP_ref", "$gaOp_ref", "$gaBA_ref", "$gaRR_ref",
                    "$rdsm_ref", "$rsom_ref", "$affk_ref"
            )) {
                globalMem.set(gRef, mission, 0f);
            }
            for (String lRef : List.of(
                    "$cheapCom_ref", "$proCom_ref", "$dcom_ref", "$psb_ref",
                    "$ssat_ref", "$extr_ref", "$lpt_ref", "$avipt_ref",
                    "$smug_ref", "$dhi_ref", "$dsp_ref", "$tabo_ref",
                    "$jabr_ref", "$ddro_ref"
            )) {
                entityMem.set(lRef, mission, 0f);
            }

            // Include prefix/suffix neighbors to verify variable boundary replacement.
            entityMem.set("$gaData_planetName", "Jangala", 0f);
            entityMem.set("$gaData_planetNameExtra", "COLLISION_JANGALA", 0f);
            entityMem.set("$gaDA_systemName", "Magec", 0f);
            entityMem.set("$gaCO_systemName", "Corvus", 0f);
            entityMem.set("$gaProbe_systemName", "Penelope", 0f);
            entityMem.set("$gaVIP_marketName", "Sindria", 0f);
            entityMem.set("$gaOp_planetName", "Aztlan", 0f);
            entityMem.set("$gaBA_marketName", "Gilead", 0f);
            entityMem.set("$gaRR_marketName", "Kazeron", 0f);
            entityMem.set("$cheapCom_marketName", "Epiphany", 0f);
            entityMem.set("$proCom_marketName", "Chicomoztoc", 0f);
            entityMem.set("$dcom_marketName", "Eventide", 0f);
            entityMem.set("$psb_systemName", "COLLISION_PSB", 0f);
            entityMem.set("$psb_systemNameShort", "Tia'Taxet", 0f);
            entityMem.set("$ssat_marketName", "Culann", 0f);
            entityMem.set("$extr_marketName", "Mazalot", 0f);
            entityMem.set("$lpt_entityName", "Volturn", 0f);
            entityMem.set("$avipt_marketName", "Fikenhild", 0f);
            entityMem.set("$rdsm_planetName", "Nortia", 0f);
            entityMem.set("$rsom_planetName", "Kantas Den", 0f);
            entityMem.set("$smug_marketName", "Chalcedon", 0f);
            entityMem.set("$dhi_marketName", "Hybrasil", 0f);
            entityMem.set("$dsp_marketName", "Eochu Bres", 0f);
            entityMem.set("$tabo_marketName", "Kapteyn", 0f);
            entityMem.set("$jabr_marketName", "Umbra", 0f);
            entityMem.set("$ddro_systemName", "Askonia", 0f);
            entityMem.set("$ddro_systemNameShort", "COLLISION_ASK", 0f);
            entityMem.set("$affk_marketName", "Tartessus", 0f);
        }

        void resetCapture() {
            capture.entity = null;
            capture.title = null;
            capture.color = null;
            capture.showIntel = false;
            capture.icon = null;
            capture.text = null;
            capture.tags = null;
            capture.calls = 0;
        }
    }

    @SuppressWarnings("unchecked")
    private static List<Token> commandParams(ExpressionAPI expr) throws Exception {
        Field f = expr.getClass().getDeclaredField("Ö00000");
        f.setAccessible(true);
        return (List<Token>) f.get(expr);
    }

    private static String commandClass(ExpressionAPI expr) throws Exception {
        Field f = expr.getClass().getDeclaredField("Ø00000");
        f.setAccessible(true);
        return (String) f.get(expr);
    }

    private static String exprString(ExpressionAPI expr) throws Exception {
        Field f = expr.getClass().getDeclaredField("õ00000");
        f.setAccessible(true);
        return (String) f.get(expr);
    }

    private static ExpressionAPI findShowMapExpr(RuleAPI rule) throws Exception {
        ExpressionAPI found = null;
        for (ExpressionAPI expr : rule.getScriptCopy()) {
            if ("com.fs.starfarer.api.impl.campaign.rulecmd.Call".equals(commandClass(expr))) {
                List<Token> params = commandParams(expr);
                if (params.size() == 3 && "showMap".equals(params.get(1).string)) {
                    check(found == null, rule.getId() + ": multiple showMap expressions");
                    found = expr;
                }
            }
        }
        return found;
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 5,
                "stock.csv base.csv cand.csv manifest.json scratch-dir");
        Path stockCsv = Path.of(args[0]);
        Path baseCsv = Path.of(args[1]);
        Path candCsv = Path.of(args[2]);
        Path manifestPath = Path.of(args[3]);
        Path scratch = Path.of(args[4]);

        JSONArray manifest = new JSONArray(Files.readString(manifestPath, StandardCharsets.UTF_8));
        check(manifest.length() == 56, "Expected 56 manifest items, got " + manifest.length());

        bootParser();
        LoadResult stock = loadRulesNative(stockCsv, scratch.resolve("stock"));
        LoadResult base = loadRulesNative(baseCsv, scratch.resolve("base"));
        LoadResult cand = loadRulesNative(candCsv, scratch.resolve("cand"));

        check(stock.byId.size() == 10627 && base.byId.size() == 10627 && cand.byId.size() == 10627,
                "Expected 10627 rules in stock/base/cand");
        check(cand.warnings.equals(base.warnings),
                "cand variable warnings drifted from base: " + cand.warnings.size() + " vs " + base.warnings.size());

        Scene scene = new Scene();
        int tested = 0;

        for (int i = 0; i < manifest.length(); i++) {
            JSONObject item = manifest.getJSONObject(i);
            String rid = item.getString("id");
            RuleAPI stockRule = stock.byId.get(rid);
            RuleAPI baseRule = base.byId.get(rid);
            RuleAPI candRule = cand.byId.get(rid);
            check(stockRule != null && baseRule != null && candRule != null, "Missing rule " + rid);

            List<ExpressionAPI> stockScript = stockRule.getScriptCopy();
            List<ExpressionAPI> baseScript = baseRule.getScriptCopy();
            List<ExpressionAPI> candScript = candRule.getScriptCopy();
            check(stockScript.size() == candScript.size()
                            && baseScript.size() == candScript.size(),
                    rid + ": script expression count drifted");

            ExpressionAPI stockShowMap = findShowMapExpr(stockRule);
            ExpressionAPI candShowMap = findShowMapExpr(candRule);
            check(stockShowMap != null && candShowMap != null, rid + ": missing Call showMap expression");

            for (int j = 0; j < stockScript.size(); j++) {
                ExpressionAPI sExpr = stockScript.get(j);
                ExpressionAPI cExpr = candScript.get(j);
                if (exprString(sExpr).equals(exprString(stockShowMap))) {
                    check(exprString(cExpr).equals(exprString(candShowMap)),
                            rid + ": showMap line index shifted");
                    continue;
                }
                check(exprString(sExpr).equals(exprString(cExpr)),
                        rid + ": non-showMap script line modified: " + exprString(cExpr));
            }

            List<Token> sParams = commandParams(stockShowMap);
            List<Token> cParams = commandParams(candShowMap);
            check(sParams.size() == 3 && cParams.size() == 3, rid + ": expected 3 Call params");
            check(sParams.get(0).type == TokenType.VARIABLE && cParams.get(0).type == TokenType.VARIABLE
                            && sParams.get(0).string.equals(cParams.get(0).string),
                    rid + ": $ref token drifted");
            check(sParams.get(1).type == TokenType.LITERAL && cParams.get(1).type == TokenType.LITERAL
                            && "showMap".equals(sParams.get(1).string)
                            && "showMap".equals(cParams.get(1).string),
                    rid + ": action token drifted");
            check(sParams.get(2).type == TokenType.LITERAL && cParams.get(2).type == TokenType.LITERAL,
                    rid + ": showMap arg must remain LITERAL");

            String enRawArg = sParams.get(2).string;
            String zhRawArg = cParams.get(2).string;
            if (enRawArg.startsWith("Target:")) {
                check(zhRawArg.startsWith("目标："), rid + ": expected 目标： prefix");
            } else if (enRawArg.startsWith("Destination:")) {
                check(zhRawArg.startsWith("目的地："), rid + ": expected 目的地： prefix");
            }

            scene.resetCapture();
            Object sRet = stockShowMap.execute(rid, scene.dialog, scene.memoryMap);
            check(Boolean.TRUE.equals(sRet) && scene.capture.calls == 1, rid + ": stock showMap did not fire");
            String enTitle = scene.capture.title;
            Color enColor = scene.capture.color;
            String enIcon = scene.capture.icon;
            Set<String> enTags = scene.capture.tags;

            scene.resetCapture();
            Object cRet = candShowMap.execute(rid, scene.dialog, scene.memoryMap);
            check(Boolean.TRUE.equals(cRet) && scene.capture.calls == 1, rid + ": cand showMap did not fire");
            String zhTitle = scene.capture.title;

            check(!zhTitle.contains("$"), rid + ": unreplaced $ token in zhTitle=" + zhTitle);
            check(!zhTitle.contains(":"), rid + ": unexpected ASCII colon in zhTitle=" + zhTitle);
            check(!zhTitle.contains("COLLISION_"), rid + ": variable prefix collision in zhTitle=" + zhTitle);
            if (enRawArg.startsWith("Target:")) {
                String tail = enTitle.substring("Target: ".length());
                check(zhTitle.trim().equals("目标：" + tail),
                        rid + ": title semantic drift en=" + enTitle + " zh=" + zhTitle);
            } else if (enRawArg.startsWith("Destination:")) {
                String tail = enTitle.substring("Destination: ".length());
                check(zhTitle.trim().equals("目的地：" + tail),
                        rid + ": title semantic drift en=" + enTitle + " zh=" + zhTitle);
            }
            check(scene.capture.color.equals(enColor)
                            && scene.capture.icon.equals(enIcon)
                            && scene.capture.text.isEmpty()
                            && scene.capture.tags.equals(enTags)
                            && !scene.capture.tags.contains("Accepted"),
                    rid + ": marker color/icon/text/tags drifted");
            tested++;
        }

        // Verify the 4 trailing-outside-whitespace rules trimmed identically in Rules parser.
        for (String trimId : TRAILING_OUTSIDE_SPACE_IDS) {
            ExpressionAPI sExpr = findShowMapExpr(stock.byId.get(trimId));
            ExpressionAPI cExpr = findShowMapExpr(cand.byId.get(trimId));
            check(sExpr != null && cExpr != null, trimId + ": missing showMap");
            check(commandParams(sExpr).size() == 3 && commandParams(cExpr).size() == 3,
                    trimId + ": trimmed param count mismatch");
        }

        // Negative control 1: held #9339 ddroOfferTextContact1 remains stock English in cand.
        RuleAPI heldStock = stock.byId.get(HELD_ID);
        RuleAPI heldCand = cand.byId.get(HELD_ID);
        check(heldStock != null && heldCand != null, "Missing held rule " + HELD_ID);
        ExpressionAPI heldStockExpr = findShowMapExpr(heldStock);
        ExpressionAPI heldCandExpr = findShowMapExpr(heldCand);
        check(heldStockExpr != null && heldCandExpr != null, "Missing showMap in " + HELD_ID);
        check(commandParams(heldStockExpr).get(2).string.equals(commandParams(heldCandExpr).get(2).string),
                HELD_ID + ": held rule was modified in cand");
        scene.resetCapture();
        heldCandExpr.execute(HELD_ID, scene.dialog, scene.memoryMap);
        check("Destination: Askonia".equals(scene.capture.title),
                HELD_ID + ": negative control expected stock English, got " + scene.capture.title);

        // Negative control 2: excluded mixed items (#7221/#7233/#8407/#9062) untouched in cand.
        for (String exclId : EXCLUDED_IDS) {
            RuleAPI sExcl = stock.byId.get(exclId);
            RuleAPI cExcl = cand.byId.get(exclId);
            check(sExcl != null && cExcl != null, "Missing excluded rule " + exclId);
            List<ExpressionAPI> sExclScript = sExcl.getScriptCopy();
            List<ExpressionAPI> cExclScript = cExcl.getScriptCopy();
            check(sExclScript.size() == cExclScript.size(), exclId + ": size changed");
            for (int j = 0; j < sExclScript.size(); j++) {
                check(exprString(sExclScript.get(j)).equals(exprString(cExclScript.get(j))),
                        exclId + ": excluded script line modified");
            }
        }

        // Negative control 3: mapLoc == null suppresses showMapMarker cleanly.
        scene.mission.allowMapLoc = false;
        scene.resetCapture();
        Object nullLocRet = findShowMapExpr(cand.byId.get("gaDataMissionTextBasicOrPirates"))
                .execute("gaDataMissionTextBasicOrPirates", scene.dialog, scene.memoryMap);
        check(Boolean.TRUE.equals(nullLocRet) && scene.capture.calls == 0,
                "Negative control mapLoc==null should not call showMapMarker");
        scene.mission.allowMapLoc = true;

        // Negative control 4: missing memory var preserves raw $token (token boundary sensitivity).
        scene.entityMem.unset("$gaProbe_systemName");
        scene.resetCapture();
        findShowMapExpr(cand.byId.get("gaProbeMissionTextBasic1"))
                .execute("gaProbeMissionTextBasic1", scene.dialog, scene.memoryMap);
        check("目标：$gaProbe_systemName".equals(scene.capture.title),
                "Expected raw variable when unset: " + scene.capture.title);
        scene.entityMem.set("$gaProbe_systemName", "Penelope", 0f);

        // Negative control 5: entity name containing ASCII ':' substitutes without throwing.
        scene.entityMem.set("$gaData_planetName", "Outpost: Alpha", 0f);
        scene.resetCapture();
        findShowMapExpr(cand.byId.get("gaDataMissionTextRemnants2"))
                .execute("gaDataMissionTextRemnants2", scene.dialog, scene.memoryMap);
        check("目标：Outpost: Alpha ".equals(scene.capture.title),
                "Unexpected colon handling: " + scene.capture.title);
        scene.entityMem.set("$gaData_planetName", "Jangala", 0f);

        // Negative control 6: unmatched quote in showMap command throws RuleException at parse time.
        boolean threwUnmatched = false;
        try {
            Class.forName("com.fs.starfarer.campaign.rules.A")
                    .getConstructor(String.class)
                    .newInstance("Call $global.gaData_ref showMap \"目标：$gaData_planetName");
        } catch (InvocationTargetException ite) {
            threwUnmatched = ite.getCause() instanceof RuleException;
        }
        check(threwUnmatched, "Unmatched quote in showMap command must fail Rules parser");

        System.out.printf(
                "PASS VerifyShowMapTitlesNative: rules=%d, warnings=%d, approved=%d, held=%s, excluded=%d, negControls=OK%n",
                cand.byId.size(), cand.warnings.size(), tested, HELD_ID, EXCLUDED_IDS.size());
    }
}
