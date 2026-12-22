package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.JarWorkspace.API_JAR;
import static org.fossic.starsector.preprocessing.JarWorkspace.COMMON_OBF_JAR;
import static org.fossic.starsector.preprocessing.JarWorkspace.OBF_JAR;
import static org.junit.jupiter.api.Assertions.*;
import static org.junit.jupiter.api.Assumptions.assumeTrue;
import static org.objectweb.asm.Opcodes.*;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.Set;
import java.util.function.Consumer;
import java.util.zip.ZipFile;
import org.fossic.starsector.preprocessing.PatchContext;
import org.fossic.starsector.preprocessing.patches.CodexWeaponTypeFilterPatch;
import org.fossic.starsector.preprocessing.patches.RendererHighlightColorNullPatch;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.Type;
import org.objectweb.asm.tree.*;

final class Rc10StructureGuardTest {
    private static final int HELPER = ACC_PRIVATE | ACC_STATIC | ACC_SYNTHETIC;
    private final ByteArrayOutputStream output = new ByteArrayOutputStream();

    private Rc10StructureGuard guard() {
        output.reset();
        return new Rc10StructureGuard(new PrintStream(output, true, StandardCharsets.UTF_8));
    }

    private String report() {
        return output.toString(StandardCharsets.UTF_8);
    }

    @Test
    void comparesAllFourRealJarsWhenSupplied() throws IOException {
        String release = System.getProperty("rc10.guard.release");
        assumeTrue(release != null, "provide -Drc10.guard.stock=<core> -Drc10.guard.release=<release>");
        String stock = System.getProperty("rc10.guard.stock");
        assertNotNull(stock, "release check requires rc10.guard.stock");
        Rc10StructureGuard.main(new String[] {stock, release});
    }

    @Test
    void missingJarsAndInvalidCommandLineFailClosed(@TempDir Path empty) {
        assertThrows(IOException.class, () -> Rc10StructureGuard.verify(empty, empty));
        assertThrows(IllegalArgumentException.class, () -> Rc10StructureGuard.main(new String[0]));
    }

    @Test
    void rejectsClassSetChangesEvenAtEqualCounts() {
        var g = guard();
        assertEquals(Set.of("C.class"), g.sharedClasses(API_JAR, Set.of("A.class", "C.class"), Set.of("C.class", "B.class")));
        assertThrows(IllegalStateException.class, g::finish);
        assertTrue(report().contains("deleted class"));
        assertTrue(report().contains("added class"));
    }

    @Test
    void allowsTypedConstantLoadsAndMissingExceptions() {
        var g = compare(c -> {
            var code = c.methods.get(0).instructions;
            ((LdcInsnNode) code.get(0)).cst = "";
            code.set(code.get(2), new IntInsnNode(SIPUSH, 300));
            code.set(code.get(4), new LdcInsnNode(0.5f));
        });
        g.finish();
        assertTrue(report().contains("old methods=0 helpers=0"));
        compare(c -> ((LdcInsnNode) c.methods.get(0).instructions.getFirst()).cst = "中文").finish();
    }

    @Test
    void protectsEveryOldContractAndRejectsExtraMembers() {
        refused(c -> c.name = "Other", "class contract");
        refused(c -> c.superName = "Other", "class contract");
        refused(c -> c.interfaces.add("Other"), "class contract");
        refused(c -> c.access |= ACC_FINAL, "class contract");
        refused(c -> c.fields.clear(), "fields");
        refused(c -> c.fields.get(0).access = ACC_PUBLIC, "fields");
        refused(c -> c.fields.add(new FieldNode(ACC_PRIVATE, "extra", "I", null, null)), "fields");
        refused(c -> c.methods.clear(), "deleted method");
        refused(c -> c.methods.get(0).desc = "(I)V", "deleted method");
        refused(c -> c.methods.get(0).access = ACC_PRIVATE, "method contract");
        refused(c -> c.methods.get(0).signature = "<T:Ljava/lang/Object;>()V", "method contract");
        refused(c -> c.methods.get(0).exceptions.add("java/io/IOException"), "method contract");
        refused(c -> c.methods.add(method(ACC_PUBLIC | ACC_SYNTHETIC, "extra", "()V")), "forbidden new method");
        refused(c -> c.methods.add(method(HELPER, "run", "(I)V")), "forbidden new method");
        refused(c -> c.methods.add(method(ACC_PRIVATE, "<init>", "(I)V")), "forbidden new method");
        refused(c -> c.methods.add(method(ACC_STATIC, "<clinit>", "()V")), "forbidden new method");
        refused(c -> c.methods.add(method(HELPER, "cn$unreviewed", "()V")), "unapproved method shape");
    }

