package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.BackgroundShipTitleDisplayPatch.*;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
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
import org.objectweb.asm.tree.LdcInsnNode;

class BackgroundShipTitleDisplayPatchTest {
    @Test
    void staleHelpersCannotBeOrdinarySites() {
        assertThrows(IllegalArgumentException.class, () ->
                checkOrdinaryBinding("alias", SAVE_SOURCE, WRAP_DASH_HELPER, "()V", 0));
        assertThrows(IllegalArgumentException.class, () ->
                checkOrdinaryBinding("alias", COMBAT_OWNER, WRAP_CORE_HELPER, "()V", 0));
    }

    @Test
    void wrapsOnceAndPreservesTheEntireHullAndVariant() {
        assertEquals("鞭笞者-级\n护卫舰", wrap("鞭笞者-级 护卫舰"));
        assertEquals("水牛 (D) 级\n货舰", wrap("水牛 (D) 级 货舰"));
        assertEquals("Lasher-class\nFrigate", wrap("Lasher-class Frigate"));
        assertEquals("Buffalo (D) class\nFreighter", wrap("Buffalo (D) class Freighter"));
        assertEquals("$1\\E[.*]-级\n$2\\", wrap("$1\\E[.*]-级 $2\\"));
        for (var name : List.of("X 级 Y-class Z", "X-class Y 级 Z", " class X-级 Y", "$1\\E[.*]", "级", "class")) {
            assertEquals("锤头-级\n" + name, wrap("锤头-级 " + name));
            assertEquals("Buffalo (D) class\n" + name, wrap("Buffalo (D) class " + name));
        }
        for (var title : List.of("水牛 级", "水牛 级联舰", "X-classic", "星堡", "Orbital Station", "")) {
            assertEquals(title, wrap(title));
        }
    }

    private static String wrap(String title) {
        return title.replaceAll(DASH_SUFFIX, WRAP_REPLACEMENT).replaceAll(SPACE_SUFFIX, WRAP_REPLACEMENT);
    }

    @Test
    void reservedControlKeysAndSitesAreRejected() {
        for (String key : List.of(
                "starfarer_obf.jar#001103", "starfarer_obf.jar#001104",
                "starfarer_obf.jar#001105", "starfarer_obf.jar#001106",
                "starfarer_obf.jar#002553", "starfarer_obf.jar#002554",
                "starfarer_obf.jar#002555", "starfarer_obf.jar#002556")) {
            assertThrows(IllegalArgumentException.class,
                    () -> checkOrdinaryBinding(key, "other", "other", "()V", 0));
        }
        assertThrows(IllegalArgumentException.class,
                () -> checkOrdinaryBinding("starfarer_obf.jar#099999", SAVE_OWNER, "<init>", SAVE_DESC, 507));
        assertThrows(IllegalArgumentException.class,
                () -> checkOrdinaryBinding("starfarer_obf.jar#099999", COMBAT_OWNER, "<init>", COMBAT_DESC, 368));
        assertDoesNotThrow(
                () -> checkOrdinaryBinding("starfarer_obf.jar#001102", SAVE_OWNER, "<init>", SAVE_DESC, 110));
    }

    @Test
    void pinnedRc10ZeroOrdinalDriftAndFailClosedVerification() throws Exception {
        String stockObf = System.getProperty("classSuffix.stockObf");
        String tinyPath = System.getProperty("classSuffix.tiny");
        assumeTrue(stockObf != null && tinyPath != null, "set classSuffix.stockObf and classSuffix.tiny");

        var symbols = DisplayShadowMain.Symbols.load(Path.of(tinyPath));
        var saveMap = symbols.owner(SAVE_OWNER);
        var combatMap = symbols.owner(COMBAT_OWNER);

        var saveStock = read(Path.of(stockObf), saveMap);
        var saveOverlay = read(Path.of(stockObf), saveMap);
        var saveSites = OrdinarySiteEvidence.capture(saveOverlay);
        applySaveBackground(saveMap, saveStock, saveOverlay);
        BytecodeVerifier.verify(bytes(saveOverlay));
        assertWrap(saveStock, saveOverlay, SAVE_DESC, SAVE_OPS, SAVE_START + 4);
        assertThrows(IllegalArgumentException.class, () -> applySaveBackground(saveMap, saveStock, saveOverlay));
        var saveRebind = OrdinarySiteEvidence.rebind("starfarer_obf.jar", SAVE_OWNER, saveOverlay, saveSites);
        for (var row : saveRebind) {
            if (row.method().equals("<init>") && List.of(507, 508, 512, 513).contains(row.before())) {
                assertEquals(-1, row.after());
            } else {
                assertEquals(row.before(), row.after(), "ordinal drifted at " + row);
            }
        }

        var combatStock = read(Path.of(stockObf), combatMap);
        var combatOverlay = read(Path.of(stockObf), combatMap);
        var combatSites = OrdinarySiteEvidence.capture(combatOverlay);
        applyCombatBackground(combatMap, combatStock, combatOverlay);
        BytecodeVerifier.verify(bytes(combatOverlay));
        assertWrap(combatStock, combatOverlay, COMBAT_DESC, COMBAT_OPS, COMBAT_START + 4);
        assertThrows(IllegalArgumentException.class, () -> applyCombatBackground(combatMap, combatStock, combatOverlay));
        var combatRebind = OrdinarySiteEvidence.rebind("starfarer_obf.jar", COMBAT_OWNER, combatOverlay, combatSites);
        for (var row : combatRebind) {
            if (row.method().equals("<init>") && List.of(362, 363, 367, 368).contains(row.before())) {
                assertEquals(-1, row.after());
            } else {
                assertEquals(row.before(), row.after(), "ordinal drifted at " + row);
            }
        }

        // Reject drifted control literal without partial edits.
        var badCombat = read(Path.of(stockObf), combatMap);
        var init = badCombat.methods.stream().filter(m -> m.name.equals("<init>")).findFirst().orElseThrow();
        ((LdcInsnNode) ops(init).get(368)).cst = "级\n";
        byte[] before = bytes(badCombat);
        assertThrows(IllegalArgumentException.class, () -> applyCombatBackground(combatMap, combatStock, badCombat));
        assertArrayEquals(before, bytes(badCombat));
    }

    private static void assertWrap(ClassNode stock, ClassNode overlay, String desc, int count, int at) {
        assertEquals(stock.methods.size(), overlay.methods.size());
        var original = stock.methods.stream().filter(m -> "<init>".equals(m.name) && desc.equals(m.desc))
                .findFirst().orElseThrow();
        var patched = overlay.methods.stream().filter(m -> "<init>".equals(m.name) && desc.equals(m.desc))
                .findFirst().orElseThrow();
        DisplayShadowMain.requireStockShape(original, patched, count);
        var code = ops(patched);
        assertEquals(DASH_SUFFIX, ((LdcInsnNode) code.get(at)).cst);
        assertEquals(WRAP_REPLACEMENT, ((LdcInsnNode) code.get(at + 1)).cst);
        assertEquals(SPACE_SUFFIX, ((LdcInsnNode) code.get(at + 5)).cst);
        assertEquals(WRAP_REPLACEMENT, ((LdcInsnNode) code.get(at + 6)).cst);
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
