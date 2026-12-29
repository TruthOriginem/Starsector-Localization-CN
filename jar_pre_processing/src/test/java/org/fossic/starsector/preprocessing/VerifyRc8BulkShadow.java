package org.fossic.starsector.preprocessing;

import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;
import java.util.zip.ZipFile;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.LdcInsnNode;

/** In-memory reproduction of the historical RC8 translation shadow. */
public final class VerifyRc8BulkShadow {
    private VerifyRc8BulkShadow() {}
    private record Site(String owner, String name, String desc, int ordinal) {}
    private record Write(String key, String source, String translation) {}

    private static void check(boolean condition, String message) {
        if (!condition) throw new IllegalArgumentException(message);
    }

    private static String decode(String text) throws IOException {
        return StandardCharsets.UTF_8.newDecoder().decode(ByteBuffer.wrap(Base64.getDecoder().decode(text))).toString();
    }

    private static Map<Site, Write> request(Path path, String jar) throws IOException {
        var writes = new LinkedHashMap<Site, Write>();
        var keys = new HashSet<String>();
        for (String line : Files.readAllLines(path, StandardCharsets.UTF_8)) {
            String[] f = line.split("\t", -1);
            check(f.length == 7 && f[0].matches(java.util.regex.Pattern.quote(jar) + "#[0-9]{6}")
                    && f[4].matches("0|[1-9][0-9]*"), "invalid request line");
            check(!f[1].isEmpty() && !f[2].isEmpty() && !f[3].isEmpty(), "empty physical site");
            var site = new Site(f[1], f[2], f[3], Integer.parseInt(f[4]));
            var write = new Write(f[0], decode(f[5]), decode(f[6]));
            check(keys.add(write.key()) && writes.putIfAbsent(site, write) == null
                    && !write.source().equals(write.translation()), "duplicate or no-op write: " + write.key());
        }
        check(!writes.isEmpty(), "empty request");
        return writes;
    }

    private static ClassNode parse(byte[] bytes) {
        var node = new ClassNode();
        new ClassReader(bytes).accept(node, 0);
        return node;
    }

    private static byte[] emit(ClassNode node, ClassWriter writer) {
        node.accept(writer);
        return writer.toByteArray();
    }

    private static Map<Site, LdcInsnNode> loads(ClassNode node) {
        var result = new LinkedHashMap<Site, LdcInsnNode>();
        for (var method : node.methods) {
            int ordinal = 0;
            for (var op : method.instructions) {
                if (op.getOpcode() < 0) continue;
                if (op instanceof LdcInsnNode ldc && ldc.cst instanceof String) {
                    var site = new Site(node.name, method.name, method.desc, ordinal);
                    check(result.putIfAbsent(site, ldc) == null, "duplicate load: " + site);
                }
                ordinal++;
            }
        }
        return result;
    }

    private static Set<String> names(ZipFile zip) {
        var names = new LinkedHashSet<String>();
        zip.stream().forEach(entry -> check(names.add(entry.getName()), "duplicate entry: " + entry.getName()));
        return names;
    }

    private static byte[] read(ZipFile zip, String name) throws IOException {
        try (var in = zip.getInputStream(zip.getEntry(name))) { return in.readAllBytes(); }
    }

    public static void main(String[] args) throws IOException {
        check(args.length == 3, "usage: patched.jar shadow.jar request.tsv");
        Path input = Path.of(args[0]).toRealPath();
        Path reference = Path.of(args[1]).toRealPath();
        String jar = input.getFileName().toString();
        check(Set.of("starfarer.api.jar", "starfarer_obf.jar").contains(jar)
                && reference.getFileName().toString().equals(jar) && !input.equals(reference), "invalid RC8 jar pair");
        var writes = request(Path.of(args[2]), jar);
        var remaining = new HashMap<>(writes);
        int count = 0;
        try (var stock = new ZipFile(input.toFile()); var shadow = new ZipFile(reference.toFile())) {
            var entries = names(stock);
            check(entries.equals(names(shadow)), "entry set drift");
            for (String name : entries) {
                byte[] before = read(stock, name);
                byte[] expected = read(shadow, name);
                if (!name.endsWith(".class")) {
                    check(Arrays.equals(before, expected), "resource drift: " + name);
                    continue;
                }
                var node = parse(before);
                check(name.equals(node.name + ".class"), "class identity mismatch: " + name);
                var sites = loads(node);
                count += sites.size();
                var applied = new LinkedHashMap<Site, Write>();
                for (var entry : sites.entrySet()) {
                    var write = remaining.remove(entry.getKey());
                    if (write == null) continue;
                    check(write.source().equals(entry.getValue().cst), "source drift: " + write.key());
                    entry.getValue().cst = write.translation();
                    applied.put(entry.getKey(), write);
                }
                byte[] replay = applied.isEmpty() ? before : emit(node, new ClassWriter(new ClassReader(before), 0));
                check(Arrays.equals(replay, expected), "shadow drift: " + name);
                if (applied.isEmpty()) continue;
                var restored = parse(replay);
                var reread = loads(restored);
                check(sites.keySet().equals(reread.keySet()), "load positions drift: " + name);
                for (var entry : applied.entrySet()) {
                    var ldc = reread.get(entry.getKey());
                    check(entry.getValue().translation().equals(ldc.cst), "translation drift: " + entry.getValue().key());
                    ldc.cst = entry.getValue().source();
                }
                check(Arrays.equals(emit(parse(before), new ClassWriter(0)), emit(restored, new ClassWriter(0))),
                        "non-translation drift: " + name);
            }
            check(remaining.isEmpty(), "missing or misplaced writes: " + remaining.keySet().stream().limit(3).toList());
            System.out.printf("PASS RC8 bulk: jar=%s loads=%d sites=%d entries=%d%n", jar, count, writes.size(), entries.size());
        }
    }
}
