package org.fossic.starsector.preprocessing.v3;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.objectweb.asm.Opcodes.*;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Base64;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;
import java.util.zip.ZipOutputStream;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.Label;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodNode;

class SharedPredicateWriteTest {
    private static final String JAR = "starfarer_obf.jar";
    private static final String KEY = JAR + "#900001";
    private static final String CLASS = "fixture/SharedUse";
    private static final String OWNER = "shadow/SharedUse";
    private static final String METHOD = "render";
    private static final String MAPPED_METHOD = "method_1";
    private static final String DESC = "(Ljava/lang/String;)Ljava/lang/String;";
    private static final String SOURCE = "Shared";
    private static final String TRANSLATION = "译文";

    @TempDir Path temp;

    private enum Shape { RECEIVER, ARGUMENT, BUILDER, INDEPENDENT, DUPLICATED, MERGED, OBJECTS_EQUALS }
    private record Fixture(Path input, Path output, Path tiny, Path manifest, byte[] original) {}
    private record Observation(String text, boolean comparison) {}

    @Test
    void rejectsSharedLocalAsEqualsReceiverAndReturn() throws IOException {
        assertRejected(Shape.RECEIVER);
    }

    @Test
    void rejectsSharedLocalAsEqualsArgumentAndReturn() throws IOException {
        assertRejected(Shape.ARGUMENT);
    }

    @Test
    void rejectsBuilderResultUsedByEqualsAndReturn() throws IOException {
        assertRejected(Shape.BUILDER);
    }

    @Test
    void rejectsDuplicatedValueUsedByEqualsAndReturn() throws IOException {
        assertRejected(Shape.DUPLICATED);
    }

    @Test
    void rejectsMergedValueUsedByEqualsAndReturn() throws IOException {
        assertRejected(Shape.MERGED);
    }

    @Test
    void rejectsValueUsedByObjectsEqualsAndReturn() throws IOException {
        assertRejected(Shape.OBJECTS_EQUALS);
    }

    @Test
    void permitsIndependentEqualLiteralWithoutChangingComparisonOrInput() throws Exception {
        var fixture = fixture(Shape.INDEPENDENT);
        assertEquals(1, OrdinaryShadowMain.run(fixture.input(), fixture.tiny(), fixture.manifest(), fixture.output()));
        assertArrayEquals(fixture.original(), Files.readAllBytes(fixture.input()));
        assertEquals(new Observation(SOURCE, true), invoke(fixture.input(), SOURCE));
        assertEquals(new Observation(SOURCE, false), invoke(fixture.input(), "different"));
        assertEquals(new Observation(TRANSLATION, true), invoke(fixture.output(), SOURCE));
        assertEquals(new Observation(TRANSLATION, false), invoke(fixture.output(), "different"));
    }

    private void assertRejected(Shape shape) throws IOException {
        var fixture = fixture(shape);
        var failure = assertThrows(IllegalArgumentException.class,
                () -> OrdinaryShadowMain.run(fixture.input(), fixture.tiny(), fixture.manifest(), fixture.output()));
        assertTrue(failure.getMessage().contains(KEY), failure::getMessage);
        assertTrue(failure.getMessage().contains("shared predicate"), failure::getMessage);
        assertArrayEquals(fixture.original(), Files.readAllBytes(fixture.input()));
        assertFalse(Files.exists(fixture.output()));
        try (var entries = Files.list(fixture.output().getParent())) {
            assertEquals(0, entries.count(), "failed write must not leave a staged file");
        }
    }

