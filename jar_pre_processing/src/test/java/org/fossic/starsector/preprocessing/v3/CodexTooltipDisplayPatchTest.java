package org.fossic.starsector.preprocessing.v3;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.InsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import static org.junit.jupiter.api.Assertions.*;
import static org.objectweb.asm.Opcodes.*;

class CodexTooltipDisplayPatchTest {
    @TempDir Path temp;

    @Test
    void appliesAfterOrdinaryWritesButDoesNotOwnTheirStrings() throws Exception {
        var stock = read(Tooltip.class);
        var overlay = read(Tooltip.class);
        var map = symbols().owner(CodexTooltipDisplayPatch.OWNER);
        change(overlay, "y", "left alone", "保留普通译文");
        assertDoesNotThrow(() -> CodexTooltipDisplayPatch.apply(map, stock, overlay));
        assertEquals(stock.methods.size(), overlay.methods.size());
        for (int i = 0; i < stock.methods.size(); i++) {
            var before = stock.methods.get(i);
            DisplayShadowMain.requireStockShape(before, overlay.methods.get(i), DisplayShadowMain.ops(before).size());
        }
        var type = verified(overlay);
        var o = type.getConstructor().newInstance();
        assertEquals("按 F1 展开更多信息", show(o, "x"));
        assertEquals("按 F1 隐藏上述额外信息", show(o, "y"));
        set(o, "expandHotkeyStr2", "F2");
        assertEquals("按 F1 展开更多信息  F2 打开数据百科", show(o, "y"));
        assertEquals("按 F1 隐藏上述额外信息  F2 打开数据百科", show(o, "y"));
        set(o, "expandHotkeyStr2", "未绑定");
        type.getMethod("z").invoke(o);
        assertEquals("按 F1 展开更多信息  未绑定 打开数据百科", show(o, "y"));
        assertEquals("按 F1 隐藏上述额外信息  未绑定 打开数据百科", show(o, "y"));
        set(o, "expandHotkeyStr2", "F2");
        assertEquals("保留普通译文", type.getField("ordinary").get(o));
        assertEquals("按 %s 展开更多信息", type.getField("expandString").get(o));
        assertEquals("按 %s 隐藏上述额外信息", type.getField("unexpandString").get(o));
        set(o, "expandString", "按 {%s} 展开更多信息");
        assertEquals("按 {F1} 展开更多信息  F2 打开数据百科", show(o, "y"));
        set(o, "expandString", "Press %s for third-party details");
        show(o, "y");
        assertEquals("F1 third-party details  F2 打开数据百科", show(o, "y"));
        var producer = read(Producer.class);
        CodexTooltipDisplayPatch.localizeProducer(symbols().owner(CodexTooltipDisplayPatch.PRODUCER_OWNER),
                read(Producer.class), producer);
        var producerType = verified(producer);
        var source = producerType.getConstructor().newInstance();
        producerType.getMethod("q", boolean.class).invoke(source, false);
        for (String field : List.of("expandString", "unexpandString")) {
            set(o, field, (String) producerType.getField(field).get(source));
        }
        assertEquals("按 F1 返回  F2 打开数据百科", show(o, "y"));
        assertEquals("按 F1 显示图例  F2 打开数据百科", show(o, "y"));
        set(o, "expandHotkeyStr2", null);
        set(o, "expandString", "打开数据百科：%s");
        type.getMethod("z").invoke(o);
        assertEquals("打开数据百科：%s", type.getField("expandString").get(o));
        set(o, "expandString", "按 %s 展开更多信息");
        type.getMethod("z").invoke(o);
        assertEquals("按 F2 打开数据百科", show(o, "x"));
        assertEquals("按 %s 打开数据百科", type.getField("expandString").get(o));
        set(o, "expandHotkeyStr", "UNBOUND");
        type.getMethod("z").invoke(o);
        assertEquals("按 UNBOUND 打开数据百科", show(o, "x"));
        set(o, "expandHotkeyStr", "未绑定");
        type.getMethod("z").invoke(o);
        assertEquals("按 未绑定 打开数据百科", show(o, "x"));
        set(o, "expandHotkeyStr", "");
        assertEquals("按  打开数据百科", show(o, "x"));
        assertThrows(IllegalArgumentException.class, () -> CodexTooltipDisplayPatch.apply(map, stock, overlay));
    }

