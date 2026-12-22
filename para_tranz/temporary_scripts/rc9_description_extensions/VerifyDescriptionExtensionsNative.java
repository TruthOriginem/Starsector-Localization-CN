import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.impl.campaign.rulecmd.PrintDescription;
import com.fs.starfarer.api.loading.Description;
import com.fs.starfarer.api.loading.Description.Type;
import com.fs.starfarer.api.util.Misc.Token;
import com.fs.starfarer.api.util.Misc.TokenType;
import com.fs.util.C;
import java.io.InputStream;
import java.lang.reflect.Proxy;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.Collection;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.apache.log4j.BasicConfigurator;
import org.apache.log4j.Level;
import org.apache.log4j.Logger;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Isolated native readback and consumer probe for the 15 RC9 descriptions.csv extensions.
 */
public final class VerifyDescriptionExtensionsNative {
    private static final String DESC_REL = "data/strings/descriptions.csv";
    private static final String SHIP_DATA_REL = "data/hulls/ship_data.csv";
    private static final int EXPECTED_DESC_COUNT = 772;
    private static final Set<String> TEXT_FIELDS = Set.of("text1", "text2", "text3", "text4", "text5");

    private static final List<String> THREAT_SHIPS = List.of(
            "skirmish_unit",
            "overseer_unit",
            "assault_unit",
            "hive_unit",
            "standoff_unit",
            "fabricator_unit"
    );
    private static final List<String> SHROUDED_SHIPS = List.of(
            "shrouded_vortex",
            "shrouded_tendril",
            "shrouded_eye",
            "shrouded_maelstrom",
            "shrouded_maw"
    );
    private static final List<String> VOLTURN_VARIANTS = List.of(
            "planet_volturn_achilles",
            "planet_volturn_church",
            "planet_volturn_persean",
            "planet_volturn_indie"
    );

    private static final String UNIDENTIFIED_VESSEL_EN = "Unidentified Vessel";
    private static final String UNIDENTIFIED_VESSEL_ZH = "不明舰船";
    private static final String SHROUDED_ENTITY_EN = "Unidentified Entity";
    private static final String SHROUDED_ENTITY_ZH = "不明物体";
    private static final String UNKNOWN_ENTRY_EN =
            "UNKNOWN ENTRY\n\nPlease register your Tri-Tachyon datapad to receive the latest news and updates.";
    private static final String UNKNOWN_ENTRY_ZH =
            "未知条目\n\n请注册您的速子科技数据平板以获得最新资讯与功能升级。";
    private static final String VOLTURN_TEXT1_EN =
            "Volturn possesses a thick atmosphere over a world-sea which has been seeded with re-engineered Terra-type life forms that have largely displaced the relatively primitive native organisms which once formed vast drifting colonial mats. The human population lives in a diverse range of floating habitats and subsists largely on farming and processing complex organic compounds.";
    private static final String VOLTURN_TEXT1_ZH =
            "Volturn 是一个拥有浓厚大气层的海洋世界。星球上的海洋被重新设计过的类地生命形式所播种，它们在很大程度上取代了以漂流聚合群落形式存在的相对原始的本土生物。Volturn 的居民生活在各类漂浮栖息地之中，主要依靠养殖业和复杂先进的有机化工产业为生。";

    private record DescKey(String id, String type) {
        @Override
        public String toString() {
            return id + "#" + type;
        }
    }

    private record Site(String id, String type, String field) {}

    private static void check(boolean ok, String msg) {
        if (!ok) {
            throw new AssertionError(msg);
        }
    }

    private static Set<String> keys(JSONObject row) {
        var out = new HashSet<String>();
        for (var it = row.keys(); it.hasNext();) {
            out.add((String) it.next());
        }
        return out;
    }

    private static Set<Site> readExpectedSites(Path tsv) throws Exception {
        var expected = new HashSet<Site>();
        for (String line : Files.readAllLines(tsv, StandardCharsets.UTF_8)) {
            if (line.isBlank()) {
                continue;
            }
            var cols = line.split("\t", -1);
            check(cols.length == 3 && TEXT_FIELDS.contains(cols[2]), "invalid site line: " + line);
            check(expected.add(new Site(cols[0], cols[1], cols[2])), "duplicate site: " + line);
        }
        return expected;
    }

    private static void resetRoot(Path root) throws Exception {
        var resources = Class.forName("com.fs.util.C");
        var registry = resources.getMethod("Object").invoke(null);
        ((List<?>) resources.getMethod("Ô00000").invoke(registry)).clear();
        resources.getMethod("Õ00000", String.class).invoke(registry, root.toAbsolutePath().toString());
    }

