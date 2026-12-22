package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.JarWorkspace.API_JAR;
import static org.fossic.starsector.preprocessing.JarWorkspace.OBF_JAR;
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Base64;
import java.util.List;
import org.fossic.starsector.preprocessing.v3.OrdinaryShadowMain.LiteralChange;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class Rc9WriteDependenciesSalvorsTallyTest {
    private static final String MAP = """
            tiny\t2\t0\tobf\tintermediary
            c\tfixture/SalvorsTallyIntel\tclass_1
            \tm\t()V\ta\tbullet
            \tm\t()V\tb\tdescription
            """;

    private record Row(String id, String method, int ordinal, String original, String translated) {
        String key() { return API_JAR + "#" + id; }

        String manifestLine() {
            return String.join("\t", key(), "class_1", method, "()V", Integer.toString(ordinal),
                    encode(original), encode(translated));
        }
    }

    private record Group(Row body, List<Row> prerequisites) {
        String name() { return "salvors-tally-" + body.id(); }
    }

    private static final List<Group> GROUPS = List.of(
            group(bullet("004029", 58, "%s unexplored planetside ruin", "%s 处未勘探的地表遗迹"),
                    bullet("004027", 49, "s", ""), bullet("004028", 53, "s", "")),
            group(bullet("004031", 96, "%s orbital installation", "%s 处轨道设施"), bullet("004030", 89, "s", "")),
            group(bullet("004033", 134, "%s derelict ship", "%s 艘遗弃舰"), bullet("004032", 127, "s", "")),
            group(bullet("004035", 172, "%s unexplored debris field", "%s 处未勘探的残骸区"), bullet("004034", 165, "s", "")),
            group(bullet("004037", 210, "%s other source", "%s 个其他"), bullet("004036", 203, "s", ""),
                    bullet("004038", 214, " of salvage", "打捞来源")),
            group(new Row("004042", "description", 52, ". The projected total value of the known salvage is %s.",
                    " 中可用的打捞物。已知打捞物的预计总价值为 %s。"),
                    new Row("004041", "description", 46, "A log of the salvage known to be available in the ",
                            "一份记录，列出了已知在 ")));

    @TempDir Path temp;

    @Test
    void eachBodyRequiresOnlyItsOwnCompanionsAndTheSixGroupsCanCoexist() throws Exception {
        var combined = new ArrayList<Row>();
        for (var group : GROUPS) {
            var rows = withBody(group, group.prerequisites());
            prepare(rows);
            assertDoesNotThrow(this::validate, group.name());
            combined.addAll(rows);
        }
        prepare(combined);
        assertDoesNotThrow(this::validate);
    }

    @Test
    void everyMissingCompanionFailsPreflightBeforeCreatingABuildStage() throws Exception {
        for (var group : GROUPS) {
            for (var missing : group.prerequisites()) {
                prepare(withBody(group, group.prerequisites().stream().filter(row -> !row.equals(missing)).toList()));
                var output = temp.resolve("release");
                var absent = temp.resolve("not-needed");
                var error = assertThrows(IllegalArgumentException.class,
                        () -> Rc9BuildMain.run(absent, absent, tiny(), tiny(), temp, output));
                assertEquals("write dependency " + group.name() + ": missing or changed prerequisite " + missing.key(),
                        error.getMessage());
                assertFalse(Files.exists(output));
                try (var names = Files.list(temp)) {
                    assertTrue(names.noneMatch(p -> p.getFileName().toString().startsWith("rc9-v3-")));
                }
            }
        }
    }

    @Test
    void companionSourceAndTranslationMustMatchExactlyIncludingWhitespaceAndEmptyWrites() throws Exception {
        for (var group : GROUPS) {
            for (var companion : group.prerequisites()) {
                var staleOriginal = companion.original().equals("s") ? "s " : companion.original().strip();
                var staleTranslation = companion.translated().isEmpty() ? " " : companion.translated().stripTrailing();
                if (staleTranslation.equals(companion.translated())) staleTranslation += " ";
                for (var wrong : List.of(
                        new Row(companion.id(), companion.method(), companion.ordinal(), staleOriginal, companion.translated()),
                        new Row(companion.id(), companion.method(), companion.ordinal(), companion.original(), staleTranslation))) {
                    var companions = group.prerequisites().stream().map(row -> row.equals(companion) ? wrong : row).toList();
                    prepare(withBody(group, companions));
                    var error = assertThrows(IllegalArgumentException.class, this::validate);
                    assertEquals("write dependency " + group.name() + ": missing or changed prerequisite " + companion.key(),
                            error.getMessage());
                }
            }
        }
    }

    @Test
    void everyCompanionIsIndependentlyWritableWhenItsBodyIsAbsent() throws Exception {
        for (var group : GROUPS) {
            for (var companion : group.prerequisites()) {
                prepare(List.of(companion));
                var plan = OrdinaryShadowMain.readManifest(tiny(), manifest(API_JAR), API_JAR);
                assertEquals(new LiteralChange(companion.original(), companion.translated()), plan.change(companion.key()));
                assertDoesNotThrow(() -> Rc9WriteDependencies.requireStandalone(plan), companion.key());
                assertDoesNotThrow(this::validate, companion.key());
            }
        }
    }

    @Test
    void dependentBodiesStillRequireTheIntegratedBuildPath() throws Exception {
        for (var group : GROUPS) {
            prepare(withBody(group, group.prerequisites()));
            var plan = OrdinaryShadowMain.readManifest(tiny(), manifest(API_JAR), API_JAR);
            var error = assertThrows(IllegalArgumentException.class, () -> Rc9WriteDependencies.requireStandalone(plan));
            assertEquals("write dependency " + group.name() + " requires Rc9BuildMain", error.getMessage());
        }
    }

    private void prepare(List<Row> rows) throws Exception {
        Files.writeString(tiny(), MAP);
        Files.write(manifest(API_JAR), rows.stream().map(Row::manifestLine).toList());
        Files.writeString(manifest(OBF_JAR), "");
    }

    private void validate() throws Exception {
        Rc9WriteDependencies.validate(OrdinaryShadowMain.readManifest(tiny(), manifest(API_JAR), API_JAR),
                OrdinaryShadowMain.readManifest(tiny(), manifest(OBF_JAR), OBF_JAR));
    }

    private static List<Row> withBody(Group group, List<Row> companions) {
        var rows = new ArrayList<>(companions);
        rows.add(group.body());
        return rows;
    }

    private static Group group(Row body, Row... prerequisites) { return new Group(body, List.of(prerequisites)); }

    private static Row bullet(String id, int ordinal, String original, String translated) {
        return new Row(id, "bullet", ordinal, original, translated);
    }

    private static String encode(String text) {
        return Base64.getEncoder().encodeToString(text.getBytes(StandardCharsets.UTF_8));
    }

    private Path tiny() { return temp.resolve("map.tiny"); }
    private Path manifest(String jar) { return temp.resolve(jar + ".writes.tsv"); }
}
