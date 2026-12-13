package org.fossic.starsector.preprocessing;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.objectweb.asm.Opcodes.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodNode;

final class VipPoolWitnessTest {
    private static final String OWNER = "com/fs/starfarer/api/impl/campaign/missions/academy/GADeliverVIP";
    private static final String DATA = OWNER + "$FactionData";
    private static final String DATA_DESC = "L" + DATA + ";";
    private static final String ARRAY = "[Ljava/lang/String;";
    private static final String[] FACTIONS = {"luddic_church", "hegemony", "tritachyon", "persean", "pirates"};
    private static final int[][] SIZES = {{4, 12}, {1, 7}, {1, 5}, {1, 7}, {2, 6}};

    private enum Fault { NONE, DUPLICATE, OUT_OF_RANGE, MISSING, ALIAS, FIELD, UNKNOWN, REPEATED,
        EXTRA_USE, BAD_MAP, BAD_LOCAL, BAD_ARRAY_TYPE, BAD_LENGTH, JUMP, HANDLER, NO_EDGE, EXTRA_EDGE }

    private record Site(LdcInsnNode literal, String role) {}
    private record Fixture(MethodNode method, List<Site> sites) {}

    private static void integer(MethodNode m, int n) {
        if (n >= 0 && n <= 5) m.visitInsn(ICONST_0 + n);
        else m.visitIntInsn(BIPUSH, n);
    }

    private static void construct(MethodNode m, String type) {
        m.visitTypeInsn(NEW, type);
        m.visitInsn(DUP);
        m.visitMethodInsn(INVOKESPECIAL, type, "<init>", "()V", false);
    }

    private static void listAdd(MethodNode m, String field, String value) {
        m.visitFieldInsn(GETSTATIC, OWNER, field, "Ljava/util/List;");
        m.visitLdcInsn(value);
        m.visitMethodInsn(INVOKEINTERFACE, "java/util/List", "add", "(Ljava/lang/Object;)Z", true);
        m.visitInsn(POP);
    }

    private static void pool(MethodNode m, List<Site> sites, String faction, String field, int size,
            int local, boolean reverse, Fault fault, boolean target) {
        if (local < 0) m.visitFieldInsn(GETSTATIC, OWNER, "ALL_FACTIONS", DATA_DESC);
        else m.visitVarInsn(ALOAD, target && fault == Fault.BAD_LOCAL ? 0 : local);
        integer(m, target && fault == Fault.BAD_LENGTH ? size + 1 : size);
        m.visitTypeInsn(ANEWARRAY, target && fault == Fault.BAD_ARRAY_TYPE ? "java/lang/Object" : "java/lang/String");
        for (int i = 0; i < size; i++) {
            if (target && fault == Fault.MISSING && i == size - 1) continue;
            int slot = reverse ? size - 1 - i : i;
            if (target && fault == Fault.DUPLICATE && i == size - 1) slot = 0;
            if (target && fault == Fault.OUT_OF_RANGE && i == size - 1) slot = size;
            m.visitInsn(DUP);
            integer(m, slot);
            m.visitLdcInsn("same display");
            var literal = (LdcInsnNode) m.instructions.getLast();
            sites.add(new Site(literal, faction + ":" + field + ":" + size + ":" + slot));
            if (target && fault == Fault.EXTRA_USE && i == 0) {
                m.visitInsn(DUP);
                m.visitInsn(POP);
            }
            m.visitInsn(AASTORE);
        }
        m.visitFieldInsn(PUTFIELD, DATA, target && fault == Fault.FIELD ? "other" : field, ARRAY);
    }

