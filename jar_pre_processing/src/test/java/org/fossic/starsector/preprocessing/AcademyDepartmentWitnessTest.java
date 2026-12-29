package org.fossic.starsector.preprocessing;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.objectweb.asm.Opcodes.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LabelNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TryCatchBlockNode;

final class AcademyDepartmentWitnessTest {
    private static final String OWNER = "com/fs/starfarer/api/impl/campaign/missions/academy/GADepartments";
    private static final String STRING = "Ljava/lang/String;";
    private static final String[] FIELDS = {"SOCIAL", "INDUSTRIAL", "MILITARY", "SCIENCE", "WEIRD"};
    private static final String[] VALUES = {"social", "industrial", "military", "science", "weird"};
    private static final int[][] GROUPS = {
        {0}, {0}, {3, 4}, {0}, {1, 3}, {3}, {3, 4, 2},
        {0}, {1, 0}, {3, 0}, {0}, {0}, {0}, {1}, {1, 4},
        {1, 3, 2}, {3}, {0}, {3}, {2}, {4}, {1}, {0, 2},
        {3, 4}, {1}, {2, 4}, {0}, {1, 2, 3}, {0, 1, 3, 4, 2},
        {3, 4}, {4}, {4}, {3}, {3}, {2, 0}
    };
    private enum Fault {
        NONE, MISSING_INIT, WRONG_INIT, WRONG_INIT_FIELD, MISSING_LIST, WRONG_LIST,
        TOO_FEW, TOO_MANY, EMPTY_TAGS, TOO_MANY_TAGS, MISSING_SLOT, DUPLICATE_SLOT,
        OUT_OF_RANGE, DUPLICATE_TAG, WRONG_TAG_OWNER, UNKNOWN_TAG, WRONG_ARRAY,
        INDIRECT_NAME, EXTRA_NAME_USE, WRONG_ADD, NO_RETURN, EXTRA_INSTRUCTION,
        JUMP, HANDLER, NO_EDGE, EXTRA_EDGE
    }
    private record Fixture(MethodNode method, List<LdcInsnNode> sites) {}

    private static void integer(MethodNode method, int value) {
        if (value >= 0 && value <= 5) method.visitInsn(ICONST_0 + value);
        else method.visitIntInsn(BIPUSH, value);
    }

    private static Fixture fixture(Fault fault, boolean reverse) {
        var m = new MethodNode(ASM9, ACC_STATIC, "<clinit>", "()V", null, null);
        var sites = new ArrayList<LdcInsnNode>();
        for (int i = 0; i < FIELDS.length; i++) {
            if (fault == Fault.MISSING_INIT && i == 4) continue;
            m.visitLdcInsn(fault == Fault.WRONG_INIT && i == 0 ? "science" : VALUES[i]);
            m.visitFieldInsn(PUTSTATIC, OWNER,
                fault == Fault.WRONG_INIT_FIELD && i == 0 ? "SCIENCE" : FIELDS[i], STRING);
        }
        if (fault != Fault.MISSING_LIST) {
            String type = fault == Fault.WRONG_LIST ? "java/util/LinkedList" : "java/util/ArrayList";
            m.visitTypeInsn(NEW, type);
            m.visitInsn(DUP);
            m.visitMethodInsn(INVOKESPECIAL, type, "<init>", "()V", false);
            m.visitFieldInsn(PUTSTATIC, OWNER, "departments", "Ljava/util/List;");
        }
        int count = fault == Fault.TOO_FEW ? 34 : fault == Fault.TOO_MANY ? 36 : 35;
        for (int i = 0; i < count; i++) {
            int[] tags = GROUPS[i % GROUPS.length];
            if (i == 2 && fault == Fault.DUPLICATE_TAG) tags = new int[] {3, 3};
            int length = i == 2 && fault == Fault.EMPTY_TAGS ? 0
                : i == 2 && fault == Fault.TOO_MANY_TAGS ? 6 : tags.length;
            m.visitLdcInsn("same display");
            sites.add((LdcInsnNode) m.instructions.getLast());
            if (i == 2 && fault == Fault.INDIRECT_NAME) {
                m.visitVarInsn(ASTORE, 0);
                m.visitVarInsn(ALOAD, 0);
            }
            if (i == 2 && fault == Fault.EXTRA_NAME_USE) {
                m.visitInsn(DUP);
                m.visitInsn(POP);
            }
            integer(m, length);
            m.visitTypeInsn(ANEWARRAY, i == 2 && fault == Fault.WRONG_ARRAY ? "java/lang/Object" : "java/lang/String");
            for (int j = 0; j < length; j++) {
                if (i == 2 && fault == Fault.MISSING_SLOT && j == length - 1) continue;
                int slot = reverse ? length - 1 - j : j;
                if (i == 2 && fault == Fault.DUPLICATE_SLOT && j == length - 1) slot = 0;
                if (i == 2 && fault == Fault.OUT_OF_RANGE && j == length - 1) slot = length;
                int tag = tags[slot < tags.length ? slot : 0];
                m.visitInsn(DUP);
                integer(m, slot);
                m.visitFieldInsn(GETSTATIC, i == 2 && fault == Fault.WRONG_TAG_OWNER ? "other/Owner" : OWNER,
                    i == 2 && fault == Fault.UNKNOWN_TAG && j == 0 ? "UNKNOWN" : FIELDS[tag], STRING);
                m.visitInsn(AASTORE);
            }
            m.visitMethodInsn(INVOKESTATIC, OWNER, i == 2 && fault == Fault.WRONG_ADD ? "other" : "add",
                "(Ljava/lang/String;[Ljava/lang/String;)V", false);
        }
        if (fault == Fault.EXTRA_INSTRUCTION) m.visitInsn(NOP);
        if (fault != Fault.NO_RETURN) m.visitInsn(RETURN);
        m.visitMaxs(8, 1);
        return new Fixture(m, sites);
    }