    @Test
    void rejectsLegacyWritesAndDriftWithoutMutatingOverlay() throws Exception {
        reject("z", "Codex", "数据百科", "#004635");
        reject("y", "Press ", "按 ", "#004671");
        reject("y", " to", " 用于", "#004671");
        reject("y", " for", " 以", "#004671");
        reject("y", "  %s open Codex", "  {%s} 打开数据百科", "#004672");
        reject("y", "  %s open Codex", "  %s 打开数据百科", "#004672");
        reject("z", "Press %s to open Codex", "按 %s 打开数据百科", "#004636");
        reject("<init>", "Press %s for more info", "按 %s 展开更多信息", "#004633");
        reject("<init>", "Press %s to hide", "按 %s 隐藏上述额外信息", "#004634");
        var stock = read(Tooltip.class);
        var overlay = read(Tooltip.class);
        var map = symbols().owner(CodexTooltipDisplayPatch.OWNER);
        var target = map.method(overlay, "method_000858", "()V");
        var replace = DisplayShadowMain.ops(target).stream().filter(i -> i instanceof MethodInsnNode call
                && call.name.equals("replaceAll")).findFirst().orElseThrow();
        target.instructions.insert(replace, new InsnNode(NOP));
        assertThrows(IllegalArgumentException.class, () -> CodexTooltipDisplayPatch.apply(map, stock, overlay));
    }

    @Test
    void guardsCommodityProducerWithoutTouchingUnrelatedOrdinaryWrite() throws Exception {
        var stock = read(Producer.class);
        var overlay = read(Producer.class);
        var map = symbols().owner(CodexTooltipDisplayPatch.PRODUCER_OWNER);
        change(overlay, "q", "Commodity title", "商品标题");
        // Shaped edits outside the Codex stores are allowed (the administrator overlay edits this method).
        map.method(overlay, "method_000267", "(Z)V").instructions.insert(new InsnNode(NOP));
        assertDoesNotThrow(() -> CodexTooltipDisplayPatch.localizeProducer(map, stock, overlay));
        var fixture = verified(overlay);
        var o = fixture.getConstructor().newInstance();
        fixture.getMethod("q", boolean.class).invoke(o, true);
        assertEquals("商品标题", fixture.getField("title").get(o));
        assertEquals("按 %s 显示图例", fixture.getField("expandString").get(o));
        assertEquals("按 %s 返回", fixture.getField("unexpandString").get(o));
        var error = assertThrows(IllegalArgumentException.class, () -> CodexTooltipDisplayPatch.localizeProducer(map, stock, overlay));
        assertTrue(error.getMessage().contains("#001461"));
        var back = read(Producer.class);
        change(back, "q", "Press %s to go back", "按 %s 返回");
        var before = bytes(back);
        error = assertThrows(IllegalArgumentException.class, () -> CodexTooltipDisplayPatch.localizeProducer(map, stock, back));
        assertArrayEquals(before, bytes(back));
        assertTrue(error.getMessage().contains("#001462"));
    }

    private DisplayShadowMain.Symbols symbols() throws Exception {
        var path = temp.resolve("test.tiny");
        Files.writeString(path, "tiny\t2\t0\tobf\tintermediary\n"
                + "c\t" + Tooltip.class.getName().replace('.', '/') + "\t" + CodexTooltipDisplayPatch.OWNER + "\n"
                + "\tm\t()V\tx\tpatch_makeExpandable\n\tm\t()V\ty\tmethod_000858\n\tm\t()V\tz\tpatch_addCodexExpandability\n"
                + "c\t" + Producer.class.getName().replace('.', '/') + "\t" + CodexTooltipDisplayPatch.PRODUCER_OWNER + "\n"
                + "\tm\t(Z)V\tq\tmethod_000267\n");
        return DisplayShadowMain.Symbols.load(path);
    }

