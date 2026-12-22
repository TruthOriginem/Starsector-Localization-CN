package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.require;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.requireStockShape;
import static org.objectweb.asm.Opcodes.*;

import java.util.List;
import org.objectweb.asm.Label;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.FieldNode;
import org.objectweb.asm.tree.IincInsnNode;
import org.objectweb.asm.tree.InsnList;
import org.objectweb.asm.tree.InsnNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TypeInsnNode;
import org.objectweb.asm.tree.VarInsnNode;

/** RC9 fighter wing #002159: localize the phase row value while preserving the stock name predicate. */
final class FighterWingPhaseDisplayPatch {
    static final String OWNER = "shadow/starfarer_obf/class_000214";
    static final String METHOD = "method_000373";
    static final String DESC = "()V";
    private static final int STOCK_INSTRUCTIONS = 481;
    private static final int FALLBACK = 348;
    private static final int GET_NAME = 356;
    private static final int COMPARISON_NAME = 361;
    private static final int ROW_VALUE = 371;
    private static final String MARKER = "cn$wingPhaseDefault";
    private static final String CLASSIFY = "cn$wingPhaseClassify";
    private static final String DISPLAY = "cn$wingPhaseDisplay";
    private static final List<String> INJECTED = List.of(MARKER, CLASSIFY, DISPLAY);
    private static final String SHIELD = "com/fs/starfarer/api/combat/ShieldAPI$ShieldType";
    private static final String SHIP = "com/fs/starfarer/combat/entities/Ship";
    private static final String SYSTEM = "com/fs/starfarer/combat/systems/F";
    private static final String SPEC = "com/fs/starfarer/loading/specs/do";
    // This wing call site uses the RC9 table directly, not the ship detail panel's row wrapper.
    private static final String TABLE = "com/fs/starfarer/ui/Z";
    private static final String ROW = TABLE + "$o";
    private static final String ROW_DESC = "(IILjava/lang/String;Ljava/lang/String;)L" + ROW + ";";
    private static final String STR = "java/lang/String";
    private static final String TEXT = "Ljava/lang/String;";
    private static final String NAME = "()" + TEXT;
    private static final String EQUALS = "(Ljava/lang/Object;)Z";
    private static final String CLASSIFY_DESC = "(L" + SPEC + ";" + TEXT + ")" + TEXT;
    private static final String DISPLAY_DESC = "(" + TEXT + ")" + TEXT;
    private static final String ENGLISH = "Phase Cloak";
    private static final String CHINESE = "相位线圈";

    private FighterWingPhaseDisplayPatch() {}

    static void apply(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        check(OWNER.equals(map.intermediary()) && map.source().equals(stock.name) && stock.name.equals(overlay.name), "owner");
        requireAvailableMembers(stock);
        requireAvailableMembers(overlay);
        var base = map.method(stock, METHOD, DESC);
        var target = map.method(overlay, METHOD, DESC);
        requireStockShape(base, target, STOCK_INSTRUCTIONS);
        guard(ops(base));
        var code = ops(target);
        check(text(code.get(FALLBACK), ENGLISH) && text(code.get(COMPARISON_NAME), ENGLISH), "guarded English literals");

        // All guards above must pass before mutating the overlay.
        target.instructions.set(code.get(FALLBACK), new FieldInsnNode(GETSTATIC, overlay.name, MARKER, TEXT));
        // Use the exact already-captured spec and getName result, with no repeated original getter.
        target.instructions.insertBefore(code.get(GET_NAME), new InsnNode(DUP));
        target.instructions.insert(code.get(GET_NAME),
                new MethodInsnNode(INVOKESTATIC, overlay.name, CLASSIFY, CLASSIFY_DESC, false));
        target.instructions.insert(code.get(ROW_VALUE),
                new MethodInsnNode(INVOKESTATIC, overlay.name, DISPLAY, DISPLAY_DESC, false));
        target.maxStack++;
        overlay.fields.add(new FieldNode(ACC_PRIVATE | ACC_STATIC | ACC_FINAL | ACC_SYNTHETIC, MARKER, TEXT, null, null));
        // The wing owner has no <clinit>. Use a non-interned value: equal to the predicate, never a mod name by identity.
        var init = new MethodNode(ACC_STATIC, "<clinit>", "()V", null, null);
        init.instructions.add(markerInitializer(overlay.name));
        init.instructions.add(new InsnNode(RETURN));
        init.visitMaxs(3, 0);
        overlay.methods.add(init);
        overlay.methods.add(classifier(overlay.name));
        overlay.methods.add(display(overlay.name));
    }

    private static void requireAvailableMembers(ClassNode owner) {
        check(owner.fields.stream().noneMatch(f -> INJECTED.contains(f.name))
                && owner.methods.stream().noneMatch(m -> INJECTED.contains(m.name) || m.name.equals("<clinit>")),
                "member collision or unexpected initializer");
    }

