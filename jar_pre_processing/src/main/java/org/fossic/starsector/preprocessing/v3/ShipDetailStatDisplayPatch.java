package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.requireStockShape;
import static org.objectweb.asm.Opcodes.*;

import java.util.List;
import org.objectweb.asm.Type;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TypeInsnNode;
import org.objectweb.asm.tree.VarInsnNode;

/** RC10: keep the titles and the private formatters that compare them in lockstep. */
final class ShipDetailStatDisplayPatch {
    static final String OWNER = "shadow/starfarer_obf/class_000216";
    private static final String PANEL = "method_000377";
    private static final String STAT_PREFIX = "(IILjava/lang/String;Lcom/fs/starfarer/api/combat/StatBonus;";
    private static final String STAT_SHORT = STAT_PREFIX + "F)V";
    private static final String STAT_FLAGS = STAT_PREFIX + "FZZZ)V";
    private static final String STAT = STAT_PREFIX + "FFZZZ)V";
    private static final String MANEUVER = "(IILjava/lang/String;Ljava/lang/String;Lcom/fs/starfarer/api/combat/MutableStat;Z)V";
    private static final String ROW_PREFIX = "(IILjava/lang/String;Ljava/lang/String;";
    private static final String ROW = ")Lshadow/starfarer_obf/shipDetailRow;";
    private static final String COLOR = "Ljava/awt/Color;";
    private static final String STRING = "java/lang/String";
    private static final String ARC = "Shield arc";
    private static final String ARC_ZH = "护盾角度";
    private static final String MANEUVER_ZH = "机动性";

    private ShipDetailStatDisplayPatch() {}

    static void apply(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        check(OWNER.equals(map.intermediary()) && map.source().equals(stock.name) && stock.name.equals(overlay.name), "owner");
        check(overlay.methods.stream().noneMatch(m -> m.name.equals("cn$shipDetailArcTitle")
                || m.name.equals("cn$shipDetailManeuverTitle")), "unexpected title helper");
        var panel = resolve(map, stock, overlay, PANEL, "()V", 1780);
        var arcShort = resolve(map, stock, overlay, "formatDetailStat", STAT_SHORT, 11);
        var arcFlags = resolve(map, stock, overlay, "formatDetailStat", STAT_FLAGS, 12);
        var arc = resolve(map, stock, overlay, "formatDetailStat", STAT, 325);
        var maneuver = resolve(map, stock, overlay, "formatDetailManeuverability", MANEUVER, 131);
        String owner = overlay.name;
        var body = ops(panel);
        var arcCode = ops(arc);
        var maneuverCode = ops(maneuver);
        // requireStockShape permits unrelated ordinary translations, so pin both inputs' control literals.
        for (var node : List.of(stock, overlay)) {
            var panelOps = ops(map.method(node, PANEL, "()V"));
            literal(panelOps, 446, ARC);
            literal(panelOps, 1698, ARC);
            literal(panelOps, 531, "Maneuverability");
            var statOps = ops(map.method(node, "formatDetailStat", STAT));
            literal(statOps, 86, ARC);
            literal(statOps, 110, ARC);
            literal(statOps, 174, "%");
            var maneuverOps = ops(map.method(node, "formatDetailManeuverability", MANEUVER));
            literal(maneuverOps, 8, "travel speed");
            literal(maneuverOps, 23, "maneuverability");
        }
        for (int start : new int[] {446, 1698}) {
            check(local(body.get(start + 1), 5) && local(body.get(start + 3), 12), "arc inputs @" + start);
            virtualCall(body.get(start + 2), "com/fs/starfarer/combat/entities/ship/E", "getShieldArcBonus",
                    "()Lcom/fs/starfarer/api/combat/StatBonus;");
            virtualCall(body.get(start + 4), "com/fs/starfarer/loading/specs/R", "getArc", "()F");
            call(body.get(start + 5), owner, arcShort);
        }
        check(local(body.get(532), 17) && local(body.get(533), 5) && local(body.get(535), 5)
                && body.get(534) instanceof MethodInsnNode display && display.getOpcode() == INVOKEINTERFACE && display.itf
                && display.owner.equals("com/fs/starfarer/api/combat/ShipHullSpecAPI$EngineSpecAPI")
                && display.name.equals("getManeuverabilityDisplayName")
                && display.desc.equals("(Lcom/fs/starfarer/api/combat/MutableShipStatsAPI;)Ljava/lang/String;")
                && body.get(537).getOpcode() == ICONST_0, "maneuverability inputs");
        virtualCall(body.get(536), "com/fs/starfarer/combat/entities/ship/E", "getAcceleration",
                "()Lcom/fs/starfarer/api/combat/MutableStat;");
        call(body.get(538), owner, maneuver);
        check(local(ops(arcShort).get(3), 3) && local(ops(arcFlags).get(3), 3), "arc title forwarding");
        call(ops(arcShort).get(9), owner, arcFlags);
        call(ops(arcFlags).get(10), owner, arc);
        comparison(arcCode, 86, true, 98);
        comparison(arcCode, 110, true, 127);
        comparison(maneuverCode, 23, false, 58);
        for (int cap : new int[] {90, 117}) {
            check(arcCode.get(cap) instanceof LdcInsnNode limit && Float.valueOf(360f).equals(limit.cst)
                    && arcCode.get(cap + 4) instanceof MethodInsnNode min && min.getOpcode() == INVOKESTATIC
                    && min.owner.equals("java/lang/Math") && min.name.equals("min") && min.desc.equals("(FF)F"),
                    "arc limit @" + cap);
        }

        var plain = resolve(map, stock, overlay, "addDetailRow", ROW_PREFIX + ROW, 54);
        var colored = resolve(map, stock, overlay, "addDetailRow", ROW_PREFIX + COLOR + ROW, 12);
        var plainCode = ops(plain);
        String rowOwner = Type.getReturnType(plain.desc).getInternalName();
        check(plainCode.get(0) instanceof TypeInsnNode newRow && newRow.getOpcode() == NEW
                && rowOwner.equals(newRow.desc) && local(plainCode.get(2), 3) && local(plainCode.get(3), 4)
                && plainCode.get(10) instanceof MethodInsnNode constructor && constructor.getOpcode() == INVOKESPECIAL
                && rowOwner.equals(constructor.owner) && "<init>".equals(constructor.name)
                && "(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;FF)V".equals(constructor.desc), "row constructor");
        var coloredCode = ops(colored);
        check(local(coloredCode.get(3), 3) && local(coloredCode.get(4), 4), "colored row forwarding");
        call(coloredCode.get(5), owner, plain);
        assertRows(owner, arcCode, new int[] {208, 229, 238, 260, 296, 320}, 10, plain, colored);
        assertRows(owner, maneuverCode, new int[] {74}, 4, plain, colored);

        // No mutation until every layout, comparison and row sink has passed.
        ((LdcInsnNode) body.get(446)).cst = ARC_ZH;
        ((LdcInsnNode) body.get(1698)).cst = ARC_ZH;
        ((LdcInsnNode) arcCode.get(86)).cst = ARC_ZH;
        ((LdcInsnNode) arcCode.get(110)).cst = ARC_ZH;
        ((LdcInsnNode) body.get(531)).cst = MANEUVER_ZH;
        ((LdcInsnNode) maneuverCode.get(23)).cst = MANEUVER_ZH;
    }

