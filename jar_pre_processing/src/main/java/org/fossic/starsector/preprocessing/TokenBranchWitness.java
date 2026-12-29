package org.fossic.starsector.preprocessing;

import java.util.HashMap;
import java.util.IdentityHashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.objectweb.asm.Opcodes;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LabelNode;
import org.objectweb.asm.tree.LookupSwitchInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TableSwitchInsnNode;

/** Recognize paired token writes in closed, straight-line PersonAPI.isMale() arms only. */
final class TokenBranchWitness {
    private TokenBranchWitness() {}

    static Map<Integer, Boolean> collect(MethodNode method, List<AbstractInsnNode> real,
            Map<Integer, List<LiteralUseEvidence.Edge>> evidence, Map<Integer, String> tokens) {
        var result = new LinkedHashMap<Integer, Boolean>();
        if (tokens.isEmpty() || !method.tryCatchBlocks.isEmpty()) return result;
        var labels = new IdentityHashMap<LabelNode, Integer>();
        int rank = 0;
        for (var insn : method.instructions) {
            if (insn instanceof LabelNode label) labels.put(label, rank);
            if (insn.getOpcode() >= 0) rank++;
        }
        int[] incoming = new int[real.size() + 1];
        for (var insn : real) {
            if (insn instanceof TableSwitchInsnNode || insn instanceof LookupSwitchInsnNode
                    || insn.getOpcode() == Opcodes.JSR || insn.getOpcode() == Opcodes.RET) return result;
            if (insn instanceof JumpInsnNode jump) incoming[labels.get(jump.label)]++;
        }
        for (int i = 0; i + 1 < real.size(); i++) {
            if (!(real.get(i) instanceof MethodInsnNode test) || test.getOpcode() != Opcodes.INVOKEINTERFACE
                    || !test.itf || !test.owner.equals("com/fs/starfarer/api/characters/PersonAPI")
                    || !test.name.equals("isMale") || !test.desc.equals("()Z")
                    || !(real.get(i + 1) instanceof JumpInsnNode branch) || incoming[i + 1] != 0
                    || (branch.getOpcode() != Opcodes.IFEQ && branch.getOpcode() != Opcodes.IFNE)) continue;
            int first = i + 2;
            int second = labels.get(branch.label);
            if (second <= first + 1 || second >= real.size()
                    || !(real.get(second - 1) instanceof JumpInsnNode exit) || exit.getOpcode() != Opcodes.GOTO
                    || incoming[second - 1] != 0) continue;
            int join = labels.get(exit.label);
            if (join <= second || join >= real.size() || !straight(real, incoming, first, second - 1, 0)
                    || !straight(real, incoming, second, join, 1)) continue;
            var left = arm(first, second - 1, tokens, evidence);
            var right = arm(second, join, tokens, evidence);
            for (var pair : left.entrySet()) {
                int a = pair.getValue();
                int b = right.getOrDefault(pair.getKey(), -1);
                if (a < 0 || b < 0) continue;
                boolean fallsThroughWhenMale = branch.getOpcode() == Opcodes.IFEQ;
                result.put(a, fallsThroughWhenMale);
                result.put(b, !fallsThroughWhenMale);
            }
        }
        return result;
    }

    private static boolean straight(List<AbstractInsnNode> real, int[] incoming, int start, int end, int entries) {
        for (int i = start; i < end; i++) {
            int op = real.get(i).getOpcode();
            if (incoming[i] != (i == start ? entries : 0) || real.get(i) instanceof JumpInsnNode
                    || (op >= Opcodes.IRETURN && op <= Opcodes.RETURN) || op == Opcodes.ATHROW) return false;
        }
        return true;
    }

    private record Slot(String consumer, String token) {}

    private static Map<Slot, Integer> arm(int start, int end, Map<Integer, String> tokens,
            Map<Integer, List<LiteralUseEvidence.Edge>> evidence) {
        var entries = new HashMap<Slot, Integer>();
        // ArgumentWitness has proved the two direct operands. Require the adjacent key,
        // value and consuming call to be inside the same arm, and one write per slot.
        for (int site = start + 1; site < end; site++) {
            if (!tokens.getOrDefault(site, "").startsWith("$")) continue;
            var call = evidence.get(site).get(0);
            var key = evidence.get(site - 1);
            if (call.instruction() <= site || call.instruction() >= end || key == null || key.size() != 1
                    || key.get(0).operand() != 1 || key.get(0).instruction() != call.instruction()) continue;
            entries.merge(new Slot(call.consumer(), tokens.get(site)), site, (a, b) -> -1);
        }
        return entries;
    }
}