    private static Map<DescKey, JSONObject> parseDescriptionsMerger(
            Path csvPath,
            Path isolatedRoot
    ) throws Exception {
        Files.createDirectories(isolatedRoot.resolve(DESC_REL).getParent());
        Files.copy(csvPath, isolatedRoot.resolve(DESC_REL), StandardCopyOption.REPLACE_EXISTING);
        resetRoot(isolatedRoot);

        var loading = Class.forName("com.fs.starfarer.loading.LoadingUtils");
        var normalize = Class.forName("com.fs.starfarer.loading.SpecStore").getMethod("Ó00000", String.class);
        var csv = Class.forName("com.fs.starfarer.loading.G").getMethod("super", String.class);

        var joined = new String(Files.readAllBytes(csvPath), StandardCharsets.UTF_8).replace("\r", "");
        if (joined.startsWith("\ufeff")) {
            joined = joined.substring(1);
        }
        var expectedText = (String) normalize.invoke(null, joined);
        var read = loading.getMethod("o00000", InputStream.class);
        var nativeStreamText = (String) normalize.invoke(null, read.invoke(null, Files.newInputStream(csvPath)));
        check(nativeStreamText.equals(expectedText), "UTF-8 read boundary mismatch: " + csvPath);

        var merge = loading.getMethod("o00000", List.class, String.class, boolean.class, boolean.class);
        var actualRows = (JSONArray) merge.invoke(null, List.of("id", "type"), DESC_REL, true, true);
        var referenceRows = (JSONArray) csv.invoke(null, expectedText);

        var actual = indexRows(actualRows);
        var reference = indexRows(referenceRows);
        check(actual.size() == EXPECTED_DESC_COUNT, "expected 772 descriptions, got " + actual.size());
        check(actual.keySet().equals(reference.keySet()), "merger keys disagree with contiguous decoding");

        var provenance = (isolatedRoot.toAbsolutePath() + "/" + DESC_REL).replace('\\', '/');
        for (var entry : actual.entrySet()) {
            var dk = entry.getKey();
            var row = entry.getValue();
            var source = row.getString("fs_rowSource").replace('\\', '/');
            check(provenance.equals(source), dk + ": unexpected resolver source " + source);
            row.remove("fs_rowSource");
            var oracle = reference.get(dk);
            check(keys(row).equals(keys(oracle)), dk + ": CSV merger columns changed");
            for (var field : keys(oracle)) {
                check(row.getString(field).equals(oracle.getString(field)),
                        dk + ": CSV merger disagrees with contiguous decoding in " + field);
            }
        }
        return actual;
    }

    private static Map<DescKey, JSONObject> indexRows(JSONArray rows) throws Exception {
        var out = new HashMap<DescKey, JSONObject>();
        for (int i = 0; i < rows.length(); i++) {
            var row = rows.getJSONObject(i);
            var id = row.optString("id");
            var type = row.optString("type");
            if (!id.isEmpty() && !type.isEmpty() && !id.startsWith("#")) {
                var key = new DescKey(id, type);
                check(out.put(key, row) == null, "duplicate description key " + key);
            }
        }
        return out;
    }

    private static Set<Site> diffRows(
            Map<DescKey, JSONObject> before,
            Map<DescKey, JSONObject> after
    ) throws Exception {
        check(before.keySet().equals(after.keySet()), "description key set changed");
        var diff = new HashSet<Site>();
        for (var entry : before.entrySet()) {
            var dk = entry.getKey();
            var a = entry.getValue();
            var b = after.get(dk);
            check(keys(a).equals(keys(b)), dk + ": fields changed");
            for (var field : keys(a)) {
                if (!a.getString(field).equals(b.getString(field))) {
                    check(TEXT_FIELDS.contains(field), dk + ": unexpected non-text diff in " + field);
                    diff.add(new Site(dk.id(), dk.type(), field));
                }
            }
        }
        return diff;
    }

