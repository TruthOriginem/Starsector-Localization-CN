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

final class MonthlyReportWitnessTest {
    private static final String OWNER = "com/fs/starfarer/api/impl/campaign/MonthlyReportNodeTooltipCreator";
    private static final String REPORT = "com/fs/starfarer/api/campaign/econ/MonthlyReport";
    private static final String NAME = "createTooltip";
    private static final String DESC = "(Lcom/fs/starfarer/api/ui/TooltipMakerAPI;ZLjava/lang/Object;)V";
    private static final String[] ADDRESSES = {
        "FLEET", "OUTPOSTS", "PRODUCTION_WEAPONS", "PRODUCTION.cargo", "PRODUCTION.ships",
        "STOCKPILING", "STOCKPILING.cargo", "STOCKPILING.ships", "RESTOCKING", "RESTOCKING.cargo",
        "RESTOCKING.ships", "CREW", "MARINES", "LAST_MONTH_DEBT", "INDUSTRIES", "INCENTIVES", "EXPORTS"
    };
    // Oracle only: actual loads from the v2 report, excluding empty :0 slots.
    private static final int[] LOADS = {50, 61, 72, 96, 125, 179, 191, 218, 242, 254, 281, 359, 379, 399, 410, 421, 432};

    private static List<AbstractInsnNode> real(MethodNode m) {
        return Arrays.stream(m.instructions.toArray()).filter(n -> n.getOpcode() >= 0).toList();
    }

    private static ClassNode readClass(String path, String owner) throws Exception {
        var c = new ClassNode();
        try (var jar = new ZipFile(path); var in = jar.getInputStream(jar.getEntry(owner + ".class"))) {
            new ClassReader(in).accept(c, ClassReader.SKIP_DEBUG | ClassReader.SKIP_FRAMES);
        }
        return c;
    }

    private static MethodNode read(String path) throws Exception {
        return readClass(path, OWNER).methods.stream().filter(m -> m.name.equals(NAME) && m.desc.equals(DESC)).findFirst().orElseThrow();
    }

    private static Map<Integer, String> addresses() {
        var result = new LinkedHashMap<Integer, String>();
        for (int i = 0; i < LOADS.length; i++) result.put(LOADS[i], "monthly:" + ADDRESSES[i]);
        return result;
    }

    @Test void checksNodeKeysBeforeTrustingTheDispatchChain() throws Exception {
        String path = System.getProperty("rc8.monthly.jar");
        assumeTrue(path != null && !path.isBlank(), "RC8 English API jar not supplied");
        var report = readClass(path, REPORT);
        assertTrue(MonthlyReportWitness.hasNodeIds(report));
        var init = report.methods.stream().filter(m -> m.name.equals("<clinit>")).findFirst().orElseThrow();
        var code = real(init);
        var source = (LdcInsnNode) code.get(code.indexOf(field(code, "MARINES")) - 1);
        source.cst = "node_id_crew";
        assertFalse(MonthlyReportWitness.hasNodeIds(report));
        source.cst = "node_id_marines";
        init.instructions.insertBefore(init.instructions.getLast(), new InsnNode(NOP));
        assertFalse(MonthlyReportWitness.hasNodeIds(report));
    }

    private static Map<Integer, List<LiteralUseEvidence.Edge>> evidence(MethodNode m, Map<Integer, String> sites)
            throws Exception {
        return LiteralUseEvidence.analyze(OWNER, m, sites.keySet());
    }

    private static void reject(MethodNode m, Map<Integer, List<LiteralUseEvidence.Edge>> edges, String why) {
        assertEquals(Map.of(), MonthlyReportWitness.collect(OWNER, m, real(m), edges), why);
    }

    private static int site(Map<Integer, String> sites, String address) {
        return sites.entrySet().stream().filter(e -> e.getValue().equals("monthly:" + address))
                .findFirst().orElseThrow().getKey();
    }

    private static FieldInsnNode field(List<AbstractInsnNode> insns, String name) {
        return insns.stream().filter(n -> n instanceof FieldInsnNode f && f.owner.equals(REPORT) && f.name.equals(name))
                .map(n -> (FieldInsnNode) n).findFirst().orElseThrow();
    }

    private static MethodInsnNode callAfter(List<AbstractInsnNode> insns, int index, String name) {
        return insns.subList(index + 1, insns.size()).stream()
                .filter(n -> n instanceof MethodInsnNode c && c.name.equals(name))
                .map(n -> (MethodInsnNode) n).findFirst().orElseThrow();
    }

    @Test void rejectsUnsupportedAndTruncatedMethodsWithoutJar() {
        var m = new MethodNode(ASM9, ACC_PUBLIC, NAME, DESC, null, null);
        m.visitInsn(RETURN);
        assertFalse(MonthlyReportWitness.supports(OWNER + "Other", m));
        assertEquals(Map.of(), MonthlyReportWitness.collect(OWNER + "Other", m, real(m), Map.of()));
        assertEquals(Map.of(), MonthlyReportWitness.collect(OWNER, m, real(m), Map.of()));
        m.name = "other";
        assertFalse(MonthlyReportWitness.supports(OWNER, m));
        m.name = NAME;
        m.desc = "()V";
        assertFalse(MonthlyReportWitness.supports(OWNER, m));
        assertEquals(Map.of(), MonthlyReportWitness.collect(OWNER, m, real(m), Map.of()));
    }

