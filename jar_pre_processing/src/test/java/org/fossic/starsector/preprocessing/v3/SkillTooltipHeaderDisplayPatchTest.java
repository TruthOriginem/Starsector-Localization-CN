package org.fossic.starsector.preprocessing.v3;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Base64;
import java.util.List;
import java.util.Map;
import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;

class SkillTooltipHeaderDisplayPatchTest {
    private static final String JAR = "starfarer_obf.jar";
    private static final Path TINY = Path.of("../data/mappings/jar/tiny", "0.98.5a-RC10", "windows", "display", JAR + ".tiny");

    @TempDir Path temp;

    @Test
    void reservesAllFiveSkillHeaderAndControlKeysAndOrdinals() throws Exception {
        for (String id : List.of("004715", "004716", "004717", "004726", "004729")) {
            assertReserved(id, 336);
        }
        for (int ordinal : List.of(550, 561, 564, 1394, 1559)) {
            assertReserved("099999", ordinal);
            assertDirectRejected("099999", SkillTooltipHeaderDisplayPatch.SOURCE, "createImpl", "(Z)V", ordinal);
        }
    }

    @Test
    void rejectsOrdinaryWritesEvenWhenTinyRenamesCreateImpl() throws Exception {
        var tiny = Files.writeString(temp.resolve("alias.tiny"), String.join("\n",
                "tiny\t2\t0\tobf\tintermediary",
                "c\t" + SkillTooltipHeaderDisplayPatch.SOURCE + "\tshadow/renamed",
                "\tm\t(Z)V\tcreateImpl\talias") + "\n", StandardCharsets.UTF_8);
        for (int ordinal : List.of(550, 561, 564, 1394, 1559)) {
            var manifest = Files.writeString(temp.resolve("alias.tsv"),
                    rowFor(JAR + "#099999", "shadow/renamed", "alias", "(Z)V", ordinal, "。", "！") + "\n",
                    StandardCharsets.UTF_8);
            var error = assertThrows(IllegalArgumentException.class,
                    () -> OrdinaryShadowMain.readManifest(tiny, manifest, JAR));
            assertTrue(error.getMessage().contains("display/control-owned"), error.getMessage());
        }
    }

    @Test
    void stockTooltipOnlyChangesTheFiveReviewedConstants() throws Exception {
        String core = System.getProperty("skillPeriod.stock");
        org.junit.jupiter.api.Assumptions.assumeTrue(core != null);
        var map = DisplayShadowMain.Symbols.load(TINY).owner(SkillTooltipHeaderDisplayPatch.OWNER);
        try (var zip = new java.util.zip.ZipFile(Path.of(core, JAR).toFile());
                var source = zip.getInputStream(zip.getEntry(map.entry()))) {
            var reader = new org.objectweb.asm.ClassReader(source);
            var stock = DisplayShadowMain.parse(reader);
            var overlay = DisplayShadowMain.parse(reader);
            SkillTooltipHeaderDisplayPatch.apply(map, stock, overlay);
            var writer = new ClassWriter(0);
            overlay.accept(writer);
            BytecodeVerifier.verify(writer.toByteArray());
            var target = map.method(overlay, "method_000863", "(Z)V");
            var ops = DisplayShadowMain.ops(target);
            var original = map.method(stock, "method_000863", "(Z)V");
            DisplayShadowMain.requireStockShape(original, target, 2948);
            assertEquals(stock.methods.size(), overlay.methods.size());
            var before = DisplayShadowMain.ops(original);
            var expected = Map.of(550, "等级 ", 561, "精通", 564, "精通", 1394, "。", 1559, "。");
            for (int i = 0; i < ops.size(); i++) {
                if (before.get(i) instanceof LdcInsnNode literal) {
                    assertEquals(expected.containsKey(i) ? expected.get(i) : literal.cst,
                            ((LdcInsnNode) ops.get(i)).cst, "literal @" + i);
                }
            }
            for (int i : List.of(1394, 1559)) {
                assertEquals("endsWith", ((MethodInsnNode) ops.get(i + 1)).name);
                assertEquals("substring", ((MethodInsnNode) ops.get(i + 9)).name);
            }
            for (int at : expected.keySet()) {
                var bad = DisplayShadowMain.parse(reader);
                var badCode = DisplayShadowMain.ops(map.method(bad, "method_000863", "(Z)V"));
                ((LdcInsnNode) badCode.get(at)).cst = "漂移";
                assertThrows(IllegalArgumentException.class, () -> SkillTooltipHeaderDisplayPatch.apply(map, stock, bad));
                for (int site : expected.keySet()) {
                    assertEquals(site == at ? "漂移" : ((LdcInsnNode) before.get(site)).cst,
                            ((LdcInsnNode) badCode.get(site)).cst);
                }
            }
        }
    }

    @Test
    void permitsMigratedOrdinarySkillTooltipBindingsAtPostDisplayOrdinals() throws Exception {
        var rows = new StringBuilder();
        for (var entry : Map.of(
                "004713", 336,
                "004714", 354,
                "004724", 1241,
                "004725", 1250,
                "004727", 1487,
                "004728", 1496,
                "004740", 2581,
                "004741", 2741,
                "004742", 2758,
                "004743", 2780).entrySet()) {
            rows.append(row(entry.getKey(), entry.getValue(), "src", "dst")).append('\n');
        }
        var manifest = Files.writeString(temp.resolve("ordinary.tsv"), rows.toString(), StandardCharsets.UTF_8);
        var plan = OrdinaryShadowMain.readManifest(TINY, manifest, JAR);
        for (String id : List.of("004713", "004714", "004724", "004725", "004727",
                "004728", "004740", "004741", "004742", "004743")) {
            assertEquals(new OrdinaryShadowMain.LiteralChange("src", "dst"), plan.change(JAR + "#" + id));
        }
    }

    private void assertReserved(String id, int ordinal) throws Exception {
        var manifest = Files.writeString(temp.resolve(id + "-" + ordinal + ".tsv"),
                row(id, ordinal, "Level ", "等级 ") + "\n", StandardCharsets.UTF_8);
        var error = assertThrows(IllegalArgumentException.class,
                () -> OrdinaryShadowMain.readManifest(TINY, manifest, JAR));
        assertTrue(error.getMessage().contains("display/control-owned"), error.getMessage());
    }

    private static void assertDirectRejected(String id, String owner, String method, String desc, int ordinal) {
        var error = assertThrows(IllegalArgumentException.class,
                () -> SkillTooltipHeaderDisplayPatch.checkOrdinaryBinding(JAR + "#" + id, owner, method, desc, ordinal));
        assertTrue(error.getMessage().contains("display/control-owned"), error.getMessage());
    }

    private static String row(String id, int ordinal, String expected, String translated) {
        return rowFor(JAR + "#" + id, SkillTooltipHeaderDisplayPatch.OWNER, "method_000863", "(Z)V",
                ordinal, expected, translated);
    }

    private static String rowFor(String key, String owner, String method, String desc, int ordinal,
                                 String expected, String translated) {
        var encoder = Base64.getEncoder();
        return String.join("\t",
                key,
                owner,
                method,
                desc,
                Integer.toString(ordinal),
                encoder.encodeToString(expected.getBytes(StandardCharsets.UTF_8)),
                encoder.encodeToString(translated.getBytes(StandardCharsets.UTF_8)));
    }
}
