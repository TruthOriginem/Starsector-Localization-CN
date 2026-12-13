package org.fossic.starsector.preprocessing;

import static org.junit.jupiter.api.Assertions.*;
import static org.objectweb.asm.Opcodes.*;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Base64;
import java.util.List;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.objectweb.asm.ClassWriter;

final class TargetSiteEvidenceTest {
    @TempDir Path temp;
    private static final String TEXT = "中文\nsecond line";
    private static final String TINY = "tiny\t2\t0\tobf\tintermediary\n"
            + "c\ta/A\tstable/Owner\n"
            + "\tm\t(La/B;[La/B;)V\ta\tmethod_1\n"
            + "c\ta/B\tstable/Argument\n";

    private Path jar(String name, boolean shifted, boolean unmapped) throws Exception {
        var cw = new ClassWriter(0);
        cw.visit(V17, ACC_PUBLIC, "a/A", null, "java/lang/Object", null);
        var m = cw.visitMethod(ACC_PUBLIC | ACC_STATIC, unmapped ? "missing" : "a",
                "(La/B;[La/B;)V", null, null);
        m.visitCode();
        if (shifted) {
            // Far enough from both sites that the six-opcode context is unchanged.
            m.visitInsn(NOP);
        }
        for (int i = 0; i < 8; i++) m.visitInsn(NOP);
        m.visitLdcInsn(TEXT);
        m.visitMethodInsn(INVOKESTATIC, "a/A", "sink1", "(Ljava/lang/String;)V", false);
        for (int i = 0; i < 14; i++) m.visitInsn(NOP);
        m.visitLdcInsn(TEXT);
        m.visitMethodInsn(INVOKESTATIC, "a/A", "sink2", "(Ljava/lang/String;)V", false);
        for (int i = 0; i < 8; i++) m.visitInsn(NOP);
        m.visitInsn(RETURN);
        m.visitMaxs(1, 2);
        m.visitEnd();
        cw.visitEnd();
        Path path = temp.resolve(name);
        try (var zip = new ZipOutputStream(Files.newOutputStream(path))) {
            zip.putNextEntry(new ZipEntry("a/A.class"));
            zip.write(cw.toByteArray());
            zip.closeEntry();
        }
        return path;
    }

    private Path mappings() throws Exception {
        Path path = temp.resolve("mappings.tiny");
        Files.writeString(path, TINY, StandardCharsets.UTF_8);
        return path;
    }

    private static void run(Path jar, Path tiny, Path output) throws Exception {
        TargetSiteEvidence.main(new String[]{jar.toString(), tiny.toString(), output.toString()});
    }

    private record Row(String owner, String method, String descriptor, int ordinal,
                       String original, String anchor) { }

    private static List<Row> rows(Path path) throws Exception {
        return Files.readAllLines(path, StandardCharsets.UTF_8).stream().map(line -> {
            String[] c = line.split("\t", -1);
            assertEquals(6, c.length);
            for (int i = 4; i < 6; i++) {
                assertEquals(c[i], Base64.getEncoder().encodeToString(Base64.getDecoder().decode(c[i])));
            }
            return new Row(c[0], c[1], c[2], Integer.parseInt(c[3]),
                    new String(Base64.getDecoder().decode(c[4]), StandardCharsets.UTF_8),
                    new String(Base64.getDecoder().decode(c[5]), StandardCharsets.UTF_8));
        }).toList();
    }

    @Test void emitsAllCompetitorsWithMappedDescriptorsAndStableLocalAnchors() throws Exception {
        Path tiny = mappings();
        Path first = temp.resolve("first.tsv");
        Path shifted = temp.resolve("shifted.tsv");
        run(jar("first.jar", false, false), tiny, first);
        run(jar("shifted.jar", true, false), tiny, shifted);
        var a = rows(first);
        var b = rows(shifted);
        assertEquals(2, a.size());
        assertEquals(2, b.size());
        assertEquals(a.get(0).anchor(), a.get(1).anchor());
        assertEquals(b.get(0).anchor(), b.get(1).anchor());
        for (int i = 0; i < 2; i++) {
            Row row = a.get(i);
            assertEquals("stable/Owner", row.owner());
            assertEquals("method_1", row.method());
            assertEquals("(Lstable/Argument;[Lstable/Argument;)V", row.descriptor());
            assertEquals(TEXT, row.original());
            assertEquals(i == 0 ? 8 : 24, row.ordinal());
            assertEquals(row.ordinal() + 1, b.get(i).ordinal());
            assertEquals(row.anchor(), b.get(i).anchor());
            assertEquals("{\"kind\":\"ldc-context\",\"before\":[0,0,0,0,0,0],"
                    + "\"after\":[184,0,0,0,0,0],\"uses\":[\"184:0:false\"]}", row.anchor());
        }
    }

    @Test void doesNotPublishAnUnmappedMethod() throws Exception {
        Path output = temp.resolve("unmapped.tsv");
        Path input = jar("unmapped.jar", false, true);
        Path tiny = mappings();
        var error = assertThrows(IllegalArgumentException.class, () -> run(input, tiny, output));
        assertTrue(error.getMessage().contains("Missing or ambiguous method"));
        assertFalse(Files.exists(output));
    }

    @Test void rejectsAmbiguousIntermediaryMethod() throws Exception {
        Path tiny = temp.resolve("ambiguous.tiny");
        Files.writeString(tiny, TINY.replace("c\ta/B\tstable/Argument\n",
                "\tm\t(La/B;[La/B;)V\tb\tmethod_1\n" + "c\ta/B\tstable/Argument\n"),
                StandardCharsets.UTF_8);
        Path output = temp.resolve("ambiguous.tsv");
        Path input = jar("ambiguous.jar", false, false);
        var error = assertThrows(IllegalArgumentException.class, () -> run(input, tiny, output));
        assertTrue(error.getMessage().contains("Duplicate intermediary method"));
        assertFalse(Files.exists(output));
    }

    @Test void refusesToOverwriteExistingOutput() throws Exception {
        Path output = temp.resolve("existing.tsv");
        String sentinel = "保留\n";
        Files.writeString(output, sentinel, StandardCharsets.UTF_8);
        Path input = jar("existing.jar", false, false);
        Path tiny = mappings();
        assertThrows(IllegalArgumentException.class, () -> run(input, tiny, output));
        assertEquals(sentinel, Files.readString(output, StandardCharsets.UTF_8));
    }
}
