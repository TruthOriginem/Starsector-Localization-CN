package org.fossic.starsector.preprocessing;

import static org.objectweb.asm.Opcodes.*;

import java.util.HashSet;
import java.util.IdentityHashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LabelNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TypeInsnNode;
import org.objectweb.asm.tree.VarInsnNode;

/** Recognize the two patrol decision trees as a unit. Control strings are never results. */
final class PatrolActionWitness {
    private static final String API = "com/fs/starfarer/api/";
    private static final String CAMPAIGN = API + "campaign/";
    private static final String FLEET = CAMPAIGN + "CampaignFleetAPI";
    private static final String ASSIGNMENT = CAMPAIGN + "ai/FleetAssignmentDataAPI";
    private static final String TARGET = CAMPAIGN + "SectorEntityToken";
    private static final String CUSTOM = CAMPAIGN + "CustomCampaignEntityAPI";
    private static final String SPEC = CAMPAIGN + "CustomEntitySpecAPI";
    private static final String MEMORY = CAMPAIGN + "rules/MemoryAPI";
    private static final String STRING = "Ljava/lang/String;";
    private static final String BUILDER = "java/lang/StringBuilder";

    private final List<AbstractInsnNode> code;
    private final Map<Integer, List<LiteralUseEvidence.Edge>> evidence;
    private final Map<LabelNode, Integer> labels = new IdentityHashMap<>();
    private final Map<Integer, String> result = new LinkedHashMap<>();
    private int pos, action, target, name;

    static Map<Integer, String> collect(String owner, MethodNode method, List<AbstractInsnNode> real,
            Map<Integer, List<LiteralUseEvidence.Edge>> evidence) {
        if (!owner.equals(API + "impl/campaign/fleets/PatrolAssignmentAIV4")
                || !method.name.equals("getActionText") || !method.desc.equals("(L" + FLEET + ";)" + STRING)
                || (method.access & ACC_STATIC) != 0 || !method.tryCatchBlocks.isEmpty()) return Map.of();
        var parser = new PatrolActionWitness(method, real, evidence);
        try {
            parser.parse();
            return parser.result;
        } catch (Mismatch ex) {
            return Map.of();
        }
    }

    private PatrolActionWitness(MethodNode method, List<AbstractInsnNode> real,
            Map<Integer, List<LiteralUseEvidence.Edge>> evidence) {
        code = real;
        this.evidence = evidence;
        int rank = 0;
        for (var insn : method.instructions) {
            if (insn instanceof LabelNode label) labels.put(label, rank);
            if (insn.getOpcode() >= 0) rank++;
        }
    }

    private void parse() {
        load(1);
        api(FLEET, "getCurrentAssignment", "()L" + ASSIGNMENT + ";");
        int assignment = slot(ASTORE);
        load(assignment);
        int present = jump(IFNONNULL);
        take(ACONST_NULL);
        take(ARETURN);
        require(pos == present);
        load(assignment);
        api(ASSIGNMENT, "getActionText", "()" + STRING);
        action = slot(ASTORE);
        load(assignment);
        api(ASSIGNMENT, "getTarget", "()L" + TARGET + ";");
        target = slot(ASTORE);
        literal("");
        name = slot(ASTORE);
        Set<Integer> locals = new HashSet<>(List.of(0, 1, assignment, action, target, name));
        require(locals.size() == 6);
        load(target);
        int ready = jump(IFNULL);
        load(target);
        api(TARGET, "getName", "()" + STRING);
        require(slot(ASTORE) == name);
        load(target);
        type(INSTANCEOF, CUSTOM);
        require(jump(IFEQ) == ready);
        load(target);
        type(CHECKCAST, CUSTOM);
        int custom = slot(ASTORE);
        require(!locals.contains(custom));
        load(name);
        specName(custom, "getDefaultName");
        equalsCall();
        require(jump(IFEQ) == ready);
        specName(custom, "getNameInText");
        require(slot(ASTORE) == name && pos == ready);
        load(1);
        api(FLEET, "getMemoryWithoutUpdate", "()L" + MEMORY + ";");
        literal("$isPirate");
        api(MEMORY, "getBoolean", "(" + STRING + ")Z");
        int flag = slot(ISTORE);
        require(!locals.contains(flag) && slot(ILOAD) == flag);
        int regular = jump(IFEQ);
        int fallback = arm("pirate:");
        require(pos == regular);
        require(arm("regular:") == fallback && pos == fallback);
        take(ACONST_NULL);
        take(ARETURN);
        require(pos == code.size());
    }

