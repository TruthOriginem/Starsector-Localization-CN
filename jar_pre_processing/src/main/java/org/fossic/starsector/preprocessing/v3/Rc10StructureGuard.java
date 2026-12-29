package org.fossic.starsector.preprocessing.v3;

import static org.objectweb.asm.Opcodes.*;

import java.io.IOException;
import java.io.PrintStream;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.IdentityHashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeSet;
import java.util.zip.ZipFile;
import org.fossic.starsector.preprocessing.JarWorkspace;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.tree.*;

/**
 * Independent, read-only RC10 stock-core vs release audit. Does not load or execute game classes.
 * This is a ceiling, not a required patch list. Site authorization, literal values, verifier frames
 * and reference stock identity remain the responsibility of the existing build checks.
 */
public final class Rc10StructureGuard {
    private final PrintStream report;
    private final List<String> errors = new ArrayList<>();
    private int bodies, helpers;

    Rc10StructureGuard(PrintStream report) {
        this.report = report;
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 2) throw new IllegalArgumentException("usage: Rc10StructureGuard stock-core release-dir");
        verify(Path.of(args[0]), Path.of(args[1]));
    }

    public static void verify(Path stock, Path release) throws IOException {
        var guard = new Rc10StructureGuard(System.out);
        for (String jar : JarWorkspace.allJars()) {
            try (var original = new ZipFile(stock.resolve(jar).toFile());
                    var candidate = new ZipFile(release.resolve(jar).toFile())) {
                for (String name : guard.sharedClasses(jar, classes(original), classes(candidate))) {
                    try (var left = original.getInputStream(original.getEntry(name));
                            var right = candidate.getInputStream(candidate.getEntry(name))) {
                        guard.compare(jar, name, left.readAllBytes(), right.readAllBytes());
                    }
                }
            }
        }
        guard.finish();
    }

    Set<String> sharedClasses(String jar, Set<String> original, Set<String> candidate) {
        for (String name : original) if (!candidate.contains(name)) reject("deleted class: " + jar + ":" + name);
        for (String name : candidate) if (!original.contains(name)) reject("added class: " + jar + ":" + name);
        var shared = new TreeSet<>(original);
        shared.retainAll(candidate);
        return shared;
    }

    private static Set<String> classes(ZipFile file) {
        var names = new TreeSet<String>();
        file.stream().map(e -> e.getName()).filter(n -> n.endsWith(".class")).forEach(n -> {
            if (!names.add(n)) throw new IllegalStateException("duplicate class: " + file.getName() + ":" + n);
        });
        if (names.isEmpty()) throw new IllegalStateException("no classes: " + file.getName());
        return names;
    }

    private void reject(String error) {
        errors.add(error);
        report.println("REJECT\t" + error);
    }

    void finish() {
        report.printf("RC10 structural changes: old methods=%d helpers=%d violations=%d%n",
                bodies, helpers, errors.size());
        if (!errors.isEmpty()) throw new IllegalStateException("RC10 structure violations: " + errors.size()
                + "; first: " + errors.get(0));
    }

    void compare(String jar, String entry, byte[] original, byte[] candidate) {
        if (Arrays.equals(original, candidate)) return;
        var left = read(original);
        var right = read(candidate);
        int previousErrors = errors.size();
        var owner = jar + "\t" + left.name;
        var old = methods(left);
        var current = methods(right);
        if (!entry.equals(left.name + ".class") || !Arrays.equals(header(left), header(right))) {
            reject("class contract or fields: " + owner);
        }
        var names = new HashSet<String>();
        var calledHelpers = new HashSet<String>();
        for (var method : old.values()) {
            names.add(method.name);
            String id = method.name + method.desc;
            var replacement = current.remove(id);
            if (replacement == null) {
                reject("deleted method: " + owner + "\t" + id);
            } else if (method.access != replacement.access || !Objects.equals(method.signature, replacement.signature)
                    || !method.exceptions.equals(replacement.exceptions)) {
                reject("method contract: " + owner + "\t" + id);
            } else {
                checkMethod(jar, left.name, method, replacement, calledHelpers);
            }
        }
        for (var extra : current.values()) {
            if (extra.name.startsWith("<") || !names.add(extra.name)
                    || extra.access != (ACC_PRIVATE | ACC_STATIC | ACC_SYNTHETIC)) {
                reject("forbidden new method: " + owner + "\t" + extra.name + extra.desc);
            } else {
                checkMethod(jar, left.name, null, extra, calledHelpers);
            }
        }
        if (errors.size() != previousErrors) return;
        // Reviewed helpers form an acyclic, class-local call graph. A patch may be absent as a
        // whole, but never leave a dangling call or carry an unused helper (including wrappers).
        for (String id : calledHelpers) {
            if (!current.containsKey(id)) reject("missing helper: " + owner + "\t" + id);
        }
        for (String id : current.keySet()) {
            if (!calledHelpers.contains(id)) reject("unused helper: " + owner + "\t" + id);
        }
    }

    private static ClassNode read(byte[] bytes) {
        var node = new ClassNode();
        new ClassReader(bytes).accept(node, ClassReader.SKIP_DEBUG | ClassReader.SKIP_FRAMES);
        return node;
    }

    private static Map<String, MethodNode> methods(ClassNode node) {
        var methods = new LinkedHashMap<String, MethodNode>();
        for (var method : node.methods) {
            String key = method.name + method.desc;
            if (methods.put(key, method) != null) throw new IllegalStateException("duplicate method: " + node.name + "." + key);
        }
        return methods;
    }

    // Both trees are private to this comparison. Keep inheritance, generic signatures, field order,
    // ConstantValue, annotations, nests and all other class/field metadata seen by ASM.
    private static byte[] header(ClassNode node) {
        node.methods.clear();
        var writer = new ClassWriter(0);
        node.accept(writer);
        return writer.toByteArray();
    }

    private void checkMethod(String jar, String owner, MethodNode old, MethodNode current, Set<String> calledHelpers) {
        var before = old == null ? new byte[0] : normalized(old);
        var after = normalized(current);
        if (Arrays.equals(before, after)) return;
        var key = jar + "\t" + owner + "\t" + current.name + current.desc;
        var rule = Rc10StructureAllowlist.RULES.get(key);
        if (old == null) helpers++;
        else bodies++;
        var a = Flow.of(old);
        var b = Flow.of(current);
        var row = (old == null ? "helper" : "body") + "\t" + key + "\t" + a.counts() + "\t" + b.counts()
                + "\t" + fingerprint(before, after);
        report.println(row);
        changes("calls", a.calls, b.calls);
        changes("branches", a.branches, b.branches);
        if (current.name.equals("<clinit>") || rule == null || !rule.row().equals(row)) {
            reject("unapproved method shape: " + key);
            return;
        }
        for (var insn : current.instructions) {
            if (insn instanceof MethodInsnNode call && call.getOpcode() == INVOKESTATIC && owner.equals(call.owner)) {
                String id = call.name + call.desc;
                var target = Rc10StructureAllowlist.RULES.get(jar + "\t" + owner + "\t" + id);
                if (target != null && target.helper()) calledHelpers.add(id);
            }
        }
    }

    // Canonicalize each method in its own constant pool. Preserve handles, invokedynamic/condy,
    // class literals, switch keys/targets, handlers and all operands except typed literal loads.
    private static byte[] normalized(MethodNode method) {
        method.maxStack = method.maxLocals = 0;
        for (var n : method.instructions.toArray()) {
            int op = n.getOpcode();
            if (n instanceof LdcInsnNode literal) {
                if (literal.cst instanceof String) literal.cst = "";
                else if (literal.cst instanceof Integer) op = ICONST_0;
                else if (literal.cst instanceof Long) op = LCONST_0;
                else if (literal.cst instanceof Float) op = FCONST_0;
                else if (literal.cst instanceof Double) op = DCONST_0;
            }
            if ((op >= ICONST_M1 && op <= ICONST_5) || op == BIPUSH || op == SIPUSH) op = ICONST_0;
            if (op == LCONST_1) op = LCONST_0;
            if (op == DCONST_1) op = DCONST_0;
            if (op == FCONST_1 || op == FCONST_2) op = FCONST_0;
            if (op != n.getOpcode()) method.instructions.set(n, new InsnNode(op));
        }
        var writer = new ClassWriter(0);
        writer.visit(V17, ACC_PUBLIC, "Shape", null, "java/lang/Object", null);
        method.accept(writer);
        return writer.toByteArray();
    }

    // Counts and names alone would accept swapped calls or redirected jumps inside an exception.
    // Pin the two normalized bodies, never a release Jar or a translation-dependent checksum.
    private static String fingerprint(byte[] before, byte[] after) {
        try {
            var digest = MessageDigest.getInstance("SHA-256");
            digest.update(before);
            return HexFormat.of().formatHex(digest.digest(after));
        } catch (NoSuchAlgorithmException impossible) {
            throw new AssertionError(impossible);
        }
    }

    // Branch coordinates are zero-based executable instruction ordinals. Moving a target can
    // reflect an insertion before it; equal counts alone do not prove control-flow equivalence.
    private record Flow(int size, List<String> calls, List<String> branches) {
        String counts() {
            return size + "/" + calls.size() + "/" + branches.size();
        }

        static Flow of(MethodNode method) {
            if (method == null) return new Flow(0, List.of(), List.of());
            var labels = new IdentityHashMap<LabelNode, Integer>();
            int i = 0;
            for (var n : method.instructions) {
                if (n instanceof LabelNode label) labels.put(label, i);
                if (n.getOpcode() >= 0) i++;
            }
            var calls = new ArrayList<String>();
            var branches = new ArrayList<String>();
            int at = 0;
            for (var n : method.instructions) {
                int op = n.getOpcode();
                if (op < 0) continue;
                if (n instanceof MethodInsnNode m) calls.add(op + ":" + m.owner + "." + m.name + m.desc + (m.itf ? ":itf" : ""));
                if (n instanceof InvokeDynamicInsnNode d) calls.add("indy:" + d.name + d.desc + ":" + d.bsm + Arrays.toString(d.bsmArgs));
                if (n instanceof JumpInsnNode j) branches.add(at + ":" + op + "->" + labels.get(j.label));
                if (n instanceof TableSwitchInsnNode t) branches.add(at + ":table:" + t.min + ".." + t.max + "->"
                        + t.labels.stream().map(labels::get).toList() + "/" + labels.get(t.dflt));
                if (n instanceof LookupSwitchInsnNode l) branches.add(at + ":lookup:" + l.keys + "->"
                        + l.labels.stream().map(labels::get).toList() + "/" + labels.get(l.dflt));
                at++;
            }
            for (var t : method.tryCatchBlocks) branches.add("catch:" + t.type + ":" + labels.get(t.start) + ".."
                    + labels.get(t.end) + "->" + labels.get(t.handler));
            return new Flow(i, calls, branches);
        }
    }

    private void changes(String kind, List<String> before, List<String> after) {
        if (before.equals(after)) return;
        int first = 0, endA = before.size(), endB = after.size();
        while (first < endA && first < endB && before.get(first).equals(after.get(first))) first++;
        while (endA > first && endB > first && before.get(endA - 1).equals(after.get(endB - 1))) {
            endA--;
            endB--;
        }
        report.println(kind + "\t" + first + "\t" + before.subList(first, endA) + "\t" + after.subList(first, endB));
    }
}
