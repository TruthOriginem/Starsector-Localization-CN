package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.KeyboardNameDisplayPatch.*;
import static org.junit.jupiter.api.Assertions.*;
import static org.junit.jupiter.api.Assumptions.assumeTrue;
import static org.objectweb.asm.Opcodes.*;

import java.io.File;
import java.io.IOException;
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Base64;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.zip.ZipFile;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;

class KeyboardNameDisplayPatchTest {
    @TempDir Path temp;
    private static final String OBF = "starfarer_obf.jar";
    private static final String MID_PANEL = "shadow/starfarer_obf/class_000447";
    private static final String MID_KEYS = "shadow/starfarer_obf/class_000454";
    private static final String MID_MANAGER = "shadow/starfarer_obf/class_000605";
    private static final String MID_ACTION_METHOD = "review_site_005233";
    private static final String MID_ACTION_DESC = "(Lshadow/starfarer_obf/class_000453;)Ljava/lang/String;";
    private static final String CODEX_KEY = OBF + "#005233";
    private static final String NONE = "<none>";
    private static final String LABEL = "<未指定>";

    @Test
    void protectsInternalKeysBothResolvedComparisonsAndTheOnlySource() {
        for (String id : List.of("003865", "003866", "004003", "004004")) {
            reject(OBF + "#" + id, "other", "m", "()V", 0);
        }
        reject("alias", MANAGER, "Ô00000", ACTION_DESC, 15);
        reject("alias", MANAGER, "Ô00000", ACTION_DESC, 26);
        reject("alias", MANAGER, "o00000", GET_NAME_DESC, 7);
        for (String owner : List.of(KEYS, MID_KEYS)) {
            for (int at : List.of(13, 17, 23)) reject("alias", owner, "Ò00000", KEY_DESC, at);
        }
        reject("alias", PANEL, "getName", GET_NAME_DESC, 2);
        reject("alias", MID_PANEL, "method_000746", GET_NAME_DESC, 2);
        reject(SOURCE, PANEL, "getName", GET_NAME_DESC, 14);
        reject(SOURCE, KEYS, "o00000", "()V", 88);
        checkOrdinaryBinding(SOURCE, PANEL, "getName", GET_NAME_DESC, 2);
        checkOrdinaryBinding(SOURCE, MID_PANEL, "method_000746", GET_NAME_DESC, 2);
        checkOrdinaryBinding(OBF + "#003829", PANEL, "startFlashing", "(L" + BINDING + ";)V", 24);
        checkOrdinaryBinding(OBF + "#003996", MID_KEYS, "method_000760", "()V", 88);
        checkOrdinaryBinding(OBF + "#004056", "com/fs/starfarer/tutorial/new", "createScript", "()V", 295);
    }

    @Test
    void onlyCodexFallbackAcceptsItsOwnKeyInBothNamespaces() {
        checkOrdinaryBinding(CODEX_KEY, MANAGER, "Ô00000", ACTION_DESC, 26);
        checkOrdinaryBinding(CODEX_KEY, MID_MANAGER, MID_ACTION_METHOD, MID_ACTION_DESC, 26);
        for (int at : List.of(15, 25, 27)) {
            reject(CODEX_KEY, MANAGER, "Ô00000", ACTION_DESC, at);
            reject(CODEX_KEY, MID_MANAGER, MID_ACTION_METHOD, MID_ACTION_DESC, at);
        }
        reject("alias", MID_MANAGER, MID_ACTION_METHOD, MID_ACTION_DESC, 26);
        reject(CODEX_KEY, MID_MANAGER, MID_ACTION_METHOD, ACTION_DESC, 26);
        reject(CODEX_KEY, MANAGER, "Ô00000", GET_NAME_DESC, 26);
        reject(CODEX_KEY, MANAGER, "o00000", ACTION_DESC, 26);
        reject(CODEX_KEY, "other", "Ô00000", ACTION_DESC, 26);
        reject(CODEX_KEY, MANAGER, "o00000", GET_NAME_DESC, 7);
    }

    private static void reject(String key, String owner, String method, String desc, int at) {
        assertThrows(IllegalArgumentException.class, () -> checkOrdinaryBinding(key, owner, method, desc, at));
    }

