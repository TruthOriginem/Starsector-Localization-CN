package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.parse;
import static org.fossic.starsector.preprocessing.v3.MonthlyReportRowDisplayPatch.*;
import static org.junit.jupiter.api.Assertions.*;
import static org.junit.jupiter.api.Assumptions.assumeTrue;
import static org.objectweb.asm.Opcodes.*;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import java.util.function.Consumer;
import java.util.zip.ZipFile;
import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.Label;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.VarInsnNode;

class MonthlyReportRowDisplayPatchTest {
    private static final String API = "starfarer.api.jar";
    private static final Path TINY = Path.of("../data/mappings/jar/tiny/0.98.5a-RC10/windows/display/" + API + ".tiny");
    private static final String STR = "Ljava/lang/String;";
    private static final String PRODUCTION = "doCustomProduction";
    private static final String END = "reportEconomyMonthEnd";
    private static final String TICK = "reportEconomyTick";
    private static final Map<String, String> EXPECTED = Map.of(PRODUCTION + 638, "殖民地", END + 66, "危险津贴",
            TICK + 46, "舰队", TICK + 66, "在役船员工资", TICK + 181, "后备船员工资", TICK + 380, "殖民地");
    @TempDir Path temp;

    @Test
    void onlyChangesSixCaptionsEvenWithSameTextElsewhere() throws Exception {
        var stock = fixture();
        var overlay = fixture();
        literal(overlay, TICK, 233).cst = "陆战队员工资";
        verifyEdit(stock, overlay);
        assertEquals("Fleet", literal(overlay, TICK, 146).cst);
        assertEquals("陆战队员工资", literal(overlay, TICK, 233).cst);
        assertEquals("incentives", literal(overlay, END, 61).cst);
    }

    @Test
    void rejectsDriftBeforeWritingAnyCaption() throws Exception {
        var map = DisplayShadowMain.Symbols.load(TINY).owner(OWNER);
        for (var change : List.<Consumer<ClassNode>>of(
                c -> literal(c, END, 61).cst = "node_id_incentives",
                c -> literal(c, TICK, 181).cst = "Active-duty crew payroll",
                c -> ((VarInsnNode) ops(method(c, TICK)).get(171)).var = 8,
                c -> ((FieldInsnNode) ops(method(c, TICK)).get(375)).name = "FLEET",
                c -> ((FieldInsnNode) ops(method(c, TICK)).get(381)).name = "icon",
                c -> ((FieldInsnNode) ops(method(c, TICK)).get(383)).name = "CREW",
                c -> ((FieldInsnNode) ops(method(c, PRODUCTION)).get(635)).name = "icon")) {
            var stock = fixture();
            var overlay = fixture();
            change.accept(stock);
            change.accept(overlay);
            var before = bytes(overlay);
            assertThrows(IllegalArgumentException.class, () -> apply(map, stock, overlay));
            assertArrayEquals(before, bytes(overlay));
        }
        var overlay = fixture();
        literal(overlay, TICK, 380).cst = "殖民地";
        assertThrows(IllegalArgumentException.class, () -> apply(map, fixture(), overlay));
        assertEquals("Colonies", literal(overlay, PRODUCTION, 638).cst);
    }

    @Test
    void guardsResolvedSitesAliasesAndRetiredKeysButAllowsOrdinaryPayroll() throws Exception {
        var tiny = temp.resolve("alias.tiny");
        Files.writeString(tiny, "tiny\t2\t0\tobf\tintermediary\nc\t" + CORE_SCRIPT + "\tfixture/Core\n"
                + "\tm\t(I)V\treportEconomyTick\ttick\n\tm\t()V\treportEconomyMonthEnd\tend\n"
                + "\tm\t()V\tdoCustomProduction\tprod\n", StandardCharsets.UTF_8);
        var manifest = temp.resolve("writes.tsv");
        var prefix = API + "#999999\tfixture/Core\t";
        var suffix = "\tRmxlZXQ=\t6Iiw6Zif\n";
        for (var site : List.of("prod\t()V\t638", "end\t()V\t61", "end\t()V\t66", "tick\t(I)V\t46",
                "tick\t(I)V\t66", "tick\t(I)V\t181", "tick\t(I)V\t380")) {
            Files.writeString(manifest, prefix + site + suffix, StandardCharsets.UTF_8);
            var error = assertThrows(IllegalArgumentException.class, () -> OrdinaryShadowMain.readManifest(tiny, manifest, API));
            assertTrue(error.getMessage().contains("reserved producer site"), error.getMessage());
        }
        for (var id : List.of("000511", "000516", "000519", "000520", "000523")) {
            assertThrows(IllegalArgumentException.class, () -> checkOrdinaryBinding(API + "#" + id, CORE_SCRIPT, TICK, "(I)V", 55));
        }
        for (var helper : List.of("cn$monthlyReportRowLabel", "cn$monthlyReportStockParent")) {
            for (var row : List.of("patch/MonthlyReportRow", "com/fs/starfarer/campaign/command/O")) {
                assertThrows(IllegalArgumentException.class, () -> checkOrdinaryBinding("starfarer_obf.jar#999999", row, helper, "()V", 0));
            }
        }
        assertThrows(IllegalArgumentException.class, () -> checkOrdinaryBinding(API + "#999999", OWNER, "method_000092", "(I)V", 181));
        Files.writeString(manifest, prefix + "tick\t(I)V\t233" + suffix, StandardCharsets.UTF_8);
        assertDoesNotThrow(() -> OrdinaryShadowMain.readManifest(tiny, manifest, API));
    }

