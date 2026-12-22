package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.parse;
import static org.fossic.starsector.preprocessing.v3.MonthlyReportRowDisplayPatch.*;
import static org.junit.jupiter.api.Assertions.*;
import static org.junit.jupiter.api.Assumptions.assumeTrue;
import static org.objectweb.asm.Opcodes.*;

import java.lang.invoke.MethodHandles;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.zip.ZipFile;
import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.Type;
import org.objectweb.asm.commons.ClassRemapper;
import org.objectweb.asm.commons.SimpleRemapper;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.LabelNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.VarInsnNode;
import org.objectweb.asm.tree.analysis.Analyzer;
import org.objectweb.asm.tree.analysis.BasicVerifier;

class MonthlyReportRowDisplayPatchTest {
    private static final String ROW = "com/fs/starfarer/campaign/command/public";
    private static final String PANEL_SRC = "com/fs/starfarer/campaign/command/IntelIncomePanel";
    private static final String LABEL_SRC = "com/fs/starfarer/ui/oO0o";
    private static final String NODE_SRC = "ÓÔÔO00";
    private static final String STR = "Ljava/lang/String;";
    private static final String LABEL_DESC = "(" + STR + STR + ")L" + LABEL_SRC + ";";
    private static final String CTOR = "(" + NODE_DESC + "ZLcom/fs/starfarer/campaign/ui/Y;Lcom/fs/starfarer/campaign/Faction;)V";
    private static final int HELPERS = 5;
    @TempDir Path temp;

    @Test
    void preservesNativeLabelAndEntireRestOfClass() throws Exception {
        var map = mapping();
        byte[] stock = synthetic("stock font");
        byte[] overlay = synthetic("ordinary overlay font");
        var reader = new ClassReader(overlay);
        var patched = parse(reader);
        var label = ops(map.method(patched, METHOD, DESC)).get(45);
        var font = ops(map.method(patched, METHOD, DESC)).get(44);
        apply(map, parse(new ClassReader(stock)), patched);
        var instructions = ops(map.method(patched, METHOD, DESC));
        assertSame(label, instructions.get(48));
        assertSame(font, instructions.get(47));
        byte[] bytes = write(patched, reader);
        assertReversible(map, overlay, bytes);
        BytecodeVerifier.verify(bytes);
        var failure = assertThrows(IllegalArgumentException.class, () -> apply(map, parse(new ClassReader(stock)), patched));
        assertTrue(failure.getMessage().contains("helper already present"));
    }

    @Test
    void rejectsFontSlotOrOriginalLabelDriftEvenWhenStockAndOverlayAgree() throws Exception {
        var map = mapping();
        var stock = parse(new ClassReader(synthetic("stock")));
        var overlay = parse(new ClassReader(synthetic("overlay")));
        for (var clazz : List.of(stock, overlay)) ((VarInsnNode) ops(map.method(clazz, METHOD, DESC)).get(44)).var = 8;
        assertRejected(map, stock, overlay, "final name Label.create anchor");

        for (var clazz : List.of(stock, overlay)) {
            var code = ops(map.method(clazz, METHOD, DESC));
            ((VarInsnNode) code.get(44)).var = 9;
            ((MethodInsnNode) code.get(45)).name = "differentCreate";
        }
        assertRejected(map, stock, overlay, "final name Label.create anchor");
    }

    @Test
    void rejectsOverlayOnlyDriftAndEntryAtInsertionBoundary() throws Exception {
        var map = mapping();
        var stock = parse(new ClassReader(synthetic("stock")));
        var overlay = parse(new ClassReader(synthetic("overlay")));
        var method = map.method(overlay, METHOD, DESC);
        ((VarInsnNode) ops(method).get(44)).var = 8;
        assertRejected(map, stock, overlay, "unexpected RC9 method structure");
        ((VarInsnNode) ops(method).get(44)).var = 9;
        for (var clazz : List.of(stock, overlay)) {
            var m = map.method(clazz, METHOD, DESC);
            m.instructions.insertBefore(ops(m).get(44), new LabelNode());
        }
        assertRejected(map, stock, overlay, "entry point/frame");
    }

    @Test
    void rejectsRowThatNoLongerStoresTheNativeNodeArgument() throws Exception {
        var map = mapping();
        var stock = parse(new ClassReader(synthetic("stock")));
        var overlay = parse(new ClassReader(synthetic("overlay")));
        var ctor = overlay.methods.stream().filter(m -> m.name.equals("<init>")).findFirst().orElseThrow();
        ((VarInsnNode) ops(ctor).get(10)).var = 3;
        assertRejected(map, stock, overlay, "original FDNode argument");
    }

