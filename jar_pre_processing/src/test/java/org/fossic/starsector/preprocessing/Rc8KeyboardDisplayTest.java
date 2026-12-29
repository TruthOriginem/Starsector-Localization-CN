package org.fossic.starsector.preprocessing;

import static org.junit.jupiter.api.Assertions.*;
import static org.objectweb.asm.Opcodes.*;

import java.util.Arrays;
import java.util.List;
import java.util.function.Consumer;
import org.junit.jupiter.api.Test;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.ConstantDynamic;
import org.objectweb.asm.Handle;
import org.objectweb.asm.commons.ClassRemapper;
import org.objectweb.asm.commons.SimpleRemapper;
import org.objectweb.asm.tree.*;

class Rc8KeyboardDisplayTest {
    private static final String LONG = "Oo" + "O".repeat(254);
    private static final String ROOT = "com/fs/starfarer/title/" + LONG + "/";
    private static final String PANEL = ROOT + "C";
    private static final String BINDING = ROOT + LONG + "$Oo";
    private static final String DESC = "(L" + BINDING + ";)Ljava/lang/String;";
    private static final String HELPER = "rc8DisplayName";
    private static final String PAIR = "com/fs/util/container/Pair";
    private static final String UI = "com/fs/starfarer/ui/";
    private static final String API = "com/fs/starfarer/api/ui/";
    private static final String RENDERER = "com/fs/graphics/A/oo" + "O".repeat(254);

    @Test
    void redirectsOnlyBothInitialAndBothRefreshLabelsAndRestoresAfterSerialization() {
        ClassNode panel = fixture();
        byte[] original = encode(panel);
        Rc8KeyboardDisplay.apply(panel);
        ClassNode patched = new ClassNode();
        new ClassReader(encode(panel)).accept(patched, 0);
        MethodNode helper = method(patched, HELPER);
        assertEquals(ACC_PRIVATE | ACC_STATIC | ACC_SYNTHETIC, helper.access);
        assertEquals(DESC, helper.desc);
        ClassNode expected = fixture();
        for (String name : List.of("<init>", "updateButtons")) {
            var sites = calls(expected, name, "getName");
            assertEquals(2, sites.size());
            sites.forEach(site -> site.name = HELPER);
        }
        expected.methods.add(helper);
        assertArrayEquals(encode(expected), encode(patched));
        Rc8KeyboardDisplay.undo(patched);
        assertArrayEquals(original, encode(patched));
    }

    @Test
    void usesCurrentNullBindingLabelOnlyForTheExactSentinel() throws Exception {
        ClassNode panel = fixture();
        Rc8KeyboardDisplay.apply(panel);
        // Load only the helper and getName stub, substituting String for the game binding type.
        panel.methods.removeIf(m -> !m.name.equals(HELPER) && !m.name.equals("getName"));
        var writer = new ClassWriter(0);
        panel.accept(new ClassRemapper(writer, new SimpleRemapper(BINDING, "java/lang/String")));
        byte[] bytes = writer.toByteArray();
        Class<?> type = new ClassLoader() {
            Class<?> define() { return defineClass(null, bytes, 0, bytes.length); }
        }.define();
        var display = type.getDeclaredMethod(HELPER, String.class);
        display.setAccessible(true);
        assertEquals("<自定义未绑定>", display.invoke(null, (Object) null));
        assertEquals("<自定义未绑定>", display.invoke(null, new String("<none>")));
        for (String key : List.of("2", "Ctrl + 2", "Shift + <none>", "<NONE>", "<none> ", "")) {
            assertEquals(key, display.invoke(null, key));
        }
        assertEquals("<none>", type.getMethod("getName", String.class).invoke(null, "<none>"));
    }

    @Test
    void rejectsDriftBeforeChangingAnySite() {
        rejectApply(n -> n.name += "Other");
        rejectApply(n -> method(n, "getName").access &= ~ACC_STATIC);
        rejectApply(n -> ((FieldInsnNode) calls(n, "<init>", "o00000").get(1).getNext()).name = "do.while$public");
        rejectApply(n -> calls(n, "<init>", "o00000").get(1).desc = "()V");
        rejectApply(n -> calls(n, "updateButtons", "Object").get(1).name = "otherSink");
        rejectApply(n -> calls(n, "updateButtons", "getName").get(1).name = "otherName");
        rejectApply(n -> ((FieldInsnNode) calls(n, "updateButtons", "getName").get(1)
                .getPrevious().getPrevious()).name = "one");
        rejectApply(n -> method(n, "getName").instructions.insert(
                new MethodInsnNode(INVOKESTATIC, PANEL, "getName", DESC, false)));
        rejectApply(Rc8KeyboardDisplay::apply);
    }

