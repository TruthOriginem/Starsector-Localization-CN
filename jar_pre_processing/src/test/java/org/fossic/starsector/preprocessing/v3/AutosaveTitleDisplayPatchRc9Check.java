package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.AutosaveTitleDisplayPatch.*;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.require;
import static org.objectweb.asm.Opcodes.*;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Base64;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.jar.JarFile;
import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.FieldNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.VarInsnNode;

/** Opt-in real RC9 check. Outputs only two class files for the headless JVM projection, not a release Jar. */
public final class AutosaveTitleDisplayPatchRc9Check {
    private static final String JAR = "starfarer_obf.jar";
    private static final Set<String> RC9_SHIFTED = Set.of(JAR + "#000924", JAR + "#000949");

    private AutosaveTitleDisplayPatchRc9Check() {}

    public static void main(String[] args) throws Exception {
        require(args.length == 5 || args.length == 7, "usage: stock-obf.jar reviewed-obf.jar obf.tiny reviewed-writes.tsv new-temp-dir [rebuilt-obf.jar rebuilt-writes.tsv]");
        var dest = Path.of(args[4]).toAbsolutePath().normalize();
        var parent = dest.getParent().toRealPath();
        var temp = Path.of(System.getProperty("java.io.tmpdir")).toRealPath();
        require(parent.startsWith(temp) && !parent.equals(temp) && !Files.exists(dest), "expected a new isolated TEMP directory");
        var symbols = DisplayShadowMain.Symbols.load(Path.of(args[2]));
        var m = symbols.owner(MANAGER);
        var w = symbols.owner(WIDGET);
        try (var stock = new JarFile(args[0]); var reviewed = new JarFile(args[1])) {
            var stockM = read(stock, m);
            var stockW = read(stock, w);
            var reviewedM = read(reviewed, m);
            var reviewedW = read(reviewed, w);
            // Run the same edits before and after ordinary writes.
            verify(m, w, stockM, stockW, read(stock, m), read(stock, w));
            var patched = verify(m, w, stockM, stockW, reviewedM, reviewedW);
            int checked = 0;
            var shifted = new HashSet<String>();
            for (var line : Files.readAllLines(Path.of(args[3]), StandardCharsets.UTF_8)) {
                var col = line.split("\t", -1);
                if (!col[1].equals(MANAGER) && !col[1].equals(WIDGET)) continue;
                var map = col[1].equals(MANAGER) ? m : w;
                var node = col[1].equals(MANAGER) ? reviewedM : reviewedW;
                var method = map.method(node, col[2], col[3]);
                int at = Integer.parseInt(col[4]);
                int after = RC9_SHIFTED.contains(col[0]) ? at + 1 : at;
                var expected = new String(Base64.getDecoder().decode(col[6]), StandardCharsets.UTF_8);
                require(patched.sites.stream().anyMatch(s -> s.owner().equals(node.name) && s.method().equals(method.name)
                        && s.descriptor().equals(method.desc) && s.before() == at && s.after() == after && expected.equals(s.source())),
                        "ordinary write changed: " + col[0]);
                if (col[0].equals(JAR + "#000924")) checkErrorSuffix(method, after);
                checked++;
                if (after != at) {
                    shifted.add(col[0]);
                    System.out.println("PASS reviewed ordinary " + col[0] + " @" + at + " -> @" + after);
                }
            }
            require(shifted.equals(RC9_SHIFTED), "missing r23 shifted writes");
            System.out.println("PASS all " + checked + " ordinary writes in the two edited RC9 classes");

            var bad = read(reviewed, m);
            ((LdcInsnNode)ops(m.method(bad, SAVE, SAVE_DESC)).get(366)).cst = "changed";
            rejects(bad, () -> manager(m, stockM, bad), "English control");
            var auto = read(reviewed, w);
            ((LdcInsnNode)ops(w.method(auto, "<init>", CTOR)).get(155)).cst = "manual";
            rejects(auto, () -> widget(w, stockW, auto), "auto predicate");
            var render = read(reviewed, w);
            ((MethodInsnNode)ops(method(render, "o00000", "(F)V")).get(36)).name = "changed";
            rejects(render, () -> widget(w, stockW, render), "method structure");
            var duplicate = read(reviewed, w);
            duplicate.fields.add(new FieldNode(ACC_PRIVATE, CAPTION, "Z", null, null));
            rejects(duplicate, () -> widget(w, stockW, duplicate), "collision");
            rejects(reviewedW, () -> widget(w, stockW, reviewedW), "collision");

            checkBindingGuards();
            byte[] outputWidget = patched.widgetBytes;
            if (args.length == 7) {
                var translated = approvedCaption(Path.of(args[6]));
                var node = parse(patched.widgetBytes);
                var literal = (LdcInsnNode)ops(method(node, "<init>", OWNED_CTOR)).get(DISPLAY_ORDINAL);
                require(ENGLISH.equals(literal.cst), "#000897 display source changed");
                literal.cst = translated;
                outputWidget = bytes(node);
                BytecodeVerifier.verify(outputWidget);
                try (var rebuilt = new JarFile(args[5])) {
                    require(Arrays.equals(patched.managerBytes, bytes(read(rebuilt, m)))
                            && Arrays.equals(outputWidget, bytes(read(rebuilt, w))),
                            "display-before-ordinary and ordinary-before-display differ");
                }
                System.out.println("PASS whole edited classes agree between both build orders");
            }
            Files.createDirectory(dest);
            write(dest.resolve(m.entry()), patched.managerBytes);
            write(dest.resolve(w.entry()), outputWidget);
        }
    }

