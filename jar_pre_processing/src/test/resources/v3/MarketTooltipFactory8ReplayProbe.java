import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.FactionAPI;
import com.fs.starfarer.api.campaign.LocationAPI;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.econ.CommoditySpecAPI;
import com.fs.starfarer.api.campaign.econ.MarketAPI;
import com.fs.starfarer.api.combat.MutableStat;
import com.fs.starfarer.api.combat.MutableStatWithTempMods;
import com.fs.starfarer.api.combat.StatBonus;
import com.fs.starfarer.api.ui.LabelAPI;
import com.fs.starfarer.campaign.econ.CommodityOnMarket;
import com.fs.starfarer.campaign.econ.reach.CommodityMarketData;
import java.awt.Color;
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import org.lwjgl.opengl.Pbuffer;
import org.lwjgl.opengl.PixelFormat;
import sun.misc.Unsafe;

public class MarketTooltipFactory8ReplayProbe {
    static final Color FACTION_ORANGE = new Color(255, 140, 40);

    static <T> T proxy(Class<T> type, InvocationHandler handler) {
        return type.cast(Proxy.newProxyInstance(type.getClassLoader(), new Class<?>[] {type}, (p, m, a) -> {
            if (m.getDeclaringClass() == Object.class) {
                if ("toString".equals(m.getName())) return type.getSimpleName() + "@" + Integer.toHexString(System.identityHashCode(p));
                if ("hashCode".equals(m.getName())) return System.identityHashCode(p);
                if ("equals".equals(m.getName())) return p == a[0];
            }
            return handler.invoke(p, m, a);
        }));
    }

    static Object unexpected(Class<?> c, Method m) {
        throw new IllegalStateException("UNMODELED " + c.getName() + "." + m.getName() + Arrays.toString(m.getParameterTypes()));
    }

    static Field findField(Class<?> c, String name) throws NoSuchFieldException {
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

    static Unsafe getUnsafe() throws Exception {
        Field f = Unsafe.class.getDeclaredField("theUnsafe");
        f.setAccessible(true);
        return (Unsafe) f.get(null);
    }

    static final class ProbeSpec extends com.fs.starfarer.loading.OOoO {
        private final String displayName;
        private final float unit;

        ProbeSpec(String displayName, float unit) {
            super();
            this.displayName = displayName;
            this.unit = unit;
        }

        @Override public String getName() { return displayName; }
        @Override public float getEconUnit() { return unit; }
    }

    static final class ProbeCommodity extends CommodityOnMarket {
        private CaseInput input;
        private ProbeSpec spec;
        private MutableStatWithTempMods availStat;
        private CommodityMarketData cmdData;

        public ProbeCommodity() {
            super(null, "food");
        }

        void init(CaseInput input, ProbeSpec spec, MutableStatWithTempMods availStat, CommodityMarketData cmdData) {
            this.input = input;
            this.spec = spec;
            this.availStat = availStat;
            this.cmdData = cmdData;
        }

        @Override public String getId() { return "food"; }
        @Override public com.fs.starfarer.loading.OOoO getCommodity() { return spec; }
        @Override public com.fs.starfarer.campaign.econ.Market getMarket() { return null; }
        @Override public int getAvailable() { return input.available(); }
        @Override public MutableStatWithTempMods getAvailableStat() { return availStat; }
        @Override public int getMaxDemand() { return input.maxDemand(); }
        @Override public int getDeficitQuantity() { return input.deficit(); }
        @Override public int getExcessQuantity() { return input.excess(); }
        @Override public boolean isMeta() { return input.isMeta(); }
        @Override public CommodityMarketData getCommodityMarketData() { return cmdData; }
    }

    record CaseInput(
            String label,
            String marketName,
            int size,
            String factionPrefix,
            Color factionColor,
            float stability,
            String locDisplayName,
            boolean isHyperspace,
            boolean isNebula,
            int available,
            int maxDemand,
            boolean isMeta,
            int excess,
            int deficit,
            int buyPrice,
            int sellPrice,
            int econUnit,
            float accEffective) {}

    static void initRealSettingsAndFonts() throws Exception {
        Class<?> resources = Class.forName("com.fs.util.C");
        Object loader = resources.getMethod("Object").invoke(null);
        resources.getMethod("\u00d500000").invoke(loader);
        resources.getMethod("\u00d500000", String.class).invoke(loader, "../starfarer.res/res");
        resources.getMethod("\u00d200000").invoke(loader);
        Class.forName("com.fs.starfarer.launcher.ModManager").getMethod("getInstance").invoke(null);
        Class.forName("com.fs.starfarer.settings.StarfarerSettings").getMethod("\u00f8\u00d40000").invoke(null);
        Object settings = Class.forName("com.fs.starfarer.settings.StarfarerSettings").getMethod("\u00f4O0000").invoke(null);
        Global.setSettings((SettingsAPI) settings);
        Global.setSector(proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
            case "isExtMode" -> false;
            default -> unexpected(SectorAPI.class, m);
        }));

