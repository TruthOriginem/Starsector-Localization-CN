package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.BaseIndustryShortageDisplayPatch.*;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.junit.jupiter.api.Assertions.*;
import static org.junit.jupiter.api.Assumptions.assumeTrue;
import static org.objectweb.asm.Opcodes.*;

import java.lang.reflect.Method;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Base64;
import java.util.List;
import java.util.zip.ZipFile;
import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.InsnNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;

class BaseIndustryShortageDisplayPatchTest {
    private static final String API = "starfarer.api.jar";
    private static final String OBF = "starfarer_obf.jar";
    @TempDir Path temp;

    @Test
    void helperMatchesVanillaChineseAndEnglishModsWithoutExpandingToUnrelatedText() throws Exception {
        var helper = define("ShortageHelperFixture", helper("ShortageHelperFixture"))
                .getDeclaredMethod(HELPER, String.class);
        helper.setAccessible(true);

        for (String expectedTrue : List.of(
                "shortage",
                "Various shortages",
                "Ore shortage",
                "Mod commodity shortage",
                "shortage of fuel",
                "全面短缺",
                "矿石 短缺",
                "重型机械 短缺",
                "Volatiles 短缺",
                " 短缺")) {
            assertEquals(Boolean.TRUE, helper.invoke(null, expectedTrue), "expected true: " + expectedTrue);
        }

        for (String expectedFalse : Arrays.asList(
                null,
                "",
                "Shortage",
                "短缺",
                "矿石短缺",
                "矿石 短缺 ",
                "全面短缺说明",
                "用于抵消短缺而使用的库存",
                "应对短缺的费用",
                "无短缺惩罚",
                "短缺补偿",
                "不受短缺影响",
                "Condition penalty")) {
            assertEquals(Boolean.FALSE, helper.invoke(null, (Object) expectedFalse),
                    "expected false: " + expectedFalse);
        }
    }

    @Test
    void shortagePredicateCannotBeWrittenByKeyOrByAliasedSite() throws Exception {
        var tiny = symbolsPath();
        var byKey = manifest("by-key.tsv", List.of(
                row(API, "001342", METHOD, DESC, 907, "shortage", "短缺")));
        var errKey = assertThrows(IllegalArgumentException.class,
                () -> OrdinaryShadowMain.readManifest(tiny, byKey, API));
        assertTrue(errKey.getMessage().contains("reserved shortage predicate input"), errKey.getMessage());

        var bySite = manifest("by-site.tsv", List.of(
                row(API, "099999", METHOD, DESC, 907, "shortage", "短缺")));
        var errSite = assertThrows(IllegalArgumentException.class,
                () -> OrdinaryShadowMain.readManifest(tiny, bySite, API));
        assertTrue(errSite.getMessage().contains("reserved shortage predicate input"), errSite.getMessage());

        var shifted = manifest("shifted.tsv", List.of(
                row(API, "001343", METHOD, DESC, 976, "Demand & effects", "需求与影响"),
                row(API, "001344", METHOD, DESC, 1108, "*Shown...", "* 所示...")));
        var plan = OrdinaryShadowMain.readManifest(tiny, shifted, API);
        assertEquals("需求与影响", plan.change(API + "#001343").translated());
        assertEquals("* 所示...", plan.change(API + "#001344").translated());
    }

    @Test
    void writeDependenciesAcceptExpectedDeficitTextsAndRejectDrift() throws Exception {
        var tiny = symbolsPath();
        var emptyObf = manifest("empty-obf.tsv", List.of());
        var validApi = manifest("valid-api.tsv", List.of(
                row(API, "001360", "method_000271", "(Ljava/lang/String;)Ljava/lang/String;", 2,
                        "Various shortages", "全面短缺"),
                row(API, "001361", "method_000271", "(Ljava/lang/String;)Ljava/lang/String;", 15,
                        " shortage", " 短缺")));
        assertDoesNotThrow(() -> Rc9WriteDependencies.validate(
                OrdinaryShadowMain.readManifest(tiny, validApi, API),
                OrdinaryShadowMain.readManifest(tiny, emptyObf, OBF)));

        var bad1360 = manifest("bad-1360.tsv", List.of(
                row(API, "001360", "method_000271", "(Ljava/lang/String;)Ljava/lang/String;", 2,
                        "Various shortages", "各种短缺")));
        var err1360 = assertThrows(IllegalArgumentException.class, () -> Rc9WriteDependencies.validate(
                OrdinaryShadowMain.readManifest(tiny, bad1360, API),
                OrdinaryShadowMain.readManifest(tiny, emptyObf, OBF)));
        assertTrue(err1360.getMessage().contains("001360"), err1360.getMessage());

        var bad1361 = manifest("bad-1361.tsv", List.of(
                row(API, "001361", "method_000271", "(Ljava/lang/String;)Ljava/lang/String;", 15,
                        " shortage", "短缺")));
        var err1361 = assertThrows(IllegalArgumentException.class, () -> Rc9WriteDependencies.validate(
                OrdinaryShadowMain.readManifest(tiny, bad1361, API),
                OrdinaryShadowMain.readManifest(tiny, emptyObf, OBF)));
        assertTrue(err1361.getMessage().contains("001361"), err1361.getMessage());
    }

