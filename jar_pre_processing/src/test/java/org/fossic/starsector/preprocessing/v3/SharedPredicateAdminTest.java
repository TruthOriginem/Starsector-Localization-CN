package org.fossic.starsector.preprocessing.v3;

import static org.junit.jupiter.api.Assertions.*;
import static org.objectweb.asm.Opcodes.*;

import java.util.Map;
import org.junit.jupiter.api.Test;
import org.objectweb.asm.Label;
import org.objectweb.asm.tree.*;

final class SharedPredicateAdminTest {
    private static final String OWNER = "com/fs/starfarer/campaign/command/H";
    private static final String LABEL = "com/fs/starfarer/ui/d";
    private static final SharedPredicateGuard.Change LIMIT = new SharedPredicateGuard.Change(
            "starfarer_obf.jar#000597", "Maximum number of administrators exceeded", "管理员的聘用数量已达到上限");
    private static final SharedPredicateGuard.Change STATUS = new SharedPredicateGuard.Change(
            "starfarer_obf.jar#000599", "Unassigned", "未分配");
    private static final Map<Integer, SharedPredicateGuard.Change> BOTH = Map.of(92, LIMIT, 152, STATUS);

    private static void pad(MethodNode m, int at) {
        for (int i = DisplayShadowMain.ops(m).size(); i < at; i++) m.visitInsn(NOP);
    }

    private static void label(MethodNode m) {
        m.visitVarInsn(ALOAD, 0);
        m.visitFieldInsn(GETFIELD, OWNER, "õØÒ000", "L" + LABEL + ";");
    }

    private static void repaint(MethodNode m, int at, int slot, int end) {
        var done = new Label();
        pad(m, at);
        label(m);
        m.visitMethodInsn(INVOKEVIRTUAL, LABEL, "getText", "()Ljava/lang/String;", false);
        m.visitVarInsn(ALOAD, slot);
        m.visitMethodInsn(INVOKEVIRTUAL, "java/lang/String", "equals", "(Ljava/lang/Object;)Z", false);
        m.visitJumpInsn(IFNE, done);
        label(m);
        m.visitVarInsn(ALOAD, slot);
        m.visitMethodInsn(INVOKEVIRTUAL, LABEL, "setText", "(Ljava/lang/String;)V", false);
        label(m);
        m.visitMethodInsn(INVOKEVIRTUAL, LABEL, "autoSize", "()Lcom/fs/starfarer/ui/OO0O;", false);
        m.visitInsn(POP);
        pad(m, end);
        m.visitLabel(done);
    }

    private static MethodNode panel() {
        var m = new MethodNode(ACC_PRIVATE, "Øo0000", "()V", null, null);
        pad(m, 92);
        m.visitLdcInsn(LIMIT.source());
        m.visitVarInsn(ASTORE, 3);
        repaint(m, 94, 3, 112);
        pad(m, 152);
        m.visitLdcInsn(STATUS.source());
        m.visitVarInsn(ASTORE, 4);
        repaint(m, 322, 4, 357);
        pad(m, 539);
        m.visitInsn(RETURN);
        m.visitMaxs(2, 5);
        return m;
    }

    private static void reject(MethodNode m) {
        var ex = assertThrows(IllegalArgumentException.class, () -> SharedPredicateGuard.check(OWNER, m, BOTH));
        assertTrue(ex.getMessage().contains("shared predicate"), ex::getMessage);
    }

    @Test void onlyReviewedStatusAndLimitLabelsPass() {
        var m = panel();
        assertDoesNotThrow(() -> SharedPredicateGuard.check(OWNER, m, BOTH));
        var collision = new SharedPredicateGuard.Change(STATUS.key(), STATUS.source(), LIMIT.translation());
        assertThrows(IllegalArgumentException.class,
                () -> SharedPredicateGuard.check(OWNER, m, Map.of(152, collision)));
        assertThrows(IllegalArgumentException.class, () -> SharedPredicateGuard.check(OWNER + "2", m, BOTH));
    }

    @Test void rejectsDifferentLabelsAndReversedBranches() {
        for (int at : new int[]{95, 101, 105, 323, 329, 333}) {
            var m = panel();
            ((FieldInsnNode) DisplayShadowMain.ops(m).get(at)).name = "other";
            reject(m);
        }
        for (int at : new int[]{99, 327}) {
            var m = panel();
            ((JumpInsnNode) DisplayShadowMain.ops(m).get(at)).setOpcode(IFEQ);
            reject(m);
        }
    }

    @Test void rejectsMissingOrAdditionalConsumer() {
        var m = panel();
        ((MethodInsnNode) DisplayShadowMain.ops(m).get(98)).name = "other";
        reject(m);
        m = panel();
        var ops = DisplayShadowMain.ops(m);
        m.instructions.set(ops.get(358), new VarInsnNode(ALOAD, 4));
        m.instructions.set(ops.get(359), new MethodInsnNode(INVOKESTATIC, "test/Other", "consume", "(Ljava/lang/String;)V", false));
        reject(m);
    }
}