    private static Map<DescKey, Description> loadSpecStoreDescriptions(
            Path isolatedRoot,
            Set<DescKey> allKeys
    ) throws Exception {
        resetRoot(isolatedRoot);
        var store = Class.forName("com.fs.starfarer.loading.SpecStore");
        ((Collection<?>) store.getMethod("String", Class.class)
                .invoke(null, Description.class)).clear();
        var loader = store.getDeclaredMethod("ø00000");
        loader.setAccessible(true);
        loader.invoke(null);

        var loaded = new HashMap<DescKey, Description>();
        for (DescKey dk : allKeys) {
            var d = getDescription(dk.id(), Type.valueOf(dk.type()));
            check(d != null, "SpecStore missing description: " + dk);
            loaded.put(dk, d);
        }
        check(loaded.size() == EXPECTED_DESC_COUNT, "SpecStore loaded " + loaded.size() + " descriptions");
        check(getDescription("coronal_tap", Type.GALLERY) == null, "coronal_tap GALLERY unexpectedly loaded");
        return loaded;
    }

    private static Description getDescription(String id, Type type) throws Exception {
        var store = Class.forName("com.fs.starfarer.loading.SpecStore");
        return (Description) store.getMethod("super", String.class, Type.class, boolean.class)
                .invoke(null, id, type, true);
    }

    private static List<String> runPrintDescription(String customId, String indexArg) throws Exception {
        var paragraphs = new ArrayList<String>();
        var textPanel = (TextPanelAPI) Proxy.newProxyInstance(
                TextPanelAPI.class.getClassLoader(),
                new Class<?>[]{TextPanelAPI.class},
                (p, m, a) -> {
                    if (m.getName().equals("addParagraph") && a.length == 1) {
                        paragraphs.add((String) a[0]);
                        return null;
                    }
                    throw new AssertionError("Unexpected TextPanelAPI call: " + m);
                }
        );
        var entity = (SectorEntityToken) Proxy.newProxyInstance(
                SectorEntityToken.class.getClassLoader(),
                new Class<?>[]{SectorEntityToken.class},
                (p, m, a) -> {
                    if (m.getName().equals("getCustomDescriptionId")) {
                        return customId;
                    }
                    throw new AssertionError("Unexpected SectorEntityToken call: " + m);
                }
        );
        var dialog = (InteractionDialogAPI) Proxy.newProxyInstance(
                InteractionDialogAPI.class.getClassLoader(),
                new Class<?>[]{InteractionDialogAPI.class},
                (p, m, a) -> switch (m.getName()) {
                    case "getInteractionTarget" -> entity;
                    case "getTextPanel" -> textPanel;
                    default -> throw new AssertionError("Unexpected InteractionDialogAPI call: " + m);
                }
        );
        boolean ok = new PrintDescription().execute(
                "probe",
                dialog,
                List.of(new Token(indexArg, TokenType.LITERAL)),
                Map.of()
        );
        check(ok, "PrintDescription returned false for " + customId + " index=" + indexArg);
        return paragraphs;
    }

