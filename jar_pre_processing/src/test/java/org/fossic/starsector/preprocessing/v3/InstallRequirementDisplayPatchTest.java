package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.InstallRequirementDisplayPatch.CARGO_PRODUCER;
import static org.fossic.starsector.preprocessing.v3.InstallRequirementDisplayPatch.DESC;
import static org.fossic.starsector.preprocessing.v3.InstallRequirementDisplayPatch.EFFECT;
import static org.fossic.starsector.preprocessing.v3.InstallRequirementDisplayPatch.INDUSTRY;
import static org.fossic.starsector.preprocessing.v3.InstallRequirementDisplayPatch.LABEL;
import static org.fossic.starsector.preprocessing.v3.InstallRequirementDisplayPatch.OWNER;
import static org.fossic.starsector.preprocessing.v3.InstallRequirementDisplayPatch.PLANET_SEARCH_PRODUCER;
import static org.fossic.starsector.preprocessing.v3.InstallRequirementDisplayPatch.REPO;
import static org.fossic.starsector.preprocessing.v3.InstallRequirementDisplayPatch.SOURCE;
import static org.fossic.starsector.preprocessing.v3.InstallRequirementDisplayPatch.TARGET;
import static org.fossic.starsector.preprocessing.v3.InstallRequirementDisplayPatch.TOOLTIP;
import static org.fossic.starsector.preprocessing.v3.InstallRequirementDisplayPatch.UI_ELEMENT_PRODUCER;
import static org.junit.jupiter.api.Assertions.*;
import static org.junit.jupiter.api.Assumptions.assumeTrue;
import static org.objectweb.asm.Opcodes.*;

import java.awt.Color;
import java.lang.reflect.Method;
import java.nio.file.Path;
import java.util.AbstractList;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.zip.ZipFile;
import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.junit.jupiter.api.Test;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.Type;
import org.objectweb.asm.commons.ClassRemapper;
import org.objectweb.asm.commons.SimpleRemapper;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.VarInsnNode;

class InstallRequirementDisplayPatchTest {
    private static final int NONE = -1;
    private static final Path MAPS = Path.of("mappings/0.98.5a-RC9/windows/display");

    @Test
    void mapsOccurrencesBySourceOrderAcrossBreaksAndIgnoresOnlyWhitespace() throws Exception {
        var body = "Mod, 气态巨行星, 非气态巨行星, 气态巨行星, 星冕分流器在 27 光年以内";
        var terms = new String[]{"Mod, 气态巨行星", "非气态巨行星", "气态巨行星", "星冕分流器在 27 光年以内"};
        var ranges = ranges(terms);
        var layout = "Mod,气态\n巨行星, 非\n气态巨行星, 气态巨\n行星, 星冕\n分流器在27\n光年以内";
        var slots = project(body, layout, ranges, terms);
        assertEquals(List.of("Mod,气态巨行星", "非气态巨行星", "气态巨行星", "星冕分流器在27光年以内"),
                bySlot(layout, slots, terms.length));
        assertEquals(NONE, slots[layout.indexOf(", 非")]);
        assertEquals(NONE, slots[layout.indexOf('\n')]);
        assertNull(project(body, layout.replace("27", "٢٧"), ranges, terms));
        assertNull(project(body, layout.replace(", 非", "非"), ranges, terms));
    }

    @Test
    void guardRejectsChangedSuffixAndAccountsForExpandedFirstChar() throws Exception {
        var terms = new String[]{"SS mod", "𠀀", "气态巨行星"};
        var ranges = ranges("ß mod", "𠀀", "气态巨行星");
        String before = "ß mod, 𠀀, 气态巨行星";
        String body = "SS mod, 𠀀, 气态巨行星";
        var guard = recipe("cn$installReqCheckFirst", String.class, String.class, int[].class);
        guard.invoke(null, body, before, ranges);
        String layout = "SS\nmod, 𠀀, 气态\n巨行星";
        assertEquals(List.of("SSmod", "𠀀", "气态巨行星"), bySlot(layout, project(body, layout, ranges, terms), 3));
        String drift = body.replace("mod", "mOd");
        guard.invoke(null, drift, before, ranges);
        assertNull(project(drift, drift, ranges, terms));
    }

