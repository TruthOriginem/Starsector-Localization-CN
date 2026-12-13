package org.fossic.starsector.preprocessing.v3;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Base64;
import java.util.List;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;
import java.util.zip.ZipOutputStream;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.Opcodes;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.LdcInsnNode;

class OrdinaryShadowMainTest {
    private static final String JAR = "starfarer_obf.jar";
    private static final String DESC = "()Ljava/lang/String;";
    private static final String OWNER = "shadow/class_1";
    private static final String METHOD = "method_1";

    @TempDir Path temp;
    private Path input;
    private Path output;
    private Path tiny;
    private Path manifest;

    @BeforeEach
    void prepare() throws IOException {
        input = Files.createDirectory(temp.resolve("patched")).resolve(JAR);
        output = Files.createDirectory(temp.resolve("isolated")).resolve(JAR);
        tiny = temp.resolve("map.tiny");
        manifest = temp.resolve("writes.tsv");
        Files.writeString(tiny, "tiny\t2\t0\tobf\tintermediary\nc\tfoo/A\t" + OWNER
                + "\n\tm\t" + DESC + "\tx\t" + METHOD + "\n");
        try (var zip = new ZipOutputStream(Files.newOutputStream(input))) {
            var writer = new ClassWriter(0);
            writer.visit(Opcodes.V17, Opcodes.ACC_PUBLIC, "foo/A", null, "java/lang/Object", null);
            var m = writer.visitMethod(Opcodes.ACC_PUBLIC | Opcodes.ACC_STATIC, "x", DESC, null, null);
            m.visitCode();
            m.visitLdcInsn("Shared");
            m.visitInsn(Opcodes.POP);
            m.visitLdcInsn("Shared");
            m.visitInsn(Opcodes.ARETURN);
            m.visitMaxs(1, 0);
            m.visitEnd();
            writer.visitEnd();
            zip.putNextEntry(new ZipEntry("foo/A.class"));
            zip.write(writer.toByteArray());
            zip.closeEntry();
            zip.putNextEntry(new ZipEntry("data.txt"));
            zip.write("unchanged".getBytes(StandardCharsets.UTF_8));
            zip.closeEntry();
        }
    }

    @Test
    void usesIntermediaryNameAndChangesOnlyOneSharedLiteralOperand() throws IOException {
        Files.writeString(manifest, row("000001", "2", "Shared", "译文"));
        assertEquals(1, OrdinaryShadowMain.run(input, tiny, manifest, output));
        assertEquals(List.of("Shared", "Shared"), strings(input));
        assertEquals(List.of("Shared", "译文"), strings(output));
        assertThrows(IllegalArgumentException.class, () -> OrdinaryShadowMain.run(input, tiny, manifest, output));
    }

    @Test
    void translatesBothSharedLiteralOperandsIndependently() throws IOException {
        Files.writeString(manifest, row("000001", "0", "Shared", "甲译文")
                + row("000002", "2", "Shared", "乙译文"));
        assertEquals(2, OrdinaryShadowMain.run(input, tiny, manifest, output));
        assertEquals(List.of("Shared", "Shared"), strings(input));
        assertEquals(List.of("甲译文", "乙译文"), strings(output));
    }

    @Test
    void rejectsDriftWrongOpcodeAndDuplicateTargetWithoutPublishing() throws IOException {
        for (var bad : List.of(row("000001", "2", "Other", "译文"), row("000001", "1", "Shared", "译文"),
                row("000001", "2", "Shared", "译文") + row("000002", "2", "Shared", "别的译文"))) {
            Files.writeString(manifest, bad);
            assertThrows(IllegalArgumentException.class, () -> OrdinaryShadowMain.run(input, tiny, manifest, output));
            assertFalse(Files.exists(output));
            try (var children = Files.list(output.getParent())) { assertEquals(0, children.count()); }
        }
    }

    @Test
    void rejectsAnAmbiguousIntermediaryClass() throws IOException {
        Files.writeString(tiny, Files.readString(tiny) + "c\tfoo/B\t" + OWNER + "\n");
        Files.writeString(manifest, row("000001", "2", "Shared", "译文"));
        assertThrows(IllegalArgumentException.class, () -> OrdinaryShadowMain.run(input, tiny, manifest, output));
        assertFalse(Files.exists(output));
    }

    private static String row(String id, String ordinal, String expected, String translated) {
        return String.join("\t", JAR + "#" + id, OWNER, METHOD, DESC, ordinal, base64(expected), base64(translated)) + "\n";
    }

    private static String base64(String value) {
        return Base64.getEncoder().encodeToString(value.getBytes(StandardCharsets.UTF_8));
    }

    private static List<String> strings(Path jar) throws IOException {
        try (var zip = new ZipFile(jar.toFile()); var bytes = zip.getInputStream(zip.getEntry("foo/A.class"));
             var data = zip.getInputStream(zip.getEntry("data.txt"))) {
            assertEquals("unchanged", new String(data.readAllBytes(), StandardCharsets.UTF_8));
            var c = new ClassNode();
            new ClassReader(bytes).accept(c, 0);
            return java.util.Arrays.stream(c.methods.get(0).instructions.toArray()).filter(LdcInsnNode.class::isInstance)
                    .map(n -> (String) ((LdcInsnNode) n).cst).toList();
        }
    }
}
