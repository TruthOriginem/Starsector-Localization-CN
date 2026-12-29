import java.awt.Color;
import java.io.InputStream;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.jar.JarFile;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.Opcodes;
import org.objectweb.asm.Type;
import org.objectweb.asm.commons.ClassRemapper;
import org.objectweb.asm.commons.SimpleRemapper;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.MethodInsnNode;

/** Replays the original tooltip constructor, advance(), cache and credit formatter without a display. */
public final class VerifyPriceCache extends ClassLoader {
    private static final String GAME = "com/fs/starfarer/";
    private static final String TRADE = GAME + "campaign/ui/trade/";
    private static final String PLUGIN = GAME + "api/campaign/SubmarketPlugin";

    public enum Action { PLAYER_BUY, PLAYER_SELL }

    public static final class Stack {
        int base = 1234, reads;
        public int getBaseValuePerUnit() { reads++; return base; }
    }

    public interface Plugin {
        String getIllegalTransferText(Stack stack, Action action);
        Highlights getIllegalTransferTextHighlights(Stack stack, Action action);
    }

    public static final class Highlights {
        public Color[] getColors() { return new Color[] {Color.RED}; }
        public String[] getText() { return new String[] {"illegal"}; }
    }

    public static final class Trade implements Plugin {
        Object first;
        boolean noCost = true;
        String warning;
        Highlights highlights;
        float buy = 1235.8f, sell = 1235.2f;
        int buys, sells;
        public Object getManifestOne() { return first; }
        public Trade getSubmarketTradedWith() { return this; }
        public boolean isNoCost() { return noCost; }
        public float computeCurrentSingleItemBuyCost(Stack stack) { buys++; return buy; }
        public float computeCurrentSingleItemSellCost(Stack stack) { sells++; return sell; }
        public boolean isIllegalOnSubmarket(Stack stack, Action action) { return warning != null; }
        public Plugin getPlugin() { return this; }
        public String getIllegalTransferText(Stack stack, Action action) { return warning; }
        public Highlights getIllegalTransferTextHighlights(Stack stack, Action action) { return highlights; }
    }

    public static class Label {
        public static final Color gray = Color.GRAY, normal = Color.YELLOW, enemy = Color.RED;
        int frames, writes, sized, marked, colored;
        float width;
        String text, highlight;
        Color color;
        public Label(String text, String font) {}
        public void setColor(Color value) { check(value == gray, "initial color"); }
        public void advance(float elapsed) { frames++; }
        public void setText(String value) { writes++; text = value; }
        public Label autoSizeToWidth(float value) { sized++; width = value; return this; }
        public Label autoSize() { sized++; width = -1; return this; }
        public Label getRenderer() { return this; }
        public void Ø00000(String value) { marked++; highlight = value; }
        public void Object(Color value) { colored++; color = value; }
        public void o00000(String[] values) {
            check(values.length == 1 && values[0].equals("illegal"), "plugin highlight");
            marked++; highlight = values[0];
        }
        public void o00000(Color[] values) {
            check(values.length == 1 && values[0] == Color.RED, "plugin color");
            colored++; color = values[0];
        }
    }

    private static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    private static ClassNode read(Path jar, String name) throws Exception {
        try (JarFile file = new JarFile(jar.toFile());
             InputStream in = file.getInputStream(Objects.requireNonNull(file.getJarEntry(name + ".class"), name))) {
            ClassNode node = new ClassNode();
            new ClassReader(in).accept(node, ClassReader.SKIP_DEBUG | ClassReader.SKIP_FRAMES);
            return node;
        }
    }

    private Class<?> define(ClassNode node, Map<String, String> names) {
        node.innerClasses.clear();
        node.outerClass = node.outerMethod = node.outerMethodDesc = node.nestHostClass = null;
        node.nestMembers = null;
        node.access = Opcodes.ACC_PUBLIC | Opcodes.ACC_SUPER;
        ClassWriter out = new ClassWriter(ClassWriter.COMPUTE_FRAMES);
        node.accept(new ClassRemapper(out, new SimpleRemapper(names)));
        byte[] bytes = out.toByteArray();
        return defineClass(null, bytes, 0, bytes.length);
    }

