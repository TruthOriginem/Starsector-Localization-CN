package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.requireStockShape;
import static org.fossic.starsector.preprocessing.v3.InstallRequirementDisplayPatch.*;
import static org.junit.jupiter.api.Assertions.*;
import static org.junit.jupiter.api.Assumptions.assumeTrue;
import static org.objectweb.asm.Opcodes.*;

import java.awt.Color;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.zip.ZipFile;
import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.junit.jupiter.api.Test;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.Type;
import org.objectweb.asm.commons.ClassRemapper;
import org.objectweb.asm.commons.SimpleRemapper;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.IntInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;

public class InstallRequirementDisplayPatchTest {
    private static final List<String> LABELS = List.of("非气态巨行星", "不宜居住", "宜居", "气态巨行星", "没有大气层",
            "没有极端气候", "没有极端构造活动性", "无稀有矿石矿床", "无挥发物储量", "炎热或极端炎热", "寒冷或极端寒冷");
    private static final String LEFT = "星冕分流器在 ";
    private static final String RIGHT = " 光年以内";
    private static final String RANGE = LEFT + 10 + RIGHT;
    private static final String STOCK = "installReq.stock";
    private static final String INPUT = "installReq.overlay";
    private static final String RELEASE = "installReq.localizedApi";

    @Test
    void allTwelveKeysMustBeDistinctIncludingTheAssembledRange() {
        checkLabels(LABELS, LEFT, 10, RIGHT);
        for (String replacement : List.of("", "　", LABELS.get(1), RANGE)) {
            var values = new ArrayList<>(LABELS);
            values.set(0, replacement);
            assertThrows(IllegalArgumentException.class, () -> checkLabels(values, LEFT, 10, RIGHT));
        }
        assertThrows(IllegalArgumentException.class, () -> checkLabels(LABELS, " ", 10, RIGHT));
        assertThrows(IllegalArgumentException.class, () -> checkLabels(LABELS, LEFT, 10, ""));
        assertThrows(IllegalArgumentException.class, () -> checkLabels(LABELS, LEFT + "10", 10, RIGHT));
    }

    @Test
    void rc10OnlyThirteenInitializerStringsAndTheOrdinaryBulletChange() throws Exception {
        var repo = read(INPUT, REPO);
        var plugin = read(INPUT, SOURCE);
        var base = read(INPUT, BASE);
        var plan = edits(init(repo));
        assertEquals(13, plan.size());
        translate(repo, plan);
        translate(plugin, Map.of(ldc(ops(section(plugin)), 99), "所需环境："));
        checkResult(repo, plugin, base);
        checkProducers(INPUT);
        if (System.getProperty(RELEASE) != null) {
            checkResult(read(RELEASE, REPO), read(RELEASE, SOURCE), read(RELEASE, BASE));
            checkProducers(RELEASE);
        }
    }

    private static void checkProducers(String property) throws Exception {
        for (int index : List.of(4, 5, 6, 7, 8, 9, 10, 11, 14)) {
            String owner = REPO + "$1$" + index;
            var original = method(read(STOCK, owner), "getSimpleReqs");
            var actual = method(read(property, owner), "getSimpleReqs");
            requireStockShape(original, actual, ops(original).size());
            assertTrue(strings(actual).isEmpty(), owner);
            assertTrue(ops(actual).stream().anyMatch(n -> n instanceof FieldInsnNode f && f.getOpcode() == GETSTATIC
                    && f.owner.equals(REPO) && f.desc.equals("Ljava/lang/String;")), owner);
        }
    }

    private static void translate(ClassNode node, Map<LdcInsnNode, String> changes) {
        var before = bytes(node);
        var sites = OrdinarySiteEvidence.capture(node);
        verify(node, changes);
        assertArrayEquals(before, bytes(node));
        var evidence = OrdinarySiteEvidence.rebind("starfarer.api.jar", node.name, node, sites);
        assertTrue(evidence.stream().allMatch(row -> row.before() == row.after()));
        changes.forEach((literal, value) -> literal.cst = value);
        BytecodeVerifier.verify(bytes(node));
    }

