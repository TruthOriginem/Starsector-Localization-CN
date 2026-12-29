package org.fossic.starsector.preprocessing;

import static org.junit.jupiter.api.Assertions.*;
import static org.junit.jupiter.api.Assumptions.assumeTrue;
import static org.objectweb.asm.Opcodes.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.zip.ZipFile;
import org.junit.jupiter.api.Test;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.tree.*;

final class SlipsurgeTableWitnessTest {
    private static final String OWNER = "com/fs/starfarer/api/impl/campaign/abilities/GenerateSlipsurgeAbility";
    private static final String DESC = "(Lcom/fs/starfarer/api/ui/TooltipMakerAPI;Z)V";
    private static final String NAME = "addInitialDescription";

    private static List<AbstractInsnNode> real(MethodNode m) {
        return Arrays.stream(m.instructions.toArray()).filter(n -> n.getOpcode() >= 0).toList();
    }

    private static MethodNode read(String path) throws Exception {
        var c = new ClassNode();
        try (var jar = new ZipFile(path); var in = jar.getInputStream(jar.getEntry(OWNER + ".class"))) {
            new ClassReader(in).accept(c, ClassReader.SKIP_DEBUG | ClassReader.SKIP_FRAMES);
        }
        return c.methods.stream().filter(m -> m.name.equals(NAME) && m.desc.equals(DESC)).findFirst().orElseThrow();
    }

    // Locate the literals by the table calls and array stores, independently of their text.
    private static Map<Integer, String> addresses(MethodNode m) {
        var insns = real(m);
        var result = new LinkedHashMap<Integer, String>();
        int start = 0, row = 0;
        for (int i = 0; i < insns.size(); i++) {
            if (!(insns.get(i) instanceof MethodInsnNode call)
                    || !(call.name.equals("beginTable") || call.name.equals("addRow"))) continue;
            var strings = new ArrayList<Integer>();
            for (int j = start; j < i; j++) {
                if (insns.get(j) instanceof LdcInsnNode ldc && ldc.cst instanceof String
                        && j + 1 < i && insns.get(j + 1).getOpcode() == AASTORE) strings.add(j);
            }
            assertEquals(2, strings.size(), call.name + " " + row);
            String prefix = call.name.equals("beginTable") ? "slipsurge:header"
                    : row < 4 ? "slipsurge:giant." + row : "slipsurge:all." + (row - 4);
            result.put(strings.get(0), prefix + ".type");
            result.put(strings.get(1), prefix + ".strength");
            if (call.name.equals("addRow")) row++;
            start = i + 1;
            if (row == 10) break;
        }
        assertEquals(22, result.size());
        return result;
    }

    private static Map<Integer, List<LiteralUseEvidence.Edge>> evidence(MethodNode m, Map<Integer, String> expected)
            throws Exception {
        return LiteralUseEvidence.analyze(OWNER, m, expected.keySet());
    }

    private static void reject(MethodNode m, Map<Integer, List<LiteralUseEvidence.Edge>> edges, String reason) {
        assertEquals(Map.of(), SlipsurgeTableWitness.collect(OWNER, m, real(m), edges), reason);
    }

    @Test void rejectsUnsupportedAndTruncatedMethodsWithoutJar() {
        var m = new MethodNode(ASM9, ACC_PUBLIC, NAME, DESC, null, null);
        m.visitInsn(RETURN);
        assertFalse(SlipsurgeTableWitness.supports(OWNER + "Other", m));
        assertEquals(Map.of(), SlipsurgeTableWitness.collect(OWNER + "Other", m, real(m), Map.of()));
        assertEquals(Map.of(), SlipsurgeTableWitness.collect(OWNER, m, real(m), Map.of()));
        m.name = "other";
        assertFalse(SlipsurgeTableWitness.supports(OWNER, m));
        m.name = NAME;
        m.desc = "()V";
        assertFalse(SlipsurgeTableWitness.supports(OWNER, m));
        assertEquals(Map.of(), SlipsurgeTableWitness.collect(OWNER, m, real(m), Map.of()));
    }

