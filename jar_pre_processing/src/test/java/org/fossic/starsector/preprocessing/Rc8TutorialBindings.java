package org.fossic.starsector.preprocessing;

import java.io.InputStream;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.jar.JarFile;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.Opcodes;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.IntInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TypeInsnNode;
import org.objectweb.asm.tree.VarInsnNode;

/** Read-only structural regression check for the Windows RC8 fleet tutorial. */
public final class Rc8TutorialBindings {
    private static final String PREFIX = "com/fs/starfarer/tutorial/oOOO/";
    private static final String MAP = "OÓ0000";
    private static final String PAUSE = "super.new";
    private static final String AUTO = "Öô0000";
    private static final String LONG = "Oo" + "O".repeat(254);
    private static final String KEY_OWNER = "com/fs/starfarer/title/" + LONG + "/" + LONG;

    private record Case(String owner, String method, String descriptor, int ldc, int[] locals, String[] fields) {}
    private static final List<Case> CASES = List.of(
        new Case("F", "super", "(F)V", 21, new int[]{3, 4}, new String[]{MAP, PAUSE}),
        new Case("O0OO", "Ò00000", "()Ljava/lang/String;", 6, new int[]{1, 2}, new String[]{MAP, PAUSE}),
        new Case("o0OO", "super", "(F)V", 43, new int[]{3, 5, 4}, new String[]{MAP, AUTO, PAUSE}),
        new Case("o0OO", "Ò00000", "()Ljava/lang/String;", 3, new int[]{1}, new String[]{MAP})
    );

    private static void require(boolean condition, String message) {
        if (!condition) throw new IllegalStateException(message);
    }

    private static ClassNode read(JarFile jar, String owner) throws Exception {
        var entry = jar.getJarEntry(owner + ".class");
        require(entry != null, "Missing class " + owner);
        ClassNode node = new ClassNode();
        try (InputStream in = jar.getInputStream(entry)) {
            new ClassReader(in).accept(node, 0);
        }
        require(owner.equals(node.name), "Wrong class: " + node.name);
        return node;
    }

    private static MethodNode method(ClassNode node, String name, String descriptor) {
        List<MethodNode> matches = node.methods.stream()
            .filter(m -> m.name.equals(name) && m.desc.equals(descriptor)).toList();
        require(matches.size() == 1, "Expected one method " + node.name + "." + name + descriptor);
        return matches.get(0);
    }

    private static List<AbstractInsnNode> instructions(MethodNode method) {
        List<AbstractInsnNode> result = new ArrayList<>();
        for (AbstractInsnNode insn : method.instructions) if (insn.getOpcode() >= 0) result.add(insn);
        return result;
    }

    private static int integer(AbstractInsnNode n) {
        int opcode = n.getOpcode();
        if (opcode >= Opcodes.ICONST_M1 && opcode <= Opcodes.ICONST_5) return opcode - Opcodes.ICONST_0;
        if (n instanceof IntInsnNode v && (opcode == Opcodes.BIPUSH || opcode == Opcodes.SIPUSH)) return v.operand;
        if (n instanceof LdcInsnNode v && v.cst instanceof Integer i) return i;
        throw new IllegalStateException("Expected integer constant, opcode=" + opcode);
    }

    private static void opcode(AbstractInsnNode n, int expected, String where) {
        require(n.getOpcode() == expected, where + ": expected opcode " + expected + ", got " + n.getOpcode());
    }