    @Test
    void handlesEmptyAndNullTermsWithoutColoringSeparatorsAndRejectsInvalidRanges() throws Exception {
        String body = ", null, Mod\u00a0name, ";
        String[] terms = {"", null, "Mod\u00a0name", ""};
        int[] ranges = ranges("", "null", "Mod\u00a0name", "");
        assertEquals(List.of("", "", "Mod\u00a0name", ""), bySlot(body, project(body, body, ranges, terms), 4));
        assertNull(project(body, body.replace('\u00a0', ' '), ranges, terms));
        assertNull(project(body, null, ranges, terms));
        assertNull(project(body, body, ranges, new String[0]));
        assertNull(project(body, body, new int[]{0, 1, 2}, terms));
        ranges[2]++;
        assertNull(project(body, body, ranges, terms));
    }

    @Test
    void rc9KeepsOldInstructionsAndOrdinaryAnchorsApartFromSearch() throws Exception {
        var rc = Fixture.load();
        var before = rc.map.method(rc.overlay, TARGET, DESC);
        var old = ops(before);
        var anchors = OrdinarySiteEvidence.capture(rc.overlay);
        rc.bake();
        var now = ops(before);
        for (int i = 0; i < old.size(); i++) assertEquals(i != 116, now.contains(old.get(i)), "original op " + i);
        assertEquals(List.of("cn$installReqRanges", "cn$installReqAppendDisplay", "cn$installReqRecord",
                        "cn$installReqCheckFirst", "cn$installReqPaint"),
                now.stream().filter(x -> x instanceof MethodInsnNode m && SOURCE.equals(m.owner) && m.name.startsWith("cn$"))
                        .map(x -> ((MethodInsnNode) x).name).toList());
        var evidence = OrdinarySiteEvidence.rebind("starfarer.api.jar", OWNER, rc.overlay, anchors);
        assertFalse(evidence.isEmpty());
        assertTrue(evidence.stream().allMatch(r -> r.after() >= 0));
        BytecodeVerifier.verify(write(rc.overlay));
        assertThrows(IllegalArgumentException.class, rc::bake);
    }

    @Test
    void rc9RejectsDriftBeforeWritingMethodsOrChangingInstructions() throws Exception {
        var rc = Fixture.load();
        var stock = rc.map.method(rc.stock, TARGET, DESC);
        var overlay = rc.map.method(rc.overlay, TARGET, DESC);
        int methodCount = rc.overlay.methods.size();
        for (var m : List.of(stock, overlay)) ((VarInsnNode) ops(m).get(57)).var = 9;
        assertThrows(IllegalArgumentException.class, rc::bake);
        for (var m : List.of(stock, overlay)) ((VarInsnNode) ops(m).get(57)).var = 8;
        for (var m : List.of(stock, overlay)) ((LdcInsnNode) ops(m).get(43)).cst = "; ";
        assertThrows(IllegalArgumentException.class, rc::bake);
        assertEquals(methodCount, rc.overlay.methods.size());
        assertEquals("setHighlight", ((MethodInsnNode) ops(overlay).get(116)).name);
    }

    @Test
    void rc9PreflightRejectsMissingLiveKeyAndLayoutPathThatBypassesSizing() throws Exception {
        var rc = Fixture.load();
        var found = rc.repo.fields.stream().filter(f -> f.name.equals("CORONAL_TAP_RANGE")).findFirst().orElseThrow();
        rc.repo.fields.remove(found);
        assertThrows(IllegalArgumentException.class, rc::preflight);
        rc.repo.fields.add(found);
        var paragraph = rc.tooltip.methods.stream().filter(m -> m.name.equals("addPara") && m.desc.equals(
                "(Ljava/lang/String;Ljava/awt/Color;F)L" + rc.label.name + ";")).findFirst().orElseThrow();
        // Route the no-bullet branch to after both sizing calls without changing the stack shape.
        var code = ops(paragraph);
        var branch = (JumpInsnNode) code.get(134);
        var earlier = (JumpInsnNode) code.get(108);
        earlier.label = branch.label;
        assertThrows(IllegalArgumentException.class, rc::preflight);
    }

