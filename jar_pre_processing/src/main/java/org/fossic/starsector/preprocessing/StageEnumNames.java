package org.fossic.starsector.preprocessing;

import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;
import org.objectweb.asm.Opcodes;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.FieldNode;
import org.objectweb.asm.tree.IntInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TypeInsnNode;
import org.objectweb.asm.tree.VarInsnNode;

/** Recognizes only simple, directly initialized enum constants. */
final class StageEnumNames {
    private static final String CTOR = "(Ljava/lang/String;I)V";
    private StageEnumNames() {}

    static Set<String> collect(ClassNode node) {
        if (node == null || node.name == null || (node.access & Opcodes.ACC_ENUM) == 0
                || !"java/lang/Enum".equals(node.superName)) return Set.of();
        String desc = "L" + node.name + ";";
        Set<String> fields = new LinkedHashSet<>();
        for (FieldNode f : node.fields) {
            if (f.desc.equals(desc) && (f.access & Opcodes.ACC_ENUM) != 0) {
                if ((f.access & (Opcodes.ACC_STATIC | Opcodes.ACC_FINAL)) != (Opcodes.ACC_STATIC | Opcodes.ACC_FINAL)
                        || !fields.add(f.name) || f.value != null) return Set.of();
            }
        }
        if (fields.isEmpty()) return Set.of();
        MethodNode init = null, clinit = null;
        for (MethodNode m : node.methods) {
            if (m.name.equals("<init>") && m.desc.equals(CTOR)) {
                if (init != null) return Set.of();
                init = m;
            }
            if (m.name.equals("<clinit>")) {
                if (clinit != null) return Set.of();
                clinit = m;
            }
        }
        if (init == null || (init.access & (Opcodes.ACC_STATIC | Opcodes.ACC_ABSTRACT | Opcodes.ACC_NATIVE)) != 0
                || !init.tryCatchBlocks.isEmpty() || clinit == null || !clinit.desc.equals("()V")
                || (clinit.access & Opcodes.ACC_STATIC) == 0 || !clinit.tryCatchBlocks.isEmpty()) return Set.of();
        List<AbstractInsnNode> c = real(init);
        if (c.size() != 5 || !var(c.get(0), Opcodes.ALOAD, 0) || !var(c.get(1), Opcodes.ALOAD, 1)
                || !var(c.get(2), Opcodes.ILOAD, 2) || !call(c.get(3), Opcodes.INVOKESPECIAL, "java/lang/Enum", "<init>", CTOR)
                || c.get(4).getOpcode() != Opcodes.RETURN) return Set.of();
        List<AbstractInsnNode> ins = real(clinit);
        Set<String> result = new LinkedHashSet<>();
        int i = 0;
        while (i + 5 < ins.size() && ins.get(i).getOpcode() == Opcodes.NEW) {
            if (!(ins.get(i) instanceof TypeInsnNode n) || !n.desc.equals(node.name)
                    || ins.get(i + 1).getOpcode() != Opcodes.DUP
                    || !(ins.get(i + 2) instanceof LdcInsnNode l) || !(l.cst instanceof String name)
                    || !name.matches("[A-Z][A-Z0-9_]*") || integer(ins.get(i + 3)) != result.size()
                    || !call(ins.get(i + 4), Opcodes.INVOKESPECIAL, node.name, "<init>", CTOR)
                    || !(ins.get(i + 5) instanceof FieldInsnNode f) || f.getOpcode() != Opcodes.PUTSTATIC
                    || !f.owner.equals(node.name) || !f.desc.equals(desc) || !f.name.equals(name)
                    || !fields.contains(name) || !result.add(name)) return Set.of();
            i += 6;
        }
        if (result.size() != fields.size()) return Set.of();
        // ECJ emits the values array inline; javac calls its synthetic $values method.
        if (i < ins.size() && call(ins.get(i), Opcodes.INVOKESTATIC, node.name, "$values", "()[" + desc)) {
            // The helper may have arbitrary side effects, so prove its body too.
            MethodNode helper = null;
            for (MethodNode m : node.methods) if (m.name.equals("$values") && m.desc.equals("()[" + desc)) {
                if (helper != null) return Set.of();
                helper = m;
            }
            if (helper == null || (helper.access & (Opcodes.ACC_STATIC | Opcodes.ACC_SYNTHETIC))
                    != (Opcodes.ACC_STATIC | Opcodes.ACC_SYNTHETIC) || !helper.tryCatchBlocks.isEmpty()) return Set.of();
            List<AbstractInsnNode> h = real(helper);
            int end = array(h, 0, node.name, desc, result);
            if (end < 0 || end + 1 != h.size() || h.get(end).getOpcode() != Opcodes.ARETURN) return Set.of();
            i++;
        } else {
            i = array(ins, i, node.name, desc, result);
            if (i < 0) return Set.of();
        }
        if (i + 2 != ins.size() || !(ins.get(i) instanceof FieldInsnNode f)
                || f.getOpcode() != Opcodes.PUTSTATIC || !f.owner.equals(node.name) || !f.desc.equals("[" + desc)
                || ins.get(i + 1).getOpcode() != Opcodes.RETURN) return Set.of();
        long matches = node.fields.stream().filter(x -> x.name.equals(f.name) && x.desc.equals(f.desc)
                && (x.access & (Opcodes.ACC_STATIC | Opcodes.ACC_FINAL | Opcodes.ACC_SYNTHETIC))
                == (Opcodes.ACC_STATIC | Opcodes.ACC_FINAL | Opcodes.ACC_SYNTHETIC)).count();
        return matches == 1 ? result : Set.of();
    }

    private static int array(List<AbstractInsnNode> a, int i, String owner, String desc, Set<String> names) {
        if (i + 2 > a.size() || integer(a.get(i)) != names.size()
                || !(a.get(i + 1) instanceof TypeInsnNode t) || t.getOpcode() != Opcodes.ANEWARRAY || !t.desc.equals(owner)) return -1;
        i += 2;
        int ordinal = 0;
        for (String name : names) {
            if (i + 4 > a.size() || a.get(i).getOpcode() != Opcodes.DUP || integer(a.get(i + 1)) != ordinal++
                    || !(a.get(i + 2) instanceof FieldInsnNode f) || f.getOpcode() != Opcodes.GETSTATIC
                    || !f.owner.equals(owner) || !f.name.equals(name) || !f.desc.equals(desc)
                    || a.get(i + 3).getOpcode() != Opcodes.AASTORE) return -1;
            i += 4;
        }
        return i;
    }

    private static List<AbstractInsnNode> real(MethodNode m) {
        List<AbstractInsnNode> out = new ArrayList<>();
        for (AbstractInsnNode n : m.instructions) if (n.getOpcode() >= 0) out.add(n);
        return out;
    }

    private static boolean var(AbstractInsnNode n, int op, int index) {
        return n instanceof VarInsnNode v && v.getOpcode() == op && v.var == index;
    }

    private static boolean call(AbstractInsnNode n, int op, String owner, String name, String desc) {
        return n instanceof MethodInsnNode m && m.getOpcode() == op && !m.itf
                && m.owner.equals(owner) && m.name.equals(name) && m.desc.equals(desc);
    }

    private static int integer(AbstractInsnNode n) {
        int op = n.getOpcode();
        if (op >= Opcodes.ICONST_0 && op <= Opcodes.ICONST_5) return op - Opcodes.ICONST_0;
        if (n instanceof IntInsnNode v && (op == Opcodes.BIPUSH || op == Opcodes.SIPUSH)) return v.operand;
        if (n instanceof LdcInsnNode l && l.cst instanceof Integer v) return v;
        return -1;
    }
}
