package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.require;
import static org.objectweb.asm.Opcodes.*;

import java.util.List;
import java.util.Map;
import java.util.Set;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.VarInsnNode;

/** RC10: derive both unbound key names and both exact comparisons from the null-binding label. */
final class KeyboardNameDisplayPatch {
    static final String KEYBOARD_PACKAGE = "com/fs/starfarer/title/OoOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOO/";
    static final String PANEL = KEYBOARD_PACKAGE + "C";
    static final String KEYS = KEYBOARD_PACKAGE + "oOOO";
    static final String MANAGER = KEYBOARD_PACKAGE + "B";
    static final String BINDING = MANAGER + "$Oo";
    static final String ACTION = MANAGER + "$oo";
    static final String GET_NAME_DESC = "(L" + BINDING + ";)Ljava/lang/String;";
    static final String ACTION_DESC = "(L" + ACTION + ";)Ljava/lang/String;";
    static final String KEY_DESC = "(I)Ljava/lang/String;";
    private static final String PANEL_MID = "shadow/starfarer_obf/class_000447";
    private static final String KEYS_MID = "shadow/starfarer_obf/class_000454";
    private static final String MANAGER_MID = "shadow/starfarer_obf/class_000605";
    private static final String ACTION_DESC_MID = "(Lshadow/starfarer_obf/class_000453;)Ljava/lang/String;";
    private static final String CODEX_FALLBACK = "starfarer_obf.jar#005233";
    private static final int FALLBACK_AT = 26;
    private static final String NONE = "<none>";
    static final String SOURCE = "starfarer_obf.jar#003828";
    private static final Set<Integer> KEY_LABELS = Set.of(43, 85, 88, 100, 117, 120, 123, 126, 129);
    private static final Set<String> RESERVED = Set.of("starfarer_obf.jar#003865", "starfarer_obf.jar#003866",
            "starfarer_obf.jar#004003", "starfarer_obf.jar#004004");

    private KeyboardNameDisplayPatch() {}

    // Called for both Tiny and resolved identities. No control site accepts an ordinary alias.
    static void checkOrdinaryBinding(String key, String owner, String method, String desc, int ordinal) {
        check(key != null && owner != null && method != null && desc != null, "null binding argument");
        check(!RESERVED.contains(key), "internal control key " + key);
        boolean panel = PANEL.equals(owner) && "getName".equals(method) && GET_NAME_DESC.equals(desc)
                || PANEL_MID.equals(owner) && "method_000746".equals(method);
        check(SOURCE.equals(key) == panel && (!panel || ordinal == 2), "null-binding source " + key);
        boolean action = MANAGER.equals(owner) && "Ô00000".equals(method) && ACTION_DESC.equals(desc)
                || MANAGER_MID.equals(owner) && "review_site_005233".equals(method) && ACTION_DESC_MID.equals(desc);
        check(CODEX_FALLBACK.equals(key) == action && (!action || ordinal == FALLBACK_AT), "Codex fallback " + key);
        check(!(MANAGER.equals(owner) && "o00000".equals(method) && GET_NAME_DESC.equals(desc)), "manager control " + key);
        if (KEYS.equals(owner) || KEYS_MID.equals(owner)) {
            String init = KEYS.equals(owner) ? "o00000" : "method_000760";
            check(init.equals(method) && "()V".equals(desc) && KEY_LABELS.contains(ordinal), "key control " + key);
        }
    }

    record DerivedWrite(String owner, String method, String desc, int ordinal, String translated) {
        String key() { return SOURCE; }
        String expected() { return NONE; }
    }

    static List<DerivedWrite> derivedWrites(OrdinaryShadowMain.LiteralChange source) {
        if (source == null) return List.of(); // No ordinary rewrite: all five literals stay English.
        String text = source.translated();
        // Brackets distinguish the sentinel from LWJGL KEY_* names, unknown_N and modifier prefixes.
        check(NONE.equals(source.expected()) && text != null && !NONE.equals(text)
                && text.matches("<[^<>\\r\\n]+>") && text.substring(1, text.length() - 1).codePoints()
                        .anyMatch(c -> !Character.isWhitespace(c) && !Character.isSpaceChar(c)), "invalid " + SOURCE);
        return List.of(new DerivedWrite(KEYS, "Ò00000", KEY_DESC, 13, text),
                new DerivedWrite(KEYS, "Ò00000", KEY_DESC, 23, text),
                new DerivedWrite(MANAGER, "Ô00000", ACTION_DESC, 15, text),
                new DerivedWrite(MANAGER, "o00000", GET_NAME_DESC, 7, text));
    }

