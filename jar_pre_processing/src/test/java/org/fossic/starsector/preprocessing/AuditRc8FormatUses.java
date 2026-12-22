package org.fossic.starsector.preprocessing;

import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Base64;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodNode;

/** Read back translated string literals and report their intraprocedural uses. */
public final class AuditRc8FormatUses {
    private record MethodId(String owner, String name, String descriptor) {}
    private record Site(MethodId method, int ordinal) {}
    private record Request(String key, int ordinal, String translation) {}

    private AuditRc8FormatUses() {}

    public static void main(String[] args) throws Exception {
        boolean tooltip = args.length == 3 && args[2].equals("--tooltip-arguments");
        boolean percent = args.length == 3 && args[2].equals("--percent-prefix");
        if (!tooltip && !percent && args.length != 2) {
            throw new IllegalArgumentException("Usage: AuditRc8FormatUses <jar> <six-column TSV> [--tooltip-arguments|--percent-prefix]");
        }
        String jarName = Path.of(args[0]).getFileName().toString();
        Map<MethodId, List<Request>> groups = new LinkedHashMap<>();
        Set<String> keys = new HashSet<>();
        Set<Site> sites = new HashSet<>();
        int lineNumber = 0;
        for (String line : Files.readAllLines(Path.of(args[1]), StandardCharsets.UTF_8)) {
            lineNumber++;
            String[] f = line.split("\t", -1);
            if (f.length != 6 || !f[0].matches("[^/\\\\:#\\s*?\"<>|]+\\.jar#[0-9]{6}")
                    || !f[0].startsWith(jarName + "#") || !keys.add(f[0])
                    || f[1].isEmpty() || f[1].endsWith(".class") || f[2].isEmpty() || f[3].isEmpty()
                    || !f[4].matches("0|[1-9][0-9]{0,9}")) {
                throw new IllegalArgumentException("Invalid request at line " + lineNumber);
            }
            int ordinal = Integer.parseInt(f[4]);
            var method = new MethodId(f[1], f[2], f[3]);
            if (!sites.add(new Site(method, ordinal))) {
                throw new IllegalArgumentException("Duplicate site at line " + lineNumber);
            }
            byte[] bytes = Base64.getDecoder().decode(f[5]);
            String translation = StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT).onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(bytes)).toString();
            groups.computeIfAbsent(method, ignored -> new ArrayList<>())
                    .add(new Request(f[0], ordinal, translation));
        }
        if (keys.isEmpty()) {
            throw new IllegalArgumentException("Empty request");
        }
        StringBuilder output = new StringBuilder(tooltip ? Rc8TooltipArguments.HEADER
                : percent ? Rc8PercentPrefix.HEADER
                : "key\tldc\tfrom\tuse\toperand\tconsumer\tforward_to\tmerged\n");
        try (var jar = new ZipFile(args[0])) {
            Map<String, ZipEntry> entries = new LinkedHashMap<>();
            var enumeration = jar.entries();
            while (enumeration.hasMoreElements()) {
                var entry = enumeration.nextElement();
                if (entry.getName().endsWith(".class") && entries.putIfAbsent(entry.getName(), entry) != null) {
                    throw new IllegalArgumentException("Duplicate class: " + entry.getName());
                }
            }
            Map<String, ClassNode> classes = new LinkedHashMap<>();
            for (var group : groups.entrySet()) {
                var id = group.getKey();
                var node = classes.get(id.owner());
                if (node == null) {
                    var entry = entries.get(id.owner() + ".class");
                    if (entry == null) throw new IllegalArgumentException("Missing class: " + id.owner());
                    node = new ClassNode();
                    try (var in = jar.getInputStream(entry)) {
                        new ClassReader(in).accept(node, ClassReader.SKIP_DEBUG | ClassReader.SKIP_FRAMES);
                    }
                    if (!id.owner().equals(node.name)) throw new IllegalArgumentException("Class name mismatch: " + id.owner());
                    classes.put(id.owner(), node);
                }
                List<MethodNode> methods = node.methods.stream()
                        .filter(m -> m.name.equals(id.name()) && m.desc.equals(id.descriptor())).toList();
                if (methods.size() != 1) throw new IllegalArgumentException("Missing or duplicate method: " + id);
                var method = methods.get(0);
                var real = new ArrayList<AbstractInsnNode>();
                for (var insn : method.instructions) if (insn.getOpcode() >= 0) real.add(insn);
                var requested = new LinkedHashSet<Integer>();
                for (var request : group.getValue()) {
                    int index = request.ordinal();
                    if (index >= real.size() || !(real.get(index) instanceof LdcInsnNode ldc)
                            || !(ldc.cst instanceof String text) || !text.equals(request.translation())) {
                        throw new IllegalArgumentException("String LDC mismatch: " + request.key());
                    }
                    requested.add(index);
                }
                var traced = LiteralUseEvidence.analyze(id.owner(), method, requested);
                var inspector = tooltip ? new Rc8TooltipArguments(id.owner(), method, real) : null;
                for (var request : group.getValue()) {
                    var edges = traced.get(request.ordinal());
                    if (percent) {
                        output.append(request.key()).append('\t').append(request.ordinal()).append('\t')
                                .append(Rc8PercentPrefix.inspect(real, request.ordinal(), edges)).append('\n');
                        continue;
                    }
                    if (inspector != null) {
                        output.append(request.key()).append('\t').append(request.ordinal()).append('\t')
                                .append(inspector.inspect(request.ordinal(), edges)).append('\n');
                        continue;
                    }
                    if (edges.isEmpty()) {
                        output.append(request.key()).append('\t').append(request.ordinal()).append("\t\t\t\tunknown\t\t\n");
                    }
                    for (var edge : edges) {
                        output.append(request.key()).append('\t').append(request.ordinal()).append('\t')
                                .append(edge.from()).append('\t').append(edge.instruction()).append('\t')
                                .append(edge.operand()).append('\t').append(edge.consumer()).append('\t');
                        if (edge.forwardTo() != null) output.append(edge.forwardTo());
                        output.append('\t').append(edge.merged()).append('\n');
                    }
                }
            }
        }
        System.out.write(output.toString().getBytes(StandardCharsets.UTF_8));
        if (System.out.checkError()) throw new IOException("Failed to write use evidence");
    }
}
