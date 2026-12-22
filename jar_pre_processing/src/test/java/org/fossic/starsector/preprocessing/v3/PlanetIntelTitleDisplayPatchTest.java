package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.MarketPlanetTitleDisplayPatchTest.*;
import static org.fossic.starsector.preprocessing.v3.PlanetIntelTitleDisplayPatch.*;
import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Base64;
import java.util.List;
import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;

class PlanetIntelTitleDisplayPatchTest {
    private static final String JAR = "starfarer_obf.jar";

    @TempDir Path temp;

    @Test
    void rc10RetainsNativeGiantAndStarBranchesAndOnlyChangesTwoLiterals() throws Exception {
        var map = DisplayShadowMain.Symbols.load(TINY).owner(OWNER);
        var stock = read(map, false);
        var overlay = read(map, true);
        var target = map.method(overlay, METHOD, DESC);
        var code = ops(target);
        ((LdcInsnNode) code.get(102)).cst = "，";
        var before = bytes(overlay);
        var snapshot = OrdinarySiteEvidence.capture(overlay);
        apply(map, stock, overlay);
        var patched = bytes(overlay);
        BytecodeVerifier.verify(patched);
        for (var site : OrdinarySiteEvidence.rebind(JAR, OWNER, overlay, snapshot)) {
            if (!site.method().equals(target.name) || !site.descriptor().equals(DESC)) continue;
            int at = site.before();
            assertEquals(at == 76 || at == 84 ? -1 : at, site.after(), site.source());
        }
        assertThrows(IllegalArgumentException.class, () -> apply(map, stock, overlay));
        assertArrayEquals(patched, bytes(overlay));
        assertTitles(map.method(DisplayShadowMain.parse(new ClassReader(patched)), METHOD, DESC), false);
        restoreSuffixes(code, 76, 84);
        assertArrayEquals(before, bytes(overlay));
    }

    @Test
    void refusesDriftBeforeEitherWrite() throws Exception {
        var map = DisplayShadowMain.Symbols.load(TINY).owner(OWNER);
        for (int at : List.of(65, 76, 84, 85, 88)) {
            var stock = read(map, false);
            var overlay = read(map, true);
            var node = ops(map.method(overlay, METHOD, DESC)).get(at);
            if (node instanceof LdcInsnNode literal) literal.cst = "changed";
            else {
                ((MethodInsnNode) node).name = "changed";
                ((MethodInsnNode) ops(map.method(stock, METHOD, DESC)).get(at)).name = "changed";
            }
            var before = bytes(overlay);
            assertThrows(IllegalArgumentException.class, () -> apply(map, stock, overlay));
            assertArrayEquals(before, bytes(overlay));
        }
    }

    @Test
    void stockTitleInputsCannotBeWrittenByKeyOrByAliasedSite() throws Exception {
        for (String key : new String[] {"001266", "001267", "001268"}) {
            assertReserved(key, 102);
        }
        for (int ordinal : new int[] {65, 76, 78, 84, 86}) {
            assertReserved("099999", ordinal);
        }
    }

    @Test
    void originalHeadingSeparatorRemainsAnOrdinaryWrite() throws Exception {
        var manifest = manifest("001269", 102);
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
