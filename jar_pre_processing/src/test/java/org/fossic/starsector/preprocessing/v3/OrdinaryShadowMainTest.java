package org.fossic.starsector.preprocessing.v3;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Base64;
import java.util.List;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;
import java.util.zip.ZipOutputStream;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.Opcodes;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.LdcInsnNode;

class OrdinaryShadowMainTest {
    private static final String JAR = "starfarer_obf.jar";
    private static final String DESC = "()Ljava/lang/String;";
    private static final String OWNER = "shadow/class_1";
    private static final String METHOD = "method_1";

    @TempDir Path temp;
    private Path input;
    private Path output;
    private Path tiny;
    private Path manifest;

    @BeforeEach
    void prepare() throws IOException {
        input = Files.createDirectory(temp.resolve("patched")).resolve(JAR);
        output = Files.createDirectory(temp.resolve("isolated")).resolve(JAR);
        tiny = temp.resolve("map.tiny");
        manifest = temp.resolve("writes.tsv");
        Files.writeString(tiny, "tiny\t2\t0\tobf\tintermediary\nc\tfoo/A\t" + OWNER
                + "\n\tm\t" + DESC + "\tx\t" + METHOD + "\n");
        try (var zip = new ZipOutputStream(Files.newOutputStream(input))) {
            var writer = new ClassWriter(0);
            writer.visit(Opcodes.V17, Opcodes.ACC_PUBLIC, "foo/A", null, "java/lang/Object", null);
            var m = writer.visitMethod(Opcodes.ACC_PUBLIC | Opcodes.ACC_STATIC, "x", DESC, null, null);
            m.visitCode();
            m.visitLdcInsn("Shared");
            m.visitInsn(Opcodes.POP);
            m.visitLdcInsn("Shared");
            m.visitInsn(Opcodes.ARETURN);
            m.visitMaxs(1, 0);
            m.visitEnd();
            writer.visitEnd();
            zip.putNextEntry(new ZipEntry("foo/A.class"));
            zip.write(writer.toByteArray());
            zip.closeEntry();
            zip.putNextEntry(new ZipEntry("data.txt"));
            zip.write("unchanged".getBytes(StandardCharsets.UTF_8));
            zip.closeEntry();
        }
    }

    @Test
    void usesIntermediaryNameAndChangesOnlyOneSharedLiteralOperand() throws IOException {
        Files.writeString(manifest, row("000001", "2", "Shared", "译文"));
        assertEquals(1, OrdinaryShadowMain.run(input, tiny, manifest, output));
        assertEquals(List.of("Shared", "Shared"), strings(input));
        assertEquals(List.of("Shared", "译文"), strings(output));
        assertThrows(IllegalArgumentException.class, () -> OrdinaryShadowMain.run(input, tiny, manifest, output));
    }

    @Test
    void rejectsResolvedDisplaySitesEvenWithUnrelatedTinyAliases() throws IOException {
        String show = "(Lcom/fs/starfarer/api/impl/codex/CodexEntryPlugin;Lcom/fs/starfarer/codex2/CodexDialog;)V";
        for (int at : List.of(1432, 1592, 1601, 1929, 2208)) {
            rejectAlias(JAR, "com/fs/starfarer/codex2/CodexDetailPanel", "showDetail", show, at);
        }
        rejectAlias("starfarer.api.jar", "com/fs/starfarer/api/impl/campaign/missions/cb/BaseCustomBounty",
                "callAction", BountyMapTargetDisplayPatch.ACTION_DESC, 178);
        for (var name : List.of("cn$codexHullmodTitle", "cn$keyboardDisplayName", "cn$bountyMapLabelText", "cn$intelTagDisplay")) {
            rejectAlias(JAR, "foo/A", name, DESC, 0);
        }
    }

