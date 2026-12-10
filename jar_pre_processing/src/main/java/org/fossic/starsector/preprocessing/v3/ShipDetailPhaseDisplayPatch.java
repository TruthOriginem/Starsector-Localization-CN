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
import org.objectweb.asm.tree.InsnList;
import org.objectweb.asm.tree.InsnNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TypeInsnNode;
import org.objectweb.asm.tree.VarInsnNode;

/** Ship detail #002182 and #002246: leave classification in English, localize only the default row value. */
final class ShipDetailPhaseDisplayPatch {
    static final String OWNER = "shadow/starfarer_obf/class_000216";
    static final String METHOD = "method_000377";
    static final String DESC = "()V";
    static final String ROW_METHOD = "addDetailRow";
    static final String ROW_DESC = "(IILjava/lang/String;Ljava/lang/String;)Lshadow/starfarer_obf/shipDetailRow;";
    private static final String MARKER = "cn$shipDetailPhaseDefault";
    private static final String CLASSIFY = "cn$shipDetailPhaseClassify";
    private static final String DISPLAY = "cn$shipDetailPhaseDisplay";
    private static final String SHIELD = "com/fs/starfarer/api/combat/ShieldAPI$ShieldType";
    private static final String SHIP = "com/fs/starfarer/combat/entities/Ship";
    private static final String SYSTEM = "com/fs/starfarer/combat/systems/F";
    private static final String SPEC = "com/fs/starfarer/loading/specs/do";
    private static final String STR = "java/lang/String";
    private static final String TEXT = "Ljava/lang/String;";
    private static final String NAME = "()" + TEXT;
    private static final String EQUALS = "(Ljava/lang/Object;)Z";
    private static final String CLASSIFY_DESC = "(L" + SPEC + ";" + TEXT + ")" + TEXT;
    private static final String DISPLAY_DESC = "(" + TEXT + ")" + TEXT;
    private static final String ENGLISH = "Phase Cloak";
    private static final String CHINESE = "相位线圈";
    private static final List<String> INJECTED = List.of(MARKER, CLASSIFY, DISPLAY);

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
            target.instructions.set(code.get(i), new FieldInsnNode(GETSTATIC, overlay.name, MARKER, TEXT));
            // Retain the exact spec returned by the existing getSpec(), and the exact existing getName() call.
            target.instructions.insertBefore(code.get(i + 8), new InsnNode(DUP));
            target.instructions.insert(code.get(i + 8), new MethodInsnNode(INVOKESTATIC, overlay.name, CLASSIFY, CLASSIFY_DESC, false));
            target.instructions.insert(code.get(i + 22), new MethodInsnNode(INVOKESTATIC, overlay.name, DISPLAY, DISPLAY_DESC, false));
        }
        target.maxStack++;
        // A non-interned String is equal to the stock operand without sharing identity with any mod name.
        init.instructions.insertBefore(initCode.get(2), markerInitializer(overlay.name));
        init.maxStack = Math.max(init.maxStack, 3);
        overlay.fields.add(new FieldNode(ACC_PRIVATE | ACC_STATIC | ACC_FINAL | ACC_SYNTHETIC, MARKER, TEXT, null, null));
        overlay.methods.add(classifier(overlay.name));
        overlay.methods.add(display(overlay.name));
    }

    private static MethodNode initializer(ClassNode owner) {
        check(owner.fields.stream().noneMatch(f -> INJECTED.contains(f.name))
                && owner.methods.stream().noneMatch(m -> INJECTED.contains(m.name)), "injected member collision");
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
        require(ok, "ship detail phase: " + message);
    }
}
