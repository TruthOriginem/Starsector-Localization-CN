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
import static org.objectweb.asm.Opcodes.ACONST_NULL;
import static org.objectweb.asm.Opcodes.ARETURN;
import static org.objectweb.asm.Opcodes.POP;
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

final class Rc9WriteDependenciesCoreRuleHonorificTest {
    private static final String CLASS_NAME = "fixture/CoreRuleTokenReplacementGeneratorImpl";
    private static final String DESC = "(Ljava/lang/String;Ljava/lang/Object;Ljava/util/Map;)Ljava/util/Map;";
    private static final String MAP = """
            tiny\t2\t0\tobf\tintermediary
            c\tfixture/CoreRuleTokenReplacementGeneratorImpl\tshadow/starfarer_api/class_000053
            \tm\t(Ljava/lang/String;Ljava/lang/Object;Ljava/util/Map;)Ljava/util/Map;\tgetTokenReplacements\tmethod_000088
            """;

    private record Row(String id, int ordinal, String original, String translated) {
        String key() { return API_JAR + "#" + id; }

        String line() {
            return String.join("\t", key(), "shadow/starfarer_api/class_000053", "method_000088", DESC,
                    Integer.toString(ordinal), encode(original), encode(translated));
        }
    }

    private static final List<Row> BROTHER_PAIR = List.of(
            new Row("000492", 8, "brother", "兄弟"),
            new Row("000506", 12, "sister", "姐妹"));
    private static final List<Row> SIR_PAIR = List.of(
            new Row("000495", 10, "Sir", "先生"),
            new Row("000509", 14, "Ma'am", "女士"));
    private static final List<Row> ALL_FOUR = List.of(
            BROTHER_PAIR.get(0), SIR_PAIR.get(0), BROTHER_PAIR.get(1), SIR_PAIR.get(1));

    @TempDir Path temp;

    @Test
    void acceptsEachPairIndependentlyAllFourAndEmptyPlan() throws Exception {
        for (var plan : List.of(ALL_FOUR, BROTHER_PAIR, SIR_PAIR, List.<Row>of())) {
            prepare(plan);
            assertDoesNotThrow(this::validate);
            assertDoesNotThrow(() -> Rc9WriteDependencies.requireStandalone(
                    OrdinaryShadowMain.readManifest(tiny(), manifest(API_JAR), API_JAR)));
        }
    }

    @Test
    void rejectsEveryMissingPairMemberBeforeCreatingBuildStage() throws Exception {
        Map<String, List<Row>> byGroup = Map.of(
                "corerule-active-brother-or-sister", BROTHER_PAIR,
                "corerule-active-sir-or-madam", SIR_PAIR);
        int caseIdx = 0;
        for (var entry : byGroup.entrySet()) {
            String group = entry.getKey();
            List<Row> pair = entry.getValue();
            for (int i = 0; i < pair.size(); i++) {
                Row kept = pair.get(1 - i);
                Row dropped = pair.get(i);
                prepare(List.of(kept));
                var output = temp.resolve("release-" + caseIdx++);
                var absent = temp.resolve("not-needed");
                var error = assertThrows(IllegalArgumentException.class,
                        () -> Rc9BuildMain.run(absent, absent, tiny(), tiny(), temp, output));
                assertTrue(error.getMessage().contains(group), error.getMessage());
                assertTrue(error.getMessage().contains(dropped.key()), error.getMessage());
                assertFalse(Files.exists(output));
                try (var names = Files.list(temp)) {
                    assertTrue(names.noneMatch(p -> p.getFileName().toString().startsWith("rc9-v3-")));
                }
                var standalone = assertThrows(IllegalArgumentException.class,
                        () -> Rc9WriteDependencies.requireStandalone(
                                OrdinaryShadowMain.readManifest(tiny(), manifest(API_JAR), API_JAR)));
                assertTrue(standalone.getMessage().contains(dropped.key()));
            }
        }
    }

    @Test
    void rejectsTokenKeyWriteBlankAndExpectedSourceDrift() throws Exception {
        prepare(List.of(
                new Row("000492", 8, "brother", "$brotherOrSister"),
                BROTHER_PAIR.get(1)));
        var keyErr = assertThrows(IllegalArgumentException.class, this::validate);
        assertTrue(keyErr.getMessage().contains("must not write token key"), keyErr.getMessage());

        prepare(List.of(
                new Row("000495", 10, "Sir", " "),
                SIR_PAIR.get(1)));
        var blankErr = assertThrows(IllegalArgumentException.class, this::validate);
        assertTrue(blankErr.getMessage().contains("missing or blank member"), blankErr.getMessage());

        prepare(List.of(
                new Row("000506", 12, "Brother", "姐妹"),
                BROTHER_PAIR.get(0)));
        var driftErr = assertThrows(IllegalArgumentException.class, this::validate);
        assertTrue(driftErr.getMessage().contains("expected source drift"), driftErr.getMessage());
    }

