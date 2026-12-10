package org.fossic.starsector.preprocessing.v3;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashSet;
import java.util.List;
import java.util.zip.ZipFile;
import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.commons.MethodRemapper;
import org.objectweb.asm.commons.SimpleRemapper;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import static org.fossic.starsector.preprocessing.v3.MarketPlanetTitleDisplayPatch.*;
import static org.junit.jupiter.api.Assertions.*;
import static org.objectweb.asm.Opcodes.*;

public class MarketPlanetTitleDisplayPatchTest {
    private static final String RC8_CLASS = "com/fs/starfarer/campaign/ui/class";
    @TempDir Path temp;

    @Test
    void realRc8TargetHasOnePrivateDisplayCallAndLeavesOtherMethodsAndLiteralsAlone() throws Exception {
        var map = map();
        var raw = raw();
        var stock = read(raw);
        var overlay = read(raw);
        var target = map.method(overlay, METHOD, DESC);
        literal(target, ", ").cst = "，";
        var oldLiterals = literals(target);
        var oldCalls = calls(target).stream().map(MarketPlanetTitleDisplayPatchTest::signature).toList();
        apply(map, stock, overlay);
        BytecodeVerifier.verify(bytes(overlay));
        assertEquals(oldLiterals, literals(target));
        assertEquals(1, calls(target).stream().filter(c -> c.getOpcode() == INVOKESTATIC
                && c.owner.equals(overlay.name) && c.name.equals(HELPER)).count());
        assertEquals(oldCalls, calls(target).stream().filter(c -> !c.name.equals(HELPER))
                .map(MarketPlanetTitleDisplayPatchTest::signature).toList());
        var helper = overlay.methods.get(overlay.methods.size() - 1);
        assertEquals(ACC_PRIVATE | ACC_STATIC | ACC_SYNTHETIC, helper.access);
        assertEquals(stock.fields.size(), overlay.fields.size());
        assertEquals(stock.methods.size() + 1, overlay.methods.size());
        for (int i = 0; i < stock.methods.size(); i++) {
            var before = stock.methods.get(i);
            var after = overlay.methods.get(i);
            if (after == target) continue;
            var a = new ClassWriter(0);
            var b = new ClassWriter(0);
            a.visit(V17, ACC_PUBLIC, RC8_CLASS, null, "java/lang/Object", null);
            b.visit(V17, ACC_PUBLIC, RC8_CLASS, null, "java/lang/Object", null);
            before.accept(a);
            after.accept(b);
            assertArrayEquals(a.toByteArray(), b.toByteArray(), before.name + before.desc);
        }
        var patched = bytes(overlay);
        assertThrows(IllegalArgumentException.class, () -> apply(map, stock, overlay));
        assertArrayEquals(patched, bytes(overlay));
    }

    @Test
    void refusesChangedFallbackAndRejectsShapeEvenIfStockMatches() throws Exception {
        var map = map();
        var raw = raw();
        var stock = read(raw);
        var overlay = read(raw);
        literal(map.method(overlay, METHOD, DESC), " World").cst = "行星";
        var before = bytes(overlay);
        assertThrows(IllegalArgumentException.class, () -> apply(map, stock, overlay));
        assertArrayEquals(before, bytes(overlay));
        for (var node : new ClassNode[]{stock, overlay}) {
            var method = map.method(node, METHOD, DESC);
            if (node == overlay) literal(method, "行星").cst = " World";
            calls(method).stream().filter(c -> c.name.equals("endsWith") && c.owner.equals("java/lang/String"))
                    .findFirst().orElseThrow().name = "startsWith";
        }
        assertThrows(IllegalArgumentException.class, () -> apply(map, stock, overlay));
        var finalStock = read(raw);
        var finalOverlay = read(raw);
        var m = map.method(finalOverlay, METHOD, DESC);
        var test = calls(m).stream().filter(c -> c.name.equals("endsWith")).findFirst().orElseThrow();
        ((JumpInsnNode) test.getNext()).setOpcode(IFNE);
        assertThrows(IllegalArgumentException.class, () -> apply(map, finalStock, finalOverlay));
    }