    @Test
    void derivesOnlyFourReviewedOperandsOrKeepsTheWholeEnglishGroup() {
        assertTrue(derivedWrites(null).isEmpty());
        for (String bad : List.of("", " ", "<　>", NONE, "UNBOUND", "Space", "Ctrl-<空>", "unknown_99999")) {
            assertThrows(IllegalArgumentException.class, () -> derivedWrites(change(bad)), bad);
        }
        assertThrows(IllegalArgumentException.class,
                () -> derivedWrites(new OrdinaryShadowMain.LiteralChange("unrelated", LABEL)));
        String custom = "<自定义空键>";
        var writes = derivedWrites(change(custom));
        assertEquals(List.of(new DerivedWrite(KEYS, "Ò00000", KEY_DESC, 13, custom),
                new DerivedWrite(KEYS, "Ò00000", KEY_DESC, 23, custom),
                new DerivedWrite(MANAGER, "Ô00000", ACTION_DESC, 15, custom),
                new DerivedWrite(MANAGER, "o00000", GET_NAME_DESC, 7, custom)), writes);
        for (var write : writes) {
            assertEquals(OBF + "#003828", write.key());
            assertEquals(NONE, write.expected());
        }
    }

    private static OrdinaryShadowMain.LiteralChange change(String text) {
        return new OrdinaryShadowMain.LiteralChange(NONE, text);
    }

    @Test
    void rejectsOneSidedWritesControlDriftAndTranslatedKeyCollisionsBeforeMutation() throws Exception {
        Path jar = stockCore().resolve(OBF);
        var keys = read(jar, KEYS);
        var names = code(keys, "Ò00000", KEY_DESC);
        var negative = ldc(names, 13);
        var zero = ldc(names, 23);
        var init = code(keys, "o00000", "()V");
        rejectsBatch(keys, Map.of(negative, LABEL));
        rejectsBatch(keys, Map.of(negative, LABEL, zero, LABEL, ldc(init, 88), LABEL));
        for (String marker : List.of("<鼠标3>", "<鼠标٣>", "<鼠标٤٩>", "<鼠标１０>")) {
            rejectsBatch(keys, Map.of(negative, marker, zero, marker, ldc(init, 100), "<鼠标%d>"));
        }
        rejectsBatch(keys, Map.of(ldc(init, 88), NONE));
        ((JumpInsnNode) names.get(9)).label = ((JumpInsnNode) names.get(12)).label;
        rejectsBatch(keys, Map.of());

        var manager = read(jar, MANAGER);
        var action = code(manager, "Ô00000", ACTION_DESC);
        var binding = code(manager, "o00000", GET_NAME_DESC);
        rejectsBatch(manager, Map.of(ldc(action, 15), LABEL));
        var fallback = ldc(action, 26);
        verify(manager, Map.of(fallback, "未绑定"));
        for (String bad : List.of("", "　", NONE, LABEL, "未\n绑定")) {
            rejectsBatch(manager, Map.of(fallback, bad));
        }
        rejectsBatch(manager, Map.of(fallback, "未绑定", ldc(action, 15), LABEL));
        fallback.cst = "drift";
        rejectsBatch(manager, Map.of());
        rejectsBatch(manager, Map.of(fallback, "未绑定"));
        fallback.cst = "UNBOUND";
        ((MethodInsnNode) binding.get(9)).name = "equalsIgnoreCase";
        rejectsBatch(manager, Map.of());
        ((MethodInsnNode) binding.get(9)).name = "equals";
        ((MethodInsnNode) action.get(17)).name = "contains";
        rejectsBatch(manager, Map.of());
        var panel = read(jar, PANEL);
        ((MethodInsnNode) code(panel, "getName", GET_NAME_DESC).get(49)).name = "wrongKeyName";
        rejectsBatch(panel, Map.of());
    }

    private static void rejectsBatch(ClassNode node, Map<LdcInsnNode, String> edits) {
        byte[] before = bytes(node);
        assertThrows(IllegalArgumentException.class, () -> verify(node, edits));
        assertArrayEquals(before, bytes(node));
    }

