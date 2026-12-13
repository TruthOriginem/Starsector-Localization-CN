package org.fossic.starsector.preprocessing;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.IdentityHashMap;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.zip.ZipFile;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.Opcodes;
import org.objectweb.asm.Type;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.InvokeDynamicInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.LabelNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TypeInsnNode;
import org.objectweb.asm.tree.analysis.Analyzer;
import org.objectweb.asm.tree.analysis.AnalyzerException;
import org.objectweb.asm.tree.analysis.Frame;
import org.objectweb.asm.tree.analysis.SourceInterpreter;
import org.objectweb.asm.tree.analysis.SourceValue;

/** Read-only intraprocedural use evidence, not a migration or display allowlist. */
public final class LiteralUseEvidence {
    private static final String STRING = "Ljava/lang/String;";
    private static final String BUILDER = "java/lang/StringBuilder";
    private static final String BUILDER_TYPE = "L" + BUILDER + ";";
    private static final Comparator<Edge> EDGE_ORDER = Comparator.comparingInt(Edge::from)
            .thenComparingInt(Edge::instruction).thenComparingInt(Edge::operand);

    private LiteralUseEvidence() {}

    public record Edge(int from, int instruction, int operand, String consumer, Integer forwardTo, boolean merged) {}
    private record MethodId(String owner, String name, String desc) {}
    private record Request(String key, int instruction) {}

    /** The receiver counts as operand zero for instance instructions. */
    private static String label(AbstractInsnNode insn) {
        if (insn instanceof MethodInsnNode m) {
            return m.owner + "#" + m.name + "#" + m.desc;
        }
        if (insn instanceof FieldInsnNode f) {
            return "field#" + f.owner + "#" + f.name + "#" + f.desc;
        }
        if (insn instanceof InvokeDynamicInsnNode i) {
            return "indy#" + i.name + "#" + i.desc;
        }
        return "opcode#" + insn.getOpcode();
    }

    private static boolean append(MethodInsnNode m) {
        return m.owner.equals(BUILDER) && m.name.equals("append") && m.desc.endsWith(")" + BUILDER_TYPE);
    }

    private static boolean constructor(MethodInsnNode m) {
        return m.owner.equals(BUILDER) && m.name.equals("<init>");
    }

    private static boolean builderText(MethodInsnNode m) {
        return m.owner.equals(BUILDER) && m.name.equals("toString") && m.desc.equals("()" + STRING);
    }

    private static AbstractInsnNode localBuilder(SourceValue receiver) {
        if (receiver.insns.size() != 1) {
            return null;
        }
        var candidate = receiver.insns.iterator().next();
        return candidate instanceof TypeInsnNode n && n.getOpcode() == Opcodes.NEW && n.desc.equals(BUILDER)
                ? candidate : null;
    }

    private static final class Origins extends SourceInterpreter {
        private final AbstractInsnNode parameter = new LabelNode();

        Origins() {
            super(Opcodes.ASM9);
        }

        @Override public SourceValue newParameterValue(boolean instance, int local, Type type) {
            return new SourceValue(type.getSize(), parameter);
        }

        @Override public SourceValue copyOperation(AbstractInsnNode insn, SourceValue value) {
            return value;
        }

        @Override public SourceValue unaryOperation(AbstractInsnNode insn, SourceValue value) {
            return insn.getOpcode() == Opcodes.CHECKCAST ? value : super.unaryOperation(insn, value);
        }

        @Override public SourceValue naryOperation(AbstractInsnNode insn, List<? extends SourceValue> values) {
            if (insn instanceof MethodInsnNode m && append(m)) {
                return values.get(0);
            }
            return super.naryOperation(insn, values);
        }
    }

    private static final class Graph extends SourceInterpreter {
        private final Map<AbstractInsnNode, Integer> ranks;
        private final Map<Integer, Set<Edge>> edges = new LinkedHashMap<>();

