import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.FactionAPI;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.plugins.LevelupPlugin;
import com.fs.starfarer.api.ui.LabelAPI;
import com.fs.starfarer.api.util.Misc;
import java.awt.Color;
import java.lang.reflect.Field;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import org.lwjgl.opengl.Pbuffer;
import org.lwjgl.opengl.PixelFormat;

public class PlayerXpBonusMaxMultReplayProbe {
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

    static String repr(String s) {
        if (s == null) return "null";
        return "\"" + s.replace("\\", "\\\\").replace("\"", "\\\"").replace("\n", "\\n") + "\"";
    }

    static void init() throws Exception {
        Class<?> res = Class.forName("com.fs.util.C");
        Object loader = res.getMethod("Object").invoke(null);
        res.getMethod("\u00d500000").invoke(loader);
        res.getMethod("\u00d500000", String.class).invoke(loader, "../starfarer.res/res");
        res.getMethod("\u00d200000").invoke(loader);
        Class.forName("com.fs.starfarer.launcher.ModManager").getMethod("getInstance").invoke(null);
        var st = Class.forName("com.fs.starfarer.settings.StarfarerSettings");
        st.getMethod("\u00f8\u00d40000").invoke(null);
        SettingsAPI settings = (SettingsAPI) st.getMethod("\u00f4O0000").invoke(null);
        Global.setSettings(settings);

        // Register FactionSpec + Faction("neutral"/"player") into CampaignEngine & FactionManager
        Class<?> docCls = Class.forName("com.fs.starfarer.loading.specs.FactionDoctrine");
        Object docObj = docCls.getDeclaredConstructor().newInstance();
        Class<?> jCls = Class.forName("com.fs.starfarer.loading.J");
        Class<?> storeCls = Class.forName("com.fs.starfarer.loading.SpecStore");
        Object jSpec = null;
        for (String fid : List.of("neutral", "player")) {
            Object sp = jCls.getDeclaredConstructor().newInstance();
            jCls.getMethod("setId", String.class).invoke(sp, fid);
            for (Field f : jCls.getDeclaredFields()) {
                if (f.getType().equals(docCls)) {
                    f.setAccessible(true);
                    f.set(sp, docObj);
                }
            }
            jCls.getMethod("setBaseUIColor", Color.class).invoke(sp, new Color(170, 222, 255));
            jCls.getMethod("setDarkUIColor", Color.class).invoke(sp, new Color(30, 80, 110));
            jCls.getMethod("setBrightUIColor", Color.class).invoke(sp, new Color(210, 240, 255));
            jCls.getMethod("setColor", Color.class).invoke(sp, new Color(170, 222, 255));
            storeCls.getMethod("super", Class.class, String.class, Object.class).invoke(null, jCls, fid, sp);
            if ("player".equals(fid)) jSpec = sp;
        }

        Class<?> facCls = Class.forName("com.fs.starfarer.campaign.Faction");
        Object playerFac = facCls.getDeclaredConstructor(String.class).newInstance("player");
        findField(facCls, "spec").set(playerFac, jSpec);

        Class<?> ceCls = Class.forName("com.fs.starfarer.campaign.CampaignEngine");
        Object ce = ceCls.getMethod("getInstance").invoke(null);
        Object fm = ceCls.getMethod("getFactionManager").invoke(ce);
        if (fm == null) {
            Class<?> fmCls = Class.forName("com.fs.starfarer.campaign.FactionManager");
            fm = fmCls.getDeclaredConstructor().newInstance();
            for (Field f : ceCls.getDeclaredFields()) {
                if (f.getType().equals(fmCls)) {
                    f.setAccessible(true);
                    f.set(ce, fm);
                }
            }
        }
        Field facsF = findField(fm.getClass(), "factions");
        @SuppressWarnings("unchecked")
        Map<String, Object> facs = (Map<String, Object>) facsF.get(fm);
        if (facs == null) {
            facs = new HashMap<>();
            facsF.set(fm, facs);
        }
        facs.put("player", playerFac);
        findField(fm.getClass(), "playerFaction").set(fm, playerFac);

        SectorAPI sector = (SectorAPI) Proxy.newProxyInstance(
                SectorAPI.class.getClassLoader(),
                new Class<?>[] {SectorAPI.class},
                (p, m, a) -> {
                    if (m.getDeclaringClass() == Object.class) {
                        if ("toString".equals(m.getName())) return "SectorProxy";
                        if ("hashCode".equals(m.getName())) return System.identityHashCode(p);
                        if ("equals".equals(m.getName())) return p == a[0];
                    }
                    if ("getPlayerFaction".equals(m.getName())) return (FactionAPI) playerFac;
                    if ("isExtMode".equals(m.getName())) return false;
                    return null;
                });
        Global.setSector(sector);

        for (String k : List.of(
                "ui_border1b_e",
                "ui_border1b_e_bot",
                "ui_border1b_e_top",
                "ui_border1b_w",
                "ui_border1b_w_bot",
                "ui_border1b_w_top",
                "scanline11")) {
            String path = settings.getSpriteName("ui", k);
            settings.loadTexture(path);
        }
        var lc = Class.forName("com.fs.starfarer.ui.oO0o");
        var rc = lc.getMethod("getRenderer").getReturnType();
        var register = Class.forName(rc.getPackageName() + ".String").getMethod("o00000", String.class, String.class);
        for (String f : List.of(
                "insignia15LTaa",
                "insignia21LTaa",
                "insignia16LTaa",
                "orbitron12condensed",
                "orbitron20aabold",
                "orbitron24aabold")) {
            String s = "graphics/fonts/" + f + ".fnt";
            if (Files.isRegularFile(Path.of(s))) {
                register.invoke(null, s, s);
            }
        }
        System.out.println("REAL_INIT_OK defaultFont=" + settings.getString("defaultFont")
                + " cjkMode=" + settings.getBoolean("cjkMode")
                + " story=" + repr(Misc.STORY));
    }

