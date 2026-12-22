package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.PersonNoneDisplayPatch.DESCRIPTOR;
import static org.fossic.starsector.preprocessing.v3.PersonNoneDisplayPatch.HELPER;
import static org.fossic.starsector.preprocessing.v3.PersonNoneDisplayPatch.HELPER_DESC;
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
import java.util.Arrays;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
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
    private static final List<Integer> AT = List.of(97, 220, 236, 237);
    private static final Set<Integer> REMOVED = Set.of(75, 76, 90, 91);
    private static final Object[] INPUTS = {null, "", new String("None"), new String("无"), " ", "Captain", "Officer", "舰长"};

    @Test
    void emittedNormalizerDoesNotTranslateDynamicValues() throws Exception {
        var bytes = fixture("FixtureNormalizer", PersonNoneDisplayPatch.normalizer());
        var method = define("FixtureNormalizer", bytes).getDeclaredMethod(HELPER, String.class, String.class);
        method.setAccessible(true);
        for (String fallback : List.of("None", "无")) {
            for (Object raw : INPUTS) assertSame(isMissing(raw) ? fallback : raw, method.invoke(null, raw, fallback));
        }
    }

    @Test
    void pinnedRc9RetiresOnlyTwoOldAnchorsAndPreservesRealComparison() throws Exception {
        String stockJar = System.getProperty("personNone.stockObf");
        assumeTrue(stockJar != null, "set personNone.stockObf, optionally personNone.overlayObf and personNone.runtimeDir");
        String overlayJar = System.getProperty("personNone.overlayObf", stockJar);
        var owner = mapping().owner(OWNER);
        var stock = read(stockJar, owner);
        var overlay = read(overlayJar, owner);
        var stockMethod = owner.method(stock, METHOD, DESCRIPTOR);
        var overlayMethod = owner.method(overlay, METHOD, DESCRIPTOR);
        var anchors = ops(overlayMethod);
        var before = Arrays.asList(overlayMethod.instructions.toArray());
        var untouched = classBytes(overlay, overlayMethod);
        var snapshot = OrdinarySiteEvidence.capture(overlay);

        PersonNoneDisplayPatch.apply(owner, stock, overlay);

        assertArrayEquals(untouched, classBytes(overlay, overlayMethod));
        var adapters = new ArrayList<AbstractInsnNode>();
        for (int index : AT) {
            var constant = assertInstanceOf(LdcInsnNode.class, anchors.get(index).getNext());
            assertEquals(index < 236 ? "无" : "None", constant.cst);
            var call = assertInstanceOf(MethodInsnNode.class, constant.getNext());
            assertEquals(INVOKESTATIC, call.getOpcode());
            assertEquals(overlay.name, call.owner);
            assertEquals(HELPER, call.name);
            assertEquals(HELPER_DESC, call.desc);
            adapters.addAll(List.of(constant, call));
        }
        var expected = before.stream().filter(n -> REMOVED.stream().noneMatch(i -> n == anchors.get(i))).toList();
        assertEquals(expected, Arrays.stream(overlayMethod.instructions.toArray()).filter(n -> !adapters.contains(n)).toList());
        assertEquals(stockMethod.maxStack, overlayMethod.maxStack);
        assertEquals(stockMethod.maxLocals, overlayMethod.maxLocals);
        var rebinding = OrdinarySiteEvidence.rebind("starfarer_obf.jar", OWNER, overlay, snapshot);
        assertEquals(List.of(75, 90), rebinding.stream().filter(r -> r.after() < 0).map(OrdinarySiteEvidence.Row::before).toList());
        for (int prior : List.of(137, 180, 200)) {
            assertEquals(List.of(prior - 2), rebinding.stream().filter(r -> r.method().equals(overlayMethod.name)
                    && r.before() == prior).map(OrdinarySiteEvidence.Row::after).toList());
        }
        var helper = overlay.methods.stream().filter(m -> m.name.equals(HELPER)).findFirst().orElseThrow();
        var bytes = bytes(overlay);
        BytecodeVerifier.verify(bytes);
        verifyWithRc9Loader(overlay.name, bytes, overlayJar);

        var english = projection("StockPersonFields", stock.name, ops(stockMethod), null);
        var patched = projection("PatchedPersonFields", overlay.name, anchors, helper);
        for (Object rank : INPUTS) for (Object post : INPUTS) {
            var baseline = (Rendered[]) english.invoke(null, rank, post);
            var actual = (Rendered[]) patched.invoke(null, rank, post);
            String message = "rank=" + rank + " post=" + post;
            assertEquals(isMissing(rank) ? "None" : rank, baseline[0].text, message);
            assertEquals(isMissing(post) ? "None" : post, baseline[1].text, message);
            assertEquals(baseline[0].text.equals(baseline[1].text) ? 0f : 1f, baseline[1].opacity, message);
            assertEquals(baseline[1].opacity, actual[1].opacity, message);
            assertEquals(isMissing(rank) ? "无" : rank, actual[0].text, message);
            assertEquals(isMissing(post) ? "无" : post, actual[1].text, message);
            if (!isMissing(rank)) assertSame(rank, actual[0].text);
            if (!isMissing(post)) assertSame(post, actual[1].text);
        }
        // An ordinary replacement will both reveal a formerly hidden post and hide a formerly visible one.
        var naive = read(stockJar, owner);
        var naiveOps = ops(owner.method(naive, METHOD, DESCRIPTOR));
        ((LdcInsnNode) naiveOps.get(75)).cst = "无";
        ((LdcInsnNode) naiveOps.get(90)).cst = "无";
        var plainWrite = projection("NaivePersonFields", naive.name, naiveOps, null);
        assertEquals(0f, ((Rendered[]) english.invoke(null, null, "None"))[1].opacity);
        assertEquals(1f, ((Rendered[]) plainWrite.invoke(null, null, "None"))[1].opacity);
        assertEquals(1f, ((Rendered[]) english.invoke(null, null, "无"))[1].opacity);
        assertEquals(0f, ((Rendered[]) plainWrite.invoke(null, null, "无"))[1].opacity);
        assertThrows(IllegalArgumentException.class, () -> PersonNoneDisplayPatch.apply(owner, stock, overlay));
        var translated = read(overlayJar, owner);
        var translatedMethod = owner.method(translated, METHOD, DESCRIPTOR);
        ((LdcInsnNode) ops(translatedMethod).get(75)).cst = "无";
        var beforeFailure = bytes(translated);
        assertThrows(IllegalArgumentException.class, () -> PersonNoneDisplayPatch.apply(owner, stock, translated));
        assertArrayEquals(beforeFailure, bytes(translated));
        var drift = read(overlayJar, owner);
        ((MethodInsnNode) ops(owner.method(drift, METHOD, DESCRIPTOR)).get(243)).name = "notOpacity";
        assertThrows(IllegalArgumentException.class, () -> PersonNoneDisplayPatch.apply(owner, stock, drift));
    }

    private static boolean isMissing(Object value) { return value == null || "".equals(value); }

    // Executes slices of the emitted real method: original missing-field branches, the two text
    // arguments at their constructor boundaries, and the equals/IFEQ/opacity tail. UI and getters
    // outside those slices are replaced by argument inputs and the two lightweight label sinks.
    private static Method projection(String name, String originalOwner, List<AbstractInsnNode> edges, MethodNode helper)
            throws Exception {
        String sink = Type.getInternalName(Rendered.class), sinkType = Type.getDescriptor(Rendered.class);
        var w = new ClassWriter(ClassWriter.COMPUTE_FRAMES);
        w.visit(V17, ACC_PUBLIC, name, null, "java/lang/Object", null);
        if (helper != null) helper.accept(w);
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
            copy(m, name, originalOwner, edges.get(fallback), edges.get(fallback + 7), labels);
            m.instructions.add(after);
            int arg = AT.get(index);
            m.visitTypeInsn(NEW, sink);
            m.visitInsn(DUP);
            copy(m, name, originalOwner, edges.get(arg), edges.get(arg + 1), Map.of());
            m.visitMethodInsn(INVOKESPECIAL, sink, "<init>", "(Ljava/lang/String;)V", false);
            m.visitVarInsn(ASTORE, 2 + index);
        }
        var done = new LabelNode();
        var originalBranch = (JumpInsnNode) edges.get(239);
        copy(m, name, originalOwner, edges.get(236), edges.get(240), Map.of(originalBranch.label, done));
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

    private static void copy(MethodNode out, String name, String originalOwner, AbstractInsnNode from, AbstractInsnNode end,
                             Map<LabelNode, LabelNode> labels) {
        for (var n = from; n != end; n = n.getNext()) {
            if (n instanceof LabelNode label) {
                if (labels.containsKey(label)) out.instructions.add(labels.get(label));
            } else if (n.getOpcode() >= 0) {
                var clone = n.clone(labels);
                if (clone instanceof MethodInsnNode call && call.owner.equals(originalOwner)) call.owner = name;
                out.instructions.add(clone);
            }
        }
    }

    public static final class Rendered {
        final String text;
        float opacity = 1f;
        public Rendered(String text) { this.text = text; }
        public void setOpacity(float opacity) { this.opacity = opacity; }
    }

    private static byte[] fixture(String name, MethodNode method) throws Exception {
        var writer = new ClassWriter(0);
        writer.visit(V17, ACC_PUBLIC, name, null, "java/lang/Object", null);
        method.accept(writer);
        writer.visitEnd();
        var bytes = writer.toByteArray();
        BytecodeVerifier.verify(bytes);
        return bytes;
    }

    private static Class<?> define(String name, byte[] bytes) {
        return new ClassLoader(PersonNoneDisplayPatchTest.class.getClassLoader()) {
            Class<?> loadFixture() { return defineClass(name, bytes, 0, bytes.length); }
        }.loadFixture();
    }

    private void verifyWithRc9Loader(String owner, byte[] bytes, String overlayJar) throws Exception {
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

    private static byte[] classBytes(ClassNode node, MethodNode target) {
        var writer = new ClassWriter(0);
        node.accept(new org.objectweb.asm.ClassVisitor(ASM9, writer) {
            @Override
            public org.objectweb.asm.MethodVisitor visitMethod(int access, String name, String descriptor, String signature,
                                                               String[] exceptions) {
                if ((name.equals(target.name) && descriptor.equals(target.desc)) || name.equals(HELPER)) return null;
                return super.visitMethod(access, name, descriptor, signature, exceptions);
            }
        });
        return writer.toByteArray();
    }
}