    @Test
    void rc9PreflightRefusesAnUnexpectedProducerOverride() throws Exception {
        var rc = Fixture.load();
        rc.preflight();
        rc.cargo.methods.add(new MethodNode(ACC_PUBLIC, "addPara", "(Ljava/lang/String;Ljava/awt/Color;F)L" + rc.label.name + ";", null, null));
        var ex = assertThrows(IllegalArgumentException.class, rc::preflight);
        assertTrue(ex.getMessage().contains("may override paragraph layout"));
    }

    @Test
    void emittedRc9ExercisesVanillaTrafficPaletteAndNativeFallback() throws Exception {
        var rc = Fixture.load();
        var stock = runtime(rc);
        rc.bake();
        var patched = runtime(rc);
        var input = new String[]{"mod, gas giant", "not a gas giant", "gas giant", null};
        var old = run(stock, input, new NativeLabel(false));
        var result = run(patched, input, new NativeLabel(false));
        assertEquals(old.events, result.events);
        assertEquals(List.of("getRequirements", "getUnmetRequirements", "contains:mod, gas giant",
                "contains:not a gas giant", "contains:gas giant", "contains:null", "set:0:Mod, gas giant", "toArray"), result.events);
        assertEquals(old.original, result.original);
        assertEquals(Arrays.asList("Mod, gas giant", "not a gas giant", "gas giant", null), result.original);
        assertEquals("Mod, gas giant, 非气态巨行星, 气态巨行星, null", result.tip.body);
        assertEquals(Arrays.asList(70f, Color.GRAY, "所需环境：", null), result.tip.bullet);
        assertArrayEquals(new Color[]{Color.CYAN, Color.RED, Color.CYAN, Color.CYAN}, result.label.colors);
        assertArrayEquals(old.label.colors, result.label.colors);
        var renderer = ((NativeLabel) result.label).renderer;
        assertEquals(List.of("clear", "indices", "mask"), renderer.writes);
        assertEquals(List.of("Mod,gasgiant", "非气态巨行星", "气态巨行星", ""), bySlot(renderer.layout, renderer.slots(), 4));
        var mismatch = (NativeLabel) run(patched, input, new NativeLabel(true)).label;
        assertNull(mismatch.renderer.mask);
        assertNull(mismatch.renderer.indices);
        assertArrayEquals(result.label.colors, mismatch.colors);
        var unsupported = run(patched, input, new LabelFixture());
        assertArrayEquals(result.label.colors, unsupported.label.colors);
        assertEquals(1, unsupported.label.searches);
        assertArrayEquals(new String[]{"Mod, gas giant", "非气态巨行星", "气态巨行星", null}, unsupported.label.terms);
        var otherRenderer = new OtherRenderer();
        var different = run(patched, input, new NativeLabel(false, otherRenderer));
        assertEquals(1, different.label.searches);
        assertArrayEquals(unsupported.label.terms, different.label.terms);
        assertTrue(otherRenderer.writes.isEmpty());
        assertEquals(0, mismatch.searches);
        for (var producer : List.of(new CargoFixture(new NativeLabel(false)), new SearchFixture(new NativeLabel(false)))) {
            var additional = run(patched, input, producer);
            assertEquals(result.tip.body, additional.tip.body);
            assertEquals(0, additional.label.searches);
            assertArrayEquals(result.label.colors, additional.label.colors);
        }

        var events = new ArrayList<String>();
        var tip = new TooltipFixture(new LabelFixture());
        entrypoint(patched).invoke(null, new Object(), effect(events, null, null), tip, true, 0f);
        assertEquals(List.of("getRequirements", "getUnmetRequirements"), events);
        assertNull(tip.body);
        assertTrue(tip.bullet.isEmpty());
    }

