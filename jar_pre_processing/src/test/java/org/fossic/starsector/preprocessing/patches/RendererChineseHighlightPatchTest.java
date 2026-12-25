package org.fossic.starsector.preprocessing.patches;

import static org.junit.jupiter.api.Assertions.*;
import static org.junit.jupiter.api.Assumptions.assumeTrue;
import static org.objectweb.asm.Opcodes.*;

import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import java.util.zip.ZipFile;
import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.fossic.starsector.preprocessing.JarPatch;
import org.fossic.starsector.preprocessing.JarRewriter;
import org.fossic.starsector.preprocessing.JarWorkspace;
import org.fossic.starsector.preprocessing.PatchContext;
import org.fossic.starsector.preprocessing.PatchException;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.InsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;

final class RendererChineseHighlightPatchTest {
    private static final String JAR = JarWorkspace.COMMON_OBF_JAR;
    private static final String OWNER = "com/fs/graphics/A/Object";
    private static final PatchContext CONTEXT = new PatchContext(JAR, OWNER + ".class");
    private static final RendererChineseHighlightPatch PATCH = new RendererChineseHighlightPatch(
            new RendererChineseHighlightPatch.Target(OWNER, "o00000", "o00000", "Ø00000", "Ô00000", "Object",
                    "oÒ0000", "õo0000", "öÒ0000", "Oo0000", "Ô00000"));

    @Test
    void alignsOnlyInsertedBreaksAndKeepsRealWhitespace() {
        assertArrayEquals(new int[]{0, 1, 3, 5}, RendererChineseHighlightPatch.lineMap("甲乙丙丁", "甲乙\n丙\n丁"));
        assertArrayEquals(new int[]{0, 1, 2, 4}, RendererChineseHighlightPatch.lineMap("甲 乙丙", "甲\n乙\n丙"));
        assertArrayEquals(new int[]{0, 2, 3}, RendererChineseHighlightPatch.lineMap("甲 乙", "甲\n 乙"));
        assertArrayEquals(new int[]{0, 1, 2, 4}, RendererChineseHighlightPatch.lineMap("甲\n乙丙", "甲\n乙\n丙"));
        assertArrayEquals(new int[]{0, 1, 3}, RendererChineseHighlightPatch.lineMap("𠀀A", "𠀀\nA"));
        assertArrayEquals(new int[]{0, 2, 3, 4}, RendererChineseHighlightPatch.lineMap("甲  乙", "甲\n  乙"));
        assertArrayEquals(new int[]{0, 1, 2, 3, 5}, RendererChineseHighlightPatch.lineMap("甲  乙丙", "甲\n 乙\n丙"));
        assertNull(RendererChineseHighlightPatch.lineMap(null, "甲\n乙"));
        assertNull(RendererChineseHighlightPatch.lineMap("Red Giant", "Red\n Gi\nant"));
        assertNull(RendererChineseHighlightPatch.lineMap("甲乙", "甲乙"));
        assertNull(RendererChineseHighlightPatch.lineMap("甲乙丙", "甲乙\n..."));
        assertNull(RendererChineseHighlightPatch.lineMap("甲乙", "甲\n丙"));
        assertNull(RendererChineseHighlightPatch.lineMap("甲乙", "甲乙\n"));
        assertNull(RendererChineseHighlightPatch.lineMap("甲  乙丙丁", "甲\n乙\n丙\n丁"));
    }

    @Test
    void onlyRelaxesReviewedBoundariesAndPreservesNumbers() {
        assertEquals('由', RendererChineseHighlightPatch.boundary("由", 0, -1, true));
        assertEquals('由', RendererChineseHighlightPatch.boundary("由", 0, 4, true));
        for (var c : "由𠀀，。；：？！、（）【】《》〈〉［］「」『』“”‘’…—·％．".codePoints().toArray()) {
            var text = Character.toString(c);
            for (int i = 0; i < text.length(); i++) assertEquals(' ', RendererChineseHighlightPatch.boundary(text, i, -2, true));
        }
        for (char c : "x9_¢￥βＡ１".toCharArray()) {
            assertEquals(c, RendererChineseHighlightPatch.boundary(c + "a", 0, -2, true));
        }
        for (String amount : List.of("1，2", "１．２", "1．2", "１，２", "1,2", "1.2")) {
            assertEquals(amount.charAt(1), RendererChineseHighlightPatch.boundary(amount, 1, -1, true));
            assertEquals('0', RendererChineseHighlightPatch.boundary(amount, 1, -2, true));
        }
    }

