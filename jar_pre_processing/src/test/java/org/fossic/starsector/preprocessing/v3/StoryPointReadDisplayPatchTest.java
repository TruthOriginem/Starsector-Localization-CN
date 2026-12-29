package org.fossic.starsector.preprocessing.v3;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.fossic.starsector.preprocessing.JarWorkspace.API_JAR;
import static org.fossic.starsector.preprocessing.JarWorkspace.OBF_JAR;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.parse;
import static org.fossic.starsector.preprocessing.v3.StoryPointReadDisplayPatch.*;
import static org.junit.jupiter.api.Assertions.*;
import static org.junit.jupiter.api.Assumptions.assumeTrue;
import static org.objectweb.asm.Opcodes.*;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Base64;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.zip.ZipFile;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.tree.*;

class StoryPointReadDisplayPatchTest {
    private static final String MISC = SkillDisplayPatch.MISC;
    private static final String STR = "Ljava/lang/String;";
    private static final String APTITUDE = "com/fs/starfarer/api/impl/campaign/skills/AptitudeDesc$Level0";
    private static final String XP = "com/fs/starfarer/coreui/Oo0o$1";
    private static final String WIDGET = "com/fs/starfarer/coreui/refit/ModPickerDialogV3$PermaModInfoWidget$9";

    @Test
    void onlyPairedCompleteManifestsSelectStory(@TempDir Path dir) throws Exception {
        var api = manifest(dir, API_JAR, 35, 3);
        var obf = manifest(dir, OBF_JAR, 128, 10);
        var emptyApi = manifest(dir, API_JAR, 0, 0);
        var emptyObf = manifest(dir, OBF_JAR, 0, 0);
        validate(api, obf);
        validate(emptyApi, emptyObf);
        requireStandalone(emptyApi);
        requireStandalone(emptyObf);
        assertThrows(IllegalArgumentException.class, () -> validate(api, emptyObf));
        assertThrows(IllegalArgumentException.class, () -> validate(emptyApi, obf));
        assertThrows(IllegalArgumentException.class, () -> requireStandalone(api));
        assertThrows(IllegalArgumentException.class, () -> requireStandalone(obf));
        assertNull(api.change(API_JAR + "#007391"));
    }

    // Use identity Tiny names, so membership cannot depend on a particular intermediary alias.
    private static OrdinaryShadowMain.WritePlan manifest(Path dir, String jar, int count, int derived) throws Exception {
        var tiny = new ArrayList<>(List.of("tiny\t2\t0\tobf\tintermediary"));
        var owners = new HashSet<String>();
        var rows = new ArrayList<String>();
        var plan = new Plan(jar);
        for (var d : DISPLAYS) {
            if (!d.jar().equals(jar) || count == 0) continue;
            if (owners.add(d.owner())) tiny.add("c\t" + d.owner() + "\t" + d.owner());
            tiny.add("\tm\t" + d.desc() + "\t" + d.method() + "\t" + d.method());
            for (int at : d.literals()) {
                String key = jar + "#" + (900000 + rows.size());
                if (d.owner().equals(APTITUDE) && at == 21) key = jar + "#006029";
                if (d.owner().equals(APTITUDE) && at == 2) key = jar + "#006030";
                if (d.owner().equals(XP) && at == 341) key = jar + "#003081";
                plan.accept(key, d.owner(), d.method(), d.desc(), at, "fragment", "译文");
                rows.add(String.join("\t", key, d.owner(), d.method(), d.desc(), Integer.toString(at),
                        encode("fragment"), encode("译文")));
            }
        }
        assertEquals(count, rows.size());
        var writes = plan.derivedWrites();
        assertEquals(derived, writes.size());
        assertEquals(count > 0 && API_JAR.equals(jar) ? 1 : 0,
                writes.stream().filter(w -> w.owner().equals(MISC)).count());
        for (var w : writes) {
            if (w.owner().equals(MISC)) {
                assertEquals(new DerivedWrite(API_JAR + "#006029", MISC, "<clinit>", "()V", 122, "story", "故事"), w);
            } else {
                assertEquals(" ", w.expected());
                assertEquals("", w.translated());
            }
            assertThrows(IllegalArgumentException.class, () -> new Plan(jar).accept(jar + "#999999", w.owner(),
                    w.method(), w.desc(), w.ordinal(), w.expected(), w.translated()));
        }
        var map = Files.write(dir.resolve("story.tiny"), tiny, UTF_8);
        var file = dir.resolve("writes.tsv");
        if (count > 0) {
            Files.write(file, rows.subList(1, count), UTF_8);
            assertThrows(IllegalArgumentException.class, () -> OrdinaryShadowMain.readManifest(map, file, jar));
        }
        return OrdinaryShadowMain.readManifest(map, Files.write(file, rows, UTF_8), jar);
    }

    private static String encode(String s) {
        return Base64.getEncoder().encodeToString(s.getBytes(UTF_8));
    }

