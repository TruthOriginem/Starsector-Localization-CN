package org.fossic.starsector.preprocessing;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.objectweb.asm.Opcodes.*;

import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.objectweb.asm.Label;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.MethodNode;

final class Rc8PercentPrefixTest {
    private static final String OWNER = "test/Example";
    private static final String BUILDER = "java/lang/StringBuilder";
    private static final String APPEND_STRING = "(Ljava/lang/String;)Ljava/lang/StringBuilder;";

    private static final class Fixture {
        final MethodNode method = new MethodNode(ASM9, ACC_STATIC, "example",
                "(FLjava/lang/Object;)Ljava/lang/String;", null, null);
        int ldc;

        void newBuilder() {
            method.visitTypeInsn(NEW, BUILDER);
            method.visitInsn(DUP);
        }

        void init(String desc) {
            method.visitMethodInsn(INVOKESPECIAL, BUILDER, "<init>", desc, false);
        }

        void append(String desc) {
            method.visitMethodInsn(INVOKEVIRTUAL, BUILDER, "append", desc, false);
        }

        void template() {
            ldc = ops().size();
            method.visitLdcInsn("% foo");
        }

        List<AbstractInsnNode> ops() {
            var result = new ArrayList<AbstractInsnNode>();
            for (var insn : method.instructions) {
                if (insn.getOpcode() >= 0) result.add(insn);
            }
            return result;
        }

        String inspect() throws Exception {
            method.visitMethodInsn(INVOKEVIRTUAL, BUILDER, "toString", "()Ljava/lang/String;", false);
            method.visitInsn(ARETURN);
            method.visitMaxs(4, 3);
            var edges = LiteralUseEvidence.analyze(OWNER, method, Set.of(ldc)).get(ldc);
            return Rc8PercentPrefix.inspect(ops(), ldc, edges);
        }

        void defaultConstructor() {
            newBuilder();
            init("()V");
        }
    }

    @Test void recognizesIntegerAppend() throws Exception {
        var f = new Fixture();
        f.defaultConstructor();
        f.method.visitInsn(ICONST_1);
        f.append("(I)Ljava/lang/StringBuilder;");
        f.template();
        f.append(APPEND_STRING);
        assertEquals("int_append", f.inspect());
    }

    @Test void recognizesIntegerStringConstructor() throws Exception {
        var f = new Fixture();
        f.newBuilder();
        f.method.visitVarInsn(FLOAD, 0);
        f.method.visitInsn(F2I);
        f.method.visitMethodInsn(INVOKESTATIC, "java/lang/String", "valueOf", "(I)Ljava/lang/String;", false);
        f.init("(Ljava/lang/String;)V");
        f.template();
        f.append(APPEND_STRING);
        assertEquals("int_constructor", f.inspect());
    }

    @Test void recognizesObjectStringConstructor() throws Exception {
        var f = new Fixture();
        f.newBuilder();
        f.method.visitVarInsn(ALOAD, 1);
        f.method.visitMethodInsn(INVOKESTATIC, "java/lang/String", "valueOf",
                "(Ljava/lang/Object;)Ljava/lang/String;", false);
        f.init("(Ljava/lang/String;)V");
        f.template();
        f.append(APPEND_STRING);
        assertEquals("object_constructor", f.inspect());
    }

    @Test void recognizesStringAppend() throws Exception {
        var f = new Fixture();
        f.defaultConstructor();
        f.method.visitLdcInsn("prefix");
        f.append(APPEND_STRING);
        f.template();
        f.append(APPEND_STRING);
        assertEquals("string_append", f.inspect());
    }

    @Test void labelBetweenIntegerAppendAndTemplateIsUnproven() throws Exception {
        var f = new Fixture();
        f.defaultConstructor();
        f.method.visitInsn(ICONST_1);
        f.append("(I)Ljava/lang/StringBuilder;");
        f.method.visitLabel(new Label());
        f.template();
        f.append(APPEND_STRING);
        assertEquals("unproven", f.inspect());
    }

    @Test void characterAppendIsNotIntegerEvidence() throws Exception {
        var f = new Fixture();
        f.defaultConstructor();
        f.method.visitInsn(ICONST_1);
        f.append("(C)Ljava/lang/StringBuilder;");
        f.template();
        f.append(APPEND_STRING);
        assertEquals("unproven", f.inspect());
    }

    @Test void storedAndReloadedTemplateIsUnproven() throws Exception {
        var f = new Fixture();
        f.defaultConstructor();
        f.method.visitInsn(ICONST_1);
        f.append("(I)Ljava/lang/StringBuilder;");
        f.template();
        f.method.visitVarInsn(ASTORE, 2);
        f.method.visitVarInsn(ALOAD, 2);
        f.append(APPEND_STRING);
        assertEquals("unproven", f.inspect());
    }
}