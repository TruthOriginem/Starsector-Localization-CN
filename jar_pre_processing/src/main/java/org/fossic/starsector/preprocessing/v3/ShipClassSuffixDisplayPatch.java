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
import org.objectweb.asm.tree.LabelNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.VarInsnNode;

/**
 * RC10-only display ASM for ship class-suffix control sites in:
 * - {@code Oo0O#createRow()} (OBF#000712 / OBF#000713)
 * - {@code StandardTooltipV2$1#beforeShown()} (OBF#004673..004676)
 *
 * Only regex and replacement literals change. RC10 uses a dash for single-token hull names
 * and a space for multi-word hull names. The following variant text is not part of the match.
 */
final class ShipClassSuffixDisplayPatch {
    static final String PRODUCTION_OWNER = "shadow/starfarer_obf/class_000070";
    static final String PRODUCTION_SOURCE = "com/fs/starfarer/campaign/command/Oo0O";
    static final String PRODUCTION_METHOD = "method_000148";
    static final String PRODUCTION_SOURCE_METHOD = "createRow";
    static final String PRODUCTION_DESC = "()V";
    static final int PRODUCTION_OPS = 354;

    static final String TOOLTIP_OWNER = "shadow/starfarer_obf/class_000521";
    static final String TOOLTIP_SOURCE = "com/fs/starfarer/ui/impl/StandardTooltipV2$1";
    static final String TOOLTIP_METHOD = "method_000859";
    static final String TOOLTIP_SOURCE_METHOD = "beforeShown";
    static final String TOOLTIP_DESC = "()V";
    static final int TOOLTIP_OPS = 1232;

    static final String PRODUCTION_HELPER = "cn$normalizeProductionClass";
    static final String TOOLTIP_SPACE_HELPER = "cn$replaceSpaceClassSuffix";
    static final String TOOLTIP_DASH_HELPER = "cn$replaceDashClassSuffix";
    static final String TOOLTIP_CORE_HELPER = "cn$replaceTooltipClassSuffix";

    private static final String STRING = "java/lang/String";
    private static final String HULL_SPEC_OBF = "com/fs/starfarer/loading/specs/O00o";
    private static final String VARIANT_OBF = "com/fs/starfarer/loading/specs/HullVariantSpec";
    private static final String MEMBER_OBF = "com/fs/starfarer/campaign/fleet/FleetMember";

    static final String PRODUCTION_SUFFIX = "\\A(\\S+?)-(class|级)(?= )";
    static final String PRODUCTION_REPLACEMENT = "$1 $2";

    // The space pass runs first. Skip a dash title even when its variant contains " class" or " 级".
    // After a space match the dash pass cannot cross the first space into the variant.
    private static final String TITLE_MARKER = "(?:class|级)(?= |\\z)";
    static final String SPACE_SUFFIX = "\\A(?!\\S+-" + TITLE_MARKER + ")(.+?) " + TITLE_MARKER;
    static final String DASH_SUFFIX = "\\A(\\S+?)-" + TITLE_MARKER;
    static final String TITLE_REPLACEMENT = "$1,";

    private static final Set<String> RESERVED_KEYS = Set.of(
            "starfarer_obf.jar#000712",
            "starfarer_obf.jar#000713",
            "starfarer_obf.jar#004673",
            "starfarer_obf.jar#004674",
            "starfarer_obf.jar#004675",
            "starfarer_obf.jar#004676");
    private static final Set<Integer> PRODUCTION_CONTROL_ORDINALS = Set.of(14, 15);
    private static final Set<Integer> TOOLTIP_CONTROL_ORDINALS = Set.of(77, 78, 82, 83, 129, 130, 134, 135);
    // Reject stale injected methods and bindings. No helpers are emitted.
    private static final List<String> TOOLTIP_INJECTED =
            List.of(TOOLTIP_SPACE_HELPER, TOOLTIP_DASH_HELPER, TOOLTIP_CORE_HELPER);

    private record TooltipSite(int start, int localVar) {}
    private static final List<TooltipSite> TOOLTIP_SITES = List.of(
            new TooltipSite(71, 8),
            new TooltipSite(123, 9));

    private ShipClassSuffixDisplayPatch() {}