    @Test
    void neverRepairsOrFreezesReviewedProse() {
        var api = new Plan(API_JAR);
        String key = API_JAR + "#006030", desc = "()Ljava/lang/String;";
        String revised = "低阶技能\n可以“精英化”，需要一个 ";
        assertThrows(IllegalArgumentException.class, () -> api.accept(key, APTITUDE, "getString", desc, 2,
                "tier\nelite", "低阶技能\n可以\"精英化\"}，需要一个 "));
        assertEquals(revised, api.accept(key, APTITUDE, "getString", desc, 2, "tier\nelite", revised));
        assertThrows(IllegalArgumentException.class, api::derivedWrites);
        assertThrows(IllegalArgumentException.class, () -> api.accept(API_JAR + "#007391", "other", "f", "()V",
                1, "story", "故事"));
        assertThrows(IllegalArgumentException.class, () -> api.accept(API_JAR + "#006029", "other", "f", "()V",
                1, " point", "点"));
        for (var text : List.of(" 。", "。", "耗尽时。")) {
            assertEquals(text, new Plan(OBF_JAR).accept(OBF_JAR + "#003086", XP, "createImpl", "(Z)V", 365,
                    " when this bonus XP is used up.", text));
        }
        for (var text : List.of("点，并根据", "点，")) {
            assertEquals(text, new Plan(OBF_JAR).accept(OBF_JAR + "#003253", WIDGET, "createImpl", "(Z)V", 52,
                    " point for each hullmod and ", text));
        }
    }

    @Test
    void rejectsMissingNounOrBrokenFormatting() {
        for (var text : List.of("", " ", " point\n", "点", " 点\n", "故事点\n")) {
            assertThrows(IllegalArgumentException.class, () -> new Plan(API_JAR).accept(API_JAR + "#006031",
                    APTITUDE, "getString", "()Ljava/lang/String;", 6, " point\n", text));
        }
        for (var text : List.of("获得", "获得 %d", "获得 %s %s")) {
            assertThrows(IllegalArgumentException.class, () -> new Plan(OBF_JAR).accept(OBF_JAR + "#900001",
                    XP, "createImpl", "(Z)V", 185, "You will gain %s ", text));
        }
        for (var text : List.of("额外经验", "%s 额外经验", "%% 额外经验")) {
            assertThrows(IllegalArgumentException.class, () -> new Plan(OBF_JAR).accept(OBF_JAR + "#004688",
                    "com/fs/starfarer/ui/impl/StandardTooltipV2$1", "beforeShown", "()V", 627, "% bonus XP", text));
        }
        assertThrows(IllegalArgumentException.class, () -> new Plan(OBF_JAR).accept(OBF_JAR + "#003253",
                WIDGET, "createImpl", "(Z)V", 52, " point for each hullmod and ", " 点，并根据"));
    }

    @Test
    void onlyTheSpaceBetweenNativeReadAndNounMayBeDerived() {
        var node = new ClassNode();
        node.name = "com/fs/starfarer/api/impl/campaign/rulecmd/SetStoryOption$1";
        var m = new MethodNode(ACC_PUBLIC, "createTooltip", "(Lcom/fs/starfarer/api/ui/TooltipMakerAPI;Z)V", null, null);
        node.methods.add(m);
        for (int i = 0; i < 58; i++) m.instructions.add(new InsnNode(NOP));
        var code = ops(m);
        var edits = new HashMap<LdcInsnNode, String>();
        for (int at : List.of(21, 26, 31, 39)) {
            var word = new LdcInsnNode("fragment");
            m.instructions.set(code.get(at), word);
            edits.put(word, "译文");
        }
        var read = new FieldInsnNode(GETSTATIC, MISC, "STORY", STR);
        var space = new LdcInsnNode(" ");
        m.instructions.set(code.get(33), read);
        m.instructions.set(code.get(35), space);
        m.instructions.set(code.get(37), new VarInsnNode(ALOAD, 6));
        for (int at : List.of(34, 36, 38)) {
            m.instructions.set(code.get(at), new MethodInsnNode(INVOKEVIRTUAL, "java/lang/StringBuilder",
                    "append", "(Ljava/lang/String;)Ljava/lang/StringBuilder;", false));
        }
        verify(node, Map.of());
        assertThrows(IllegalArgumentException.class, () -> verify(node, Map.of(space, "")));
        assertThrows(IllegalArgumentException.class, () -> verify(node, edits));
        edits.put(space, "");
        verify(node, Map.copyOf(edits));
        assertEquals(" ", space.cst);
        assertEquals(GETSTATIC, read.getOpcode());
        assertThrows(IllegalArgumentException.class, () -> new Plan(API_JAR).accept(API_JAR + "#999999", node.name,
                m.name, m.desc, 33, "story", "故事"));
        m.instructions.insertBefore(space, new LabelNode());
        assertThrows(IllegalArgumentException.class, () -> verify(node, edits));
    }