        Graph(Map<AbstractInsnNode, Integer> ranks) {
            super(Opcodes.ASM9);
            this.ranks = ranks;
        }

        private void note(AbstractInsnNode insn, int operand, SourceValue value, AbstractInsnNode forward) {
            if (value == null) {
                return;
            }
            for (var origin : value.insns) {
                Integer from = ranks.get(origin);
                if (from == null) {
                    continue; // Method parameters are represented by a synthetic origin.
                }
                edges.computeIfAbsent(from, ignored -> new LinkedHashSet<>()).add(new Edge(from,
                        ranks.get(insn), operand, label(insn), forward == null ? null : ranks.get(forward),
                        value.insns.size() > 1));
            }
        }

        @Override public SourceValue unaryOperation(AbstractInsnNode insn, SourceValue value) {
            if (insn.getOpcode() != Opcodes.CHECKCAST) {
                note(insn, 0, value, null);
            }
            return super.unaryOperation(insn, value);
        }

        @Override public SourceValue binaryOperation(AbstractInsnNode insn, SourceValue a, SourceValue b) {
            note(insn, 0, a, null);
            note(insn, 1, b, null);
            return super.binaryOperation(insn, a, b);
        }

        @Override public SourceValue ternaryOperation(AbstractInsnNode insn, SourceValue a, SourceValue b,
                SourceValue c) {
            note(insn, 0, a, null);
            note(insn, 1, b, null);
            note(insn, 2, c, null);
            return super.ternaryOperation(insn, a, b, c);
        }

        @Override public SourceValue naryOperation(AbstractInsnNode insn, List<? extends SourceValue> values) {
            if (insn instanceof MethodInsnNode m) {
                if (append(m) || constructor(m) || builderText(m)) {
                    var builder = localBuilder(values.get(0));
                    if (builder != null) {
                        if (builderText(m)) {
                            note(insn, 0, values.get(0), insn);
                        } else {
                            for (int i = 1; i < values.size(); i++) {
                                note(insn, i, values.get(i), builder);
                            }
                        }
                        // Constructor/append uses the receiver without letting the builder escape.
                        return super.naryOperation(insn, values);
                    }
                } else if (m.owner.equals("java/lang/String") && transportsString(m)) {
                    note(insn, 0, values.get(0), insn);
                    for (int i = 1; i < values.size(); i++) {
                        note(insn, i, values.get(i), null);
                    }
                    return super.naryOperation(insn, values);
                }
            }
            for (int i = 0; i < values.size(); i++) {
                note(insn, i, values.get(i), null);
            }
            return super.naryOperation(insn, values);
        }

        @Override public void returnOperation(AbstractInsnNode insn, SourceValue value, SourceValue expected) {
            note(insn, 0, value, null);
        }
    }

    private static boolean transportsString(MethodInsnNode m) {
        return (m.name.equals("format") && m.desc.equals("(" + STRING + "[Ljava/lang/Object;)" + STRING))
                || (m.name.equals("valueOf") && m.desc.equals("(Ljava/lang/Object;)" + STRING));
    }

