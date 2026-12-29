package org.fossic.starsector.preprocessing;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.objectweb.asm.Opcodes.*;

import java.util.Arrays;
import java.util.LinkedHashSet;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.objectweb.asm.Label;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodNode;

final class TokenBranchWitnessTest {
    private static final String PERSON = "com/fs/starfarer/api/characters/PersonAPI";

    private static void put(MethodNode method, String token) {
        method.visitVarInsn(ALOAD, 1);
        method.visitLdcInsn(token);
        method.visitLdcInsn("same display");
        method.visitMethodInsn(INVOKEINTERFACE, "java/util/Map", "put",
                "(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;", true);
        method.visitInsn(POP);
    }

    private enum Case { NORMAL, WRONG_API, OTHER_KEY, EXTRA_ENTRY, NESTED, REPEATED, SHARED }

    private static Map<Integer, Boolean> scan(int opcode, Case mode) throws Exception {
        var method = new MethodNode(ASM9, ACC_STATIC, "tokens", "(L" + PERSON + ";Ljava/util/Map;)V", null, null);
        var first = new Label();
        var second = new Label();
        var join = new Label();
        if (mode == Case.EXTRA_ENTRY) {
            method.visitVarInsn(ALOAD, 0);
            method.visitJumpInsn(IFNULL, first);
        }
        method.visitVarInsn(ALOAD, 0);
        method.visitMethodInsn(INVOKEINTERFACE, mode == Case.WRONG_API ? "example/Person" : PERSON,
                "isMale", "()Z", true);
        method.visitJumpInsn(opcode, second);
        method.visitLabel(first);
        if (mode == Case.NESTED) {
            method.visitVarInsn(ALOAD, 1);
            method.visitJumpInsn(IFNULL, join);
        }
        put(method, "$name");
        if (mode == Case.REPEATED) put(method, "$name");
        method.visitJumpInsn(GOTO, join);
        method.visitLabel(second);
        if (mode == Case.SHARED) method.visitLabel(join);
        put(method, mode == Case.OTHER_KEY ? "$Name" : "$name");
        if (mode != Case.SHARED) method.visitLabel(join);
        method.visitInsn(RETURN);
        method.visitMaxs(3, 2);
        var real = Arrays.stream(method.instructions.toArray()).filter(i -> i.getOpcode() >= 0).toList();
        var sites = new LinkedHashSet<Integer>();
        for (int i = 0; i < real.size(); i++) if (real.get(i) instanceof LdcInsnNode) sites.add(i);
        var evidence = LiteralUseEvidence.analyze("test/Owner", method, sites);
        return TokenBranchWitness.collect(method, real, evidence, ArgumentWitness.collect(real, evidence));
    }

    @Test void branchOutcomeFollowsPredicateNotOrderOrDisplay() throws Exception {
        assertEquals(Map.of(5, true, 11, false), scan(IFEQ, Case.NORMAL));
        assertEquals(Map.of(5, false, 11, true), scan(IFNE, Case.NORMAL));
    }

    @Test void refusesUnpairedOrUnprovenBranches() throws Exception {
        for (var mode : Case.values()) {
            if (mode != Case.NORMAL) assertEquals(Map.of(), scan(IFEQ, mode), mode.name());
        }
    }
}
