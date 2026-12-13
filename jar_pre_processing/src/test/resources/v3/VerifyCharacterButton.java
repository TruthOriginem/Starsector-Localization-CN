import java.io.InputStream;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.nio.file.Path;
import java.util.Objects;
import java.util.zip.ZipFile;
import org.objectweb.asm.*;
import org.objectweb.asm.tree.*;

/** Runs the jar's actual advanceImpl branches with isolated, instrumented dependencies. */
public final class VerifyCharacterButton {
    private static int points, writes, flashes, superCalls;
    private static boolean opened, present, bounce;
    private static String label;
    private static Object fader;
    private static final Object TOKEN = new Object();

    public static void advance(Object self, float elapsed) { superCalls++; }
    public static Object button(Object self, Object id) { return present ? TOKEN : null; }
    public static Object engine() { return TOKEN; }
    public static Object chain(Object self) { Objects.requireNonNull(self); return TOKEN; }
    public static int points(Object self) { Objects.requireNonNull(self); return points; }
    public static boolean opened(Object self) { Objects.requireNonNull(self); return opened; }
    public static Object renderer(Object self) { Objects.requireNonNull(self); return TOKEN; }
    public static void text(Object self, String value) { Objects.requireNonNull(self); label = value; writes++; }
    public static Object fader(Object self) { Objects.requireNonNull(self); return fader; }
    public static void flash(Object self, boolean enabled, float in, float out) {
        Objects.requireNonNull(self);
        check(!enabled && in == .25f && out == .25f, "unexpected flash arguments");
        flashes++; fader = TOKEN;
    }
    public static void bounce(Object self, boolean value) { Objects.requireNonNull(self); bounce = value; }
    private static void check(boolean value, String message) { if (!value) throw new AssertionError(message); }
    private static final String BRIDGE = Type.getInternalName(VerifyCharacterButton.class);

