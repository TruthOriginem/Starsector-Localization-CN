package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.CommonManufacturerDisplayPatch.*;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.junit.jupiter.api.Assertions.*;
import static org.junit.jupiter.api.Assumptions.assumeTrue;
import static org.objectweb.asm.Opcodes.*;

import java.io.IOException;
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
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LabelNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.VarInsnNode;

class CommonManufacturerDisplayPatchTest {
    private static final String JAR = "starfarer_obf.jar";
    private static final String FS = "com/fs/starfarer/";
    private static final String CODEX = CodexHullmodTableDisplayPatch.CALLER;
    private record Site(String id, String method, String owner, String name, String desc, List<Integer> slots) {
        String mappedDesc() { return id.equals(CODEX) ? CodexHullmodTableDisplayPatch.SHOW_DESC : desc; }
        String original() { return id.equals(CODEX) || id.equals(TOOLTIP) ? "common" : "Common"; }
        List<AbstractInsnNode> code(ClassNode node) {
            return ops(node.methods.stream().filter(m -> name.equals(m.name) && desc.equals(m.desc))
                    .findFirst().orElseThrow());
        }
    }

    private static final List<Site> SITES = List.of(
            new Site(HULL, "method_000693", FS + "loading/ShipHullSpreadsheetLoader", "o00000", "()V", List.of(89, 95)),
            new Site(WEAPON, "method_000697", FS + "loading/WeaponSpreadsheetLoader", "new", "()V", List.of(100, 106)),
            new Site(HULLMOD, "method_000695", FS + "loading/SpecStore", "null",
                    "(Lcom/fs/starfarer/loading/ResourceLoaderState;)V", List.of(208, 214)),
            new Site(CODEX, "method_000411", FS + "codex2/CodexDetailPanel", "showDetail",
                    "(Lcom/fs/starfarer/api/impl/codex/CodexEntryPlugin;Lcom/fs/starfarer/codex2/CodexDialog;)V",
                    List.of(1432, 1929, 2208)),
            new Site(TOOLTIP, "method_000860", FS + "ui/impl/StandardTooltipV2$12", "createImpl", "(Z)V", List.of(144)));

    @TempDir Path temp;

    @Test
    void ordinaryManifestCannotAliasEitherSideOfAnyDedicatedSite() throws IOException {
        var tiny = temp.resolve("alias.tiny");
        var manifest = temp.resolve("writes.tsv");
        for (var s : SITES) {
            for (boolean alias : List.of(false, true)) {
                // An unrelated source isolates the intermediary check; an unrelated ID isolates the resolved check.
                String owner = alias ? s.owner : "other/Owner";
                String method = alias ? s.name : "other";
                String id = alias ? "alias/Owner" : s.id;
                String member = alias ? "alias" : s.method;
                String desc = alias ? s.desc : s.mappedDesc();
                Files.writeString(tiny, "tiny\t2\t0\tobf\tintermediary\nc\t" + owner + "\t" + id
                        + "\n\tm\t" + desc + "\t" + method + "\t" + member + "\n", StandardCharsets.UTF_8);
                String row = JAR + "#999998\t" + id + "\t" + member + "\t" + desc + "\t%d\tQQ==\tQg==\n";
                for (int at : s.slots) {
                    Files.writeString(manifest, row.formatted(at), StandardCharsets.UTF_8);
                    var error = assertThrows(IllegalArgumentException.class,
                            () -> OrdinaryShadowMain.readManifest(tiny, manifest, JAR));
                    assertTrue(error.getMessage().contains("reserved manufacturer operand"), error.getMessage());
                    Files.writeString(manifest, row.formatted(at + 1), StandardCharsets.UTF_8);
                    OrdinaryShadowMain.readManifest(tiny, manifest, JAR);
                }
            }
        }
    }

