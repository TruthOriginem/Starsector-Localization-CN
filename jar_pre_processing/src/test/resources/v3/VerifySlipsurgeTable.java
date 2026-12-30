import java.awt.Color;
import java.lang.reflect.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import java.util.jar.*;
import org.json.*;
import org.objectweb.asm.*;
import org.objectweb.asm.commons.*;

/** Offscreen RC8 method probe. Run from the repository root or jar_pre_processing/ with English and shadow API jars. */
public final class VerifySlipsurgeTable {
    private static final Path SNAPSHOTS = Files.isDirectory(Path.of("jar_pre_processing"))
            ? Path.of("data/snapshots") : Path.of("../data/snapshots");

    static final String OWNER = "com/fs/starfarer/api/impl/campaign/abilities/GenerateSlipsurgeAbility";
    static final String PREFIX = "starfarer.api.jar:" + OWNER + ".class#";
    static final String[] HEAD = {"Stellar object type", "Surge strength"};
    static final String[][] STRICT = {
        {"Black holes, neutron stars", "Extreme"},
        {"Supergiant stars", "High"},
        {"Giant stars", "Average"},
        {"Smaller stars / stellar objects", "---"}
    };
    static final String[][] RELAXED = {
        {"Black holes, neutron stars", "Extreme"},
        {"Supergiant stars", "Very high"},
        {"Giant stars", "High"},
        {"Sol-like stars", "Average"},
        {"Dwarf stars", "Low"},
        {"Gas giants", "Very low"}
    };
    static final Set<String> REPEATED = Set.of(
            "Black holes, neutron stars", "Extreme", "Supergiant stars",
            "High", "Giant stars", "Average");
    static void check(boolean ok, String message) { if (!ok) throw new AssertionError(message); }
    public static class Fleet {}
    public static class Faction {}
    public static class Sector { public Faction getFaction(String id) { check(id.equals("player"), "faction"); return new Faction(); } }
    public static class Global { public static boolean CODEX_TOOLTIP_MODE; public static Sector getSector() { return new Sector(); } }
    public static class Misc {
        public static Color getTextColor() { return Color.WHITE; }
        public static Color getGrayColor() { return Color.GRAY; }
        public static Color getHighlightColor() { return Color.YELLOW; }
        public static Color getNegativeHighlightColor() { return Color.RED; }
        public static Color getBasePlayerColor() { return Color.BLUE; }
    }
    public enum Alignment { LMID, MID }
    public static class Label {}
    public static class Panel {}
    public static class Position { public Position setXAlignOffset(float x) { return this; } }
    public static class Component { public Position getPosition() { return new Position(); } }
    public interface Tooltip {
        Label addPara(String s, float p);
        Label addPara(String s, float p, Color c, String... h);
        Panel beginTable(Faction f, float height, Object... columns);
        Object addRow(Object... row);
        void addTable(String s, int i, float p);
        float getWidthSoFar();
        Component getPrev();
        Component addSpacer(float p);
    }
    public static class Capture implements Tooltip {
        Object[] columns; final List<Object[]> rows = new ArrayList<>(); int tables;
        public Label addPara(String s, float p) { return new Label(); }
        public Label addPara(String s, float p, Color c, String... h) { return new Label(); }
        public Panel beginTable(Faction f, float height, Object... c) { check(columns == null && f != null && height == 20f, "beginTable"); columns = c.clone(); return new Panel(); }
        public Object addRow(Object... row) { check(columns != null && tables == 0, "row order"); rows.add(row.clone()); return null; }
        public void addTable(String s, int i, float p) { check(s.equals("") && i == 0 && p == 10f && tables++ == 0, "addTable"); }
        public float getWidthSoFar() { return 500; }
        public Component getPrev() { return new Component(); }
        public Component addSpacer(float p) { return new Component(); }
    }
    static class Loader extends ClassLoader {
        Loader() { super(VerifySlipsurgeTable.class.getClassLoader()); }
        Class<?> define(byte[] b) { return defineClass(null, b, 0, b.length); }
    }
    static Class<?> extract(Path jar) throws Exception {
        byte[] bytes;
        try (JarFile f = new JarFile(jar.toFile())) {
            JarEntry e = f.getJarEntry(OWNER + ".class"); check(e != null, "missing class in " + jar);
            try (var in = f.getInputStream(e)) { bytes = in.readAllBytes(); }
        }
        String generated = "SlipsurgeProbe";
        Map<String, String> names = new HashMap<>();
        names.put(OWNER, generated);
        String root = "com/fs/starfarer/api/";
        names.put(root + "campaign/CampaignFleetAPI", "VerifySlipsurgeTable$Fleet");
        names.put(root + "campaign/FactionAPI", "VerifySlipsurgeTable$Faction");
        names.put(root + "campaign/SectorAPI", "VerifySlipsurgeTable$Sector");
        names.put(root + "Global", "VerifySlipsurgeTable$Global");
        names.put(root + "util/Misc", "VerifySlipsurgeTable$Misc");
        names.put(root + "ui/TooltipMakerAPI", "VerifySlipsurgeTable$Tooltip");
        names.put(root + "ui/Alignment", "VerifySlipsurgeTable$Alignment");
        names.put(root + "ui/LabelAPI", "VerifySlipsurgeTable$Label");
        names.put(root + "ui/UIPanelAPI", "VerifySlipsurgeTable$Panel");
        names.put(root + "ui/UIComponentAPI", "VerifySlipsurgeTable$Component");
        names.put(root + "ui/PositionAPI", "VerifySlipsurgeTable$Position");
        ClassWriter w = new ClassWriter(ClassWriter.COMPUTE_FRAMES | ClassWriter.COMPUTE_MAXS);
        w.visit(Opcodes.V17, Opcodes.ACC_PUBLIC, generated, null, "java/lang/Object", null);
        w.visitField(Opcodes.ACC_PUBLIC | Opcodes.ACC_STATIC, "REQUIRE_GIANT_STARS_OR_STRONGER", "Z", null, null).visitEnd();
        w.visitField(Opcodes.ACC_PUBLIC | Opcodes.ACC_STATIC, "SENSOR_RANGE_MULT", "F", null, null).visitEnd();
        MethodVisitor m = w.visitMethod(Opcodes.ACC_PUBLIC, "<init>", "()V", null, null);
        m.visitCode();
        m.visitVarInsn(Opcodes.ALOAD, 0);
        m.visitMethodInsn(Opcodes.INVOKESPECIAL, "java/lang/Object", "<init>", "()V", false);
        m.visitInsn(Opcodes.RETURN);
        m.visitMaxs(0, 0);
        m.visitEnd();
        m = w.visitMethod(Opcodes.ACC_PUBLIC, "getFleet", "()LVerifySlipsurgeTable$Fleet;", null, null);
        m.visitCode();
        m.visitTypeInsn(Opcodes.NEW, "VerifySlipsurgeTable$Fleet");
        m.visitInsn(Opcodes.DUP);
        m.visitMethodInsn(Opcodes.INVOKESPECIAL, "VerifySlipsurgeTable$Fleet", "<init>", "()V", false);
        m.visitInsn(Opcodes.ARETURN);
        m.visitMaxs(0, 0);
        m.visitEnd();
        m = w.visitMethod(Opcodes.ACC_PUBLIC, "getTooltipWidth", "()F", null, null);
        m.visitCode();
        m.visitLdcInsn(400f);
        m.visitInsn(Opcodes.FRETURN);
        m.visitMaxs(0, 0);
        m.visitEnd();
        int[] found = {0};
        Remapper remapper = new Remapper() { @Override public String map(String n) { return names.getOrDefault(n, n); } };
        new ClassReader(bytes).accept(new ClassVisitor(Opcodes.ASM9) {
            @Override public MethodVisitor visitMethod(int access, String name, String desc, String sig, String[] ex) {
                if (!name.equals("addInitialDescription") || !desc.equals("(Lcom/fs/starfarer/api/ui/TooltipMakerAPI;Z)V")) return null;
                check((access & Opcodes.ACC_STATIC) == 0, "static method");
                found[0]++;
                MethodVisitor out = w.visitMethod(Opcodes.ACC_PUBLIC, name, remapper.mapMethodDesc(desc), null, null);
                return new MethodRemapper(out, remapper) {
                    @Override public void visitMethodInsn(int op, String owner, String name, String descriptor, boolean itf) {
                        // Interface calls become calls on the corresponding concrete minimal substitutes.
                        if (itf && !owner.equals(root + "ui/TooltipMakerAPI")) super.visitMethodInsn(Opcodes.INVOKEVIRTUAL, owner, name, descriptor, false);
                        else super.visitMethodInsn(op, owner, name, descriptor, itf);
                    }
                };
            }
        }, ClassReader.SKIP_DEBUG | ClassReader.SKIP_FRAMES);
        w.visitEnd();
        check(found[0] == 1, "method count " + found[0]);
        return new Loader().define(w.toByteArray());
    }
    static Capture run(Class<?> type, boolean mode, boolean codex) throws Exception {
        Global.CODEX_TOOLTIP_MODE = codex;
        type.getField("REQUIRE_GIANT_STARS_OR_STRONGER").setBoolean(null, mode);
        type.getField("SENSOR_RANGE_MULT").setFloat(null, .1f);
        Capture c = new Capture();
        type.getMethod("addInitialDescription", Tooltip.class, boolean.class).invoke(type.getConstructor().newInstance(), c, false);
        return c;
    }
    static String key(String original, boolean giant) {
        String base = PREFIX + JSONObject.quote(original);
        // RC8 api-report loads: :0 has no load; :1 is giant, :2 is all.
        return REPEATED.contains(original) ? base + (giant ? ":1" : ":2") : base;
    }

