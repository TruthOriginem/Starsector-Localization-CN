package org.fossic.starsector.preprocessing;

import static org.objectweb.asm.Opcodes.*;

import java.util.List;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.TypeInsnNode;

/** Identify only the local operation that supplied the preceding builder text. */
final class Rc8PercentPrefix {
    static final String HEADER = "key\tldc\tprefix\n";
    private static final String BUILDER = "java/lang/StringBuilder";
    private static final String STRING = "Ljava/lang/String;";
    private static final String UNKNOWN = "unproven";

    private Rc8PercentPrefix() {}

    private static boolean call(AbstractInsnNode op, int opcode, String owner, String name, String desc) {
        return op instanceof MethodInsnNode m && m.getOpcode() == opcode && !m.itf
                && m.owner.equals(owner) && m.name.equals(name) && m.desc.equals(desc);
    }

    private static boolean append(AbstractInsnNode op, String type) {
        return call(op, INVOKEVIRTUAL, BUILDER, "append", "(" + type + ")L" + BUILDER + ";");
    }

    static String inspect(List<AbstractInsnNode> ops, int ldc, List<LiteralUseEvidence.Edge> edges) {
        var uses = edges.stream().filter(e -> e.from() == ldc).toList();
        if (uses.size() != 1 || ldc < 1 || ldc + 1 >= ops.size()) return UNKNOWN;
        var use = uses.get(0);
        Integer builder = use.forwardTo();
        if (use.instruction() != ldc + 1 || use.operand() != 1 || use.merged() || builder == null
                || builder < 0 || builder >= ldc || !(ops.get(builder) instanceof TypeInsnNode allocation)
                || allocation.getOpcode() != NEW || !allocation.desc.equals(BUILDER)) return UNKNOWN;
        // Require physical adjacency too: a jump target between ranked instructions
        // can allow other control-flow paths to bypass the preceding operation.
        var previous = ops.get(ldc - 1);
        if (previous.getNext() != ops.get(ldc) || ops.get(ldc).getNext() != ops.get(ldc + 1)
                || !append(ops.get(ldc + 1), STRING)) return UNKNOWN;
        if (append(previous, "I")) return "int_append";
        if (append(previous, STRING)) return "string_append";

        // Constructors return void. Prove the surviving receiver is the duplicate
        // of the new builder; never infer its value from a nearby unrelated <init>.
        if (!call(previous, INVOKESPECIAL, BUILDER, "<init>", "(" + STRING + ")V")) return UNKNOWN;
        for (int i = builder; i < ldc; i++) if (ops.get(i).getNext() != ops.get(i + 1)) return UNKNOWN;
        if (ops.get(builder + 1).getOpcode() != DUP) return UNKNOWN;
        if (ldc - builder == 5 && ops.get(builder + 2).getOpcode() == ALOAD
                && call(ops.get(ldc - 2), INVOKESTATIC, "java/lang/String", "valueOf", "(Ljava/lang/Object;)" + STRING))
            return "object_constructor";
        if (ldc - builder == 6 && ops.get(builder + 2).getOpcode() == FLOAD
                && (ops.get(builder + 3).getOpcode() == F2I
                    || call(ops.get(builder + 3), INVOKESTATIC, "java/lang/Math", "round", "(F)I"))
                && call(ops.get(ldc - 2), INVOKESTATIC, "java/lang/String", "valueOf", "(I)" + STRING))
            return "int_constructor";
        return UNKNOWN;
    }
}
