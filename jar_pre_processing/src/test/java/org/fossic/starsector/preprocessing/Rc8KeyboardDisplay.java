package org.fossic.starsector.preprocessing;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.ConstantDynamic;
import org.objectweb.asm.Handle;
import org.objectweb.asm.Opcodes;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.FrameNode;
import org.objectweb.asm.tree.InsnNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.InvokeDynamicInsnNode;
import org.objectweb.asm.tree.LabelNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TypeInsnNode;
import org.objectweb.asm.tree.VarInsnNode;

/** The four display-only call sites in the RC8 keyboard settings row. */
final class Rc8KeyboardDisplay implements Opcodes {
    private static final String ROOT = "com/fs/starfarer/title/Oo" + "O".repeat(254) + "/";
    static final String OWNER = ROOT + "C";
    private static final String BINDING = ROOT + "Oo" + "O".repeat(254) + "$Oo";
    static final String DESC = "(L" + BINDING + ";)Ljava/lang/String;";
    private static final String RENDERER = "com/fs/graphics/A/oo" + "O".repeat(254);
    private static final String PAIR = "com/fs/util/container/Pair";
    static final String HELPER = "rc8DisplayName";
    private static final String FACTORY_DESC = "(Ljava/lang/String;Ljava/lang/String;"
            + "Lcom/fs/starfarer/api/ui/Alignment;Lcom/fs/starfarer/api/ui/CutStyle;"
            + "Lcom/fs/starfarer/ui/U;)Lcom/fs/starfarer/ui/n;";

    private Rc8KeyboardDisplay() {}

    static void apply(ClassNode node) {
        List<MethodInsnNode> sites = validate(node, false);
        for (MethodInsnNode site : sites) site.name = HELPER;
        node.methods.add(helper());
    }

    static void undo(ClassNode node) {
        List<MethodInsnNode> sites = validate(node, true);
        MethodNode method = node.methods.stream().filter(m -> m.name.equals(HELPER)).findFirst().orElseThrow();
        for (MethodInsnNode site : sites) site.name = "getName";
        node.methods.remove(method);
    }

    private static List<MethodInsnNode> validate(ClassNode node, boolean undo) {
        require(OWNER.equals(node.name), "unexpected class");
        int helpers = 0, getNames = 0, constructors = 0, updates = 0;
        List<MethodInsnNode> sites = new ArrayList<>();
        for (MethodNode method : node.methods) {
            if (method.name.equals(HELPER)) {
                helpers++;
                require(undo && Arrays.equals(encoded(method), encoded(helper())), "modified helper");
                continue;
            }
            if (method.name.equals("getName") && method.desc.equals(DESC)) {
                require((method.access & ACC_STATIC) != 0, "getName is not static");
                getNames++;
            }
            boolean constructor = method.name.equals("<init>");
            boolean update = method.name.equals("updateButtons") && method.desc.equals("()V");
            List<AbstractInsnNode> insns = instructions(method, node.name);
            int found = 0;
            for (int i = 0; i < insns.size(); i++) {
                if (!(insns.get(i) instanceof MethodInsnNode call) || !call.owner.equals(OWNER)) continue;
                if (call.name.equals(HELPER)) require(call.desc.equals(DESC), "unexpected helper descriptor");
                if ((!call.name.equals(HELPER) && !call.name.equals("getName")) || !call.desc.equals(DESC)) continue;
                require(call.name.equals(undo ? HELPER : "getName") && (constructor || update), "extra or unexpected call");
                require(call.getOpcode() == INVOKESTATIC && !call.itf, "unexpected invocation");
                require(found < 2 && i >= 3, "unexpected call count");
                String pairField = found == 0 ? "one" : "two";
                String button = found == 0 ? "do.while$public" : "if.while$public";
                require(constructor ? var(insns.get(i - 3), ALOAD, 2)
                        : field(insns.get(i - 3), GETFIELD, OWNER, "OöÕo00", "L" + PAIR + ";"), "pair source");
                require(field(insns.get(i - 2), GETFIELD, PAIR, pairField, "Ljava/lang/Object;")
                        && type(insns.get(i - 1), CHECKCAST, BINDING), "pair binding");
                if (constructor) {
                    require(i + 7 < insns.size()
                            && var(insns.get(i + 1), ALOAD, 0)
                            && field(insns.get(i + 2), GETFIELD, OWNER, "ôõÕo00", "Ljava/lang/String;")
                            && field(insns.get(i + 3), GETSTATIC, "com/fs/starfarer/api/ui/Alignment", "MID", "Lcom/fs/starfarer/api/ui/Alignment;")
                            && field(insns.get(i + 4), GETSTATIC, "com/fs/starfarer/api/ui/CutStyle", "ALL", "Lcom/fs/starfarer/api/ui/CutStyle;")
                            && var(insns.get(i + 5), ALOAD, 0)
                            && invocation(insns.get(i + 6), INVOKESTATIC, "com/fs/starfarer/ui/Q", "o00000", FACTORY_DESC)
                            && field(insns.get(i + 7), PUTFIELD, OWNER, button, "Lcom/fs/starfarer/ui/n;"), "button factory");
                } else {
                    require(i >= 9 && i + 1 < insns.size()
                            && var(insns.get(i - 9), ALOAD, 0)
                            && field(insns.get(i - 8), GETFIELD, OWNER, button, "Lcom/fs/starfarer/ui/n;")
                            && invocation(insns.get(i - 7), INVOKEVIRTUAL, "com/fs/starfarer/ui/n", "getRenderer", "()Lcom/fs/starfarer/ui/n$Oo;")
                            && type(insns.get(i - 6), CHECKCAST, "com/fs/starfarer/ui/u")
                            && invocation(insns.get(i - 5), INVOKEVIRTUAL, "com/fs/starfarer/ui/u", "OÒ0000", "()L" + RENDERER + ";")
                            && var(insns.get(i - 4), ALOAD, 0)
                            && invocation(insns.get(i + 1), INVOKEVIRTUAL, RENDERER, "Object", "(Ljava/lang/String;)V"), "button renderer");
                }
                sites.add(call);
                found++;
            }
            if (constructor && found > 0) { require(found == 2, "constructor sites"); constructors++; }
            if (update) { require(found == 2, "update sites"); updates++; }
        }
        require(helpers == (undo ? 1 : 0) && getNames == 1 && constructors == 1
                && updates == 1 && sites.size() == 4, "unexpected class shape");
        return sites;
    }

