package org.fossic.starsector.preprocessing.v3;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.objectweb.asm.Opcodes.*;

import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;
import org.fossic.starsector.preprocessing.LiteralUseEvidence;
import org.junit.jupiter.api.Test;
import org.objectweb.asm.Label;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LabelNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.VarInsnNode;

/** The price exception is a specific cache comparison, not a general display allowance. */
final class SharedPredicateExceptionTest {
    private static final String OWNER = "com/fs/starfarer/ui/impl/StandardTooltipV2$15";
    private static final String CACHE = "new.private$private";
    private static final String STRING = "Ljava/lang/String;";
    private static final String BUILDER = "java/lang/StringBuilder";
    private static final String APPEND = "(Ljava/lang/String;)Ljava/lang/StringBuilder;";
    private static final SharedPredicateGuard.Change PREFIX = new SharedPredicateGuard.Change(
            "starfarer_obf.jar#004706", "Sells for: ", "出售：每单位 ");
    private static final SharedPredicateGuard.Change SUFFIX = new SharedPredicateGuard.Change(
            "starfarer_obf.jar#004707", " per unit.", " 。");

    private static MethodNode priceMethod(boolean extraUse) {
        return priceMethod(extraUse, 87, PREFIX.source());
    }

    private static MethodNode priceMethod(boolean extraUse, int prefixAt, String source) {
        var m = new MethodNode(ASM9, ACC_PUBLIC, "advance", "(F)V", null, null);
        var done = new Label();
        for (int i = 0; i < prefixAt - 2; i++) m.visitInsn(NOP);
        m.visitTypeInsn(NEW, BUILDER);
        m.visitInsn(DUP);
        m.visitLdcInsn(source);
        m.visitMethodInsn(INVOKESPECIAL, BUILDER, "<init>", "(Ljava/lang/String;)V", false);
        m.visitLdcInsn("100 credits");
        m.visitMethodInsn(INVOKEVIRTUAL, BUILDER, "append", APPEND, false);
        m.visitInsn(NOP);
        m.visitInsn(NOP);
        m.visitLdcInsn(" per unit.");
        m.visitMethodInsn(INVOKEVIRTUAL, BUILDER, "append", APPEND, false);
        m.visitMethodInsn(INVOKEVIRTUAL, BUILDER, "toString", "()Ljava/lang/String;", false);
        m.visitVarInsn(ASTORE, 2);
        for (int i = prefixAt + 10; i < 161; i++) m.visitInsn(NOP);
        m.visitVarInsn(ALOAD, 2);                                          // 161
        m.visitVarInsn(ALOAD, 0);
        m.visitFieldInsn(GETFIELD, OWNER, CACHE, STRING);
        m.visitMethodInsn(INVOKEVIRTUAL, "java/lang/String", "equals", "(Ljava/lang/Object;)Z", false);
        m.visitJumpInsn(IFNE, done);                                       // 165
        m.visitVarInsn(ALOAD, 0);
        m.visitVarInsn(ALOAD, 2);
        m.visitMethodInsn(INVOKEVIRTUAL, OWNER, "setText", "(Ljava/lang/String;)V", false);
        m.visitVarInsn(ALOAD, 0);
        m.visitVarInsn(ALOAD, 2);
        m.visitFieldInsn(PUTFIELD, OWNER, CACHE, STRING);                   // 171
        if (extraUse) {
            m.visitVarInsn(ALOAD, 2);                                      // 172
            m.visitMethodInsn(INVOKESTATIC, "test/Unexpected", "consume", "(Ljava/lang/String;)V", false);
        } else {
            m.visitInsn(NOP);
            m.visitInsn(NOP);
        }
        for (int i = 174; i < 209; i++) m.visitInsn(NOP);
        m.visitLabel(done);
        m.visitInsn(RETURN);                                                // 209
        m.visitMaxs(4, 3);
        return m;
    }

    private static void reject(MethodNode method, Map<Integer, SharedPredicateGuard.Change> changes) {
        var error = assertThrows(IllegalArgumentException.class,
                () -> SharedPredicateGuard.check(OWNER, method, changes));
        assertTrue(error.getMessage().contains("shared predicate"), error::getMessage);
    }

    @Test void exactPriceUsesAndReviewedTranslationsAreAllowed() throws Exception {
        var method = priceMethod(false);
        assertEquals(210, DisplayShadowMain.ops(method).size());
        var graph = LiteralUseEvidence.analyze(OWNER, method, Set.of(87, 93));
        for (int at : new int[]{87, 93}) {
            var terminals = graph.get(at).stream().filter(e -> e.forwardTo() == null)
                    .map(e -> e.instruction() + ":" + e.operand()).collect(Collectors.toSet());
            assertEquals(Set.of("164:0", "168:1", "171:1"), terminals);
        }
        assertDoesNotThrow(() -> SharedPredicateGuard.check(OWNER, method, Map.of(87, PREFIX, 93, SUFFIX)));
    }

