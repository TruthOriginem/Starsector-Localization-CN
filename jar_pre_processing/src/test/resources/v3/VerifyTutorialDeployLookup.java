import java.lang.reflect.Field;
import java.util.Arrays;
import java.util.List;
import org.objectweb.asm.*;
import org.objectweb.asm.commons.ClassRemapper;
import org.objectweb.asm.commons.Remapper;
import org.objectweb.asm.tree.*;
import sun.misc.Unsafe;

/** Runs the selected tutorial lookup and its recursive traversal over in-memory UI fixtures. */
public final class VerifyTutorialDeployLookup {
    static String base;
    static final String COMPONENT = "com/fs/starfarer/ui/c";
    static String filter;
    static final String FIXTURE = "com/fs/starfarer/tutorial/LookupFixture";
    static final class Loader extends ClassLoader {
        Loader() { super(VerifyTutorialDeployLookup.class.getClassLoader()); }
        @Override protected Class<?> loadClass(String name, boolean resolve) throws ClassNotFoundException {
            synchronized (getClassLoadingLock(name)) {
                Class<?> c = findLoadedClass(name);
                if (c == null && name.equals(FIXTURE.replace('/', '.'))) {
                    byte[] b = fixtureClass();
                    c = defineClass(name, b, 0, b.length);
                } else if (c == null && name.startsWith("com.fs.")) {
                    try (var in = getParent().getResourceAsStream(name.replace('.', '/') + ".class")) {
                        if (in != null) {
                            // Some obfuscated members contain dots. Remap only in this test loader.
                            ClassWriter w = new ClassWriter(0);
                            new ClassReader(in).accept(new ClassRemapper(w, new Remapper() {
                                @Override public String mapFieldName(String owner, String n, String desc) { return n.replace('.', '$'); }
                                @Override public String mapMethodName(String owner, String n, String desc) { return n.replace('.', '$'); }
                            }), 0);
                            byte[] b = w.toByteArray();
                            c = defineClass(name, b, 0, b.length);
                        }
                    } catch (java.io.IOException e) { throw new ClassNotFoundException(name, e); }
                }
                if (c == null) c = super.loadClass(name, false);
                if (resolve) resolveClass(c);
                return c;
            }
        }
    }
    // Only supply a panel root; both lookup and recursive traversal execute game bytecode.
    static byte[] fixtureClass() {
        ClassWriter w = new ClassWriter(0);
        w.visit(Opcodes.V17, Opcodes.ACC_PUBLIC, FIXTURE, null, base, null);
        w.visitField(Opcodes.ACC_PUBLIC, "root", "L" + COMPONENT + ";", null, null).visitEnd();
        MethodVisitor m = w.visitMethod(Opcodes.ACC_PUBLIC, "createScript", "()V", null, null);
        m.visitCode();
        m.visitInsn(Opcodes.RETURN);
        m.visitMaxs(0, 1);
        m.visitEnd();
        m = w.visitMethod(Opcodes.ACC_PUBLIC, "findUIComponent", "(L" + filter + ";)L" + COMPONENT + ";", null, null);
        m.visitCode();
        m.visitVarInsn(Opcodes.ALOAD, 0);
        m.visitVarInsn(Opcodes.ALOAD, 0);
        m.visitFieldInsn(Opcodes.GETFIELD, FIXTURE, "root", "L" + COMPONENT + ";");
        m.visitVarInsn(Opcodes.ALOAD, 1);
        m.visitMethodInsn(Opcodes.INVOKEVIRTUAL, base, "findUIComponentRecursive", "(L" + COMPONENT + ";L" + filter + ";)L" + COMPONENT + ";", false);
        m.visitInsn(Opcodes.ARETURN);
        m.visitMaxs(3, 2);
        m.visitEnd();
        w.visitEnd();
        return w.toByteArray();
    }
    static Unsafe unsafe;
    static Class<?> button, renderer, text, panel, fixture;
    static String textField, buttonField;
    static java.lang.reflect.Method lookup;
    static Object make(Class<?> c) throws Exception { return unsafe.allocateInstance(c); }
    static void field(Object obj, String name, Object value) throws Exception {
        Field f = obj.getClass().getDeclaredField(name);
        f.setAccessible(true);
        f.set(obj, value);
    }
    static Object button(String value) throws Exception {
        Object b = make(button), r = make(renderer), t = make(text);
        field(t, textField, value);
        field(r, "õö0000", t);
        field(b, buttonField, r);
        return b;
    }
    static Object panel(Object... children) throws Exception {
        Object p = make(panel);
        field(p, "copy", Arrays.asList(children));
        return p;
    }
    static Object find(Object root, String query) throws Exception {
        Object instance = make(fixture);
        field(instance, "root", root);
        return lookup.invoke(instance, query);
    }
    static void check(String name, Object root, String query, Object expected) throws Exception {
        Object actual = find(root, query);
        if (actual != expected) throw new AssertionError(name + ": wrong result");
    }