    private static void checkResult(ClassNode repo, ClassNode plugin, ClassNode base) throws Exception {
        var stockRepo = read(STOCK, REPO);
        var stockPlugin = read(STOCK, SOURCE);
        verify(stockRepo, Map.of());
        verify(stockPlugin, Map.of());
        verify(base, Map.of());
        assertEquals(stockRepo.methods.size(), repo.methods.size());
        assertEquals(stockPlugin.methods.size(), plugin.methods.size());
        requireStockShape(method(stockRepo, "<clinit>"), method(repo, "<clinit>"), 131);
        requireStockShape(section(stockPlugin), section(plugin), 123);
        var original = init(stockRepo);
        var code = init(repo);
        var plan = edits(original);
        for (int i = 0; i < original.size(); i++) {
            if (original.get(i) instanceof LdcInsnNode l && l.cst instanceof String text) {
                assertEquals(plan.getOrDefault(l, text), ldc(code, i).cst, "@" + i);
            }
        }
        var paragraph = ops(section(plugin));
        assertEquals("所需环境：", ldc(paragraph, 99).cst);
        assertEquals(", ", ldc(paragraph, 43).cst);
        assertEquals("setHighlight", ((MethodInsnNode) paragraph.get(116)).name);
        var stockBase = read(STOCK, BASE);
        for (var m : base.methods) {
            if (!Set.of("getUnmetRequirements", "getConditionsRelatedToRequirements").contains(m.name)) continue;
            var stock = stockBase.methods.stream().filter(o -> o.name.equals(m.name) && o.desc.equals(m.desc)).findFirst().orElseThrow();
            requireStockShape(stock, m, ops(stock).size());
            assertEquals(strings(stock).stream().map(l -> l.cst).toList(), strings(m).stream().map(l -> l.cst).toList());
        }
        checkBusinessLogic(repo, base);
        checkTooltip(plugin);
    }

    @Test
    void rc10RejectsPartialTranslationKeyEditsAndDriftBeforeMutation() throws Exception {
        var repo = read(INPUT, REPO);
        var code = init(repo);
        var before = bytes(repo);
        for (var site : edits(code).keySet()) {
            var partial = edits(code);
            partial.remove(site);
            assertThrows(IllegalArgumentException.class, () -> verify(repo, partial));
        }
        for (int at : List.of(53, 57, 61, 65, 69, 89, 93, 97, 107)) {
            var plan = edits(code);
            plan.put(ldc(code, at), "错误的业务键");
            assertThrows(IllegalArgumentException.class, () -> verify(repo, plan));
        }
        assertArrayEquals(before, bytes(repo));
        for (int at : List.of(1, 5, 23, 28, 33)) {
            var field = (FieldInsnNode) code.get(at);
            String name = field.name;
            field.name = "wrong";
            assertThrows(IllegalArgumentException.class, () -> verify(repo, edits(code)));
            field.name = name;
        }
        ((IntInsnNode) code.get(22)).operand++;
        assertThrows(IllegalArgumentException.class, () -> verify(repo, edits(code)));
        var base = read(INPUT, BASE);
        for (var m : base.methods) {
            if (!Set.of("getUnmetRequirements", "getConditionsRelatedToRequirements").contains(m.name)) continue;
            for (var id : strings(m)) assertThrows(IllegalArgumentException.class, () -> verify(base, Map.of(id, "宜居")));
        }
        var plugin = read(INPUT, SOURCE);
        var body = ops(section(plugin));
        assertThrows(IllegalArgumentException.class, () -> verify(plugin, Map.of(ldc(body, 43), "、")));
        ((MethodInsnNode) body.get(116)).name = "wrong";
        assertThrows(IllegalArgumentException.class, () -> verify(plugin, Map.of()));
    }

    private static List<LdcInsnNode> strings(MethodNode method) {
        return ops(method).stream().filter(n -> n instanceof LdcInsnNode l && l.cst instanceof String)
                .map(LdcInsnNode.class::cast).toList();
    }

    private static Map<LdcInsnNode, String> edits(List<AbstractInsnNode> code) {
        var plan = new HashMap<LdcInsnNode, String>();
        for (int i = 0; i < LABELS.size(); i++) plan.put(ldc(code, 2 * i), LABELS.get(i));
        plan.put(ldc(code, 26), LEFT);
        plan.put(ldc(code, 30), RIGHT);
        return plan;
    }

    private static LdcInsnNode ldc(List<AbstractInsnNode> code, int at) { return (LdcInsnNode) code.get(at); }
    private static List<AbstractInsnNode> init(ClassNode node) { return ops(method(node, "<clinit>")); }
    private static MethodNode section(ClassNode node) { return method(node, "addReqsSection"); }
    private static MethodNode method(ClassNode node, String name) {
        return node.methods.stream().filter(m -> m.name.equals(name)).findFirst().orElseThrow();
    }

