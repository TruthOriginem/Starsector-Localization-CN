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
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.LookupSwitchInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.TableSwitchInsnNode;
import org.objectweb.asm.tree.VarInsnNode;

/** RC10 Chinese saves use the localized default itself as the blueprint and refit filter key. */
final class CommonManufacturerDisplayPatch {
    private static final String MID = "shadow/starfarer_obf/";
    static final String HULL = MID + "class_000414";
    static final String WEAPON = MID + "class_000417";
    static final String HULLMOD = MID + "class_000416";
    static final String TOOLTIP = MID + "class_000522";
    private static final String CODEX = CodexHullmodTableDisplayPatch.CALLER;
    private static final String FS = "com/fs/starfarer/";
    private static final String SPEC = FS + "loading/specs/";
    private static final String STRING = "java/lang/String";
    private static final String STR = "Ljava/lang/String;";
    private static final String COLUMN = "tech/manufacturer";
    private static final String LOAD = "(Lcom/fs/starfarer/loading/ResourceLoaderState;)V";
    private static final String SHOW = "(Lcom/fs/starfarer/api/impl/codex/CodexEntryPlugin;"
            + "Lcom/fs/starfarer/codex2/CodexDialog;)V";

    private record Target(String id, String method, String owner, String name, String desc, int count,
                          List<Integer> slots) {
        String mappedDesc() { return CODEX.equals(id) ? CodexHullmodTableDisplayPatch.SHOW_DESC : desc; }
        boolean loader() { return !CODEX.equals(id) && !TOOLTIP.equals(id); }

        boolean matches(String type, String member, String descriptor) {
            return id.equals(type) && method.equals(member) && mappedDesc().equals(descriptor)
                    || owner.equals(type) && name.equals(member) && desc.equals(descriptor);
        }
    }

    private static final List<Target> TARGETS = List.of(
            new Target(HULL, "method_000693", FS + "loading/ShipHullSpreadsheetLoader", "o00000", "()V",
                    722, List.of(89, 95)),
            new Target(WEAPON, "method_000697", FS + "loading/WeaponSpreadsheetLoader", "new", "()V",
                    990, List.of(100, 106)),
            new Target(HULLMOD, "method_000695", FS + "loading/SpecStore", "null", LOAD, 297, List.of(208, 214)),
            new Target(CODEX, CodexHullmodTableDisplayPatch.SHOW, FS + "codex2/CodexDetailPanel", "showDetail", SHOW,
                    4306, List.of(1432, 1929, 2208)),
            new Target(TOOLTIP, "method_000860", FS + "ui/impl/StandardTooltipV2$12", "createImpl", "(Z)V",
                    458, List.of(144)));
    private static final Set<String> RESERVED = Set.of(
            "starfarer_obf.jar#003672", "starfarer_obf.jar#003673", "starfarer_obf.jar#003677",
            "starfarer_obf.jar#003678", "starfarer_obf.jar#003680", "starfarer_obf.jar#003681",
            "starfarer_obf.jar#002419", "starfarer_obf.jar#002428", "starfarer_obf.jar#002431");

    private CommonManufacturerDisplayPatch() {}

    static void checkOrdinaryBinding(String key, String owner, String method, String desc, int ordinal) {
        require(!RESERVED.contains(key) && !method.equals("cn$addBlueprintTag") && !method.equals("cn$createCommonLabel")
                && !method.equals("cn$hullmodCommonLabel"), "reserved manufacturer binding: " + key);
        for (var t : TARGETS) {
            if (t.matches(owner, method, desc)) {
                require(!t.slots.contains(ordinal) && !(t.loader() && ordinal == t.slots.get(0) - 1),
                        "reserved manufacturer operand: " + key + " @" + ordinal);
            }
        }
        // The blueprint rows still use these pairs as resource keys (ui/checkmark).
        if (!"()V".equals(desc)) return;
        int resource = switch (owner) {
            case MID + "class_000070" -> method.equals("method_000148") ? 143 : -1;
            case MID + "hullmodBlueprintRow" -> method.equals("patch_blueprintCreateRow") ? 44 : -1;
            case MID + "class_000068" -> method.equals("patch_blueprintCreateRow") ? 75 : -1;
            case FS + "campaign/command/Oo0O" -> method.equals("createRow") ? 143 : -1;
            case FS + "campaign/command/oOOO" -> method.equals("createRow") ? 44 : -1;
            case FS + "campaign/command/B" -> method.equals("createRow") ? 75 : -1;
            default -> -1;
        };
        require(resource < 0 || ordinal < resource || ordinal > resource + 1, "reserved blueprint resource: " + key);
    }

