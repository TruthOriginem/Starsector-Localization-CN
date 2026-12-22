package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.CodexHullmodTableDisplayPatch.*;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.objectweb.asm.Opcodes.*;

import java.awt.Color;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.zip.ZipFile;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.commons.MethodRemapper;
import org.objectweb.asm.commons.Remapper;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.InsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.VarInsnNode;

/** Real RC10 ASM deltas, negative replay, and JVM verification without running game/UI code. */
public final class CodexHullmodTableRc9Check {
    private static final String TEST = "CodexHullmodTableFixture";
    private static final String PROBE = CodexHullmodTableRc9Check.class.getName().replace('.', '/');
    private static final String TOOLTIP = "com/fs/starfarer/ui/impl/StandardTooltipV2Expandable";
    private static final String DETAIL = "com/fs/starfarer/codex2/CodexDetailPanel";
    private static final String HEADER = "com/fs/starfarer/campaign/ui/oOoo";
    private static final String UI_TABLE = "com/fs/starfarer/campaign/ui/UITable";
    private static final String PANEL = "com/fs/starfarer/api/ui/UIPanelAPI";
    private static final Map<String, String> MAP = Map.of(TOOLTIP, TEST, HEADER, PROBE + "$Header",
            UI_TABLE, PROBE + "$Table", UI_TABLE + "$Oo", PROBE + "$Sorter", PANEL, PROBE + "$Panel");
    private static int randomCalls;

    public static void main(String[] args) throws Exception {
        if (Arrays.equals(args, new String[] {"--link"})) {
            var loader = CodexHullmodTableRc9Check.class.getClassLoader();
            for (var name : List.of(DETAIL, TOOLTIP, TOOLTIP + "$8")) {
                var type = Class.forName(name.replace('/', '.'), false, loader);
                ok(type.getDeclaredMethods().length > 0, "resolve real RC10 class methods " + name);
            }
            System.out.println("PASS RC10 VM linkage: real caller, tooltip, and factory child loaded without initialization (-Xverify:none)");
            return;
        }
        ok(args.length == 6, "usage: stock.jar baseline.jar two-header-writes.jar obf.tiny temp-dir candidate.writes.tsv");
        var tiny = Path.of(args[3]);
        var temp = Path.of(System.getProperty("java.io.tmpdir")).toRealPath();
        var target = Path.of(args[4]).toRealPath();
        ok(target.startsWith(temp) && !target.equals(temp), "use an isolated TEMP directory");
        var symbols = DisplayShadowMain.Symbols.load(tiny);
        var c = symbols.owner(CALLER);
        var t = symbols.owner(TABLE);
        try (var stock = new ZipFile(args[0]); var previous = new ZipFile(args[1]); var after = new ZipFile(args[2])) {
            var stockC = get(stock, c.entry());
            var stockT = get(stock, t.entry());
            var targetC = get(after, c.entry());
            var targetT = get(after, t.entry());
            var beforeC = get(previous, c.entry());
            var beforeT = get(previous, t.entry());
            var originalC = normalized(beforeC);
            var originalT = normalized(beforeT);
            caller(c, stockC, beforeC);
            table(t, stockT, beforeT);
            var entry = receiverEntry(t, stockT, beforeT);
            checkReceiver(t, entry, get(stock, entry), get(previous, entry));
            ok(Arrays.equals(originalC, normalized(beforeC)) && Arrays.equals(originalT, normalized(beforeT)),
                    "display preflight must not rewrite the caller or the shared tooltip");
            ok(Arrays.equals(originalT, normalized(targetT)), "shared tooltip unchanged");
            var a = ops(c.method(targetC, SHOW, SHOW_DESC));
            var hull = (LdcInsnNode) a.get(HULL_INPUT);
            var op = (LdcInsnNode) a.get(OP_INPUT);
            ok("船体级别".equals(hull.cst) && "装配点数".equals(op.cst), "translated title order");
            verifyRows(c.method(targetC, SHOW, SHOW_DESC));
            verifyProjected(t.method(targetT, BEGIN, BEGIN_DESC), (String) hull.cst, (String) op.cst);
            hull.cst = HULL;
            op.cst = OP;
            ok(Arrays.equals(normalized(beforeC), normalized(targetC)), "exactly two LDC edits, no call redirect");
            negative(stock, previous, tiny, target, Path.of(args[5]), c, t, stockC, stockT);
        }
    }

    private static void verifyRows(MethodNode method) {
        var code = ops(method);
        var sizes = List.of("Frigate", "Destroyer", "Cruiser", "Capital");
        for (int i = 0; i < sizes.size(); i++) {
            int at = 1640 + 46 * i;
            String size = sizes.get(i);
            ok(((MethodInsnNode) code.get(at - 24)).name.equals("get" + size + "Cost")
                    && ((VarInsnNode) code.get(at - 21)).var == 33
                    && code.get(at - 1).getOpcode() == ICONST_2 && size.equals(((LdcInsnNode) code.get(at)).cst)
                    && code.get(at + 11).getOpcode() == ICONST_5 && ((VarInsnNode) code.get(at + 12)).var == 33
                    && ((MethodInsnNode) code.get(at + 14)).name.equals("addRow"), size + " row/OP pair");
        }
    }

