package org.fossic.starsector.preprocessing;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.objectweb.asm.Opcodes.*;

import java.util.List;
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.objectweb.asm.Label;
import org.objectweb.asm.tree.MethodNode;

final class LiteralUseEvidenceTest {
    private static final String BUILDER = "java/lang/StringBuilder";

    private static void construct(MethodNode m) {
        m.visitTypeInsn(NEW, BUILDER);
        m.visitInsn(DUP);
        m.visitMethodInsn(INVOKESPECIAL, BUILDER, "<init>", "()V", false);
    }

    private static void append(MethodNode m) {
        m.visitMethodInsn(INVOKEVIRTUAL, BUILDER, "append", "(Ljava/lang/String;)L" + BUILDER + ";", false);
    }

    private static void toString(MethodNode m) {
        m.visitMethodInsn(INVOKEVIRTUAL, BUILDER, "toString", "()Ljava/lang/String;", false);
    }

    private static MethodNode method(String desc) {
        return new MethodNode(ASM9, ACC_STATIC, "example", desc, null, null);
    }

    @Test void followsLocalBuilderCopiesToAllConsumersIncludingLogic() throws Exception {
        var m = method("()V");
        construct(m);              // 0–2
        m.visitVarInsn(ASTORE, 0); // 3
        m.visitVarInsn(ALOAD, 0);  // 4
        m.visitLdcInsn("same");   // 5
        append(m);                 // 6
        m.visitInsn(POP);          // 7
        m.visitVarInsn(ALOAD, 0);  // 8
        toString(m);               // 9
        m.visitInsn(DUP);          // 10
        m.visitMethodInsn(INVOKESTATIC, "test/Screen", "label", "(Ljava/lang/String;)V", false);
        m.visitMethodInsn(INVOKESTATIC, "test/Logic", "key", "(Ljava/lang/String;)V", false);
        m.visitInsn(RETURN);
        m.visitMaxs(2, 1);
        var uses = LiteralUseEvidence.analyze("test/Example", m, Set.of(5)).get(5);
        assertEquals(List.of(9, 6, 11, 12), uses.stream().map(LiteralUseEvidence.Edge::instruction).toList());
        assertEquals(0, uses.get(1).forwardTo());
        assertEquals(List.of("test/Screen#label#(Ljava/lang/String;)V", "test/Logic#key#(Ljava/lang/String;)V"),
                uses.stream().filter(e -> e.forwardTo() == null).map(LiteralUseEvidence.Edge::consumer).toList());
    }

    @Test void doesNotAssumeExternalBuilderWasLocallyAllocatedAtMerge() throws Exception {
        var m = method("(L" + BUILDER + ";Z)V");
        var fromParameter = new Label();
        var merged = new Label();
        m.visitVarInsn(ILOAD, 1);
        m.visitJumpInsn(IFEQ, fromParameter);
        construct(m);
        m.visitJumpInsn(GOTO, merged);
        m.visitLabel(fromParameter);
        m.visitVarInsn(ALOAD, 0);
        m.visitLabel(merged);
        m.visitLdcInsn("same");   // 7
        append(m);
        m.visitInsn(POP);
        m.visitInsn(RETURN);
        m.visitMaxs(2, 2);
        var uses = LiteralUseEvidence.analyze("test/Example", m, Set.of(7)).get(7);
        assertEquals(1, uses.size());
        assertNull(uses.get(0).forwardTo());
        assertTrue(uses.get(0).consumer().startsWith(BUILDER + "#append#"));
        assertThrows(IllegalArgumentException.class,
                () -> LiteralUseEvidence.analyze("test/Example", m, Set.of(8)));
    }

    @Test void keepsEscapeAndFormatReturnVisibleAsSeparateUses() throws Exception {
        var m = method("()Ljava/lang/String;");
        m.visitLdcInsn("%s");
        m.visitInsn(ICONST_1);
        m.visitTypeInsn(ANEWARRAY, "java/lang/Object");
        m.visitMethodInsn(INVOKESTATIC, "java/lang/String", "format",
                "(Ljava/lang/String;[Ljava/lang/Object;)Ljava/lang/String;", false);
        m.visitInsn(DUP);
        m.visitFieldInsn(PUTSTATIC, "test/Example", "data", "Ljava/lang/String;");
        m.visitInsn(ARETURN);
        m.visitMaxs(2, 0);
        var uses = LiteralUseEvidence.analyze("test/Example", m, Set.of(0)).get(0);
        assertEquals(3, uses.size());
        assertEquals(3, uses.get(0).forwardTo());
        assertEquals("field#test/Example#data#Ljava/lang/String;", uses.get(1).consumer());
        assertEquals("opcode#" + ARETURN, uses.get(2).consumer());
    }
}