    @Test void compactPriceBoundariesStillRequireExactSitesAndDistinctLabels() {
        for (var entry : Map.of(
                87, new SharedPredicateGuard.Change(PREFIX.key(), PREFIX.source(), "出售：每单位"),
                116, new SharedPredicateGuard.Change("starfarer_obf.jar#004708", "Price: ", "购买：每单位"),
                142, new SharedPredicateGuard.Change("starfarer_obf.jar#004710", "Base value: ", "基础价值：")).entrySet()) {
            int at = entry.getKey();
            var prefix = entry.getValue();
            var method = priceMethod(false, at, prefix.source());
            var suffix = new SharedPredicateGuard.Change(
                    Map.of(87, SUFFIX.key(), 116, "starfarer_obf.jar#004709", 142, "starfarer_obf.jar#004711").get(at),
                    SUFFIX.source(), "。");
            assertDoesNotThrow(() -> SharedPredicateGuard.check(OWNER, method, Map.of(at, prefix, at + 6, suffix)));
            reject(method, Map.of(at, new SharedPredicateGuard.Change(prefix.key(), prefix.source(),
                    at == 87 ? "购买：每单位" : "出售：每单位")));
            reject(method, Map.of(at, new SharedPredicateGuard.Change(prefix.key(), prefix.source(), "{基础价值：}")));
            reject(priceMethod(true, at, prefix.source()), Map.of(at, prefix));
        }
    }

    @Test void baseValueUsesTheSameCacheButMustNotCollideWithBuyOrSell() {
        var base = new SharedPredicateGuard.Change("starfarer_obf.jar#004710", "Base value: ", "基础价值：{");
        var unit = new SharedPredicateGuard.Change("starfarer_obf.jar#004711", SUFFIX.source(), SUFFIX.translation());
        var method = priceMethod(false, 142, base.source());
        assertDoesNotThrow(() -> SharedPredicateGuard.check(OWNER, method, Map.of(142, base, 148, unit)));
        for (String other : new String[]{"购买：每单位 ", PREFIX.translation()}) {
            reject(method, Map.of(142, new SharedPredicateGuard.Change(base.key(), base.source(), other)));
        }
        reject(priceMethod(true, 142, base.source()), Map.of(142, base));
    }

    @Test void rejectsWrongKeyAndTranslationEvenWhenTheyCollide() {
        var method = priceMethod(false);
        reject(method, Map.of(87, new SharedPredicateGuard.Change(
                "starfarer_obf.jar#004707", PREFIX.source(), PREFIX.translation())));
        reject(method, Map.of(87, new SharedPredicateGuard.Change(
                PREFIX.key(), PREFIX.source(), SUFFIX.translation())));
        reject(method, Map.of(93, new SharedPredicateGuard.Change(
                SUFFIX.key(), SUFFIX.source(), PREFIX.translation())));
        reject(method, Map.of(87, new SharedPredicateGuard.Change(
                PREFIX.key(), "different source", PREFIX.translation())));
    }

    @Test void rejectsDifferentReadOrWriteCacheField() {
        for (int at : new int[]{163, 171}) {
            var method = priceMethod(false);
            var op = DisplayShadowMain.ops(method).get(at);
            method.instructions.set(op, new FieldInsnNode(at == 163 ? GETFIELD : PUTFIELD,
                    OWNER, "otherCache", STRING));
            reject(method, Map.of(87, PREFIX));
        }
    }

    @Test void rejectsComparisonJumpToAnythingButReturn() {
        var method = priceMethod(false);
        var ops = DisplayShadowMain.ops(method);
        var wrong = new LabelNode();
        method.instructions.insertBefore(ops.get(208), wrong);
        method.instructions.set(ops.get(165), new JumpInsnNode(IFNE, wrong));
        reject(method, Map.of(87, PREFIX));
    }

    @Test void rejectsAdditionalUnknownTerminal() {
        var method = priceMethod(true);
        reject(method, Map.of(87, PREFIX));
        reject(method, Map.of(93, SUFFIX));
    }

    @Test void rejectsAdditionalDisplayTerminal() {
        var method = priceMethod(false);
        var ops = DisplayShadowMain.ops(method);
        method.instructions.set(ops.get(172), new VarInsnNode(ALOAD, 0));
        method.instructions.set(ops.get(173), new VarInsnNode(ALOAD, 2));
        method.instructions.set(ops.get(174), new MethodInsnNode(
                INVOKEVIRTUAL, OWNER, "setText", "(Ljava/lang/String;)V", false));
        reject(method, Map.of(87, PREFIX));
    }
}
