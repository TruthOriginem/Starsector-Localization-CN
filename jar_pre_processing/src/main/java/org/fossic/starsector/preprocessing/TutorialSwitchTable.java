package org.fossic.starsector.preprocessing;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.objectweb.asm.Opcodes;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.FieldNode;
import org.objectweb.asm.tree.IntInsnNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LabelNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TryCatchBlockNode;
import org.objectweb.asm.tree.VarInsnNode;

/** Recognizes the ECJ tutorial enum switch table without guessing its numbering. */
final class TutorialSwitchTable {
    private TutorialSwitchTable() {}

    static Map<Integer, String> collect(ClassNode owner, Set<String> names) {
        if (owner == null || !TutorialStageWitness.OWNER.equals(owner.name) || names.isEmpty()) return Map.of();
        String enumName = TutorialStageWitness.ENUM;
        String enumDesc = "L" + enumName + ";";
        String table = TutorialStageWitness.TABLE;
        if (owner.fields.stream().filter(f -> f.name.equals("stage") && f.desc.equals(enumDesc)
                && (f.access & Opcodes.ACC_STATIC) == 0).count() != 1) return Map.of();
        FieldNode cache = null;
        for (FieldNode field : owner.fields) {
            if (field.name.equals(table)) {
                if (cache != null || !field.desc.equals("[I") || field.value != null
                        || field.access != (Opcodes.ACC_PRIVATE | Opcodes.ACC_STATIC
                        | Opcodes.ACC_VOLATILE | Opcodes.ACC_SYNTHETIC)) return Map.of();
                cache = field;
            }
        }
        MethodNode helper = null;
        for (MethodNode method : owner.methods) {
            if (method.name.equals(table)) {
                if (helper != null || !method.desc.equals("()[I")
                        || method.access != (Opcodes.ACC_STATIC | Opcodes.ACC_SYNTHETIC)) return Map.of();
                helper = method;
            }
        }
        if (cache == null || helper == null) return Map.of();
        int reads = 0, writes = 0;
        for (MethodNode method : owner.methods) {
            for (AbstractInsnNode insn : method.instructions) {
                // The helper returns the cached array itself. Reject even an unrelated
                // caller in this class if it could retain or modify the returned table.
                if (insn instanceof MethodInsnNode call && call.owner.equals(owner.name) && call.name.equals(table)
                        && !TutorialStageWitness.stageLoad(call)) return Map.of();
                if (insn instanceof FieldInsnNode field && field.owner.equals(owner.name)
                        && field.name.equals(table)) {
                    if (method != helper || !field.desc.equals("[I")) return Map.of();
                    if (field.getOpcode() == Opcodes.GETSTATIC) reads++;
                    else if (field.getOpcode() == Opcodes.PUTSTATIC) writes++;
                    else return Map.of();
                }
            }
        }
        if (reads != 1 || writes != 1 || helper.tryCatchBlocks.size() != names.size()) return Map.of();
        List<AbstractInsnNode> ins = new ArrayList<>();
        for (AbstractInsnNode n : helper.instructions) if (n.getOpcode() >= 0) ins.add(n);
        if (ins.size() != 9 + names.size() * 7 + 4) return Map.of();
        if (!field(ins.get(0), Opcodes.GETSTATIC, owner.name, table, "[I")
                || ins.get(1).getOpcode() != Opcodes.DUP
                || !(ins.get(2) instanceof JumpInsnNode branch) || branch.getOpcode() != Opcodes.IFNULL
                || ins.get(3).getOpcode() != Opcodes.ARETURN || next(branch.label) != ins.get(4)
                || ins.get(4).getOpcode() != Opcodes.POP
                || !call(ins.get(5), Opcodes.INVOKESTATIC, enumName, "values", "()[" + enumDesc)
                || ins.get(6).getOpcode() != Opcodes.ARRAYLENGTH
                || !(ins.get(7) instanceof IntInsnNode array) || array.getOpcode() != Opcodes.NEWARRAY
                || array.operand != Opcodes.T_INT || !var(ins.get(8), Opcodes.ASTORE, 0)) return Map.of();
        // The first assignment begins immediately after ASTORE; every protected range ends at GOTO.
        int i = 9;
        Map<Integer, String> result = new LinkedHashMap<>();
        Set<String> seen = new HashSet<>();
        Set<TryCatchBlockNode> used = new HashSet<>();
        for (int count = 0; count < names.size(); count++, i += 7) {
            if (!var(ins.get(i), Opcodes.ALOAD, 0)
                    || !(ins.get(i + 1) instanceof FieldInsnNode f) || f.getOpcode() != Opcodes.GETSTATIC
                    || !f.owner.equals(enumName) || !f.desc.equals(enumDesc) || !names.contains(f.name)
                    || !seen.add(f.name) || !call(ins.get(i + 2), Opcodes.INVOKEVIRTUAL, enumName, "ordinal", "()I")
                    || ins.get(i + 4).getOpcode() != Opcodes.IASTORE
                    || !(ins.get(i + 5) instanceof JumpInsnNode jump) || jump.getOpcode() != Opcodes.GOTO
                    || ins.get(i + 6).getOpcode() != Opcodes.POP || next(jump.label) != ins.get(i + 7)) return Map.of();
            int number = integer(ins.get(i + 3));
            if (number <= 0 || result.put(number, f.name) != null) return Map.of();
            TryCatchBlockNode match = null;
            for (TryCatchBlockNode block : helper.tryCatchBlocks) {
                if ("java/lang/NoSuchFieldError".equals(block.type) && next(block.start) == ins.get(i)
                        && next(block.end) == ins.get(i + 5) && next(block.handler) == ins.get(i + 6)) {
                    if (match != null) return Map.of();
                    match = block;
                }
            }
            if (match == null || !used.add(match)) return Map.of();
        }
        if (!seen.equals(names) || used.size() != helper.tryCatchBlocks.size()
                || !var(ins.get(i), Opcodes.ALOAD, 0) || ins.get(i + 1).getOpcode() != Opcodes.DUP
                || !field(ins.get(i + 2), Opcodes.PUTSTATIC, owner.name, table, "[I")
                || ins.get(i + 3).getOpcode() != Opcodes.ARETURN) return Map.of();
        return Map.copyOf(result);
    }

    private static AbstractInsnNode next(LabelNode label) {
        AbstractInsnNode node = label;
        while (node != null && node.getOpcode() < 0) node = node.getNext();
        return node;
    }

    private static boolean var(AbstractInsnNode n, int opcode, int index) {
        return n instanceof VarInsnNode v && v.getOpcode() == opcode && v.var == index;
    }

    private static boolean field(AbstractInsnNode n, int opcode, String owner, String name, String desc) {
        return n instanceof FieldInsnNode f && f.getOpcode() == opcode && f.owner.equals(owner)
                && f.name.equals(name) && f.desc.equals(desc);
    }

    private static boolean call(AbstractInsnNode n, int opcode, String owner, String name, String desc) {
        return n instanceof MethodInsnNode m && m.getOpcode() == opcode && !m.itf
                && m.owner.equals(owner) && m.name.equals(name) && m.desc.equals(desc);
    }

    private static int integer(AbstractInsnNode n) {
        int opcode = n.getOpcode();
        if (opcode >= Opcodes.ICONST_0 && opcode <= Opcodes.ICONST_5) return opcode - Opcodes.ICONST_0;
        if (n instanceof IntInsnNode v && (opcode == Opcodes.BIPUSH || opcode == Opcodes.SIPUSH)) return v.operand;
        if (n instanceof LdcInsnNode v && v.cst instanceof Integer value) return value;
        return -1;
    }
}
