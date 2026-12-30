package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.LocatedStringRegexDisplayPatch.*;
import static org.junit.jupiter.api.Assertions.*;
import static org.junit.jupiter.api.Assumptions.assumeTrue;
import static org.objectweb.asm.Opcodes.*;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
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

class LocatedStringRegexDisplayPatchTest {
    @TempDir Path temp;

    @Test
    void bountyKeepsSharedChineseLocationAndOnlyChangesEnglishPrefixes() {
        for (var location : List.of("正沿轨道环绕于 一个 沙漠行星附近，位于 Corvus 星系",
                "正在星系中心附近某处，位于 位于中心 星系", "正在星系外围某处，位于一个双星系统内，坐落于 位于 星座",
                "正沿轨道环绕于 一个 A附近，位于港附近，位于 B 星系", "正在，位于 $1\\E附近，位于正沿轨道环绕于 星系",
                "正在沿轨道运行在跳跃点附近，位于 orbiting located in 星系", "正在超空间", "正在某个未知的位置",
                "位于星系", "，位于 环绕于 星系", "orbitingX", "located inland", "located insideX", "")) {
            assertEquals(location, bounty(location));
        }
        assertEquals("hiding out near a desert world in the located in star system",
                bounty("orbiting a desert world in the located in star system"));
        assertEquals("hiding out in the heart of the orbiting star system",
                bounty("located in the heart of the orbiting star system"));
        assertEquals("located some distance away from the center of the located in star system",
                bounty("located some distance away from the center of the located in star system"));
        assertEquals("hiding out inside a nebula", bounty("located inside a nebula"));
        assertEquals("hiding out near orbiting located in $1\\E", bounty("orbiting orbiting located in $1\\E"));
    }

    private static String bounty(String location) {
        return location.replaceAll(ORBIT_PREFIX, "hiding out near").replaceAll(LOCATED_PREFIX, "hiding out in");
    }

    @Test
    void surveyPrefixPreservesEnglishAnd098ChineseWithoutRewritingPlayerNames() {
        java.util.function.Function<String, String> strip = loc -> loc.replaceFirst(SURVEY_PREFIX, "");

        // Positive controls: Chinese 0.98 visible output with "正" inside star system name.
        assertEquals("在星系中心附近某处，位于 正义 星系",
                strip.apply("正在星系中心附近某处，位于 正义 星系"));
        assertEquals("沿轨道环绕于 一个 气态巨行星附近，位于 正南 星系",
                strip.apply("正沿轨道环绕于 一个 气态巨行星附近，位于 正南 星系"));
        assertEquals("在，位于 正 星系", strip.apply("正在，位于 正 星系"));

        // Positive controls: English stock semantics + English system name containing "located ".
        assertEquals("in the heart of the Corvus star system",
                strip.apply("located in the heart of the Corvus star system"));
        assertEquals("orbiting a gas giant in the located star system",
                strip.apply("orbiting a gas giant in the located star system"));

        // Negative controls: bare system name starting with "正", English + Chinese system name.
        assertEquals("正统星系", strip.apply("正统星系"));
        assertEquals("orbiting a gas giant in the 正义 星系",
                strip.apply("orbiting a gas giant in the 正义 星系"));
        assertEquals("在，位于 正在，位于 $1\\E", strip.apply("正在，位于 正在，位于 $1\\E"));
        assertEquals("正沿航道", strip.apply("正沿航道"));
        assertEquals("located $1\\E", strip.apply("located located $1\\E"));
    }

