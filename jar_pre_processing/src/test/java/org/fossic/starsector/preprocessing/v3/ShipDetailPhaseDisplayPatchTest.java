package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.ShipDetailPhaseDisplayPatch.*;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.junit.jupiter.api.Assertions.*;
import static org.junit.jupiter.api.Assumptions.assumeTrue;
import static org.objectweb.asm.Opcodes.*;

import java.lang.reflect.InvocationTargetException;
import java.nio.file.Path;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Consumer;
import java.util.zip.ZipFile;
import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.junit.jupiter.api.Test;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.Type;
import org.objectweb.asm.commons.ClassRemapper;
import org.objectweb.asm.commons.SimpleRemapper;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.FieldNode;
import org.objectweb.asm.tree.FrameNode;
import org.objectweb.asm.tree.LabelNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.LineNumberNode;
import org.objectweb.asm.tree.MethodNode;

public class ShipDetailPhaseDisplayPatchTest {
    private static final String EN = "Phase Cloak";
    private static final String ZH = "相位线圈";
    private static final List<Integer> FALLBACKS = List.of(365, 1617);
    private static final Path TINY = Path.of("mappings", "0.98.5a-RC9", "windows", "display", "starfarer_obf.jar.tiny");

    @Test
    void rc9WindowsPreserveStockInstructionsAndRunOnJvmBeforeOrAfterOrdinaryWrites() throws Exception {
        var map = mapping();
        var stockPath = stockPath();
        var stock = read(stockPath, map);
        for (boolean ordinaryFirst : new boolean[]{false, true}) {
            var overlay = read(Path.of(System.getProperty("shipDetailPhase.overlayObf", stockPath.toString())), map);
            var target = map.method(overlay, METHOD, DESC);
            var originals = ops(target);
            var init = initializer(overlay);
            var initReturn = ops(init).get(2);
            var oldStack = target.maxStack;
            var initStack = init.maxStack;
            var methodCount = overlay.methods.size();
            var fieldCount = overlay.fields.size();
            if (ordinaryFirst) {
                for (int i : FALLBACKS) {
                    ((LdcInsnNode) originals.get(i + 10)).cst = "防御";
                    ((LdcInsnNode) originals.get(i + 16)).cst = "特殊";
                }
            }
            var before = bytes(overlay);
            var sites = OrdinarySiteEvidence.capture(overlay);
            apply(map, stock, overlay);

            var encoded = bytes(overlay);
            BytecodeVerifier.verify(encoded);
            var emitted = DisplayShadowMain.parse(new ClassReader(encoded));
            var rows = OrdinarySiteEvidence.rebind("starfarer_obf.jar", OWNER, overlay, sites);
            assertEquals(FALLBACKS, rows.stream().filter(r -> r.after() < 0).map(OrdinarySiteEvidence.Row::before).toList());
            assertTrue(rows.stream().filter(r -> r.after() < 0).allMatch(r -> r.source().equals(EN)));
            assertEquals(overlay.methods.size(), methodCount + 2);
            assertEquals(overlay.fields.size(), fieldCount + 1);

            var panel = project(map, emitted).getConstructor().newInstance();
            for (int layout = 0; layout < 2; layout++) {
                var render = panel.getClass().getMethod("render" + layout, Ship.class, int.class);
                String defense = ordinaryFirst ? "防御" : "Defense";
                String special = ordinaryFirst ? "特殊" : "Special";
                int x = layout == 0 ? 1 : 9;
                int y = layout == 0 ? 0 : 2;
                var absent = new Ship(null);
                assertEquals(new Row(x, y, defense, ZH), render.invoke(panel, absent, 9));
                assertEquals(1, absent.calls);
                for (var sample : List.of(new Sample("phasecloak", new String(EN), defense, ZH, false),
                        new Sample("phasecloak", new String(ZH), defense, ZH, false),
                        new Sample("mod", EN, defense, EN, true), new Sample("mod", new String(EN), defense, EN, true),
                        new Sample("mod", ZH, special, ZH, true), new Sample("mod", new String(ZH), special, ZH, true),
                        new Sample("phasecloak", new String("Custom cloak"), special, "Custom cloak", true),
                        new Sample("Phasecloak", new String(ZH), special, ZH, true),
                        new Sample(null, new String(ZH), special, ZH, true),
                        new Sample("phasecloak", new String("Phase Cloak "), special, "Phase Cloak ", true))) {
                    var spec = new Spec(sample.id(), sample.name());
                    var system = new SystemFixture(spec);
                    var ship = new Ship(system);
                    var row = (Row) render.invoke(panel, ship, 9);
                    assertEquals(new Row(x, y, sample.title(), sample.value()), row, sample.toString());
                    if (sample.keepIdentity()) assertSame(sample.name(), row.value());
                    assertEquals(2, ship.calls);
                    assertEquals(1, system.calls);
                    assertEquals(1, spec.nameCalls);
                    assertEquals(EN.equals(sample.name()) || ZH.equals(sample.name()) ? 1 : 0, spec.idCalls);
                }
                var nullName = new Ship(new SystemFixture(new Spec("phasecloak", null)));
                assertInstanceOf(NullPointerException.class,
                        assertThrows(InvocationTargetException.class, () -> render.invoke(panel, nullName, 9)).getCause());
            }

            // Undo only the allowed edits. This includes the untouched equals operands/branches,
            // all original getters and frames, unrelated literals/operands, and class initializer body.
            var patched = ops(target);
            for (int layout = 0; layout < FALLBACKS.size(); layout++) {
                int i = FALLBACKS.get(layout);
                target.instructions.set(patched.get(i + layout * 3), originals.get(i));
                target.instructions.remove(originals.get(i + 8).getPrevious());
                target.instructions.remove(originals.get(i + 8).getNext());
                target.instructions.remove(originals.get(i + 22).getNext());
            }
            for (int n = 0; n < 5; n++) init.instructions.remove(initReturn.getPrevious());
            target.maxStack = oldStack;
            init.maxStack = initStack;
            overlay.fields.remove(fieldCount);
            overlay.methods.subList(methodCount, overlay.methods.size()).clear();
            assertArrayEquals(before, bytes(overlay));
        }
    }