    static void apply(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        var t = TARGETS.stream().filter(p -> p.id.equals(map.intermediary())).findFirst()
                .orElseThrow(() -> new IllegalArgumentException("unexpected manufacturer class: " + map.intermediary()));
        require(t.owner.equals(map.source()) && t.owner.equals(stock.name) && t.owner.equals(overlay.name)
                && stock.version == overlay.version, "manufacturer owner drift: " + t.id);
        var base = map.method(stock, t.method, t.mappedDesc());
        var target = map.method(overlay, t.method, t.mappedDesc());
        require(t.name.equals(base.name) && t.desc.equals(base.desc), "manufacturer method drift: " + t.owner);
        requireStockShape(base, target, t.count);
        var code = ops(base);
        var out = ops(target);
        // Validate the whole group on both layers before editing any operand. Other string LDCs may be ordinary.
        for (int at : t.slots) {
            var original = t.loader() ? "Common" : "common";
            require(literal(code, at, original) && literal(out, at, original),
                    "manufacturer literal drift: " + t.owner + " @" + at);
        }
        int first = t.slots.get(0);
        if (t.loader()) {
            require(literal(code, first - 1, COLUMN) && literal(out, first - 1, COLUMN),
                    "manufacturer column drift: " + t.owner);
        }
        // requireStockShape compares all non-string operands, including the branches and locals below.
        switch (t.id) {
            case HULL -> loader(code, first, 3, 8, 5, SPEC + "O00o");
            case WEAPON -> loader(code, first, 4, 9, 6, SPEC + "BaseWeaponSpec");
            case HULLMOD -> loader(code, first, 3, 17, 4, SPEC + "P");
            case CODEX -> {
                require(local(code, first - 7, ALOAD, 21) && local(code, t.slots.get(1) - 7, ALOAD, 21)
                        && local(code, t.slots.get(2) - 8, ALOAD, 22)
                        && call(code, t.slots.get(2) - 7, INVOKEINTERFACE, FS + "api/combat/ShipVariantAPI",
                                "getHullSpec", "()Lcom/fs/starfarer/api/combat/ShipHullSpecAPI;"),
                        "Codex manufacturer receiver drift");
                gate(code, first, FS + "api/loading/HullModSpecAPI", 26, false);
                gate(code, t.slots.get(1), FS + "api/loading/WeaponSpecAPI", 24, false);
                gate(code, t.slots.get(2), FS + "api/combat/ShipHullSpecAPI", 26, false);
            }
            case TOOLTIP -> {
                require(local(code, first - 8, ALOAD, 0) && code.get(first - 7) instanceof FieldInsnNode f
                        && f.getOpcode() == GETFIELD && f.owner.equals(t.owner) && f.desc.equals("L" + SPEC + "P;")
                        && f.name.equals("oôõO00"), "tooltip manufacturer receiver drift");
                gate(code, first, SPEC + "P", 11, true);
            }
        }
        for (int at : t.slots) ((LdcInsnNode) out.get(at)).cst = "普通";
    }

    private static void loader(List<AbstractInsnNode> a, int at, int json, int value, int spec, String owner) {
        require(local(a, at - 2, ALOAD, json)
                && call(a, at + 1, INVOKEVIRTUAL, "org/json/JSONObject", "optString", "(" + STR + STR + ")" + STR)
                && local(a, at + 2, ASTORE, value) && local(a, at + 3, ALOAD, value)
                && call(a, at + 4, INVOKEVIRTUAL, STRING, "isEmpty", "()Z") && jump(a, at + 5, IFEQ, at + 8)
                && local(a, at + 7, ASTORE, value) && local(a, at + 8, ALOAD, spec) && local(a, at + 9, ALOAD, value)
                && call(a, at + 10, INVOKEVIRTUAL, owner, "setManufacturer", "(" + STR + ")V")
                && noEntry(a, at - 1, at + 7), "manufacturer fallback drift: " + owner);
    }

