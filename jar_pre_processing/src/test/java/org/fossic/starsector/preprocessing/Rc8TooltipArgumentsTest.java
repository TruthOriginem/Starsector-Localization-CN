package org.fossic.starsector.preprocessing;

import static org.junit.jupiter.api.Assertions.*;
import static org.objectweb.asm.Opcodes.*;

import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.objectweb.asm.Label;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.MethodNode;

final class Rc8TooltipArgumentsTest {
    private static final String OWNER = "test/Example";
    private static final String TOOLTIP = "com/fs/starfarer/api/ui/TooltipMakerAPI";
    private static final String LABEL = "Lcom/fs/starfarer/api/ui/LabelAPI;";
    private static final String ONE = "(Ljava/lang/String;FLjava/awt/Color;[Ljava/lang/String;)" + LABEL;
    private static final String TWO = "(Ljava/lang/String;FLjava/awt/Color;Ljava/awt/Color;[Ljava/lang/String;)" + LABEL;

    private enum ArrayKind { INLINE, FORWARDED, WRONG_INDEX, MISSING, DYNAMIC, BRANCH, NESTED }

    private static final class Fixture {
        final MethodNode method = new MethodNode(ASM9, ACC_STATIC, "example",
                "(L" + TOOLTIP + ";[Ljava/lang/String;I)V", null, null);
        final int ldc;
        final int array;
        final List<Integer> stores = new ArrayList<>();
        final int call;

        Fixture(String template, int colors, int length, ArrayKind kind, String owner, String name, String desc) {
            method.visitVarInsn(ALOAD, 0);
            ldc = rank();
            method.visitLdcInsn(template);
            if (kind == ArrayKind.FORWARDED)
                method.visitMethodInsn(INVOKESTATIC, "java/lang/String", "valueOf",
                        "(Ljava/lang/Object;)Ljava/lang/String;", false);
            method.visitInsn(FCONST_0);
            method.visitInsn(ACONST_NULL);
            if (colors == 2) method.visitInsn(ACONST_NULL);
            array = kind == ArrayKind.DYNAMIC ? -1 : rank() + 1;
            if (kind == ArrayKind.DYNAMIC) {
                method.visitVarInsn(ALOAD, 1);
            } else {
                push(length);
                method.visitTypeInsn(ANEWARRAY, "java/lang/String");
                for (int i = 0; i < length; i++) {
                    if (kind == ArrayKind.MISSING && i == length - 1) break;
                    method.visitInsn(DUP);
                    push(kind == ArrayKind.WRONG_INDEX && i == 0 ? 1 : i);
                    if (kind == ArrayKind.BRANCH && i == 0) {
                        Label alternate = new Label();
                        Label done = new Label();
                        method.visitVarInsn(ILOAD, 2);
                        method.visitJumpInsn(IFEQ, alternate);
                        method.visitLdcInsn("first");
                        method.visitJumpInsn(GOTO, done);
                        method.visitLabel(alternate);
                        method.visitLdcInsn("second");
                        method.visitLabel(done);
                    } else if (kind == ArrayKind.NESTED) {
                        method.visitVarInsn(ALOAD, 1);
                        push(0);
                        method.visitInsn(AALOAD);
                        method.visitMethodInsn(INVOKESTATIC, OWNER, "value", "(Ljava/lang/String;)Ljava/lang/String;", false);
                    } else {
                        method.visitLdcInsn("value" + i);
                    }
                    stores.add(rank());
                    method.visitInsn(AASTORE);
                }
            }
            call = rank();
            method.visitMethodInsn(INVOKEINTERFACE, owner, name, desc, true);
            method.visitInsn(POP);
            method.visitInsn(RETURN);
            method.visitMaxs(16, 3);
        }

        Fixture(String template, int colors, int length, ArrayKind kind) {
            this(template, colors, length, kind, TOOLTIP, "addPara", colors == 1 ? ONE : TWO);
        }

        int rank() {
            int count = 0;
            for (AbstractInsnNode op : method.instructions) if (op.getOpcode() >= 0) count++;
            return count;
        }

        void push(int value) {
            method.visitInsn(ICONST_0 + value);
        }

        String inspect() throws Exception {
            var ops = new ArrayList<AbstractInsnNode>();
            for (var op : method.instructions) if (op.getOpcode() >= 0) ops.add(op);
            var edges = LiteralUseEvidence.analyze(OWNER, method, Set.of(ldc)).get(ldc);
            return new Rc8TooltipArguments(OWNER, method, ops).inspect(ldc, edges);
        }

