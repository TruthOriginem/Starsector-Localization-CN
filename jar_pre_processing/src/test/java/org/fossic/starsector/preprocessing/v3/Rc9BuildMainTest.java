package org.fossic.starsector.preprocessing.v3;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.junit.jupiter.api.Assumptions.assumeTrue;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Base64;
import java.util.List;
import org.fossic.starsector.preprocessing.JarWorkspace;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

final class Rc9BuildMainTest {
    @TempDir Path temp;

    @Test
    void buildsAndPublishesAllFourJarsWithoutOrdinaryWrites() throws Exception {
        String stock = System.getProperty("rc10.guard.stock");
        assumeTrue(stock != null, "provide -Drc10.guard.stock=<core> for the RC10 build");
        var maps = Path.of("mappings", "0.98.5a-RC10");
        var display = maps.resolve("windows/display");
        var output = temp.resolve("release");
        Files.createFile(manifest(API));
        Files.createFile(manifest(OBF));
        Files.writeString(temp.resolve("unidentified-vessel.txt"), "unidentified vessel");
        Rc9BuildMain.run(Path.of(stock), maps.resolve("structure"), display.resolve(API + ".tiny"),
                display.resolve(OBF + ".tiny"), temp, output);
        for (String jar : JarWorkspace.allJars()) assertTrue(Files.size(output.resolve(jar)) > 0, jar);
        try (var names = Files.list(temp)) {
            assertTrue(names.noneMatch(p -> p.getFileName().toString().startsWith("rc9-v3-")));
        }
    }

    @Test
    void requiresBothWritesFilesBeforeBuildingAnything() throws Exception {
        Files.createFile(temp.resolve(JarWorkspace.API_JAR + ".writes.tsv"));
        Path output = temp.resolve("release");
        Path absent = temp.resolve("not-needed");
        var error = assertThrows(IllegalArgumentException.class,
                () -> Rc9BuildMain.run(absent, absent, absent, absent, temp, output));
        assertTrue(error.getMessage().contains(JarWorkspace.OBF_JAR + ".writes.tsv"));
        assertFalse(Files.exists(output));
        try (var names = Files.list(temp)) {
            assertTrue(names.noneMatch(p -> p.getFileName().toString().startsWith("rc9-v3-")));
        }
    }

    @Test
    void requiresVesselPredicateAfterValidatingBothPlansBeforeProcessingStock() throws Exception {
        prepare(List.of(), List.of());
        var output = temp.resolve("release");
        var absent = temp.resolve("not-needed");
        var error = assertThrows(IllegalArgumentException.class,
                () -> Rc9BuildMain.run(absent, absent, tiny(), tiny(), temp, output));
        assertTrue(error.getMessage().contains("unidentified-vessel.txt"));
        assertFalse(Files.exists(output));
    }

    private static final String API = JarWorkspace.API_JAR;
    private static final String OBF = JarWorkspace.OBF_JAR;
    private static final String MAP = "tiny\t2\t0\tobf\tintermediary\nc\tfoo/A\tclass_1\n\tm\t()V\tx\tmethod_1\n";
    private static final List<String> LUDDIC = List.of(row(API, "001214", 0, "A", "增益已翻倍，因为在"),
            row(API, "001215", 1, "B", "时"), row(API, "001216", 2, "C", "翻倍"),
            row(API, "001217", 3, "doubled", "翻倍"));
    private static final List<String> PREPOSITIONS = List.of(row(OBF, "000835", 0, "at", ""),
            row(OBF, "000836", 1, "on", ""));
    private static final List<String> PROBE = List.of(row(API, "004821", 4, " to search", " 寻找"),
            row(API, "005094", 5, "Go to the ", "前往 "));
    private static final List<String> SYSTEM_TYPES = List.of(row(OBF, "000013", 2, "Nebula", "星云"),
            row(OBF, "000014", 3, "nebula", "星云"), row(OBF, "000015", 4, "Star System", "星系"),
            row(OBF, "000016", 5, "system", "星系"));

    @Test
    void acceptsCompleteGroupsAndLeavesStandalonePrerequisitesIndependentlyReviewable() throws Exception {
        prepare(LUDDIC, PREPOSITIONS);
        assertDoesNotThrow(this::validate);
        prepare(PROBE, SYSTEM_TYPES);
        assertDoesNotThrow(this::validate);
        prepare(PROBE.subList(1, 2), PREPOSITIONS);
        assertDoesNotThrow(this::validate);
        prepare(List.of(), List.of());
        assertDoesNotThrow(this::validate);
    }