    private record Result(List<OrdinarySiteEvidence.Row> sites, byte[] managerBytes, byte[] widgetBytes) {}

    private static Result verify(DisplayShadowMain.ResolvedClass m, DisplayShadowMain.ResolvedClass w,
            ClassNode stockM, ClassNode stockW, ClassNode candidateM, ClassNode candidateW) throws Exception {
        var oldM = bytes(candidateM);
        var oldW = bytes(candidateW);
        var mBefore = OrdinarySiteEvidence.capture(candidateM);
        var wBefore = OrdinarySiteEvidence.capture(candidateW);
        manager(m, stockM, candidateM);
        widget(w, stockW, candidateW);
        var newM = bytes(candidateM);
        var newW = bytes(candidateW);
        BytecodeVerifier.verify(newM);
        BytecodeVerifier.verify(newW);
        var mSites = OrdinarySiteEvidence.rebind(JAR, MANAGER, candidateM, mBefore);
        var wSites = OrdinarySiteEvidence.rebind(JAR, WIDGET, candidateW, wBefore);
        var save = m.method(candidateM, SAVE, SAVE_DESC);
        for (var site : mSites) {
            boolean shifted = site.method().equals(save.name) && site.descriptor().equals(save.desc) && site.before() >= 369;
            require(site.after() == site.before() + (shifted ? 1 : 0), "manager original LDC changed");
        }
        for (var site : wSites) require(site.after() == site.before(), "widget original LDC changed");
        require(ops(save).get(366) instanceof LdcInsnNode ldc && ENGLISH.equals(ldc.cst), "#000897 control changed");

        // Invert the exact allowed edits, then compare every instruction, frame, handler and class member.
        var restoredM = parse(newM);
        var restoredW = parse(newW);
        var create = m.method(restoredM, SAVE, SAVE_DESC);
        var c = ops(create);
        require(c.get(369) instanceof VarInsnNode load && load.getOpcode() == ILOAD && load.var == 3
                && c.get(370) instanceof MethodInsnNode init && init.getOpcode() == INVOKESPECIAL
                && init.owner.equals(restoredW.name) && init.name.equals("<init>") && init.desc.equals(OWNED_CTOR), "owned call shape");
        create.instructions.remove(c.get(369));
        ((MethodInsnNode)c.get(370)).desc = CTOR;
        create.maxStack--;
        var constructor = ops(w.method(restoredW, "<init>", CTOR));
        var control = (FieldInsnNode)constructor.get(19);
        var render = method(restoredW, "o00000", "(F)V");
        var selectorCall = (MethodInsnNode)ops(render).get(35);
        require(selectorCall.getOpcode() == INVOKESPECIAL && selectorCall.name.equals(SELECT)
                && selectorCall.owner.equals(restoredW.name) && selectorCall.desc.equals(SELECT_DESC), "selector call shape");
        render.instructions.set(selectorCall, new FieldInsnNode(GETFIELD, control.owner, control.name, control.desc));
        var setter = method(restoredW, "o00000", CTOR);
        var s = ops(setter);
        require(s.get(3) instanceof VarInsnNode load && load.getOpcode() == ALOAD && load.var == 0
                && s.get(4).getOpcode() == ACONST_NULL && s.get(5) instanceof FieldInsnNode clear
                && clear.getOpcode() == PUTFIELD && clear.name.equals(CAPTION) && clear.owner.equals(restoredW.name)
                && clear.desc.equals(STR), "title reset shape");
        for (int at = 3; at <= 5; at++) setter.instructions.remove(s.get(at));
        require(restoredW.fields.removeIf(f -> f.name.equals(CAPTION)), "caption field missing");
        restoredW.methods.remove(method(restoredW, "<init>", OWNED_CTOR));
        restoredW.methods.remove(method(restoredW, SELECT, SELECT_DESC));
        require(Arrays.equals(oldM, bytes(restoredM)) && Arrays.equals(oldW, bytes(restoredW)), "whole-class inverse ASM mismatch");
        System.out.println("PASS both real RC9 classes: ASM verifier, original LDCs, whole-class inverse");
        var all = new ArrayList<>(mSites);
        all.addAll(wSites);
        return new Result(all, newM, newW);
    }

