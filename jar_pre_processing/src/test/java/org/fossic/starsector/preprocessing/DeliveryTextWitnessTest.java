package org.fossic.starsector.preprocessing;

import static org.junit.jupiter.api.Assertions.*;
import static org.junit.jupiter.api.Assumptions.assumeTrue;
import static org.objectweb.asm.Opcodes.*;

import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.zip.ZipFile;
import org.junit.jupiter.api.Test;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.tree.*;

final class DeliveryTextWitnessTest {
    private static final String OWNER = "com/fs/starfarer/api/impl/campaign/intel/bar/events/DeliveryBarEvent";
    private static final String DESC = "()Ljava/lang/String;";
    // Oracle only: effective instruction indices in the Windows RC8 API jar.
    private static final int[] LOADS = {25, 30, 47, 49, 51, 59, 76, 94, 126, 128, 130, 138, 155, 173,
            246, 273, 302, 328, 357};
    private static final String[] ROLES = {"owned.exclaims", "owned.composure", "owned.urgent",
            "owned.destination", "owned.location", "owned.period", "owned.pirates", "owned.cells",
            "other.urgent", "other.destination", "other.location", "other.period", "other.pirates", "other.cells",
            "capacity.fuel.spaceAvailable", "capacity.cargo.spaceAvailable", "offer.playerOwned.checksPad",
            "offer.escrow.checksPad", "offer.noEscrow.checksPad"};

    private static List<AbstractInsnNode> real(MethodNode m) {
        return Arrays.stream(m.instructions.toArray()).filter(n -> n.getOpcode() >= 0).toList();
    }
    private static MethodNode read(String path) throws Exception {
        var c = new ClassNode();
        try (var jar = new ZipFile(path); var in = jar.getInputStream(jar.getEntry(OWNER + ".class"))) {
            new ClassReader(in).accept(c, ClassReader.SKIP_DEBUG | ClassReader.SKIP_FRAMES);
        }
        return c.methods.stream().filter(m -> m.name.equals("getMainText") && m.desc.equals(DESC)).findFirst().orElseThrow();
    }
    private static Map<Integer, String> expected() {
        var result = new LinkedHashMap<Integer, String>();
        for (int i = 0; i < LOADS.length; i++) result.put(LOADS[i], "delivery:" + ROLES[i]);
        return result;
    }
    private static Map<Integer, List<LiteralUseEvidence.Edge>> evidence(MethodNode m) throws Exception {
        return LiteralUseEvidence.analyze(OWNER, m, expected().keySet());
    }
    private static void reject(MethodNode m, Map<Integer, List<LiteralUseEvidence.Edge>> edges, String why) {
        assertEquals(Map.of(), DeliveryTextWitness.collect(OWNER, m, real(m), edges), why);
    }
    private static void changeJump(MethodNode m, int site, int opcode) {
        var old = (JumpInsnNode) real(m).get(site);
        m.instructions.set(old, new JumpInsnNode(opcode, old.label));
    }
    private static void redirect(MethodNode m, int site, int destination) {
        var code = real(m);
        var target = new LabelNode();
        m.instructions.insertBefore(code.get(destination), target);
        ((JumpInsnNode) code.get(site)).label = target;
    }

    @Test void rejectsUnsupportedAndTruncated() {
        var m = new MethodNode(ASM9, ACC_PROTECTED, "getMainText", DESC, null, null);
        m.visitInsn(ARETURN);
        assertTrue(DeliveryTextWitness.supports(OWNER, m));
        assertFalse(DeliveryTextWitness.supports(OWNER + "X", m));
        assertEquals(Map.of(), DeliveryTextWitness.collect(OWNER, m, real(m), Map.of()));
        m.name = "other";
        assertFalse(DeliveryTextWitness.supports(OWNER, m));
        m.name = "getMainText";
        m.desc = "()V";
        assertFalse(DeliveryTextWitness.supports(OWNER, m));
    }

    @Test void actualJarRecognizesAllRolesIndependentlyOfDisplayText() throws Exception {
        String path = System.getProperty("rc8.delivery.jar");
        assumeTrue(path != null && !path.isBlank(), "RC8 English API jar not supplied");
        var original = read(path);
        var expected = expected();
        assertEquals(expected, DeliveryTextWitness.collect(OWNER, original, real(original), evidence(original)));
        for (int site : LOADS) {
            var m = read(path);
            ((LdcInsnNode) real(m).get(site)).cst = "changed display " + site;
            assertEquals(expected, DeliveryTextWitness.collect(OWNER, m, real(m), evidence(m)), "text " + site);
        }
        var same = read(path);
        for (int site : LOADS) ((LdcInsnNode) real(same).get(site)).cst = "same";
        assertEquals(expected, DeliveryTextWitness.collect(OWNER, same, real(same), evidence(same)));
    }