    @Test
    void soleMutableInitializerIsCheckedWithoutMutation() {
        var node = new ClassNode();
        node.name = MISC;
        var field = new FieldNode(ACC_PUBLIC | ACC_STATIC, "STORY", STR, null, null);
        node.fields.add(field);
        var m = new MethodNode(ACC_STATIC, "<clinit>", "()V", null, null);
        node.methods.add(m);
        var value = new LdcInsnNode("story");
        for (int i = 0; i < 230; i++) {
            if (i == 122) m.instructions.add(value);
            else if (i == 123) m.instructions.add(new FieldInsnNode(PUTSTATIC, MISC, "STORY", STR));
            else m.instructions.add(new InsnNode(NOP));
        }
        verify(node, Map.of());
        verify(node, Map.of(value, "故事"));
        assertEquals("story", value.cst);
        assertThrows(IllegalArgumentException.class, () -> verify(node, Map.of(value, "故事点")));
        field.access |= ACC_FINAL;
        assertThrows(IllegalArgumentException.class, () -> initializer(node));
        field.access &= ~ACC_FINAL;
        value.cst = "故事";
        assertThrows(IllegalArgumentException.class, () -> initializer(node));
        value.cst = "story";
        var extra = new MethodNode(ACC_STATIC, "extra", "()V", null, null);
        node.methods.add(extra);
        extra.instructions.add(new FieldInsnNode(PUTSTATIC, MISC, "STORY", STR));
        assertThrows(IllegalArgumentException.class, () -> initializer(node));
    }

    @Test
    void optionalStockRoundTripKeepsEveryReadAndOnlyJoinsTheTwelveNouns() throws Exception {
        var dir = System.getProperty("storyPointRead.stockDir");
        assumeTrue(dir != null);
        int reads = 0, spaces = 0;
        for (var jar : List.of(API_JAR, OBF_JAR)) try (var zip = new ZipFile(Path.of(dir, jar).toFile())) {
            var owners = DISPLAYS.stream().filter(d -> d.jar().equals(jar)).map(Display::owner).distinct().toList();
            for (var owner : owners) try (var in = zip.getInputStream(zip.getEntry(owner + ".class"))) {
                var node = parse(new ClassReader(in));
                var before = emit(node);
                verify(node, Map.of());
                var edits = new HashMap<LdcInsnNode, String>();
                for (var d : DISPLAYS) if (d.owner().equals(owner)) {
                    var method = node.methods.stream().filter(m -> d.method().equals(m.name) && d.desc().equals(m.desc))
                            .findFirst().orElseThrow();
                    var code = ops(method);
                    for (var n : d.reads()) {
                        var read = (FieldInsnNode) code.get(n);
                        assertEquals(GETSTATIC, read.getOpcode());
                        assertEquals("STORY", read.name);
                        method.instructions.set(read, new LdcInsnNode("故事"));
                        assertThrows(IllegalArgumentException.class, () -> verify(node, Map.of()));
                        method.instructions.set(ops(method).get(n), read);
                        reads++;
                    }
                    for (var at : d.literals()) edits.put((LdcInsnNode) code.get(at), "译文");
                    for (var at : d.spaces()) {
                        var local = (VarInsnNode) code.get(at + 2);
                        local.var++;
                        assertThrows(IllegalArgumentException.class, () -> verify(node, Map.of()));
                        local.var--;
                        edits.put((LdcInsnNode) code.get(at), "");
                        spaces++;
                    }
                    if (d.method().equals("tableRowSelected")) {
                        edits.put((LdcInsnNode) code.get(320), "没有");
                        edits.put((LdcInsnNode) code.get(324), "点可用");
                    }
                }
                verify(node, Map.copyOf(edits));
                assertArrayEquals(before, emit(node));
                var original = parse(new ClassReader(before));
                edits.forEach((op, text) -> op.cst = text);
                var localized = parse(new ClassReader(emit(node)));
                if (owner.endsWith("/ModPickerDialogV3")) {
                    ModPickerStoryProbe.replay(ModPickerStoryProbe.target(original),
                            ModPickerStoryProbe.target(localized));
                }
                for (int i = 0; i < node.methods.size(); i++) {
                    var input = ops(original.methods.get(i));
                    var planned = ops(node.methods.get(i));
                    var output = ops(localized.methods.get(i));
                    for (int j = 0; j < planned.size(); j++) if (edits.containsKey(planned.get(j))) {
                        var operand = (LdcInsnNode) output.get(j);
                        assertEquals(edits.get(planned.get(j)), operand.cst);
                        operand.cst = ((LdcInsnNode) input.get(j)).cst;
                    }
                }
                assertArrayEquals(before, emit(localized));
            }
        }
        assertEquals(84, reads);
        assertEquals(12, spaces);
    }

    private static byte[] emit(ClassNode node) {
        var writer = new ClassWriter(0);
        node.accept(writer);
        return writer.toByteArray();
    }
}