    @Test
    void protectsAllControlKeysSitesAliasesAndHelpers() {
        for (String key : List.of("002102", "002103", "002104", "002105", "005994")) {
            assertThrows(IllegalArgumentException.class,
                    () -> checkOrdinaryBinding("starfarer.api.jar#" + key, "other", "other", "()V", 0));
        }
        for (int ord : List.of(184, 185, 189, 190)) {
            assertThrows(IllegalArgumentException.class,
                    () -> checkOrdinaryBinding("alias", BOUNTY_OWNER, BOUNTY_METHOD, BOUNTY_DESC, ord));
            assertThrows(IllegalArgumentException.class,
                    () -> checkOrdinaryBinding("alias", BOUNTY_SOURCE, BOUNTY_SOURCE_METHOD, BOUNTY_DESC, ord));
        }
        for (int ord : List.of(48, 49)) {
            assertThrows(IllegalArgumentException.class,
                    () -> checkOrdinaryBinding("alias", SURVEY_OWNER, SURVEY_METHOD, SURVEY_DESC, ord));
            assertThrows(IllegalArgumentException.class,
                    () -> checkOrdinaryBinding("alias", SURVEY_SOURCE, SURVEY_SOURCE_METHOD, SURVEY_DESC, ord));
        }
        assertThrows(IllegalArgumentException.class,
                () -> checkOrdinaryBinding("alias", BOUNTY_OWNER, BOUNTY_HELPER, "()V", 0));
        assertThrows(IllegalArgumentException.class,
                () -> checkOrdinaryBinding("alias", SURVEY_SOURCE, SURVEY_HELPER, "()V", 0));

        // Neighbor ordinary display strings remain permitted.
        assertDoesNotThrow(() -> checkOrdinaryBinding("starfarer.api.jar#002106",
                BOUNTY_OWNER, BOUNTY_METHOD, BOUNTY_DESC, 193));
        assertDoesNotThrow(() -> checkOrdinaryBinding("starfarer.api.jar#005997",
                SURVEY_OWNER, SURVEY_METHOD, SURVEY_DESC, 62));
    }

    @Test
    void keepsSurnamePredicateSeparateFromFleetName() {
        assertThrows(IllegalArgumentException.class,
                () -> checkOrdinaryBinding("alias", BOUNTY_OWNER, "method_000534", "()V", 38));
        assertThrows(IllegalArgumentException.class,
                () -> checkOrdinaryBinding("alias", BOUNTY_SOURCE, "spawnFleet", "()V", 38));
        assertDoesNotThrow(() -> checkOrdinaryBinding("starfarer.api.jar#007477",
                BOUNTY_SOURCE, "spawnFleet", "()V", 45));
    }