    @Test
    void ordinaryPipelineKeepsOriginalCallsAndExecutesStockTranslatedCustomAndFallbackNames() throws Exception {
        Path stock = stockCore();
        Path input = Files.createDirectory(temp.resolve("patched")).resolve(OBF);
        Files.copy(stock.resolve(OBF), input);
        Path tiny = Path.of("../data/mappings/jar/tiny/0.98.5a-RC10/windows/display", OBF + ".tiny");
        var symbols = DisplayShadowMain.Symbols.load(tiny);
        String panelDesc = symbols.tree().getClass(PANEL).getMethod("getName", GET_NAME_DESC).getDesc(symbols.mid());
        runProbe(stock, input, NONE, false, "UNBOUND");
        record Scenario(String label, boolean localized, String fallback) {}
        for (var test : List.of(new Scenario(LABEL, true, "未绑定"), new Scenario("<自定义空键>", false, "UNBOUND"),
                new Scenario(NONE, false, "UNBOUND"), new Scenario(NONE, false, "未绑定"))) {
            String label = test.label();
            boolean localized = test.localized();
            var rows = new ArrayList<String>();
            if (!NONE.equals(label)) rows.add(row(SOURCE, MID_PANEL, "method_000746", panelDesc, 2, NONE, label));
            if (!"UNBOUND".equals(test.fallback())) {
                rows.add(row(CODEX_KEY, MID_MANAGER, MID_ACTION_METHOD, MID_ACTION_DESC, 26, "UNBOUND", test.fallback()));
            }
            if (localized) {
                rows.add(keyRow("003994", 43, "Tilde", "波浪键"));
                rows.add(keyRow("003996", 88, "Space", "空格键"));
                rows.add(keyRow("003998", 117, "Left click", "鼠标左键"));
            }
            Path dir = Files.createTempDirectory(temp, "ordinary-");
            Path writes = Files.write(dir.resolve("writes.tsv"), rows, StandardCharsets.UTF_8);
            Path output = dir.resolve(OBF);
            assertEquals(rows.size(), OrdinaryShadowMain.run(input, tiny, writes, output));
            if (rows.size() == 1 && !NONE.equals(label)) assertOnlyFiveLiterals(input, output, label);
            checkResult(input, output, label, localized, test.fallback());
            runProbe(stock, output, label, localized, test.fallback());
        }
        Path collision = Files.write(temp.resolve("collision.tsv"), List.of(
                row(SOURCE, MID_PANEL, "method_000746", panelDesc, 2, NONE, LABEL),
                keyRow("003996", 88, "Space", LABEL)), StandardCharsets.UTF_8);
        assertThrows(IllegalArgumentException.class, () -> OrdinaryShadowMain.run(input, tiny, collision, temp.resolve(OBF)));
        assertFalse(Files.exists(temp.resolve(OBF)));
    }

    // For a manifest containing only #003828, undo exactly the five reviewed LDC values in memory.
    // Every other entry must be byte-identical; no helper, field, branch or call site may change.
    private static void assertOnlyFiveLiterals(Path input, Path output, String label) throws IOException {
        var sites = new ArrayList<>(derivedWrites(change(label)));
        sites.add(new DerivedWrite(PANEL, "getName", GET_NAME_DESC, 2, label));
        int restored = 0;
        try (var before = new ZipFile(input.toFile()); var after = new ZipFile(output.toFile())) {
            assertEquals(before.size(), after.size());
            for (var entry : Collections.list(before.entries())) {
                String name = entry.getName();
                var changes = sites.stream().filter(site -> name.equals(site.owner() + ".class")).toList();
                var actual = after.getEntry(name);
                assertNotNull(actual, name);
                try (var left = before.getInputStream(entry); var right = after.getInputStream(actual)) {
                    if (changes.isEmpty()) {
                        assertArrayEquals(left.readAllBytes(), right.readAllBytes(), name);
                        continue;
                    }
                    var node = DisplayShadowMain.parse(new ClassReader(right));
                    for (var site : changes) {
                        var load = ldc(code(node, site.method(), site.desc()), site.ordinal());
                        assertEquals(label, load.cst);
                        load.cst = NONE;
                        restored++;
                    }
                    assertArrayEquals(bytes(DisplayShadowMain.parse(new ClassReader(left))), bytes(node), name);
                }
            }
        }
        assertEquals(5, restored);
    }

    private static String keyRow(String id, int at, String source, String value) {
        return row(OBF + "#" + id, MID_KEYS, "method_000760", "()V", at, source, value);
    }

    private static String row(String key, String owner, String method, String desc, int at, String source, String value) {
        var b64 = Base64.getEncoder();
        return String.join("\t", key, owner, method, desc, Integer.toString(at),
                b64.encodeToString(source.getBytes(StandardCharsets.UTF_8)),
                b64.encodeToString(value.getBytes(StandardCharsets.UTF_8)));
    }

