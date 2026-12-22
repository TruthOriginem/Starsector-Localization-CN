import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.combat.ShipHullSpecAPI;
import com.fs.starfarer.api.combat.ShipVariantAPI;
import com.fs.starfarer.api.impl.campaign.ids.Ranks;
import com.fs.starfarer.campaign.CampaignEngine;
import com.fs.starfarer.campaign.Faction;
import com.fs.starfarer.loading.specs.HullVariantSpec;
import java.awt.Color;
import java.lang.reflect.Field;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;
import java.util.Set;
import org.apache.log4j.BasicConfigurator;
import org.apache.log4j.Level;
import org.apache.log4j.Logger;
import org.json.JSONArray;
import org.json.JSONObject;
import sun.misc.Unsafe;

/**
 * Headless RC9 native readback for default_ranks (4 keys) and 4 variant displayNames.
 *
 * <p>Exercises RC9's real {@code SpecStore}, {@code Faction}, {@code HullVariantSpec},
 * {@code Global.getSettings().getVariant(...)}, and {@code Ranks} ID constants in an
 * isolated process without launching the GUI client or modifying saves.
 */
public final class VerifyRankVariantNative {
    public static final class EngineShell extends CampaignEngine {
        @Override
        public HullVariantSpec getSavedVariant(String id) {
            return null;
        }
    }

    @SuppressWarnings("unchecked")
    private static <T> T proxy(Class<T> iface, InvocationHandler handler) {
        return (T) Proxy.newProxyInstance(
            iface.getClassLoader(),
            new Class<?>[] { iface },
            handler
        );
    }

    private static void setupResourceRoot(Path resourceRoot)
        throws Exception {
        Class<?> resCls = Class.forName("com.fs.util.C");
        Object registry = resCls.getMethod("Object").invoke(null);
        List<?> locs = (List<?>) resCls.getMethod("\u00d400000").invoke(registry);
        locs.clear();
        resCls.getMethod("\u00d500000", String.class)
            .invoke(registry, resourceRoot.toAbsolutePath().toString());

        Class<?> loadingUtils = Class.forName("com.fs.starfarer.loading.LoadingUtils");
        JSONObject settingsJson = (JSONObject) loadingUtils
            .getMethod("o00000", String.class, Set.class)
            .invoke(null, "data/config/settings.json", Set.of());

        Class<?> settingsCls = Class.forName("com.fs.starfarer.settings.StarfarerSettings");
        Field cfgField = settingsCls.getDeclaredField("\u00f6\u00d80000");
        cfgField.setAccessible(true);
        cfgField.set(null, settingsJson);

        Field unsafeField = Unsafe.class.getDeclaredField("theUnsafe");
        unsafeField.setAccessible(true);
        Unsafe unsafe = (Unsafe) unsafeField.get(null);
        Field engineField = CampaignEngine.class.getDeclaredField("instance");
        engineField.setAccessible(true);
        engineField.set(null, unsafe.allocateInstance(EngineShell.class));

        var faction = proxy(com.fs.starfarer.api.campaign.FactionAPI.class, (p, m, a) -> {
            if ("getBaseUIColor".equals(m.getName())) {
                return Color.WHITE;
            }
            throw new AssertionError("Unexpected FactionAPI call: " + m.getName());
        });
        Global.setSector(proxy(com.fs.starfarer.api.campaign.SectorAPI.class, (p, m, a) -> {
            if ("getPlayerFaction".equals(m.getName())) {
                return faction;
            }
            if ("isExtMode".equals(m.getName())) {
                return false;
            }
            throw new AssertionError("Unexpected SectorAPI call: " + m.getName());
        }));

        Class<?> variantStoreCls = Class.forName("com.fs.starfarer.loading.new");
        Method getVariantMethod = variantStoreCls.getMethod("o00000", String.class);
        Class<?> specStoreCls = Class.forName("com.fs.starfarer.loading.SpecStore");
        Class<?> hullModCls = Class.forName("com.fs.starfarer.loading.specs.public");
        Method getSpecMethod = specStoreCls.getMethod("super", Class.class, String.class);

        Global.setSettings(proxy(SettingsAPI.class, (p, m, a) -> {
            String name = m.getName();
            if ("isDevMode".equals(name) || "isInGame".equals(name)) {
                return false;
            }
            if ("isExtMode".equals(name)) {
                return false;
            }
            if ("getCurrentState".equals(name)) {
                return null;
            }
            if ("getVariant".equals(name)) {
                return getVariantMethod.invoke(null, a[0]);
            }
            if ("getHullModSpec".equals(name)) {
                return getSpecMethod.invoke(null, hullModCls, a[0]);
            }
            if ("getBoolean".equals(name)) {
                return settingsJson.optBoolean((String) a[0], false);
            }
            if ("getInt".equals(name)) {
                return settingsJson.getInt((String) a[0]);
            }
            if ("getString".equals(name)) {
                return settingsJson.getString((String) a[0]);
            }
            if ("getFloat".equals(name)) {
                return (float) settingsJson.getDouble((String) a[0]);
            }
            if ("getColor".equals(name)) {
                JSONArray c = settingsJson.optJSONArray((String) a[0]);
                if (c == null) {
                    return Color.WHITE;
                }
                int r = c.getInt(0);
                int g = c.getInt(1);
                int b = c.getInt(2);
                int alpha = c.length() > 3 ? c.getInt(3) : 255;
                return new Color(r, g, b, alpha);
            }
            if ("optFloatFromArray".equals(name)) {
                String key = (String) a[0];
                int idx = (Integer) a[1];
                float def = (Float) a[2];
                JSONArray arr = settingsJson.optJSONArray(key);
                if (arr == null || idx < 0 || idx >= arr.length()) {
                    return def;
                }
                return (float) arr.optDouble(idx, def);
            }
            if ("optIntFromArray".equals(name)) {
                String key = (String) a[0];
                int idx = (Integer) a[1];
                int def = (Integer) a[2];
                JSONArray arr = settingsJson.optJSONArray(key);
                if (arr == null || idx < 0 || idx >= arr.length()) {
                    return def;
                }
                return arr.optInt(idx, def);
            }
            if ("getCodeFor".equals(name)) {
                return "";
            }
            throw new AssertionError("Unexpected SettingsAPI call: " + name);
        }));
    }

