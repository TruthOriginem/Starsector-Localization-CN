package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.junit.jupiter.api.Assertions.*;
import static org.junit.jupiter.api.Assumptions.assumeTrue;
import static org.objectweb.asm.Opcodes.*;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.zip.ZipFile;
import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.tree.*;

class HullmodCommonDisplayPatchTest {
    @TempDir Path temp;

    @Test
    void emittedHelperConvertsOnlyExactCommonWithoutChangingOtherReferences() throws Exception {
        var writer = new ClassWriter(0);
        writer.visit(V17, ACC_PUBLIC, "HullmodTypeFixture", null, "java/lang/Object", null);
        HullmodCommonDisplayPatch.labelMethod().accept(writer);
        byte[] bytes = writer.toByteArray();
        BytecodeVerifier.verify(bytes);
        var generated = new ClassLoader() {
            Class<?> loadFixture() { return defineClass("HullmodTypeFixture", bytes, 0, bytes.length); }
        }.loadFixture();
        var call = generated.getDeclaredMethod(HullmodCommonDisplayPatch.HELPER, String.class);
        call.setAccessible(true);
        assertTrue(call.isSynthetic());
        assertEquals("普通", call.invoke(null, new String("Common")));
        for (var string : List.of("普通", "common", "cOmMoN", "Common ", " Common", "", "Threat", "Shrouded Dweller")) {
            var distinct = new String(string);
            assertSame(distinct, call.invoke(null, distinct), string);
        }
        assertNull(call.invoke(null, (Object) null));
    }

    @Test
    void oldKeysAndTheirSlotsCannotBeWrittenThroughOrdinaryBindings() {
        var h = HullmodCommonDisplayPatch.LOADER;
        var m = HullmodCommonDisplayPatch.LOAD;
        var d = HullmodCommonDisplayPatch.LOAD_DESC;
        for (var key : List.of("starfarer_obf.jar#003677", "starfarer_obf.jar#003678")) {
            assertThrows(IllegalArgumentException.class,
                    () -> HullmodCommonDisplayPatch.checkOrdinaryBinding(key, "unrelated", "other", "()V", 1));
        }
        for (int slot : new int[]{208, 214}) {
            assertThrows(IllegalArgumentException.class,
                    () -> HullmodCommonDisplayPatch.checkOrdinaryBinding("alias", h, m, d, slot));
        }
        assertDoesNotThrow(() -> HullmodCommonDisplayPatch.checkOrdinaryBinding("starfarer_obf.jar#003680", h, m, d, 220));
        assertDoesNotThrow(() -> HullmodCommonDisplayPatch.checkOrdinaryBinding("alias", h, m, "()V", 208));
    }

    @Test
    void realRc9ShapeAcceptsStockAndOrdinaryStringsAndReversesWholeClass() throws Exception {
        var fixture = realFixture();
        HullmodCommonDisplayPatch.checkPicker(fixture.rowMap, fixture.picker(), fixture.picker());
        HullmodCommonDisplayPatch.checkDefaults(fixture.loaderMap, fixture.loader(), fixture.loader());
        var original = fixture.row();
        var overlay = fixture.row();
        var target = fixture.method(overlay);
        // An unrelated ordinary String-LDC edit must survive. The literal actually inserted by this patch is fixed.
        var unrelated = ops(target).stream().filter(n -> n instanceof LdcInsnNode l && l.cst instanceof String text
                && !text.equals("---")).map(LdcInsnNode.class::cast).findFirst().orElseThrow();
        unrelated.cst = "普通管线保留测试";
        var baseline = bytes(overlay);
        int maxStack = target.maxStack, maxLocals = target.maxLocals;
        HullmodCommonDisplayPatch.apply(fixture.rowMap, original, overlay);
        assertEquals(317, ops(target).size());
        assertEquals(maxStack, target.maxStack);
        assertEquals(maxLocals, target.maxLocals);
        var actual = bytes(overlay);
        BytecodeVerifier.verify(actual);
        var after = DisplayShadowMain.parse(new ClassReader(actual));
        var method = fixture.method(after);
        var injected = assertInstanceOf(MethodInsnNode.class, ops(method).get(45));
        assertEquals(INVOKESTATIC, injected.getOpcode());
        assertEquals(after.name, injected.owner);
        assertEquals(HullmodCommonDisplayPatch.HELPER, injected.name);
        assertEquals(HullmodCommonDisplayPatch.HELPER_DESC, injected.desc);
        method.instructions.remove(injected);
        assertTrue(after.methods.removeIf(m -> m.name.equals(HullmodCommonDisplayPatch.HELPER)));
        assertArrayEquals(baseline, bytes(after));
    }

