package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.require;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.requireStockShape;
import static org.objectweb.asm.Opcodes.*;

import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TypeInsnNode;
import org.objectweb.asm.tree.VarInsnNode;

/** #000897: keep the two stock contains() checks in sync with the ordinary save title. */
final class AutosaveTitleDisplayPatch {
    static final String MANAGER = "shadow/starfarer_obf/class_000095";
    static final String WIDGET = "shadow/starfarer_obf/class_000094";
    static final String SAVE = "method_000188";
    static final String SAVE_DESC = "(Lcom/fs/starfarer/campaign/CampaignEngine$o;JZ)Ljava/lang/String;";
    private static final String LABEL = "shadow/starfarer_obf/class_000481";
    static final String STR = "Ljava/lang/String;";
    static final String CTOR = "(" + STR + ")V";
    static final String MANAGER_SOURCE = "com/fs/starfarer/campaign/save/CampaignGameManager";
    static final String WIDGET_SOURCE = "com/fs/starfarer/campaign/save/B";
    private static final String SAVE_SOURCE = "o00000";
    private static final String STRING_RESULT = "()" + STR;
    private static final String AUTO = "auto";
    static final String ENGLISH = "Autosaving...";
    static final String KEY = "starfarer_obf.jar#000897";
    private static final int TITLE = 366;

    private AutosaveTitleDisplayPatch() {}

    // Display-stage checks only. All original ordinary sites retain their instruction identities.
    static void manager(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        owner(map, MANAGER, stock, overlay);
        check(MANAGER_SOURCE.equals(map.source()) && WIDGET_SOURCE.equals(symbols(map).owner(WIDGET).source()),
                "save owners");
        var base = map.method(stock, SAVE, SAVE_DESC);
        var target = map.method(overlay, SAVE, SAVE_DESC);
        requireStockShape(base, target, 1115);
        check(text(ops(base).get(TITLE), ENGLISH) && ENGLISH.equals(title(target)), "English title @366");
    }

    private static String title(MethodNode target) {
        var code = ops(target);
        check(SAVE_SOURCE.equals(target.name) && SAVE_DESC.equals(target.desc) && code.size() == 1115
                && code.get(TITLE) instanceof LdcInsnNode ldc && ldc.cst instanceof String, "save title @366");
        check((target.access & ACC_STATIC) != 0
                && code.get(362) instanceof TypeInsnNode type && type.getOpcode() == NEW && type.desc.equals(WIDGET_SOURCE)
                && opcode(code, 363, DUP) && var(code, 364, ILOAD, 3) && branch(code, 365, IFEQ, 368)
                && branch(code, 367, GOTO, 369) && opcode(code, 368, ACONST_NULL)
                && call(code, 369, INVOKESPECIAL, WIDGET_SOURCE, "<init>", CTOR) && var(code, 370, ASTORE, 23)
                && var(code, 380, ALOAD, 23) && call(code, 381, INVOKESPECIAL, "com/fs/starfarer/util/do",
                        "<init>", "(Ljava/io/OutputStream;JFFL" + WIDGET_SOURCE + ";)V"), "save allocation and progress handoff");
        return (String) ((LdcInsnNode) code.get(TITLE)).cst;
    }

    static void widget(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        owner(map, WIDGET, stock, overlay);
        var owner = overlay.name;
        var label = symbols(map).owner(LABEL).source();
        checkWidget(overlay);
        var baseCtor = map.method(stock, "<init>", CTOR);
        var ctor = map.method(overlay, "<init>", CTOR);
        requireStockShape(baseCtor, ctor, 365);
        var base = ops(baseCtor);
        check(text(base.get(42), AUTO) && text(base.get(155), AUTO), "stock auto predicates");
        var c = predicates(ctor, AUTO);
        var control = ((FieldInsnNode) c.get(19)).name;

        // The unmapped public setters share a descriptor. Select only the one storing the original title field.
        var setter = titleSetter(overlay, control);
        requireStockShape(titleSetter(stock, control), setter, 4);
        var s = ops(setter);
        check(var(s, 0, ALOAD, 0) && var(s, 1, ALOAD, 1) && field(s.get(2), PUTFIELD, owner, control, STR)
                && opcode(s, 3, RETURN) && setter.tryCatchBlocks.isEmpty(), "public title setter");
        var render = publicMethod(overlay, "(F)V");
        var baseRender = publicMethod(stock, "(F)V");
        requireStockShape(baseRender, render, 150);
        var r = ops(render);
        check(render.tryCatchBlocks.isEmpty() && field(r.get(19), GETFIELD, owner, control, STR)
                && branch(r, 20, IFNULL, 76) && branch(r, 23, IFNULL, 41) && branch(r, 31, IFNULL, 37)
                && field(r.get(30), GETFIELD, owner, control, STR) && var(r, 34, ALOAD, 0)
                && field(r.get(35), GETFIELD, owner, control, STR), "render title guards");
        check(r.get(25) instanceof FieldInsnNode f && field(f, GETFIELD, owner, f.name, "L" + label + ";"), "title label");
        var titleLabel = ((FieldInsnNode)r.get(25)).name;
        check(r.get(22) instanceof FieldInsnNode status && !status.name.equals(control)
                && field(status, GETFIELD, owner, status.name, STR)
                && field(r.get(27), GETFIELD, owner, status.name, STR), "separate progress status field");
        check(field(r.get(33), GETFIELD, owner, titleLabel, "L" + label + ";")
                && field(r.get(38), GETFIELD, owner, titleLabel, "L" + label + ";")
                && call(r, 28, INVOKEVIRTUAL, label, "setText", CTOR) && call(r, 36, INVOKEVIRTUAL, label, "setText", CTOR)
                && opcode(r, 39, FCONST_1) && call(r, 40, INVOKEVIRTUAL, label, "render", "(F)V")
                && text(ops(baseRender).get(145), "updateDisplayDuringSavingOrLoading")
                && text(r.get(145), "updateDisplayDuringSavingOrLoading"), "render sink and display setting");
    }

