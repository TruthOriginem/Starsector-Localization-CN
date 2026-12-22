package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.ColonyWarningDisplayPatch.*;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.junit.jupiter.api.Assertions.*;
import static org.junit.jupiter.api.Assumptions.assumeTrue;
import static org.objectweb.asm.Opcodes.INVOKEVIRTUAL;

import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.zip.ZipFile;
import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.junit.jupiter.api.Test;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;

class ColonyWarningDisplayPatchTest {
    private static final String BRIDGE = "控制着该星系。";
    private static final String RISK = "短期内被摧毁";
    private static final String SUFFIX = "在这里建立的殖民地很可能在" + RISK + "。";
    private static final Map<Integer, String> TARGETS = Map.of(182, BRIDGE, 184, SUFFIX, 209, RISK);

    @Test
    void riskHasExactlyOneMatchInTheTextAfterTheFaction() {
        checkText(BRIDGE, SUFFIX, RISK);
        checkText("占据这里。", "殖民地将被摧毁。", "被摧毁");
        for (String risk : List.of("", "　", "很快被摧毁")) {
            assertThrows(IllegalArgumentException.class, () -> checkText(BRIDGE, SUFFIX, risk));
        }
        assertThrows(IllegalArgumentException.class, () -> checkText(RISK + BRIDGE, SUFFIX, RISK));
    }

    @Test
    void rc10OrdinaryTranslationLeavesTheCommissionBranchAndBothHighlightCallsIntact() throws Exception {
        var stock = read("colony.stockObf");
        var overlay = read("colony.overlayObf");
        var original = create(stock);
        var target = create(overlay);
        DisplayShadowMain.requireStockShape(original, target, 422);
        var code = ops(target);
        var edits = edits(code);
        var snapshot = OrdinarySiteEvidence.capture(overlay);
        var before = bytes(overlay);
        derive(stock, Map.of());
        derive(overlay, edits);
        assertEquals(4, edits.size());
        assertEquals("", edits.get(code.get(177)));
        assertArrayEquals(before, bytes(overlay));
        var rows = OrdinarySiteEvidence.rebind("starfarer_obf.jar", "shadow/starfarer_obf/class_000195", overlay, snapshot);
        assertTrue(rows.stream().allMatch(row -> row.before() == row.after()));
        edits.forEach((literal, value) -> literal.cst = value);
        BytecodeVerifier.verify(bytes(overlay));
        checkResult(stock, overlay);
        var observed = DisplayShadowMain.parse(new ClassReader(bytes(overlay)));
        var readBack = ops(create(observed));
        restore(observed);
        assertEquals("This star system is claimed by ", text(readBack, 177));
        TARGETS.forEach((at, value) -> {
            assertEquals(value, text(readBack, at));
            ((LdcInsnNode) readBack.get(at)).cst = text(ops(original), at);
        });
        assertArrayEquals(before, bytes(observed));
        if (System.getProperty("colony.localizedObf") != null) checkResult(stock, read("colony.localizedObf"));
    }

    private static void checkResult(ClassNode stock, ClassNode localized) {
        assertEquals(stock.methods.size(), localized.methods.size());
        DisplayShadowMain.requireStockShape(create(stock), create(localized), 422);
        var code = ops(create(localized));
        assertEquals("", text(code, 177));
        TARGETS.forEach((at, value) -> assertEquals(value, text(code, at), "@" + at));
        assertEquals(INVOKEVIRTUAL, code.get(211).getOpcode());
        assertEquals("setHighlight", ((MethodInsnNode) code.get(211)).name);
        assertEquals("setHighlightColors", ((MethodInsnNode) code.get(224)).name);
        for (var faction : List.of("该星系由", "霸主", RISK, "The Independents", "自由的 Independent 殖民地")) {
            String paragraph = text(code, 177) + faction + text(code, 182) + text(code, 184);
            assertEquals(faction + "控制着该星系。在这里建立的殖民地很可能在短期内被摧毁。", paragraph);
            assertEquals(paragraph.length() - RISK.length() - 1, paragraph.indexOf(text(code, 209), faction.length()));
        }
    }

