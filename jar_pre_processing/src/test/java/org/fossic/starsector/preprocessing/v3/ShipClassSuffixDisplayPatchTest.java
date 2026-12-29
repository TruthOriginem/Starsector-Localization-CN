package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.ShipClassSuffixDisplayPatch.*;
import static org.junit.jupiter.api.Assertions.*;
import static org.junit.jupiter.api.Assumptions.assumeTrue;

import java.nio.file.Path;
import java.util.List;
import java.util.zip.ZipFile;
import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.junit.jupiter.api.Test;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;

class ShipClassSuffixDisplayPatchTest {
    @Test
    void staleHelpersCannotBeOrdinarySites() {
        assertThrows(IllegalArgumentException.class, () ->
                checkOrdinaryBinding("alias", PRODUCTION_SOURCE, PRODUCTION_HELPER, "()V", 0));
        assertThrows(IllegalArgumentException.class, () ->
                checkOrdinaryBinding("alias", TOOLTIP_OWNER, TOOLTIP_SPACE_HELPER, "()V", 0));
        assertThrows(IllegalArgumentException.class, () ->
                checkOrdinaryBinding("alias", TOOLTIP_SOURCE, TOOLTIP_CORE_HELPER, "()V", 0));
    }

    @Test
    void productionNormalizesOnlyTheDashBeforeTheDesignation() {
        assertEquals("锤头 级 驱逐舰", production("锤头-级 驱逐舰"));
        assertEquals("Hammerhead class Destroyer", production("Hammerhead-class Destroyer"));
        assertEquals("X-级原型 级 护卫舰", production("X-级原型-级 护卫舰"));
        assertEquals("$1\\E 级 $2\\", production("$1\\E-级 $2\\"));
        for (var title : List.of("水牛 (D) 级 货舰", "Buffalo (D) class Freighter", "X-级", "X-classic",
                "星堡", "空间站 甲-级 乙", "-class Frigate", "")) {
            assertEquals(title, production(title));
        }
    }

    private static String production(String title) {
        return title.replaceFirst(PRODUCTION_SUFFIX, PRODUCTION_REPLACEMENT);
    }

    @Test
    void tooltipLeavesVariantTextIntactAcrossBothPasses() {
        assertEquals("鞭笞者, 护卫舰", tooltip("鞭笞者-级 护卫舰"));
        assertEquals("水牛 (D), 货舰", tooltip("水牛 (D) 级 货舰"));
        assertEquals("Lasher, Frigate", tooltip("Lasher-class Frigate"));
        assertEquals("Buffalo (D), Freighter", tooltip("Buffalo (D) class Freighter"));
        assertEquals("$1\\E[.*],", tooltip("$1\\E[.*]-级"));
        assertEquals("A-级实验舰, 护卫舰", tooltip("A-级实验舰-级 护卫舰"));
        for (var name : List.of("X 级 Y-class Z", "X-class Y 级 Z", " class X-级 Y", "$1\\E[.*]", "级", "class")) {
            assertEquals("锤头, " + name, tooltip("锤头-级 " + name));
            assertEquals("Buffalo (D), " + name, tooltip("Buffalo (D) class " + name));
        }
        for (var title : List.of("A-class\n", "水牛 级联舰", "星堡", "Orbital Station", "X-classic", "")) {
            assertEquals(title, tooltip(title));
        }
    }

    private static String tooltip(String title) {
        return title.replaceFirst(SPACE_SUFFIX, TITLE_REPLACEMENT).replaceFirst(DASH_SUFFIX, TITLE_REPLACEMENT);
    }

    @Test
    void reservedControlKeysAndSitesAreRejected() {
        for (String key : List.of(
                "starfarer_obf.jar#000712", "starfarer_obf.jar#000713",
                "starfarer_obf.jar#004673", "starfarer_obf.jar#004674",
                "starfarer_obf.jar#004675", "starfarer_obf.jar#004676")) {
            assertThrows(IllegalArgumentException.class,
                    () -> checkOrdinaryBinding(key, "other", "other", "()V", 0));
        }
        assertThrows(IllegalArgumentException.class,
                () -> checkOrdinaryBinding("starfarer_obf.jar#099999", PRODUCTION_OWNER, PRODUCTION_METHOD, "()V", 14));
        assertThrows(IllegalArgumentException.class,
                () -> checkOrdinaryBinding("starfarer_obf.jar#099999", TOOLTIP_OWNER, TOOLTIP_METHOD, "()V", 134));
        assertDoesNotThrow(
                () -> checkOrdinaryBinding("starfarer_obf.jar#000714", PRODUCTION_OWNER, PRODUCTION_METHOD, "()V", 70));
        assertDoesNotThrow(
                () -> checkOrdinaryBinding("starfarer_obf.jar#004677", TOOLTIP_OWNER, TOOLTIP_METHOD, "()V", 274));
    }

