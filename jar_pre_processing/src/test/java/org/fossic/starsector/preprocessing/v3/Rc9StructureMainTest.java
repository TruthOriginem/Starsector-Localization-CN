package org.fossic.starsector.preprocessing.v3;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.file.Files;
import java.nio.file.Path;
import org.fossic.starsector.preprocessing.JarWorkspace;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

final class Rc9StructureMainTest {
    @TempDir Path temp;

    @Test
    void refusesToReplaceAnExistingOutput() throws Exception {
        Path output = Files.createDirectory(temp.resolve("existing"));
        Path sentinel = Files.writeString(output.resolve("keep"), "untouched");
        var error = assertThrows(IllegalArgumentException.class, () -> Rc9StructureMain.run(temp, temp, output));
        assertTrue(error.getMessage().contains("output already exists"));
        assertEquals("untouched", Files.readString(sentinel));
    }

    @Test
    void noOutputWhenAStockJarIsMissing() throws Exception {
        Path stock = Files.createDirectory(temp.resolve("stock"));
        for (var jar : JarWorkspace.allJars()) {
            if (!jar.equals(JarWorkspace.SOUND_OBF_JAR)) Files.createFile(stock.resolve(jar));
        }
        Path output = temp.resolve("structured");
        var error = assertThrows(IllegalArgumentException.class, () -> Rc9StructureMain.run(stock, temp, output));
        assertTrue(error.getMessage().contains(JarWorkspace.SOUND_OBF_JAR));
        assertFalse(Files.exists(output));
    }
}
