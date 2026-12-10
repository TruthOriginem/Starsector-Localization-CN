package org.fossic.starsector.preprocessing.v3;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;
import java.util.zip.ZipOutputStream;
import net.fabricmc.mappingio.MappingReader;
import net.fabricmc.mappingio.tree.MemoryMappingTree;
import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.Opcodes;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodNode;

/** RC9-only display ASM on an already verified ordinary-write overlay. Never distributes to the game. */
public final class SkillShadowMain {
    private static final String API = "starfarer.api.jar";
    private static final String OBF = "starfarer_obf.jar";

    private SkillShadowMain() {}

    public static void main(String[] args) throws Exception {
        require(args.length == 5, "usage: stock-dir ordinary-overlay-dir api.tiny obf.tiny new-temp-output-dir");
        var stock = Path.of(args[0]).toRealPath();
        var input = Path.of(args[1]).toRealPath();
        var destination = Path.of(args[4]).toAbsolutePath().normalize();
        var parent = destination.getParent().toRealPath();
        var temp = Path.of(System.getProperty("java.io.tmpdir")).toRealPath();
        var output = parent.resolve(destination.getFileName());
        require(parent.startsWith(temp) && !parent.equals(temp), "output parent must be in an isolated TEMP directory");
        require(!Files.exists(output, LinkOption.NOFOLLOW_LINKS), "output already exists: " + output);
        require(!stock.equals(input), "stock and ordinary overlay must be distinct");

        var api = ResolvedClass.load(Path.of(args[2]), SkillDisplayPatch.API_OWNER);
        var obf = ResolvedClass.load(Path.of(args[3]), SkillDisplayPatch.OBF_OWNER);
        SkillDisplayPatch.checkStoryConstant(read(input.resolve(API), SkillDisplayPatch.MISC + ".class"));
        var apiBytes = bake(stock.resolve(API), input.resolve(API), api, SkillDisplayPatch::aptitude);
        var obfBytes = bake(stock.resolve(OBF), input.resolve(OBF), obf, SkillDisplayPatch::panel);
        var stage = Files.createTempDirectory(parent, "skills-");
        try {
            rewrite(input.resolve(API), stage.resolve(API), api.entry(), apiBytes);
            rewrite(input.resolve(OBF), stage.resolve(OBF), obf.entry(), obfBytes);
            Files.move(stage, output); // No replacement; publish only after both staged archives are complete.
        } finally {
            if (Files.exists(stage)) {
                Files.deleteIfExists(stage.resolve(API));
                Files.deleteIfExists(stage.resolve(OBF));
                Files.deleteIfExists(stage);
            }
        }
        System.out.println("Skill display ASM verified: " + api.entry() + ", " + obf.entry());
    }

    @FunctionalInterface
    interface Edit {
        void apply(ResolvedClass map, ClassNode before, ClassNode after) throws Exception;
    }

    record ResolvedClass(MemoryMappingTree tree, int mid, String intermediary, String source) {
        static ResolvedClass load(Path path, String name) throws IOException {
            var tree = new MemoryMappingTree();
            MappingReader.read(path, tree);
            require("obf".equals(tree.getSrcNamespace()) && List.of("intermediary").equals(tree.getDstNamespaces()),
                    "unexpected Tiny namespaces: " + path);
            var mid = tree.getNamespaceId("intermediary");
            var owner = tree.getClass(name, mid);
            require(owner != null, "missing intermediary class: " + name);
            return new ResolvedClass(tree, mid, name, owner.getSrcName());
        }

        String entry() { return source + ".class"; }

        MethodNode method(ClassNode node, String name, String descriptor) {
            var owner = tree.getClass(intermediary, mid);
            var member = owner.getMethod(name, descriptor, mid);
            require(member != null && member.getSrcDesc() != null,
                    "missing intermediary method: " + intermediary + "#" + name + descriptor);
            var methods = node.methods.stream().filter(m -> m.name.equals(member.getSrcName())
                    && m.desc.equals(member.getSrcDesc())).toList();
            require(methods.size() == 1, "resolved method missing or ambiguous: " + name + descriptor);
            return methods.get(0);
        }
    }

    private static byte[] bake(Path stock, Path overlay, ResolvedClass map, Edit edit) throws Exception {
        var base = parse(new ClassReader(read(stock, map.entry())));
        var reader = new ClassReader(read(overlay, map.entry()));
        var node = parse(reader);
        require(base.name.equals(map.source()) && node.name.equals(map.source()), "jar class identity mismatch");
        edit.apply(map, base, node);
        var writer = new ClassWriter(reader, 0);
        node.accept(writer);
        var bytes = writer.toByteArray();
        BytecodeVerifier.verify(bytes);
        return bytes;
    }

    static void require(boolean ok, String message) {
        if (!ok) throw new IllegalArgumentException(message);
    }

    static List<AbstractInsnNode> ops(MethodNode method) {
        return Arrays.stream(method.instructions.toArray()).filter(n -> n.getOpcode() >= 0).toList();
    }

    static void requireStockShape(MethodNode stock, MethodNode overlay, int count) {
        require(ops(stock).size() == count && Arrays.equals(shape(stock), shape(overlay)),
                "unexpected RC9 method structure: " + overlay.name + overlay.desc);
    }

    // Only ordinary string LDC values may differ from the stock method. This also compares branches,
    // labels, frames, other constants and invocation operands. The patch checks its own LDC values separately.
    private static byte[] shape(MethodNode source) {
        var writer = new ClassWriter(0);
        writer.visit(Opcodes.V17, Opcodes.ACC_PUBLIC, "MethodShape", null, "java/lang/Object", null);
        var copy = new MethodNode(source.access, source.name, source.desc, source.signature,
                source.exceptions.toArray(String[]::new));
        source.accept(copy);
        for (var insn : copy.instructions) {
            if (insn instanceof LdcInsnNode literal && literal.cst instanceof String) literal.cst = "";
        }
        copy.accept(writer);
        return writer.toByteArray();
    }

    static ClassNode parse(ClassReader reader) {
        var node = new ClassNode();
        reader.accept(node, 0);
        return node;
    }

    private static byte[] read(Path jar, String entry) throws IOException {
        try (var zip = new ZipFile(jar.toFile())) {
            var item = zip.getEntry(entry);
            require(item != null, "missing " + entry + " in " + jar);
            try (var in = zip.getInputStream(item)) { return in.readAllBytes(); }
        }
    }

    private static void rewrite(Path input, Path output, String entry, byte[] bytes) throws IOException {
        try (var zip = new ZipFile(input.toFile()); var out = new ZipOutputStream(Files.newOutputStream(output))) {
            out.setComment(zip.getComment());
            var names = new HashSet<String>();
            for (var it = zip.entries(); it.hasMoreElements();) {
                var old = it.nextElement();
                var name = old.getName();
                require(names.add(name), "duplicate archive entry: " + name);
                var item = new ZipEntry(name);
                if (old.getLastModifiedTime() != null) item.setLastModifiedTime(old.getLastModifiedTime());
                item.setComment(old.getComment());
                out.putNextEntry(item);
                if (Objects.equals(name, entry)) {
                    out.write(bytes);
                } else {
                    try (var in = zip.getInputStream(old)) { in.transferTo(out); }
                }
                out.closeEntry();
            }
            require(names.contains(entry), "edited entry missing: " + entry);
        }
    }
}
