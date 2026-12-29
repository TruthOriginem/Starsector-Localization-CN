package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.UnidentifiedVesselDisplayPatch.*;
import static org.junit.jupiter.api.Assertions.*;
import static org.junit.jupiter.api.Assumptions.assumeTrue;
import static org.objectweb.asm.Opcodes.*;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.Map;
import java.util.zip.ZipFile;
import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.Type;
import org.objectweb.asm.commons.ClassRemapper;
import org.objectweb.asm.commons.SimpleRemapper;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FrameNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LabelNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.LineNumberNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;

class UnidentifiedVesselDisplayPatchTest {
    private static final String DESCRIPTION = "com/fs/starfarer/api/loading/Description";
    private static final String EN = "unidentified vessel";
    private static final String ZH = "不明舰船";

    @TempDir Path temp;

    @Test void sentinelFileIsExactAndMandatory() throws Exception {
        var file = temp.resolve("unidentified-vessel.txt");
        assertThrows(IOException.class, () -> readSentinel(file));
        for (var valid : List.of(EN, ZH)) {
            Files.writeString(file, valid, StandardCharsets.UTF_8);
            assertEquals(valid, readSentinel(file));
        }
        for (var bad : List.of("", "Unidentified Vessel", "不明舰船 ", "未知舰船", "\uFEFF" + EN, EN + "\n", ZH + "\r\n" + EN)) {
            Files.writeString(file, bad, StandardCharsets.UTF_8);
            assertThrows(IllegalArgumentException.class, () -> readSentinel(file), bad);
        }
        Files.write(file, new byte[] {(byte) 0xff});
        assertThrows(IOException.class, () -> readSentinel(file));
    }

    @Test void protectsBothSentinelsAndResolvedAliases() {
        for (int n : new int[]{218, 228}) {
            assertThrows(IllegalArgumentException.class, () -> checkOrdinaryBinding("alias", SOURCE, METHOD, DESC, n));
            assertThrows(IllegalArgumentException.class, () -> checkOrdinaryBinding("alias", OWNER, "method_000830", DESC, n));
        }
        assertThrows(IllegalArgumentException.class, () -> checkOrdinaryBinding("starfarer_obf.jar#004483", "other", METHOD, DESC, 0));
        assertDoesNotThrow(() -> checkOrdinaryBinding("alias", "other", METHOD, DESC, 228));
    }

    private DisplayShadowMain.ResolvedClass mapping() throws Exception {
        var tiny = Files.writeString(temp.resolve("vessel.tiny"), "tiny\t2\t0\tobf\tintermediary\n"
                + "c\t" + SOURCE + "\t" + OWNER + "\n\tm\t(Z)V\tcreateImpl\tmethod_000830\n", StandardCharsets.UTF_8);
        return DisplayShadowMain.Symbols.load(tiny).owner(OWNER);
    }

    @Test void rejectsDriftWithoutEditingEitherInput() throws Exception {
        String stockJar = System.getProperty("unidentifiedVessel.stockObf");
        assumeTrue(stockJar != null);
        var map = mapping();
        var stock = readClass(Path.of(stockJar));
        var stockBytes = bytes(stock);
        for (int ordinal : new int[]{218, 227, 228, 229, 232, 246}) {
            var changed = readClass(Path.of(stockJar));
            var op = ops(createImpl(changed)).get(ordinal);
            if (op instanceof LdcInsnNode ldc) ldc.cst = ZH;
            else ((MethodInsnNode) op).name = "other";
            var original = bytes(changed);
            assertThrows(IllegalArgumentException.class, () -> patch(map, stock, changed, ZH));
            assertThrows(IllegalArgumentException.class, () -> patch(map, changed, stock, ZH));
            assertArrayEquals(original, bytes(changed));
            assertArrayEquals(stockBytes, bytes(stock));
        }
        var target = readClass(Path.of(stockJar));
        assertThrows(IllegalArgumentException.class, () -> patch(map, stock, target, "未知舰船"));
        assertArrayEquals(stockBytes, bytes(target));
    }

    @Test void changesOnlyTheSentinelAndReplaysStockFallbacksInBothLanguages() throws Exception {
        String stockJar = System.getProperty("unidentifiedVessel.stockObf");
        assumeTrue(stockJar != null);
        var map = mapping();
        var stock = readClass(Path.of(stockJar));
        var original = bytes(stock);
        for (String selected : List.of(EN, ZH)) {
            var node = readClass(Path.of(stockJar));
            var before = ops(createImpl(node));
            patch(map, stock, node, selected);
            var encoded = bytes(node);
            BytecodeVerifier.verify(encoded);
            assertArrayEquals(original, bytes(stock));
            assertEquals(before, ops(createImpl(node)));
            assertEquals(selected, ((LdcInsnNode) before.get(228)).cst);
            assertEquals("equals", ((MethodInsnNode) before.get(229)).name);
            var parsed = DisplayShadowMain.parse(new ClassReader(encoded));
            assertDescriptionCases(projectDescriptionSlice("fixture.VesselSlice", parsed), selected);
            ((LdcInsnNode) ops(createImpl(parsed)).get(228)).cst = EN;
            assertArrayEquals(original, bytes(parsed));
        }
    }

