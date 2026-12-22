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

    @Test
    void crossMethodLookupsRequireEveryConsumerAndTheProducerOnBothPaths() throws Exception {
        checkLookup("no", "0", "000575", "000564", "000565");
        checkLookup("Lion's Guard Grand Armada", "甲", "001853", "004971", "004972");
        checkLookup("Askonia System Defense Armada", "乙", "001854", "004969", "004970");
        var caden = List.of("001853", "004971", "004972");
        var hyder = List.of("001854", "004969", "004970");
        var collision = new java.util.ArrayList<Row>();
        for (var id : caden) collision.add(row(id, "Lion's Guard Grand Armada", "同名"));
        for (var id : hyder) collision.add(row(id, "Askonia System Defense Armada", "同名"));
        rejectApi(collision);
        rejectApi(caden.stream().map(id -> row(id, "Lion's Guard Grand Armada", "Askonia System Defense Armada")).toList());
    }

    private void checkLookup(String source, String text, String... ids) throws Exception {
        var rows = java.util.Arrays.stream(ids).map(id -> row(id, source, text)).toList();
        checkAllowed(rows, List.of());
        for (var member : rows) {
            checkAllowed(List.of(), List.of(member));
            rejectApi(List.of(member));
            var partial = new java.util.ArrayList<>(rows);
            partial.remove(member);
            rejectApi(partial);
            partial.add(row(member.id(), source, text + " "));
            rejectApi(partial);
        }
        rejectApi(rows.stream().map(r -> row(r.id(), source, "\u3000")).toList());
        rejectApi(rows.stream().map(r -> row(r.id(), source + " ", text)).toList());
    }

    private void rejectApi(List<Row> rows) throws Exception {
        var tiny = Files.writeString(temp.resolve("map.tiny"), MAP, StandardCharsets.UTF_8);
        var api = plan(tiny, API_JAR, rows);
        var obf = plan(tiny, OBF_JAR, List.of());
        assertThrows(IllegalArgumentException.class, () -> Rc9WriteDependencies.validate(api, obf));
        assertThrows(IllegalArgumentException.class, () -> Rc9WriteDependencies.requireStandalone(api));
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
