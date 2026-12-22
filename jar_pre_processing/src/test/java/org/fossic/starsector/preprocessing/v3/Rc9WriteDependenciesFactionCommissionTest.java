package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.JarWorkspace.API_JAR;
import static org.fossic.starsector.preprocessing.JarWorkspace.OBF_JAR;
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.objectweb.asm.Opcodes.ACC_PUBLIC;
import static org.objectweb.asm.Opcodes.ARETURN;
import static org.objectweb.asm.Opcodes.POP;
import static org.objectweb.asm.Opcodes.RETURN;
import static org.objectweb.asm.Opcodes.V17;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Base64;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;
import java.util.zip.ZipOutputStream;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.LdcInsnNode;

final class Rc9WriteDependenciesFactionCommissionTest {
    private static final String CLASS_NAME = "fixture/FactionCommissionIntel";
    private static final String MAP = """
            tiny\t2\t0\tobf\tintermediary
            c\tfixture/FactionCommissionIntel\tclass_212
            \tm\t()Ljava/lang/String;\tgetName\tmethod_500
            \tm\t(I)V\treportEconomyTick\tmethod_501
            """;

    private record Row(String id, String method, String desc, int ordinal, String original, String translated) {
        String key() { return API_JAR + "#" + id; }

        String line() {
            return String.join("\t", key(), "class_212", method, desc, Integer.toString(ordinal),
                    encode(original), encode(translated));
        }
    }

    // Minimal fixture class mirrors RC10's shared CP entries: " Commission" (getName + reportEconomyTick)
    // and three " - Annulled" LDCs inside getName().
    private static final List<Row> ALL_SIX = List.of(
            new Row("001996", "method_500", "()Ljava/lang/String;", 0, " Commission", " 雇佣协议"),
            new Row("001997", "method_500", "()Ljava/lang/String;", 2, " - Annulled", " - 已废除"),
            new Row("001998", "method_500", "()Ljava/lang/String;", 4, " - Annulled", " - 已废除"),
            new Row("001999", "method_500", "()Ljava/lang/String;", 6, " - Resigned", " - 已解除"),
            new Row("002000", "method_500", "()Ljava/lang/String;", 8, " - Accepted", " - 已接受"),
            new Row("007472", "method_500", "()Ljava/lang/String;", 10, " - Annulled", " - 已废除"));

    @TempDir Path temp;

    @Test
    void acceptsCompleteSixBranchSetAndEmptyPlan() throws Exception {
        prepare(ALL_SIX);
        assertDoesNotThrow(this::validate);
        assertDoesNotThrow(() -> Rc9WriteDependencies.requireStandalone(
                OrdinaryShadowMain.readManifest(tiny(), manifest(API_JAR), API_JAR)));

        prepare(List.of());
        assertDoesNotThrow(this::validate);
    }

    @Test
    void rejectsEveryMissingBranchBeforeCreatingBuildStage() throws Exception {
        for (int i = 0; i < ALL_SIX.size(); i++) {
            int dropped = i;
            var partial = ALL_SIX.stream().filter(r -> !r.equals(ALL_SIX.get(dropped))).toList();
            prepare(partial);
            var output = temp.resolve("release-" + i);
            var absent = temp.resolve("not-needed");
            var error = assertThrows(IllegalArgumentException.class,
                    () -> Rc9BuildMain.run(absent, absent, tiny(), tiny(), temp, output));
            assertTrue(error.getMessage().contains("faction-commission-name"));
            assertTrue(error.getMessage().contains(ALL_SIX.get(dropped).key()));
            assertFalse(Files.exists(output));
            try (var names = Files.list(temp)) {
                assertTrue(names.noneMatch(p -> p.getFileName().toString().startsWith("rc9-v3-")));
            }
            var standalone = assertThrows(IllegalArgumentException.class,
                    () -> Rc9WriteDependencies.requireStandalone(
                            OrdinaryShadowMain.readManifest(tiny(), manifest(API_JAR), API_JAR)));
            assertTrue(standalone.getMessage().contains(ALL_SIX.get(dropped).key()));
        }
    }