    static void setLevelupPlugin(int mult) throws Exception {
        Class<?> storeCls = Class.forName("com.fs.starfarer.loading.scripts.ScriptStore");
        Object repo = null;
        for (Field f : storeCls.getDeclaredFields()) {
            if (f.getType().getName().equals("com.fs.util.container.repo.ObjectRepository")) {
                f.setAccessible(true);
                repo = f.get(null);
                break;
            }
        }
        repo.getClass().getMethod("clear").invoke(repo);
        LevelupPlugin plugin = new LevelupPlugin() {
            @Override public long getXPForLevel(int level) {
                long[] cum = {
                    0, 50000, 120000, 210000, 310000, 610000, 1110000, 1810000,
                    2710000, 3710000, 4910000, 6310000, 7910000, 9710000, 11710000, 15710000
                };
                if (level <= 1) return 0;
                if (level - 1 < cum.length) return cum[level - 1];
                return 15710000L;
            }
            @Override public int getPointsAtLevel(int level) { return 1; }
            @Override public int getMaxLevel() { return 15; }
            @Override public int getStoryPointsPerLevel() { return 4; }
            @Override public int getBonusXPUseMultAtMaxLevel() { return mult; }
        };
        repo.getClass().getMethod("add", Object.class).invoke(repo, plugin);
    }

    static List<String> extractHighlights(String raw, boolean[] mask) {
        List<String> spans = new ArrayList<>();
        if (raw == null || mask == null) return spans;
        int n = Math.min(raw.length(), mask.length);
        int start = -1;
        for (int i = 0; i < n; i++) {
            if (mask[i] && start == -1) start = i;
            if (!mask[i] && start != -1) {
                spans.add(raw.substring(start, i));
                start = -1;
            }
        }
        if (start != -1) spans.add(raw.substring(start, n));
        return spans;
    }