    // Inspect the original instructions and the complete pending batch before ordinary write/readback.
    static void verify(ClassNode node, Map<LdcInsnNode, String> edits) {
        switch (node.name) {
            case PANEL -> {
                var code = method(node, "getName", GET_NAME_DESC, 53);
                local(code, 0, ALOAD, 0);
                jump(code, 1, IFNONNULL, 4);
                literal(code, 2, NONE);
                op(code, 3, ARETURN);
                literal(code, 4, "");
                literal(code, 14, "Ctrl-");
                literal(code, 26, "Alt-");
                literal(code, 38, "Shift-");
                local(code, 47, ALOAD, 0);
                call(code, 48, INVOKEVIRTUAL, BINDING, "Õ00000", "()I");
                call(code, 49, INVOKESTATIC, KEYS, "Ò00000", KEY_DESC);
                call(code, 50, INVOKEVIRTUAL, "java/lang/StringBuilder", "append",
                        "(Ljava/lang/String;)Ljava/lang/StringBuilder;");
                call(code, 51, INVOKEVIRTUAL, "java/lang/StringBuilder", "toString", "()Ljava/lang/String;");
                op(code, 52, ARETURN);
            }
            case KEYS -> {
                var code = method(node, "Ò00000", KEY_DESC, 27);
                jump(code, 7, IFNONNULL, 25);
                local(code, 8, ILOAD, 0);
                jump(code, 9, IFEQ, 23);
                local(code, 10, ILOAD, 0);
                op(code, 11, ICONST_M1);
                jump(code, 12, IF_ICMPNE, 15);
                String text = sentinel(code, 13, edits);
                op(code, 14, ARETURN);
                literal(code, 17, "unknown_");
                check(text.equals(sentinel(code, 23, edits)), "different -1 and 0 labels");
                op(code, 24, ARETURN);
                local(code, 25, ALOAD, 1);
                op(code, 26, ARETURN);
                checkKeyLabels(method(node, "o00000", "()V", 133), edits, text);
            }
            case MANAGER -> {
                var action = method(node, "Ô00000", ACTION_DESC, 30);
                var binding = method(node, "o00000", GET_NAME_DESC, 15);
                String lookup = "(L" + ACTION + ";)L" + BINDING + ";";
                call(action, 1, INVOKESTATIC, MANAGER, "return", lookup);
                jump(action, 4, IFNONNULL, 8);
                call(action, 6, INVOKESTATIC, MANAGER, "ô00000", lookup);
                String text = comparison(action, 15, 2, edits);
                check(text.equals(comparison(binding, 7, 1, edits)), "different comparison labels");
                jump(action, 22, IFNONNULL, 28);
                local(action, 23, ALOAD, 0);
                check(action.get(24) instanceof FieldInsnNode f && f.getOpcode() == GETSTATIC
                        && ACTION.equals(f.owner) && "Oõ0000".equals(f.name) && ("L" + ACTION + ";").equals(f.desc),
                        "GENERAL_CODEX");
                jump(action, 25, IF_ACMPNE, 28);
                // The final Codex display label is independent of the <none> comparisons above.
                var fallback = literal(action, FALLBACK_AT, "UNBOUND");
                if (edits.containsKey(fallback)) {
                    String label = edits.get(fallback);
                    check(label != null && !label.isBlank() && !label.matches("<.*>")
                            && !label.contains("\r") && !label.contains("\n"), "Codex fallback");
                }
                local(action, 27, ASTORE, 2);
                local(action, 28, ALOAD, 2);
                op(action, 29, ARETURN);
                op(binding, 14, ARETURN);
            }
        }
    }