    @Test
    void rejectsAliasedFirstReleaseDefaultsAndLocationIdentity() throws IOException {
        String loading = "com/fs/starfarer/loading/";
        for (int at : List.of(89, 95)) rejectAlias(JAR, loading + "ShipHullSpreadsheetLoader", "o00000", "()V", at);
        for (int at : List.of(100, 106)) rejectAlias(JAR, loading + "WeaponSpreadsheetLoader", "new", "()V", at);
        for (int at : List.of(208, 214)) {
            rejectAlias(JAR, loading + "SpecStore", "null", "(Lcom/fs/starfarer/loading/ResourceLoaderState;)V", at);
        }
        rejectAlias(JAR, "com/fs/starfarer/ui/impl/StandardTooltipV2$12", "createImpl", "(Z)V", 144);
        String api = "starfarer.api.jar";
        String core = "com/fs/starfarer/api/impl/campaign/CoreScript";
        rejectAlias(api, core, "doCustomProduction", "()V", 638);
        for (int at : List.of(61, 66)) rejectAlias(api, core, "reportEconomyMonthEnd", "()V", at);
        for (int at : List.of(46, 66, 181, 380)) rejectAlias(api, core, "reportEconomyTick", "(I)V", at);
        for (int at : List.of(10, 12, 14)) rejectAlias(api, "com/fs/starfarer/api/util/Misc", "<clinit>", "()V", at);
        rejectAlias(JAR, "com/fs/starfarer/campaign/CampaignEngine", "<init>", "()V", 185);
        for (int at : List.of(6, 11)) {
            rejectAlias(JAR, "com/fs/starfarer/campaign/BaseLocation", "getDisplayName", "()Ljava/lang/String;", at);
        }
    }

    @Test
    void rejectsAliasedTagAndDesignChecksInBothSizeRows() throws IOException {
        for (int at : List.of(32, 43)) {
            rejectAlias("starfarer.api.jar", "com/fs/starfarer/api/util/Misc", "addDesignTypeParaWithHullSize",
                    "(Lcom/fs/starfarer/api/ui/TooltipMakerAPI;Ljava/lang/String;"
                            + "Lcom/fs/starfarer/api/fleet/FleetMemberAPI;F)Lcom/fs/starfarer/api/ui/LabelAPI;", at);
        }
        for (int at : List.of(38, 49)) {
            rejectAlias(JAR, "com/fs/starfarer/prototype/Utils", "o00000",
                    "(Lcom/fs/starfarer/api/fleet/FleetMemberAPI;)Lcom/fs/starfarer/ui/d;", at);
        }
    }

    @Test
    void protectsOrderSwitchAndGridComparisonsAfterTinyResolution() throws IOException {
        rejectAlias(JAR, "com/fs/starfarer/ui/impl/O", "<init>", "(Lcom/fs/starfarer/combat/new/B;)V", 423);
        rejectAlias(JAR, "com/fs/starfarer/ui/intnew", "<init>",
                "(Ljava/lang/String;Ljava/lang/String;Lcom/fs/graphics/Sprite;)V", 31);
        for (int at : List.of(8, 23)) {
            rejectAlias(JAR, "com/fs/starfarer/ui/_", "add",
                    "(IILjava/lang/String;Ljava/lang/String;Lcom/fs/starfarer/api/combat/MutableStat;ZZ)"
                            + "Lcom/fs/starfarer/ui/_$o;", at);
        }
    }

    @Test
    void weaponComparisonLabelsMustNotTriggerShipStatFormatting() throws IOException {
        String desc = "(Lcom/fs/starfarer/loading/specs/BaseWeaponSpec;Lcom/fs/starfarer/campaign/CharacterStats;"
                + "Lcom/fs/starfarer/combat/entities/ship/E;Lcom/fs/starfarer/ui/impl/CargoTooltipFactory$o;)"
                + "Lcom/fs/starfarer/ui/impl/StandardTooltipV2Expandable;";
        Files.writeString(tiny, "tiny\t2\t0\tobf\tintermediary\nc\tcom/fs/starfarer/ui/impl/CargoTooltipFactory\t" + OWNER
                + "\n\tm\t" + desc + "\to00000\t" + METHOD + "\n");
        for (int at : List.of(1168, 1211)) {
            String prefix = String.join("\t", JAR + "#999998", OWNER, METHOD, desc, Integer.toString(at),
                    base64(at == 1168 ? "Ordnance points" : "Range")) + "\t";
            for (String text : List.of("Travel Speed", "MANEUVERABILITY")) {
                Files.writeString(manifest, prefix + base64(text) + "\n");
                assertThrows(IllegalArgumentException.class, () -> OrdinaryShadowMain.readManifest(tiny, manifest, JAR));
            }
            Files.writeString(manifest, prefix + base64(at == 1168 ? "装配点数" : "武器射程") + "\n");
            OrdinaryShadowMain.readManifest(tiny, manifest, JAR);
        }
    }

    @Test
    void retiredIntelTagKeysCannotBeReassignedToOtherLiterals() throws IOException {
        for (var id : List.of("005065", "005066", "005067", "005068")) {
            Files.writeString(manifest, row(id, "2", "Shared", "译文"));
            assertThrows(IllegalArgumentException.class, () -> OrdinaryShadowMain.readManifest(tiny, manifest, JAR));
        }
    }