    @Test
    void pinnedRc9PatchesOnlyPredicateSiteRebindsDownstreamAndIsReversible() throws Exception {
        var stockPath = System.getProperty("baseIndustry.stockApi");
        assumeTrue(stockPath != null, "set baseIndustry.stockApi and optionally baseIndustry.runtimeDir");
        var overlayPath = System.getProperty("baseIndustry.overlayApi", stockPath);
        var owner = symbols().owner(OWNER);
        var stock = read(stockPath, owner);
        var overlay = read(overlayPath, owner);
        var target = owner.method(overlay, METHOD, DESC);
        var oldOps = ops(target);
        var oldBytes = classBytes(overlay);
        var evidence = OrdinarySiteEvidence.capture(overlay);

        apply(owner, stock, overlay);

        var patchedBytes = classBytes(overlay);
        BytecodeVerifier.verify(patchedBytes);
        linkWithGameDependencies(overlay.name, patchedBytes, overlayPath);

        var patched = DisplayShadowMain.parse(new ClassReader(patchedBytes));
        var patchedMethod = owner.method(patched, METHOD, DESC);
        var patchedOps = ops(patchedMethod);
        assertEquals(STOCK_OP_COUNT - 1, patchedOps.size());
        assertEquals(1, overlay.methods.size() - stock.methods.size());

        var call = assertInstanceOf(MethodInsnNode.class, patchedOps.get(ORDINAL));
        assertEquals(INVOKESTATIC, call.getOpcode());
        assertEquals(SOURCE, call.owner);
        assertEquals(HELPER, call.name);
        assertEquals(HELPER_DESC, call.desc);

        var rebinding = OrdinarySiteEvidence.rebind(API, OWNER, overlay, evidence);
        for (var row : rebinding) {
            if (row.method().equals(target.name) && row.descriptor().equals(target.desc)) {
                if (row.before() == ORDINAL) {
                    assertEquals(-1, row.after());
                } else if (row.before() > ORDINAL) {
                    assertEquals(row.before() - 1, row.after(), row.source());
                } else {
                    assertEquals(row.before(), row.after(), row.source());
                }
            } else {
                assertEquals(row.before(), row.after(), row.method() + ":" + row.source());
            }
        }
        assertThrows(IllegalArgumentException.class, () -> apply(owner, stock, overlay));

        // Reverse the exact patch and verify byte-for-byte identity with input class.
        var callInTarget = ops(target).get(ORDINAL);
        target.instructions.insert(callInTarget,
                new MethodInsnNode(INVOKEVIRTUAL, "java/lang/String", "contains", "(Ljava/lang/CharSequence;)Z", false));
        target.instructions.set(callInTarget, new LdcInsnNode("shortage"));
        assertTrue(overlay.methods.removeIf(m -> HELPER.equals(m.name)));
        assertArrayEquals(oldBytes, classBytes(overlay));
    }

