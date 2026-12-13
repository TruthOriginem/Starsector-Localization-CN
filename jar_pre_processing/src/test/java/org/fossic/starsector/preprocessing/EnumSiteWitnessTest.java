package org.fossic.starsector.preprocessing;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.objectweb.asm.Opcodes.ACC_ENUM;
import static org.objectweb.asm.Opcodes.ACC_STATIC;
import static org.objectweb.asm.Opcodes.ACONST_NULL;
import static org.objectweb.asm.Opcodes.ANEWARRAY;
import static org.objectweb.asm.Opcodes.ASM9;
import static org.objectweb.asm.Opcodes.DUP;
import static org.objectweb.asm.Opcodes.GOTO;
import static org.objectweb.asm.Opcodes.ICONST_0;
import static org.objectweb.asm.Opcodes.ICONST_1;
import static org.objectweb.asm.Opcodes.INVOKESPECIAL;
import static org.objectweb.asm.Opcodes.NEW;
import static org.objectweb.asm.Opcodes.POP;
import static org.objectweb.asm.Opcodes.PUTSTATIC;
import static org.objectweb.asm.Opcodes.RETURN;

import java.util.Arrays;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.objectweb.asm.Label;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodNode;

final class EnumSiteWitnessTest {
    private static final String OWNER = "test/E";
    private static final String DESC = "(Ljava/lang/String;ILjava/lang/String;)V";
    private static final String ARRAY_DESC = "(Ljava/lang/String;ILjava/lang/String;[Ltest/Context;)V";

    private static ClassNode owner() {
        var c = new ClassNode();
        c.name = OWNER;
        c.superName = "java/lang/Enum";
        c.access = ACC_ENUM;
        c.fields.add(new FieldNode(ACC_STATIC | ACC_ENUM, "a", "L" + OWNER + ";", null, null));
        c.fields.add(new FieldNode(ACC_STATIC | ACC_ENUM, "b", "L" + OWNER + ";", null, null));
        return c;
    }

    private static MethodNode method() {
        return new MethodNode(ASM9, ACC_STATIC, "<clinit>", "()V", null, null);
    }

    private static void constant(MethodNode m, String name, String display, String field, boolean array) {
        m.visitTypeInsn(NEW, OWNER);
        m.visitInsn(DUP);
        m.visitLdcInsn(name);
        m.visitInsn(ICONST_0);
        m.visitLdcInsn(display);
        if (array) {
            m.visitInsn(ICONST_1);
            m.visitTypeInsn(ANEWARRAY, "test/Context");
            m.visitInsn(DUP);
            m.visitInsn(ICONST_0);
            m.visitInsn(ACONST_NULL);
            m.visitInsn(org.objectweb.asm.Opcodes.AASTORE);
        }
        m.visitMethodInsn(INVOKESPECIAL, OWNER, "<init>", array ? ARRAY_DESC : DESC, false);
        m.visitFieldInsn(PUTSTATIC, OWNER, field, "L" + OWNER + ";");
    }

    private static List<AbstractInsnNode> real(MethodNode method) {
        return Arrays.stream(method.instructions.toArray()).filter(i -> i.getOpcode() >= 0).toList();
    }

    private static Map<Integer, String> collect(ClassNode c, MethodNode m) throws Exception {
        m.visitInsn(RETURN);
        m.visitMaxs(9, 0);
        var real = real(m);
        var sites = new LinkedHashSet<Integer>();
        for (int i = 0; i < real.size(); i++) {
            if (real.get(i) instanceof LdcInsnNode ldc && ldc.cst instanceof String) {
                sites.add(i);
            }
        }
        return EnumSiteWitness.collect(c, m, real, LiteralUseEvidence.analyze(c.name, m, sites));
    }

    @Test
    void distinguishesEqualDisplaysWithArrayArguments() throws Exception {
        var c = owner();
        var m = method();
        constant(m, "ORBIT_PASSIVE", "Orbiting", "a", true);
        constant(m, "ORBIT_AGGRESSIVE", "Orbiting", "b", true);
        assertEquals(Map.of(4, "ORBIT_PASSIVE", 17, "ORBIT_AGGRESSIVE"), collect(c, m));
    }

    @Test
    void retainsSimpleConstructors() throws Exception {
        var m = method();
        constant(m, "ONE", "One", "a", false);
        assertEquals(Map.of(4, "ONE"), collect(owner(), m));
    }

    @Test
    void refusesDuplicateNamesAndInvalidIdentifiers() throws Exception {
        var m = method();
        constant(m, "SAME", "One", "a", true);
        constant(m, "SAME", "Two", "b", true);
        assertTrue(collect(owner(), m).isEmpty());
        m = method();
        constant(m, "Bad-name", "One", "a", true);
        assertTrue(collect(owner(), m).isEmpty());
    }

    @Test
    void refusesDuplicateFieldWrites() throws Exception {
        var m = method();
        constant(m, "ONE", "One", "a", true);
        constant(m, "TWO", "Two", "a", true);
        assertTrue(collect(owner(), m).isEmpty());
    }

    @Test
    void refusesDifferentConstructorAndStoredObjects() throws Exception {
        var m = method();
        m.visitTypeInsn(NEW, OWNER);
        m.visitInsn(DUP);
        m.visitInsn(POP);
        m.visitTypeInsn(NEW, OWNER);
        m.visitLdcInsn("ONE");
        m.visitInsn(ICONST_0);
        m.visitLdcInsn("One");
        m.visitInsn(ICONST_0);
        m.visitTypeInsn(ANEWARRAY, "test/Context");
        m.visitMethodInsn(INVOKESPECIAL, OWNER, "<init>", ARRAY_DESC, false);
        m.visitFieldInsn(PUTSTATIC, OWNER, "a", "L" + OWNER + ";");
        assertTrue(collect(owner(), m).isEmpty());
    }

    @Test
    void refusesFakeEnumsAndNonEnumFields() throws Exception {
        var c = owner();
        c.superName = "java/lang/Object";
        var m = method();
        constant(m, "ONE", "One", "a", true);
        assertTrue(collect(c, m).isEmpty());
        c = owner();
        c.fields.get(0).access = ACC_STATIC;
        m = method();
        constant(m, "ONE", "One", "a", true);
        assertTrue(collect(c, m).isEmpty());
    }

    @Test
    void refusesControlFlowMerge() throws Exception {
        var m = method();
        var label = new Label();
        m.visitJumpInsn(GOTO, label);
        m.visitLabel(label);
        constant(m, "ONE", "One", "a", true);
        assertTrue(collect(owner(), m).isEmpty());
    }

    @Test
    void refusesMergedEvidence() throws Exception {
        var c = owner();
        var m = method();
        constant(m, "ONE", "One", "a", true);
        m.visitInsn(RETURN);
        m.visitMaxs(9, 0);
        var real = real(m);
        var evidence = LiteralUseEvidence.analyze(c.name, m, Set.of(2, 4));
        evidence.put(4, List.of(new LiteralUseEvidence.Edge(4, 11, 3, "x", null, true)));
        assertTrue(EnumSiteWitness.collect(c, m, real, evidence).isEmpty());
    }
}