    private static void assertDescriptionCases(java.lang.reflect.Method resolve, String selected) throws Exception {
        var matches = selected.equals(ZH) ? List.of(ZH) : List.of("Unidentified Vessel", EN, "UNIDENTIFIED VESSEL");
        for (String match : matches) {
            assertEquals("TEXT3", resolve.invoke(null, new DescriptionStub("TEXT1", match, "TEXT3")), match);
            assertEquals("TEXT3", resolve.invoke(null, new DescriptionStub(match, "No description... yet", "TEXT3")));
            assertEquals("TEXT3", resolve.invoke(null, new DescriptionStub(match, "", "TEXT3")));
            assertEquals("TEXT3", resolve.invoke(null, new DescriptionStub(match, null, "TEXT3")));
        }
        for (String keep : List.of(selected.equals(ZH) ? EN : ZH, "不明物体", "Unidentified Entity", "不明舰船 ",
                " 不明舰船", "未知舰船", "普通舰船描述")) {
            assertEquals(keep, resolve.invoke(null, new DescriptionStub("TEXT1", keep, "TEXT3")), keep);
        }
        assertNull(resolve.invoke(null, new DescriptionStub(null, null, "TEXT3")));
    }

    private static java.lang.reflect.Method projectDescriptionSlice(String className, ClassNode patched) throws Exception {
        var rename = new SimpleRemapper(Map.of(
                SOURCE, className.replace('.', '/'),
                DESCRIPTION, Type.getInternalName(DescriptionStub.class)));
        var cw = new ClassWriter(ClassWriter.COMPUTE_FRAMES);
        var out = new ClassRemapper(cw, rename);
        out.visit(V17, ACC_PUBLIC, SOURCE, null, "java/lang/Object", null);

        var code = ops(createImpl(patched));
        var m = new MethodNode(ACC_PUBLIC | ACC_STATIC, "eval", "(L" + DESCRIPTION + ";)Ljava/lang/String;", null, null);
        m.visitVarInsn(ALOAD, 0);
        m.visitVarInsn(ASTORE, 7);
        var labels = new IdentityHashMap<LabelNode, LabelNode>();
        for (var p = code.get(209); p != code.get(234); p = p.getNext()) {
            if (p instanceof LabelNode l) labels.put(l, new LabelNode());
        }
        var end = new LabelNode();
        labels.put(((JumpInsnNode) code.get(225)).label, end);
        labels.put(((JumpInsnNode) code.get(230)).label, end);
        for (var p = code.get(209); p != code.get(234); p = p.getNext()) {
            if (!(p instanceof FrameNode || p instanceof LineNumberNode)) m.instructions.add(p.clone(labels));
        }
        m.instructions.add(end);
        m.visitVarInsn(ALOAD, 9);
        m.visitInsn(ARETURN);
        m.visitMaxs(0, 0);
        m.accept(out);
        out.visitEnd();

        var bytes = cw.toByteArray();
        BytecodeVerifier.verify(bytes);
        return define(className, bytes).getDeclaredMethod("eval", DescriptionStub.class);
    }

    public record DescriptionStub(String getText1FirstPara, String getText2, String getText3) {}

    private static Class<?> define(String binaryName, byte[] bytes) {
        return new ClassLoader(UnidentifiedVesselDisplayPatchTest.class.getClassLoader()) {
            Class<?> load() {
                return defineClass(binaryName, bytes, 0, bytes.length);
            }
        }.load();
    }

    private static MethodNode createImpl(ClassNode node) {
        return node.methods.stream()
                .filter(m -> METHOD.equals(m.name) && DESC.equals(m.desc))
                .findFirst().orElseThrow();
    }

    private static ClassNode readClass(Path jar) throws Exception {
        try (var zip = new ZipFile(jar.toFile())) {
            var entry = zip.getEntry(SOURCE + ".class");
            assertNotNull(entry);
            try (var in = zip.getInputStream(entry)) {
                return DisplayShadowMain.parse(new ClassReader(in));
            }
        }
    }

    private static byte[] bytes(ClassNode node) {
        var cw = new ClassWriter(0);
        node.accept(cw);
        return cw.toByteArray();
    }
}
