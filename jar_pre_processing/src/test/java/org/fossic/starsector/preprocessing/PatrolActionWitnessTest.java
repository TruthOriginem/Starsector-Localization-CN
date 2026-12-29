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
import org.objectweb.asm.Label;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodNode;

final class PatrolActionWitnessTest {
    private static final String ROOT = "com/fs/starfarer/api/campaign/";
    private static final String OWNER = "com/fs/starfarer/api/impl/campaign/fleets/PatrolAssignmentAIV4";
    private static final String FLEET = ROOT + "CampaignFleetAPI";
    private static final String ASSIGNMENT = ROOT + "ai/FleetAssignmentDataAPI";
    private static final String TARGET = ROOT + "SectorEntityToken";
    private static final String CUSTOM = ROOT + "CustomCampaignEntityAPI";
    private static final String SPEC = ROOT + "CustomEntitySpecAPI";
    private static final String MEMORY = ROOT + "rules/MemoryAPI";
    private static final String BUILDER = "java/lang/StringBuilder";
    private static final String[] ROLES = {"prepare", "travelTo", "travel", "objective", "jumpPoint",
            "market", "patrol", "returnTo", "standDown"};

    private enum Fault { NONE, MEMORY_KEY, MEMORY_METHOD, OBJECTIVE_TAG, JUMP_TAG, HAS_TAG,
        STATE_D, BRANCH_JUMP, RETURN_SHAPE, FINAL_RETURN }

    private static void call(MethodNode m, String owner, String name, String desc) {
        m.visitMethodInsn(INVOKEINTERFACE, owner, name, desc, true);
    }

    private static void equalsState(MethodNode m, String state, Label next) {
        m.visitLdcInsn(state);
        m.visitVarInsn(ALOAD, 3);
        m.visitMethodInsn(INVOKEVIRTUAL, "java/lang/String", "equals", "(Ljava/lang/Object;)Z", false);
        m.visitJumpInsn(IFEQ, next);
    }

    private static void plain(MethodNode m, List<LdcInsnNode> displays, boolean badReturn) {
        m.visitLdcInsn("display");
        displays.add((LdcInsnNode) m.instructions.getLast());
        if (badReturn) {
            m.visitInsn(POP);
            m.visitInsn(ACONST_NULL);
        }
        m.visitInsn(ARETURN);
    }

    private static void composed(MethodNode m, List<LdcInsnNode> displays) {
        m.visitTypeInsn(NEW, BUILDER);
        m.visitInsn(DUP);
        m.visitLdcInsn("display");
        displays.add((LdcInsnNode) m.instructions.getLast());
        m.visitMethodInsn(INVOKESPECIAL, BUILDER, "<init>", "(Ljava/lang/String;)V", false);
        m.visitVarInsn(ALOAD, 5);
        m.visitMethodInsn(INVOKEVIRTUAL, BUILDER, "append", "(Ljava/lang/String;)Ljava/lang/StringBuilder;", false);
        m.visitMethodInsn(INVOKEVIRTUAL, BUILDER, "toString", "()Ljava/lang/String;", false);
        m.visitInsn(ARETURN);
    }

