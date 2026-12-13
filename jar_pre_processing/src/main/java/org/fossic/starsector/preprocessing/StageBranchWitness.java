package org.fossic.starsector.preprocessing;

import java.util.IdentityHashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.objectweb.asm.Opcodes;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LabelNode;
import org.objectweb.asm.tree.LookupSwitchInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TableSwitchInsnNode;
import org.objectweb.asm.tree.VarInsnNode;

/** A local stage equality test is evidence of a branch, not proof of reachability. */
final class StageBranchWitness {
    private static final String TOOLTIP = "com/fs/starfarer/api/ui/TooltipMakerAPI";
    private static final String LABEL = "Lcom/fs/starfarer/api/ui/LabelAPI;";
    private static final String STRING = "Ljava/lang/String;";
    private static final String BUILDER = "java/lang/StringBuilder";
    private static final String MARKET = "Lcom/fs/starfarer/api/campaign/econ/MarketAPI;";

    private StageBranchWitness() {}

    static boolean supports(String owner, MethodNode method) {
        if (EventStageWitness.supports(owner, method)) return true;
        return owner.startsWith("com/fs/starfarer/api/impl/campaign/missions/")
                && (method.access & Opcodes.ACC_STATIC) == 0
                && ((method.name.equals("addNextStepText") && method.desc.equals("(L" + TOOLTIP + ";Ljava/awt/Color;F)Z"))
                || (method.name.equals("addDescriptionForNonEndStage") && method.desc.equals("(L" + TOOLTIP + ";FF)V")));
    }

    static Map<Integer, String> collect(String owner, MethodNode method, List<AbstractInsnNode> real,
            Map<Integer, List<LiteralUseEvidence.Edge>> evidence, Set<String> names) {
        if (names.isEmpty() || !supports(owner, method) || !method.tryCatchBlocks.isEmpty()) return Map.of();
        var labels = new IdentityHashMap<LabelNode, Integer>();
        int rank = 0;
        for (var insn : method.instructions) {
            if (insn instanceof LabelNode label) labels.put(label, rank);
            if (insn.getOpcode() >= 0) rank++;
        }
        boolean[] incoming = new boolean[real.size() + 1];
        for (var insn : real) {
            int op = insn.getOpcode();
            if (insn instanceof TableSwitchInsnNode || insn instanceof LookupSwitchInsnNode
                    || op == Opcodes.JSR || op == Opcodes.RET
                    || (insn instanceof VarInsnNode v && v.var == 0 && op >= Opcodes.ISTORE && op <= Opcodes.ASTORE)) {
                return Map.of();
            }
            if (insn instanceof JumpInsnNode jump) incoming[labels.get(jump.label)] = true;
        }
        boolean event = EventStageWitness.supports(owner, method);
        var result = new LinkedHashMap<Integer, String>();
        for (int i = 1; i + 2 < real.size(); i++) {
            if (!(real.get(i) instanceof FieldInsnNode stage) || stage.getOpcode() != Opcodes.GETSTATIC
                    || !stage.owner.equals(owner + "$Stage") || !stage.desc.equals("L" + stage.owner + ";")
                    || !(real.get(i + 1) instanceof JumpInsnNode test) || test.getOpcode() != Opcodes.IF_ACMPNE
                    || incoming[i] || incoming[i + 1]) continue;
            if (!names.contains(stage.name)) continue;
            if (event ? !EventStageWitness.source(method, real, incoming, i)
                    : !missionSource(owner, real, incoming, i)) continue;
            int start = i + 2;
            int end = labels.get(test.label);
            if (end <= start || end >= real.size()) continue;
            end = prefixEnd(real, incoming, start, end);
            if (event) {
                EventStageWitness.collectDisplays(real, evidence, start, end, stage.name, result);
                continue;
            }
            for (int site = start; site < end; site++) {
                var edges = evidence.get(site);
                if (edges != null && display(owner, real, site, edges, start, end)) result.put(site, stage.name);
            }
        }
        return result;
    }