    private static Method load(String version, Path jar) throws Exception {
        String owner = "com/fs/starfarer/ui/newui/" + (version.equals("rc8") ? "thissuper" : "returnsuper");
        ClassNode source = new ClassNode();
        try (ZipFile zip = new ZipFile(jar.toFile())) {
            var entry = Objects.requireNonNull(zip.getEntry(owner + ".class"), "missing target class");
            try (InputStream in = zip.getInputStream(entry)) { new ClassReader(in).accept(source, ClassReader.SKIP_FRAMES); }
        }
        MethodNode original = source.methods.stream().filter(m -> m.name.equals("advanceImpl") && m.desc.equals("(F)V"))
                .findFirst().orElseThrow(() -> new IllegalArgumentException("missing advanceImpl(F)V"));
        String generated = "CharacterButtonProbeTarget";
        ClassNode target = new ClassNode(); target.version = Opcodes.V17; target.access = Opcodes.ACC_PUBLIC;
        target.name = generated; target.superName = "java/lang/Object";
        MethodNode method = new MethodNode(Opcodes.ACC_PUBLIC | Opcodes.ACC_STATIC, "run", "(Ljava/lang/Object;F)V", null, null);
        original.accept(method);
        int constants = 0, calls = 0, fields = 0, casts = 0;
        for (AbstractInsnNode n = method.instructions.getFirst(); n != null;) {
            AbstractInsnNode next = n.getNext();
            if (n instanceof LdcInsnNode ldc && ldc.cst instanceof String) constants++;
            if (n instanceof FieldInsnNode field) {
                check(field.getOpcode() == Opcodes.GETSTATIC && field.name.equals("CHARACTER")
                        && field.owner.equals("com/fs/starfarer/api/campaign/CoreUITabId"), "unexpected field " + field.name);
                method.instructions.set(n, new InsnNode(Opcodes.ACONST_NULL)); fields++;
            } else if (n instanceof TypeInsnNode type) {
                check(type.getOpcode() == Opcodes.CHECKCAST, "unexpected type instruction");
                method.instructions.remove(n); casts++;
            } else if (n instanceof MethodInsnNode call) {
                String name = call.name, bridge, desc;
                switch (name) {
                    case "advanceImpl" -> { bridge = "advance"; desc = "(Ljava/lang/Object;F)V"; }
                    case "getButton" -> { bridge = "button"; desc = "(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;"; }
                    case "getInstance" -> { bridge = "engine"; desc = "()Ljava/lang/Object;"; }
                    case "getCharacterData", "getPerson", "getStats", "getUIData" -> { bridge = "chain"; desc = "(Ljava/lang/Object;)Ljava/lang/Object;"; }
                    case "getPoints" -> { bridge = "points"; desc = "(Ljava/lang/Object;)I"; }
                    case "isOpenedCharacterTabSinceLevelUp" -> { bridge = "opened"; desc = "(Ljava/lang/Object;)Z"; }
                    case "getRenderer" -> { bridge = "renderer"; desc = "(Ljava/lang/Object;)Ljava/lang/Object;"; }
                    case "Object" -> { bridge = "text"; desc = "(Ljava/lang/Object;Ljava/lang/String;)V"; }
                    case "getFlashFader" -> { bridge = "fader"; desc = "(Ljava/lang/Object;)Ljava/lang/Object;"; }
                    case "flash" -> { bridge = "flash"; desc = "(Ljava/lang/Object;ZFF)V"; }
                    case "setBounceUp" -> { bridge = "bounce"; desc = "(Ljava/lang/Object;Z)V"; }
                    case "OÒ0000", "this.new" -> {
                        boolean rc8 = version.equals("rc8");
                        check(name.equals(rc8 ? "OÒ0000" : "this.new")
                                && call.owner.equals("com/fs/starfarer/ui/" + (rc8 ? "u" : "t"))
                                && call.desc.startsWith("()Lcom/fs/graphics/"), "unexpected renderer access");
                        bridge = "chain"; desc = "(Ljava/lang/Object;)Ljava/lang/Object;";
                    }
                    default -> throw new AssertionError("unrecognized call " + call.owner + "." + name + call.desc);
                }
                method.instructions.set(n, new MethodInsnNode(Opcodes.INVOKESTATIC, BRIDGE, bridge, desc, false)); calls++;
            }
            n = next;
        }
        check(constants == 2 && calls == 23 && fields == 1 && casts == 2,
                "unexpected target shape: strings=" + constants + " calls=" + calls + " fields=" + fields + " casts=" + casts);
        target.methods.add(method);
        ClassWriter writer = new ClassWriter(ClassWriter.COMPUTE_FRAMES | ClassWriter.COMPUTE_MAXS);
        target.accept(writer); byte[] bytes = writer.toByteArray();
        Class<?> c = new ClassLoader(VerifyCharacterButton.class.getClassLoader()) {
            Class<?> define() { return defineClass(generated, bytes, 0, bytes.length); }
        }.define();
        return c.getMethod("run", Object.class, float.class);
    }
    private static void run(Method m) throws Exception {
        try { m.invoke(null, TOKEN, .1f); }
        catch (InvocationTargetException e) {
            if (e.getCause() instanceof RuntimeException x) throw x;
            if (e.getCause() instanceof Error x) throw x;
            throw e;
        }
    }
    private static void state(Method m, int p, boolean o, String expected, int expectedWrites, int expectedFlashes, boolean expectedBounce) throws Exception {
        points = p; opened = o; run(m);
        check(Objects.equals(label, expected), "label expected=" + expected + " actual=" + label);
        check(writes == expectedWrites && flashes == expectedFlashes && bounce == expectedBounce,
                "state mismatch writes=" + writes + " flashes=" + flashes + " bounce=" + bounce);
    }
    public static void main(String[] args) throws Exception {
        if (args.length != 3 || !(args[0].equals("rc8") || args[0].equals("rc9"))) {
            System.err.println("Usage: VerifyCharacterButton rc8|rc9 <OBF jar path> <ordinary label>"); System.exit(2);
        }
        Method method = load(args[0], Path.of(args[1])); String normal = args[2], plus = normal + " +";
        present = true; points = 0; opened = false; fader = null; bounce = false; writes = flashes = superCalls = 0;
        state(method, 0, false, normal, 1, 0, false);
        state(method, -1, false, normal, 2, 0, false);
        state(method, 1, false, plus, 3, 1, true);
        state(method, 2, false, plus, 4, 1, true);
        state(method, 2, true, normal, 5, 1, false);
        state(method, 2, true, normal, 6, 1, false);
        state(method, 2, false, plus, 7, 1, false);
        state(method, 0, false, normal, 8, 1, false);
        for (int p : new int[] {0, 1}) for (boolean o : new boolean[] {false, true}) {
            present = false; points = p; opened = o;
            try { run(method); throw new AssertionError("missing button did not throw: points=" + p + " opened=" + o); }
            catch (NullPointerException expected) { /* matches invokevirtual on the missing button */ }
        }
        check(superCalls == 12 && writes == 8 && flashes == 1, "unexpected call counts");
        System.out.println("PASS " + args[0] + " normal=" + normal + " plus=" + plus
                + " writes=" + writes + " flashes=" + flashes + " missingButtonNPE=4 superCalls=" + superCalls);
    }
}
