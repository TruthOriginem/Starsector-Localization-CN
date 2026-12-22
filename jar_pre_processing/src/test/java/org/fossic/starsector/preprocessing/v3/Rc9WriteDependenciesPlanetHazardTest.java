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
            for (var clean : List.of("的危险等级为 %s 。", " 的危险等级为 %1$s 。", " 的危险等级为 %40s （100%%）。")) {
                var obf = plan(tiny, id, ORIGINAL, clean);
                String errValidate = captureErr(() -> Rc9WriteDependencies.validate(api, obf));
                String errStandalone = captureErr(() -> Rc9WriteDependencies.requireStandalone(obf));
                assertFalse(errValidate.contains("SS_WARN:"), errValidate);
                assertFalse(errStandalone.contains("SS_WARN:"), errStandalone);
            }
        }
    }

    @Test
    void warnsOnBracesOrMissingAsciiBoundaryAndRejectsPlaceholderOrSourceDriftOnBothPaths() throws Exception {
        var tiny = Files.writeString(temp.resolve("map.tiny"), MAP);
        var api = OrdinaryShadowMain.readManifest(tiny, Files.writeString(temp.resolve("api.tsv"), ""), API_JAR);
        for (var id : List.of("001274", "001279")) {
            for (var warningOnly : List.of(
                    "的危险等级为 %s。",
                    "的危险等级为 %s\u00a0。",
                    "的危险等级为 %s  。",
                    " 的危险等级为 {%s}。",
                    " 的危险等级为 {%s} 。")) {
                var obf = plan(tiny, id, ORIGINAL, warningOnly);
                String errValidate = captureErr(() -> Rc9WriteDependencies.validate(api, obf));
                assertTrue(errValidate.contains("SS_WARN: " + OBF_JAR + "#" + id), errValidate);
                String errStandalone = captureErr(() -> Rc9WriteDependencies.requireStandalone(obf));
                assertTrue(errStandalone.contains("SS_WARN: " + OBF_JAR + "#" + id), errStandalone);
            }
            for (var invalid : List.of(
                    "危险等级 %s %s 。",
                    "危险等级 %d 。",
                    "危险等级 %2$s 。",
                    "危险等级 100% %s 。",
                    " ")) {
                var obf = plan(tiny, id, ORIGINAL, invalid);
                var error = assertThrows(IllegalArgumentException.class, () -> Rc9WriteDependencies.validate(api, obf));
                assertTrue(error.getMessage().contains("planet-hazard: ") && error.getMessage().contains(OBF_JAR + "#" + id),
                        error.getMessage());
                assertThrows(IllegalArgumentException.class, () -> Rc9WriteDependencies.requireStandalone(obf));
            }
            // "危险等级 %s" has 1 valid %s with no trailing ASCII space: now warns instead of throwing.
            var noTrailingSpace = plan(tiny, id, ORIGINAL, "危险等级 %s");
            assertTrue(captureErr(() -> Rc9WriteDependencies.validate(api, noTrailingSpace))
                    .contains("SS_WARN: " + OBF_JAR + "#" + id));
            var noPlaceholder = plan(tiny, id, ORIGINAL, "危险等级未知。");
            assertThrows(IllegalArgumentException.class, () -> Rc9WriteDependencies.validate(api, noPlaceholder));
            var stale = plan(tiny, id, "stale source", "危险等级 %s 。");
            assertThrows(IllegalArgumentException.class, () -> Rc9WriteDependencies.validate(api, stale));
        }
    }

    private static String captureErr(Runnable action) {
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

    private OrdinaryShadowMain.WritePlan plan(Path tiny, String id, String original, String translation) throws Exception {
        var row = String.join("\t", OBF_JAR + "#" + id, "class_1", "planet", "(FF)V", "0", encode(original), encode(translation));
        return OrdinaryShadowMain.readManifest(tiny, Files.writeString(temp.resolve("obf.tsv"), row + "\n"), OBF_JAR);
    }

    private static String encode(String value) {
        return Base64.getEncoder().encodeToString(value.getBytes(StandardCharsets.UTF_8));
    }
}