    @Test
    void rc10RewritesWithColorFixAndVerifiesTheWholeCommonJar(@TempDir Path temp) throws Exception {
        var color = new RendererHighlightColorNullPatch(new RendererHighlightColorNullPatch.Target(
                OWNER, "o00000", "Ô00000", "õÓ0000"));
        var patches = List.<JarPatch>of(color, PATCH);
        var result = temp.resolve(JAR);
        var report = new JarRewriter(patches).rewrite(JAR, stock(), result);
        assertEquals(List.of(color.id(), PATCH.id()), report.stream().map(r -> r.patchId()).toList());
        assertEquals(4, report.get(1).verified());
        assertTrue(BytecodeVerifier.verifyJar(JAR, result, patches) > 0);
        var renderer = read(result);
        assertTrue(renderer.methods.stream().anyMatch(m -> m.name.equals(RendererHighlightColorNullPatch.INJECTED_METHOD)));
        assertEquals(2, renderer.methods.stream().filter(m -> m.name.startsWith("fossic$highlight")
                && m.access == (ACC_PRIVATE | ACC_STATIC | ACC_SYNTHETIC)).count());
        assertThrows(PatchException.class, () -> PATCH.applyAndVerify(renderer, CONTEXT));
    }

    @Test
    void rejectsDriftBeforePublishingAnyChanges() throws Exception {
        var node = read(stock());
        var original = new ArrayList<>(node.methods);
        var last = node.methods.stream().filter(m -> m.name.equals("Ô00000") && m.desc.equals("(Ljava/lang/String;)V"))
                .findFirst().orElseThrow();
        for (var i : last.instructions) {
            if (i instanceof MethodInsnNode call && call.name.equals("lastIndexOf")) call.name = "indexOf";
        }
        assertThrows(PatchException.class, () -> PATCH.applyAndVerify(node, CONTEXT));
        assertEquals(original, node.methods);
        var drift = read(stock());
        for (var i : matcher(drift.methods).instructions) {
            if (i instanceof FieldInsnNode f && f.getOpcode() == GETFIELD && f.name.equals("Oo0000")) f.name = "other";
        }
        assertThrows(PatchException.class, () -> PATCH.applyAndVerify(drift, CONTEXT));
        assertEquals(original.size(), drift.methods.size());
        var startDrift = read(stock());
        var start = startDrift.methods.stream().filter(m -> m.name.equals("Ô00000") && m.desc.equals("(I)Z"))
                .findFirst().orElseThrow();
        for (var i : start.instructions) {
            if (i instanceof FieldInsnNode f && f.name.equals("öÒ0000")) f.name = "other";
        }
        assertThrows(PatchException.class, () -> PATCH.applyAndVerify(startDrift, CONTEXT));
        assertEquals(original.size(), startDrift.methods.size());
    }

    @Test
    void realMatcherPreservesSlotsPriorityAndDisplayOffsets() throws Exception {
        var patched = engine(true);
        assertEquals("-0-0--", patched.mark("由霸主控制", "由霸\n主控制", true, "霸主"));
        assertEquals("-0-0--", patched.mark("由霸主控制", "由霸\n主控制", false, "霸主"));
        assertEquals("------", patched.mark("由霸\n主控制", "由霸\n主控制", true, "霸主"));
        assertEquals("---", patched.mark("霸 主", "霸\n主", true, "霸主"));
        assertEquals("-----", patched.mark("无关旧值", "甲乙\n丙丁", true, "乙丙"));
        assertEquals("-----", patched.mark("甲乙  丙丁", "甲乙\n丙丁", true, "甲乙丙丁"));
        assertEquals("-----", patched.mark("甲乙丙丁", "甲乙...", true, "甲乙丙丁"));
        assertEquals("000000--11-111", patched.mark("非气态巨行星, 气态巨行星", "非气态巨行星, 气态\n巨行星", true,
                "非气态巨行星", "气态巨行星"));
        patched.check("--------00000", "非气态巨行星, 气态巨行星", "气态巨行星");
        patched.check("-------00-", "由霸主控制，{霸主}", "霸主");
        patched.check("-00----11-", "由霸主控制，{霸主}", "霸主", "霸主");
        patched.check("-00-11--22-", "由霸主和独立，{霸主}", "霸主", null, "", "独立", "霸主");
        patched.check("-00--", "由霸主控制", null, "", "霸主");
        patched.check("-11--", "由霸主控制", "未命中", "霸主");
        patched.check("-----00000-", "出售价格：95000。", "95000");
        patched.check("---00000-", "售价（95000）", "95000");
        patched.check("----------", "费用123，456元", "123", "456");
        patched.check("-------", "123，456", "123", "456");
        patched.check("-------", "１２３．４５６", "１２３", "４５６");
        patched.check("------", "售价123¢", "123");
        patched.check("--00--", "𠀀霸主𠀀", "霸主");
    }

