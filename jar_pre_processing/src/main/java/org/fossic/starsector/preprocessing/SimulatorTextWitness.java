package org.fossic.starsector.preprocessing;

import static org.objectweb.asm.Opcodes.*;

import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.LabelNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TypeInsnNode;
import org.objectweb.asm.tree.VarInsnNode;

/** Proves a single constructor expression; regex operands are not standalone display strings. */
final class SimulatorTextWitness {
    private static final String API = "com/fs/starfarer/api/";
    private static final String OWNER = API + "impl/SimulatorPluginImpl";
    private static final String SIM = API + "plugins/SimulatorPlugin$";
    private static final String OPTION = SIM + "SimOptionData";
    private static final String CHECK = SIM + "SimOptionCheckboxData";
    private static final String BUILDER = "java/lang/StringBuilder";
    private static final String S = "Ljava/lang/String;";
    private static final String THREE = "(" + S + S + S;
    private static final Map<String, String> PERSONALITIES = Map.of(
            "AGGRO_DEFAULT", "steady", "AGGRO_CAUTIOUS", "cautious", "AGGRO_STEADY", "steady",
            "AGGRO_AGGRESSIVE", "aggressive", "AGGRO_RECKLESS", "reckless");
    private static final Map<String, String> CORES = Map.of(
            "AI_CORES_GAMMA", "cores_gamma", "AI_CORES_BETA", "cores_beta",
            "AI_CORES_ALPHA", "cores_alpha", "AI_CORES_OMEGA", "cores_omega");

    private final List<AbstractInsnNode> code;
    private final Map<Integer, List<LiteralUseEvidence.Edge>> evidence;
    private final Map<Integer, String> found = new LinkedHashMap<>();
    private final Set<Integer> locals = new HashSet<>();
    private final int start;
    private int pos;

    static boolean supports(String owner, MethodNode method) {
        return OWNER.equals(owner) && method.name.equals("getSimOptions") && (method.access & ACC_STATIC) == 0
                && method.desc.equals("(L" + SIM + "SimCategoryData;)Ljava/util/List;");
    }

    static Map<Integer, String> collect(String owner, MethodNode method, List<AbstractInsnNode> real,
            Map<Integer, List<LiteralUseEvidence.Edge>> evidence, Map<String, String> fields) {
        if (!supports(owner, method) || fields.isEmpty() || !method.tryCatchBlocks.isEmpty()) return Map.of();
        Map<Integer, String> result = new LinkedHashMap<>();
        for (int i = 0; i < real.size(); i++) {
            if (!(real.get(i) instanceof TypeInsnNode type) || type.getOpcode() != NEW
                    || !(type.desc.equals(OPTION) || type.desc.equals(CHECK))) continue;
            var fragment = new SimulatorTextWitness(real, evidence, i);
            try {
                fragment.parse(type.desc, fields);
                result.putAll(fragment.found);
            } catch (Mismatch ex) {
                // Unknown expressions remain competitors. Never publish a partial pair.
            }
        }
        return result;
    }

    private SimulatorTextWitness(List<AbstractInsnNode> code,
            Map<Integer, List<LiteralUseEvidence.Edge>> evidence, int start) {
        this.code = code;
        this.evidence = evidence;
        this.start = pos = start;
    }