    private static ClassNode read(String property, String owner) throws Exception {
        var path = System.getProperty(property);
        assumeTrue(path != null, "set " + property + " for RC10 API fixtures");
        try (var zip = new ZipFile(path); var in = zip.getInputStream(zip.getEntry(owner + ".class"))) {
            var node = DisplayShadowMain.parse(new ClassReader(in));
            assertEquals(owner, node.name);
            return node;
        }
    }

    private static byte[] bytes(ClassNode node) {
        var writer = new ClassWriter(0);
        node.accept(writer);
        return writer.toByteArray();
    }

    // Execute the RC10 initializer and consumer methods, substituting only the game environment.
    // The final item registry would otherwise initialize every special item through Global.getSettings().
    private static void checkBusinessLogic(ClassNode repo, ClassNode base) throws Exception {
        var loader = new FixtureLoader();
        var init = new ClassWriter(0);
        repo.accept(new ClassRemapper(init, new SimpleRemapper(REPO + "$1", "java/util/HashMap")));
        var fields = loader.load(init);
        assertEquals(10, fields.getField("CORONAL_TAP_LIGHT_YEARS").getInt(null));
        assertEquals(RANGE, fields.getField("CORONAL_TAP_RANGE").get(null));
        var terms = new ArrayList<String>();
        var code = init(repo);
        for (int i = 1; i <= 21; i += 2) terms.add((String) fields.getField(((FieldInsnNode) code.get(i)).name).get(null));
        assertEquals(LABELS, terms);
        terms.add(RANGE);
        terms.add("habitable"); // An unrelated Mod string isn't the localized field or a new condition ID.
        String market = "com/fs/starfarer/api/campaign/econ/MarketAPI";
        var writer = new ClassWriter(0);
        var visitor = new ClassRemapper(writer, new SimpleRemapper(Map.of(
                INDUSTRY, Type.getInternalName(Industry.class), market, Type.getInternalName(Market.class),
                market + "$SurveyLevel", Type.getInternalName(Survey.class),
                "com/fs/starfarer/api/campaign/PlanetAPI", Type.getInternalName(Planet.class),
                "org/lwjgl/util/vector/Vector2f", "java/lang/Float",
                "com/fs/starfarer/api/util/Pair", Type.getInternalName(Tap.class),
                "com/fs/starfarer/api/impl/campaign/econ/impl/PopulationAndInfrastructure", Type.getInternalName(Tap.class))));
        String parent = Type.getInternalName(Inputs.class);
        visitor.visit(V17, ACC_PUBLIC, BASE, null, parent, null);
        var ctor = visitor.visitMethod(ACC_PUBLIC, "<init>", "()V", null, null);
        ctor.visitCode();
        ctor.visitVarInsn(ALOAD, 0);
        ctor.visitMethodInsn(INVOKESPECIAL, parent, "<init>", "()V", false);
        ctor.visitInsn(RETURN);
        ctor.visitMaxs(1, 1);
        ctor.visitEnd();
        for (var method : base.methods) {
            if (Set.of("getRequirements", "getUnmetRequirements", "getConditionsRelatedToRequirements").contains(method.name)) {
                method.accept(visitor);
            }
        }
        visitor.visitEnd();
        var effect = (Inputs) loader.load(writer).getConstructor().newInstance();
        effect.terms = terms.toArray(String[]::new);
        Industry habitable = () -> new World(Set.of("habitable", "very_hot", "extreme_weather", "rare_ore_sparse"), false, 10f);
        Industry gas = () -> new World(Set.of("very_cold", "no_atmosphere", "volatiles_trace", "extreme_tectonic_activity"), true, 11f);
        assertEquals(List.of("不宜居住", "气态巨行星", "没有大气层", "没有极端气候", "无稀有矿石矿床", "寒冷或极端寒冷"),
                effect.getUnmetRequirements(habitable, false));
        assertEquals(List.of("非气态巨行星", "宜居", "没有极端构造活动性", "无挥发物储量", "炎热或极端炎热", RANGE),
                effect.getUnmetRequirements(gas, true));
        effect.terms = new String[]{"宜居", "不宜居住", RANGE};
        assertEquals(Set.of("habitable"), effect.getConditionsRelatedToRequirements(habitable));
        fields.getField("CORONAL_TAP_LIGHT_YEARS").setInt(null, 11);
        assertEquals(List.of("宜居"), effect.getUnmetRequirements(gas, false));
        assertEquals(RANGE, fields.getField("CORONAL_TAP_RANGE").get(null));
    }