    private static void negative(ZipFile stock, ZipFile previous, Path tiny, Path stage, Path writes,
            DisplayShadowMain.ResolvedClass c, DisplayShadowMain.ResolvedClass t, ClassNode stockC, ClassNode stockT) throws Exception {
        var badC = get(previous, c.entry());
        ((LdcInsnNode) ops(c.method(badC, SHOW, SHOW_DESC)).get(HULL_INPUT)).cst = "altered";
        rejects(() -> caller(c, stockC, badC), "English inputs");
        var badCall = get(previous, c.entry());
        ((MethodInsnNode) ops(c.method(badCall, SHOW, SHOW_DESC)).get(CALL)).name = "other";
        rejects(() -> caller(c, stockC, badCall), "method structure");
        var badT = get(previous, t.entry());
        var body = t.method(badT, BEGIN, BEGIN_DESC);
        body.instructions.set(ops(body).get(54), new InsnNode(ICONST_1));
        rejects(() -> table(t, stockT, badT), "method structure");
        var driftStockT = get(stock, t.entry());
        var driftPostT = get(previous, t.entry());
        for (var n : List.of(driftStockT, driftPostT)) {
            var m = t.method(n, BEGIN, BEGIN_DESC);
            m.instructions.set(ops(m).get(54), new InsnNode(ICONST_1));
        }
        rejects(() -> table(t, driftStockT, driftPostT), "sort setup");
        var baselineT = get(previous, t.entry());
        var e = receiverEntry(t, stockT, baselineT);
        var badChild = get(previous, e);
        var begin = t.method(baselineT, BEGIN, BEGIN_DESC);
        badChild.methods.add(new MethodNode(ACC_PUBLIC, begin.name, begin.desc, null, null));
        rejects(() -> checkReceiver(t, e, get(stock, e), badChild), "overrides");
        var pair = Files.readAllLines(writes, StandardCharsets.UTF_8).stream().filter(row ->
                row.startsWith(HULL_KEY + "\t") || row.startsWith(OP_KEY + "\t")).toList();
        ok(pair.size() == 2, "two ordinary header writes");
        var pairManifest = Files.createTempFile(stage, "codex-hullmod-valid-", ".tsv");
        Files.write(pairManifest, pair, StandardCharsets.UTF_8);
        OrdinaryShadowMain.readManifest(tiny, pairManifest, "starfarer_obf.jar");
        var first = pair.get(0).split("\t", -1);
        for (String[] tuple : List.of(
                new String[] {HULL_KEY, CALLER, SHOW, SHOW_DESC, "1601"},
                new String[] {OP_KEY, CALLER, SHOW, SHOW_DESC, "1592"},
                new String[] {HULL_KEY, CALLER, SHOW, SHOW_DESC, "1593"},
                new String[] {"starfarer_obf.jar#999999", CALLER, SHOW, SHOW_DESC, "1601"},
                new String[] {"starfarer_obf.jar#999999", CALLER, SHOW, SHOW_DESC, "1592"})) {
            var invalid = Files.createTempFile(stage, "codex-hullmod-invalid-", ".tsv");
            Files.writeString(invalid, String.join("\t", tuple) + "\t" + first[5] + "\t" + first[6] + "\n",
                    StandardCharsets.UTF_8);
            rejects(() -> OrdinaryShadowMain.readManifest(tiny, invalid, "starfarer_obf.jar"), "header binding");
        }
        System.out.println("PASS caller text/call, table, sort, override and five invalid binding controls");
    }

    private static void verifyProjected(MethodNode vanilla, String hull, String op) throws Exception {
        var field = (FieldInsnNode) ops(vanilla).get(70);
        var type = emit(vanilla, field.name);
        for (boolean force : new boolean[] {true, false}) for (boolean show : new boolean[] {true, false}) {
            var english = new Object[] {HULL, 80f, OP, 90};
            var stock = run(type, vanilla.name, english, force, true, show);
            var changed = run(type, vanilla.name, new Object[] {hull, 80f, op, 90}, force, true, show);
            ok(stock.settings().equals(changed.settings()) && changed.skip != force && changed.show == show
                    && !changed.select && changed.sorter == null, "table settings/selection/sorter/input branch");
            ok(changed.header.cols.equals(List.of(new Column(hull + "0.25", hull, 80f, false),
                    new Column(op + "0.75", op, 90f, false))), "title, ID prefix, width and order");
            var reopened = run(type, vanilla.name, english, force, true, show);
            ok(reopened.header.cols.equals(stock.header.cols) && reopened.header != changed.header,
                    "no cross-table title leakage");
        }
        System.out.println("PASS native beginTable projection: IDs, column order, four row pairs, reopening and flags");
    }

