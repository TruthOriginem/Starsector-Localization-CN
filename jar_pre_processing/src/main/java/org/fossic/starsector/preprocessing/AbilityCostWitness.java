package org.fossic.starsector.preprocessing;

import static org.objectweb.asm.Opcodes.*;

import java.util.*;
import org.objectweb.asm.tree.*;

/** Windows RC8: prove the six cost sentences, including the two sources of each prefix. */
final class AbilityCostWitness {
    private static final String API = "com/fs/starfarer/api/";
    private static final String OWNER = API + "impl/campaign/abilities/ToggleAbilityWithCost";
    private static final String TOOLTIP = API + "ui/TooltipMakerAPI";
    private static final String MISC = API + "util/Misc";
    private static final String STRING = "Ljava/lang/String;";
    private static final String BUILDER = "java/lang/StringBuilder";
    private static final String COLOR = "Ljava/awt/Color;";
    private static final String LABEL = "L" + API + "ui/LabelAPI;";
    private static final String FUEL = "getFuelCostMult";
    private static final String CR = "getCRCostMult";
    private final List<AbstractInsnNode> code;
    private final Map<Integer, List<LiteralUseEvidence.Edge>> evidence;
    private final Map<LabelNode, Integer> labels = new IdentityHashMap<>();
    private final Map<Integer, String> roles = new LinkedHashMap<>();
    private int pos;

    static boolean supports(String owner, MethodNode method) {
        return OWNER.equals(owner) && "addCostTooltipSection".equals(method.name)
                && ("(L" + TOOLTIP + ";Z" + STRING + ")V").equals(method.desc);
    }

    static Map<Integer, String> collect(String owner, MethodNode method, List<AbstractInsnNode> real,
            Map<Integer, List<LiteralUseEvidence.Edge>> evidence) {
        if (!supports(owner, method) || method.access != ACC_PUBLIC || !method.tryCatchBlocks.isEmpty()) return Map.of();
        var parser = new AbilityCostWitness(method, real, evidence);
        try {
            parser.parse();
            return parser.roles;
        } catch (Mismatch ex) {
            return Map.of();
        }
    }

    private AbilityCostWitness(MethodNode method, List<AbstractInsnNode> real,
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
        var(ALOAD, 0);
        call(INVOKEVIRTUAL, OWNER, "getFleet", "()L" + API + "campaign/CampaignFleetAPI;");
        var(ASTORE, 4);
        var(ALOAD, 4);
        int present = jump(IFNONNULL);
        take(RETURN);
        require(pos == present);
        call(INVOKESTATIC, MISC, "getHighlightColor", "()" + COLOR);
        var(ASTORE, 5);
        call(INVOKESTATIC, MISC, "getNegativeHighlightColor", "()" + COLOR);
        var(ASTORE, 6);
        constant(10f);
        var(FSTORE, 7);
        suffix(8, "canRecoverCRWhileActive", IFNE);
        suffix(9, "shouldApplyCostWhenDeactivating", IFEQ);
        builder(8);
        var(ALOAD, 9);
        append();
        finish();
        var(ASTORE, 8);
        require(take(GETSTATIC) instanceof FieldInsnNode f && f.owner.equals(API + "Global")
                && f.name.equals("CODEX_TOOLTIP_MODE") && f.desc.equals("Z"));
        int fleet = jump(IFEQ);
        literal();
        var(ASTORE, 10);
        cost(FUEL);
        take(FCONST_1);
        take(FCMPL);
        int singular = jump(IFEQ);
        literal();
        var(ASTORE, 10);
        require(pos == singular);
        branches(true);
        int done = positive(true, CR);
        var(ALOAD, 1);
        literal();
        var(FLOAD, 7);
        call(INVOKEINTERFACE, TOOLTIP, "addPara", "(" + STRING + "F)" + LABEL);
        take(POP);
        require(jump(GOTO) == done && done == code.size() - 1 && code.get(done).getOpcode() == RETURN);
        require(pos == fleet);
        cost("computeFuelCost");
        var(FSTORE, 10);
        cost("computeSupplyCost");
        var(FSTORE, 11);
        branches(false);
        // The warnings and unready-ship loop may not re-enter a cost calculation.
        for (int i = pos; i < code.size(); i++) {
            var insn = code.get(i);
            if (insn instanceof JumpInsnNode j) {
                int target = labels.getOrDefault(j.label, -1);
                require(target >= pos && target <= done);
            }
            require(!(insn instanceof TableSwitchInsnNode || insn instanceof LookupSwitchInsnNode)
                    && insn.getOpcode() != JSR && insn.getOpcode() != RET);
        }
        require(roles.size() == 24);
    }

