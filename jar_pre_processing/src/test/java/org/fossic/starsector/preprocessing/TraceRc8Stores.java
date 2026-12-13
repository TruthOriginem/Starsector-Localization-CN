package org.fossic.starsector.preprocessing;

import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.charset.*;
import java.nio.file.*;
import java.util.*;
import java.util.zip.*;
import org.objectweb.asm.*;
import org.objectweb.asm.tree.*;
import org.objectweb.asm.tree.analysis.*;

/** Offline, conservative evidence for directly stored string literals. */
public final class TraceRc8Stores {
    private record MethodId(String owner, String name, String desc) {}
    private record Site(MethodId method, int ordinal) {}
    private record Request(String key, int ordinal, String text) {}
    private TraceRc8Stores() {}

    private static final class Graph extends Analyzer<SourceValue> {
        final List<Set<Integer>> normal, exceptional;
        Graph(int size) {
            super(new SourceInterpreter());
            normal = new ArrayList<>(); exceptional = new ArrayList<>();
            for (int i = 0; i < size; i++) { normal.add(new LinkedHashSet<>()); exceptional.add(new LinkedHashSet<>()); }
        }
        @Override protected void newControlFlowEdge(int from, int to) { normal.get(from).add(to); }
        @Override protected boolean newControlFlowExceptionEdge(int from, int to) {
            exceptional.get(from).add(to); return true;
        }
    }

    private static String join(Set<Integer> values) {
        return values.stream().map(String::valueOf).collect(java.util.stream.Collectors.joining(","));
    }