    public interface Industry { Market getMarket(); }
    public interface Planet { boolean isGasGiant(); }
    public enum Survey { PRELIMINARY, FULL }
    public interface Market {
        Survey getSurveyLevel();
        boolean hasCondition(String id);
        Planet getPlanetEntity();
        Float getLocationInHyperspace();
    }
    public record World(Set<String> ids, boolean gas, Float distance) implements Market {
        public Survey getSurveyLevel() { return Survey.FULL; }
        public boolean hasCondition(String id) { return ids.contains(id); }
        public Planet getPlanetEntity() { return () -> gas; }
        public Float getLocationInHyperspace() { return distance; }
    }
    public static class Tap {
        public Object two;
        public static Tap getNearestCoronalTap(Float distance, boolean ignored) {
            var pair = new Tap();
            pair.two = distance;
            return pair;
        }
    }
    public abstract static class Inputs {
        String[] terms;
        public String[] getSimpleReqs(Industry industry) { return terms; }
        public abstract List<String> getUnmetRequirements(Industry industry, boolean survey);
        public abstract Set<String> getConditionsRelatedToRequirements(Industry industry);
    }

    private static void checkTooltip(ClassNode plugin) throws Exception {
        var writer = new ClassWriter(0);
        var visitor = new ClassRemapper(writer, new SimpleRemapper(Map.of(
                INDUSTRY, "java/lang/Object", EFFECT, Type.getInternalName(Effect.class),
                TOOLTIP, Type.getInternalName(Tooltip.class), LABEL, Type.getInternalName(Label.class),
                "com/fs/starfarer/api/util/Misc", Type.getInternalName(MiscFixture.class))));
        visitor.visit(V17, ACC_PUBLIC, SOURCE, null, "java/lang/Object", null);
        section(plugin).accept(visitor);
        visitor.visitEnd();
        var type = new FixtureLoader().load(writer);
        var tip = new RecordingTooltip();
        var terms = new ArrayList<>(List.of("mod, gas giant", "非气态巨行星", "气态巨行星", RANGE, "非气态巨行星"));
        var effect = new Effect() {
            public List<String> getRequirements(Object industry) { return terms; }
            public List<String> getUnmetRequirements(Object industry) { return List.of("非气态巨行星"); }
        };
        type.getMethod("addReqsSection", Object.class, Effect.class, Tooltip.class, boolean.class, float.class)
                .invoke(null, new Object(), effect, tip, true, 3f);
        assertEquals(Arrays.asList("所需环境：", null), tip.bullets);
        assertEquals("Mod, gas giant, 非气态巨行星, 气态巨行星, " + RANGE + ", 非气态巨行星", tip.body);
        assertEquals("Mod, gas giant", terms.get(0));
        assertArrayEquals(terms.toArray(String[]::new), tip.terms);
        assertArrayEquals(new Color[]{Color.CYAN, Color.RED, Color.CYAN, Color.CYAN, Color.RED}, tip.colors);
    }

    private static class FixtureLoader extends ClassLoader {
        FixtureLoader() { super(InstallRequirementDisplayPatchTest.class.getClassLoader()); }
        Class<?> load(ClassWriter writer) {
            var bytes = writer.toByteArray();
            return defineClass(null, bytes, 0, bytes.length);
        }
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
    public static class RecordingTooltip implements Tooltip, Label {
        final List<String> bullets = new ArrayList<>();
        String body;
        String[] terms;
        Color[] colors;
        public void setBulletWidth(Float width) { assertEquals(70f, width); }
        public void setBulletColor(Color color) { assertEquals(Color.GRAY, color); }
        public void setBulletedListMode(String mode) { bullets.add(mode); }
        public Label addPara(String text, Color color, float pad) { body = text; return this; }
        public void setHighlight(String[] strings) { assertNotNull(colors); terms = strings; }
        public void setHighlightColors(Color[] colors) { this.colors = colors; }
    }
    public static class MiscFixture {
        public static Color getNegativeHighlightColor() { return Color.RED; }
        public static Color getBasePlayerColor() { return Color.CYAN; }
        public static Color getGrayColor() { return Color.GRAY; }
        public static String ucFirst(String s) { return s.substring(0, 1).toUpperCase(Locale.ROOT) + s.substring(1); }
    }
}