    @Test
    void rejectsRewrittenOperandsStockDriftAndMemberCollisionsWithoutPartialEdits() throws Exception {
        var map = mapping();
        var stockPath = stockPath();
        var stock = read(stockPath, map);
        for (int index : List.of(365, 378, 1617, 1630)) {
            reject(map, stock, n -> ((LdcInsnNode) ops(map.method(n, METHOD, DESC)).get(index)).cst = ZH);
        }
        reject(map, stock, n -> ((FieldInsnNode) ops(initializer(n)).get(1)).name = "wrongInitializer");
        reject(map, stock, n -> n.fields.add(new FieldNode(ACC_PRIVATE, "cn$shipDetailPhaseDefault", "I", null, null)));
        reject(map, stock, n -> n.methods.add(new MethodNode(ACC_PRIVATE | ACC_NATIVE, "cn$shipDetailPhaseDisplay", "()I", null, null)));
        // Even identically drifted inputs must match the pinned stock window.
        var wrongStock = read(stockPath(), map);
        var wrongOverlay = read(stockPath(), map);
        for (var n : List.of(wrongStock, wrongOverlay)) {
            ((LdcInsnNode) ops(map.method(n, METHOD, DESC)).get(1633)).cst = "unrecognized stock category";
        }
        assertUnchangedRejection(map, wrongStock, wrongOverlay);
    }

    private static void reject(DisplayShadowMain.ResolvedClass map, ClassNode stock, Consumer<ClassNode> drift) throws Exception {
        var overlay = read(stockPath(), map);
        drift.accept(overlay);
        assertUnchangedRejection(map, stock, overlay);
    }

    private static void assertUnchangedRejection(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        var before = bytes(overlay);
        assertThrows(IllegalArgumentException.class, () -> apply(map, stock, overlay));
        assertArrayEquals(before, bytes(overlay));
    }

