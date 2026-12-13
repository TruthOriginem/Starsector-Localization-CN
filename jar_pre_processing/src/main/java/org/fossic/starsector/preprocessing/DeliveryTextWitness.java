package org.fossic.starsector.preprocessing;

import static org.objectweb.asm.Opcodes.*;

import java.util.ArrayDeque;
import java.util.HashMap;
import java.util.HashSet;
import java.util.IdentityHashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.fossic.starsector.preprocessing.LiteralUseEvidence.Edge;
import org.objectweb.asm.tree.*;

/** Identifies the RC8 delivery dialogue by its control flow and builder consumption. */
final class DeliveryTextWitness {
    private static final String API = "com/fs/starfarer/api/";
    private static final String OWNER = API + "impl/campaign/intel/bar/events/DeliveryBarEvent";
    private static final String MARKET = API + "campaign/econ/MarketAPI";
    private static final String BUILDER = "java/lang/StringBuilder";
    private static final String STRING = "Ljava/lang/String;";
    private static final String DATA = OWNER + "$DestinationData";
    private static final String SECTOR = API + "campaign/SectorAPI";
    private static final String SYSTEM = API + "campaign/StarSystemAPI";
    private static final String COMMODITY = API + "campaign/econ/CommodityOnMarketAPI";
    private final List<AbstractInsnNode> code;
    private final Map<Integer, List<LiteralUseEvidence.Edge>> evidence;
    private final Map<LabelNode, Integer> labels = new IdentityHashMap<>();
    private final Map<Integer, String> result = new LinkedHashMap<>();
    private final Map<Integer, Set<Edge>> graph = new HashMap<>();
    private int builder;
    private int pos;

    static boolean supports(String owner, MethodNode method) {
        return OWNER.equals(owner) && method.name.equals("getMainText") && method.desc.equals("()" + STRING);
    }

    static Map<Integer, String> collect(String owner, MethodNode method, List<AbstractInsnNode> real,
            Map<Integer, List<LiteralUseEvidence.Edge>> evidence) {
        if (!supports(owner, method) || method.access != ACC_PROTECTED || !method.tryCatchBlocks.isEmpty()) return Map.of();
        var parser = new DeliveryTextWitness(method, real, evidence);
        try {
            parser.parse();
            return parser.result;
        } catch (Mismatch ex) {
            return Map.of();
        }
    }

    private DeliveryTextWitness(MethodNode method, List<AbstractInsnNode> code,
            Map<Integer, List<LiteralUseEvidence.Edge>> evidence) {
        this.code = code;
        this.evidence = evidence;
        int rank = 0;
        for (var insn : method.instructions) {
            if (insn instanceof LabelNode label) labels.put(label, rank);
            if (insn.getOpcode() >= 0) rank++;
        }
    }

    private void parse() {
        literal();
        var(ASTORE, 1);
        int other = ownership();
        literal();
        var(ASTORE, 2);
        sector();
        String person = API + "characters/PersonAPI";
        call(INVOKEINTERFACE, SECTOR, "getPlayerPerson", "()L" + person + ";");
        call(INVOKEINTERFACE, person, "isFemale", "()Z");
        int greeting = jump(IFEQ);
        literal();
        var(ASTORE, 2);
        require(pos == greeting);
        start();
        var(ALOAD, 2);
        append();
        part(null);
        pronoun("getHeOrShe");
        part("owned.exclaims");
        pronoun("getHisOrHer");
        part("owned.composure");
        pronoun("getHeOrShe");
        part(null);
        var owned = narrative("owned.");
        require(jump(GOTO) == owned.end());
        require(pos == other);
        start();
        pronoun("getHeOrShe");
        var external = narrative("other.");
        require(pos == owned.end() && pos == external.end());
        int location = location(owned, external);
        int[] capacities = capacity(location);
        int nonPlayer = ownership();
        int player = offer(capacities, "playerOwned", 1);
        int end = jump(GOTO);
        require(pos == nonPlayer);
        var(ALOAD, 0);
        field(OWNER, "escrow", "I");
        int noEscrow = jump(IFLE);
        int insurance = offer(capacities, "escrow", 4);
        require(jump(GOTO) == end && pos == noEscrow);
        int simple = offer(capacities, "noEscrow", 1);
        require(pos == end);
        var(ALOAD, 1);
        for (int text : new int[] {player, insurance, simple}) {
            edge(new Edge(text, pos, 0, "opcode#" + ARETURN, null, true));
        }
        take(ARETURN);
        require(pos == code.size() && result.size() == 19);
        for (int site : result.keySet()) verify(site);
    }

