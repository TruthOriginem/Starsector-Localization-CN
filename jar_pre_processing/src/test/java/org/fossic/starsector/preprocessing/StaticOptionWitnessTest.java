package org.fossic.starsector.preprocessing;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.objectweb.asm.Opcodes.*;

import java.util.Arrays;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.LabelNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodNode;

final class StaticOptionWitnessTest {
    private static final String OWNER = "com/fs/starfarer/api/impl/SimulatorPluginImpl";
    private static final String AUTO_OWNER = "com/fs/starfarer/api/plugins/impl/CoreAutofitPlugin";
    private static final String SIM = "com/fs/starfarer/api/plugins/SimulatorPlugin$SimOptionData";
    private static final String AUTO = "com/fs/starfarer/api/plugins/AutofitPlugin$AutofitOption";
    private static final String S = "Ljava/lang/String;";

    private MethodNode method(String target, String fieldOwner, boolean auto) {
        var m = new MethodNode(ASM9, ACC_STATIC, "test", "()V", null, null);
        m.visitTypeInsn(NEW, target);
        m.visitInsn(DUP);
        m.visitFieldInsn(GETSTATIC, fieldOwner, "KEY", S);
        m.visitLdcInsn("Title");
        if (auto) m.visitInsn(ICONST_0); else m.visitLdcInsn("Description");
        m.visitLdcInsn(auto ? "Description" : "icon");
        m.visitMethodInsn(INVOKESPECIAL, target, "<init>", auto ? "(" + S + S + "Z" + S + ")V" : "(" + S + S + S + S + ")V", false);
        m.visitInsn(POP);
        m.visitInsn(RETURN);
        m.visitMaxs(8, 0);
        return m;
    }

    private Map<Integer, String> collect(String owner, MethodNode m, Map<String, String> fields) throws Exception {
        List<AbstractInsnNode> real = Arrays.stream(m.instructions.toArray()).filter(i -> i.getOpcode() >= 0).toList();
        var sites = new LinkedHashSet<Integer>();
        for (int i = 0; i < real.size(); i++) if (real.get(i) instanceof LdcInsnNode) sites.add(i);
        return StaticOptionWitness.collect(owner, m, real, LiteralUseEvidence.analyze(owner, m, sites), fields);
    }

    @Test void matchesBothConstructorsAndReturnsMappedName() throws Exception {
        assertEquals(Map.of(3, "mapped", 4, "mapped"), collect(OWNER, method(SIM, OWNER, false), Map.of("KEY", "mapped")));
        assertEquals(Map.of(3, "mapped", 5, "mapped"), collect(AUTO_OWNER, method(AUTO, AUTO_OWNER, true), Map.of("KEY", "mapped")));
    }

    @Test void rejectsWrongOwnerFieldAndMapping() throws Exception {
        assertEquals(Map.of(), collect(OWNER, method(SIM, "other/Owner", false), Map.of("KEY", "mapped")));
        assertEquals(Map.of(), collect(OWNER, method(SIM, OWNER, false), Map.of()));
        assertEquals(Map.of(), collect("other/Owner", method(SIM, OWNER, false), Map.of("KEY", "mapped")));
        assertEquals(Map.of(), collect(OWNER, method(AUTO, OWNER, true), Map.of("KEY", "mapped")));
    }

    @Test void excludesSharedTitleUnmetRequirementAndIcon() throws Exception {
        var m = new MethodNode(ASM9, ACC_STATIC, "test", "()V", null, null);
        m.visitFieldInsn(GETSTATIC, OWNER, "KEY", S);
        m.visitVarInsn(ASTORE, 0);
        m.visitTypeInsn(NEW, SIM);
        m.visitInsn(DUP);
        m.visitVarInsn(ALOAD, 0);
        m.visitLdcInsn("Title");
        m.visitInsn(DUP);
        m.visitMethodInsn(INVOKESTATIC, "test/Sink", "log", "(" + S + ")V", false);
        m.visitLdcInsn("Description");
        m.visitInsn(ICONST_0);
        m.visitLdcInsn("Unmet requirement");
        m.visitLdcInsn("icon");
        m.visitMethodInsn(INVOKESPECIAL, SIM, "<init>", "(" + S + S + S + "Z" + S + S + ")V", false);
        m.visitInsn(POP);
        m.visitInsn(RETURN);
        m.visitMaxs(8, 1);
        assertEquals(Map.of(8, "mapped"), collect(OWNER, m, Map.of("KEY", "mapped")));
    }

    @Test void rejectsMergedFieldWithParameter() throws Exception {
        var m = new MethodNode(ASM9, ACC_STATIC, "test", "(" + S + "Z)V", null, null);
        var other = new LabelNode();
        var joined = new LabelNode();
        m.visitTypeInsn(NEW, SIM);
        m.visitInsn(DUP);
        m.visitVarInsn(ILOAD, 1);
        m.visitJumpInsn(IFEQ, other.getLabel());
        m.visitFieldInsn(GETSTATIC, OWNER, "KEY", S);
        m.visitJumpInsn(GOTO, joined.getLabel());
        m.visitLabel(other.getLabel());
        m.visitVarInsn(ALOAD, 0);
        m.visitLabel(joined.getLabel());
        m.visitLdcInsn("Title");
        m.visitLdcInsn("Description");
        m.visitLdcInsn("icon");
        m.visitMethodInsn(INVOKESPECIAL, SIM, "<init>", "(" + S + S + S + S + ")V", false);
        m.visitInsn(POP);
        m.visitInsn(RETURN);
        m.visitMaxs(8, 2);
        assertEquals(Map.of(), collect(OWNER, m, Map.of("KEY", "mapped")));
    }
}
