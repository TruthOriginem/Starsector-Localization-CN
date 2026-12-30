package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.MarketPlanetTitleDisplayPatch.*;
import static org.junit.jupiter.api.Assertions.*;
import static org.junit.jupiter.api.Assumptions.assumeTrue;
import static org.objectweb.asm.Opcodes.*;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.lang.reflect.InvocationTargetException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.zip.ZipFile;
import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.junit.jupiter.api.Test;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.Label;
import org.objectweb.asm.Type;
import org.objectweb.asm.commons.MethodRemapper;
import org.objectweb.asm.commons.SimpleRemapper;
import org.objectweb.asm.tree.*;

public class MarketPlanetTitleDisplayPatchTest {
    static final Path TINY = Path.of("../data/mappings/jar/tiny/0.98.5a-RC10/windows/display/starfarer_obf.jar.tiny");
    private static final String PLANET = "com/fs/starfarer/campaign/CampaignPlanet";

    @Test
    void rc10ChangesOnlyTwoLiteralsWithoutShiftingInstructions() throws Exception {
        var map = DisplayShadowMain.Symbols.load(TINY).owner(OWNER);
        var stock = read(map, false);
        var overlay = read(map, true);
        var target = map.method(overlay, METHOD, DESC);
        var code = ops(target);
        ((LdcInsnNode) code.get(145)).cst = "，";
        var before = bytes(overlay);
        var snapshot = OrdinarySiteEvidence.capture(overlay);
        apply(map, stock, overlay);
        var patched = bytes(overlay);
        BytecodeVerifier.verify(patched);
        var sites = OrdinarySiteEvidence.rebind("starfarer_obf.jar", OWNER, overlay, snapshot);
        for (var site : sites) {
            if (!site.method().equals(target.name) || !site.descriptor().equals(DESC)) continue;
            int at = site.before();
            assertEquals(at == 104 || at == 112 ? -1 : at, site.after(), site.source());
        }
        assertThrows(IllegalArgumentException.class, () -> apply(map, stock, overlay));
        assertArrayEquals(patched, bytes(overlay));
        assertTitles(map.method(DisplayShadowMain.parse(new ClassReader(patched)), METHOD, DESC), true);

        // Undo exactly the permitted delta and compare the entire class, including frames and members.
        restoreSuffixes(code, 104, 112);
        assertArrayEquals(before, bytes(overlay));
    }

    @Test
    void refusesDriftBeforeEitherWriteEvenIfStockMatches() throws Exception {
        var map = DisplayShadowMain.Symbols.load(TINY).owner(OWNER);
        for (int at : List.of(93, 104, 112, 113, 114)) {
            var stock = read(map, false);
            var overlay = read(map, true);
            for (var node : at < 113 ? List.of(overlay) : List.of(stock, overlay)) {
                var insn = ops(map.method(node, METHOD, DESC)).get(at);
                if (at == 113) ((MethodInsnNode) insn).name = "startsWith";
                else if (at == 114) ((JumpInsnNode) insn).setOpcode(IFNE);
                else ((LdcInsnNode) insn).cst = "changed";
            }
            var before = bytes(overlay);
            assertThrows(IllegalArgumentException.class, () -> apply(map, stock, overlay));
            assertArrayEquals(before, bytes(overlay));
        }
    }

    static void restoreSuffixes(List<AbstractInsnNode> code, int world, int giant) {
        var suffix = (LdcInsnNode) code.get(world);
        var predicate = (LdcInsnNode) code.get(giant);
        assertEquals("行星", suffix.cst);
        assertEquals("巨行星", predicate.cst);
        suffix.cst = " World";
        predicate.cst = "giant";
    }

