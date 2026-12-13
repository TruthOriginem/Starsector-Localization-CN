package org.fossic.starsector.preprocessing;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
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
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.InsnNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LabelNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TryCatchBlockNode;

final class BasePostfixWitnessTest {
    private static final String BASE = "com/fs/starfarer/api/impl/campaign/intel/bases/";
    private static final String PICKER = "com/fs/starfarer/api/util/WeightedRandomPicker";
    private static final String ADD_DESC = "(Ljava/lang/Object;)V";
    private record Pool(String owner, int access, int count, String prefix) {}
    private static final List<Pool> POOLS = List.of(
        new Pool(BASE + "PirateBaseIntel", ACC_PROTECTED, 52, "pirates"),
        new Pool(BASE + "LuddicPathBaseIntel", ACC_PRIVATE, 22, "luddic_path"),
        new Pool("com/fs/starfarer/campaign/ui/marketinfo/o0Oo", ACC_PRIVATE, 78, "faction"));
    private enum Fault {
        NONE, WRONG_OWNER, WRONG_NAME, WRONG_DESC, WRONG_ACCESS, STATIC,
        TOO_FEW, TOO_MANY, WRONG_NEW, WRONG_CONSTRUCTOR, ZERO_LOCAL,
        WRONG_RECEIVER, WRONG_ADD_OWNER, WRONG_ADD_NAME, WRONG_ADD_DESC,
        WRONG_PICK_RECEIVER, WRONG_PICK, WRONG_CAST, WRONG_RETURN,
        EXTRA_INSTRUCTION, JUMP, HANDLER, MISSING_EDGE, EXTRA_EDGE,
        WRONG_EDGE_SOURCE, WRONG_EDGE_TARGET, WRONG_EDGE_OPERAND,
        WRONG_EDGE_CONSUMER, FORWARDED_EDGE, MERGED_EDGE
    }
    private record Fixture(MethodNode method, List<LdcInsnNode> sites) {}

    private static Fixture fixture(Pool pool, int local, Fault fault, boolean duplicate) {
        int access = fault == Fault.WRONG_ACCESS ? ACC_PUBLIC : pool.access();
        if (fault == Fault.STATIC) access |= ACC_STATIC;
        String method = pool.prefix().equals("faction") ? "OÖ0000" : "pickPostfix";
        var m = new MethodNode(ASM9, access, fault == Fault.WRONG_NAME ? "other" : method,
            fault == Fault.WRONG_DESC ? "(I)Ljava/lang/String;" : "()Ljava/lang/String;", null, null);
        var sites = new ArrayList<LdcInsnNode>();
        String type = fault == Fault.WRONG_NEW ? "other/Picker" : PICKER;
        m.visitTypeInsn(NEW, type);
        m.visitInsn(DUP);
        m.visitMethodInsn(INVOKESPECIAL, fault == Fault.WRONG_CONSTRUCTOR ? "other/Picker" : type,
            "<init>", "()V", false);
        int slot = fault == Fault.ZERO_LOCAL ? 0 : local;
        m.visitVarInsn(ASTORE, slot);
        int count = pool.count() + (fault == Fault.TOO_FEW ? -1 : fault == Fault.TOO_MANY ? 1 : 0);
        for (int i = 0; i < count; i++) {
            m.visitVarInsn(ALOAD, fault == Fault.WRONG_RECEIVER && i == 2 ? slot + 1 : slot);
            m.visitLdcInsn(duplicate ? "same postfix" : "postfix " + i);
            sites.add((LdcInsnNode) m.instructions.getLast());
            m.visitMethodInsn(INVOKEVIRTUAL, fault == Fault.WRONG_ADD_OWNER && i == 2 ? "other/Picker" : PICKER,
                fault == Fault.WRONG_ADD_NAME && i == 2 ? "other" : "add",
                fault == Fault.WRONG_ADD_DESC && i == 2 ? "(Ljava/lang/String;)V" : ADD_DESC, false);
        }
        m.visitVarInsn(ALOAD, fault == Fault.WRONG_PICK_RECEIVER ? slot + 1 : slot);
        m.visitMethodInsn(INVOKEVIRTUAL, PICKER, fault == Fault.WRONG_PICK ? "other" : "pick",
            "()Ljava/lang/Object;", false);
        m.visitTypeInsn(CHECKCAST, fault == Fault.WRONG_CAST ? "java/lang/Object" : "java/lang/String");
        if (fault == Fault.EXTRA_INSTRUCTION) m.visitInsn(NOP);
        m.visitInsn(fault == Fault.WRONG_RETURN ? POP : ARETURN);
        if (fault == Fault.WRONG_RETURN) m.visitInsn(RETURN);
        m.visitMaxs(4, Math.max(slot + 2, 3));
        return new Fixture(m, sites);
    }

    private static List<AbstractInsnNode> real(MethodNode method) {
        return Arrays.stream(method.instructions.toArray()).filter(n -> n.getOpcode() >= 0).toList();
    }