    @Test
    void rejectsAMissingMemberOrPrerequisiteBeforeCreatingAnyBuildStage() throws Exception {
        for (int i = 0; i < LUDDIC.size(); i++) {
            prepare(without(LUDDIC, i), PREPOSITIONS);
            assertRejected("luddic-doubled", "00121" + (4 + i));
        }
        for (int i = 0; i < PREPOSITIONS.size(); i++) {
            prepare(LUDDIC, without(PREPOSITIONS, i));
            assertRejected("luddic-doubled", "00083" + (5 + i));
        }
        prepare(PROBE.subList(0, 1), SYSTEM_TYPES);
        assertRejected("coureuse-probe", "005094");
        for (int i = 0; i < SYSTEM_TYPES.size(); i++) {
            prepare(PROBE, without(SYSTEM_TYPES, i));
            assertRejected("coureuse-probe", "00001" + (3 + i));
        }
    }

    @Test
    void distinguishesAnEmptyTranslationFromWhitespaceAndChecksExactSourceAndTranslation() throws Exception {
        for (var invalid : List.of(row(OBF, "000835", 0, "at", " "), row(OBF, "000835", 0, "at ", ""))) {
            prepare(LUDDIC, List.of(invalid, PREPOSITIONS.get(1)));
            assertRejected("luddic-doubled", "000835");
        }
        prepare(List.of(PROBE.get(0), row(API, "005094", 5, "Go to the ", "前往")), SYSTEM_TYPES);
        assertRejected("coureuse-probe", "005094");
        prepare(List.of(row(API, "004821", 4, " to search", " "), PROBE.get(1)), SYSTEM_TYPES);
        assertRejected("coureuse-probe", "004821");
        prepare(List.of(LUDDIC.get(0), LUDDIC.get(1), LUDDIC.get(2), row(API, "001217", 3, "doubled", "加倍")),
                PREPOSITIONS);
        assertRejected("luddic-doubled", "001217");
    }

    @Test
    void singleJarModeCannotApplyADependentMember() throws Exception {
        prepare(PROBE, SYSTEM_TYPES);
        Path input = Files.createFile(temp.resolve(API));
        var error = assertThrows(IllegalArgumentException.class,
                () -> OrdinaryShadowMain.run(input, tiny(), manifest(API), temp.resolve("out")));
        assertTrue(error.getMessage().contains("requires Rc9BuildMain"));
    }

    private void prepare(List<String> api, List<String> obf) throws Exception {
        Files.writeString(tiny(), MAP);
        Files.write(manifest(API), api);
        Files.write(manifest(OBF), obf);
    }

    private void validate() throws Exception {
        Rc9WriteDependencies.validate(OrdinaryShadowMain.readManifest(tiny(), manifest(API), API),
                OrdinaryShadowMain.readManifest(tiny(), manifest(OBF), OBF));
    }

    private void assertRejected(String group, String id) throws Exception {
        var output = temp.resolve("release");
        var absent = temp.resolve("not-needed");
        var error = assertThrows(IllegalArgumentException.class,
                () -> Rc9BuildMain.run(absent, absent, tiny(), tiny(), temp, output));
        assertTrue(error.getMessage().contains("write dependency " + group));
        assertTrue(error.getMessage().contains("#" + id));
        assertFalse(Files.exists(output));
        try (var names = Files.list(temp)) {
            assertTrue(names.noneMatch(p -> p.getFileName().toString().startsWith("rc9-v3-")));
        }
    }

    private Path tiny() { return temp.resolve("map.tiny"); }
    private Path manifest(String jar) { return temp.resolve(jar + ".writes.tsv"); }

    private static List<String> without(List<String> rows, int index) {
        return rows.stream().filter(row -> !row.equals(rows.get(index))).toList();
    }

    private static String row(String jar, String id, int ordinal, String expected, String translated) {
        var encoder = Base64.getEncoder();
        return String.join("\t", jar + "#" + id, "class_1", "method_1", "()V", Integer.toString(ordinal),
                encoder.encodeToString(expected.getBytes(StandardCharsets.UTF_8)),
                encoder.encodeToString(translated.getBytes(StandardCharsets.UTF_8)));
    }
}