    @Test
    void rejectsDamagedHelperPartialRollbackAndHiddenReferences() {
        rejectUndo(n -> n.methods.remove(method(n, HELPER)));
        rejectUndo(n -> method(n, HELPER).access &= ~ACC_PRIVATE);
        rejectUndo(n -> method(n, HELPER).instructions.insert(new InsnNode(NOP)));
        rejectUndo(n -> calls(n, "updateButtons", HELPER).get(1).name = "getName");
        rejectUndo(n -> calls(n, "<init>", HELPER).get(1).itf = true);
        rejectUndo(n -> method(n, "getName").instructions.insert(
                new MethodInsnNode(INVOKESTATIC, PANEL, HELPER, DESC, false)));
        Handle bootstrap = new Handle(H_INVOKESTATIC, "Example", "bootstrap", "()V", false);
        Handle reference = new Handle(H_INVOKESTATIC, PANEL, HELPER, DESC, false);
        rejectUndo(n -> method(n, "getName").instructions.insert(new InvokeDynamicInsnNode(
                "alias", "()V", bootstrap, new ConstantDynamic("alias", "Ljava/lang/Object;", bootstrap, reference))));
    }

    @Test
    void preservesUnrelatedMethodsAndIgnoresDebugNodesAtCallSites() {
        ClassNode panel = fixture();
        MethodNode unrelated = new MethodNode(ACC_PUBLIC | ACC_STATIC, "unrelated", "()I", null, null);
        unrelated.instructions.add(new InsnNode(ICONST_1));
        unrelated.instructions.add(new InsnNode(IRETURN));
        unrelated.maxStack = 1;
        panel.methods.add(unrelated);
        calls(panel, "updateButtons", "getName").forEach(call -> {
            LabelNode label = new LabelNode();
            method(panel, "updateButtons").instructions.insertBefore(call, label);
            method(panel, "updateButtons").instructions.insertBefore(call, new LineNumberNode(42, label));
        });
        byte[] original = encode(panel);
        Rc8KeyboardDisplay.apply(panel);
        assertEquals(2, calls(panel, "<init>", HELPER).size());
        assertEquals(2, calls(panel, "updateButtons", HELPER).size());
        assertEquals(ICONST_1, method(panel, "unrelated").instructions.getFirst().getOpcode());
        Rc8KeyboardDisplay.undo(panel);
        assertArrayEquals(original, encode(panel));
    }

    @Test
    void rejectsMethodHandlesAndExtraCallsWithoutMutatingTheClass() {
        Handle getName = new Handle(H_INVOKESTATIC, PANEL, "getName", DESC, false);
        Handle bootstrap = new Handle(H_INVOKESTATIC, "Example", "bootstrap", "()V", false);
        rejectApply(n -> method(n, "getName").instructions.insert(new LdcInsnNode(getName)));
        rejectApply(n -> method(n, "getName").instructions.insert(new InvokeDynamicInsnNode(
                "alias", "()V", bootstrap, new ConstantDynamic("alias", "Ljava/lang/Object;", bootstrap, getName))));
        rejectApply(n -> method(n, "updateButtons").instructions.insert(
                new MethodInsnNode(INVOKESTATIC, PANEL, "getName", DESC, false)));
        rejectUndo(n -> method(n, "getName").instructions.insert(new LdcInsnNode(
                new Handle(H_INVOKESTATIC, PANEL, HELPER, DESC, false))));
    }

    @Test
    void rejectsRepeatedApplyAndUndoWithoutMutatingTheClass() {
        ClassNode panel = fixture();
        assertRejected(panel, Rc8KeyboardDisplay::undo);
        Rc8KeyboardDisplay.apply(panel);
        assertRejected(panel, Rc8KeyboardDisplay::apply);
        Rc8KeyboardDisplay.undo(panel);
        assertRejected(panel, Rc8KeyboardDisplay::undo);
    }
    private static void rejectApply(Consumer<ClassNode> drift) {
        ClassNode n = fixture();
        drift.accept(n);
        assertRejected(n, Rc8KeyboardDisplay::apply);
    }

    private static void rejectUndo(Consumer<ClassNode> damage) {
        ClassNode n = fixture();
        Rc8KeyboardDisplay.apply(n);
        damage.accept(n);
        assertRejected(n, Rc8KeyboardDisplay::undo);
    }

