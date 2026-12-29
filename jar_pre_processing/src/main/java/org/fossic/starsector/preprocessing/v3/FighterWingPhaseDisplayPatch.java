package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.require;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.requireStockShape;
import static org.objectweb.asm.Opcodes.*;

import java.util.List;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.IincInsnNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.VarInsnNode;

/** RC10 #002159: use the same localized fallback and name comparison as the ship panel. */
final class FighterWingPhaseDisplayPatch {
    static final String OWNER = "shadow/starfarer_obf/class_000214";
    static final String METHOD = "method_000373";
    static final String DESC = "()V";
    private static final int STOCK_INSTRUCTIONS = 481;
    private static final int FALLBACK = 348;
    private static final int GET_NAME = 356;
    private static final int COMPARISON_NAME = 361;
    private static final int ROW_VALUE = 371;
    private static final String SHIELD = "com/fs/starfarer/api/combat/ShieldAPI$ShieldType";
    private static final String SHIP = "com/fs/starfarer/combat/entities/Ship";
    private static final String SYSTEM = "com/fs/starfarer/combat/systems/F";
    private static final String SPEC = "com/fs/starfarer/loading/specs/oO0O";
    // This wing call site uses the RC10 table directly, not the ship detail panel's row wrapper.
    private static final String TABLE = "com/fs/starfarer/ui/_";
    private static final String ROW = TABLE + "$o";
    private static final String ROW_DESC = "(IILjava/lang/String;Ljava/lang/String;)L" + ROW + ";";
    private static final String STR = "java/lang/String";
    private static final String TEXT = "Ljava/lang/String;";
    private static final String NAME = "()" + TEXT;
    private static final String EQUALS = "(Ljava/lang/Object;)Z";
    private static final String ENGLISH = "Phase Cloak";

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

        ((LdcInsnNode) code.get(FALLBACK)).cst = ShipDetailPhaseDisplayPatch.PHASE_NAME;
        ((LdcInsnNode) code.get(COMPARISON_NAME)).cst = ShipDetailPhaseDisplayPatch.PHASE_NAME;
    }

    private static void requireAvailableMembers(ClassNode owner) {
        check(owner.fields.stream().noneMatch(f -> f.name.startsWith("cn$wingPhase"))
                && owner.methods.stream().noneMatch(m -> m.name.startsWith("cn$wingPhase") || m.name.equals("<clinit>")),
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
