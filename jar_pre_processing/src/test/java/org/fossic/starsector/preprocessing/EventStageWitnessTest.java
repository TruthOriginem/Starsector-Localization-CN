package org.fossic.starsector.preprocessing;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.objectweb.asm.Opcodes.*;

import java.util.Arrays;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.objectweb.asm.Label;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodNode;

final class EventStageWitnessTest {
    private static final String OWNER = "com/fs/starfarer/api/impl/campaign/intel/events/ht/HyperspaceTopographyEventIntel";
    private static final String STAGE = OWNER + "$Stage";
    private static final String DATA = "com/fs/starfarer/api/impl/campaign/intel/events/BaseEventIntel$EventStageData";
    private static final String TOOLTIP = "com/fs/starfarer/api/ui/TooltipMakerAPI";
    private static final String LABEL = "Lcom/fs/starfarer/api/ui/LabelAPI;";
    private static final String MODE = "Lcom/fs/starfarer/api/campaign/comm/IntelInfoPlugin$ListInfoMode;";
    private static final Set<String> NAMES = Set.of("REVERSE_POLARITY", "GENERATE_SLIPSURGE");

    private enum Variant {
        NORMAL, UNKNOWN, FIELD_OWNER, FIELD_NAME, STAGE_OWNER, COMPARISON, SHARED,
        OTHER_CALL, OTHER_CALL_OWNER, BAD_LENGTH, BAD_INDEX, WRONG_SOURCE, REASSIGNED, ARRAY_ESCAPE
    }

    private static void compare(MethodNode m, String stage, Label target, Variant variant) {
        m.visitVarInsn(ALOAD, 7);
        m.visitFieldInsn(GETFIELD, variant == Variant.FIELD_OWNER ? "other/Data" : DATA,
                variant == Variant.FIELD_NAME ? "other" : "id", "Ljava/lang/Object;");
        m.visitFieldInsn(GETSTATIC, variant == Variant.STAGE_OWNER ? "other/Stage" : STAGE,
                variant == Variant.UNKNOWN ? "UNKNOWN" : stage, "L" + STAGE + ";");
        m.visitJumpInsn(variant == Variant.COMPARISON ? IF_ACMPEQ : IF_ACMPNE, target);
    }

    private static void paragraph(MethodNode m, String body, String argument, Variant variant) {
        m.visitVarInsn(ALOAD, 1);
        m.visitLdcInsn(body);
        m.visitVarInsn(FLOAD, 5);
        m.visitVarInsn(ALOAD, 4);
        m.visitVarInsn(ALOAD, 6);
        m.visitInsn(variant == Variant.BAD_LENGTH ? ICONST_2 : ICONST_1);
        m.visitTypeInsn(ANEWARRAY, "java/lang/String");
        m.visitInsn(DUP);
        m.visitInsn(variant == Variant.BAD_INDEX ? ICONST_1 : ICONST_0);
        m.visitLdcInsn(argument);
        m.visitInsn(AASTORE);
        if (variant == Variant.ARRAY_ESCAPE) {
            m.visitInsn(DUP);
            m.visitMethodInsn(INVOKESTATIC, OWNER, "remember", "([Ljava/lang/String;)V", false);
        }
        m.visitMethodInsn(INVOKEINTERFACE, variant == Variant.OTHER_CALL_OWNER ? "other/Tooltip" : TOOLTIP,
                variant == Variant.OTHER_CALL ? "otherPara" : "addPara",
                "(Ljava/lang/String;FLjava/awt/Color;Ljava/awt/Color;[Ljava/lang/String;)" + LABEL, true);
        m.visitInsn(POP);
    }

    private static MethodNode method(Variant variant) {
        var m = new MethodNode(ASM9, ACC_PROTECTED, "addBulletPoints",
                "(L" + TOOLTIP + ";" + MODE + "ZLjava/awt/Color;F)V", null, null);
        var second = new Label();
        var body = new Label();
        var end = new Label();
        m.visitInsn(ACONST_NULL);
        m.visitVarInsn(ASTORE, 6);
        m.visitVarInsn(ALOAD, 0);
        m.visitMethodInsn(INVOKEVIRTUAL, OWNER, variant == Variant.WRONG_SOURCE ? "otherParam" : "getListInfoParam",
                "()Ljava/lang/Object;", false);
        m.visitTypeInsn(CHECKCAST, DATA);
        m.visitVarInsn(ASTORE, 7);
        if (variant == Variant.REASSIGNED) {
            m.visitInsn(ACONST_NULL);
            m.visitVarInsn(ASTORE, 7);
        }
        if (variant == Variant.SHARED) {
            m.visitVarInsn(ALOAD, 7);
            m.visitFieldInsn(GETFIELD, DATA, "id", "Ljava/lang/Object;");
            m.visitFieldInsn(GETSTATIC, STAGE, "GENERATE_SLIPSURGE", "L" + STAGE + ";");
            m.visitJumpInsn(IF_ACMPEQ, body);
        }
        compare(m, "REVERSE_POLARITY", second, variant);
        m.visitLabel(body);
        paragraph(m, "First body %s", "Reverse Polarity", variant);
        m.visitLabel(second);
        compare(m, "GENERATE_SLIPSURGE", end, Variant.NORMAL);
        paragraph(m, "Second body %s", "Generate Slipsurge", Variant.NORMAL);
        m.visitLabel(end);
        m.visitInsn(RETURN);
        m.visitMaxs(10, 8);
        return m;
    }

