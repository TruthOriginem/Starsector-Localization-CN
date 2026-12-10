package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.FighterWingPhaseDisplayPatch.DESC;
import static org.fossic.starsector.preprocessing.v3.FighterWingPhaseDisplayPatch.METHOD;
import static org.fossic.starsector.preprocessing.v3.FighterWingPhaseDisplayPatch.OWNER;
import static org.junit.jupiter.api.Assertions.*;
import static org.objectweb.asm.Opcodes.*;

import java.lang.reflect.InvocationTargetException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.function.Consumer;
import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.Label;
import org.objectweb.asm.MethodVisitor;
import org.objectweb.asm.Type;
import org.objectweb.asm.commons.ClassRemapper;
import org.objectweb.asm.commons.SimpleRemapper;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;

/** Self-contained fixture for the pinned RC9 window; does not require a game installation. */
public class FighterWingPhaseDisplayPatchTest {
    private static final String PANEL = "fixture/FighterWingPanel";
    private static final String RAW_METHOD = "renderWingFixture";
    private static final String SHIELD = "com/fs/starfarer/api/combat/ShieldAPI$ShieldType";
    private static final String SHIP = "com/fs/starfarer/combat/entities/Ship";
    private static final String SYSTEM = "com/fs/starfarer/combat/systems/F";
    private static final String SPEC = "com/fs/starfarer/loading/specs/do";
    private static final String TABLE = "com/fs/starfarer/ui/Z";
    private static final String ROW = "com/fs/starfarer/ui/Z$o";
    private static final String EN = "Phase Cloak", ZH = "相位线圈";
    private static final String FULL = "cloak cloak spec name", ID = FULL + " id";

    @TempDir Path temp;
    private DisplayShadowMain.ResolvedClass map;
    private byte[] stock;

    @BeforeEach
    void setup() throws Exception {
        var tiny = temp.resolve("wing.tiny");
        Files.writeString(tiny, "tiny\t2\t0\tobf\tintermediary\n"
                + "c\t" + PANEL + "\t" + OWNER + "\n\tm\t()V\t" + RAW_METHOD + "\t" + METHOD + "\n");
        map = DisplayShadowMain.Symbols.load(tiny).owner(OWNER);
        stock = fixture();
        assertEquals(481, ops(method(read(stock))).size());
    }

    @Test
    void preservesStockClassificationExceptForTheLocalizedBuiltinName() throws Exception {
        var original = read(stock);
        // Run against an overlay with ordinary title writes already applied.
        ((LdcInsnNode) ops(method(original)).get(358)).cst = "防御方式";
        ((LdcInsnNode) ops(method(original)).get(364)).cst = "特殊系统";
        var patched = read(bytes(original));
        FighterWingPhaseDisplayPatch.apply(map, read(stock), patched);
        var before = load(original);
        var after = load(patched);
        for (var scenario : List.of(
                new Case(null, null, "防御方式", EN, "防御方式", ZH, "cloak", "cloak", false),
                new Case("phasecloak", EN, "防御方式", EN, "防御方式", ZH, FULL, ID, false),
                new Case("phasecloak", ZH, "特殊系统", ZH, "防御方式", ZH, FULL, ID, false),
                new Case("phasecloak", "Voile de phase", "特殊系统", "Voile de phase", "特殊系统", "Voile de phase", FULL, FULL, true),
                new Case("mod_cloak", EN, "防御方式", EN, "防御方式", EN, FULL, ID, true),
                new Case("mod_cloak", new String(EN), "防御方式", EN, "防御方式", EN, FULL, ID, true),
                new Case("mod_cloak", ZH, "特殊系统", ZH, "特殊系统", ZH, FULL, ID, true),
                new Case("mod_cloak", new String(ZH), "特殊系统", ZH, "特殊系统", ZH, FULL, ID, true),
                new Case("mod_cloak", "Quantum Veil", "特殊系统", "Quantum Veil", "特殊系统", "Quantum Veil", FULL, FULL, true))) {
            checkRow(before, scenario, false);
            checkRow(after, scenario, true);
        }
        for (var version : List.of(before, after)) {
            var trace = new ArrayList<String>();
            var first = new SystemFixture(trace, new Spec(trace, "phasecloak", ZH));
            var second = new SystemFixture(trace, new Spec(trace, "mod_cloak", EN));
            var run = new Run(version, new Ship(trace, first, second), Kind.PHASE, new Object());
            assertEquals(new Row(6, 9, "防御方式", EN), run.render().get(0));
            assertEquals(version == after ? ID : FULL, String.join(" ", trace));

            // Three distinct nulls are not the null-cloak fallback.
            assertOriginalNpe(version, trace, null, "cloak cloak");
            assertOriginalNpe(version, trace, new SystemFixture(trace, null), "cloak cloak spec");
            assertOriginalNpe(version, trace, new SystemFixture(trace, new Spec(trace, "phasecloak", null)), FULL);
            for (var kind : Kind.values()) {
                trace.clear();
                var shieldSpec = kind == Kind.PHASE ? null : new Object();
                assertTrue(new Run(version, new Ship(trace, first, second), kind, shieldSpec).render().isEmpty());
                assertTrue(trace.isEmpty());
            }
        }
    }

