package org.fossic.starsector.preprocessing.v3;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.file.Files;
import java.nio.file.Path;
import org.fossic.starsector.preprocessing.JarWorkspace;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

final class Rc9BuildMainTest {
    @TempDir Path temp;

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
}