    public static Map<Integer, List<Edge>> analyze(String owner, MethodNode method, Set<Integer> sites)
            throws AnalyzerException {
        var ranks = new IdentityHashMap<AbstractInsnNode, Integer>();
        var real = new ArrayList<AbstractInsnNode>();
        var all = method.instructions.toArray();
        for (var insn : all) {
            if (insn.getOpcode() >= 0) {
                ranks.put(insn, real.size());
                real.add(insn);
            }
        }
        for (int index : sites) {
            if (index < 0 || index >= real.size() || !(real.get(index) instanceof LdcInsnNode ldc)
                    || !(ldc.cst instanceof String)) {
                throw new IllegalArgumentException("Not a string ldc: " + owner + "#" + method.name
                        + method.desc + "@" + index);
            }
        }
        var frames = new Analyzer<>(new Origins()).analyze(owner, method);
        var graph = new Graph(ranks);
        for (int i = 0; i < all.length; i++) {
            if (all[i].getOpcode() >= 0 && frames[i] != null) {
                new Frame<>(frames[i]).execute(all[i], graph);
            }
        }
        var result = new LinkedHashMap<Integer, List<Edge>>();
        for (int site : sites) {
            var queue = new ArrayDeque<Integer>();
            var seen = new LinkedHashSet<Integer>();
            var uses = new LinkedHashSet<Edge>();
            queue.add(site);
            while (!queue.isEmpty()) {
                int from = queue.remove();
                if (!seen.add(from)) {
                    continue;
                }
                var outgoing = graph.edges.getOrDefault(from, Collections.emptySet());
                uses.addAll(outgoing);
                for (var edge : outgoing) {
                    if (edge.forwardTo() != null) {
                        queue.add(edge.forwardTo());
                    }
                }
            }
            result.put(site, uses.stream().sorted(EDGE_ORDER).toList());
        }
        return result;
    }

    /** Usage: LiteralUseEvidence <jar> <key/owner/method/descriptor/ordinal TSV>. Writes only to stdout. */
    public static void main(String[] args) throws IOException, AnalyzerException {
        if (args.length != 2) {
            throw new IllegalArgumentException("Usage: LiteralUseEvidence <jar> <five-column TSV, no header>");
        }
        var requests = new LinkedHashMap<MethodId, List<Request>>();
        var keys = new LinkedHashSet<String>();
        for (var line : Files.readAllLines(Path.of(args[1]))) {
            var fields = line.split("\t", -1);
            if (fields.length != 5 || fields[0].isBlank() || !keys.add(fields[0])) {
                throw new IllegalArgumentException("Invalid request or duplicate key: " + line);
            }
            var id = new MethodId(fields[1], fields[2], fields[3]);
            requests.computeIfAbsent(id, ignored -> new ArrayList<>())
                    .add(new Request(fields[0], Integer.parseInt(fields[4])));
        }
        try (var jar = new ZipFile(args[0])) {
            var classes = new LinkedHashMap<String, ClassNode>();
            System.out.println("key\tldc\tfrom\tuse\toperand\tconsumer\tforward_to\tmerged");
            for (var group : requests.entrySet()) {
                var id = group.getKey();
                var node = classes.get(id.owner());
                if (node == null) {
                    node = new ClassNode();
                    var entry = jar.getEntry(id.owner() + ".class");
                    if (entry == null) {
                        throw new IllegalArgumentException("Missing class: " + id.owner());
                    }
                    try (var in = jar.getInputStream(entry)) {
                        new ClassReader(in).accept(node, ClassReader.SKIP_DEBUG | ClassReader.SKIP_FRAMES);
                    }
                    classes.put(id.owner(), node);
                }
                var method = node.methods.stream().filter(m -> m.name.equals(id.name()) && m.desc.equals(id.desc()))
                        .findFirst().orElseThrow(() -> new IllegalArgumentException("Missing method: " + id));
                var sites = new LinkedHashSet<Integer>();
                group.getValue().forEach(r -> sites.add(r.instruction()));
                var traced = analyze(id.owner(), method, sites);
                for (var request : group.getValue()) {
                    var edges = traced.get(request.instruction());
                    if (edges.isEmpty()) {
                        System.out.printf("%s\t%d\t\t\t\tunknown\t\t%n", request.key(), request.instruction());
                    }
                    for (var edge : edges) {
                        System.out.printf("%s\t%d\t%d\t%d\t%d\t%s\t%s\t%b%n", request.key(), request.instruction(),
                                edge.from(), edge.instruction(), edge.operand(), edge.consumer(),
                                edge.forwardTo() == null ? "" : edge.forwardTo(), edge.merged());
                    }
                }
            }
        }
    }
}
