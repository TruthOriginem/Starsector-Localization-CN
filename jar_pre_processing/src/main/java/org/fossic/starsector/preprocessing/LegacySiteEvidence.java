package org.fossic.starsector.preprocessing;

import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassVisitor;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.MethodVisitor;
import org.objectweb.asm.Opcodes;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.MethodNode;

/** Read-only evidence for the 0.98 v2 to v3 migration. Not a build or an approval tool. */
public final class LegacySiteEvidence {
    private static final int STRING_TAG = 8;
    private static final int LDC_W = 19;
    private static final int SKIP = ClassReader.SKIP_DEBUG | ClassReader.SKIP_FRAMES;

    private LegacySiteEvidence() {}

    record MethodId(String name, String descriptor) {}
    record StringLoad(MethodId method, int utf8Index, int instruction, int legacyOffset) {}
    record Site(StringLoad load, boolean equivalentMethod) {}
    record Evidence(List<Site> sites, Set<Integer> nonLdc, boolean hasPatchedClass) {}

    /** ASM deliberately exposes the decoded value, not the original constant pool index. */
    private static final class IndexedReader extends ClassReader {
        private final Map<MethodId, Integer> codeStarts = new HashMap<>();
        private final Set<Integer> nonLdc = new TreeSet<>();
        private int instructionOffset;

        IndexedReader(byte[] bytes) {
            super(bytes);
            var chars = new char[getMaxStringLength()];
            int p = header + 8 + 2 * readUnsignedShort(header + 6);
            int fieldCount = readUnsignedShort(p);
            p += 2;
            for (int i = 0; i < fieldCount; i++) {
                p = readMember(p, chars, false);
            }
            int methodCount = readUnsignedShort(p);
            p += 2;
            for (int i = 0; i < methodCount; i++) {
                p = readMember(p, chars, true);
            }
            int classAttributes = readUnsignedShort(p);
            p += 2;
            for (int i = 0; i < classAttributes; i++) {
                String name = readUTF8(p, chars);
                int length = readInt(p + 2);
                p += 6;
                if ("BootstrapMethods".equals(name)) {
                    int b = p + 2;
                    for (int j = 0; j < readUnsignedShort(p); j++) {
                        int argc = readUnsignedShort(b + 2);
                        b += 4;
                        for (int k = 0; k < argc; k++, b += 2) {
                            recordOtherUse(readUnsignedShort(b));
                        }
                    }
                    require(b == p + length, "invalid BootstrapMethods attribute");
                }
                p += length;
            }
            require(p == bytes.length, "invalid class attribute layout");
        }

        private int readMember(int p, char[] chars, boolean method) {
            var id = new MethodId(readUTF8(p + 2, chars), readUTF8(p + 4, chars));
            int attributes = readUnsignedShort(p + 6);
            p += 8;
            for (int i = 0; i < attributes; i++) {
                String attr = readUTF8(p, chars);
                int length = readInt(p + 2);
                p += 6;
                if (method && "Code".equals(attr)) {
                    require(codeStarts.put(id, p + 8) == null, "duplicate code for " + id);
                } else if (!method && "ConstantValue".equals(attr)) {
                    require(length == 2, "invalid ConstantValue attribute");
                    recordOtherUse(readUnsignedShort(p));
                }
                p += length;
            }
            return p;
        }

        private int utf8ForString(int index) {
            int item = getItem(index);
            return item > 0 && readByte(item - 1) == STRING_TAG ? readUnsignedShort(item) : 0;
        }

        private void recordOtherUse(int index) {
            int utf8 = utf8ForString(index);
            if (utf8 != 0) {
                nonLdc.add(utf8);
            }
        }

        @Override
        protected void readBytecodeInstructionOffset(int offset) {
            instructionOffset = offset;
        }

        List<StringLoad> readStringLoads() {
            List<StringLoad> sites = new ArrayList<>();
            accept(new ClassVisitor(Opcodes.ASM9) {
                @Override
                public MethodVisitor visitMethod(int access, String name, String desc,
                        String signature, String[] exceptions) {
                    MethodId id = new MethodId(name, desc);
                    Integer start = codeStarts.get(id);
                    if (start == null) {
                        return null;
                    }
                    // MethodNode provides the ordinal across all executable instructions.
                    return new MethodNode(Opcodes.ASM9, access, name, desc, signature, exceptions) {
                        @Override
                        public void visitLdcInsn(Object value) {
                            int offset = start + instructionOffset;
                            if (value instanceof String) {
                                int opcode = readByte(offset);
                                require(opcode == Opcodes.LDC || opcode == LDC_W,
                                        "string not loaded by ldc: " + id);
                                int cpIndex = opcode == Opcodes.LDC
                                        ? readByte(offset + 1) : readUnsignedShort(offset + 1);
                                int utf8 = utf8ForString(cpIndex);
                                require(utf8 != 0, "ldc does not reference CONSTANT_String: " + id);
                                int ordinal = 0;
                                for (var insn : instructions) {
                                    if (insn.getOpcode() >= 0) {
                                        ordinal++;
                                    }
                                }
                                sites.add(new StringLoad(id, utf8, ordinal, instructionOffset));
                            }
                            super.visitLdcInsn(value);
                        }
                    };
                }
            }, SKIP);
            return sites;
        }
    }

    private static void require(boolean condition, String reason) {
        if (!condition) {
            throw new IllegalArgumentException(reason);
        }
    }