    @Test
    void rejectsNoLeadingAsciiSpaceAndNonBreakingSpaceVariants() throws Exception {
        Map<String, List<String>> invalidById = Map.of(
                "001996", List.of("雇佣协议", "\u00a0雇佣协议"),
                "001997", List.of("- 已废除", "已废除", "\u00a0- 已废除"),
                "001998", List.of("- 已废除", "已废除", "\u00a0- 已废除"),
                "001999", List.of("- 已解除", "已解除", "\u00a0- 已解除"),
                "002000", List.of("- 已接受", "已接受", "\u00a0- 已接受"),
                "007472", List.of("- 已废除", "已废除", "\u00a0- 已废除"));
        for (var entry : invalidById.entrySet()) {
            for (var badText : entry.getValue()) {
                var rows = ALL_SIX.stream()
                        .map(r -> r.id().equals(entry.getKey())
                                ? new Row(r.id(), r.method(), r.desc(), r.ordinal(), r.original(), badText)
                                : r)
                        .toList();
                prepare(rows);
                var error = assertThrows(IllegalArgumentException.class, this::validate);
                assertTrue(error.getMessage().contains("leading ASCII space"), error.getMessage());
                assertTrue(error.getMessage().contains(API_JAR + "#" + entry.getKey()));
                assertThrows(IllegalArgumentException.class, () -> Rc9WriteDependencies.requireStandalone(
                        OrdinaryShadowMain.readManifest(tiny(), manifest(API_JAR), API_JAR)));
            }
        }
        // Whitespace-only translation is also rejected before write.
        var blankRows = ALL_SIX.stream()
                .map(r -> r.id().equals("001996")
                        ? new Row(r.id(), r.method(), r.desc(), r.ordinal(), r.original(), " ")
                        : r)
                .toList();
        prepare(blankRows);
        var blankErr = assertThrows(IllegalArgumentException.class, this::validate);
        assertTrue(blankErr.getMessage().contains("missing or blank member"));
    }

    @Test
    void writesSharedAnnulledAndCommissionLiteralsIndependentlyByInstructionOrdinal() throws Exception {
        var patchedDir = Files.createDirectory(temp.resolve("patched"));
        var inputJar = writeFixtureJar(patchedDir.resolve(API_JAR));

        // Write ONLY one of the three " - Annulled" ordinals (ordinal 2) directly via OrdinaryShadowMain.apply,
        // bypassing group completeness check to prove ASM rewrites per instruction slot rather than mutating CP.
        var singleAnnulled = List.of(
                new Row("001997", "method_500", "()Ljava/lang/String;", 2, " - Annulled", " - 已废除[ONLY_2]"));
        prepare(singleAnnulled);
        var plan = OrdinaryShadowMain.readManifest(tiny(), manifest(API_JAR), API_JAR);
        var outDir = Files.createDirectory(temp.resolve("out-single"));
        var outJar = outDir.resolve(API_JAR);
        assertEquals(1, OrdinaryShadowMain.apply(inputJar, plan, outJar));

        var ldcBefore = readLdcValues(inputJar);
        var ldcAfter = readLdcValues(outJar);
        assertEquals(" Commission", ldcAfter.get("getName#0"));
        assertEquals(" - 已废除[ONLY_2]", ldcAfter.get("getName#2"));
        assertEquals(" - Annulled", ldcAfter.get("getName#4"));
        assertEquals(" - Annulled", ldcAfter.get("getName#10"));
        assertEquals(" Commission", ldcAfter.get("reportEconomyTick#0"));
        assertNotEquals(ldcBefore.get("getName#2"), ldcAfter.get("getName#2"));

        // Verify CP mis-anchoring failures: duplicate site ordinal, wrong instruction ordinal, and method/expected drift.
        var duplicateSite = new ArrayList<>(ALL_SIX);
        duplicateSite.set(5, new Row("007472", "method_500", "()Ljava/lang/String;", 2, " - Annulled", " - 已废除"));
        prepare(duplicateSite);
        var dupError = assertThrows(IllegalArgumentException.class,
                () -> OrdinaryShadowMain.readManifest(tiny(), manifest(API_JAR), API_JAR));
        assertTrue(dupError.getMessage().contains("duplicate resolved write site"));

        var wrongOrdinal = new ArrayList<>(ALL_SIX);
        wrongOrdinal.set(1, new Row("001997", "method_500", "()Ljava/lang/String;", 1, " - Annulled", " - 已废除"));
        prepare(wrongOrdinal);
        var wrongOrdPlan = OrdinaryShadowMain.readManifest(tiny(), manifest(API_JAR), API_JAR);
        var misAnchorDir = Files.createDirectory(temp.resolve("out-misanchor"));
        var driftError = assertThrows(IllegalArgumentException.class,
                () -> OrdinaryShadowMain.apply(inputJar, wrongOrdPlan, misAnchorDir.resolve(API_JAR)));
        assertTrue(driftError.getMessage().contains("String LDC or expected original drift"));

        var crossMethodDrift = new ArrayList<>(ALL_SIX);
        crossMethodDrift.set(0, new Row("001996", "method_500", "()Ljava/lang/String;", 0, " - Resigned", " 雇佣协议"));
        prepare(crossMethodDrift);
        var sourceDriftErr = assertThrows(IllegalArgumentException.class, this::validate);
        assertTrue(sourceDriftErr.getMessage().contains("expected source drift"), sourceDriftErr.getMessage());
    }