    static Map<String, String> pairs() throws Exception {
        Set<String> wanted = new LinkedHashSet<>();
        for (boolean giant : new boolean[] {true, false}) {
            for (String title : HEAD) wanted.add(key(title, giant));
            for (String[] row : giant ? STRICT : RELAXED) {
                for (String value : row) {
                    if (!value.equals("---")) wanted.add(key(value, giant));
                }
            }
        }
        Map<String, String> result = new HashMap<>();
        JSONArray data = new JSONArray(Files.readString(
                SNAPSHOTS.resolve("starfarer.api.json"), StandardCharsets.UTF_8));
        for (int i = 0; i < data.length(); i++) {
            JSONObject row = data.getJSONObject(i);
            String entryKey = row.getString("key");
            String original = row.getString("original");
            if (!entryKey.startsWith(PREFIX)) continue;
            check(!original.equals("---") && !entryKey.startsWith(PREFIX + JSONObject.quote("---")),
                    "--- must be unmanaged");
            if (!wanted.contains(entryKey)) continue;
            check(entryKey.equals(key(original, true)) || entryKey.equals(key(original, false)),
                    "key/original mismatch: " + entryKey);
            check(row.getString("context").contains("词条格式：v2"), "not v2: " + entryKey);
            String translation = row.getString("translation");
            check(!translation.trim().isEmpty() && !translation.equals(original),
                    "missing translation: " + entryKey);
            check(result.put(entryKey, translation) == null, "duplicate key: " + entryKey);
        }
        check(result.keySet().equals(wanted), "missing snapshot keys: "
                + wanted.stream().filter(k -> !result.containsKey(k)).toList());
        return result;
    }

