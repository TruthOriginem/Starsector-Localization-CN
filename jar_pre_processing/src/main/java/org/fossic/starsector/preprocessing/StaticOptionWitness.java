package org.fossic.starsector.preprocessing;

import java.util.IdentityHashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.objectweb.asm.Opcodes;
import org.objectweb.asm.Type;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.LabelNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.analysis.Analyzer;
import org.objectweb.asm.tree.analysis.AnalyzerException;
import org.objectweb.asm.tree.analysis.SourceInterpreter;
import org.objectweb.asm.tree.analysis.SourceValue;

/** Associates option display literals with verified static field identities. */
final class StaticOptionWitness {
    private static final String SIM_OWNER = "com/fs/starfarer/api/impl/SimulatorPluginImpl";
    private static final String AUTO_OWNER = "com/fs/starfarer/api/plugins/impl/CoreAutofitPlugin";
    private static final String SIM = "com/fs/starfarer/api/plugins/SimulatorPlugin$SimOptionData";
    private static final String AUTO = "com/fs/starfarer/api/plugins/AutofitPlugin$AutofitOption";
    private static final String S = "Ljava/lang/String;";

    private StaticOptionWitness() {}

    private static final class Origins extends SourceInterpreter {
        // An empty parameter origin would disappear at a merge with GETSTATIC.
        private final AbstractInsnNode parameter = new LabelNode();
        Origins() { super(Opcodes.ASM9); }
        @Override public SourceValue newParameterValue(boolean instance, int local, Type type) {
            return new SourceValue(type.getSize(), parameter);
        }
        @Override public SourceValue copyOperation(AbstractInsnNode insn, SourceValue value) { return value; }
    }

    static Map<Integer, String> collect(String owner, MethodNode method, List<AbstractInsnNode> real,
            Map<Integer, List<LiteralUseEvidence.Edge>> evidence, Map<String, String> fields)
            throws AnalyzerException {
        var result = new LinkedHashMap<Integer, String>();
        boolean simulator = SIM_OWNER.equals(owner);
        if (fields.isEmpty() || (!simulator && !AUTO_OWNER.equals(owner))) return result;
        var frames = new Analyzer<>(new Origins()).analyze(owner, method);
        var ranks = new IdentityHashMap<AbstractInsnNode, Integer>();
        for (int i = 0; i < real.size(); i++) ranks.put(real.get(i), i);
        for (int call = 0; call < real.size(); call++) {
            if (!(real.get(call) instanceof MethodInsnNode ctor) || ctor.getOpcode() != Opcodes.INVOKESPECIAL
                    || ctor.itf || !ctor.name.equals("<init>") || !ctor.owner.equals(simulator ? SIM : AUTO)) continue;
            boolean signature = simulator
                    ? ctor.desc.equals("(" + S + S + S + S + ")V")
                        || ctor.desc.equals("(" + S + S + S + "Z" + S + S + ")V")
                    : ctor.desc.equals("(" + S + S + "Z" + S + ")V");
            if (!signature) continue;
            var frame = frames[method.instructions.indexOf(ctor)];
            int count = Type.getArgumentTypes(ctor.desc).length;
            if (frame == null || frame.getStackSize() < count + 1) continue;
            int base = frame.getStackSize() - count;
            var key = single(frame.getStack(base));
            if (!(key instanceof FieldInsnNode field) || field.getOpcode() != Opcodes.GETSTATIC
                    || !field.owner.equals(owner) || !field.desc.equals(S)
                    || fields.get(field.name) == null) continue;
            for (int operand : simulator ? new int[] {2, 3} : new int[] {2, 4}) {
                var origin = single(frame.getStack(base + operand - 1));
                Integer site = ranks.get(origin);
                if (!(origin instanceof LdcInsnNode literal) || !(literal.cst instanceof String) || site == null) continue;
                var edges = evidence.get(site);
                if (edges == null || edges.size() != 1) continue;
                var edge = edges.get(0);
                if (edge.from() == site && edge.instruction() == call && edge.operand() == operand
                        && edge.forwardTo() == null && !edge.merged()
                        && edge.consumer().equals(ctor.owner + "#" + ctor.name + "#" + ctor.desc)) {
                    result.put(site, fields.get(field.name));
                }
            }
        }
        return result;
    }

    private static AbstractInsnNode single(SourceValue value) {
        return value != null && value.insns.size() == 1 ? value.insns.iterator().next() : null;
    }
}
