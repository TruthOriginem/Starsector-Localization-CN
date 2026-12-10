package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.require;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.requireStockShape;
import static org.objectweb.asm.Opcodes.*;

import java.util.ArrayList;
import java.util.List;
import org.objectweb.asm.tree.*;

/** RC9 refit hullmod design-type column. Manufacturer data and tag IDs remain stock. */
final class HullmodCommonDisplayPatch {
    static final String OWNER = "shadow/starfarer_obf/hullmodCommonRow";
    static final String ROW = "patch_hullmodCommonCreateRow";
    static final String PICKER = "shadow/starfarer_obf/class_000343";
    static final String UPDATE = "patch_hullmodCommonUpdateTable";
    static final String LOADER = "shadow/starfarer_obf/class_000416";
    static final String LOAD = "method_000695";
    static final String LOAD_DESC = "(Lcom/fs/starfarer/loading/ResourceLoaderState;)V";
    static final String CODEX = CodexHullmodTableDisplayPatch.CALLER;
    private static final String CODEX_METHOD = CodexHullmodTableDisplayPatch.SHOW;
    private static final String CODEX_DESC = CodexHullmodTableDisplayPatch.SHOW_DESC;
    private static final String CODEX_KEY = "starfarer_obf.jar#002419";
    private static final int CODEX_PREDICATE = 1432;
    static final String HELPER = "cn$hullmodCommonLabel";
    private static final String COMMON = "Common";
    private static final String SPEC = "com/fs/starfarer/loading/specs/public";
    private static final String COLUMN = "com/fs/starfarer/ui/z";
    private static final String LABEL = "com/fs/starfarer/ui/oO0o";
    private static final String WIDTH = "com/fs/starfarer/util/while";
    private static final String MISC = "com/fs/starfarer/api/util/Misc";
    private static final String STRING = "java/lang/String";
    private static final String STR = "Ljava/lang/String;";
    private static final String COLOR = "Ljava/awt/Color;";
    private static final String TEXT = "()" + STR;
    static final String HELPER_DESC = "(" + STR + ")" + STR;
    private static final String COLUMN_DESC = "(I)L" + COLUMN + ";";
    private static final String COLOR_DESC = "(" + STR + ")" + COLOR;
    private static final String CREATE_LABEL = "(" + STR + COLOR + ")L" + LABEL + ";";

    private HullmodCommonDisplayPatch() {}

    /** Read-only: the original filtered row still comes from the mapped refit picker. */
    static void checkPicker(DisplayShadowMain.ResolvedClass row, ClassNode stock, ClassNode overlay) {
        check(OWNER.equals(row.intermediary()), "row mapping for refit picker");
        var picker = new DisplayShadowMain.Symbols(row.tree(), row.mid()).owner(PICKER);
        owner(picker, PICKER, stock, overlay);
        var base = picker.method(stock, UPDATE, "()V");
        var target = picker.method(overlay, UPDATE, "()V");
        requireStockShape(base, target, 250);
        var code = ops(base);
        check(call(code.get(190), INVOKEVIRTUAL, picker.source(), "hullmodMatchesFilters",
                        "(L" + SPEC + ";Lcom/fs/starfarer/combat/entities/Ship;)Z")
                && jumpsTo(code, 191, IFNE, 193) && jumpsTo(code, 192, GOTO, 230)
                && code.get(193) instanceof TypeInsnNode type && type.getOpcode() == NEW && row.source().equals(type.desc)
                && code.get(194).getOpcode() == DUP && variable(code, 197, ALOAD, 4) && variable(code, 198, ALOAD, 0)
                && call(code.get(199), INVOKESPECIAL, row.source(), "<init>",
                        "(Lcom/fs/starfarer/campaign/ui/Y;L" + SPEC + ";L" + picker.source() + ";)V")
                && variable(code, 200, ASTORE, 6) && variable(code, 203, ALOAD, 6)
                && call(code.get(204), INVOKEVIRTUAL, "com/fs/starfarer/campaign/ui/UITable", "addRow",
                        "(Lcom/fs/starfarer/campaign/ui/new;)V"), "refit picker filter → construct → add row");
    }