    private void suffix(int slot, String flag, int opcode) {
        constant("");
        var(ASTORE, slot);
        var(ALOAD, 0);
        take(ICONST_1);
        call(INVOKEVIRTUAL, OWNER, flag, "(Z)Z");
        int skip = jump(opcode);
        literal();
        var(ASTORE, slot);
        require(pos == skip);
    }

    private void branches(boolean codex) {
        int single = positive(codex, codex ? FUEL : CR);
        require(positive(codex, codex ? CR : FUEL) == single);
        sentence(codex, "both");
        int end = jump(GOTO);
        require(pos == single);
        int fuelOnly = positive(codex, CR);
        sentence(codex, "cr");
        require(jump(GOTO) == end && pos == fuelOnly);
        require(positive(codex, FUEL) == end);
        sentence(codex, "fuel");
        require(pos == end);
    }

    private int positive(boolean codex, String kind) {
        if (codex) cost(kind);
        else var(FLOAD, FUEL.equals(kind) ? 10 : 11);
        take(FCONST_0);
        take(FCMPL);
        return jump(IFLE);
    }

    private void cost(String name) {
        var(ALOAD, 0);
        take(ICONST_1);
        call(INVOKEVIRTUAL, OWNER, name, "(Z)F");
    }

    private void sentence(boolean codex, String kind) {
        String role = "cost:" + (codex ? "codex." : "fleet.") + kind + ".";
        var(ALOAD, 3);
        int hasPrefix = jump(IFNONNULL);
        int initial = literal();
        var(ASTORE, 3);
        int join = jump(GOTO);
        require(pos == hasPrefix);
        int prefixBuilder = builder(3);
        int joined = literal();
        append();
        int prefixText = finish();
        var(ASTORE, 3);
        require(pos == join);
        var(ALOAD, 1);
        int bodyBuilder = builder(3);
        int body = literal();
        append();
        if (codex && !kind.equals("cr")) {
            var(ALOAD, 10);
            append();
        }
        int tail = -1;
        int deployment = -1;
        if (codex || !kind.equals("fuel")) {
            tail = literal();
            append();
        }
        if (codex && kind.equals("both")) {
            deployment = literal();
            append();
        }
        var(ALOAD, 8);
        append();
        int text = finish();
        var(FLOAD, 7);
        var(ALOAD, 5);
        arguments(codex, kind);
        int display = pos;
        call(INVOKEINTERFACE, TOOLTIP, "addPara", "(" + STRING + "F" + COLOR + "[" + STRING + ")" + LABEL);
        take(POP);

        // Exactly one join is expected, at valueOf(prefix). The builder and final label are not merged.
        int value = bodyBuilder + 3;
        var init = edge(value, value + 1, 1, bodyBuilder, false);
        var stringify = edge(bodyBuilder, text, 0, text, false);
        var show = edge(text, display, 1, null, false);
        record(initial, role + "initial", edge(initial, value, 0, value, true), init, stringify, show);
        record(joined, role + "joined", edge(joined, joined + 1, 1, prefixBuilder, false),
                edge(prefixBuilder, prefixText, 0, prefixText, false), edge(prefixText, value, 0, value, true),
                init, stringify, show);
        fragment(body, role + "body", bodyBuilder, stringify, show);
        if (tail >= 0) fragment(tail, role + "tail", bodyBuilder, stringify, show);
        if (deployment >= 0) fragment(deployment, role + "deployment", bodyBuilder, stringify, show);
    }

