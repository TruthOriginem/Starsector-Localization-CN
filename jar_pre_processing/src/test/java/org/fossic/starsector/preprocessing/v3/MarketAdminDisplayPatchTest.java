package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.MarketAdminDisplayPatch.*;
import static org.junit.jupiter.api.Assertions.*;
import static org.junit.jupiter.api.Assumptions.assumeTrue;
import static org.objectweb.asm.Opcodes.*;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import java.util.zip.ZipFile;
import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;

class MarketAdminDisplayPatchTest {
    private static final String API = "starfarer.api.jar", OBF = "starfarer_obf.jar";
    @TempDir Path temp;

    @Test
    void reservedKeysAndBothNamesOfTheClosedSitesAreProtected() {
        for (String key : List.of(API + "#001369", API + "#001370", OBF + "#001474", OBF + "#001475")) {
            assertThrows(IllegalArgumentException.class, () -> checkOrdinaryBinding(key, "other", "other", "()V", 1));
        }
        reserved(PRODUCER_OWNER, PRODUCER_METHOD, BASE, "updateSupplyAndDemandModifiers", "()V", 20, 23, 35, 38);
        reserved(FUEL_OWNER, FUEL_METHOD, FUEL, "apply", "()V", 13, 16, 23, 27, 33, 43, 54);
        reserved(COMMODITY_OWNER, COMMODITY_METHOD, COMMODITY, "createImpl", DISPLAY_DESC,
                387, 399, 403, 411, 416, 423, 453, 457, 472, 477, 484);
        reserved(MARKET_OWNER, MARKET_METHOD, MARKET, "createImpl", DISPLAY_DESC, 426, 431, 441);
        checkOrdinaryBinding(OBF + "#001473", COMMODITY_OWNER, COMMODITY_METHOD, DISPLAY_DESC, 330);
        checkOrdinaryBinding(OBF + "#001476", COMMODITY, "createImpl", DISPLAY_DESC, 547);
        checkOrdinaryBinding(OBF + "#000586", MARKET, "createImpl", DISPLAY_DESC, 515);
    }

    private static void reserved(String owner, String method, String source, String name, String desc, int... sites) {
        for (int at : sites) {
            assertThrows(IllegalArgumentException.class, () -> checkOrdinaryBinding("alias", owner, method, desc, at));
            assertThrows(IllegalArgumentException.class, () -> checkOrdinaryBinding("alias", source, name, desc, at));
        }
    }

    @Test
    void ordinaryPlanRejectsReboundKeysAndAliasedFuelEvenWithChineseExpectedText() throws Exception {
        Path tiny = temp.resolve("alias.tiny"), rows = temp.resolve("writes.tsv");
        Files.writeString(tiny, "tiny\t2\t0\tobf\tintermediary\nc\t" + FUEL + "\tother\n\tm\t()V\tapply\talias\n",
                StandardCharsets.UTF_8);
        for (String slot : List.of("001369\tother\talias\t()V\t65", "099999\tother\talias\t()V\t16")) {
            Files.writeString(rows, API + "#" + slot + "\t566h55CG5ZGY\tWA==\n", StandardCharsets.UTF_8);
            var failure = assertThrows(IllegalArgumentException.class, () -> OrdinaryShadowMain.readManifest(tiny, rows, API));
            assertTrue(failure.getMessage().contains("reserved administrator input"), failure.getMessage());
        }
    }

    @Test
    void eitherLocalizedPredicateIsRejectedBeforeEditing() {
        for (int changed = 0; changed < 2; changed++) {
            var method = new MethodNode();
            for (int i = 0; i < 2; i++) {
                method.instructions.add(new LdcInsnNode(i == changed ? CHINESE : ENGLISH));
                method.instructions.add(new MethodInsnNode(INVOKEVIRTUAL, "java/lang/String", "startsWith", "(" + TEXT + ")Z", false));
            }
            var failure = assertThrows(IllegalArgumentException.class, () -> commoditySites(method, false));
            assertTrue(failure.getMessage().contains("predicate value drift"));
            assertEquals(4, method.instructions.size());
        }
    }

