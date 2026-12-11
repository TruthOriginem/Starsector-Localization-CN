package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.require;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.requireStockShape;
import static org.objectweb.asm.Opcodes.*;

import java.util.List;
import java.util.Set;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.FrameNode;
import org.objectweb.asm.tree.InsnNode;
import org.objectweb.asm.tree.IntInsnNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LabelNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TypeInsnNode;
import org.objectweb.asm.tree.VarInsnNode;

/**
 * Local display projection for StandardTooltipV2$3#createImpl(Z)V (#004715, #004717),
 * keeping stock equals/endsWith control literals (#004716, #004726, #004729) and custom text intact.
 */
final class SkillTooltipHeaderDisplayPatch {
    static final String OWNER = "shadow/starfarer_obf/class_000525";
    private static final String METHOD = "method_000863";
    private static final String DESC = "(Z)V";
    static final String HELPER = "cn$skillGroupHeader";
    static final String HELPER_DESC = "(Ljava/lang/String;)Ljava/lang/String;";
    private static final int STOCK_OP_COUNT = 2948;
    private static final String STRING = "java/lang/String";
    private static final String STR = "Ljava/lang/String;";
    private static final String BUILDER = "java/lang/StringBuilder";
    private static final String LABEL = "com/fs/starfarer/ui/oO0o";
    private static final String ROW_BOX = "com/fs/starfarer/ui/impl/FleetMemberOrdnancePanel$o";
    private static final String ALIGNMENT = "com/fs/starfarer/api/ui/Alignment";
    private static final String ALIGN_DESC = "L" + ALIGNMENT + ";";
    private static final String LABEL_CTOR = "(" + STR + STR + "Ljava/awt/Color;Z" + ALIGN_DESC + ")V";
    private static final String SMALL_ORBITRON_DESC = "(" + STR + ALIGN_DESC + ")L" + LABEL + ";";
    private static final String EQUALS_DESC = "(Ljava/lang/Object;)Z";
    private static final Set<String> RESERVED_KEYS = Set.of(
            "starfarer_obf.jar#004715",
            "starfarer_obf.jar#004716",
            "starfarer_obf.jar#004717",
            "starfarer_obf.jar#004726",
            "starfarer_obf.jar#004729");
    private static final Set<Integer> RESERVED_ORDINALS = Set.of(550, 561, 564, 1394, 1396, 1559, 1561);

    private SkillTooltipHeaderDisplayPatch() {}

    static void checkOrdinaryBinding(String key, String owner, String method, String desc, int ordinal) {
        check(!RESERVED_KEYS.contains(key), "display/control-owned key cannot be an ordinary binding: " + key);
        check(!(OWNER.equals(owner) && METHOD.equals(method) && DESC.equals(desc) && RESERVED_ORDINALS.contains(ordinal)),
                "display/control-owned ordinal cannot be ordinary: " + key + " @" + ordinal);
    }

    static void apply(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        check(OWNER.equals(map.intermediary()) && map.source().equals(stock.name) && stock.name.equals(overlay.name),
                "owner identity");
        check(overlay.methods.stream().noneMatch(m -> HELPER.equals(m.name)), "helper already present");
        var base = map.method(stock, METHOD, DESC);
        var method = map.method(overlay, METHOD, DESC);
        requireStockShape(base, method, STOCK_OP_COUNT);
        check(method.tryCatchBlocks.isEmpty() && (method.access & ACC_STATIC) == 0, "method scope");

        var baseCode = ops(base);
        var code = ops(method);
        guardLiterals(baseCode);
        guardLiterals(code);
        guardHeaderSlice(code);
        guardPeriodControls(code);

        // Stack-neutral and local-free: project only on the explicit EQ display branch
        // for both standard tooltip (local 31 @655) and Codex mode (oo.Object @669).
        method.instructions.insert(code.get(655),
                new MethodInsnNode(INVOKESTATIC, overlay.name, HELPER, HELPER_DESC, false));
        method.instructions.insert(code.get(669),
                new MethodInsnNode(INVOKESTATIC, overlay.name, HELPER, HELPER_DESC, false));
        overlay.methods.add(buildHelper());
    }

    private static void guardLiterals(List<AbstractInsnNode> code) {
        literal(code, 550, "Level ");
        literal(code, 561, "Mastery");
        literal(code, 564, "Mastery");
        literal(code, 1394, ".");
        literal(code, 1559, ".");
    }

