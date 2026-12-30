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
import java.util.LinkedHashMap;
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
import org.objectweb.asm.tree.InsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.VarInsnNode;

class CombatReadinessNounDisplayPatchTest {
    private record Window(int template, int use, int format) {}
    private static final List<Window> WINDOWS = List.of(new Window(234, 239, 241), new Window(294, 299, 306),
            new Window(358, 363, 370), new Window(608, 617, 623), new Window(1344, 1349, 1356));
    private static final Map<Integer, String> NOUNS = Map.of(79, "舰船", 85, "战机联队", 97, "战机");
    private static final List<Integer> TIERS = List.of(58, 75, 92, 111, 130, 140);
    private static final Path API_MAP = Path.of("../data/mappings/jar/tiny/0.98.5a-RC10/windows/display/starfarer.api.jar.tiny");
    @TempDir Path temp;

    @Test
    void pluginAcceptsMixedTemplatesWithoutRewritingAndRejectsExtraNounReads() throws Exception {
        var map = DisplayShadowMain.Symbols.load(API_MAP).owner(IMPL);
        var stock = pluginFixture(map.source());
        var overlay = pluginFixture(map.source());
        var code = ops(overlay.methods.get(0));
        ((LdcInsnNode) code.get(58)).cst = "该 %s 无法部署。";
        var before = classBytes(overlay);
        implementation(map, stock, overlay);
        assertArrayEquals(before, classBytes(overlay));
        ((LdcInsnNode) code.get(140)).cst = "该 %d 性能有所提升。";
        assertThrows(IllegalArgumentException.class, () -> implementation(map, stock, overlay));

        // Even simultaneous stock and overlay drift must not make an extra consumer legitimate.
        var drift = pluginFixture(map.source());
        for (var node : List.of(stock, drift)) {
            var m = node.methods.get(0);
            m.instructions.set(m.instructions.get(0), new VarInsnNode(ALOAD, 2));
            m.instructions.set(m.instructions.get(1), new InsnNode(POP));
        }
        assertThrows(IllegalArgumentException.class, () -> implementation(map, stock, drift));
    }

    private static ClassNode pluginFixture(String owner) {
        var node = new ClassNode();
        node.visit(V17, ACC_PUBLIC, owner, null, "java/lang/Object", null);
        var m = node.visitMethod(ACC_PUBLIC, "getCREffectDescription",
                "(FLjava/lang/String;Lcom/fs/starfarer/api/fleet/FleetMemberAPI;)"
                        + "Lcom/fs/starfarer/api/combat/CombatReadinessPlugin$CREffectDescriptionForTooltip;", null, null);
        for (int at : TIERS) {
            while (node.methods.get(0).instructions.size() < at) m.visitInsn(NOP);
            m.visitLdcInsn("The %s is ready.");
            m.visitInsn(ICONST_1);
            m.visitTypeInsn(ANEWARRAY, "java/lang/Object");
            m.visitInsn(DUP);
            m.visitInsn(ICONST_0);
            m.visitVarInsn(ALOAD, 2);
            m.visitInsn(AASTORE);
            m.visitMethodInsn(INVOKESTATIC, "java/lang/String", "format",
                    "(Ljava/lang/String;[Ljava/lang/Object;)Ljava/lang/String;", false);
            m.visitVarInsn(ASTORE, 10);
        }
        while (node.methods.get(0).instructions.size() < 261) m.visitInsn(NOP);
        m.visitInsn(ACONST_NULL);
        m.visitInsn(ARETURN);
        m.visitMaxs(5, 11);
        return node;
    }

    @Test
    void pinnedRc10PluginKeepsStockFormattingForAllSixTiers() throws Exception {
        var stockPath = System.getProperty("crNoun.stockApi");
        assumeTrue(stockPath != null, "set crNoun.stockApi and optionally crNoun.overlayApi");
        var map = DisplayShadowMain.Symbols.load(API_MAP).owner(IMPL);
        var overlay = read(System.getProperty("crNoun.overlayApi", stockPath), map);
        var before = classBytes(overlay);
        implementation(map, read(stockPath, map), overlay);
        assertArrayEquals(before, classBytes(overlay));
        var code = ops(overlay.methods.stream().filter(m -> m.name.equals("getCREffectDescription")).findFirst().orElseThrow());
        for (int at : TIERS) {
            var method = new MethodNode(ACC_PUBLIC | ACC_STATIC, "render", "(Ljava/lang/String;)Ljava/lang/String;", null, null);
            method.visitVarInsn(ALOAD, 0);
            method.visitVarInsn(ASTORE, 2);
            for (var op : code.subList(at, at + 8)) method.instructions.add(op.clone(Map.of()));
            method.visitInsn(ARETURN);
            var render = define("CrTier" + at, method).getMethod("render", String.class);
            var template = (String) ((LdcInsnNode) code.get(at)).cst;
            for (var noun : NOUNS.values()) assertEquals(String.format(template, noun), render.invoke(null, noun));
        }
    }

