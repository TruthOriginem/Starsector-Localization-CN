package org.fossic.starsector.preprocessing;

import static org.objectweb.asm.Opcodes.*;

import java.util.IdentityHashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.objectweb.asm.tree.*;

/** Windows RC8: addresses in the two tooltip tables, never the stellar-name lookup logic. */
final class SlipsurgeTableWitness {
    private static final String API = "com/fs/starfarer/api/";
    private static final String OWNER = API + "impl/campaign/abilities/GenerateSlipsurgeAbility";
    private static final String TOOLTIP = API + "ui/TooltipMakerAPI";
    private static final String ALIGN = API + "ui/Alignment";
    private static final String FACTION = "L" + API + "campaign/FactionAPI;";
    private static final String STRING = "Ljava/lang/String;";
    private static final String BUILDER = "java/lang/StringBuilder";
    private static final String FLAG = "REQUIRE_GIANT_STARS_OR_STRONGER";
    private final List<AbstractInsnNode> code;
    private final Map<Integer, List<LiteralUseEvidence.Edge>> evidence;
    private final Map<LabelNode, Integer> labels = new IdentityHashMap<>();
    private final Map<Integer, String> result = new LinkedHashMap<>();
    private int pos;

    static boolean supports(String owner, MethodNode method) {
        return OWNER.equals(owner) && "addInitialDescription".equals(method.name)
                && ("(L" + TOOLTIP + ";Z)V").equals(method.desc);
    }

    static Map<Integer, String> collect(String owner, MethodNode method, List<AbstractInsnNode> real,
            Map<Integer, List<LiteralUseEvidence.Edge>> evidence) {
        if (!supports(owner, method) || method.access != ACC_PUBLIC || !method.tryCatchBlocks.isEmpty()) return Map.of();
        var parser = new SlipsurgeTableWitness(method, real, evidence);
        try {
            parser.parse();
            return parser.result;
        } catch (Mismatch ex) {
            return Map.of();
        }
    }

    private SlipsurgeTableWitness(MethodNode method, List<AbstractInsnNode> real,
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
        // Prove the tooltip receiver, color sources and both column widths on every incoming path.
        var(ALOAD, 0);
        call(INVOKEVIRTUAL, OWNER, "getFleet", "()L" + API + "campaign/CampaignFleetAPI;");
        var(ASTORE, 3);
        var(ALOAD, 3);
        int present = jump(IFNONNULL);
        take(RETURN);
        require(pos == present);
        color("getTextColor", 4);
        color("getGrayColor", 5);
        color("getHighlightColor", 6);
        color("getNegativeHighlightColor", 7);
        number(10f);
        var(FSTORE, 8);
        text();
        var(ASTORE, 9);
        field(OWNER, FLAG, "Z");
        int intro = jump(IFEQ);
        text();
        var(ASTORE, 9);
        require(pos == intro);
        var(ALOAD, 1);
        type(NEW, BUILDER);
        take(DUP);
        text();
        call(INVOKESPECIAL, BUILDER, "<init>", "(" + STRING + ")V");
        for (int i = 0; i < 3; i++) {
            if (i == 0) var(ALOAD, 9);
            else text();
            call(INVOKEVIRTUAL, BUILDER, "append", "(" + STRING + ")L" + BUILDER + ";");
        }
        call(INVOKEVIRTUAL, BUILDER, "toString", "()" + STRING);
        var(FLOAD, 8);
        tooltip("addPara", "(" + STRING + "F)L" + API + "ui/LabelAPI;");
        take(POP);
        String sector = API + "campaign/SectorAPI";
        call(INVOKESTATIC, API + "Global", "getSector", "()L" + sector + ";");
        require(text().equals("player"));
        call(INVOKEINTERFACE, sector, "getFaction", "(" + STRING + ")" + FACTION);
        var(ASTORE, 10);
        color("getBasePlayerColor", 11);
        var(ALOAD, 0);
        call(INVOKEVIRTUAL, OWNER, "getTooltipWidth", "()F");
        var(FSTORE, 12);
        number(150f);
        var(FSTORE, 13);
        field(API + "Global", "CODEX_TOOLTIP_MODE", "Z");
        int header = jump(IFEQ);
        number(500f);
        var(FSTORE, 12);
        number(220f);
        var(FSTORE, 13);
        require(pos == header);
        var(ALOAD, 1);
        var(ALOAD, 10);
        number(20f);
        take(ICONST_4);
        type(ANEWARRAY, "java/lang/Object");
        cell(0, "header.type");
        index(1);
        var(FLOAD, 12);
        var(FLOAD, 13);
        take(FSUB);
        boxedWidth();
        cell(2, "header.strength");
        index(3);
        var(FLOAD, 13);
        boxedWidth();
        tooltip("beginTable", "(" + FACTION + "F[Ljava/lang/Object;)L" + API + "ui/UIPanelAPI;");
        take(POP);
        field(OWNER, FLAG, "Z");
        int all = jump(IFEQ);
        rows("giant", 4);
        int join = jump(GOTO);
        require(pos == all);
        rows("all", 6);
        require(pos == join);
        var(ALOAD, 1);
        require(text().isEmpty());
        take(ICONST_0);
        var(FLOAD, 8);
        tooltip("addTable", "(" + STRING + "IF)V");
        // The following Codex layout and separate paragraph cannot re-enter or extend this table.
        require(pos < code.size() && code.get(code.size() - 1).getOpcode() == RETURN);
        for (var insn : code.subList(pos, code.size())) {
            if (insn instanceof JumpInsnNode j) require(labels.getOrDefault(j.label, -1) >= pos);
            require(!(insn instanceof TableSwitchInsnNode || insn instanceof LookupSwitchInsnNode)
                    && insn.getOpcode() != JSR && insn.getOpcode() != RET);
            if (insn instanceof MethodInsnNode m && m.owner.equals(TOOLTIP)) {
                require(!m.name.equals("beginTable") && !m.name.equals("addRow") && !m.name.equals("addTable"));
            }
        }
    }