    private void arguments(boolean codex, String kind) {
        // RC8 passes fuel first even in the CR-only codex arm. Do not silently correct the source.
        boolean two = codex ? !kind.equals("fuel") : kind.equals("both");
        take(two ? ICONST_2 : ICONST_1);
        type(ANEWARRAY, "java/lang/String");
        for (int i = 0; i < (two ? 2 : 1); i++) {
            take(DUP);
            take(ICONST_0 + i);
            if (codex) {
                type(NEW, BUILDER);
                take(DUP);
                call(INVOKESPECIAL, BUILDER, "<init>", "()V");
                if (i == 0) {
                    cost(FUEL);
                    call(INVOKESTATIC, MISC, "getRoundedValue", "(F)" + STRING);
                } else {
                    cost(CR);
                    constant(100f);
                    take(FMUL);
                    call(INVOKESTATIC, "java/lang/Math", "round", "(F)I");
                    call(INVOKEVIRTUAL, BUILDER, "append", "(I)L" + BUILDER + ";");
                    constant("%");
                }
                append();
                finish();
            } else {
                var(FLOAD, i == 0 && !kind.equals("cr") ? 10 : 11);
                call(INVOKESTATIC, MISC, "getRoundedValueMaxOneAfterDecimal", "(F)" + STRING);
            }
            take(AASTORE);
        }
    }

    private void fragment(int site, String role, int builder, LiteralUseEvidence.Edge stringify,
            LiteralUseEvidence.Edge show) {
        record(site, role, edge(site, site + 1, 1, builder, false), stringify, show);
    }

    private LiteralUseEvidence.Edge edge(int from, int to, int operand, Integer forward, boolean merged) {
        var m = (MethodInsnNode) code.get(to); // already checked by call()
        return new LiteralUseEvidence.Edge(from, to, operand, m.owner + "#" + m.name + "#" + m.desc, forward, merged);
    }

    private void record(int site, String role, LiteralUseEvidence.Edge... required) {
        var actual = evidence.get(site);
        require(actual != null && actual.size() == required.length && actual.containsAll(List.of(required)));
        roles.put(site, role);
    }

    private int builder(int seed) {
        int site = pos;
        type(NEW, BUILDER);
        take(DUP);
        var(ALOAD, seed);
        call(INVOKESTATIC, "java/lang/String", "valueOf", "(Ljava/lang/Object;)" + STRING);
        call(INVOKESPECIAL, BUILDER, "<init>", "(" + STRING + ")V");
        return site;
    }

    private void append() {
        call(INVOKEVIRTUAL, BUILDER, "append", "(" + STRING + ")L" + BUILDER + ";");
    }

    private int finish() {
        int site = pos;
        call(INVOKEVIRTUAL, BUILDER, "toString", "()" + STRING);
        return site;
    }

    private int literal() {
        int site = pos;
        require(take(LDC) instanceof LdcInsnNode ldc && ldc.cst instanceof String);
        return site;
    }

    private void constant(Object value) {
        require(take(LDC) instanceof LdcInsnNode ldc && value.equals(ldc.cst));
    }

    private void call(int opcode, String owner, String name, String desc) {
        require(take(opcode) instanceof MethodInsnNode m && m.owner.equals(owner) && m.name.equals(name)
                && m.desc.equals(desc) && m.itf == (opcode == INVOKEINTERFACE));
    }

    private void type(int opcode, String desc) {
        require(take(opcode) instanceof TypeInsnNode t && t.desc.equals(desc));
    }

    private void var(int opcode, int slot) {
        require(take(opcode) instanceof VarInsnNode v && v.var == slot);
    }

    private int jump(int opcode) {
        if (take(opcode) instanceof JumpInsnNode j && labels.containsKey(j.label)) return labels.get(j.label);
        throw new Mismatch();
    }

    private AbstractInsnNode take(int opcode) {
        require(pos < code.size() && code.get(pos).getOpcode() == opcode);
        return code.get(pos++);
    }

    private static void require(boolean ok) {
        if (!ok) throw new Mismatch();
    }

    private static final class Mismatch extends RuntimeException {}
}
