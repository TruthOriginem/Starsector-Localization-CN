package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.AutosaveTitleDisplayPatch.*;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.require;
import static org.objectweb.asm.Opcodes.*;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.Base64;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.jar.JarFile;
import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ResolvedClass;
import org.fossic.starsector.preprocessing.v3.OrdinaryShadowMain.LiteralChange;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;

/** Opt-in Windows RC10 check. Compare the fifth reviewed build with the original member/instruction layout. */
public final class AutosaveTitleDisplayPatchRc9Check {
    private static final String JAR = "starfarer_obf.jar";
    private static final String OLD_CTOR = "(Ljava/lang/String;Z)V";
    private static final String ERROR = JAR + "#000924";
    private static final String SAVED = JAR + "#000949";

    private AutosaveTitleDisplayPatchRc9Check() {}

    public static void main(String[] args) throws Exception {
        require(args.length == 5 || args.length == 7,
                "usage: stock.jar fifth.jar obf.tiny fifth-writes.tsv new-temp-dir [rebuilt.jar writes.tsv]");
        var dest = Path.of(args[4]).toAbsolutePath().normalize();
        var parent = dest.getParent().toRealPath();
        var temp = Path.of(System.getProperty("java.io.tmpdir")).toRealPath();
        require(parent.startsWith(temp) && !parent.equals(temp) && !Files.exists(dest), "expected new isolated TEMP directory");
        var symbols = DisplayShadowMain.Symbols.load(Path.of(args[2]));
        var m = symbols.owner(MANAGER);
        var w = symbols.owner(WIDGET);
        try (var stock = new JarFile(args[0]); var fifth = new JarFile(args[1])) {
            var rawM = read(stock, m);
            var rawW = read(stock, w);
            var manager = parse(rawM);
            var widget = parse(rawW);
            var beforeM = OrdinarySiteEvidence.capture(manager);
            var beforeW = OrdinarySiteEvidence.capture(widget);
            manager(m, parse(rawM), manager);
            widget(w, parse(rawW), widget);
            unchanged(m, manager, rawM, beforeM);
            unchanged(w, widget, rawW, beforeW);
            require(Arrays.equals(rawW, afterOrdinary(rawM, rawW)), "English fallback must leave both checks untouched");
            var oldWidget = read(fifth, w);
            rejects(() -> afterOrdinary(rawM, oldWidget), "stock widget members");
            checkBindings();
            checkDrift(m, w, rawM, rawW);
            checkTitles(m, rawM, rawW);
            System.out.println("PASS stock identity, missing/custom/blank titles, binding and bytecode drift");

            replayFifth(Path.of(args[3]), fifth, m, w, manager, widget);
            var title = (String) literal(m.method(manager, SAVE, SAVE_DESC), 366).cst;
            require("自动保存中...".equals(title), "fifth caption changed");
            var outM = bytes(manager);
            var outW = afterOrdinary(outM, bytes(widget));
            checkResult(widget, outW, title, title);
            if (args.length == 7) {
                var plan = OrdinaryShadowMain.readManifest(Path.of(args[2]), Path.of(args[6]), JAR);
                require(title.equals(targetTitle(plan.change(KEY))), "manifest and rebuilt caption differ");
                try (var rebuilt = new JarFile(args[5])) {
                    var actualM = read(rebuilt, m);
                    var actualW = read(rebuilt, w);
                    require(Arrays.equals(outM, bytes(parse(actualM))) && Arrays.equals(bytes(parse(outW)), bytes(parse(actualW))),
                            "unexpected changes outside approved ordinary literals and the two derived checks");
                    outM = actualM;
                    outW = actualW;
                }
                System.out.println("PASS rebuilt whole classes");
            }
            BytecodeVerifier.verify(outM);
            BytecodeVerifier.verify(outW);
            Files.createDirectory(dest);
            write(dest.resolve(m.entry()), outM);
            write(dest.resolve(w.entry()), outW);
            System.out.println("PASS verified manager @366 and both widget predicates @42/155; no injected members or instructions");
        }
    }

    private static void unchanged(ResolvedClass map, ClassNode node, byte[] original, List<OrdinarySiteEvidence.Before> before) {
        require(Arrays.equals(bytes(parse(original)), bytes(node)), "display check modified " + node.name);
        for (var row : OrdinarySiteEvidence.rebind(JAR, map.intermediary(), node, before)) {
            require(row.before() == row.after(), "lost or shifted original LDC: " + row);
        }
    }

