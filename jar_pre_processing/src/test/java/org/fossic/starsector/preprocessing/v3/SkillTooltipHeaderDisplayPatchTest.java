package org.fossic.starsector.preprocessing.v3;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.objectweb.asm.Opcodes.*;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Base64;
import java.util.List;
import java.util.Map;
import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.tree.ClassNode;

class SkillTooltipHeaderDisplayPatchTest {
    private static final String JAR = "starfarer_obf.jar";
    private static final Path TINY = Path.of("mappings", "0.98.5a-RC9", "windows", "display", JAR + ".tiny");

    @TempDir Path temp;

    @Test
    void reservesAllFiveSkillHeaderAndControlKeysAndOrdinals() throws Exception {
        for (String id : List.of("004715", "004716", "004717", "004726", "004729")) {
            assertReserved(id, 336);
        }
        for (int ordinal : List.of(550, 561, 564, 1394, 1396, 1559, 1561)) {
            assertReserved("099999", ordinal);
        }
    }

    @Test
    void permitsMigratedOrdinarySkillTooltipBindingsAtPostDisplayOrdinals() throws Exception {
        var rows = new StringBuilder();
        for (var entry : Map.of(
                "004713", 336,
                "004714", 354,
                "004724", 1243,
                "004725", 1252,
                "004727", 1489,
                "004728", 1498,
                "004740", 2583,
                "004741", 2743,
                "004742", 2760,
                "004743", 2782).entrySet()) {
            rows.append(row(entry.getKey(), entry.getValue(), "src", "dst")).append('\n');
        }
        var manifest = Files.writeString(temp.resolve("ordinary.tsv"), rows.toString(), StandardCharsets.UTF_8);
        var plan = OrdinaryShadowMain.readManifest(TINY, manifest, JAR);
        for (String id : List.of("004713", "004714", "004724", "004725", "004727",
                "004728", "004740", "004741", "004742", "004743")) {
            assertEquals(new OrdinaryShadowMain.LiteralChange("src", "dst"), plan.change(JAR + "#" + id));
        }
    }

    @Test
    void helperProjectsOnlyExpectedMasteryAndLevelIntegerForms() throws Exception {
        var holder = new ClassNode();
        holder.version = V17;
        holder.access = ACC_PUBLIC;
        holder.name = "fixture/SkillHeaderHelper";
        holder.superName = "java/lang/Object";
        var helper = SkillTooltipHeaderDisplayPatch.buildHelper();
        helper.access = ACC_PUBLIC | ACC_STATIC;
        holder.methods.add(helper);

        var writer = new ClassWriter(0);
        holder.accept(writer);
        byte[] bytes = writer.toByteArray();
        BytecodeVerifier.verify(bytes);

        Class<?> loaded = new ClassLoader(SkillTooltipHeaderDisplayPatchTest.class.getClassLoader()) {
            Class<?> load() {
                return defineClass("fixture.SkillHeaderHelper", bytes, 0, bytes.length);
            }
        }.load();
        var method = loaded.getMethod(SkillTooltipHeaderDisplayPatch.HELPER, String.class);

        assertNull(method.invoke(null, new Object[] {null}));
        assertEquals("精通", method.invoke(null, "Mastery"));
        assertEquals("等级 1", method.invoke(null, "Level 1"));
        assertEquals("等级 2", method.invoke(null, "Level 2"));
        assertEquals("等级 10", method.invoke(null, "Level 10"));
        assertEquals("等级 0", method.invoke(null, "Level 0"));
        assertEquals("等级 -1", method.invoke(null, "Level -1"));

        for (String untouched : List.of("", "Elite", "精英", "精通", "等级 1", "Level ", "Level -", "Level X", "Level 1 ",
                "Mastery II", "Custom Tier")) {
            assertEquals(untouched, method.invoke(null, untouched), "must leave untouched: " + untouched);
        }
    }

    private void assertReserved(String id, int ordinal) throws Exception {
        var manifest = Files.writeString(temp.resolve(id + "-" + ordinal + ".tsv"),
                row(id, ordinal, "Level ", "等级 ") + "\n", StandardCharsets.UTF_8);
        var error = assertThrows(IllegalArgumentException.class,
                () -> OrdinaryShadowMain.readManifest(TINY, manifest, JAR));
        assertTrue(error.getMessage().contains("display/control-owned"), error.getMessage());
    }

    private static String row(String id, int ordinal, String expected, String translated) {
        var encoder = Base64.getEncoder();
        return String.join("\t",
                JAR + "#" + id,
                SkillTooltipHeaderDisplayPatch.OWNER,
                "method_000863",
                "(Z)V",
                Integer.toString(ordinal),
                encoder.encodeToString(expected.getBytes(StandardCharsets.UTF_8)),
                encoder.encodeToString(translated.getBytes(StandardCharsets.UTF_8)));
    }
}