    private static MethodNode resolve(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay,
                                      String name, String desc, int count) {
        var target = map.method(overlay, name, desc);
        requireStockShape(map.method(stock, name, desc), target, count);
        return target;
    }

    private static void assertRows(String owner, List<AbstractInsnNode> code, int[] titles, int valueSlot,
                                   MethodNode plain, MethodNode colored) {
        for (int start : titles) {
            check(local(code.get(start), 3) && local(code.get(start + 1), valueSlot), "row operands @" + start);
            boolean hasColor = code.get(start + 2).getOpcode() == GETSTATIC;
            call(code.get(start + (hasColor ? 3 : 2)), owner, hasColor ? colored : plain);
        }
    }

    private static boolean local(AbstractInsnNode n, int slot) {
        return n instanceof VarInsnNode v && v.getOpcode() == ALOAD && v.var == slot;
    }

    private static void literal(List<AbstractInsnNode> code, int at, String expected) {
        check(code.get(at) instanceof LdcInsnNode ldc && expected.equals(ldc.cst), "literal @" + at + ": " + expected);
    }

    private static void call(AbstractInsnNode n, String owner, MethodNode target) {
        virtualCall(n, owner, target.name, target.desc);
    }

    private static void virtualCall(AbstractInsnNode node, String owner, String name, String desc) {
        check(node instanceof MethodInsnNode m && m.getOpcode() == INVOKEVIRTUAL && !m.itf
                && owner.equals(m.owner) && name.equals(m.name) && desc.equals(m.desc), "call to " + name);
    }

    private static void comparison(List<AbstractInsnNode> code, int at, boolean lowerLiteral, int destination) {
        check(local(code.get(at - 2), 3), "comparison operand @" + at);
        virtualCall(code.get(at - 1), STRING, "toLowerCase", "()Ljava/lang/String;");
        int equals = at + 1;
        if (lowerLiteral) virtualCall(code.get(equals++), STRING, "toLowerCase", "()Ljava/lang/String;");
        virtualCall(code.get(equals), STRING, "equals", "(Ljava/lang/Object;)Z");
        var branch = code.get(equals + 1);
        check(branch instanceof JumpInsnNode && branch.getOpcode() == (lowerLiteral ? IFEQ : IFNE), "branch @" + at);
        AbstractInsnNode target = ((JumpInsnNode) branch).label;
        while (target != null && target.getOpcode() < 0) target = target.getNext();
        check(target == code.get(destination), "branch target @" + at);
    }

    private static void check(boolean ok, String why) {
        DisplayShadowMain.require(ok, "ship detail stat display: " + why);
    }
}