    static void inspectTooltip(
            String tag, int level, long xp, long bonusXp, long deferredBonusXp, int mult) throws Exception {
        setLevelupPlugin(mult);
        Class<?> statsCls = Class.forName("com.fs.starfarer.campaign.CharacterStats");
        Object stats = statsCls.getDeclaredConstructor().newInstance();
        findField(statsCls, "level").setInt(stats, level);
        findField(statsCls, "xp").setLong(stats, xp);
        findField(statsCls, "bonusXp").setLong(stats, bonusXp);
        findField(statsCls, "deferredBonusXp").setLong(stats, deferredBonusXp);

        Class<?> oo0oCls = Class.forName("com.fs.starfarer.coreui.Oo0o");
        Object widget = oo0oCls.getDeclaredConstructor(statsCls, float.class).newInstance(stats, 220f);
        Method createTipM = oo0oCls.getDeclaredMethod("createXPTooltip");
        createTipM.setAccessible(true);
        Object tip = createTipM.invoke(widget);

        Class<?> expCls = Class.forName("com.fs.starfarer.ui.impl.StandardTooltipV2Expandable");
        expCls.getMethod("setShowBorder", boolean.class).invoke(tip, false);
        expCls.getMethod("setShowBackground", boolean.class).invoke(tip, false);
        Method createImpl = tip.getClass().getMethod("createImpl", boolean.class);
        createImpl.setAccessible(true);
        createImpl.invoke(tip, false);

        Object panel = findField(expCls, "panel").get(tip);
        Class<?> zCls = Class.forName("com.fs.starfarer.ui.z");
        Class<?> oO0oCls = Class.forName("com.fs.starfarer.ui.oO0o");
        Class<?> rc = oO0oCls.getMethod("getRenderer").getReturnType();
        Field rawField = findField(rc, "\u00f5o0000");
        Field maskField = findField(rc, "if.new");
        Field hlColorField = findField(rc, "String");

        @SuppressWarnings("unchecked")
        List<Object> children = (List<Object>) zCls.getMethod("getChildrenNonCopy").invoke(panel);
        System.out.println("CASE|" + tag + "|lvl=" + level + "|bonus=" + bonusXp
                + "|def=" + deferredBonusXp + "|mult=" + mult + "|story=" + repr(Misc.STORY));
        int idx = 0;
        for (Object child : children) {
            if (oO0oCls.isInstance(child)) {
                LabelAPI label = (LabelAPI) child;
                label.getClass().getMethod("render", float.class).invoke(label, 1.0f);
                Object r = oO0oCls.getMethod("getRenderer").invoke(child);
                String raw = (String) rawField.get(r);
                String laid = (String) rc.getMethod("int").invoke(r);
                boolean[] mask = (boolean[]) maskField.get(r);
                Color hlColor = (Color) hlColorField.get(r);
                float textW = label.computeTextWidth(laid);
                float boxW = label.getWidth();
                boolean overflow = textW > boxW + 0.5f;
                List<String> spans = extractHighlights(raw, mask);
                System.out.println(String.format(Locale.US,
                        "  L%d|raw=%s|laid=%s|spans=%s|hlColor=%s|textW=%.1f|boxW=%.1f|overflow=%s",
                        idx++, repr(raw), repr(laid), String.join(";;", spans),
                        hlColor == null ? "null" : (hlColor.getRed() + "," + hlColor.getGreen() + "," + hlColor.getBlue()),
                        textW, boxW, overflow));
            }
        }
    }

    public static void main(String[] args) throws Exception {
        String mode = args[0];
        if ("negative".equals(mode)) {
            System.out.println("NEG_UNINIT settings=" + Global.getSettings());
            try {
                Class<?> statsCls = Class.forName("com.fs.starfarer.campaign.CharacterStats");
                Object stats = statsCls.getDeclaredConstructor().newInstance();
                Class.forName("com.fs.starfarer.coreui.Oo0o")
                        .getDeclaredConstructor(statsCls, float.class).newInstance(stats, 220f);
                throw new AssertionError("Unexpectedly succeeded without Settings");
            } catch (Throwable t) {
                Throwable r = t instanceof InvocationTargetException ite ? ite.getCause() : t;
                System.out.println("NEGATIVE_TOOLTIP_UNINITIALIZED: " + r.getClass().getName() + ": " + r.getMessage());
            }
            return;
        }
        Pbuffer pb = new Pbuffer(1000, 650, new PixelFormat(), null, null);
        try {
            pb.makeCurrent();
            init();
            System.out.println("MODE=" + mode);
            inspectTooltip("at_cap_mult0", 15, 12000000L, 250000L, 0L, 0);
            inspectTooltip("at_cap_mult1_skipped", 15, 12000000L, 250000L, 0L, 1);
            inspectTooltip("at_cap_mult2_triples", 15, 12000000L, 100000L, 0L, 2);
            inspectTooltip("at_cap_mult3_vanilla_quad", 15, 12000000L, 250000L, 0L, 3);
            inspectTooltip("at_cap_mult4_5x", 15, 12000000L, 250000L, 0L, 4);
            inspectTooltip("at_cap_mult12_13x", 15, 12000000L, 250000L, 0L, 12);
            inspectTooltip("at_cap_mult99_100x", 15, 12000000L, 250000L, 0L, 99);
            inspectTooltip("below_cap_plural", 5, 350000L, 50000L, 2000000L, 3);
            inspectTooltip("below_cap_singular", 5, 350000L, 0L, 1000000L, 3);
            inspectTooltip("below_cap_mult1_skipped", 5, 350000L, 50000L, 2000000L, 1);

            Field storyF = Misc.class.getField("STORY");
            String saved = Misc.STORY;
            storyF.set(null, "chronicle");
            try {
                inspectTooltip("third_party_story_below_cap", 5, 350000L, 50000L, 2000000L, 3);
                inspectTooltip("third_party_story_at_cap_mult3", 15, 12000000L, 250000L, 0L, 3);
            } finally {
                storyF.set(null, saved);
            }
            System.out.println("PROBE_DONE mode=" + mode);
        } finally {
            pb.destroy();
        }
    }
}