    @Test
    void emittedRc9PreservesThePublicModProtocolIncludingOverriddenAddPara() throws Exception {
        var rc = Fixture.load();
        var stock = runtime(rc);
        rc.bake();
        var patched = runtime(rc);
        var input = new String[]{"not a gas giant", "gas giant", "mod, gas giant", null};
        var expected = run(stock, input, new TooltipFixture(new NativeLabel(false)));
        for (var custom : List.of(new TooltipFixture(new NativeLabel(false)),
                new OverrideFixture(new NativeLabel(false)), new DerivedFixture(new NativeLabel(false)))) {
            var result = run(patched, input, custom);
            assertEquals("Not a gas giant, gas giant, mod, gas giant, null", result.tip.body);
            assertEquals(expected.tip.bullet, result.tip.bullet);
            assertEquals(expected.events, result.events);
            assertEquals(expected.original, result.original);
            assertEquals(1, result.label.searches);
            assertArrayEquals(expected.label.colors, result.label.colors);
            assertArrayEquals(expected.label.terms, result.label.terms);
            assertSame(result.originalArray, result.label.terms, "forward the original List.toArray result");
            assertTrue(((NativeLabel) result.label).renderer.writes.isEmpty());
            if (custom instanceof OverrideFixture override) assertEquals(1, override.overrides);
        }
    }

    @Test
    void emittedRc9TranslatesExactlyElevenLiteralsAndOneLiveRange() throws Exception {
        var rc = Fixture.load();
        rc.bake();
        var method = runtime(rc).getDeclaredMethod("cn$installRequirementDisplay", String.class);
        method.setAccessible(true);
        var fixed = new String[][]{{"not a gas giant", "非气态巨行星"}, {"not habitable", "不宜居住"},
                {"habitable", "宜居"}, {"gas giant", "气态巨行星"}, {"no atmosphere", "没有大气层"},
                {"no extreme weather", "没有极端气候"}, {"no extreme tectonic activity", "没有极端构造活动性"},
                {"no transplutonic ore deposits", "无稀有矿石矿床"}, {"no volatiles deposits", "无挥发物储量"},
                {"hot or extreme heat", "炎热或极端炎热"}, {"cold or extreme cold", "寒冷或极端寒冷"}};
        for (var pair : fixed) {
            assertEquals(pair[1], method.invoke(null, pair[0]));
            assertEquals(pair[1], method.invoke(null, MiscFixture.ucFirst(pair[0])));
            String unknown = "mod: " + pair[0];
            assertSame(unknown, method.invoke(null, unknown));
        }
        String initial = RepoFixture.CORONAL_TAP_RANGE;
        try {
            assertEquals("星冕分流器在 10 光年以内", method.invoke(null, initial));
            RepoFixture.CORONAL_TAP_RANGE = "coronal hypershunt within 27 light-years";
            assertEquals("星冕分流器在 27 光年以内", method.invoke(null, "Coronal hypershunt within 27 light-years"));
            assertSame(initial, method.invoke(null, initial));
            String near = "coronal hypershunt within 270 light-years";
            assertSame(near, method.invoke(null, near));
            for (var bad : List.of("", "-0", "+10", "27.5", "１２", "2147483648")) {
                String key = "coronal hypershunt within " + bad + " light-years";
                RepoFixture.CORONAL_TAP_RANGE = key;
                assertSame(key, method.invoke(null, key));
            }
        } finally {
            RepoFixture.CORONAL_TAP_RANGE = initial;
        }
    }

    private static Method recipe(String name, Class<?>... types) throws Exception {
        var method = InstallRequirementDisplayPatch.class.getDeclaredMethod(name, types);
        method.setAccessible(true);
        return method;
    }