    @Test
    void pinnedRc10ZeroOrdinalDriftAndFailClosedVerification() throws Exception {
        String stockObf = System.getProperty("classSuffix.stockObf");
        String tinyPath = System.getProperty("classSuffix.tiny");
        assumeTrue(stockObf != null && tinyPath != null, "set classSuffix.stockObf and classSuffix.tiny");

        var symbols = DisplayShadowMain.Symbols.load(Path.of(tinyPath));
        var prodMap = symbols.owner(PRODUCTION_OWNER);
        var tipMap = symbols.owner(TOOLTIP_OWNER);

        var prodStock = read(Path.of(stockObf), prodMap);
        var prodOverlay = read(Path.of(System.getProperty("classSuffix.overlayObf", stockObf)), prodMap);
        var prodSites = OrdinarySiteEvidence.capture(prodOverlay);
        applyProductionRow(prodMap, prodStock, prodOverlay);
        BytecodeVerifier.verify(bytes(prodOverlay));
        assertEquals(prodStock.methods.size(), prodOverlay.methods.size());
        var prodMethod = prodMap.method(prodOverlay, PRODUCTION_METHOD, PRODUCTION_DESC);
        DisplayShadowMain.requireStockShape(prodMap.method(prodStock, PRODUCTION_METHOD, PRODUCTION_DESC),
                prodMethod, PRODUCTION_OPS);
        var prodCode = ops(prodMethod);
        assertEquals(PRODUCTION_SUFFIX, ((LdcInsnNode) prodCode.get(14)).cst);
        assertEquals(PRODUCTION_REPLACEMENT, ((LdcInsnNode) prodCode.get(15)).cst);
        var prodRebind = OrdinarySiteEvidence.rebind("starfarer_obf.jar", PRODUCTION_OWNER, prodOverlay, prodSites);
        for (var row : prodRebind) {
            if (row.method().equals(PRODUCTION_SOURCE_METHOD) && (row.before() == 14 || row.before() == 15)) {
                assertEquals(-1, row.after());
            } else {
                assertEquals(row.before(), row.after(), "ordinal drifted at " + row);
            }
        }
        assertThrows(IllegalArgumentException.class, () -> applyProductionRow(prodMap, prodStock, prodOverlay));

        var tipStock = read(Path.of(stockObf), tipMap);
        var tipOverlay = read(Path.of(System.getProperty("classSuffix.overlayObf", stockObf)), tipMap);
        var tipSites = OrdinarySiteEvidence.capture(tipOverlay);
        applyTooltipTitle(tipMap, tipStock, tipOverlay);
        BytecodeVerifier.verify(bytes(tipOverlay));
        assertEquals(tipStock.methods.size(), tipOverlay.methods.size());
        var tipMethod = tipMap.method(tipOverlay, TOOLTIP_METHOD, TOOLTIP_DESC);
        DisplayShadowMain.requireStockShape(tipMap.method(tipStock, TOOLTIP_METHOD, TOOLTIP_DESC),
                tipMethod, TOOLTIP_OPS);
        var patched = ops(tipMethod);
        for (int at : List.of(77, 129)) {
            assertEquals(SPACE_SUFFIX, ((LdcInsnNode) patched.get(at)).cst);
            assertEquals(TITLE_REPLACEMENT, ((LdcInsnNode) patched.get(at + 1)).cst);
            assertEquals(DASH_SUFFIX, ((LdcInsnNode) patched.get(at + 5)).cst);
            assertEquals(TITLE_REPLACEMENT, ((LdcInsnNode) patched.get(at + 6)).cst);
        }
        assertThrows(IllegalArgumentException.class, () -> applyTooltipTitle(tipMap, tipStock, tipOverlay));
        var tipRebind = OrdinarySiteEvidence.rebind("starfarer_obf.jar", TOOLTIP_OWNER, tipOverlay, tipSites);
        for (var row : tipRebind) {
            if (row.method().equals(TOOLTIP_SOURCE_METHOD)
                    && List.of(77, 78, 82, 83, 129, 130, 134, 135).contains(row.before())) {
                assertEquals(-1, row.after());
            } else {
                assertEquals(row.before(), row.after(), "ordinal drifted at " + row);
            }
        }
        // The title passes must not consume either downstream story-point field read.
        for (int at : List.of(621, 647)) {
            assertEquals("STORY", assertInstanceOf(FieldInsnNode.class, patched.get(at)).name);
        }

        // Reject drifted control literal without partial edits.
        var badProd = read(Path.of(stockObf), prodMap);
        ((LdcInsnNode) ops(prodMap.method(badProd, PRODUCTION_METHOD, PRODUCTION_DESC)).get(14)).cst = "-级";
        byte[] badProdBefore = bytes(badProd);
        assertThrows(IllegalArgumentException.class, () -> applyProductionRow(prodMap, prodStock, badProd));
        assertArrayEquals(badProdBefore, bytes(badProd));

        var badTip = read(Path.of(stockObf), tipMap);
        ((LdcInsnNode) ops(tipMap.method(badTip, TOOLTIP_METHOD, TOOLTIP_DESC)).get(134)).cst = "-级";
        byte[] badTipBefore = bytes(badTip);
        assertThrows(IllegalArgumentException.class, () -> applyTooltipTitle(tipMap, tipStock, badTip));
        assertArrayEquals(badTipBefore, bytes(badTip));
    }

    private static ClassNode read(Path jar, DisplayShadowMain.ResolvedClass map) throws Exception {
        try (var zip = new ZipFile(jar.toFile())) {
            var entry = zip.getEntry(map.entry());
            assertNotNull(entry, () -> jar + " lacks " + map.entry());
            try (var in = zip.getInputStream(entry)) {
                return DisplayShadowMain.parse(new ClassReader(in));
            }
        }
    }

    private static byte[] bytes(ClassNode n) {
        var writer = new ClassWriter(0);
        n.accept(writer);
        return writer.toByteArray();
    }
}
