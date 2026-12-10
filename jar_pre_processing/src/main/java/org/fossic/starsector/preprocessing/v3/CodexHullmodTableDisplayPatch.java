package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.require;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.requireStockShape;
import static org.objectweb.asm.Opcodes.*;

import java.util.List;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FrameNode;
import org.objectweb.asm.tree.IincInsnNode;
import org.objectweb.asm.tree.InsnList;
import org.objectweb.asm.tree.InsnNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LabelNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TypeInsnNode;
import org.objectweb.asm.tree.VarInsnNode;

/** RC9 #002422/#002423: isolate the Codex hullmod table's display titles from its column IDs. */
final class CodexHullmodTableDisplayPatch {
    static final String CALLER = "shadow/starfarer_obf/class_000233";
    static final String TABLE = "shadow/starfarer_obf/class_000532";
    static final String SHOW = "method_000411";
    static final String SHOW_DESC = "(Lcom/fs/starfarer/api/impl/codex/CodexEntryPlugin;Lshadow/starfarer_obf/class_000235;)V";
    static final String BEGIN = "patch_codexBeginHullmodTable";
    static final String BEGIN_DESC = "(Ljava/awt/Color;Ljava/awt/Color;Ljava/awt/Color;FZZ[Ljava/lang/Object;)Lcom/fs/starfarer/api/ui/UIPanelAPI;";
    static final String CLONE = "cn$beginCodexHullmodTable";
    static final String TITLE = "cn$codexHullmodTitle";
    static final String TITLE_STABLE = "patch_codexHullmodTitle";
    static final String TITLE_DESC = "(Ljava/lang/String;I)Ljava/lang/String;";
    static final String HULL_KEY = "starfarer_obf.jar#002422";
    static final String OP_KEY = "starfarer_obf.jar#002423";
    static final int HULL_INPUT = 1592, OP_INPUT = 1601, CALL = 1608;
    static final int HULL_DISPLAY = 7, OP_DISPLAY = 16;
    static final String HULL = "Hull size", OP = "Ordnance points";
    private static final String FACTORY = "patch_colonyCreateTooltip"; // existing shared stable identity

    private CodexHullmodTableDisplayPatch() {}

    static void caller(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        owner(map, CALLER, stock, overlay);
        var table = new DisplayShadowMain.Symbols(map.tree(), map.mid()).owner(TABLE);
        var begin = ref(table, BEGIN, BEGIN_DESC);
        var factory = factory(table);
        var base = map.method(stock, SHOW, SHOW_DESC);
        var target = map.method(overlay, SHOW, SHOW_DESC);
        requireStockShape(base, target, 4306);
        checkCaller(base, begin, factory);
        var at = checkCaller(target, begin, factory);
        // Same owner, descriptor and invocation opcode. No frame/ordinal shifts in the caller.
        at.name = CLONE;
    }

    static void table(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        owner(map, TABLE, stock, overlay);
        check(!collides(stock) && !collides(overlay), "helper/clone name collision");
        check(ref(map, TITLE_STABLE, TITLE_DESC).name().equals(TITLE), "generated title mapping mismatch");
        var base = map.method(stock, BEGIN, BEGIN_DESC);
        var original = map.method(overlay, BEGIN, BEGIN_DESC);
        requireStockShape(base, original, 93);
        checkBegin(base);
        checkBegin(original);
        var copy = new MethodNode(original.access | ACC_SYNTHETIC, CLONE, original.desc, null, null);
        original.accept(copy);
        var titleOnly = new InsnList();
        titleOnly.add(new VarInsnNode(ILOAD, 9));
        titleOnly.add(new MethodInsnNode(INVOKESTATIC, overlay.name, TITLE, TITLE_DESC, false));
        copy.instructions.insert(ops(copy).get(52), titleOnly);
        // Existing frames are unchanged. This straight-line splice adds one transient word.
        copy.maxStack = Math.max(copy.maxStack, 4);
        overlay.methods.add(copy);
        overlay.methods.add(titleMethod());
    }