    @Test
    void verifiesCurrentReleaseWithoutRepatching() throws Exception {
        String release = System.getProperty("keyboardDisplay.currentRelease");
        assumeTrue(release != null, "set keyboardDisplay.currentRelease");
        Path stock = stockCore();
        Path output = Path.of(release).resolve(OBF);
        String fallback = System.getProperty("keyboardDisplay.codexFallback", "UNBOUND");
        checkResult(stock.resolve(OBF), output, LABEL, true, fallback);
        runProbe(stock, output, LABEL, true, fallback);
    }

    private static void checkResult(Path stock, Path candidate, String label, boolean localized, String fallback) throws Exception {
        var keys = read(candidate, KEYS);
        var panel = read(candidate, PANEL);
        var manager = read(candidate, MANAGER);
        assertEquals(label, ldc(code(panel, "getName", GET_NAME_DESC), 2).cst);
        var names = code(keys, "Ò00000", KEY_DESC);
        assertEquals(label, ldc(names, 13).cst);
        assertEquals(label, ldc(names, 23).cst);
        assertEquals("unknown_", ldc(names, 17).cst);
        var action = code(manager, "Ô00000", ACTION_DESC);
        assertEquals(label, ldc(action, 15).cst);
        assertEquals(fallback, ldc(action, 26).cst);
        assertEquals(label, ldc(code(manager, "o00000", GET_NAME_DESC), 7).cst);
        assertEquals(localized ? "空格键" : "Space", ldc(code(keys, "o00000", "()V"), 88).cst);

        // The 25 live call sites use the stock getName, including both buttons on both update paths.
        var init = panel.methods.stream().filter(m -> m.name.equals("<init>")).findFirst().orElseThrow();
        calls(ops(init), 65, 77);
        calls(code(panel, "updateButtons", "()V"), 9, 20);
        var advanced = read(candidate, "com/fs/starfarer/tutorial/new");
        var basic = read(candidate, "com/fs/starfarer/tutorial/A");
        var fleet = read(candidate, "com/fs/starfarer/tutorial/F");
        calls(code(advanced, "createScript", "()V"), 34, 652, 656);
        calls(code(basic, "createScript", "()V"), 2, 6, 10, 14, 18, 22, 26, 30, 34, 38, 42, 54, 74, 78, 82, 102);
        calls(code(fleet, "createScript", "()V"), 16, 22);

        // Compare every member and instruction (including dead calls and both conflict paths) modulo text.
        var conflict = read(candidate, KEYBOARD_PACKAGE + "D");
        var unbind = code(conflict, "o00000", "(L" + ACTION + ";)V");
        assertEquals(2, unbind.stream().filter(op -> op instanceof MethodInsnNode m && BINDING.equals(m.owner)
                && "oO0000".equals(m.name) && "()V".equals(m.desc)).count());
        for (var node : List.of(keys, panel, manager, advanced, basic, fleet, conflict, read(candidate, BINDING))) {
            assertArrayEquals(withoutText(read(stock, node.name)), withoutText(node), node.name);
        }
    }

    private static void calls(List<AbstractInsnNode> code, int... positions) {
        for (int at : positions) {
            var call = assertInstanceOf(MethodInsnNode.class, code.get(at));
            assertEquals(INVOKESTATIC, call.getOpcode());
            assertEquals(PANEL, call.owner);
            assertEquals("getName", call.name);
            assertEquals(GET_NAME_DESC, call.desc);
        }
    }

    private static byte[] withoutText(ClassNode node) {
        for (var method : node.methods) {
            for (var op : method.instructions) {
                if (op instanceof LdcInsnNode ldc && ldc.cst instanceof String) ldc.cst = "";
            }
        }
        return bytes(node);
    }

    private static byte[] bytes(ClassNode node) {
        ClassWriter writer = new ClassWriter(0);
        node.accept(writer);
        return writer.toByteArray();
    }

    private static LdcInsnNode ldc(List<AbstractInsnNode> code, int at) {
        return assertInstanceOf(LdcInsnNode.class, code.get(at));
    }

    private static List<AbstractInsnNode> code(ClassNode node, String name, String desc) {
        return ops(node.methods.stream().filter(m -> name.equals(m.name) && desc.equals(m.desc)).findFirst().orElseThrow());
    }