    private static void verifySpecStoreAndConsumers(
            String mode,
            Path isolatedRoot,
            Set<DescKey> allKeys,
            Map<DescKey, Description> baselineByKey
    ) throws Exception {
        loadSpecStoreDescriptions(isolatedRoot, allKeys);

        var aspect = getDescription("aspect", Type.SHIP);
        check(aspect != null && aspect.hasText2() && aspect.hasText3(), mode + ": aspect missing text2/text3");
        if (mode.equals("stock")) {
            check(aspect.getText2().equals(UNIDENTIFIED_VESSEL_EN), mode + ": aspect text2 mismatch");
            check(aspect.getText3().equals(UNKNOWN_ENTRY_EN), mode + ": aspect text3 mismatch");
        } else {
            check(aspect.getText2().equals(UNIDENTIFIED_VESSEL_ZH), mode + ": aspect text2 mismatch");
            check(aspect.getText3().equals(UNKNOWN_ENTRY_ZH), mode + ": aspect text3 mismatch");
        }

        for (String shipId : THREAT_SHIPS) {
            var d = getDescription(shipId, Type.SHIP);
            check(d != null && d.hasText1() && d.hasText2() && d.hasText3(), mode + ": missing Threat " + shipId);
            if (mode.equals("candidate")) {
                check(d.getText2().equals(UNIDENTIFIED_VESSEL_EN), mode + ": " + shipId + " text2 sentinel drifted");
                check(d.getText3().equals(UNKNOWN_ENTRY_ZH), mode + ": " + shipId + " text3 not translated");
                check(d.getText1().equals(baselineByKey.get(new DescKey(shipId, "SHIP")).getText1()),
                        mode + ": " + shipId + " text1 drifted");
            } else {
                check(d.getText2().equals(UNIDENTIFIED_VESSEL_EN), mode + ": " + shipId + " text2 unexpected");
                check(d.getText3().equals(UNKNOWN_ENTRY_EN), mode + ": " + shipId + " text3 unexpected");
            }
        }

        for (String shipId : SHROUDED_SHIPS) {
            var d = getDescription(shipId, Type.SHIP);
            check(d != null && d.hasText1() && d.hasText2() && d.hasText3(), mode + ": missing Shrouded " + shipId);
            String expectedText2 = mode.equals("stock") ? SHROUDED_ENTITY_EN : SHROUDED_ENTITY_ZH;
            check(d.getText2().equals(expectedText2), mode + ": " + shipId + " text2 mismatch");
            if (mode.equals("candidate")) {
                check(d.getText3().equals(UNKNOWN_ENTRY_ZH), mode + ": " + shipId + " text3 not translated");
                check(d.getText1().equals(baselineByKey.get(new DescKey(shipId, "SHIP")).getText1()),
                        mode + ": " + shipId + " text1 drifted");
            } else {
                check(d.getText3().equals(UNKNOWN_ENTRY_EN), mode + ": " + shipId + " text3 unexpected");
            }
        }

        var volturn = getDescription("planet_volturn", Type.CUSTOM);
        check(volturn != null && volturn.hasText1() && volturn.hasText3(), mode + ": missing planet_volturn");
        String expectedVolturnText1 = mode.equals("stock") ? VOLTURN_TEXT1_EN : VOLTURN_TEXT1_ZH;
        check(volturn.getText1().equals(expectedVolturnText1), mode + ": planet_volturn text1 mismatch");

        for (String variantId : VOLTURN_VARIANTS) {
            var d = getDescription(variantId, Type.CUSTOM);
            check(d != null && d.hasText1() && !d.hasText2() && d.hasText3(),
                    mode + ": invalid Volturn variant " + variantId);
            String expectedText1 = mode.equals("candidate") ? VOLTURN_TEXT1_ZH : VOLTURN_TEXT1_EN;
            check(d.getText1().equals(expectedText1), mode + ": " + variantId + " text1 mismatch");
            var paras1 = runPrintDescription(variantId, "1");
            check(paras1.size() == 1 && paras1.get(0).equals(expectedText1),
                    mode + ": PrintDescription 1 mismatch for " + variantId);
            var paras3 = runPrintDescription(variantId, "3");
            check(paras3.size() == 1 && paras3.get(0).equals(d.getText3()),
                    mode + ": PrintDescription 3 mismatch for " + variantId);
        }

        var ziggurat = getDescription("ziggurat", Type.SHIP);
        check(ziggurat != null && ziggurat.hasText2() && ziggurat.hasText3(), mode + ": missing ziggurat");
        if (!mode.equals("stock")) {
            check(ziggurat.getText2().equals(UNIDENTIFIED_VESSEL_ZH), mode + ": ziggurat text2 drifted");
            check(ziggurat.getText3().equals(baselineByKey.get(new DescKey("ziggurat", "SHIP")).getText3()),
                    mode + ": ziggurat text3 drifted");
        }
    }

