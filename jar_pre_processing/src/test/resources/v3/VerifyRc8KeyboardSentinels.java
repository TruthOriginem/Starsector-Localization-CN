import java.io.File;
import java.lang.reflect.*;
import java.nio.file.Path;
import java.util.*;

/**
 * JDK 17, RC8 only. Compile with javac -encoding UTF-8 -d DIR this-file.
 * java -cp DIR VerifyRc8KeyboardSentinels --original-cp CP --shadow-cp CP
 *     [--candidate-cp CP]
 * Each CP must contain exactly one starfarer_obf.jar, its matching API jar,
 * and the RC8 dependencies (including LWJGL, log4j and fs.common). Do not put
 * another version of either game jar in the same CP. Windows separates CP
 * entries with semicolons. Candidate retains English sentinel comparisons and
 * adds private static synthetic rc8DisplayName to each display owner.
 * Child VMs use -Xverify:none: RC8 has obfuscated member names rejected by
 * JDK 17's verifier. This weakens bytecode verification, not the assertions.
 * No game window, settings files or native input are needed.
 */
public class VerifyRc8KeyboardSentinels {
    private static final String SEG = "Oo" + "O".repeat(254);
    private static final String PREFIX = "com.fs.starfarer.title." + SEG + ".";
    private static final String MANAGER = PREFIX + SEG;

    public static void main(String[] args) throws Exception {
        if (args.length == 2 && args[0].equals("--child")) {
            probe(args[1]);
            return;
        }
        Map<String, String> options = new LinkedHashMap<>();
        if (args.length % 2 != 0) throw new IllegalArgumentException("Expected option/classpath pairs");
        for (int i = 0; i < args.length; i += 2) {
            if (!Set.of("--original-cp", "--shadow-cp", "--candidate-cp").contains(args[i])
                    || options.putIfAbsent(args[i], args[i + 1]) != null || args[i + 1].isBlank())
                throw new IllegalArgumentException("Invalid or duplicate option: " + args[i]);
        }
        for (String required : List.of("--original-cp", "--shadow-cp"))
            if (!options.containsKey(required)) throw new IllegalArgumentException("Missing " + required);
        String self = Path.of(VerifyRc8KeyboardSentinels.class.getProtectionDomain()
                .getCodeSource().getLocation().toURI()).toString();
        String java = Path.of(System.getProperty("java.home"), "bin", "java").toString();
        for (var entry : options.entrySet()) {
            String mode = entry.getKey().substring(2, entry.getKey().length() - 3);
            Process process = new ProcessBuilder(java, "-Xverify:none", "-Dfile.encoding=UTF-8", "-cp",
                    self + File.pathSeparator + entry.getValue(),
                    VerifyRc8KeyboardSentinels.class.getName(), "--child", mode)
                    .inheritIO().start();
            int status = process.waitFor();
            if (status != 0) throw new AssertionError(mode + " child failed: " + status);
        }
        System.out.println("PASS all requested modes");
    }

    private static void eq(String what, Object expected, Object actual) {
        if (!Objects.equals(expected, actual))
            throw new AssertionError(what + ": expected=" + expected + ", actual=" + actual);
        System.out.println("  " + what + " = " + actual);
    }

