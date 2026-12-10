package org.fossic.starsector.preprocessing.v3;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.objectweb.asm.Opcodes.*;

import java.io.IOException;
import java.io.InputStream;
import java.io.UnsupportedEncodingException;
import java.lang.reflect.InvocationTargetException;
import java.nio.charset.StandardCharsets;
import java.util.List;
import org.fossic.starsector.preprocessing.JarWorkspace;
import org.fossic.starsector.preprocessing.PatchContext;
import org.fossic.starsector.preprocessing.PatchException;
import org.junit.jupiter.api.Test;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.VarInsnNode;

final class Rc9RulesUtf8PatchTest {
    private static final String OWNER = "fixture/CsvLoader";
    private static final String RULES = "data/campaign/rules.csv";
    private static final PatchContext CONTEXT = new PatchContext(JarWorkspace.OBF_JAR, OWNER + ".class");
    private final Rc9RulesUtf8Patch patch = new Rc9RulesUtf8Patch(OWNER, "merge", "read");

    @Test
    void patchedMergerDecodesAllUtf8WidthsAcrossShortReadsAndTheOldBlockBoundary() throws Exception {
        var merge = loadPatchedMerger();
        String prefix = "a".repeat((1 << 20) - 1);
        for (String character : List.of("é", "荒", "🌠")) {
            var shortReads = new Reads(bytes(character + "!"), 1);
            assertEquals(character + "!", merge.invoke(null, shortReads, RULES));
            assertEquals(1, shortReads.closes);
            var oldBoundary = new Reads(bytes(prefix + character + "!"), 1 << 20);
            assertEquals(prefix + character + "!", merge.invoke(null, oldBoundary, RULES));
            assertEquals(1, oldBoundary.closes);
        }
    }

    @Test
    void preservesNormalizationAndReplacementBehaviorAndCallsOriginalForOtherPaths() throws Exception {
        var merge = loadPatchedMerger();
        var normalized = new Reads(bytes("\r\ufeff\ufeffa\rb\r\nc\ufeff"), 1);
        assertEquals("\ufeffab\nc\ufeff", merge.invoke(null, normalized, RULES));
        assertEquals(1, normalized.closes);
        var malformed = new byte[] {'a', (byte) 0xe8, (byte) 0x8d, 'b', (byte) 0xf0};
        assertEquals(new String(malformed, StandardCharsets.UTF_8),
                merge.invoke(null, new Reads(malformed, 1), RULES));
        for (String path : List.of("data/campaign/rules/askoniaCrisis2.csv", RULES + ".bak")) {
            var other = new Reads(bytes("荒!"), 1);
            assertEquals("\ufffd", merge.invoke(null, other, path)); // fixture's original only reads one chunk
            assertEquals(1, other.closes);
        }
    }

    @Test
    void closesExactlyOnceAndPreservesReadAndCloseExceptionPriority() throws Exception {
        var merge = loadPatchedMerger();
        var failed = new Reads(bytes(""), 1);
        failed.readError = new IOException("read");
        assertSame(failed.readError, targetError(merge, failed));
        assertEquals(1, failed.closes);
        failed.closeError = new IOException("close");
        assertSame(failed.closeError, targetError(merge, failed));
        assertEquals(2, failed.closes);
        failed.readError = new UnsupportedEncodingException("fixture");
        failed.closeError = null;
        assertEquals("", merge.invoke(null, failed, RULES));
        assertEquals(3, failed.closes);
    }

    @Test
    void rejectsChangedReaderShapeAndAnAmbiguousOrMovedCall() {
        ClassNode changed = fixture();
        ((LdcInsnNode) changed.methods.get(1).instructions.get(1)).cst = 2048;
        assertThrows(PatchException.class, () -> patch.applyAndVerify(changed, CONTEXT));

        ClassNode repeated = fixture();
        repeated.methods.get(0).instructions.add(call());
        assertThrows(PatchException.class, () -> patch.applyAndVerify(repeated, CONTEXT));

        ClassNode moved = fixture();
        ((VarInsnNode) moved.methods.get(0).instructions.get(2)).var = 10;
        assertThrows(PatchException.class, () -> patch.applyAndVerify(moved, CONTEXT));
    }