        String expectedInline(String status) {
            return call + "\t" + colors() + "\tinline\t" + array + "\t"
                    + stores.size() + "\t" + String.join(",", stores.stream().map(String::valueOf).toList())
                    + "\t" + status;
        }

        int colors() {
            return ((org.objectweb.asm.tree.MethodInsnNode) realCall()).desc.equals(TWO) ? 2 : 1;
        }

        AbstractInsnNode realCall() {
            for (var op : method.instructions) if (op instanceof org.objectweb.asm.tree.MethodInsnNode m
                    && m.owner.equals(TOOLTIP)) return op;
            throw new AssertionError();
        }
    }

    private static String wrapped(int n) {
        return "{%s}".repeat(n);
    }

    @Test void acceptsBothSignaturesAndOneThroughFiveSlotsIncludingNestedValues() throws Exception {
        for (int colors = 1; colors <= 2; colors++) {
            for (int length = 1; length <= 5; length++) {
                for (var kind : List.of(ArrayKind.INLINE, ArrayKind.NESTED)) {
                    var f = new Fixture(wrapped(length), colors, length, kind);
                    assertEquals(f.expectedInline("wrapped_in_order"), f.inspect(),
                            "colors=" + colors + ", length=" + length + ", kind=" + kind);
                }
            }
        }
    }

    @Test void rejectsIncorrectOrMissingStoresAndControlFlow() throws Exception {
        for (var kind : List.of(ArrayKind.WRONG_INDEX, ArrayKind.MISSING, ArrayKind.BRANCH)) {
            var f = new Fixture("{%s}{%s}", 1, 2, kind);
            assertEquals(f.call + "\t1\tunproven_stores\t\t\t\t", f.inspect(), kind.toString());
        }
    }

    @Test void forwardedTemplateIsNotDirectEvidence() throws Exception {
        var f = new Fixture("{%s}", 1, 1, ArrayKind.FORWARDED);
        assertEquals(f.call + "\t1\tindirect_template\t\t\t\t", f.inspect());
    }

    @Test void detectsDynamicArray() throws Exception {
        var f = new Fixture("{%s}", 2, 1, ArrayKind.DYNAMIC);
        assertEquals(f.call + "\t2\tindirect_array\t\t\t\t", f.inspect());
    }

    @Test void rejectsWrongTooltipSignatures() {
        for (var f : List.of(
                new Fixture("{%s}", 1, 1, ArrayKind.INLINE, "test/Other", "addPara", ONE),
                new Fixture("{%s}", 1, 1, ArrayKind.INLINE, TOOLTIP, "other", ONE),
                new Fixture("{%s}", 1, 1, ArrayKind.INLINE, TOOLTIP, "addPara",
                        "(Ljava/lang/String;FLjava/awt/Color;[Ljava/lang/Object;)" + LABEL))) {
            assertThrows(IllegalArgumentException.class, f::inspect);
        }
    }

    @Test void checksFormatAgainstAllArguments() throws Exception {
        for (var row : List.of(
                new Object[] {"{%s}{%s}", 2, "wrapped_in_order"},
                new Object[] {"{%s}", 2, "unused_argument"},
                new Object[] {"{%s} value1 ", 2, "literal_highlight_candidate:12:dmFsdWUx"},
                new Object[] {"{%s} value1 value1 ", 2, "unused_argument"},
                new Object[] {"{%s}{%s}", 1, "format_error"},
                new Object[] {"%s", 1, "unwrapped"},
                new Object[] {"%s", 2, "unused_argument"},
                new Object[] {"%.3s", 1, "unsupported_format"},
                new Object[] {"%S", 1, "unsupported_format"},
                new Object[] {"%1000000000s", 1, "unsupported_format"},
                new Object[] {"{%s}%%", 1, "wrapped_in_order"},
                new Object[] {"{%1$s}{%1$s}", 1, "reordered_or_repeated"},
                new Object[] {"{%2$s}{%1$s}", 2, "reordered_or_repeated"},
                new Object[] {"plain", 0, "empty_array"},
                new Object[] {"RC8_arg_0_end {%s}", 1, "collision"})) {
            var f = new Fixture((String) row[0], 1, (int) row[1], ArrayKind.INLINE);
            assertEquals(f.expectedInline((String) row[2]), f.inspect(), row[0].toString());
        }
    }
}
