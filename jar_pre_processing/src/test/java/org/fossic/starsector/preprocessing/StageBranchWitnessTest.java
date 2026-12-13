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
import org.objectweb.asm.tree.InsnList;
import org.objectweb.asm.tree.InsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TypeInsnNode;

final class StageBranchWitnessTest {
    private static final String OWNER = "com/fs/starfarer/api/impl/campaign/missions/academy/GADetectHyperspaceOddity";
    private static final String STAGE = OWNER + "$Stage";
    private static final String TOOLTIP = "com/fs/starfarer/api/ui/TooltipMakerAPI";
    private static final String LABEL = "Lcom/fs/starfarer/api/ui/LabelAPI;";
    private static final Set<String> NAMES = Set.of("VISIT_ELEK", "GO_TO_SITE");

    private enum Case {
        NORMAL, UNKNOWN, FIELD_OWNER, STAGE_OWNER, COMPARISON, ENTER_COMPARE, ENTER_BODY,
        SHARED, HANDLER, NESTED, CROSS_JUMP, OTHER_CALL
    }

    private static void paragraph(MethodNode m, String text, boolean next, boolean other) {
        m.visitVarInsn(ALOAD, 1);
        m.visitLdcInsn(text);
        if (next) m.visitVarInsn(ALOAD, 2);
        m.visitVarInsn(FLOAD, next ? 3 : 2);
        m.visitMethodInsn(INVOKEINTERFACE, TOOLTIP, other ? "otherPara" : "addPara",
                next ? "(Ljava/lang/String;Ljava/awt/Color;F)" + LABEL : "(Ljava/lang/String;F)" + LABEL, true);
        m.visitInsn(POP);
    }