    @Test
    void projectsOnlyExactNodesAtNativeLabelArgument() throws Exception {
        var map = mapping();
        var stock = parse(new ClassReader(synthetic("stock font")));
        var patched = parse(new ClassReader(synthetic("fixture font")));
        apply(map, stock, patched);
        var writer = new ClassWriter(0);
        String relocated = getClass().getPackageName().replace('.', '/') + "/MonthlyReportRowFixture";
        patched.accept(new ClassRemapper(writer, new SimpleRemapper(Map.of(
                ROW, relocated, NODE, Type.getInternalName(NodeFixture.class), REPORT, Type.getInternalName(ReportFixture.class),
                TOOLTIP, Type.getInternalName(StockTooltip.class), MARKET, Type.getInternalName(MarketFixture.class),
                "com/fs/starfarer/api/ui/TooltipMakerAPI$TooltipCreator", Type.getInternalName(TooltipFixture.class),
                LABEL_SRC, Type.getInternalName(LabelFixture.class), "com/fs/starfarer/campaign/ui/Y", "java/lang/Object",
                "com/fs/starfarer/campaign/Faction", "java/lang/Object"))));
        var rowType = MethodHandles.lookup().defineClass(writer.toByteArray());
        var root = new NodeFixture();
        var colonies = root.add(ReportFixture.OUTPOSTS, "Colonies", ReportFixture.OUTPOSTS);
        var fleet = root.add(ReportFixture.FLEET, "Fleet", ReportFixture.FLEET);
        var market = colonies.add("historical-market", "Market", new MarketFixture() {});
        var hazard = market.add("incentives", "Hazard pay", ReportFixture.INCENTIVES);
        market.add("later", "Other expense", new Object());
        assertCaption(rowType, colonies, "殖民地");
        assertCaption(rowType, fleet, "舰队");
        assertCaption(rowType, hazard, "危险津贴");
        assertCaption(rowType, market.add("other-id", "Hazard pay", ReportFixture.INCENTIVES), "Hazard pay");
        assertCaption(rowType, root.add("mod-fleet", "Fleet", ReportFixture.FLEET), "Fleet");
        var crew = fleet.add(ReportFixture.CREW, "Active-duty crew payroll", ReportFixture.CREW);
        var reserve = fleet.add("node_id_reserve_crew", "Reserve crew payroll", "node_id_reserve_crew");
        assertCaption(rowType, crew, "在役船员工资");
        assertCaption(rowType, reserve, "Reserve crew payroll");
        assertCaption(rowType, fleet.add("mod-crew", "Active-duty crew payroll", ReportFixture.CREW), "Active-duty crew payroll");
        reserve.name = "Crew payroll";
        reserve.custom = ReportFixture.CREW;
        assertCaption(rowType, reserve, "Crew payroll");  // matching text and marker, wrong edge
        assertCaption(rowType, colonies.add(ReportFixture.CREW, "Crew payroll", ReportFixture.CREW), "Crew payroll");
        fleet.name = "舰队"; // old localizations may already have changed the parent caption
        crew.name = "Crew payroll";
        assertCaption(rowType, crew, "船员工资");
        crew.name = "船员工资";
        assertCaption(rowType, crew, "船员工资");
        crew.name = "在役船员工资";
        assertCaption(rowType, crew, "在役船员工资");
        crew.name = "Crew payroll";
        crew.custom2 = new Object();
        assertCaption(rowType, crew, "Crew payroll");
        crew.custom2 = null;
        crew.tooltipCreator = new TooltipFixture() {};
        assertCaption(rowType, crew, "Crew payroll");
        crew.tooltipCreator = new StockTooltip();
        fleet.children.remove(ReportFixture.CREW);
        assertCaption(rowType, crew, "Crew payroll"); // stale parent does not establish identity
        fleet.name = "Fleet";
        assertCaption(rowType, root.add("admin", "Alex (unassigned)", new Object()), "Alex (unassigned)");
        assertCaption(rowType, root.add("storage", "Market (ships & cargo)", new Object()), "Market (ships & cargo)");
        fleet.custom2 = new Object();
        assertCaption(rowType, fleet, "Fleet");
        fleet.custom2 = null;
        fleet.tooltipCreator = new TooltipFixture() {};
        assertCaption(rowType, fleet, "Fleet");
        fleet.tooltipCreator = new StockTooltip();
        fleet.name = null;
        assertCaption(rowType, fleet, null);
        fleet.name = "舰队";
        assertCaption(rowType, fleet, "舰队");
        market.custom = new Object();
        assertCaption(rowType, hazard, "Hazard pay");
        market.custom = new MarketFixture() {};
        colonies.children.remove("historical-market"); // stale FDNode.parent must not qualify
        assertCaption(rowType, hazard, "Hazard pay");
        root.children = new LinkedHashMap<>(root.children) {
            @Override public java.util.Set<Map.Entry<String, NodeFixture>> entrySet() {
                throw new AssertionError("must not call a Mod map override");
            }
        };
        assertCaption(rowType, colonies, "Colonies");
    }