    private static Class<?> emit(MethodNode vanilla, String field) {
        var cw = new ClassWriter(0);
        var mapper = new Remapper() { @Override public String map(String name) { return MAP.getOrDefault(name, name); } };
        cw.visit(V17, ACC_PUBLIC, TEST, null, PROBE + "$TooltipBase", null);
        cw.visitField(ACC_PUBLIC, "height", "F", null, null).visitEnd();
        cw.visitField(ACC_PUBLIC, field, "L" + PROBE + "$Table;", null, null).visitEnd();
        var ctor = cw.visitMethod(ACC_PUBLIC, "<init>", "()V", null, null);
        ctor.visitCode();
        ctor.visitVarInsn(ALOAD, 0);
        ctor.visitMethodInsn(INVOKESPECIAL, PROBE + "$TooltipBase", "<init>", "()V", false);
        ctor.visitInsn(RETURN);
        ctor.visitMaxs(1, 1);
        ctor.visitEnd();
        var projected = cloneOf(vanilla);
        for (var insn : projected.instructions) if (insn instanceof MethodInsnNode invoke
                && invoke.owner.equals("java/lang/Math") && invoke.name.equals("random")) invoke.owner = PROBE;
        projected.accept(new MethodRemapper(cw.visitMethod(vanilla.access, vanilla.name,
                mapper.mapMethodDesc(vanilla.desc), null, null), mapper));
        cw.visitEnd();
        return new ClassLoader() {
            Class<?> define(byte[] bytes) { return defineClass(TEST, bytes, 0, bytes.length); }
        }.define(cw.toByteArray());
    }

    private static Table run(Class<?> type, String name, Object[] in, boolean force, boolean border, boolean show) throws Exception {
        var instance = type.getConstructor().newInstance();
        ((TooltipBase)instance).force = force;
        type.getField("height").setFloat(instance, 37);
        randomCalls = 0;
        var m = type.getMethod(name, Color.class, Color.class, Color.class, float.class, boolean.class, boolean.class, Object[].class);
        var result = (Table)m.invoke(instance, Color.BLUE, Color.BLACK, Color.WHITE, 20f, border, show, in);
        ok(randomCalls == 2, "random call count");
        return result;
    }

    public static double random() { return switch (++randomCalls) {
        case 1 -> .25; case 2 -> .75; default -> throw new AssertionError("extra RNG call");
    }; }
    public record Column(Object id, String title, float width, boolean sortable) {}
    public static final class Header {
        final List<Column> cols = new ArrayList<>();
        final List<Color> colors;
        public Header(Color a, Color b, Color c) { colors = List.of(a,b,c); }
        public void addColumn(Object id, String title, float width, boolean sortable) { cols.add(new Column(id,title,width,sortable)); }
    }
    public interface Panel {}
    public interface Sorter {}
    public static final class Table implements Panel {
        final float height, row;
        final Header header;
        final Sorter sorter;
        boolean border, show, select = true, skip;
        public Table(float h, float r, Header c, Sorter s) { height = h; row = r; header = c; sorter = s; }
        public void setWithBorder(boolean x) { border = x; }
        public void setShowHeader(boolean x) { show = x; }
        public void setItemsSelectable(boolean x) { select = x; }
        public void setSkipInputProcessing(boolean x) { skip = x; }
        List<Object> settings() { return List.of(height,row,header.colors,border,show,select,skip,sorter==null); }
    }
    public static class TooltipBase { boolean force; public boolean isForceProcessInput() { return force; } }

    private static MethodNode cloneOf(MethodNode m) {
        var n = new MethodNode(m.access, m.name, m.desc, m.signature, m.exceptions.toArray(String[]::new));
        m.accept(n);
        return n;
    }
    private static byte[] normalized(ClassNode c) {
        var w = new ClassWriter(0);
        c.accept(w);
        return w.toByteArray();
    }
    private static ClassNode get(ZipFile z, String name) throws Exception {
        try (var in = z.getInputStream(z.getEntry(name))) {
            var n = new ClassNode();
            new ClassReader(in).accept(n, 0);
            return n;
        }
    }
    @FunctionalInterface private interface Task { void run() throws Exception; }
    private static void rejects(Task action, String message) throws Exception {
        try { action.run(); } catch (IllegalArgumentException error) {
            ok(error.getMessage().contains(message), "wrong rejection: " + error);
            return;
        }
        throw new AssertionError("did not reject: " + message);
    }
    private static void ok(boolean good, String detail) { if (!good) throw new AssertionError(detail); }
}