    @Test
    void actualJarPositiveAndNegativeControls() throws Exception {
        String stockApi = System.getProperty("locatedRegex.stockApi");
        String tinyPath = System.getProperty("locatedRegex.tiny");
        assumeTrue(stockApi != null && tinyPath != null,
                "set locatedRegex.stockApi, locatedRegex.tiny");

        var symbols = DisplayShadowMain.Symbols.load(Path.of(tinyPath));
        var bountyMap = symbols.owner(BOUNTY_OWNER);
        var surveyMap = symbols.owner(SURVEY_OWNER);

        // 1. Positive control: patch stock jars, verify zero ordinal drift and bytecode verification.
        var bountyStock = read(Path.of(stockApi), bountyMap);
        var bountyPatched = read(Path.of(stockApi), bountyMap);
        var bountySites = OrdinarySiteEvidence.capture(bountyPatched);
        personBounty(bountyMap, bountyStock, bountyPatched);
        BytecodeVerifier.verify(bytes(bountyPatched));
        var bountyMethod = bountyMap.method(bountyPatched, BOUNTY_METHOD, BOUNTY_DESC);
        DisplayShadowMain.requireStockShape(bountyMap.method(bountyStock, BOUNTY_METHOD, BOUNTY_DESC),
                bountyMethod, BOUNTY_OPS);
        assertEquals("replaceAll", ((MethodInsnNode) ops(bountyMethod).get(186)).name);
        assertEquals(bountyStock.methods.size(), bountyPatched.methods.size());
        assertEquals("replaceAll", ((MethodInsnNode) ops(bountyMethod).get(191)).name);
        for (var row : OrdinarySiteEvidence.rebind("starfarer.api.jar", BOUNTY_OWNER, bountyPatched, bountySites)) {
            boolean replaced = row.method().equals(BOUNTY_SOURCE_METHOD) && (row.before() == 184 || row.before() == 189);
            assertEquals(replaced ? -1 : row.before(), row.after(), "ordinal drifted at " + row);
        }

        var surveyStock = read(Path.of(stockApi), surveyMap);
        var surveyPatched = read(Path.of(stockApi), surveyMap);
        var surveySites = OrdinarySiteEvidence.capture(surveyPatched);
        surveyData(surveyMap, surveyStock, surveyPatched);
        BytecodeVerifier.verify(bytes(surveyPatched));
        var surveyMethod = surveyMap.method(surveyPatched, SURVEY_METHOD, SURVEY_DESC);
        DisplayShadowMain.requireStockShape(surveyMap.method(surveyStock, SURVEY_METHOD, SURVEY_DESC),
                surveyMethod, SURVEY_OPS);
        assertEquals("replaceFirst", ((MethodInsnNode) ops(surveyMethod).get(50)).name);
        assertEquals(surveyStock.methods.size(), surveyPatched.methods.size());
        for (var row : OrdinarySiteEvidence.rebind("starfarer.api.jar", SURVEY_OWNER, surveyPatched, surveySites)) {
            assertEquals(row.method().equals(SURVEY_SOURCE_METHOD) && row.before() == 48 ? -1 : row.before(),
                    row.after(), "ordinal drifted at " + row);
        }

        // 2. Execute patched bytecode slices directly from the patched ClassNodes.
        var bountyEval = sliceEval("fixture.PatchedBountySlice", bountyMethod, 183, 192, 11);
        assertEquals("正在星系中心附近某处，位于 位于 星系",
                bountyEval.invoke(null, "正在星系中心附近某处，位于 位于 星系"));
        assertEquals("正沿轨道环绕于 一个 沙漠行星附近，位于 环绕于 星系",
                bountyEval.invoke(null, "正沿轨道环绕于 一个 沙漠行星附近，位于 环绕于 星系"));
        assertEquals("hiding out near a desert world in the located in star system",
                bountyEval.invoke(null, "orbiting a desert world in the located in star system"));

        assertEquals("hiding out inside a nebula in the located in star system",
                bountyEval.invoke(null, "located inside a nebula in the located in star system"));
        var surveyEval = sliceEval("fixture.PatchedSurveySlice", surveyMethod, 47, 51, 4);
        assertEquals("在星系中心附近某处，位于 正义 星系",
                surveyEval.invoke(null, "正在星系中心附近某处，位于 正义 星系"));
        assertEquals("orbiting a gas giant in the located star system",
                surveyEval.invoke(null, "orbiting a gas giant in the located star system"));

        // Reproduce the old unanchored Chinese replacement on an isolated stock node.
        var badBounty = read(Path.of(stockApi), bountyMap);
        var badMethod = bountyMap.method(badBounty, BOUNTY_METHOD, BOUNTY_DESC);
        ((LdcInsnNode) ops(badMethod).get(189)).cst = "位于";
        ((LdcInsnNode) ops(badMethod).get(190)).cst = "隐藏在";
        byte[] badBefore = bytes(badBounty);
        assertThrows(IllegalArgumentException.class, () -> personBounty(bountyMap, bountyStock, badBounty));
        assertArrayEquals(badBefore, bytes(badBounty));
        var badBountyEval = sliceEval("fixture.UnpatchedBountySlice", badMethod, 183, 192, 11);
        assertEquals("正在星系中心附近某处，隐藏在 隐藏在 星系",
                badBountyEval.invoke(null, "正在星系中心附近某处，位于 位于 星系"));
        var badSurvey = read(Path.of(stockApi), surveyMap);
        ((LdcInsnNode) ops(surveyMap.method(badSurvey, SURVEY_METHOD, SURVEY_DESC)).get(48)).cst = "正";
        byte[] surveyBefore = bytes(badSurvey);
        assertThrows(IllegalArgumentException.class, () -> surveyData(surveyMap, surveyStock, badSurvey));
        assertArrayEquals(surveyBefore, bytes(badSurvey));

        // Reject re-patching already patched class.
        assertThrows(IllegalArgumentException.class, () -> personBounty(bountyMap, bountyStock, bountyPatched));
        assertThrows(IllegalArgumentException.class, () -> surveyData(surveyMap, surveyStock, surveyPatched));
    }

