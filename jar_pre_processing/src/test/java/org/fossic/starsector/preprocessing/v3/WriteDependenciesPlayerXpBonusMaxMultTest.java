package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.JarWorkspace.API_JAR;
import static org.fossic.starsector.preprocessing.JarWorkspace.OBF_JAR;
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.ByteArrayOutputStream;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Base64;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

final class WriteDependenciesPlayerXpBonusMaxMultTest {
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
        String errValidate = captureErr(this::validate);
        String errStandalone = captureErr(() -> WriteDependencies.requireStandalone(
                OrdinaryShadowMain.readManifest(tiny(), manifest(OBF_JAR), OBF_JAR)));
        assertFalse(errValidate.contains("SS_WARN:"), errValidate);
        assertFalse(errStandalone.contains("SS_WARN:"), errStandalone);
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
                    () -> BuildMain.run(absent, absent, tiny(), tiny(), temp, output));
            assertTrue(error.getMessage().contains("player-xp-bonus-max-mult"));
            assertTrue(error.getMessage().contains("#" + missingId));
            assertFalse(Files.exists(output));
            try (var names = Files.list(temp)) {
                assertTrue(names.noneMatch(p -> p.getFileName().toString().startsWith("ss-v3-")));
            }
            assertThrows(IllegalArgumentException.class, () -> WriteDependencies.requireStandalone(
                    OrdinaryShadowMain.readManifest(tiny(), manifest(OBF_JAR), OBF_JAR)));
        }
    }

    @Test
    void acceptsMultiplierAndSentenceHighlightBoundariesSilently() throws Exception {
        Map<String, List<String>> alternatives = Map.of(
                "003077", List.of("{三倍}"),
                "003078", List.of("{四倍}"),
                "003079", List.of(
                        "到达最高等级后，额外经验会将您的经验获得提高至原来的%s。",
                        "到达最高等级后，额外经验会将您的经验获得提高至原来的 %s。",
                        "到达最高等级后，额外经验会将您的经验获得提高至原来的%s 。",
                        "到达最高等级后，额外经验会将您的经验获得提高至原来的\u00a0%s\u00a0。",
                        "到达最高等级后，额外经验会将您的经验获得提高至原来的  %s 。",
                        "到达最高等级后，额外经验会将您的经验获得提高至原来的 {%s} 。",
                        "到达最高等级后，额外经验会将您的经验获得提高至原来的 {%s}。"),
                "003080", List.of(
                        "到达最高等级后，额外经验会将您的经验获取量提高至%s。",
                        "到达最高等级后，额外经验会将您的经验获取量提高至 %s。",
                        "到达最高等级后，额外经验会将您的经验获取量提高至%s 。",
                        "到达最高等级后，额外经验会将您的经验获取量提高至 {%s} 。",
                        "到达最高等级后，额外经验会将您的经验获取量提高至 {%s}。"));
        for (var entry : alternatives.entrySet()) {
            var orig = VALID_GROUP.get(entry.getKey());
            for (var translation : entry.getValue()) {
                var rows = new LinkedHashMap<>(VALID_GROUP);
                rows.put(orig.id(), new Entry(orig.id(), orig.ordinal(), orig.original(), translation));
                prepare(rows);
                String err = captureErr(this::validate);
                assertFalse(err.contains("SS_WARN:"), err);
            }
        }
    }

    @Test
    void warnsOnJoinAndWordingDriftAndRejectsBadSlotsOrMultipliers() throws Exception {
        Map<String, List<String>> warningById = Map.of(
                "003077", List.of(" 三倍", "3倍", "增至三倍"),
                "003078", List.of("四倍 ", "4倍", "增至四倍"),
                "003079", List.of(VALID_GROUP.get("003080").translated()),
                "003080", List.of(VALID_GROUP.get("003079").translated()));
        for (var entry : warningById.entrySet()) {
            var orig = VALID_GROUP.get(entry.getKey());
            for (var warnTr : entry.getValue()) {
                var rows = new LinkedHashMap<>(VALID_GROUP);
                rows.put(entry.getKey(), new Entry(orig.id(), orig.ordinal(), orig.original(), warnTr));
                prepare(rows);
                String err = captureErr(this::validate);
                assertTrue(err.contains("SS_WARN: " + OBF_JAR + "#" + entry.getKey()), err);
            }
        }

        Map<String, List<String>> invalidById = Map.of(
                "003077", List.of("", " ", "两倍", "二倍", "四倍", "2倍", "4倍", "双倍", "翻倍", "30倍", "十三倍", "13倍", "很多"),
                "003078", List.of("", " ", "三倍", "两倍", "五倍", "3倍", "5倍", "双倍", "40倍", "十四倍", "14倍", "很多"),
                "003079", List.of(
                        " ",
                        "到达最高等级后，额外经验会将您的经验获得提高至原来的 %d 。",
                        "到达最高等级后，额外经验会将您的经验获得提高至原来的 %2$s 。",
                        "到达最高等级后，额外经验会将您的经验获得提高至原来的 %s %s 。",
                        "到达最高等级后，额外经验会将您的经验获得提高至原来的 100% %s 。",
                        "到达最高等级后，额外经验会将您的经验获得提高。"),
                "003080", List.of(
                        " ",
                        "到达最高等级后，额外经验会将您的经验获取量提高至 %d 。",
                        "到达最高等级后，额外经验会将您的经验获取量提高至 %2$s 。",
                        "到达最高等级后，额外经验会将您的经验获取量提高至 100% %s 。",
                        "到达最高等级后，额外经验会将您的经验获取量提高。"));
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
    void acceptsValidIndexedWidthAndEscapedPercentOnSentenceEntries() throws Exception {
        var rows = new LinkedHashMap<>(VALID_GROUP);
        rows.put("003079", new Entry("003079", 296, VALID_GROUP.get("003079").original(),
                "到达最高等级后，额外经验会将您的经验获得提高至原来的 %1$s 。"));
        rows.put("003080", new Entry("003080", 309, VALID_GROUP.get("003080").original(),
                "到达最高等级后，额外经验会将您的经验获取量提高至 %40s 。"));
        prepare(rows);
        assertFalse(captureErr(this::validate).contains("SS_WARN:"));

        rows.put("003079", new Entry("003079", 296, VALID_GROUP.get("003079").original(),
                "到达最高等级后，额外经验（100%%）会将您的经验获得提高至原来的 %1$40s 。"));
        prepare(rows);
        assertTrue(captureErr(this::validate).contains("SS_WARN: " + OBF_JAR + "#003079"));
    }

    @FunctionalInterface
    private interface ThrowingRunnable {
        void run() throws Exception;
    }

    private static String captureErr(ThrowingRunnable action) throws Exception {
        var previous = System.err;
        var buffer = new ByteArrayOutputStream();
        try {
            System.setErr(new PrintStream(buffer, true, StandardCharsets.UTF_8));
            assertDoesNotThrow(action::run);
            return buffer.toString(StandardCharsets.UTF_8);
        } finally {
            System.setErr(previous);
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
        WriteDependencies.validate(OrdinaryShadowMain.readManifest(tiny(), manifest(API_JAR), API_JAR),
                OrdinaryShadowMain.readManifest(tiny(), manifest(OBF_JAR), OBF_JAR));
    }

    private Path tiny() { return temp.resolve("map.tiny"); }
    private Path manifest(String jar) { return temp.resolve(jar + ".writes.tsv"); }

    private static String encode(String value) {
        return Base64.getEncoder().encodeToString(value.getBytes(StandardCharsets.UTF_8));
    }
}