    private static ClassNode read(Path jar, String owner) throws IOException {
        try (var zip = new ZipFile(jar.toFile()); var in = zip.getInputStream(zip.getEntry(owner + ".class"))) {
            return DisplayShadowMain.parse(new ClassReader(in));
        }
    }

    private static Path stockCore() {
        String prop = System.getProperty("keyboardDisplay.stockCore");
        String root = System.getenv("ORIGINAL_GAME_FOLDER");
        Path dir = prop != null ? Path.of(prop) : root != null ? Path.of(root, "starsector-core") : null;
        assumeTrue(dir != null && Files.isRegularFile(dir.resolve(OBF)), "set keyboardDisplay.stockCore");
        return dir;
    }

    private void runProbe(Path stock, Path obfJar, String label, boolean localized, String fallback) throws Exception {
        Path coreJarsDir = Files.isRegularFile(obfJar.resolveSibling("starfarer.api.jar")) ? obfJar.getParent() : stock;
        String depCp = buildDependencyClasspath(stock);
        String testClasses = Path.of(getClass().getProtectionDomain().getCodeSource().getLocation().toURI()).toString();
        String cp = testClasses + File.pathSeparator
                + obfJar + File.pathSeparator
                + coreJarsDir.resolve("starfarer.api.jar") + File.pathSeparator
                + coreJarsDir.resolve("fs.common_obf.jar") + File.pathSeparator
                + coreJarsDir.resolve("fs.sound_obf.jar") + File.pathSeparator
                + depCp;
        String executable = Path.of(System.getProperty("java.home"), "bin", "java").toString();
        Process process = new ProcessBuilder(
                executable,
                // Stock classes contain non-Java field names. Only this probe needs the game flag.
                "-Xverify:none",
                "-Dfile.encoding=UTF-8",
                "-Djava.io.tmpdir=" + System.getProperty("java.io.tmpdir"),
                "-cp", cp,
                RuntimeProbe.class.getName(),
                label, Boolean.toString(localized), fallback)
                .directory(temp.toFile())
                .redirectErrorStream(true)
                .start();
        String output = new String(process.getInputStream().readAllBytes(), StandardCharsets.UTF_8);
        int exit = process.waitFor();
        assertEquals(0, exit, "RuntimeProbe failed for " + label + ": " + output);
    }

    private static String buildDependencyClasspath(Path stockCore) throws IOException {
        Set<String> core = Set.of("starfarer_obf.jar", "starfarer.api.jar", "fs.common_obf.jar", "fs.sound_obf.jar");
        try (var stream = Files.list(stockCore)) {
            return String.join(File.pathSeparator,
                    stream.filter(p -> p.toString().endsWith(".jar") && !core.contains(p.getFileName().toString()))
                            .sorted()
                            .map(Path::toString)
                            .toList());
        }
    }

    /** Child JVM contains only the test class and real game classes/dependencies. */
    public static final class RuntimeProbe {
        private static final String PREFIX = KEYBOARD_PACKAGE.replace('/', '.');