    private static void branch(MethodNode m, List<LdcInsnNode> displays, Label end, Fault fault) {
        var b = new Label();
        var fallbackB = new Label();
        var c = new Label();
        var jumpPoint = new Label();
        var market = new Label();
        var patrol = new Label();
        var d = new Label();
        var e = new Label();
        equalsState(m, "a", b);
        plain(m, displays, fault == Fault.RETURN_SHAPE);
        m.visitLabel(b);
        equalsState(m, "b", fallbackB);
        m.visitVarInsn(ALOAD, 4);
        m.visitJumpInsn(IFNULL, fallbackB);
        m.visitVarInsn(ALOAD, 4);
        call(m, TARGET, "isSystemCenter", "()Z");
        m.visitJumpInsn(IFNE, fallbackB);
        m.visitVarInsn(ALOAD, 4);
        call(m, TARGET, "isInHyperspace", "()Z");
        m.visitJumpInsn(IFNE, fault == Fault.BRANCH_JUMP ? c : fallbackB);
        composed(m, displays);
        m.visitLabel(fallbackB);
        equalsState(m, "b", c);
        plain(m, displays, false);
        m.visitLabel(c);
        equalsState(m, "c", d);
        m.visitVarInsn(ALOAD, 4);
        m.visitJumpInsn(IFNULL, d);
        m.visitVarInsn(ALOAD, 4);
        m.visitLdcInsn(fault == Fault.OBJECTIVE_TAG ? "wrong" : "objective");
        call(m, TARGET, fault == Fault.HAS_TAG ? "otherTag" : "hasTag", "(Ljava/lang/String;)Z");
        m.visitJumpInsn(IFEQ, jumpPoint);
        composed(m, displays);
        m.visitLabel(jumpPoint);
        m.visitVarInsn(ALOAD, 4);
        m.visitLdcInsn(fault == Fault.JUMP_TAG ? "wrong" : "jump_point");
        call(m, TARGET, "hasTag", "(Ljava/lang/String;)Z");
        m.visitJumpInsn(IFEQ, market);
        composed(m, displays);
        m.visitLabel(market);
        m.visitVarInsn(ALOAD, 4);
        call(m, TARGET, "getMarket", "()L" + ROOT + "econ/MarketAPI;");
        m.visitJumpInsn(IFNULL, patrol);
        composed(m, displays);
        m.visitLabel(patrol);
        plain(m, displays, false);
        m.visitLabel(d);
        equalsState(m, fault == Fault.STATE_D ? "x" : "d", e);
        m.visitVarInsn(ALOAD, 4);
        m.visitJumpInsn(IFNULL, e);
        m.visitVarInsn(ALOAD, 4);
        call(m, TARGET, "isSystemCenter", "()Z");
        m.visitJumpInsn(IFNE, e);
        composed(m, displays);
        m.visitLabel(e);
        equalsState(m, "e", end);
        plain(m, displays, false);
    }

    private record Fixture(MethodNode method, List<LdcInsnNode> displays) {}

