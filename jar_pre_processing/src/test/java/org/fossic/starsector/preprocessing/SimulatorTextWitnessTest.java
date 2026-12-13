package org.fossic.starsector.preprocessing;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.objectweb.asm.Opcodes.*;

import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LabelNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.VarInsnNode;

final class SimulatorTextWitnessTest {
    private static final String OWNER = "com/fs/starfarer/api/impl/SimulatorPluginImpl";
    private static final String SIM = "com/fs/starfarer/api/plugins/SimulatorPlugin$SimOptionData";
    private static final String CHECK = "com/fs/starfarer/api/plugins/SimulatorPlugin$SimOptionCheckboxData";
    private static final String B = "java/lang/StringBuilder";
    private static final String S = "Ljava/lang/String;";
    private static final String FOUR = "(" + S + S + S + S + ")V";
    private static final String SIX = "(" + S + S + S + "Z" + S + S + ")V";
    private static final String THREE = "(" + S + S + S + ")V";
    private static final Map<String, String> FIELDS = Map.of(
            "AGGRO_DEFAULT", "field_000042", "AI_CORES_GAMMA", "field_000060",
            "INTEGRATE_CORES_ID", "field_000078", "RANDOMIZE_VARIANTS_ID", "field_000079");

    private MethodNode start(String target, String field, String title) {
        var m = new MethodNode(ASM9, ACC_PUBLIC, "getSimOptions", "(Lcom/fs/starfarer/api/plugins/SimulatorPlugin$SimCategoryData;)Ljava/util/List;", null, null);
        // Local values are deliberately initialized outside the matched fragment.
        for (int slot : new int[]{16, 17, 21, 22, 27, 31, 32}) {
            m.visitInsn(ACONST_NULL);
            m.visitVarInsn(ASTORE, slot);
        }
        m.visitInsn(ICONST_0);
        m.visitVarInsn(ISTORE, 25);
        m.visitTypeInsn(NEW, target);
        m.visitInsn(DUP);
        m.visitFieldInsn(GETSTATIC, OWNER, field, S);
        m.visitLdcInsn(title);
        return m;
    }

    private void call(MethodNode m, int opcode, String owner, String name, String desc, boolean itf) {
        m.visitMethodInsn(opcode, owner, name, desc, itf);
    }

    private void builderStart(MethodNode m) {
        m.visitTypeInsn(NEW, B);
        m.visitInsn(DUP);
    }

    private void builderInit(MethodNode m) { call(m, INVOKESPECIAL, B, "<init>", "(" + S + ")V", false); }
    private void append(MethodNode m) { call(m, INVOKEVIRTUAL, B, "append", "(" + S + ")L" + B + ";", false); }
    private void finishBuilder(MethodNode m) { call(m, INVOKEVIRTUAL, B, "toString", "()" + S, false); }
    private void finish(MethodNode m, String target, String descriptor) {
        call(m, INVOKESPECIAL, target, "<init>", descriptor, false);
        m.visitInsn(POP);
        m.visitInsn(ACONST_NULL);
        m.visitInsn(ARETURN);
        m.visitMaxs(12, 33);
    }

    private MethodNode personality(String id, String icon, String replace) {
        var m = start(SIM, "AGGRO_DEFAULT", "Default (steady)");
        builderStart(m);
        call(m, INVOKESTATIC, "com/fs/starfarer/api/Global", "getSettings", "()Lcom/fs/starfarer/api/SettingsAPI;", false);
        m.visitLdcInsn(id);
        call(m, INVOKEINTERFACE, "com/fs/starfarer/api/SettingsAPI", "getPersonaltySpec", "(" + S + ")Lcom/fs/starfarer/api/characters/PersonalityAPI;", true);
        call(m, INVOKEINTERFACE, "com/fs/starfarer/api/characters/PersonalityAPI", "getDescription", "()" + S, true);
        m.visitLdcInsn("officer");
        m.visitLdcInsn("aggression level");
        call(m, INVOKEVIRTUAL, "java/lang/String", replace, "(" + S + S + ")" + S, false);
        call(m, INVOKESTATIC, "java/lang/String", "valueOf", "(Ljava/lang/Object;)" + S, false);
        builderInit(m);
        m.visitVarInsn(ALOAD, 16);
        append(m);
        finishBuilder(m);
        m.visitLdcInsn(icon);
        finish(m, SIM, FOUR);
        return m;
    }

    private MethodNode faction() {
        var m = start(SIM, "AGGRO_DEFAULT", "Faction default");
        builderStart(m);
        m.visitLdcInsn("Default aggression level for the selected faction.");
        builderInit(m);
        m.visitVarInsn(ALOAD, 16);
        append(m);
        finishBuilder(m);
        m.visitLdcInsn("behavior_default");
        finish(m, SIM, FOUR);
        return m;
    }

    private MethodNode cores() {
        var m = start(SIM, "AI_CORES_GAMMA", "Gamma cores on all ships");
        builderStart(m);
        m.visitLdcInsn("A gamma core on every opposing ship");
        builderInit(m);
        m.visitVarInsn(ALOAD, 32);
        append(m);
        m.visitLdcInsn(".");
        append(m);
        m.visitVarInsn(ALOAD, 31);
        append(m);
        m.visitVarInsn(ALOAD, 17);
        append(m);
        finishBuilder(m);
        m.visitVarInsn(ILOAD, 25);
        m.visitVarInsn(ALOAD, 27);
        m.visitLdcInsn("cores_gamma");
        finish(m, SIM, SIX);
        return m;
    }

    private MethodNode checkbox(String field, String title, String description, int local) {
        var m = start(CHECK, field, title);
        builderStart(m);
        m.visitLdcInsn(description);
        builderInit(m);
        m.visitVarInsn(ALOAD, local);
        append(m);
        finishBuilder(m);
        finish(m, CHECK, THREE);
        return m;
    }

