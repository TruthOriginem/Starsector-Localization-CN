package org.fossic.starsector.preprocessing;

import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.util.*;
import java.util.zip.*;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import static org.objectweb.asm.Opcodes.INVOKESTATIC;

/** Test-only RC8 replay. A write must reproduce the sealed shadow before any exception is made. */
public final class ReplayRc8Keyboard {
    private ReplayRc8Keyboard() {}

    private static final String JAR = "starfarer_obf.jar";
    private static final String LONG = "Oo" + "O".repeat(254);
    private static final String TITLE = "com/fs/starfarer/title/" + LONG + "/";
    private static final String PANEL = TITLE + "C";
    private static final String MANAGER = TITLE + LONG;
    private static final String NAMES = TITLE + "oOOO";
    private static final String BINDING = "(L" + MANAGER + "$Oo;)";
    private static final String STRING = "Ljava/lang/String;";
    private static final String NONE = "<none>";
    private static final String LABEL = "<未指定>";
    private record Site(String owner, String name, String descriptor, int ordinal) {}
    private record Write(String id, String source, String draft) {}
    private static final Map<Site, String> SENTINELS = Map.of(
            new Site(PANEL, "getName", BINDING + STRING, 2), "003828",
            new Site(MANAGER, "o00000", BINDING + STRING, 7), "003865",
            new Site(MANAGER, "Ô00000", "(L" + MANAGER + "$oo;)" + STRING, 15), "003866",
            new Site(NAMES, "Ò00000", "(I)" + STRING, 13), "004003",
            new Site(NAMES, "Ò00000", "(I)" + STRING, 23), "004004");
    private static final Site FLASH = new Site(PANEL, "startFlashing", BINDING + "V", 24);
    private static final Set<String> CHANGED = changedEntries();

    private static Set<String> changedEntries() {
        var entries = new HashSet<>(Set.of(PANEL + ".class", MANAGER + ".class", NAMES + ".class"));
        for (String owner : Rc8KeyboardTutorial.OWNERS) entries.add(owner + ".class");
        check(entries.size() == 6, "RC8 keyboard owner drift");
        return Set.copyOf(entries);
    }

    private static void check(boolean ok, String message) {
        if (!ok) throw new IllegalArgumentException(message);
    }

    private static String decode(String value) throws IOException {
        return StandardCharsets.UTF_8.newDecoder().decode(ByteBuffer.wrap(Base64.getDecoder().decode(value))).toString();
    }

    private static Map<Site, Write> plan(Path path) throws IOException {
        var writes = new HashMap<Site, Write>();
        var ids = new HashSet<String>();
        for (String line : Files.readAllLines(path, StandardCharsets.UTF_8)) {
            var f = line.split("\t", -1);
            check(f.length == 7 && f[0].matches("starfarer_obf\\.jar#[0-9]{6}") && f[4].matches("0|[1-9][0-9]*"),
                    "invalid RC8 request");
            var site = new Site(f[1], f[2], f[3], Integer.parseInt(f[4]));
            var write = new Write(f[0].substring(JAR.length() + 1), decode(f[5]), decode(f[6]));
            int id = Integer.parseInt(write.id());
            check(id > 0 && id <= 5050 && ids.add(write.id()) && writes.putIfAbsent(site, write) == null
                    && !write.source().isEmpty() && !write.source().equals(write.draft()), "bad RC8 write " + f[0]);
        }
        check(writes.size() == 5050, "incomplete historical RC8 snapshot");
        SENTINELS.forEach((site, id) -> check(new Write(id, NONE, LABEL).equals(writes.get(site)), "sentinel drift " + id));
        check(new Write("003829", "<press a key>", "<按一个键来指定按键>").equals(writes.get(FLASH)), "prompt drift");
        return writes;
    }

    private static ClassNode parse(byte[] bytes) {
        var node = new ClassNode();
        new ClassReader(bytes).accept(node, 0);
        return node;
    }

    private static byte[] emit(ClassNode node, ClassWriter out) {
        node.accept(out);
        return out.toByteArray();
    }

