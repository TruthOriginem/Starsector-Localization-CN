package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.require;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.requireStockShape;
import static org.objectweb.asm.Opcodes.*;

import java.util.List;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.FrameNode;
import org.objectweb.asm.tree.IincInsnNode;
import org.objectweb.asm.tree.InsnList;
import org.objectweb.asm.tree.InsnNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LabelNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TypeInsnNode;
import org.objectweb.asm.tree.VarInsnNode;

/** Translate only the two absent-person-field labels. The comparison still sees the original English fallback. */
final class PersonNoneDisplayPatch {
    static final String OWNER = "shadow/starfarer_obf/class_000572";
    static final String METHOD = "method_000942";
    static final String DESCRIPTOR = "(FF)V";
    static final String HELPER = "cn$personFieldOrDefault";
    static final String HELPER_DESC = "(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;";
    private static final String PERSON = "shadow/starfarer_obf/class_000435";
    private static final String LABEL = "shadow/starfarer_obf/class_000481";
    private static final String GETTER = "()Ljava/lang/String;";
    private static final String LABEL_CTOR = "(Ljava/lang/String;Ljava/lang/String;Ljava/awt/Color;ZLcom/fs/starfarer/api/ui/Alignment;)V";
    private static final String STR = "java/lang/String";
    private static final String ENGLISH = "None";
    private static final String CHINESE = "无";

    private PersonNoneDisplayPatch() {}

    static void apply(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        check(OWNER.equals(map.intermediary()) && map.source().equals(stock.name) && stock.name.equals(overlay.name), "owner");
        var original = map.method(stock, METHOD, DESCRIPTOR);
        var target = map.method(overlay, METHOD, DESCRIPTOR);
        requireStockShape(original, target, 515);
        check(target.tryCatchBlocks.isEmpty() && target.maxStack >= 8, "method limits");
        check(overlay.methods.stream().noneMatch(m -> m.name.equals(HELPER)), "helper already present");
        var person = related(map, PERSON);
        var label = related(map, LABEL);
        var rank = call(person, "patch_personRank", GETTER, INVOKEVIRTUAL);
        var post = call(person, "patch_personPost", GETTER, INVOKEVIRTUAL);
        var construct = call(label, "<init>", LABEL_CTOR, INVOKESPECIAL);
        var opacity = call(label, "patch_personLabelOpacity", "(F)V", INVOKEVIRTUAL);
        var code = ops(target);
        fallback(code, 64, rank, 14, 15);
        fallback(code, 79, post, 16, 17);
        check(sameField(code.get(65), code.get(80), overlay.name, "L" + person.source() + ";"), "same Person field");
        check(english(ops(original).get(75)) && english(ops(original).get(90)), "stock English anchors");

        label(code, 94, 14, construct);
        check(local(code.get(98), ALOAD, 13) && local(code.get(99), ALOAD, 15), "rank font/color");
        label(code, 217, 16, construct);
        check(code.get(221) instanceof FieldInsnNode font && font.getOpcode() == GETSTATIC
                && font.desc.equals("Ljava/lang/String;") && gray(code.get(222)), "post font/color");
        check(local(code.get(236), ALOAD, 16) && local(code.get(237), ALOAD, 14)
                && new Call(INVOKEVIRTUAL, STR, "equals", "(Ljava/lang/Object;)Z").at(code.get(238))
                && jumps(code, 239, IFEQ, 244) && local(code.get(240), ALOAD, 0)
                && code.get(226).getOpcode() == PUTFIELD && code.get(241).getOpcode() == GETFIELD
                && sameField(code.get(226), code.get(241), overlay.name, "L" + label.source() + ";")
                && code.get(242).getOpcode() == FCONST_0 && opacity.at(code.get(243)), "post label equality/opacity");

        // Prove these locals have no other consumers before letting them carry the raw getter value.
        localUses(code, 14, List.of(67, 70, 72, 76, 97, 237));
        localUses(code, 16, List.of(82, 85, 87, 91, 220, 236));
        for (int i : new int[]{75, 76, 90, 91}) target.instructions.remove(code.get(i));
        for (int i : new int[]{97, 220, 236, 237}) {
            var adapt = new InsnList();
            adapt.add(new LdcInsnNode(i < 236 ? CHINESE : ENGLISH));
            adapt.add(new MethodInsnNode(INVOKESTATIC, overlay.name, HELPER, HELPER_DESC, false));
            target.instructions.insert(code.get(i), adapt);
        }
        // Each new load peaks below the original label constructor's eight stack slots.
        overlay.methods.add(normalizer());
    }

    static MethodNode normalizer() {
        var method = new MethodNode(ACC_PRIVATE | ACC_STATIC | ACC_SYNTHETIC, HELPER, HELPER_DESC, null, null);
        var useFallback = new LabelNode();
        var code = method.instructions;
        code.add(new VarInsnNode(ALOAD, 0));
        code.add(new JumpInsnNode(IFNULL, useFallback));
        code.add(new VarInsnNode(ALOAD, 0));
        code.add(new MethodInsnNode(INVOKEVIRTUAL, STR, "isEmpty", "()Z", false));
        code.add(new JumpInsnNode(IFNE, useFallback));
        code.add(new VarInsnNode(ALOAD, 0));
        code.add(new InsnNode(ARETURN));
        code.add(useFallback);
        code.add(new FrameNode(F_SAME, 0, null, 0, null));
        code.add(new VarInsnNode(ALOAD, 1));
        code.add(new InsnNode(ARETURN));
        method.maxStack = 1;
        method.maxLocals = 2;
        return method;
    }