        String defaultFont = Global.getSettings().getString("defaultFont");
        Class<?> labelCls = Class.forName("com.fs.starfarer.ui.oO0o");
        Class<?> rendererCls = labelCls.getMethod("getRenderer").getReturnType();
        Class<?> fontLoaderCls = Class.forName(rendererCls.getPackageName() + ".String");
        for (String f : new String[] {
                defaultFont,
                "graphics/fonts/insignia15LTaa.fnt",
                "graphics/fonts/insignia21LTaa.fnt",
                "graphics/fonts/insignia16LTaa.fnt",
                "graphics/fonts/orbitron12condensed.fnt",
                "graphics/fonts/orbitron20aabold.fnt",
                "graphics/fonts/orbitron24aabold.fnt"}) {
            if (f != null && java.nio.file.Files.isRegularFile(java.nio.file.Path.of(f))) {
                fontLoaderCls.getMethod("o00000", String.class, String.class).invoke(null, f, f);
            }
        }
        SettingsAPI sApi = Global.getSettings();
        List<String> uiKeys = sApi.getSpriteKeys("ui");
        if (uiKeys != null) {
            for (String k : uiKeys) {
                String path = sApi.getSpriteName("ui", k);
                if (path != null && !path.isBlank()) {
                    try { sApi.loadTexture(path); } catch (Exception ignored) {}
                }
            }
        }
        System.out.println("REAL_INIT_OK defaultFont=" + defaultFont + " cjkMode=" + Global.getSettings().getBoolean("cjkMode"));
    }

    static String formatColor(Color c) {
        if (c == null) return "null";
        Color hl = Global.getSettings().getColor("hColor");
        Color pos = Global.getSettings().getColor("textFriendColor");
        Color neg = Global.getSettings().getColor("textEnemyColor");
        Color btn = Global.getSettings().getColor("buttonShortcut");
        if (c.equals(hl)) return "HL";
        if (c.equals(btn)) return "BTN_HL";
        if (c.equals(pos)) return "POS";
        if (c.equals(neg)) return "NEG";
        return String.format("#%02x%02x%02x", c.getRed(), c.getGreen(), c.getBlue());
    }

    static String summarizeSpans(String raw, boolean[] mask, int[] cidx, Color[] colors, Color defaultHl) {
        if (mask == null) return "<NO_HIGHLIGHT>";
        StringBuilder sb = new StringBuilder();
        int i = 0;
        while (i < raw.length()) {
            if (i < mask.length && mask[i]) {
                int j = i;
                int ci = (cidx != null && i < cidx.length) ? cidx[i] : -1;
                while (j < raw.length() && j < mask.length && mask[j]
                        && ((cidx != null && j < cidx.length) ? cidx[j] : -1) == ci) {
                    j++;
                }
                Color c = (colors != null && ci >= 0 && ci < colors.length) ? colors[ci] : defaultHl;
                sb.append("[").append(i).append(":").append(j).append("=")
                        .append(raw.substring(i, j)).append("@").append(formatColor(c)).append("]");
                i = j;
            } else {
                i++;
            }
        }
        return sb.length() == 0 ? "<NONE>" : sb.toString();
    }

    static void collectLabels(Object comp, List<LabelAPI> out) throws Exception {
        if (comp == null) return;
        if (comp instanceof LabelAPI lbl) {
            out.add(lbl);
            return;
        }
        try {
            Method getChildren = comp.getClass().getMethod("getChildrenCopy");
            @SuppressWarnings("unchecked")
            List<Object> children = (List<Object>) getChildren.invoke(comp);
            if (children != null) {
                for (Object ch : children) collectLabels(ch, out);
            }
        } catch (NoSuchMethodException ignored) {}
    }

    static String repr(String s) {
        if (s == null) return "null";
        return "\"" + s.replace("\\", "\\\\").replace("\"", "\\\"").replace("\n", "\\n") + "\"";
    }

    static void runCase(String mode, CaseInput c, Unsafe unsafe) throws Exception {
        StatBonus accBonus = new StatBonus();
        accBonus.modifyFlat("base", c.accEffective(), "Base");
        MutableStat incStat = new MutableStat(1.0f);
        MutableStatWithTempMods availStat = new MutableStatWithTempMods(c.available());

        FactionAPI faction = proxy(FactionAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getBaseUIColor", "getDarkUIColor", "getGridUIColor", "getBrightUIColor" -> c.factionColor();
            case "getPersonNamePrefix" -> c.factionPrefix();
            default -> unexpected(FactionAPI.class, m);
        });

        LocationAPI loc = proxy(LocationAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getNameWithLowercaseType" -> {
                String dn = c.locDisplayName();
                yield c.isNebula() ? dn.replace("Nebula", "nebula") : dn.replace("Star System", "star system");
            }
            case "isHyperspace" -> c.isHyperspace();
            default -> unexpected(LocationAPI.class, m);
        });

        MarketAPI market = proxy(MarketAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getFaction" -> faction;
            case "getName" -> c.marketName();
            case "getContainingLocation" -> loc;
            case "getSize" -> c.size();
            case "getStabilityValue" -> c.stability();
            case "getIncomeMult" -> incStat;
            case "getIndustries" -> List.of();
            case "getDemandPrice" -> (float) (c.sellPrice() * c.econUnit());
            case "getSupplyPrice" -> (float) (c.buyPrice() * c.econUnit());
            case "getAccessibilityMod" -> accBonus;
            default -> unexpected(MarketAPI.class, m);
        });

        ProbeSpec spec = new ProbeSpec("stock".equals(mode) ? "Food" : "食物", (float) c.econUnit());

        ProbeCommodity com = (ProbeCommodity) unsafe.allocateInstance(ProbeCommodity.class);
        CommodityMarketData cmdData = (CommodityMarketData) unsafe.allocateInstance(CommodityMarketData.class);
        findField(CommodityMarketData.class, "marketShareData").set(cmdData, new java.util.LinkedHashMap<>());
        com.init(c, spec, availStat, cmdData);

        Class<?> mtf8Cls = Class.forName("com.fs.starfarer.campaign.command.MarketTooltipFactory$8");
        Constructor<?> ctor = mtf8Cls.getDeclaredConstructors()[0];
        ctor.setAccessible(true);
        Object tip = ctor.newInstance(350.0f, false, market, com, null);

        Class<?> expCls = Class.forName("com.fs.starfarer.ui.impl.StandardTooltipV2Expandable");
        expCls.getMethod("setShowBorder", boolean.class).invoke(tip, false);
        expCls.getMethod("setShowBackground", boolean.class).invoke(tip, false);
        Method createImpl = mtf8Cls.getDeclaredMethod("createImpl", boolean.class);
        createImpl.setAccessible(true);
        createImpl.invoke(tip, false);
        expCls.getMethod("updateSizeAsUIElement", expCls).invoke(null, tip);

        Object panel = findField(expCls, "panel").get(tip);
        List<LabelAPI> labels = new ArrayList<>();
        collectLabels(panel, labels);

        System.out.println("CASE|" + mode + "|" + c.label() + "|labels=" + labels.size());
        for (int i = 0; i < labels.size(); i++) {
            LabelAPI lbl = labels.get(i);
            Object r = lbl.getClass().getMethod("getRenderer").invoke(lbl);
            Class<?> rc = r.getClass();
            String raw = (String) findField(rc, "\u00f5o0000").get(r);
            String laid = (String) rc.getMethod("int").invoke(r);
            lbl.getClass().getMethod("render", float.class).invoke(lbl, 1.0f);
            float textW = lbl.computeTextWidth(laid);
            float boxW = lbl.getWidth();
            boolean wrapped = laid.contains("\n");
            boolean overflow = textW > boxW + 0.5f;
            boolean[] mask = (boolean[]) findField(rc, "if.new").get(r);
            int[] cidx = (int[]) findField(rc, "Oo0000").get(r);
            Color[] colors = (Color[]) findField(rc, "\u00f5\u00d30000").get(r);
            Color defaultHl = (Color) findField(rc, "String").get(r);
            String hlSummary = summarizeSpans(raw, mask, cidx, colors, defaultHl);
            System.out.printf(Locale.US,
                    "  L%d|base=%s|w=%.1f|box=%.1f|wrapped=%s|overflow=%s|raw=%s|laid=%s|hl=%s%n",
                    i, formatColor(lbl.getColor()), textW, boxW, wrapped, overflow, repr(raw), repr(laid), hlSummary);
        }
    }

    public static void main(String[] args) throws Exception {
        String mode = args.length > 0 ? args[0] : "probe";
        if ("negative".equals(mode)) {
            System.out.println("NEGATIVE_START settings=" + Global.getSettings());
            try {
                Class<?> stCls = Class.forName("com.fs.starfarer.ui.impl.StandardTooltipV2Expandable");
                stCls.getMethod("createAsUIElement", float.class).invoke(null, 350.0f);
                throw new AssertionError("Expected NullPointerException with uninitialized settings");
            } catch (Throwable t) {
                Throwable root = t instanceof InvocationTargetException ite ? ite.getCause() : t;
                System.out.println("NEGATIVE_TOOLTIP_UNINITIALIZED: " + root.getClass().getName() + ": " + root.getMessage());
            }
            return;
        }

        Unsafe unsafe = getUnsafe();
        Pbuffer surface = new Pbuffer(800, 600, new PixelFormat(), null, null);
        try {
            surface.makeCurrent();
            initRealSettingsAndFonts();

            boolean en = "stock".equals(mode);
            List<CaseInput> cases = List.of(
                    new CaseInput("POS_STAR_SYSTEM_EXCESS", "Jangala", 6, en ? "Hegemony" : "\u9738\u4e3b", FACTION_ORANGE,
                            8f, en ? "Corvus Star System" : "Corvus \u661f\u7cfb", false, false, 7, 5, false, 1200, 0, 18, 24, 10, 0.85f),
                    new CaseInput("POS_NEBULA_DEFICIT", "Sindria", 7, en ? "Hegemony" : "\u8f9b\u8fbe\u5f3a\u6743", FACTION_ORANGE,
                            9f, en ? "Askonia Nebula" : "Askonia \u661f\u4e91", false, true, 3, 6, false, 0, 450, 100, 100, 100, 1.20f),
                    new CaseInput("POS_HYPERSPACE_NO_DEMAND", "Deep Outpost", 4, en ? "Hegemony" : "\u67d0\u4e2a\u5c0f\u52bf\u529b\u7684", FACTION_ORANGE,
                            5f, "Hyperspace", true, false, 0, 0, false, 0, 0, 12, 9, 1, 0.50f),
                    new CaseInput("NEG_META_NEG_ACCESS", "MetaHub", 5, "", FACTION_ORANGE,
                            5f, en ? "Core Star System" : "Core \u661f\u7cfb", false, false, 2, 4, true, 50, 20, 10, 10, 10, -0.10f),
                    new CaseInput("BOUNDARY_NAME_DIGIT_COLLISION", "Station 6", 6, en ? "Pirate" : "\u6d77\u76d7", FACTION_ORANGE,
                            6f, en ? "Aztlan Star System" : "Aztlan \u661f\u7cfb", false, false, 10, 10, false, 0, 0, 50, 60, 5, 0.00f),
                    new CaseInput("BOUNDARY_ZH_NAME_DIGIT_OK", "6\u53f7\u7ad9", 6, en ? "Pirate" : "\u6d77\u76d7", FACTION_ORANGE,
                            6f, en ? "Aztlan Star System" : "Aztlan \u661f\u7cfb", false, false, 10, 10, false, 0, 0, 50, 60, 5, 1.00f),
                    new CaseInput("MULTI_DIGIT_SAME_VALUE", "\u6d4b\u8bd5\u7ad9", 8, en ? "Hegemony" : "\u9738\u4e3b", FACTION_ORANGE,
                            8f, en ? "Corvus Star System" : "Corvus \u661f\u7cfb", false, false, 8, 8, false, 888, 0, 88, 88, 8, 0.88f));

            for (CaseInput c : cases) {
                runCase(mode, c, unsafe);
            }
        } finally {
            surface.destroy();
        }
    }
}
