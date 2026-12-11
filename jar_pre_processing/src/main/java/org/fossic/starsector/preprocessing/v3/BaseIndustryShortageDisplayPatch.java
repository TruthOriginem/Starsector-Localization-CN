package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.require;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.requireStockShape;
import static org.objectweb.asm.Opcodes.*;

import java.util.List;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.Type;
import org.objectweb.asm.commons.GeneratorAdapter;
import org.objectweb.asm.commons.Method;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.FrameNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LabelNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.LookupSwitchInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TableSwitchInsnNode;
import org.objectweb.asm.tree.TypeInsnNode;
import org.objectweb.asm.tree.VarInsnNode;

/**
 * RC9 Windows: narrow predicate projection for legacy API key starfarer.api.jar#001342.
 * Preserves null handling, stock English "shortage" contains semantics (including English Mods),
 * and matches localized getDeficitText outputs ("全面短缺" and suffix " 短缺") without expanding
 * to unrelated descriptions.
 */
final class BaseIndustryShortageDisplayPatch {
    static final String OWNER = "shadow/starfarer_api/class_000126";
    static final String SOURCE = "com/fs/starfarer/api/impl/campaign/econ/impl/BaseIndustry";
    static final String METHOD = "method_000267";
    static final String DESC = "(Lcom/fs/starfarer/api/campaign/econ/Industry$IndustryTooltipMode;"
            + "Lcom/fs/starfarer/api/ui/TooltipMakerAPI;Z)V";
    static final String KEY = "starfarer.api.jar#001342";
    static final int ORDINAL = 907;
    static final int STOCK_OP_COUNT = 1139;
    static final String HELPER = "cn$isShortageDesc";
    static final String HELPER_DESC = "(Ljava/lang/String;)Z";

    private static final String ENGLISH_TOKEN = "shortage";
    private static final String CHINESE_VARIOUS = "全面短缺";
    private static final String CHINESE_SUFFIX = " 短缺";
    private static final String STRING = "java/lang/String";
    private static final String STAT_MOD = "com/fs/starfarer/api/combat/MutableStat$StatMod";
    private static final String MUTABLE_QTY = "com/fs/starfarer/api/campaign/econ/MutableCommodityQuantity";
    private static final String MUTABLE_STAT = "com/fs/starfarer/api/combat/MutableStat";
    private static final String MARKET = "com/fs/starfarer/api/campaign/econ/MarketAPI";
    private static final String TOOLTIP = "com/fs/starfarer/api/ui/TooltipMakerAPI";
    private static final String MODE = "com/fs/starfarer/api/campaign/econ/Industry$IndustryTooltipMode";
    private static final String RENDER_MODE = "com/fs/starfarer/api/ui/IconRenderMode";
    private static final Type STR = Type.getType(String.class);

    private BaseIndustryShortageDisplayPatch() {}

    static void checkOrdinaryBinding(String key, String owner, String method, String desc, int ordinal) {
        check(!KEY.equals(key) && !(OWNER.equals(owner) && METHOD.equals(method)
                && DESC.equals(desc) && ordinal == ORDINAL),
                "reserved shortage predicate input: " + key + " @" + ordinal);
    }

    static void apply(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        check(OWNER.equals(map.intermediary()) && SOURCE.equals(map.source())
                && SOURCE.equals(stock.name) && SOURCE.equals(overlay.name)
                && stock.version == overlay.version, "owner identity");
        check(overlay.methods.stream().noneMatch(m -> HELPER.equals(m.name))
                && overlay.fields.stream().noneMatch(f -> HELPER.equals(f.name)), "already patched");
        var original = map.method(stock, METHOD, DESC);
        var target = map.method(overlay, METHOD, DESC);
        requireStockShape(original, target, STOCK_OP_COUNT);

        verifyMethod(original);
        var code = verifyMethod(target);

        target.instructions.set(code.get(ORDINAL),
                new MethodInsnNode(INVOKESTATIC, overlay.name, HELPER, HELPER_DESC, false));
        target.instructions.remove(code.get(ORDINAL + 1));
        overlay.methods.add(helper(overlay.name));
    }

