package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.PersonNoneDisplayPatch.DESCRIPTOR;
import static org.fossic.starsector.preprocessing.v3.PersonNoneDisplayPatch.METHOD;
import static org.fossic.starsector.preprocessing.v3.PersonNoneDisplayPatch.OWNER;
import static org.junit.jupiter.api.Assertions.*;
import static org.junit.jupiter.api.Assumptions.assumeTrue;
import static org.objectweb.asm.Opcodes.*;

import java.lang.reflect.Method;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.Map;
import java.util.zip.ZipFile;
import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.Type;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LabelNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;

public class PersonNoneDisplayPatchTest {
    @TempDir Path temp;
    private static final Object[] INPUTS = {null, "", new String("None"), new String("无"), " ", "Captain", "Officer", "舰长"};

    @Test
    void rc10ChangesOnlyThePairedFallbacksAndKeepsStockEquality() throws Exception {
        String stockJar = System.getProperty("personNone.stockObf");
        String home = System.getenv("ORIGINAL_GAME_FOLDER");
        if (stockJar == null && home != null) stockJar = Path.of(home, "starsector-core", "starfarer_obf.jar").toString();
        assumeTrue(stockJar != null, "set personNone.stockObf, optionally personNone.overlayObf and personNone.runtimeDir");
        String overlayJar = System.getProperty("personNone.overlayObf", stockJar);
        var owner = mapping().owner(OWNER);
        var stock = read(stockJar, owner);
        var overlay = read(overlayJar, owner);
        var stockMethod = owner.method(stock, METHOD, DESCRIPTOR);
        var overlayMethod = owner.method(overlay, METHOD, DESCRIPTOR);
        var expected = read(overlayJar, owner);
        var expectedOps = ops(owner.method(expected, METHOD, DESCRIPTOR));
        for (int at : List.of(75, 90)) ((LdcInsnNode) expectedOps.get(at)).cst = "无";
        var snapshot = OrdinarySiteEvidence.capture(overlay);

        PersonNoneDisplayPatch.apply(owner, stock, overlay);

        assertArrayEquals(bytes(expected), bytes(overlay));
        var rebinding = OrdinarySiteEvidence.rebind("starfarer_obf.jar", OWNER, overlay, snapshot);
        for (var site : rebinding) {
            if (!site.method().equals(overlayMethod.name) || !site.descriptor().equals(DESCRIPTOR)) continue;
            int at = site.before();
            assertEquals(at == 75 || at == 90 ? -1 : at, site.after(), site.source());
        }
        var bytes = bytes(overlay);
        BytecodeVerifier.verify(bytes);
        verifyWithRc10Loader(overlay.name, bytes, overlayJar);

        var english = projection("StockPersonFields", ops(stockMethod));
        var patched = projection("PatchedPersonFields", ops(owner.method(
                DisplayShadowMain.parse(new ClassReader(bytes)), METHOD, DESCRIPTOR)));
        for (Object rank : INPUTS) for (Object post : INPUTS) {
            var baseline = (Rendered[]) english.invoke(null, rank, post);
            var actual = (Rendered[]) patched.invoke(null, rank, post);
            String message = "rank=" + rank + " post=" + post;
            assertEquals(isMissing(rank) ? "None" : rank, baseline[0].text, message);
            assertEquals(isMissing(post) ? "None" : post, baseline[1].text, message);
            assertEquals(baseline[0].text.equals(baseline[1].text) ? 0f : 1f, baseline[1].opacity, message);
            assertEquals(actual[0].text.equals(actual[1].text) ? 0f : 1f, actual[1].opacity, message);
            // Only a mod supplying a literal fallback name can change the stock comparison.
            boolean collision = isMissing(rank) && fallbackName(post) || isMissing(post) && fallbackName(rank);
            assertEquals(collision, baseline[1].opacity != actual[1].opacity, message);
            assertEquals(isMissing(rank) ? "无" : rank, actual[0].text, message);
            assertEquals(isMissing(post) ? "无" : post, actual[1].text, message);
            if (!isMissing(rank)) assertSame(rank, actual[0].text);
            if (!isMissing(post)) assertSame(post, actual[1].text);
        }
        assertThrows(IllegalArgumentException.class, () -> PersonNoneDisplayPatch.apply(owner, stock, overlay));
        assertArrayEquals(bytes, bytes(overlay));
        for (int at : List.of(75, 90, 238, 243)) {
            var drift = read(overlayJar, owner);
            var node = ops(owner.method(drift, METHOD, DESCRIPTOR)).get(at);
            if (node instanceof LdcInsnNode literal) literal.cst = "无";
            else ((MethodInsnNode) node).name = "changed";
            var before = bytes(drift);
            assertThrows(IllegalArgumentException.class, () -> PersonNoneDisplayPatch.apply(owner, stock, drift));
            assertArrayEquals(before, bytes(drift));
        }
    }

    private static boolean fallbackName(Object value) { return "None".equals(value) || "无".equals(value); }
    private static boolean isMissing(Object value) { return value == null || "".equals(value); }