    private static Map<Integer, String> collect(Pool pool, Fixture f, Fault fault) throws Exception {
        var instructions = real(f.method());
        var evidence = new LinkedHashMap<Integer, List<LiteralUseEvidence.Edge>>();
        for (var literal : f.sites()) {
            int index = instructions.indexOf(literal);
            evidence.put(index, List.of(new LiteralUseEvidence.Edge(index, index + 1, 1,
                PICKER + "#add#" + ADD_DESC, null, false)));
        }
        int site = instructions.indexOf(f.sites().get(2));
        if (fault == Fault.MISSING_EDGE) evidence.remove(site);
        if (fault == Fault.EXTRA_EDGE) {
            var edges = new ArrayList<>(evidence.get(site));
            edges.add(new LiteralUseEvidence.Edge(site, site + 1, 0, "opcode#87", null, false));
            evidence.put(site, edges);
        }
        if (List.of(Fault.WRONG_EDGE_SOURCE, Fault.WRONG_EDGE_TARGET, Fault.WRONG_EDGE_OPERAND,
                Fault.WRONG_EDGE_CONSUMER, Fault.FORWARDED_EDGE, Fault.MERGED_EDGE).contains(fault)) {
            var edge = evidence.get(site).get(0);
            evidence.put(site, List.of(new LiteralUseEvidence.Edge(
                fault == Fault.WRONG_EDGE_SOURCE ? site + 1 : edge.from(),
                fault == Fault.WRONG_EDGE_TARGET ? edge.instruction() + 1 : edge.instruction(),
                fault == Fault.WRONG_EDGE_OPERAND ? 0 : edge.operand(),
                fault == Fault.WRONG_EDGE_CONSUMER ? "other" : edge.consumer(),
                fault == Fault.FORWARDED_EDGE ? Integer.valueOf(site + 1) : edge.forwardTo(),
                fault == Fault.MERGED_EDGE || edge.merged())));
        }
        if (fault == Fault.JUMP) {
            var target = new LabelNode();
            f.method().instructions.insertBefore(f.sites().get(0), target);
            f.method().instructions.insert(new JumpInsnNode(GOTO, target));
            instructions = real(f.method());
        }
        if (fault == Fault.HANDLER) {
            var start = new LabelNode();
            var end = new LabelNode();
            var handler = new LabelNode();
            f.method().instructions.insert(start);
            f.method().instructions.insertBefore(f.sites().get(0), handler);
            f.method().instructions.add(end);
            f.method().tryCatchBlocks.add(new TryCatchBlockNode(start, end, handler, null));
        }
        return BasePostfixWitness.collect(fault == Fault.WRONG_OWNER ? BASE + "Other" : pool.owner(),
            f.method(), instructions, evidence);
    }

    @Test void recognizesEveryAddressRegardlessOfLocalOrRepeatedText() throws Exception {
        for (var pool : POOLS) for (int local : List.of(1, 3)) for (boolean duplicate : List.of(false, true)) {
            var f = fixture(pool, local, Fault.NONE, duplicate);
            var instructions = real(f.method());
            var expected = new LinkedHashMap<Integer, String>();
            for (int i = 0; i < pool.count(); i++)
                expected.put(instructions.indexOf(f.sites().get(i)), pool.prefix() + ":" + pool.count() + ":" + i);
            assertEquals(expected, collect(pool, f, Fault.NONE), pool.owner() + " local=" + local + " duplicate=" + duplicate);
            var edges = LiteralUseEvidence.analyze(pool.owner(), f.method(), expected.keySet());
            assertEquals(expected, BasePostfixWitness.collect(pool.owner(), f.method(), instructions, edges));
        }
    }

    @Test void rejectsTheEntirePoolOnStructuralOrEvidenceDrift() throws Exception {
        for (var pool : POOLS) for (var fault : Fault.values()) {
            if (fault == Fault.NONE) continue;
            assertEquals(Map.of(), collect(pool, fixture(pool, 1, fault, true), fault), pool.owner() + " " + fault);
        }
    }

    @Test void verifiesTheActualPickerBeforeTrustingStorageAddresses() throws Exception {
        String path = System.getProperty("rc8.postfix.jar");
        assumeTrue(path != null && !path.isBlank(), "RC8 API jar not supplied");
        var picker = new ClassNode();
        try (var jar = new ZipFile(path); var in = jar.getInputStream(jar.getEntry(PICKER + ".class"))) {
            new ClassReader(in).accept(picker, ClassReader.SKIP_DEBUG | ClassReader.SKIP_FRAMES);
        }
        assertTrue(BasePostfixWitness.appendsInOrder(picker));
        for (var method : picker.methods) {
            if (method.name.equals("add") && method.desc.equals(ADD_DESC)) {
                var weight = real(method).get(2);
                var zero = new InsnNode(FCONST_0);
                method.instructions.set(weight, zero);
                assertFalse(BasePostfixWitness.appendsInOrder(picker));
                method.instructions.set(zero, weight);
            }
            if (method.name.equals("add") && method.desc.equals("(Ljava/lang/Object;F)V")) {
                var branch = (JumpInsnNode) real(method).get(3);
                var original = branch.label;
                branch.label = new LabelNode();
                method.instructions.insertBefore(real(method).get(10), branch.label);
                assertFalse(BasePostfixWitness.appendsInOrder(picker));
                branch.label = original;
            }
        }
        assertTrue(BasePostfixWitness.appendsInOrder(picker));
    }
}
