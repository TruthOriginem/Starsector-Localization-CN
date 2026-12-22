package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.CombatReadinessNounDisplayPatch.*;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.junit.jupiter.api.Assertions.*;
import static org.junit.jupiter.api.Assumptions.assumeTrue;
import static org.objectweb.asm.Opcodes.*;

import java.lang.reflect.Method;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.zip.ZipFile;
import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;

class CombatReadinessNounDisplayPatchTest {
    private record Window(int template, int use, int format) {}
    private static final List<Window> WINDOWS = List.of(new Window(234, 239, 241), new Window(294, 299, 306),
            new Window(358, 363, 370), new Window(608, 617, 623));
    private static final Map<String, String> NOUNS = Map.of("ship", "舰船", "fighter wing", "战机联队", "fighter", "战机");
    @TempDir Path temp;

    @Test
    void emittedTranslatorUsesExactWordsAndPassesAllOtherValuesThrough() throws Exception {
        var helper = define("CrTranslatorFixture", translator()).getDeclaredMethod(HELPER, String.class);
        helper.setAccessible(true);
        for (var noun : NOUNS.entrySet()) assertEquals(noun.getValue(), helper.invoke(null, new String(noun.getKey())));
        for (var token : Arrays.asList(null, "", "Ship", "fighter wings", "ship ", "舰船", "battleship")) {
            assertSame(token, helper.invoke(null, (Object) token));
        }
    }

    @Test
    void pinnedRc9RewritesOnlyFourFormatArgumentsAndRetainsEveryOldLiteralBinding() throws Exception {
        var stockPath = System.getProperty("crNoun.stockObf");
        assumeTrue(stockPath != null, "set crNoun.stockObf and optionally crNoun.overlayObf");
        var overlayPath = System.getProperty("crNoun.overlayObf", stockPath);
        var owner = symbols().owner(OWNER);
        var stock = read(stockPath, owner);
        var overlay = read(overlayPath, owner);
        var target = owner.method(overlay, METHOD, DESC);
        var old = ops(target);
        var oldClass = classBytes(overlay);
        var evidence = OrdinarySiteEvidence.capture(overlay);

        apply(owner, stock, overlay);

        var patchedBytes = classBytes(overlay);
        BytecodeVerifier.verify(patchedBytes);
        linkWithGameDependencies(overlay.name, target.name, patchedBytes, overlayPath);
        var patched = DisplayShadowMain.parse(new ClassReader(patchedBytes));
        var patchedOps = ops(owner.method(patched, METHOD, DESC));
        assertEquals(old.size() + 4, patchedOps.size());
        assertEquals(1, overlay.methods.size() - stock.methods.size());
        var helper = patched.methods.stream().filter(m -> m.name.equals(HELPER)).findFirst().orElseThrow();
        for (var window : WINDOWS) {
            var inserted = assertInstanceOf(MethodInsnNode.class, old.get(window.use()).getNext());
            assertEquals(INVOKESTATIC, inserted.getOpcode());
            assertEquals(overlay.name, inserted.owner);
            assertEquals(HELPER, inserted.name);
            assertEquals(HELPER_DESC, inserted.desc);
            var projected = projection("CrFormat" + window.use(), patched.name, patchedOps, window, helper);
            String template = (String) ((LdcInsnNode) old.get(window.template())).cst;
            for (var noun : NOUNS.entrySet()) {
                // Both percents are distinct to catch an accidental change to the neighboring arguments.
                var arguments = switch (window.use()) {
                    case 239 -> new Object[]{noun.getValue()};
                    case 299, 363 -> new Object[]{noun.getValue(), 73};
                    case 617 -> new Object[]{"73%", noun.getValue(), "21%"};
                    default -> throw new AssertionError(window);
                };
                assertEquals(String.format(template, arguments), projected.invoke(null, noun.getKey(), 73, "73%", "21%"));
            }
        }
        for (int raw : List.of(79, 85, 97, 775, 778, 783, 799, 805, 1349)) {
            assertFalse(old.get(raw).getNext() instanceof MethodInsnNode m && m.name.equals(HELPER), "outside boundary @" + raw);
        }
        var rebinding = OrdinarySiteEvidence.rebind("starfarer_obf.jar", OWNER, overlay, evidence);
        assertTrue(rebinding.stream().allMatch(r -> r.after() >= 0), "no LDCs retired or replaced");
        for (var row : rebinding) {
            int shift = row.method().equals(target.name) && row.descriptor().equals(target.desc) ? shift(row.before()) : 0;
            assertEquals(row.before() + shift, row.after(), row.source());
        }
        assertThrows(IllegalArgumentException.class, () -> apply(owner, stock, overlay));

        // Strip exactly the new calls and helper. Byte-for-byte equality includes plugin argument producers,
        // invokeinterface, its returned text/highlights, fields, other methods, original frames and control flow.
        for (var window : WINDOWS) target.instructions.remove(old.get(window.use()).getNext());
        assertTrue(overlay.methods.removeIf(m -> m.name.equals(HELPER)));
        assertArrayEquals(oldClass, classBytes(overlay));
    }