    @Test
    void fullBuildRejectsControlWritesAndPreservesNeighborWrites() throws Exception {
        String stockApi = System.getProperty("locatedRegex.stockApi");
        String tinyPath = System.getProperty("locatedRegex.tiny");
        String writesPath = System.getProperty("locatedRegex.writes");
        String obfWritesPath = System.getProperty("locatedRegex.obfWrites");
        assumeTrue(stockApi != null && tinyPath != null && writesPath != null && obfWritesPath != null,
                "set locatedRegex.stockApi, locatedRegex.tiny, locatedRegex.writes, locatedRegex.obfWrites");
        var symbols = DisplayShadowMain.Symbols.load(Path.of(tinyPath));
        var bountyMap = symbols.owner(BOUNTY_OWNER);
        var surveyMap = symbols.owner(SURVEY_OWNER);
        Path stockDir = Path.of(stockApi).getParent();
        Path mappingsRoot = Path.of("../data/mappings/jar/tiny/0.98.5a-RC10");
        Path obfTiny = mappingsRoot.resolve("windows/display/starfarer_obf.jar.tiny");

        // Add a forbidden control write to the actual current manifest, without modifying it.
        Path rejectWritesDir = Files.createDirectory(temp.resolve("reject-writes"));
        Files.writeString(rejectWritesDir.resolve("unidentified-vessel.txt"), "unidentified vessel");
        Path invalidApi = rejectWritesDir.resolve("starfarer.api.jar.writes.tsv");
        var rows = new java.util.ArrayList<>(Files.readAllLines(Path.of(writesPath), StandardCharsets.UTF_8));
        String orbiting = java.util.Base64.getEncoder().encodeToString("orbiting".getBytes(StandardCharsets.UTF_8));
        rows.add(String.join("\t", "starfarer.api.jar#002102", BOUNTY_OWNER, BOUNTY_METHOD, BOUNTY_DESC,
                "184", orbiting, orbiting));
        Files.write(invalidApi, rows, StandardCharsets.UTF_8);
        assertThrows(IllegalArgumentException.class,
                () -> OrdinaryShadowMain.readManifest(Path.of(tinyPath), invalidApi, "starfarer.api.jar"));
        Files.copy(Path.of(obfWritesPath), rejectWritesDir.resolve("starfarer_obf.jar.writes.tsv"));
        Path rejectRelease = temp.resolve("reject-release");
        assertThrows(IllegalArgumentException.class, () -> BuildMain.run(
                stockDir, mappingsRoot.resolve("structure"), Path.of(tinyPath), obfTiny, rejectWritesDir, rejectRelease));
        assertFalse(Files.exists(rejectRelease));

        Path acceptWritesDir = Files.createDirectory(temp.resolve("accept-writes"));
        Files.writeString(acceptWritesDir.resolve("unidentified-vessel.txt"), "unidentified vessel");
        Files.copy(Path.of(writesPath), acceptWritesDir.resolve("starfarer.api.jar.writes.tsv"));
        Files.copy(Path.of(obfWritesPath), acceptWritesDir.resolve("starfarer_obf.jar.writes.tsv"));
        Path acceptRelease = temp.resolve("accept-release");
        BuildMain.run(
                stockDir, mappingsRoot.resolve("structure"), Path.of(tinyPath), obfTiny, acceptWritesDir, acceptRelease);
        Path outAccept = acceptRelease.resolve("starfarer.api.jar");
        assertTrue(Files.isRegularFile(outAccept));

        // Verify zero ordinal drift in ordinary-site-delta.tsv for both classes.
        List<String> deltaRows = Files.readAllLines(acceptRelease.resolve("ordinary-site-delta.tsv"), StandardCharsets.UTF_8)
                .stream()
                .filter(l -> l.contains("\t" + BOUNTY_OWNER + "\t") || l.contains("\t" + SURVEY_OWNER + "\t"))
                .toList();
        assertFalse(deltaRows.isEmpty());
        for (String row : deltaRows) {
            String[] cols = row.split("\t", -1);
            boolean replaced = (cols[3].equals(BOUNTY_SOURCE_METHOD) && (cols[5].equals("184") || cols[5].equals("189")))
                    || (cols[3].equals(SURVEY_SOURCE_METHOD) && cols[5].equals("48"));
            assertEquals(replaced ? "-1" : cols[5], cols[6], "ordinary-site-delta drift: " + row);
        }

        // Verify the prefix constants, stock calls and neighbor writes in the final Jar.
        var finalBounty = read(outAccept, bountyMap);
        var finalBountyCode = ops(bountyMap.method(finalBounty, BOUNTY_METHOD, BOUNTY_DESC));
        assertEquals(ORBIT_PREFIX, ((LdcInsnNode) finalBountyCode.get(184)).cst);
        assertEquals("hiding out near", ((LdcInsnNode) finalBountyCode.get(185)).cst);
        assertEquals("replaceAll", ((MethodInsnNode) finalBountyCode.get(186)).name);
        assertEquals(LOCATED_PREFIX, ((LdcInsnNode) finalBountyCode.get(189)).cst);
        assertEquals("hiding out in", ((LdcInsnNode) finalBountyCode.get(190)).cst);
        assertEquals("replaceAll", ((MethodInsnNode) finalBountyCode.get(191)).name);
        assertEquals("她", ((LdcInsnNode) finalBountyCode.get(193)).cst);

        var finalSurvey = read(outAccept, surveyMap);
        var finalSurveyCode = ops(surveyMap.method(finalSurvey, SURVEY_METHOD, SURVEY_DESC));
        assertEquals(SURVEY_PREFIX, ((LdcInsnNode) finalSurveyCode.get(48)).cst);
        assertEquals("replaceFirst", ((MethodInsnNode) finalSurveyCode.get(50)).name);
        assertEquals("，", ((LdcInsnNode) finalSurveyCode.get(62)).cst);

        // Execute live slices from the final built release jar (after DisplayShadowMain + OrdinaryShadowMain).
        var finalBountyEval = sliceEval("fixture.FinalBountySlice",
                bountyMap.method(finalBounty, BOUNTY_METHOD, BOUNTY_DESC), 183, 192, 11);
        assertEquals("正沿轨道环绕于 一个 沙漠行星附近，位于 环绕于 星系",
                finalBountyEval.invoke(null, "正沿轨道环绕于 一个 沙漠行星附近，位于 环绕于 星系"));
        var finalSurveyEval = sliceEval("fixture.FinalSurveySlice",
                surveyMap.method(finalSurvey, SURVEY_METHOD, SURVEY_DESC), 47, 51, 4);
        assertEquals("在星系中心附近某处，位于 正义 星系",
                finalSurveyEval.invoke(null, "正在星系中心附近某处，位于 正义 星系"));
    }