    private static int[] project(String body, String layout, int[] ranges, String[] terms) throws Exception {
        return (int[]) recipe("cn$installReqProject", String.class, String.class, int[].class, String[].class)
                .invoke(null, body, layout, ranges, terms);
    }

    private static int[] ranges(String... segments) {
        int[] ranges = new int[segments.length * 2];
        int pos = 0;
        for (int i = 0; i < segments.length; i++) {
            ranges[2 * i] = pos;
            pos += segments[i].length();
            ranges[2 * i + 1] = pos;
            pos += 2;
        }
        return ranges;
    }

    private static List<String> bySlot(String text, int[] slots, int count) {
        assertNotNull(slots);
        assertEquals(text.length(), slots.length);
        var strings = new ArrayList<StringBuilder>();
        for (int i = 0; i < count; i++) strings.add(new StringBuilder());
        for (int p = 0; p < text.length(); p++) if (slots[p] >= 0) strings.get(slots[p]).append(text.charAt(p));
        return strings.stream().map(StringBuilder::toString).toList();
    }

    private static byte[] write(ClassNode node) {
        var writer = new ClassWriter(0);
        node.accept(writer);
        return writer.toByteArray();
    }

    private static ClassNode read(String jar, String entry) throws Exception {
        try (var zip = new ZipFile(jar); var in = zip.getInputStream(zip.getEntry(entry))) {
            return DisplayShadowMain.parse(new ClassReader(in));
        }
    }

    private record Fixture(DisplayShadowMain.ResolvedClass map, DisplayShadowMain.Symbols symbols,
                           ClassNode stock, ClassNode overlay, ClassNode tooltip, ClassNode label,
                           ClassNode renderer, ClassNode repo, ClassNode uiElement, ClassNode cargo, ClassNode search) {
        static Fixture load() throws Exception {
            var stock = System.getProperty("installReq.stock");
            assumeTrue(stock != null, "set installReq.stock, overlay, obf and common for the pinned RC9 fixture");
            var api = System.getProperty("installReq.overlay");
            var obf = System.getProperty("installReq.obf");
            var common = System.getProperty("installReq.common");
            assertNotNull(api);
            assertNotNull(obf);
            assertNotNull(common);
            var map = DisplayShadowMain.Symbols.load(MAPS.resolve("starfarer.api.jar.tiny")).owner(OWNER);
            var symbols = DisplayShadowMain.Symbols.load(MAPS.resolve("starfarer_obf.jar.tiny"));
            return new Fixture(map, symbols, read(stock, map.entry()), read(api, map.entry()),
                    read(obf, symbols.owner(ColonyWarningDisplayPatch.TOOLTIP).entry()),
                    read(obf, symbols.owner(ColonyWarningDisplayPatch.LABEL).entry()),
                    read(common, symbols.owner(ColonyWarningDisplayPatch.RENDERER).entry()), read(api, REPO + ".class"),
                    read(obf, UI_ELEMENT_PRODUCER + ".class"), read(obf, CARGO_PRODUCER + ".class"),
                    read(obf, PLANET_SEARCH_PRODUCER + ".class"));
        }

        InstallRequirementDisplayPatch.NativeUi preflight() {
            return InstallRequirementDisplayPatch.preflight(symbols, tooltip, label, renderer, repo, uiElement, cargo, search);
        }

        void bake() throws Exception {
            InstallRequirementDisplayPatch.apply(map, stock, overlay, preflight());
        }
    }

