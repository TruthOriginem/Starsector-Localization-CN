package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.require;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.requireStockShape;
import static org.objectweb.asm.Opcodes.*;

import java.util.List;
import java.util.Map;
import org.fossic.starsector.preprocessing.v3.OrdinaryShadowMain.LiteralChange;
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

/** RC10: the same getDeficitText token feeds both contains and the SHIPS replaceAll pattern. */
final class BaseIndustryShortageDisplayPatch {
    static final String OWNER = "shadow/starfarer_api/class_000126";
    static final String SOURCE = "com/fs/starfarer/api/impl/campaign/econ/impl/BaseIndustry";
    static final String METHOD = "method_000267";
    static final String DESC = "(Lcom/fs/starfarer/api/campaign/econ/Industry$IndustryTooltipMode;"
            + "Lcom/fs/starfarer/api/ui/TooltipMakerAPI;Z)V";
    static final String KEY = "starfarer.api.jar#001342";
    static final int ORDINAL = 907;
    static final int STOCK_OP_COUNT = 1139;
    static final String POPULATION_OWNER = "shadow/starfarer_api/class_000153";
    static final String POPULATION = "com/fs/starfarer/api/impl/campaign/econ/impl/PopulationAndInfrastructure";
    static final String DEFICIT_DESC = "(Ljava/lang/String;)Ljava/lang/String;";
    static final String VARIOUS = "starfarer.api.jar#001360";
    static final String SUFFIX = "starfarer.api.jar#001361";
    private static final String DEMAND = "starfarer.api.jar#001532";
    private static final String CHINESE_TOKEN = "短缺";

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

    private BaseIndustryShortageDisplayPatch() {}

    // Check both Tiny identities and resolved sites: aliases must not split the coupled writes.
    static void checkOrdinaryBinding(String key, String owner, String method, String desc, int ordinal) {
        boolean tooltip = DESC.equals(desc) && (OWNER.equals(owner) && METHOD.equals(method)
                || SOURCE.equals(owner) && "createTooltip".equals(method));
        boolean deficit = DEFICIT_DESC.equals(desc) && (OWNER.equals(owner) && "method_000271".equals(method)
                || SOURCE.equals(owner) && "getDeficitText".equals(method));
        boolean population = "()V".equals(desc) && (POPULATION_OWNER.equals(owner) && "method_000345".equals(method)
                || POPULATION.equals(owner) && "apply".equals(method));
        check(!KEY.equals(key) && !(tooltip && ordinal == ORDINAL)
                && !(population && List.of(459, 465, 473, 479, 481).contains(ordinal)),
                "reserved shortage predicate input: " + key + " @" + ordinal);
        check(VARIOUS.equals(key) == (deficit && ordinal == 2) && SUFFIX.equals(key) == (deficit && ordinal == 15)
                && DEMAND.equals(key) == (population && ordinal == 482), "source binding: " + key + " @" + ordinal);
    }

    record DerivedWrite(String owner, String method, String desc, int ordinal) {
        String key() { return SUFFIX; }
        String expected() { return ENGLISH_TOKEN; }
        String translated() { return CHINESE_TOKEN; }
    }

    static List<DerivedWrite> derivedWrites(Map<String, LiteralChange> changes) {
        var various = changes.get(VARIOUS);
        var suffix = changes.get(SUFFIX);
        if (various == null && suffix == null) return List.of();
        check(new LiteralChange("Various shortages", CHINESE_VARIOUS).equals(various), "missing or changed " + VARIOUS);
        check(new LiteralChange(" shortage", CHINESE_SUFFIX).equals(suffix), "missing or changed " + SUFFIX);
        return List.of(new DerivedWrite(SOURCE, "createTooltip", DESC, ORDINAL),
                new DerivedWrite(POPULATION, "apply", "()V", 481));
    }

    // Display runs before ordinary. Keep both source LDCs and the original ordinal space intact.
    static void apply(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        check(OWNER.equals(map.intermediary()) && SOURCE.equals(map.source())
                && SOURCE.equals(stock.name) && SOURCE.equals(overlay.name)
                && stock.version == overlay.version, "owner identity");
        guard(map, stock, overlay, METHOD, "createTooltip", DESC, STOCK_OP_COUNT);
        guard(map, stock, overlay, "method_000271", "getDeficitText", DEFICIT_DESC, 20);
        verify(stock, Map.of());
        verify(overlay, Map.of());
    }

    static void population(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        check(POPULATION_OWNER.equals(map.intermediary()) && POPULATION.equals(map.source())
                && POPULATION.equals(stock.name) && POPULATION.equals(overlay.name)
                && stock.version == overlay.version, "population identity");
        guard(map, stock, overlay, "method_000345", "apply", "()V", 593);
        verify(stock, Map.of());
        verify(overlay, Map.of());
    }

