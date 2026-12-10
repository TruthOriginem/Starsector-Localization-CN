package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.requireStockShape;
import static org.objectweb.asm.Opcodes.*;

import java.util.List;
import org.objectweb.asm.Type;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FrameNode;
import org.objectweb.asm.tree.InsnNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LabelNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TypeInsnNode;
import org.objectweb.asm.tree.VarInsnNode;

/** Translate two column titles only after the original numeric formatter has read them. */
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
    private static final String TITLE_TRANSFORM = "(Ljava/lang/String;)Ljava/lang/String;";
    private static final String ARC_HELPER = "cn$shipDetailArcTitle";
    private static final String MANEUVER_HELPER = "cn$shipDetailManeuverTitle";
    private static final String ARC = "Shield arc";
    private static final String MANEUVERABILITY = "Maneuverability";

    private ShipDetailStatDisplayPatch() {}

    static void apply(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        check(OWNER.equals(map.intermediary()) && map.source().equals(stock.name) && stock.name.equals(overlay.name), "owner");
        check(overlay.methods.stream().noneMatch(m -> ARC_HELPER.equals(m.name) || MANEUVER_HELPER.equals(m.name)), "helper collision");
        var panel = resolve(map, stock, overlay, PANEL, "()V", 1780);
        var arcShort = resolve(map, stock, overlay, "formatDetailStat", STAT_SHORT, 11);
        var arcFlags = resolve(map, stock, overlay, "formatDetailStat", STAT_FLAGS, 12);
        var arc = resolve(map, stock, overlay, "formatDetailStat", STAT, 325);
        var maneuver = resolve(map, stock, overlay, "formatDetailManeuverability", MANEUVER, 131);
        String owner = overlay.name;
        var body = ops(panel);
        for (int start : new int[] {446, 1698}) {
            literal(body, start, ARC);
            call(body.get(start + 5), owner, arcShort);
        }
        literal(body, 531, MANEUVERABILITY);
        call(body.get(538), owner, maneuver);
        call(ops(arcShort).get(9), owner, arcFlags);
        call(ops(arcFlags).get(10), owner, arc);

        var arcCode = ops(arc);
        literal(arcCode, 86, ARC);
        literal(arcCode, 110, ARC);
        var maneuverCode = ops(maneuver);
        literal(maneuverCode, 23, "maneuverability");
        // Check all final row calls before inserting anything. The label load remains ALOAD 3.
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
        for (int title : new int[] {208, 229, 238, 260, 296, 320}) {
            translateAfter(arc, arcCode.get(title), owner, ARC_HELPER);
        }
        translateAfter(maneuver, maneuverCode.get(74), owner, MANEUVER_HELPER);
        overlay.methods.add(translator(ARC_HELPER, ARC, "护盾角度"));
        overlay.methods.add(translator(MANEUVER_HELPER, MANEUVERABILITY, "机动性"));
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
        check(n instanceof MethodInsnNode m && m.getOpcode() == INVOKEVIRTUAL && owner.equals(m.owner)
                && target.name.equals(m.name) && target.desc.equals(m.desc), "call to " + target.desc);
    }

    private static void translateAfter(MethodNode method, AbstractInsnNode at, String owner, String helper) {
        method.instructions.insert(at, new MethodInsnNode(INVOKESTATIC, owner, helper, TITLE_TRANSFORM, false));
    }

    static MethodNode translator(String name, String english, String chinese) {
        var method = new MethodNode(ACC_PRIVATE | ACC_STATIC | ACC_SYNTHETIC, name, TITLE_TRANSFORM, null, null);
        var pass = new LabelNode();
        var code = method.instructions;
        code.add(new LdcInsnNode(english));
        code.add(new VarInsnNode(ALOAD, 0));
        code.add(new MethodInsnNode(INVOKEVIRTUAL, STRING, "equals", "(Ljava/lang/Object;)Z", false));
        code.add(new JumpInsnNode(IFEQ, pass));
        code.add(new LdcInsnNode(chinese));
        code.add(new InsnNode(ARETURN));
        code.add(pass);
        code.add(new FrameNode(F_SAME, 0, null, 0, null));
        code.add(new VarInsnNode(ALOAD, 0));
        code.add(new InsnNode(ARETURN));
        method.maxStack = 2;
        method.maxLocals = 1;
        return method;
    }

    private static void check(boolean ok, String why) {
        DisplayShadowMain.require(ok, "ship detail stat display: " + why);
    }
}