    @Test
    void pinnedRc9RejectsTranslatedOpenApiNounsOrChangedDisplayContractWithoutPartialEdits() throws Exception {
        var stockPath = System.getProperty("crNoun.stockObf");
        assumeTrue(stockPath != null, "set crNoun.stockObf for the RC9 guard test");
        var owner = symbols().owner(OWNER);
        var stock = read(stockPath, owner);
        for (int i : List.of(79, 85, 97, 294, 608, 769, 778)) {
            var bad = read(stockPath, owner);
            var instruction = ops(owner.method(bad, METHOD, DESC)).get(i);
            if (instruction instanceof LdcInsnNode literal) {
                literal.cst = i == 294 ? "This %s has %s percent." : i == 608 ? "Two slots %s %s" : "不是原字符串";
            } else {
                ((MethodInsnNode) instruction).name = "differentPluginCall";
            }
            var previous = classBytes(bad);
            assertThrows(IllegalArgumentException.class, () -> apply(owner, stock, bad), "@" + i);
            assertArrayEquals(previous, classBytes(bad));
        }
    }

    private static int shift(int ordinal) {
        return (int) WINDOWS.stream().filter(w -> w.use() < ordinal).count();
    }

    // Executes the real emitted varargs/format window with explicit stand-ins for its existing locals.
    private static Method projection(String name, String sourceOwner, List<AbstractInsnNode> code, Window w,
                                     MethodNode helper) throws Exception {
        var m = new MethodNode(ACC_PUBLIC | ACC_STATIC, "render",
                "(Ljava/lang/String;ILjava/lang/String;Ljava/lang/String;)Ljava/lang/String;", null, null);
        m.visitVarInsn(ALOAD, 0);
        m.visitVarInsn(ASTORE, 10);
        m.visitVarInsn(ILOAD, 1);
        m.visitVarInsn(ISTORE, 14);
        m.visitVarInsn(ALOAD, 2);
        m.visitVarInsn(ASTORE, 20);
        m.visitVarInsn(ALOAD, 3);
        m.visitVarInsn(ASTORE, 21);
        for (var n : code.subList(w.template() + shift(w.template()), w.format() + shift(w.format()) + 1)) {
            var copy = n.clone(Map.of());
            if (copy instanceof MethodInsnNode call && call.owner.equals(sourceOwner)) call.owner = name;
            m.instructions.add(copy);
        }
        m.visitInsn(ARETURN);
        m.visitMaxs(0, 0);
        return define(name, helper, m).getDeclaredMethod("render", String.class, int.class, String.class, String.class);
    }

    private static Class<?> define(String name, MethodNode... methods) throws Exception {
        var writer = new ClassWriter(ClassWriter.COMPUTE_FRAMES);
        writer.visit(V17, ACC_PUBLIC, name, null, "java/lang/Object", null);
        for (var m : methods) m.accept(writer);
        var bytes = writer.toByteArray();
        BytecodeVerifier.verify(bytes);
        return new ClassLoader(CombatReadinessNounDisplayPatchTest.class.getClassLoader()) {
            Class<?> fixture() { return defineClass(name, bytes, 0, bytes.length); }
        }.fixture();
    }

    private DisplayShadowMain.Symbols symbols() throws Exception {
        var tiny = temp.resolve("CombatReadinessNounDisplayPatch.tiny");
        try (var in = getClass().getResourceAsStream("/v3/CombatReadinessNounDisplayPatch.tiny")) {
            assertNotNull(in);
            Files.copy(in, tiny);
        }
        return DisplayShadowMain.Symbols.load(tiny);
    }

    private static ClassNode read(String path, DisplayShadowMain.ResolvedClass owner) throws Exception {
        try (var zip = new ZipFile(path)) {
            var e = zip.getEntry(owner.entry());
            assertNotNull(e);
            try (var in = zip.getInputStream(e)) {
                return DisplayShadowMain.parse(new ClassReader(in));
            }
        }
    }

    private static void linkWithGameDependencies(String owner, String name, byte[] bytes, String overlay) throws Exception {
        var runtime = System.getProperty("crNoun.runtimeDir");
        if (runtime == null) return;
        var input = Path.of(overlay).toAbsolutePath();
        var jars = new ArrayList<URL>();
        jars.add(input.toUri().toURL());
        var api = input.resolveSibling("starfarer.api.jar");
        if (Files.isRegularFile(api)) jars.add(api.toUri().toURL());
        try (var deps = Files.list(Path.of(runtime))) {
            for (var path : deps.filter(p -> p.toString().endsWith(".jar") && !p.getFileName().toString()
                    .equals("starfarer_obf.jar")).sorted().toList()) jars.add(path.toUri().toURL());
        }
        try (var loader = new URLClassLoader(jars.toArray(URL[]::new), ClassLoader.getPlatformClassLoader()) {
            Class<?> link() {
                var cls = defineClass(owner.replace('/', '.'), bytes, 0, bytes.length);
                resolveClass(cls);
                return cls;
            }
        }) {
            assertNotNull(loader.link().getDeclaredMethod(name, boolean.class));
        }
    }

    private static byte[] classBytes(ClassNode node) {
        var writer = new ClassWriter(0);
        node.accept(writer);
        return writer.toByteArray();
    }
}
