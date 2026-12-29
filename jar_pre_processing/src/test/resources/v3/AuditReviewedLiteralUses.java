package org.fossic.starsector.preprocessing;

import java.nio.ByteBuffer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Base64;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.zip.ZipFile;
import net.fabricmc.mappingio.MappingReader;
import net.fabricmc.mappingio.tree.MappingTree;
import net.fabricmc.mappingio.tree.MemoryMappingTree;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.LdcInsnNode;

/** Offline evidence for reviewed writes; this does not classify their uses. */
public final class AuditReviewedLiteralUses {
    private record Method(String owner, String name, String desc) {}
    private record Request(String key, int ordinal, String translated) {}

    private static String decode(String text) throws Exception {
        byte[] bytes = Base64.getDecoder().decode(text);
        if (!Base64.getEncoder().encodeToString(bytes).equals(text)) {
            throw new IllegalArgumentException("Non-canonical base64");
        }
        return StandardCharsets.UTF_8.newDecoder().onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT).decode(ByteBuffer.wrap(bytes)).toString();
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2 || !Set.of("starfarer.api.jar", "starfarer_obf.jar").contains(args[1])) {
            throw new IllegalArgumentException("Usage: AuditReviewedLiteralUses <formal> <jar filename>");
        }
        Path formal = Path.of(args[0]);
        String jar = args[1];
        var tree = new MemoryMappingTree();
        MappingReader.read(formal.resolve(jar + ".tiny"), tree);
        if (!"obf".equals(tree.getSrcNamespace()) || !tree.getDstNamespaces().equals(List.of("intermediary"))) {
            throw new IllegalArgumentException("Expected Tiny namespaces obf -> intermediary");
        }
        int mid = tree.getNamespaceId("intermediary");
        Map<String, MappingTree.ClassMapping> owners = new HashMap<>();
        for (var owner : tree.getClasses()) {
            String name = owner.getName(mid);
            if (name == null || owners.putIfAbsent(name, owner) != null) {
                throw new IllegalArgumentException("Missing or ambiguous intermediary class: " + name);
            }
            var names = new HashSet<String>();
            for (var method : owner.getMethods()) {
                String target = method.getName(mid) + "\t" + method.getDesc(mid);
                if (method.getName(mid) == null || method.getDesc(mid) == null || !names.add(target)) {
                    throw new IllegalArgumentException("Missing or ambiguous intermediary method: " + name + " " + target);
                }
            }
        }
        var groups = new LinkedHashMap<Method, List<Request>>();
        var keys = new HashSet<String>();
        var sites = new HashSet<String>();
        for (String line : Files.readAllLines(formal.resolve("writes").resolve(jar + ".writes.tsv"), StandardCharsets.UTF_8)) {
            String[] c = line.split("\t", -1);
            if (c.length != 7 || !c[0].matches(java.util.regex.Pattern.quote(jar) + "#[0-9]{6}")
                    || !keys.add(c[0]) || !c[4].matches("0|[1-9][0-9]*")) {
                throw new IllegalArgumentException("Invalid or duplicate write: " + line);
            }
            var owner = owners.get(c[1]);
            if (owner == null) throw new IllegalArgumentException("Missing owner: " + c[1]);
            var methods = owner.getMethods().stream()
                    .filter(m -> c[2].equals(m.getName(mid)) && c[3].equals(m.getDesc(mid))).toList();
            if (methods.size() != 1) throw new IllegalArgumentException("Missing or ambiguous method: " + c[0]);
            var m = methods.get(0);
            var method = new Method(owner.getSrcName(), m.getSrcName(), m.getSrcDesc());
            int ordinal = Integer.parseInt(c[4]);
            if (!sites.add(method + "@" + ordinal)) throw new IllegalArgumentException("Duplicate site: " + c[0]);
            decode(c[5]);
            var request = new Request(c[0], ordinal, decode(c[6]));
            groups.computeIfAbsent(method, ignored -> new ArrayList<>()).add(request);
        }
        if (keys.isEmpty()) throw new IllegalArgumentException("Empty write set");
        StringBuilder output = new StringBuilder("key\towner\tmethod\tdesc\tldc\tfrom\tuse\toperand\tconsumer\tforward_to\tmerged\n");
        try (var zip = new ZipFile(formal.resolve("reviewed").resolve(jar).toFile())) {
            var cache = new HashMap<String, ClassNode>();
            for (var group : groups.entrySet()) {
                Method id = group.getKey();
                ClassNode cn = cache.get(id.owner());
                if (cn == null) {
                    var entry = zip.getEntry(id.owner() + ".class");
                    if (entry == null) throw new IllegalArgumentException("Missing class: " + id.owner());
                    cn = new ClassNode();
                    try (var input = zip.getInputStream(entry)) {
                        new ClassReader(input).accept(cn, ClassReader.SKIP_DEBUG | ClassReader.SKIP_FRAMES);
                    }
                    if (!id.owner().equals(cn.name)) throw new IllegalArgumentException("Wrong class: " + id.owner());
                    cache.put(id.owner(), cn);
                }
                var methods = cn.methods.stream().filter(m -> m.name.equals(id.name()) && m.desc.equals(id.desc())).toList();
                if (methods.size() != 1) throw new IllegalArgumentException("Missing or ambiguous physical method: " + id);
                var method = methods.get(0);
                var ops = java.util.Arrays.stream(method.instructions.toArray()).filter(i -> i.getOpcode() >= 0).toList();
                Set<Integer> positions = new LinkedHashSet<>();
                for (var request : group.getValue()) {
                    int n = request.ordinal();
                    if (n >= ops.size() || !(ops.get(n) instanceof LdcInsnNode ldc) || !request.translated().equals(ldc.cst)) {
                        throw new IllegalArgumentException("Translated LDC mismatch: " + request.key() + " @" + n);
                    }
                    positions.add(n);
                }
                var evidence = LiteralUseEvidence.analyze(id.owner(), method, positions);
                for (var request : group.getValue()) {
                    String prefix = request.key() + "\t" + id.owner() + "\t" + id.name() + "\t" + id.desc() + "\t" + request.ordinal() + "\t";
                    var edges = evidence.get(request.ordinal());
                    if (edges.isEmpty()) output.append(prefix).append("\t\t\tunknown\t\t\n");
                    for (var edge : edges) {
                        output.append(prefix).append(edge.from()).append('\t').append(edge.instruction()).append('\t')
                                .append(edge.operand()).append('\t').append(edge.consumer()).append('\t')
                                .append(edge.forwardTo() == null ? "" : edge.forwardTo()).append('\t')
                                .append(edge.merged()).append('\n');
                    }
                }
            }
        }
        // Windows stdout may use the console code page even with file.encoding=UTF-8.
        System.out.write(output.toString().getBytes(StandardCharsets.UTF_8));
        if (System.out.checkError()) throw new java.io.IOException("Unable to write evidence");
    }
}