    private int ownership() {
        var(ALOAD, 0);
        field(OWNER, "market", "L" + MARKET + ";");
        call(INVOKEINTERFACE, MARKET, "isPlayerOwned", "()Z");
        return jump(IFEQ);
    }

    private void sector() { call(INVOKESTATIC, API + "Global", "getSector", "()L" + SECTOR + ";"); }
    private void data(String name, String desc) {
        var(ALOAD, 0);
        field(OWNER, "data", "L" + DATA + ";");
        field(DATA, name, desc);
    }

    private void system() {
        data("dest", "L" + MARKET + ";");
        call(INVOKEINTERFACE, MARKET, "getStarSystem", "()L" + SYSTEM + ";");
    }

    private void systemName() {
        system();
        call(INVOKEINTERFACE, SYSTEM, "getNameWithLowercaseType", "()" + STRING);
        append();
    }

    private void pronoun(String method) {
        var(ALOAD, 0);
        call(INVOKEVIRTUAL, OWNER, method, "()" + STRING);
        append();
    }

    private record Narrative(int pirates, int cells, int normal, int end) {}

    private Narrative narrative(String side) {
        part(null);
        part(null);
        data("comFrom", "L" + COMMODITY + ";");
        String spec = API + "campaign/econ/CommoditySpecAPI";
        call(INVOKEINTERFACE, COMMODITY, "getCommodity", "()L" + spec + ";");
        call(INVOKEINTERFACE, spec, "getLowerCaseName", "()" + STRING);
        append();
        part(side + "urgent");
        part(side + "destination");
        part(side + "location");
        systemName();
        part(side + "period");
        int intro = finish();
        int noPirates = neither("PA");
        int pirates = sentence(intro, side + "pirates");
        int end = jump(GOTO);
        require(pos == noPirates);
        int noCells = neither("Cells");
        int cells = sentence(intro, side + "cells");
        require(jump(GOTO) == end && pos == noCells);
        int normal = sentence(intro, null);
        return new Narrative(pirates, cells, normal, end);
    }

    private int neither(String flag) {
        data("fromHas" + flag, "Z");
        int present = jump(IFNE);
        data("has" + flag, "Z");
        int absent = jump(IFEQ);
        require(pos == present);
        return absent;
    }

    private int location(Narrative first, Narrative second) {
        literal();
        var(ASTORE, 2);
        system();
        int recall = jump(IFNULL);
        start();
        systemName();
        call(INVOKEVIRTUAL, BUILDER, "toString", "()" + STRING);
        var(ASTORE, 2);
        require(pos == recall);
        start(first.pirates(), first.cells(), first.normal(), second.pirates(), second.cells(), second.normal());
        part(null);
        data("dest", "L" + MARKET + ";");
        call(INVOKEINTERFACE, MARKET, "getName", "()" + STRING);
        append();
        part(null);
        var(ALOAD, 2);
        append();
        part(null);
        return finish();
    }

    private int[] capacity(int text) {
        String fleet = API + "campaign/CampaignFleetAPI";
        String cargo = API + "campaign/CargoAPI";
        sector();
        call(INVOKEINTERFACE, SECTOR, "getPlayerFleet", "()L" + fleet + ";");
        call(INVOKEINTERFACE, fleet, "getCargo", "()L" + cargo + ";");
        var(ASTORE, 3);
        data("comFrom", "L" + COMMODITY + ";");
        call(INVOKEINTERFACE, COMMODITY, "isFuel", "()Z");
        int other = jump(IFEQ);
        var(ALOAD, 3);
        call(INVOKEINTERFACE, cargo, "getFreeFuelSpace", "()I");
        int fullFuel = full();
        int fuel = sentence(text, "capacity.fuel.spaceAvailable");
        int end = jump(GOTO);
        require(pos == fullFuel);
        int tanks = sentence(text, null);
        require(jump(GOTO) == end && pos == other);
        var(ALOAD, 3);
        call(INVOKEINTERFACE, cargo, "getSpaceLeft", "()F");
        take(F2I);
        int fullCargo = full();
        int space = sentence(text, "capacity.cargo.spaceAvailable");
        require(jump(GOTO) == end && pos == fullCargo);
        int holds = sentence(text, null);
        require(pos == end);
        return new int[] {fuel, tanks, space, holds};
    }

