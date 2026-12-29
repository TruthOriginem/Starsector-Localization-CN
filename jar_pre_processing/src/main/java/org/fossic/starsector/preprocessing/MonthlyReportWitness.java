package org.fossic.starsector.preprocessing;

import static org.objectweb.asm.Opcodes.*;

import java.util.IdentityHashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import org.objectweb.asm.tree.*;

/** Windows RC8: classify paragraphs and section headings by the report node, not the label. */
final class MonthlyReportWitness {
    private static final String API = "com/fs/starfarer/api/";
    private static final String CAMPAIGN = API + "campaign/";
    static final String REPORT = CAMPAIGN + "econ/MonthlyReport";
    private static final String NODE = REPORT + "$FDNode";
    private static final String CARGO = CAMPAIGN + "CargoAPI";
    private static final String FLEET = CAMPAIGN + "FleetDataAPI";
    private static final String FACTION = CAMPAIGN + "FactionAPI";
    private static final String SECTOR = CAMPAIGN + "SectorAPI";
    private static final String TOOLTIP = API + "ui/TooltipMakerAPI";
    private static final String ALIGN = API + "ui/Alignment";
    private static final String LABEL = "L" + API + "ui/LabelAPI;";
    private static final String STRING = "Ljava/lang/String;";
    private static final String COLOR = "Ljava/awt/Color;";
    private static final String LIST = "java/util/List";
    private static final List<String> BRANCHES = List.of("FLEET", "OUTPOSTS", "PRODUCTION_WEAPONS", "PRODUCTION",
            "STOCKPILING", "RESTOCKING", "OFFICERS", "ADMIN", "CREW", "MARINES", "LAST_MONTH_DEBT", "INDUSTRIES",
            "INCENTIVES", "EXPORTS", "STORAGE");
    private final List<AbstractInsnNode> code;
    private final Map<Integer, List<LiteralUseEvidence.Edge>> evidence;
    private final Map<LabelNode, Integer> labels = new IdentityHashMap<>();
    private final Map<Integer, String> result = new LinkedHashMap<>();
    private final int exit;
    private int pos;

    static boolean supports(String owner, MethodNode method) {
        return (API + "impl/campaign/MonthlyReportNodeTooltipCreator").equals(owner)
                && "createTooltip".equals(method.name)
                && ("(L" + TOOLTIP + ";ZLjava/lang/Object;)V").equals(method.desc);
    }

    // These are mutable fields, not ConstantValue entries. An alias could shadow a later arm.
    static boolean hasNodeIds(ClassNode report) {
        if (!REPORT.equals(report.name)) return false;
        var initializers = report.methods.stream().filter(m -> m.name.equals("<clinit>")).toList();
        if (initializers.size() != 1) return false;
        var init = initializers.get(0);
        if (!init.desc.equals("()V") || init.access != ACC_STATIC || !init.tryCatchBlocks.isEmpty()) return false;
        var ids = new LinkedHashMap<String, String>();
        String value = null;
        boolean returned = false;
        for (var insn : init.instructions) {
            if (insn.getOpcode() < 0) continue;
            if (returned) return false;
            if (value == null && insn instanceof LdcInsnNode ldc && ldc.cst instanceof String id) {
                value = id;
            } else if (value != null && insn instanceof FieldInsnNode f && f.getOpcode() == PUTSTATIC
                    && f.owner.equals(REPORT) && f.desc.equals(STRING) && ids.put(f.name, value) == null) {
                value = null;
            } else if (value == null && insn.getOpcode() == RETURN) {
                returned = true;
            } else return false;
        }
        for (String key : BRANCHES) {
            String id = "node_id_" + key.replace("PRODUCTION", "PROD").toLowerCase(Locale.ROOT);
            if (!id.equals(ids.get(key)) || report.fields.stream().filter(f -> f.name.equals(key)
                    && f.desc.equals(STRING) && f.access == (ACC_PUBLIC | ACC_STATIC)).count() != 1) return false;
        }
        return returned;
    }

    static Map<Integer, String> collect(String owner, MethodNode method, List<AbstractInsnNode> real,
            Map<Integer, List<LiteralUseEvidence.Edge>> evidence) {
        if (!supports(owner, method) || method.access != ACC_PUBLIC || !method.tryCatchBlocks.isEmpty()) return Map.of();
        try {
            var parser = new MonthlyReportWitness(method, real, evidence);
            parser.parse();
            return parser.result;
        } catch (Mismatch ex) {
            return Map.of();
        }
    }