    @Test
    void realRc10ChangesOnlyFiveLiteralsAndKeepsTheCodexProducerComposable() throws Exception {
        String stock = System.getProperty("marketAdmin.stockDir");
        assumeTrue(stock != null, "set -DmarketAdmin.stockDir to the RC10 starsector-core directory");
        var maps = Path.of("../data/mappings/jar/tiny/0.98.5a-RC10/windows/display");
        var api = DisplayShadowMain.Symbols.load(maps.resolve(API + ".tiny"));
        var obf = DisplayShadowMain.Symbols.load(maps.resolve(OBF + ".tiny"));
        verify(Path.of(stock, API), api.owner(PRODUCER_OWNER), PRODUCER_METHOD, "()V",
                MarketAdminDisplayPatch::producers, Map.of(23, CHINESE, 38, CHINESE), 20, 23, 35, 38);
        verify(Path.of(stock, API), api.owner(FUEL_OWNER), FUEL_METHOD, "()V",
                MarketAdminDisplayPatch::fuel, Map.of(16, CHINESE), 13, 16, 23, 27, 33, 43, 54);
        verify(Path.of(stock, OBF), obf.owner(MARKET_OWNER), MARKET_METHOD, DISPLAY_DESC,
                MarketAdminDisplayPatch::market, Map.of(), 426, 431, 441);
        verify(Path.of(stock, OBF), obf.owner(COMMODITY_OWNER), COMMODITY_METHOD, DISPLAY_DESC,
                (map, before, after) -> {
                    MarketAdminDisplayPatch.commodity(map, before, after);
                    CodexTooltipDisplayPatch.localizeProducer(map, before, after);
                }, Map.of(109, "按 %s 显示图例", 112, "按 %s 返回", 403, CHINESE, 457, CHINESE),
                387, 399, 403, 411, 416, 423, 453, 457, 472, 477, 484);
    }

    private static void verify(Path jar, DisplayShadowMain.ResolvedClass map, String method, String desc,
                               DisplayShadowMain.Edit edit, Map<Integer, String> changes, int... protectedSites) throws Exception {
        ClassReader reader;
        try (var zip = new ZipFile(jar.toFile()); var in = zip.getInputStream(zip.getEntry(map.entry()))) {
            reader = new ClassReader(in);
        }
        var stock = DisplayShadowMain.parse(reader);
        var target = DisplayShadowMain.parse(reader);
        var snapshot = OrdinarySiteEvidence.capture(target);
        var original = ops(map.method(stock, method, desc));
        edit.apply(map, stock, target);
        var code = ops(map.method(target, method, desc));
        BytecodeVerifier.verify(bytes(target));
        var delta = OrdinarySiteEvidence.rebind(jar.getFileName().toString(), map.intermediary(), target, snapshot);
        for (var row : delta) {
            boolean changed = row.method().equals(map.method(stock, method, desc).name)
                    && row.descriptor().equals(desc) && changes.containsKey(row.before());
            assertEquals(changed ? -1 : row.before(), row.after());
        }
        changes.forEach((at, text) -> {
            var ldc = (LdcInsnNode) code.get(at);
            assertEquals(text, ldc.cst);
            ldc.cst = ((LdcInsnNode) original.get(at)).cst;
        });
        assertArrayEquals(bytes(stock), bytes(target), "non-LDC change to " + map.entry());
        for (int at : protectedSites) {
            var bad = DisplayShadowMain.parse(reader);
            ((LdcInsnNode) ops(map.method(bad, method, desc)).get(at)).cst = CHINESE;
            byte[] before = bytes(bad);
            assertThrows(IllegalArgumentException.class, () -> edit.apply(map, stock, bad), map.entry() + "@" + at);
            assertArrayEquals(before, bytes(bad), "partial edit on rejection");
        }
    }

    private static byte[] bytes(ClassNode node) {
        var writer = new ClassWriter(0);
        node.accept(writer);
        return writer.toByteArray();
    }
}