    @Test
    void preservesPredicateAndOtherInstructionsIncludingFrames() {
        var overlay = read(stock);
        var target = method(overlay);
        var old = ops(target);
        var before = bytes(overlay);
        var ordinary = OrdinarySiteEvidence.capture(overlay);
        int stack = target.maxStack, fields = overlay.fields.size(), methods = overlay.methods.size();
        FighterWingPhaseDisplayPatch.apply(map, read(stock), overlay);
        var patched = ops(target);
        assertSame(old.get(361), patched.get(363));
        assertSame(old.get(362), patched.get(364));
        assertEquals(EN, ((LdcInsnNode) patched.get(363)).cst);
        var shifts = OrdinarySiteEvidence.rebind("starfarer_obf.jar", OWNER, overlay, ordinary);
        assertEquals(List.of(-1, 360, 363, 366), shifts.stream().map(OrdinarySiteEvidence.Row::after).toList());
        BytecodeVerifier.verify(bytes(overlay));

        target.instructions.set(patched.get(348), old.get(348));
        target.instructions.remove(old.get(356).getPrevious());
        target.instructions.remove(old.get(356).getNext());
        target.instructions.remove(old.get(371).getNext());
        target.maxStack = stack;
        overlay.fields.subList(fields, overlay.fields.size()).clear();
        overlay.methods.subList(methods, overlay.methods.size()).clear();
        assertArrayEquals(before, bytes(overlay));
    }

    @Test
    void rejectsGuardDriftOrMemberCollisionBeforeMutating() {
        reject(n -> ((LdcInsnNode) ops(method(n)).get(348)).cst = ZH);
        reject(n -> ((LdcInsnNode) ops(method(n)).get(361)).cst = ZH);
        reject(n -> n.fields.add(new FieldNode(ACC_PRIVATE, "cn$wingPhaseDefault", "I", null, null)));
        reject(n -> n.methods.add(new MethodNode(ACC_PRIVATE | ACC_NATIVE, "cn$wingPhaseDisplay", "()I", null, null)));
        reject(n -> {
            var init = new MethodNode(ACC_STATIC, "<clinit>", DESC, null, null);
            init.visitInsn(RETURN);
            init.visitMaxs(0, 0);
            n.methods.add(init);
        });
        var wrongStock = read(stock);
        var wrongOverlay = read(stock);
        for (var n : List.of(wrongStock, wrongOverlay)) ((MethodInsnNode) ops(method(n)).get(372)).name = "wrongSink";
        reject(wrongStock, wrongOverlay);
    }

    private void reject(Consumer<ClassNode> edit) {
        var overlay = read(stock);
        edit.accept(overlay);
        reject(read(stock), overlay);
    }

    private void reject(ClassNode base, ClassNode overlay) {
        var before = bytes(overlay);
        assertThrows(IllegalArgumentException.class, () -> FighterWingPhaseDisplayPatch.apply(map, base, overlay));
        assertArrayEquals(before, bytes(overlay));
    }

    private record Case(String id, String name, String oldTitle, String oldValue, String newTitle, String newValue,
                        String oldReads, String newReads, boolean sameReference) {}

    private static void checkRow(Class<?> panel, Case scenario, boolean patched) throws Exception {
        var trace = new ArrayList<String>();
        var system = scenario.id == null ? null : new SystemFixture(trace, new Spec(trace, scenario.id, scenario.name));
        var run = new Run(panel, new Ship(trace, system, system), Kind.PHASE, new Object());
        assertEquals(List.of(new Row(6, 9, patched ? scenario.newTitle : scenario.oldTitle,
                patched ? scenario.newValue : scenario.oldValue)), run.render());
        assertEquals(patched ? scenario.newReads : scenario.oldReads, String.join(" ", trace));
        if (scenario.sameReference) assertSame(scenario.name, run.table.rows.get(0).value);
    }