    /** Read-only: a pre- or post-ordinary overlay must retain both stock fallback literals. */
    static void checkDefaults(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        owner(map, LOADER, stock, overlay);
        var base = map.method(stock, LOAD, LOAD_DESC);
        var target = map.method(overlay, LOAD, LOAD_DESC);
        requireStockShape(base, target, 297);
        var code = ops(base);
        check(variable(code, 206, ALOAD, 3) && literal(code, 207, "tech/manufacturer")
                && call(code.get(209), INVOKEVIRTUAL, "org/json/JSONObject", "optString", "(" + STR + STR + ")" + STR)
                && variable(code, 210, ASTORE, 17) && variable(code, 211, ALOAD, 17)
                && call(code.get(212), INVOKEVIRTUAL, STRING, "isEmpty", "()Z") && jumpsTo(code, 213, IFEQ, 216)
                && variable(code, 215, ASTORE, 17) && variable(code, 216, ALOAD, 4) && variable(code, 217, ALOAD, 17)
                && call(code.get(218), INVOKEVIRTUAL, SPEC, "setManufacturer", "(" + STR + ")V"),
                "manufacturer fallback branch drift");
        for (var method : List.of(base, target)) {
            var body = ops(method);
            check(literal(body, 207, "tech/manufacturer") && literal(body, 208, COMMON) && literal(body, 214, COMMON),
                    "#003677/#003678 must remain original runtime defaults");
        }
    }

    /** Read-only: protect the hullmod gate only, independently of the table/display edits in showDetail. */
    static void checkCodexPredicate(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        owner(map, CODEX, stock, overlay);
        for (var node : List.of(stock, overlay)) {
            var code = ops(map.method(node, CODEX_METHOD, CODEX_DESC));
            int skip = 1449;
            check(code.size() > skip, "#002419 Codex hullmod gate missing");
            var tooltip = "com/fs/starfarer/ui/impl/StandardTooltipV2Expandable";
            var text = field(code.get(1436), GETFIELD, node.name, "L" + tooltip + ";");
            check(variable(code, 1425, ALOAD, 21)
                    && call(code.get(1426), INVOKEINTERFACE, "com/fs/starfarer/api/loading/HullModSpecAPI",
                            "getManufacturer", TEXT)
                    && variable(code, 1427, ASTORE, 26) && variable(code, 1428, ALOAD, 26)
                    && jumpsTo(code, 1429, IFNULL, skip) && variable(code, 1430, ALOAD, 26)
                    && call(code.get(1431), INVOKEVIRTUAL, STRING, "toLowerCase", TEXT)
                    && literal(code, CODEX_PREDICATE, "common")
                    && call(code.get(1433), INVOKEVIRTUAL, STRING, "equals", "(Ljava/lang/Object;)Z")
                    && jumpsTo(code, 1434, IFNE, skip), "#002419 Codex hullmod manufacturer/common predicate drift");
            check(variable(code, 1435, ALOAD, 0) && "mainText".equals(text)
                    && call(code.get(1437), INVOKEVIRTUAL, tooltip, "setParaFontDefault", "()V")
                    && variable(code, 1438, ALOAD, 0) && text.equals(field(code.get(1439), GETFIELD, node.name, "L" + tooltip + ";"))
                    && variable(code, 1440, ALOAD, 26) && variable(code, 1441, FLOAD, 17)
                    && call(code.get(1442), INVOKESTATIC, MISC, "addDesignTypePara",
                            "(Lcom/fs/starfarer/api/ui/TooltipMakerAPI;" + STR + "F)Lcom/fs/starfarer/api/ui/LabelAPI;")
                    && code.stream().noneMatch(n -> targetsInside(code, n, 1426, 1442)),
                    "#002419 Codex hullmod design row display/entry drift");
        }
    }

    static void checkOrdinaryBinding(String key, String owner, String method, String desc, int ordinal) {
        check(!"starfarer_obf.jar#003677".equals(key) && !"starfarer_obf.jar#003678".equals(key)
                && !(LOADER.equals(owner) && LOAD.equals(method) && LOAD_DESC.equals(desc)
                        && (ordinal == 208 || ordinal == 214)), "reserved stock manufacturer default: " + key);
        check(!CODEX_KEY.equals(key) && !(CODEX.equals(owner) && CODEX_METHOD.equals(method)
                && CODEX_DESC.equals(desc) && ordinal == CODEX_PREDICATE), "reserved Codex hullmod predicate: " + key);
    }

