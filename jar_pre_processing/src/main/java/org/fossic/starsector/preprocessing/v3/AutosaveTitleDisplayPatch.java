package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.require;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.requireStockShape;
import static org.objectweb.asm.Opcodes.*;

import java.util.List;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.FieldNode;
import org.objectweb.asm.tree.FrameNode;
import org.objectweb.asm.tree.InsnNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LabelNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TypeInsnNode;
import org.objectweb.asm.tree.VarInsnNode;

/** #000897: keep the English save-control value; override only the autosave widget's rendered title. */
final class AutosaveTitleDisplayPatch {
    static final String MANAGER = "shadow/starfarer_obf/class_000095";
    static final String WIDGET = "shadow/starfarer_obf/class_000094";
    static final String SAVE = "method_000188";
    static final String SAVE_DESC = "(Lcom/fs/starfarer/campaign/CampaignEngine$o;JZ)Ljava/lang/String;";
    private static final String LABEL = "shadow/starfarer_obf/class_000481";
    static final String STR = "Ljava/lang/String;";
    static final String CTOR = "(" + STR + ")V";
    static final String OWNED_CTOR = "(" + STR + "Z)V";
    static final String CAPTION = "cn$autosaveCaption";
    static final String SELECT = "cn$autosaveRenderTitle";
    static final String SELECT_DESC = "()" + STR;
    static final String ENGLISH = "Autosaving...";
    static final String KEY = "starfarer_obf.jar#000897";
    static final int DISPLAY_ORDINAL = 6;

    private AutosaveTitleDisplayPatch() {}

    // Both edits must be baked and published together. Run the ordinary-site capture around each edit.
    static void manager(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        owner(map, MANAGER, stock, overlay);
        var widget = symbols(map).owner(WIDGET).source();
        var base = map.method(stock, SAVE, SAVE_DESC);
        var target = map.method(overlay, SAVE, SAVE_DESC);
        requireStockShape(base, target, 1115);
        var code = ops(target);
        check(text(ops(base).get(366), ENGLISH) && text(code.get(366), ENGLISH), "English control @366");
        check((target.access & ACC_STATIC) != 0 && code.get(362) instanceof TypeInsnNode type && type.getOpcode() == NEW && type.desc.equals(widget)
                && opcode(code, 363, DUP) && var(code, 364, ILOAD, 3) && branch(code, 365, IFEQ, 368)
                && branch(code, 367, GOTO, 369) && opcode(code, 368, ACONST_NULL)
                && call(code, 369, INVOKESPECIAL, widget, "<init>", CTOR) && var(code, 370, ASTORE, 23)
                && var(code, 380, ALOAD, 23) && call(code, 381, INVOKESPECIAL, "com/fs/starfarer/util/do",
                        "<init>", "(Ljava/io/OutputStream;JFFL" + widget + ";)V"), "save allocation and progress handoff");
        // Insert after the existing join label/frame; both old branches still pass exactly their old String.
        target.instructions.insertBefore(code.get(369), new VarInsnNode(ILOAD, 3));
        target.instructions.set(code.get(369), special(widget, "<init>", OWNED_CTOR));
        target.maxStack++;
    }

    static void widget(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        owner(map, WIDGET, stock, overlay);
        var owner = overlay.name;
        var label = symbols(map).owner(LABEL).source();
        check(!collides(stock) && !collides(overlay), "injected member collision");
        var baseCtor = map.method(stock, "<init>", CTOR);
        var ctor = map.method(overlay, "<init>", CTOR);
        requireStockShape(baseCtor, ctor, 365);
        var c = ops(ctor);
        check(ctor.name.equals("<init>") && ctor.desc.equals(CTOR) && publicInstance(ctor)
                && var(c, 17, ALOAD, 0) && var(c, 18, ALOAD, 1)
                && c.get(19) instanceof FieldInsnNode f && field(f, PUTFIELD, owner, f.name, STR), "public control constructor");
        var control = ((FieldInsnNode)c.get(19)).name;
        for (var at : new int[] {38, 151}) {
            check(text(ops(baseCtor).get(at + 4), "auto") && var(c, at, ALOAD, 1)
                    && branch(c, at + 1, IFNULL, at == 38 ? 80 : 173) && var(c, at + 2, ALOAD, 1)
                    && call(c, at + 3, INVOKEVIRTUAL, "java/lang/String", "toLowerCase", SELECT_DESC)
                    && text(c.get(at + 4), "auto")
                    && call(c, at + 5, INVOKEVIRTUAL, "java/lang/String", "contains", "(Ljava/lang/CharSequence;)Z")
                    && branch(c, at + 6, IFEQ, at == 38 ? 80 : 173), "auto predicate @" + at);
        }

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

        // Only replace the title value producer; the original label call stays intact.
        render.instructions.set(r.get(35), special(owner, SELECT, SELECT_DESC));
        var clearAt = s.get(3);
        setter.instructions.insertBefore(clearAt, new VarInsnNode(ALOAD, 0));
        setter.instructions.insertBefore(clearAt, new InsnNode(ACONST_NULL));
        setter.instructions.insertBefore(clearAt, new FieldInsnNode(PUTFIELD, owner, CAPTION, STR));
        overlay.fields.add(new FieldNode(ACC_PRIVATE | ACC_SYNTHETIC, CAPTION, STR, null, null));
        overlay.methods.add(ownedConstructor(owner));
        overlay.methods.add(selector(owner, control));
    }