    /** Read-only preflight: resolve and pin the concrete receiver allocated by the existing factory. */
    static String receiverEntry(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        owner(map, TABLE, stock, overlay);
        var desc = "(F)L" + TABLE + ";";
        var base = map.method(stock, FACTORY, desc);
        var method = map.method(overlay, FACTORY, desc);
        requireStockShape(base, method, 19);
        var a = ops(method);
        check((method.access & ACC_STATIC) != 0 && a.get(0) instanceof TypeInsnNode t && t.getOpcode() == NEW,
                "tooltip factory receiver allocation");
        var impl = ((TypeInsnNode) a.get(0)).desc;
        check(!impl.equals(map.source()) && call(a, 6, INVOKESPECIAL, new Ref(impl, "<init>", "(FZ)V"))
                && local(a, 7, ASTORE, 1) && local(a, 17, ALOAD, 1) && op(a, 18, ARETURN),
                "tooltip factory receiver return");
        return impl + ".class";
    }

    static void checkReceiver(DisplayShadowMain.ResolvedClass map, String entry, ClassNode stock, ClassNode overlay) {
        var begin = ref(map, BEGIN, BEGIN_DESC);
        for (var node : List.of(stock, overlay)) {
            check(entry.equals(node.name + ".class") && map.source().equals(node.superName)
                    && !collides(node) && node.methods.stream().noneMatch(m -> begin.name.equals(m.name)
                    && begin.desc.equals(m.desc)), "tooltip implementation overrides beginTable or collides");
        }
    }

    static void checkOrdinaryBinding(String key, String owner, String method, String desc, int ordinal) {
        boolean helper = TABLE.equals(owner) && TITLE_STABLE.equals(method) && TITLE_DESC.equals(desc);
        check(HULL_KEY.equals(key) == (helper && ordinal == HULL_DISPLAY)
                && OP_KEY.equals(key) == (helper && ordinal == OP_DISPLAY)
                && (!helper || ordinal == HULL_DISPLAY || ordinal == OP_DISPLAY), "display-only binding: " + key);
        check(!(CALLER.equals(owner) && SHOW.equals(method) && SHOW_DESC.equals(desc)
                && (ordinal == HULL_INPUT || ordinal == OP_INPUT)), "original English column ID input: " + key);
    }

    private static MethodInsnNode checkCaller(MethodNode method, Ref begin, Ref factory) {
        var a = ops(method);
        check(call(a, 1571, INVOKESTATIC, factory) && local(a, 1572, ASTORE, 30) && local(a, 1581, ALOAD, 30)
                && op(a, 1586, ICONST_1) && op(a, 1587, ICONST_1) && op(a, 1588, ICONST_4)
                && a.get(1589) instanceof TypeInsnNode t && t.getOpcode() == ANEWARRAY && t.desc.equals("java/lang/Object")
                && column(a, HULL_INPUT, ICONST_0, HULL) && column(a, OP_INPUT, ICONST_2, OP)
                && call(a, CALL, INVOKEVIRTUAL, begin) && op(a, 1609, POP)
                && a.stream().filter(n -> n instanceof MethodInsnNode c && begin.matches(c)).count() == 1,
                "Codex hullmod table call/English inputs");
        return (MethodInsnNode) a.get(CALL);
    }

    private static boolean column(List<AbstractInsnNode> a, int at, int slot, String label) {
        return op(a, at - 2, DUP) && op(a, at - 1, slot) && a.get(at) instanceof LdcInsnNode l
                && label.equals(l.cst) && op(a, at + 1, AASTORE);
    }

    private static void checkBegin(MethodNode method) {
        var a = ops(method);
        check((method.access & (ACC_PUBLIC | ACC_STATIC | ACC_ABSTRACT | ACC_NATIVE | ACC_SYNCHRONIZED
                | ACC_PRIVATE | ACC_PROTECTED)) == ACC_PUBLIC && method.signature == null && method.exceptions.isEmpty()
                && method.attrs == null, "beginTable method flags");
        check(a.get(0) instanceof TypeInsnNode h && h.getOpcode() == NEW
                && op(a, 7, ICONST_0) && local(a, 8, ISTORE, 9)
                && local(a, 10, ALOAD, 7) && local(a, 11, ILOAD, 9) && op(a, 12, AALOAD)
                && local(a, 14, ASTORE, 10) && local(a, 45, ALOAD, 10)
                && call(a, 48, INVOKESTATIC, new Ref("java/lang/Math", "random", "()D"))
                && call(a, 50, INVOKEVIRTUAL, new Ref("java/lang/StringBuilder", "append", "(F)Ljava/lang/StringBuilder;"))
                && call(a, 51, INVOKEVIRTUAL, new Ref("java/lang/StringBuilder", "toString", "()Ljava/lang/String;"))
                && local(a, 52, ALOAD, 10) && local(a, 53, FLOAD, 11) && op(a, 54, ICONST_0)
                && call(a, 55, INVOKEVIRTUAL, new Ref(h.desc, "addColumn", "(Ljava/lang/Object;Ljava/lang/String;FZ)V"))
                && a.get(56) instanceof IincInsnNode i && i.var == 9 && i.incr == 2 && op(a, 68, ACONST_NULL),
                "beginTable ID/title split, index or sort setup");
        check(a.stream().noneMatch(n -> n instanceof LdcInsnNode l && l.cst instanceof String),
                "beginTable unexpectedly embeds a string");
    }