    private static void guard(List<AbstractInsnNode> n) {
        check(local(n.get(340), ALOAD, 8) && jumps(n, 341, IFNULL, 414)
                && local(n.get(342), ALOAD, 9) && shield(n.get(343), "NONE") && jumps(n, 344, IF_ACMPEQ, 414)
                && local(n.get(345), ALOAD, 9) && shield(n.get(346), "PHASE") && jumps(n, 347, IF_ACMPNE, 375)
                && text(n.get(FALLBACK), ENGLISH) && local(n.get(349), ASTORE, 15)
                && local(n.get(350), ALOAD, 7) && call(n.get(351), SHIP, "getPhaseCloak", "()L" + SYSTEM + ";")
                && jumps(n, 352, IFNULL, 358)
                && local(n.get(353), ALOAD, 7) && call(n.get(354), SHIP, "getPhaseCloak", "()L" + SYSTEM + ";")
                && call(n.get(355), SYSTEM, "getSpec", "()L" + SPEC + ";") && call(n.get(GET_NAME), SPEC, "getName", NAME)
                && local(n.get(357), ASTORE, 15), "phase guard and getter window");
        check(text(n.get(358), "Defense") && local(n.get(359), ASTORE, 16) && local(n.get(360), ALOAD, 15)
                && text(n.get(COMPARISON_NAME), ENGLISH) && call(n.get(362), STR, "equals", EQUALS) && jumps(n, 363, IFNE, 366)
                && text(n.get(364), "Special") && local(n.get(365), ASTORE, 16) && local(n.get(366), ALOAD, 11)
                && local(n.get(367), ILOAD, 12) && local(n.get(368), ILOAD, 13)
                && n.get(369) instanceof IincInsnNode inc && inc.var == 13 && inc.incr == 1
                && local(n.get(370), ALOAD, 16) && local(n.get(ROW_VALUE), ALOAD, 15)
                && call(n.get(372), TABLE, "add", ROW_DESC) && n.get(373).getOpcode() == POP && jumps(n, 374, GOTO, 414),
                "phase predicate and table sink window");
    }

    private static boolean shield(AbstractInsnNode node, String constant) {
        return node instanceof FieldInsnNode field && field.getOpcode() == GETSTATIC
                && field.owner.equals(SHIELD) && field.name.equals(constant) && field.desc.equals("L" + SHIELD + ";");
    }

    private static InsnList markerInitializer(String owner) {
        var code = new InsnList();
        code.add(new TypeInsnNode(NEW, STR));
        code.add(new InsnNode(DUP));
        code.add(new LdcInsnNode(ENGLISH));
        code.add(new MethodInsnNode(INVOKESPECIAL, STR, "<init>", "(" + TEXT + ")V", false));
        code.add(new FieldInsnNode(PUTSTATIC, owner, MARKER, TEXT));
        return code;
    }

    private static MethodNode classifier(String owner) {
        var method = helper(CLASSIFY, CLASSIFY_DESC);
        var checkId = new Label();
        var unchanged = new Label();
        method.visitLdcInsn(ENGLISH);
        method.visitVarInsn(ALOAD, 1);
        method.visitMethodInsn(INVOKEVIRTUAL, STR, "equals", EQUALS, false);
        method.visitJumpInsn(IFNE, checkId);
        method.visitLdcInsn(CHINESE);
        method.visitVarInsn(ALOAD, 1);
        method.visitMethodInsn(INVOKEVIRTUAL, STR, "equals", EQUALS, false);
        method.visitJumpInsn(IFEQ, unchanged);
        method.visitLabel(checkId);
        method.visitFrame(F_SAME, 0, null, 0, null);
        method.visitLdcInsn("phasecloak");
        method.visitVarInsn(ALOAD, 0);
        method.visitMethodInsn(INVOKEVIRTUAL, SPEC, "getId", NAME, false);
        method.visitMethodInsn(INVOKEVIRTUAL, STR, "equals", EQUALS, false);
        method.visitJumpInsn(IFEQ, unchanged);
        method.visitFieldInsn(GETSTATIC, owner, MARKER, TEXT);
        method.visitInsn(ARETURN);
        method.visitLabel(unchanged);
        method.visitFrame(F_SAME, 0, null, 0, null);
        method.visitVarInsn(ALOAD, 1);
        method.visitInsn(ARETURN);
        method.visitMaxs(2, 2);
        return method;
    }

    private static MethodNode display(String owner) {
        var method = helper(DISPLAY, DISPLAY_DESC);
        var unchanged = new Label();
        method.visitVarInsn(ALOAD, 0);
        method.visitFieldInsn(GETSTATIC, owner, MARKER, TEXT);
        method.visitJumpInsn(IF_ACMPNE, unchanged);
        method.visitLdcInsn(CHINESE);
        method.visitInsn(ARETURN);
        method.visitLabel(unchanged);
        method.visitFrame(F_SAME, 0, null, 0, null);
        method.visitVarInsn(ALOAD, 0);
        method.visitInsn(ARETURN);
        method.visitMaxs(2, 1);
        return method;
    }

    private static MethodNode helper(String name, String desc) {
        return new MethodNode(ACC_PRIVATE | ACC_STATIC | ACC_SYNTHETIC, name, desc, null, null);
    }

    private static boolean jumps(List<AbstractInsnNode> code, int from, int opcode, int to) {
        if (!(code.get(from) instanceof JumpInsnNode jump) || jump.getOpcode() != opcode) return false;
        AbstractInsnNode node = jump.label;
        while (node != null && node.getOpcode() < 0) node = node.getNext();
        return node == code.get(to);
    }

    private static boolean local(AbstractInsnNode node, int opcode, int slot) {
        return node instanceof VarInsnNode variable && variable.getOpcode() == opcode && variable.var == slot;
    }

    private static boolean call(AbstractInsnNode node, String owner, String name, String desc) {
        return node instanceof MethodInsnNode call && call.getOpcode() == INVOKEVIRTUAL && !call.itf
                && call.owner.equals(owner) && call.name.equals(name) && call.desc.equals(desc);
    }

    private static boolean text(AbstractInsnNode node, String value) {
        return node instanceof LdcInsnNode ldc && value.equals(ldc.cst);
    }

    private static void check(boolean ok, String message) {
        require(ok, "wing phase: " + message);
    }
}