    private static void verifyShipDataAndBytecodeConsumers(
            Path stockCore,
            Path scratch,
            boolean checkFormalJarStrings
    ) throws Exception {
        var shipCsv = stockCore.resolve(SHIP_DATA_REL);
        var shipRoot = scratch.resolve("ship-data-root");
        Files.createDirectories(shipRoot.resolve(SHIP_DATA_REL).getParent());
        Files.copy(shipCsv, shipRoot.resolve(SHIP_DATA_REL), StandardCopyOption.REPLACE_EXISTING);
        resetRoot(shipRoot);

        var loading = Class.forName("com.fs.starfarer.loading.LoadingUtils");
        var merge = loading.getMethod("o00000", List.class, String.class, boolean.class, boolean.class);
        var ships = (JSONArray) merge.invoke(null, List.of("id"), SHIP_DATA_REL, true, true);
        var byId = new HashMap<String, JSONObject>();
        for (int i = 0; i < ships.length(); i++) {
            var row = ships.getJSONObject(i);
            var id = row.optString("id");
            if (!id.isEmpty() && !id.startsWith("#")) {
                byId.put(id, row);
            }
        }
        var allShipTargets = new ArrayList<String>();
        allShipTargets.addAll(THREAT_SHIPS);
        allShipTargets.addAll(SHROUDED_SHIPS);
        for (String shipId : allShipTargets) {
            var row = byId.get(shipId);
            check(row != null, "ship_data.csv missing " + shipId);
            var tags = row.optString("tags", "");
            check(tags.contains("limited_tooltip_if_locked"),
                    shipId + " missing limited_tooltip_if_locked tag: " + tags);
        }

        // Verify SDResolution constant pool carries all four Volturn variant custom IDs.
        var sdRes = Class.forName("com.fs.starfarer.api.impl.campaign.intel.events.sd.SDResolution");
        try (var in = sdRes.getClassLoader().getResourceAsStream(
                "com/fs/starfarer/api/impl/campaign/intel/events/sd/SDResolution.class")) {
            check(in != null, "missing SDResolution.class");
            var bytes = new String(in.readAllBytes(), StandardCharsets.ISO_8859_1);
            for (String variantId : VOLTURN_VARIANTS) {
                check(bytes.contains(variantId), "SDResolution.class missing " + variantId);
            }
        }

        if (checkFormalJarStrings) {
            var supersuper1 = Class.forName("com.fs.starfarer.campaign.ui.supersuper$1");
            try (var in = supersuper1.getClassLoader().getResourceAsStream(
                    "com/fs/starfarer/campaign/ui/supersuper$1.class")) {
                check(in != null, "missing supersuper$1.class");
                var utf8 = new String(in.readAllBytes(), StandardCharsets.UTF_8);
                check(utf8.contains(UNIDENTIFIED_VESSEL_ZH) && utf8.contains("未知条目"),
                        "formal supersuper$1.class missing expected Chinese fallback constants");
            }
        }
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 7,
                "stock.csv base.csv cand.csv stock-base.tsv base-cand.tsv stock-cand.tsv scratch-dir");
        BasicConfigurator.configure();
        Logger.getRootLogger().setLevel(Level.ERROR);
        Global.setSettings((SettingsAPI) Proxy.newProxyInstance(
                SettingsAPI.class.getClassLoader(),
                new Class<?>[]{SettingsAPI.class},
                (p, m, a) -> switch (m.getName()) {
                    case "isDevMode" -> false;
                    case "getDescription" -> getDescription((String) a[0], (Type) a[1]);
                    default -> throw new AssertionError("Unexpected SettingsAPI call: " + m);
                }
        ));

        Path stockCsv = Path.of(args[0]);
        Path baseCsv = Path.of(args[1]);
        Path candCsv = Path.of(args[2]);
        var expectedStockBase = readExpectedSites(Path.of(args[3]));
        var expectedBaseCand = readExpectedSites(Path.of(args[4]));
        var expectedStockCand = readExpectedSites(Path.of(args[5]));
        Path scratch = Path.of(args[6]);

        Path stockRoot = scratch.resolve("stock-root");
        Path baseRoot = scratch.resolve("base-root");
        Path candRoot = scratch.resolve("cand-root");

        var stockRows = parseDescriptionsMerger(stockCsv, stockRoot);
        var baseRows = parseDescriptionsMerger(baseCsv, baseRoot);
        var candRows = parseDescriptionsMerger(candCsv, candRoot);

        check(diffRows(stockRows, baseRows).equals(expectedStockBase), "stock->base diff mismatch");
        check(diffRows(baseRows, candRows).equals(expectedBaseCand), "base->cand diff mismatch");
        check(diffRows(stockRows, candRows).equals(expectedStockCand), "stock->cand diff mismatch");

        var allKeys = stockRows.keySet();
        var baseDescMap = loadSpecStoreDescriptions(baseRoot, allKeys);
        verifySpecStoreAndConsumers("stock", stockRoot, allKeys, baseDescMap);
        verifySpecStoreAndConsumers("base", baseRoot, allKeys, baseDescMap);
        verifySpecStoreAndConsumers("candidate", candRoot, allKeys, baseDescMap);

        Path stockCore = stockCsv.toAbsolutePath().getParent().getParent().getParent();
        boolean checkFormal = Class.forName("com.fs.starfarer.loading.LoadingUtils")
                .getProtectionDomain().getCodeSource().getLocation().toString().contains("reviewed");
        verifyShipDataAndBytecodeConsumers(stockCore, scratch, checkFormal);

        System.out.printf(
                "PASS VerifyDescriptionExtensionsNative: descriptions=%d; base->cand=%d; stock->cand=%d.%n",
                EXPECTED_DESC_COUNT,
                expectedBaseCand.size(),
                expectedStockCand.size()
        );
    }
}