    private static void checkKeyLabels(List<AbstractInsnNode> init, Map<LdcInsnNode, String> edits, String text) {
        for (var insn : init) {
            if (insn instanceof LdcInsnNode ldc && ldc.cst instanceof String name) {
                check(!text.equals(edits.getOrDefault(ldc, name)), "key name collides with " + text);
            }
        }
        var mouse = literal(init, 100, "MOUSE%d");
        String format = edits.getOrDefault(mouse, "MOUSE%d");
        check(format.matches("[^%]*%d[^%]*"), "invalid mouse key format");
        // String.format uses the player's locale. Only the digits substituted for %d vary.
        int start = format.indexOf("%d");
        String suffix = format.substring(start + 2);
        if (!text.startsWith(format.substring(0, start)) || !text.endsWith(suffix)) return;
        int end = text.length() - suffix.length();
        if (end <= start || end > start + 2) return;
        int first = Character.digit(text.charAt(start), 10);
        int last = Character.digit(text.charAt(end - 1), 10);
        boolean collision = end == start + 1 ? first >= 3 : first >= 1 && first <= 4 && last >= 0;
        check(!collision, "mouse key collides with " + text);
    }

    private static String comparison(List<AbstractInsnNode> code, int at, int slot, Map<LdcInsnNode, String> edits) {
        op(code, at - 7, ACONST_NULL);
        local(code, at - 6, ASTORE, slot);
        local(code, at - 5, ALOAD, slot - 1);
        jump(code, at - 4, IFNULL, at + 6);
        local(code, at - 3, ALOAD, slot - 1);
        call(code, at - 2, INVOKESTATIC, PANEL, "getName", GET_NAME_DESC);
        local(code, at - 1, ASTORE, slot);
        local(code, at + 1, ALOAD, slot);
        call(code, at + 2, INVOKEVIRTUAL, "java/lang/String", "equals", "(Ljava/lang/Object;)Z");
        jump(code, at + 3, IFEQ, at + 6);
        op(code, at + 4, ACONST_NULL);
        local(code, at + 5, ASTORE, slot);
        local(code, at + 6, ALOAD, slot);
        return sentinel(code, at, edits);
    }

    private static String sentinel(List<AbstractInsnNode> code, int at, Map<LdcInsnNode, String> edits) {
        return edits.getOrDefault(literal(code, at, NONE), NONE);
    }

    private static List<AbstractInsnNode> method(ClassNode node, String name, String desc, int count) {
        var matches = node.methods.stream().filter(m -> name.equals(m.name) && desc.equals(m.desc)).toList();
        check(matches.size() == 1, "missing or ambiguous " + name + desc);
        var method = matches.get(0);
        var code = ops(method);
        check((method.access & ACC_STATIC) != 0 && method.tryCatchBlocks.isEmpty() && code.size() == count,
                "method structure " + name + desc + ": " + code.size());
        return code;
    }

    private static LdcInsnNode literal(List<AbstractInsnNode> code, int at, String expected) {
        check(code.get(at) instanceof LdcInsnNode l && expected.equals(l.cst), "literal @" + at);
        return (LdcInsnNode) code.get(at);
    }

    private static void op(List<AbstractInsnNode> code, int at, int opcode) {
        check(code.get(at).getOpcode() == opcode, "opcode @" + at);
    }

    private static void local(List<AbstractInsnNode> code, int at, int opcode, int slot) {
        check(code.get(at) instanceof VarInsnNode v && v.getOpcode() == opcode && v.var == slot,
                "local @" + at + " opcode=" + opcode + " slot=" + slot);
    }

    private static void call(List<AbstractInsnNode> code, int at, int opcode, String owner, String name, String desc) {
        check(code.get(at) instanceof MethodInsnNode m && m.getOpcode() == opcode && !m.itf
                && owner.equals(m.owner) && name.equals(m.name) && desc.equals(m.desc),
                "call @" + at + " " + owner + "#" + name + desc);
    }

    private static void jump(List<AbstractInsnNode> code, int at, int opcode, int targetAt) {
        check(code.get(at) instanceof JumpInsnNode j && j.getOpcode() == opcode
                && destination(j) == code.get(targetAt),
                "jump @" + at + " -> @" + targetAt);
    }

    private static AbstractInsnNode destination(JumpInsnNode jump) {
        AbstractInsnNode n = jump.label;
        while (n != null && n.getOpcode() < 0) n = n.getNext();
        return n;
    }

    private static void check(boolean ok, String what) {
        require(ok, "keyboard name display: " + what);
    }
}