    static void checkOrdinaryBinding(String key, String owner, String method, String desc, int ordinal) {
        check(!RESERVED_KEYS.contains(key), "reserved class-suffix control key: " + key);
        if (PRODUCTION_OWNER.equals(owner) || PRODUCTION_SOURCE.equals(owner))
            check(!PRODUCTION_HELPER.equals(method), "reserved production helper: " + key);
        if (TOOLTIP_OWNER.equals(owner) || TOOLTIP_SOURCE.equals(owner))
            check(!TOOLTIP_INJECTED.contains(method), "reserved tooltip helper: " + key);
        boolean isProduction = (PRODUCTION_OWNER.equals(owner) || PRODUCTION_SOURCE.equals(owner))
                && (PRODUCTION_METHOD.equals(method) || PRODUCTION_SOURCE_METHOD.equals(method))
                && PRODUCTION_DESC.equals(desc)
                && PRODUCTION_CONTROL_ORDINALS.contains(ordinal);
        check(!isProduction, "reserved production class-suffix control site: " + key + " @" + ordinal);
        boolean isTooltip = (TOOLTIP_OWNER.equals(owner) || TOOLTIP_SOURCE.equals(owner))
                && (TOOLTIP_METHOD.equals(method) || TOOLTIP_SOURCE_METHOD.equals(method))
                && TOOLTIP_DESC.equals(desc)
                && TOOLTIP_CONTROL_ORDINALS.contains(ordinal);
        check(!isTooltip, "reserved tooltip class-suffix control site: " + key + " @" + ordinal);
    }

    static void applyProductionRow(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        check(PRODUCTION_OWNER.equals(map.intermediary())
                && PRODUCTION_SOURCE.equals(map.source())
                && PRODUCTION_SOURCE.equals(stock.name)
                && PRODUCTION_SOURCE.equals(overlay.name)
                && stock.version == overlay.version, "production owner identity");
        check(overlay.methods.stream().noneMatch(m -> PRODUCTION_HELPER.equals(m.name))
                && overlay.fields.stream().noneMatch(f -> PRODUCTION_HELPER.equals(f.name)),
                "production patch already applied");

        var original = map.method(stock, PRODUCTION_METHOD, PRODUCTION_DESC);
        var target = map.method(overlay, PRODUCTION_METHOD, PRODUCTION_DESC);
        requireStockShape(original, target, PRODUCTION_OPS);

        verifyProductionMethod(original);
        verifyProductionMethod(target);
        var code = ops(target);
        ((LdcInsnNode) code.get(14)).cst = PRODUCTION_SUFFIX;
        ((LdcInsnNode) code.get(15)).cst = PRODUCTION_REPLACEMENT;
    }

    static void applyTooltipTitle(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        check(TOOLTIP_OWNER.equals(map.intermediary())
                && TOOLTIP_SOURCE.equals(map.source())
                && TOOLTIP_SOURCE.equals(stock.name)
                && TOOLTIP_SOURCE.equals(overlay.name)
                && stock.version == overlay.version, "tooltip owner identity");
        check(overlay.methods.stream().noneMatch(m -> TOOLTIP_INJECTED.contains(m.name))
                && overlay.fields.stream().noneMatch(f -> TOOLTIP_INJECTED.contains(f.name)),
                "tooltip patch already applied");

        var original = map.method(stock, TOOLTIP_METHOD, TOOLTIP_DESC);
        var target = map.method(overlay, TOOLTIP_METHOD, TOOLTIP_DESC);
        requireStockShape(original, target, TOOLTIP_OPS);

        verifyTooltipMethod(original);
        verifyTooltipMethod(target);
        var code = ops(target);
        for (var site : TOOLTIP_SITES) {
            int at = site.start() + 6;
            ((LdcInsnNode) code.get(at)).cst = SPACE_SUFFIX;
            ((LdcInsnNode) code.get(at + 1)).cst = TITLE_REPLACEMENT;
            ((LdcInsnNode) code.get(at + 5)).cst = DASH_SUFFIX;
            ((LdcInsnNode) code.get(at + 6)).cst = TITLE_REPLACEMENT;
        }
    }

    private static void verifyProductionMethod(MethodNode method) {
        check(PRODUCTION_SOURCE_METHOD.equals(method.name) && PRODUCTION_DESC.equals(method.desc)
                && (method.access & (ACC_STATIC | ACC_ABSTRACT | ACC_NATIVE)) == 0
                && method.tryCatchBlocks.isEmpty(), "production method signature");
        var code = ops(method);
        check(code.size() == PRODUCTION_OPS, "production instruction count");

        local(code, 9, ALOAD, 0);
        var specField = fieldType(code, 10, GETFIELD, PRODUCTION_SOURCE, "L" + HULL_SPEC_OBF + ";");
        call(code, 11, INVOKEVIRTUAL, HULL_SPEC_OBF, "getNameWithDesignationWithDashClass", "()Ljava/lang/String;");
        local(code, 12, ASTORE, 4);
        local(code, 13, ALOAD, 4);
        literal(code, 14, "-class");
        literal(code, 15, " class");
        call(code, 16, INVOKEVIRTUAL, STRING, "replaceFirst",
                "(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;");
        local(code, 17, ASTORE, 4);
        local(code, 18, ALOAD, 0);
        sameField(code, 19, specField);
        call(code, 20, INVOKEVIRTUAL, HULL_SPEC_OBF, "hasHullName", "()Z");
        opcode(code, 21, IFEQ);
        local(code, 22, ALOAD, 0);
        sameField(code, 23, specField);
        call(code, 24, INVOKEVIRTUAL, HULL_SPEC_OBF, "hasDesignation", "()Z");
        opcode(code, 25, IFEQ);

        for (int ord : List.of(70, 77, 85, 93, 101)) {
            check(code.get(ord) instanceof LdcInsnNode l && l.cst instanceof String,
                    "production downstream literal @" + ord);
        }
        guardNoInteriorControlFlow(code, 14, 16);
    }

