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

/** Run from the repository root or jar_pre_processing/ with paired RC8 API jars and optionally obfuscated jars and BMFonts. */
public final class VerifyBasePostfixes {
    private static final Path SNAPSHOTS = Files.isDirectory(Path.of("jar_pre_processing"))
            ? Path.of("data/snapshots") : Path.of("../data/snapshots");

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
    private static Extracted extract(Path jar, String owner, Loader loader, String targetMethod) throws Exception {
        byte[] source = readClass(jar, owner);
        String generated = "Probe" + owner.substring(owner.lastIndexOf('/') + 1);
        ClassWriter writer = new ClassWriter(ClassWriter.COMPUTE_MAXS);
        writer.visit(Opcodes.V17, Opcodes.ACC_PUBLIC, generated, null, "java/lang/Object", null);
        List<String> constants = new ArrayList<>();
        int[] counts = new int[3];
        new ClassReader(source).accept(new ClassVisitor(Opcodes.ASM9) {
            @Override public MethodVisitor visitMethod(int access, String name, String desc, String sig, String[] exceptions) {
                if (!name.equals(targetMethod) || !desc.equals("()Ljava/lang/String;")) return null;
                check((access & Opcodes.ACC_STATIC) == 0, "unexpected static method");
                counts[0]++;
                MethodVisitor out = writer.visitMethod(Opcodes.ACC_PUBLIC | Opcodes.ACC_STATIC, "pick", "()Ljava/lang/String;", null, null);
                return new MethodVisitor(Opcodes.ASM9, out) {
                    @Override public void visitVarInsn(int opcode, int var) {
                        check(var != 0, targetMethod + " uses this");
                        super.visitVarInsn(opcode, var);
                    }
                    @Override public void visitIincInsn(int var, int inc) {
                        check(var != 0, targetMethod + " modifies this");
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
    private static Map<String, String> pairs(String owner, List<String> originals, String jarName, Set<String> unmanaged) throws Exception {
        JSONArray rows = new JSONArray(Files.readString(SNAPSHOTS.resolve(jarName + ".json"), StandardCharsets.UTF_8));
        Map<String, String> wanted = new LinkedHashMap<>();
        for (String original : originals) {
            check(!wanted.containsKey(original), "duplicate postfix " + original);
            wanted.put(original, null);
        }
        String prefix = jarName + ".jar:" + owner + ".class#";
        for (int i = 0; i < rows.length(); i++) {
            JSONObject row = rows.getJSONObject(i);
            String original = row.getString("original");
            String key = row.getString("key");
            if (!key.startsWith(prefix)) continue;
            for (String forbidden : unmanaged) {
                String baseKey = prefix + JSONObject.quote(forbidden);
                check(!key.equals(baseKey) && !key.startsWith(baseKey + ":"),
                        "unexpected managed key " + key);
            }
            if (!wanted.containsKey(original) || !key.equals(prefix + JSONObject.quote(original))) continue;
            check(wanted.get(original) == null, "duplicate key " + original);
            String translation = row.getString("translation");
            check(row.getString("context").contains("词条格式：v2"), "not v2 " + original);
            check(!translation.isBlank() && !translation.equals(original), "missing translation " + original);
            wanted.put(original, translation);
        }
        for (String original : unmanaged) {
            check(wanted.containsKey(original), "missing unmanaged identity " + original);
            wanted.put(original, original);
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
    private static List<String> verify(Path englishApi, Path chineseApi, Path english, Path chinese,
            String owner, String method, String jarName, int count, Map<Integer, String> unmanagedSlots) throws Exception {
        String simple = owner.substring(owner.lastIndexOf('/') + 1) + "." + method;
        try (Loader enLoader = new Loader(englishApi); Loader zhLoader = new Loader(chineseApi)) {
            Extracted en = extract(english, owner, enLoader, method);
            Extracted zh = extract(chinese, owner, zhLoader, method);
            check(en.constants().size() == count && zh.constants().size() == count, "wrong postfix count " + simple);
            for (var slot : unmanagedSlots.entrySet()) {
                check(en.constants().get(slot.getKey()).equals(slot.getValue()),
                        "unmanaged slot identity changed at " + slot.getKey());
            }
            Map<String, String> mapping = pairs(owner, en.constants(), jarName, Set.copyOf(unmanagedSlots.values()));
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
            System.out.println(simple + ": " + count + " slots, " + (count - unmanagedSlots.size()) + " v2 pairs, " + draws.size() + " controlled draws per jar; order, weights, returns and boundaries OK");
            return translated;
        }
    }

    // The input widget checks each UTF-16 char against the font. This does not measure a complete name.
    private static void checkGlyphs(Path font, List<String> postfixes) throws Exception {
        var needed = new TreeSet<Integer>();
        (" _" + String.join("", postfixes)).chars().forEach(needed::add);
        int count = needed.size();
        var glyph = java.util.regex.Pattern.compile("^char\\s+id=(\\d+)\\s");
        for (String line : Files.readAllLines(font, StandardCharsets.UTF_8)) {
            var match = glyph.matcher(line);
            if (match.find()) needed.remove(Integer.parseInt(match.group(1)));
        }
        check(needed.isEmpty(), "missing character IDs in " + font + ": " + needed);
        System.out.println(font + ": " + count + " faction postfix, space and cursor glyphs present");
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 2 || args.length >= 4,
                "expected English-API.jar translated-API.jar [English-obf.jar translated-obf.jar [font.fnt ...]]");
        Path en = Path.of(args[0]);
        Path zh = Path.of(args[1]);
        verify(en, zh, en, zh, BASE + "PirateBaseIntel", "pickPostfix", "starfarer.api", 52, Map.of());
        verify(en, zh, en, zh, BASE + "LuddicPathBaseIntel", "pickPostfix", "starfarer.api", 22, Map.of());
        if (args.length >= 4) {
            var postfixes = verify(en, zh, Path.of(args[2]), Path.of(args[3]),
                    "com/fs/starfarer/campaign/ui/marketinfo/o0Oo", "OÖ0000",
                    "starfarer_obf", 78, Map.of(52, "Inc", 56, "MC"));
            for (int i = 4; i < args.length; i++) checkGlyphs(Path.of(args[i]), postfixes);
        }
    }
}
