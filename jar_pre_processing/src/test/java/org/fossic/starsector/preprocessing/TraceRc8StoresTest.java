package org.fossic.starsector.preprocessing;

import static org.junit.jupiter.api.Assertions.*;

import java.io.ByteArrayOutputStream;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Base64;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.jar.JarEntry;
import java.util.jar.JarOutputStream;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.Label;
import org.objectweb.asm.MethodVisitor;
import org.objectweb.asm.Opcodes;

class TraceRc8StoresTest implements Opcodes {
    private static final String OWNER = "fixture/Stores";
    private static final String DESC = "()V";
    private static final String TEXT = "同一原文";

    @Test
    void tracesStoresConservatively(@TempDir Path directory) throws Exception {
        Path jar = directory.resolve("fixture.jar");
        Path request = directory.resolve("request.tsv");
        ClassWriter writer = new ClassWriter(ClassWriter.COMPUTE_FRAMES | ClassWriter.COMPUTE_MAXS);
        writer.visit(V17, ACC_PUBLIC, OWNER, null, "java/lang/Object", null);
        Map<String, String> requests = new LinkedHashMap<>();

        MethodVisitor m = method(writer, "unread");
        m.visitLdcInsn(TEXT); m.visitVarInsn(ASTORE, 0); m.visitInsn(RETURN); end(m);
        add(requests, 1, "unread", 0, TEXT);

        m = method(writer, "overwritten");
        m.visitLdcInsn(TEXT); m.visitVarInsn(ASTORE, 0);
        m.visitInsn(ACONST_NULL); m.visitVarInsn(ASTORE, 0);
        m.visitVarInsn(ALOAD, 0); m.visitInsn(POP); m.visitInsn(RETURN); end(m);
        add(requests, 2, "overwritten", 0, TEXT);

        m = method(writer, "differentSlots");
        m.visitLdcInsn(TEXT); m.visitVarInsn(ASTORE, 0);
        m.visitLdcInsn(TEXT); m.visitVarInsn(ASTORE, 1);
        m.visitVarInsn(ALOAD, 1); m.visitInsn(POP); m.visitInsn(RETURN); end(m);
        add(requests, 3, "differentSlots", 0, TEXT);
        add(requests, 4, "differentSlots", 2, TEXT);

        m = method(writer, "backEdge");
        Label loop = new Label(); Label done = new Label();
        m.visitInsn(ACONST_NULL); m.visitVarInsn(ASTORE, 0);
        m.visitInsn(ICONST_0); m.visitVarInsn(ISTORE, 1); m.visitLabel(loop);
        m.visitVarInsn(ILOAD, 1); m.visitJumpInsn(IFEQ, done);
        m.visitVarInsn(ALOAD, 0); m.visitInsn(POP);
        m.visitLabel(done); m.visitLdcInsn(TEXT); m.visitVarInsn(ASTORE, 0);
        m.visitIincInsn(1, 1); m.visitVarInsn(ILOAD, 1); m.visitInsn(ICONST_2);
        m.visitJumpInsn(IF_ICMPLT, loop); m.visitInsn(RETURN); end(m);
        add(requests, 5, "backEdge", 8, TEXT);

        m = method(writer, "handler");
        Label start = new Label(); Label finish = new Label(); Label handler = new Label();
        m.visitTryCatchBlock(start, finish, handler, "java/lang/RuntimeException");
        m.visitLdcInsn(TEXT); m.visitVarInsn(ASTORE, 0); m.visitLabel(start);
        m.visitMethodInsn(INVOKESTATIC, OWNER, "mayThrow", DESC, false);
        m.visitLabel(finish); m.visitInsn(RETURN); m.visitLabel(handler);
        m.visitInsn(POP); m.visitVarInsn(ALOAD, 0); m.visitInsn(POP); m.visitInsn(RETURN); end(m);
        add(requests, 6, "handler", 0, TEXT);
        m = method(writer, "mayThrow"); m.visitInsn(RETURN); end(m);

        m = method(writer, "indirect");
        m.visitLdcInsn(TEXT); m.visitInsn(DUP); m.visitVarInsn(ASTORE, 0);
        m.visitInsn(POP); m.visitVarInsn(ALOAD, 0); m.visitInsn(POP); m.visitInsn(RETURN); end(m);
        add(requests, 7, "indirect", 0, TEXT);
        // Both arms reach one store, so neither can supply direct single-source evidence.
        m = method(writer, "joined");
        Label other = new Label(), join = new Label();
        m.visitInsn(ICONST_0); m.visitJumpInsn(IFEQ, other);
        m.visitLdcInsn(TEXT); m.visitJumpInsn(GOTO, join);
        m.visitLabel(other); m.visitLdcInsn(TEXT); m.visitLabel(join);
        m.visitVarInsn(ASTORE, 0); m.visitInsn(RETURN); end(m);
        add(requests, 8, "joined", 2, TEXT);
        add(requests, 9, "joined", 4, TEXT);

        m = method(writer, "wideKill");
        m.visitLdcInsn(TEXT); m.visitVarInsn(ASTORE, 1);
        m.visitInsn(LCONST_0); m.visitVarInsn(LSTORE, 0);
        m.visitVarInsn(LLOAD, 0); m.visitInsn(POP2); m.visitInsn(RETURN); end(m);
        add(requests, 10, "wideKill", 0, TEXT);
        writer.visitEnd();
        try (JarOutputStream out = new JarOutputStream(Files.newOutputStream(jar))) {
            out.putNextEntry(new JarEntry(OWNER + ".class"));
            out.write(writer.toByteArray());
            out.closeEntry();
        }
        Files.writeString(request, String.join("", requests.values()), StandardCharsets.UTF_8);
        String output = invoke(jar, request);
        String[] lines = output.split("\\R");
        assertEquals("key\tldc\tstore\tslot\tstatus\treads\tkills", lines[0]);
        Map<String, String[]> rows = new LinkedHashMap<>();
        for (int i = 1; i < lines.length; i++) {
            String[] columns = lines[i].split("\t", -1);
            assertEquals(7, columns.length, lines[i]);
            assertTrue(requests.containsKey(columns[0]), lines[i]);
            assertNull(rows.put(columns[0], columns), "duplicate result: " + columns[0]);
            assertTrue(columns[4].equals("unread") || columns[4].equals("read")
                    || columns[4].equals("unproven"), lines[i]);
        }
        assertEquals(requests.keySet(), rows.keySet());
        for (int n : new int[] {1, 2, 3, 10}) assertEquals("unread", rows.get(key(n))[4]);
        for (int n : new int[] {2, 10}) assertEquals("3", rows.get(key(n))[6]);
        for (int n : new int[] {4, 5, 6}) assertEquals("read", rows.get(key(n))[4]);
        assertEquals("6", rows.get(key(5))[5]);
        for (int n : new int[] {7, 8, 9}) assertEquals("unproven", rows.get(key(n))[4]);

        Path wrong = directory.resolve("wrong.tsv");
        Map<String, String> mismatch = new LinkedHashMap<>();
        add(mismatch, 8, "unread", 0, "错误原文");
        Files.writeString(wrong, String.join("", mismatch.values()), StandardCharsets.UTF_8);
        assertThrows(IllegalArgumentException.class, () -> invoke(jar, wrong), "wrong literal must be rejected");
    }

    private static MethodVisitor method(ClassWriter writer, String name) {
        MethodVisitor m = writer.visitMethod(ACC_PUBLIC | ACC_STATIC, name, DESC, null, null);
        m.visitCode();
        return m;
    }

    private static void end(MethodVisitor m) { m.visitMaxs(0, 0); m.visitEnd(); }

    private static String key(int number) { return String.format("fixture.jar#%06d", number); }

    private static void add(Map<String, String> requests, int number, String method, int ordinal, String text) {
        String key = key(number);
        requests.put(key, String.join("\t", key, OWNER, method, DESC, Integer.toString(ordinal),
                Base64.getEncoder().encodeToString(text.getBytes(StandardCharsets.UTF_8))) + "\n");
    }

    private static String invoke(Path jar, Path request) throws Exception {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        PrintStream original = System.out;
        try (PrintStream capture = new PrintStream(bytes, true, StandardCharsets.UTF_8)) {
            System.setOut(capture);
            TraceRc8Stores.main(new String[] {jar.toString(), request.toString()});
        } finally {
            System.setOut(original);
        }
        return bytes.toString(StandardCharsets.UTF_8);
    }
}
