package org.fossic.starsector.preprocessing;

import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.objectweb.asm.Opcodes;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;

/** Match a display argument to an independently loaded key at the very same call. */
final class ArgumentWitness {
    private static final String S = "Ljava/lang/String;";
    private static final String SIM = "com/fs/starfarer/api/plugins/SimulatorPlugin$SimOptionData";
    private static final String DEPOSIT = "com/fs/starfarer/api/impl/PlanetSearchData$ResourceDepositsData";
    private static final String MEMORY = "com/fs/starfarer/api/campaign/rules/MemoryAPI";

    private ArgumentWitness() {}

    private record Operand(int call, int position) {}

    private enum Kind {
        TOKEN("", "\\$[A-Za-z][A-Za-z0-9_]*", 2),
        SIMULATOR("sim:", "[A-Z][A-Z0-9_]*", 3),
        RESOURCE("deposit:", "[a-z][a-z0-9_]*", 2);

        final String prefix;
        final String pattern;
        final int lastDisplay;

        Kind(String prefix, String pattern, int lastDisplay) {
            this.prefix = prefix;
            this.pattern = pattern;
            this.lastDisplay = lastDisplay;
        }
    }

    private static Kind kind(MethodInsnNode m) {
        if (m.getOpcode() == Opcodes.INVOKEINTERFACE && m.itf) {
            if (m.owner.equals("java/util/Map") && m.name.equals("put")
                    && m.desc.equals("(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;")) return Kind.TOKEN;
            if (m.owner.equals(MEMORY) && m.name.equals("set")
                    && m.desc.equals("(Ljava/lang/String;Ljava/lang/Object;F)V")) return Kind.TOKEN;
        }
        if (m.getOpcode() != Opcodes.INVOKESPECIAL || m.itf || !m.name.equals("<init>")) return null;
        if (m.owner.equals(SIM) && (m.desc.equals("(" + S + S + S + S + ")V")
                || m.desc.equals("(" + S + S + S + "Z" + S + S + ")V"))) return Kind.SIMULATOR;
        if (m.owner.equals(DEPOSIT) && m.desc.equals("(" + S + S + ")V")) return Kind.RESOURCE;
        return null;
    }

    static Map<Integer, String> collect(List<AbstractInsnNode> real,
            Map<Integer, List<LiteralUseEvidence.Edge>> evidence) {
        var operands = new HashMap<Operand, Integer>();
        // Do not discard a competing source just because it has other uses or a merged origin.
        for (var entry : evidence.entrySet()) {
            int site = entry.getKey();
            for (var edge : entry.getValue()) {
                if (edge.operand() < 1 || edge.operand() > 3
                        || !(real.get(edge.instruction()) instanceof MethodInsnNode call) || kind(call) == null) continue;
                boolean direct = edge.from() == site && entry.getValue().size() == 1 && !edge.merged()
                        && edge.forwardTo() == null && real.get(site) instanceof LdcInsnNode ldc
                        && ldc.cst instanceof String
                        && edge.consumer().equals(call.owner + "#" + call.name + "#" + call.desc);
                operands.merge(new Operand(edge.instruction(), edge.operand()), direct ? site : -1, (a, b) -> -1);
            }
        }
        var result = new LinkedHashMap<Integer, String>();
        for (var item : operands.entrySet()) {
            var slot = item.getKey();
            int id = item.getValue();
            if (slot.position != 1 || id < 0) continue;
            Kind kind = kind((MethodInsnNode) real.get(slot.call));
            String value = (String) ((LdcInsnNode) real.get(id)).cst;
            if (!value.matches(kind.pattern)) continue;
            for (int arg = 2; arg <= kind.lastDisplay; arg++) {
                int text = operands.getOrDefault(new Operand(slot.call, arg), -1);
                if (text >= 0 && text != id) result.put(text, kind.prefix + value);
            }
        }
        return result;
    }
}