    @Test void missingOrAlteredEvidenceRejectsEntireGroup() throws Exception {
        String path = System.getProperty("rc8.delivery.jar");
        assumeTrue(path != null && !path.isBlank(), "RC8 English API jar not supplied");
        var m = read(path);
        var valid = evidence(m);
        for (int site : LOADS) {
            var missing = new LinkedHashMap<>(valid);
            missing.remove(site);
            reject(m, missing, "missing evidence " + site);
            var empty = new LinkedHashMap<>(valid);
            empty.put(site, List.of());
            reject(m, empty, "empty evidence " + site);
            var direct = valid.get(site).stream().filter(e -> e.from() == site && e.operand() == 1
                    && e.consumer().contains("java/lang/StringBuilder#append#")).findFirst().orElseThrow();
            var altered = new LiteralUseEvidence.Edge(direct.from(), direct.instruction(), 0, direct.consumer(),
                    direct.forwardTo(), direct.merged());
            var bad = new LinkedHashMap<>(valid);
            bad.put(site, valid.get(site).stream().map(e -> e.equals(direct) ? altered : e).toList());
            reject(m, bad, "changed direct consumer " + site);
            var withoutReturn = new LinkedHashMap<>(valid);
            withoutReturn.put(site, valid.get(site).stream().filter(e -> !e.consumer().equals("opcode#" + ARETURN)).toList());
            reject(m, withoutReturn, "missing return chain " + site);
        }
    }

    @Test void changedControlFlowOrConsumersRejectEntireGroup() throws Exception {
        String path = System.getProperty("rc8.delivery.jar");
        assumeTrue(path != null && !path.isBlank(), "RC8 English API jar not supplied");
        var valid = evidence(read(path));
        // Both ownership branches; the four source/destination risk flags in each arm;
        // fuel selection, the two capacity thresholds and escrow selection.
        for (int site : new int[] {5, 66, 70, 84, 88, 145, 149, 163, 167, 234, 240, 267, 290, 316}) {
            var m = read(path);
            var j = (JumpInsnNode) real(m).get(site);
            int inverted = switch (j.getOpcode()) {
                case IFEQ -> IFNE;
                case IFNE -> IFEQ;
                case IF_ICMPLE -> IF_ICMPGT;
                case IFLE -> IFGT;
                default -> throw new AssertionError("unexpected branch " + site);
            };
            changeJump(m, site, inverted);
            reject(m, valid, "inverted branch " + site);
        }
        for (int site : new int[] {65, 69, 83, 87, 144, 148, 162, 166, 315}) {
            var m = read(path);
            ((FieldInsnNode) real(m).get(site)).name = "unexpectedField";
            reject(m, valid, "field " + site);
        }
        for (int site : new int[] {4, 23, 28, 44, 45, 56, 57, 123, 124, 135, 136, 233, 236, 262, 289}) {
            var m = read(path);
            ((MethodInsnNode) real(m).get(site)).name = "unexpectedCall";
            reject(m, valid, "call " + site);
        }
        for (int site : LOADS) {
            var m = read(path);
            ((MethodInsnNode) real(m).get(site + 1)).name = "unexpectedAppend";
            reject(m, valid, "consumer " + site);
        }
        for (int[] pair : new int[][] {{5, 47}, {66, 94}, {70, 76}, {84, 76}, {145, 173},
                {149, 155}, {163, 155}, {234, 246}, {240, 273}, {267, 246}, {290, 302}, {316, 302}}) {
            var m = read(path);
            redirect(m, pair[0], pair[1]);
            reject(m, valid, "redirect " + pair[0] + " to " + pair[1]);
        }
        var truncated = read(path);
        truncated.instructions.remove(real(truncated).get(real(truncated).size() - 1));
        reject(truncated, valid, "missing return");
        var wrongAccess = read(path);
        wrongAccess.access = ACC_PUBLIC;
        reject(wrongAccess, valid, "access");
    }
}