    private static MethodNode method(boolean next, Case mode) {
        var m = new MethodNode(ASM9, ACC_PUBLIC, next ? "addNextStepText" : "addDescriptionForNonEndStage",
                next ? "(L" + TOOLTIP + ";Ljava/awt/Color;F)Z" : "(L" + TOOLTIP + ";FF)V", null, null);
        var compareMiddle = new Label();
        var body = new Label();
        var second = new Label();
        var end = new Label();
        var start = new Label();
        var handler = new Label();
        if (mode == Case.ENTER_COMPARE) {
            m.visitVarInsn(ALOAD, 0);
            m.visitJumpInsn(GOTO, compareMiddle);
        } else if (mode == Case.ENTER_BODY) {
            m.visitJumpInsn(GOTO, body);
        }
        if (mode == Case.SHARED) {
            m.visitVarInsn(ALOAD, 0);
            m.visitFieldInsn(GETFIELD, OWNER, "currentStage", "Ljava/lang/Object;");
            m.visitFieldInsn(GETSTATIC, STAGE, "GO_TO_SITE", "L" + STAGE + ";");
            m.visitJumpInsn(IF_ACMPEQ, body);
        }
        m.visitLabel(start);
        m.visitVarInsn(ALOAD, 0);
        m.visitLabel(compareMiddle);
        m.visitFieldInsn(GETFIELD, mode == Case.FIELD_OWNER ? "other/Owner" : OWNER, "currentStage", "Ljava/lang/Object;");
        m.visitFieldInsn(GETSTATIC, mode == Case.STAGE_OWNER ? "other/Stage" : STAGE,
                mode == Case.UNKNOWN ? "UNKNOWN" : "VISIT_ELEK", "L" + STAGE + ";");
        m.visitJumpInsn(mode == Case.COMPARISON ? IF_ACMPEQ : IF_ACMPNE, second);
        m.visitLabel(body);
        if (mode == Case.NESTED) {
            paragraph(m, "Before branch", next, false);
            m.visitVarInsn(ALOAD, 1);
            m.visitJumpInsn(IFNULL, end);
        }
        if (mode == Case.CROSS_JUMP) {
            var target = new Label();
            m.visitVarInsn(ALOAD, 1);
            m.visitLdcInsn("First stage");
            m.visitJumpInsn(GOTO, target);
            m.visitLabel(target);
            m.visitVarInsn(FLOAD, next ? 3 : 2);
            m.visitMethodInsn(INVOKEINTERFACE, TOOLTIP, "addPara", "(Ljava/lang/String;F)" + LABEL, true);
            m.visitInsn(POP);
        } else {
            paragraph(m, "First stage", next, mode == Case.OTHER_CALL);
        }
        if (next) {
            m.visitInsn(ICONST_1);
            m.visitInsn(IRETURN);
        } else {
            m.visitJumpInsn(GOTO, end);
        }
        m.visitLabel(second);
        m.visitVarInsn(ALOAD, 0);
        m.visitFieldInsn(GETFIELD, OWNER, "currentStage", "Ljava/lang/Object;");
        m.visitFieldInsn(GETSTATIC, STAGE, "GO_TO_SITE", "L" + STAGE + ";");
        m.visitJumpInsn(IF_ACMPNE, end);
        paragraph(m, "Second stage", next, false);
        if (next) {
            m.visitInsn(ICONST_1);
            m.visitInsn(IRETURN);
        }
        m.visitLabel(end);
        if (next) m.visitInsn(ICONST_0);
        m.visitInsn(next ? IRETURN : RETURN);
        if (mode == Case.HANDLER) {
            m.visitLabel(handler);
            m.visitInsn(POP);
            if (next) m.visitInsn(ICONST_0);
            m.visitInsn(next ? IRETURN : RETURN);
            m.visitTryCatchBlock(start, second, handler, "java/lang/Exception");
        }
        m.visitMaxs(4, 4);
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

    @Test void identifiesTwoDistinctStagesInBothRealMethodShapes() throws Exception {
        for (boolean next : new boolean[] {true, false}) {
            var m = method(next, Case.NORMAL);
            assertEquals(Map.of(site(m, "First stage"), "VISIT_ELEK", site(m, "Second stage"), "GO_TO_SITE"),
                    collect(m, OWNER, NAMES));
        }
    }

    @Test void builderMustFeedOnlyTheDisplayCall() throws Exception {
        var m = method(false, Case.NORMAL);
        var literal = Arrays.stream(m.instructions.toArray()).filter(n -> n instanceof LdcInsnNode).findFirst().orElseThrow();
        String builder = "java/lang/StringBuilder";
        var before = new InsnList();
        before.add(new TypeInsnNode(NEW, builder));
        before.add(new InsnNode(DUP));
        m.instructions.insertBefore(literal, before);
        var after = new InsnList();
        after.add(new MethodInsnNode(INVOKESPECIAL, builder, "<init>", "(Ljava/lang/String;)V", false));
        var rendered = new MethodInsnNode(INVOKEVIRTUAL, builder, "toString", "()Ljava/lang/String;", false);
        after.add(rendered);
        m.instructions.insert(literal, after);
        int index = site(m, "First stage");
        assertEquals("VISIT_ELEK", collect(m, OWNER, NAMES).get(index));
        var extra = new InsnList();
        extra.add(new InsnNode(DUP));
        extra.add(new MethodInsnNode(INVOKESTATIC, OWNER, "remember", "(Ljava/lang/String;)V", false));
        m.instructions.insert(rendered, extra);
        assertNull(collect(m, OWNER, NAMES).get(index));
    }

    @Test void keepsOnlyCallsCompletedBeforeTheNestedBranch() throws Exception {
        for (boolean next : new boolean[] {true, false}) {
            var m = method(next, Case.NESTED);
            assertEquals(Map.of(site(m, "Before branch"), "VISIT_ELEK", site(m, "Second stage"), "GO_TO_SITE"),
                    collect(m, OWNER, NAMES));
        }
    }

    @Test void rejectsUnprovenFirstStage() throws Exception {
        for (boolean next : new boolean[] {true, false}) {
            for (var mode : Case.values()) {
                if (mode == Case.NORMAL) continue;
                var m = method(next, mode);
                var result = collect(m, OWNER, NAMES);
                assertNull(result.get(site(m, "First stage")), mode + " next=" + next);
            }
        }
    }

    @Test void rejectsUnknownOwnerAndEmptyNames() throws Exception {
        var m = method(true, Case.NORMAL);
        assertEquals(Map.of(), collect(m, "other/Owner", NAMES));
        assertEquals(Map.of(), collect(m, OWNER, Set.of()));
    }
}
