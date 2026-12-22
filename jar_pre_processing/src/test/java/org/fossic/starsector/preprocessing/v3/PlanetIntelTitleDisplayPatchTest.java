package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.PlanetIntelTitleDisplayPatch.*;
import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Base64;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class PlanetIntelTitleDisplayPatchTest {
    private static final String JAR = "starfarer_obf.jar";
    private static final Path TINY = Path.of("mappings/0.98.5a-RC9/windows/display", JAR + ".tiny");

    @TempDir Path temp;

    @Test
    void stockTitleInputsCannotBeWrittenByKeyOrByAliasedSite() throws Exception {
        for (String key : new String[] {"001266", "001267", "001268"}) {
            assertReserved(key, 109);
        }
        for (int ordinal : new int[] {65, 78, 86}) {
            assertReserved("099999", ordinal);
        }
    }

    @Test
    void relocatedHeadingSeparatorRemainsAnOrdinaryWrite() throws Exception {
        var manifest = manifest("001269", 109);
        var plan = OrdinaryShadowMain.readManifest(TINY, manifest, JAR);
        assertEquals(new OrdinaryShadowMain.LiteralChange(", ", "，"), plan.change(JAR + "#001269"));
    }

    private void assertReserved(String id, int ordinal) throws Exception {
        var manifest = manifest(id, ordinal);
        var failure = assertThrows(IllegalArgumentException.class,
                () -> OrdinaryShadowMain.readManifest(TINY, manifest, JAR));
        assertTrue(failure.getMessage().contains("reserved stock planet-intel title input"), failure.getMessage());
    }

    private Path manifest(String id, int ordinal) throws Exception {
        return Files.writeString(temp.resolve(id + "-" + ordinal + ".tsv"), String.join("\t",
                JAR + "#" + id, OWNER, METHOD, DESC, Integer.toString(ordinal), b64(", "), b64("，")) + "\n",
                StandardCharsets.UTF_8);
    }

    private static String b64(String text) {
        return Base64.getEncoder().encodeToString(text.getBytes(StandardCharsets.UTF_8));
    }
}