    // Reconstruct the expected classes from stock LDCs, checking every translated value against the fifth Jar.
    private static void replayFifth(Path writes, JarFile fifth, ResolvedClass m, ResolvedClass w,
            ClassNode manager, ClassNode widget) throws Exception {
        var oldM = parse(read(fifth, m));
        var oldW = parse(read(fifth, w));
        var seen = new HashSet<String>();
        for (var line : Files.readAllLines(writes, StandardCharsets.UTF_8)) {
            var col = line.split("\t", -1);
            boolean inManager = MANAGER.equals(col[1]);
            if (!inManager && !WIDGET.equals(col[1])) continue;
            var key = col[0];
            require(seen.add(key), "duplicate " + key);
            int at = Integer.parseInt(col[4]);
            var map = inManager ? m : w;
            var translated = decode(col[6]);
            var old = KEY.equals(key) ? method(oldW, "<init>", OLD_CTOR) : map.method(inManager ? oldM : oldW, col[2], col[3]);
            require(translated.equals(literal(old, at).cst), "fifth readback: " + key);
            MethodNode target;
            if (KEY.equals(key)) {
                require(!inManager && "<init>".equals(col[2]) && OLD_CTOR.equals(col[3]) && at == 6, "fifth title slot");
                target = m.method(manager, SAVE, SAVE_DESC);
                at = 366;
            } else {
                target = map.method(inManager ? manager : widget, col[2], col[3]);
                if (ERROR.equals(key) || SAVED.equals(key)) {
                    require(target == m.method(manager, SAVE, SAVE_DESC) && at == (ERROR.equals(key) ? 653 : 1092), "fifth shift");
                    at--;
                }
                checkOrdinaryBinding(key, col[1], col[2], col[3], at);
            }
            var site = literal(target, at);
            require(decode(col[5]).equals(site.cst), "stock source: " + key);
            site.cst = translated;
            if (ERROR.equals(key)) checkErrorSuffix(target, at);
        }
        require(seen.containsAll(Set.of(KEY, ERROR, SAVED)), "missing migrated title, error or success write");
        System.out.println("PASS fifth readback of " + seen.size() + " ordinary writes; #000924 @652 and #000949 @1091");
    }

    private static void checkBindings() {
        checkOrdinaryBinding(KEY, MANAGER, SAVE, SAVE_DESC, 366);
        checkOrdinaryBinding(KEY, MANAGER_SOURCE, "o00000", SAVE_DESC, 366);
        rejects(() -> checkOrdinaryBinding(KEY, MANAGER, SAVE, SAVE_DESC, 367), "#000897");
        rejects(() -> checkOrdinaryBinding(ERROR, MANAGER, SAVE, SAVE_DESC, 366), "#000897");
        rejects(() -> checkOrdinaryBinding(KEY, WIDGET, "<init>", OLD_CTOR, 6), "#000897");
        rejects(() -> checkOrdinaryBinding(ERROR, WIDGET, "<init>", OLD_CTOR, 6), "obsolete");
        for (var owner : List.of(WIDGET, WIDGET_SOURCE)) {
            for (int at : List.of(42, 155)) {
                rejects(() -> checkOrdinaryBinding(ERROR, owner, "<init>", CTOR, at), "predicate");
            }
        }
    }

    private static void checkDrift(ResolvedClass m, ResolvedClass w, byte[] rawM, byte[] rawW) {
        var bad = parse(rawM);
        literal(m.method(bad, SAVE, SAVE_DESC), 366).cst = "drift";
        rejects(() -> manager(m, parse(rawM), bad), "English title");
        var create = ops(m.method(bad, SAVE, SAVE_DESC));
        ((MethodInsnNode) create.get(369)).desc = OLD_CTOR;
        rejects(() -> afterOrdinary(bytes(bad), rawW), "save allocation");
        var manual = parse(rawW);
        var ctor = method(manual, "<init>", "()V");
        ctor.instructions.set(ops(ctor).get(1), new LdcInsnNode("manual"));
        rejects(() -> afterOrdinary(rawM, bytes(manual)), "pass null");
        for (int at : List.of(42, 155)) {
            var drift = parse(rawW);
            literal(w.method(drift, "<init>", CTOR), at).cst = "manual";
            rejects(() -> widget(w, parse(rawW), drift), "auto predicate @" + at);
            rejects(() -> afterOrdinary(rawM, bytes(drift)), "auto predicate @" + at);
            var call = parse(rawW);
            ((MethodInsnNode) ops(w.method(call, "<init>", CTOR)).get(at + 1)).name = "equals";
            rejects(() -> afterOrdinary(rawM, bytes(call)), "auto predicate @" + at);
        }
        var render = parse(rawW);
        ((MethodInsnNode) ops(method(render, "o00000", "(F)V")).get(36)).name = "drift";
        rejects(() -> widget(w, parse(rawW), render), "method structure");
        rejects(() -> afterOrdinary(rawW, rawM), "manager owner");
        rejects(() -> afterOrdinary(rawM, rawM), "widget owner");
    }