    @Test
    void retriesBothSidesOfHanAndAlphanumericEdgesWithoutSplittingTokens() throws Exception {
        var patched = engine(true);
        patched.check("00011", "100能量", "100", "能量");
        patched.check("--00011--", "造成100能量伤害", "100", "能量");
        patched.check("00111", "能量100", "能量", "100");
        patched.check("--00011", "提高25%装甲", "25%", "装甲");
        patched.check("00011-", "EMP伤害2", "EMP", "伤害");
        patched.check("-00-", "A𠀀2", "𠀀");
        patched.check("------00", "100能量 能量", "能量");
        patched.check("---00-11", "100能量 能量", "能量", "能量");
        assertEquals("000-1-1", patched.mark("100能量", "100\n能\n量", true, "100", "能量"));
        patched.check("------", "1000能量", "100", "00");
        patched.check("------", "EMP2伤害", "MP2", "EMP");
        patched.check("--------", "1,000能量值", "000");
        patched.check("-------", "12.5能量值", "5");
    }

    @Test
    void rejectsFractionalAndThousandsSuffixesOnlyOnChineseRetry() throws Exception {
        var patched = engine(true);
        patched.check("------------00-", "价格123.45元，另付45元", "45");
        patched.check("-------------000-", "费用123,456元，另付456元", "456");
        patched.check("---------000", "代价1.23%折扣23%", "23%");
        patched.check("-------", "价格1.23元", "23");
        patched.check("-------0", "1.2元 1.2", "2", "2");
        patched.check("-------0-1-", "1.2元 1.2 2元", "2", "2");
        patched.check("--000000-", "价格123.45元", "123.45");
        assertEquals("------------------000--", patched.mark("费用123,456元，另付456元",
                "费用\n12\n3,4\n56元，\n另付\n456\n元", true, "456"));
        for (String text : List.of("12.34% 34%", "123,456 456")) {
            var term = text.substring(text.indexOf(' ') + 1);
            assertEquals(engine(false).mark(text, text, true, term), patched.mark(text, text, true, term));
        }
    }

    @Test
    void reservesStrictMatchesBeforeRelaxingRepeatedTerms() throws Exception {
        var patched = engine(true);
        patched.check("------00--11", "重型工业, 工业, 工业", "工业", "工业");
        patched.check("--00--11", "重型工业, 工业", "工业", "工业");
        patched.check("-000--111-", "甲乙 丙 {乙 丙}", "乙 丙", "乙\n丙");
        patched.check("-000--111-", "甲乙 丙 {乙 丙}", "乙\n丙", null, "", "乙 丙");
        patched.check("----------00---11---22-", "由霸主控制，独立，{霸主}，{独立}，{霸主}", "霸主", "独立", "霸主");
        patched.check("------00--11----", "重型工业, 工业, 工业, 工业", "工业", "工业");
        assertEquals("-------0-0--", patched.mark("核心区：  霸主舰队", "核心区：\n  霸\n主舰队", true, "霸主"));
    }

