package org.fossic.starsector.preprocessing;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.InputStream;
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.Opcodes;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.InsnNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LabelNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodNode;

class StageEnumNamesTest {
    enum Example { FIRST, SECOND }

    private ClassNode example() throws Exception {
        try (InputStream in = Example.class.getResourceAsStream("StageEnumNamesTest$Example.class")) {
            ClassNode node = new ClassNode();
            new ClassReader(in).accept(node, 0);
            return node;
        }
    }

    @Test void acceptsJavac() throws Exception {
        assertEquals(Set.of("FIRST", "SECOND"), StageEnumNames.collect(example()));
    }

    @Test void rejectsForgedNamesAndConstructor() throws Exception {
        ClassNode node = example();
        MethodNode cl = node.methods.stream().filter(m -> m.name.equals("<clinit>")).findFirst().orElseThrow();
        for (AbstractInsnNode n : cl.instructions) {
            if (n instanceof LdcInsnNode l && "FIRST".equals(l.cst)) {
                l.cst = "SECOND";
                break;
            }
        }
        assertTrue(StageEnumNames.collect(node).isEmpty());
        node = example();
        MethodNode ctor = node.methods.stream().filter(m -> m.name.equals("<init>")).findFirst().orElseThrow();
        ctor.instructions.insert(new InsnNode(Opcodes.NOP));
        assertTrue(StageEnumNames.collect(node).isEmpty());
    }

    @Test void rejectsDuplicateFieldsAndInvalidOrdinal() throws Exception {
        ClassNode node = example();
        node.fields.add(node.fields.stream().filter(f -> f.name.equals("FIRST")).findFirst().orElseThrow());
        assertTrue(StageEnumNames.collect(node).isEmpty());
        node = example();
        MethodNode cl = node.methods.stream().filter(m -> m.name.equals("<clinit>")).findFirst().orElseThrow();
        for (AbstractInsnNode n : cl.instructions) {
            if (n.getOpcode() == Opcodes.ICONST_1) {
                cl.instructions.set(n, new InsnNode(Opcodes.ICONST_0));
                break;
            }
        }
        assertTrue(StageEnumNames.collect(node).isEmpty());
    }

    @Test void rejectsUnexpectedInitializersAndControlFlow() throws Exception {
        ClassNode node = example();
        MethodNode cl = node.methods.stream().filter(m -> m.name.equals("<clinit>")).findFirst().orElseThrow();
        cl.instructions.insert(new InsnNode(Opcodes.ACONST_NULL));
        assertTrue(StageEnumNames.collect(node).isEmpty());
        node = example();
        cl = node.methods.stream().filter(m -> m.name.equals("<clinit>")).findFirst().orElseThrow();
        LabelNode label = new LabelNode();
        cl.instructions.insert(new JumpInsnNode(Opcodes.GOTO, label));
        cl.instructions.add(label);
        assertTrue(StageEnumNames.collect(node).isEmpty());
    }
}