    private static boolean missionSource(String owner, List<AbstractInsnNode> real, boolean[] incoming, int i) {
        return i >= 2 && !incoming[i - 1]
                && real.get(i - 2) instanceof VarInsnNode self && self.getOpcode() == Opcodes.ALOAD && self.var == 0
                && real.get(i - 1) instanceof FieldInsnNode current && current.getOpcode() == Opcodes.GETFIELD
                && current.owner.equals(owner) && current.name.equals("currentStage")
                && current.desc.equals("Ljava/lang/Object;");
    }

    // Take only the single-entry prefix. A later nested branch cannot invalidate an
    // already completed display call, but no part of the display path may cross it.
    // An earlier IF_ACMPEQ sharing this body (stage A || stage B) gives an empty prefix.
    private static int prefixEnd(List<AbstractInsnNode> real, boolean[] incoming, int start, int end) {
        for (int i = start; i < end; i++) {
            int op = real.get(i).getOpcode();
            if (incoming[i] || real.get(i) instanceof JumpInsnNode || op == Opcodes.ATHROW
                    || op == Opcodes.PUTFIELD || op == Opcodes.PUTSTATIC
                    || (op >= Opcodes.IRETURN && op <= Opcodes.RETURN)) return i;
        }
        return end;
    }

    // Only a single string-to-display path, entirely within the arm. The graph
    // represents a builder as NEW -> toString plus the literal -> ctor/append edge.
    static boolean display(String owner, List<AbstractInsnNode> real, int site,
            List<LiteralUseEvidence.Edge> edges, int start, int end) {
        if (edges.size() != 1 && edges.size() != 3) return false;
        LiteralUseEvidence.Edge input = null, render = null, sink = null;
        for (var edge : edges) {
            if (edge.merged() || edge.from() < start || edge.from() >= end || edge.instruction() <= site
                    || edge.instruction() >= end || !(real.get(edge.instruction()) instanceof MethodInsnNode m)) return false;
            if (edge.forwardTo() == null) {
                if (!isDisplayCall(owner, m, edge.operand())) return false;
                sink = edge;
            } else if (edge.from() == site && edge.operand() == 1 && m.owner.equals(BUILDER) && !m.itf
                    && ((m.getOpcode() == Opcodes.INVOKESPECIAL && m.name.equals("<init>") && m.desc.equals("(" + STRING + ")V"))
                    || (m.getOpcode() == Opcodes.INVOKEVIRTUAL && m.name.equals("append")
                    && m.desc.equals("(" + STRING + ")L" + BUILDER + ";")))) {
                input = edge;
            } else if (edge.operand() == 0 && m.owner.equals(BUILDER) && !m.itf && m.name.equals("toString")
                    && m.getOpcode() == Opcodes.INVOKEVIRTUAL && m.desc.equals("()" + STRING)) {
                render = edge;
            } else return false;
        }
        if (sink == null) return false;
        if (edges.size() == 1) return sink.from() == site;
        return input != null && render != null && render.from() < site
                && input.forwardTo() == render.from()
                && render.instruction() == sink.from() && render.forwardTo() == sink.from()
                && input.instruction() < render.instruction() && render.instruction() < sink.instruction();
    }

    private static boolean isDisplayCall(String owner, MethodInsnNode m, int operand) {
        if (m.getOpcode() == Opcodes.INVOKEINTERFACE && m.itf && operand == 1
                && m.owner.equals(TOOLTIP) && m.name.equals("addPara")) {
            return m.desc.equals("(" + STRING + "F)" + LABEL) || m.desc.equals("(" + STRING + "Ljava/awt/Color;F)" + LABEL)
                    || m.desc.equals("(" + STRING + "FLjava/awt/Color;[" + STRING + ")" + LABEL);
        }
        return !TutorialStageWitness.OWNER.equals(owner) && m.getOpcode() == Opcodes.INVOKESTATIC
                && !m.itf && operand == 0 && m.owner.equals(owner)
                && m.name.equals("addStandardMarketDesc") && m.desc.equals("(" + STRING + MARKET + "L" + TOOLTIP + ";F)V");
    }
}