    private List<AbstractInsnNode> real(MethodNode m) {
        return Arrays.stream(m.instructions.toArray()).filter(i -> i.getOpcode() >= 0).toList();
    }

    private Map<Integer, List<LiteralUseEvidence.Edge>> evidence(MethodNode m) throws Exception {
        var insns = real(m);
        var sites = new LinkedHashSet<Integer>();
        for (int i = 0; i < insns.size(); i++) if (insns.get(i) instanceof LdcInsnNode) sites.add(i);
        return new LinkedHashMap<>(LiteralUseEvidence.analyze(OWNER, m, sites));
    }

    private Map<Integer, String> collect(MethodNode m, Map<String, String> fields) throws Exception {
        return SimulatorTextWitness.collect(OWNER, m, real(m), evidence(m), fields);
    }

    private int site(MethodNode m, String text) {
        var insns = real(m);
        for (int i = 0; i < insns.size(); i++) {
            if (insns.get(i) instanceof LdcInsnNode ldc && text.equals(ldc.cst)) return i;
        }
        throw new AssertionError(text);
    }

    @Test void recognizesActualConstructionFragments() throws Exception {
        var p = personality("steady", "behavior_default", "replaceAll");
        assertEquals(Map.of(site(p, "officer"), "field_000042:pattern",
                site(p, "aggression level"), "field_000042:replacement"), collect(p, FIELDS));
        var f = faction();
        assertEquals(Map.of(site(f, "Default aggression level for the selected faction."), "field_000042:description"), collect(f, FIELDS));
        var c = cores();
        assertEquals(Map.of(site(c, "A gamma core on every opposing ship"), "field_000060:description",
                site(c, "."), "field_000060:punctuation"), collect(c, FIELDS));
        var check = checkbox("INTEGRATE_CORES_ID", "Integrate AI cores", "AI cores will be integrated into opposing ships, increasing each core's level by 1.", 21);
        assertEquals(Map.of(site(check, "Integrate AI cores"), "field_000078:title",
                site(check, "AI cores will be integrated into opposing ships, increasing each core's level by 1."), "field_000078:description"), collect(check, FIELDS));
        var random = checkbox("RANDOMIZE_VARIANTS_ID", "Randomized loadouts", "Opposing ships have randomized loadouts when this setting is enabled.", 22);
        assertEquals(Map.of(site(random, "Randomized loadouts"), "field_000079:title",
                site(random, "Opposing ships have randomized loadouts when this setting is enabled."), "field_000079:description"), collect(random, FIELDS));
    }

    @Test void rejectsDriftAndMissingMapping() throws Exception {
        assertEquals(Map.of(), collect(personality("cautious", "behavior_default", "replaceAll"), FIELDS));
        assertEquals(Map.of(), collect(personality("steady", "behavior_cautious", "replaceAll"), FIELDS));
        assertEquals(Map.of(), collect(personality("steady", "behavior_default", "replace"), FIELDS));
        assertEquals(Map.of(), collect(faction(), Map.of()));
        var shifted = cores();
        ((VarInsnNode) real(shifted).stream().filter(i -> i instanceof VarInsnNode v && v.getOpcode() == ALOAD && v.var == 32).findFirst().orElseThrow()).var = 31;
        assertEquals(Map.of(), collect(shifted, FIELDS));
        var signature = faction();
        var signatureEdges = evidence(signature);
        ((MethodInsnNode) real(signature).stream().filter(i -> i instanceof MethodInsnNode n && n.owner.equals(SIM)).findFirst().orElseThrow()).desc = THREE;
        assertEquals(Map.of(), SimulatorTextWitness.collect(OWNER, signature, real(signature), signatureEdges, FIELDS));
    }

    @Test void rejectsPartialEvidenceForPairedResults() throws Exception {
        var personality = personality("steady", "behavior_default", "replaceAll");
        var personalityEdges = evidence(personality);
        personalityEdges.remove(site(personality, "aggression level"));
        assertEquals(Map.of(), SimulatorTextWitness.collect(OWNER, personality, real(personality), personalityEdges, FIELDS));

        var checkbox = checkbox("INTEGRATE_CORES_ID", "Integrate AI cores",
                "AI cores will be integrated into opposing ships, increasing each core's level by 1.", 21);
        var checkboxEdges = evidence(checkbox);
        checkboxEdges.remove(site(checkbox, "AI cores will be integrated into opposing ships, increasing each core's level by 1."));
        assertEquals(Map.of(), SimulatorTextWitness.collect(OWNER, checkbox, real(checkbox), checkboxEdges, FIELDS));

        var core = cores();
        var coreEdges = evidence(core);
        coreEdges.remove(site(core, "."));
        assertEquals(Map.of(), SimulatorTextWitness.collect(OWNER, core, real(core), coreEdges, FIELDS));
    }
    @Test void rejectsMissingEdgesAndEntryIntoFragment() throws Exception {
        var f = faction();
        var edges = evidence(f);
        edges.remove(site(f, "Default aggression level for the selected faction."));
        assertEquals(Map.of(), SimulatorTextWitness.collect(OWNER, f, real(f), edges, FIELDS));
        var jump = faction();
        var validEdges = evidence(jump);
        var label = new LabelNode();
        var target = real(jump).stream().filter(i -> i instanceof LdcInsnNode l && "Faction default".equals(l.cst)).findFirst().orElseThrow();
        jump.instructions.insertBefore(target, label);
        jump.instructions.add(new JumpInsnNode(GOTO, label));
        assertEquals(Map.of(), SimulatorTextWitness.collect(OWNER, jump, real(jump), validEdges, FIELDS));
    }
}