    private static java.lang.reflect.Method sliceEval(String binaryName, MethodNode source,
                                                      int fromOp, int toOp, int slot) throws Exception {
        String internal = binaryName.replace('.', '/');
        var cw = new ClassWriter(ClassWriter.COMPUTE_FRAMES);
        cw.visit(V17, ACC_PUBLIC, internal, null, "java/lang/Object", null);
        var eval = new MethodNode(ACC_PUBLIC | ACC_STATIC, "eval", "(Ljava/lang/String;)Ljava/lang/String;", null, null);
        eval.visitVarInsn(ALOAD, 0);
        eval.visitVarInsn(ASTORE, slot);
        var code = ops(source);
        for (int i = fromOp; i <= toOp; i++) {
            eval.instructions.add(code.get(i).clone(java.util.Map.of()));
        }
        eval.visitVarInsn(ALOAD, slot);
        eval.visitInsn(ARETURN);
        eval.visitMaxs(0, 0);
        eval.accept(cw);
        cw.visitEnd();
        byte[] raw = cw.toByteArray();
        BytecodeVerifier.verify(raw);
        return define(binaryName, raw).getDeclaredMethod("eval", String.class);
    }

    private static Class<?> define(String binaryName, byte[] raw) {
        return new ClassLoader(LocatedStringRegexDisplayPatchTest.class.getClassLoader()) {
            Class<?> load() { return defineClass(binaryName, raw, 0, raw.length); }
        }.load();
    }

    private static ClassNode read(Path jar, DisplayShadowMain.ResolvedClass map) throws Exception {
        try (var zip = new ZipFile(jar.toFile()); var in = zip.getInputStream(zip.getEntry(map.entry()))) {
            return DisplayShadowMain.parse(new ClassReader(in));
        }
    }

    private static byte[] bytes(ClassNode node) {
        var cw = new ClassWriter(0);
        node.accept(cw);
        return cw.toByteArray();
    }
}
