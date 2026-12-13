package org.fossic.starsector.preprocessing;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.objectweb.asm.Opcodes.*;

import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodNode;

final class OptionIdWitnessTest {
    private static final String S = "Ljava/lang/String;";
    private static final String SIM = "com/fs/starfarer/api/plugins/SimulatorPlugin$SimOptionData";
    private static final String DEPOSIT = "com/fs/starfarer/api/impl/PlanetSearchData$ResourceDepositsData";
    private static final String FOUR = "(" + S + S + S + S + ")V";
    private static final String SIX = "(" + S + S + S + "Z" + S + S + ")V";
    private static final String TWO = "(" + S + S + ")V";

    private MethodNode method() { return new MethodNode(ASM9, ACC_STATIC, "test", "()V", null, null); }

    private void sim(MethodNode m, String id, String title, String tip, boolean six) {
        m.visitTypeInsn(NEW, SIM);
        m.visitInsn(DUP);
        m.visitLdcInsn(id);
        m.visitLdcInsn(title);
        m.visitLdcInsn(tip);
        if (six) {
            m.visitInsn(ICONST_1);
            m.visitLdcInsn("unmet");
        }
        m.visitLdcInsn("icon");
        m.visitMethodInsn(INVOKESPECIAL, SIM, "<init>", six ? SIX : FOUR, false);
        m.visitInsn(POP);
    }

    private void deposit(MethodNode m, String id, String title, String owner, String desc) {
        m.visitTypeInsn(NEW, owner);
        m.visitInsn(DUP);
        m.visitLdcInsn(id);
        m.visitLdcInsn(title);
        m.visitMethodInsn(INVOKESPECIAL, owner, "<init>", desc, false);
        m.visitInsn(POP);
    }

    private List<AbstractInsnNode> real(MethodNode m) {
        return Arrays.stream(m.instructions.toArray()).filter(i -> i.getOpcode() >= 0).toList();
    }

    private Map<Integer, List<LiteralUseEvidence.Edge>> evidence(MethodNode m, List<AbstractInsnNode> real)
            throws Exception {
        var sites = new LinkedHashSet<Integer>();
        for (int i = 0; i < real.size(); i++) if (real.get(i) instanceof LdcInsnNode) sites.add(i);
        return LiteralUseEvidence.analyze("test/Owner", m, sites);
    }

    private Map<Integer, String> collect(MethodNode m) throws Exception {
        m.visitInsn(RETURN);
        m.visitMaxs(12, 2);
        var real = real(m);
        return ArgumentWitness.collect(real, evidence(m, real));
    }

    @Test void distinctCallsAndBothSimulatorOverloads() throws Exception {
        var m = method();
        sim(m, "AGGRO_CAUTIOUS", "Same", "Description", false);
        sim(m, "AGGRO_STEADY", "Same", "Description", true);
        deposit(m, "rare_ore", "Rare ore", DEPOSIT, TWO);
        assertEquals(Map.of(3, "sim:AGGRO_CAUTIOUS", 4, "sim:AGGRO_CAUTIOUS",
                11, "sim:AGGRO_STEADY", 12, "sim:AGGRO_STEADY", 21, "deposit:rare_ore"), collect(m));
    }

    @Test void invalidIdsAndUnknownConstructorsAreIgnored() throws Exception {
        var m = method();
        sim(m, "not_upper", "Title", "Tip", false);
        deposit(m, "Rare_ore", "Title", DEPOSIT, TWO);
        deposit(m, "rare_ore", "Title", "test/Other", TWO);
        assertEquals(Map.of(), collect(m));
    }

    @Test void sameSourceAndExtraUsesAreRejected() throws Exception {
        var m = method();
        m.visitTypeInsn(NEW, DEPOSIT);
        m.visitInsn(DUP);
        m.visitLdcInsn("rare_ore");
        m.visitInsn(DUP);
        m.visitMethodInsn(INVOKESPECIAL, DEPOSIT, "<init>", TWO, false);
        m.visitInsn(POP);
        m.visitLdcInsn("AGGRO_CAUTIOUS");
        m.visitVarInsn(ASTORE, 0);
        m.visitVarInsn(ALOAD, 0);
        m.visitMethodInsn(INVOKESTATIC, "test/Other", "use", "(" + S + ")V", false);
        m.visitTypeInsn(NEW, SIM);
        m.visitInsn(DUP);
        m.visitVarInsn(ALOAD, 0);
        m.visitLdcInsn("Title");
        m.visitLdcInsn("Tip");
        m.visitLdcInsn("icon");
        m.visitMethodInsn(INVOKESPECIAL, SIM, "<init>", FOUR, false);
        m.visitInsn(POP);
        assertEquals(Map.of(), collect(m));
    }

    @Test void mergedAndCompetingSourcesAreNotDiscarded() throws Exception {
        var m = method();
        deposit(m, "rare_ore", "Title", DEPOSIT, TWO);
        m.visitInsn(RETURN);
        m.visitMaxs(8, 0);
        var real = real(m);
        var uses = new LinkedHashMap<>(evidence(m, real));
        var displayEdge = uses.get(3).get(0);
        uses.put(3, List.of(new LiteralUseEvidence.Edge(3, displayEdge.instruction(), 2,
                displayEdge.consumer(), null, true)));
        assertEquals(Map.of(), ArgumentWitness.collect(real, uses));
        uses = new LinkedHashMap<>(evidence(m, real));
        uses.put(2, List.of(uses.get(2).get(0), new LiteralUseEvidence.Edge(2, displayEdge.instruction(), 2,
                displayEdge.consumer(), null, false)));
        assertEquals(Map.of(), ArgumentWitness.collect(real, uses));
    }
}