    private MonthlyReportWitness(MethodNode method, List<AbstractInsnNode> real,
            Map<Integer, List<LiteralUseEvidence.Edge>> evidence) {
        code = real;
        this.evidence = evidence;
        exit = code.size() - 1;
        require(exit > 0 && code.get(exit).getOpcode() == RETURN);
        int rank = 0;
        for (var insn : method.instructions) {
            if (insn instanceof LabelNode label) labels.put(label, rank);
            if (insn.getOpcode() >= 0) rank++;
        }
    }

    private void parse() {
        var(ALOAD, 3);
        type(CHECKCAST, NODE);
        var(ASTORE, 4);
        constant(3f);
        var(FSTORE, 5);
        constant(10f);
        var(FSTORE, 6);
        setting("crewSalary", 7);
        setting("marineSalary", 8);
        setting("officerSalaryBase", 9);
        setting("officerSalaryPerLevel", 10);
        setting("storageFreeFraction", 11);
        call(INVOKESTATIC, API + "util/Misc", "getHighlightColor", "()" + COLOR);
        var(ASTORE, 12);
        call(INVOKESTATIC, API + "Global", "getSector", "()L" + SECTOR + ";");
        call(INVOKEINTERFACE, SECTOR, "getPlayerFaction", "()L" + FACTION + ";");
        var(ASTORE, 13);
        int color = 14;
        for (String name : List.of("Base", "Dark", "Grid", "Bright")) {
            var(ALOAD, 13);
            call(INVOKEINTERFACE, FACTION, "get" + name + "UIColor", "()" + COLOR);
            var(ASTORE, color++);
        }
        for (String key : BRANCHES) {
            int next = condition(key);
            if (key.equals("STORAGE")) break;
            switch (key) {
                case "PRODUCTION", "STOCKPILING", "RESTOCKING" -> inventory(key, next);
                case "OFFICERS", "ADMIN" -> unrelated(next);
                case "CREW", "MARINES" -> salary(key, key.equals("CREW") ? 7 : 8);
                default -> paragraph(key);
            }
            require(jump(GOTO) == exit && pos == next);
        }
        // Storage and commodity detail are outside this group. No re-entry from the tail.
        while (pos < exit) {
            var insn = code.get(pos++);
            if (insn instanceof JumpInsnNode j) {
                int target = labels.getOrDefault(j.label, -1);
                require(target >= pos && target <= exit);
            }
            require(!(insn instanceof TableSwitchInsnNode || insn instanceof LookupSwitchInsnNode)
                    && insn.getOpcode() != JSR && insn.getOpcode() != RET);
        }
        require(result.size() == 17);
    }

    private void setting(String key, int slot) {
        call(INVOKESTATIC, API + "Global", "getSettings", "()L" + API + "SettingsAPI;");
        constant(key);
        boolean fraction = key.equals("storageFreeFraction");
        call(INVOKEINTERFACE, API + "SettingsAPI", fraction ? "getFloat" : "getInt",
                "(" + STRING + ")" + (fraction ? "F" : "I"));
        var(fraction ? FSTORE : ISTORE, slot);
    }

    private int condition(String key) {
        field(GETSTATIC, REPORT, key, STRING);
        custom("custom");
        call(INVOKEVIRTUAL, "java/lang/String", "equals", "(Ljava/lang/Object;)Z");
        return jump(IFEQ);
    }

    private void custom(String field) {
        var(ALOAD, 4);
        field(GETFIELD, NODE, field, "Ljava/lang/Object;");
    }

    private void paragraph(String key) {
        int site = start();
        take(FCONST_0);
        display(site, key, "addPara", "F");
    }

    private void salary(String key, int salary) {
        int site = start();
        take(FCONST_0);
        var(ALOAD, 12);
        take(ICONST_1);
        type(ANEWARRAY, "java/lang/String");
        take(DUP);
        take(ICONST_0);
        var(ILOAD, salary);
        take(I2F);
        call(INVOKESTATIC, API + "util/Misc", "getWithDGS", "(F)" + STRING);
        take(AASTORE);
        display(site, key, "addPara", "F" + COLOR + "[" + STRING);
    }

