import java.awt.Color;
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import org.json.JSONArray;
import org.json.JSONObject;
import org.lwjgl.opengl.Pbuffer;
import org.lwjgl.opengl.PixelFormat;

public class SkillTooltip5KeysReplayProbe {
    static void check(boolean ok, String msg) {
        if (!ok) throw new AssertionError(msg);
    }

    static Field field(Class<?> c, String n) throws Exception {
        var f = c.getDeclaredField(n);
        f.setAccessible(true);
        return f;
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
        var settings = st.getMethod("\u00f4O0000").invoke(null);
        Class.forName("com.fs.starfarer.api.Global")
                .getMethod("setSettings", Class.forName("com.fs.starfarer.api.SettingsAPI"))
                .invoke(null, settings);
        Class<?> sectorCls = Class.forName("com.fs.starfarer.api.campaign.SectorAPI");
        Class<?> factionCls = Class.forName("com.fs.starfarer.api.campaign.FactionAPI");
        Object faction = Proxy.newProxyInstance(factionCls.getClassLoader(), new Class<?>[] {factionCls},
                (p, m, args) -> {
                    String n = m.getName();
                    if ("getBaseUIColor".equals(n) || "getColor".equals(n)) return new Color(170, 222, 255);
                    if ("getBrightUIColor".equals(n)) return new Color(210, 240, 255);
                    if ("getDarkUIColor".equals(n)) return new Color(30, 80, 110);
                    return null;
                });
        Object sector = Proxy.newProxyInstance(sectorCls.getClassLoader(), new Class<?>[] {sectorCls},
                (p, m, args) -> "getPlayerFaction".equals(m.getName()) ? faction : null);
        Class.forName("com.fs.starfarer.api.Global").getMethod("setSector", sectorCls).invoke(null, sector);
        Class<?> si = Class.forName("com.fs.starfarer.api.SettingsAPI");
        for (String k : List.of("ui_border1b_e", "ui_border1b_e_bot", "ui_border1b_e_top",
                "ui_border1b_w", "ui_border1b_w_bot", "ui_border1b_w_top", "scanline11")) {
            var path = si.getMethod("getSpriteName", String.class, String.class).invoke(settings, "ui", k);
            si.getMethod("loadTexture", String.class).invoke(settings, path);
        }
        var lc = Class.forName("com.fs.starfarer.ui.oO0o");
        var rc = lc.getMethod("getRenderer").getReturnType();
        var register = Class.forName(rc.getPackageName() + ".String").getMethod("o00000", String.class, String.class);
        for (String f : List.of("insignia15LTaa", "insignia21LTaa", "insignia16LTaa",
                "orbitron12condensed", "orbitron20aabold", "orbitron24aabold")) {
            String s = "graphics/fonts/" + f + ".fnt";
            if (Files.isRegularFile(Path.of(s))) {
                register.invoke(null, s, s);
            }
        }
    }