    @Test
    void reservesControlIdsRetiredHelpersAndBlueprintResourcesWithoutBlockingOrdinaryNeighbors() {
        for (String key : List.of("003672", "003673", "003677", "003678", "003680", "003681",
                "002419", "002428", "002431")) {
            assertThrows(IllegalArgumentException.class,
                    () -> checkOrdinaryBinding(JAR + "#" + key, "other", "alias", "()V", 1));
        }
        for (String helper : List.of("cn$addBlueprintTag", "cn$createCommonLabel", "cn$hullmodCommonLabel")) {
            assertThrows(IllegalArgumentException.class, () -> checkOrdinaryBinding("alias", "other", helper, "()V", 0));
        }
        record Row(String owner, int start) {}
        for (var row : List.of(new Row("Oo0O", 143), new Row("oOOO", 44), new Row("B", 75))) {
            for (int i : List.of(row.start, row.start + 1)) {
                assertThrows(IllegalArgumentException.class, () -> checkOrdinaryBinding("alias",
                        FS + "campaign/command/" + row.owner, "createRow", "()V", i));
            }
        }
        checkOrdinaryBinding(JAR + "#000703", FS + "campaign/command/B", "<init>", "()V", 112);
        checkOrdinaryBinding(JAR + "#003191", FS + "coreui/refit/L", "createRow", "()V", 111);
        checkOrdinaryBinding(JAR + "#003192", FS + "coreui/refit/L", "createRow", "()V", 137);
        checkOrdinaryBinding(JAR + "#004698", TOOLTIP, "method_000860", "(Z)V", 275);
        checkOrdinaryBinding(JAR + "#002422", CODEX, "method_000411", CodexHullmodTableDisplayPatch.SHOW_DESC, 1592);
    }

    @Test
    void realRc10OnlyTenOperandsChangeAndOrdinaryEvidenceKeepsAllOtherSites() throws Exception {
        var symbols = symbols();
        for (var s : SITES) {
            var map = symbols.owner(s.id);
            var stock = read(s.owner);
            var overlay = read(s.owner);
            if (s.id.equals(CODEX)) CodexHullmodTableDisplayPatch.caller(map, stock, overlay);
            // A same-text decoy in the same method must never be selected by scanning for Common/common.
            var code = s.code(overlay);
            var decoy = code.stream().filter(LdcInsnNode.class::isInstance).map(LdcInsnNode.class::cast)
                    .filter(l -> l.cst instanceof String && !s.original().equals(l.cst) && !"tech/manufacturer".equals(l.cst))
                    .findFirst().orElseThrow();
            decoy.cst = s.original();
            var original = serialize(overlay);
            var before = OrdinarySiteEvidence.capture(overlay);
            apply(map, stock, overlay);
            BytecodeVerifier.verify(serialize(overlay));
            var rows = OrdinarySiteEvidence.rebind(JAR, s.id, overlay, before);
            assertEquals(s.slots, rows.stream().filter(r -> r.after() == -1).map(OrdinarySiteEvidence.Row::before).toList());
            assertTrue(rows.stream().allMatch(r -> r.after() == -1 || r.before() == r.after()));
            assertThrows(IllegalArgumentException.class, () -> apply(map, stock, overlay));
            for (int at : s.slots) {
                assertEquals(s.original(), ((LdcInsnNode) s.code(stock).get(at)).cst);
                var literal = assertInstanceOf(LdcInsnNode.class, code.get(at));
                assertEquals("普通", literal.cst);
                literal.cst = s.original();
            }
            assertArrayEquals(original, serialize(overlay), s.owner);
        }
    }

