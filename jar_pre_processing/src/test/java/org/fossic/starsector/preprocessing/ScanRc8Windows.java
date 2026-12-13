package org.fossic.starsector.preprocessing;

import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.CharBuffer;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.ArrayList;
import java.util.Base64;
import java.util.HashSet;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;
import java.util.zip.ZipFile;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;

/** Isolated same-version candidate evidence; it does not authorize a translation write. */
public final class ScanRc8Windows {
    private static final int WINDOW = 12;
    private static final String API = "starfarer.api.jar";
    private static final String OBF = "starfarer_obf.jar";
    private static final String API_MARKER = "com/fs/starfarer/api/GameState.class";
    private static final String OBF_MARKER = "com/fs/starfarer/StarfarerLauncher.class";

    private ScanRc8Windows() {}

    private record Signature(String name, String descriptor) {}
    private record Site(String owner, String name, String descriptor, int ordinal) {}

    private static void require(boolean condition, String message) {
        if (!condition) throw new IllegalArgumentException(message);
    }

    // Strict UTF-8 prevents distinct malformed UTF-16 strings collapsing to the same bytes.
    private static String encode(String text) throws IOException {
        var bytes = StandardCharsets.UTF_8.newEncoder().encode(CharBuffer.wrap(text));
        byte[] data = new byte[bytes.remaining()];
        bytes.get(data);
        return Base64.getEncoder().encodeToString(data);
    }

    private static void validColumn(String value) throws IOException {
        require(value.indexOf('\t') < 0 && value.indexOf('\r') < 0 && value.indexOf('\n') < 0,
                "invalid TSV identifier");
        encode(value);
    }

    // Lengths are UTF-16 code units, the same units used by String.substring in Java.
    private static void part(StringBuilder out, String value) {
        out.append(value.length()).append(':').append(value);
    }

    private static void instruction(StringBuilder out, AbstractInsnNode node) {
        out.append(node.getOpcode()).append(';');
        if (node instanceof MethodInsnNode method) {
            out.append('M');
            part(out, method.owner);
            part(out, method.name);
            part(out, method.desc);
            out.append(method.itf ? '1' : '0');
        } else if (node instanceof FieldInsnNode field) {
            out.append('F');
            part(out, field.owner);
            part(out, field.name);
            part(out, field.desc);
        } else {
            out.append('O');
        }
    }

    private static String fingerprint(List<AbstractInsnNode> real, int site) {
        int start = Math.max(0, site - WINDOW);
        int end = Math.min(real.size(), site + WINDOW + 1);
        var result = new StringBuilder("rc8-window-v1;B");
        result.append(site - start).append(';');
        for (int i = start; i < site; i++) instruction(result, real.get(i));
        result.append('A').append(end - site - 1).append(';');
        for (int i = site + 1; i < end; i++) instruction(result, real.get(i));
        return result.toString();
    }

    private static void scanClass(ZipFile jar, String entry, BufferedWriter out, Set<Site> positions)
            throws IOException {
        var node = new ClassNode();
        try (var in = jar.getInputStream(jar.getEntry(entry))) {
            new ClassReader(in).accept(node, ClassReader.SKIP_DEBUG | ClassReader.SKIP_FRAMES);
        }
        require(entry.equals(node.name + ".class"), "class entry/name mismatch: " + entry);
        validColumn(node.name);
        Set<Signature> fields = new HashSet<>();
        node.fields.forEach(field -> require(fields.add(new Signature(field.name, field.desc)),
                "duplicate field signature: " + node.name));
        Set<Signature> methods = new HashSet<>();
        for (var method : node.methods) {
            require(methods.add(new Signature(method.name, method.desc)),
                    "duplicate method signature: " + node.name + "." + method.name + method.desc);
            validColumn(method.name);
            validColumn(method.desc);
            List<AbstractInsnNode> real = new ArrayList<>();
            for (var insn : method.instructions) if (insn.getOpcode() >= 0) real.add(insn);
            for (int i = 0; i < real.size(); i++) {
                if (!(real.get(i) instanceof LdcInsnNode ldc) || !(ldc.cst instanceof String original)) continue;
                var site = new Site(node.name, method.name, method.desc, i);
                require(positions.add(site), "duplicate string position: " + site);
                out.write(node.name + "\t" + method.name + "\t" + method.desc + "\t" + i + "\t"
                        + encode(original) + "\t" + encode(fingerprint(real, i)) + "\n");
            }
        }
    }

    public static void main(String[] args) throws Exception {
        require(args.length == 2, "Usage: ScanRc8Windows <RC8 jar> <new output.tsv>");
        Path input = Path.of(args[0]);
        Path output = Path.of(args[1]);
        String name = input.getFileName().toString();
        require(name.equals(API) || name.equals(OBF), "unexpected RC8 jar name: " + name);
        try (var jar = new ZipFile(input.toFile())) {
            Set<String> entries = new LinkedHashSet<>();
            var all = jar.entries();
            while (all.hasMoreElements()) {
                String entry = all.nextElement().getName();
                require(entries.add(entry), "duplicate jar entry: " + entry);
            }
            require(entries.contains(name.equals(API) ? API_MARKER : OBF_MARKER)
                    && !entries.contains(name.equals(API) ? OBF_MARKER : API_MARKER), "wrong RC8 jar contents");
            boolean complete = false;
            boolean created = false;
            try {
                Files.createFile(output);
                created = true;
                try (var out = Files.newBufferedWriter(output, StandardCharsets.UTF_8,
                        StandardOpenOption.WRITE)) {
                    Set<Site> positions = new HashSet<>();
                    for (String entry : entries) {
                        if (entry.endsWith(".class")) scanClass(jar, entry, out, positions);
                    }
                }
                complete = true;
            } finally {
                if (created && !complete) Files.deleteIfExists(output);
            }
        }
    }
}
