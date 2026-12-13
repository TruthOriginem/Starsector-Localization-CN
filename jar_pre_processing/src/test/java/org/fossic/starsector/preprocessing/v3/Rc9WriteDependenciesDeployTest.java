package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.JarWorkspace.API_JAR;
import static org.fossic.starsector.preprocessing.JarWorkspace.OBF_JAR;
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Base64;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class Rc9WriteDependenciesDeployTest {
    private static final String MAP = """
            tiny\t2\t0\tobf\tintermediary
            c\tfixture/Buttons\tclass_1
            \tm\t()V\ta\tbuttons
            """;
    private static final String LOOKUP = "004217";
    private static final String BUTTON = "004887";

    @TempDir Path temp;

    @Test
    void allowsNeitherOrMatchingNonblankTranslations() throws Exception {
        checkAllowed(List.of(), List.of());
        for (var translation : List.of("部署", "出击")) {
            checkAllowed(List.of(), List.of(row(LOOKUP, "Deploy", translation), row(BUTTON, "Deploy", translation)));
        }
    }

    @Test
    void rejectsIncompleteDifferentBlankOrStalePairsOnBothPaths() throws Exception {
        for (var id : List.of(LOOKUP, BUTTON)) {
            checkRejected(List.of(row(id, "Deploy", "部署")));
        }
        checkRejected(List.of(row(LOOKUP, "Deploy", "部署"), row(BUTTON, "Deploy", "出击")));
        checkRejected(List.of(row(LOOKUP, "Deploy", "部署"), row(BUTTON, "Deploy", "部署 ")));
        for (var blank : List.of("", " \t", "\n", "\u00a0", "\u3000")) {
            checkRejected(List.of(row(LOOKUP, "Deploy", blank), row(BUTTON, "Deploy", blank)));
            checkRejected(List.of(row(LOOKUP, "Deploy", blank), row(BUTTON, "Deploy", "部署")));
            checkRejected(List.of(row(LOOKUP, "Deploy", "部署"), row(BUTTON, "Deploy", blank)));
        }
        checkRejected(List.of(row(LOOKUP, "DEPLOY", "部署"), row(BUTTON, "Deploy", "部署")));
        checkRejected(List.of(row(LOOKUP, "Deploy", "部署"), row(BUTTON, "Deployed", "部署")));
    }

    @Test
    void ignoresApiSameIdsAndAdjacentObfLiterals() throws Exception {
        var api = List.of(row(LOOKUP, "Deploy", "甲"), row(BUTTON, "Deploy", "乙"));
        var adjacent = List.of(row("004218", "DEPLOY", "甲"), row("004219", "DEPLOY", "乙"),
                row("004890", "Deployed", "甲"), row("004891", "Deployed", "乙"));
        checkAllowed(api, adjacent);
        checkRejectedWithApi(api, List.of(row(LOOKUP, "Deploy", "部署")));
        checkRejectedWithApi(api, List.of(row(BUTTON, "Deploy", "部署")));
    }

    private void checkAllowed(List<Row> apiRows, List<Row> obfRows) throws Exception {
        var tiny = Files.writeString(temp.resolve("map.tiny"), MAP, StandardCharsets.UTF_8);
        var api = plan(tiny, API_JAR, apiRows);
        var obf = plan(tiny, OBF_JAR, obfRows);
        assertDoesNotThrow(() -> Rc9WriteDependencies.validate(api, obf));
        assertDoesNotThrow(() -> Rc9WriteDependencies.requireStandalone(api));
        assertDoesNotThrow(() -> Rc9WriteDependencies.requireStandalone(obf));
    }

    private void checkRejected(List<Row> obfRows) throws Exception {
        checkRejectedWithApi(List.of(), obfRows);
    }

    private void checkRejectedWithApi(List<Row> apiRows, List<Row> obfRows) throws Exception {
        var tiny = Files.writeString(temp.resolve("map.tiny"), MAP, StandardCharsets.UTF_8);
        var api = plan(tiny, API_JAR, apiRows);
        var obf = plan(tiny, OBF_JAR, obfRows);
        var combined = assertThrows(IllegalArgumentException.class, () -> Rc9WriteDependencies.validate(api, obf));
        assertTrue(combined.getMessage().contains("tutorial-deploy"));
        var standalone = assertThrows(IllegalArgumentException.class, () -> Rc9WriteDependencies.requireStandalone(obf));
        assertTrue(standalone.getMessage().contains("tutorial-deploy"));
    }

    private record Row(String id, String original, String translation) {}

    private static Row row(String id, String original, String translation) {
        return new Row(id, original, translation);
    }

    private OrdinaryShadowMain.WritePlan plan(Path tiny, String jar, List<Row> rows) throws Exception {
        var lines = new java.util.ArrayList<String>();
        for (int i = 0; i < rows.size(); i++) {
            var row = rows.get(i);
            lines.add(String.join("\t", jar + "#" + row.id(), "class_1", "buttons", "()V",
                    Integer.toString(i), encode(row.original()), encode(row.translation())));
        }
        return OrdinaryShadowMain.readManifest(tiny,
                Files.write(temp.resolve(jar + ".tsv"), lines, StandardCharsets.UTF_8), jar);
    }

    private static String encode(String value) {
        return Base64.getEncoder().encodeToString(value.getBytes(StandardCharsets.UTF_8));
    }
}