    private static Map<Integer, String> collect(MethodNode m, String owner, Set<String> names) throws Exception {
        List<AbstractInsnNode> real = Arrays.stream(m.instructions.toArray()).filter(i -> i.getOpcode() >= 0).toList();
        var sites = new LinkedHashSet<Integer>();
        for (int i = 0; i < real.size(); i++) if (real.get(i) instanceof LdcInsnNode) sites.add(i);
        return StageBranchWitness.collect(owner, m, real, LiteralUseEvidence.analyze(owner, m, sites), names);
    }

    private static int site(MethodNode m, String text) {
        var real = Arrays.stream(m.instructions.toArray()).filter(i -> i.getOpcode() >= 0).toList();
        for (int i = 0; i < real.size(); i++) {
            if (real.get(i) instanceof LdcInsnNode ldc && text.equals(ldc.cst)) return i;
        }
        throw new AssertionError(text);
    }

    @Test void assignsBodyAndSingleLiteralArgumentToEachStage() throws Exception {
        var m = method(Variant.NORMAL);
        assertEquals(Map.of(site(m, "First body %s"), "REVERSE_POLARITY",
                site(m, "Reverse Polarity"), "REVERSE_POLARITY",
                site(m, "Second body %s"), "GENERATE_SLIPSURGE",
                site(m, "Generate Slipsurge"), "GENERATE_SLIPSURGE"), collect(m, OWNER, NAMES));
    }

    @Test void rejectsUnprovenFirstBranchAndDisplayCalls() throws Exception {
        for (var variant : new Variant[] {Variant.UNKNOWN, Variant.FIELD_OWNER, Variant.FIELD_NAME,
                Variant.STAGE_OWNER, Variant.COMPARISON, Variant.SHARED, Variant.OTHER_CALL,
                Variant.OTHER_CALL_OWNER}) {
            var m = method(variant);
            var result = collect(m, OWNER, NAMES);
            assertNull(result.get(site(m, "First body %s")), variant.toString());
            assertNull(result.get(site(m, "Reverse Polarity")), variant.toString());
        }
    }

    @Test void invalidArrayShapeRejectsOnlyArgument() throws Exception {
        for (var variant : new Variant[] {Variant.BAD_LENGTH, Variant.BAD_INDEX, Variant.ARRAY_ESCAPE}) {
            var m = method(variant);
            var result = collect(m, OWNER, NAMES);
            assertEquals("REVERSE_POLARITY", result.get(site(m, "First body %s")), variant.toString());
            assertNull(result.get(site(m, "Reverse Polarity")), variant.toString());
            assertEquals("GENERATE_SLIPSURGE", result.get(site(m, "Second body %s")), variant.toString());
            assertEquals("GENERATE_SLIPSURGE", result.get(site(m, "Generate Slipsurge")), variant.toString());
        }
    }

    @Test void rejectsWrongSourceOwnerAndEmptyNames() throws Exception {
        var wrong = method(Variant.WRONG_SOURCE);
        assertEquals(Map.of(), collect(wrong, OWNER, NAMES));
        assertEquals(Map.of(), collect(method(Variant.REASSIGNED), OWNER, NAMES));
        var m = method(Variant.NORMAL);
        assertEquals(Map.of(), collect(m, "other/Owner", NAMES));
        assertEquals(Map.of(), collect(m, OWNER, Set.of()));
    }

    @Test void detailMustCompareTheUnmodifiedStageArgument() throws Exception {
        for (boolean overwrite : new boolean[] {false, true}) {
            var m = new MethodNode(ASM9, ACC_PUBLIC, "addStageDesc",
                    "(L" + TOOLTIP + ";Ljava/lang/Object;FZ)V", null, null);
            var end = new Label();
            if (overwrite) {
                m.visitInsn(ACONST_NULL);
                m.visitVarInsn(ASTORE, 2);
            }
            m.visitVarInsn(ALOAD, 2);
            m.visitFieldInsn(GETSTATIC, STAGE, "REVERSE_POLARITY", "L" + STAGE + ";");
            m.visitJumpInsn(IF_ACMPNE, end);
            m.visitVarInsn(ALOAD, 1);
            m.visitLdcInsn("Unlocks %s");
            m.visitVarInsn(FLOAD, 3);
            m.visitInsn(ACONST_NULL);
            m.visitInsn(ICONST_1);
            m.visitTypeInsn(ANEWARRAY, "java/lang/String");
            m.visitInsn(DUP);
            m.visitInsn(ICONST_0);
            m.visitLdcInsn("Reverse Polarity");
            m.visitInsn(AASTORE);
            m.visitMethodInsn(INVOKEINTERFACE, TOOLTIP, "addPara",
                    "(Ljava/lang/String;FLjava/awt/Color;[Ljava/lang/String;)" + LABEL, true);
            m.visitInsn(POP);
            m.visitLabel(end);
            m.visitInsn(RETURN);
            m.visitMaxs(8, 5);
            assertEquals(overwrite ? Map.of() : Map.of(site(m, "Unlocks %s"), "REVERSE_POLARITY",
                    site(m, "Reverse Polarity"), "REVERSE_POLARITY"), collect(m, OWNER, NAMES));
        }
    }
}