    private void rows(String arm, int count) {
        for (int row = 0; row < count; row++) {
            var(ALOAD, 1);
            require(take(BIPUSH) instanceof IntInsnNode size && size.operand == 6);
            type(ANEWARRAY, "java/lang/Object");
            column(0, "LMID", 11, arm + "." + row + ".type");
            column(3, "MID", 6, arm + "." + row + ".strength");
            tooltip("addRow", "([Ljava/lang/Object;)Ljava/lang/Object;");
            take(POP);
        }
    }

    private void column(int start, String alignment, int color, String role) {
        index(start);
        field(ALIGN, alignment, "L" + ALIGN + ";");
        take(AASTORE);
        index(start + 1);
        var(ALOAD, color);
        take(AASTORE);
        cell(start + 2, role);
    }

    private void cell(int slot, String role) {
        index(slot);
        int site = pos;
        text();
        var edge = new LiteralUseEvidence.Edge(site, pos, 2, "opcode#" + AASTORE, null, false);
        require(List.of(edge).equals(evidence.get(site)));
        take(AASTORE);
        result.put(site, "slipsurge:" + role);
    }

    private void index(int slot) {
        take(DUP);
        take(ICONST_0 + slot);
    }

    private void boxedWidth() {
        call(INVOKESTATIC, "java/lang/Float", "valueOf", "(F)Ljava/lang/Float;");
        take(AASTORE);
    }

    private void color(String method, int local) {
        call(INVOKESTATIC, API + "util/Misc", method, "()Ljava/awt/Color;");
        var(ASTORE, local);
    }

    private void tooltip(String method, String desc) {
        call(INVOKEINTERFACE, TOOLTIP, method, desc);
    }

    private void call(int op, String owner, String name, String desc) {
        require(take(op) instanceof MethodInsnNode m && m.itf == (op == INVOKEINTERFACE)
                && m.owner.equals(owner) && m.name.equals(name) && m.desc.equals(desc));
    }

    private void var(int op, int slot) {
        require(take(op) instanceof VarInsnNode v && v.var == slot);
    }

    private void field(String owner, String name, String desc) {
        require(take(GETSTATIC) instanceof FieldInsnNode f && f.owner.equals(owner)
                && f.name.equals(name) && f.desc.equals(desc));
    }

    private void type(int op, String name) {
        require(take(op) instanceof TypeInsnNode t && t.desc.equals(name));
    }

    private String text() {
        if (take(LDC) instanceof LdcInsnNode ldc && ldc.cst instanceof String value) return value;
        throw new Mismatch();
    }

    private void number(float value) {
        require(take(LDC) instanceof LdcInsnNode ldc && Float.valueOf(value).equals(ldc.cst));
    }

    private int jump(int op) {
        if (take(op) instanceof JumpInsnNode j && labels.containsKey(j.label)) return labels.get(j.label);
        throw new Mismatch();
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