    private int arm(String side) {
        int travel = state("a");
        text(side + "prepare", false);
        require(pos == travel);
        int generic = state("b");
        namedTarget(generic);
        load(target);
        api(TARGET, "isInHyperspace", "()Z");
        require(jump(IFNE) == generic);
        text(side + "travelTo", true);
        require(pos == generic);
        int patrol = state("b");
        text(side + "travel", false);
        require(pos == patrol);
        int home = state("c");
        load(target);
        require(jump(IFNULL) == home);
        tagged("objective", side + "objective");
        tagged("jump_point", side + "jumpPoint");
        load(target);
        api(TARGET, "getMarket", "()L" + CAMPAIGN + "econ/MarketAPI;");
        int noMarket = jump(IFNULL);
        text(side + "market", true);
        require(pos == noMarket);
        text(side + "patrol", false);
        require(pos == home);
        int standDown = state("d");
        namedTarget(standDown);
        text(side + "returnTo", true);
        require(pos == standDown);
        int fallback = state("e");
        text(side + "standDown", false);
        return fallback;
    }

    private void specName(int custom, String getter) {
        load(custom);
        api(CUSTOM, "getCustomEntitySpec", "()L" + SPEC + ";");
        api(SPEC, getter, "()" + STRING);
    }

    private void namedTarget(int skip) {
        load(target);
        require(jump(IFNULL) == skip);
        load(target);
        api(TARGET, "isSystemCenter", "()Z");
        require(jump(IFNE) == skip);
    }

    private void tagged(String tag, String role) {
        load(target);
        literal(tag);
        api(TARGET, "hasTag", "(" + STRING + ")Z");
        int skip = jump(IFEQ);
        text(role, true);
        require(pos == skip);
    }

    private int state(String key) {
        literal(key);
        load(action);
        equalsCall();
        return jump(IFEQ);
    }

    private void equalsCall() {
        call(INVOKEVIRTUAL, "java/lang/String", "equals", "(Ljava/lang/Object;)Z");
    }

    private void text(String role, boolean withTarget) {
        int builder = pos;
        if (withTarget) {
            type(NEW, BUILDER);
            take(DUP);
        }
        int site = pos;
        require(take(LDC) instanceof LdcInsnNode literal && literal.cst instanceof String);
        var edges = evidence.get(site);
        require(edges != null && edges.size() == (withTarget ? 3 : 1));
        int source = site;
        if (withTarget) {
            edge(edges, site, 1, builder);
            call(INVOKESPECIAL, BUILDER, "<init>", "(" + STRING + ")V");
            load(name);
            call(INVOKEVIRTUAL, BUILDER, "append", "(" + STRING + ")L" + BUILDER + ";");
            source = pos;
            edge(edges, builder, 0, source);
            call(INVOKEVIRTUAL, BUILDER, "toString", "()" + STRING);
        }
        edge(edges, source, 0, null);
        take(ARETURN);
        result.put(site, role);
    }

    private void edge(List<LiteralUseEvidence.Edge> edges, int from, int operand, Integer forward) {
        require(edges.stream().anyMatch(e -> !e.merged() && e.from() == from && e.instruction() == pos
                && e.operand() == operand && Objects.equals(e.forwardTo(), forward)));
    }

    private void api(String owner, String method, String desc) {
        call(INVOKEINTERFACE, owner, method, desc);
    }

    private void call(int opcode, String owner, String method, String desc) {
        require(take(opcode) instanceof MethodInsnNode m && m.itf == (opcode == INVOKEINTERFACE)
                && owner.equals(m.owner) && method.equals(m.name) && desc.equals(m.desc));
    }

    private void literal(String value) {
        require(take(LDC) instanceof LdcInsnNode l && value.equals(l.cst));
    }

    private void type(int opcode, String type) {
        require(take(opcode) instanceof TypeInsnNode t && type.equals(t.desc));
    }

    private int jump(int opcode) {
        if (take(opcode) instanceof JumpInsnNode j && labels.containsKey(j.label)) return labels.get(j.label);
        throw new Mismatch();
    }

    private void load(int local) { require(slot(ALOAD) == local); }

    private int slot(int opcode) {
        if (take(opcode) instanceof VarInsnNode v) return v.var;
        throw new Mismatch();
    }

    private AbstractInsnNode take(int opcode) {
        require(pos < code.size() && code.get(pos).getOpcode() == opcode);
        return code.get(pos++);
    }

    private static void require(boolean condition) {
        if (!condition) throw new Mismatch();
    }

    private static final class Mismatch extends RuntimeException {}
}
