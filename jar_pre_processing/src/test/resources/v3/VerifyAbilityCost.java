import java.awt.Color;
import java.nio.file.*;
import java.util.*;
import java.util.jar.*;
import org.objectweb.asm.*;
import org.objectweb.asm.commons.*;

/** Isolates the RC8 method in memory. Arguments: English jar, shadow jar. */
public final class VerifyAbilityCost {
    static final String OWNER = "com/fs/starfarer/api/impl/campaign/abilities/ToggleAbilityWithCost";
    static void check(boolean ok, String message) { if (!ok) throw new AssertionError(message); }
    public static class Global { public static boolean CODEX_TOOLTIP_MODE; }
    public static class Misc {
        public static Color getHighlightColor() { return Color.YELLOW; }
        public static Color getNegativeHighlightColor() { return Color.RED; }
        public static String getRoundedValue(float n) { return Float.toString(n).replaceAll("\\.0$", ""); }
        public static String getRoundedValueMaxOneAfterDecimal(float n) { return getRoundedValue(n); }
    }
    public interface Cargo { float getFuel(); }
    public interface Fleet { Cargo getCargo(); }
    public interface Hull { String getHullNameWithDashClass(); }
    public interface Variant { String getFullDesignationWithHullName(); }
    public interface Member { boolean isFighterWing(); String getShipName(); Hull getHullSpec(); Variant getVariant(); }
    public interface Label {}
    public interface Tooltip {
        Label addPara(String text, float pad, Color color, String... highlights);
        Label addPara(String text, float pad);
        Label addPara(String text, Color color, float pad);
    }
    public record Para(String text, List<String> args, String overload, float pad, Color color) {}
    public static class Capture implements Tooltip {
        final List<Para> paras = new ArrayList<>();
        public Label addPara(String text, float pad, Color color, String... h) { paras.add(new Para(text, List.of(h.clone()), "highlight", pad, color)); return null; }
        public Label addPara(String text, float pad) { paras.add(new Para(text, List.of(), "plain", pad, null)); return null; }
        public Label addPara(String text, Color color, float pad) { paras.add(new Para(text, List.of(), "color", pad, color)); return null; }
    }
    public static class Base {
        public float fuel, supply, fuelMult, crMult;
        public boolean recover = true, deactivate, lowFuel, lowCR;
        public Fleet getFleet() { return () -> () -> lowFuel ? 0f : 9999f; }
        public boolean canRecoverCRWhileActive(boolean b) { check(b, "recover flag"); return recover; }
        public boolean shouldApplyCostWhenDeactivating(boolean b) { check(b, "deactivate flag"); return deactivate; }
        public float getFuelCostMult(boolean b) { check(b, "fuel mult flag"); return fuelMult; }
        public float getCRCostMult(boolean b) { check(b, "CR mult flag"); return crMult; }
        public float computeFuelCost(boolean b) { check(b, "fuel flag"); return fuel; }
        public float computeSupplyCost(boolean b) { check(b, "supply flag"); return supply; }
        public void addOtherNotUsableReason(Tooltip t, boolean expanded) {}
        public List<Member> getNonReadyShips(boolean b) { check(b, "ships flag"); return lowCR ? List.of(new Member() {
            public boolean isFighterWing() { return false; }
            public String getShipName() { return "Test Ship"; }
            public Hull getHullSpec() { return () -> "Test-class"; }
            public Variant getVariant() { throw new AssertionError("unexpected variant"); }
        }) : List.of(); }
    }
    static class Loader extends ClassLoader {
        Loader() { super(VerifyAbilityCost.class.getClassLoader()); }
        Class<?> define(byte[] bytes) { return defineClass(null, bytes, 0, bytes.length); }
    }
    static Class<?> extract(Path jar) throws Exception {
        byte[] bytes;
        try (JarFile f = new JarFile(jar.toFile())) {
            JarEntry entry = f.getJarEntry(OWNER + ".class");
            check(entry != null, "missing class: " + jar);
            try (var in = f.getInputStream(entry)) { bytes = in.readAllBytes(); }
        }
        String root = "com/fs/starfarer/api/";
        Map<String, String> names = new HashMap<>();
        names.put(OWNER, "AbilityCostProbe");
        names.put(root + "Global", "VerifyAbilityCost$Global");
        names.put(root + "util/Misc", "VerifyAbilityCost$Misc");
        names.put(root + "campaign/CampaignFleetAPI", "VerifyAbilityCost$Fleet");
        names.put(root + "campaign/CargoAPI", "VerifyAbilityCost$Cargo");
        names.put(root + "fleet/FleetMemberAPI", "VerifyAbilityCost$Member");
        names.put(root + "combat/ShipHullSpecAPI", "VerifyAbilityCost$Hull");
        names.put(root + "combat/ShipVariantAPI", "VerifyAbilityCost$Variant");
        names.put(root + "ui/TooltipMakerAPI", "VerifyAbilityCost$Tooltip");
        names.put(root + "ui/LabelAPI", "VerifyAbilityCost$Label");
        Remapper remap = new Remapper() { @Override public String map(String n) { return names.getOrDefault(n, n); } };
        ClassWriter w = new ClassWriter(ClassWriter.COMPUTE_FRAMES | ClassWriter.COMPUTE_MAXS);
        w.visit(Opcodes.V17, Opcodes.ACC_PUBLIC, "AbilityCostProbe", null, "VerifyAbilityCost$Base", null);
        MethodVisitor ctor = w.visitMethod(Opcodes.ACC_PUBLIC, "<init>", "()V", null, null);
        ctor.visitCode(); ctor.visitVarInsn(Opcodes.ALOAD, 0);
        ctor.visitMethodInsn(Opcodes.INVOKESPECIAL, "VerifyAbilityCost$Base", "<init>", "()V", false);
        ctor.visitInsn(Opcodes.RETURN); ctor.visitMaxs(0, 0); ctor.visitEnd();
        int[] count = {0};
        new ClassReader(bytes).accept(new ClassVisitor(Opcodes.ASM9) {
            @Override public MethodVisitor visitMethod(int access, String name, String desc, String sig, String[] ex) {
                if (!name.equals("addCostTooltipSection") || !desc.equals("(Lcom/fs/starfarer/api/ui/TooltipMakerAPI;ZLjava/lang/String;)V")) return null;
                check((access & Opcodes.ACC_STATIC) == 0, "unexpected static method"); count[0]++;
                return new MethodRemapper(w.visitMethod(Opcodes.ACC_PUBLIC, name, remap.mapMethodDesc(desc), null, null), remap);
            }
        }, ClassReader.SKIP_DEBUG | ClassReader.SKIP_FRAMES);
        w.visitEnd(); check(count[0] == 1, "method count: " + count[0]);
        return new Loader().define(w.toByteArray());
    }
    static Capture run(Class<?> type, boolean codex, int branch, String prefix, boolean noRecovery, boolean deactivate) throws Exception {
        return run(type, codex, branch, prefix, noRecovery, deactivate, false, false);
    }
    static Capture run(Class<?> type, boolean codex, int branch, String prefix, boolean noRecovery,
            boolean deactivate, boolean lowFuel, boolean lowCR) throws Exception {
        Global.CODEX_TOOLTIP_MODE = codex;
        Base obj = (Base) type.getConstructor().newInstance();
        obj.fuel = branch == 1 ? 0 : 12; obj.supply = branch == 2 ? 0 : 34;
        obj.fuelMult = branch == 1 ? 0 : 2; obj.crMult = branch == 2 ? 0 : .37f;
        obj.recover = !noRecovery; obj.deactivate = deactivate; obj.lowFuel = lowFuel; obj.lowCR = lowCR;
        Capture capture = new Capture();
        type.getMethod("addCostTooltipSection", Tooltip.class, boolean.class, String.class).invoke(obj, capture, false, prefix);
        return capture;
    }
    // Snapshots are independent of the bytes under test. Each row is mode/branch:
    // normal both, supply, fuel; codex both, CR, fuel.
    static final String[][] TEMPLATES = {
        {"Consumes %s fuel and reduces the combat readiness of all ships, costing up to %s supplies to recover.",
         "Reduces the combat readiness of all ships, costing up to %s supplies to recover.",
         "Consumes %s fuel.",
         "Consumes %s light years' worth of fuel and reduces the combat readiness of all ships by %s of a combat deployment.",
         "Reduces the combat readiness of all ships by %s of a combat deployment.",
         "Consumes %s light years' worth of fuel."},
        {"消耗 {%s} 燃料，并导致所有舰船的战备值下降，需要消耗 {%s} 补给进行恢复。",
         "导致所有舰船的战备值下降，需要消耗 {%s} 补给进行恢复。",
         "消耗 {%s} 燃料。",
         "消耗相当于 {%s} 光年的航程的燃料，并导致所有舰船的战备值降低 所有舰船一次战斗部署的 {%s} ",
         "导致所有舰船的战备值下降所有舰船一次战斗部署的 {%s} ",
         "消耗相当于 {%s} 光年的航程的燃料。"}
    };
    static final String[][] FORMATTED = {
        {"Consumes 12 fuel and reduces the combat readiness of all ships, costing up to 34 supplies to recover.",
         "Reduces the combat readiness of all ships, costing up to 34 supplies to recover.",
         "Consumes 12 fuel.",
         "Consumes 2 light years' worth of fuel and reduces the combat readiness of all ships by 37% of a combat deployment.",
         "Reduces the combat readiness of all ships by 0 of a combat deployment.",
         "Consumes 2 light years' worth of fuel."},
        {"消耗 {12} 燃料，并导致所有舰船的战备值下降，需要消耗 {34} 补给进行恢复。",
         "导致所有舰船的战备值下降，需要消耗 {34} 补给进行恢复。",
         "消耗 {12} 燃料。",
         "消耗相当于 {2} 光年的航程的燃料，并导致所有舰船的战备值降低 所有舰船一次战斗部署的 {37%} ",
         "导致所有舰船的战备值下降所有舰船一次战斗部署的 {0} ",
         "消耗相当于 {2} 光年的航程的燃料。"}
    };
    static final String[] WARNING = {
        "Ships with insufficient combat readiness may suffer damage when the ability is activated.",
        "在舰船的战备值不足时激活将有可能遭受损伤"
    };
    static String prefix(String text, int lang, String supplied) {
        if (supplied == null) return text;
        if (lang == 1) return supplied + text;
        return supplied + " " + Character.toLowerCase(text.charAt(0)) + text.substring(1);
    }
    static String suffix(int lang, boolean noRecovery, boolean deactivate) {
        String a = lang == 0 ? " Prevents combat readiness recovery while active." : " 激活时无法恢复战备值。";
        String b = lang == 0 ? " The cost is incurred both when activating and deactivating the ability." : " 关闭时将再次消耗等量资源。";
        return (noRecovery ? a : "") + (deactivate ? b : "");
    }
    static void verify(Capture c, int lang, boolean codex, int branch, String givenPrefix,
            boolean noRecovery, boolean deactivate) {
        int row = (codex ? 3 : 0) + branch;
        String template = prefix(TEMPLATES[lang][row], lang, givenPrefix) + suffix(lang, noRecovery, deactivate);
        String formatted = prefix(FORMATTED[lang][row], lang, givenPrefix) + suffix(lang, noRecovery, deactivate);
        List<String> highlights = codex
                ? (branch == 2 ? List.of("2") : List.of(branch == 1 ? "0" : "2", "37%"))
                : (branch == 0 ? List.of("12", "34") : List.of(branch == 1 ? "34" : "12"));
        int count = codex && branch != 2 ? 2 : 1;
        check(c.paras.size() == count, "paragraph count: " + c.paras);
        Para main = c.paras.get(0);
        check(main.text().equals(template), "template: expected [" + template + "] got [" + main.text() + "]");
        check(main.args().equals(highlights), "highlight argument order: " + main.args());
        check(main.overload().equals("highlight") && main.pad() == 10f && Color.YELLOW.equals(main.color()),
                "main overload/pad/color: " + main);
        String actual = String.format(Locale.ROOT, main.text(), main.args().toArray());
        check(actual.equals(formatted), "String.format: expected [" + formatted + "] got [" + actual + "]");
        if (count == 2) {
            Para warning = c.paras.get(1);
            check(warning.equals(new Para(WARNING[lang], List.of(), "plain", 10f, null)), "warning: " + warning);
        }
    }
    static void expectRejected(String label, Runnable action) {
        boolean rejected = false;
        try { action.run(); } catch (AssertionError expected) { rejected = true; }
        check(rejected, "negative control accepted: " + label);
        System.out.println("negative control rejected: " + label);
    }
    static Capture changed(Capture original, int index, Para replacement) {
        Capture copy = new Capture(); copy.paras.addAll(original.paras); copy.paras.set(index, replacement); return copy;
    }
    public static void main(String[] args) throws Exception {
        check(args.length == 2, "expected English and shadow API jars");
        Class<?>[] types = {extract(Path.of(args[0])), extract(Path.of(args[1]))};
        int cases = 0;
        for (int mode = 0; mode < 2; mode++) for (int branch = 0; branch < 3; branch++)
            for (String givenPrefix : new String[] {null, "PREFIX"})
                for (boolean noRecovery : new boolean[] {false, true})
                    for (boolean deactivate : new boolean[] {false, true})
                        for (int lang = 0; lang < 2; lang++) {
                            Capture c = run(types[lang], mode == 1, branch, givenPrefix, noRecovery, deactivate);
                            verify(c, lang, mode == 1, branch, givenPrefix, noRecovery, deactivate); cases++;
                            System.out.printf("%s %s %s prefix=%s noRecovery=%s deactivate=%s%n",
                                    lang == 0 ? "EN" : "shadow", mode == 0 ? "normal" : "codex",
                                    new String[] {"both", "CR/supply only", "fuel only"}[branch],
                                    givenPrefix, noRecovery, deactivate);
                            for (Para p : c.paras) System.out.printf("  template=[%s] | highlight args=%s | String.format=[%s]%n",
                                    p.text(), p.args(), String.format(Locale.ROOT, p.text(), p.args().toArray()));
                        }
        for (int lang = 0; lang < 2; lang++) {
            Capture alerts = run(types[lang], false, 0, null, false, false, true, true);
            check(alerts.paras.size() == 4, "normal alert count: " + alerts.paras);
            Capture mainOnly = new Capture(); mainOnly.paras.add(alerts.paras.get(0));
            verify(mainOnly, lang, false, 0, null, false, false);
            Para fuel = new Para(lang == 0 ? "Not enough fuel." : "燃料不足。",
                    List.of(), "color", 10f, Color.RED);
            Para cr = new Para(lang == 0
                    ? "Some ships don't have enough combat readiness and may suffer damage if the ability is activated:"
                    : "以下舰船的战备值不足，如果强行激活将{有可能遭受损伤}：",
                    List.of(lang == 0 ? "may suffer damage" : "有可能遭受损伤"), "highlight", 10f, Color.RED);
            Para ship = new Para(lang == 0 ? "      Test Ship, Test-class" : "      Test Ship。Test-class",
                    List.of(), "plain", 5f, null);
            check(alerts.paras.get(1).equals(fuel), "fuel warning: " + alerts.paras.get(1));
            check(alerts.paras.get(2).equals(cr), "CR warning: " + alerts.paras.get(2));
            check(alerts.paras.get(3).equals(ship), "ship warning: " + alerts.paras.get(3));
            check(String.format(Locale.ROOT, cr.text(), cr.args().toArray()).equals(cr.text()), "warning format");
            System.out.println("normal alerts verified " + (lang == 0 ? "EN" : "shadow") + ": " + alerts.paras);
        }
        Capture base = run(types[0], true, 0, null, true, true);
        Para first = base.paras.get(0), warning = base.paras.get(1);
        expectRejected("template mutation", () -> verify(changed(base, 0, new Para(first.text() + "!", first.args(), first.overload(), first.pad(), first.color())), 0, true, 0, null, true, true));
        expectRejected("argument order", () -> verify(changed(base, 0, new Para(first.text(), List.of("37%", "2"), first.overload(), first.pad(), first.color())), 0, true, 0, null, true, true));
        expectRejected("missing suffix", () -> verify(changed(base, 0, new Para(first.text().replace(" Prevents combat readiness recovery while active.", ""), first.args(), first.overload(), first.pad(), first.color())), 0, true, 0, null, true, true));
        expectRejected("warning mutation", () -> verify(changed(base, 1, new Para(warning.text() + "!", warning.args(), warning.overload(), warning.pad(), warning.color())), 0, true, 0, null, true, true));
        expectRejected("wrong overload", () -> verify(changed(base, 0, new Para(first.text(), first.args(), "plain", first.pad(), first.color())), 0, true, 0, null, true, true));
        System.out.println("PASS " + cases + " snapshots; String.format checked separately from captured highlight args; UI highlighting not executed");
    }
}