    private static void guard(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay,
                              String id, String name, String desc, int count) {
        var original = map.method(stock, id, desc);
        var target = map.method(overlay, id, desc);
        check(name.equals(original.name) && desc.equals(original.desc), "method identity " + id);
        requireStockShape(original, target, count);
    }

    static void verify(ClassNode node, Map<LdcInsnNode, String> edits) {
        if (SOURCE.equals(node.name)) {
            check(node.methods.stream().noneMatch(m -> "cn$isShortageDesc".equals(m.name)), "obsolete helper");
            var tooltip = verifyMethod(method(node, "createTooltip", DESC));
            var deficit = deficit(method(node, "getDeficitText", DEFICIT_DESC));
            var various = edits.get(deficit.get(2));
            var suffix = edits.get(deficit.get(15));
            var token = edits.get(tooltip.get(ORDINAL));
            check(various == null && suffix == null && token == null
                    || CHINESE_VARIOUS.equals(various) && CHINESE_SUFFIX.equals(suffix) && CHINESE_TOKEN.equals(token),
                    "inconsistent getDeficitText and contains operands");
        } else if (POPULATION.equals(node.name)) {
            var code = ships(method(node, "apply", "()V"));
            for (int at : List.of(459, 465, 473, 479)) check(!edits.containsKey(code.get(at)), "fleet stat @" + at);
            var pattern = edits.get(code.get(481));
            check(pattern == null || CHINESE_TOKEN.equals(pattern), "invalid shortage pattern");
            var replacement = edits.get(code.get(482));
            check(replacement == null || !replacement.contains("$") && !replacement.contains("\\"),
                    "invalid replacement " + DEMAND);
        }
    }

    private static MethodNode method(ClassNode node, String name, String desc) {
        var matches = node.methods.stream().filter(m -> name.equals(m.name) && desc.equals(m.desc)).toList();
        check(matches.size() == 1, "missing or ambiguous " + name);
        return matches.get(0);
    }

    private static List<AbstractInsnNode> deficit(MethodNode method) {
        var code = ops(method);
        check(method.access == (ACC_PUBLIC | ACC_STATIC) && method.tryCatchBlocks.isEmpty() && code.size() == 20,
                "getDeficitText structure");
        local(code, 0, ALOAD, 0);
        branch(code, 1, IFNONNULL, 4);
        literal(code, 2, "Various shortages");
        opcode(code, 3, ARETURN);
        call(code, 11, INVOKEINTERFACE, "com/fs/starfarer/api/campaign/econ/CommoditySpecAPI", "getName",
                "()Ljava/lang/String;");
        call(code, 12, INVOKEVIRTUAL, STRING, "toLowerCase", "()Ljava/lang/String;");
        literal(code, 15, " shortage");
        call(code, 16, INVOKEVIRTUAL, "java/lang/StringBuilder", "append", "(Ljava/lang/String;)Ljava/lang/StringBuilder;");
        call(code, 17, INVOKEVIRTUAL, "java/lang/StringBuilder", "toString", "()Ljava/lang/String;");
        call(code, 18, INVOKESTATIC, "com/fs/starfarer/api/util/Misc", "ucFirst", DEFICIT_DESC);
        opcode(code, 19, ARETURN);
        return code;
    }

    private static List<AbstractInsnNode> ships(MethodNode method) {
        var code = ops(method);
        check(method.access == ACC_PUBLIC && method.tryCatchBlocks.isEmpty() && code.size() == 593, "apply structure");
        local(code, 451, FLOAD, 14);
        opcode(code, 452, FCONST_1);
        opcode(code, 453, FCMPL);
        branch(code, 454, IFEQ, 469);
        for (int at : List.of(465, 479)) {
            literal(code, at - 6, "combat_fleet_size_mult");
            local(code, at - 4, ALOAD, 0);
            opcode(code, at - 3, ICONST_2);
            call(code, at - 2, INVOKEVIRTUAL, POPULATION, "getModId", "(I)Ljava/lang/String;");
            local(code, at - 1, FLOAD, 14);
            literal(code, at, "ships");
            call(code, at + 1, INVOKESTATIC, POPULATION, "getDeficitText", DEFICIT_DESC);
        }
        String bonus = "com/fs/starfarer/api/combat/StatBonus";
        String mult = "(Ljava/lang/String;FLjava/lang/String;)V";
        call(code, 467, INVOKEVIRTUAL, bonus, "modifyMult", mult);
        branch(code, 468, GOTO, 485);
        literal(code, 481, ENGLISH_TOKEN);
        literal(code, 482, "demand met");
        call(code, 483, INVOKEVIRTUAL, STRING, "replaceAll", "(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;");
        call(code, 484, INVOKEVIRTUAL, bonus, "modifyMultAlways", mult);
        return code;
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
        require(ok, "BaseIndustry shortage RC10: " + message);
    }
}