    @Test
    void pinnedRc9RejectsDriftedSitesWithoutPartialEdits() throws Exception {
        var stockPath = System.getProperty("baseIndustry.stockApi");
        assumeTrue(stockPath != null, "set baseIndustry.stockApi for the RC9 guard test");
        var owner = symbols().owner(OWNER);
        var stock = read(stockPath, owner);

        for (String kind : List.of("literal", "call", "nullJump", "descField", "posJump", "dimRed", "extraOp")) {
            var bad = read(stockPath, owner);
            var m = owner.method(bad, METHOD, DESC);
            var code = ops(m);
            switch (kind) {
                case "literal" -> ((LdcInsnNode) code.get(ORDINAL)).cst = "短缺";
                case "call" -> ((MethodInsnNode) code.get(908)).name = "equals";
                case "nullJump" -> ((JumpInsnNode) code.get(904)).setOpcode(IFNONNULL);
                case "descField" -> ((FieldInsnNode) code.get(903)).name = "source";
                case "posJump" -> ((JumpInsnNode) code.get(894)).setOpcode(IFLT);
                case "dimRed" -> ((FieldInsnNode) code.get(936)).name = "NORMAL";
                case "extraOp" -> m.instructions.insertBefore(code.get(0), new InsnNode(NOP));
                default -> throw new AssertionError(kind);
            }
            var before = classBytes(bad);
            assertThrows(IllegalArgumentException.class, () -> apply(owner, stock, bad), kind);
            assertArrayEquals(before, classBytes(bad), "partial edit leaked for " + kind);
        }
    }

    private Path symbolsPath() throws Exception {
        var tiny = temp.resolve("BaseIndustryShortageDisplayPatch.tiny");
        if (!Files.exists(tiny)) {
            try (var in = getClass().getResourceAsStream("/v3/BaseIndustryShortageDisplayPatch.tiny")) {
                assertNotNull(in);
                Files.copy(in, tiny);
            }
        }
        return tiny;
    }

    private DisplayShadowMain.Symbols symbols() throws Exception {
        return DisplayShadowMain.Symbols.load(symbolsPath());
    }

    private Path manifest(String name, List<String> lines) throws Exception {
        return Files.write(temp.resolve(name), lines, StandardCharsets.UTF_8);
    }

    private static String row(String jar, String id, String method, String desc, int ordinal,
                              String expected, String translated) {
        var enc = Base64.getEncoder();
        return String.join("\t", jar + "#" + id, OWNER, method, desc, Integer.toString(ordinal),
                enc.encodeToString(expected.getBytes(StandardCharsets.UTF_8)),
                enc.encodeToString(translated.getBytes(StandardCharsets.UTF_8)));
    }

    private static ClassNode read(String path, DisplayShadowMain.ResolvedClass owner) throws Exception {
        try (var zip = new ZipFile(path)) {
            var e = zip.getEntry(owner.entry());
            assertNotNull(e);
            try (var in = zip.getInputStream(e)) {
                return DisplayShadowMain.parse(new ClassReader(in));
            }
        }
    }

    private static Class<?> define(String name, MethodNode... methods) throws Exception {
        var writer = new ClassWriter(ClassWriter.COMPUTE_FRAMES);
        writer.visit(V17, ACC_PUBLIC, name, null, "java/lang/Object", null);
        for (var m : methods) m.accept(writer);
        var bytes = writer.toByteArray();
        BytecodeVerifier.verify(bytes);
        return new ClassLoader(BaseIndustryShortageDisplayPatchTest.class.getClassLoader()) {
            Class<?> fixture() { return defineClass(name, bytes, 0, bytes.length); }
        }.fixture();
    }

    private static void linkWithGameDependencies(String owner, byte[] bytes, String apiJar) throws Exception {
        var runtime = System.getProperty("baseIndustry.runtimeDir");
        if (runtime == null) return;
        var input = Path.of(apiJar).toAbsolutePath();
        var jars = new ArrayList<URL>();
        jars.add(input.toUri().toURL());
        var obf = input.resolveSibling("starfarer_obf.jar");
        if (Files.isRegularFile(obf)) jars.add(obf.toUri().toURL());
        try (var deps = Files.list(Path.of(runtime))) {
            for (var path : deps.filter(p -> p.toString().endsWith(".jar")
                    && !p.getFileName().toString().equals("starfarer.api.jar")).sorted().toList()) {
                jars.add(path.toUri().toURL());
            }
        }
        try (var loader = new URLClassLoader(jars.toArray(URL[]::new), ClassLoader.getPlatformClassLoader()) {
            Class<?> link() {
                var cls = defineClass(owner.replace('/', '.'), bytes, 0, bytes.length);
                resolveClass(cls);
                return cls;
            }
        }) {
            var cls = loader.link();
            assertNotNull(cls.getDeclaredMethod(HELPER, String.class));
        }
    }

    private static byte[] classBytes(ClassNode node) {
        var writer = new ClassWriter(0);
        node.accept(writer);
        return writer.toByteArray();
    }
}