    private Fixture fixture(Shape shape) throws IOException {
        var input = Files.createDirectory(temp.resolve("patched")).resolve(JAR);
        var output = Files.createDirectory(temp.resolve("isolated")).resolve(JAR);
        var tiny = temp.resolve("mapping.tiny");
        var manifest = temp.resolve("writes.tsv");
        Files.writeString(tiny, "tiny\t2\t0\tobf\tintermediary\nc\t" + CLASS + "\t" + OWNER
                + "\n\tm\t" + DESC + "\t" + METHOD + "\t" + MAPPED_METHOD + "\n", StandardCharsets.UTF_8);

        var node = new ClassNode();
        node.visit(V17, ACC_PUBLIC, CLASS, null, "java/lang/Object", null);
        node.visitField(ACC_PUBLIC | ACC_STATIC, "comparison", "Z", null, null).visitEnd();
        var method = new MethodNode(ASM9, ACC_PUBLIC | ACC_STATIC, METHOD, DESC, null, null);
        method.visitCode();
        if (shape == Shape.MERGED) {
            var alternative = new Label();
            var joined = new Label();
            method.visitVarInsn(ALOAD, 0);
            method.visitJumpInsn(IFNULL, alternative);
            method.visitLdcInsn(SOURCE);
            method.visitJumpInsn(GOTO, joined);
            method.visitLabel(alternative);
            method.visitLdcInsn("Other");
            method.visitLabel(joined);
        } else if (shape == Shape.BUILDER) {
            method.visitTypeInsn(NEW, "java/lang/StringBuilder");
            method.visitInsn(DUP);
            method.visitLdcInsn(SOURCE);
            method.visitMethodInsn(INVOKESPECIAL, "java/lang/StringBuilder", "<init>", "(Ljava/lang/String;)V", false);
            method.visitLdcInsn("!");
            method.visitMethodInsn(INVOKEVIRTUAL, "java/lang/StringBuilder", "append",
                    "(Ljava/lang/String;)Ljava/lang/StringBuilder;", false);
            method.visitMethodInsn(INVOKEVIRTUAL, "java/lang/StringBuilder", "toString", "()Ljava/lang/String;", false);
        } else {
            method.visitLdcInsn(SOURCE);
        }
        if (shape == Shape.DUPLICATED) {
            method.visitInsn(DUP);
            method.visitVarInsn(ALOAD, 0);
            method.visitMethodInsn(INVOKEVIRTUAL, "java/lang/String", "equals", "(Ljava/lang/Object;)Z", false);
            method.visitFieldInsn(PUTSTATIC, CLASS, "comparison", "Z");
        } else {
            method.visitVarInsn(ASTORE, 1);
            method.visitVarInsn(ALOAD, shape == Shape.ARGUMENT ? 0 : 1);
            method.visitVarInsn(ALOAD, shape == Shape.ARGUMENT ? 1 : 0);
            if (shape == Shape.OBJECTS_EQUALS) {
                method.visitMethodInsn(INVOKESTATIC, "java/util/Objects", "equals",
                        "(Ljava/lang/Object;Ljava/lang/Object;)Z", false);
            } else {
                method.visitMethodInsn(INVOKEVIRTUAL, "java/lang/String", "equals", "(Ljava/lang/Object;)Z", false);
            }
            method.visitFieldInsn(PUTSTATIC, CLASS, "comparison", "Z");
            if (shape == Shape.INDEPENDENT) method.visitLdcInsn(SOURCE);
            else method.visitVarInsn(ALOAD, 1);
        }
        method.visitInsn(ARETURN);
        method.visitMaxs(0, 0);
        method.visitEnd();
        node.methods.add(method);
        node.visitEnd();

        int ordinal = 0;
        int target = -1;
        for (var insn : method.instructions) {
            if (insn.getOpcode() < 0) continue;
            if (insn instanceof LdcInsnNode literal && SOURCE.equals(literal.cst)) {
                target = ordinal;
                if (shape != Shape.INDEPENDENT) break;
            }
            ordinal++;
        }
        if (target < 0) throw new AssertionError("fixture has no target LDC");
        var writer = new ClassWriter(ClassWriter.COMPUTE_FRAMES | ClassWriter.COMPUTE_MAXS);
        node.accept(writer);
        try (var zip = new ZipOutputStream(Files.newOutputStream(input))) {
            zip.putNextEntry(new ZipEntry(CLASS + ".class"));
            zip.write(writer.toByteArray());
            zip.closeEntry();
            zip.putNextEntry(new ZipEntry("data.txt"));
            zip.write("unchanged".getBytes(StandardCharsets.UTF_8));
            zip.closeEntry();
        }
        Files.writeString(manifest, String.join("\t", KEY, OWNER, MAPPED_METHOD, DESC,
                Integer.toString(target), base64(SOURCE), base64(TRANSLATION)) + "\n", StandardCharsets.UTF_8);
        return new Fixture(input, output, tiny, manifest, Files.readAllBytes(input));
    }

    private static String base64(String value) {
        return Base64.getEncoder().encodeToString(value.getBytes(StandardCharsets.UTF_8));
    }

    private static Observation invoke(Path jar, String input) throws Exception {
        byte[] bytes;
        try (var zip = new ZipFile(jar.toFile()); var stream = zip.getInputStream(zip.getEntry(CLASS + ".class"));
             var data = zip.getInputStream(zip.getEntry("data.txt"))) {
            bytes = stream.readAllBytes();
            assertEquals("unchanged", new String(data.readAllBytes(), StandardCharsets.UTF_8));
        }
        class Loader extends ClassLoader {
            Class<?> loadFixture() { return defineClass(null, bytes, 0, bytes.length); }
        }
        var type = new Loader().loadFixture();
        var text = (String) type.getMethod(METHOD, String.class).invoke(null, input);
        return new Observation(text, type.getField("comparison").getBoolean(null));
    }
}