    static List<AbstractInsnNode> code(String owner, String name, String desc) throws Exception {
        ClassNode node = new ClassNode();
        try (var stream = VerifyTutorialDeployLookup.class.getResourceAsStream("/" + owner + ".class")) {
            if (stream == null) throw new AssertionError("Missing " + owner);
            new ClassReader(stream).accept(node, ClassReader.SKIP_DEBUG | ClassReader.SKIP_FRAMES);
        }
        var method = node.methods.stream().filter(m -> m.name.equals(name) && m.desc.equals(desc))
                .findFirst().orElseThrow(() -> new AssertionError(owner + "." + name + desc));
        return Arrays.stream(method.instructions.toArray()).filter(i -> i.getOpcode() >= 0).toList();
    }

    // Read the two real load sites from the same class path used by the live predicate.
    static void verifySites(boolean rc9, String expected) throws Exception {
        String ui = "com/fs/starfarer/ui/";
        String tutorial = "com/fs/starfarer/tutorial/" + (rc9 ? "oOoO" : "void");
        var action = code(tutorial + "$1", "super", "()V");
        if (!(action.get(60) instanceof LdcInsnNode query) || !expected.equals(query.cst)
                || !(action.get(61) instanceof MethodInsnNode find) || !find.owner.equals(tutorial)
                || !find.name.equals("findButtonWithText") || !find.desc.equals("(Ljava/lang/String;)L" + COMPONENT + ";")
                || action.get(62).getOpcode() != Opcodes.FCONST_0 || action.get(63).getOpcode() != Opcodes.FCONST_0
                || !(action.get(64) instanceof MethodInsnNode arrow) || !arrow.owner.equals(tutorial)
                || !arrow.name.equals("showArrow")) throw new AssertionError("#004217 lookup/arrow drift");

        var dialog = code(ui + "impl/oO0O", rc9 ? "Object" : "õ00000", "(Z)V");
        String buttonType = "L" + ui + (rc9 ? "classnew" : "n") + ";";
        if (!(dialog.get(340) instanceof LdcInsnNode label) || !expected.equals(label.cst)
                || !(dialog.get(346) instanceof MethodInsnNode factory) || factory.getOpcode() != Opcodes.INVOKESTATIC
                || !factory.owner.equals(ui + (rc9 ? "interface" : "Q")) || !factory.name.equals("o00000")
                || !factory.desc.equals("(Ljava/lang/String;Ljava/lang/String;Lcom/fs/starfarer/api/ui/Alignment;"
                        + "Lcom/fs/starfarer/api/ui/CutStyle;Lcom/fs/starfarer/ui/U;)" + buttonType)
                || !(dialog.get(347) instanceof FieldInsnNode field) || field.getOpcode() != Opcodes.PUTFIELD
                || !field.desc.equals(buttonType)) throw new AssertionError("#004887 button factory drift");
        for (int i = 348; i + 1 < dialog.size(); i++) {
            if (dialog.get(i) instanceof FieldInsnNode read && read.getOpcode() == Opcodes.GETFIELD
                    && read.owner.equals(field.owner) && read.name.equals(field.name) && read.desc.equals(field.desc)
                    && dialog.get(i + 1) instanceof MethodInsnNode add && add.name.equals("add")
                    && add.owner.equals(ui + (rc9 ? "z" : "interfacenew"))) {
                Object target = button((String) label.cst);
                check("actual deploy sites", panel(target), (String) query.cst, target);
                return;
            }
        }
        throw new AssertionError("#004887 button no longer added to the panel");
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2 || !(args[0].equals("rc8") || args[0].equals("rc9")) || args[1].isBlank()) {
            throw new IllegalArgumentException("Expected rc8|rc9 and expected button text");
        }
        boolean rc9 = args[0].equals("rc9");
        base = "com/fs/starfarer/tutorial/" + (rc9 ? "String" : "D");
        filter = base + "$Oo";
        textField = rc9 ? "super$new" : "OÒ0000";
        buttonField = rc9 ? "null$return$null" : "ôOÓO00";
        Field f = Unsafe.class.getDeclaredField("theUnsafe");
        f.setAccessible(true);
        unsafe = (Unsafe) f.get(null);
        Loader loader = new Loader();
        button = loader.loadClass("com.fs.starfarer.ui." + (rc9 ? "classnew" : "n"));
        renderer = loader.loadClass("com.fs.starfarer.ui." + (rc9 ? "t" : "u"));
        text = renderer.getDeclaredField("õö0000").getType();
        panel = loader.loadClass("com.fs.starfarer.ui." + (rc9 ? "z" : "interfacenew"));
        fixture = loader.loadClass(FIXTURE.replace('/', '.'));
        lookup = fixture.getMethod("findButtonWithText", String.class);
        verifySites(rc9, args[1]);
        Object en = button("Deploy"), cn = button("部署"), duplicate = button("Deploy");
        check("English exact", panel(en), "Deploy", en);
        check("Chinese exact", panel(cn), "部署", cn);
        check("English query Chinese button", panel(cn), "Deploy", null);
        check("Chinese query English button", panel(en), "部署", null);
        check("case sensitive", panel(en), "deploy", null);
        check("no substring", panel(en), "Deploy!", null);
        check("no whitespace normalization", panel(en), " Deploy", null);
        check("duplicate returns first", panel(en, duplicate), "Deploy", en);
        check("nested depth first", panel(panel(duplicate), en), "Deploy", duplicate);
        check("null query", panel(en), null, null);
        System.out.println("PASS tutorial deploy lookup: " + args[0] + " label=" + args[1] + " cases=11");
    }
}
