package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.junit.jupiter.api.Assertions.*;
import static org.junit.jupiter.api.Assumptions.assumeTrue;
import static org.objectweb.asm.Opcodes.*;

import java.io.IOException;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Objects;
import java.util.zip.ZipFile;
import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.Type;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;

public class ColonyWarningDisplayPatchTest {
    private static final String PREFIX = "该星系由";
    private static final String BRIDGE = "控制。在这里建立的殖民地很可能在";
    private static final String RISK = "短期内被摧毁";
    private static final List<Integer> TARGETS = List.of(177, 182, 184, 209);
    @TempDir Path temp;

    @Test
    void emittedHelperColorsOnlyBothSlotsAtTheirLaidOutOffsets() throws Exception {
        var call = emittedHelper();
        var inputs = List.of("霸主", "短期内被摧毁", "该星系由", "自由的 Independent 殖民地",
                "The Independent Federal Interstellar Coalition", "空格\t联合 组织", "ꞵ联合\uD840\uDC00");
        for (var name : inputs) {
            // ASCII, CJK and a surrogate pair, with breaks inserted through both color spans.
            for (int width : List.of(3, 5, 7, 13, 60)) {
                var plain = PREFIX + name + BRIDGE + RISK + "。";
                var layout = new StringBuilder();
                StringBuilder expectedFaction = new StringBuilder();
                StringBuilder expectedRisk = new StringBuilder();
                for (int i = 0, step; i < plain.length(); i += step) {
                    if (i != 0 && i % width == 0) layout.append("\n ");
                    step = Character.charCount(plain.codePointAt(i));
                    if (!Character.isWhitespace(plain.charAt(i))) {
                        layout.append(plain, i, i + step);
                        if (i >= PREFIX.length() && i < PREFIX.length() + name.length()) {
                            expectedFaction.append(plain, i, i + step);
                        } else if (i >= plain.length() - RISK.length() - 1 && i < plain.length() - 1) {
                            expectedRisk.append(plain, i, i + step);
                        }
                    }
                }
                var label = new TestLabel(layout.toString());
                call.invoke(null, label, new String[]{name, RISK});
                assertEquals(List.of("clear", "mask", "indices"), label.renderer.events);
                assertEquals(layout.length(), label.renderer.mask.length);
                assertEquals(layout.length(), label.renderer.indices.length);
                StringBuilder faction = new StringBuilder(), risk = new StringBuilder();
                for (int i = 0; i < layout.length(); i++) if (label.renderer.mask[i]) {
                    int color = label.renderer.indices[i];
                    assertTrue(color == 0 || color == 1);
                    if (!Character.isWhitespace(layout.charAt(i))) (color == 0 ? faction : risk).append(layout.charAt(i));
                }
                assertEquals(expectedFaction.toString(), faction.toString(), name);
                assertEquals(expectedRisk.toString(), risk.toString(), name);
            }
        }
    }

    @Test
    void emittedHelperClearsOnNonWhitespaceDriftAndDoesNotInventMissingNameSpan() throws Exception {
        var call = emittedHelper();
        for (var layout : new String[]{null, "不相干", PREFIX + "其他势力" + BRIDGE + RISK + "。"}) {
            var label = new TestLabel(layout);
            call.invoke(null, label, new String[]{"原势力", RISK});
            assertEquals(List.of("clear"), label.renderer.events);
            assertNull(label.renderer.mask);
        }
        var noName = new TestLabel(PREFIX + " " + BRIDGE + RISK + "。");
        call.invoke(null, noName, new String[]{" ", RISK});
        assertEquals(List.of("clear", "mask", "indices"), noName.renderer.events);
        for (int i = 0; i < noName.renderer.mask.length; i++) {
            if (noName.renderer.mask[i]) assertEquals(1, noName.renderer.indices[i]);
        }
    }