    @Test
    void rejectsSameSizeRetargetsAndNonLiteralOperands() {
        refused(c -> ((MethodInsnNode) c.methods.get(0).instructions.get(6)).name = "next", "unapproved");
        assertTrue(report().contains("calls\t") && report().contains(".next()V"));
        refused(c -> {
            var code = c.methods.get(0).instructions;
            ((JumpInsnNode) code.get(8)).label = (LabelNode) code.get(10);
        }, "unapproved");
        assertTrue(report().contains("branches\t"));
        refused(c -> ((LdcInsnNode) c.methods.get(0).instructions.get(0)).cst = Type.getObjectType("Other"), "unapproved");
        refused(c -> c.methods.get(0).instructions.set(c.methods.get(0).instructions.get(2), new InsnNode(FCONST_0)), "unapproved");
        refused(c -> c.methods.get(0).instructions.insert(new InsnNode(NOP)), "unapproved");
    }

    @Test
    void pinsApprovedPrivateHelperEvenWhenBranchCountIsUnchanged() throws IOException {
        // The project owns this template. Exercise a real exception without any game files.
        ClassNode template;
        try (var in = RendererHighlightColorNullPatch.class.getResourceAsStream("RendererHighlightColorNullPatch.class")) {
            template = read(in.readAllBytes());
        }
        var helper = template.methods.stream().filter(m -> m.name.equals("normalizeHighlightColorsTemplate"))
                .findFirst().orElseThrow();
        helper.name = "fossic$normalizeHighlightColors";
        helper.access = HELPER;
        var owner = new ClassNode();
        owner.visit(V17, ACC_PUBLIC, "com/fs/graphics/A/Object", null, "java/lang/Object", null);
        var entry = owner.name + ".class";
        byte[] original = write(owner);
        owner.methods.add(helper);
        var orphan = guard();
        orphan.compare(COMMON_OBF_JAR, entry, original, write(owner));
        assertThrows(IllegalStateException.class, orphan::finish);
        assertTrue(report().contains("unused helper") && !report().contains("unapproved"), this::report);
        var jumps = Arrays.stream(helper.instructions.toArray()).filter(JumpInsnNode.class::isInstance)
                .map(JumpInsnNode.class::cast).toList();
        jumps.get(0).label = jumps.get(1).label;
        var drift = guard();
        drift.compare(COMMON_OBF_JAR, entry, original, write(owner));
        assertThrows(IllegalStateException.class, drift::finish);
        assertTrue(report().contains("unapproved method shape"), this::report);
    }

    @Test
    void realCodexFixIsScopedToExactJarAndShape() throws IOException {
        var patch = new CodexWeaponTypeFilterPatch();
        var entry = patch.targetClasses().iterator().next();
        var original = stockClass(API_JAR, entry);
        var node = read(original);
        patch.applyAndVerify(node, new PatchContext(API_JAR, entry));
        var approved = write(node);
        var g = guard();
        g.compare(API_JAR, entry, original, approved);
        g.finish();
        assertTrue(report().contains("matchesTags") && report().contains("calls\t"));
        var wrongJar = guard();
        wrongJar.compare(OBF_JAR, entry, original, approved);
        assertThrows(IllegalStateException.class, wrongJar::finish);
        var body = node.methods.stream().filter(m -> m.name.equals("matchesTags")).findFirst().orElseThrow();
        var call = Arrays.stream(body.instructions.toArray()).filter(MethodInsnNode.class::isInstance)
                .map(MethodInsnNode.class::cast).findFirst().orElseThrow();
        call.name = "unreviewed";
        var drift = guard();
        drift.compare(API_JAR, entry, original, write(node));
        assertThrows(IllegalStateException.class, drift::finish);
    }

    @Test
    void rejectsLocalStoryLiteralsEvenForCompleteSegments() throws IOException {
        String panel = "com/fs/starfarer/coreui/l$6.class";
        rejectStoryLiterals(OBF_JAR, panel, "createImpl", 1);
        rejectStoryLiterals(OBF_JAR, panel, "createImpl", 2);
        rejectStoryLiterals(OBF_JAR, panel, "createImpl", 7);
        String aptitude = "com/fs/starfarer/api/impl/campaign/skills/AptitudeDesc$Level0.class";
        rejectStoryLiterals(API_JAR, aptitude, "getString", 1);
        rejectStoryLiterals(API_JAR, aptitude, "getHighlights", 1);
    }

