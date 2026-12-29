package org.fossic.starsector.preprocessing.v3;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.objectweb.asm.Opcodes.*;

import java.util.List;
import java.util.Map;
import org.fossic.starsector.preprocessing.v3.SharedPredicateGuard.Change;
import org.junit.jupiter.api.Test;
import org.objectweb.asm.Label;
import org.objectweb.asm.tree.MethodNode;

final class FleetSuffixGuardTest {
    private static final String OWNER = "com/fs/starfarer/api/impl/campaign/FleetInteractionDialogPluginImpl";
    private static final String FACTION = "com/fs/starfarer/api/campaign/FactionAPI";
    private static final String BUILDER = "java/lang/StringBuilder";
    private static final String STRING = "Ljava/lang/String;";
    private static final String KEY = "starfarer.api.jar#000587";

    // Preserve the two relevant paths and ordinal positions, without requiring a game Jar.
    private static MethodNode fixture(int at, String prefix, int branch) {
        var m = new MethodNode(ASM9, ACC_PUBLIC, "getString", "(" + STRING + ")" + STRING, null, null);
        var join = new Label();
        for (int i = 0; i < at - 6; i++) m.visitInsn(NOP);
        m.visitTypeInsn(NEW, BUILDER);
        m.visitInsn(DUP);
        m.visitInsn(ACONST_NULL);
        m.visitMethodInsn(INVOKEINTERFACE, FACTION, "getEntityNamePrefix", "()" + STRING, true);
        m.visitMethodInsn(INVOKESTATIC, "java/lang/String", "valueOf", "(Ljava/lang/Object;)" + STRING, false);
        m.visitMethodInsn(INVOKESPECIAL, BUILDER, "<init>", "(" + STRING + ")V", false);
        m.visitLdcInsn(" forces");
        m.visitMethodInsn(INVOKEVIRTUAL, BUILDER, "append", "(" + STRING + ")Ljava/lang/StringBuilder;", false);
        m.visitMethodInsn(INVOKEVIRTUAL, BUILDER, "toString", "()" + STRING, false);
        m.visitVarInsn(ASTORE, 15);
        m.visitVarInsn(ALOAD, 15);
        m.visitLdcInsn(prefix);
        m.visitMethodInsn(INVOKEVIRTUAL, "java/lang/String", "startsWith", "(" + STRING + ")Z", false);
        m.visitJumpInsn(branch, join);
        for (int i = 8; i < 11; i++) m.visitInsn(NOP);
        m.visitInsn(ACONST_NULL);
        m.visitMethodInsn(INVOKEINTERFACE, FACTION, "getDisplayName", "()" + STRING, true);
        for (int i = 13; i < 18; i++) m.visitInsn(NOP);
        m.visitVarInsn(ASTORE, 15);
        m.visitLabel(join);
        for (int i = 19; i < 51; i++) m.visitInsn(NOP);
        m.visitVarInsn(ALOAD, 1);
        m.visitLdcInsn("pattern");
        m.visitVarInsn(ALOAD, 15);
        m.visitMethodInsn(INVOKEVIRTUAL, "java/lang/String", "replaceAll", "(" + STRING + STRING + ")" + STRING, false);
        m.visitInsn(ARETURN);
        m.visitMaxs(3, 16);
        return m;
    }

    @Test void bothSuffixesPreserveTheEmptyPrefixFallback() {
        var ally = new Change(KEY, " forces", " 势力");
        var enemy = new Change("starfarer.api.jar#000590", " forces", " 敌方势力");
        assertDoesNotThrow(() -> SharedPredicateGuard.check(OWNER, fixture(386, " ", IFEQ), Map.of(386, ally)));
        assertDoesNotThrow(() -> SharedPredicateGuard.check(OWNER, fixture(451, " ", IFEQ), Map.of(451, enemy)));
        reject(fixture(386, " ", IFEQ), Map.of(386, enemy));
        reject(fixture(386, "", IFEQ), Map.of(386, ally));
        reject(fixture(386, " ", IFNE), Map.of(386, ally));
        var space = new Change("starfarer.api.jar#990001", " ", "");
        reject(fixture(386, " ", IFEQ), Map.of(386, ally, 391, space));
        reject(fixture(386, " ", IFEQ), Map.of(391, space));
    }

    @Test void rejectsMissingSpaceAndReplacementMetacharacters() {
        for (var value : List.of("", " ", "势力", "　势力", " $1", " \\x")) {
            reject(fixture(386, " ", IFEQ), Map.of(386, new Change(KEY, " forces", value)));
        }
    }

    private static void reject(MethodNode method, Map<Integer, Change> batch) {
        assertThrows(IllegalArgumentException.class, () -> SharedPredicateGuard.check(OWNER, method, batch));
    }
}