    private static void assertCaption(Class<?> rowType, NodeFixture node, String caption) throws Exception {
        var name = node.name;
        var parent = node.parent;
        var parentOrder = List.copyOf(parent.children.keySet());
        var custom = node.custom;
        var custom2 = node.custom2;
        var tooltip = node.tooltipCreator;
        var children = new LinkedHashMap<>(node.children);
        var row = rowType.getConstructor(NodeFixture.class, boolean.class, Object.class, Object.class)
                .newInstance(node, false, null, null);
        try {
            rowType.getMethod("sizeChanged", float.class, float.class).invoke(row, 1f, 1f);
            assertEquals(new LabelFixture(caption, "fixture font"), LabelFixture.LAST.get());
        } finally {
            LabelFixture.LAST.remove();
        }
        assertSame(name, node.name);
        assertSame(parent, node.parent);
        assertEquals(parentOrder, List.copyOf(parent.children.keySet()));
        assertSame(custom, node.custom);
        assertSame(custom2, node.custom2);
        assertSame(tooltip, node.tooltipCreator);
        assertEquals(children, node.children);
    }

    public static class NodeFixture {
        LinkedHashMap<String, NodeFixture> children = new LinkedHashMap<>(16, 0.75f, true);
        public NodeFixture parent;
        public String name;
        public Object custom;
        public Object custom2;
        public TooltipFixture tooltipCreator;

        public LinkedHashMap<String, NodeFixture> getChildren() { return children; }

        NodeFixture add(String key, String name, Object custom) {
            var node = new NodeFixture();
            node.parent = this;
            node.name = name;
            node.custom = custom;
            node.tooltipCreator = new StockTooltip();
            children.put(key, node);
            return node;
        }
    }

    public static final class ReportFixture {
        public static final String OUTPOSTS = "node_id_outposts";
        public static final String FLEET = "node_id_fleet";
        public static final String CREW = "node_id_crew";
        public static final String INCENTIVES = "node_id_incentives";
    }

    public interface TooltipFixture {}
    public static final class StockTooltip implements TooltipFixture {}
    public interface MarketFixture {}

    public record LabelFixture(String caption, String font) {
        private static final ThreadLocal<LabelFixture> LAST = new ThreadLocal<>();

        public static LabelFixture create(String caption, String font) {
            var label = new LabelFixture(caption, font);
            assertNull(LAST.get(), "native label factory must be invoked once");
            LAST.set(label);
            return label;
        }
    }

    @Test
    void rejectsOldOrdinaryKeyAndAliasToItsPhysicalSite() throws Exception {
        var tiny = temp.resolve("crew-api.tiny");
        Files.writeString(tiny, "tiny\t2\t0\tobf\tintermediary\nc\t" + CORE_SCRIPT + "\tfixture/Core\n"
                + "\tm\t(I)V\treportEconomyTick\tfixtureTick\n", StandardCharsets.UTF_8);
        var manifest = temp.resolve("crew.writes.tsv");
        var original = "QWN0aXZlLWR1dHkgY3JldyBwYXlyb2xs";
        var translated = "5Zyo5b256Ii55ZGY5bel6LWE";
        for (var denied : List.of("000520\tfixture/Core\tfixtureTick\t(I)V\t181", "999999\tfixture/Core\tfixtureTick\t(I)V\t66")) {
            Files.writeString(manifest, "starfarer.api.jar#" + denied + "\t" + original + "\t" + translated + "\n", StandardCharsets.UTF_8);
            var error = assertThrows(IllegalArgumentException.class,
                    () -> OrdinaryShadowMain.readManifest(tiny, manifest, "starfarer.api.jar"));
            assertTrue(error.getMessage().contains("display-only crew payroll"));
        }
        Files.writeString(manifest, "starfarer.api.jar#999999\tfixture/Core\tfixtureTick\t(I)V\t181\t"
                + "UmVzZXJ2ZSBjcmV3IHBheXJvbGw=\t" + translated + "\n", StandardCharsets.UTF_8);
        assertDoesNotThrow(() -> OrdinaryShadowMain.readManifest(tiny, manifest, "starfarer.api.jar"));
    }

