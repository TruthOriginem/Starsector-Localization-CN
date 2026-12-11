import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.JumpPointAPI;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.ui.LabelAPI;
import com.fs.starfarer.campaign.JumpPoint;
import com.fs.starfarer.campaign.CampaignEngine;
import com.fs.starfarer.campaign.Faction;
import java.awt.Color;
import com.fs.starfarer.loading.StarfarerStrings;
import com.fs.starfarer.ui.impl.JumpPointTooltipFactory;
import com.fs.starfarer.ui.impl.StandardTooltipV2;
import java.lang.reflect.Field;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import org.lwjgl.opengl.Pbuffer;
import org.lwjgl.opengl.PixelFormat;
import sun.misc.Unsafe;

/**
 * Isolated RC9 native readback, dispatch, and offscreen Pbuffer render probe
 * for the 8 unmapped two-level strings in data/strings/tooltips.json.
 *
 * Read-only proxy boundaries:
 * - Uses LWJGL Pbuffer instead of launching the game client/window.
 * - Uses minimal SectorAPI proxy (isExtMode=false) and ProbeJumpPoint subclass
 *   (empty destinations) to exercise real JumpPointTooltipFactory$1 dispatch.
 * - In candidate-cjk-proxy mode only, reads an external TEMP proxy folder with
 *   cjkMode=true and static fonts so oO0o measures real CJK glyph metrics.
 */
public final class VerifyTooltips8Rc9Native {
    private static final class ProbeFaction extends Faction {
        private ProbeFaction() { super("player"); }
        @Override public Color getBaseUIColor() { return Color.WHITE; }
        @Override public Color getDarkUIColor() { return Color.DARK_GRAY; }
    }

    private static final class ProbeCampaign extends CampaignEngine {
        private Faction faction;
        @Override public Faction getPlayerFaction() { return faction; }
    }
    private static final String[][] EXPECTED_STOCK = {
            {"logistics", "credits", "Available credits."},
            {"logistics", "crew",
                    "Number of crew in the fleet, and the number needed to meet the minimum requirements on all ships in the fleet."},
            {"logistics", "marines", "Number of marines in the fleet."},
            {"logistics", "supplies", "Available supplies and supply use per day."},
            {"misc", "jumpPointGasGiant",
                    "The gravity well of a gas giant is often deep enough to provide a one-way exit from hyperspace."},
            {"misc", "jumpPointNormal",
                    "Jump points can be used to transit between hyperspace and normal space. Some jump points also lead to other destinations."},
            {"misc", "jumpPointStar",
                    "The gravity well of a star is deep enough to provide a one-way exit from hyperspace. Using one is, however, extremely difficult and dangerous."},
            {"warroom", "combatTime",
                    "Time elapsed with both fleets in contact with each other.\n\nThe peak performance time of reinforcements is reduced by half of the combat time."},
    };

    private static final Map<String, String> CANDIDATE_WRITES = Map.of(
            "logistics.credits", "\u62e5\u6709\u7684\u661f\u5e01\u3002",
            "logistics.crew", "\u5f53\u524d\u8239\u5458\u603b\u6570/\u6700\u4f4e\u8239\u5458\u9700\u6c42\u3002",
            "logistics.marines", "\u5f53\u524d\u9646\u6218\u961f\u5458\u603b\u6570\u3002",
            "misc.jumpPointNormal",
                    "\u7528\u4e8e\u5f80\u8fd4\u8d85\u7a7a\u95f4\u4e0e\u6b63\u5e38\u7a7a\u95f4\u7684\u901a\u9053\u3002\u6709\u4e9b\u8df3\u8dc3\u70b9\u53ef\u80fd\u4f1a\u901a\u5f80\u5176\u4ed6\u5730\u65b9\u3002",
            "misc.jumpPointStar",
                    "\u6052\u661f\u7684\u91cd\u529b\u8db3\u4ee5\u7ef4\u6301\u79bb\u5f00\u8d85\u7a7a\u95f4\u7684\u4e00\u4e2a\u5355\u5411\u51fa\u53e3\uff0c\u5982\u679c\u4f7f\u7528\u6b64\u51fa\u53e3\u5c06\u4f1a\u5e26\u6765\u4e00\u5b9a\u7684\u98ce\u9669\u3002"
    );