    private static Class<?> runtime(Fixture rc) {
        var target = rc.map.method(rc.overlay, TARGET, DESC);
        var remap = new SimpleRemapper(Map.ofEntries(
                Map.entry(INDUSTRY, "java/lang/Object"), Map.entry(EFFECT, Type.getInternalName(Effect.class)),
                Map.entry(LABEL, Type.getInternalName(Label.class)), Map.entry(TOOLTIP, Type.getInternalName(Tooltip.class)),
                Map.entry("com/fs/starfarer/api/util/Misc", Type.getInternalName(MiscFixture.class)),
                Map.entry(REPO, Type.getInternalName(RepoFixture.class)),
                Map.entry(rc.tooltip.name, Type.getInternalName(BaseTooltipFixture.class)),
                Map.entry(rc.label.name, Type.getInternalName(NativeLabel.class)),
                Map.entry(rc.renderer.name, Type.getInternalName(Renderer.class)),
                Map.entry(rc.renderer.name + ".int()Ljava/lang/String;", "layoutText"),
                Map.entry(rc.renderer.name + ".o00000([I)V", "setIndices"),
                Map.entry(rc.renderer.name + ".o00000([Z)V", "setMask"))) {
            @Override public Object mapValue(Object value) {
                // Rebind concrete identities while testing the same emitted class/name/loader checks.
                if (rc.uiElement.name.replace('/', '.').equals(value)) return FactoryFixture.class.getName();
                if (rc.cargo.name.replace('/', '.').equals(value)) return CargoFixture.class.getName();
                if (rc.search.name.replace('/', '.').equals(value)) return SearchFixture.class.getName();
                return super.mapValue(value);
            }
        };
        var writer = new ClassWriter(0);
        var visitor = new ClassRemapper(writer, remap);
        visitor.visit(V17, ACC_PUBLIC, SOURCE, null, "java/lang/Object", null);
        for (var method : rc.overlay.methods) if (method == target || method.name.startsWith("cn$install")) method.accept(visitor);
        visitor.visitEnd();
        var bytes = writer.toByteArray();
        BytecodeVerifier.verify(bytes);
        return new ClassLoader(InstallRequirementDisplayPatchTest.class.getClassLoader()) {
            Class<?> loadFixture() { return defineClass(SOURCE.replace('/', '.'), bytes, 0, bytes.length); }
        }.loadFixture();
    }

    private static Method entrypoint(Class<?> owner) throws Exception {
        return owner.getMethod("addReqsSection", Object.class, Effect.class, Tooltip.class, boolean.class, float.class);
    }

    private static Effect effect(List<String> events, List<String> reqs, List<String> unmet) {
        return new Effect() {
            @Override public List<String> getRequirements(Object industry) { events.add("getRequirements"); return reqs; }
            @Override public List<String> getUnmetRequirements(Object industry) { events.add("getUnmetRequirements"); return unmet; }
        };
    }

    private record Run(List<String> events, List<String> original, String[] originalArray, TooltipFixture tip, LabelFixture label) {}

    private static Run run(Class<?> owner, String[] input, LabelFixture label) throws Exception {
        return run(owner, input, new FactoryFixture(label));
    }

    private static Run run(Class<?> owner, String[] input, TooltipFixture tip) throws Exception {
        var events = new ArrayList<String>();
        var originalArray = new String[1][];
        var values = new ArrayList<>(Arrays.asList(input));
        List<String> reqs = new AbstractList<>() {
            @Override public int size() { return values.size(); }
            @Override public String get(int i) { return values.get(i); }
            @Override public String set(int i, String s) { events.add("set:" + i + ":" + s); return values.set(i, s); }
            @Override public <T> T[] toArray(T[] a) {
                events.add("toArray");
                T[] terms = super.toArray(a);
                originalArray[0] = (String[]) terms;
                return terms;
            }
        };
        var unmet = new ArrayList<>(List.of("not a gas giant")) {
            @Override public boolean contains(Object o) { events.add("contains:" + o); return super.contains(o); }
        };
        entrypoint(owner).invoke(null, new Object(), effect(events, reqs, unmet), tip, true, 3f);
        assertEquals(3f, tip.pad);
        return new Run(events, values, originalArray[0], tip, tip.label);
    }

    public interface Effect {
        List<String> getRequirements(Object industry);
        List<String> getUnmetRequirements(Object industry);
    }

    public interface Label {
        void setHighlight(String[] strings);
        void setHighlightColors(Color[] colors);
    }