    @Test
    void realRc9GuardsRejectBothBaselineDriftAndOverlayOrBindingDrift() throws Exception {
        var f = realFixture();
        var row = f.row();
        var wrongColumn = f.row();
        var c = f.method(wrongColumn);
        c.instructions.set(ops(c).get(240), new InsnNode(ICONST_2));
        assertThrows(IllegalArgumentException.class, () -> HullmodCommonDisplayPatch.apply(f.rowMap, row, wrongColumn));
        assertMessage("label rendering", () -> HullmodCommonDisplayPatch.apply(f.rowMap, wrongColumn, wrongColumn));

        var wrongLocal = f.row();
        var l = f.method(wrongLocal);
        l.instructions.set(ops(l).get(118), new VarInsnNode(ALOAD, 6));
        assertMessage("escapes", () -> HullmodCommonDisplayPatch.apply(f.rowMap, wrongLocal, wrongLocal));

        var wrongRepair = f.row();
        ((LdcInsnNode) ops(f.method(wrongRepair)).get(80)).cst = "普通";
        assertMessage("repair-mode", () -> HullmodCommonDisplayPatch.apply(f.rowMap, row, wrongRepair));
        assertEquals(316, ops(f.method(wrongRepair)).size());

        var collision = f.row();
        collision.fields.add(new FieldNode(ACC_PRIVATE, HullmodCommonDisplayPatch.HELPER, "I", null, null));
        assertMessage("collision", () -> HullmodCommonDisplayPatch.apply(f.rowMap, row, collision));
        HullmodCommonDisplayPatch.apply(f.rowMap, row, row);
        assertMessage("collision", () -> HullmodCommonDisplayPatch.apply(f.rowMap, row, row));

        for (int slot : new int[]{208, 214}) {
            var loader = f.loader();
            var m = f.loaderMap.method(loader, HullmodCommonDisplayPatch.LOAD, HullmodCommonDisplayPatch.LOAD_DESC);
            ((LdcInsnNode) ops(m).get(slot)).cst = "普通";
            assertMessage("must remain", () -> HullmodCommonDisplayPatch.checkDefaults(f.loaderMap, f.loader(), loader));
        }

        var wrongPicker = f.picker();
        var update = f.pickerMap.method(wrongPicker, HullmodCommonDisplayPatch.UPDATE, "()V");
        ((TypeInsnNode) ops(update).get(193)).desc = "WrongHullmodRow";
        assertMessage("construct", () -> HullmodCommonDisplayPatch.checkPicker(f.rowMap, wrongPicker, wrongPicker));
    }

    @Test
    void codexBindingGuardRejectsOnlyHullmodKeyAndItsPredicateSlot() {
        var owner = HullmodCommonDisplayPatch.CODEX;
        var method = CodexHullmodTableDisplayPatch.SHOW;
        var desc = CodexHullmodTableDisplayPatch.SHOW_DESC;
        assertMessage("reserved Codex hullmod predicate", () -> HullmodCommonDisplayPatch.checkOrdinaryBinding(
                "starfarer_obf.jar#002419", "other", "other", "()V", 0));
        assertMessage("reserved Codex hullmod predicate", () -> HullmodCommonDisplayPatch.checkOrdinaryBinding(
                "starfarer_obf.jar#999999", owner, method, desc, 1432));
        assertDoesNotThrow(() -> HullmodCommonDisplayPatch.checkOrdinaryBinding(
                "starfarer_obf.jar#002428", owner, method, desc, 1929));
        assertDoesNotThrow(() -> HullmodCommonDisplayPatch.checkOrdinaryBinding(
                "starfarer_obf.jar#002431", owner, method, desc, 2208));
        assertDoesNotThrow(() -> HullmodCommonDisplayPatch.checkOrdinaryBinding(
                "starfarer_obf.jar#999999", owner, method, "()V", 1432));
    }

    @Test
    void realCodexPredicateCheckIsReadOnlyAndIgnoresBothUnrelatedCommonSlots() throws Exception {
        var fixture = realFixture();
        var stock = fixture.codex();
        var reviewed = System.getProperty("rc9.hullmod.reviewed");
        var overlay = reviewed == null ? fixture.codex() : fixture.read(Path.of(reviewed), fixture.codexMap);
        HullmodCommonDisplayPatch.checkCodexPredicate(fixture.codexMap, stock, overlay);
        var code = ops(fixture.codexMethod(overlay));
        ((LdcInsnNode) code.get(1929)).cst = "unrelated display A";
        ((LdcInsnNode) code.get(2208)).cst = "unrelated display B";
        var stockBefore = bytes(stock);
        var overlayBefore = bytes(overlay);
        HullmodCommonDisplayPatch.checkCodexPredicate(fixture.codexMap, stock, overlay);
        assertArrayEquals(stockBefore, bytes(stock));
        assertArrayEquals(overlayBefore, bytes(overlay));
    }