    private static void checkTitles(ResolvedClass m, byte[] rawM, byte[] rawW) {
        require(ENGLISH.equals(targetTitle(null)), "missing title fallback");
        rejects(() -> targetTitle(new LiteralChange("drift", "自定")), "manifest source");
        var manager = parse(rawM);
        var title = literal(m.method(manager, SAVE, SAVE_DESC), 366);
        for (var text : List.of("", "\t　", "\u00a0\u200b")) {
            title.cst = text;
            rejects(() -> targetTitle(new LiteralChange(ENGLISH, text)), "blank");
            rejects(() -> afterOrdinary(bytes(manager), rawW), "blank");
        }
        for (var text : List.of("SAVE I", "\u0130", "J\u0301")) {
            title.cst = text;
            rejects(() -> targetTitle(new LiteralChange(ENGLISH, text)), "locale-dependent");
            rejects(() -> afterOrdinary(bytes(manager), rawW), "locale-dependent");
        }
        for (var text : List.of(ENGLISH, "正在写盘…", "Quick SAVE $1[.*]", "  存档  ")) {
            title.cst = text;
            require(text.equals(targetTitle(new LiteralChange(ENGLISH, text))), "manifest title changed");
            var result = afterOrdinary(bytes(manager), rawW);
            checkResult(parse(rawW), result, text, ENGLISH.equals(text) ? "auto" : text.toLowerCase(Locale.ROOT));
        }
    }

    private static void checkResult(ClassNode before, byte[] result, String title, String expected) {
        var restored = parse(result);
        var ctor = method(restored, "<init>", CTOR);
        for (int at : List.of(42, 155)) {
            var site = literal(ctor, at);
            require(expected.equals(site.cst), "wrong predicate @" + at);
            for (var locale : List.of(Locale.ROOT, Locale.CHINA, Locale.forLanguageTag("tr"), Locale.forLanguageTag("lt"))) {
                require(title.toLowerCase(locale).contains(expected) && !"Loading...".toLowerCase(locale).contains(expected),
                        "wrong auto/load classification: " + title);
            }
            site.cst = "auto";
        }
        require(Arrays.equals(bytes(before), bytes(restored)), "unexpected member, code or ordinary LDC change");
    }

    private static void checkErrorSuffix(MethodNode method, int at) {
        var code = ops(method);
        require(code.get(at + 3) instanceof MethodInsnNode message && message.getOpcode() == INVOKEVIRTUAL
                && message.owner.equals("java/lang/Throwable") && message.name.equals("getMessage") && message.desc.equals("()" + STR)
                && code.get(at + 4) instanceof MethodInsnNode append && append.name.equals("append")
                && code.get(at + 5) instanceof LdcInsnNode literal && "]".equals(literal.cst)
                && code.get(at + 6) instanceof MethodInsnNode close && close.name.equals("append"), "#000924 error suffix changed");
    }

    private static void rejects(Runnable action, String message) {
        try {
            action.run();
        } catch (IllegalArgumentException e) {
            require(e.getMessage().contains(message), "unexpected rejection: " + e);
            return;
        }
        throw new AssertionError("did not reject: " + message);
    }

    private static MethodNode method(ClassNode node, String name, String desc) {
        var matches = node.methods.stream().filter(m -> m.name.equals(name) && m.desc.equals(desc)).toList();
        require(matches.size() == 1, "missing RC10 member: " + node.name + "#" + name + desc);
        return matches.get(0);
    }

    private static LdcInsnNode literal(MethodNode method, int at) {
        return (LdcInsnNode) ops(method).get(at);
    }

    private static String decode(String text) {
        return new String(Base64.getDecoder().decode(text), StandardCharsets.UTF_8);
    }

    private static byte[] read(JarFile jar, ResolvedClass map) throws Exception {
        try (var stream = jar.getInputStream(jar.getJarEntry(map.entry()))) { return stream.readAllBytes(); }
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