    public interface Tooltip {
        void setBulletWidth(Float width);
        void setBulletColor(Color color);
        void setBulletedListMode(String mode);
        Label addPara(String text, Color color, float pad);
    }

    public static class LabelFixture implements Label {
        Color[] colors;
        int searches;
        String[] terms;
        @Override public void setHighlight(String[] strings) { assertNotNull(colors); searches++; terms = strings; }
        @Override public void setHighlightColors(Color[] colors) { this.colors = colors; }
    }

    public static final class NativeLabel extends LabelFixture {
        final Renderer renderer;
        final boolean mismatch;
        NativeLabel(boolean mismatch) { this(mismatch, new Renderer()); }
        NativeLabel(boolean mismatch, Renderer renderer) { this.mismatch = mismatch; this.renderer = renderer; }
        public Renderer getRenderer() { return renderer; }
        public void setHighlight(int start, int end) {
            assertNotNull(colors);
            assertEquals(-1, start);
            assertEquals(-1, end);
            renderer.writes.add("clear");
            renderer.mask = null;
        }
    }

    public static class Renderer {
        final List<String> writes = new ArrayList<>();
        String layout;
        boolean[] mask;
        int[] indices;
        public String layoutText() { return layout; }
        public void setIndices(int[] values) { writes.add("indices"); indices = values; }
        public void setMask(boolean[] values) { writes.add("mask"); mask = values; }
        int[] slots() {
            var result = indices.clone();
            for (int i = 0; i < result.length; i++) if (!mask[i]) result[i] = NONE;
            return result;
        }
    }

    private static final class OtherRenderer extends Renderer {}

    public static class TooltipFixture implements Tooltip {
        final List<Object> bullet = new ArrayList<>();
        final LabelFixture label;
        String body;
        float pad;
        TooltipFixture(LabelFixture label) { this.label = label; }
        @Override public void setBulletWidth(Float width) { bullet.add(width); }
        @Override public void setBulletColor(Color color) { bullet.add(color); }
        @Override public void setBulletedListMode(String mode) { bullet.add(mode); }
        @Override public Label addPara(String text, Color color, float pad) {
            body = text;
            this.pad = pad;
            if (label instanceof NativeLabel l) l.renderer.layout = (l.mismatch ? "!" : "") + text.replace("气态巨", "气态\n巨");
            return label;
        }
    }

    public static abstract class BaseTooltipFixture extends TooltipFixture {
        BaseTooltipFixture(LabelFixture label) { super(label); }
    }

    private static class FactoryFixture extends BaseTooltipFixture {
        FactoryFixture(LabelFixture label) { super(label); }
    }

    private static final class CargoFixture extends BaseTooltipFixture {
        CargoFixture(LabelFixture label) { super(label); }
    }

    private static final class SearchFixture extends BaseTooltipFixture {
        SearchFixture(LabelFixture label) { super(label); }
    }

    private static final class DerivedFixture extends FactoryFixture {
        DerivedFixture(LabelFixture label) { super(label); }
    }

    private static final class OverrideFixture extends BaseTooltipFixture {
        int overrides;
        OverrideFixture(LabelFixture label) { super(label); }
        @Override public Label addPara(String text, Color color, float pad) {
            overrides++;
            return super.addPara(text, color, pad);
        }
    }

    public static final class MiscFixture {
        public static Color getNegativeHighlightColor() { return Color.RED; }
        public static Color getBasePlayerColor() { return Color.CYAN; }
        public static Color getGrayColor() { return Color.GRAY; }
        public static String ucFirst(String s) { return s == null || s.isEmpty() ? s : s.substring(0, 1).toUpperCase(Locale.ROOT) + s.substring(1); }
    }

    public static final class RepoFixture {
        public static String CORONAL_TAP_RANGE = "coronal hypershunt within 10 light-years";
        public static int CORONAL_TAP_LIGHT_YEARS = 99;
    }
}