    // Opt in with directories containing the unmodified and currently replayed RC9 jars.
    @Test
    void windowsRc9StockAndFormalReplay() throws Exception {
        var stockDir = System.getProperty("monthlyRow.stock");
        var formalDir = System.getProperty("monthlyRow.formal");
        assumeTrue(stockDir != null && formalDir != null, "requires -DmonthlyRow.stock and -DmonthlyRow.formal");
        var map = mapping();
        for (var directory : List.of(stockDir, formalDir)) {
            var jar = Path.of(directory, "starfarer_obf.jar");
            var api = Path.of(directory, "starfarer.api.jar");
            var panel = parse(new ClassReader(read(jar, PANEL_SRC)));
            var label = parse(new ClassReader(read(jar, LABEL_SRC)));
            var report = parse(new ClassReader(read(api, REPORT)));
            var node = parse(new ClassReader(read(api, NODE)));
            preflight(map, panel, label, report, node);
            var stockApi = Path.of(stockDir, "starfarer.api.jar");
            var core = parse(new ClassReader(read(stockApi, CORE_SCRIPT)));
            checkCrewProducer(core);
            var tick = core.methods.stream().filter(m -> m.name.equals("reportEconomyTick") && m.desc.equals("(I)V"))
                    .findFirst().orElseThrow();
            ((LdcInsnNode) ops(tick).get(66)).cst = "moved or already modified";
            assertTrue(assertThrows(IllegalArgumentException.class, () -> checkCrewProducer(core))
                    .getMessage().contains("CREW production anchor"));
            var unmodified = parse(new ClassReader(read(Path.of(stockDir, "starfarer_obf.jar"), ROW)));
            var originalBytes = read(jar, ROW);
            var reader = new ClassReader(originalBytes);
            var patched = parse(reader);
            apply(map, unmodified, patched);
            var patchedBytes = write(patched, reader);
            assertReversible(map, originalBytes, patchedBytes);
            BytecodeVerifier.verify(patchedBytes);
            var getter = node.methods.stream().filter(m -> m.name.equals("getChildren")).findFirst().orElseThrow();
            getter.instructions.insertBefore(ops(getter).get(6), new VarInsnNode(ASTORE, 1));
            var failure = assertThrows(IllegalArgumentException.class, () -> preflight(map, panel, label, report, node));
            assertTrue(failure.getMessage().contains("read-only RC9 getter"));
        }
    }

    private static void assertRejected(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay, String message) {
        byte[] before = write(overlay, null);
        var error = assertThrows(IllegalArgumentException.class, () -> apply(map, stock, overlay));
        assertTrue(error.getMessage().contains(message), error.getMessage());
        assertArrayEquals(before, write(overlay, null), "a rejected target must be left intact");
    }

    static void assertReversible(DisplayShadowMain.ResolvedClass map, byte[] input, byte[] output) throws Exception {
        var original = parse(new ClassReader(input));
        var patched = parse(new ClassReader(output));
        var method = map.method(patched, METHOD, DESC);
        var code = ops(method);
        assertEquals(1233, code.size());
        assertEquals(1230, ops(map.method(original, METHOD, DESC)).size());
        var receiver = assertInstanceOf(VarInsnNode.class, code.get(44));
        assertEquals(ALOAD, receiver.getOpcode());
        assertEquals(0, receiver.var);
        var field = assertInstanceOf(FieldInsnNode.class, code.get(45));
        assertEquals(GETFIELD, field.getOpcode());
        assertEquals(ROW, field.owner);
        assertEquals(NODE_SRC, field.name);
        assertEquals(NODE_DESC, field.desc);
        var helper = assertInstanceOf(MethodInsnNode.class, code.get(46));
        assertCall(helper, ROW, HELPER, HELPER_DESC);
        assertCall(assertInstanceOf(MethodInsnNode.class, code.get(48)), LABEL_SRC, "create", LABEL_DESC);
        var stack = new Analyzer<>(new BasicVerifier()).analyze(patched.name, method);
        assertEquals(2, stack[method.instructions.indexOf(code.get(48))].getStackSize());
        assertEquals(original.methods.size() + HELPERS, patched.methods.size());
        for (var generated : patched.methods.subList(original.methods.size(), patched.methods.size())) {
            assertEquals(ACC_PRIVATE | ACC_STATIC | ACC_SYNTHETIC, generated.access);
            assertTrue(generated.name.startsWith("cn$monthlyReport"));
            assertTrue(ops(generated).stream().noneMatch(n -> n.getOpcode() == PUTFIELD || n.getOpcode() == PUTSTATIC));
        }
        patched.methods.subList(original.methods.size(), patched.methods.size()).clear();
        for (int i = 44; i <= 46; i++) method.instructions.remove(code.get(i));
        // Canonicalize both through an empty constant pool. Compare every field/method/attribute,
        // including native stack frames, branch operands, literals, and annotations.
        assertArrayEquals(write(original, null), write(patched, null));
    }

