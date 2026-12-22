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

final class AbilityCostWitnessTest {
    private static final String OWNER = "com/fs/starfarer/api/impl/campaign/abilities/ToggleAbilityWithCost";
    private static final String NAME = "addCostTooltipSection";
    private static final String DESC = "(Lcom/fs/starfarer/api/ui/TooltipMakerAPI;ZLjava/lang/String;)V";

    // Real instruction ordinals in the RC8 English API jar, independently recorded from its bytecode.
    private static final int[][] LOADS = {
        {63, 71, 81, 85, 87}, {135, 143, 153, 155}, {203, 211, 221, 225},
        {278, 286, 296, 298}, {326, 334, 344, 346}, {369, 377, 387}
    };
    private static final String[] GROUPS = {
        "codex.both", "codex.cr", "codex.fuel", "fleet.both", "fleet.cr", "fleet.fuel"
    };
    private static final String[] PARTS = {"initial", "joined", "body", "tail", "deployment"};

    private static List<AbstractInsnNode> real(MethodNode method) {
        return Arrays.stream(method.instructions.toArray()).filter(n -> n.getOpcode() >= 0).toList();
    }

    private static Map<Integer, String> expected() {
        var result = new LinkedHashMap<Integer, String>();
        for (int group = 0; group < LOADS.length; group++) {
            for (int part = 0; part < LOADS[group].length; part++) {
                result.put(LOADS[group][part], "cost:" + GROUPS[group] + "." + PARTS[part]);
            }
        }
        return result;
    }

    private static String jarPath() {
        String path = System.getProperty("rc8.cost.jar");
        assumeTrue(path != null && !path.isBlank(), "RC8 English API jar not supplied");
        return path;
    }

    private static MethodNode read(String path) throws Exception {
        var node = new ClassNode();
        try (var jar = new ZipFile(path)) {
            var entry = jar.getEntry(OWNER + ".class");
            assertNotNull(entry, "RC8 ability class missing");
            try (var in = jar.getInputStream(entry)) {
                new ClassReader(in).accept(node, ClassReader.SKIP_DEBUG | ClassReader.SKIP_FRAMES);
            }
        }
        return node.methods.stream().filter(m -> m.name.equals(NAME) && m.desc.equals(DESC))
                .findFirst().orElseThrow();
    }

    private static Map<Integer, List<LiteralUseEvidence.Edge>> evidence(MethodNode method) throws Exception {
        return LiteralUseEvidence.analyze(OWNER, method, expected().keySet());
    }

    private static void reject(MethodNode method, Map<Integer, List<LiteralUseEvidence.Edge>> evidence, String why) {
        assertEquals(Map.of(), AbilityCostWitness.collect(OWNER, method, real(method), evidence), why);
    }

    @Test void unsupportedAndTruncatedMethodsWithoutJar() {
        var method = new MethodNode(ASM9, ACC_PUBLIC, NAME, DESC, null, null);
        method.visitInsn(RETURN);
        assertTrue(AbilityCostWitness.supports(OWNER, method));
        assertFalse(AbilityCostWitness.supports(OWNER + "Other", method));
        assertEquals(Map.of(), AbilityCostWitness.collect(OWNER + "Other", method, real(method), Map.of()));
        assertEquals(Map.of(), AbilityCostWitness.collect(OWNER, method, real(method), Map.of()));
        method.name = "other";
        assertFalse(AbilityCostWitness.supports(OWNER, method));
        assertEquals(Map.of(), AbilityCostWitness.collect(OWNER, method, real(method), Map.of()));
        method.name = NAME;
        method.desc = "()V";
        assertFalse(AbilityCostWitness.supports(OWNER, method));
        assertEquals(Map.of(), AbilityCostWitness.collect(OWNER, method, real(method), Map.of()));
    }

    @Test void realJarRecognizesEveryRoleRegardlessOfDisplayText() throws Exception {
        String path = jarPath();
        var method = read(path);
        var sites = expected();
        assertEquals(24, sites.size());
        assertTrue(AbilityCostWitness.supports(OWNER, method));
        assertEquals(sites, AbilityCostWitness.collect(OWNER, method, real(method), evidence(method)));

        for (int index : sites.keySet()) {
            var changed = read(path);
            ((LdcInsnNode) real(changed).get(index)).cst = "替换显示文本 " + index;
            assertEquals(sites, AbilityCostWitness.collect(OWNER, changed, real(changed), evidence(changed)),
                    "changed " + sites.get(index));
        }
        var all = read(path);
        for (int index : sites.keySet()) ((LdcInsnNode) real(all).get(index)).cst = "相同译文";
        assertEquals(sites, AbilityCostWitness.collect(OWNER, all, real(all), evidence(all)));
    }