    private int full() {
        var(ISTORE, 4);
        var(ILOAD, 4);
        take(ICONST_1);
        return jump(IF_ICMPLE);
    }

    private int offer(int[] inputs, String role, int terms) {
        start(inputs);
        part(null);
        var(ALOAD, 0);
        call(INVOKEVIRTUAL, OWNER, "getHeOrShe", "()" + STRING);
        call(INVOKESTATIC, API + "util/Misc", "ucFirst", "(" + STRING + ")" + STRING);
        append();
        part("offer." + role + ".checksPad");
        pronoun("getHisOrHer");
        part(null);
        for (int i = 0; i < terms; i++) part(null);
        return finish();
    }

    private int sentence(int input, String role) {
        start(input);
        part(role);
        return finish();
    }

    // Build the expected data flow while parsing the branches, independently of the ASM analysis.
    private void start(int... inputs) {
        builder = pos;
        type(NEW, BUILDER);
        take(DUP);
        if (inputs.length == 0) {
            literal();
        } else {
            var(ALOAD, 1);
            int value = pos;
            String desc = "(Ljava/lang/Object;)" + STRING;
            call(INVOKESTATIC, "java/lang/String", "valueOf", desc);
            for (int from : inputs) {
                edge(new Edge(from, value, 0, "java/lang/String#valueOf#" + desc, value, inputs.length > 1));
            }
            edge(new Edge(value, pos, 1, BUILDER + "#<init>#(" + STRING + ")V", builder, false));
        }
        call(INVOKESPECIAL, BUILDER, "<init>", "(" + STRING + ")V");
    }

    private void part(String role) {
        int site = literal();
        if (role != null) {
            result.put(site, "delivery:" + role);
            edge(new Edge(site, pos, 1, BUILDER + "#append#(" + STRING + ")L" + BUILDER + ";", builder, false));
        }
        append();
    }

    private int finish() {
        int text = pos;
        call(INVOKEVIRTUAL, BUILDER, "toString", "()" + STRING);
        edge(new Edge(builder, text, 0, BUILDER + "#toString#()" + STRING, text, false));
        var(ASTORE, 1);
        return text;
    }

    private void edge(Edge edge) { graph.computeIfAbsent(edge.from(), key -> new HashSet<>()).add(edge); }
    private void verify(int site) {
        var expected = new HashSet<Edge>();
        var queue = new ArrayDeque<Integer>();
        queue.add(site);
        while (!queue.isEmpty()) {
            for (var e : graph.getOrDefault(queue.remove(), Set.of())) {
                if (expected.add(e) && e.forwardTo() != null) queue.add(e.forwardTo());
            }
        }
        var actual = evidence.get(site);
        require(actual != null && actual.size() == expected.size() && expected.equals(new HashSet<>(actual)));
    }

    private int literal() {
        int site = pos;
        require(take(LDC) instanceof LdcInsnNode l && l.cst instanceof String);
        return site;
    }

    private void append() { call(INVOKEVIRTUAL, BUILDER, "append", "(" + STRING + ")L" + BUILDER + ";"); }
    private void var(int op, int slot) { require(take(op) instanceof VarInsnNode v && v.var == slot); }
    private void type(int op, String desc) { require(take(op) instanceof TypeInsnNode t && t.desc.equals(desc)); }
    private void field(String owner, String name, String desc) {
        require(take(GETFIELD) instanceof FieldInsnNode f && f.owner.equals(owner) && f.name.equals(name) && f.desc.equals(desc));
    }

    private void call(int op, String owner, String name, String desc) {
        require(take(op) instanceof MethodInsnNode m && m.owner.equals(owner) && m.name.equals(name)
                && m.desc.equals(desc) && m.itf == (op == INVOKEINTERFACE));
    }

    private int jump(int op) {
        require(take(op) instanceof JumpInsnNode);
        var j = (JumpInsnNode) code.get(pos - 1);
        int target = labels.getOrDefault(j.label, -1);
        require(target >= pos && target < code.size());
        return target;
    }

    private AbstractInsnNode take(int opcode) {
        require(pos < code.size() && code.get(pos).getOpcode() == opcode);
        return code.get(pos++);
    }

    private static void require(boolean condition) { if (!condition) throw new Mismatch(); }
    private static final class Mismatch extends RuntimeException {}
}
