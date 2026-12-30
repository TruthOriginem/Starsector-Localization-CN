package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.ShipDetailStatDisplayPatch.OWNER;
import static org.fossic.starsector.preprocessing.v3.ShipDetailStatDisplayPatch.apply;
import static org.junit.jupiter.api.Assertions.*;
import static org.junit.jupiter.api.Assumptions.assumeTrue;

import java.nio.file.Path;
import java.util.List;
import java.util.function.Consumer;
import java.util.zip.ZipFile;
import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;

/** Run against an untouched RC10 Jar and optionally the structural stage from the same build. */
public class ShipDetailStatDisplayPatchTest {
    private static final Path TINY = Path.of("../data/mappings/jar/tiny", "0.98.5a-RC10", "windows", "display", "starfarer_obf.jar.tiny");
    private static final String ARC = "(IILjava/lang/String;Lcom/fs/starfarer/api/combat/StatBonus;FFZZZ)V";
    private static final String MANEUVER = "(IILjava/lang/String;Ljava/lang/String;Lcom/fs/starfarer/api/combat/MutableStat;Z)V";
    private DisplayShadowMain.ResolvedClass map;
    private ClassNode stock;
    private ClassNode overlay;

    @BeforeEach
    void setup() throws Exception {
        String path = System.getProperty("shipDetailStat.stockObf", System.getProperty("shipDetailPhase.stockObf"));
        assumeTrue(path != null, "set shipDetailStat.stockObf to the stock RC10 Jar");
        map = DisplayShadowMain.Symbols.load(TINY).owner(OWNER);
        stock = read(path);
        overlay = read(System.getProperty("shipDetailStat.overlayObf", path));
    }

    @Test
    void changesOnlyTheTwoTitleGroupsWithoutShiftingOrdinaryWrites() {
        // An unrelated ordinary translation in the same method must survive.
        literal(panel(overlay), 340).cst = "船体结构值";
        var before = bytes(overlay);
        var sites = OrdinarySiteEvidence.capture(overlay);
        apply(map, stock, overlay);
        var encoded = bytes(overlay);
        BytecodeVerifier.verify(encoded);
        var rows = OrdinarySiteEvidence.rebind("starfarer_obf.jar", OWNER, overlay, sites);
        assertTrue(rows.stream().allMatch(r -> r.after() == -1 || r.after() == r.before()));
        assertEquals(List.of(23, 86, 110, 446, 531, 1698), rows.stream().filter(r -> r.after() == -1)
                .map(OrdinarySiteEvidence.Row::before).sorted().toList());

        var emitted = DisplayShadowMain.parse(new ClassReader(encoded));
        restore(panel(emitted), 446, "护盾角度", "Shield arc");
        restore(panel(emitted), 1698, "护盾角度", "Shield arc");
        restore(arc(emitted), 86, "护盾角度", "Shield arc");
        restore(arc(emitted), 110, "护盾角度", "Shield arc");
        restore(panel(emitted), 531, "机动性", "Maneuverability");
        restore(maneuver(emitted), 23, "机动性", "maneuverability");
        assertArrayEquals(before, bytes(emitted));
    }

    @Test
    void rejectsEachPartialGroupWithoutWritingEitherTitle() {
        for (int at : List.of(446, 531, 1698)) reject(n -> literal(panel(n), at).cst = "drift", false);
        for (int at : List.of(86, 110)) reject(n -> literal(arc(n), at).cst = "护盾角度", false);
        reject(n -> literal(maneuver(n), 23).cst = "机动性", false);
        reject(n -> literal(maneuver(n), 23).cst = "Maneuverability", true);
    }

    @Test
    void rejectsIdenticalStockAndOverlayDriftInFormatDecisionsAndConsumers() {
        reject(n -> ((MethodInsnNode) ops(panel(n)).get(448)).name = "wrongBonus", true);
        reject(n -> ((MethodInsnNode) ops(arc(n)).get(88)).name = "contains", true);
        reject(n -> ((JumpInsnNode) ops(arc(n)).get(113)).label = ((JumpInsnNode) ops(arc(n)).get(89)).label, true);
        reject(n -> literal(arc(n), 117).cst = 359f, true);
        reject(n -> literal(arc(n), 174).cst = "", true);
        reject(n -> ((MethodInsnNode) ops(maneuver(n)).get(22)).name = "toUpperCase", true);
        reject(n -> ((MethodInsnNode) ops(maneuver(n)).get(76)).name = "wrongRow", true);
    }

    private void reject(Consumer<ClassNode> edit, boolean both) {
        var base = DisplayShadowMain.parse(new ClassReader(bytes(stock)));
        var candidate = DisplayShadowMain.parse(new ClassReader(bytes(overlay)));
        if (both) edit.accept(base);
        edit.accept(candidate);
        var before = bytes(candidate);
        assertThrows(IllegalArgumentException.class, () -> apply(map, base, candidate));
        assertArrayEquals(before, bytes(candidate));
    }

    private MethodNode panel(ClassNode n) { return map.method(n, "method_000377", "()V"); }
    private MethodNode arc(ClassNode n) { return map.method(n, "formatDetailStat", ARC); }
    private MethodNode maneuver(ClassNode n) { return map.method(n, "formatDetailManeuverability", MANEUVER); }
    private static LdcInsnNode literal(MethodNode method, int at) { return (LdcInsnNode) ops(method).get(at); }

    private static void restore(MethodNode method, int at, String expected, String original) {
        var ldc = literal(method, at);
        assertEquals(expected, ldc.cst);
        ldc.cst = original;
    }

    private ClassNode read(String jar) throws Exception {
        try (var zip = new ZipFile(jar); var in = zip.getInputStream(zip.getEntry(map.entry()))) {
            return DisplayShadowMain.parse(new ClassReader(in));
        }
    }

    private static byte[] bytes(ClassNode node) {
        var writer = new ClassWriter(0);
        node.accept(writer);
        return writer.toByteArray();
    }
}