    private static Fixture fixture(Fault fault, boolean reverse, boolean reverseFactions) {
        var m = new MethodNode(ASM9, ACC_STATIC, "<clinit>", "()V", null, null);
        var sites = new ArrayList<Site>();
        m.visitLdcInsn(60f);
        m.visitFieldInsn(PUTSTATIC, OWNER, "MISSION_DAYS", "F");
        m.visitLdcInsn(0.1f);
        m.visitFieldInsn(PUTSTATIC, OWNER, "PROB_KANTA", "F");
        m.visitLdcInsn(0.5f);
        m.visitFieldInsn(PUTSTATIC, OWNER, "PROB_MERC_KIDNAPPER", "F");
        m.visitLdcInsn(0.5f);
        m.visitFieldInsn(PUTSTATIC, OWNER, "PROB_PIRATE_KIDNAPPER", "F");
        m.visitInsn(FCONST_2);
        m.visitFieldInsn(PUTSTATIC, OWNER, "SPECIFIC_FACTION_SUBJECT_EVENT_LIKELIHOOD", "F");
        construct(m, "java/util/HashMap");
        m.visitFieldInsn(PUTSTATIC, OWNER, "FACTION_DATA", "Ljava/util/Map;");
        for (String field : List.of("ALLOWED_FACTIONS", "MERC_FACTIONS")) {
            construct(m, "java/util/ArrayList");
            m.visitFieldInsn(PUTSTATIC, OWNER, field, "Ljava/util/List;");
        }
        for (String value : List.of("independent", "persean", "tritachyon", "hegemony", "luddic_church"))
            listAdd(m, "ALLOWED_FACTIONS", value);
        for (String value : List.of("tritachyon", "hegemony", "sindrian_diktat", "luddic_church"))
            listAdd(m, "MERC_FACTIONS", value);
        construct(m, DATA);
        m.visitFieldInsn(PUTSTATIC, OWNER, "ALL_FACTIONS", DATA_DESC);
        pool(m, sites, "all", "subjects", 6, -1, reverse, fault, true);
        pool(m, sites, "all", "events", 7, -1, reverse, fault, false);
        for (int block = 0; block < FACTIONS.length; block++) {
            int i = reverseFactions ? FACTIONS.length - 1 - block : block;
            construct(m, DATA);
            m.visitVarInsn(ASTORE, i);
            m.visitFieldInsn(GETSTATIC, OWNER, fault == Fault.BAD_MAP && i == 0 ? "OTHER_MAP" : "FACTION_DATA", "Ljava/util/Map;");
            m.visitLdcInsn(i == 0 && fault == Fault.UNKNOWN ? "unknown" : i == 0 && fault == Fault.REPEATED ? FACTIONS[1] : FACTIONS[i]);
            m.visitVarInsn(ALOAD, i);
            m.visitMethodInsn(INVOKEINTERFACE, "java/util/Map", "put", "(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;", true);
            m.visitInsn(POP);
            if (i == 0 && fault == Fault.ALIAS) {
                m.visitVarInsn(ALOAD, i);
                m.visitVarInsn(ASTORE, 5);
            }
            pool(m, sites, FACTIONS[i], "subjects", SIZES[i][0], i == 0 && fault == Fault.ALIAS ? 5 : i, reverse, fault, fault == Fault.BAD_LOCAL && i == 1);
            pool(m, sites, FACTIONS[i], "events", SIZES[i][1], i, reverse, fault, false);
        }
        m.visitInsn(RETURN);
        m.visitMaxs(8, 6);
        return new Fixture(m, sites);
    }

    private static List<AbstractInsnNode> real(MethodNode m) {
        return Arrays.stream(m.instructions.toArray()).filter(n -> n.getOpcode() >= 0).toList();
    }

    private static Map<Integer, String> collect(Fixture f, Fault fault) throws Exception {
        var instructions = real(f.method());
        var literals = new LinkedHashSet<Integer>();
        for (int i = 0; i < instructions.size(); i++)
            if (instructions.get(i) instanceof LdcInsnNode ldc && ldc.cst instanceof String) literals.add(i);
        var evidence = new LinkedHashMap<>(LiteralUseEvidence.analyze(OWNER, f.method(), literals));
        int site = instructions.indexOf(f.sites().get(0).literal());
        if (fault == Fault.NO_EDGE) evidence.remove(site);
        if (fault == Fault.EXTRA_EDGE) {
            var edges = new ArrayList<>(evidence.get(site));
            edges.add(new LiteralUseEvidence.Edge(site, site + 1, 0, "opcode#87", null, false));
            evidence.put(site, edges);
        }
        if (fault == Fault.JUMP) {
            var target = new org.objectweb.asm.tree.LabelNode();
            f.method().instructions.insertBefore(f.sites().get(0).literal(), target);
            f.method().instructions.insert(new org.objectweb.asm.tree.JumpInsnNode(GOTO, target));
            instructions = real(f.method());
        }
        if (fault == Fault.HANDLER) {
            var start = new org.objectweb.asm.tree.LabelNode();
            var end = new org.objectweb.asm.tree.LabelNode();
            var handler = new org.objectweb.asm.tree.LabelNode();
            f.method().instructions.insert(start);
            f.method().instructions.insertBefore(f.sites().get(0).literal(), handler);
            f.method().instructions.add(end);
            f.method().tryCatchBlocks.add(new org.objectweb.asm.tree.TryCatchBlockNode(start, end, handler, null));
        }
        return VipPoolWitness.collect(OWNER, f.method(), instructions, evidence);
    }

    @Test void recognizesEverySlotRegardlessOfWriteAndFactionOrder() throws Exception {
        for (boolean reverse : List.of(false, true)) for (boolean blocks : List.of(false, true)) {
            var f = fixture(Fault.NONE, reverse, blocks);
            var instructions = real(f.method());
            var expected = new LinkedHashMap<Integer, String>();
            for (var site : f.sites()) expected.put(instructions.indexOf(site.literal()), site.role());
            assertEquals(59, expected.size());
            assertEquals(expected, collect(f, Fault.NONE), "reverse=" + reverse + ", blocks=" + blocks);
        }
    }

    @Test void rejectsDamagedWitnesses() throws Exception {
        for (var fault : Fault.values()) {
            if (fault == Fault.NONE) continue;
            assertEquals(Map.of(), collect(fixture(fault, false, false), fault), fault.toString());
        }
    }
}