    private static String trace(MethodNode method, int ordinal, List<AbstractInsnNode> real, Graph graph,
                                Frame<SourceValue>[] frames, Map<AbstractInsnNode, Integer> indices,
                                Map<AbstractInsnNode, Integer> ordinals) {
        AbstractInsnNode ldc = real.get(ordinal);
        int start = indices.get(ldc);
        if (frames[start] == null) return "\t\tunproven\t\t";
        // Walk only metadata nodes: any intervening real operation is a non-direct path.
        Set<Integer> seen = new HashSet<>();
        int at = start;
        while (true) {
            if (!seen.add(at) || graph.normal.get(at).size() != 1) return "\t\tunproven\t\t";
            at = graph.normal.get(at).iterator().next();
            AbstractInsnNode node = method.instructions.get(at);
            if (node.getOpcode() < 0) continue;
            if (!(node instanceof VarInsnNode var) || node.getOpcode() != Opcodes.ASTORE
                    || frames[at] == null || frames[at].getStackSize() == 0) return "\t\tunproven\t\t";
            SourceValue top = frames[at].getStack(frames[at].getStackSize() - 1);
            if (top.insns.size() != 1 || !top.insns.contains(ldc)) return "\t\tunproven\t\t";
            int slot = var.var;
            Set<Integer> reads = new TreeSet<>(), kills = new TreeSet<>();
            Deque<Integer> queue = new ArrayDeque<>(graph.normal.get(at));
            Set<Integer> visited = new HashSet<>();
            while (!queue.isEmpty()) {
                int i = queue.removeFirst();
                if (!visited.add(i)) continue;
                AbstractInsnNode current = method.instructions.get(i);
                int op = current.getOpcode();
                boolean read = false, kill = false;
                if (current instanceof VarInsnNode v) {
                    int width = (op == Opcodes.LLOAD || op == Opcodes.DLOAD || op == Opcodes.LSTORE || op == Opcodes.DSTORE) ? 2 : 1;
                    boolean overlap = v.var <= slot && slot < v.var + width;
                    read = overlap && ((op >= Opcodes.ILOAD && op <= Opcodes.ALOAD) || op == Opcodes.RET);
                    kill = overlap && op >= Opcodes.ISTORE && op <= Opcodes.ASTORE;
                } else if (current instanceof IincInsnNode increment && increment.var == slot) {
                    read = true; kill = true;
                }
                if (read) reads.add(ordinals.get(current));
                if (kill) kills.add(ordinals.get(current));
                if (!kill) queue.addAll(graph.normal.get(i));
                queue.addAll(graph.exceptional.get(i));
            }
            return ordinals.get(node) + "\t" + slot + "\t" + (reads.isEmpty() ? "unread" : "read")
                    + "\t" + join(reads) + "\t" + join(kills);
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2) throw new IllegalArgumentException("Usage: TraceRc8Stores <jar> <six-column TSV>");
        String jarName = Path.of(args[0]).getFileName().toString();
        Map<MethodId, List<Request>> groups = new LinkedHashMap<>();
        Set<String> keys = new HashSet<>(); Set<Site> sites = new HashSet<>();
        int lineNumber = 0;
        for (String line : Files.readAllLines(Path.of(args[1]), StandardCharsets.UTF_8)) {
            lineNumber++;
            String[] f = line.split("\t", -1);
            if (f.length != 6 || !f[0].matches("[^/\\\\:#\\s*?\"<>|]+\\.jar#[0-9]{6}")
                    || !f[0].startsWith(jarName + "#") || !keys.add(f[0]) || f[1].isEmpty()
                    || f[1].endsWith(".class") || f[2].isEmpty() || f[3].isEmpty()
                    || !f[4].matches("0|[1-9][0-9]{0,9}"))
                throw new IllegalArgumentException("Invalid request at line " + lineNumber);
            int ordinal = Integer.parseInt(f[4]);
            MethodId id = new MethodId(f[1], f[2], f[3]);
            if (!sites.add(new Site(id, ordinal))) throw new IllegalArgumentException("Duplicate site at line " + lineNumber);
            String text = StandardCharsets.UTF_8.newDecoder().onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT).decode(ByteBuffer.wrap(Base64.getDecoder().decode(f[5]))).toString();
            groups.computeIfAbsent(id, ignored -> new ArrayList<>()).add(new Request(f[0], ordinal, text));
        }
        if (keys.isEmpty()) throw new IllegalArgumentException("Empty request");
        StringBuilder out = new StringBuilder("key\tldc\tstore\tslot\tstatus\treads\tkills\n");
        try (ZipFile jar = new ZipFile(args[0])) {
            Map<String, ZipEntry> entries = new HashMap<>();
            var enumeration = jar.entries();
            while (enumeration.hasMoreElements()) {
                ZipEntry entry = enumeration.nextElement();
                if (entry.getName().endsWith(".class") && entries.putIfAbsent(entry.getName(), entry) != null)
                    throw new IllegalArgumentException("Duplicate class: " + entry.getName());
            }
            Map<String, ClassNode> classes = new HashMap<>();
            for (var group : groups.entrySet()) {
                MethodId id = group.getKey(); ClassNode node = classes.get(id.owner());
                if (node == null) {
                    ZipEntry entry = entries.get(id.owner() + ".class");
                    if (entry == null) throw new IllegalArgumentException("Missing class: " + id.owner());
                    node = new ClassNode();
                    try (var in = jar.getInputStream(entry)) { new ClassReader(in).accept(node, ClassReader.SKIP_DEBUG | ClassReader.SKIP_FRAMES); }
                    if (!id.owner().equals(node.name)) throw new IllegalArgumentException("Class name mismatch: " + id.owner());
                    classes.put(id.owner(), node);
                }
                List<MethodNode> methods = node.methods.stream().filter(m -> m.name.equals(id.name()) && m.desc.equals(id.desc())).toList();
                if (methods.size() != 1) throw new IllegalArgumentException("Missing or duplicate method: " + id);
                MethodNode method = methods.get(0); List<AbstractInsnNode> real = new ArrayList<>();
                Map<AbstractInsnNode, Integer> indices = new IdentityHashMap<>(), ordinals = new IdentityHashMap<>();
                for (int i = 0; i < method.instructions.size(); i++) {
                    AbstractInsnNode insn = method.instructions.get(i); indices.put(insn, i);
                    if (insn.getOpcode() >= 0) { ordinals.put(insn, real.size()); real.add(insn); }
                }
                for (Request request : group.getValue()) {
                    int i = request.ordinal();
                    if (i >= real.size() || !(real.get(i) instanceof LdcInsnNode ldc)
                            || !(ldc.cst instanceof String text) || !text.equals(request.text()))
                        throw new IllegalArgumentException("String LDC mismatch: " + request.key());
                }
                Graph graph = new Graph(method.instructions.size());
                Frame<SourceValue>[] frames = graph.analyze(id.owner(), method);
                for (Request request : group.getValue())
                    out.append(request.key()).append('\t').append(request.ordinal()).append('\t')
                            .append(trace(method, request.ordinal(), real, graph, frames, indices, ordinals)).append('\n');
            }
        }
        System.out.write(out.toString().getBytes(StandardCharsets.UTF_8));
        if (System.out.checkError()) throw new IOException("Failed to write store evidence");
    }
}