        public static void main(String[] args) throws Exception {
            String label = args[0];
            boolean localized = Boolean.parseBoolean(args[1]);
            String fallback = args[2];
            String resource = (PREFIX + "B").replace('.', '/') + ".class";
            var matches = Collections.list(ClassLoader.getSystemResources(resource));
            if (matches.size() != 1) throw new AssertionError("expected 1 manager class, got " + matches);
            System.out.println("RuntimeProbe label=" + label + " manager=" + matches.get(0));

            Class<?> manager = Class.forName(PREFIX + "B");
            Class<?> bindingType = Class.forName(PREFIX + "B$Oo");
            Class<?> actionType = Class.forName(PREFIX + "B$oo");
            Class<?> panel = Class.forName(PREFIX + "C");
            Class<?> keys = Class.forName(PREFIX + "oOOO");
            keys.getMethod("o00000").invoke(null);

            Method keyName = keys.getMethod("Ò00000", int.class);
            Method getName = panel.getMethod("getName", bindingType);
            Method bindingName = manager.getMethod("o00000", bindingType);
            Method actionName = manager.getMethod("Ô00000", actionType);
            Method primaryBinding = manager.getMethod("return", actionType);
            Method clearBinding = bindingType.getMethod("oO0000");
            Method getCode = bindingType.getMethod("Õ00000");
            Method isCtrl = bindingType.getMethod("public");
            Method isAlt = bindingType.getMethod("ô00000");
            Method isShift = bindingType.getMethod("return");

            Object control = actionType.getEnumConstants()[0];
            Object generalCodex = actionType.getField("Oõ0000").get(null);
            eq("Oõ0000 enum name", "GENERAL_CODEX", ((Enum<?>) generalCodex).name());

            Constructor<?> ctor = bindingType.getConstructor(
                    actionType, int.class, boolean.class, boolean.class, boolean.class);
            Class<?> pairType = Class.forName("com.fs.util.container.Pair");
            Constructor<?> pairCtor = pairType.getConstructor(Object.class, Object.class);
            @SuppressWarnings("unchecked")
            Map<Object, Object> bindings = (Map<Object, Object>) manager.getMethod("Ø00000").invoke(null);

            eq("getName(null)", label, getName.invoke(null, new Object[]{null}));
            eq("bindingName(null)", null, bindingName.invoke(null, new Object[]{null}));
            eq("actionName(null)", null, actionName.invoke(null, new Object[]{null}));
            bindings.clear();
            eq("actionName(missing)", null, actionName.invoke(null, control));
            eq("actionName(GENERAL_CODEX missing)", fallback, actionName.invoke(null, generalCodex));
            bindings.put(generalCodex, pairCtor.newInstance(null, null));
            eq("actionName(GENERAL_CODEX pair(null,null))", fallback, actionName.invoke(null, generalCodex));

            // The public API resolves the action dynamically, including a missing non-Codex action.
            var settingsCtor = Class.forName("com.fs.starfarer.settings.StarfarerSettings$1").getDeclaredConstructor();
            settingsCtor.setAccessible(true);
            Object settings = settingsCtor.newInstance();
            Method byName = Class.forName("com.fs.starfarer.api.SettingsAPI")
                    .getMethod("getControlStringForEnumName", String.class);
            eq("API missing", null, byName.invoke(settings, ((Enum<?>) control).name()));
            eq("API missing Codex", fallback, byName.invoke(settings, "GENERAL_CODEX"));
            Object f2 = ctor.newInstance(generalCodex, 60, false, false, false);
            Object unset = ctor.newInstance(generalCodex, -1, false, false, false);
            bindings.put(generalCodex, pairCtor.newInstance(unset, f2));
            eq("sentinel primary masks F2", fallback, byName.invoke(settings, "GENERAL_CODEX"));
            bindings.put(generalCodex, pairCtor.newInstance(null, f2));
            eq("null primary uses F2", "F2", byName.invoke(settings, "GENERAL_CODEX"));
            bindings.put(generalCodex, pairCtor.newInstance(f2, unset));
            eq("F2 primary wins", "F2", byName.invoke(settings, "GENERAL_CODEX"));

            // Raw names feed both display and null-returning manager paths.
            Map<Integer, String> expectedKeyStrings = new LinkedHashMap<>();
            expectedKeyStrings.put(-1, label);
            expectedKeyStrings.put(0, label);
            expectedKeyStrings.put(3, "2");
            expectedKeyStrings.put(41, localized ? "波浪键" : "Tilde");
            expectedKeyStrings.put(57, localized ? "空格键" : "Space");
            expectedKeyStrings.put(60, "F2");
            expectedKeyStrings.put(2000, localized ? "鼠标左键" : "Left click");
            expectedKeyStrings.put(99999, "unknown_99999");

            for (var entry : expectedKeyStrings.entrySet()) {
                int code = entry.getKey();
                String rawExpected = entry.getValue();
                boolean isSentinel = code == -1 || code == 0;
                String protocolExpected = isSentinel ? null : rawExpected;

                Object b = ctor.newInstance(control, code, false, false, false);
                eq("keyName(" + code + ")", rawExpected, keyName.invoke(null, code));
                eq("getName(" + code + ")", rawExpected, getName.invoke(null, b));
                eq("bindingName(" + code + ")", protocolExpected, bindingName.invoke(null, b));

                bindings.put(control, pairCtor.newInstance(b, null));
                eq("actionName(primary " + code + ")", protocolExpected, actionName.invoke(null, control));
                bindings.put(control, pairCtor.newInstance(null, b));
                eq("actionName(fallback " + code + ")", protocolExpected, actionName.invoke(null, control));

                Object codexBinding = ctor.newInstance(generalCodex, code, false, false, false);
                bindings.put(generalCodex, pairCtor.newInstance(codexBinding, null));
                eq("actionName(GENERAL_CODEX " + code + ")",
                        isSentinel ? fallback : rawExpected,
                        actionName.invoke(null, generalCodex));
                eq("tutorial binding " + code, rawExpected,
                        getName.invoke(null, primaryBinding.invoke(null, generalCodex)));
                bindings.put(generalCodex, pairCtor.newInstance(null, codexBinding));
                eq("GENERAL_CODEX secondary " + code, isSentinel ? fallback : rawExpected,
                        actionName.invoke(null, generalCodex));
            }

            // Prefixes must prevent an exact sentinel match.
            for (int code : new int[]{-1, 0, 3, 57}) {
                String base = expectedKeyStrings.get(code);
                for (int bits = 1; bits < 8; bits++) {
                    boolean c = (bits & 1) != 0;
                    boolean a = (bits & 2) != 0;
                    boolean s = (bits & 4) != 0;
                    String modExpected = (c ? "Ctrl-" : "") + (a ? "Alt-" : "") + (s ? "Shift-" : "") + base;
                    Object b = ctor.newInstance(control, code, c, a, s);
                    eq("getName(mod " + code + "/" + bits + ")", modExpected, getName.invoke(null, b));
                    eq("bindingName(mod " + code + "/" + bits + ")", modExpected, bindingName.invoke(null, b));
                    bindings.put(control, pairCtor.newInstance(b, null));
                    eq("actionName(mod " + code + "/" + bits + ")", modExpected, actionName.invoke(null, control));
                    Object codex = ctor.newInstance(generalCodex, code, c, a, s);
                    bindings.put(generalCodex, pairCtor.newInstance(codex, f2));
                    eq("Codex modifiers " + code + "/" + bits, modExpected, byName.invoke(settings, "GENERAL_CODEX"));
                }
            }

            // Both conflict slots compare the code and modifiers before clearing the losing binding.
            Object cleared = ctor.newInstance(control, 57, true, true, true);
            Object winner = ctor.newInstance(generalCodex, 57, true, true, true);
            eq("same shortcut across actions", true, cleared.equals(winner));
            eq("different modifiers", false, cleared.equals(ctor.newInstance(control, 57, true, false, true)));
            eq("bound before conflict", false, bindingType.getMethod("int").invoke(cleared));
            clearBinding.invoke(cleared);
            eq("unbound after conflict", true, bindingType.getMethod("int").invoke(cleared));
            eq("winner preserved", 57, getCode.invoke(winner));
            eq("conflict removed", false, cleared.equals(winner));
            eq("clear code", -1, getCode.invoke(cleared));
            eq("clear ctrl", false, isCtrl.invoke(cleared));
            eq("clear alt", false, isAlt.invoke(cleared));
            eq("clear shift", false, isShift.invoke(cleared));
            eq("clear getName", label, getName.invoke(null, cleared));
            eq("clear bindingName", null, bindingName.invoke(null, cleared));
            bindings.put(control, pairCtor.newInstance(null, cleared));
            eq("cleared secondary", null, actionName.invoke(null, control));
            bindings.put(control, pairCtor.newInstance(cleared, winner));
            eq("clear actionName", null, actionName.invoke(null, control));
            bindings.put(generalCodex, pairCtor.newInstance(cleared, null));
            eq("clear GENERAL_CODEX", fallback, actionName.invoke(null, generalCodex));

            // A different string for -1 must flow through both equality checks.
            Field namesField = keys.getDeclaredField("o00000");
            namesField.setAccessible(true);
            @SuppressWarnings("unchecked")
            Map<Integer, String> namesMap = (Map<Integer, String>) namesField.get(null);
            if (namesMap.containsKey(-1)) throw new AssertionError("-1 unexpectedly pre-mapped");
            namesMap.put(-1, "probe-producer-drift");
            try {
                Object drift = ctor.newInstance(control, -1, false, false, false);
                bindings.put(control, pairCtor.newInstance(drift, null));
                eq("negative drift bindingName", "probe-producer-drift", bindingName.invoke(null, drift));
                eq("negative drift actionName", "probe-producer-drift", actionName.invoke(null, control));
            } finally {
                namesMap.remove(-1);
            }

            System.out.println("PASS RuntimeProbe label=" + label);
        }

        private static void eq(String label, Object expected, Object actual) {
            if (!Objects.equals(expected, actual)) {
                throw new AssertionError(label + ": expected=" + expected + ", actual=" + actual);
            }
        }
    }
}
