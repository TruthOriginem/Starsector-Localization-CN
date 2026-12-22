package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.JarWorkspace.API_JAR;
import static org.fossic.starsector.preprocessing.JarWorkspace.OBF_JAR;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Base64;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class Rc9WriteDependenciesControlLabelsTest {
    @TempDir Path temp;

    private static String row(int id, String source, String translation) {
        return String.join("\t", OBF_JAR + "#%06d".formatted(id), "shadow/Control", "test", "()V",
                Integer.toString(id), encode(source), encode(translation));
    }

    private static String encode(String text) {
        return Base64.getEncoder().encodeToString(text.getBytes(StandardCharsets.UTF_8));
    }

    private void check(boolean valid, String... rows) throws Exception {
        var tiny = Files.writeString(temp.resolve("map.tiny"), """
                tiny\t2\t0\tobf\tintermediary
                c\tControl\tshadow/Control
                \tm\t()V\ttest\ttest
                """);
        var api = OrdinaryShadowMain.readManifest(tiny, Files.writeString(temp.resolve("api"), ""), API_JAR);
        var obf = OrdinaryShadowMain.readManifest(tiny, Files.write(temp.resolve("obf"), List.of(rows)), OBF_JAR);
        if (valid) {
            Rc9WriteDependencies.validate(api, obf);
            Rc9WriteDependencies.requireStandalone(obf);
        } else {
            assertThrows(IllegalArgumentException.class, () -> Rc9WriteDependencies.validate(api, obf));
            assertThrows(IllegalArgumentException.class, () -> Rc9WriteDependencies.requireStandalone(obf));
        }
    }

    @Test void tabLookupAndShortcutsUseDistinctEffectiveLabels() throws Exception {
        check(true);
        check(true, row(56, "Fleet", "舰队"), row(3574, "Fleet", "舰队"));
        check(false, row(56, "Fleet", "Refit"), row(3574, "Fleet", "Refit"));
        for (int id : List.of(58, 3568, 3569, 3570, 3575)) check(false, row(id, "Refit", "改装"));
        check(false, row(61, "Map", "　"), row(3571, "Map", "　"));
    }

    @Test void slotKeysMustBeDistinctEvenAcrossComponentBoundaries() throws Exception {
        check(true, row(4397, "Large", "大型"));
        check(false, row(4397, "Large", "\u00a0"));
        check(false, row(4397, "Drift", "大型"));
        check(false, row(4397, "Large", "A"), row(4398, "Medium", "AB"),
                row(4400, " Ballistic", "BC"), row(4401, " Energy", "C"));
        check(false, row(4416, "Fighter Bay", "甲板"));
        for (var bay : List.of("战机甲板", "Large Energy")) {
            check(bay.equals("战机甲板"), row(4407, "Fighter Bay", bay), row(4416, "Fighter Bay", bay),
                    row(4417, "Fighter Bay", bay));
        }
    }

    @Test void launcherUsesLiteralSuffixAndNonNumericOff() throws Exception {
        check(false, row(3662, " samples", "倍"));
        check(false, row(3665, "Off", "关闭"));
        for (var suffix : List.of(" 倍", "", " (倍)", "[", "-", " 倍２")) {
            check(suffix.equals(" 倍"), row(3638, " samples", suffix), row(3654, " samples", suffix),
                    row(3662, " samples", suffix), row(3664, " samples", suffix));
        }
        for (var off : List.of("关闭", "4 samples", "０", "-2147483648", "")) {
            check(off.equals("关闭"), row(3639, "Off", off), row(3655, "Off", off),
                    row(3663, "Off", off), row(3665, "Off", off));
        }
    }
}