    @Test
    void realRc10RejectsPartialDefaultsAndPredicateDriftBeforeAnyWrite() throws Exception {
        var symbols = symbols();
        for (var s : SITES) {
            var map = symbols.owner(s.id);
            var stock = read(s.owner);
            for (int at : s.slots) {
                var corrupt = read(s.owner);
                ((LdcInsnNode) s.code(corrupt).get(at)).cst = "普通";
                var unchanged = serialize(corrupt);
                assertThrows(IllegalArgumentException.class, () -> apply(map, stock, corrupt));
                assertArrayEquals(unchanged, serialize(corrupt));
                assertThrows(IllegalArgumentException.class, () -> apply(map, corrupt, stock));
            }
            if (s.original().equals("Common")) {
                int at = s.slots.get(0);
                rejectBoth(s, map, at - 1, i -> ((LdcInsnNode) i).cst = "designation");
                rejectBoth(s, map, at + 1, i -> ((MethodInsnNode) i).name = "getString");
                rejectBoth(s, map, at + 4, i -> ((MethodInsnNode) i).name = "isBlank");
                rejectBoth(s, map, at + 5, i -> ((JumpInsnNode) i).setOpcode(IFNE));
                rejectBoth(s, map, at + 5, CommonManufacturerDisplayPatchTest::retargetJump);
                rejectBoth(s, map, at + 7, i -> ((VarInsnNode) i).var++);
                rejectBoth(s, map, at + 10, i -> ((MethodInsnNode) i).name = "setDisplayName");
            } else {
                if (s.id.equals(CODEX)) {
                    rejectBoth(s, map, 1425, i -> ((VarInsnNode) i).var++);
                    rejectBoth(s, map, 2201, i -> ((MethodInsnNode) i).name = "getVariant");
                } else {
                    rejectBoth(s, map, 137, i -> ((FieldInsnNode) i).name = "other");
                }
                for (int at : s.slots) {
                    rejectBoth(s, map, at - 6, i -> ((MethodInsnNode) i).name = "getDisplayName");
                    rejectBoth(s, map, at - 3, i -> ((JumpInsnNode) i).setOpcode(IFNONNULL));
                    rejectBoth(s, map, at - 1, i -> ((MethodInsnNode) i).name = "trim");
                    rejectBoth(s, map, at + 1, i -> ((MethodInsnNode) i).name = "equalsIgnoreCase");
                    rejectBoth(s, map, at + 2, i -> ((JumpInsnNode) i).setOpcode(IFEQ));
                    rejectBoth(s, map, at + 2, CommonManufacturerDisplayPatchTest::retargetJump);
                    rejectBoth(s, map, at + (s.id.equals(TOOLTIP) ? 6 : 10),
                            i -> ((MethodInsnNode) i).name = "addDesignTypeParaWithHullSize");
                }
            }
        }
    }

    private static void retargetJump(AbstractInsnNode node) {
        var jump = (JumpInsnNode) node;
        var other = jump.label.getNext();
        while (!(other instanceof LabelNode)) other = other.getNext();
        jump.label = (LabelNode) other;
    }

    // Change both layers identically so the stock-shape comparison alone cannot reject the fixture.
    private static void rejectBoth(Site s, DisplayShadowMain.ResolvedClass map, int at,
                                   java.util.function.Consumer<AbstractInsnNode> change) throws IOException {
        var base = read(s.owner);
        var overlay = read(s.owner);
        change.accept(s.code(base).get(at));
        change.accept(s.code(overlay).get(at));
        assertThrows(IllegalArgumentException.class, () -> apply(map, base, overlay), s.owner + " @" + at);
    }

    private static DisplayShadowMain.Symbols symbols() throws IOException {
        var tiny = System.getProperty("classSuffix.tiny");
        assumeTrue(tiny != null && System.getProperty("classSuffix.stockObf") != null,
                "set classSuffix.tiny and classSuffix.stockObf for RC10");
        return DisplayShadowMain.Symbols.load(Path.of(tiny));
    }

    private static ClassNode read(String owner) throws IOException {
        try (var zip = new ZipFile(System.getProperty("classSuffix.stockObf"));
             var in = zip.getInputStream(zip.getEntry(owner + ".class"))) {
            return DisplayShadowMain.parse(new ClassReader(in));
        }
    }

    private static byte[] serialize(ClassNode node) {
        var writer = new ClassWriter(0);
        node.accept(writer);
        return writer.toByteArray();
    }
}
