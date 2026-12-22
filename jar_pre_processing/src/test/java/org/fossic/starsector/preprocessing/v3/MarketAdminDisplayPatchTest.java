package org.fossic.starsector.preprocessing.v3;

import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.junit.jupiter.api.Test;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.tree.*;
import static org.fossic.starsector.preprocessing.v3.MarketAdminDisplayPatch.*;
import static org.junit.jupiter.api.Assertions.*;
import static org.objectweb.asm.Opcodes.*;

class MarketAdminDisplayPatchTest {
    @Test
    void rejectsBothOrdinaryTranslationsInsteadOfRewritingThem() {
        for (var key : new String[]{"supply_bonus", "demand_reduction", "fuel_supply_bonus"}) {
            var source = producer(key, ENGLISH);
            var overlay = producer(key, "管理员");
            assertDoesNotThrow(() -> checkProducer(source, key));
            var failure = assertThrows(IllegalArgumentException.class, () -> checkProducer(overlay, key));
            assertTrue(failure.getMessage().contains("#001369–001370"));
            assertEquals("管理员", ((LdcInsnNode) overlay.instructions.get(3)).cst);
        }
    }

    @Test
    void eitherLocalizedPredicateIsRejectedBeforeEditing() {
        for (int changed = 0; changed < 2; changed++) {
            var method = new MethodNode();
            for (int i = 0; i < 2; i++) {
                method.instructions.add(new LdcInsnNode(i == changed ? "管理员" : ENGLISH));
                method.instructions.add(new MethodInsnNode(INVOKEVIRTUAL, "java/lang/String", "startsWith", "(" + TEXT + ")Z", false));
            }
            var failure = assertThrows(IllegalArgumentException.class, () -> commoditySites(method, false));
            assertTrue(failure.getMessage().contains("predicate value drift"));
            assertEquals(4, method.instructions.size());
        }
    }

    @Test
    void helperIsPrivateAndHasIndependentValidFrames() throws Exception {
        var node = helper("TestOwner");
        assertEquals(ACC_PRIVATE | ACC_STATIC | ACC_SYNTHETIC, node.access);
        assertEquals(HELPER_DESC, node.desc);
        var writer = new ClassWriter(0);
        writer.visit(V17, ACC_PUBLIC, "TestOwner", null, "java/lang/Object", null);
        node.accept(writer);
        assertDoesNotThrow(() -> BytecodeVerifier.verify(writer.toByteArray()));
    }

    private static MethodNode producer(String statKey, String label) {
        var method = new MethodNode();
        method.instructions.add(new LdcInsnNode(statKey));
        method.instructions.add(new InsnNode(FCONST_0));
        method.instructions.add(new MethodInsnNode(INVOKEINTERFACE, "com/fs/starfarer/api/util/DynamicStatsAPI",
                "getValue", "(" + TEXT + "F)F", true));
        method.instructions.add(new LdcInsnNode(label));
        method.instructions.add(new MethodInsnNode(INVOKEVIRTUAL, STAT, "modifyFlat", "(" + TEXT + "F" + TEXT + ")V", false));
        return method;
    }
}
