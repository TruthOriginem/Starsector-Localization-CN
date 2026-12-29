package org.fossic.starsector.preprocessing;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.objectweb.asm.Opcodes.*;

import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.objectweb.asm.Label;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodNode;

final class MapTokenWitnessTest {
    private static final String DESC = "(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;";

    private static MethodNode method() {
        return new MethodNode(ASM9, ACC_STATIC, "test", "(Ljava/util/Map;Ljava/lang/String;Z)V", null, null);
    }

    private static void put(MethodNode m, String key, String value) {
        m.visitVarInsn(ALOAD, 0);
        m.visitLdcInsn(key);
        m.visitLdcInsn(value);
        m.visitMethodInsn(INVOKEINTERFACE, "java/util/Map", "put", DESC, true);
        m.visitInsn(POP);
    }

    private static Map<Integer, String> collect(MethodNode m) throws Exception {
        m.visitInsn(RETURN);
        m.visitMaxs(4, 4);
        var real = new ArrayList<AbstractInsnNode>();
        var sites = new LinkedHashSet<Integer>();
        for (var insn : m.instructions) if (insn.getOpcode() >= 0) {
            if (insn instanceof LdcInsnNode ldc && ldc.cst instanceof String) sites.add(real.size());
            real.add(insn);
        }
        return ArgumentWitness.collect(real, LiteralUseEvidence.analyze("test/Owner", m, sites));
    }

    @Test void preservesCompetingValuesForSameToken() throws Exception {
        var m = method();
        put(m, "$name", "First");
        put(m, "$name", "Second");
        put(m, "$bad-key", "Invalid");
        assertEquals(Map.of(2, "$name", 7, "$name"), collect(m));
    }

    @Test void rejectsMergedParameterAndOtherUses() throws Exception {
        var m = method();
        var parameter = new Label();
        var join = new Label();
        m.visitVarInsn(ALOAD, 0);
        m.visitLdcInsn("$merged");
        m.visitVarInsn(ILOAD, 2);
        m.visitJumpInsn(IFEQ, parameter);
        m.visitLdcInsn("Value");
        m.visitJumpInsn(GOTO, join);
        m.visitLabel(parameter);
        m.visitVarInsn(ALOAD, 1);
        m.visitLabel(join);
        m.visitMethodInsn(INVOKEINTERFACE, "java/util/Map", "put", DESC, true);
        m.visitInsn(POP);
        m.visitLdcInsn("$used");
        m.visitInsn(DUP);
        m.visitMethodInsn(INVOKESTATIC, "test/Owner", "use", "(Ljava/lang/String;)V", false);
        m.visitVarInsn(ASTORE, 3);
        m.visitVarInsn(ALOAD, 0);
        m.visitVarInsn(ALOAD, 3);
        m.visitLdcInsn("Other");
        m.visitMethodInsn(INVOKEINTERFACE, "java/util/Map", "put", DESC, true);
        m.visitInsn(POP);
        assertEquals(Map.of(), collect(m));
    }

    @Test void acceptsMemorySetAndRejectsWrongOwner() throws Exception {
        var m = method();
        m.visitVarInsn(ALOAD, 0);
        m.visitLdcInsn("$token_1");
        m.visitLdcInsn("Memory text");
        m.visitInsn(FCONST_0);
        m.visitMethodInsn(INVOKEINTERFACE, "com/fs/starfarer/api/campaign/rules/MemoryAPI", "set",
                "(Ljava/lang/String;Ljava/lang/Object;F)V", true);
        m.visitVarInsn(ALOAD, 0);
        m.visitLdcInsn("$other");
        m.visitLdcInsn("Ignored");
        m.visitInsn(FCONST_0);
        m.visitMethodInsn(INVOKEINTERFACE, "test/MemoryAPI", "set",
                "(Ljava/lang/String;Ljava/lang/Object;F)V", true);
        assertEquals(Map.of(2, "$token_1"), collect(m));
    }

    @Test void rejectsMissingKeyEvidence() throws Exception {
        var m = method();
        put(m, "$key", "Value");
        m.visitInsn(RETURN);
        m.visitMaxs(3, 3);
        var real = new ArrayList<AbstractInsnNode>();
        for (var insn : m.instructions) if (insn.getOpcode() >= 0) real.add(insn);
        var evidence = LiteralUseEvidence.analyze("test/Owner", m, java.util.Set.of(2));
        assertEquals(Map.of(), ArgumentWitness.collect(real, evidence));
    }

    @Test void rejectsSameOriginAndDifferentInvocation() throws Exception {
        var m = method();
        m.visitVarInsn(ALOAD, 0);
        m.visitLdcInsn("$same");
        m.visitInsn(DUP);
        m.visitMethodInsn(INVOKEINTERFACE, "java/util/Map", "put", DESC, true);
        m.visitInsn(POP);
        m.visitVarInsn(ALOAD, 0);
        m.visitLdcInsn("$key");
        m.visitLdcInsn("Text");
        m.visitMethodInsn(INVOKEVIRTUAL, "java/util/HashMap", "put", DESC, false);
        m.visitInsn(POP);
        assertEquals(Map.of(), collect(m));
    }
}
