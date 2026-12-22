import com.fs.starfarer.api.GameState;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.CargoAPI;
import com.fs.starfarer.api.campaign.CharacterDataAPI;
import com.fs.starfarer.api.campaign.FactionAPI;
import com.fs.starfarer.api.campaign.FleetDataAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.econ.EconomyAPI;
import com.fs.starfarer.api.campaign.rules.MemKeys;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.characters.FullName;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.impl.campaign.CoreCampaignPluginImpl;
import com.fs.starfarer.api.impl.campaign.rulecmd.AddRemoveCommodity;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireAll;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.api.util.Misc;
import com.fs.starfarer.api.util.MutableValue;
import com.fs.starfarer.campaign.CampaignEngine;
import com.fs.starfarer.campaign.rules.Memory;
import com.thoughtworks.xstream.converters.reflection.SunUnsafeReflectionProvider;
import java.awt.Color;
import java.io.ByteArrayOutputStream;
import java.io.PrintStream;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.zip.ZipFile;
import org.codehaus.janino.JavaSourceClassLoader;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Isolated RC9 native verification for #7370 asebScholarshipPitch$text and
 * #7373 asebScholarshipPitchAgainSel$text (held pending):
 * 1. Formal vs stock CoreCampaignPluginImpl / AddRemoveCommodity / Misc.getDGSCredits unit check.
 * 2. Full 10,627-rule load parity across stock, baseline, and candidate.
 * 3. First-visit vs revisit routing, entry PopulateOptions gating, and 4 credit threshold tiers.
 * 4. oO0o highlight positive control (RC9 stock/candidate) vs negative control (mechanical Chinese).
 */
public final class VerifyScholarshipCreditNative {
    private static final String RULES_REL = "data/campaign/rules.csv";
    private static final Pattern VARIABLE =
            Pattern.compile("\\$[A-Za-z_][A-Za-z_0-9]*(?:\\.[A-Za-z_][A-Za-z_0-9]*)*");
    private static final Class<?> RENDERER;
    private static final Method MATCHER;

