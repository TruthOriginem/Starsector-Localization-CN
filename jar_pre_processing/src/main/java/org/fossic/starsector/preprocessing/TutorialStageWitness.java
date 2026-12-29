package org.fossic.starsector.preprocessing;

import java.util.IdentityHashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import org.objectweb.asm.Opcodes;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.IincInsnNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LabelNode;
import org.objectweb.asm.tree.LookupSwitchInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TableSwitchInsnNode;
import org.objectweb.asm.tree.VarInsnNode;

/** Tutorial list and detail text are separate consumers of the same named stage. */
final class TutorialStageWitness {
    static final String OWNER = "com/fs/starfarer/api/impl/campaign/tutorial/TutorialMissionIntel";
    static final String ENUM = OWNER + "$TutorialMissionStage";
    static final String TABLE = "$SWITCH_TABLE$" + ENUM.replace('/', '$');
    private static final String TOOLTIP = "Lcom/fs/starfarer/api/ui/TooltipMakerAPI;";
    private static final String MODE = "Lcom/fs/starfarer/api/campaign/comm/IntelInfoPlugin$ListInfoMode;";

    private TutorialStageWitness() {}

    static boolean supports(String owner, MethodNode method) {
        return OWNER.equals(owner) && (method.access & Opcodes.ACC_STATIC) == 0
                && ((method.name.equals("addBulletPoints") && method.desc.equals("(" + TOOLTIP + MODE + ")V"))
                || (method.name.equals("createSmallDescription") && method.desc.equals("(" + TOOLTIP + "FF)V")));
    }

    static Map<Integer, String> collect(String owner, MethodNode method, List<AbstractInsnNode> real,
            Map<Integer, List<LiteralUseEvidence.Edge>> evidence, Map<Integer, String> table) {
        if (table.isEmpty() || !supports(owner, method) || !method.tryCatchBlocks.isEmpty()) return Map.of();
        var labels = new IdentityHashMap<LabelNode, Integer>();
        int rank = 0, dispatch = -1;
        for (var insn : method.instructions) {
            if (insn instanceof LabelNode label) labels.put(label, rank);
            int op = insn.getOpcode();
            if (insn instanceof TableSwitchInsnNode) {
                if (dispatch >= 0) return Map.of();
                dispatch = rank;
            }
            if (insn instanceof LookupSwitchInsnNode || op == Opcodes.JSR || op == Opcodes.RET
                    || (insn instanceof VarInsnNode v && v.var == 0 && op >= Opcodes.ISTORE && op <= Opcodes.ASTORE)
                    || (insn instanceof IincInsnNode inc && inc.var == 0)) return Map.of();
            if (op >= 0) rank++;
        }
        if (dispatch < 5 || !stageLoad(real.get(dispatch - 5))) return Map.of();
        var sw = (TableSwitchInsnNode) real.get(dispatch);
        int end = labels.getOrDefault(sw.dflt, -1);
        if (end <= dispatch || end >= real.size() || sw.labels.size() != table.size()
                || (long) sw.max - sw.min + 1 != table.size()) return Map.of();
        // The target order bounds the blocks. Only the verified assignment table names them.
        var arms = new TreeMap<Integer, String>();
        for (int i = 0; i < sw.labels.size(); i++) {
            int start = labels.getOrDefault(sw.labels.get(i), -1);
            String name = table.get(sw.min + i);
            if (start <= dispatch || start >= end || name == null || arms.put(start, name) != null) return Map.of();
        }
        if (arms.firstKey() != dispatch + 1) return Map.of();
        for (int i = 0; i < real.size(); i++) {
            if (!(real.get(i) instanceof JumpInsnNode jump)) continue;
            int target = labels.getOrDefault(jump.label, -1);
            if (target < 0 || (target > dispatch - 5 && target < end)) return Map.of();
            if (i > dispatch && i < end && (jump.getOpcode() != Opcodes.GOTO || target != end
                    || !arms.containsKey(i + 1))) return Map.of();
        }
        var result = new LinkedHashMap<Integer, String>();
        for (var arm : arms.entrySet()) {
            int start = arm.getKey();
            Integer next = arms.higherKey(start);
            int limit = next == null ? end : next - 1;
            if (limit <= start || (next != null && real.get(limit).getOpcode() != Opcodes.GOTO)) return Map.of();
            for (int i = start; i < limit; i++) {
                int op = real.get(i).getOpcode();
                if (op == Opcodes.ATHROW || op == Opcodes.PUTFIELD || op == Opcodes.PUTSTATIC
                        || (op >= Opcodes.IRETURN && op <= Opcodes.RETURN)) return Map.of();
                var edges = evidence.get(i);
                if (edges != null && StageBranchWitness.display(owner, real, i, edges, start, limit)) {
                    result.put(i, arm.getValue());
                }
            }
        }
        return result;
    }

    private static AbstractInsnNode next(AbstractInsnNode node) {
        do { node = node.getNext(); } while (node != null && node.getOpcode() < 0);
        return node;
    }

    static boolean stageLoad(AbstractInsnNode first) {
        return first instanceof MethodInsnNode helper && helper.getOpcode() == Opcodes.INVOKESTATIC
                && !helper.itf && helper.owner.equals(OWNER) && helper.name.equals(TABLE) && helper.desc.equals("()[I")
                && next(helper) instanceof VarInsnNode self && self.getOpcode() == Opcodes.ALOAD && self.var == 0
                && next(self) instanceof FieldInsnNode field && field.getOpcode() == Opcodes.GETFIELD
                && field.owner.equals(OWNER) && field.name.equals("stage") && field.desc.equals("L" + ENUM + ";")
                && next(field) instanceof MethodInsnNode ordinal && ordinal.getOpcode() == Opcodes.INVOKEVIRTUAL
                && !ordinal.itf && ordinal.owner.equals(ENUM) && ordinal.name.equals("ordinal") && ordinal.desc.equals("()I")
                && next(ordinal) != null && next(ordinal).getOpcode() == Opcodes.IALOAD;
    }
}