    static void registerSpecs() throws Exception {
        Class<?> store = Class.forName("com.fs.starfarer.loading.SpecStore");
        Method put = store.getMethod("super", Class.class, String.class, Object.class);

        Class<?> skillCls = Class.forName("com.fs.starfarer.loading.SkillSpec");
        Object aptEffect = skillCls.getDeclaredConstructor(JSONObject.class).newInstance(new JSONObject()
                .put("id", "test_apt_effect")
                .put("name", "TestAptitude")
                .put("description", "Aptitude.")
                .put("governingAptitude", "test_apt")
                .put("effectGroups", new JSONArray()));
        put.invoke(null, skillCls, "test_apt_effect", aptEffect);

        Class<?> aptCls = Class.forName("com.fs.starfarer.loading.o0OO");
        Object apt = aptCls.getDeclaredConstructor().newInstance();
        aptCls.getMethod("o00000", Color.class).invoke(apt, new Color(100, 200, 255));
        aptCls.getMethod("return", String.class).invoke(apt, "test_apt");
        aptCls.getMethod("\u00d200000", String.class).invoke(apt, "test_apt");
        aptCls.getMethod("for", String.class).invoke(apt, "test_apt_effect");
        aptCls.getMethod("o00000", String.class).invoke(apt, "TestAptitude");
        aptCls.getMethod("\u00d800000", String.class).invoke(apt, "TestAptitude");
        put.invoke(null, aptCls, "test_apt", apt);

        Class<?> hmCls = Class.forName("com.fs.starfarer.loading.specs.public");
        Object hmAscii = hmCls.getDeclaredConstructor().newInstance();
        hmCls.getMethod("setId", String.class).invoke(hmAscii, "probe_hm_ascii");
        hmCls.getMethod("setDisplayName", String.class).invoke(hmAscii, "Probe Armor");
        hmCls.getMethod("setShortDesc", String.class).invoke(hmAscii, "Improves ship armor.");
        put.invoke(null, hmCls, "probe_hm_ascii", hmAscii);

        Object hmCn = hmCls.getDeclaredConstructor().newInstance();
        hmCls.getMethod("setId", String.class).invoke(hmCn, "probe_hm_cn");
        hmCls.getMethod("setDisplayName", String.class).invoke(hmCn, "测试装甲");
        hmCls.getMethod("setShortDesc", String.class).invoke(hmCn, "提升舰船装甲。");
        put.invoke(null, hmCls, "probe_hm_cn", hmCn);

        Class<?> abCls = Class.forName("com.fs.starfarer.loading.specs.B");
        Constructor<?> abCtor = abCls.getDeclaredConstructor(String.class, JSONObject.class);
        JSONObject abAsciiJson = new JSONObject()
                .put("name", "Probe Burn")
                .put("icon", "graphics/icons/abilities/transponder.png")
                .put("desc", "Increases max burn.")
                .put("plugin", "com.fs.starfarer.api.impl.campaign.abilities.TransponderAbility");
        put.invoke(null, abCls, "probe_ab_ascii", abCtor.newInstance("probe_ab_ascii", abAsciiJson));

        JSONObject abCnJson = new JSONObject()
                .put("name", "测试推进")
                .put("icon", "graphics/icons/abilities/transponder.png")
                .put("desc", "提升最大航速。")
                .put("plugin", "com.fs.starfarer.api.impl.campaign.abilities.TransponderAbility");
        put.invoke(null, abCls, "probe_ab_cn", abCtor.newInstance("probe_ab_cn", abCnJson));
    }

    static Object makeSkillSpec(String id, boolean permanent, boolean aptitude, JSONArray effectGroups) throws Exception {
        JSONObject json = new JSONObject()
                .put("id", id)
                .put("name", "Skill " + id)
                .put("description", "Probe skill description.")
                .put("governingAptitude", "test_apt")
                .put("compressHullmods", false)
                .put("scope", "PILOTED_SHIP")
                .put("permanent", permanent)
                .put("effectGroups", effectGroups);
        Class<?> skillCls = Class.forName("com.fs.starfarer.loading.SkillSpec");
        Object spec = skillCls.getDeclaredConstructor(JSONObject.class).newInstance(json);
        if (aptitude) {
            skillCls.getMethod("setAptitudeEffect", boolean.class).invoke(spec, true);
        }
        Class.forName("com.fs.starfarer.loading.SpecStore")
                .getMethod("super", Class.class, String.class, Object.class)
                .invoke(null, skillCls, id, spec);
        return spec;
    }

    static JSONObject group(String name, int reqLevel, JSONArray effects) throws Exception {
        JSONObject g = new JSONObject()
                .put("requiredSkillLevel", reqLevel)
                .put("effectBasedOnLevel", false)
                .put("effects", effects);
        if (name != null) g.put("name", name);
        return g;
    }

    static JSONArray dummyEffect() throws Exception {
        return new JSONArray().put(new JSONObject().put("type", "HULLMOD_UNLOCK")
                .put("hullmods", new JSONObject().put("probe_hm_ascii", 1)));
    }