    private static void checkWidget(ClassNode widget) {
        check(WIDGET_SOURCE.equals(widget.name), "widget owner");
        check(widget.fields.size() == 12 && widget.methods.size() == 8, "stock widget members");
        var c = ops(method(widget, "<init>", "()V"));
        check(c.size() == 4 && var(c, 0, ALOAD, 0) && opcode(c, 1, ACONST_NULL)
                && call(c, 2, INVOKESPECIAL, WIDGET_SOURCE, "<init>", CTOR) && opcode(c, 3, RETURN),
                "manual/load constructor must pass null");
    }

    private static List<AbstractInsnNode> predicates(MethodNode ctor, String expected) {
        var c = ops(ctor);
        check(c.size() == 365 && ctor.name.equals("<init>") && ctor.desc.equals(CTOR) && publicInstance(ctor)
                && var(c, 17, ALOAD, 0) && var(c, 18, ALOAD, 1)
                && c.get(19) instanceof FieldInsnNode f && field(f, PUTFIELD, WIDGET_SOURCE, f.name, STR), "public control constructor");
        for (var at : new int[] {38, 151}) {
            check(var(c, at, ALOAD, 1)
                    && branch(c, at + 1, IFNULL, at == 38 ? 80 : 173) && var(c, at + 2, ALOAD, 1)
                    && call(c, at + 3, INVOKEVIRTUAL, "java/lang/String", "toLowerCase", STRING_RESULT)
                    && text(c.get(at + 4), expected)
                    && call(c, at + 5, INVOKEVIRTUAL, "java/lang/String", "contains", "(Ljava/lang/CharSequence;)Z")
                    && branch(c, at + 6, IFEQ, at == 38 ? 80 : 173), "auto predicate @" + (at + 4));
        }
        return c;
    }

    static void checkOrdinaryBinding(String key, String owner, String method, String desc, int ordinal) {
        boolean title = (MANAGER.equals(owner) && SAVE.equals(method)
                || MANAGER_SOURCE.equals(owner) && SAVE_SOURCE.equals(method)) && SAVE_DESC.equals(desc) && ordinal == TITLE;
        check(KEY.equals(key) == title, "#000897 must bind only to the manager title @366");
        if ((WIDGET.equals(owner) || WIDGET_SOURCE.equals(owner)) && "<init>".equals(method)) {
            check(!CTOR.equals(desc) || ordinal != 42 && ordinal != 155, "derived auto predicate @" + ordinal);
            check(!"(Ljava/lang/String;Z)V".equals(desc), "obsolete autosave constructor");
        }
    }

    // In a manifest, an omitted write leaves the English LDC untouched. An explicit empty write is unsafe.
    static String targetTitle(OrdinaryShadowMain.LiteralChange change) {
        if (change == null) return ENGLISH;
        check(ENGLISH.equals(change.expected()), "#000897 manifest source");
        predicateText(change.translated());
        return change.translated();
    }

    private static String predicateText(String title) {
        if (ENGLISH.equals(title)) return AUTO;
        check(title != null && title.codePoints().anyMatch(c -> !Character.isWhitespace(c) && !Character.isSpaceChar(c)
                && !Character.isISOControl(c) && Character.getType(c) != Character.FORMAT), "#000897 blank title");
        // The stock no-argument toLowerCase() uses the player's locale, not the build machine's locale.
        var lower = title.toLowerCase(Locale.ROOT);
        for (var language : List.of("tr", "az", "lt")) {
            check(lower.equals(title.toLowerCase(Locale.forLanguageTag(language))), "#000897 locale-dependent title");
        }
        return lower;
    }

