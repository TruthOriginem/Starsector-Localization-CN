package org.fossic.starsector.preprocessing.v3;

import java.util.ArrayList;
import java.util.List;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TypeInsnNode;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.require;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.requireStockShape;
import static org.objectweb.asm.Opcodes.*;

/** Owns old display-only keys starfarer_obf.jar#003228–003229. */
final class ModPickerDisplayPatch {
    static final String OWNER = "shadow/starfarer_obf/class_000343";
    private static final String METHOD = "method_000592";
    private static final String DESC = "(Lcom/fs/starfarer/campaign/ui/UITable;Lcom/fs/starfarer/campaign/ui/B;Ljava/lang/Object;)V";
    private static final String BUILDER = "java/lang/StringBuilder";
    private static final String ENGINE = "com/fs/starfarer/campaign/CampaignEngine";
    private static final String DISPLAY = "com/fs/starfarer/api/campaign/MessageDisplayAPI";
    private static final String STRING = "Ljava/lang/String;";
    private static final String COLOR = "Ljava/awt/Color;";
    private static final String APPEND = "(" + STRING + ")L" + BUILDER + ";";

    private ModPickerDisplayPatch() {}

    static void apply(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        var original = map.method(stock, METHOD, DESC);
        var target = map.method(overlay, METHOD, DESC);
        requireStockShape(original, target, ops(original).size());
        checkedSite(original);
        localize(target);
    }

    static void localize(MethodNode method) {
        var site = checkedSite(method);
        // Keep constructor, string operations, color, all branch edges and the message call intact.
        site.prefix().cst = "没有";
        method.instructions.set(site.story(), new LdcInsnNode(SkillDisplayPatch.STORY_CN));
        site.suffix().cst = "点可用";
    }

    private record Site(LdcInsnNode prefix, FieldInsnNode story, LdcInsnNode suffix) {}

    private static Site checkedSite(MethodNode method) {
        var code = ops(method);
        var hits = new ArrayList<Site>();
        // Match the point balance guard (with both exemption branches) and complete display consumer.
        // These relative offsets describe the shape only; no global instruction ordinal is reused.
        for (int i = 0; i + 23 < code.size(); i++) {
            if (!literal(code.get(i + 13), "No ") || !literal(code.get(i + 17), " points available")) continue;
            var s = code.subList(i, i + 24);
            if (!atDisplayGuard(s) || !atMessage(s)) continue;
            // No inbound branch label, frame, or debug boundary may be inside the matched display body.
            for (int j = 8; j < 22; j++) {
                require(s.get(j).getNext() == s.get(j + 1), "metadata inside hullmod message body");
            }
            hits.add(new Site((LdcInsnNode) s.get(13), (FieldInsnNode) s.get(15), (LdcInsnNode) s.get(17)));
        }
        require(hits.size() == 1, "expected one stock hullmod point-balance message, found " + hits.size());
        return hits.get(0);
    }

    private static boolean atDisplayGuard(List<AbstractInsnNode> s) {
        return call(s.get(0), INVOKEINTERFACE, "com/fs/starfarer/api/characters/MutableCharacterStatsAPI", "getStoryPoints", "()I")
                && s.get(1).getOpcode() == ILOAD && s.get(2).getOpcode() == ISUB
                && jumpsTo(s.get(3), IFGT, s.get(23)) && s.get(4).getOpcode() == ILOAD
                && jumpsTo(s.get(5), IFNE, s.get(23)) && s.get(6).getOpcode() == ILOAD
                && jumpsTo(s.get(7), IFNE, s.get(23));
    }

    private static boolean atMessage(List<AbstractInsnNode> s) {
        return call(s.get(8), INVOKESTATIC, ENGINE, "getInstance", "()L" + ENGINE + ";")
                && call(s.get(9), INVOKEVIRTUAL, ENGINE, "getCampaignUI", "()L" + ENGINE + "$o;")
                && call(s.get(10), INVOKEINTERFACE, ENGINE + "$o", "getMessageDisplay", "()L" + DISPLAY + ";")
                && s.get(11) instanceof TypeInsnNode type && type.getOpcode() == NEW && BUILDER.equals(type.desc)
                && s.get(12).getOpcode() == DUP
                && call(s.get(14), INVOKESPECIAL, BUILDER, "<init>", "(" + STRING + ")V")
                && field(s.get(15), SkillDisplayPatch.MISC, "STORY", STRING)
                && call(s.get(16), INVOKEVIRTUAL, BUILDER, "append", APPEND)
                && call(s.get(18), INVOKEVIRTUAL, BUILDER, "append", APPEND)
                && call(s.get(19), INVOKEVIRTUAL, BUILDER, "toString", "()" + STRING)
                && field(s.get(20), "com/fs/starfarer/UIColors", "TEXT_ENEMY", COLOR)
                && call(s.get(21), INVOKEINTERFACE, DISPLAY, "addMessage", "(" + STRING + COLOR + ")V")
                && s.get(22).getOpcode() == RETURN;
    }

    private static boolean jumpsTo(AbstractInsnNode insn, int opcode, AbstractInsnNode expected) {
        if (!(insn instanceof JumpInsnNode jump) || jump.getOpcode() != opcode) return false;
        AbstractInsnNode node = jump.label;
        while (node != null && node.getOpcode() < 0) node = node.getNext();
        return node == expected;
    }

    private static boolean call(AbstractInsnNode node, int opcode, String owner, String name, String desc) {
        return node instanceof MethodInsnNode method && method.getOpcode() == opcode
                && method.itf == (opcode == INVOKEINTERFACE) && owner.equals(method.owner)
                && name.equals(method.name) && desc.equals(method.desc);
    }

    private static boolean field(AbstractInsnNode node, String owner, String name, String desc) {
        return node instanceof FieldInsnNode f && f.getOpcode() == GETSTATIC && owner.equals(f.owner)
                && name.equals(f.name) && desc.equals(f.desc);
    }

    private static boolean literal(AbstractInsnNode node, String expected) {
        return node instanceof LdcInsnNode ldc && expected.equals(ldc.cst);
    }
}