    private static void guardHeaderSlice(List<AbstractInsnNode> code) {
        // Default "Level " + n10 construction (@548..@555)
        type(code, 548, NEW, BUILDER);
        op(code, 549, DUP);
        literal(code, 550, "Level ");
        call(code, 551, INVOKESPECIAL, BUILDER, "<init>", "(" + STR + ")V");
        local(code, 552, ILOAD, 27);
        call(code, 553, INVOKEVIRTUAL, BUILDER, "append", "(I)L" + BUILDER + ";");
        call(code, 554, INVOKEVIRTUAL, BUILDER, "toString", "()" + STR);
        local(code, 555, ASTORE, 31);

        // Mastery equality predicate & override (@556..@565)
        local(code, 556, ALOAD, 21);
        var ooField = stringField(code, 557);
        jump(code, 558, IFNULL, 566);
        local(code, 559, ALOAD, 21);
        sameField(code, 560, ooField);
        literal(code, 561, "Mastery");
        call(code, 562, INVOKEVIRTUAL, STRING, "equals", EQUALS_DESC);
        jump(code, 563, IFEQ, 566);
        literal(code, 564, "Mastery");
        local(code, 565, ASTORE, 31);

        // Equality dispatch (@593..@600)
        local(code, 593, ALOAD, 21);
        sameField(code, 594, ooField);
        jump(code, 595, IFNULL, 643);
        local(code, 596, ALOAD, 21);
        sameField(code, 597, ooField);
        local(code, 598, ALOAD, 31);
        call(code, 599, INVOKEVIRTUAL, STRING, "equals", EQUALS_DESC);
        jump(code, 600, IFNE, 643);

        // Custom / non-equal branch (@601..@642) stays untouched
        type(code, 601, NEW, ROW_BOX);
        local(code, 610, ALOAD, 21);
        sameField(code, 611, ooField);
        call(code, 616, INVOKESPECIAL, LABEL, "<init>", LABEL_CTOR);
        field(code, 622, GETSTATIC, "com/fs/starfarer/api/Global", "CODEX_TOOLTIP_MODE", "Z");
        jump(code, 623, IFEQ, 632);
        local(code, 624, ALOAD, 21);
        sameField(code, 625, ooField);
        call(code, 627, INVOKESTATIC, LABEL, "createSmallOrbitronLabel", SMALL_ORBITRON_DESC);
        jump(code, 642, GOTO, 686);

        // Equal / default branch (@643..@685)
        local(code, 643, ALOAD, 21);
        sameField(code, 644, ooField);
        jump(code, 645, IFNULL, 686);
        type(code, 646, NEW, ROW_BOX);
        type(code, 653, NEW, LABEL);
        op(code, 654, DUP);
        local(code, 655, ALOAD, 31);
        local(code, 656, ALOAD, 33);
        local(code, 657, ALOAD, 32);
        op(code, 658, ICONST_1);
        field(code, 659, GETSTATIC, ALIGNMENT, "LMID", ALIGN_DESC);
        call(code, 660, INVOKESPECIAL, LABEL, "<init>", LABEL_CTOR);
        local(code, 661, ASTORE, 35);

        field(code, 666, GETSTATIC, "com/fs/starfarer/api/Global", "CODEX_TOOLTIP_MODE", "Z");
        jump(code, 667, IFEQ, 676);
        local(code, 668, ALOAD, 21);
        sameField(code, 669, ooField);
        field(code, 670, GETSTATIC, ALIGNMENT, "LMID", ALIGN_DESC);
        call(code, 671, INVOKESTATIC, LABEL, "createSmallOrbitronLabel", SMALL_ORBITRON_DESC);
        local(code, 672, ASTORE, 35);
        local(code, 673, ALOAD, 35);
        local(code, 674, ALOAD, 32);
        call(code, 675, INVOKEVIRTUAL, LABEL, "setColor", "(Ljava/awt/Color;)V");

        noBoundary(code.get(654), code.get(660), "non-Codex label constructor");
        noBoundary(code.get(668), code.get(672), "Codex label creator");
    }