    @Test void rejectsMissingAlteredAndMergedEvidence() throws Exception {
        var method = read(jarPath());
        var valid = evidence(method);
        for (int index : expected().keySet()) {
            assertFalse(valid.get(index).isEmpty(), "evidence " + index);
            var missing = new LinkedHashMap<>(valid);
            missing.remove(index);
            reject(method, missing, "missing " + index);
            var empty = new LinkedHashMap<>(valid);
            empty.put(index, List.of());
            reject(method, empty, "empty " + index);
            var edges = valid.get(index);
            for (int position = 0; position < edges.size(); position++) {
                var edge = edges.get(position);
                for (int fault = 0; fault < 7; fault++) {
                    var changed = new ArrayList<>(edges);
                    var altered = new LiteralUseEvidence.Edge(fault == 0 ? edge.from() + 1 : edge.from(),
                            fault == 1 ? edge.instruction() + 1 : edge.instruction(),
                            fault == 2 ? edge.operand() + 1 : edge.operand(),
                            fault == 3 ? "other" : edge.consumer(),
                            fault == 4 ? Integer.valueOf(index + 1) : edge.forwardTo(),
                            fault == 5 ? !edge.merged() : edge.merged());
                    if (fault == 6) changed.remove(position);
                    else changed.set(position, altered);
                    var broken = new LinkedHashMap<>(valid);
                    broken.put(index, changed);
                    reject(method, broken, "edge " + index + "/" + position + "/" + fault);
                }
            }
        }
    }

    @Test void rejectsChangedControlFlowAndSources() throws Exception {
        String path = jarPath();
        var original = read(path);
        var valid = evidence(original);
        // Conditions include codex/fleet mode, cost tests and each null-prefix branch.
        for (int index : new int[] {38, 46, 54, 60, 62, 132, 134, 200, 202, 271, 275, 277, 323, 325, 366, 368}) {
            var method = read(path);
            var branch = (JumpInsnNode) real(method).get(index);
            int opposite = switch (branch.getOpcode()) {
                case IFEQ -> IFNE;
                case IFNE -> IFEQ;
                case IFLE -> IFGT;
                case IFNONNULL -> IFNULL;
                default -> throw new AssertionError("unexpected branch at " + index);
            };
            method.instructions.set(branch, new JumpInsnNode(opposite, branch.label));
            reject(method, valid, "branch opcode " + index);
            var redirected = read(path);
            var code = real(redirected);
            var jump = (JumpInsnNode) code.get(index);
            var target = new LabelNode();
            redirected.instructions.insertBefore(code.get(529), target);
            jump.label = target;
            reject(redirected, valid, "branch target " + index);
        }
        // Prefix, year, appended suffix and the fuel/supply argument sources.
        for (int index : new int[] {68, 78, 83, 89, 140, 150, 157, 208, 218, 223, 227,
                283, 293, 300, 309, 314, 331, 341, 348, 357, 374, 384, 389, 398}) {
            var method = read(path);
            var load = (VarInsnNode) real(method).get(index);
            load.var = load.var == 3 ? 8 : 3;
            reject(method, valid, "source local " + index);
        }
        // Preserve instruction count while changing argument order, values or percent construction.
        for (int index : new int[] {97, 109, 165, 177, 235, 308, 313, 356, 397}) {
            var method = read(path);
            var insn = real(method).get(index);
            method.instructions.set(insn, new InsnNode(insn.getOpcode() == ICONST_0 ? ICONST_1 : ICONST_0));
            reject(method, valid, "argument index " + index);
        }
        for (int index : new int[] {116, 184}) {
            var method = read(path);
            ((LdcInsnNode) real(method).get(index)).cst = 10.0f;
            reject(method, valid, "percentage scale " + index);
        }
        for (int index : new int[] {120, 188}) {
            var method = read(path);
            ((LdcInsnNode) real(method).get(index)).cst = "per cent";
            reject(method, valid, "percentage marker " + index);
        }
        for (int index : new int[] {103, 115, 171, 183, 241, 262, 266, 310, 315, 358, 399}) {
            var method = read(path);
            ((MethodInsnNode) real(method).get(index)).name = "other";
            reject(method, valid, "cost computation " + index);
        }
        for (int index : new int[] {124, 192, 246, 317, 360, 401}) {
            var method = read(path);
            ((MethodInsnNode) real(method).get(index)).name = "other";
            reject(method, valid, "tooltip sink " + index);
        }
        var truncated = read(path);
        truncated.instructions.remove(real(truncated).get(529));
        reject(truncated, valid, "truncated method");
    }
}