    private static void assertCall(MethodInsnNode call, String owner, String name, String desc) {
        assertEquals(INVOKESTATIC, call.getOpcode());
        assertFalse(call.itf);
        assertEquals(owner, call.owner);
        assertEquals(name, call.name);
        assertEquals(desc, call.desc);
    }

    DisplayShadowMain.ResolvedClass mapping() throws Exception {
        var path = temp.resolve("test.tiny");
        Files.writeString(path, "tiny\t2\t0\tobf\tintermediary\n"
                + "c\t" + ROW + "\t" + OWNER + "\n"
                + "\tf\t" + NODE_DESC + "\t" + NODE_SRC + "\t" + NODE_FIELD + "\n"
                + "\tm\t(FF)V\tsizeChanged\t" + METHOD + "\n"
                + "c\t" + PANEL_SRC + "\t" + PANEL + "\n"
                + "c\t" + LABEL_SRC + "\t" + LABEL + "\n"
                + "\tm\t" + LABEL_DESC + "\tcreate\t" + LABEL_CREATE + "\n", StandardCharsets.UTF_8);
        return DisplayShadowMain.Symbols.load(path).owner(OWNER);
    }

    static byte[] read(Path jar, String owner) throws Exception {
        try (var zip = new ZipFile(jar.toFile()); var stream = zip.getInputStream(zip.getEntry(owner + ".class"))) {
            return stream.readAllBytes();
        }
    }

    static byte[] write(ClassNode node, ClassReader reader) {
        var writer = reader == null ? new ClassWriter(0) : new ClassWriter(reader, 0);
        node.accept(writer);
        return writer.toByteArray();
    }

    private static byte[] synthetic(String font) {
        var writer = new ClassWriter(0);
        writer.visit(V17, ACC_PUBLIC, ROW, null, "java/lang/Object", null);
        writer.visitField(ACC_PRIVATE, NODE_SRC, NODE_DESC, null, null).visitEnd();
        var ctor = writer.visitMethod(ACC_PUBLIC, "<init>", CTOR, null, null);
        ctor.visitCode();
        ctor.visitVarInsn(ALOAD, 0);
        ctor.visitMethodInsn(INVOKESPECIAL, "java/lang/Object", "<init>", "()V", false);
        for (int i = 2; i < 9; i++) ctor.visitInsn(NOP);
        ctor.visitVarInsn(ALOAD, 0);
        ctor.visitVarInsn(ALOAD, 1);
        ctor.visitFieldInsn(PUTFIELD, ROW, NODE_SRC, NODE_DESC);
        ctor.visitInsn(RETURN);
        ctor.visitMaxs(2, 5);
        ctor.visitEnd();
        var row = writer.visitMethod(ACC_PUBLIC, "sizeChanged", "(FF)V", null, null);
        row.visitCode();
        for (int i = 0; i < 37; i++) row.visitInsn(NOP);
        row.visitLdcInsn(font);
        row.visitVarInsn(ASTORE, 9);
        row.visitVarInsn(ALOAD, 0);
        row.visitFieldInsn(GETFIELD, ROW, NODE_SRC, NODE_DESC);
        row.visitFieldInsn(GETFIELD, NODE, "name", STR);
        row.visitVarInsn(ASTORE, 10);
        row.visitVarInsn(ALOAD, 10);
        row.visitVarInsn(ALOAD, 9);
        row.visitMethodInsn(INVOKESTATIC, LABEL_SRC, "create", LABEL_DESC, false);
        row.visitVarInsn(ASTORE, 11);
        for (int i = 47; i < 1229; i++) row.visitInsn(NOP);
        row.visitInsn(RETURN);
        row.visitMaxs(2, 12);
        row.visitEnd();
        writer.visitEnd();
        return writer.toByteArray();
    }
}