    private static List<String> sortedKeys(JSONObject obj) {
        List<String> keys = new ArrayList<>();
        Iterator<?> it = obj.keys();
        while (it.hasNext()) {
            keys.add(String.valueOf(it.next()));
        }
        Collections.sort(keys);
        return keys;
    }

    @SuppressWarnings("unchecked")
    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                "Usage: VerifyRankVariantNative <resourceRoot> <outputJson>"
            );
        }
        BasicConfigurator.configure();
        Logger.getRootLogger().setLevel(Level.ERROR);

        Path resourceRoot = Path.of(args[0]);
        Path outputJson = Path.of(args[1]);

        setupResourceRoot(resourceRoot);

        Class<?> stateCls = Class.forName("com.fs.starfarer.loading.ResourceLoaderState");
        Object rls = stateCls.getConstructor().newInstance();
        Class<?> storeCls = Class.forName("com.fs.starfarer.loading.SpecStore");
        storeCls.getMethod("\u00d200000", stateCls).invoke(null, rls);
        storeCls.getMethod("\u00f400000", stateCls).invoke(null, rls);
        storeCls.getMethod("\u00f500000", stateCls).invoke(null, rls);
        storeCls.getMethod("\u00f8O0000", stateCls).invoke(null, rls);

        Class<?> weapons = Class.forName("com.fs.starfarer.loading.WeaponSpecLoader");
        weapons.getMethod("o00000").invoke(null);
        weapons.getMethod("new").invoke(null);
        Class.forName("com.fs.starfarer.loading.WeaponSpreadsheetLoader")
            .getMethod("\u00d200000").invoke(null);

        Class<?> hull = Class.forName("com.fs.starfarer.loading.ShipHullSpecLoader");
        hull.getMethod("\u00d200000").invoke(null);
        Class.forName("com.fs.starfarer.loading.ShipHullSpreadsheetLoader")
            .getMethod("o00000").invoke(null);
        hull.getMethod("\u00d300000").invoke(null);

        Class.forName("com.fs.starfarer.loading.FighterWingSpreadsheetLoader")
            .getMethod("super").invoke(null);
        storeCls.getMethod("do").invoke(null);
        storeCls.getMethod("\u00d600000", stateCls).invoke(null, rls);
        storeCls.getMethod("void.super", stateCls).invoke(null, rls);

        // Verify Ranks Java constants match expected default_ranks keys.
        if (!"criminal".equals(Ranks.CRIMINAL)
            || !"gammaCore".equals(Ranks.POST_GAMMA_CORE)
            || !"betaCore".equals(Ranks.POST_BETA_CORE)
            || !"alphaCore".equals(Ranks.POST_ALPHA_CORE)
            || !"criminal".equals(Ranks.POST_CRIMINAL)) {
            throw new AssertionError("Ranks constants mismatch");
        }

        Class<?> loadingUtils = Class.forName("com.fs.starfarer.loading.LoadingUtils");
        JSONObject defaultRanksRaw = (JSONObject) loadingUtils
            .getMethod("Object", String.class)
            .invoke(null, "data/world/factions/default_ranks.json");
        List<String> rankKeys = sortedKeys(defaultRanksRaw.getJSONObject("ranks"));
        List<String> postKeys = sortedKeys(defaultRanksRaw.getJSONObject("posts"));

        JSONObject ranksOut = new JSONObject();
        JSONObject postsOut = new JSONObject();
        Faction indep = new Faction("independent");
        for (String key : rankKeys) {
            ranksOut.put(key, indep.getRank(key));
        }
        for (String key : postKeys) {
            postsOut.put(key, indep.getPost(key));
        }

        JSONObject multiFactionOut = new JSONObject();
        for (String fid : List.of(
            "independent",
            "pirates",
            "hegemony",
            "sindrian_diktat",
            "diktat_achilles"
        )) {
            Faction fac = new Faction(fid);
            JSONObject facEntry = new JSONObject();
            facEntry.put("rank.criminal", fac.getRank(Ranks.CRIMINAL));
            facEntry.put("post.criminal", fac.getPost(Ranks.POST_CRIMINAL));
            facEntry.put("post.gammaCore", fac.getPost(Ranks.POST_GAMMA_CORE));
            facEntry.put("post.betaCore", fac.getPost(Ranks.POST_BETA_CORE));
            facEntry.put("post.alphaCore", fac.getPost(Ranks.POST_ALPHA_CORE));
            multiFactionOut.put(fid, facEntry);
        }

        Class<?> variantStoreCls = Class.forName("com.fs.starfarer.loading.new");
        List<String> allVariantIds = new ArrayList<>(
            (List<String>) variantStoreCls.getMethod("o00000").invoke(null)
        );
        Collections.sort(allVariantIds);

        JSONObject variantsOut = new JSONObject();
        for (String vid : allVariantIds) {
            ShipVariantAPI viaSettings = Global.getSettings().getVariant(vid);
            HullVariantSpec viaStore = (HullVariantSpec) variantStoreCls
                .getMethod("o00000", String.class)
                .invoke(null, vid);
            if (viaSettings == null || viaSettings != viaStore) {
                throw new AssertionError("Variant store/settings mismatch: " + vid);
            }
            ShipHullSpecAPI hullSpec = viaSettings.getHullSpec();
            JSONObject v = new JSONObject();
            v.put("displayName", viaSettings.getDisplayName());
            v.put("hullId", hullSpec.getHullId());
            v.put("hullName", hullSpec.getHullName());
            v.put("designation", hullSpec.getDesignation());
            v.put("fullDesignationForShip", viaSettings.getFullDesignationForShip());
            v.put(
                "fullDesignationWithHullName",
                viaSettings.getFullDesignationWithHullName()
            );
            v.put(
                "fullDesignationWithHullNameForShip",
                viaSettings.getFullDesignationWithHullNameForShip()
            );
            v.put("goalVariant", viaSettings.isGoalVariant());
            v.put("numFluxCapacitors", viaSettings.getNumFluxCapacitors());
            v.put("numFluxVents", viaSettings.getNumFluxVents());
            v.put("sortedMods", new JSONArray(viaSettings.getSortedMods()));
            v.put("weaponGroupCount", viaSettings.getWeaponGroups().size());
            List<String> fittedSlots = new ArrayList<>(viaSettings.getFittedWeaponSlots());
            Collections.sort(fittedSlots);
            v.put("fittedWeaponSlots", new JSONArray(fittedSlots));
            variantsOut.put(vid, v);
        }

        Faction hegemony = new Faction("hegemony");
        Set<String> combatSmall = hegemony.getVariantsForRole("combatSmall");
        Set<String> combatMedium = hegemony.getVariantsForRole("combatMedium");
        JSONObject rolesOut = new JSONObject();
        rolesOut.put(
            "hegemony_has_grendel_Assault",
            combatMedium.contains("grendel_Assault")
                || combatSmall.contains("grendel_Assault")
                || hegemony.getVariantsForRole("combatLarge").contains("grendel_Assault")
        );
        rolesOut.put(
            "hegemony_has_grendel_Support",
            combatMedium.contains("grendel_Support")
                || combatSmall.contains("grendel_Support")
                || hegemony.getVariantsForRole("combatLarge").contains("grendel_Support")
        );

        JSONObject root = new JSONObject();
        root.put("ranks", ranksOut);
        root.put("posts", postsOut);
        root.put("multiFaction", multiFactionOut);
        root.put("variants", variantsOut);
        root.put("roles", rolesOut);
        root.put("variantCount", allVariantIds.size());

        Files.writeString(outputJson, root.toString(2), StandardCharsets.UTF_8);
        System.out.println(
            "PASS VerifyRankVariantNative: ranks=" + rankKeys.size()
            + " posts=" + postKeys.size()
            + " variants=" + allVariantIds.size()
        );
    }
}
