package org.fossic.starsector.preprocessing.v3;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;
import java.util.zip.ZipOutputStream;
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

    @Test
    void preservesExistingEntriesAndRejectsCollidingAdditions() throws Exception {
        var stock = temp.resolve("input.jar");
        try (var zip = new ZipOutputStream(Files.newOutputStream(stock))) {
            zip.putNextEntry(new ZipEntry("stock.class"));
            zip.write(1);
            zip.closeEntry();
            zip.putNextEntry(new ZipEntry("edited.class"));
            zip.write(2);
            zip.closeEntry();
        }
        var patched = temp.resolve("patched.jar");
        DisplayShadowMain.rewrite(stock, patched, Map.of("edited.class", new byte[] {3}),
                Map.of("internal.class", new byte[] {4}));
        try (var jar = new ZipFile(patched.toFile())) {
            assertEquals(3, jar.size());
            for (var expected : Map.of("stock.class", 1, "edited.class", 3, "internal.class", 4).entrySet()) {
                try (var payload = jar.getInputStream(jar.getEntry(expected.getKey()))) {
                    assertEquals(expected.getValue().intValue(), payload.read());
                    assertEquals(-1, payload.read());
                }
            }
        }
        var collision = assertThrows(IllegalArgumentException.class,
                () -> DisplayShadowMain.rewrite(stock, temp.resolve("collision.jar"), Map.of(),
                        Map.of("stock.class", new byte[] {0})));
        assertTrue(collision.getMessage().contains("new entry already exists"));
        assertThrows(IllegalArgumentException.class,
                () -> DisplayShadowMain.rewrite(stock, temp.resolve("missing.jar"),
                        Map.of("missing.class", new byte[] {0}), Map.of()));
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