    private static void fallback(List<AbstractInsnNode> code, int start, Call getter, int slot, int color) {
        check(local(code.get(start), ALOAD, 0) && code.get(start + 1).getOpcode() == GETFIELD
                && getter.at(code.get(start + 2)) && local(code.get(start + 3), ASTORE, slot)
                && local(code.get(start + 6), ALOAD, slot) && jumps(code, start + 7, IFNULL, start + 11)
                && local(code.get(start + 8), ALOAD, slot)
                && new Call(INVOKEVIRTUAL, STR, "isEmpty", "()Z").at(code.get(start + 9))
                && jumps(code, start + 10, IFEQ, start + 15) && english(code.get(start + 11))
                && local(code.get(start + 12), ASTORE, slot) && gray(code.get(start + 13))
                && local(code.get(start + 14), ASTORE, color), "getter/fallback for local " + slot);
        // On the missing-field path the removed store must only be reached via its immediately preceding LDC.
        for (var n = code.get(start + 11).getNext(); n != code.get(start + 12); n = n.getNext()) {
            check(!(n instanceof LabelNode), "entry into fallback store for local " + slot);
        }
    }

    private static void label(List<AbstractInsnNode> code, int start, int slot, Call ctor) {
        check(local(code.get(start), ALOAD, 0) && code.get(start + 1) instanceof TypeInsnNode alloc
                && alloc.getOpcode() == NEW && alloc.desc.equals(ctor.owner()) && code.get(start + 2).getOpcode() == DUP
                && local(code.get(start + 3), ALOAD, slot) && code.get(start + 6).getOpcode() == ICONST_1
                && code.get(start + 7) instanceof FieldInsnNode alignment && alignment.getOpcode() == GETSTATIC
                && alignment.owner.equals("com/fs/starfarer/api/ui/Alignment") && alignment.name.equals("LMID")
                && alignment.desc.equals("Lcom/fs/starfarer/api/ui/Alignment;") && ctor.at(code.get(start + 8)),
                "label constructor for local " + slot);
    }

    private static DisplayShadowMain.ResolvedClass related(DisplayShadowMain.ResolvedClass map, String owner) {
        return new DisplayShadowMain.Symbols(map.tree(), map.mid()).owner(owner);
    }

    private static Call call(DisplayShadowMain.ResolvedClass map, String name, String descriptor, int opcode) {
        var entry = map.tree().getClass(map.intermediary(), map.mid()).getMethod(name, descriptor, map.mid());
        check(entry != null && entry.getSrcDesc() != null, "Tiny method " + name + descriptor);
        return new Call(opcode, map.source(), entry.getSrcName(), entry.getSrcDesc());
    }

    private record Call(int opcode, String owner, String name, String desc) {
        boolean at(AbstractInsnNode n) {
            return n instanceof MethodInsnNode m && m.getOpcode() == opcode && !m.itf
                    && m.owner.equals(owner) && m.name.equals(name) && m.desc.equals(desc);
        }
    }

    private static void localUses(List<AbstractInsnNode> code, int slot, List<Integer> expected) {
        var found = new java.util.ArrayList<Integer>();
        for (int i = 0; i < code.size(); i++) {
            var n = code.get(i);
            if ((n instanceof VarInsnNode v && (v.var == slot || (wide(v) && v.var + 1 == slot)))
                    || (n instanceof IincInsnNode incr && incr.var == slot)) found.add(i);
        }
        check(found.equals(expected), "additional uses of local " + slot + ": " + found);
    }

    private static boolean wide(VarInsnNode n) {
        int op = n.getOpcode();
        return op == DLOAD || op == LLOAD || op == DSTORE || op == LSTORE;
    }

    private static boolean local(AbstractInsnNode n, int opcode, int slot) {
        return n instanceof VarInsnNode v && v.getOpcode() == opcode && v.var == slot;
    }

    private static boolean jumps(List<AbstractInsnNode> code, int index, int opcode, int destination) {
        if (!(code.get(index) instanceof JumpInsnNode jump) || jump.getOpcode() != opcode) return false;
        AbstractInsnNode n = jump.label;
        while (n != null && n.getOpcode() < 0) n = n.getNext();
        return n == code.get(destination);
    }

    private static boolean english(AbstractInsnNode n) {
        return n instanceof LdcInsnNode literal && ENGLISH.equals(literal.cst);
    }

    private static boolean gray(AbstractInsnNode n) {
        return n instanceof FieldInsnNode f && f.getOpcode() == GETSTATIC && f.owner.equals("com/fs/starfarer/UIColors")
                && f.name.equals("TEXT_GRAY") && f.desc.equals("Ljava/awt/Color;");
    }

    private static boolean sameField(AbstractInsnNode first, AbstractInsnNode second, String owner, String descriptor) {
        return first instanceof FieldInsnNode a && second instanceof FieldInsnNode b && a.owner.equals(owner)
                && a.owner.equals(b.owner) && a.name.equals(b.name) && a.desc.equals(descriptor) && a.desc.equals(b.desc);
    }

    private static void check(boolean condition, String part) {
        require(condition, "unexpected RC9 person rank/post " + part);
    }
}