    @Test
    void rewritesOnlyActivePersonSlotsAndPreservesSharedCpPlayerSlotsAndRejectsMisAnchors() throws Exception {
        var patchedDir = Files.createDirectory(temp.resolve("patched"));
        var inputJar = writeFixtureJar(patchedDir.resolve(API_JAR));

        prepare(ALL_FOUR);
        var plan = OrdinaryShadowMain.readManifest(tiny(), manifest(API_JAR), API_JAR);
        var outDir = Files.createDirectory(temp.resolve("out-all4"));
        var outJar = outDir.resolve(API_JAR);
        assertEquals(4, OrdinaryShadowMain.apply(inputJar, plan, outJar));

        var ldcBefore = readLdcValues(inputJar);
        var ldcAfter = readLdcValues(outJar);
        // Shared CP player slots (0, 2, 4, 6) and token key slots (16, 18) must remain untouched.
        assertEquals("brother", ldcAfter.get("ord#0"));
        assertEquals("Sir", ldcAfter.get("ord#2"));
        assertEquals("sister", ldcAfter.get("ord#4"));
        assertEquals("Ma'am", ldcAfter.get("ord#6"));
        assertEquals("$brotherOrSister", ldcAfter.get("ord#16"));
        assertEquals("$SirOrMadam", ldcAfter.get("ord#18"));
        // Active person slots (8, 10, 12, 14) must be translated.
        assertEquals("兄弟", ldcAfter.get("ord#8"));
        assertEquals("先生", ldcAfter.get("ord#10"));
        assertEquals("姐妹", ldcAfter.get("ord#12"));
        assertEquals("女士", ldcAfter.get("ord#14"));
        assertNotEquals(ldcBefore.get("ord#8"), ldcAfter.get("ord#8"));

        // Duplicate ordinal mis-anchor must fail readManifest.
        var duplicateSite = new ArrayList<>(ALL_FOUR);
        duplicateSite.set(2, new Row("000506", 8, "sister", "姐妹"));
        prepare(duplicateSite);
        var dupErr = assertThrows(IllegalArgumentException.class,
                () -> OrdinaryShadowMain.readManifest(tiny(), manifest(API_JAR), API_JAR));
        assertTrue(dupErr.getMessage().contains("duplicate resolved write site"));

        // Wrong ordinal pointing to shared player slot or non-LDC instruction must fail apply.
        var wrongOrdinal = new ArrayList<>(ALL_FOUR);
        wrongOrdinal.set(0, new Row("000492", 9, "brother", "兄弟"));
        prepare(wrongOrdinal);
        var wrongOrdPlan = OrdinaryShadowMain.readManifest(tiny(), manifest(API_JAR), API_JAR);
        var misAnchorDir = Files.createDirectory(temp.resolve("out-misanchor"));
        var driftErr = assertThrows(IllegalArgumentException.class,
                () -> OrdinaryShadowMain.apply(inputJar, wrongOrdPlan, misAnchorDir.resolve(API_JAR)));
        assertTrue(driftErr.getMessage().contains("String LDC or expected original drift"));
    }

    private static Path writeFixtureJar(Path destination) throws Exception {
        var cw = new ClassWriter(0);
        cw.visit(V17, ACC_PUBLIC, CLASS_NAME, null, "java/lang/Object", null);
        var m = cw.visitMethod(ACC_PUBLIC, "getTokenReplacements", DESC, null, null);
        m.visitCode();
        // Shared-CP player slots: 0, 2, 4, 6
        m.visitLdcInsn("brother"); // 0
        m.visitInsn(POP);          // 1
        m.visitLdcInsn("Sir");     // 2
        m.visitInsn(POP);          // 3
        m.visitLdcInsn("sister");  // 4
        m.visitInsn(POP);          // 5
        m.visitLdcInsn("Ma'am");   // 6
        m.visitInsn(POP);          // 7
        // Active person slots: 8, 10, 12, 14
        m.visitLdcInsn("brother"); // 8
        m.visitInsn(POP);          // 9
        m.visitLdcInsn("Sir");     // 10
        m.visitInsn(POP);          // 11
        m.visitLdcInsn("sister");  // 12
        m.visitInsn(POP);          // 13
        m.visitLdcInsn("Ma'am");   // 14
        m.visitInsn(POP);          // 15
        // Token keys: 16, 18
        m.visitLdcInsn("$brotherOrSister"); // 16
        m.visitInsn(POP);                   // 17
        m.visitLdcInsn("$SirOrMadam");      // 18
        m.visitInsn(POP);                   // 19
        m.visitInsn(ACONST_NULL);           // 20
        m.visitInsn(ARETURN);               // 21
        m.visitMaxs(1, 4);
        m.visitEnd();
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
            var mn = cn.methods.get(0);
            int ord = 0;
            for (var op : mn.instructions) {
                if (op.getOpcode() < 0) continue;
                if (op instanceof LdcInsnNode ldc) result.put("ord#" + ord, ldc.cst);
                ord++;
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
