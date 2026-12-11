package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.JarWorkspace.API_JAR;
import static org.fossic.starsector.preprocessing.JarWorkspace.OBF_JAR;
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Base64;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class Rc9WriteDependenciesCommodityShowTotalTest {
    private static final String MAP = """
            tiny\t2\t0\tobf\tintermediary
            c\tfixture/BaseGetCommodityBarEvent\tclass_229
            \tm\t()V\ta\tshowTotalAndOptions
            """;

    private record Entry(String id, int ordinal, String original, String translated) {
        String key() { return API_JAR + "#" + id; }

        String manifestLine() {
            return String.join("\t", key(), "class_229", "showTotalAndOptions", "()V",
                    Integer.toString(ordinal), encode(original), encode(translated));
        }
    }

    private static final Map<String, Entry> VALID = new LinkedHashMap<>();

    static {
        VALID.put("002265", new Entry("002265", 47,
                "Your fleet's fuel tanks can hold an additional %s units of fuel.",
                "你的舰队还能储存 %s 单位的燃料。"));
        VALID.put("002267", new Entry("002267", 76,
                "Your fleet's crew quarters can accommodate an additional %s personnel.",
                "你的舰队船员宿舍还能容纳 %s 名船员。"));
        VALID.put("002269", new Entry("002269", 103,
                "Your fleet's holds can accommodate an additional %s units of cargo.",
                "你的舰队还能储存 %s 单位的货物。"));
        VALID.put("002271", new Entry("002271", 145,
                "The total price is %s. You have %s available.",
                "总价为 %s 。你有 %s 可用。"));
    }

    @TempDir Path temp;

    @Test
    void acceptsCompleteGroupInBothIntegratedAndStandaloneValidation() throws Exception {
        prepare(VALID);
        var apiPlan = OrdinaryShadowMain.readManifest(tiny(), manifest(API_JAR), API_JAR);
        var obfPlan = OrdinaryShadowMain.readManifest(tiny(), manifest(OBF_JAR), OBF_JAR);
        assertDoesNotThrow(() -> Rc9WriteDependencies.validate(apiPlan, obfPlan));
        assertDoesNotThrow(() -> Rc9WriteDependencies.requireStandalone(apiPlan));
    }

    @Test
    void rejectsAnySingleMissingMemberBeforeCreatingABuildStage() throws Exception {
        for (var missingId : VALID.keySet()) {
            var partial = new LinkedHashMap<>(VALID);
            partial.remove(missingId);
            prepare(partial);
            var output = temp.resolve("release-" + missingId);
            var absent = temp.resolve("not-needed");
            var error = assertThrows(IllegalArgumentException.class,
                    () -> Rc9BuildMain.run(absent, absent, tiny(), tiny(), temp, output));
            assertTrue(error.getMessage().contains("commodity-show-total"));
            assertTrue(error.getMessage().contains("#" + missingId));
            assertFalse(Files.exists(output));
            try (var names = Files.list(temp)) {
                assertTrue(names.noneMatch(p -> p.getFileName().toString().startsWith("rc9-v3-")));
            }
            var apiPlan = OrdinaryShadowMain.readManifest(tiny(), manifest(API_JAR), API_JAR);
            assertThrows(IllegalArgumentException.class, () -> Rc9WriteDependencies.requireStandalone(apiPlan));
        }
    }

    @Test
    void rejectsNoSpaceNonAsciiSpaceDoubleSpaceBracesAndPlaceholderDriftOn002271() throws Exception {
        var base = VALID.get("002271");
        for (var badTranslation : List.of(
                "总价为 %s。你有 %s 可用。",
                "总价为 %s  。你有 %s 可用。",
                "总价为 %s\u00a0。你有 %s 可用。",
                "总价为 %s\u3000。你有 %s 可用。",
                "总价为 {%s} 。你有 {%s} 可用。",
                "总价为 %s 。你有 %d 可用。",
                "总价为 %s 。你有 %s可用。",
                "总价为 %s 。你有 %s %s 可用。",
                "总价为 %s 。")) {
            var bad = new LinkedHashMap<>(VALID);
            bad.put("002271", new Entry("002271", base.ordinal(), base.original(), badTranslation));
            assertInvalid(bad, "002271");
        }
        var stale = new LinkedHashMap<>(VALID);
        stale.put("002271", new Entry("002271", base.ordinal(), "stale source %s %s", base.translated()));
        assertInvalid(stale, "002271");
    }

    @Test
    void rejectsBracesMissingSpacesAndPlaceholderDriftOnCapacityEntries() throws Exception {
        for (var id : List.of("002265", "002267", "002269")) {
            var base = VALID.get(id);
            for (var badTranslation : List.of(
                    "你的舰队还能储存 {%s} 单位。",
                    "你的舰队还能储存%s单位。",
                    "你的舰队还能储存 %d 单位。",
                    "你的舰队还能储存 %s 和 %s 单位。")) {
                var bad = new LinkedHashMap<>(VALID);
                bad.put(id, new Entry(id, base.ordinal(), base.original(), badTranslation));
                assertInvalid(bad, id);
            }
            var stale = new LinkedHashMap<>(VALID);
            stale.put(id, new Entry(id, base.ordinal(), "stale %s", base.translated()));
            assertInvalid(stale, id);
        }
    }

    private void assertInvalid(Map<String, Entry> rows, String expectedId) throws Exception {
        prepare(rows);
        var apiPlan = OrdinaryShadowMain.readManifest(tiny(), manifest(API_JAR), API_JAR);
        var obfPlan = OrdinaryShadowMain.readManifest(tiny(), manifest(OBF_JAR), OBF_JAR);
        var error = assertThrows(IllegalArgumentException.class,
                () -> Rc9WriteDependencies.validate(apiPlan, obfPlan));
        assertTrue(error.getMessage().contains("commodity-show-total"));
        assertTrue(error.getMessage().contains("#" + expectedId));
        assertThrows(IllegalArgumentException.class, () -> Rc9WriteDependencies.requireStandalone(apiPlan));
    }

    private void prepare(Map<String, Entry> rows) throws Exception {
        Files.writeString(tiny(), MAP);
        Files.write(manifest(API_JAR), rows.values().stream().map(Entry::manifestLine).toList());
        Files.writeString(manifest(OBF_JAR), "");
    }

    private Path tiny() { return temp.resolve("map.tiny"); }
    private Path manifest(String jar) { return temp.resolve(jar + ".writes.tsv"); }

    private static String encode(String value) {
        return Base64.getEncoder().encodeToString(value.getBytes(StandardCharsets.UTF_8));
    }
}
