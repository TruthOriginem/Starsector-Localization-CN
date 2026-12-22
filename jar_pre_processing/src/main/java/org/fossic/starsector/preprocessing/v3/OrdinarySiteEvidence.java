package org.fossic.starsector.preprocessing.v3;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Base64;
import java.util.IdentityHashMap;
import java.util.List;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodNode;

/** Same-version evidence only: an equal-looking replacement node does not retain a binding. */
final class OrdinarySiteEvidence {
    private OrdinarySiteEvidence() {}

    record Before(MethodNode method, LdcInsnNode node, int ordinal, String source) {}

    record Row(String jar, String intermediary, String owner, String method, String descriptor,
               int before, int after, String source) {
        String tsv() {
            return String.join("\t", jar, intermediary, owner, method, descriptor, String.valueOf(before),
                    String.valueOf(after), Base64.getEncoder().encodeToString(source.getBytes(StandardCharsets.UTF_8)));
        }
    }

    static List<Before> capture(ClassNode owner) {
        var sites = new ArrayList<Before>();
        for (var method : owner.methods) {
            var code = DisplayShadowMain.ops(method);
            for (int i = 0; i < code.size(); i++) {
                if (code.get(i) instanceof LdcInsnNode ldc && ldc.cst instanceof String text) {
                    sites.add(new Before(method, ldc, i, text));
                }
            }
        }
        return sites;
    }

    static List<Row> rebind(String jar, String intermediary, ClassNode owner, List<Before> sites) {
        var indices = new IdentityHashMap<MethodNode, IdentityHashMap<AbstractInsnNode, Integer>>();
        for (var method : owner.methods) {
            var positions = new IdentityHashMap<AbstractInsnNode, Integer>();
            var code = DisplayShadowMain.ops(method);
            for (int i = 0; i < code.size(); i++) positions.put(code.get(i), i);
            indices.put(method, positions);
        }
        var rows = new ArrayList<Row>();
        for (var site : sites) {
            var positions = indices.get(site.method());
            int dest = positions != null && site.source().equals(site.node().cst)
                    ? positions.getOrDefault(site.node(), -1) : -1;
            rows.add(new Row(jar, intermediary, owner.name, site.method().name, site.method().desc,
                    site.ordinal(), dest, site.source()));
        }
        return rows;
    }

    static void write(Path output, List<Row> sites) throws IOException {
        var lines = new ArrayList<String>();
        lines.add("jar\tintermediary_class\tsource_class\tsource_method\tsource_descriptor\tbefore\tafter\tsource_b64");
        sites.stream().map(Row::tsv).forEach(lines::add);
        Files.writeString(output, String.join("\n", lines) + "\n", StandardCharsets.UTF_8);
    }
}
