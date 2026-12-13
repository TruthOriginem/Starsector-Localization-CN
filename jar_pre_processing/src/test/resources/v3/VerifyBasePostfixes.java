import java.lang.reflect.Method;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;
import java.util.jar.JarFile;
import org.json.JSONArray;
import org.json.JSONObject;
import org.objectweb.asm.*;

/** Run from the repository root with the preprocessed English and translated RC8 API jars. */
public final class VerifyBasePostfixes {
    private static final String BASE = "com/fs/starfarer/api/impl/campaign/intel/bases/";
    private static final String PICKER = "com/fs/starfarer/api/util/WeightedRandomPicker";
    private static List<String> captured;
    private static double draw;
    private static int randomCalls;
    public static double controlledRandom() {
        randomCalls++;
        return draw;
    }
    private static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }
    public static void capture(Object picker) throws Exception {
        check(picker.getClass().getMethod("getRandom").invoke(picker) == null,
                "picker did not use its default random path");
        Method items = picker.getClass().getMethod("getItems");
        Method weight = picker.getClass().getMethod("getWeight", int.class);
        List<?> values = (List<?>) items.invoke(picker);
        captured = new ArrayList<>();
        for (int i = 0; i < values.size(); i++) {
            check(((Float) weight.invoke(picker, i)) == 1f, "unexpected weight at " + i);
            captured.add((String) values.get(i));
        }
    }
    private static final class Loader extends URLClassLoader {
        private final Path jar;
        Loader(Path jar) throws Exception {
            super(new URL[] {jar.toUri().toURL()}, VerifyBasePostfixes.class.getClassLoader());
            this.jar = jar;
        }
        @Override protected synchronized Class<?> loadClass(String name, boolean resolve)
                throws ClassNotFoundException {
            if (!name.equals(PICKER.replace('/', '.'))) return super.loadClass(name, resolve);
            Class<?> type = findLoadedClass(name);
            if (type == null) {
                try {
                    byte[] source = readClass(jar, PICKER);
                    ClassWriter writer = new ClassWriter(0);
                    int[] replacements = {0};
                    new ClassReader(source).accept(new ClassVisitor(Opcodes.ASM9, writer) {
                        @Override public MethodVisitor visitMethod(int access, String method, String desc,
                                String signature, String[] exceptions) {
                            MethodVisitor out = super.visitMethod(access, method, desc, signature, exceptions);
                            if (!method.equals("pick") || !desc.equals("()Ljava/lang/Object;")) return out;
                            return new MethodVisitor(Opcodes.ASM9, out) {
                                @Override public void visitMethodInsn(int opcode, String owner, String name,
                                        String descriptor, boolean itf) {
                                    if (opcode == Opcodes.INVOKESTATIC && owner.equals("java/lang/Math")
                                            && name.equals("random") && descriptor.equals("()D")) {
                                        replacements[0]++;
                                        super.visitMethodInsn(opcode, "VerifyBasePostfixes", "controlledRandom", "()D", false);
                                    } else {
                                        super.visitMethodInsn(opcode, owner, name, descriptor, itf);
                                    }
                                }
                            };
                        }
                    }, 0);
                    check(replacements[0] == 2, "expected both Math.random call sites, got " + replacements[0]);
                    byte[] bytes = writer.toByteArray();
                    type = defineClass(name, bytes, 0, bytes.length);
                } catch (Exception e) {
                    throw new ClassNotFoundException(name, e);
                }
            }
            if (resolve) resolveClass(type);
            return type;
        }
        Class<?> define(byte[] bytes) { return defineClass(null, bytes, 0, bytes.length); }
    }
    private static byte[] readClass(Path jar, String owner) throws Exception {
        try (JarFile file = new JarFile(jar.toFile())) {
            var entry = file.getJarEntry(owner + ".class");
            check(entry != null, "missing class " + owner);
            try (var in = file.getInputStream(entry)) { return in.readAllBytes(); }
        }
    }
    private record Extracted(Method method, List<String> constants) {}
    private static Extracted extract(Path jar, String owner, Loader loader) throws Exception {
        byte[] source = readClass(jar, owner);
        String generated = "Probe" + owner.substring(owner.lastIndexOf('/') + 1);
        ClassWriter writer = new ClassWriter(ClassWriter.COMPUTE_MAXS);
        writer.visit(Opcodes.V17, Opcodes.ACC_PUBLIC, generated, null, "java/lang/Object", null);
        List<String> constants = new ArrayList<>();
        int[] counts = new int[3];
        new ClassReader(source).accept(new ClassVisitor(Opcodes.ASM9) {
            @Override public MethodVisitor visitMethod(int access, String name, String desc, String sig, String[] exceptions) {
                if (!name.equals("pickPostfix") || !desc.equals("()Ljava/lang/String;")) return null;
                check((access & Opcodes.ACC_STATIC) == 0, "unexpected static method");
                counts[0]++;
                MethodVisitor out = writer.visitMethod(Opcodes.ACC_PUBLIC | Opcodes.ACC_STATIC, "pick", "()Ljava/lang/String;", null, null);
                return new MethodVisitor(Opcodes.ASM9, out) {
                    @Override public void visitVarInsn(int opcode, int var) {
                        check(var != 0, "pickPostfix uses this");
                        super.visitVarInsn(opcode, var);
                    }
                    @Override public void visitIincInsn(int var, int inc) {
                        check(var != 0, "pickPostfix modifies this");
                        super.visitIincInsn(var, inc);
                    }
                    @Override public void visitLdcInsn(Object value) {
                        if (value instanceof String s) constants.add(s);
                        super.visitLdcInsn(value);
                    }
                    @Override public void visitMethodInsn(int opcode, String target, String name, String desc, boolean itf) {
                        if (target.equals(PICKER) && name.equals("<init>") && desc.equals("()V")) {
                            counts[1]++;
                            super.visitMethodInsn(opcode, target, name, desc, itf);
                        } else {
                            if (target.equals(PICKER) && name.equals("pick") && desc.equals("()Ljava/lang/Object;")) {
                                counts[2]++;
                                super.visitInsn(Opcodes.DUP);
                                super.visitMethodInsn(Opcodes.INVOKESTATIC, "VerifyBasePostfixes", "capture", "(Ljava/lang/Object;)V", false);
                            }
                            super.visitMethodInsn(opcode, target, name, desc, itf);
                        }
                    }
                };
            }
        }, ClassReader.SKIP_DEBUG | ClassReader.SKIP_FRAMES);
        writer.visitEnd();
        check(Arrays.equals(counts, new int[] {1, 1, 1}), "unexpected method shape " + Arrays.toString(counts));
        return new Extracted(loader.define(writer.toByteArray()).getMethod("pick"), constants);
    }
    private static Map<String, String> pairs(String owner, List<String> originals) throws Exception {
        JSONArray rows = new JSONArray(Files.readString(Path.of("para_tranz/output/starfarer.api.json"), StandardCharsets.UTF_8));
        Map<String, String> wanted = new LinkedHashMap<>();
        for (String original : originals) {
            check(!wanted.containsKey(original), "duplicate postfix " + original);
            wanted.put(original, null);
        }
        String prefix = "starfarer.api.jar:" + owner + ".class#";
        for (int i = 0; i < rows.length(); i++) {
            JSONObject row = rows.getJSONObject(i);
            String original = row.getString("original");
            if (!wanted.containsKey(original) || !row.getString("key").equals(prefix + JSONObject.quote(original))) continue;
            check(wanted.get(original) == null, "duplicate key " + original);
            String translation = row.getString("translation");
            check(row.getString("context").contains("词条格式：v2"), "not v2 " + original);
            check(!translation.isBlank() && !translation.equals(original), "missing translation " + original);
            wanted.put(original, translation);
        }
        for (var entry : wanted.entrySet()) check(entry.getValue() != null, "missing key " + entry.getKey());
        return wanted;
    }
    private static String run(Extracted method, double value, List<String> order) throws Exception {
        check(value >= 0d && value < 1d, "draw outside Math.random range");
        draw = value;
        randomCalls = 0;
        captured = null;
        String result = (String) method.method().invoke(null);
        check(randomCalls == 1, "unexpected Math.random calls " + randomCalls);
        check(order.equals(captured), "picker storage order differs");
        return result;
    }
    private static int index(double value, int count) {
        float target = (float) (value * count);
        for (int i = 0; i < count; i++) if (target <= i + 1) return i;
        return count - 1;
    }
    private static void verify(Path english, Path chinese, String simple, int count) throws Exception {
        String owner = BASE + simple;
        try (Loader enLoader = new Loader(english); Loader zhLoader = new Loader(chinese)) {
            Extracted en = extract(english, owner, enLoader);
            Extracted zh = extract(chinese, owner, zhLoader);
            check(en.constants().size() == count && zh.constants().size() == count, "wrong postfix count " + simple);
            Map<String, String> mapping = pairs(owner, en.constants());
            List<String> translated = new ArrayList<>();
            for (String original : en.constants()) translated.add(mapping.get(original));
            check(translated.equals(zh.constants()), "translated constants/order mismatch " + simple);
            Set<Double> draws = new LinkedHashSet<>();
            draws.add(0d);
            draws.add(Math.nextUp(0d));
            draws.add(Math.nextDown(1d));
            for (int i = 0; i < count; i++) draws.add((i + .5d) / count);
            for (int i = 1; i < count; i++) {
                // Exercise the float target immediately below, at and above each integer.
                for (float target : new float[] {Math.nextDown((float) i), (float) i,
                        Math.nextUp((float) i)}) {
                    double value = (double) target / count;
                    draws.add(value);
                    draws.add(Math.nextDown(value));
                    draws.add(Math.nextUp(value));
                }
            }
            // Values near one can round the float target up to the total weight.
            double lastBoundary = (double) Math.nextDown((float) count) / count;
            draws.add(lastBoundary);
            draws.add(Math.nextUp(lastBoundary));
            draws.add((lastBoundary + 1d) / 2d);
            check((float) (Math.nextDown(1d) * count) == count, "near-one rounding not covered");
            for (double value : draws) {
                int selected = index(value, count);
                check(run(en, value, en.constants()).equals(en.constants().get(selected)), "English result " + simple + " " + value);
                check(run(zh, value, translated).equals(translated.get(selected)), "Chinese result " + simple + " " + value);
            }
            System.out.println(simple + ": " + count + " v2 pairs, " + draws.size() + " controlled draws per jar; order, weights, returns and boundaries OK");
        }
    }
    public static void main(String[] args) throws Exception {
        check(args.length == 2, "expected preprocessed-English.jar translated-shadow.jar");
        Path en = Path.of(args[0]);
        Path zh = Path.of(args[1]);
        verify(en, zh, "PirateBaseIntel", 52);
        verify(en, zh, "LuddicPathBaseIntel", 22);
    }
}