    @Test void actualJarRecognizesAndRejectsMutations() throws Exception {
        String path = System.getProperty("rc8.monthly.jar");
        assumeTrue(path != null && !path.isBlank(), "RC8 English API jar not supplied");
        var original = read(path);
        var expected = addresses();
        var valid = evidence(original, expected);
        assertTrue(MonthlyReportWitness.supports(OWNER, original));
        assertEquals(expected, MonthlyReportWitness.collect(OWNER, original, real(original), valid));

        for (int index : expected.keySet()) {
            var m = read(path);
            ((LdcInsnNode) real(m).get(index)).cst = "changed display " + index;
            assertEquals(expected, MonthlyReportWitness.collect(OWNER, m, real(m), evidence(m, expected)), "text " + index);
        }
        // Even indistinguishable display contents must retain their separate structural addresses.
        var sameText = read(path);
        for (int index : expected.keySet()) ((LdcInsnNode) real(sameText).get(index)).cst = "same";
        assertEquals(expected, MonthlyReportWitness.collect(OWNER, sameText, real(sameText), evidence(sameText, expected)));

        for (int index : expected.keySet()) {
            var edges = new LinkedHashMap<>(valid);
            assertFalse(edges.get(index).isEmpty(), "evidence " + index);
            edges.remove(index);
            reject(original, edges, "missing evidence " + index);
        }
        int index = site(expected, "STOCKPILING.cargo");
        var edge = valid.get(index).get(0);
        for (int fault = 0; fault < 7; fault++) {
            var edges = new LinkedHashMap<>(valid);
            var altered = new LiteralUseEvidence.Edge(fault == 0 ? edge.from() + 1 : edge.from(),
                    fault == 1 ? edge.instruction() + 1 : edge.instruction(),
                    fault == 2 ? edge.operand() + 1 : edge.operand(),
                    fault == 3 ? "other" : edge.consumer(),
                    fault == 4 ? Integer.valueOf(index + 1) : edge.forwardTo(), fault == 5 || edge.merged());
            edges.put(index, fault == 6 ? List.of(edge, altered) : List.of(altered));
            reject(original, edges, "evidence mutation " + fault);
        }

        for (String classification : List.of("FLEET", "OUTPOSTS", "PRODUCTION_WEAPONS", "PRODUCTION",
                "STOCKPILING", "RESTOCKING", "CREW", "MARINES", "LAST_MONTH_DEBT", "INDUSTRIES", "INCENTIVES", "EXPORTS")) {
            var m = read(path);
            field(real(m), classification).name = "OTHER";
            reject(m, valid, "classification " + classification);
        }
        for (int fault = 0; fault < 10; fault++) {
            var m = read(path);
            var insns = real(m);
            int fleet = insns.indexOf(field(insns, "FLEET"));
            int crew = site(expected, "CREW");
            int cargo = site(expected, "STOCKPILING.cargo");
            int ships = site(expected, "STOCKPILING.ships");
            var branch = insns.subList(fleet, site(expected, "FLEET")).stream()
                    .filter(n -> n instanceof JumpInsnNode).map(n -> (JumpInsnNode) n).findFirst().orElseThrow();
            switch (fault) {
                case 0 -> m.instructions.set(branch, new JumpInsnNode(IFNE, branch.label));
                case 1 -> {
                    var target = new LabelNode();
                    m.instructions.insertBefore(insns.get(site(expected, "OUTPOSTS")), target);
                    branch.label = target;
                }
                case 2 -> ((FieldInsnNode) insns.get(fleet + 2)).name = "custom2";
                case 3 -> callAfter(insns, fleet, "equals").name = "contains";
                case 4 -> ((VarInsnNode) insns.subList(crew, site(expected, "MARINES")).stream()
                        .filter(n -> n instanceof VarInsnNode v && v.getOpcode() == ILOAD)
                        .findFirst().orElseThrow()).var = 8;
                case 5 -> callAfter(insns, cargo, "showCargo").name = "showShips";
                case 6 -> callAfter(insns, ships, "showShips").name = "showCargo";
                case 7 -> callAfter(insns, cargo, "addSectionHeading").name = "addPara";
                case 8 -> {
                    var cargoTest = insns.subList(insns.indexOf(field(insns, "STOCKPILING")), cargo).stream()
                            .filter(n -> n instanceof TypeInsnNode t && t.getOpcode() == INSTANCEOF)
                            .map(n -> (TypeInsnNode) n).findFirst().orElseThrow();
                    cargoTest.desc = "java/lang/String";
                }
                case 9 -> m.instructions.remove(insns.get(insns.size() - 1));
                default -> throw new AssertionError();
            }
            reject(m, valid, "bytecode mutation " + fault);
        }
    }
}