    @Test
    void rc10RejectsSplitGroupsWrongBranchesAndSearchDriftBeforeWriting() throws Exception {
        var node = read("colony.overlayObf");
        var code = ops(create(node));
        var commission = Map.of((LdcInsnNode) code.get(151), "委任分支", (LdcInsnNode) code.get(156), "，");
        var before = bytes(node);
        derive(node, commission);
        restore(node);
        for (String prefix : List.of("", "该星系由", " ")) {
            var explicit = edits(code);
            explicit.put((LdcInsnNode) code.get(177), prefix);
            assertThrows(IllegalArgumentException.class, () -> derive(node, explicit));
            assertThrows(IllegalArgumentException.class, () -> derive(node, Map.of((LdcInsnNode) code.get(177), prefix)));
        }
        for (int at : TARGETS.keySet()) {
            var noOp = edits(code);
            noOp.put((LdcInsnNode) code.get(at), text(code, at));
            assertThrows(IllegalArgumentException.class, () -> derive(node, noOp));
            assertFalse(noOp.containsKey(code.get(177)));
        }
        for (String risk : List.of("", "　", "很快被摧毁")) {
            var invalid = edits(code);
            invalid.put((LdcInsnNode) code.get(209), risk);
            assertThrows(IllegalArgumentException.class, () -> derive(node, invalid));
            assertFalse(invalid.containsKey(code.get(177)));
        }
        for (int missing : TARGETS.keySet()) {
            var changes = edits(code);
            changes.putAll(commission);
            changes.remove(code.get(missing));
            assertThrows(IllegalArgumentException.class, () -> derive(node, changes));
            assertFalse(changes.containsKey(code.get(177)));
        }
        assertArrayEquals(before, bytes(node));
        for (int at : List.of(180, 205, 211, 218, 222, 224)) {
            var call = (MethodInsnNode) code.get(at);
            var name = call.name;
            call.name = "drift";
            assertThrows(IllegalArgumentException.class, () -> derive(node, edits(code)), "@" + at);
            call.name = name;
        }
        ((LdcInsnNode) code.get(209)).cst = "drift";
        assertThrows(IllegalArgumentException.class, () -> derive(node, edits(code)));
    }

    @Test
    void rc10CanonicalRestoreRejectsMissingSpuriousOrCorruptDerivedWrites() throws Exception {
        var node = read("colony.overlayObf");
        var code = ops(create(node));
        var prefix = (LdcInsnNode) code.get(177);
        prefix.cst = "";
        assertThrows(IllegalArgumentException.class, () -> restore(node));
        assertThrows(IllegalArgumentException.class, () -> derive(node, edits(code)));
        edits(code).forEach((literal, value) -> literal.cst = value);
        for (String invalid : List.of("This star system is claimed by ", "该星系由", " ")) {
            prefix.cst = invalid;
            assertThrows(IllegalArgumentException.class, () -> restore(node));
            assertEquals(invalid, prefix.cst);
        }
        prefix.cst = "";
        ((LdcInsnNode) code.get(209)).cst = "eradicated in short order";
        assertThrows(IllegalArgumentException.class, () -> restore(node));
    }

    private static Map<LdcInsnNode, String> edits(List<AbstractInsnNode> code) {
        var changes = new HashMap<LdcInsnNode, String>();
        TARGETS.forEach((at, value) -> changes.put((LdcInsnNode) code.get(at), value));
        return changes;
    }

    private static String text(List<AbstractInsnNode> code, int at) {
        return (String) ((LdcInsnNode) code.get(at)).cst;
    }

    private static MethodNode create(ClassNode node) {
        return node.methods.stream().filter(m -> m.name.equals("createUI") && m.desc.equals("()V")).findFirst().orElseThrow();
    }

    private static ClassNode read(String property) throws Exception {
        var path = System.getProperty(property);
        assumeTrue(path != null, "set " + property + " for the RC10 fixture");
        try (var zip = new ZipFile(path); var in = zip.getInputStream(zip.getEntry(SOURCE + ".class"))) {
            var node = DisplayShadowMain.parse(new ClassReader(in));
            assertEquals(SOURCE, node.name);
            return node;
        }
    }

    private static byte[] bytes(ClassNode node) {
        var writer = new ClassWriter(0);
        node.accept(writer);
        return writer.toByteArray();
    }
}