    private static Map<Site, LdcInsnNode> literals(ClassNode node) {
        var result = new LinkedHashMap<Site, LdcInsnNode>();
        for (var method : node.methods) {
            int ordinal = 0;
            for (var op : method.instructions) {
                if (op.getOpcode() < 0) continue;
                if (op instanceof LdcInsnNode ldc && ldc.cst instanceof String) {
                    var site = new Site(node.name, method.name, method.desc, ordinal);
                    check(result.put(site, ldc) == null, "ambiguous site " + site);
                }
                ordinal++;
            }
        }
        return result;
    }

    private static boolean internal(Site site) {
        return SENTINELS.containsKey(site) && !site.owner().equals(PANEL);
    }

    private static byte[] replay(String name, byte[] input, byte[] reference, Map<Site, Write> remaining) {
        if (!name.endsWith(".class")) {
            check(Arrays.equals(input, reference), "historical resource drift: " + name);
            return input;
        }
        var node = parse(input);
        check(name.equals(node.name + ".class"), "class identity mismatch: " + name);
        var loads = literals(node);
        boolean edited = false;
        for (var entry : loads.entrySet()) {
            var site = entry.getKey();
            var ldc = entry.getValue();
            check(NONE.equals(ldc.cst) == SENTINELS.containsKey(site), "unexpected sentinel: " + site);
            var write = remaining.remove(site);
            if (write == null) continue;
            check(ldc.cst.equals(write.source()), "source drift " + write.id());
            ldc.cst = write.draft();
            edited = true;
        }
        // Always rebuild from the pinned post-patch input. Never copy a class from the translated reference.
        byte[] historical = edited ? emit(node, new ClassWriter(new ClassReader(input), 0)) : input;
        check(Arrays.equals(historical, reference), "cannot reproduce sealed RC8 entry: " + name);
        if (!CHANGED.contains(name)) return historical;
        loads.forEach((site, ldc) -> { if (internal(site)) ldc.cst = NONE; });
        if (node.name.equals(PANEL)) Rc8KeyboardDisplay.apply(node);
        if (Rc8KeyboardTutorial.OWNERS.contains(node.name)) Rc8KeyboardTutorial.apply(node);
        return emit(node, new ClassWriter(new ClassReader(input), 0));
    }

    private static Set<String> names(ZipFile zip) {
        var names = new LinkedHashSet<String>();
        zip.stream().forEach(entry -> check(names.add(entry.getName()), "duplicate entry: " + entry.getName()));
        return names;
    }

    private static byte[] read(ZipFile zip, String name) throws IOException {
        try (var in = zip.getInputStream(zip.getEntry(name))) { return in.readAllBytes(); }
    }

    // The display transforms check their own call sites. Nothing else may start
    // consuming the raw marker outside the two null-returning accessors.
    private static int checkCallers(ClassNode node) {
        int count = 0;
        for (var method : node.methods) {
            int ordinal = -1;
            for (var insn : method.instructions) {
                if (insn.getOpcode() < 0) continue;
                ordinal++;
                if (!(insn instanceof MethodInsnNode call)) continue;
                if (call.owner.equals(NAMES) && call.name.equals("Ò00000") && call.desc.equals("(I)" + STRING)) {
                    check(node.name.equals(PANEL) && method.name.equals("getName") && method.desc.equals(BINDING + STRING)
                            && ordinal == 49 && call.getOpcode() == INVOKESTATIC, "unexpected key name consumer");
                    count++;
                }
                if (!call.owner.equals(PANEL) || !call.name.equals("getName") || !call.desc.equals(BINDING + STRING)) continue;
                var marker = new Site(node.name, method.name, method.desc, ordinal + 2);
                check(call.getOpcode() == INVOKESTATIC && (node.name.equals(PANEL)
                        || Rc8KeyboardTutorial.OWNERS.contains(node.name)
                        || (node.name.equals(MANAGER) && SENTINELS.containsKey(marker))), "unexpected binding consumer");
                count++;
            }
        }
        return count;
    }