    private static MethodNode titleMethod() {
        var m = new MethodNode(ACC_PRIVATE | ACC_STATIC | ACC_SYNTHETIC, TITLE, TITLE_DESC, null, null);
        titleCase(m.instructions, ICONST_0, HULL);
        titleCase(m.instructions, ICONST_2, OP);
        m.instructions.add(new VarInsnNode(ALOAD, 0));
        m.instructions.add(new InsnNode(ARETURN));
        m.maxLocals = 2;
        m.maxStack = 2;
        return m;
    }

    private static void titleCase(InsnList code, int slot, String expected) {
        var next = new LabelNode();
        code.add(new VarInsnNode(ILOAD, 1));
        code.add(new InsnNode(slot));
        code.add(new JumpInsnNode(IF_ICMPNE, next));
        code.add(new LdcInsnNode(expected)); // original English predicate, not writable
        code.add(new VarInsnNode(ALOAD, 0));
        code.add(new MethodInsnNode(INVOKEVIRTUAL, "java/lang/String", "equals", "(Ljava/lang/Object;)Z", false));
        code.add(new JumpInsnNode(IFEQ, next));
        code.add(new LdcInsnNode(expected)); // independent ordinary display slot @7 or @16
        code.add(new InsnNode(ARETURN));
        code.add(next);
        code.add(new FrameNode(F_SAME, 0, null, 0, null));
    }

    private static Ref factory(DisplayShadowMain.ResolvedClass map) {
        return ref(map, FACTORY, "(F)L" + TABLE + ";");
    }

    private static Ref ref(DisplayShadowMain.ResolvedClass map, String name, String desc) {
        var m = map.tree().getClass(map.intermediary(), map.mid()).getMethod(name, desc, map.mid());
        check(m != null && m.getSrcDesc() != null, "missing Tiny method " + name + desc);
        return new Ref(map.source(), m.getSrcName(), m.getSrcDesc());
    }

    private record Ref(String owner, String name, String desc) {
        boolean matches(MethodInsnNode m) {
            return !m.itf && owner.equals(m.owner) && name.equals(m.name) && desc.equals(m.desc);
        }
    }

    private static boolean call(List<AbstractInsnNode> a, int i, int opcode, Ref r) {
        return a.get(i) instanceof MethodInsnNode c && c.getOpcode() == opcode && r.matches(c);
    }

    private static boolean local(List<AbstractInsnNode> a, int i, int opcode, int slot) {
        return a.get(i) instanceof VarInsnNode v && v.getOpcode() == opcode && v.var == slot;
    }

    private static boolean op(List<AbstractInsnNode> a, int i, int opcode) { return a.get(i).getOpcode() == opcode; }

    private static boolean collides(ClassNode owner) {
        return owner.methods.stream().anyMatch(m -> m.name.equals(CLONE) || m.name.equals(TITLE))
                || owner.fields.stream().anyMatch(f -> f.name.equals(CLONE) || f.name.equals(TITLE));
    }

    private static void owner(DisplayShadowMain.ResolvedClass map, String stable, ClassNode stock, ClassNode overlay) {
        check(stable.equals(map.intermediary()) && stock != overlay && map.source().equals(stock.name)
                && stock.name.equals(overlay.name), "class identity " + stable);
    }

    private static void check(boolean ok, String detail) { require(ok, "Codex hullmod table: " + detail); }
}