    private static void guardPeriodControls(List<AbstractInsnNode> code) {
        // #004726: HULLMOD_UNLOCK trailing ASCII '.' trimming (@1393..@1404)
        local(code, 1393, ALOAD, 49);
        literal(code, 1394, ".");
        call(code, 1395, INVOKEVIRTUAL, STRING, "endsWith", "(" + STR + ")Z");
        jump(code, 1396, IFEQ, 1405);
        local(code, 1397, ALOAD, 49);
        op(code, 1398, ICONST_0);
        local(code, 1399, ALOAD, 49);
        call(code, 1400, INVOKEVIRTUAL, STRING, "length", "()I");
        op(code, 1401, ICONST_1);
        op(code, 1402, ISUB);
        call(code, 1403, INVOKEVIRTUAL, STRING, "substring", "(II)" + STR);
        local(code, 1404, ASTORE, 49);

        // #004729: ABILITY_UNLOCK trailing ASCII '.' trimming (@1558..@1569)
        local(code, 1558, ALOAD, 47);
        literal(code, 1559, ".");
        call(code, 1560, INVOKEVIRTUAL, STRING, "endsWith", "(" + STR + ")Z");
        jump(code, 1561, IFEQ, 1570);
        local(code, 1562, ALOAD, 47);
        op(code, 1563, ICONST_0);
        local(code, 1564, ALOAD, 47);
        call(code, 1565, INVOKEVIRTUAL, STRING, "length", "()I");
        op(code, 1566, ICONST_1);
        op(code, 1567, ISUB);
        call(code, 1568, INVOKEVIRTUAL, STRING, "substring", "(II)" + STR);
        local(code, 1569, ASTORE, 47);
    }

    static MethodNode buildHelper() {
        var m = new MethodNode(ACC_PRIVATE | ACC_STATIC | ACC_SYNTHETIC, HELPER, HELPER_DESC, null, null);
        var c = m.instructions;
        var notNull = new LabelNode();
        var checkLevel = new LabelNode();
        var loop = new LabelNode();
        var project = new LabelNode();
        var fallback = new LabelNode();

        c.add(new VarInsnNode(ALOAD, 0));
        c.add(new JumpInsnNode(IFNONNULL, notNull));
        c.add(new InsnNode(ACONST_NULL));
        c.add(new InsnNode(ARETURN));

        c.add(notNull);
        c.add(new FrameNode(F_SAME, 0, null, 0, null));
        c.add(new LdcInsnNode("Mastery"));
        c.add(new VarInsnNode(ALOAD, 0));
        c.add(new MethodInsnNode(INVOKEVIRTUAL, STRING, "equals", EQUALS_DESC, false));
        c.add(new JumpInsnNode(IFEQ, checkLevel));
        c.add(new LdcInsnNode("精通"));
        c.add(new InsnNode(ARETURN));

        c.add(checkLevel);
        c.add(new FrameNode(F_SAME, 0, null, 0, null));
        c.add(new VarInsnNode(ALOAD, 0));
        c.add(new LdcInsnNode("Level "));
        c.add(new MethodInsnNode(INVOKEVIRTUAL, STRING, "startsWith", "(" + STR + ")Z", false));
        c.add(new JumpInsnNode(IFEQ, fallback));
        c.add(new VarInsnNode(ALOAD, 0));
        c.add(new MethodInsnNode(INVOKEVIRTUAL, STRING, "length", "()I", false));
        c.add(new VarInsnNode(ISTORE, 1));
        c.add(new VarInsnNode(ILOAD, 1));
        c.add(new IntInsnNode(BIPUSH, 6));
        c.add(new JumpInsnNode(IF_ICMPLE, fallback));
        c.add(new IntInsnNode(BIPUSH, 6));
        c.add(new VarInsnNode(ISTORE, 2));
        c.add(new VarInsnNode(ALOAD, 0));
        c.add(new IntInsnNode(BIPUSH, 6));
        c.add(new MethodInsnNode(INVOKEVIRTUAL, STRING, "charAt", "(I)C", false));
        c.add(new IntInsnNode(BIPUSH, '-'));
        c.add(new JumpInsnNode(IF_ICMPNE, loop));
        c.add(new IntInsnNode(BIPUSH, 7));
        c.add(new VarInsnNode(ISTORE, 2));
        c.add(new VarInsnNode(ILOAD, 1));
        c.add(new IntInsnNode(BIPUSH, 7));
        c.add(new JumpInsnNode(IF_ICMPLE, fallback));

        c.add(loop);
        c.add(new FrameNode(F_APPEND, 2, new Object[] {INTEGER, INTEGER}, 0, null));
        c.add(new VarInsnNode(ILOAD, 2));
        c.add(new VarInsnNode(ILOAD, 1));
        c.add(new JumpInsnNode(IF_ICMPGE, project));
        c.add(new VarInsnNode(ALOAD, 0));
        c.add(new VarInsnNode(ILOAD, 2));
        c.add(new MethodInsnNode(INVOKEVIRTUAL, STRING, "charAt", "(I)C", false));
        c.add(new VarInsnNode(ISTORE, 3));
        c.add(new VarInsnNode(ILOAD, 3));
        c.add(new IntInsnNode(BIPUSH, '0'));
        c.add(new JumpInsnNode(IF_ICMPLT, fallback));
        c.add(new VarInsnNode(ILOAD, 3));
        c.add(new IntInsnNode(BIPUSH, '9'));
        c.add(new JumpInsnNode(IF_ICMPGT, fallback));
        c.add(new org.objectweb.asm.tree.IincInsnNode(2, 1));
        c.add(new JumpInsnNode(GOTO, loop));

        c.add(project);
        c.add(new FrameNode(F_SAME, 0, null, 0, null));
        c.add(new LdcInsnNode("等级 "));
        c.add(new VarInsnNode(ALOAD, 0));
        c.add(new IntInsnNode(BIPUSH, 6));
        c.add(new MethodInsnNode(INVOKEVIRTUAL, STRING, "substring", "(I)" + STR, false));
        c.add(new MethodInsnNode(INVOKEVIRTUAL, STRING, "concat", "(" + STR + ")" + STR, false));
        c.add(new InsnNode(ARETURN));

        c.add(fallback);
        c.add(new FrameNode(F_FULL, 1, new Object[] {STRING}, 0, new Object[0]));
        c.add(new VarInsnNode(ALOAD, 0));
        c.add(new InsnNode(ARETURN));

        m.maxStack = 3;
        m.maxLocals = 4;
        return m;
    }