    @Test
    void singleRangeReplacesStaleSlotsOnlyOnSuccess() throws Exception {
        for (String name : List.of("Ø00000", "Ô00000")) {
            var e = engine(true);
            e.check("0", "甲", "甲");
            int[] old = e.indices();
            assertEquals("2:4", e.edge(name, "开始霸主控制", "开始霸\n主控制", "霸主"));
            assertArrayEquals(new int[7], e.indices());
            assertNotSame(old, e.indices());
            assertTrue(e.starts(2));
            assertEquals(0, e.indices()[2]);
            e.check("0011", "霸主独立", "霸主", "独立");
            assertEquals("2:3", e.edge(name, "霸主独立", "霸主独立", "独立"));
            assertArrayEquals(new int[4], e.indices());
            e.check("0", "甲", "甲");
            assertEquals("0:8", e.edge(name, "Red Giant", "Red\nGiant", "red giant"));
            assertArrayEquals(new int[9], e.indices());
            e.check("0011", "霸主独立", "霸主", "独立");
            old = e.indices();
            e.type.getMethod(name, String.class).invoke(e.renderer, "缺失");
            assertSame(old, e.indices());
            assertArrayEquals(new int[]{0, 0, 1, 1}, old);
            assertTrue(e.starts(2));
        }
    }

    @Test
    void startsNewPaintRunOnlyForAdjacentDistinctSlots() throws Exception {
        var e = engine(true);
        e.check("0011", "霸主独立", "霸主", "独立");
        assertTrue(e.starts(0));
        assertFalse(e.starts(1));
        assertTrue(e.starts(2));
        assertFalse(e.starts(3));
        assertFalse(e.starts(4));
        e.type.getField("Oo0000").set(e.renderer, null);
        assertFalse(e.starts(2));
        e.type.getField("Oo0000").set(e.renderer, new int[]{0});
        assertFalse(e.starts(2));
        e.check("00-11", "霸主 独立", "霸主", "独立");
        assertFalse(e.starts(2));
        assertTrue(e.starts(3));
    }

    @Test
    void firstAndLastUseInclusiveOffsetsAndRetainStockFallbacks() throws Exception {
        var patched = engine(true);
        var base = engine(false);
        for (var pair : List.of(new String[]{"甲霸\n主乙霸主丙", "1:3", "5:6"}, new String[]{"甲霸主乙霸\n主丙", "1:2", "4:6"},
                new String[]{"甲霸\n主乙霸\n主丙", "1:3", "5:7"})) {
            assertEquals(pair[1], patched.edge("Ø00000", "甲霸主乙霸主丙", pair[0], "霸主"));
            assertEquals(pair[2], patched.edge("Ô00000", "甲霸主乙霸主丙", pair[0], "霸主"));
        }
        for (String direction : List.of("Ø00000", "Ô00000")) {
            for (String term : List.of("", "缺失", "霸.主", "Red Giant", "red giant")) {
                String source = "霸主 Red Giant", shown = "霸\n主 Red\nGiant";
                assertEquals(base.edge(direction, source, shown, term), patched.edge(direction, source, shown, term));
            }
        }
    }

    @Test
    void asciiStrictAndLooseMatchTheStockRenderer() throws Exception {
        var base = engine(false);
        var patched = engine(true);
        for (String word : List.of("abc", "a.", "red", "Red Giant", "123", "12.3", "3%", "A/B", "123,456", "$100", "-1", "100%", "foo_bar")) {
            for (String left : List.of("", ".", " ", "{", ";", "A", "2", "(", "\n", "$")) {
                for (String right : List.of("", ",0", ".5", "%", "}", ".", "!", "a", "  ", "_", "\n", "2")) {
                    for (boolean strict : new boolean[]{true, false}) {
                        var text = left + word + right;
                        String[] terms = {word, "a", null, "", "1"};
                        assertEquals(base.mark(text, text, strict, terms), patched.mark(text, text, strict, terms), text);
                    }
                }
            }
        }
    }

    private static Path stock() {
        String dir = System.getProperty("renderer.stockDir");
        assumeTrue(dir != null, "set -Drenderer.stockDir to the RC10 starsector-core directory");
        return Path.of(dir).resolve(JAR);
    }

    private static ClassNode read(Path path) throws Exception {
        try (var jar = new ZipFile(path.toFile())) {
            var node = new ClassNode();
            new ClassReader(jar.getInputStream(jar.getEntry(CONTEXT.classPath()))).accept(node, 0);
            return node;
        }
    }

    private static MethodNode matcher(List<MethodNode> methods) {
        return methods.stream().filter(m -> m.desc.equals("(Z[Ljava/lang/String;)V")).findFirst().orElseThrow();
    }