    private static void assertOriginalNpe(Class<?> panel, List<String> trace, SystemFixture second, String reads) throws Exception {
        trace.clear();
        var first = new SystemFixture(trace, new Spec(trace, "phasecloak", EN));
        var run = new Run(panel, new Ship(trace, first, second), Kind.PHASE, new Object());
        var e = assertThrows(InvocationTargetException.class, run::render);
        assertInstanceOf(NullPointerException.class, e.getCause());
        assertTrue(run.table.rows.isEmpty());
        assertEquals(reads, String.join(" ", trace));
    }

    public record Spec(List<String> trace, String id, String name) {
        public String getName() { trace.add("name"); return name; }
        public String getId() { trace.add("id"); return id; }
    }
    public record SystemFixture(List<String> trace, Spec spec) {
        public Spec getSpec() { trace.add("spec"); return spec; }
    }
    public static final class Ship {
        private final List<String> trace;
        private final SystemFixture first, second;
        private int reads;
        Ship(List<String> trace, SystemFixture first, SystemFixture second) {
            this.trace = trace;
            this.first = first;
            this.second = second;
        }
        public SystemFixture getPhaseCloak() { trace.add("cloak"); return reads++ == 0 ? first : second; }
    }
    public enum Kind { PHASE, NONE, FRONT, OMNI }
    public record Row(int column, int row, String title, String value) {}
    public static final class Table {
        private final List<Row> rows = new ArrayList<>();
        public Row add(int column, int row, String title, String value) {
            var result = new Row(column, row, title, value);
            rows.add(result);
            return result;
        }
    }

    private static final class Run {
        private final Class<?> type;
        private final Object panel;
        private final Table table = new Table();

        Run(Class<?> type, Ship ship, Kind shieldType, Object shieldSpec) throws Exception {
            this.type = type;
            panel = type.getConstructor().newInstance();
            type.getField("ship").set(panel, ship);
            type.getField("shieldType").set(panel, shieldType);
            type.getField("shieldSpec").set(panel, shieldSpec);
            type.getField("table").set(panel, table);
        }

        List<Row> render() throws Exception {
            type.getMethod(RAW_METHOD).invoke(panel);
            assertEquals(9 + table.rows.size(), type.getField("nextRow").getInt(panel));
            return table.rows;
        }
    }

    private MethodNode method(ClassNode node) { return map.method(node, METHOD, DESC); }
    private static ClassNode read(byte[] input) { return DisplayShadowMain.parse(new ClassReader(input)); }
    private static byte[] bytes(ClassNode n) {
        var writer = new ClassWriter(0);
        n.accept(writer);
        return writer.toByteArray();
    }

    private static Class<?> load(ClassNode n) {
        var rename = new SimpleRemapper(Map.of(SHIELD, name(Kind.class), SHIP, name(Ship.class),
                SYSTEM, name(SystemFixture.class), SPEC, name(Spec.class), TABLE, name(Table.class), ROW, name(Row.class)));
        var writer = new ClassWriter(0);
        n.accept(new ClassRemapper(writer, rename));
        var code = writer.toByteArray();
        BytecodeVerifier.verify(code);
        return new ClassLoader(FighterWingPhaseDisplayPatchTest.class.getClassLoader()) {
            Class<?> loadFixture() { return defineClass(PANEL.replace('/', '.'), code, 0, code.length); }
        }.loadFixture();
    }

    private static String name(Class<?> c) { return Type.getInternalName(c); }
    private static String ref(String internalName) { return "L" + internalName + ";"; }
    private static void initLocal(MethodVisitor v, String field, String desc, int local) {
        v.visitVarInsn(ALOAD, 0);
        v.visitFieldInsn(GETFIELD, PANEL, field, desc);
        v.visitVarInsn(ASTORE, local);
    }

