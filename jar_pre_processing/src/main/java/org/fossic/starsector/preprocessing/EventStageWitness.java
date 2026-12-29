package org.fossic.starsector.preprocessing;

import java.util.List;
import java.util.Map;
import org.objectweb.asm.Opcodes;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TypeInsnNode;
import org.objectweb.asm.tree.VarInsnNode;

/** Event stage identity comes from the list update or the detail argument, never from the text. */
final class EventStageWitness {
    private static final String EVENTS = "com/fs/starfarer/api/impl/campaign/intel/events/";
    private static final String OWNER = EVENTS + "ht/HyperspaceTopographyEventIntel";
    private static final String DATA = EVENTS + "BaseEventIntel$EventStageData";
    private static final String MODE = "Lcom/fs/starfarer/api/campaign/comm/IntelInfoPlugin$ListInfoMode;";
    private static final String TOOLTIP = "com/fs/starfarer/api/ui/TooltipMakerAPI";
    private static final String LABEL = "Lcom/fs/starfarer/api/ui/LabelAPI;";
    private static final String COLOR = "Ljava/awt/Color;";
    private static final String TEXT = "Ljava/lang/String;";
    private static final String DETAILS = "(" + TEXT + "F" + COLOR + "[" + TEXT + ")" + LABEL;
    private static final String BULLETS = "(" + TEXT + "F" + COLOR + COLOR + "[" + TEXT + ")" + LABEL;

    private EventStageWitness() {}

    static boolean supports(String owner, MethodNode method) {
        return owner.equals(OWNER) && (method.access & Opcodes.ACC_STATIC) == 0
                && ((method.name.equals("addBulletPoints") && method.desc.equals("(L" + TOOLTIP + ";" + MODE + "Z" + COLOR + "F)V"))
                || (method.name.equals("addStageDesc") && method.desc.equals("(L" + TOOLTIP + ";Ljava/lang/Object;FZ)V")));
    }

    // The detail argument must be untouched. For the list, require a fresh local with just one
    // definition: this.getListInfoParam() cast to EventStageData. No jump may enter that chain.
    static boolean source(MethodNode method, List<AbstractInsnNode> real, boolean[] incoming, int i) {
        boolean detail = method.name.equals("addStageDesc");
        int load = detail ? i - 1 : i - 2;
        if (load < 0 || !(real.get(load) instanceof VarInsnNode v) || v.getOpcode() != Opcodes.ALOAD) return false;
        if (detail) {
            if (v.var != 2) return false;
        } else if (v.var < 6 || incoming[i - 1] || !(real.get(i - 1) instanceof FieldInsnNode field)
                || field.getOpcode() != Opcodes.GETFIELD || !field.owner.equals(DATA)
                || !field.name.equals("id") || !field.desc.equals("Ljava/lang/Object;")) return false;
        int store = -1;
        for (int n = 0; n < real.size(); n++) {
            if (!(real.get(n) instanceof VarInsnNode write) || write.var != v.var
                    || write.getOpcode() < Opcodes.ISTORE || write.getOpcode() > Opcodes.ASTORE) continue;
            if (detail || store >= 0 || write.getOpcode() != Opcodes.ASTORE) return false;
            store = n;
        }
        if (detail) return true;
        return store >= 3 && store < load && !incoming[store] && !incoming[store - 1] && !incoming[store - 2]
                && real.get(store - 3) instanceof VarInsnNode self && self.var == 0 && self.getOpcode() == Opcodes.ALOAD
                && real.get(store - 2) instanceof MethodInsnNode source && source.getOpcode() == Opcodes.INVOKEVIRTUAL
                && !source.itf && source.owner.equals(OWNER) && source.name.equals("getListInfoParam")
                && source.desc.equals("()Ljava/lang/Object;") && real.get(store - 1) instanceof TypeInsnNode cast
                && cast.getOpcode() == Opcodes.CHECKCAST && cast.desc.equals(DATA);
    }

    static void collectDisplays(List<AbstractInsnNode> real, Map<Integer, List<LiteralUseEvidence.Edge>> evidence,
            int start, int end, String stage, Map<Integer, String> result) {
        for (int site = start; site < end; site++) {
            var uses = evidence.get(site);
            if (uses == null || uses.size() != 1) continue;
            int call = uses.get(0).instruction();
            if (call <= site || call >= end || !direct(uses, site, call, 1)
                    || !(real.get(call) instanceof MethodInsnNode m) || m.getOpcode() != Opcodes.INVOKEINTERFACE
                    || !m.itf || !m.owner.equals(TOOLTIP) || !m.name.equals("addPara")
                    || !(m.desc.equals(DETAILS) || m.desc.equals(BULLETS))) continue;
            result.put(site, stage);
            // AASTORE alone says nothing about the array's destination. Require a complete,
            // contiguous String[1] expression at the final argument of this exact call.
            if (call - 6 > site && real.get(call - 6).getOpcode() == Opcodes.ICONST_1
                    && real.get(call - 5) instanceof TypeInsnNode array && array.getOpcode() == Opcodes.ANEWARRAY
                    && array.desc.equals("java/lang/String") && real.get(call - 4).getOpcode() == Opcodes.DUP
                    && real.get(call - 3).getOpcode() == Opcodes.ICONST_0
                    && real.get(call - 1).getOpcode() == Opcodes.AASTORE
                    && direct(evidence.get(call - 2), call - 2, call - 1, 2)) result.put(call - 2, stage);
        }
    }

    private static boolean direct(List<LiteralUseEvidence.Edge> edges, int site, int target, int operand) {
        if (edges == null || edges.size() != 1) return false;
        var edge = edges.get(0);
        return edge.from() == site && edge.instruction() == target && edge.operand() == operand
                && !edge.merged() && edge.forwardTo() == null;
    }
}