    private void inventory(String key, int next) {
        boolean production = key.equals("PRODUCTION");
        int cargo = production ? 19 : 18;
        int ships = cargo + 1;
        if (production) {
            take(FCONST_0);
            var(FSTORE, 18);
        }
        custom("custom2");
        type(INSTANCEOF, CARGO);
        int noCargo = jump(IFEQ);
        if (!production) paragraph(key);
        custom("custom2");
        type(CHECKCAST, CARGO);
        var(ASTORE, cargo);
        int empty = section(key, cargo, true, production);
        if (production) {
            var(FLOAD, 6);
            var(FSTORE, 18);
        }
        require(pos == empty);
        type(NEW, "java/util/ArrayList");
        take(DUP);
        call(INVOKESPECIAL, "java/util/ArrayList", "<init>", "()V");
        var(ASTORE, ships);
        var(ALOAD, ships);
        var(ALOAD, cargo);
        call(INVOKEINTERFACE, CARGO, "getMothballedShips", "()L" + FLEET + ";");
        call(INVOKEINTERFACE, FLEET, "getMembersListCopy", "()Ljava/util/List;");
        call(INVOKEINTERFACE, LIST, "addAll", "(Ljava/util/Collection;)Z");
        take(POP);
        int noShips = section(key, ships, false, production);
        require(noCargo == noShips && noShips == (production ? pos : exit));
        if (production) {
            // The accrued-production paragraph has its own unique context and is not a heading.
            while (pos < next - 1 && code.get(pos).getOpcode() != IFLE) straight();
            require(jump(IFLE) == exit);
            unrelated(next);
        }
    }

    private int section(String key, int slot, boolean cargo, boolean production) {
        var(ALOAD, slot);
        call(INVOKEINTERFACE, cargo ? CARGO : LIST, "isEmpty", "()Z");
        int empty = jump(IFNE);
        int site = start();
        var(ALOAD, 14);
        var(ALOAD, 15);
        field(GETSTATIC, ALIGN, "MID", "L" + ALIGN + ";");
        var(FLOAD, production ? 18 : 6);
        display(site, key + (cargo ? ".cargo" : ".ships"), "addSectionHeading", COLOR + COLOR + "L" + ALIGN + ";F");
        var(ALOAD, 1);
        var(ALOAD, slot);
        require(take(BIPUSH) instanceof IntInsnNode i && i.operand == 10);
        take(ICONST_1);
        var(FLOAD, 6);
        call(INVOKEINTERFACE, TOOLTIP, cargo ? "showCargo" : "showShips",
                cargo ? "(L" + CARGO + ";IZF)V" : "(Ljava/util/List;IZF)V");
        return empty;
    }

    private int start() {
        var(ALOAD, 1);
        int site = pos;
        require(take(LDC) instanceof LdcInsnNode ldc && ldc.cst instanceof String);
        return site;
    }

    private void display(int site, String key, String name, String parameters) {
        String desc = "(" + STRING + parameters + ")" + LABEL;
        var edge = new LiteralUseEvidence.Edge(site, pos, 1, TOOLTIP + "#" + name + "#" + desc, null, false);
        require(List.of(edge).equals(evidence.get(site)));
        call(INVOKEINTERFACE, TOOLTIP, name, desc);
        take(POP);
        result.put(site, "monthly:" + key);
    }

    // Unmanaged paragraphs must still be straight-line up to their common exit.
    private void unrelated(int next) {
        while (pos < next - 1) straight();
    }

    private void straight() {
        var insn = code.get(pos++);
        int op = insn.getOpcode();
        require(!(insn instanceof JumpInsnNode || insn instanceof TableSwitchInsnNode || insn instanceof LookupSwitchInsnNode)
                && op != RET && op != ATHROW && !(op >= IRETURN && op <= RETURN));
    }

    private void call(int op, String owner, String name, String desc) {
        require(take(op) instanceof MethodInsnNode m && m.itf == (op == INVOKEINTERFACE)
                && m.owner.equals(owner) && m.name.equals(name) && m.desc.equals(desc));
    }

    private void field(int op, String owner, String name, String desc) {
        require(take(op) instanceof FieldInsnNode f && f.owner.equals(owner)
                && f.name.equals(name) && f.desc.equals(desc));
    }

    private void type(int op, String name) {
        require(take(op) instanceof TypeInsnNode t && t.desc.equals(name));
    }

    private void var(int op, int slot) {
        require(take(op) instanceof VarInsnNode v && v.var == slot);
    }

    private void constant(Object value) {
        require(take(LDC) instanceof LdcInsnNode ldc && value.equals(ldc.cst));
    }

    private int jump(int op) {
        if (take(op) instanceof JumpInsnNode j && labels.containsKey(j.label)) {
            int target = labels.get(j.label);
            require(pos <= target && target <= exit);
            return target;
        }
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
