package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.require;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.requireStockShape;
import static org.objectweb.asm.Opcodes.*;

import java.util.List;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.VarInsnNode;

/** RC10 #002182 and #002246: match the localized phasecloak name in both layouts. */
final class ShipDetailPhaseDisplayPatch {
    static final String OWNER = "shadow/starfarer_obf/class_000216";
    static final String METHOD = "method_000377";
    static final String DESC = "()V";
    static final String ROW_METHOD = "addDetailRow";
    static final String ROW_DESC = "(IILjava/lang/String;Ljava/lang/String;)Lshadow/starfarer_obf/shipDetailRow;";
    private static final String SHIELD = "com/fs/starfarer/api/combat/ShieldAPI$ShieldType";
    private static final String SHIP = "com/fs/starfarer/combat/entities/Ship";
    private static final String SYSTEM = "com/fs/starfarer/combat/systems/F";
    private static final String SPEC = "com/fs/starfarer/loading/specs/oO0O";
    private static final String STR = "java/lang/String";
    private static final String TEXT = "Ljava/lang/String;";
    private static final String NAME = "()" + TEXT;
    private static final String EQUALS = "(Ljava/lang/Object;)Z";
    private static final String ENGLISH = "Phase Cloak";
    static final String PHASE_NAME = "相位线圈";

    private record Site(int fallback, int value, int title, boolean compact) {}
    private static final List<Site> SITES = List.of(new Site(365, 17, 18, true), new Site(1617, 20, 21, false));

    private ShipDetailPhaseDisplayPatch() {}

    static void apply(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        check(OWNER.equals(map.intermediary()) && map.source().equals(stock.name) && stock.name.equals(overlay.name), "owner");
        var source = map.method(stock, METHOD, DESC);
        var target = map.method(overlay, METHOD, DESC);
        requireStockShape(source, target, 1780);
        var stockInit = initializer(stock);
        var init = initializer(overlay);
        requireStockShape(stockInit, init, 3);
        var initCode = ops(init);
        check(initCode.get(0).getOpcode() == ICONST_0
                && initCode.get(1) instanceof FieldInsnNode field && field.getOpcode() == PUTSTATIC
                && field.owner.equals(overlay.name) && field.desc.equals("Z")
                && initCode.get(2).getOpcode() == RETURN && init.tryCatchBlocks.isEmpty(), "initializer");

        var stockRow = map.method(stock, ROW_METHOD, ROW_DESC);
        map.method(overlay, ROW_METHOD, ROW_DESC);
        var before = ops(source);
        var code = ops(target);
        for (var site : SITES) {
            guard(before, site, stock.name, stockRow);
            int i = site.fallback();
            // The class shape check permits ordinary string translations, but never these shared name literals.
            check(text(code.get(i), ENGLISH) && text(code.get(i + 13), ENGLISH), "guarded literals @" + i);
        }

        for (var site : SITES) {
            int i = site.fallback();
            ((LdcInsnNode) code.get(i)).cst = PHASE_NAME;
            ((LdcInsnNode) code.get(i + 13)).cst = PHASE_NAME;
        }
    }

    private static MethodNode initializer(ClassNode owner) {
        check(owner.fields.stream().noneMatch(f -> f.name.startsWith("cn$shipDetailPhase"))
                && owner.methods.stream().noneMatch(m -> m.name.startsWith("cn$shipDetailPhase")), "injected member collision");
        var methods = owner.methods.stream().filter(m -> m.name.equals("<clinit>")).toList();
        check(methods.size() == 1 && methods.get(0).desc.equals(DESC) && (methods.get(0).access & ACC_STATIC) != 0,
                "missing or ambiguous initializer");
        return methods.get(0);
    }

    private static void guard(List<AbstractInsnNode> code, Site site, String owner, MethodNode row) {
        int i = site.fallback();
        check(local(code.get(i - 3), ALOAD, 13)
                && code.get(i - 2) instanceof FieldInsnNode phase && phase.getOpcode() == GETSTATIC
                && phase.owner.equals(SHIELD) && phase.name.equals("PHASE") && phase.desc.equals("L" + SHIELD + ";")
                && jumps(code, i - 1, IF_ACMPNE, i + 53)
                && text(code.get(i), ENGLISH) && local(code.get(i + 1), ASTORE, site.value())
                && local(code.get(i + 2), ALOAD, 11) && call(code.get(i + 3), SHIP, "getPhaseCloak", "()L" + SYSTEM + ";")
                && jumps(code, i + 4, IFNULL, i + 10)
                && local(code.get(i + 5), ALOAD, 11) && call(code.get(i + 6), SHIP, "getPhaseCloak", "()L" + SYSTEM + ";")
                && call(code.get(i + 7), SYSTEM, "getSpec", "()L" + SPEC + ";") && call(code.get(i + 8), SPEC, "getName", NAME)
                && local(code.get(i + 9), ASTORE, site.value()), "phase getter/default @" + i);
        check(text(code.get(i + 10), "Defense") && local(code.get(i + 11), ASTORE, site.title())
                && local(code.get(i + 12), ALOAD, site.value()) && text(code.get(i + 13), ENGLISH)
                && call(code.get(i + 14), STR, "equals", EQUALS) && jumps(code, i + 15, IFNE, i + 18)
                && text(code.get(i + 16), "Special") && local(code.get(i + 17), ASTORE, site.title())
                && local(code.get(i + 18), ALOAD, 0)
                && (site.compact() ? code.get(i + 19).getOpcode() == ICONST_1 : local(code.get(i + 19), ILOAD, 17))
                && code.get(i + 20).getOpcode() == (site.compact() ? ICONST_0 : ICONST_2)
                && local(code.get(i + 21), ALOAD, site.title()) && local(code.get(i + 22), ALOAD, site.value())
                && call(code.get(i + 23), owner, row.name, row.desc)
                && code.get(i + 24).getOpcode() == POP, "phase classification/display @" + i);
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
        require(ok, "ship detail phase: " + message);
    }
}
