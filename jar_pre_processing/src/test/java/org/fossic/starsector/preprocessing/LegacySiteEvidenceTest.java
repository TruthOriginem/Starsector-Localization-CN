package org.fossic.starsector.preprocessing;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Set;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;
import java.util.zip.ZipOutputStream;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.Handle;
import org.objectweb.asm.Opcodes;

final class LegacySiteEvidenceTest {
    @TempDir Path temp;

    private static byte[] sample(boolean wide, String text, boolean field, boolean bootstrap) {
        var writer = new ClassWriter(0);
        writer.visit(Opcodes.V17, Opcodes.ACC_PUBLIC, "test/Example", null, "java/lang/Object", null);
        if (wide) {
            for (int i = 0; i < 140; i++) {
                writer.newConst("padding_" + i);
            }
        }
        if (field) {
            writer.visitField(Opcodes.ACC_STATIC | Opcodes.ACC_FINAL,
                    "CONST", "Ljava/lang/String;", null, text).visitEnd();
        }
        var m = writer.visitMethod(Opcodes.ACC_STATIC, "method", "()V", null, null);
        m.visitCode();
        m.visitLdcInsn(text);
        m.visitInsn(Opcodes.POP);
        m.visitLdcInsn(text);
        m.visitInsn(Opcodes.POP);
        if (bootstrap) {
            var factory = new Handle(Opcodes.H_INVOKESTATIC, "java/lang/invoke/StringConcatFactory",
                    "makeConcatWithConstants", "(Ljava/lang/invoke/MethodHandles$Lookup;Ljava/lang/String;"
                    + "Ljava/lang/invoke/MethodType;Ljava/lang/String;[Ljava/lang/Object;)"
                    + "Ljava/lang/invoke/CallSite;", false);
            m.visitInvokeDynamicInsn("concat", "()Ljava/lang/String;", factory, text);
            m.visitInsn(Opcodes.POP);
        }
        m.visitInsn(Opcodes.RETURN);
        m.visitMaxs(1, 0);
        m.visitEnd();
        writer.visitEnd();
        return writer.toByteArray();
    }

    @Test void followsUtf8ReferencesAndNormalizesLdcWidths() {
        var e = LegacySiteEvidence.compareClass(sample(true, "same", false, false),
                sample(false, "same", false, false));
        var sites = e.sites();
        assertTrue(e.hasPatchedClass());
        assertEquals(2, sites.size());
        assertTrue(sites.get(0).load().utf8Index() > 255);
        assertEquals(sites.get(0).load().utf8Index(), sites.get(1).load().utf8Index());
        assertEquals(List.of(0, 2), sites.stream().map(s -> s.load().instruction()).toList());
        assertEquals(List.of(0, 4), sites.stream().map(s -> s.load().legacyOffset()).toList());
        assertTrue(sites.stream().allMatch(LegacySiteEvidence.Site::equivalentMethod));
    }

    @Test void refusesSameInstructionOrdinalsWhenOperandsDiffer() {
        var e = LegacySiteEvidence.compareClass(sample(false, "before", false, false),
                sample(false, "after", false, false));
        assertFalse(e.sites().get(0).equivalentMethod());
        var absent = LegacySiteEvidence.compareClass(sample(false, "before", false, false), null);
        assertFalse(absent.hasPatchedClass());
        assertFalse(absent.sites().get(0).equivalentMethod());
    }

    @Test void recordsNonLdcFieldAndBootstrapReferences() {
        for (boolean field : new boolean[]{true, false}) {
            var bytes = sample(false, "shared", field, !field);
            var e = LegacySiteEvidence.compareClass(bytes, bytes);
            assertEquals(Set.of(e.sites().get(0).load().utf8Index()), e.nonLdc());
        }
    }

    @Test void rejectsBaselineWithDifferentEntryContents() throws IOException {
        var first = writeJar(temp.resolve("a.jar"), new byte[]{1});
        var second = writeJar(temp.resolve("b.jar"), new byte[]{2});
        try (var a = new ZipFile(first.toFile()); var b = new ZipFile(second.toFile())) {
            var ex = assertThrows(IllegalArgumentException.class,
                    () -> LegacySiteEvidence.verifyRebuild(a, b));
            assertTrue(ex.getMessage().contains("data.txt"));
        }
    }

    private static Path writeJar(Path path, byte[] data) throws IOException {
        try (var out = new ZipOutputStream(Files.newOutputStream(path))) {
            out.putNextEntry(new ZipEntry("data.txt"));
            out.write(data);
        }
        return path;
    }
}