    private static void verifyTooltipMethod(MethodNode method) {
        check(TOOLTIP_SOURCE_METHOD.equals(method.name) && TOOLTIP_DESC.equals(method.desc)
                && (method.access & (ACC_STATIC | ACC_ABSTRACT | ACC_NATIVE)) == 0
                && method.tryCatchBlocks.isEmpty(), "tooltip method signature");
        var code = ops(method);
        check(code.size() == TOOLTIP_OPS, "tooltip instruction count");

        FieldInsnNode memberField = null;
        for (var site : TOOLTIP_SITES) {
            int s = site.start();
            int v = site.localVar();
            local(code, s, ALOAD, 0);
            var f = fieldType(code, s + 1, GETFIELD, TOOLTIP_SOURCE, "L" + MEMBER_OBF + ";");
            if (memberField == null) memberField = f;
            else check(memberField.name.equals(f.name), "tooltip member field mismatch @" + s);
            call(code, s + 2, INVOKEVIRTUAL, MEMBER_OBF, "getVariant", "()L" + VARIANT_OBF + ";");
            call(code, s + 3, INVOKEVIRTUAL, VARIANT_OBF, "getFullDesignationWithHullNameForShip",
                    "()Ljava/lang/String;");
            local(code, s + 4, ASTORE, v);
            local(code, s + 5, ALOAD, v);
            literal(code, s + 6, " class");
            literal(code, s + 7, ",");
            call(code, s + 8, INVOKEVIRTUAL, STRING, "replaceFirst",
                    "(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;");
            local(code, s + 9, ASTORE, v);
            local(code, s + 10, ALOAD, v);
            literal(code, s + 11, "-class");
            literal(code, s + 12, ",");
            call(code, s + 13, INVOKEVIRTUAL, STRING, "replaceFirst",
                    "(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;");
            local(code, s + 14, ASTORE, v);
            guardNoInteriorControlFlow(code, s + 5, s + 14);
        }
    }

    static void guardNoInteriorControlFlow(List<AbstractInsnNode> code, int from, int to) {
        for (var n = code.get(from).getNext(); n != code.get(to); n = n.getNext()) {
            check(!(n instanceof FrameNode || n instanceof LabelNode),
                    "unexpected frame/label inside control window @" + from + ".." + to);
        }
    }

    private static void opcode(List<AbstractInsnNode> code, int i, int op) {
        check(code.get(i).getOpcode() == op, "opcode @" + i);
    }

    static void local(List<AbstractInsnNode> code, int i, int op, int var) {
        check(code.get(i) instanceof VarInsnNode v && v.getOpcode() == op && v.var == var, "local @" + i);
    }

    static void literal(List<AbstractInsnNode> code, int i, String value) {
        check(code.get(i) instanceof LdcInsnNode l && value.equals(l.cst), "literal @" + i);
    }

    private static FieldInsnNode fieldType(List<AbstractInsnNode> code, int i, int op, String owner, String desc) {
        check(code.get(i) instanceof FieldInsnNode f && f.getOpcode() == op
                && owner.equals(f.owner) && desc.equals(f.desc), "field @" + i);
        return (FieldInsnNode) code.get(i);
    }

    private static void sameField(List<AbstractInsnNode> code, int i, FieldInsnNode expected) {
        check(code.get(i) instanceof FieldInsnNode f && f.getOpcode() == expected.getOpcode()
                && expected.owner.equals(f.owner) && expected.name.equals(f.name) && expected.desc.equals(f.desc),
                "field mismatch @" + i);
    }

    static void call(List<AbstractInsnNode> code, int i, int op, String owner, String name, String desc) {
        check(code.get(i) instanceof MethodInsnNode m && m.getOpcode() == op
                && m.itf == (op == INVOKEINTERFACE)
                && owner.equals(m.owner) && name.equals(m.name) && desc.equals(m.desc), "call @" + i + " " + name);
    }

    private static void check(boolean ok, String message) {
        require(ok, "ship class-suffix RC10: " + message);
    }
}