    @Test
    void pinnedRc9ChecksActualCallChainAndOnlyRetiresFourOrdinaryAnchors() throws Exception {
        var raw = System.getProperty("colony.stockObf");
        assumeTrue(raw != null, "set colony.stockObf, colony.overlayObf and colony.common for the RC9 fixture");
        var overlayPath = Objects.requireNonNull(System.getProperty("colony.overlayObf"));
        var common = Objects.requireNonNull(System.getProperty("colony.common"));
        var symbols = symbols(resource());
        var owner = symbols.owner(ColonyWarningDisplayPatch.OWNER);
        var stock = read(raw, owner);
        var overlay = read(overlayPath, owner);
        ColonyWarningDisplayPatch.checkDependencies(owner, read(overlayPath, symbols.owner(ColonyWarningDisplayPatch.TOOLTIP)),
                read(overlayPath, symbols.owner(ColonyWarningDisplayPatch.LABEL)),
                read(common, symbols.owner(ColonyWarningDisplayPatch.RENDERER)));
        var before = owner.method(overlay, "method_000336", "()V");
        var old = ops(before);
        var snapshot = OrdinarySiteEvidence.capture(overlay);
        ColonyWarningDisplayPatch.apply(owner, stock, overlay);
        var now = ops(before);
        assertEquals(old.size(), now.size());
        var diff = OrdinarySiteEvidence.rebind("starfarer_obf.jar", owner.intermediary(), overlay, snapshot);
        assertEquals(TARGETS, diff.stream().filter(row -> row.after() < 0).map(OrdinarySiteEvidence.Row::before).toList());
        assertTrue(diff.stream().filter(row -> row.after() >= 0).allMatch(row -> row.before() == row.after()));
        for (int i = 0; i < old.size(); i++) {
            if (i != 211) assertSame(old.get(i), now.get(i), "@" + i);
        }
        assertEquals(PREFIX, ((LdcInsnNode) now.get(177)).cst);
        assertEquals(BRIDGE, ((LdcInsnNode) now.get(182)).cst);
        assertEquals(RISK + "。", ((LdcInsnNode) now.get(184)).cst);
        assertEquals(RISK, ((LdcInsnNode) now.get(209)).cst);
        assertEquals(INVOKESTATIC, now.get(211).getOpcode());
        assertEquals(overlay.name, ((MethodInsnNode) now.get(211)).owner);
        assertEquals(2, overlay.methods.size() - stock.methods.size());
        var writer = new ClassWriter(0);
        overlay.accept(writer);
        BytecodeVerifier.verify(writer.toByteArray());
        assertThrows(IllegalArgumentException.class, () -> ColonyWarningDisplayPatch.apply(owner, stock, overlay));
        var drift = read(overlayPath, owner);
        ((LdcInsnNode) ops(owner.method(drift, "method_000336", "()V")).get(184)).cst = "already translated";
        assertThrows(IllegalArgumentException.class, () -> ColonyWarningDisplayPatch.apply(owner, stock, drift));
        assertEquals(stock.methods.size(), drift.methods.size());
        var shapeDrift = read(overlayPath, owner);
        ((MethodInsnNode) ops(owner.method(shapeDrift, "method_000336", "()V")).get(224)).name = "otherCall";
        assertThrows(IllegalArgumentException.class, () -> ColonyWarningDisplayPatch.apply(owner, stock, shapeDrift));
    }

    private Method emittedHelper() throws Exception {
        var tiny = resource();
        var labelType = Type.getInternalName(TestLabel.class);
        var rendererType = Type.getInternalName(TestRenderer.class);
        tiny = tiny.replace("com/fs/starfarer/ui/oO0o", labelType)
                .replaceAll("com/fs/graphics/[^;\\t\\r\\n]+/C", java.util.regex.Matcher.quoteReplacement(rendererType))
                .replace("\tint\tpatch_colonyLayout", "\tlayout\tpatch_colonyLayout");
        var map = symbols(tiny).owner(ColonyWarningDisplayPatch.OWNER);
        var owner = "fixture/WarningHelpers";
        var writer = new ClassWriter(0);
        writer.visit(V17, ACC_PUBLIC, owner, null, "java/lang/Object", null);
        for (var m : ColonyWarningDisplayPatch.helpers(owner, map)) m.accept(writer);
        writer.visitEnd();
        var bytes = writer.toByteArray();
        BytecodeVerifier.verify(bytes);
        var generated = new ClassLoader(getClass().getClassLoader()) {
            Class<?> define() { return defineClass("fixture.WarningHelpers", bytes, 0, bytes.length); }
        }.define();
        var m = generated.getDeclaredMethod("cn$colonyWarningHighlights", TestLabel.class, String[].class);
        m.setAccessible(true); // Test harness only; emitted game methods use direct calls.
        return m;
    }

    private DisplayShadowMain.Symbols symbols(String tiny) throws Exception {
        var path = temp.resolve("fixture.tiny");
        Files.writeString(path, tiny, StandardCharsets.UTF_8);
        return DisplayShadowMain.Symbols.load(path);
    }

    private static String resource() throws IOException {
        try (var in = ColonyWarningDisplayPatchTest.class.getResourceAsStream("/v3/ColonyWarningDisplayPatch.tiny")) {
            return new String(Objects.requireNonNull(in).readAllBytes(), StandardCharsets.UTF_8);
        }
    }

    private static ClassNode read(String path, DisplayShadowMain.ResolvedClass clazz) throws IOException {
        try (var jar = new ZipFile(path); var in = jar.getInputStream(Objects.requireNonNull(jar.getEntry(clazz.entry())))) {
            return DisplayShadowMain.parse(new ClassReader(in));
        }
    }

    public static class TestLabel {
        final TestRenderer renderer;
        TestLabel(String layout) { renderer = new TestRenderer(layout); }
        public TestRenderer getRenderer() { return renderer; }
        public void setHighlight(int start, int end) {
            assertEquals(-1, start); assertEquals(-1, end);
            renderer.events.add("clear"); renderer.mask = null;
        }
    }

    public static class TestRenderer {
        final String text;
        final List<String> events = new java.util.ArrayList<>();
        boolean[] mask = {true};
        int[] indices;
        TestRenderer(String text) { this.text = text; }
        public String layout() { return text; }
        public void o00000(boolean[] mask) { events.add("mask"); this.mask = mask; }
        public void o00000(int[] indices) { events.add("indices"); this.indices = indices; }
    }
}