    private static void checkCase(JarFile jar, Case spec) throws Exception {
        String owner = PREFIX + spec.owner();
        List<AbstractInsnNode> ins = instructions(method(read(jar, owner), spec.method(), spec.descriptor()));
        String where = owner + "." + spec.method() + spec.descriptor();
        Map<Integer, String> localFields = new HashMap<>();
        for (int i = 0; i + 2 < spec.ldc(); i++) {
            if (!(ins.get(i) instanceof FieldInsnNode f) || f.getOpcode() != Opcodes.GETSTATIC
                || !List.of(MAP, PAUSE, AUTO).contains(f.name)) continue;
            require(f.owner.equals(KEY_OWNER + "$oo") && f.desc.equals("L" + f.owner + ";"),
                    where + ": inconsistent binding enum");
            require(ins.get(i + 1) instanceof MethodInsnNode, where + ": missing lookup");
            MethodInsnNode call = (MethodInsnNode) ins.get(i + 1);
            require(call.getOpcode() == Opcodes.INVOKESTATIC && call.owner.equals(KEY_OWNER)
                && call.name.equals("Ô00000") && call.desc.equals("(L" + f.owner + ";)Ljava/lang/String;"),
                where + ": wrong lookup for " + f.name);
            require(ins.get(i + 2) instanceof VarInsnNode && ins.get(i + 2).getOpcode() == Opcodes.ASTORE,
                where + ": lookup is not stored to a local");
            int local = ((VarInsnNode) ins.get(i + 2)).var;
            require(localFields.putIfAbsent(local, f.name) == null, where + ": local assigned twice: " + local);
        }
        require(localFields.size() == spec.fields().length, where + ": unexpected number of key lookups");
        int i = spec.ldc();
        int slots = spec.fields().length;
        require(ins.get(i) instanceof LdcInsnNode literal && literal.cst instanceof String text
            && text.chars().filter(ch -> ch == '%').count() == slots
            && !text.replace("%s", "").contains("%"), where + ": unexpected template");
        for (int k = 0; k < i; k++) {
            if (ins.get(k) instanceof VarInsnNode v && v.getOpcode() == Opcodes.ASTORE
                    && localFields.containsKey(v.var)) {
                require(k >= 2 && ins.get(k - 2) instanceof FieldInsnNode f
                    && f.getOpcode() == Opcodes.GETSTATIC && localFields.get(v.var).equals(f.name),
                    where + ": binding local overwritten");
            }
        }
        int j = i + 1;
        require(integer(ins.get(j++)) == slots, where + ": wrong array size");
        require(ins.get(j) instanceof TypeInsnNode && ins.get(j).getOpcode() == Opcodes.ANEWARRAY
            && ((TypeInsnNode) ins.get(j)).desc.equals("java/lang/Object"), where + ": expected Object array");
        j++;
        for (int slot = 0; slot < slots; slot++) {
            opcode(ins.get(j++), Opcodes.DUP, where);
            require(integer(ins.get(j++)) == slot, where + ": wrong array index");
            require(ins.get(j) instanceof VarInsnNode && ins.get(j).getOpcode() == Opcodes.ALOAD,
                where + ": argument is not a local load");
            int local = ((VarInsnNode) ins.get(j++)).var;
            require(local == spec.locals()[slot] && spec.fields()[slot].equals(localFields.get(local)),
                where + ": wrong binding or local for slot " + slot);
            opcode(ins.get(j++), Opcodes.AASTORE, where);
        }
        require(ins.get(j) instanceof MethodInsnNode, where + ": missing String.format");
        MethodInsnNode format = (MethodInsnNode) ins.get(j);
        require(format.getOpcode() == Opcodes.INVOKESTATIC && format.owner.equals("java/lang/String")
            && format.name.equals("format") && format.desc.equals("(Ljava/lang/String;[Ljava/lang/Object;)Ljava/lang/String;"),
            where + ": wrong format call");
    }

    private static void checkEnum(JarFile jar) throws Exception {
        String owner = KEY_OWNER + "$oo";
        List<AbstractInsnNode> ins = instructions(method(read(jar, owner), "<clinit>", "()V"));
        Map<String, String> expected = Map.of(MAP, "SHIP_SHOW_WARROOM", PAUSE, "GENERAL_PAUSE", AUTO, "C2_TOGGLE_AUTOPILOT");
        Map<String, Integer> found = new HashMap<>();
        for (int i = 0; i < ins.size(); i++) {
            if (!(ins.get(i) instanceof FieldInsnNode f) || f.getOpcode() != Opcodes.PUTSTATIC
                || !f.owner.equals(owner) || !expected.containsKey(f.name)) continue;
            require(f.desc.equals("L" + owner + ";"), "Wrong enum field descriptor: " + f.name);
            int start = i - 1;
            while (start >= 0 && !(ins.get(start) instanceof TypeInsnNode n
                && n.getOpcode() == Opcodes.NEW && n.desc.equals(owner))) start--;
            require(start >= 0 && start + 2 < i, "Missing enum construction: " + f.name);
            opcode(ins.get(start + 1), Opcodes.DUP, "enum " + f.name);
            require(ins.get(start + 2) instanceof LdcInsnNode n && expected.get(f.name).equals(n.cst),
                "Wrong enum name for " + f.name);
            require(ins.get(i - 1) instanceof MethodInsnNode call && call.getOpcode() == Opcodes.INVOKESPECIAL
                && call.owner.equals(owner) && call.name.equals("<init>"), "Wrong enum constructor: " + f.name);
            found.merge(f.name, 1, Integer::sum);
        }
        for (String field : expected.keySet()) require(found.getOrDefault(field, 0) == 1, "Expected one enum initialization: " + field);
    }

    public static void main(String[] args) throws Exception {
        require(args.length == 1, "Usage: Rc8TutorialBindings <obf-jar>");
        try (JarFile jar = new JarFile(Path.of(args[0]).toFile())) {
            for (Case spec : CASES) checkCase(jar, spec);
            checkEnum(jar);
        }
        System.out.println("PASS RC8 bindings: templates=4 slots=8");
    }
}