    static MethodNode helper(String owner) {
        var writer = new ClassWriter(ClassWriter.COMPUTE_FRAMES);
        writer.visit(V17, ACC_PUBLIC, owner, null, "java/lang/Object", null);
        var g = new GeneratorAdapter(ACC_PRIVATE | ACC_STATIC | ACC_SYNTHETIC,
                new Method(HELPER, HELPER_DESC), null, null, writer);
        var reject = g.newLabel();
        var accept = g.newLabel();
        g.visitCode();
        g.loadArg(0);
        g.ifNull(reject);
        g.loadArg(0);
        g.push(ENGLISH_TOKEN);
        g.invokeVirtual(STR, new Method("contains", "(Ljava/lang/CharSequence;)Z"));
        g.ifZCmp(GeneratorAdapter.NE, accept);
        g.loadArg(0);
        g.push(CHINESE_VARIOUS);
        g.invokeVirtual(STR, new Method("equals", "(Ljava/lang/Object;)Z"));
        g.ifZCmp(GeneratorAdapter.NE, accept);
        g.loadArg(0);
        g.push(CHINESE_SUFFIX);
        g.invokeVirtual(STR, new Method("endsWith", "(Ljava/lang/String;)Z"));
        g.ifZCmp(GeneratorAdapter.NE, accept);
        g.mark(reject);
        g.push(false);
        g.returnValue();
        g.mark(accept);
        g.push(true);
        g.returnValue();
        g.endMethod();
        writer.visitEnd();
        return DisplayShadowMain.parse(new ClassReader(writer.toByteArray())).methods.get(0);
    }

    private static List<AbstractInsnNode> verifyMethod(MethodNode method) {
        check("createTooltip".equals(method.name) && DESC.equals(method.desc)
                && (method.access & (ACC_PUBLIC | ACC_STATIC | ACC_ABSTRACT | ACC_NATIVE)) == ACC_PUBLIC
                && method.tryCatchBlocks.isEmpty(), "method signature/access/handlers");
        var code = ops(method);
        check(code.size() == STOCK_OP_COUNT, "instruction count");

        // Guard upstream flatMods accumulation and downstream DIM_RED icon sink around @907.
        local(code, 879, ALOAD, 27);
        call(code, 880, INVOKEVIRTUAL, MUTABLE_QTY, "getQuantity", "()L" + MUTABLE_STAT + ";");
        call(code, 881, INVOKEVIRTUAL, MUTABLE_STAT, "getFlatMods", "()Ljava/util/HashMap;");
        call(code, 882, INVOKEVIRTUAL, "java/util/HashMap", "values", "()Ljava/util/Collection;");
        call(code, 883, INVOKEINTERFACE, "java/util/Collection", "iterator", "()Ljava/util/Iterator;");
        local(code, 884, ASTORE, 34);
        branch(code, 885, GOTO, 917);

        local(code, 886, ALOAD, 34);
        call(code, 887, INVOKEINTERFACE, "java/util/Iterator", "next", "()Ljava/lang/Object;");
        type(code, 888, CHECKCAST, STAT_MOD);
        local(code, 889, ASTORE, 33);
        local(code, 890, ALOAD, 33);
        field(code, 891, GETFIELD, STAT_MOD, "value", "F");
        opcode(code, 892, FCONST_0);
        opcode(code, 893, FCMPL);
        branch(code, 894, IFLE, 902);
        branch(code, 901, GOTO, 917);

        // Guard the exact null check and String.contains("shortage") predicate window.
        local(code, 902, ALOAD, 33);
        field(code, 903, GETFIELD, STAT_MOD, "desc", "L" + STRING + ";");
        branch(code, 904, IFNULL, 917);
        local(code, 905, ALOAD, 33);
        field(code, 906, GETFIELD, STAT_MOD, "desc", "L" + STRING + ";");
        literal(code, ORDINAL, ENGLISH_TOKEN);
        call(code, 908, INVOKEVIRTUAL, STRING, "contains", "(Ljava/lang/CharSequence;)Z");
        branch(code, 909, IFEQ, 917);

        local(code, 910, ILOAD, 32);
        local(code, 911, ALOAD, 33);
        field(code, 912, GETFIELD, STAT_MOD, "value", "F");
        call(code, 913, INVOKESTATIC, "java/lang/Math", "abs", "(F)F");
        opcode(code, 914, F2I);
        opcode(code, 915, IADD);
        local(code, 916, ISTORE, 32);
        local(code, 917, ALOAD, 34);
        call(code, 918, INVOKEINTERFACE, "java/util/Iterator", "hasNext", "()Z");
        branch(code, 919, IFNE, 886);

        local(code, 920, ILOAD, 32);
        local(code, 921, ILOAD, 31);
        call(code, 922, INVOKESTATIC, "java/lang/Math", "min", "(II)I");
        local(code, 923, ISTORE, 32);
        local(code, 924, ILOAD, 32);
        branch(code, 925, IFLE, 938);
        local(code, 926, ALOAD, 1);
        field(code, 927, GETSTATIC, MODE, "NORMAL", "L" + MODE + ";");
        branch(code, 928, IF_ACMPNE, 938);
        local(code, 929, ALOAD, 2);
        local(code, 930, ALOAD, 0);
        field(code, 931, GETFIELD, SOURCE, "market", "L" + MARKET + ";");
        local(code, 932, ALOAD, 27);
        call(code, 933, INVOKEVIRTUAL, MUTABLE_QTY, "getCommodityId", "()L" + STRING + ";");
        call(code, 934, INVOKEINTERFACE, MARKET, "getCommodityData",
                "(L" + STRING + ";)Lcom/fs/starfarer/api/campaign/econ/CommodityOnMarketAPI;");
        local(code, 935, ILOAD, 32);
        field(code, 936, GETSTATIC, RENDER_MODE, "DIM_RED", "L" + RENDER_MODE + ";");
        call(code, 937, INVOKEINTERFACE, TOOLTIP, "addIcons",
                "(Lcom/fs/starfarer/api/campaign/econ/CommodityOnMarketAPI;IL" + RENDER_MODE + ";)V");

        // Ensure no stray "shortage" LDC exists elsewhere in createTooltip and no jump/frame enters 903..909.
        var shortageLiterals = code.stream()
                .filter(n -> n instanceof LdcInsnNode l && ENGLISH_TOKEN.equals(l.cst)).toList();
        check(shortageLiterals.size() == 1 && shortageLiterals.get(0) == code.get(ORDINAL),
                "unexpected \"shortage\" literal count or site");
        for (var n = code.get(902).getNext(); n != code.get(909); n = n.getNext()) {
            check(!(n instanceof FrameNode || n instanceof LabelNode), "unexpected frame/label in predicate");
        }
        var window = code.subList(903, 910);
        for (var insn : method.instructions) {
            if (insn instanceof JumpInsnNode jump) {
                check(!window.contains(nextOp(jump.label)), "jump enters predicate window");
            } else if (insn instanceof TableSwitchInsnNode sw) {
                check(!window.contains(nextOp(sw.dflt))
                        && sw.labels.stream().noneMatch(l -> window.contains(nextOp(l))), "switch enters predicate");
            } else if (insn instanceof LookupSwitchInsnNode sw) {
                check(!window.contains(nextOp(sw.dflt))
                        && sw.labels.stream().noneMatch(l -> window.contains(nextOp(l))), "switch enters predicate");
            }
        }
        return code;
    }