    static void verify(Capture capture, String[][] expected, Map<String, String> translations,
            boolean giant, boolean codex) {
        check(capture.tables == 1 && capture.columns != null && capture.columns.length == 4,
                "table structure");
        check(capture.columns[0].equals(text(HEAD[0], translations, giant))
                && capture.columns[2].equals(text(HEAD[1], translations, giant)),
                "column titles " + Arrays.toString(capture.columns));
        float firstWidth = codex ? 280f : 250f;
        float secondWidth = codex ? 220f : 150f;
        check(capture.columns[1].equals(firstWidth) && capture.columns[3].equals(secondWidth),
                "column widths " + Arrays.toString(capture.columns));
        check(capture.rows.size() == expected.length, "row count " + capture.rows.size());
        for (int i = 0; i < expected.length; i++) {
            Object[] row = capture.rows.get(i);
            check(row.length == 6 && row[0] == Alignment.LMID && row[1].equals(Color.BLUE)
                    && row[3] == Alignment.MID && row[4].equals(Color.YELLOW), "row shape " + i);
            check(row[2].equals(text(expected[i][0], translations, giant))
                    && row[5].equals(text(expected[i][1], translations, giant)),
                    "row " + i + " " + Arrays.toString(row));
        }
    }

    static String text(String value, Map<String, String> translations, boolean giant) {
        return translations == null || value.equals("---") ? value : translations.get(key(value, giant));
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 2, "expected English and shadow API jars");
        Map<String, String> translations = pairs();
        Class<?> english = extract(Path.of(args[0]));
        Class<?> shadow = extract(Path.of(args[1]));
        for (boolean giant : new boolean[] {true, false}) {
            String[][] rows = giant ? STRICT : RELAXED;
            for (boolean codex : new boolean[] {false, true}) {
                verify(run(english, giant, codex), rows, null, giant, codex);
                verify(run(shadow, giant, codex), rows, translations, giant, codex);
                System.out.println("giant=" + giant + ", codex=" + codex
                        + ": English and v2 shadow: 2 columns, " + rows.length + " rows OK");
            }
        }
    }
}
