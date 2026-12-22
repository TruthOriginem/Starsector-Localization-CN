package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.CodexHullmodTableDisplayPatch.*;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.objectweb.asm.Opcodes.*;

import java.awt.Color;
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

/** Real RC9 ASM deltas, negative replay, and JVM verification without running game/UI code. */
public final class CodexHullmodTableRc9Check {
    private static final String TEST = "CodexHullmodTableFixture";
    private static final String PROBE = CodexHullmodTableRc9Check.class.getName().replace('.', '/');
    private static final String TOOLTIP = "com/fs/starfarer/ui/impl/StandardTooltipV2Expandable";
    private static final String DETAIL = "com/fs/starfarer/codex2/CodexDetailPanel";
    private static final String HEADER = "com/fs/starfarer/campaign/ui/Y";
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
                ok(type.getDeclaredMethods().length > 0, "resolve real RC9 class methods " + name);
            }
            System.out.println("PASS RC9 VM linkage: real caller, tooltip, and factory child loaded without initialization (-Xverify:none)");
            return;
        }
        ok(args.length == 6, "usage: stock.jar baseline.jar candidate.jar obf.tiny temp-dir candidate.writes.tsv");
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
            var vanilla = t.method(targetT, BEGIN, BEGIN_DESC);
            var actualClone = method(targetT, CLONE, BEGIN_DESC);
            var helper = t.method(targetT, TITLE_STABLE, TITLE_DESC);
            verifyActual(previous, c, t, targetC, targetT, vanilla, actualClone, helper);
            verifyProjected(vanilla, actualClone, helper);
            negative(stock, previous, tiny, target, Path.of(args[5]), c, t, stockC, stockT);
        }
    }

    private static void verifyActual(ZipFile previous, DisplayShadowMain.ResolvedClass c,
            DisplayShadowMain.ResolvedClass t, ClassNode targetC, ClassNode targetT,
            MethodNode vanilla, MethodNode actualClone, MethodNode helper) throws Exception {
        var oldC = get(previous, c.entry());
        var oldT = get(previous, t.entry());
        var a = ops(c.method(targetC, SHOW, SHOW_DESC));
        ok(HULL.equals(((LdcInsnNode)a.get(HULL_INPUT)).cst) && OP.equals(((LdcInsnNode)a.get(OP_INPUT)).cst), "English inputs preserved");
        var call = (MethodInsnNode) a.get(CALL);
        ok(call.name.equals(CLONE) && call.getOpcode() == INVOKEVIRTUAL && call.owner.equals(t.source()) && call.desc.equals(BEGIN_DESC), "one actual redirect");
        call.name = ((MethodInsnNode) ops(c.method(oldC, SHOW, SHOW_DESC)).get(CALL)).name;
        ok(Arrays.equals(normalized(oldC), normalized(targetC)), "caller exact except one call name, all existing LDCs and frames preserved");
        var clone = cloneOf(actualClone);
        var body = ops(clone);
        ok(body.get(53).getOpcode() == ILOAD && body.get(54) instanceof MethodInsnNode h && h.name.equals(TITLE)
                && h.getOpcode() == INVOKESTATIC && h.owner.equals(t.source()) && h.desc.equals(TITLE_DESC), "title-only splice");
        clone.instructions.remove(body.get(53));
        clone.instructions.remove(body.get(54));
        clone.name = vanilla.name;
        clone.access = vanilla.access;
        clone.maxStack = vanilla.maxStack;
        ok(Arrays.equals(methodBytes(vanilla), methodBytes(clone)), "inverse copy keeps frames, calls, other operands and locals");
        targetT.methods.remove(actualClone);
        targetT.methods.remove(helper);
        ok(Arrays.equals(normalized(oldT), normalized(targetT)), "normal beginTable and all pre-existing methods unchanged");
        var texts = ops(helper);
        ok(HULL.equals(((LdcInsnNode)texts.get(3)).cst) && OP.equals(((LdcInsnNode)texts.get(12)).cst)
                && "船体级别".equals(((LdcInsnNode)texts.get(HULL_DISPLAY)).cst)
                && "装配点数".equals(((LdcInsnNode)texts.get(OP_DISPLAY)).cst), "translation changed only the display return literals");
        System.out.println("PASS actual ASM: original showDetail only redirects one call; clone inverses exactly; English inputs/guards and every pre-existing tooltip method stay intact");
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
        table(t, stockT, baselineT);
        rejects(() -> table(t, stockT, baselineT), "collision");
        var freshC = get(previous, c.entry());
        caller(c, stockC, freshC); // compose successfully onto existing ordinary-approved changes
        rejects(() -> caller(c, stockC, freshC), "method structure");
        var pair = Files.readAllLines(writes).stream().filter(row ->
                row.startsWith(HULL_KEY + "\t") || row.startsWith(OP_KEY + "\t")).toList();
        ok(pair.size() == 2, "two candidate display writes");
        var pairManifest = Files.createTempFile(stage, "codex-hullmod-valid-", ".tsv");
        Files.write(pairManifest, pair);
        OrdinaryShadowMain.readManifest(tiny, pairManifest, "starfarer_obf.jar");
        var first = pair.get(0).split("\t", -1);
        for (String[] tuple : List.of(
                new String[] {HULL_KEY, CALLER, SHOW, SHOW_DESC, "1592"},
                new String[] {"starfarer_obf.jar#999999", CALLER, SHOW, SHOW_DESC, "1601"},
                new String[] {HULL_KEY, TABLE, TITLE_STABLE, TITLE_DESC, "16"},
                new String[] {"starfarer_obf.jar#999999", TABLE, TITLE_STABLE, TITLE_DESC, "7"},
                new String[] {"starfarer_obf.jar#999999", TABLE, TITLE_STABLE, TITLE_DESC, "12"})) {
            var invalid = Files.createTempFile(stage, "codex-hullmod-invalid-", ".tsv");
            Files.writeString(invalid, String.join("\t",tuple)+"\t"+first[5]+"\t"+first[6]+"\n");
            rejects(() -> OrdinaryShadowMain.readManifest(tiny, invalid, "starfarer_obf.jar"),
                    tuple[0].endsWith("999999") && tuple[1].equals(CALLER) ? "English column ID" : "display-only binding");
        }
        System.out.println("PASS negative guards: caller text/call drift, table drift, wrong stock, override, collision, double apply and 5 wrong manifest bindings rejected");
    }

    private static void verifyProjected(MethodNode vanilla, MethodNode clone, MethodNode helper) throws Exception {
        var table = (FieldInsnNode) ops(vanilla).get(70);
        var type = emit(vanilla, clone, helper, table.name);
        for (boolean force : new boolean[] {true, false}) for (boolean show : new boolean[] {true, false}) {
            var input = new Object[] {HULL, 80f, OP, 90};
            var stock = run(type, vanilla.name, input, force, true, show);
            var changed = run(type, clone.name, input, force, true, show);
            ok(stock.settings().equals(changed.settings()) && changed.skip != force && changed.show == show,
                    "table settings/selection/sorter/input branch");
            for (int i = 0; i < 2; i++) {
                var p = stock.header.cols.get(i);
                var q = changed.header.cols.get(i);
                ok(p.id.equals(q.id) && p.id.equals((i == 0 ? HULL+"0.25" : OP+"0.75"))
                        && p.title.equals(i == 0 ? HULL : OP) && q.title.equals(i == 0 ? "船体级别" : "装配点数")
                        && p.width == q.width && !p.sortable && !q.sortable, "independent display/ID or width");
            }
        }
        for (var input : List.of(new Object[]{OP, 42f, HULL, 19}, new Object[]{null, 42f, "ORDNANCE POINTS", 19},
                new Object[]{"Hull size other", 42f, "装配点数", 19})) {
            var a = run(type, vanilla.name, input, false, false, true);
            var b = run(type, clone.name, input, false, false, true);
            ok(a.header.cols.equals(b.header.cols) && a.settings().equals(b.settings()), "unmatched/null/swapped pass-through");
        }
        System.out.println("PASS JRE projection of actual candidate methods: matching display only; RNG count, English IDs, normal calls, flags, Integer/Float widths, and unmatched inputs preserved");
    }

    private static Class<?> emit(MethodNode vanilla, MethodNode clone, MethodNode helper, String field) {
        // Both actual modified methods and vanilla frames remain intact in the projection.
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
        for (var m : List.of(vanilla, clone, helper)) {
            var projected = cloneOf(m);
            for (var insn : projected.instructions) if (insn instanceof MethodInsnNode invoke
                    && invoke.owner.equals("java/lang/Math") && invoke.name.equals("random")) invoke.owner = PROBE;
            projected.accept(new MethodRemapper(cw.visitMethod(m.access, m.name, mapper.mapMethodDesc(m.desc),
                    null, null), mapper));
        }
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
    private static byte[] methodBytes(MethodNode m) {
        var c = new ClassWriter(0);
        c.visit(V17, ACC_PUBLIC, "MethodShape", null, "java/lang/Object", null);
        cloneOf(m).accept(c);
        c.visitEnd();
        return c.toByteArray();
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
    private static MethodNode method(ClassNode c, String name, String d) {
        var r = c.methods.stream().filter(m -> m.name.equals(name) && m.desc.equals(d)).toList();
        ok(r.size()==1, "unique " + name+d);
        return r.get(0);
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