    @Test
    void pinnedRc10ValidatesPanelWithoutRewritingOrMovingOrdinaryBindings() throws Exception {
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

        var checkedBytes = classBytes(overlay);
        assertArrayEquals(oldClass, checkedBytes);
        BytecodeVerifier.verify(checkedBytes);
        linkWithGameDependencies(overlay.name, target.name, checkedBytes, overlayPath);
        var checked = DisplayShadowMain.parse(new ClassReader(checkedBytes));
        var checkedOps = ops(owner.method(checked, METHOD, DESC));
        assertEquals(old.size(), checkedOps.size());
        assertEquals(stock.methods.size(), checked.methods.size());
        for (var row : OrdinarySiteEvidence.rebind("starfarer_obf.jar", OWNER, overlay, evidence)) {
            assertEquals(row.before(), row.after(), row.source());
        }
        assertDoesNotThrow(() -> apply(owner, stock, overlay));
        assertArrayEquals(oldClass, classBytes(overlay));

        // Simulate ordinary localization of the three nouns and a display template; preflight still passes untouched.
        var saved = new LinkedHashMap<Integer, Object>();
        for (var noun : NOUNS.entrySet()) {
            var literal = (LdcInsnNode) old.get(noun.getKey());
            saved.put(noun.getKey(), literal.cst);
            literal.cst = noun.getValue();
        }
        var mothballed = (LdcInsnNode) old.get(234);
        saved.put(234, mothballed.cst);
        mothballed.cst = "该 %s 目前已封存，无法部署参战。";

        var localizedBytes = classBytes(overlay);
        apply(owner, stock, overlay);
        assertArrayEquals(localizedBytes, classBytes(overlay));
        BytecodeVerifier.verify(localizedBytes);
        linkWithGameDependencies(overlay.name, target.name, localizedBytes, overlayPath);
        var localizedOps = ops(owner.method(DisplayShadowMain.parse(new ClassReader(localizedBytes)), METHOD, DESC));
        for (var noun : NOUNS.entrySet()) {
            assertEquals(noun.getValue(), ((LdcInsnNode) localizedOps.get(noun.getKey())).cst);
        }
        for (var window : WINDOWS) {
            var projected = projection("CrFormat" + window.use(), localizedOps, window);
            String template = (String) ((LdcInsnNode) localizedOps.get(window.template())).cst;
            for (var noun : NOUNS.values()) {
                var arguments = switch (window.use()) {
                    case 239 -> new Object[]{noun};
                    case 299, 363 -> new Object[]{noun, 73};
                    case 617 -> new Object[]{"73%", noun, "21%"};
                    case 1349 -> new Object[]{};
                    default -> throw new AssertionError(window);
                };
                assertEquals(String.format(template, arguments), projected.invoke(null, noun, 73, "73%", "21%"));
            }
        }
        saved.forEach((at, cst) -> ((LdcInsnNode) old.get(at)).cst = cst);
        assertArrayEquals(oldClass, classBytes(overlay));
    }

    @Test
    void pinnedRc10RejectsNounOrDisplayDriftWithoutPartialEdits() throws Exception {
        var stockPath = System.getProperty("crNoun.stockObf");
        assumeTrue(stockPath != null, "set crNoun.stockObf for the RC10 guard test");
        var owner = symbols().owner(OWNER);
        var stock = read(stockPath, owner);
        for (int i : List.of(79, 85, 97, 294, 608, 769, 778, 1344)) {
            var bad = read(stockPath, owner);
            var instruction = ops(owner.method(bad, METHOD, DESC)).get(i);
            if (instruction instanceof LdcInsnNode literal) {
                literal.cst = switch (i) {
                    case 79, 85, 97 -> "   ";
                    case 294 -> "This %s has %s percent.";
                    case 608 -> "Two slots %s %s";
                    default -> "意外的 %s";
                };
            } else {
                ((MethodInsnNode) instruction).name = "differentPluginCall";
            }
            var previous = classBytes(bad);
            assertThrows(IllegalArgumentException.class, () -> apply(owner, stock, bad), "@" + i);
            assertArrayEquals(previous, classBytes(bad));
        }

        // Stock noun or template drift must also be rejected without modifying the overlay.
        for (int i : List.of(79, 85, 97, 234)) {
            var driftedStock = read(stockPath, owner);
            ((LdcInsnNode) ops(owner.method(driftedStock, METHOD, DESC)).get(i)).cst = "drifted";
            var overlay = read(stockPath, owner);
            var previous = classBytes(overlay);
            assertThrows(IllegalArgumentException.class, () -> apply(owner, driftedStock, overlay), "stock @" + i);
            assertArrayEquals(previous, classBytes(overlay));
        }

        // Simultaneous stock and overlay extra noun reads must also be rejected.
        var driftedStock = read(stockPath, owner);
        var driftedOverlay = read(stockPath, owner);
        for (var node : List.of(driftedStock, driftedOverlay)) {
            var m = owner.method(node, METHOD, DESC);
            var first = ops(m).get(0);
            var second = ops(m).get(1);
            m.instructions.set(first, new VarInsnNode(ALOAD, 10));
            m.instructions.set(second, new InsnNode(POP));
        }
        var previous = classBytes(driftedOverlay);
        assertThrows(IllegalArgumentException.class, () -> apply(owner, driftedStock, driftedOverlay));
        assertArrayEquals(previous, classBytes(driftedOverlay));
    }

    private static Method projection(String name, List<AbstractInsnNode> code, Window w) throws Exception {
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
        for (var n : code.subList(w.template(), w.format() + 1)) m.instructions.add(n.clone(Map.of()));
        m.visitInsn(ARETURN);
        m.visitMaxs(0, 0);
        return define(name, m).getDeclaredMethod("render", String.class, int.class, String.class, String.class);
    }

    private static Class<?> define(String name, MethodNode method) throws Exception {
        var writer = new ClassWriter(ClassWriter.COMPUTE_FRAMES);
        writer.visit(V17, ACC_PUBLIC, name, null, "java/lang/Object", null);
        method.accept(writer);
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