    private java.lang.reflect.Method loadPatchedMerger() throws Exception {
        ClassNode node = fixture();
        patch.applyAndVerify(node, CONTEXT);
        // Keep the real merge descriptor during matching. The fixture returns decoded text without a game parser.
        node.methods.get(0).desc = "(Ljava/io/InputStream;Ljava/lang/String;)Ljava/lang/String;";
        var writer = new ClassWriter(ClassWriter.COMPUTE_FRAMES | ClassWriter.COMPUTE_MAXS);
        node.accept(writer);
        byte[] bytecode = writer.toByteArray();
        return new ClassLoader() {
            Class<?> define() { return defineClass(null, bytecode, 0, bytecode.length); }
        }.define().getMethod("merge", InputStream.class, String.class);
    }

    private static Throwable targetError(java.lang.reflect.Method merge, Reads reads) {
        return assertThrows(InvocationTargetException.class, () -> merge.invoke(null, reads, RULES)).getCause();
    }

    private static ClassNode fixture() {
        var node = new ClassNode();
        node.visit(V17, ACC_PUBLIC, OWNER, null, "java/lang/Object", null);
        var merge = new MethodNode(ACC_PUBLIC | ACC_STATIC, "merge", Rc9RulesUtf8Patch.MERGE_DESC, null, null);
        merge.visitVarInsn(ALOAD, 0);
        merge.visitVarInsn(ASTORE, 11);
        merge.visitVarInsn(ALOAD, 11);
        merge.instructions.add(call());
        merge.visitVarInsn(ASTORE, 13);
        merge.visitVarInsn(ALOAD, 13);
        merge.visitInsn(ARETURN);
        node.methods.add(merge);

        var read = new MethodNode(ACC_STATIC, "read", Rc9RulesUtf8Patch.READER_DESC, null, null);
        read.visitVarInsn(ALOAD, 0);
        read.visitLdcInsn(1 << 20);
        read.visitIntInsn(NEWARRAY, T_BYTE);
        read.visitInsn(DUP);
        read.visitVarInsn(ASTORE, 1);
        read.visitMethodInsn(INVOKEVIRTUAL, "java/io/InputStream", "read", "([B)I", false);
        read.visitVarInsn(ISTORE, 2);
        read.visitVarInsn(ALOAD, 0);
        read.visitMethodInsn(INVOKEVIRTUAL, "java/io/InputStream", "close", "()V", false);
        read.visitTypeInsn(NEW, "java/lang/String");
        read.visitInsn(DUP);
        read.visitVarInsn(ALOAD, 1);
        read.visitInsn(ICONST_0);
        read.visitVarInsn(ILOAD, 2);
        read.visitLdcInsn("UTF-8");
        read.visitMethodInsn(INVOKESPECIAL, "java/lang/String", "<init>", "([BIILjava/lang/String;)V", false);
        read.visitInsn(ARETURN);
        node.methods.add(read);
        return node;
    }

    private static MethodInsnNode call() {
        return new MethodInsnNode(INVOKESTATIC, OWNER, "read", Rc9RulesUtf8Patch.READER_DESC, false);
    }

    private static byte[] bytes(String text) { return text.getBytes(StandardCharsets.UTF_8); }

    private static final class Reads extends InputStream {
        private final byte[] bytes;
        private final int limit;
        private int offset;
        private int closes;
        private IOException readError;
        private IOException closeError;

        Reads(byte[] bytes, int limit) {
            this.bytes = bytes;
            this.limit = limit;
        }

        @Override public int read() throws IOException {
            if (readError != null) throw readError;
            return offset == bytes.length ? -1 : bytes[offset++] & 0xff;
        }

        @Override public int read(byte[] target, int start, int length) throws IOException {
            if (readError != null) throw readError;
            if (length == 0) return 0;
            if (offset == bytes.length) return -1;
            int count = Math.min(Math.min(length, limit), bytes.length - offset);
            System.arraycopy(bytes, offset, target, start, count);
            offset += count;
            return count;
        }

        @Override public void close() throws IOException {
            closes++;
            if (closeError != null) throw closeError;
        }
    }
}