    // Executes slices of the emitted real method: original missing-field branches, the two text
    // arguments at their constructor boundaries, and the equals/IFEQ/opacity tail. UI and getters
    // outside those slices are replaced by argument inputs and the two lightweight label sinks.
    private static Method projection(String name, List<AbstractInsnNode> edges) throws Exception {
        String sink = Type.getInternalName(Rendered.class), sinkType = Type.getDescriptor(Rendered.class);
        var w = new ClassWriter(ClassWriter.COMPUTE_FRAMES);
        w.visit(V17, ACC_PUBLIC, name, null, "java/lang/Object", null);
        var m = new MethodNode(ACC_PUBLIC | ACC_STATIC, "run", "(Ljava/lang/String;Ljava/lang/String;)[" + sinkType, null, null);
        for (int index = 0; index < 2; index++) {
            int slot = index == 0 ? 14 : 16;
            m.visitVarInsn(ALOAD, index);
            m.visitVarInsn(ASTORE, slot);
            int fallback = index == 0 ? 70 : 85;
            var after = new LabelNode();
            var labels = new IdentityHashMap<LabelNode, LabelNode>();
            labels.put(((JumpInsnNode) edges.get(fallback + 1)).label, new LabelNode());
            labels.put(((JumpInsnNode) edges.get(fallback + 4)).label, after);
            copy(m, edges.get(fallback), edges.get(fallback + 7), labels);
            m.instructions.add(after);
            int arg = index == 0 ? 97 : 220;
            m.visitTypeInsn(NEW, sink);
            m.visitInsn(DUP);
            edges.get(arg).accept(m);
            m.visitMethodInsn(INVOKESPECIAL, sink, "<init>", "(Ljava/lang/String;)V", false);
            m.visitVarInsn(ASTORE, 2 + index);
        }
        var done = new LabelNode();
        var originalBranch = (JumpInsnNode) edges.get(239);
        copy(m, edges.get(236), edges.get(240), Map.of(originalBranch.label, done));
        m.visitVarInsn(ALOAD, 3); // Stand-in for the actual post field receiver, structurally checked above.
        edges.get(242).accept(m);
        var originalSetter = (MethodInsnNode) edges.get(243);
        m.visitMethodInsn(originalSetter.getOpcode(), sink, "setOpacity", originalSetter.desc, originalSetter.itf);
        m.instructions.add(done);
        m.visitInsn(ICONST_2);
        m.visitTypeInsn(ANEWARRAY, sink);
        for (int index = 0; index < 2; index++) {
            m.visitInsn(DUP);
            m.visitInsn(ICONST_0 + index);
            m.visitVarInsn(ALOAD, 2 + index);
            m.visitInsn(AASTORE);
        }
        m.visitInsn(ARETURN);
        m.visitMaxs(0, 0);
        m.accept(w);
        var bytes = w.toByteArray();
        BytecodeVerifier.verify(bytes);
        return define(name, bytes).getDeclaredMethod("run", String.class, String.class);
    }

    private static void copy(MethodNode out, AbstractInsnNode from, AbstractInsnNode end,
                             Map<LabelNode, LabelNode> labels) {
        for (var n = from; n != end; n = n.getNext()) {
            if (n instanceof LabelNode label) {
                if (labels.containsKey(label)) out.instructions.add(labels.get(label));
            } else if (n.getOpcode() >= 0) {
                out.instructions.add(n.clone(labels));
            }
        }
    }

    public static final class Rendered {
        final String text;
        float opacity = 1f;
        public Rendered(String text) { this.text = text; }
        public void setOpacity(float opacity) { this.opacity = opacity; }
    }

    private static Class<?> define(String name, byte[] bytes) {
        return new ClassLoader(PersonNoneDisplayPatchTest.class.getClassLoader()) {
            Class<?> loadFixture() { return defineClass(name, bytes, 0, bytes.length); }
        }.loadFixture();
    }

    private void verifyWithRc10Loader(String owner, byte[] bytes, String overlayJar) throws Exception {
        // Linking the obfuscated class requires the stock JVM options (some field names contain dots).
        var runtime = System.getProperty("personNone.runtimeDir");
        if (runtime == null) return;
        List<URL> jars = new ArrayList<>();
        jars.add(Path.of(overlayJar).toUri().toURL());
        try (var files = Files.list(Path.of(runtime))) {
            for (Path jar : files.filter(p -> p.toString().endsWith(".jar") && !p.getFileName().toString()
                    .equals("starfarer_obf.jar")).sorted().toList()) jars.add(jar.toUri().toURL());
        }
        try (var loader = new URLClassLoader(jars.toArray(URL[]::new), ClassLoader.getPlatformClassLoader()) {
            Class<?> link() {
                var type = defineClass(owner.replace('/', '.'), bytes, 0, bytes.length);
                resolveClass(type);
                return type;
            }
        }) {
            assertNotNull(loader.link().getDeclaredMethod("sizeChanged", float.class, float.class));
        }
    }

    private DisplayShadowMain.Symbols mapping() throws Exception {
        var path = temp.resolve("PersonNoneDisplayPatch.tiny");
        try (var input = getClass().getResourceAsStream("/v3/PersonNoneDisplayPatch.tiny")) {
            assertNotNull(input);
            Files.writeString(path, new String(input.readAllBytes(), StandardCharsets.UTF_8), StandardCharsets.UTF_8);
        }
        return DisplayShadowMain.Symbols.load(path);
    }

    private static ClassNode read(String path, DisplayShadowMain.ResolvedClass owner) throws Exception {
        try (var zip = new ZipFile(path)) {
            var entry = zip.getEntry(owner.entry());
            assertNotNull(entry);
            try (var in = zip.getInputStream(entry)) {
                return DisplayShadowMain.parse(new ClassReader(in));
            }
        }
    }

    private static byte[] bytes(ClassNode node) {
        var writer = new ClassWriter(0);
        node.accept(writer);
        return writer.toByteArray();
    }
}
