import java.awt.Color;
import java.lang.reflect.Field;
import java.nio.file.Path;
import java.util.List;
import org.lwjgl.BufferUtils;
import org.lwjgl.opengl.GL11;
import org.lwjgl.opengl.Pbuffer;
import org.lwjgl.opengl.PixelFormat;

/** RC9 Windows offscreen regression; run with the patched core first on the classpath. */
public final class ColonyWarningRuntimeProbe {
    private static final int WIDTH = 720;
    private static final int HEIGHT = 220;
    private static final String RISK = "短期内被摧毁";

    private static Field field(Class<?> owner, String name) throws Exception {
        var field = owner.getDeclaredField(name);
        field.setAccessible(true);
        return field;
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) throw new IllegalArgumentException("expected patched starfarer_obf.jar path");
        var buffer = new Pbuffer(WIDTH, HEIGHT, new PixelFormat(), null, null);
        try {
            buffer.makeCurrent();
            verify(Path.of(args[0]).toRealPath());
        } finally {
            buffer.destroy();
        }
    }

    private static void verify(Path patchedJar) throws Exception {
        var resources = Class.forName("com.fs.util.C");
        Object loader = resources.getMethod("Object").invoke(null);
        resources.getMethod("Õ00000").invoke(loader);
        resources.getMethod("Õ00000", String.class).invoke(loader, "../starfarer.res/res");
        resources.getMethod("Ò00000").invoke(loader);
        Class.forName("com.fs.starfarer.launcher.ModManager").getMethod("getInstance").invoke(null);
        Class.forName("com.fs.starfarer.settings.StarfarerSettings").getMethod("øÔ0000").invoke(null);
        var label = Class.forName("com.fs.starfarer.ui.oO0o");
        var getRenderer = label.getMethod("getRenderer");
        var renderer = getRenderer.getReturnType();
        String font = "graphics/fonts/insignia21LTaa.fnt";
        Class.forName(renderer.getPackageName() + ".String").getMethod("o00000", String.class, String.class)
                .invoke(null, font, font);
        var preload = Class.forName("com.fs.graphics.oOoO").getMethod("Ó00000", String.class, String.class);
        for (String edge : List.of("e", "e_bot", "e_top", "w", "w_bot", "w_top")) {
            String file = "graphics/ui/bgs/ui_border1b_" + edge + ".png";
            preload.invoke(null, file, file);
        }
        var tooltip = Class.forName("com.fs.starfarer.ui.impl.StandardTooltipV2Expandable");
        var makeTooltip = tooltip.getMethod("createAsUIElement", float.class);
        var large = tooltip.getMethod("setParaInsigniaLarge");
        var add = tooltip.getMethod("addPara", String.class, float.class, Color.class, String[].class);
        var colony = Class.forName("com.fs.starfarer.campaign.ui.marketinfo.privatesuper");
        var actualJar = Path.of(colony.getProtectionDomain().getCodeSource().getLocation().toURI()).toRealPath();
        if (!patchedJar.equals(actualJar)) throw new AssertionError("wrong colony Jar: " + actualJar);
        var helper = colony.getDeclaredMethod("cn$colonyWarningHighlights", label, String[].class);
        helper.setAccessible(true);
        var palette = label.getMethod("setHighlightColors", Color[].class);
        var layout = renderer.getMethod("int");
        var draw = renderer.getMethod("o00000", float.class, float.class);
        var alpha = renderer.getMethod("o00000", float.class);
        var baseColor = renderer.getMethod("Ò00000", Color.class);
        var maskField = field(renderer, "if.new");
        var indicesField = field(renderer, "Oo0000");
        var cjkField = field(renderer, "ÖÓ0000");
        var pixels = BufferUtils.createByteBuffer(WIDTH * HEIGHT * 4);
        GL11.glViewport(0, 0, WIDTH, HEIGHT);
        GL11.glMatrixMode(GL11.GL_PROJECTION);
        GL11.glLoadIdentity();
        GL11.glOrtho(0, WIDTH, 0, HEIGHT, -1, 1);
        GL11.glMatrixMode(GL11.GL_MODELVIEW);
        GL11.glLoadIdentity();
        GL11.glEnable(GL11.GL_TEXTURE_2D);
        GL11.glEnable(GL11.GL_BLEND);
        GL11.glBlendFunc(GL11.GL_SRC_ALPHA, GL11.GL_ONE_MINUS_SRC_ALPHA);
        GL11.glClearColor(0f, 0f, 0f, 1f);
        int passed = 0;
        int wrappedRisk = 0;
        for (boolean cjk : new boolean[]{true, false}) {
            cjkField.setBoolean(null, cjk);
            for (float width : new float[]{280, 340, 460, 560, 640}) {
                for (String faction : List.of("霸主", "被摧毁", "锋芒之锋与独立组织联合舰队",
                        "The Independent Federal Interstellar Coalition", "自由的 Independent 殖民地", "该星系")) {
                    var box = makeTooltip.invoke(null, width);
                    large.invoke(box);
                    String paragraph = "该星系由" + faction + "控制。在这里建立的殖民地很可能在" + RISK + "。";
                    var para = add.invoke(box, paragraph, 0f, Color.CYAN, new String[]{faction});
                    helper.invoke(null, para, new String[]{faction, RISK});
                    palette.invoke(para, (Object) new Color[]{Color.CYAN, Color.RED});
                    var r = getRenderer.invoke(para);
                    String text = (String) layout.invoke(r);
                    var mask = (boolean[]) maskField.get(r);
                    var colors = (int[]) indicesField.get(r);
                    var spans = new StringBuilder[]{new StringBuilder(), new StringBuilder()};
                    for (int i = 0; i < text.length(); i++) {
                        if (mask[i]) spans[colors[i]].append(text.charAt(i));
                    }
                    if (!visible(faction).equals(visible(spans[0])) || !RISK.equals(visible(spans[1]))) {
                        throw new AssertionError("misaligned spans at " + cjk + "/" + width + ": " + text);
                    }
                    if (spans[1].indexOf("\n") >= 0) wrappedRisk++;
                    GL11.glClear(GL11.GL_COLOR_BUFFER_BIT);
                    alpha.invoke(r, 1f);
                    baseColor.invoke(r, Color.WHITE);
                    draw.invoke(r, 10f, 170f);
                    GL11.glFinish();
                    pixels.clear();
                    GL11.glReadPixels(0, 0, WIDTH, HEIGHT, GL11.GL_RGBA, GL11.GL_UNSIGNED_BYTE, pixels);
                    boolean cyan = false, red = false;
                    for (int i = 0; i < WIDTH * HEIGHT * 4; i += 4) {
                        int cr = pixels.get(i) & 255, cg = pixels.get(i + 1) & 255, cb = pixels.get(i + 2) & 255;
                        cyan |= cg > 60 && cb > 60 && cr * 2 < cg;
                        red |= cr > 60 && cg * 2 < cr && cb * 2 < cr;
                    }
                    if (!cyan || !red) throw new AssertionError("missing rendered highlight color: " + text);
                    passed++;
                }
            }
        }
        if (passed != 60 || wrappedRisk == 0) throw new AssertionError("incomplete fixture coverage");
        System.out.printf("Colony warning: %d layouts and two-color draws passed; %d split the risk phrase%n",
                passed, wrappedRisk);
    }

    private static String visible(CharSequence value) {
        return value.toString().replaceAll("\\p{javaWhitespace}+", "");
    }
}