    private static List<AbstractInsnNode> real(MethodNode method) {
        return Arrays.stream(method.instructions.toArray()).filter(n -> n.getOpcode() >= 0).toList();
    }

    private static Map<Integer, String> collect(Fixture f, Fault fault) throws Exception {
        var instructions = real(f.method());
        var literals = new LinkedHashSet<Integer>();
        for (int i = 0; i < instructions.size(); i++)
            if (instructions.get(i) instanceof LdcInsnNode ldc && ldc.cst instanceof String) literals.add(i);
        if (fault == Fault.NO_RETURN) f.method().visitInsn(RETURN);
        var evidence = new LinkedHashMap<>(LiteralUseEvidence.analyze(OWNER, f.method(), literals));
        if (fault == Fault.NO_RETURN) f.method().instructions.remove(f.method().instructions.getLast());
        int site = instructions.indexOf(f.sites().get(2));
        if (fault == Fault.NO_EDGE) evidence.remove(site);
        if (fault == Fault.EXTRA_EDGE) {
            var edges = new ArrayList<>(evidence.get(site));
            edges.add(new LiteralUseEvidence.Edge(site, site + 1, 0, "opcode#87", null, false));
            evidence.put(site, edges);
        }
        if (fault == Fault.JUMP) {
            var target = new LabelNode();
            f.method().instructions.insertBefore(f.sites().get(0), target);
            f.method().instructions.insert(new JumpInsnNode(GOTO, target));
            instructions = real(f.method());
        }
        if (fault == Fault.HANDLER) {
            var start = new LabelNode();
            var end = new LabelNode();
            var handler = new LabelNode();
            f.method().instructions.insert(start);
            f.method().instructions.insertBefore(f.sites().get(0), handler);
            f.method().instructions.add(end);
            f.method().tryCatchBlocks.add(new TryCatchBlockNode(start, end, handler, null));
        }
        return AcademyDepartmentWitness.collect(OWNER, f.method(), instructions, evidence);
    }

    private static String group(int index) {
        if (index < 0 || index >= GROUPS.length) return "_";
        return Arrays.stream(GROUPS[index]).mapToObj(i -> VALUES[i]).sorted().distinct()
            .reduce((a, b) -> a + "+" + b).orElseThrow();
    }

    private static String role(int index) {
        return String.join("/", group(index - 2), group(index - 1), group(index),
            group(index + 1), group(index + 2));
    }

    @Test void recognizesAllRolesWithEitherArrayWriteOrder() throws Exception {
        assertEquals("_/_/social/social/science+weird", role(0));
        for (boolean reverse : List.of(false, true)) {
            var f = fixture(Fault.NONE, reverse);
            var instructions = real(f.method());
            var expected = new LinkedHashMap<Integer, String>();
            for (int i = 0; i < f.sites().size(); i++)
                expected.put(instructions.indexOf(f.sites().get(i)), role(i));
            assertEquals(35, expected.size());
            assertEquals(expected, collect(f, Fault.NONE), "reverse=" + reverse);
        }
    }

    @Test void rejectsIncompleteOrAmbiguousWitnesses() throws Exception {
        for (var fault : Fault.values()) {
            if (fault == Fault.NONE) continue;
            assertEquals(Map.of(), collect(fixture(fault, false), fault), fault.toString());
        }
    }
}