    @Test
    void realCodexPredicateRejectsGetterLowercaseCompareAndBranchDrift() throws Exception {
        var f = realFixture();
        assertCodexDrift(f, 1426, n -> ((MethodInsnNode) n).name = "getDisplayName");
        assertCodexDrift(f, 1431, n -> ((MethodInsnNode) n).name = "trim");
        assertCodexDrift(f, 1432, n -> ((LdcInsnNode) n).cst = "普通");
        assertCodexDrift(f, 1433, n -> ((MethodInsnNode) n).name = "equalsIgnoreCase");
        assertCodexDrift(f, 1429, n -> ((JumpInsnNode) n).setOpcode(IFNONNULL));
        assertCodexDrift(f, 1434, n -> ((JumpInsnNode) n).setOpcode(IFEQ));
        assertCodexDrift(f, 1440, n -> ((VarInsnNode) n).var = 21);
        var shifted = f.codex();
        var body = f.codexMethod(shifted);
        var code = ops(body);
        var wrongSkip = new LabelNode();
        body.instructions.insertBefore(code.get(1435), wrongSkip);
        ((JumpInsnNode) code.get(1434)).label = wrongSkip;
        assertMessage("#002419", () -> HullmodCommonDisplayPatch.checkCodexPredicate(f.codexMap, f.codex(), shifted));
    }

    private static void assertCodexDrift(Fixture f, int at, java.util.function.Consumer<AbstractInsnNode> mutate) throws Exception {
        var drifted = f.codex();
        mutate.accept(ops(f.codexMethod(drifted)).get(at));
        assertMessage("#002419", () -> HullmodCommonDisplayPatch.checkCodexPredicate(f.codexMap, f.codex(), drifted));
        assertMessage("#002419", () -> HullmodCommonDisplayPatch.checkCodexPredicate(f.codexMap, drifted, f.codex()));
    }

    private static void assertMessage(String fragment, org.junit.jupiter.api.function.Executable run) {
        var error = assertThrows(IllegalArgumentException.class, run);
        assertTrue(error.getMessage().contains(fragment), error.getMessage());
    }

    private Fixture realFixture() throws Exception {
        var stock = System.getProperty("rc9.hullmod.stock");
        assumeTrue(stock != null, "provide -Drc9.hullmod.stock=<stock starfarer_obf.jar> for real RC9 checks");
        var tiny = temp.resolve("hullmod-common.tiny");
        Files.writeString(tiny, """
                tiny\t2\t0\tobf\tintermediary
                c\tcom/fs/starfarer/coreui/refit/for\t%s
                \tm\t()V\tcreateRow\t%s
                c\tcom/fs/starfarer/coreui/refit/ModPickerDialogV3\t%s
                \tm\t()V\tupdateTable\t%s
                c\tcom/fs/starfarer/loading/SpecStore\t%s
                \tm\t%s\tô00000\t%s
                c\tcom/fs/starfarer/codex2/CodexDetailPanel\t%s
                \tm\t(Lcom/fs/starfarer/api/impl/codex/CodexEntryPlugin;Lcom/fs/starfarer/codex2/CodexDialog;)V\tshowDetail\t%s
                c\tcom/fs/starfarer/codex2/CodexDialog\tshadow/starfarer_obf/class_000235
                """.formatted(HullmodCommonDisplayPatch.OWNER, HullmodCommonDisplayPatch.ROW, HullmodCommonDisplayPatch.PICKER,
                HullmodCommonDisplayPatch.UPDATE, HullmodCommonDisplayPatch.LOADER, HullmodCommonDisplayPatch.LOAD_DESC,
                HullmodCommonDisplayPatch.LOAD, HullmodCommonDisplayPatch.CODEX, CodexHullmodTableDisplayPatch.SHOW),
                StandardCharsets.UTF_8);
        var symbols = DisplayShadowMain.Symbols.load(tiny);
        return new Fixture(Path.of(stock), symbols.owner(HullmodCommonDisplayPatch.OWNER),
                symbols.owner(HullmodCommonDisplayPatch.PICKER), symbols.owner(HullmodCommonDisplayPatch.LOADER),
                symbols.owner(HullmodCommonDisplayPatch.CODEX));
    }

    private record Fixture(Path jar, DisplayShadowMain.ResolvedClass rowMap,
                           DisplayShadowMain.ResolvedClass pickerMap, DisplayShadowMain.ResolvedClass loaderMap,
                           DisplayShadowMain.ResolvedClass codexMap) {
        ClassNode row() throws Exception { return read(rowMap); }
        ClassNode picker() throws Exception { return read(pickerMap); }
        ClassNode loader() throws Exception { return read(loaderMap); }
        ClassNode codex() throws Exception { return read(codexMap); }
        MethodNode codexMethod(ClassNode codex) {
            return codexMap.method(codex, CodexHullmodTableDisplayPatch.SHOW, CodexHullmodTableDisplayPatch.SHOW_DESC);
        }
        MethodNode method(ClassNode row) { return rowMap.method(row, HullmodCommonDisplayPatch.ROW, "()V"); }
        private ClassNode read(DisplayShadowMain.ResolvedClass owner) throws Exception { return read(jar, owner); }
        private ClassNode read(Path archive, DisplayShadowMain.ResolvedClass owner) throws Exception {
            try (var zip = new ZipFile(archive.toFile()); var stream = zip.getInputStream(zip.getEntry(owner.entry()))) {
                return DisplayShadowMain.parse(new ClassReader(stream));
            }
        }
    }

    private static byte[] bytes(ClassNode node) {
        var writer = new ClassWriter(0);
        node.accept(writer);
        return writer.toByteArray();
    }
}
