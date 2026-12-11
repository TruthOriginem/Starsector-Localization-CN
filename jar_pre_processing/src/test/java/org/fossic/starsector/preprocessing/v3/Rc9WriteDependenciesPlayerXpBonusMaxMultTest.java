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

final class Rc9WriteDependenciesPlayerXpBonusMaxMultTest {
    private static final String MAP = """
            tiny\t2\t0\tobf\tintermediary
            c\tfixture/PlayerXpTooltip\tclass_000327
            \tm\t(Z)V\ta\tmethod_000559
            """;

    private record Entry(String id, int ordinal, String original, String translated) {
        String key() { return OBF_JAR + "#" + id; }

        String manifestLine() {
            return String.join("\t", key(), "class_000327", "method_000559", "(Z)V",
                    Integer.toString(ordinal), encode(original), encode(translated));
        }
    }

    private static final Map<String, Entry> VALID_GROUP = new LinkedHashMap<>();

    static {
        VALID_GROUP.put("003077", new Entry("003077", 284, "triples", "三倍"));
        VALID_GROUP.put("003078", new Entry("003078", 290, "quadruples", "四倍"));
        VALID_GROUP.put("003079", new Entry("003079", 296,
                "After reaching the maximum level, bonus experience %s your experience gains instead.",
                "到达最高等级后，额外经验会将您的经验获得提高至原来的 %s 。"));
        VALID_GROUP.put("003080", new Entry("003080", 309,
                "After reaching the maximum level, bonus experience increases your experience gains by %s instead.",
                "到达最高等级后，额外经验会将您的经验获取量提高至 %s 。"));
    }

    @TempDir Path temp;

    @Test
    void acceptsAllFourMembersTogetherInValidateAndStandalone() throws Exception {
        prepare(VALID_GROUP);
        assertDoesNotThrow(this::validate);
        assertDoesNotThrow(() -> Rc9WriteDependencies.requireStandalone(
                OrdinaryShadowMain.readManifest(tiny(), manifest(OBF_JAR), OBF_JAR)));
    }

    @Test
    void rejectsAnySingleMissingMemberBeforeBuildStage() throws Exception {
        for (var missingId : VALID_GROUP.keySet()) {
            var partial = new LinkedHashMap<>(VALID_GROUP);
            partial.remove(missingId);
            prepare(partial);
            var output = temp.resolve("release-" + missingId);
            var absent = temp.resolve("not-needed");
            var error = assertThrows(IllegalArgumentException.class,
                    () -> Rc9BuildMain.run(absent, absent, tiny(), tiny(), temp, output));
            assertTrue(error.getMessage().contains("player-xp-bonus-max-mult"));
            assertTrue(error.getMessage().contains("#" + missingId));
            assertFalse(Files.exists(output));
            try (var names = Files.list(temp)) {
                assertTrue(names.noneMatch(p -> p.getFileName().toString().startsWith("rc9-v3-")));
            }
            assertThrows(IllegalArgumentException.class, () -> Rc9WriteDependencies.requireStandalone(
                    OrdinaryShadowMain.readManifest(tiny(), manifest(OBF_JAR), OBF_JAR)));
        }
    }

    @Test
    void rejectsInvalidSpacesBracesPlaceholdersAndMultiplierWords() throws Exception {
        Map<String, List<String>> invalidById = Map.of(
                "003077", List.of("", " ", " 三倍", "{三倍}", "两倍"),
                "003078", List.of("", " ", "四倍 ", "{四倍}", "三倍"),
                "003079", List.of(
                        "到达最高等级后，额外经验会将您的经验获得提高至原来的%s。",
                        "到达最高等级后，额外经验会将您的经验获得提高至原来的 %s。",
                        "到达最高等级后，额外经验会将您的经验获得提高至原来的%s 。",
                        "到达最高等级后，额外经验会将您的经验获得提高至原来的\u00a0%s\u00a0。",
                        "到达最高等级后，额外经验会将您的经验获得提高至原来的  %s 。",
                        "到达最高等级后，额外经验会将您的经验获得提高至原来的 {%s} 。",
                        "到达最高等级后，额外经验会将您的经验获得提高至原来的 %d 。",
                        "到达最高等级后，额外经验会将您的经验获取量提高至 %s 。"),
                "003080", List.of(
                        "到达最高等级后，额外经验会将您的经验获取量提高至%s。",
                        "到达最高等级后，额外经验会将您的经验获取量提高至 %s。",
                        "到达最高等级后，额外经验会将您的经验获取量提高至%s 。",
                        "到达最高等级后，额外经验会将您的经验获取量提高至 {%s} 。",
                        "到达最高等级后，额外经验会将您的经验获得提高至原来的 %s 。"));
        for (var entry : invalidById.entrySet()) {
            var orig = VALID_GROUP.get(entry.getKey());
            for (var badTr : entry.getValue()) {
                var rows = new LinkedHashMap<>(VALID_GROUP);
                rows.put(entry.getKey(), new Entry(orig.id(), orig.ordinal(), orig.original(), badTr));
                prepare(rows);
                var error = assertThrows(IllegalArgumentException.class, this::validate);
                assertTrue(error.getMessage().contains("player-xp-bonus-max-mult"), error.getMessage());
                assertTrue(error.getMessage().contains("#" + entry.getKey()), error.getMessage());
            }
        }
    }

    @Test
    void rejectsNoOpMultiplierInReadManifest() throws Exception {
        for (var id : List.of("003077", "003078")) {
            var rows = new LinkedHashMap<>(VALID_GROUP);
            var orig = VALID_GROUP.get(id);
            rows.put(id, new Entry(orig.id(), orig.ordinal(), orig.original(), orig.original()));
            prepare(rows);
            var error = assertThrows(IllegalArgumentException.class, this::validate);
            assertTrue(error.getMessage().contains("empty source or no-op"), error.getMessage());
            assertTrue(error.getMessage().contains("#" + id), error.getMessage());
        }
    }

    @Test
    void rejectsExpectedSourceDrift() throws Exception {
        var rows = new LinkedHashMap<>(VALID_GROUP);
        var orig = VALID_GROUP.get("003077");
        rows.put("003077", new Entry(orig.id(), orig.ordinal(), "triples ", orig.translated()));
        prepare(rows);
        var error = assertThrows(IllegalArgumentException.class, this::validate);
        assertTrue(error.getMessage().contains("expected source drift"));
        assertTrue(error.getMessage().contains("#003077"));
    }

    private void prepare(Map<String, Entry> rows) throws Exception {
        Files.writeString(tiny(), MAP);
        Files.writeString(manifest(API_JAR), "");
        Files.write(manifest(OBF_JAR), rows.values().stream().map(Entry::manifestLine).toList());
    }

    private void validate() throws Exception {
        Rc9WriteDependencies.validate(OrdinaryShadowMain.readManifest(tiny(), manifest(API_JAR), API_JAR),
                OrdinaryShadowMain.readManifest(tiny(), manifest(OBF_JAR), OBF_JAR));
    }

    private Path tiny() { return temp.resolve("map.tiny"); }
    private Path manifest(String jar) { return temp.resolve(jar + ".writes.tsv"); }

    private static String encode(String value) {
        return Base64.getEncoder().encodeToString(value.getBytes(StandardCharsets.UTF_8));
    }
}