    private void rejectStoryLiterals(String jar, String entry, String name, int count) throws IOException {
        byte[] original = stockClass(jar, entry);
        var node = read(original);
        var method = node.methods.stream().filter(m -> m.name.equals(name)).findFirst().orElseThrow();
        int replaced = 0;
        for (var insn : method.instructions.toArray()) {
            if (insn instanceof FieldInsnNode field && field.getOpcode() == GETSTATIC
                    && field.owner.equals("com/fs/starfarer/api/util/Misc") && field.name.equals("STORY")) {
                method.instructions.set(field, new LdcInsnNode("故事"));
                if (++replaced == count) break;
            }
        }
        assertEquals(count, replaced);
        var g = guard();
        g.compare(jar, entry, original, write(node));
        assertThrows(IllegalStateException.class, g::finish);
        assertTrue(report().contains("unapproved method shape: " + jar + "\t" + node.name + "\t" + name), this::report);
    }

    @Test
    void rejectsMissingHelperInRealRendererFix() throws IOException {
        String entry = "com/fs/graphics/A/Object.class";
        byte[] original = stockClass(COMMON_OBF_JAR, entry);
        var node = read(original);
        var patch = new RendererHighlightColorNullPatch(new RendererHighlightColorNullPatch.Target(
                node.name, "o00000", "Ô00000", "õÓ0000"));
        patch.applyAndVerify(node, new PatchContext(COMMON_OBF_JAR, entry));
        var approved = guard();
        approved.compare(COMMON_OBF_JAR, entry, original, write(node));
        approved.finish();
        assertTrue(node.methods.removeIf(m -> m.name.equals("fossic$normalizeHighlightColors")));
        var missing = guard();
        missing.compare(COMMON_OBF_JAR, entry, original, write(node));
        assertThrows(IllegalStateException.class, missing::finish);
        assertTrue(report().contains("missing helper") && report().contains("fossic$normalizeHighlightColors"), this::report);
    }

    private static byte[] stockClass(String jar, String entry) throws IOException {
        String stock = System.getProperty("rc10.guard.stock");
        assumeTrue(stock != null, "provide -Drc10.guard.stock=<core> for real RC10 controls");
        try (var zip = new ZipFile(Path.of(stock, jar).toFile()); var in = zip.getInputStream(zip.getEntry(entry))) {
            return in.readAllBytes();
        }
    }

    private static ClassNode read(byte[] bytes) {
        var node = new ClassNode();
        new ClassReader(bytes).accept(node, 0);
        return node;
    }

    private static byte[] write(ClassNode node) {
        var writer = new ClassWriter(0);
        node.accept(writer);
        return writer.toByteArray();
    }

    private static MethodNode method(int flags, String name, String desc) {
        var method = new MethodNode(flags, name, desc, null, null);
        method.instructions.add(new InsnNode(RETURN));
        method.visitMaxs(0, 1);
        return method;
    }

    private Rc10StructureGuard compare(Consumer<ClassNode> mutate) {
        var c = new ClassNode();
        c.visit(V17, ACC_PUBLIC, "Example", null, "java/lang/Object", null);
        c.fields.add(new FieldNode(ACC_PRIVATE, "i", "I", null, null));
        var run = method(ACC_STATIC, "run", "()V");
        c.methods.add(run);
        var code = run.instructions;
        code.clear();
        var end = new LabelNode();
        code.add(new LdcInsnNode("stock"));
        code.add(new InsnNode(POP));
        code.add(new InsnNode(ICONST_0));
        code.add(new InsnNode(POP));
        code.add(new InsnNode(FCONST_0));
        code.add(new InsnNode(POP));
        code.add(new MethodInsnNode(INVOKESTATIC, "Other", "call", "()V", false));
        code.add(new InsnNode(ICONST_1));
        code.add(new JumpInsnNode(IFEQ, end));
        code.add(new InsnNode(NOP));
        code.add(new LabelNode());
        code.add(new InsnNode(NOP));
        code.add(end);
        code.add(new InsnNode(RETURN));
        run.visitMaxs(1, 0);
        byte[] original = write(c);
        mutate.accept(c);
        var g = guard();
        g.compare(API_JAR, "Example.class", original, write(c));
        return g;
    }

    private void refused(Consumer<ClassNode> mutate, String reason) {
        var g = compare(mutate);
        assertTrue(assertThrows(IllegalStateException.class, g::finish).getMessage().contains(reason), this::report);
    }
}