    // Extract the two emitted windows with their jumps, plus the actual marker initialization and helpers.
    // Stand-ins avoid booting the game and expose the row arguments and getter counts to the test.
    private static Class<?> project(DisplayShadowMain.ResolvedClass map, ClassNode panel) {
        var name = "ShipDetailPhaseFixture";
        var sink = map.method(panel, ROW_METHOD, ROW_DESC);
        var rowType = Type.getReturnType(sink.desc).getInternalName();
        var rename = new SimpleRemapper(Map.of(panel.name, name, rowType, Type.getInternalName(Row.class),
                "com/fs/starfarer/combat/entities/Ship", Type.getInternalName(Ship.class),
                "com/fs/starfarer/combat/systems/F", Type.getInternalName(SystemFixture.class),
                "com/fs/starfarer/loading/specs/do", Type.getInternalName(Spec.class)));
        var writer = new ClassWriter(ClassWriter.COMPUTE_FRAMES);
        var out = new ClassRemapper(writer, rename);
        out.visit(V17, ACC_PUBLIC, panel.name, null, "java/lang/Object", null);
        for (var f : panel.fields) {
            if (f.name.equals(((FieldInsnNode) ops(initializer(panel)).get(1)).name) || f.name.startsWith("cn$shipDetailPhase")) {
                f.accept(out);
            }
        }
        initializer(panel).accept(out);
        panel.methods.stream().filter(m -> m.name.startsWith("cn$shipDetailPhase")).forEach(m -> m.accept(out));
        var ctor = out.visitMethod(ACC_PUBLIC, "<init>", "()V", null, null);
        ctor.visitVarInsn(ALOAD, 0);
        ctor.visitMethodInsn(INVOKESPECIAL, "java/lang/Object", "<init>", "()V", false);
        ctor.visitInsn(RETURN);
        ctor.visitMaxs(0, 0);
        ctor.visitEnd();

        var code = ops(map.method(panel, METHOD, DESC));
        for (int layout = 0; layout < FALLBACKS.size(); layout++) {
            int first = FALLBACKS.get(layout) + layout * 3;
            var end = code.get(first + 26);
            var body = new MethodNode(ACC_PUBLIC, "render" + layout,
                    "(Lcom/fs/starfarer/combat/entities/Ship;I)L" + rowType + ";", null, null);
            body.visitVarInsn(ALOAD, 1);
            body.visitVarInsn(ASTORE, 11);
            body.visitVarInsn(ILOAD, 2);
            body.visitVarInsn(ISTORE, 17);
            var labels = new IdentityHashMap<LabelNode, LabelNode>();
            for (var p = code.get(first); p != end; p = p.getNext()) {
                if (p instanceof LabelNode label) labels.put(label, new LabelNode());
            }
            for (var p = code.get(first); ; p = p.getNext()) {
                if (!(p instanceof FrameNode || p instanceof LineNumberNode)) body.instructions.add(p.clone(labels));
                if (p == end) break;
            }
            body.visitInsn(ARETURN);
            body.visitMaxs(0, 0);
            body.accept(out);
        }
        var row = out.visitMethod(ACC_PUBLIC, sink.name, sink.desc, null, null);
        row.visitTypeInsn(NEW, rowType);
        row.visitInsn(DUP);
        row.visitVarInsn(ILOAD, 1);
        row.visitVarInsn(ILOAD, 2);
        row.visitVarInsn(ALOAD, 3);
        row.visitVarInsn(ALOAD, 4);
        row.visitMethodInsn(INVOKESPECIAL, rowType, "<init>", "(IILjava/lang/String;Ljava/lang/String;)V", false);
        row.visitInsn(ARETURN);
        row.visitMaxs(0, 0);
        row.visitEnd();
        out.visitEnd();
        var encoded = writer.toByteArray();
        return new ClassLoader(ShipDetailPhaseDisplayPatchTest.class.getClassLoader()) {
            Class<?> loadFixture() { return defineClass(name, encoded, 0, encoded.length); }
        }.loadFixture();
    }

    private static Path stockPath() {
        var path = System.getProperty("shipDetailPhase.stockObf");
        assumeTrue(path != null, "set shipDetailPhase.stockObf to the stock RC9 Jar");
        return Path.of(path);
    }

    private static DisplayShadowMain.ResolvedClass mapping() throws Exception {
        return DisplayShadowMain.Symbols.load(TINY).owner(OWNER);
    }

    private static ClassNode read(Path jar, DisplayShadowMain.ResolvedClass map) throws Exception {
        try (var zip = new ZipFile(jar.toFile())) {
            var entry = zip.getEntry(map.entry());
            assertNotNull(entry, () -> jar + " lacks RC9 entry " + map.entry());
            try (var in = zip.getInputStream(entry)) {
                return DisplayShadowMain.parse(new ClassReader(in));
            }
        }
    }

    private static MethodNode initializer(ClassNode n) {
        return n.methods.stream().filter(m -> m.name.equals("<clinit>")).findFirst().orElseThrow();
    }

    private static byte[] bytes(ClassNode n) {
        var writer = new ClassWriter(0);
        n.accept(writer);
        return writer.toByteArray();
    }

    private record Sample(String id, String name, String title, String value, boolean keepIdentity) {}
    public record Row(int x, int y, String title, String value) {}

    public static final class Ship {
        private final SystemFixture system;
        int calls;
        Ship(SystemFixture system) { this.system = system; }
        public SystemFixture getPhaseCloak() { calls++; return system; }
    }

    public static final class SystemFixture {
        private final Spec spec;
        int calls;
        SystemFixture(Spec spec) { this.spec = spec; }
        public Spec getSpec() { calls++; return spec; }
    }

    public static final class Spec {
        private final String id;
        private final String name;
        int idCalls;
        int nameCalls;
        Spec(String id, String name) { this.id = id; this.name = name; }
        public String getId() { idCalls++; return id; }
        public String getName() { nameCalls++; return name; }
    }
}