    // monthlyRow.formal is the structured input, before the display pass.
    @Test
    void windowsRc10StockAndFormalReplay() throws Exception {
        var stock = System.getProperty("monthlyRow.stock");
        var formal = System.getProperty("monthlyRow.formal");
        assumeTrue(stock != null && formal != null, "requires -DmonthlyRow.stock and -DmonthlyRow.formal");
        for (var directory : List.of(stock, formal)) {
            var overlay = readCore(directory);
            verifyEdit(readCore(stock), overlay);
            BytecodeVerifier.verify(bytes(overlay));
        }
    }

    private static ClassNode readCore(String directory) throws Exception {
        try (var zip = new ZipFile(Path.of(directory, API).toFile());
             var input = zip.getInputStream(zip.getEntry(CORE_SCRIPT + ".class"))) {
            return parse(new ClassReader(input));
        }
    }

    private static void verifyEdit(ClassNode stock, ClassNode overlay) throws Exception {
        var map = DisplayShadowMain.Symbols.load(TINY).owner(OWNER);
        var before = bytes(overlay);
        var sites = OrdinarySiteEvidence.capture(overlay);
        apply(map, stock, overlay);
        var result = parse(new ClassReader(bytes(overlay)));
        var rows = OrdinarySiteEvidence.rebind(API, OWNER, overlay, sites);
        assertEquals(6, rows.stream().filter(row -> row.after() == -1).count());
        for (var row : rows) {
            String caption = EXPECTED.get(row.method() + row.before());
            if (caption == null) {
                assertEquals(row.before(), row.after());
            } else {
                assertEquals(-1, row.after());
                var site = literal(result, row.method(), row.before());
                assertEquals(caption, site.cst);
                site.cst = row.source();
            }
        }
        // Reverting just the six operands restores all methods, including dynamic names and accounting.
        assertArrayEquals(before, bytes(result));
        assertThrows(IllegalArgumentException.class, () -> apply(map, stock, overlay));
    }

    private static byte[] bytes(ClassNode node) {
        var writer = new ClassWriter(0);
        node.accept(writer);
        return writer.toByteArray();
    }

    private static MethodNode method(ClassNode node, String name) {
        return node.methods.stream().filter(m -> name.equals(m.name)).findFirst().orElseThrow();
    }

    private static LdcInsnNode literal(ClassNode node, String method, int at) {
        return (LdcInsnNode) ops(method(node, method)).get(at);
    }

    private static ClassNode fixture() {
        var node = new ClassNode();
        node.visit(V17, ACC_PUBLIC, CORE_SCRIPT, null, "java/lang/Object", null);
        var prod = new MethodNode(ACC_PUBLIC, PRODUCTION, "()V", null, null);
        caption(prod, 625, 6, 0, 31, "OUTPOSTS", "Colonies");
        finish(node, prod, 778);
        var end = new MethodNode(ACC_PUBLIC, END, "()V", null, null);
        caption(end, 55, 1, 6, 7, "INCENTIVES", "Hazard pay");
        finish(node, end, 308);
        var tick = new MethodNode(ACC_PUBLIC, TICK, "(I)V", null, null);
        caption(tick, 36, 6, 0, 7, "FLEET", "Fleet");
        caption(tick, 55, 6, 7, 8, "CREW", "Active-duty crew payroll");
        pad(tick, 146);
        tick.visitLdcInsn("Fleet");
        tick.visitInsn(POP);
        caption(tick, 170, 6, 7, 12, "RESERVE_CREW", "Reserve crew payroll");
        pad(tick, 233);
        tick.visitLdcInsn("Marine payroll");
        tick.visitInsn(POP);
        caption(tick, 370, 6, 0, 15, "OUTPOSTS", "Colonies");
        finish(node, tick, 785);
        return node;
    }

    private static void caption(MethodNode m, int start, int report, int parent, int node, String marker, String text) {
        pad(m, start);
        m.visitVarInsn(ALOAD, report);
        if (parent != 0) m.visitVarInsn(ALOAD, parent);
        m.visitInsn(ICONST_1);
        m.visitTypeInsn(ANEWARRAY, "java/lang/String");
        m.visitInsn(DUP);
        m.visitInsn(ICONST_0);
        if (marker.equals("INCENTIVES")) m.visitLdcInsn("incentives");
        else m.visitFieldInsn(GETSTATIC, REPORT, marker, STR);
        m.visitInsn(AASTORE);
        m.visitMethodInsn(INVOKEVIRTUAL, REPORT, "getNode", "(" + (parent == 0 ? "" : NODE_DESC) + "[" + STR + ")" + NODE_DESC, false);
        m.visitVarInsn(ASTORE, node);
        var done = new Label();
        if (m.name.equals(PRODUCTION)) {
            m.visitVarInsn(ALOAD, node);
            m.visitFieldInsn(GETFIELD, NODE, "name", STR);
            m.visitJumpInsn(IFNONNULL, done);
        }
        m.visitVarInsn(ALOAD, node);
        m.visitLdcInsn(text);
        m.visitFieldInsn(PUTFIELD, NODE, "name", STR);
        m.visitVarInsn(ALOAD, node);
        m.visitFieldInsn(GETSTATIC, REPORT, marker, STR);
        m.visitFieldInsn(PUTFIELD, NODE, "custom", "Ljava/lang/Object;");
        if (m.name.equals(PRODUCTION)) m.visitLabel(done);
    }

    private static void pad(MethodNode m, int offset) {
        for (int i = ops(m).size(); i < offset; i++) m.visitInsn(NOP);
    }

    private static void finish(ClassNode node, MethodNode m, int size) {
        pad(m, size - 1);
        m.visitInsn(RETURN);
        m.visitMaxs(6, 32);
        node.methods.add(m);
    }
}