    private static void check(boolean ok, String msg) {
        if (!ok) {
            throw new AssertionError(msg);
        }
    }

    private static <T> T proxy(Class<T> type, InvocationHandler handler) {
        return type.cast(Proxy.newProxyInstance(type.getClassLoader(), new Class<?>[] {type}, (p, m, a) -> {
            if (m.getDeclaringClass() == Object.class) {
                if ("toString".equals(m.getName())) {
                    return type.getSimpleName() + "@" + Integer.toHexString(System.identityHashCode(p));
                }
                if ("hashCode".equals(m.getName())) {
                    return System.identityHashCode(p);
                }
                if ("equals".equals(m.getName())) {
                    return p == a[0];
                }
            }
            return handler.invoke(p, m, a);
        }));
    }

    private static Field findField(Class<?> c, String name) throws NoSuchFieldException {
        while (c != null) {
            try {
                Field f = c.getDeclaredField(name);
                f.setAccessible(true);
                return f;
            } catch (NoSuchFieldException e) {
                c = c.getSuperclass();
            }
        }
        throw new NoSuchFieldException(name);
    }

    private static Unsafe getUnsafe() throws Exception {
        Field f = Unsafe.class.getDeclaredField("theUnsafe");
        f.setAccessible(true);
        return (Unsafe) f.get(null);
    }

    private static final class ProbeJumpPoint extends JumpPoint {
        private String probeId;
        private String probeName;
        private boolean starAnchor;
        private boolean gasGiantAnchor;
        private boolean wormhole;

        private ProbeJumpPoint() {
            super(null, null);
        }

        void init(String id, String name, boolean starAnchor, boolean gasGiantAnchor, boolean wormhole) {
            this.probeId = id;
            this.probeName = name;
            this.starAnchor = starAnchor;
            this.gasGiantAnchor = gasGiantAnchor;
            this.wormhole = wormhole;
        }

        @Override public String getId() { return probeId; }
        @Override public String getName() { return probeName; }
        @Override public boolean isStarAnchor() { return starAnchor; }
        @Override public boolean isGasGiantAnchor() { return gasGiantAnchor; }
        @Override public boolean isWormhole() { return wormhole; }
        @Override public List<JumpPointAPI.JumpDestination> getDestinations() { return List.of(); }
        @Override public SectorEntityToken getDestinationVisualEntity() { return null; }
    }