    private void rejectAlias(String jar, String owner, String method, String desc, int at) throws IOException {
        Files.writeString(tiny, "tiny\t2\t0\tobf\tintermediary\nc\t" + owner + "\t" + OWNER
                + "\n\tm\t" + desc + "\t" + method + "\t" + METHOD + "\n");
        Files.writeString(manifest, String.join("\t", jar + "#999998", OWNER, METHOD, desc,
                Integer.toString(at), base64("Shared"), base64("译文")) + "\n");
        assertThrows(IllegalArgumentException.class, () -> OrdinaryShadowMain.readManifest(tiny, manifest, jar));
    }

    @Test
    void translatesBothSharedLiteralOperandsIndependently() throws IOException {
        Files.writeString(manifest, row("000001", "0", "Shared", "甲译文")
                + row("000002", "2", "Shared", "乙译文"));
        assertEquals(2, OrdinaryShadowMain.run(input, tiny, manifest, output));
        assertEquals(List.of("Shared", "Shared"), strings(input));
        assertEquals(List.of("甲译文", "乙译文"), strings(output));
    }

    @Test
    void rejectsDriftWrongOpcodeAndDuplicateTargetWithoutPublishing() throws IOException {
        for (var bad : List.of(row("000001", "2", "Other", "译文"), row("000001", "1", "Shared", "译文"),
                row("000001", "2", "Shared", "译文") + row("000002", "2", "Shared", "别的译文"))) {
            Files.writeString(manifest, bad);
            assertThrows(IllegalArgumentException.class, () -> OrdinaryShadowMain.run(input, tiny, manifest, output));
            assertFalse(Files.exists(output));
            try (var children = Files.list(output.getParent())) { assertEquals(0, children.count()); }
        }
    }

    @Test
    void rejectsAnAmbiguousIntermediaryClass() throws IOException {
        Files.writeString(tiny, Files.readString(tiny) + "c\tfoo/B\t" + OWNER + "\n");
        Files.writeString(manifest, row("000001", "2", "Shared", "译文"));
        assertThrows(IllegalArgumentException.class, () -> OrdinaryShadowMain.run(input, tiny, manifest, output));
        assertFalse(Files.exists(output));
    }

    @Test
    void rejectsOrdinaryWritesToDetailLabelsAndComparisons() throws IOException {
        tiny = Path.of("../data/mappings/jar/tiny/0.98.5a-RC10/windows/display", JAR + ".tiny");
        checkProtected(214, "method_000373", "()V", 348, 361);
        checkProtected(216, "method_000377", "()V", 365, 378, 446, 531, 1617, 1630, 1698);
        checkProtected(216, "formatDetailStat", "(IILjava/lang/String;Lcom/fs/starfarer/api/combat/StatBonus;FFZZZ)V",
                86, 110);
        checkProtected(216, "formatDetailManeuverability",
                "(IILjava/lang/String;Ljava/lang/String;Lcom/fs/starfarer/api/combat/MutableStat;Z)V", 23);
    }

    private void checkProtected(int owner, String method, String desc, int... positions) throws IOException {
        for (int at : positions) {
            var key = JAR + "#002160";
            Files.writeString(manifest, String.join("\t", key, "shadow/starfarer_obf/class_000" + owner,
                    method, desc, Integer.toString(at), base64("显示"), base64("改写")));
            var error = assertThrows(IllegalArgumentException.class,
                    () -> OrdinaryShadowMain.readManifest(tiny, manifest, JAR));
            assertEquals("display-owned ship or wing operand: " + key, error.getMessage());
        }
    }

    private String linkedRow(boolean autosave, String translation) throws IOException {
        var symbols = DisplayShadowMain.Symbols.load(tiny);
        var owner = autosave ? AutosaveTitleDisplayPatch.MANAGER : "shadow/starfarer_obf/class_000447";
        var method = autosave ? AutosaveTitleDisplayPatch.SAVE : "method_000746";
        var desc = symbols.tree().getClass(owner, symbols.mid()).getMethods().stream()
                .filter(m -> method.equals(m.getName(symbols.mid()))).findFirst().orElseThrow().getDesc(symbols.mid());
        return String.join("\t", autosave ? AutosaveTitleDisplayPatch.KEY : KeyboardNameDisplayPatch.SOURCE,
                owner, method, desc, autosave ? "366" : "2", base64(autosave ? "Autosaving..." : "<none>"),
                base64(translation)) + "\n";
    }