    // Ordinary-plan preflight: a same-text LDC in the manager is never a display binding.
    static void checkOrdinaryBinding(String key, String owner, String method, String desc, int ordinal) {
        boolean display = WIDGET.equals(owner) && "<init>".equals(method) && OWNED_CTOR.equals(desc)
                && ordinal == DISPLAY_ORDINAL;
        check(KEY.equals(key) == display, "#000897 must bind only to the owned display slot");
        check(!(MANAGER.equals(owner) && SAVE.equals(method) && SAVE_DESC.equals(desc) && ordinal == 366),
                "original autosave control is not writable");
    }

    private static MethodNode ownedConstructor(String owner) {
        var method = new MethodNode(ACC_SYNTHETIC, "<init>", OWNED_CTOR, null, null);
        var code = method.instructions;
        var end = new LabelNode();
        code.add(new VarInsnNode(ALOAD, 0));
        code.add(new VarInsnNode(ALOAD, 1));
        code.add(special(owner, "<init>", CTOR));
        code.add(new VarInsnNode(ILOAD, 2));
        code.add(new JumpInsnNode(IFEQ, end));
        code.add(new VarInsnNode(ALOAD, 0));
        // The only writable #000897 site: class_000094/<init>(String, boolean) @6.
        code.add(new LdcInsnNode(ENGLISH));
        code.add(new FieldInsnNode(PUTFIELD, owner, CAPTION, STR));
        code.add(end);
        code.add(new FrameNode(F_FULL, 3, new Object[]{owner, "java/lang/String", INTEGER}, 0, null));
        code.add(new InsnNode(RETURN));
        method.maxStack = 2;
        method.maxLocals = 3;
        return method;
    }

    private static MethodNode selector(String owner, String control) {
        var method = new MethodNode(ACC_PRIVATE | ACC_SYNTHETIC, SELECT, SELECT_DESC, null, null);
        var code = method.instructions;
        var end = new LabelNode();
        code.add(new VarInsnNode(ALOAD, 0));
        code.add(new FieldInsnNode(GETFIELD, owner, CAPTION, STR));
        code.add(new InsnNode(DUP));
        code.add(new JumpInsnNode(IFNONNULL, end));
        code.add(new InsnNode(POP));
        code.add(new VarInsnNode(ALOAD, 0));
        code.add(new FieldInsnNode(GETFIELD, owner, control, STR));
        code.add(end);
        code.add(new FrameNode(F_SAME1, 0, null, 1, new Object[]{"java/lang/String"}));
        code.add(new InsnNode(ARETURN));
        method.maxStack = 2;
        method.maxLocals = 1;
        return method;
    }

    private static void owner(DisplayShadowMain.ResolvedClass map, String expected, ClassNode stock, ClassNode overlay) {
        check(expected.equals(map.intermediary()) && map.source().equals(stock.name) && stock.name.equals(overlay.name), "owner");
    }

    private static DisplayShadowMain.Symbols symbols(DisplayShadowMain.ResolvedClass map) {
        return new DisplayShadowMain.Symbols(map.tree(), map.mid());
    }

    private static boolean collides(ClassNode c) {
        return c.fields.stream().anyMatch(f -> f.name.equals(CAPTION) || f.name.equals(SELECT))
                || c.methods.stream().anyMatch(m -> m.name.equals(CAPTION) || m.name.equals(SELECT)
                        || m.name.equals("<init>") && m.desc.equals(OWNED_CTOR));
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

    private static MethodInsnNode special(String owner, String name, String desc) {
        return new MethodInsnNode(INVOKESPECIAL, owner, name, desc, false);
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
        require(ok, "unexpected RC9 autosave title shape: " + site);
    }
}
