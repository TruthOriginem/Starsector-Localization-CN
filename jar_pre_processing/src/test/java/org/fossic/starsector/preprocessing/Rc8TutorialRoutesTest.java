package org.fossic.starsector.preprocessing;

import static org.junit.jupiter.api.Assertions.*;
import static org.objectweb.asm.Opcodes.*;

import org.junit.jupiter.api.Test;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.Handle;
import org.objectweb.asm.MethodVisitor;

final class Rc8TutorialRoutesTest {
    private static final String ROOT = "com/fs/starfarer/tutorial/";
    private static final String CONTROLLER = ROOT + "o0OO";
    private static final String STEP = ROOT + "combat/I";
    private static final String OTHER = "example/Caller";

    private static ClassReader makeClass(String name, java.util.function.Consumer<MethodVisitor> body) {
        var writer = new ClassWriter(0);
        writer.visit(V17, ACC_PUBLIC, name, null, "java/lang/Object", null);
        var method = writer.visitMethod(ACC_PUBLIC | ACC_STATIC, "test", "()V", null, null);
        method.visitCode();
        body.accept(method);
        method.visitInsn(RETURN);
        method.visitMaxs(2, 0);
        method.visitEnd();
        writer.visitEnd();
        return new ClassReader(writer.toByteArray());
    }

    private static ClassReader call(String caller, String owner, int opcode, String name) {
        return makeClass(caller, m -> m.visitMethodInsn(opcode, owner, name, "()V", false));
    }

    @Test
    void rejectsControllerConstructorAndHandle() {
        assertThrows(IllegalArgumentException.class,
                () -> Rc8TutorialRoutes.checkReferences(call(OTHER, CONTROLLER, INVOKESPECIAL, "<init>")));
        var handle = makeClass(OTHER, m -> m.visitLdcInsn(
                new Handle(H_NEWINVOKESPECIAL, CONTROLLER, "<init>", "()V", false)));
        assertThrows(IllegalArgumentException.class, () -> Rc8TutorialRoutes.checkReferences(handle));
    }

    @Test
    void rejectsSeparateStepEntryButAllowsControllerRegistration() {
        assertThrows(IllegalArgumentException.class,
                () -> Rc8TutorialRoutes.checkReferences(call(OTHER, STEP, INVOKESPECIAL, "<init>")));
        assertDoesNotThrow(() -> Rc8TutorialRoutes.checkReferences(call(CONTROLLER, STEP, INVOKESPECIAL, "<init>")));
    }

    @Test
    void rejectsExactReflectiveNames() {
        for (String name : new String[] {CONTROLLER.replace('/', '.'), STEP, STEP.replace('/', '.')}) {
            var reader = makeClass(OTHER, m -> m.visitLdcInsn(name));
            assertThrows(IllegalArgumentException.class, () -> Rc8TutorialRoutes.checkReferences(reader), name);
        }
    }

    @Test
    void allowsStaticFactoryAndDifferentCaseNames() {
        assertDoesNotThrow(() -> Rc8TutorialRoutes.checkReferences(call(OTHER, CONTROLLER, INVOKESTATIC, "factory")));
        assertDoesNotThrow(() -> Rc8TutorialRoutes.checkReferences(call(OTHER, ROOT + "combat/i", INVOKESPECIAL, "<init>")));
        var reader = makeClass(OTHER, m -> m.visitLdcInsn("com.fs.starfarer.tutorial.combat.i"));
        assertDoesNotThrow(() -> Rc8TutorialRoutes.checkReferences(reader));
    }
}