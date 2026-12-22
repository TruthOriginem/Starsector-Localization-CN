package org.fossic.starsector.preprocessing.patches;

import org.fossic.starsector.preprocessing.JarWorkspace;
import org.fossic.starsector.preprocessing.PatchContext;
import org.fossic.starsector.preprocessing.PatchException;
import org.junit.jupiter.api.Test;
import org.objectweb.asm.Opcodes;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;

import java.util.Set;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

final class CampaignDateWidthPatchTest {
    @Test
    void verifiesMappedDescriptorWithoutRewritingOtherOverloads() {
        var patch = new CampaignDateWidthPatch("mapped/Date", "mapped/Position");
        var node = new ClassNode();
        node.name = "mapped/Date";
        var method = new MethodNode();
        node.methods.add(method);
        method.instructions.add(new MethodInsnNode(Opcodes.INVOKEVIRTUAL,
                "mapped/Clock", "getDay", "()I", false));
        method.instructions.add(new LdcInsnNode(","));
        method.instructions.add(new LdcInsnNode(","));
        var matching = new LdcInsnNode[4];
        var widths = new float[]{60f, 38f, 35f, 135f};
        for (int i = 0; i < widths.length; i++) {
            matching[i] = addWidth(method, widths[i], "mapped/Position");
        }
        var unrelated = addWidth(method, 60f, "other/Position");
        assertEquals(Set.of("mapped/Date.class"), patch.targetClasses());
        patch.applyAndVerify(node, new PatchContext(JarWorkspace.OBF_JAR,
                "mapped/Date.class")).requireSuccess();

        var expected = new float[]{100f, 55f, 50f, 150f};
        for (int i = 0; i < expected.length; i++) {
            assertEquals(expected[i], matching[i].cst);
        }
        assertEquals(60f, unrelated.cst);
    }

    @Test
    void rejectsDifferentClassBeforeWriting() {
        var patch = new CampaignDateWidthPatch("mapped/Date", "mapped/Position");
        var node = new ClassNode();
        node.name = "other/Date";
        assertThrows(PatchException.class, () -> patch.applyAndVerify(node,
                new PatchContext(JarWorkspace.OBF_JAR, "other/Date.class")));
    }

    private static LdcInsnNode addWidth(MethodNode method, float width, String position) {
        var literal = new LdcInsnNode(width);
        method.instructions.add(literal);
        method.instructions.add(new MethodInsnNode(Opcodes.INVOKEVIRTUAL,
                "mapped/Label", "setSize", "(FF)L" + position + ";", false));
        return literal;
    }
}