    private Class<? extends Label> load(Path obf, Path api) throws Exception {
        ClassNode misc = read(api, GAME + "api/util/Misc");
        misc.methods.removeIf(m -> !((m.name.equals("getFormat") && m.desc.equals("()Ljava/text/DecimalFormat;"))
                || (m.name.equals("getDGSCredits") && m.desc.equals("(F)Ljava/lang/String;"))));
        misc.fields.removeIf(f -> !f.name.equals("format"));
        misc.interfaces.clear();
        misc.superName = "java/lang/Object";
        Map<String, String> names = new HashMap<>();
        names.put(misc.name, "PriceCredits");
        define(misc, names);

        ClassNode target = read(obf, GAME + "ui/impl/StandardTooltipV2$15");
        names.put(target.name, "PriceLabel");
        names.put(target.superName, Type.getInternalName(Label.class));
        names.put(TRADE + "CargoDataGridView$o", "java/lang/Object");
        names.put(TRADE + "CargoItemStack", Type.getInternalName(Stack.class));
        names.put(GAME + "api/campaign/CargoStackAPI", Type.getInternalName(Stack.class));
        names.put(GAME + "campaign/econ/Submarket", Type.getInternalName(Trade.class));
        names.put(PLUGIN, Type.getInternalName(Plugin.class));
        names.put(PLUGIN + "$TransferAction", Type.getInternalName(Action.class));
        names.put(GAME + "api/util/Highlights", Type.getInternalName(Highlights.class));
        // Keep distinct color sentinels even when the same text suppresses a color change.
        for (String owner : new String[] {GAME + "O0OO", GAME + "UIColors"}) {
            names.put(owner, Type.getInternalName(Label.class));
            boolean rc8 = owner.endsWith("O0OO");
            names.put(owner + (rc8 ? ".String" : ".TEXT_GRAY_READABLE"), "gray");
            names.put(owner + (rc8 ? ".ÕO0000" : ".BUTTON_SHORTCUT"), "normal");
            names.put(owner + (rc8 ? ".ÒÓ0000" : ".TEXT_ENEMY"), "enemy");
        }
        int index = 0;
        for (var field : target.fields) names.put(target.name + "." + field.name, "field" + index++);
        for (var method : target.methods) {
            if (method.name.equals("<init>")) {
                method.access = Opcodes.ACC_PUBLIC;
                names.put(Type.getArgumentTypes(method.desc)[2].getInternalName(), Type.getInternalName(Trade.class));
            }
            for (var instruction : method.instructions) {
                if (instruction instanceof MethodInsnNode call && call.owner.equals(target.name)
                        && (call.name.equals("getRenderer") || call.name.equals("autoSize") || call.name.equals("autoSizeToWidth"))) {
                    names.put(Type.getReturnType(call.desc).getInternalName(), Type.getInternalName(Label.class));
                }
            }
        }
        return define(target, names).asSubclass(Label.class);
    }

    private record Text(String base, String buy, String sell, String suffix) {
        static Text expected(String mode) {
            return switch (mode) {
                case "en" -> new Text("Base value: ", "Price: ", "Sells for: ", " per unit.");
                case "legacy" -> new Text("基础价值：{", "购买：每单位 ", "出售：每单位 ", " 。");
                case "mixed" -> new Text("Base value: ", "购买：每单位 ", "出售：每单位 ", " 。");
                case "zh" -> new Text("基础价值：每单位 ", "购买：每单位 ", "出售：每单位 ", " 。");
                default -> throw new IllegalArgumentException("unknown mode: " + mode);
            };
        }
    }

    private static void frame(Label label, float width, int writes, String text, String highlight, Color color) {
        label.advance(.1f);
        String context = "frame " + label.frames + ": " + label.text;
        check(text.equals(label.text), context + " expected=" + text);
        check(highlight.equals(label.highlight) && label.color == color, context + " highlight=" + label.highlight);
        check(label.writes == writes && label.sized == writes && label.width == width
                && label.marked == writes && label.colored == writes, context + " writes=" + label.writes);
    }

    private static void run(Class<? extends Label> type, float width, Text t) throws Exception {
        Stack stack = new Stack();
        Trade trade = new Trade();
        Object manifest = trade.first = new Object();
        var ctor = type.getConstructor(String.class, String.class, Trade.class, Object.class, Stack.class, float.class);
        Label label = ctor.newInstance("", "", trade, manifest, stack, width);
        String first = t.base + "1,234¢" + t.suffix, base = t.base + "1,235¢" + t.suffix;
        String sell = t.sell + "1,235¢" + t.suffix, buy = t.buy + "1,235¢" + t.suffix;
        frame(label, width, 1, first, "1,234¢", Label.normal);
        frame(label, width, 1, first, "1,234¢", Label.normal);
        stack.base++;
        frame(label, width, 2, base, "1,235¢", Label.normal);
        trade.noCost = false;
        frame(label, width, 3, sell, "1,235¢", Label.normal);
        trade.sell = 1235.9f;
        frame(label, width, 3, sell, "1,235¢", Label.normal);
        trade.first = new Object();
        frame(label, width, 4, buy, "1,235¢", Label.normal);
        frame(label, width, 4, buy, "1,235¢", Label.normal);
        trade.buy++;
        frame(label, width, 5, t.buy + "1,236¢" + t.suffix, "1,236¢", Label.normal);
        trade.noCost = true;
        frame(label, width, 6, base, "1,235¢", Label.normal);
        trade.warning = base;
        trade.highlights = new Highlights();
        frame(label, width, 6, base, "1,235¢", Label.normal);
        trade.warning = "illegal transfer";
        frame(label, width, 7, "illegal transfer", "illegal", Label.enemy);
        trade.warning = "illegal";
        trade.highlights = null;
        frame(label, width, 8, "illegal", "illegal", Label.enemy);
        check(label.frames == 12 && stack.reads == 4 && trade.sells == 2 && trade.buys == 3, "price reads");
        trade.warning = null;
        trade.noCost = false;
        frame(ctor.newInstance("", "", null, manifest, stack, width), width, 1, base, "1,235¢", Label.normal);
        frame(ctor.newInstance("", "", trade, null, stack, width), width, 1, base, "1,235¢", Label.normal);
        check(stack.reads == 6, "null trade or manifest did not use base value");
        System.out.println("PASS width=" + width + " base=" + first + " sell=" + sell + " buy=" + buy
                + " frames=" + label.frames + " writes=" + label.writes + " sameTextWarningSuppressed=true");
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 3) throw new IllegalArgumentException(
                "VerifyPriceCache <starfarer_obf.jar> <starfarer.api.jar> en|legacy|mixed|zh");
        Locale.setDefault(Locale.US);
        Text expected = Text.expected(args[2]);
        var type = new VerifyPriceCache().load(Path.of(args[0]), Path.of(args[1]));
        run(type, -1, expected);
        run(type, 240, expected);
    }
}