    static List<String> renderSkill(Object spec, int learnedLevel, boolean codexMode) throws Exception {
        Class<?> globalCls = Class.forName("com.fs.starfarer.api.Global");
        globalCls.getField("CODEX_TOOLTIP_MODE").setBoolean(null, codexMode);

        Class<?> statsCls = Class.forName("com.fs.starfarer.campaign.CharacterStats");
        Object stats = statsCls.getDeclaredConstructor().newInstance();
        String skillId = (String) spec.getClass().getMethod("getId").invoke(spec);
        if (learnedLevel > 0) {
            statsCls.getMethod("setSkipRefresh", boolean.class).invoke(stats, true);
            statsCls.getMethod("setSkillLevel", String.class, float.class).invoke(stats, skillId, (float) learnedLevel);
            statsCls.getMethod("setSkipRefresh", boolean.class).invoke(stats, false);
        }

        Class<?> tip3Cls = Class.forName("com.fs.starfarer.ui.impl.StandardTooltipV2$3");
        Constructor<?> ctor = tip3Cls.getDeclaredConstructors()[0];
        ctor.setAccessible(true);
        Object tip = ctor.newInstance(425f, false, false, spec, null, 0, stats, false, false, 425f, 30f);

        Class<?> expCls = Class.forName("com.fs.starfarer.ui.impl.StandardTooltipV2Expandable");
        expCls.getMethod("setShowBorder", boolean.class).invoke(tip, false);
        expCls.getMethod("setShowBackground", boolean.class).invoke(tip, false);
        Method createImpl = tip3Cls.getMethod("createImpl", boolean.class);
        createImpl.setAccessible(true);
        createImpl.invoke(tip, false);

        Field panelField = expCls.getDeclaredField("panel");
        panelField.setAccessible(true);
        Object panel = panelField.get(tip);
        return collectLabels(panel);
    }

    static List<String> collectLabels(Object panel) throws Exception {
        Class<?> zCls = Class.forName("com.fs.starfarer.ui.z");
        Class<?> oO0oCls = Class.forName("com.fs.starfarer.ui.oO0o");
        Class<?> rc = oO0oCls.getMethod("getRenderer").getReturnType();
        Field rawField = field(rc, "\u00f5o0000");
        List<String> out = new ArrayList<>();
        @SuppressWarnings("unchecked")
        List<Object> children = (List<Object>) zCls.getMethod("getChildrenNonCopy").invoke(panel);
        for (Object child : children) {
            if (oO0oCls.isInstance(child)) {
                String text = (String) oO0oCls.getMethod("getText").invoke(child);
                if (text == null || text.isEmpty()) {
                    Object renderer = oO0oCls.getMethod("getRenderer").invoke(child);
                    text = String.valueOf(rawField.get(renderer));
                }
                Color color = (Color) oO0oCls.getMethod("getColor").invoke(child);
                out.add("LABEL|" + text + "|rgba=" + color.getRed() + "," + color.getGreen()
                        + "," + color.getBlue() + "," + color.getAlpha());
            } else if (zCls.isInstance(child)) {
                List<String> nested = collectLabels(child);
                if (!nested.isEmpty()) {
                    out.add("ROW[" + String.join(" ; ", nested) + "]");
                }
            }
        }
        return out;
    }