    private static void assertRejected(ClassNode n, Consumer<ClassNode> operation) {
        byte[] before = encode(n);
        assertThrows(IllegalStateException.class, () -> operation.accept(n));
        assertArrayEquals(before, encode(n));
    }

    private static byte[] encode(ClassNode n) {
        var writer = new ClassWriter(0);
        n.accept(writer);
        return writer.toByteArray();
    }

    private static MethodNode method(ClassNode n, String name) {
        return n.methods.stream().filter(m -> m.name.equals(name)).findFirst().orElseThrow();
    }

    private static List<MethodInsnNode> calls(ClassNode n, String caller, String name) {
        return Arrays.stream(method(n, caller).instructions.toArray()).filter(MethodInsnNode.class::isInstance)
                .map(MethodInsnNode.class::cast).filter(m -> m.name.equals(name)).toList();
    }

    private static ClassNode fixture() {
        ClassNode n = new ClassNode();
        n.visit(V17, ACC_PUBLIC, PANEL, null, "java/lang/Object", null);
        var getName = n.visitMethod(ACC_PUBLIC | ACC_STATIC, "getName", DESC, null, null);
        getName.visitVarInsn(ALOAD, 0);
        getName.visitLdcInsn("<自定义未绑定>");
        getName.visitMethodInsn(INVOKESTATIC, "java/util/Objects", "toString",
                "(Ljava/lang/Object;Ljava/lang/String;)Ljava/lang/String;", false);
        getName.visitInsn(ARETURN);
        getName.visitMaxs(2, 1);

        var init = n.visitMethod(ACC_PUBLIC, "<init>", "(L" + ROOT + LONG + "$oo;L" + PAIR + ";FL" + PANEL + "$o;)V", null, null);
        init.visitVarInsn(ALOAD, 0);
        init.visitMethodInsn(INVOKESPECIAL, "java/lang/Object", "<init>", "()V", false);
        var update = n.visitMethod(ACC_PUBLIC, "updateButtons", "()V", null, null);
        for (String slot : List.of("one", "two")) {
            String button = slot.equals("one") ? "do.while$public" : "if.while$public";
            init.visitVarInsn(ALOAD, 0);
            init.visitVarInsn(ALOAD, 2);
            update.visitVarInsn(ALOAD, 0);
            update.visitFieldInsn(GETFIELD, PANEL, button, "L" + UI + "n;");
            update.visitMethodInsn(INVOKEVIRTUAL, UI + "n", "getRenderer", "()L" + UI + "n$Oo;", false);
            update.visitTypeInsn(CHECKCAST, UI + "u");
            update.visitMethodInsn(INVOKEVIRTUAL, UI + "u", "OÒ0000", "()L" + RENDERER + ";", false);
            update.visitVarInsn(ALOAD, 0);
            update.visitFieldInsn(GETFIELD, PANEL, "OöÕo00", "L" + PAIR + ";");
            for (var m : List.of(init, update)) {
                m.visitFieldInsn(GETFIELD, PAIR, slot, "Ljava/lang/Object;");
                m.visitTypeInsn(CHECKCAST, BINDING);
                m.visitMethodInsn(INVOKESTATIC, PANEL, "getName", DESC, false);
            }
            init.visitVarInsn(ALOAD, 0);
            init.visitFieldInsn(GETFIELD, PANEL, "ôõÕo00", "Ljava/lang/String;");
            init.visitFieldInsn(GETSTATIC, API + "Alignment", "MID", "L" + API + "Alignment;");
            init.visitFieldInsn(GETSTATIC, API + "CutStyle", "ALL", "L" + API + "CutStyle;");
            init.visitVarInsn(ALOAD, 0);
            init.visitMethodInsn(INVOKESTATIC, UI + "Q", "o00000", "(Ljava/lang/String;Ljava/lang/String;L"
                    + API + "Alignment;L" + API + "CutStyle;L" + UI + "U;)L" + UI + "n;", false);
            init.visitFieldInsn(PUTFIELD, PANEL, button, "L" + UI + "n;");
            update.visitMethodInsn(INVOKEVIRTUAL, RENDERER, "Object", "(Ljava/lang/String;)V", false);
        }
        init.visitInsn(RETURN);
        init.visitMaxs(6, 5);
        update.visitInsn(RETURN);
        update.visitMaxs(2, 1);
        return n;
    }
}