    // The obfuscated class has illegal JVM names unrelated to highlighting. Load just the actual
    // methods and their fields, omitting GL invalidation, with normal verification and no game deps.
    private static Engine engine(boolean patch) throws Exception {
        var node = read(stock());
        var original = new ArrayList<>(node.methods);
        if (patch) {
            PATCH.applyAndVerify(node, CONTEXT).requireSuccess();
            assertEquals(original.size() + 2, node.methods.size());
            var changed = original.stream().filter(m -> !node.methods.contains(m)).toList();
            assertEquals(4, changed.size());
            assertEquals(Set.of("o00000(Z[Ljava/lang/String;)V", "Ø00000(Ljava/lang/String;)V",
                    "Ô00000(Ljava/lang/String;)V", "Ô00000(I)Z"), Set.copyOf(changed.stream().map(m -> m.name + m.desc).toList()));
        }
        var writer = new ClassWriter(0);
        writer.visit(V17, ACC_PUBLIC, OWNER, null, "java/lang/Object", null);
        var init = writer.visitMethod(ACC_PUBLIC, "<init>", "()V", null, null);
        init.visitCode();
        init.visitVarInsn(ALOAD, 0);
        init.visitMethodInsn(INVOKESPECIAL, "java/lang/Object", "<init>", "()V", false);
        init.visitInsn(RETURN);
        init.visitMaxs(1, 1);
        init.visitEnd();
        var fields = Set.of("oÒ0000", "õo0000", "öÒ0000", "Oo0000", "ØÓ0000", "OÒ0000");
        for (var f : node.fields) if (fields.contains(f.name)) writer.visitField(ACC_PUBLIC, f.name, f.desc, null, null).visitEnd();
        var names = Set.of("o00000([Ljava/lang/String;)V", "o00000(Z[Ljava/lang/String;)V", "Object(II)V", "Ô00000(I)Z",
                "Ø00000(Ljava/lang/String;)V", "Ô00000(Ljava/lang/String;)V");
        for (var m : node.methods) {
            if (!names.contains(m.name + m.desc) && !m.name.startsWith("fossic$highlight")) continue;
            for (var i : m.instructions.toArray()) {
                if (i instanceof MethodInsnNode call && call.name.equals("invalidateList")) {
                    assertEquals(GETFIELD, i.getPrevious().getOpcode());
                    m.instructions.remove(i.getPrevious());
                    m.instructions.set(i, new InsnNode(POP));
                }
            }
            m.accept(writer);
        }
        writer.visitEnd();
        var bytes = writer.toByteArray();
        BytecodeVerifier.verify(bytes);
        Class<?> type = new ClassLoader(ClassLoader.getPlatformClassLoader()) {
            Class<?> define() { return defineClass(OWNER.replace('/', '.'), bytes, 0, bytes.length); }
        }.define();
        return new Engine(type, type.getConstructor().newInstance());
    }

    private record Engine(Class<?> type, Object renderer) {
        int[] indices() throws Exception { return (int[]) type.getField("Oo0000").get(renderer); }

        boolean starts(int i) throws Exception {
            var method = type.getDeclaredMethod("Ô00000", int.class);
            method.setAccessible(true);
            return (boolean) method.invoke(renderer, i);
        }

        void check(String expected, String text, String... terms) throws Exception {
            assertEquals(expected, mark(text, text, true, terms), text);
        }

        String mark(String source, String layout, boolean strict, String... terms) throws Exception {
            type.getField("oÒ0000").set(renderer, source);
            type.getField("õo0000").set(renderer, layout);
            if (strict) type.getMethod("o00000", String[].class).invoke(renderer, (Object) terms);
            else type.getMethod("o00000", boolean.class, String[].class).invoke(renderer, false, terms);
            var mask = (boolean[]) type.getField("öÒ0000").get(renderer);
            var indices = (int[]) type.getField("Oo0000").get(renderer);
            assertEquals(layout.length(), mask.length);
            assertEquals(layout.length(), indices.length);
            var marks = new StringBuilder();
            for (int i = 0; i < mask.length; i++) marks.append(mask[i] ? (char) ('0' + indices[i]) : '-');
            return marks.toString();
        }

        String edge(String name, String source, String layout, String term) throws Exception {
            type.getField("oÒ0000").set(renderer, source);
            type.getField("õo0000").set(renderer, layout);
            type.getMethod("Object", int.class, int.class).invoke(renderer, -1, -1);
            type.getMethod(name, String.class).invoke(renderer, term);
            return type.getField("ØÓ0000").get(renderer) + ":" + type.getField("OÒ0000").get(renderer);
        }
    }
}
