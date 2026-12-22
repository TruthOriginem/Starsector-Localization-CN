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

class Rc9WriteDependenciesPlanetHazardTest {
    private static final String ORIGINAL = " has a hazard rating of %s.";
    private static final String MAP = """
            tiny\t2\t0\tobf\tintermediary
            c\tfixture/Planet\tclass_1
            \tm\t(FF)V\ta\tplanet
            """;

    @TempDir Path temp;

    @Test
    void separateBranchesAllowReviewIndependentlyAndKeepTheAsciiHighlightBoundary() throws Exception {
        var tiny = Files.writeString(temp.resolve("map.tiny"), MAP);
        var api = OrdinaryShadowMain.readManifest(tiny, Files.writeString(temp.resolve("api.tsv"), ""), API_JAR);
        for (var id : List.of("001274", "001279")) {
            var obf = plan(tiny, id, ORIGINAL, "的危险等级为 %s 。");
            assertDoesNotThrow(() -> Rc9WriteDependencies.validate(api, obf));
            assertDoesNotThrow(() -> Rc9WriteDependencies.requireStandalone(obf));
        }
    }

    @Test
    void rejectsTheObservedNoHighlightCaseAndNonAsciiBoundaryOnBothPaths() throws Exception {
        var tiny = Files.writeString(temp.resolve("map.tiny"), MAP);
        var api = OrdinaryShadowMain.readManifest(tiny, Files.writeString(temp.resolve("api.tsv"), ""), API_JAR);
        for (var id : List.of("001274", "001279")) {
            for (var invalid : List.of("的危险等级为 %s。", "的危险等级为 %s\u00a0。", "危险等级 %s %s 。", "危险等级 %s")) {
                var obf = plan(tiny, id, ORIGINAL, invalid);
                var error = assertThrows(IllegalArgumentException.class, () -> Rc9WriteDependencies.validate(api, obf));
                assertTrue(error.getMessage().contains("planet-hazard: " + OBF_JAR + "#" + id));
                assertThrows(IllegalArgumentException.class, () -> Rc9WriteDependencies.requireStandalone(obf));
            }
            var stale = plan(tiny, id, "stale source", "危险等级 %s 。");
            assertThrows(IllegalArgumentException.class, () -> Rc9WriteDependencies.validate(api, stale));
        }
    }

    private OrdinaryShadowMain.WritePlan plan(Path tiny, String id, String original, String translation) throws Exception {
        var row = String.join("\t", OBF_JAR + "#" + id, "class_1", "planet", "(FF)V", "0", encode(original), encode(translation));
        return OrdinaryShadowMain.readManifest(tiny, Files.writeString(temp.resolve("obf.tsv"), row + "\n"), OBF_JAR);
    }

    private static String encode(String value) {
        return Base64.getEncoder().encodeToString(value.getBytes(StandardCharsets.UTF_8));
    }
}