    @Test
    void allApprovedTuplesAndTheirNameFlagIdNearMissesExecuteTheEmittedHelper() throws Exception {
        var raw = raw();
        var node = read(raw);
        apply(map(), read(raw), node);
        var helper = node.methods.get(node.methods.size() - 1);
        var typeName = Spec.class.getName().replace('.', '/');
        var writer = new ClassWriter(0);
        writer.visit(V17, ACC_PUBLIC, "PlanetTitleTestOutput", null, "java/lang/Object", null);
        helper.accept(new MethodRemapper(writer.visitMethod(helper.access, helper.name,
                helper.desc.replace(SPEC, typeName), null, null), new SimpleRemapper(SPEC, typeName)));
        var data = writer.toByteArray();
        BytecodeVerifier.verify(data);
        var type = new ClassLoader(getClass().getClassLoader()) {
            Class<?> define() { return defineClass(null, data, 0, data.length); }
        }.define();
        var render = type.getDeclaredMethod(HELPER, Spec.class, String.class);
        render.setAccessible(true);
        var seen = new HashSet<String>();
        var original = new String("unchanged World");
        try (var reader = new BufferedReader(new InputStreamReader(getClass().getResourceAsStream(
                "/v3/MarketPlanetTitleDisplayPatch-approved.tsv"), StandardCharsets.UTF_8))) {
            for (var line : reader.lines().toList()) {
                var col = line.split("\t", -1);
                assertEquals(5, col.length);
                assertTrue(seen.add(col[0]));
                boolean star = Boolean.parseBoolean(col[2]), giant = Boolean.parseBoolean(col[3]);
                assertEquals(col[4], render.invoke(null, new Spec(col[0], col[1], star, giant), original), col[0]);
                assertSame(original, render.invoke(null, new Spec(col[0], "English Giant", star, giant), original));
                assertSame(original, render.invoke(null, new Spec(col[0], col[1] + " ", star, giant), original));
                assertSame(original, render.invoke(null, new Spec(col[0], col[1], !star, giant), original));
                assertSame(original, render.invoke(null, new Spec(col[0], col[1], star, !giant), original));
                assertSame(original, render.invoke(null, new Spec("mod_" + col[0], col[1], star, giant), original));
            }
        }
        assertEquals(45, seen.size());
        assertSame(original, render.invoke(null, new Spec(null, "类地", false, false), original));
        assertSame(original, render.invoke(null, new Spec("terran", null, false, false), original));
    }

    public record Spec(String getPlanetType, String getName, boolean isStar, boolean isGasGiant) {}

    private DisplayShadowMain.ResolvedClass map() throws Exception {
        var file = temp.resolve("rc8.tiny");
        Files.writeString(file, "tiny\t2\t0\tobf\tintermediary\nc\t" + RC8_CLASS + '\t' + OWNER
                + "\n\tm\t(FF)V\tsizeChanged\t" + METHOD + '\n');
        return DisplayShadowMain.Symbols.load(file).owner(OWNER);
    }

    private static byte[] raw() throws Exception {
        try (var zip = new ZipFile(Path.of("..", "game data", "starfarer_obf.jar").toFile());
                var in = zip.getInputStream(zip.getEntry(RC8_CLASS + ".class"))) {
            return in.readAllBytes();
        }
    }

    private static ClassNode read(byte[] raw) { return DisplayShadowMain.parse(new ClassReader(raw)); }
    private static byte[] bytes(ClassNode node) {
        var writer = new ClassWriter(0);
        node.accept(writer);
        return writer.toByteArray();
    }
    private static List<MethodInsnNode> calls(MethodNode m) {
        return DisplayShadowMain.ops(m).stream().filter(MethodInsnNode.class::isInstance)
                .map(MethodInsnNode.class::cast).toList();
    }
    private static Call signature(MethodInsnNode m) {
        return new Call(m.getOpcode(), m.owner, m.name, m.desc, m.itf);
    }
    private record Call(int opcode, String owner, String name, String desc, boolean itf) {}

    private static List<Object> literals(MethodNode m) {
        return DisplayShadowMain.ops(m).stream().filter(LdcInsnNode.class::isInstance)
                .map(n -> ((LdcInsnNode) n).cst).toList();
    }
    private static LdcInsnNode literal(MethodNode m, String s) {
        return DisplayShadowMain.ops(m).stream().filter(n -> n instanceof LdcInsnNode ldc && s.equals(ldc.cst))
                .map(LdcInsnNode.class::cast).findFirst().orElseThrow();
    }
}
