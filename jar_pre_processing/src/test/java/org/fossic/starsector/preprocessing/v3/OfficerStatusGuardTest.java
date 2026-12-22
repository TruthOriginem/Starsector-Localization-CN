package org.fossic.starsector.preprocessing.v3;

import static org.junit.jupiter.api.Assertions.*;
import static org.objectweb.asm.Opcodes.*;

import java.nio.file.Path;
import java.util.Map;
import java.util.jar.JarFile;
import org.fossic.starsector.preprocessing.v3.SharedPredicateGuard.Change;
import org.junit.jupiter.api.Assumptions;
import org.junit.jupiter.api.Test;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.Label;
import org.objectweb.asm.tree.*;

final class OfficerStatusGuardTest {
    private static final String OWNER = "com/fs/starfarer/coreui/t";
    private static final String LABEL = "com/fs/starfarer/ui/d";
    private static final Map<Integer, Change> CHANGES = Map.of(
            169, new Change("starfarer_obf.jar#003102", "Fearless", "无畏"),
            197, new Change("starfarer_obf.jar#003105", ", unassigned", "，未分配"),
            209, new Change("starfarer_obf.jar#003106", "Commanding from the ", "已指挥 "));

    private static void label(MethodNode m) {
        m.visitVarInsn(ALOAD, 0);
        m.visitFieldInsn(GETFIELD, OWNER, "ØÖÒ000", "L" + LABEL + ";");
    }

    private static MethodNode fixture() {
        var m = new MethodNode(ASM9, ACC_PUBLIC, "updateStatusString", "()V", null, null);
        var done = new Label();
        for (int i = 0; i < 197; i++) m.visitInsn(NOP);
        m.visitLdcInsn(", unassigned");
        m.visitVarInsn(ASTORE, 5);
        var refresh = new Label();
        m.visitJumpInsn(GOTO, refresh);
        for (int i = 200; i < 298; i++) m.visitInsn(NOP);
        // This path does not pass the unassigned text to the width formatter.
        m.visitVarInsn(ALOAD, 6);
        m.visitVarInsn(ALOAD, 5);
        m.visitMethodInsn(INVOKEVIRTUAL, "com/fs/starfarer/util/N", "o00000",
                "(Ljava/lang/String;)Ljava/lang/String;", false);
        m.visitVarInsn(ASTORE, 5);
        for (int i = 302; i < 330; i++) m.visitInsn(NOP);
        m.visitLabel(refresh);
        label(m);
        m.visitMethodInsn(INVOKEVIRTUAL, LABEL, "getText", "()Ljava/lang/String;", false);
        m.visitVarInsn(ALOAD, 5);
        m.visitMethodInsn(INVOKEVIRTUAL, "java/lang/String", "equals", "(Ljava/lang/Object;)Z", false);
        m.visitJumpInsn(IFNE, done);
        label(m);
        m.visitVarInsn(ALOAD, 5);
        m.visitMethodInsn(INVOKEVIRTUAL, LABEL, "setText", "(Ljava/lang/String;)V", false);
        label(m);
        m.visitMethodInsn(INVOKEVIRTUAL, LABEL, "autoSize", "()Lcom/fs/starfarer/ui/OO0O;", false);
        m.visitInsn(POP);
        m.visitLabel(done);
        for (int i = 344; i < 466; i++) m.visitInsn(NOP);
        m.visitInsn(RETURN);
        m.visitMaxs(2, 7);
        return m;
    }

    @Test void pinsSameLabelAndExactReviewedChange() {
        var approved = Map.of(197, CHANGES.get(197));
        assertDoesNotThrow(() -> SharedPredicateGuard.check(OWNER, fixture(), approved));
        for (int index : new int[]{331, 337, 341}) {
            var m = fixture();
            ((FieldInsnNode) DisplayShadowMain.ops(m).get(index)).name = "other";
            assertThrows(IllegalArgumentException.class, () -> SharedPredicateGuard.check(OWNER, m, approved));
        }
        var m = fixture();
        ((JumpInsnNode) DisplayShadowMain.ops(m).get(335)).setOpcode(IFEQ);
        assertThrows(IllegalArgumentException.class, () -> SharedPredicateGuard.check(OWNER, m, approved));
        assertThrows(IllegalArgumentException.class, () -> SharedPredicateGuard.check(OWNER, fixture(),
                Map.of(197, new Change(CHANGES.get(197).key(), ", unassigned", "无畏"))));
    }

    @Test void realOfficerHasOnlyTheReviewedWidthAndRefreshConsumers() throws Exception {
        String core = System.getProperty("officerStatus.stock");
        Assumptions.assumeTrue(core != null);
        var c = new ClassNode();
        try (var jar = new JarFile(Path.of(core, "starfarer_obf.jar").toFile());
             var in = jar.getInputStream(jar.getJarEntry(OWNER + ".class"))) {
            new ClassReader(in).accept(c, 0);
        }
        var m = c.methods.stream().filter(x -> x.name.equals("updateStatusString")).findFirst().orElseThrow();
        assertDoesNotThrow(() -> SharedPredicateGuard.check(c.name, m, CHANGES));
        ((MethodInsnNode) DisplayShadowMain.ops(m).get(300)).name = "other";
        assertThrows(IllegalArgumentException.class, () -> SharedPredicateGuard.check(c.name, m, CHANGES));
    }
}
