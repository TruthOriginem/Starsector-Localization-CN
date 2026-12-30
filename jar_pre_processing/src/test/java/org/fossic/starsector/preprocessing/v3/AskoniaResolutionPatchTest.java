package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.AskoniaResolutionPatch.*;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.parse;
import static org.junit.jupiter.api.Assertions.*;
import static org.junit.jupiter.api.Assumptions.assumeTrue;
import static org.objectweb.asm.Opcodes.IF_ACMPEQ;

import java.nio.file.Path;
import java.util.List;
import java.util.zip.ZipFile;
import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.junit.jupiter.api.Test;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.Type;
import org.objectweb.asm.tree.*;

class AskoniaResolutionPatchTest {
    private static final String TRAINING = "starfarer.api.jar#007818";

    @Test void onlyTrainingCanBeRebound() {
        checkOrdinaryBinding(TRAINING, SOURCE, HYDER, "()V", 147);
        checkOrdinaryBinding("other", SOURCE, "other", "()V", 147);
        for (String key : List.of(TRAINING, "other")) {
            for (int at : List.of(56, 63, 67, 143)) assertThrows(IllegalArgumentException.class,
                    () -> checkOrdinaryBinding(key, SOURCE, HYDER, "()V", at));
            assertThrows(IllegalArgumentException.class, () -> checkOrdinaryBinding(key, SOURCE, VOLTURN, "()V", 51));
        }
        assertThrows(IllegalArgumentException.class, () -> checkOrdinaryBinding("other", SOURCE, HYDER, "()V", 147));
        assertThrows(IllegalArgumentException.class, () -> checkOrdinaryBinding(TRAINING, "other", HYDER, "()V", 147));
    }

    @Test void windowsRc10SkipsCadenBeforeBothSelectionsAndTransfersById() throws Exception {
        var reader = stockReader();
        var node = parse(reader);
        var map = symbols();
        var before = OrdinarySiteEvidence.capture(node);
        var patrol = map.method(node, "review_site_007818", "()V");
        var arrival = map.method(node, "patch_volturnArrival", "()V");
        var oldPatrol = ops(patrol);
        var oldArrival = ops(arrival);
        apply(map, parse(reader), node);
        var h = ops(patrol);
        var v = ops(arrival);
        assertEquals(oldPatrol.subList(0, 60), h.subList(0, 60));
        assertEquals(7, ((VarInsnNode) h.get(60)).var);
        assertEquals(Type.getObjectType("com/fs/starfarer/api/impl/campaign/fleets/PersonalFleetHoracioCaden"),
                ((LdcInsnNode) h.get(61)).cst);
        assertEquals("getFleet", ((MethodInsnNode) h.get(62)).name);
        assertEquals(IF_ACMPEQ, h.get(63).getOpcode());
        assertSame(((JumpInsnNode) h.get(59)).label, ((JumpInsnNode) h.get(63)).label);
        assertEquals(oldPatrol.subList(60, 158), h.subList(64, h.size()));
        assertEquals("lion's guard", ((LdcInsnNode) h.get(67)).cst);
        assertEquals(oldArrival.subList(0, 51), v.subList(0, 51));
        assertEquals("askonia_nav_buoy", ((LdcInsnNode) v.get(51)).cst);
        assertEquals(5, ((VarInsnNode) v.get(52)).var);
        assertEquals("getId", ((MethodInsnNode) v.get(53)).name);
        assertEquals("equals", ((MethodInsnNode) v.get(54)).name);
        assertEquals(oldArrival.subList(56, 105), v.subList(55, v.size()));
        var rebound = OrdinarySiteEvidence.rebind("starfarer.api.jar", OWNER, node, before);
        assertTrue(rebound.stream().anyMatch(row -> HYDER.equals(row.method()) && row.before() == 143
                && row.after() == 147 && "conducting training exercise".equals(row.source())));
        var writer = new ClassWriter(reader, 0);
        node.accept(writer);
        BytecodeVerifier.verify(writer.toByteArray());
        assertThrows(IllegalArgumentException.class, () -> apply(map, parse(reader), node));
    }

    @Test void windowsRc10RejectsEitherChangedPredicateBeforeAnyEdit() throws Exception {
        var reader = stockReader();
        var map = symbols();
        for (boolean patrol : List.of(true, false)) {
            var node = parse(reader);
            var h = map.method(node, "review_site_007818", "()V");
            var v = map.method(node, "patch_volturnArrival", "()V");
            ((LdcInsnNode) (patrol ? ops(h).get(63) : ops(v).get(54))).cst = "drift";
            var before = new ClassWriter(reader, 0);
            node.accept(before);
            assertThrows(IllegalArgumentException.class, () -> apply(map, parse(reader), node));
            var after = new ClassWriter(reader, 0);
            node.accept(after);
            assertArrayEquals(before.toByteArray(), after.toByteArray());
        }
    }

    private static ClassReader stockReader() throws Exception {
        String game = System.getProperty("askonia.stock");
        assumeTrue(game != null && !game.isBlank());
        try (var jar = new ZipFile(Path.of(game, "starfarer.api.jar").toFile())) {
            return new ClassReader(jar.getInputStream(jar.getEntry(SOURCE + ".class")));
        }
    }

    private static DisplayShadowMain.ResolvedClass symbols() throws Exception {
        return DisplayShadowMain.Symbols.load(Path.of("../data/mappings/jar/tiny/0.98.5a-RC10/windows/display/starfarer.api.jar.tiny")).owner(OWNER);
    }
}