    private static AbstractInsnNode nextOp(AbstractInsnNode node) {
        while (node != null && node.getOpcode() < 0) node = node.getNext();
        return node;
    }

    private static void opcode(List<AbstractInsnNode> code, int i, int op) {
        check(code.get(i).getOpcode() == op, "opcode @" + i);
    }

    private static void local(List<AbstractInsnNode> code, int i, int op, int var) {
        check(code.get(i) instanceof VarInsnNode v && v.getOpcode() == op && v.var == var, "local @" + i);
    }

    private static void type(List<AbstractInsnNode> code, int i, int op, String name) {
        check(code.get(i) instanceof TypeInsnNode t && t.getOpcode() == op && name.equals(t.desc), "type @" + i);
    }

    private static void literal(List<AbstractInsnNode> code, int i, String value) {
        check(code.get(i) instanceof LdcInsnNode l && value.equals(l.cst), "literal @" + i);
    }

    private static void field(List<AbstractInsnNode> code, int i, int op, String owner, String name, String desc) {
        check(code.get(i) instanceof FieldInsnNode f && f.getOpcode() == op
                && owner.equals(f.owner) && name.equals(f.name) && desc.equals(f.desc), "field @" + i);
    }

    private static void call(List<AbstractInsnNode> code, int i, int op, String owner, String name, String desc) {
        check(code.get(i) instanceof MethodInsnNode m && m.getOpcode() == op
                && m.itf == (op == INVOKEINTERFACE)
                && owner.equals(m.owner) && name.equals(m.name) && desc.equals(m.desc), "call @" + i + " " + name);
    }

    private static void branch(List<AbstractInsnNode> code, int i, int op, int target) {
        check(code.get(i) instanceof JumpInsnNode j && j.getOpcode() == op
                && nextOp(j.label) == code.get(target), "branch @" + i);
    }

    private static void check(boolean ok, String message) {
        require(ok, "BaseIndustry shortage RC9: " + message);
    }
}