    static MethodNode helper() {
        MethodNode m = new MethodNode(ACC_PRIVATE | ACC_STATIC | ACC_SYNTHETIC, HELPER, DESC, null, null);
        LabelNode unchanged = new LabelNode();
        m.instructions.add(new VarInsnNode(ALOAD, 0));
        m.instructions.add(new MethodInsnNode(INVOKESTATIC, OWNER, "getName", DESC, false));
        m.instructions.add(new VarInsnNode(ASTORE, 1));
        m.instructions.add(new LdcInsnNode("<none>"));
        m.instructions.add(new VarInsnNode(ALOAD, 1));
        m.instructions.add(new MethodInsnNode(INVOKEVIRTUAL, "java/lang/String", "equals", "(Ljava/lang/Object;)Z", false));
        m.instructions.add(new JumpInsnNode(IFEQ, unchanged));
        m.instructions.add(new InsnNode(ACONST_NULL));
        m.instructions.add(new MethodInsnNode(INVOKESTATIC, OWNER, "getName", DESC, false));
        m.instructions.add(new InsnNode(ARETURN));
        m.instructions.add(unchanged);
        m.instructions.add(new FrameNode(F_APPEND, 1, new Object[] {"java/lang/String"}, 0, null));
        m.instructions.add(new VarInsnNode(ALOAD, 1));
        m.instructions.add(new InsnNode(ARETURN));
        m.maxStack = 2;
        m.maxLocals = 2;
        return m;
    }

    static byte[] encoded(MethodNode method) {
        ClassWriter writer = new ClassWriter(0);
        writer.visit(V17, ACC_PUBLIC, "Check", null, "java/lang/Object", null);
        method.accept(writer);
        writer.visitEnd();
        return writer.toByteArray();
    }

    static List<AbstractInsnNode> instructions(MethodNode method, String owner) {
        List<AbstractInsnNode> insns = new ArrayList<>();
        for (AbstractInsnNode insn : method.instructions) {
            if (insn instanceof LdcInsnNode ldc) checkConstant(ldc.cst, owner);
            if (insn instanceof InvokeDynamicInsnNode dynamic) {
                checkConstant(dynamic.bsm, owner);
                for (Object argument : dynamic.bsmArgs) checkConstant(argument, owner);
            }
            if (insn.getOpcode() >= 0) insns.add(insn);
        }
        return insns;
    }

    private static void checkConstant(Object value, String owner) {
        if (value instanceof Handle handle) {
            require(!(handle.getOwner().equals(owner) && handle.getName().equals(HELPER))
                    && !(handle.getOwner().equals(OWNER) && handle.getName().equals("getName")
                    && handle.getDesc().equals(DESC)), "unexpected method handle");
        } else if (value instanceof ConstantDynamic dynamic) {
            checkConstant(dynamic.getBootstrapMethod(), owner);
            for (int i = 0; i < dynamic.getBootstrapMethodArgumentCount(); i++) {
                checkConstant(dynamic.getBootstrapMethodArgument(i), owner);
            }
        }
    }

    private static boolean var(AbstractInsnNode n, int op, int index) {
        return n instanceof VarInsnNode v && v.getOpcode() == op && v.var == index;
    }
    private static boolean field(AbstractInsnNode n, int op, String owner, String name, String desc) {
        return n instanceof FieldInsnNode f && f.getOpcode() == op && f.owner.equals(owner) && f.name.equals(name) && f.desc.equals(desc);
    }
    private static boolean type(AbstractInsnNode n, int op, String desc) {
        return n instanceof TypeInsnNode t && t.getOpcode() == op && t.desc.equals(desc);
    }
    private static boolean invocation(AbstractInsnNode n, int op, String owner, String name, String desc) {
        return n instanceof MethodInsnNode m && m.getOpcode() == op && !m.itf && m.owner.equals(owner) && m.name.equals(name) && m.desc.equals(desc);
    }
    private static void require(boolean condition, String message) {
        if (!condition) throw new IllegalStateException("RC8 keyboard display: " + message);
    }
}
