import java.io.InputStream;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.jar.JarFile;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.Opcodes;
import org.objectweb.asm.Type;
import org.objectweb.asm.commons.MethodRemapper;
import org.objectweb.asm.commons.SimpleRemapper;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.VarInsnNode;

/** Execute the actual transaction-row lookup and insertion, stopping before UI updates. */
public final class VerifyTradeRowIds extends ClassLoader implements Opcodes {
    private static final String UI = "com/fs/starfarer/campaign/ui/";
    private static final String WIDGET = UI + "J", ROW = WIDGET + "$o";
    private static final String UPDATE = "(" + "Ljava/lang/String;".repeat(5)
            + "Lcom/fs/starfarer/campaign/econ/Submarket;Ljava/lang/String;FF)V";

    public static final class Widget {
        public final List<Row> rows = new ArrayList<>();
    }

    public static final class Row {
        public final String id;
        public Row(Widget widget, String id) { this.id = id; }
    }

    private static void require(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    private static MethodNode method(JarFile jar, String owner, String name, String desc) throws Exception {
        ClassNode c = new ClassNode();
        try (InputStream in = jar.getInputStream(jar.getJarEntry(owner + ".class"))) {
            new ClassReader(in).accept(c, ClassReader.SKIP_DEBUG | ClassReader.SKIP_FRAMES);
        }
        var found = c.methods.stream().filter(m -> m.name.equals(name) && m.desc.equals(desc)).toList();
        require(c.name.equals(owner) && found.size() == 1, owner + "." + name);
        return found.get(0);
    }

    private static List<AbstractInsnNode> ops(MethodNode method) {
        var ops = new ArrayList<AbstractInsnNode>();
        for (var insn : method.instructions) if (insn.getOpcode() >= 0) ops.add(insn);
        return ops;
    }

    private static String[] prefixes(JarFile jar, String version, boolean translated) throws Exception {
        String trade = switch (version) {
            case "rc8" -> "F";
            case "rc9" -> "o0OO";
            default -> throw new IllegalArgumentException(version);
        };
        var code = ops(method(jar, UI + "trade/" + trade, "updateTransactionWidgetItems", "(L" + WIDGET + ";)V"));
        var sites = List.of(217, 275, 577, 818);
        String[] values = new String[4];
        for (int i = 0; i < values.length; i++) {
            var load = (LdcInsnNode) code.get(sites.get(i));
            values[i] = (String) load.cst;
            boolean sell = i == 0 || i == 3;
            String expected = translated ? (sell ? "出售：" : "购买：") : (sell ? "sell:" : "buy:");
            require(values[i].equals(expected), "unexpected prefix @" + sites.get(i));
        }
        require(code.stream().filter(n -> n instanceof MethodInsnNode m && m.owner.equals(WIDGET)
                && m.name.equals("addOrUpdateItem") && m.desc.equals(UPDATE)).count() == 3, "call sites");
        return values;
    }

    private Method lookup(JarFile jar) throws Exception {
        var ctor = ops(method(jar, ROW, "<init>", "(L" + WIDGET + ";Ljava/lang/String;)V"));
        require(ctor.get(15) instanceof VarInsnNode v && v.getOpcode() == ALOAD && v.var == 2
                && ctor.get(16) instanceof FieldInsnNode f && f.getOpcode() == PUTFIELD
                && f.owner.equals(ROW) && f.name.equals("id"), "row must store constructor id");
        var method = method(jar, WIDGET, "addOrUpdateItem", UPDATE);
        var code = ops(method);
        require(method.tryCatchBlocks.isEmpty() && code.get(16) instanceof VarInsnNode id
                && id.getOpcode() == ALOAD && id.var == 1 && code.get(17) instanceof MethodInsnNode eq
                && eq.owner.equals("java/lang/String") && eq.name.equals("equals"), "row id comparison");
        require(code.get(62) instanceof VarInsnNode text && text.getOpcode() == ALOAD && text.var == 2
                && code.get(63) instanceof MethodInsnNode set && set.owner.equals(ROW)
                && set.name.equals("setText"), "display must use argument two");
        var writer = new ClassWriter(ClassWriter.COMPUTE_FRAMES);
        writer.visit(V17, ACC_PUBLIC, "Lookup", null, "java/lang/Object", null);
        var out = writer.visitMethod(ACC_PUBLIC | ACC_STATIC, "lookup",
                Type.getMethodDescriptor(Type.getType(Row.class), Type.getType(Widget.class),
                        Type.getType(String.class)), null, null);
        var remap = new MethodRemapper(out, new SimpleRemapper(Map.of(
                WIDGET, Type.getInternalName(Widget.class), ROW, Type.getInternalName(Row.class))));
        // Slots 0 and 1 still hold the receiver and id; the slice does not read arguments 2–9.
        out.visitCode();
        int lists = 0;
        var join = (JumpInsnNode) code.stream().filter(n -> n.getOpcode() == IFNONNULL)
                .findFirst().orElseThrow();
        boolean done = false;
        for (var insn : method.instructions) {
            if (insn instanceof FieldInsnNode field && field.owner.equals(WIDGET)) {
                require(field.getOpcode() == GETFIELD && field.desc.equals("Ljava/util/List;"), "widget field");
                field.name = "rows";
                lists++;
            }
            if (insn instanceof MethodInsnNode m && m.owner.equals("java/util/List") && m.name.equals("add")) {
                require(lists == 2 && m.getNext().getOpcode() == POP
                        && m.getNext().getNext() == join.label, "insertion boundary");
                m.accept(remap);
                out.visitInsn(POP);
                done = true;
                break;
            }
            insn.accept(remap);
        }
        require(done, "no insertion");
        // Both a matched row and a newly inserted row reach this join.
        join.label.accept(remap);
        out.visitVarInsn(ALOAD, 10);
        out.visitInsn(ARETURN);
        out.visitMaxs(0, 0);
        out.visitEnd();
        writer.visitEnd();
        byte[] bytes = writer.toByteArray();
        return defineClass("Lookup", bytes, 0, bytes.length).getMethod("lookup", Widget.class, String.class);
    }

    private static Row get(Method method, Widget widget, String prefix) throws Exception {
        return (Row) method.invoke(null, widget, prefix + "commodity:ore");
    }

    public static void main(String[] args) throws Exception {
        boolean zh = switch (args[2]) {
            case "en" -> false;
            case "zh" -> true;
            default -> throw new IllegalArgumentException(args[2]);
        };
        try (var jar = new JarFile(args[0])) {
            var p = prefixes(jar, args[1], zh);
            var method = new VerifyTradeRowIds().lookup(jar);
            var widget = new Widget();
            widget.rows.add(new Row(widget, null));
            var sell = get(method, widget, p[0]);
            var buy = get(method, widget, p[1]);
            require(sell != buy && buy == get(method, widget, p[2])
                    && sell == get(method, widget, p[3]) && widget.rows.size() == 3, "directional reuse");
            for (int i = 0; i < 2; i++) {
                var mismatch = new Widget();
                require(get(method, mismatch, p[i]) != get(method, mismatch, "different:")
                        && mismatch.rows.size() == 2, "partial translation splits rows");
            }
            var collision = new Widget();
            require(get(method, collision, "same:") == get(method, collision, "same:")
                    && collision.rows.size() == 1, "direction collision");
            System.out.println(args[1] + " " + args[2] + ": row identity, split and collision passed");
        }
    }
}
