package org.fossic.starsector.preprocessing;

import java.util.HashMap;
import java.util.IdentityHashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.objectweb.asm.Opcodes;
import org.objectweb.asm.Type;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.LookupSwitchInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TableSwitchInsnNode;
import org.objectweb.asm.tree.TypeInsnNode;
import org.objectweb.asm.tree.analysis.Analyzer;
import org.objectweb.asm.tree.analysis.AnalyzerException;
import org.objectweb.asm.tree.analysis.Frame;
import org.objectweb.asm.tree.analysis.SourceInterpreter;
import org.objectweb.asm.tree.analysis.SourceValue;

/** Read-only evidence for directly constructed and stored enum constants. */
final class EnumSiteWitness {
    private static final Type STRING = Type.getType(String.class);

    private EnumSiteWitness() {}

    /** Preserve allocation and literal origins across DUP and local-variable copies. */
    private static final class Origins extends SourceInterpreter {
        Origins() {
            super(Opcodes.ASM9);
        }

        @Override
        public SourceValue copyOperation(AbstractInsnNode insn, SourceValue value) {
            return value;
        }
    }

    static Map<Integer, String> collect(ClassNode owner, MethodNode method, List<AbstractInsnNode> real,
            Map<Integer, List<LiteralUseEvidence.Edge>> evidence) throws AnalyzerException {
        var result = new LinkedHashMap<Integer, String>();
        if ((owner.access & Opcodes.ACC_ENUM) == 0 || !"java/lang/Enum".equals(owner.superName)
                || !"<clinit>".equals(method.name) || !"()V".equals(method.desc)
                || (method.access & Opcodes.ACC_STATIC) == 0 || !method.tryCatchBlocks.isEmpty()) {
            return result;
        }
        for (var insn : real) {
            if (insn instanceof JumpInsnNode || insn instanceof TableSwitchInsnNode
                    || insn instanceof LookupSwitchInsnNode) {
                return result;
            }
        }

        var frames = new Analyzer<>(new Origins()).analyze(owner.name, method);
        var byInstruction = new IdentityHashMap<AbstractInsnNode, Frame<SourceValue>>();
        var all = method.instructions.toArray();
        for (int i = 0; i < all.length; i++) {
            byInstruction.put(all[i], frames[i]);
        }
        var ranks = new IdentityHashMap<AbstractInsnNode, Integer>();
        var fieldWrites = new HashMap<String, Integer>();
        var names = new HashMap<String, Integer>();
        var constructors = new IdentityHashMap<AbstractInsnNode, Integer>();
        for (int i = 0; i < real.size(); i++) {
            var insn = real.get(i);
            ranks.put(insn, i);
            if (insn instanceof FieldInsnNode field && field.getOpcode() == Opcodes.PUTSTATIC
                    && field.owner.equals(owner.name)) {
                fieldWrites.merge(field.name + "\u0000" + field.desc, 1, Integer::sum);
            }
            if (!(insn instanceof MethodInsnNode ctor) || !isConstructor(owner, ctor)) {
                continue;
            }
            var args = Type.getArgumentTypes(ctor.desc);
            var frame = byInstruction.get(insn);
            if (frame == null || frame.getStackSize() < args.length + 1) {
                continue;
            }
            int receiver = frame.getStackSize() - args.length - 1;
            var allocation = singleOrigin(frame.getStack(receiver));
            if (allocation != null) {
                constructors.merge(allocation, 1, Integer::sum);
            }
            if (args.length < 2 || !args[0].equals(STRING) || args[1].getSort() != Type.INT) {
                continue;
            }
            // Count every literal origin, including merged and otherwise unsupported uses.
            for (var origin : frame.getStack(receiver + 1).insns) {
                if (origin instanceof LdcInsnNode ldc && ldc.cst instanceof String name
                        && name.matches("[A-Z][A-Z0-9_]*")) {
                    names.merge(name, 1, Integer::sum);
                }
            }
        }

        for (int call = 0; call + 1 < real.size(); call++) {
            if (!(real.get(call) instanceof MethodInsnNode ctor) || !isConstructor(owner, ctor)
                    || !(real.get(call + 1) instanceof FieldInsnNode field)
                    || field.getOpcode() != Opcodes.PUTSTATIC || !field.owner.equals(owner.name)
                    || !field.desc.equals("L" + owner.name + ";")
                    || fieldWrites.getOrDefault(field.name + "\u0000" + field.desc, 0) != 1
                    || owner.fields.stream().noneMatch(f -> f.name.equals(field.name) && f.desc.equals(field.desc)
                            && (f.access & (Opcodes.ACC_ENUM | Opcodes.ACC_STATIC))
                            == (Opcodes.ACC_ENUM | Opcodes.ACC_STATIC))) {
                continue;
            }
            Type[] args = Type.getArgumentTypes(ctor.desc);
            var frame = byInstruction.get(ctor);
            var storeFrame = byInstruction.get(field);
            if (args.length < 3 || !args[0].equals(STRING) || args[1].getSort() != Type.INT
                    || Type.getReturnType(ctor.desc).getSort() != Type.VOID || frame == null
                    || storeFrame == null || frame.getStackSize() < args.length + 1
                    || storeFrame.getStackSize() == 0) {
                continue;
            }
            int receiver = frame.getStackSize() - args.length - 1;
            var allocation = singleOrigin(frame.getStack(receiver));
            Integer allocationRank = ranks.get(allocation);
            if (!(allocation instanceof TypeInsnNode created) || created.getOpcode() != Opcodes.NEW
                    || !created.desc.equals(owner.name) || allocationRank == null || allocationRank + 1 >= call
                    || real.get(allocationRank + 1).getOpcode() != Opcodes.DUP
                    || allocation != singleOrigin(storeFrame.getStack(storeFrame.getStackSize() - 1))
                    || constructors.getOrDefault(allocation, 0) != 1) {
                continue;
            }
            var nameOrigin = singleOrigin(frame.getStack(receiver + 1));
            Integer nameRank = ranks.get(nameOrigin);
            if (!(nameOrigin instanceof LdcInsnNode ldc) || !(ldc.cst instanceof String name)
                    || !name.matches("[A-Z][A-Z0-9_]*") || names.getOrDefault(name, 0) != 1
                    || nameRank == null || !direct(evidence, nameRank, call, 1)) {
                continue;
            }
            for (int arg = 2; arg < args.length; arg++) {
                if (!args[arg].equals(STRING)) {
                    continue;
                }
                var origin = singleOrigin(frame.getStack(receiver + 1 + arg));
                Integer rank = ranks.get(origin);
                if (origin instanceof LdcInsnNode display && display.cst instanceof String
                        && rank != null && origin != nameOrigin && direct(evidence, rank, call, arg + 1)) {
                    result.put(rank, name);
                }
            }
        }
        return result;
    }

    private static boolean isConstructor(ClassNode owner, MethodInsnNode insn) {
        return insn.getOpcode() == Opcodes.INVOKESPECIAL && insn.owner.equals(owner.name)
                && insn.name.equals("<init>");
    }

    private static AbstractInsnNode singleOrigin(SourceValue value) {
        return value != null && value.insns.size() == 1 ? value.insns.iterator().next() : null;
    }

    private static boolean direct(Map<Integer, List<LiteralUseEvidence.Edge>> evidence, int site,
            int call, int operand) {
        var edges = evidence.get(site);
        return edges != null && edges.size() == 1 && edges.get(0).from() == site
                && edges.get(0).instruction() == call && edges.get(0).operand() == operand
                && edges.get(0).forwardTo() == null && !edges.get(0).merged();
    }
}