    static void apply(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        owner(map, OWNER, stock, overlay);
        check(!collides(stock) && !collides(overlay), "display helper collision");
        var picker = new DisplayShadowMain.Symbols(map.tree(), map.mid()).owner(PICKER).source();
        var base = map.method(stock, ROW, "()V");
        var target = map.method(overlay, ROW, "()V");
        requireStockShape(base, target, 316);
        var a = ops(base);
        var b = ops(target);
        check((base.access & ACC_STATIC) == 0 && base.tryCatchBlocks.isEmpty(), "row access/handlers");
        check(localUses(a, 6).equals(List.of(45, 54, 56, 69)) && localUses(a, 9).equals(List.of(75, 86, 194, 242)),
                "type string/label local escapes");
        check(a.stream().filter(n -> call(n, INVOKEVIRTUAL, SPEC, "getManufacturer", TEXT)).toList()
                .equals(List.of(a.get(44), a.get(72), a.get(83))), "manufacturer getter count/order");
        var row = overlay.name;
        var specField = field(a.get(43), GETFIELD, row, "L" + SPEC + ";");
        var pickerField = field(a.get(77), GETFIELD, row, "L" + picker + ";");
        check(specField != null && pickerField != null && variable(a, 42, ALOAD, 0) && variable(a, 45, ASTORE, 6)
                && column(a, 47, row) && call(a.get(50), INVOKEVIRTUAL, COLUMN, "getWidth", "()F")
                && call(a.get(51), INVOKESTATIC, WIDTH, "Object", "(" + STR + "F)L" + WIDTH + ";")
                && variable(a, 52, ASTORE, 5) && variable(a, 53, ALOAD, 5) && variable(a, 54, ALOAD, 6)
                && call(a.get(55), INVOKEVIRTUAL, WIDTH, "o00000", HELPER_DESC) && variable(a, 56, ASTORE, 6)
                && variable(a, 69, ALOAD, 6), "manufacturer display/width path");
        check(colorLabel(a, 70, row, specField) && variable(a, 76, ALOAD, 0)
                && call(a.get(78), INVOKEVIRTUAL, picker, "isRepairDmodsMode", "()Z")
                && jumpsTo(a, 79, IFEQ, 87) && literal(a, 80, "---") && literal(b, 80, "---")
                && colorLabel(a, 81, row, specField), "raw color and repair-mode label");
        check(variable(a, 193, ALOAD, 0) && variable(a, 194, ALOAD, 9)
                && call(a.get(195), INVOKEVIRTUAL, row, "addGlowingLabel", "(L" + LABEL + ";)V")
                && column(a, 239, row) && variable(a, 242, ALOAD, 9)
                && call(a.get(243), INVOKEVIRTUAL, COLUMN, "add", "(Lcom/fs/starfarer/ui/c;)Lcom/fs/starfarer/ui/M;"),
                "label rendering and attachment to the design-type column");
        check(a.subList(42, 79).stream().noneMatch(HullmodCommonDisplayPatch::branches)
                && a.stream().filter(HullmodCommonDisplayPatch::branches).noneMatch(n -> targetsInside(a, n, 43, 86)),
                "unexpected edge through the manufacturer and label operands");

        // The first getter's result is only the text. All existing frames/max values are retained.
        target.instructions.insert(b.get(44), new MethodInsnNode(INVOKESTATIC, row, HELPER, HELPER_DESC, false));
        overlay.methods.add(labelMethod());
    }

    static MethodNode labelMethod() {
        var method = new MethodNode(ACC_PRIVATE | ACC_STATIC | ACC_SYNTHETIC, HELPER, HELPER_DESC, null, null);
        var unchanged = new LabelNode();
        var code = method.instructions;
        code.add(new LdcInsnNode(COMMON));
        code.add(new VarInsnNode(ALOAD, 0));
        code.add(new MethodInsnNode(INVOKEVIRTUAL, STRING, "equals", "(Ljava/lang/Object;)Z", false));
        code.add(new JumpInsnNode(IFEQ, unchanged));
        code.add(new LdcInsnNode("普通"));
        code.add(new InsnNode(ARETURN));
        code.add(unchanged);
        code.add(new FrameNode(F_SAME, 0, null, 0, null));
        code.add(new VarInsnNode(ALOAD, 0));
        code.add(new InsnNode(ARETURN));
        method.maxStack = 2;
        method.maxLocals = 1;
        return method;
    }

    private static void owner(DisplayShadowMain.ResolvedClass map, String stable, ClassNode stock, ClassNode overlay) {
        check(stable.equals(map.intermediary()) && map.source().equals(stock.name)
                && stock.name.equals(overlay.name) && stock.version == overlay.version, "owner identity: " + stable);
    }