    private static void verify(ZipFile stock, ZipFile reference, ZipFile candidate, Map<Site, Write> writes)
            throws IOException {
        var changed = new HashSet<String>();
        var entries = names(stock);
        check(names(candidate).equals(entries), "candidate entry set drift");
        int count = 0, translated = 0, calls = 0, tutorialLabels = 0;
        for (String name : entries) {
            byte[] output = read(candidate, name);
            if (!Arrays.equals(output, read(reference, name))) changed.add(name);
            if (!name.endsWith(".class")) continue;
            var before = parse(read(stock, name));
            calls += checkCallers(before);
            var after = parse(output);
            if (name.equals(PANEL + ".class")) Rc8KeyboardDisplay.undo(after);
            if (Rc8KeyboardTutorial.OWNERS.contains(after.name)) {
                for (var method : after.methods) {
                    for (var op : method.instructions) {
                        if (op instanceof MethodInsnNode call && call.owner.equals(after.name)
                                && call.name.equals(Rc8KeyboardDisplay.HELPER)) tutorialLabels++;
                    }
                }
                Rc8KeyboardTutorial.undo(after);
            }
            var source = literals(before);
            var actual = literals(after);
            check(source.keySet().equals(actual.keySet()), "load set drift " + name);
            count += source.size();
            boolean touched = false;
            for (var entry : actual.entrySet()) {
                Site site = entry.getKey();
                var original = source.get(site).cst;
                var write = writes.get(site);
                var expected = original;
                if (write != null && !internal(site)) {
                    expected = write.draft();
                    translated++;
                    touched = true;
                }
                check(expected.equals(entry.getValue().cst), "unexpected candidate literal " + site);
                entry.getValue().cst = original;
            }
            if (touched || CHANGED.contains(name)) {
                BytecodeVerifier.verify(output);
                check(Arrays.equals(emit(before, new ClassWriter(0)), emit(after, new ClassWriter(0))),
                        "non-translation drift " + name);
            }
        }
        check(calls == 67 && tutorialLabels == 21 && changed.equals(CHANGED)
                && count == 20590 && translated == 5046, "RC8 delta drift");
    }

    public static void main(String[] args) throws IOException {
        check(args.length == 4, "usage: patched.jar sealed-shadow.jar resolved.tsv output.jar");
        var input = Path.of(args[0]).toRealPath();
        var reference = Path.of(args[1]).toRealPath();
        var parent = Path.of(args[3]).toAbsolutePath().getParent().toRealPath();
        var temp = Path.of(System.getProperty("java.io.tmpdir")).toRealPath();
        var output = parent.resolve(JAR);
        check(input.getFileName().toString().equals(JAR) && input.getParent().getFileName().toString().equals("patched")
                && reference.getFileName().toString().equals(JAR) && Path.of(args[3]).getFileName().toString().equals(JAR)
                && parent.startsWith(temp) && !parent.equals(temp) && !Files.exists(output, LinkOption.NOFOLLOW_LINKS),
                "use isolated RC8 input and a new temporary output");
        var writes = plan(Path.of(args[2]));
        var remaining = new HashMap<>(writes);
        var stage = Files.createTempFile(parent, "keyboard-", ".tmp");
        try (var stock = new ZipFile(input.toFile()); var sealed = new ZipFile(reference.toFile())) {
            var entries = names(stock);
            check(entries.equals(names(sealed)), "historical entry set drift");
            try (var zip = new ZipOutputStream(Files.newOutputStream(stage))) {
                for (String name : entries) {
                    var entry = new ZipEntry(name);
                    entry.setTime(stock.getEntry(name).getTime());
                    zip.putNextEntry(entry);
                    zip.write(replay(name, read(stock, name), read(sealed, name), remaining));
                    zip.closeEntry();
                }
            }
            check(remaining.isEmpty(), "missing historical site");
            try (var observed = new ZipFile(stage.toFile())) { verify(stock, sealed, observed, writes); }
            Files.move(stage, output);
        } finally {
            Files.deleteIfExists(stage);
        }
        System.out.println("PASS RC8 keyboard: loads=20590 translated=5046 retained=4 changedClasses=6");
    }
}