    public static void main(String[] args) throws Exception {
        String mode = args[0];
        Pbuffer pb = new Pbuffer(1000, 650, new PixelFormat(), null, null);
        try {
            pb.makeCurrent();
            init();
            registerSpecs();

            Color storyColor = (Color) Class.forName("com.fs.starfarer.api.util.Misc")
                    .getMethod("getStoryOptionColor").invoke(null);
            String storyRgb = storyColor.getRed() + "," + storyColor.getGreen() + "," + storyColor.getBlue();

            JSONArray groups = new JSONArray()
                    .put(group(null, 1, new JSONArray().put(new JSONObject().put("type", "HULLMOD_UNLOCK")
                            .put("hullmods", new JSONObject().put("probe_hm_ascii", 1)))))
                    .put(group("Level 1", 1, new JSONArray().put(new JSONObject().put("type", "HULLMOD_UNLOCK")
                            .put("hullmods", new JSONObject().put("probe_hm_cn", 1)))))
                    .put(group("Level 2", 2, new JSONArray().put(new JSONObject().put("type", "ABILITY_UNLOCK")
                            .put("abilities", new JSONArray().put("probe_ab_ascii")))))
                    .put(group("Mastery", 3, new JSONArray().put(new JSONObject().put("type", "ABILITY_UNLOCK")
                            .put("abilities", new JSONArray().put("probe_ab_cn")))))
                    .put(group("等级 1", 1, dummyEffect()))
                    .put(group("Elite", 2, dummyEffect()))
                    .put(group("精英", 2, dummyEffect()))
                    .put(group("Overdrive", 1, dummyEffect()))
                    .put(group("Level X", 1, dummyEffect()))
                    .put(group("Mastery II", 2, dummyEffect()));

            Object spec = makeSkillSpec("probe_skill_main", false, false, groups);

            for (boolean codex : new boolean[] {false, true}) {
                List<String> lines = renderSkill(spec, 1, codex);
                System.out.println("MODE=" + mode + "|CODEX=" + codex + "|STORY_RGB=" + storyRgb);
                for (String l : lines) System.out.println("  " + l);

                String expL1 = "release".equals(mode) ? "等级 1" : "Level 1";
                String expL2 = "release".equals(mode) ? "等级 2" : "Level 2";
                String expMas = "release".equals(mode) ? "精通" : "Mastery";

                String joined = String.join("\n", lines);
                check(joined.contains("LABEL|" + expL1 + "|rgba=" + storyRgb + ",255"), "missing L1 " + expL1);
                check(joined.contains("LABEL|" + expL2 + "|rgba=" + storyRgb + ",155"), "missing L2 " + expL2);
                check(joined.contains("LABEL|" + expMas + "|rgba=" + storyRgb + ",155"), "missing Mastery " + expMas);
                check(joined.contains("LABEL|等级 1|rgba=" + storyRgb + ",255"), "custom localized 等级 1 drifted");
                check(joined.contains("LABEL|Elite|rgba=" + storyRgb + ",155"), "custom Elite drifted");
                check(joined.contains("LABEL|精英|rgba=" + storyRgb + ",155"), "custom 精英 drifted");
                check(joined.contains("LABEL|Overdrive|rgba=" + storyRgb + ",255"), "custom Overdrive drifted");
                check(joined.contains("LABEL|Level X|rgba=" + storyRgb + ",255"), "custom Level X drifted");
                check(joined.contains("LABEL|Mastery II|rgba=" + storyRgb + ",155"), "custom Mastery II drifted");

                check(joined.contains("LABEL|船体插件：|") && joined.contains("LABEL|- improves ship armor|"),
                        "hullmod ASCII period trim failed");
                check(joined.contains("LABEL|- 提升舰船装甲。|"), "hullmod Chinese period must stay");
                check(joined.contains("LABEL|能力：|") && joined.contains("LABEL| - increases max burn|"),
                        "ability ASCII period trim failed");
                check(joined.contains("LABEL| - 提升最大航速。|"), "ability Chinese period must stay");
                check(joined.contains("LABEL|影响： "), "expected ordinary scope label");
            }

            // Separate skill for mismatched "Level 2" with reqLevel=1 (must take NEQ custom branch and stay "Level 2")
            Object mismatchSpec = makeSkillSpec("probe_skill_mismatch", false, false,
                    new JSONArray().put(group("Level 2", 1, dummyEffect())));
            for (boolean codex : new boolean[] {false, true}) {
                List<String> lines = renderSkill(mismatchSpec, 1, codex);
                String joined = String.join("\n", lines);
                check(joined.contains("LABEL|Level 2|rgba=" + storyRgb + ",255"),
                        "mismatched Level 2 must stay custom in codex=" + codex);
            }

            // Permanent skill & Aptitude skill (tests #004741-#004743 + Level 3 / Mastery + category)
            JSONArray aptGroups = new JSONArray()
                    .put(group("Level 3", 3, dummyEffect()))
                    .put(group("Mastery", 3, dummyEffect()));
            Object aptSpec = makeSkillSpec("probe_skill_apt", true, true, aptGroups);
            for (boolean codex : new boolean[] {false, true}) {
                List<String> lines = renderSkill(aptSpec, 3, codex);
                String joined = String.join("\n", lines);
                String expL3 = "release".equals(mode) ? "等级 3" : "Level 3";
                String expMas = "release".equals(mode) ? "精通" : "Mastery";
                check(joined.contains("LABEL|" + expL3 + "|rgba=" + storyRgb + ",255"), "apt L3 mismatch");
                check(joined.contains("LABEL|" + expMas + "|rgba=" + storyRgb + ",255"), "apt Mastery mismatch");
            }

            System.out.println("PASS_REAL_JRE_REPLAY mode=" + mode);
        } finally {
            pb.destroy();
        }
    }
}