    private static boolean collides(ClassNode node) {
        return node.fields.stream().anyMatch(f -> HELPER.equals(f.name))
                || node.methods.stream().anyMatch(m -> HELPER.equals(m.name));
    }

    private static boolean colorLabel(List<AbstractInsnNode> code, int at, String row, String specField) {
        return variable(code, at, ALOAD, 0) && specField.equals(field(code.get(at + 1), GETFIELD, row, "L" + SPEC + ";"))
                && call(code.get(at + 2), INVOKEVIRTUAL, SPEC, "getManufacturer", TEXT)
                && call(code.get(at + 3), INVOKESTATIC, MISC, "getDesignTypeColorDim", COLOR_DESC)
                && call(code.get(at + 4), INVOKESTATIC, LABEL, "create", CREATE_LABEL)
                && variable(code, at + 5, ASTORE, 9);
    }

    private static boolean column(List<AbstractInsnNode> code, int at, String row) {
        return variable(code, at, ALOAD, 0) && code.get(at + 1).getOpcode() == ICONST_1
                && call(code.get(at + 2), INVOKEVIRTUAL, row, "getCol", COLUMN_DESC);
    }

    private static List<Integer> localUses(List<AbstractInsnNode> code, int slot) {
        var result = new ArrayList<Integer>();
        for (int i = 0; i < code.size(); i++) {
            var n = code.get(i);
            if (n instanceof VarInsnNode v && (v.var == slot || v.var == slot - 1 && wide(v.getOpcode()))
                    || n instanceof IincInsnNode inc && inc.var == slot) result.add(i);
        }
        return result;
    }

    private static boolean wide(int opcode) {
        return opcode == LLOAD || opcode == DLOAD || opcode == LSTORE || opcode == DSTORE;
    }

    private static boolean branches(AbstractInsnNode n) {
        return n instanceof JumpInsnNode || n instanceof TableSwitchInsnNode || n instanceof LookupSwitchInsnNode
                || n.getOpcode() == ATHROW || n.getOpcode() >= IRETURN && n.getOpcode() <= RETURN;
    }

    private static boolean targetsInside(List<AbstractInsnNode> code, AbstractInsnNode n, int first, int last) {
        if (n instanceof JumpInsnNode j) return inside(code, j.label, first, last);
        if (n instanceof TableSwitchInsnNode t) {
            return inside(code, t.dflt, first, last) || t.labels.stream().anyMatch(l -> inside(code, l, first, last));
        }
        if (n instanceof LookupSwitchInsnNode t) {
            return inside(code, t.dflt, first, last) || t.labels.stream().anyMatch(l -> inside(code, l, first, last));
        }
        return false;
    }

    private static boolean inside(List<AbstractInsnNode> code, LabelNode label, int first, int last) {
        return code.subList(first, last + 1).contains(executable(label));
    }

    private static AbstractInsnNode executable(AbstractInsnNode node) {
        while (node != null && node.getOpcode() < 0) node = node.getNext();
        return node;
    }

    private static boolean jumpsTo(List<AbstractInsnNode> code, int at, int opcode, int dest) {
        return code.get(at) instanceof JumpInsnNode j && j.getOpcode() == opcode && executable(j.label) == code.get(dest);
    }

    private static boolean variable(List<AbstractInsnNode> code, int at, int opcode, int slot) {
        return code.get(at) instanceof VarInsnNode v && v.getOpcode() == opcode && v.var == slot;
    }

    private static boolean literal(List<AbstractInsnNode> code, int at, String text) {
        return code.get(at) instanceof LdcInsnNode l && text.equals(l.cst);
    }

    private static String field(AbstractInsnNode n, int opcode, String owner, String desc) {
        return n instanceof FieldInsnNode f && f.getOpcode() == opcode && owner.equals(f.owner) && desc.equals(f.desc)
                ? f.name : null;
    }

    private static boolean call(AbstractInsnNode n, int opcode, String owner, String name, String desc) {
        return n instanceof MethodInsnNode m && m.getOpcode() == opcode && m.itf == (opcode == INVOKEINTERFACE)
                && owner.equals(m.owner) && name.equals(m.name) && desc.equals(m.desc);
    }

    private static void check(boolean condition, String message) {
        require(condition, "Hullmod Common RC9: " + message);
    }
}