    // Replay the serialized type builders and both raw-name paths. Supply the entity in place
    // of the UI field/market getter and return the fragment immediately before its consumer.
    static void assertTitles(MethodNode method, boolean market) throws Exception {
        var code = ops(method);
        int test = market ? 78 : 42, cast = market ? 83 : 46, fragment = market ? 9 : 10;
        var writer = new ClassWriter(ClassWriter.COMPUTE_FRAMES);
        writer.visit(V17, ACC_PUBLIC, "PlanetTitleProjection", null, "java/lang/Object", null);
        var out = new MethodRemapper(writer.visitMethod(ACC_PUBLIC | ACC_STATIC, "render",
                "(Ljava/lang/Object;)Ljava/lang/String;", null, null), new SimpleRemapper(Map.of(
                PLANET, Type.getInternalName(Planet.class), SPEC, Type.getInternalName(Spec.class))));
        out.visitCode();
        out.visitVarInsn(ALOAD, 0);
        code.get(test).accept(out);
        var nonPlanet = new Label();
        out.visitJumpInsn(code.get(test + 1).getOpcode(), nonPlanet);
        out.visitVarInsn(ALOAD, 0);
        code.get(cast).accept(out);
        code.get(cast + 1).accept(out);
        var end = code.get(market ? 119 : 94);
        for (var n = code.get(market ? 85 : 57); n != end; n = n.getNext()) {
            if (n.getOpcode() >= 0 || n instanceof LabelNode) n.accept(out);
        }
        out.visitVarInsn(ALOAD, fragment);
        out.visitInsn(ARETURN);
        out.visitLabel(nonPlanet);
        out.visitLdcInsn("");
        out.visitInsn(ARETURN);
        out.visitMaxs(0, 0);
        out.visitEnd();
        var data = writer.toByteArray();
        BytecodeVerifier.verify(data);
        var type = new ClassLoader(MarketPlanetTitleDisplayPatchTest.class.getClassLoader()) {
            Class<?> define() { return defineClass(null, data, 0, data.length); }
        }.define();
        var render = type.getMethod("render", Object.class);
        var seen = new HashSet<String>();
        try (var reader = new BufferedReader(new InputStreamReader(MarketPlanetTitleDisplayPatchTest.class
                .getResourceAsStream("/v3/MarketPlanetTitleDisplayPatch-approved.tsv"), StandardCharsets.UTF_8))) {
            for (var line : reader.lines().toList()) {
                var col = line.split("\t", -1);
                assertEquals(5, col.length);
                assertTrue(seen.add(col[0]));
                assertEquals(Boolean.parseBoolean(col[3]), col[1].endsWith("巨行星"), col[0]);
                var expected = col[4];
                if (market && Boolean.parseBoolean(col[2]) && !Boolean.parseBoolean(col[3])) expected += WORLD;
                assertEquals(expected, render.invoke(null, new Planet(col[1], Boolean.parseBoolean(col[2]))), col[0]);
            }
        }
        assertEquals(45, seen.size());
        assertEquals("", render.invoke(null, (Object) null));
        assertEquals("", render.invoke(null, "station"));
        assertEquals("MiXeD Giant行星", render.invoke(null, new Planet("MiXeD Giant", false)));
        assertEquals("新巨行星", render.invoke(null, new Planet("新巨行星", false)));
        assertEquals(market ? "MiXeD行星" : "MiXeD", render.invoke(null, new Planet("MiXeD", true)));
        var failure = assertThrows(InvocationTargetException.class, () -> render.invoke(null, new Planet(null, false)));
        assertInstanceOf(NullPointerException.class, failure.getCause()); // stock toLowerCase on a null name
    }

    public record Spec(String getName) {}
    public record Planet(String name, boolean isStar) {
        public Spec getSpec() { return new Spec(name); }
    }

    static ClassNode read(DisplayShadowMain.ResolvedClass map, boolean overlay) throws Exception {
        String stock = System.getProperty("planetTitle.stockObf");
        String home = System.getenv("ORIGINAL_GAME_FOLDER");
        if (stock == null && home != null) stock = Path.of(home, "starsector-core", "starfarer_obf.jar").toString();
        assumeTrue(stock != null, "set planetTitle.stockObf to the RC10 stock Jar");
        try (var zip = new ZipFile(overlay ? System.getProperty("planetTitle.overlayObf", stock) : stock);
             var in = zip.getInputStream(zip.getEntry(map.entry()))) {
            return DisplayShadowMain.parse(new ClassReader(in));
        }
    }

    static byte[] bytes(ClassNode node) {
        var writer = new ClassWriter(0);
        node.accept(writer);
        return writer.toByteArray();
    }
}