    private static void initResourcesAndFonts(Path coreDir, Path overlayDir) throws Exception {
        Class<?> resources = Class.forName("com.fs.util.C");
        Object loader = resources.getMethod("Object").invoke(null);
        resources.getMethod("\u00d500000", String.class).invoke(loader, coreDir.toString());
        resources.getMethod("\u00d200000").invoke(loader);
        if (overlayDir != null) {
            resources.getMethod("o00000", String.class, boolean.class, Object.class)
                    .invoke(loader, overlayDir.toString(), true, null);
        }

        Class.forName("com.fs.starfarer.launcher.ModManager").getMethod("getInstance").invoke(null);
        Class.forName("com.fs.starfarer.settings.StarfarerSettings").getMethod("\u00f8\u00d40000").invoke(null);
        Object settings = Class.forName("com.fs.starfarer.settings.StarfarerSettings").getMethod("\u00f4O0000").invoke(null);
        Global.setSettings((SettingsAPI) settings);
        Global.setSector(proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
            case "isExtMode" -> false;
            default -> throw new IllegalStateException("UNMODELED SectorAPI." + m.getName() + Arrays.toString(m.getParameterTypes()));
        }));
        Unsafe unsafe = getUnsafe();
        Class<?> factionSpec = Class.forName("com.fs.starfarer.loading.J");
        Object neutralSpec = factionSpec.getConstructor().newInstance();
        factionSpec.getMethod("setId", String.class).invoke(neutralSpec, "neutral");
        Class.forName("com.fs.starfarer.loading.SpecStore")
                .getMethod("super", Class.class, String.class, Object.class)
                .invoke(null, factionSpec, "neutral", neutralSpec);
        ProbeCampaign campaign = (ProbeCampaign) unsafe.allocateInstance(ProbeCampaign.class);
        campaign.faction = (Faction) unsafe.allocateInstance(ProbeFaction.class);
        CampaignEngine.setInstance(campaign);

        String defaultFont = Global.getSettings().getString("defaultFont");
        Class<?> labelCls = Class.forName("com.fs.starfarer.ui.oO0o");
        Class<?> rendererCls = labelCls.getMethod("getRenderer").getReturnType();
        Class<?> fontLoaderCls = Class.forName(rendererCls.getPackageName() + ".String");
        for (String f : new String[] {
                defaultFont,
                "graphics/fonts/insignia15LTaa.fnt",
                "graphics/fonts/insignia21LTaa.fnt",
                "graphics/fonts/orbitron12condensed.fnt",
                "graphics/fonts/orbitron20aabold.fnt"}) {
            if (f != null) {
                Path candidateFont = overlayDir != null && Files.isRegularFile(overlayDir.resolve(f))
                        ? overlayDir.resolve(f)
                        : coreDir.resolve(f);
                if (Files.isRegularFile(candidateFont)) {
                    fontLoaderCls.getMethod("o00000", String.class, String.class).invoke(null, f, f);
                }
            }
        }
        SettingsAPI sApi = Global.getSettings();
        List<String> uiKeys = sApi.getSpriteKeys("ui");
        if (uiKeys != null) {
            for (String k : uiKeys) {
                String path = sApi.getSpriteName("ui", k);
                if (path != null && !path.isBlank()) {
                    try {
                        sApi.loadTexture(path);
                    } catch (Exception e) {
                        System.err.println("loadTexture failed for " + path + ": " + e);
                    }
                }
            }
        }
        StarfarerStrings.o00000();
    }

    private static void collectLabels(Object comp, List<LabelAPI> out) throws Exception {
        if (comp == null) {
            return;
        }
        if (comp instanceof LabelAPI lbl) {
            out.add(lbl);
            return;
        }
        try {
            Method getChildren = comp.getClass().getMethod("getChildrenCopy");
            @SuppressWarnings("unchecked")
            List<Object> children = (List<Object>) getChildren.invoke(comp);
            if (children != null) {
                for (Object ch : children) {
                    collectLabels(ch, out);
                }
            }
        } catch (NoSuchMethodException ignored) {}
    }

    private static String escapeTsv(String s) {
        if (s == null) {
            return "null";
        }
        return s.replace("\\", "\\\\").replace("\t", "\\t").replace("\r", "\\r").replace("\n", "\\n");
    }

    private static void measureAndRecord(
            List<String> rows,
            String mode,
            String kind,
            String key,
            int labelIndex,
            LabelAPI lbl,
            boolean checkPositiveWidth) throws Exception {
        Object r = lbl.getClass().getMethod("getRenderer").invoke(lbl);
        Class<?> rc = r.getClass();
        String raw = (String) findField(rc, "\u00f5o0000").get(r);
        String laid = (String) rc.getMethod("int").invoke(r);
        lbl.getClass().getMethod("render", float.class).invoke(lbl, 1.0f);
        float textW = lbl.computeTextWidth(laid);
        float boxW = lbl.getWidth();
        float boxH = lbl.getHeight();
        boolean wrapped = laid.contains("\n");
        boolean overflow = textW > boxW + 0.5f;
        boolean[] mask = (boolean[]) findField(rc, "if.new").get(r);
        check(mask == null, key + " unexpected highlight mask");
        if (checkPositiveWidth) {
            check(textW > 0.0f, key + " CJK text width should be > 0, got " + textW);
            check(!overflow, key + " text overflowed box: textW=" + textW + " boxW=" + boxW);
        }
        rows.add(String.join("\t",
                mode,
                kind,
                key,
                String.valueOf(labelIndex),
                String.format(Locale.US, "%.1f", textW),
                String.format(Locale.US, "%.1f", boxW),
                String.format(Locale.US, "%.1f", boxH),
                String.valueOf(wrapped),
                String.valueOf(overflow),
                mask == null ? "null" : "present",
                escapeTsv(raw),
                escapeTsv(laid)));
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 4, "usage: <stock|candidate|candidate-cjk-proxy> <coreDir> <overlayOrDash> <outTsv>");
        String mode = args[0];
        Path coreDir = Path.of(args[1]).toAbsolutePath().normalize();
        Path overlayDir = "-".equals(args[2]) ? null : Path.of(args[2]).toAbsolutePath().normalize();
        Path outTsv = Path.of(args[3]).toAbsolutePath().normalize();

        boolean expectTranslated = !"stock".equals(mode);
        boolean checkPositiveWidth = "candidate-cjk-proxy".equals(mode);

        List<String> rows = new ArrayList<>();
        rows.add("mode\tkind\tkey\tlabel_idx\ttext_w\tbox_w\tbox_h\twrapped\toverflow\thl_mask\traw\tlaid");

        Pbuffer surface = new Pbuffer(800, 600, new PixelFormat(), null, null);
        try {
            surface.makeCurrent();
            initResourcesAndFonts(coreDir, overlayDir);
            boolean cjkMode = Global.getSettings().getBoolean("cjkMode");

            // 1. Direct StarfarerStrings.new(group, key) readback on all 8 keys
            Method getTooltipEntry = StarfarerStrings.class.getMethod("new", String.class, String.class);
            Class<?> entryCls = getTooltipEntry.getReturnType();
            Field titleField = entryCls.getField("\u00d200000");
            Field bodyField = entryCls.getField("o00000");

            Map<String, String> expectedBodies = new LinkedHashMap<>();
            for (String[] entry : EXPECTED_STOCK) {
                String g = entry[0];
                String k = entry[1];
                String gk = g + "." + k;
                String expectedBody = expectTranslated && CANDIDATE_WRITES.containsKey(gk)
                        ? CANDIDATE_WRITES.get(gk)
                        : entry[2];
                expectedBodies.put(gk, expectedBody);

                Object loaded = getTooltipEntry.invoke(null, g, k);
                String loadedTitle = (String) titleField.get(loaded);
                String loadedBody = (String) bodyField.get(loaded);
                check(loadedTitle == null, gk + ": expected null title for two-level string, got " + loadedTitle);
                check(Objects.equals(loadedBody, expectedBody),
                        gk + ": body mismatch: got=" + loadedBody + ", expected=" + expectedBody);
                rows.add(String.join("\t",
                        mode,
                        "strings_readback",
                        "data/strings/tooltips.json$." + gk,
                        "-",
                        "-",
                        "-",
                        "-",
                        "-",
                        "-",
                        "null",
                        escapeTsv(loadedBody),
                        "cjkMode=" + cjkMode));
            }

            // Negative probe: missing key throws RuntimeException
            boolean threw = false;
            try {
                getTooltipEntry.invoke(null, "logistics", "nonexistent_tooltips8_probe");
            } catch (InvocationTargetException ite) {
                threw = ite.getCause() instanceof RuntimeException;
            } catch (RuntimeException expectedEx) {
                threw = true;
            }
            check(threw, "missing key did not throw RuntimeException");

            // 2. Real StandardTooltipV2.createTextTooltip("logistics", key, 300.0f, null)
            for (String leaf : List.of("credits", "crew", "marines")) {
                StandardTooltipV2 tip = StandardTooltipV2.createTextTooltip("logistics", leaf, 300.0f, null);
                tip.beforeShown();
                List<LabelAPI> labels = new ArrayList<>();
                collectLabels(tip, labels);
                check(labels.size() == 1, "logistics." + leaf + ": expected 1 label, got " + labels.size());
                LabelAPI bodyLbl = labels.get(0);
                check(Objects.equals(bodyLbl.getText(), expectedBodies.get("logistics." + leaf)),
                        "logistics." + leaf + ": label text mismatch");
                measureAndRecord(rows, mode, "logistics_tooltip", "$.logistics." + leaf, 0, bodyLbl, checkPositiveWidth);
            }

            // 3. Real JumpPointTooltipFactory.o00000(JumpPoint) dispatch
            Class<?> expCls = Class.forName("com.fs.starfarer.ui.impl.StandardTooltipV2Expandable");
            Method createImpl = Class.forName("com.fs.starfarer.ui.impl.JumpPointTooltipFactory$1")
                    .getDeclaredMethod("createImpl", boolean.class);
            createImpl.setAccessible(true);
            Method updateSize = expCls.getMethod("updateSizeAsUIElement", expCls);
            Field panelField = findField(expCls, "panel");

            record JpCase(String label, String key, boolean star, boolean gasGiant, boolean wormhole) {}
            List<JpCase> jpCases = List.of(
                    new JpCase("Normal Jump Point", "jumpPointNormal", false, false, false),
                    new JpCase("Star Anchor", "jumpPointStar", true, false, false),
                    new JpCase("Gas Giant Anchor", "jumpPointGasGiant", false, true, false),
                    new JpCase("Wormhole Control", "wormhole", false, false, true));
            Unsafe unsafe = getUnsafe();
            for (JpCase jc : jpCases) {
                ProbeJumpPoint jp = (ProbeJumpPoint) unsafe.allocateInstance(ProbeJumpPoint.class);
                jp.init("probe_" + jc.key(), jc.label(), jc.star(), jc.gasGiant(), jc.wormhole());
                StandardTooltipV2 tip = JumpPointTooltipFactory.o00000(jp);
                expCls.getMethod("setShowBorder", boolean.class).invoke(tip, false);
                expCls.getMethod("setShowBackground", boolean.class).invoke(tip, false);
                createImpl.invoke(tip, false);
                updateSize.invoke(null, tip);

                List<LabelAPI> labels = new ArrayList<>();
                collectLabels(panelField.get(tip), labels);
                check(labels.size() >= 2, jc.key() + ": expected >=2 labels, got " + labels.size());
                check(Objects.equals(labels.get(0).getText(), jc.label()),
                        jc.key() + ": title mismatch " + labels.get(0).getText());
                if (jc.wormhole()) {
                    check(labels.get(1).getText().startsWith("Wormholes can be used"),
                            "wormhole control unexpected body: " + labels.get(1).getText());
                } else {
                    String expectedBody = expectedBodies.get("misc." + jc.key());
                    check(Objects.equals(labels.get(1).getText(), expectedBody),
                            jc.key() + ": body mismatch: got=" + labels.get(1).getText() + ", expected=" + expectedBody);
                }
                String rowKey = jc.wormhole() ? "control.wormhole" : "$.misc." + jc.key();
                measureAndRecord(rows, mode, "jump_point_tooltip", rowKey, 1, labels.get(1),
                        checkPositiveWidth && !jc.wormhole());
            }

            Files.write(outTsv, rows, StandardCharsets.UTF_8);
            System.out.println("PASS mode=" + mode + " rows=" + (rows.size() - 1) + " cjkMode=" + cjkMode);
        } finally {
            surface.destroy();
        }
    }
}
