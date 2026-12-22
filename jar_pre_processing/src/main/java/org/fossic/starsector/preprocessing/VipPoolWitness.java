package org.fossic.starsector.preprocessing;

import static org.objectweb.asm.Opcodes.*;

import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.IntInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TypeInsnNode;
import org.objectweb.asm.tree.VarInsnNode;

/** RC8 storage addresses only. An array slot is not an identity across releases. */
final class VipPoolWitness {
    private static final String OWNER = "com/fs/starfarer/api/impl/campaign/missions/academy/GADeliverVIP";
    private static final String DATA = OWNER + "$FactionData";
    private static final String MAP = "Ljava/util/Map;";
    private static final String LIST = "Ljava/util/List;";
    private record Sizes(int subjects, int events) {}
    private static final Map<String, Sizes> FACTIONS = Map.of(
            "luddic_church", new Sizes(4, 12), "hegemony", new Sizes(1, 7),
            "tritachyon", new Sizes(1, 5), "persean", new Sizes(1, 7), "pirates", new Sizes(2, 6));

    private final List<AbstractInsnNode> code;
    private final Map<Integer, List<LiteralUseEvidence.Edge>> evidence;
    private final Map<Integer, String> result = new LinkedHashMap<>();
    private int pos;

    private VipPoolWitness(List<AbstractInsnNode> real, Map<Integer, List<LiteralUseEvidence.Edge>> evidence) {
        code = real;
        this.evidence = evidence;
    }

    static boolean supports(String owner, MethodNode method) {
        return OWNER.equals(owner) && method.name.equals("<clinit>") && method.desc.equals("()V");
    }

    static Map<Integer, String> collect(String owner, MethodNode method, List<AbstractInsnNode> real,
            Map<Integer, List<LiteralUseEvidence.Edge>> evidence) {
        if (!supports(owner, method) || (method.access & ACC_STATIC) == 0 || !method.tryCatchBlocks.isEmpty()) {
            return Map.of();
        }
        var parser = new VipPoolWitness(real, evidence);
        try {
            parser.parse();
            return parser.result;
        } catch (Mismatch ex) {
            return Map.of();
        }
    }

    // Parse the whole straight-line initializer so no other write, alias or jump goes unnoticed.
    private void parse() {
        constant("MISSION_DAYS", 60f);
        constant("PROB_KANTA", 0.1f);
        constant("PROB_MERC_KIDNAPPER", 0.5f);
        constant("PROB_PIRATE_KIDNAPPER", 0.5f);
        take(FCONST_2);
        field(PUTSTATIC, OWNER, "SPECIFIC_FACTION_SUBJECT_EVENT_LIKELIHOOD", "F");
        construct("java/util/HashMap");
        field(PUTSTATIC, OWNER, "FACTION_DATA", MAP);
        for (String list : List.of("ALLOWED_FACTIONS", "MERC_FACTIONS")) {
            construct("java/util/ArrayList");
            field(PUTSTATIC, OWNER, list, LIST);
        }
        list("ALLOWED_FACTIONS", "independent", "persean", "tritachyon", "hegemony", "luddic_church");
        list("MERC_FACTIONS", "tritachyon", "hegemony", "sindrian_diktat", "luddic_church");
        construct(DATA);
        field(PUTSTATIC, OWNER, "ALL_FACTIONS", "L" + DATA + ";");
        pools("all", new Sizes(6, 7), -1);
        Set<String> remaining = new HashSet<>(FACTIONS.keySet());
        while (!remaining.isEmpty()) {
            construct(DATA);
            int local = variable(ASTORE);
            require(local >= 0);
            field(GETSTATIC, OWNER, "FACTION_DATA", MAP);
            String faction = literal();
            require(remaining.remove(faction) && variable(ALOAD) == local);
            call(INVOKEINTERFACE, "java/util/Map", "put", "(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;");
            take(POP);
            pools(faction, FACTIONS.get(faction), local);
        }
        take(RETURN);
        require(pos == code.size());
    }

    private void pools(String faction, Sizes sizes, int local) {
        pool(faction, local, "subjects", sizes.subjects());
        pool(faction, local, "events", sizes.events());
    }

    private void pool(String faction, int local, String field, int size) {
        if (local < 0) field(GETSTATIC, OWNER, "ALL_FACTIONS", "L" + DATA + ";");
        else require(variable(ALOAD) == local);
        require(integer() == size);
        type(ANEWARRAY, "java/lang/String");
        Set<Integer> written = new HashSet<>();
        for (int i = 0; i < size; i++) {
            take(DUP);
            int slot = integer();
            require(slot >= 0 && slot < size && written.add(slot));
            int site = pos;
            literal();
            take(AASTORE);
            var edges = evidence.get(site);
            require(edges != null && edges.size() == 1);
            var edge = edges.get(0);
            require(edge.from() == site && edge.instruction() == site + 1 && edge.operand() == 2
                    && !edge.merged() && edge.forwardTo() == null);
            result.put(site, faction + ":" + field + ":" + size + ":" + slot);
        }
        field(PUTFIELD, DATA, field, "[Ljava/lang/String;");
    }

    private void list(String name, String... keys) {
        for (String key : keys) {
            field(GETSTATIC, OWNER, name, LIST);
            require(key.equals(literal()));
            call(INVOKEINTERFACE, "java/util/List", "add", "(Ljava/lang/Object;)Z");
            take(POP);
        }
    }

    private void constant(String name, float value) {
        require(take(LDC) instanceof LdcInsnNode ldc && Float.valueOf(value).equals(ldc.cst));
        field(PUTSTATIC, OWNER, name, "F");
    }

    private String literal() {
        if (take(LDC) instanceof LdcInsnNode ldc && ldc.cst instanceof String s) return s;
        throw new Mismatch();
    }

    private int integer() {
        require(pos < code.size());
        var insn = code.get(pos++);
        int op = insn.getOpcode();
        if (op >= ICONST_0 && op <= ICONST_5) return op - ICONST_0;
        if ((op == BIPUSH || op == SIPUSH) && insn instanceof IntInsnNode push) return push.operand;
        throw new Mismatch();
    }

    private int variable(int op) {
        if (take(op) instanceof VarInsnNode v) return v.var;
        throw new Mismatch();
    }

    private void construct(String name) {
        type(NEW, name);
        take(DUP);
        call(INVOKESPECIAL, name, "<init>", "()V");
    }

    private void type(int op, String name) {
        require(take(op) instanceof TypeInsnNode t && t.desc.equals(name));
    }

    private void field(int op, String owner, String name, String desc) {
        require(take(op) instanceof FieldInsnNode f && f.owner.equals(owner) && f.name.equals(name) && f.desc.equals(desc));
    }

    private void call(int op, String owner, String name, String desc) {
        require(take(op) instanceof MethodInsnNode m && m.itf == (op == INVOKEINTERFACE)
                && m.owner.equals(owner) && m.name.equals(name) && m.desc.equals(desc));
    }

    private AbstractInsnNode take(int op) {
        require(pos < code.size() && code.get(pos).getOpcode() == op);
        return code.get(pos++);
    }

    private static void require(boolean ok) {
        if (!ok) throw new Mismatch();
    }

    private static final class Mismatch extends RuntimeException {}
}