    private static Path writeFixtureJar(Path destination) throws Exception {
        var cw = new ClassWriter(0);
        cw.visit(V17, ACC_PUBLIC, CLASS_NAME, null, "java/lang/Object", null);

        var getName = cw.visitMethod(ACC_PUBLIC, "getName", "()Ljava/lang/String;", null, null);
        getName.visitCode();
        getName.visitLdcInsn(" Commission");   // ord 0
        getName.visitInsn(POP);                // ord 1
        getName.visitLdcInsn(" - Annulled");   // ord 2
        getName.visitInsn(POP);                // ord 3
        getName.visitLdcInsn(" - Annulled");   // ord 4
        getName.visitInsn(POP);                // ord 5
        getName.visitLdcInsn(" - Resigned");   // ord 6
        getName.visitInsn(POP);                // ord 7
        getName.visitLdcInsn(" - Accepted");   // ord 8
        getName.visitInsn(POP);                // ord 9
        getName.visitLdcInsn(" - Annulled");   // ord 10
        getName.visitInsn(ARETURN);            // ord 11
        getName.visitMaxs(1, 1);
        getName.visitEnd();

        var tick = cw.visitMethod(ACC_PUBLIC, "reportEconomyTick", "(I)V", null, null);
        tick.visitCode();
        tick.visitLdcInsn(" Commission");      // ord 0 (shares CP entry with getName#0)
        tick.visitInsn(POP);                   // ord 1
        tick.visitInsn(RETURN);                // ord 2
        tick.visitMaxs(1, 2);
        tick.visitEnd();

        cw.visitEnd();
        try (var zos = new ZipOutputStream(Files.newOutputStream(destination))) {
            zos.putNextEntry(new ZipEntry(CLASS_NAME + ".class"));
            zos.write(cw.toByteArray());
            zos.closeEntry();
        }
        return destination;
    }

    private static Map<String, Object> readLdcValues(Path jarPath) throws Exception {
        var result = new HashMap<String, Object>();
        try (var zf = new ZipFile(jarPath.toFile())) {
            var bytes = zf.getInputStream(zf.getEntry(CLASS_NAME + ".class")).readAllBytes();
            var cn = new ClassNode();
            new ClassReader(bytes).accept(cn, 0);
            for (var mn : cn.methods) {
                int ord = 0;
                for (var op : mn.instructions) {
                    if (op.getOpcode() < 0) continue;
                    if (op instanceof LdcInsnNode ldc) result.put(mn.name + "#" + ord, ldc.cst);
                    ord++;
                }
            }
        }
        return result;
    }

    private void prepare(List<Row> apiRows) throws Exception {
        Files.writeString(tiny(), MAP);
        Files.write(manifest(API_JAR), apiRows.stream().map(Row::line).toList());
        Files.writeString(manifest(OBF_JAR), "");
    }

    private void validate() throws Exception {
        Rc9WriteDependencies.validate(OrdinaryShadowMain.readManifest(tiny(), manifest(API_JAR), API_JAR),
                OrdinaryShadowMain.readManifest(tiny(), manifest(OBF_JAR), OBF_JAR));
    }

    private Path tiny() { return temp.resolve("map.tiny"); }
    private Path manifest(String jar) { return temp.resolve(jar + ".writes.tsv"); }

    private static String encode(String text) {
        return Base64.getEncoder().encodeToString(text.getBytes(StandardCharsets.UTF_8));
    }
}