    private static Fixture fixture(Fault fault, int damagedBranch) {
        var m = new MethodNode(ASM9, ACC_PUBLIC, "getActionText", "(L" + FLEET + ";)Ljava/lang/String;", null, null);
        var assignment = new Label();
        var nameDone = new Label();
        var regular = new Label();
        var end = new Label();
        var displays = new ArrayList<LdcInsnNode>();
        m.visitVarInsn(ALOAD, 1);
        call(m, FLEET, "getCurrentAssignment", "()L" + ASSIGNMENT + ";");
        m.visitVarInsn(ASTORE, 2);
        m.visitVarInsn(ALOAD, 2);
        m.visitJumpInsn(IFNONNULL, assignment);
        m.visitInsn(ACONST_NULL);
        m.visitInsn(ARETURN);
        m.visitLabel(assignment);
        m.visitVarInsn(ALOAD, 2);
        call(m, ASSIGNMENT, "getActionText", "()Ljava/lang/String;");
        m.visitVarInsn(ASTORE, 3);
        m.visitVarInsn(ALOAD, 2);
        call(m, ASSIGNMENT, "getTarget", "()L" + TARGET + ";");
        m.visitVarInsn(ASTORE, 4);
        m.visitLdcInsn("");
        m.visitVarInsn(ASTORE, 5);
        m.visitVarInsn(ALOAD, 4);
        m.visitJumpInsn(IFNULL, nameDone);
        m.visitVarInsn(ALOAD, 4);
        call(m, TARGET, "getName", "()Ljava/lang/String;");
        m.visitVarInsn(ASTORE, 5);
        m.visitVarInsn(ALOAD, 4);
        m.visitTypeInsn(INSTANCEOF, CUSTOM);
        m.visitJumpInsn(IFEQ, nameDone);
        m.visitVarInsn(ALOAD, 4);
        m.visitTypeInsn(CHECKCAST, CUSTOM);
        m.visitVarInsn(ASTORE, 6);
        m.visitVarInsn(ALOAD, 5);
        m.visitVarInsn(ALOAD, 6);
        call(m, CUSTOM, "getCustomEntitySpec", "()L" + SPEC + ";");
        call(m, SPEC, "getDefaultName", "()Ljava/lang/String;");
        m.visitMethodInsn(INVOKEVIRTUAL, "java/lang/String", "equals", "(Ljava/lang/Object;)Z", false);
        m.visitJumpInsn(IFEQ, nameDone);
        m.visitVarInsn(ALOAD, 6);
        call(m, CUSTOM, "getCustomEntitySpec", "()L" + SPEC + ";");
        call(m, SPEC, "getNameInText", "()Ljava/lang/String;");
        m.visitVarInsn(ASTORE, 5);
        m.visitLabel(nameDone);
        m.visitVarInsn(ALOAD, 1);
        call(m, FLEET, "getMemoryWithoutUpdate", "()L" + MEMORY + ";");
        m.visitLdcInsn(fault == Fault.MEMORY_KEY ? "$other" : "$isPirate");
        call(m, MEMORY, fault == Fault.MEMORY_METHOD ? "contains" : "getBoolean", "(Ljava/lang/String;)Z");
        m.visitVarInsn(ISTORE, 6);
        m.visitVarInsn(ILOAD, 6);
        m.visitJumpInsn(IFEQ, regular);
        branch(m, displays, end, damagedBranch == 0 ? fault : Fault.NONE);
        m.visitLabel(regular);
        branch(m, displays, end, damagedBranch == 1 ? fault : Fault.NONE);
        m.visitLabel(end);
        m.visitInsn(ACONST_NULL);
        m.visitInsn(fault == Fault.FINAL_RETURN ? ATHROW : ARETURN);
        m.visitMaxs(4, 7);
        return new Fixture(m, displays);
    }

    private static List<AbstractInsnNode> real(MethodNode m) {
        return Arrays.stream(m.instructions.toArray()).filter(i -> i.getOpcode() >= 0).toList();
    }

    private static Map<Integer, String> collect(MethodNode m) throws Exception {
        var instructions = real(m);
        var sites = new LinkedHashSet<Integer>();
        for (int i = 0; i < instructions.size(); i++) {
            if (instructions.get(i) instanceof LdcInsnNode) sites.add(i);
        }
        return PatrolActionWitness.collect(OWNER, m, instructions, LiteralUseEvidence.analyze(OWNER, m, sites));
    }

    @Test void identifiesAllDisplaySitesEvenWhenTheirTextIsIdentical() throws Exception {
        var f = fixture(Fault.NONE, -1);
        var instructions = real(f.method());
        var expected = new LinkedHashMap<Integer, String>();
        for (int i = 0; i < f.displays().size(); i++) {
            expected.put(instructions.indexOf(f.displays().get(i)), (i < 9 ? "pirate:" : "regular:") + ROLES[i % 9]);
        }
        assertEquals(18, expected.size());
        assertEquals(expected, collect(f.method()));
    }

    @Test void rejectsTheWholeMethodWhenEitherBranchIsDamaged() throws Exception {
        for (var fault : List.of(Fault.OBJECTIVE_TAG, Fault.JUMP_TAG, Fault.HAS_TAG,
                Fault.STATE_D, Fault.BRANCH_JUMP, Fault.RETURN_SHAPE)) {
            for (int branch = 0; branch < 2; branch++) {
                assertEquals(Map.of(), collect(fixture(fault, branch).method()), fault + " branch=" + branch);
            }
        }
        for (var fault : List.of(Fault.MEMORY_KEY, Fault.MEMORY_METHOD, Fault.FINAL_RETURN)) {
            assertEquals(Map.of(), collect(fixture(fault, -1).method()), fault.toString());
        }
    }
}