    @Test void actualJarRecognizesAndRejectsMutations() throws Exception {
        String path = System.getProperty("rc8.slipsurge.jar");
        assumeTrue(path != null && !path.isBlank(), "RC8 English API jar not supplied");
        var original = read(path);
        var expected = addresses(original);
        assertTrue(SlipsurgeTableWitness.supports(OWNER, original));
        assertEquals("---", ((LdcInsnNode) real(original).get(expected.entrySet().stream()
                .filter(e -> e.getValue().equals("slipsurge:giant.3.strength"))
                .findFirst().orElseThrow().getKey())).cst);
        assertEquals(expected, SlipsurgeTableWitness.collect(OWNER, original, real(original), evidence(original, expected)));

        // Each literal is independently changeable, including duplicated strings and the placeholder.
        for (int index : expected.keySet()) {
            var m = read(path);
            ((LdcInsnNode) real(m).get(index)).cst = "changed " + index;
            assertEquals(expected, SlipsurgeTableWitness.collect(OWNER, m, real(m), evidence(m, expected)), "text " + index);
        }

        // Alter actual edges individually, without changing the bytecode.
        for (int index : expected.keySet()) {
            var edges = new LinkedHashMap<>(evidence(original, expected));
            assertFalse(edges.get(index).isEmpty());
            edges.remove(index);
            reject(original, edges, "missing evidence " + index);
        }
        int site = expected.keySet().iterator().next();
        var valid = evidence(original, expected);
        var edge = valid.get(site).get(0);
        for (int fault = 0; fault < 7; fault++) {
            var edges = new LinkedHashMap<>(valid);
            var altered = new LiteralUseEvidence.Edge(fault == 0 ? edge.from() + 1 : edge.from(),
                    fault == 1 ? edge.instruction() + 1 : edge.instruction(),
                    fault == 2 ? edge.operand() + 1 : edge.operand(),
                    fault == 3 ? "other" : edge.consumer(),
                    fault == 4 ? Integer.valueOf(site + 1) : edge.forwardTo(),
                    fault == 5 || edge.merged());
            edges.put(site, fault == 6 ? List.of(edge, altered) : List.of(altered));
            reject(original, edges, "evidence mutation " + fault);
        }

        // Keep all table positions unchanged so the original use evidence still matches.
        for (int fault = 0; fault < 13; fault++) {
            var m = read(path);
            var insns = real(m);
            int first = expected.keySet().iterator().next();
            int firstRow = expected.entrySet().stream().filter(e -> e.getValue().equals("slipsurge:giant.0.type"))
                    .findFirst().orElseThrow().getKey();
            JumpInsnNode branch = null;
            for (int i = first + 1; i < firstRow; i++) {
                if (insns.get(i) instanceof JumpInsnNode j && j.getOpcode() == IFEQ) branch = j;
            }
            assertNotNull(branch);
            switch (fault) {
                case 0 -> m.instructions.set(branch, new JumpInsnNode(IFNE, branch.label));
                case 1 -> {
                    var target = new LabelNode();
                    m.instructions.insertBefore(insns.get(firstRow), target);
                    branch.label = target;
                }
                case 2 -> {
                    var target = new LabelNode();
                    m.instructions.insertBefore(insns.get(firstRow), target);
                    m.instructions.insertBefore(insns.get(insns.size() - 1), new JumpInsnNode(GOTO, target));
                }
                case 3 -> ((TypeInsnNode) insns.get(firstRow - 11)).desc = "java/lang/String";
                case 4 -> m.instructions.set(insns.get(firstRow - 1), new InsnNode(ICONST_1));
                case 5 -> ((VarInsnNode) insns.get(firstRow - 4)).var++;
                case 6 -> ((VarInsnNode) insns.get(firstRow + 8)).var++;
                case 7 -> {
                    var call = insns.subList(firstRow, insns.size()).stream().filter(n -> n instanceof MethodInsnNode x
                            && x.name.equals("addRow")).map(n -> (MethodInsnNode) n).findFirst().orElseThrow();
                    call.name = "other";
                }
                case 8 -> {
                    var field = (FieldInsnNode) insns.get(firstRow - 8);
                    field.name = "OTHER";
                }
                case 9 -> {
                    var call = insns.stream().filter(n -> n instanceof MethodInsnNode x && x.name.equals("beginTable"))
                            .map(n -> (MethodInsnNode) n).findFirst().orElseThrow();
                    call.desc = "()V";
                }
                case 10 -> ((FieldInsnNode) insns.get(insns.indexOf(branch) - 1)).name = "OTHER_FLAG";
                case 11 -> ((VarInsnNode) insns.get(first + 4)).var++;
                case 12 -> m.instructions.remove(insns.get(insns.size() - 1));
                default -> throw new AssertionError();
            }
            reject(m, valid, "bytecode mutation " + fault);
        }
    }
}