    @Test
    void rejectsUnsafeGroupSourcesDuringPlanValidation() throws IOException {
        tiny = Path.of("../data/mappings/jar/tiny/0.98.5a-RC10/windows/display", JAR + ".tiny");
        for (var bad : List.of(linkedRow(true, ""), linkedRow(false, " "), linkedRow(false, "UNBOUND"),
                linkedRow(true, "保存中").replace("\t366\t", "\t652\t"),
                linkedRow(false, "<空>").replace("#003828", "#003829"))) {
            Files.writeString(manifest, bad);
            assertThrows(IllegalArgumentException.class, () -> OrdinaryShadowMain.readManifest(tiny, manifest, JAR));
        }
    }

    @Test
    void derivedOperandsFollowOnlyTheirDisplaySourceAndDoNotInflateReceipts() throws IOException {
        var patched = System.getProperty("ordinary.patchedObf");
        org.junit.jupiter.api.Assumptions.assumeTrue(patched != null, "set ordinary.patchedObf to the RC10 display Jar");
        tiny = Path.of("../data/mappings/jar/tiny/0.98.5a-RC10/windows/display", JAR + ".tiny");
        for (boolean save : List.of(true, false)) {
            Files.writeString(manifest, save ? linkedRow(true, "正在自动存档") : linkedRow(false, "<无按键>"));
            var out = Files.createDirectory(temp.resolve(save ? "save" : "keyboard")).resolve(JAR);
            assertEquals(1, OrdinaryShadowMain.run(Path.of(patched), tiny, manifest, out));
            try (var zip = new ZipFile(out.toFile())) {
                var widget = AutosaveTitleDisplayPatch.WIDGET_SOURCE;
                for (int at : List.of(42, 155)) {
                    assertEquals(save ? "正在自动存档" : "auto", literal(zip, widget, "<init>", AutosaveTitleDisplayPatch.CTOR, at));
                }
                assertEquals(save ? "正在自动存档" : "Autosaving...", literal(zip, AutosaveTitleDisplayPatch.MANAGER_SOURCE,
                        "o00000", AutosaveTitleDisplayPatch.SAVE_DESC, 366));
                var label = save ? "<none>" : "<无按键>";
                var manager = KeyboardNameDisplayPatch.MANAGER;
                var name = KeyboardNameDisplayPatch.GET_NAME_DESC;
                var action = KeyboardNameDisplayPatch.ACTION_DESC;
                assertEquals(label, literal(zip, KeyboardNameDisplayPatch.PANEL, "getName", name, 2));
                for (int at : List.of(13, 23)) {
                    assertEquals(label, literal(zip, KeyboardNameDisplayPatch.KEYS, "Ò00000", KeyboardNameDisplayPatch.KEY_DESC, at));
                }
                assertEquals(label, literal(zip, manager, "Ô00000", action, 15));
                assertEquals(label, literal(zip, manager, "o00000", name, 7));
                assertEquals("UNBOUND", literal(zip, manager, "Ô00000", action, 26));
            }
        }
    }

    private static Object literal(ZipFile zip, String owner, String method, String desc, int at) throws IOException {
        try (var stream = zip.getInputStream(zip.getEntry(owner + ".class"))) {
            var node = DisplayShadowMain.parse(new ClassReader(stream));
            var target = node.methods.stream().filter(m -> m.name.equals(method) && m.desc.equals(desc))
                    .findFirst().orElseThrow();
            return ((LdcInsnNode) DisplayShadowMain.ops(target).get(at)).cst;
        }
    }

    private static String row(String id, String ordinal, String expected, String translated) {
        return String.join("\t", JAR + "#" + id, OWNER, METHOD, DESC, ordinal, base64(expected), base64(translated)) + "\n";
    }

    private static String base64(String value) {
        return Base64.getEncoder().encodeToString(value.getBytes(StandardCharsets.UTF_8));
    }

    private static List<String> strings(Path jar) throws IOException {
        try (var zip = new ZipFile(jar.toFile()); var bytes = zip.getInputStream(zip.getEntry("foo/A.class"));
             var data = zip.getInputStream(zip.getEntry("data.txt"))) {
            assertEquals("unchanged", new String(data.readAllBytes(), StandardCharsets.UTF_8));
            var c = new ClassNode();
            new ClassReader(bytes).accept(c, 0);
            return java.util.Arrays.stream(c.methods.get(0).instructions.toArray()).filter(LdcInsnNode.class::isInstance)
                    .map(n -> (String) ((LdcInsnNode) n).cst).toList();
        }
    }
}
