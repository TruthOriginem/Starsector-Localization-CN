package org.fossic.starsector.preprocessing.v3;

import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.InsnNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LabelNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodNode;
import static org.junit.jupiter.api.Assertions.*;
import static org.objectweb.asm.Opcodes.*;

class DisplayShadowMainTest {
    @TempDir Path temp;

    @Test
    void resolvesMethodWithIntermediaryTypesInItsDescriptor() throws Exception {
        var input = temp.resolve("classes.tiny");
        Files.writeString(input, "tiny\t2\t0\tobf\tintermediary\n"
                + "c\ta\tstable/Owner\n\tm\t([Lb;)Lb;\trun\tmethod_001\n"
                + "c\tb\tstable/Argument\n");
        var map = DisplayShadowMain.Symbols.load(input).owner("stable/Owner");
        var node = new ClassNode();
        node.name = "a";
        var method = new MethodNode(ACC_PUBLIC, "run", "([Lb;)Lb;", null, null);
        node.methods.add(method);
        assertSame(method, map.method(node, "method_001", "([Lstable/Argument;)Lstable/Argument;"));
        assertThrows(IllegalArgumentException.class, () -> map.method(node, "run", method.desc));
        assertThrows(IllegalArgumentException.class, () -> map.method(node, "method_001", method.desc));
    }

    @Test
    void permitsOrdinaryWritesButRejectsBranchDriftAndMissingInstructions() {
        var stock = display("story", false);
        var translated = display("故事点", false);
        var count = DisplayShadowMain.ops(stock).size();
        assertDoesNotThrow(() -> DisplayShadowMain.requireStockShape(stock, translated, count));
        assertEquals("故事点", ((LdcInsnNode) translated.instructions.get(2)).cst);
        assertThrows(IllegalArgumentException.class,
                () -> DisplayShadowMain.requireStockShape(stock, display("故事点", true), count));
        assertThrows(IllegalArgumentException.class,
                () -> DisplayShadowMain.requireStockShape(stock, display("故事点", false), count - 1));
    }

    private static MethodNode display(String text, boolean branchToThird) {
        var method = new MethodNode(ACC_PUBLIC | ACC_STATIC, "label", "()Ljava/lang/String;", null, null);
        var second = new LabelNode();
        var third = new LabelNode();
        method.instructions.add(new InsnNode(ICONST_0));
        method.instructions.add(new JumpInsnNode(IFEQ, branchToThird ? third : second));
        method.instructions.add(new LdcInsnNode(text));
        method.instructions.add(new InsnNode(ARETURN));
        method.instructions.add(second);
        method.instructions.add(new LdcInsnNode("option"));
        method.instructions.add(new InsnNode(ARETURN));
        method.instructions.add(third);
        method.instructions.add(new LdcInsnNode("fallback"));
        method.instructions.add(new InsnNode(ARETURN));
        method.maxStack = 1;
        return method;
    }
}