    private static String approvedCaption(Path writes) throws Exception {
        var matches = Files.readAllLines(writes, StandardCharsets.UTF_8).stream()
                .map(line -> line.split("\t", -1)).filter(col -> KEY.equals(col[0])).toList();
        require(matches.size() == 1, "expected one approved #000897 display write");
        var col = matches.get(0);
        checkOrdinaryBinding(col[0], col[1], col[2], col[3], Integer.parseInt(col[4]));
        require(ENGLISH.equals(new String(Base64.getDecoder().decode(col[5]), StandardCharsets.UTF_8)),
                "approved #000897 source changed");
        return new String(Base64.getDecoder().decode(col[6]), StandardCharsets.UTF_8);
    }

    private static void checkBindingGuards() {
        checkOrdinaryBinding(KEY, WIDGET, "<init>", OWNED_CTOR, DISPLAY_ORDINAL);
        rejectsBinding(() -> checkOrdinaryBinding(KEY, MANAGER, SAVE, SAVE_DESC, 366));
        rejectsBinding(() -> checkOrdinaryBinding(JAR + "#000924", MANAGER, SAVE, SAVE_DESC, 366));
        rejectsBinding(() -> checkOrdinaryBinding(JAR + "#000924", WIDGET, "<init>", OWNED_CTOR, DISPLAY_ORDINAL));
        System.out.println("PASS reject #000897 manager location and wrong-key aliases");
    }

    private static void rejectsBinding(Runnable check) {
        try {
            check.run();
        } catch (IllegalArgumentException expected) {
            return;
        }
        throw new AssertionError("unsafe #000897 ordinary binding accepted");
    }

    private static void checkErrorSuffix(MethodNode method, int at) {
        var code = ops(method);
        require(code.get(at + 3) instanceof MethodInsnNode message && message.getOpcode() == INVOKEVIRTUAL
                && message.owner.equals("java/lang/Throwable") && message.name.equals("getMessage") && message.desc.equals(SELECT_DESC)
                && code.get(at + 4) instanceof MethodInsnNode append && append.name.equals("append")
                && code.get(at + 5) instanceof LdcInsnNode literal && "]".equals(literal.cst)
                && code.get(at + 6) instanceof MethodInsnNode close && close.name.equals("append"), "#000924 error suffix changed");
    }

    private static MethodNode method(ClassNode node, String name, String desc) {
        var matches = node.methods.stream().filter(m -> m.name.equals(name) && m.desc.equals(desc)).toList();
        require(matches.size() == 1, "missing RC9 member: " + node.name + "#" + name + desc);
        return matches.get(0);
    }

    private static void rejects(ClassNode node, Runnable edit, String expected) {
        var before = bytes(node);
        try {
            edit.run();
        } catch (IllegalArgumentException e) {
            require(e.getMessage().contains(expected) && Arrays.equals(before, bytes(node)), "failed guard or partial edit: " + e);
            System.out.println("PASS reject " + expected);
            return;
        }
        throw new AssertionError("did not reject: " + expected);
    }

    private static ClassNode read(JarFile jar, DisplayShadowMain.ResolvedClass map) throws Exception {
        try (var stream = jar.getInputStream(jar.getJarEntry(map.entry()))) { return parse(stream.readAllBytes()); }
    }

    private static ClassNode parse(byte[] bytes) {
        return DisplayShadowMain.parse(new ClassReader(bytes));
    }

    private static byte[] bytes(ClassNode node) {
        var writer = new ClassWriter(0);
        node.accept(writer);
        return writer.toByteArray();
    }

    private static void write(Path path, byte[] data) throws Exception {
        Files.createDirectories(path.getParent());
        Files.write(path, data);
    }
}