    // Only the gates that lowercase the actual manufacturer hide the stock default. Raw comparisons stay intact.
    private static void gate(List<AbstractInsnNode> a, int at, String spec, int value, boolean tooltip) {
        int skip = at + (tooltip ? 8 : 17);
        int para = at + (tooltip ? 6 : 10);
        require(call(a, at - 6, tooltip ? INVOKEVIRTUAL : INVOKEINTERFACE, spec, "getManufacturer", "()" + STR)
                && local(a, at - 5, ASTORE, value) && local(a, at - 4, ALOAD, value)
                && jump(a, at - 3, IFNULL, skip) && local(a, at - 2, ALOAD, value)
                && call(a, at - 1, INVOKEVIRTUAL, STRING, "toLowerCase", "()" + STR)
                && call(a, at + 1, INVOKEVIRTUAL, STRING, "equals", "(Ljava/lang/Object;)Z")
                && jump(a, at + 2, IFNE, skip) && local(a, at + 3, ALOAD, 0)
                && (tooltip || codexText(a, at)) && local(a, para - 2, ALOAD, value)
                && local(a, para - 1, FLOAD, tooltip ? 9 : 17)
                && call(a, para, INVOKESTATIC, FS + "api/util/Misc", "addDesignTypePara",
                        "(Lcom/fs/starfarer/api/ui/TooltipMakerAPI;" + STR + "F)Lcom/fs/starfarer/api/ui/LabelAPI;")
                && a.get(para + 1).getOpcode() == POP && noEntry(a, at - 6, para),
                "manufacturer hiding predicate drift: " + spec + " @" + at);
    }

    private static boolean codexText(List<AbstractInsnNode> a, int at) {
        var type = FS + "ui/impl/StandardTooltipV2Expandable";
        for (int offset : List.of(4, 7)) {
            if (!(a.get(at + offset) instanceof FieldInsnNode f && f.getOpcode() == GETFIELD
                    && f.owner.equals(FS + "codex2/CodexDetailPanel") && f.name.equals("mainText")
                    && f.desc.equals("L" + type + ";"))) return false;
        }
        return call(a, at + 5, INVOKEVIRTUAL, type, "setParaFontDefault", "()V") && local(a, at + 6, ALOAD, 0);
    }

    private static boolean noEntry(List<AbstractInsnNode> a, int start, int end) {
        var block = a.subList(start, end + 1);
        for (var op : a) {
            if (op instanceof JumpInsnNode j && block.contains(next(j.label))) return false;
            if (op instanceof TableSwitchInsnNode t && (block.contains(next(t.dflt))
                    || t.labels.stream().anyMatch(l -> block.contains(next(l))))) return false;
            if (op instanceof LookupSwitchInsnNode s && (block.contains(next(s.dflt))
                    || s.labels.stream().anyMatch(l -> block.contains(next(l))))) return false;
        }
        return true;
    }

    private static AbstractInsnNode next(AbstractInsnNode n) {
        while (n != null && n.getOpcode() < 0) n = n.getNext();
        return n;
    }

    private static boolean jump(List<AbstractInsnNode> a, int i, int opcode, int dest) {
        return a.get(i) instanceof JumpInsnNode j && j.getOpcode() == opcode && next(j.label) == a.get(dest);
    }

    private static boolean literal(List<AbstractInsnNode> a, int i, String text) {
        return a.get(i) instanceof LdcInsnNode l && text.equals(l.cst);
    }

    private static boolean local(List<AbstractInsnNode> a, int i, int opcode, int slot) {
        return a.get(i) instanceof VarInsnNode v && v.getOpcode() == opcode && v.var == slot;
    }

    private static boolean call(List<AbstractInsnNode> a, int i, int opcode, String owner, String name, String desc) {
        return a.get(i) instanceof MethodInsnNode m && m.getOpcode() == opcode && m.itf == (opcode == INVOKEINTERFACE)
                && m.owner.equals(owner) && m.name.equals(name) && m.desc.equals(desc);
    }
}