    private void parse(String type, Map<String, String> fields) {
        take(NEW);
        take(DUP);
        if (!(take(GETSTATIC) instanceof FieldInsnNode id)) throw new Mismatch();
        String field = fields.get(id.name);
        require(id.owner.equals(OWNER) && id.desc.equals(S) && field != null && field.matches("field_[0-9]{6}"));
        boolean checkbox = type.equals(CHECK);
        boolean core = CORES.containsKey(id.name);
        boolean extended = core && !id.name.equals("AI_CORES_OMEGA");
        require(checkbox ? id.name.equals("INTEGRATE_CORES_ID") || id.name.equals("RANDOMIZE_VARIANTS_ID")
                : core || PERSONALITIES.containsKey(id.name));
        int title = pos;
        literal();
        int builder = pos;
        require(take(NEW) instanceof TypeInsnNode b && b.desc.equals(BUILDER));
        take(DUP);
        int description = -1;
        if (PERSONALITIES.containsKey(id.name) && (!id.name.equals("AGGRO_DEFAULT") || peek() == INVOKESTATIC)) {
            substitution(field, PERSONALITIES.get(id.name));
        } else {
            description = pos;
            literal();
        }
        call(INVOKESPECIAL, BUILDER, "<init>", "(" + S + ")V");
        appendLocal();
        int punctuation = -1;
        if (extended) {
            punctuation = pos;
            literal();
            append();
            appendLocal();
            appendLocal();
        }
        int text = pos;
        call(INVOKEVIRTUAL, BUILDER, "toString", "()" + S);
        if (extended) {
            local(ILOAD);
            local(ALOAD);
        }
        if (!checkbox) {
            String icon = core ? CORES.get(id.name) : switch (id.name) {
                case "AGGRO_DEFAULT" -> "behavior_default";
                case "AGGRO_RECKLESS" -> "behavior_reckelss"; // Packaged icon key.
                default -> "behavior_" + PERSONALITIES.get(id.name);
            };
            require(icon.equals(literal()));
        }
        int ctor = pos;
        call(INVOKESPECIAL, type, "<init>", THREE + (checkbox ? "" : extended ? "Z" + S + S : S) + ")V");
        direct(title, ctor, 2);
        if (checkbox) found.put(title, field + ":title");
        if (description >= 0) part(description, builder, text, ctor, field + ":description");
        if (punctuation >= 0) part(punctuation, builder, text, ctor, field + ":punctuation");
    }

    private void substitution(String field, String personality) {
        call(INVOKESTATIC, API + "Global", "getSettings", "()L" + API + "SettingsAPI;");
        require(personality.equals(literal()));
        call(INVOKEINTERFACE, API + "SettingsAPI", "getPersonaltySpec", "(" + S + ")L" + API + "characters/PersonalityAPI;");
        call(INVOKEINTERFACE, API + "characters/PersonalityAPI", "getDescription", "()" + S);
        int pattern = pos;
        literal();
        literal();
        int replace = pos;
        call(INVOKEVIRTUAL, "java/lang/String", "replaceAll", "(" + S + S + ")" + S);
        direct(pattern, replace, 1);
        direct(pattern + 1, replace, 2);
        call(INVOKESTATIC, "java/lang/String", "valueOf", "(Ljava/lang/Object;)" + S);
        found.put(pattern, field + ":pattern");
        found.put(pattern + 1, field + ":replacement");
    }

    private void direct(int site, int call, int operand) {
        require(List.of(edge(site, call, operand, null)).equals(evidence.get(site)));
    }

    private void part(int site, int builder, int text, int ctor, String role) {
        var edges = evidence.get(site);
        require(edges != null && edges.size() == 3 && edges.contains(edge(site, site + 1, 1, builder))
                && edges.contains(edge(builder, text, 0, text)) && edges.contains(edge(text, ctor, 3, null)));
        found.put(site, role);
    }

    private LiteralUseEvidence.Edge edge(int from, int call, int operand, Integer forward) {
        var m = (MethodInsnNode) code.get(call);
        return new LiteralUseEvidence.Edge(from, call, operand, m.owner + "#" + m.name + "#" + m.desc, forward, false);
    }

    private void appendLocal() {
        local(ALOAD);
        append();
    }

    private void append() {
        call(INVOKEVIRTUAL, BUILDER, "append", "(" + S + ")L" + BUILDER + ";");
    }

    private void local(int opcode) {
        require(take(opcode) instanceof VarInsnNode v && locals.add(v.var));
    }

    private String literal() {
        if (take(LDC) instanceof LdcInsnNode ldc && ldc.cst instanceof String s) return s;
        throw new Mismatch();
    }

    private void call(int opcode, String owner, String name, String desc) {
        require(take(opcode) instanceof MethodInsnNode m && m.itf == (opcode == INVOKEINTERFACE)
                && m.owner.equals(owner) && m.name.equals(name) && m.desc.equals(desc));
    }

    private int peek() {
        require(pos < code.size());
        return code.get(pos).getOpcode();
    }

    private AbstractInsnNode take(int opcode) {
        require(peek() == opcode);
        var node = code.get(pos);
        // The production reader skips debug metadata and frames. Reject internal entry labels.
        if (pos != start) {
            for (var p = node.getPrevious(); p != null && p.getOpcode() < 0; p = p.getPrevious()) {
                require(!(p instanceof LabelNode));
            }
        }
        pos++;
        return node;
    }

    private static void require(boolean ok) {
        if (!ok) throw new Mismatch();
    }

    private static final class Mismatch extends RuntimeException {}
}
