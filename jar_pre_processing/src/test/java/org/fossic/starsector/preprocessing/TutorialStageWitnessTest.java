package org.fossic.starsector.preprocessing;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.objectweb.asm.Opcodes.*;

import java.util.Arrays;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.objectweb.asm.Label;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodNode;

final class TutorialStageWitnessTest {
    private static final String OWNER = "com/fs/starfarer/api/impl/campaign/tutorial/TutorialMissionIntel";
    private static final String STAGE = OWNER + "$TutorialMissionStage";
    private static final String TOOLTIP = "com/fs/starfarer/api/ui/TooltipMakerAPI";
    private static final String LABEL = "Lcom/fs/starfarer/api/ui/LabelAPI;";
    private static final String HELPER = "$SWITCH_TABLE$" + STAGE.replace('/', '$');
    private static final Map<Integer, String> TABLE = Map.of(1, "FIRST", 2, "SECOND");

    private enum Case {
        NORMAL, REORDERED, SHARED, ENTER_BODY, FALLTHROUGH, WRONG_FIELD_OWNER,
        WRONG_FIELD_NAME, WRONG_FIELD_TYPE, WRONG_ORDINAL_OWNER, WRONG_ORDINAL_NAME,
        WRONG_HELPER_OWNER, WRONG_HELPER_NAME, WRONG_HELPER_DESC, NON_DISPLAY, TWO_PARAGRAPHS
    }

    private static void paragraph(MethodNode m, String text, boolean display) {
        m.visitVarInsn(ALOAD, 1);
        m.visitLdcInsn(text);
        m.visitInsn(FCONST_0);
        m.visitMethodInsn(INVOKEINTERFACE, TOOLTIP, display ? "addPara" : "otherPara",
                "(Ljava/lang/String;F)" + LABEL, true);
        m.visitInsn(POP);
    }

    private static MethodNode method(boolean bullet, Case mode) {
        var m = new MethodNode(ASM9, ACC_PUBLIC, bullet ? "addBulletPoints" : "createSmallDescription",
                bullet ? "(L" + TOOLTIP + ";Lcom/fs/starfarer/api/campaign/comm/IntelInfoPlugin$ListInfoMode;)V"
                        : "(L" + TOOLTIP + ";FF)V", null, null);
        var first = new Label();
        var second = new Label();
        var end = new Label();
        if (mode == Case.ENTER_BODY) {
            m.visitVarInsn(ALOAD, 1);
            m.visitJumpInsn(IFNULL, first);
        }
        m.visitMethodInsn(INVOKESTATIC, mode == Case.WRONG_HELPER_OWNER ? "other/Owner" : OWNER,
                mode == Case.WRONG_HELPER_NAME ? HELPER + "x" : HELPER,
                mode == Case.WRONG_HELPER_DESC ? "()[Ljava/lang/Object;" : "()[I", false);
        m.visitVarInsn(ALOAD, 0);
        m.visitFieldInsn(GETFIELD, mode == Case.WRONG_FIELD_OWNER ? "other/Owner" : OWNER,
                mode == Case.WRONG_FIELD_NAME ? "otherStage" : "stage",
                mode == Case.WRONG_FIELD_TYPE ? "Ljava/lang/Object;" : "L" + STAGE + ";");
        m.visitMethodInsn(INVOKEVIRTUAL, mode == Case.WRONG_ORDINAL_OWNER ? "other/Stage" : STAGE,
                mode == Case.WRONG_ORDINAL_NAME ? "otherOrdinal" : "ordinal", "()I", false);
        m.visitInsn(IALOAD);
        m.visitTableSwitchInsn(1, 2, end, first, mode == Case.SHARED ? first : second);
        if (mode == Case.REORDERED) {
            m.visitLabel(second);
            paragraph(m, "Second text", true);
            m.visitJumpInsn(GOTO, end);
            m.visitLabel(first);
            paragraph(m, "First text", true);
        } else {
            m.visitLabel(first);
            paragraph(m, "First text", mode != Case.NON_DISPLAY);
            if (mode == Case.TWO_PARAGRAPHS) paragraph(m, "Extra text", true);
            if (mode != Case.FALLTHROUGH) m.visitJumpInsn(GOTO, end);
            m.visitLabel(second);
            paragraph(m, "Second text", true);
        }
        m.visitLabel(end);
        m.visitInsn(RETURN);
        m.visitMaxs(4, 4);
        return m;
    }

    private static List<AbstractInsnNode> real(MethodNode m) {
        return Arrays.stream(m.instructions.toArray()).filter(i -> i.getOpcode() >= 0).toList();
    }

    private static int site(MethodNode m, String text) {
        var instructions = real(m);
        for (int i = 0; i < instructions.size(); i++) {
            if (instructions.get(i) instanceof LdcInsnNode ldc && text.equals(ldc.cst)) return i;
        }
        throw new AssertionError(text);
    }

    private static Map<Integer, String> collect(MethodNode m, String owner, Map<Integer, String> table)
            throws Exception {
        var instructions = real(m);
        var sites = new LinkedHashSet<Integer>();
        for (int i = 0; i < instructions.size(); i++) {
            if (instructions.get(i) instanceof LdcInsnNode) sites.add(i);
        }
        return TutorialStageWitness.collect(owner, m, instructions,
                LiteralUseEvidence.analyze(owner, m, sites), table);
    }

    @Test void identifiesBothMethodShapesAndUsesLabelsRatherThanPhysicalOrder() throws Exception {
        for (boolean bullet : new boolean[] {true, false}) {
            for (var mode : List.of(Case.NORMAL, Case.REORDERED)) {
                var m = method(bullet, mode);
                assertEquals(Map.of(site(m, "First text"), "FIRST", site(m, "Second text"), "SECOND"),
                        collect(m, OWNER, TABLE), mode + " bullet=" + bullet);
            }
        }
    }

    @Test void preservesAllParagraphsInOneStageForTheResolver() throws Exception {
        var m = method(false, Case.TWO_PARAGRAPHS);
        assertEquals(Map.of(site(m, "First text"), "FIRST", site(m, "Extra text"), "FIRST",
                site(m, "Second text"), "SECOND"), collect(m, OWNER, TABLE));
    }

    @Test void rejectsInvalidFirstBranch() throws Exception {
        for (boolean bullet : new boolean[] {true, false}) {
            for (var mode : Case.values()) {
                if (mode == Case.NORMAL || mode == Case.REORDERED || mode == Case.TWO_PARAGRAPHS) continue;
                var m = method(bullet, mode);
                var result = collect(m, OWNER, TABLE);
                assertFalse(result.containsKey(site(m, "First text")), mode + " bullet=" + bullet);
            }
        }
    }

    @Test void rejectsWrongOwnerMethodShapeAndUnmappedCases() throws Exception {
        var m = method(true, Case.NORMAL);
        assertEquals(Map.of(), collect(m, "other/Owner", TABLE));
        assertEquals(Map.of(), collect(m, OWNER, Map.of()));
        assertEquals(Map.of(), collect(m, OWNER, Map.of(1, "FIRST", 3, "SECOND")));
        m.name = "otherMethod";
        assertEquals(Map.of(), collect(m, OWNER, TABLE));
        m.name = "addBulletPoints";
        m.access |= ACC_STATIC;
        assertEquals(Map.of(), collect(m, OWNER, TABLE));
        m.access &= ~ACC_STATIC;
        m.desc = "(L" + TOOLTIP + ";)V";
        assertEquals(Map.of(), collect(m, OWNER, TABLE));
    }
}