    private static byte[] fixture() {
        var cw = new ClassWriter(ClassWriter.COMPUTE_FRAMES);
        cw.visit(V17, ACC_PUBLIC, PANEL, null, "java/lang/Object", null);
        cw.visitField(ACC_PUBLIC, "ship", ref(SHIP), null, null).visitEnd();
        cw.visitField(ACC_PUBLIC, "shieldSpec", "Ljava/lang/Object;", null, null).visitEnd();
        cw.visitField(ACC_PUBLIC, "shieldType", ref(SHIELD), null, null).visitEnd();
        cw.visitField(ACC_PUBLIC, "table", ref(TABLE), null, null).visitEnd();
        cw.visitField(ACC_PUBLIC, "nextRow", "I", null, null).visitEnd();
        var ctor = cw.visitMethod(ACC_PUBLIC, "<init>", DESC, null, null);
        ctor.visitVarInsn(ALOAD, 0);
        ctor.visitMethodInsn(INVOKESPECIAL, "java/lang/Object", "<init>", DESC, false);
        ctor.visitInsn(RETURN);
        ctor.visitMaxs(0, 0);
        ctor.visitEnd();
        var v = cw.visitMethod(ACC_PUBLIC, RAW_METHOD, DESC, null, null);
        initLocal(v, "ship", ref(SHIP), 7);
        initLocal(v, "shieldSpec", "Ljava/lang/Object;", 8);
        initLocal(v, "shieldType", ref(SHIELD), 9);
        initLocal(v, "table", ref(TABLE), 11);
        v.visitIntInsn(BIPUSH, 6);
        v.visitVarInsn(ISTORE, 12);
        v.visitIntInsn(BIPUSH, 9);
        v.visitVarInsn(ISTORE, 13);
        for (int i = 16; i < 340; i++) v.visitInsn(NOP);
        var end = new Label();
        var nonPhase = new Label();
        var title = new Label();
        var row = new Label();
        // RC9 @340–374: branches, loads, row increment and exact consumers.
        v.visitVarInsn(ALOAD, 8);
        v.visitJumpInsn(IFNULL, end);
        v.visitVarInsn(ALOAD, 9);
        v.visitFieldInsn(GETSTATIC, SHIELD, "NONE", ref(SHIELD));
        v.visitJumpInsn(IF_ACMPEQ, end);
        v.visitVarInsn(ALOAD, 9);
        v.visitFieldInsn(GETSTATIC, SHIELD, "PHASE", ref(SHIELD));
        v.visitJumpInsn(IF_ACMPNE, nonPhase);
        v.visitLdcInsn(EN);
        v.visitVarInsn(ASTORE, 15);
        v.visitVarInsn(ALOAD, 7);
        v.visitMethodInsn(INVOKEVIRTUAL, SHIP, "getPhaseCloak", "()" + ref(SYSTEM), false);
        v.visitJumpInsn(IFNULL, title);
        v.visitVarInsn(ALOAD, 7);
        v.visitMethodInsn(INVOKEVIRTUAL, SHIP, "getPhaseCloak", "()" + ref(SYSTEM), false);
        v.visitMethodInsn(INVOKEVIRTUAL, SYSTEM, "getSpec", "()" + ref(SPEC), false);
        v.visitMethodInsn(INVOKEVIRTUAL, SPEC, "getName", "()Ljava/lang/String;", false);
        v.visitVarInsn(ASTORE, 15);
        v.visitLabel(title);
        v.visitLdcInsn("Defense");
        v.visitVarInsn(ASTORE, 16);
        v.visitVarInsn(ALOAD, 15);
        v.visitLdcInsn(EN);
        v.visitMethodInsn(INVOKEVIRTUAL, "java/lang/String", "equals", "(Ljava/lang/Object;)Z", false);
        v.visitJumpInsn(IFNE, row);
        v.visitLdcInsn("Special");
        v.visitVarInsn(ASTORE, 16);
        v.visitLabel(row);
        v.visitVarInsn(ALOAD, 11);
        v.visitVarInsn(ILOAD, 12);
        v.visitVarInsn(ILOAD, 13);
        v.visitIincInsn(13, 1);
        v.visitVarInsn(ALOAD, 16);
        v.visitVarInsn(ALOAD, 15);
        v.visitMethodInsn(INVOKEVIRTUAL, TABLE, "add", "(IILjava/lang/String;Ljava/lang/String;)" + ref(ROW), false);
        v.visitInsn(POP);
        v.visitJumpInsn(GOTO, end);
        v.visitLabel(nonPhase);
        for (int i = 375; i < 414; i++) v.visitInsn(NOP);
        v.visitLabel(end);
        v.visitVarInsn(ALOAD, 0);
        v.visitVarInsn(ILOAD, 13);
        v.visitFieldInsn(PUTFIELD, PANEL, "nextRow", "I");
        for (int i = 417; i < 480; i++) v.visitInsn(NOP);
        v.visitInsn(RETURN);
        v.visitMaxs(0, 0);
        v.visitEnd();
        cw.visitEnd();
        return cw.toByteArray();
    }
}