    private void reject(String method, String from, String to, String key) throws Exception {
        var stock = read(Tooltip.class);
        var overlay = read(Tooltip.class);
        change(overlay, method, from, to);
        var bytes = bytes(overlay);
        var map = symbols().owner(CodexTooltipDisplayPatch.OWNER);
        var error = assertThrows(IllegalArgumentException.class, () -> CodexTooltipDisplayPatch.apply(map, stock, overlay));
        assertTrue(error.getMessage().contains(key), error.getMessage());
        assertArrayEquals(bytes, bytes(overlay));
    }

    private static String show(Object o, String m) throws Exception {
        o.getClass().getMethod(m).invoke(o);
        return (String) o.getClass().getField("shown").get(o);
    }

    private static void set(Object o, String field, String value) throws Exception {
        o.getClass().getField(field).set(o, value);
    }

    private static ClassNode read(Class<?> fixture) throws Exception {
        try (var in = fixture.getResourceAsStream("/" + fixture.getName().replace('.', '/') + ".class")) {
            return DisplayShadowMain.parse(new ClassReader(in));
        }
    }

    private static void change(ClassNode c, String method, String from, String to) {
        var sites = c.methods.stream().filter(m -> m.name.equals(method)).flatMap(m -> DisplayShadowMain.ops(m).stream())
                .filter(i -> i instanceof LdcInsnNode l && from.equals(l.cst)).toList();
        assertEquals(1, sites.size());
        ((LdcInsnNode) sites.get(0)).cst = to;
    }

    private static byte[] bytes(ClassNode c) {
        var writer = new ClassWriter(0);
        c.accept(writer);
        return writer.toByteArray();
    }

    private static Class<?> verified(ClassNode c) throws Exception {
        var result = bytes(c);
        BytecodeVerifier.verify(result);
        return new ClassLoader(CodexTooltipDisplayPatchTest.class.getClassLoader()) {
            Class<?> loadFixture() { return defineClass(null, result, 0, result.length); }
        }.loadFixture();
    }

    public static class Tooltip {
        public String expandString = "Press %s for more info";
        public String unexpandString = "Press %s to hide";
        public String expandHotkeyStr = "F1";
        public String expandHotkeyStr2;
        public String shown;
        public String ordinary;
        public boolean expanded;

        public void x() { shown = String.format(expandString, expandHotkeyStr); }

        public void y() {
            expanded = !expanded;
            if (expandHotkeyStr2 != null) {
                String source = expandString;
                if (expanded) source = unexpandString;
                source = source.replaceAll("Press ", "");
                source = source.replaceAll(" to", "");
                source = source.replaceAll(" for", "");
                shown = String.format(new StringBuilder(source).append("  %s open Codex").toString(), expandHotkeyStr, expandHotkeyStr2);
            } else if (expanded) {
                shown = String.format(unexpandString, expandHotkeyStr);
            } else {
                shown = String.format(expandString, expandHotkeyStr);
            }
            ordinary = "left alone";
        }

        public void z() {
            if (expandHotkeyStr2 != null) return;
            if (expandString != null && expandString.contains("Codex")) return;
            expandString = "Press %s to open Codex";
            expandHotkeyStr = "F2";
            x();
        }
    }

    public static class Producer {
        public String expandString;
        public String unexpandString;
        public String title;
        public void q(boolean expanded) {
            title = "Commodity title";
            expandString = "Press %s to show legend";
            unexpandString = "Press %s to go back";
        }
    }
}