    static {
        try {
            RENDERER = Class.forName("com.fs.starfarer.ui.oO0o")
                    .getMethod("getRenderer")
                    .getReturnType();
            MATCHER = RENDERER.getMethod("o00000", String[].class);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    private static void check(boolean ok, String reason) {
        VerifyAddTextSmall.check(ok, reason);
    }

    private static <T> T proxy(Class<T> type, java.lang.reflect.InvocationHandler h) {
        return VerifyAddTextSmall.proxy(type, h);
    }

    private static Object getStaticField(Class<?> cls, String name) throws Exception {
        Field f = cls.getDeclaredField(name);
        f.setAccessible(true);
        return f.get(null);
    }

    private static List<String> highlightSpans(String body, String... words) throws Exception {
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

    private static String replaceTokens(String template, Map<String, MemoryAPI> scope) {
        return VARIABLE.matcher(template).replaceAll(m -> {
            String key = m.group();
            String memKey;
            String varName;
            if (key.contains(".")) {
                int dot = key.indexOf('.');
                memKey = key.substring(1, dot);
                varName = "$" + key.substring(dot + 1);
            } else {
                memKey = MemKeys.LOCAL;
                varName = key;
            }
            MemoryAPI mem = scope.get(memKey);
            check(mem != null && mem.contains(varName), "Missing memory variable: " + key);
            return Matcher.quoteReplacement(mem.getString(varName));
        });
    }

    private static void bootParser() throws Exception {
        var settings = Class.forName("com.fs.starfarer.settings.StarfarerSettings");
        var config = settings.getDeclaredField("öØ0000");
        config.setAccessible(true);
        var packages = new JSONArray();
        for (String suffix : List.of("", ".salvage", ".newgame", ".missions", ".academy")) {
            packages.put("com.fs.starfarer.api.impl.campaign.rulecmd" + suffix);
        }
        config.set(
                null,
                new JSONObject()
                        .put("ruleCommandPackages", packages)
                        .put("rules", new JSONArray())
                        .put("devMode", false));
        var store = Class.forName("com.fs.starfarer.loading.scripts.ScriptStore");
        var loader = store.getDeclaredField("ø00000");
        loader.setAccessible(true);
        loader.set(null, new JavaSourceClassLoader(VerifyScholarshipCreditNative.class.getClassLoader()));

        Global.setSettings(proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCurrentState" -> GameState.CAMPAIGN;
            case "isDevMode", "isInGame", "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt", "getCodeFor" -> 1;
            case "getBonusXP" -> 0f;
            case "getColor" -> new Color(((String) a[0]).hashCode());
            case "getHighlightColor" -> new Color(0xFFAA00);
            case "getNegativeHighlightColor" -> new Color(0xFF2222);
            case "getPositiveHighlightColor" -> new Color(0x22FF22);
            case "getTooltipTitleAndLightHighlightColor" -> new Color(0xDDDDFF);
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

    private static Path registerSingleIsolatedRoot(Path scratchRoot) throws Exception {
        Path isolated = scratchRoot.resolve("isolated-data");
        Files.createDirectories(isolated.resolve(RULES_REL).getParent());
        var pathsCls = Class.forName("com.fs.util.C");
        Object pathResolver = pathsCls.getMethod("Object").invoke(null);
        pathsCls.getMethod("o00000", String.class, boolean.class, Object.class)
                .invoke(pathResolver, isolated.toString(), false, null);
        return isolated;
    }

    private static LoadResult loadRulesNative(Path csvPath, Path isolatedRoot) throws Exception {
        Files.copy(csvPath, isolatedRoot.resolve(RULES_REL), StandardCopyOption.REPLACE_EXISTING);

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

    private static void verifyFormalCreditVariables(Path stockApiJar, Path formalApiJar) throws Exception {
        String corePluginEntry = "com/fs/starfarer/api/impl/campaign/CoreCampaignPluginImpl.class";
        try (var stockZip = new ZipFile(stockApiJar.toFile());
                var formalZip = new ZipFile(formalApiJar.toFile())) {
            byte[] stockBytes = stockZip.getInputStream(stockZip.getEntry(corePluginEntry)).readAllBytes();
            byte[] formalBytes = formalZip.getInputStream(formalZip.getEntry(corePluginEntry)).readAllBytes();
            check(Arrays.equals(stockBytes, formalBytes), "CoreCampaignPluginImpl.class differs between stock and formal");
        }

        var loadedFrom = Path.of(CoreCampaignPluginImpl.class.getProtectionDomain().getCodeSource().getLocation().toURI());
        check(Files.isSameFile(loadedFrom, formalApiJar), "CoreCampaignPluginImpl did not load from formal/reviewed/starfarer.api.jar");

        final MutableValue creditsVal = new MutableValue();
        var cargo = proxy(CargoAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCredits" -> creditsVal;
            case "getSupplies", "getFuel", "getCommodityQuantity", "getMaxPersonnel", "getMaxFuel",
                    "getMaxCapacity", "getSpaceUsed" -> 0f;
            case "getMarines", "getCrew", "getTotalPersonnel" -> 0;
            case "getStacksCopy" -> List.of();
            default -> throw new AssertionError(m);
        });
        var fleetData = proxy(FleetDataAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getMembersListCopy" -> List.of();
            default -> throw new AssertionError(m);
        });
        var fleet = proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCargo" -> cargo;
            case "getId" -> "player_fleet";
            case "isTransponderOn", "isInHyperspace" -> false;
            case "getContainingLocation", "getLocation", "getFlagship" -> null;
            case "getFleetSizeCount", "getFleetPoints" -> 0;
            case "getFleetData" -> fleetData;
            case "getAbilities" -> Map.of();
            default -> throw new AssertionError(m);
        });
        var personName = new FullName("Jane", "Doe", FullName.Gender.FEMALE);
        var playerPerson = proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getName" -> personName;
            default -> throw new AssertionError(m);
        });
        var playerFaction = proxy(FactionAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getDisplayNameOverride" -> "Player Faction";
            case "getDisplayNameWithArticleOverride" -> "the Player Faction";
            default -> throw new AssertionError(m);
        });
        var charMem = new Memory();
        var charData = proxy(CharacterDataAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getMemoryWithoutUpdate" -> charMem;
            default -> throw new AssertionError(m);
        });
        var persistentData = new java.util.HashMap<String, Object>();
        var economy = proxy(EconomyAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getMarketsCopy" -> List.of();
            default -> throw new AssertionError(m);
        });
        var sector = proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getPlayerFleet" -> fleet;
            case "getPlayerPerson" -> playerPerson;
            case "getFaction" -> playerFaction;
            case "getCharacterData" -> charData;
            case "getMemoryWithoutUpdate" -> charMem;
            case "getPersistentData" -> persistentData;
            case "getEconomy" -> economy;
            default -> null;
        });
        Global.setSector(sector);

        var plugin = new CoreCampaignPluginImpl();

        int[] samples = new int[] {0, 99999, 100000, 150000, 200000, 499999, 500000};
        for (int bal : samples) {
            creditsVal.set((float) bal);
            MemoryAPI playerMem = new Memory();
            plugin.updatePlayerFacts(playerMem);
            String expectedDgs = Misc.getWithDGS((float) bal);
            String expectedDgsC = expectedDgs + "\u00a2";
            check(playerMem.getInt("$credits") == bal, "CoreCampaignPluginImpl $credits mismatch for " + bal);
            check(expectedDgs.equals(playerMem.getString("$creditsStr")), "CoreCampaignPluginImpl $creditsStr mismatch");
            check(expectedDgsC.equals(playerMem.getString("$creditsStrC")), "CoreCampaignPluginImpl $creditsStrC mismatch");
            check(expectedDgsC.equals(Misc.getDGSCredits((float) bal)), "Misc.getDGSCredits mismatch");

            // Also verify AddRemoveCommodity.updatePlayerMemoryQuantity("credits") writes DGS + "¢"
            charMem.clear();
            AddRemoveCommodity.updatePlayerMemoryQuantity("credits");
            check(expectedDgsC.equals(charMem.getString("$creditsStrC")),
                    "AddRemoveCommodity.updatePlayerMemoryQuantity $creditsStrC mismatch for "
                            + bal + ": " + charMem.getString("$creditsStrC"));
        }
        System.out.println("PASS formal Jar credit unit check: $creditsStrC == Misc.getDGSCredits == <DGS>\\u00a2 across 7 balances");
    }

    private static LoadResult verifyLabelBehavior(String label, Path csvPath, Path isolatedRoot, JSONArray previews) throws Exception {
        LoadResult loaded = loadRulesNative(csvPath, isolatedRoot);
        check(loaded.byId.size() == 10627, label + ": expected 10627 rules, got " + loaded.byId.size());

        var shell = (CampaignEngine) new SunUnsafeReflectionProvider().newInstance(CampaignEngine.class);
        RulesAPI engine = shell.getRules();
        List<String> paragraphs = new ArrayList<>();
        List<String> highlightCalls = new ArrayList<>();
        List<String> optionEvents = new ArrayList<>();

        Map<String, MemoryAPI> scope = new LinkedHashMap<>();
        MemoryAPI globalMem = new Memory();
        MemoryAPI playerMem = new Memory();
        MemoryAPI entityMem = new Memory();
        MemoryAPI personMem = new Memory();
        scope.put(MemKeys.GLOBAL, globalMem);
        scope.put(MemKeys.PLAYER, playerMem);
        scope.put(MemKeys.ENTITY, entityMem);
        scope.put("person", personMem);
        scope.put(MemKeys.LOCAL, entityMem);

        var rulesProxy = proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getBestMatching" -> engine.getBestMatching(
                    (String) a[0], (String) a[1], (InteractionDialogAPI) a[2], (Map<String, MemoryAPI>) a[3]);
            case "getAllMatching" -> engine.getAllMatching(
                    (String) a[0], (String) a[1], (InteractionDialogAPI) a[2], (Map<String, MemoryAPI>) a[3]);
            case "performTokenReplacement" -> replaceTokens((String) a[1], scope);
            default -> throw new AssertionError(m);
        });
        var sector = proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getRules" -> rulesProxy;
            default -> throw new AssertionError(m);
        });
        Global.setSector(sector);

        var textPanel = proxy(TextPanelAPI.class, (p, m, a) -> {
            switch (m.getName()) {
                case "addParagraph" -> paragraphs.add((String) a[0]);
                case "highlightInLastPara" -> highlightCalls.addAll(Arrays.asList((String[]) a[0]));
                default -> throw new AssertionError(m);
            }
            return null;
        });
        var optionPanel = proxy(OptionPanelAPI.class, (p, m, a) -> {
            switch (m.getName()) {
                case "clearOptions" -> optionEvents.add("CLEAR");
                case "addOption" -> optionEvents.add("ADD:" + a[1] + ":" + a[0]);
                case "setEnabled" -> optionEvents.add("ENABLED:" + a[0] + ":" + a[1]);
                case "setTooltip" -> optionEvents.add("TOOLTIP:" + a[0] + ":" + a[1]);
                case "setTooltipHighlights" -> optionEvents.add("TOOLTIP_HL:" + a[0] + ":" + Arrays.toString((String[]) a[1]));
                default -> throw new AssertionError(m);
            }
            return null;
        });
        var dialog = proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getTextPanel" -> textPanel;
            case "getOptionPanel" -> optionPanel;
            case "getInteractionTarget" -> null;
            default -> throw new AssertionError(m);
        });

        // 1. Entry PopulateOptions gating on Sebestyen
        for (int state = 0; state < 4; state++) {
            entityMem.clear();
            playerMem.clear();
            optionEvents.clear();
            entityMem.set("$id", "sebestyen", 0f);
            if (state == 1) {
                playerMem.set("$askedScholarship", true, 0f);
            } else if (state == 2) {
                entityMem.set("$gotFirstScholarshipPitch", true, 0f);
            } else if (state == 3) {
                playerMem.set("$setUpGAscholarship", true, 0f);
            }
            List<RuleAPI> matches = engine.getAllMatching(null, "PopulateOptions", dialog, scope);
            List<String> schIds = matches.stream()
                    .map(RuleAPI::getId)
                    .filter(id -> id.startsWith("asebScholarship"))
                    .toList();
            List<String> expected = switch (state) {
                case 0 -> List.of("asebScholarshipHeardAbout");
                case 1 -> List.of("asebScholarshipNotHeardYet");
                case 2 -> List.of("asebScholarshipPitchAgain");
                case 3 -> List.of();
                default -> throw new AssertionError();
            };
            check(schIds.equals(expected), label + " entry state " + state + ": " + schIds + " != " + expected);
            if (state == 0) {
                var opt = matches.stream()
                        .filter(r -> "asebScholarshipHeardAbout".equals(r.getId()))
                        .findFirst()
                        .orElseThrow()
                        .getOptions()
                        .get(0);
                String expectedEntryText = "stock".equals(label)
                        ? "\"Could you help me set up a scholarship trust for promising students?\""
                        : "\"你能帮我为有潜力的学生设立一个奖学金基金吗？\"";
                check(expectedEntryText.equals(opt.text), label + " entry text mismatch: " + opt.text);
            }
        }

        // 2. First-visit vs Revisit x 4 credit tiers (99999, 100000, 200000, 500000) + 150000
        int[] balances = new int[] {99999, 100000, 150000, 200000, 500000};
        for (boolean revisit : new boolean[] {false, true}) {
            for (int bal : balances) {
                entityMem.clear();
                playerMem.clear();
                paragraphs.clear();
                highlightCalls.clear();
                optionEvents.clear();

                entityMem.set("$option", "aseb_scholarShipPitch", 0f);
                if (revisit) {
                    entityMem.set("$gotFirstScholarshipPitch", true, 0f);
                }
                String creditsStrC = Misc.getDGSCredits((float) bal);
                playerMem.set("$credits", bal, 0f);
                playerMem.set("$creditsStrC", creditsStrC, 0f);

                RuleAPI winner = engine.getBestMatching(null, "DialogOptionSelected", dialog, scope);
                String expectedRuleId = revisit ? "asebScholarshipPitchAgainSel" : "asebScholarshipPitch";
                check(winner != null && expectedRuleId.equals(winner.getId()),
                        label + " winner mismatch: " + (winner == null ? "null" : winner.getId()));

                check(FireBest.fire(null, dialog, scope, "DialogOptionSelected"),
                        label + " FireBest false for " + expectedRuleId);

                if (!revisit) {
                    check(entityMem.getBoolean("$gotFirstScholarshipPitch"),
                            label + " first visit did not set $gotFirstScholarshipPitch");
                }
                check(paragraphs.size() == 1, label + " paragraph count != 1");
                String rendered = paragraphs.get(0);
                check(rendered.contains(creditsStrC), label + " rendered text missing " + creditsStrC);

                // Verify Highlight "100,000" "$player.creditsStrC"
                check(highlightCalls.equals(List.of("100,000", creditsStrC)),
                        label + " highlightCalls mismatch: " + highlightCalls);

                // Verify oO0o positive control on stock/candidate English
                List<String> spans = highlightSpans(rendered, highlightCalls.toArray(String[]::new));
                check(spans.contains("100,000") && spans.contains(creditsStrC),
                        label + " oO0o positive control failed at bal=" + bal + ": " + spans);

                // Verify option panel & ASEBscholarshipCredCheck thresholds
                List<String> disabled = optionEvents.stream()
                        .filter(e -> e.startsWith("ENABLED:") && e.endsWith(":false"))
                        .toList();
                List<String> expectedDisabled = bal < 100000
                        ? List.of("ENABLED:aseb_scholarship100k:false",
                                "ENABLED:aseb_scholarship200k:false",
                                "ENABLED:aseb_scholarship500k:false")
                        : bal < 200000
                        ? List.of("ENABLED:aseb_scholarship200k:false",
                                "ENABLED:aseb_scholarship500k:false")
                        : bal < 500000
                        ? List.of("ENABLED:aseb_scholarship500k:false")
                        : List.of();
                check(disabled.equals(expectedDisabled),
                        label + " threshold mismatch at bal=" + bal + ": " + disabled + " != " + expectedDisabled);
                check(optionEvents.contains("ADD:aseb_scholarshipBack:\"Ah, interesting. Perhaps another time?\""),
                        label + " missing leave option");

                // Negative control: test Python-computed mechanical Chinese preview with oO0o
                JSONObject previewObj = previews.getJSONObject(revisit ? 1 : 0);
                check(expectedRuleId.equals(previewObj.getString("id")), "preview id mismatch");
                String mechRendered = replaceTokens(previewObj.getString("text"), scope);
                List<String> mechSpans = highlightSpans(mechRendered, "100,000", creditsStrC);
                check(mechSpans.equals(List.of("100,000")),
                        "Expected oO0o negative control to drop " + creditsStrC + ", got " + mechSpans);

                // Contrast control: {creditsStrC} or space before period restores match
                String braced = mechRendered.replace(creditsStrC + "\u3002", "{" + creditsStrC + "}\u3002");
                List<String> bracedSpans = highlightSpans(braced, "100,000", creditsStrC);
                check(bracedSpans.contains("100,000") && bracedSpans.contains(creditsStrC),
                        "Contrast brace control failed: " + bracedSpans);
            }
        }
        System.out.println("PASS " + label + ": rules=" + loaded.byId.size()
                + " warnings=" + loaded.warnings.size()
                + " entryStates=4 revisit/tierRuns=10 oO0oPos/Neg=passed");
        return loaded;
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 7,
                "usage: <stock.csv> <base.csv> <candidate.csv> <stock-api.jar> <formal-api.jar> <previews.json> <scratch>");
        bootParser();
        verifyFormalCreditVariables(Path.of(args[3]), Path.of(args[4]));
        JSONArray previews = new JSONArray(Files.readString(Path.of(args[5]), StandardCharsets.UTF_8));
        check(previews.length() == 2, "Expected 2 mechanical previews");
        Path scratch = Path.of(args[6]);
        Path isolatedRoot = registerSingleIsolatedRoot(scratch);
        LoadResult stockRes = verifyLabelBehavior("stock", Path.of(args[0]), isolatedRoot, previews);
        LoadResult baseRes = verifyLabelBehavior("base", Path.of(args[1]), isolatedRoot, previews);
        LoadResult candRes = verifyLabelBehavior("candidate", Path.of(args[2]), isolatedRoot, previews);
        check(stockRes.warnings.equals(baseRes.warnings) && stockRes.warnings.equals(candRes.warnings),
                "Loading warnings differ across stock/base/candidate");
        System.out.println("PASS VerifyScholarshipCreditNative: rules=10627 warnings="
                + stockRes.warnings.size() + " formal=verified held_oO0o_neg=verified");
    }
}