    private static Map<MethodId, MethodNode> methods(ClassReader reader) {
        var node = new ClassNode();
        reader.accept(node, SKIP);
        var methods = new HashMap<MethodId, MethodNode>();
        for (MethodNode method : node.methods) {
            var id = new MethodId(method.name, method.desc);
            require(methods.put(id, method) == null, "duplicate method " + id);
        }
        return methods;
    }

    private static byte[] canonical(MethodNode method) {
        // Re-emission into an empty pool normalizes ldc/ldc_w and pool allocation without
        // ignoring actual operand values, branches, or exception handlers.
        var writer = new ClassWriter(0);
        writer.visit(Opcodes.V17, Opcodes.ACC_PUBLIC, "audit/Method", null, "java/lang/Object", null);
        method.accept(writer);
        writer.visitEnd();
        return writer.toByteArray();
    }

    static Evidence compareClass(byte[] legacy, byte[] patched) {
        var indexed = new IndexedReader(legacy);
        var oldLoads = indexed.readStringLoads();
        var matches = new HashMap<MethodId, Boolean>();
        if (patched != null && !oldLoads.isEmpty()) {
            var before = new ClassReader(patched);
            require(indexed.getClassName().equals(before.getClassName()), "class identity mismatch");
            var oldMethods = methods(indexed);
            var newMethods = methods(before);
            for (var load : oldLoads) {
                matches.computeIfAbsent(load.method(), id -> {
                    var candidate = newMethods.get(id);
                    return candidate != null
                            && Arrays.equals(canonical(oldMethods.get(id)), canonical(candidate));
                });
            }
        }
        return new Evidence(oldLoads.stream()
                .map(load -> new Site(load, Boolean.TRUE.equals(matches.get(load.method()))))
                .toList(), indexed.nonLdc, patched != null);
    }

    private static Set<String> entries(ZipFile zip) {
        var names = new HashSet<String>();
        zip.stream().forEach(entry -> require(names.add(entry.getName()),
                "duplicate entry in " + zip.getName() + ": " + entry.getName()));
        return names;
    }

    static void verifyRebuild(ZipFile rebuilt, ZipFile reference) throws IOException {
        var names = entries(reference);
        require(names.equals(entries(rebuilt)), "rebuilt legacy JAR entry set differs from reference");
        for (String name : new TreeSet<>(names)) {
            require(Arrays.equals(read(rebuilt, rebuilt.getEntry(name)),
                    read(reference, reference.getEntry(name))),
                    "rebuilt legacy JAR differs from reference at " + name);
        }
    }

    private static byte[] read(ZipFile zip, ZipEntry entry) throws IOException {
        try (var in = zip.getInputStream(entry)) {
            return in.readAllBytes();
        }
    }

    private static void appendClass(BufferedWriter out, String name, Evidence e) throws IOException {
        out.write(JsonUtil.quote(name) + ":{\"hasPatchedClass\":" + e.hasPatchedClass()
                + ",\"nonLdcUtf8\":" + e.nonLdc() + ",\"loads\":[");
        String separator = "";
        for (var site : e.sites()) {
            var l = site.load();
            out.write(separator + "{\"utf8Index\":" + l.utf8Index()
                    + ",\"method\":" + JsonUtil.quote(l.method().name())
                    + ",\"descriptor\":" + JsonUtil.quote(l.method().descriptor())
                    + ",\"instruction\":" + l.instruction()
                    + ",\"legacyOffset\":" + l.legacyOffset()
                    + ",\"equivalentMethod\":" + site.equivalentMethod() + "}");
            separator = ",";
        }
        out.write("]}");
    }

    public static void main(String[] args) throws IOException {
        require(args.length == 4,
                "usage: LegacySiteEvidence <patched.jar> <rebuilt-legacy.jar> <reference.jar> <new-evidence.json>");
        var before = Path.of(args[0]).toRealPath();
        var rebuilt = Path.of(args[1]).toRealPath();
        var reference = Path.of(args[2]).toRealPath();
        var output = Path.of(args[3]);
        String jar = reference.getFileName().toString();
        require(!Files.isSameFile(rebuilt, reference) && !Files.isSameFile(before, rebuilt)
                && !Files.isSameFile(before, reference), "supply three distinct JAR inputs");
        require(before.getFileName().toString().equals(jar) && rebuilt.getFileName().toString().equals(jar),
                "JAR names must agree");
        try (var base = new ZipFile(before.toFile()); var rebuild = new ZipFile(rebuilt.toFile());
                var legacy = new ZipFile(reference.toFile())) {
            verifyRebuild(rebuild, legacy);
            entries(base);
            // Stage to an exclusive temp file; no valid-looking partial evidence on rejection.
            Path staging = Files.createTempFile(output.toAbsolutePath().getParent(), "evidence-", ".tmp");
            try {
                try (var out = Files.newBufferedWriter(staging, StandardCharsets.UTF_8,
                        StandardOpenOption.TRUNCATE_EXISTING, StandardOpenOption.WRITE)) {
                    out.write("{\"schema\":1,\"legacyJar\":" + JsonUtil.quote(reference.toString())
                            + ",\"classes\":{\n");
                    String separator = "";
                    for (String name : new TreeSet<>(entries(legacy))) {
                        if (!name.endsWith(".class")) {
                            continue;
                        }
                        var originalClass = base.getEntry(name);
                        var evidence = compareClass(read(legacy, legacy.getEntry(name)),
                                originalClass == null ? null : read(base, originalClass));
                        out.write(separator);
                        appendClass(out, name, evidence);
                        separator = ",\n";
                    }
                    out.write("\n}}\n");
                }
                Files.move(staging, output);
            } finally {
                Files.deleteIfExists(staging);
            }
        }
    }
}