    private static void noBoundary(AbstractInsnNode start, AbstractInsnNode end, String context) {
        for (var n = start.getNext(); n != end; n = n.getNext()) {
            check(!(n instanceof LabelNode || n instanceof FrameNode), "unexpected boundary in " + context);
        }
    }

    private static FieldInsnNode stringField(List<AbstractInsnNode> code, int at) {
        check(code.get(at) instanceof FieldInsnNode f && f.getOpcode() == GETFIELD
                && "com/fs/starfarer/ui/impl/StandardTooltipV2$oo".equals(f.owner) && STR.equals(f.desc),
                "expected oo.Object GETFIELD @" + at);
        return (FieldInsnNode) code.get(at);
    }

    private static void sameField(List<AbstractInsnNode> code, int at, FieldInsnNode expected) {
        var actual = stringField(code, at);
        check(expected.owner.equals(actual.owner) && expected.name.equals(actual.name) && expected.desc.equals(actual.desc),
                "unexpected oo field @" + at);
    }

    private static void op(List<AbstractInsnNode> code, int at, int opcode) {
        check(code.get(at).getOpcode() == opcode, "opcode @" + at);
    }

    private static void local(List<AbstractInsnNode> code, int at, int opcode, int slot) {
        check(code.get(at) instanceof VarInsnNode v && v.getOpcode() == opcode && v.var == slot,
                "local @" + at + " slot " + slot);
    }

    private static void type(List<AbstractInsnNode> code, int at, int opcode, String desc) {
        check(code.get(at) instanceof TypeInsnNode t && t.getOpcode() == opcode && desc.equals(t.desc),
                "type @" + at + " " + desc);
    }

    private static void literal(List<AbstractInsnNode> code, int at, String expected) {
        check(code.get(at) instanceof LdcInsnNode l && expected.equals(l.cst), "literal @" + at);
    }

    private static void field(List<AbstractInsnNode> code, int at, int opcode, String owner, String name, String desc) {
        check(code.get(at) instanceof FieldInsnNode f && f.getOpcode() == opcode
                && owner.equals(f.owner) && name.equals(f.name) && desc.equals(f.desc),
                "field @" + at + " " + name);
    }

    private static void call(List<AbstractInsnNode> code, int at, int opcode, String owner, String name, String desc) {
        check(code.get(at) instanceof MethodInsnNode m && m.getOpcode() == opcode && !m.itf
                && owner.equals(m.owner) && name.equals(m.name) && desc.equals(m.desc),
                "call @" + at + " " + name);
    }

    private static void jump(List<AbstractInsnNode> code, int at, int opcode, int targetAt) {
        check(code.get(at) instanceof JumpInsnNode j && j.getOpcode() == opcode && nextOp(j.label) == code.get(targetAt),
                "jump @" + at + " -> @" + targetAt);
    }

    private static AbstractInsnNode nextOp(LabelNode label) {
        AbstractInsnNode n = label;
        while (n != null && n.getOpcode() < 0) n = n.getNext();
        return n;
    }

    private static void check(boolean ok, String what) {
        require(ok, "#004715–#004717/#004716/#004726/#004729: " + what);
    }
}