    static byte[] afterOrdinary(byte[] manager, byte[] widget) {
        var save = DisplayShadowMain.parse(new ClassReader(manager));
        check(MANAGER_SOURCE.equals(save.name), "manager owner");
        var match = predicateText(title(method(save, SAVE_SOURCE, SAVE_DESC)));
        var reader = new ClassReader(widget);
        var node = DisplayShadowMain.parse(reader);
        checkWidget(node);
        var code = predicates(method(node, "<init>", CTOR), AUTO);
        if (AUTO.equals(match)) return widget;
        var original = emit(node, new ClassWriter(0));
        setPredicates(code, match);
        var output = emit(node, new ClassWriter(reader, 0));
        var observed = DisplayShadowMain.parse(new ClassReader(output));
        setPredicates(predicates(method(observed, "<init>", CTOR), match), AUTO);
        check(Arrays.equals(original, emit(observed, new ClassWriter(0))), "unexpected widget change");
        BytecodeVerifier.verify(output);
        return output;
    }

    private static void setPredicates(List<AbstractInsnNode> code, String text) {
        ((LdcInsnNode) code.get(42)).cst = text;
        ((LdcInsnNode) code.get(155)).cst = text;
    }

    private static byte[] emit(ClassNode node, ClassWriter writer) {
        node.accept(writer);
        return writer.toByteArray();
    }

    private static MethodNode method(ClassNode node, String name, String desc) {
        var matches = node.methods.stream().filter(m -> name.equals(m.name) && desc.equals(m.desc)).toList();
        check(matches.size() == 1, "unique " + name + desc);
        return matches.get(0);
    }

    private static void owner(DisplayShadowMain.ResolvedClass map, String expected, ClassNode stock, ClassNode overlay) {
        check(expected.equals(map.intermediary()) && map.source().equals(stock.name) && stock.name.equals(overlay.name), "owner");
    }

    private static DisplayShadowMain.Symbols symbols(DisplayShadowMain.ResolvedClass map) {
        return new DisplayShadowMain.Symbols(map.tree(), map.mid());
    }

    private static MethodNode publicMethod(ClassNode c, String desc) {
        var matches = c.methods.stream().filter(m -> m.desc.equals(desc) && publicInstance(m)).toList();
        check(matches.size() == 1, "unique instance method " + desc);
        return matches.get(0);
    }

    private static MethodNode titleSetter(ClassNode c, String control) {
        var matches = c.methods.stream().filter(m -> !m.name.equals("<init>") && m.desc.equals(CTOR) && publicInstance(m)
                && ops(m).stream().anyMatch(n -> field(n, PUTFIELD, c.name, control, STR))).toList();
        check(matches.size() == 1, "unique public setter for the original title field");
        return matches.get(0);
    }

    private static boolean publicInstance(MethodNode m) {
        return (m.access & (ACC_PUBLIC | ACC_STATIC)) == ACC_PUBLIC;
    }

    private static boolean call(List<AbstractInsnNode> c, int at, int op, String owner, String name, String desc) {
        return c.get(at) instanceof MethodInsnNode m && m.getOpcode() == op && !m.itf
                && m.owner.equals(owner) && m.name.equals(name) && m.desc.equals(desc);
    }

    private static boolean field(AbstractInsnNode n, int op, String owner, String name, String desc) {
        return n instanceof FieldInsnNode f && f.getOpcode() == op && f.owner.equals(owner) && f.name.equals(name) && f.desc.equals(desc);
    }

    private static boolean var(List<AbstractInsnNode> c, int at, int op, int slot) {
        return c.get(at) instanceof VarInsnNode v && v.getOpcode() == op && v.var == slot;
    }

    private static boolean branch(List<AbstractInsnNode> c, int at, int op, int dest) {
        if (!(c.get(at) instanceof JumpInsnNode j) || j.getOpcode() != op) return false;
        AbstractInsnNode next = j.label;
        while (next != null && next.getOpcode() < 0) next = next.getNext();
        return next == c.get(dest);
    }

    private static boolean opcode(List<AbstractInsnNode> c, int at, int op) {
        return c.get(at).getOpcode() == op;
    }

    private static boolean text(AbstractInsnNode n, String expected) {
        return n instanceof LdcInsnNode ldc && expected.equals(ldc.cst);
    }

    private static void check(boolean ok, String site) {
        require(ok, "unexpected RC10 autosave title shape: " + site);
    }
}