    private static void probe(String mode) throws Exception {
        if (!Set.of("original", "shadow", "candidate").contains(mode))
            throw new IllegalArgumentException("Unknown mode " + mode);
        String marker = mode.equals("shadow") ? "<未指定>" : "<none>";
        String nullName = mode.equals("original") ? "<none>" : "<未指定>";
        String resource = MANAGER.replace('.', '/') + ".class";
        List<java.net.URL> matches = Collections.list(ClassLoader.getSystemResources(resource));
        if (matches.size() != 1) throw new AssertionError("Expected exactly one manager class, found " + matches);
        System.out.println("MODE " + mode + " source=" + matches.get(0));
        Class<?> manager = Class.forName(MANAGER);
        Class<?> binding = Class.forName(MANAGER + "$Oo");
        Class<?> action = Class.forName(MANAGER + "$oo");
        Class<?> display = Class.forName(PREFIX + "C");
        Class<?> keys = Class.forName(PREFIX + "oOOO");
        keys.getMethod("super").invoke(null);
        Method keyName = keys.getMethod("Ò00000", int.class);
        Method getName = display.getMethod("getName", binding);
        List<Method> helpers = new ArrayList<>();
        for (String owner : List.of(PREFIX + "C", "com.fs.starfarer.tutorial.OoOO",
                "com.fs.starfarer.tutorial.super", "com.fs.starfarer.tutorial.void")) {
            Class<?> type = Class.forName(owner, false, ClassLoader.getSystemClassLoader());
            List<Method> found = Arrays.stream(type.getDeclaredMethods())
                    .filter(method -> method.getName().equals("rc8DisplayName")).toList();
            if (!mode.equals("candidate")) {
                if (!found.isEmpty()) throw new AssertionError("Unexpected helper in " + owner);
                System.out.println("  helper absent: " + owner);
                continue;
            }
            if (found.size() != 1) throw new AssertionError("Expected one helper in " + owner + ": " + found);
            Method helper = found.get(0);
            if (helper.getReturnType() != String.class || !Arrays.equals(helper.getParameterTypes(), new Class<?>[]{binding})
                    || !Modifier.isPrivate(helper.getModifiers()) || !Modifier.isStatic(helper.getModifiers())
                    || !helper.isSynthetic())
                throw new AssertionError("Invalid helper signature or modifiers in " + owner);
            helper.setAccessible(true);
            helpers.add(helper);
            eq(owner + " helper(null)", nullName, helper.invoke(null, new Object[]{null}));
        }
        Method bindingName = manager.getMethod("o00000", binding);
        Method actionName = manager.getMethod("Ô00000", action);
        Object control = action.getEnumConstants()[0];
        Constructor<?> ctor = binding.getConstructor(action, int.class, boolean.class, boolean.class, boolean.class);
        Class<?> pairType = Class.forName("com.fs.util.container.Pair");
        Constructor<?> pair = pairType.getConstructor(Object.class, Object.class);
        @SuppressWarnings("unchecked")
        Map<Object, Object> bindings = (Map<Object, Object>) manager.getMethod("Ø00000").invoke(null);
        eq("getName(null)", nullName, getName.invoke(null, new Object[]{null}));
        eq("binding(null)", null, bindingName.invoke(null, new Object[]{null}));
        bindings.clear();
        eq("action missing", null, actionName.invoke(null, control));
        for (int code : new int[]{-1, 0, 3}) {
            Object b = ctor.newInstance(control, code, false, false, false);
            String expected = code == 3 ? "2" : marker;
            eq("key " + code, expected, keyName.invoke(null, code));
            eq("name " + code, expected, getName.invoke(null, b));
            for (Method helper : helpers)
                eq(helper.getDeclaringClass().getName() + " helper " + code, code == 3 ? expected : nullName, helper.invoke(null, b));
            Object result = code == 3 ? expected : null;
            eq("binding " + code, result, bindingName.invoke(null, b));
            bindings.put(control, pair.newInstance(b, null));
            eq("action primary " + code, result, actionName.invoke(null, control));
            bindings.put(control, pair.newInstance(null, b));
            eq("action fallback " + code, result, actionName.invoke(null, control));
        }
        Object modified = ctor.newInstance(control, -1, true, true, true);
        String modifiedName = (String) getName.invoke(null, modified);
        eq("modified sentinel name", "Ctrl-Alt-Shift-" + marker, modifiedName);
        for (Method helper : helpers)
            eq(helper.getDeclaringClass().getName() + " helper modified sentinel", modifiedName, helper.invoke(null, modified));
        eq("modified sentinel binding", modifiedName, bindingName.invoke(null, modified));
        bindings.put(control, pair.newInstance(modified, null));
        eq("modified sentinel action", modifiedName, actionName.invoke(null, control));
        binding.getMethod("oO0000").invoke(modified);
        eq("clear code", -1, binding.getMethod("class").invoke(modified));
        for (String getter : List.of("Ö00000", "null", "ÓO0000"))
            eq("clear modifier " + getter, false, binding.getMethod(getter).invoke(modified));
        eq("clear name", marker, getName.invoke(null, modified));
        eq("clear binding", null, bindingName.invoke(null, modified));
        eq("clear action", null, actionName.invoke(null, control));
        for (Method helper : helpers) {
            eq(helper.getDeclaringClass().getName() + " helper clear", nullName, helper.invoke(null, modified));
            for (int code : new int[]{-1, 0, 3}) {
                for (int bits = 1; bits < 8; bits++) {
                    Object b = ctor.newInstance(control, code, (bits & 1) != 0,
                            (bits & 2) != 0, (bits & 4) != 0);
                    String name = (String) getName.invoke(null, b);
                    if (!name.endsWith(code == 3 ? "2" : marker) || name.equals(marker))
                        throw new AssertionError("Unexpected modified name: " + name);
                    eq(helper.getDeclaringClass().getName() + " helper modified " + code + "/" + bits, name, helper.invoke(null, b));
                }
            }
        }
        // Negative control: alter only the in-memory producer mapping. The real
        // equality consumers must reveal the mismatch; no archive is modified.
        Field namesField = keys.getDeclaredField("o00000");
        namesField.setAccessible(true);
        @SuppressWarnings("unchecked")
        Map<Integer, String> names = (Map<Integer, String>) namesField.get(null);
        if (names.containsKey(-1)) throw new AssertionError("-1 unexpectedly pre-mapped");
        names.put(-1, "probe-producer-drift");
        try {
            Object drift = ctor.newInstance(control, -1, false, false, false);
            bindings.put(control, pair.newInstance(drift, null));
            eq("negative producer drift binding", "probe-producer-drift", bindingName.invoke(null, drift));
            eq("negative producer drift action", "probe-producer-drift", actionName.invoke(null, control));
            for (Method helper : helpers)
                eq(helper.getDeclaringClass().getName() + " helper producer drift", "probe-producer-drift",
                        helper.invoke(null, drift));
        } finally {
            names.remove(-1);
        }
        System.out.println("PASS " + mode);
    }
}
