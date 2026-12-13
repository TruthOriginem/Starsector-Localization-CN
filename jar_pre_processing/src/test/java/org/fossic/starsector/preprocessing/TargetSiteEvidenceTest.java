package org.fossic.starsector.preprocessing;

import static org.junit.jupiter.api.Assertions.*;
import static org.junit.jupiter.api.Assumptions.assumeTrue;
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
        return writeJar(name, cw);
    }

    private Path writeJar(String name, ClassWriter cw) throws Exception {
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
            assertEquals("{\"kind\":\"ldc-flow\",\"before\":[0,0,0,0,0,0],"
                    + "\"after\":[184,0,0,0,0,0],\"uses\":[\"184:0:false\"],"
                    + "\"flow\":[\"D:184:0:false:(T)V\"]}", row.anchor());
        }
    }

    @Test void distinguishesForwardedArgumentShapesWithoutRecordingGameNames() throws Exception {
        var cw = new ClassWriter(0);
        cw.visit(V17, ACC_PUBLIC, "a/A", null, "java/lang/Object", null);
        var m = cw.visitMethod(ACC_PUBLIC | ACC_STATIC, "a", "(La/B;[La/B;)V", null, null);
        m.visitCode();
        for (String arg : List.of("[La/Secret;", "[[Ljava/lang/String;")) {
            for (int i = 0; i < 8; i++) m.visitInsn(NOP);
            m.visitTypeInsn(NEW, "java/lang/StringBuilder");
            m.visitInsn(DUP);
            m.visitLdcInsn(TEXT);
            m.visitMethodInsn(INVOKESPECIAL, "java/lang/StringBuilder", "<init>", "(Ljava/lang/String;)V", false);
            m.visitMethodInsn(INVOKEVIRTUAL, "java/lang/StringBuilder", "toString", "()Ljava/lang/String;", false);
            m.visitInsn(ACONST_NULL);
            m.visitMethodInsn(INVOKESTATIC, "a/A", "sink", "(Ljava/lang/String;" + arg + ")V", false);
            for (int i = 0; i < 8; i++) m.visitInsn(NOP);
        }
        m.visitInsn(RETURN);
        m.visitMaxs(3, 2);
        m.visitEnd();
        Path output = temp.resolve("flow.tsv");
        run(writeJar("flow.jar", cw), mappings(), output);
        var rows = rows(output);
        assertEquals(2, rows.size());
        String first = rows.get(0).anchor();
        assertTrue(first.contains("D:183:1:false:(T)V"), first);
        assertTrue(first.contains("F:184:0:false:(T[R)V"), first);
        assertFalse(first.contains("Secret"));
        assertEquals(first.replace("(T[R)V", "(T[[T)V"), rows.get(1).anchor());
    }

    private static final String STORE_TINY = "tiny\t2\t0\tobf\tintermediary\nc\ta/A\tstable/Owner\n"
            + "\tm\t()V\t<clinit>\t<clinit>\n";
    private static final String FIELD = "\tf\tLjava/lang/String;\tPRIVATE_NAME\tfield_000001\n";

    private Path stores() throws Exception {
        var cw = new ClassWriter(0);
        String desc = "Ljava/lang/String;";
        cw.visit(V17, ACC_PUBLIC, "a/A", null, "java/lang/Object", null);
        cw.visitField(ACC_STATIC, "PRIVATE_NAME", desc, null, null).visitEnd();
        cw.visitField(ACC_STATIC, "OTHER", desc, null, null).visitEnd();
        cw.visitField(ACC_PUBLIC, "INSTANCE", desc, null, null).visitEnd();
        cw.visitField(ACC_STATIC, "NUMBER", "I", null, null).visitEnd();
        var m = cw.visitMethod(ACC_STATIC, "<clinit>", "()V", null, null);
        m.visitCode();
        m.visitLdcInsn(TEXT);
        m.visitFieldInsn(PUTSTATIC, "a/A", "PRIVATE_NAME", desc);
        m.visitLdcInsn(TEXT);
        m.visitFieldInsn(PUTSTATIC, "a/B", "PRIVATE_NAME", desc);
        m.visitLdcInsn(TEXT);
        m.visitFieldInsn(PUTSTATIC, "a/A", "OTHER", desc);
        m.visitLdcInsn(TEXT);
        m.visitInsn(DUP);
        m.visitFieldInsn(PUTSTATIC, "a/A", "PRIVATE_NAME", desc);
        m.visitFieldInsn(PUTSTATIC, "a/A", "OTHER", desc);
        m.visitInsn(RETURN);
        m.visitMaxs(2, 0);
        m.visitEnd();
        return writeJar("stores.jar", cw);
    }

    @Test void emitsOnlyAnUnsharedLocalStaticStoreAndHidesThePhysicalName() throws Exception {
        Path input = stores();
        Path tiny = temp.resolve("store.tiny");
        Path output = temp.resolve("stores.tsv");
        Files.writeString(tiny, STORE_TINY + FIELD, StandardCharsets.UTF_8);
        run(input, tiny, output);
        var mapped = rows(output);
        assertEquals(4, mapped.size());
        assertTrue(mapped.get(0).anchor().contains("\"field\":\"field_000001\""));
        assertFalse(mapped.get(0).anchor().contains("PRIVATE_NAME"));
        Files.writeString(tiny, STORE_TINY, StandardCharsets.UTF_8);
        Path legacy = temp.resolve("legacy.tsv");
        run(input, tiny, legacy);
        var old = rows(legacy);
        assertFalse(old.get(0).anchor().contains("\"field\""));
        assertEquals(old.subList(1, 4), mapped.subList(1, 4));
    }

    @Test void refusesUnverifiedOrCollidingTinyFieldsBeforePublishing() throws Exception {
        Path input = stores();
        Path tiny = temp.resolve("bad.tiny");
        Path output = temp.resolve("bad.tsv");
        for (String fields : List.of(FIELD.replace("PRIVATE_NAME", "MISSING"),
                FIELD.replace("PRIVATE_NAME", "INSTANCE"), FIELD.replace("PRIVATE_NAME", "NUMBER"),
                FIELD.replace("Ljava/lang/String;", "I"), FIELD.replace("field_000001", "field_000000"),
                FIELD.replace("field_000001", "x"), FIELD + FIELD.replace("PRIVATE_NAME", "OTHER"),
                FIELD + FIELD.replace("field_000001", "field_000002"))) {
            Files.writeString(tiny, STORE_TINY + fields, StandardCharsets.UTF_8);
            assertThrows(IllegalArgumentException.class, () -> run(input, tiny, output), fields);
            assertFalse(Files.exists(output));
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

    private static final String RC8_TINY = "tiny\t2\t0\tobf\tintermediary\n"
            + "c\tcom/fs/starfarer/campaign/ui/marketinfo/o0Oo\tstable/MarketInfo\n"
            + "\tm\t()Ljava/lang/String;\tOÖ0000\tmethod_1\n";

    @Test void rejectsSameDirectoryCompanionWithoutTheAppendContract() throws Exception {
        Path api = temp.resolve("starfarer.api.jar");
        Path obf = jar("starfarer_obf.jar", false, false);
        Path tiny = mappings();
        Path output = temp.resolve("unsupported.tsv");
        var cw = new ClassWriter(0);
        cw.visit(V17, ACC_PUBLIC, BasePostfixWitness.PICKER, null, "java/lang/Object", null);
        cw.visitEnd();
        try (var zip = new ZipOutputStream(Files.newOutputStream(api))) {
            zip.putNextEntry(new ZipEntry(BasePostfixWitness.PICKER + ".class"));
            zip.write(cw.toByteArray());
            zip.closeEntry();
        }
        assertRejectedWithoutOutput(obf, tiny, output, api);
    }

    @Test void realRc8FactionPostfixRequiresVerifiedApiCompanion() throws Exception {
        String property = System.getProperty("rc8.postfix.jar");
        assumeTrue(property != null && !property.isBlank(), "Set rc8.postfix.jar to the RC8 API jar");
        Path api = Path.of(property).toAbsolutePath().normalize();
        Path obf = api.resolveSibling("starfarer_obf.jar");
        Path tiny = temp.resolve("rc8.tiny");
        Files.writeString(tiny, RC8_TINY, StandardCharsets.UTF_8);

        Path legacy = temp.resolve("rc8-legacy.tsv");
        run(obf, tiny, legacy);
        var legacyRows = rows(legacy);
        assertEquals(78, legacyRows.size());
        assertTrue(legacyRows.stream().noneMatch(row -> row.anchor().contains("\"factionPostfix\"")));

        Path output = temp.resolve("rc8-api.tsv");
        TargetSiteEvidence.main(new String[]{obf.toString(), tiny.toString(), output.toString(), api.toString()});
        var withApi = rows(output);
        assertEquals(78, withApi.size());
        for (int i = 0; i < 78; i++) {
            assertTrue(withApi.get(i).anchor().contains("\"factionPostfix\":\"faction:78:" + i + "\""),
                    "Missing faction postfix at index " + i);
        }
        assertEquals("Inc", withApi.get(52).original());
        assertEquals("MC", withApi.get(56).original());

        Path otherDir = Files.createDirectory(temp.resolve("other"));
        Path otherApi = otherDir.resolve(api.getFileName());
        try (var zip = new ZipOutputStream(Files.newOutputStream(otherApi))) {
            // A valid empty ZIP is sufficient to exercise the companion path check.
        }
        Path wrongTarget = temp.resolve("wrong-target.jar");
        try (var zip = new ZipOutputStream(Files.newOutputStream(wrongTarget))) {
            // Do not copy or modify either game archive.
        }
        assertRejectedWithoutOutput(obf, tiny, temp.resolve("obf-as-api.tsv"), obf);
        assertRejectedWithoutOutput(obf, tiny, temp.resolve("other-api.tsv"), otherApi);
        assertRejectedWithoutOutput(wrongTarget, tiny, temp.resolve("wrong-target.tsv"), api);
    }

    private static void assertRejectedWithoutOutput(Path target, Path tiny, Path output, Path api) {
        assertThrows(IllegalArgumentException.class, () -> TargetSiteEvidence.main(
                new String[]{target.toString(), tiny.toString(), output.toString(), api.toString()}));
        assertFalse(Files.exists(output), "Rejected input must not publish output: " + output);
    }
}
