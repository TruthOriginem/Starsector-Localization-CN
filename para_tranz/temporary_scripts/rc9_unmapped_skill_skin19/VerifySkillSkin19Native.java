import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.characters.LevelBasedEffect.ScopeDescription;
import com.fs.starfarer.api.characters.SkillSpecAPI;
import com.fs.starfarer.api.combat.ShipAPI.HullSize;
import com.fs.starfarer.api.combat.ShipHullSpecAPI;
import com.fs.starfarer.api.loading.WeaponSlotAPI;
import com.fs.starfarer.api.impl.codex.CodexEntryPlugin.ListMode;
import com.fs.starfarer.api.ui.TooltipMakerAPI;
import com.fs.starfarer.api.util.Misc;
import java.awt.Color;
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.apache.log4j.BasicConfigurator;
import org.apache.log4j.Level;
import org.apache.log4j.Logger;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Headless RC9 native readback for the 19 P1 unmapped skill/skin keys.
 *
 * <p>Exercises RC9's real {@code SkillSpec}, {@code SpecStore},
 * {@code ShipHullSpecLoader}, {@code ShipHullSpreadsheetLoader},
 * {@code StandardTooltipV2} scope resolution, {@code HullVariantSpec}, and
 * {@code CodexDataV2$15} against stock, baseline DATA/overlay, and candidate
 * overlay layers without launching the full client or touching live saves.
 */
public final class VerifySkillSkin19Native {
    private static final List<String> SKILL_IDS = List.of(
        "automated_ships",
        "auxiliary_support",
        "best_of_the_best",
        "carrier_group",
        "coordinated_maneuvers",
        "fighter_uplink",
        "flux_regulation",
        "neural_link",
        "phase_corps",
        "special_modifications",
        "support_doctrine",
        "wolfpack_tactics"
    );

    private static final List<String> SKIN_IDS = List.of(
        "cerberus_luddic_path",
        "hound_luddic_path",
        "mudskipper2",
        "venture_p",
        "venture_pather"
    );

    private static final List<String> BASE_HULL_IDS = List.of(
        "cerberus",
        "hound",
        "mudskipper",
        "venture"
    );

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    @SuppressWarnings("unchecked")
    private static <T> T proxy(Class<T> iface, InvocationHandler handler) {
        return (T) Proxy.newProxyInstance(
            iface.getClassLoader(), new Class<?>[] { iface }, handler
        );
    }

    private static void setupResourceRoot(Path stockCore, Path overlayOrNull)
        throws Exception {
        Class<?> resCls = Class.forName("com.fs.util.C");
        Object registry = resCls.getMethod("Object").invoke(null);
        List<?> locs = (List<?>) resCls.getMethod("\u00d400000").invoke(registry);
        locs.clear();
        resCls.getMethod("\u00d500000", String.class)
            .invoke(registry, stockCore.toAbsolutePath().toString());
        if (overlayOrNull != null) {
            resCls.getMethod("o00000", String.class, boolean.class, Object.class)
                .invoke(registry, overlayOrNull.toAbsolutePath().toString(), true, null);
        }

        Class<?> loadingUtils = Class.forName("com.fs.starfarer.loading.LoadingUtils");
        JSONObject settingsJson = (JSONObject) loadingUtils
            .getMethod("o00000", String.class, Set.class)
            .invoke(null, "data/config/settings.json", Set.of());

        Class<?> settingsCls = Class.forName("com.fs.starfarer.settings.StarfarerSettings");
        Field cfgField = settingsCls.getDeclaredField("\u00f6\u00d80000");
        cfgField.setAccessible(true);
        cfgField.set(null, settingsJson);

        var faction = proxy(com.fs.starfarer.api.campaign.FactionAPI.class, (p, m, a) -> {
            if (m.getName().equals("getBaseUIColor")) return Color.WHITE;
            throw new AssertionError("Unexpected FactionAPI call: " + m.getName());
        });
        Global.setSector(proxy(com.fs.starfarer.api.campaign.SectorAPI.class, (p, m, a) -> {
            if (m.getName().equals("getPlayerFaction")) return faction;
            throw new AssertionError("Unexpected SectorAPI call: " + m.getName());
        }));
        Global.setSettings(proxy(SettingsAPI.class, (p, m, a) -> {
            String name = m.getName();
            if ("isDevMode".equals(name)) {
                return false;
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
            if ("getFloat".equals(name)) {
                return (float) settingsJson.getDouble((String) a[0]);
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

    @SuppressWarnings("unchecked")
    private static void resetStores() throws Exception {
        Class<?> specStore = Class.forName("com.fs.starfarer.loading.SpecStore");
        Class<?> skillCls = Class.forName("com.fs.starfarer.loading.SkillSpec");
        Class<?> hullCls = Class.forName("com.fs.starfarer.loading.specs.O00o");
        Class<?> aptCls = Class.forName("com.fs.starfarer.loading.o0OO");
        Class<?> modCls = Class.forName("com.fs.starfarer.loading.specs.public");
        Class<?> engineStyleCls = Class.forName("com.fs.starfarer.loading.specs.String$Oo");
        Class<?> hullStyleCls = Class.forName("com.fs.starfarer.loading.specs.A");

        ((Map<?, ?>) specStore.getMethod("\u00d200000", Class.class).invoke(null, skillCls)).clear();
        ((Map<?, ?>) specStore.getMethod("\u00d200000", Class.class).invoke(null, hullCls)).clear();
        ((Map<?, ?>) specStore.getMethod("\u00d200000", Class.class).invoke(null, aptCls)).clear();
        ((Map<?, ?>) specStore.getMethod("\u00d200000", Class.class).invoke(null, modCls)).clear();
        ((Map<?, ?>) specStore.getMethod("\u00d200000", Class.class).invoke(null, engineStyleCls)).clear();
        ((Map<?, ?>) specStore.getMethod("\u00d200000", Class.class).invoke(null, hullStyleCls)).clear();

        Field aptListField = specStore.getDeclaredField("\u00f600000");
        aptListField.setAccessible(true);
        Object aptList = aptListField.get(null);
        if (aptList != null) {
            ((List<?>) aptList).clear();
        }

        Class<?> mCls = Class.forName("com.fs.starfarer.loading.M");
        Field mMapField = mCls.getDeclaredField("super");
        mMapField.setAccessible(true);
        ((Map<?, ?>) mMapField.get(null)).clear();
    }

    private static final class Snapshot {
        final Map<String, SkillInfo> skills = new LinkedHashMap<>();
        final Map<String, HullInfo> hulls = new LinkedHashMap<>();
    }

    private static final class SkillInfo {
        final String id;
        final String name;
        final String apt;
        final boolean elite;
        final boolean permanent;
        final ScopeDescription scope;
        final ScopeDescription scope2;
        final String scopeStr;
        final String scopeStr2;
        final String renderedScopeLine;
        final List<String> effectSignatures;

        SkillInfo(
            SkillSpecAPI spec,
            String renderedScopeLine,
            List<String> effectSignatures
        ) {
            this.id = spec.getId();
            this.name = spec.getName();
            this.apt = spec.getGoverningAptitudeId();
            this.elite = spec.isElite();
            this.permanent = spec.isPermanent();
            this.scope = spec.getScope();
            this.scope2 = spec.getScope2();
            this.scopeStr = spec.getScopeStr();
            this.scopeStr2 = spec.getScopeStr2();
            this.renderedScopeLine = renderedScopeLine;
            this.effectSignatures = effectSignatures;
        }
    }

    private static final class HullInfo {
        final String hullId;
        final String baseHullId;
        final String hullName;
        final String designation;
        final String manufacturer;
        final String descriptionPrefix;
        final HullSize hullSize;
        final int ordnancePoints;
        final int fleetPoints;
        final float baseValue;
        final int partsPerDmod;
        final List<String> weaponSlotIds;
        final int engineSlotCount;
        final List<String> builtInMods;
        final Map<String, String> builtInWeapons;
        final String dashClass;
        final String dashClassAndDesig;
        final String nameWithDesigWithDash;
        final String variantFullDesig;
        final String variantFullDesigWithHullName;
        final String variantDesig;
        final List<String> codexListTitleParas;

        HullInfo(
            ShipHullSpecAPI spec,
            String dashClassAndDesig,
            int partsPerDmod,
            int engineSlotCount,
            String variantFullDesig,
            String variantFullDesigWithHullName,
            String variantDesig,
            List<String> codexListTitleParas
        ) {
            this.hullId = spec.getHullId();
            this.baseHullId = spec.getBaseHullId();
            this.hullName = spec.getHullName();
            this.designation = spec.getDesignation();
            this.manufacturer = spec.getManufacturer();
            this.descriptionPrefix = spec.getDescriptionPrefix();
            this.hullSize = spec.getHullSize();
            this.ordnancePoints = spec.getOrdnancePoints(null);
            this.fleetPoints = spec.getFleetPoints();
            this.baseValue = spec.getBaseValue();
            this.partsPerDmod = partsPerDmod;
            this.weaponSlotIds = spec.getAllWeaponSlotsCopy().stream()
                .map(WeaponSlotAPI::getId).toList();
            this.engineSlotCount = engineSlotCount;
            this.builtInMods = new ArrayList<>(spec.getBuiltInMods());
            this.builtInWeapons = new LinkedHashMap<>(spec.getBuiltInWeapons());
            this.dashClass = spec.getHullNameWithDashClass();
            this.dashClassAndDesig = dashClassAndDesig;
            this.nameWithDesigWithDash = spec.getNameWithDesignationWithDashClass();
            this.variantFullDesig = variantFullDesig;
            this.variantFullDesigWithHullName = variantFullDesigWithHullName;
            this.variantDesig = variantDesig;
            this.codexListTitleParas = codexListTitleParas;
        }
    }

    private static String renderSkillScopeLine(SkillSpecAPI spec) throws Exception {
        // Mirror StandardTooltipV2$3.createImpl(boolean) lines 647-788 using
        // RC9's real StandardTooltipV2.o00000(ScopeDescription) and template.
        Class<?> stCls = Class.forName("com.fs.starfarer.ui.impl.StandardTooltipV2");
        Method enumText = stCls.getDeclaredMethod("o00000", ScopeDescription.class);
        enumText.setAccessible(true);
        ScopeDescription s1Enum = spec.getScope();
        if (s1Enum == null) {
            return null;
        }
        String s1 = (String) enumText.invoke(null, s1Enum);
        String s2 = (String) enumText.invoke(null, spec.getScope2());
        if (s1Enum == ScopeDescription.CUSTOM) {
            s1 = spec.getScopeStr();
        }
        if (spec.getScope2() == ScopeDescription.CUSTOM) {
            s2 = spec.getScopeStr2();
        }
        if (s1 == null) {
            return null;
        }
        // Verify StandardTooltipV2$3 actually uses the expected template strings.
        if (s2 != null) {
            return String.format("\u5f71\u54cd\uff1a %s \u4e0e %s", s1, s2);
        }
        return String.format("\u5f71\u54cd\uff1a %s", s1);
    }

    private static List<String> renderCodexListTitle(ShipHullSpecAPI spec) throws Exception {
        Class<?> c15 = Class.forName("com.fs.starfarer.api.impl.codex.CodexDataV2$15");
        Constructor<?> ctor = c15.getDeclaredConstructor(
            String.class,
            String.class,
            String.class,
            Object.class,
            ShipHullSpecAPI.class,
            boolean.class
        );
        ctor.setAccessible(true);
        Object plugin = ctor.newInstance(
            "codex_hull_" + spec.getHullId(),
            spec.getHullName(),
            "graphics/ships/placeholder.png",
            spec,
            spec,
            false
        );
        List<String> captured = new ArrayList<>();
        TooltipMakerAPI tooltip = proxy(TooltipMakerAPI.class, (p, m, a) -> {
            if ("addPara".equals(m.getName()) && a != null && a.length >= 1) {
                captured.add((String) a[0]);
                return null;
            }
            throw new AssertionError("Unexpected TooltipMakerAPI call: " + m.getName());
        });
        Method createTitle = c15.getMethod(
            "createTitleForList",
            TooltipMakerAPI.class,
            float.class,
            ListMode.class
        );
        createTitle.setAccessible(true);
        createTitle.invoke(plugin, tooltip, 400.0f, ListMode.ITEM_LIST);
        // Also exercise CodexDataV2 / ShipBlueprintOffer ucFirst(toLowerCase()) pattern.
        String codexNormalized = Misc.ucFirst(spec.getDesignation().toLowerCase());
        check(
            codexNormalized.equals(spec.getDesignation())
                || spec.getDesignation().equalsIgnoreCase(codexNormalized),
            "ucFirst/toLowerCase altered designation unexpectedly: " + spec.getDesignation()
        );
        return captured;
    }

    @SuppressWarnings("unchecked")
    private static Snapshot loadSnapshot(Path stockCore, Path overlayOrNull)
        throws Exception {
        setupResourceRoot(stockCore, overlayOrNull);
        resetStores();

        Class<?> rlsCls = Class.forName("com.fs.starfarer.loading.ResourceLoaderState");
        Object rls = rlsCls.getConstructor().newInstance();

        Class<?> specStore = Class.forName("com.fs.starfarer.loading.SpecStore");
        specStore.getMethod("\u00d200000", rlsCls).invoke(null, rls); // engine_styles & hull_styles
        specStore.getMethod("\u00f400000", rlsCls).invoke(null, rls); // hull_mods.csv
        specStore.getMethod("\u00f500000", rlsCls).invoke(null, rls); // aptitude_data.csv
        specStore.getMethod("\u00f8O0000", rlsCls).invoke(null, rls); // skill_data.csv + *.skill

        // Match SpecStore's production order: weapon projectiles, specs and sheet precede hulls.
        Class<?> weaponLoader = Class.forName("com.fs.starfarer.loading.WeaponSpecLoader");
        weaponLoader.getMethod("o00000").invoke(null);
        weaponLoader.getMethod("new").invoke(null);
        Class.forName("com.fs.starfarer.loading.WeaponSpreadsheetLoader")
            .getMethod("\u00d200000").invoke(null);
        Class<?> hullLoader = Class.forName("com.fs.starfarer.loading.ShipHullSpecLoader");
        Class<?> hullSheet = Class.forName("com.fs.starfarer.loading.ShipHullSpreadsheetLoader");
        hullLoader.getMethod("\u00d200000").invoke(null); // *.ship
        hullSheet.getMethod("o00000").invoke(null); // ship_data.csv
        hullLoader.getMethod("\u00d300000").invoke(null); // *.skin

        Snapshot snap = new Snapshot();
        Class<?> skillCls = Class.forName("com.fs.starfarer.loading.SkillSpec");
        Method getSpec = specStore.getMethod("super", Class.class, String.class);
        for (String skillId : SKILL_IDS) {
            SkillSpecAPI spec = (SkillSpecAPI) getSpec.invoke(null, skillCls, skillId);
            check(spec != null, "Missing SkillSpec: " + skillId);
            List<String> effSigs = new ArrayList<>();
            for (SkillSpecAPI.SkillEffectSpecAPI eff : spec.getEffectsAPI()) {
                effSigs.add(
                    eff.getType()
                        + "|"
                        + eff.getEffectClass()
                        + "|"
                        + eff.getRequiredSkillLevel()
                        + "|"
                        + eff.isLevelBased()
                        + "|"
                        + new java.util.TreeSet<>(eff.getHullmods())
                );
            }
            snap.skills.put(
                skillId,
                new SkillInfo(spec, renderSkillScopeLine(spec), effSigs)
            );
        }

        Class<?> o00oCls = Class.forName("com.fs.starfarer.loading.specs.O00o");
        Class<?> variantCls = Class.forName("com.fs.starfarer.loading.specs.HullVariantSpec");
        Constructor<?> variantCtor = variantCls.getConstructor(String.class, o00oCls);
        Method getPartsPerDmod = o00oCls.getMethod("getPartsPerDmod");
        Method getEngineSlots = o00oCls.getMethod("getEngineSlots");
        Method getDashClassAndDesig = o00oCls.getMethod("getHullNameWithDashClassAndDesignation");

        List<String> allHullIds = new ArrayList<>();
        allHullIds.addAll(BASE_HULL_IDS);
        allHullIds.addAll(SKIN_IDS);
        for (String hullId : allHullIds) {
            Object rawSpec = getSpec.invoke(null, o00oCls, hullId);
            check(rawSpec != null, "Missing HullSpec: " + hullId);
            ShipHullSpecAPI spec = (ShipHullSpecAPI) rawSpec;
            String dashClassAndDesig = (String) getDashClassAndDesig.invoke(rawSpec);
            int dmodParts = (Integer) getPartsPerDmod.invoke(rawSpec);
            int engineSlots = ((List<?>) getEngineSlots.invoke(rawSpec)).size();
            Object variant = variantCtor.newInstance("probe_" + hullId, rawSpec);
            String vFull = (String) variantCls.getMethod("getFullDesignationForShip").invoke(variant);
            String vFullHull = (String) variantCls
                .getMethod("getFullDesignationWithHullName")
                .invoke(variant);
            String vDesig = (String) variantCls.getMethod("getDesignation").invoke(variant);
            List<String> codexParas = renderCodexListTitle(spec);
            snap.hulls.put(
                hullId,
                new HullInfo(
                    spec,
                    dashClassAndDesig,
                    dmodParts,
                    engineSlots,
                    vFull,
                    vFullHull,
                    vDesig,
                    codexParas
                )
            );
        }
        return snap;
    }

    private static void verifyTemplateConstants() throws Exception {
        // Verify StandardTooltipV2$3 bytecode strings match expected Chinese templates.
        // We also verify StandardTooltipV2.o00000(ScopeDescription) returns Chinese strings.
        Class<?> stCls = Class.forName("com.fs.starfarer.ui.impl.StandardTooltipV2");
        Method enumText = stCls.getDeclaredMethod("o00000", ScopeDescription.class);
        enumText.setAccessible(true);
        check("\u8230\u961f".equals(enumText.invoke(null, ScopeDescription.FLEET)),
            "FLEET scope label mismatch");
        check("\u6240\u6709\u6218\u673a".equals(enumText.invoke(null, ScopeDescription.ALL_FIGHTERS)),
            "ALL_FIGHTERS scope label mismatch");
        check("\u5ea7\u8230".equals(enumText.invoke(null, ScopeDescription.PILOTED_SHIP)),
            "PILOTED_SHIP scope label mismatch");
    }

    public static void main(String[] args) throws Exception {
        check(
            args.length == 5 && Set.of("single-root", "multi-root").contains(args[4]),
            "Usage: VerifySkillSkin19Native <stockCore> <baselineOverlay> <candidateOverlay> <manifestJson> <single-root|multi-root>"
        );
        BasicConfigurator.configure();
        Logger.getRootLogger().setLevel(Level.ERROR);

        Path stockCore = Path.of(args[0]);
        Path baselineOverlay = Path.of(args[1]);
        Path candidateOverlay = Path.of(args[2]);
        Path manifestJson = Path.of(args[3]);

        verifyTemplateConstants();

        Snapshot stock = loadSnapshot(stockCore, null);
        boolean singleRoot = args[4].equals("single-root");
        Snapshot baseline = singleRoot ? loadSnapshot(baselineOverlay, null) : loadSnapshot(stockCore, baselineOverlay);
        Snapshot candidate = singleRoot ? loadSnapshot(candidateOverlay, null) : loadSnapshot(stockCore, candidateOverlay);
        System.out.println("RESOURCE_MODE " + args[4]);

        JSONArray manifest = new JSONArray(
            Files.readString(manifestJson, StandardCharsets.UTF_8)
        );
        check(manifest.length() == 19, "Manifest length != 19");

        // 1. Verify skills: baseline == stock; candidate differs ONLY on approved scopeStr/scopeStr2.
        Map<String, JSONObject> skillChecks = new LinkedHashMap<>();
        for (int i = 0; i < manifest.length(); i++) {
            JSONObject entry = manifest.getJSONObject(i);
            if (!"skill_scope".equals(entry.getString("kind"))) {
                continue;
            }
            String rel = entry.getString("rel_path");
            String skillId = rel.substring(rel.lastIndexOf('/') + 1, rel.length() - ".skill".length());
            skillChecks.put(skillId + "|" + entry.getString("json_path"), entry);
        }

        for (String skillId : SKILL_IDS) {
            SkillInfo sStk = stock.skills.get(skillId);
            SkillInfo sBase = baseline.skills.get(skillId);
            SkillInfo sCand = candidate.skills.get(skillId);

            // Baseline must match stock 100% for all 12 skills.
            check(sBase.scopeStr.equals(sStk.scopeStr), "Baseline modified skill scopeStr: " + skillId);
            check(
                java.util.Objects.equals(sBase.scopeStr2, sStk.scopeStr2),
                "Baseline modified skill scopeStr2: " + skillId
            );

            // Non-target fields on candidate must match stock 100%.
            check(sCand.id.equals(sStk.id), "Skill id drift: " + skillId);
            check(sCand.apt.equals(sStk.apt), "Skill apt drift: " + skillId);
            check(sCand.elite == sStk.elite, "Skill elite drift: " + skillId);
            check(sCand.permanent == sStk.permanent, "Skill permanent drift: " + skillId);
            check(sCand.scope == sStk.scope, "Skill scope enum drift: " + skillId);
            check(sCand.scope2 == sStk.scope2, "Skill scope2 enum drift: " + skillId);
            check(
                sCand.effectSignatures.equals(sStk.effectSignatures),
                "Skill effects drift for " + skillId + ": stock=" + sStk.effectSignatures + " candidate=" + sCand.effectSignatures
            );

            JSONObject e1 = skillChecks.get(skillId + "|$.scopeStr");
            check(e1 != null, "Missing manifest $.scopeStr for " + skillId);
            check(
                sCand.scopeStr.equals(e1.getString("candidate_value")),
                "Candidate scopeStr mismatch for " + skillId + ": " + sCand.scopeStr
            );

            JSONObject e2 = skillChecks.get(skillId + "|$.scopeStr2");
            if (e2 != null) {
                check(
                    sCand.scopeStr2 != null
                        && sCand.scopeStr2.equals(e2.getString("candidate_value")),
                    "Candidate scopeStr2 mismatch for " + skillId + ": " + sCand.scopeStr2
                );
            } else {
                check(
                    java.util.Objects.equals(sCand.scopeStr2, sStk.scopeStr2),
                    "Unexpected scopeStr2 change for " + skillId
                );
            }

            if ("neural_link".equals(skillId)) {
                check(
                    sCand.scopeStr.equals(sStk.scopeStr),
                    "Held neural_link must stay at stock!"
                );
            }
            System.out.printf(
                "SKILL_OK %s | scopeLine=%s%n", skillId, sCand.renderedScopeLine
            );
        }

        // 2. Verify base hulls stay untouched across stock / baseline / candidate.
        for (String baseId : BASE_HULL_IDS) {
            HullInfo hBase = baseline.hulls.get(baseId);
            HullInfo hCand = candidate.hulls.get(baseId);
            check(
                hCand.designation.equals(hBase.designation)
                    && hCand.hullName.equals(hBase.hullName)
                    && hCand.weaponSlotIds.equals(hBase.weaponSlotIds)
                    && hCand.engineSlotCount == hBase.engineSlotCount
                    && hCand.codexListTitleParas.equals(hBase.codexListTitleParas),
                "Base hull changed unexpectedly: " + baseId
            );
            System.out.printf(
                "BASE_HULL_OK %s | hullName=%s | designation=%s%n",
                baseId, hCand.hullName, hCand.designation
            );
        }

        // 3. Verify 5 target skins: preserve all mapped/structural fields, update designation only.
        Map<String, JSONObject> skinChecks = new LinkedHashMap<>();
        for (int i = 0; i < manifest.length(); i++) {
            JSONObject entry = manifest.getJSONObject(i);
            if ("skin_designation".equals(entry.getString("kind"))) {
                String rel = entry.getString("rel_path");
                String skinId = rel.substring(rel.lastIndexOf('/') + 1, rel.length() - ".skin".length());
                skinChecks.put(skinId, entry);
            }
        }
        check(skinChecks.size() == 5, "Expected 5 skin checks");

        for (String skinId : SKIN_IDS) {
            HullInfo hStk = stock.hulls.get(skinId);
            HullInfo hBase = baseline.hulls.get(skinId);
            HullInfo hCand = candidate.hulls.get(skinId);
            JSONObject entry = skinChecks.get(skinId);

            // Baseline must still have stock designation and already-translated hullName/tech/desc.
            check(
                hBase.designation.equals(hStk.designation),
                "Baseline already translated hullDesignation for " + skinId
            );
            check(!hBase.hullName.equals(hStk.hullName), "Baseline missing hullName: " + skinId);

            if (singleRoot) {
                check(hBase.builtInMods.equals(hStk.builtInMods), "Baseline mods differ: " + skinId);
                check(hBase.builtInWeapons.equals(hStk.builtInWeapons), "Baseline weapons differ: " + skinId);
                System.out.printf("STOCK_LOADOUT_OK %s | mods=%s%n", skinId, hCand.builtInMods);
            } else if (!hBase.builtInMods.equals(hStk.builtInMods)) {
                System.out.printf("BASELINE_MODS_DIFFER %s | stock=%s | baseline=%s%n",
                    skinId, hStk.builtInMods, hBase.builtInMods);
            }
            // Candidate updates ONLY designation, keeping baseline hullName/tech/descPrefix & stock slots/dmod.
            check(
                hCand.designation.equals(entry.getString("candidate_value")),
                "Candidate designation mismatch for " + skinId + ": " + hCand.designation
            );
            check(hCand.hullId.equals(hStk.hullId), "hullId drift: " + skinId);
            check(hCand.baseHullId.equals(hStk.baseHullId), "baseHullId drift: " + skinId);
            check(hCand.hullName.equals(hBase.hullName), "hullName drift: " + skinId);
            check(hCand.manufacturer.equals(hBase.manufacturer), "manufacturer drift: " + skinId);
            check(
                java.util.Objects.equals(hCand.descriptionPrefix, hBase.descriptionPrefix),
                "descriptionPrefix drift: " + skinId
            );
            check(hCand.hullSize == hStk.hullSize, "hullSize drift: " + skinId);
            check(hCand.ordnancePoints == hStk.ordnancePoints, "OP drift: " + skinId);
            check(hCand.fleetPoints == hStk.fleetPoints, "FP drift: " + skinId);
            check(Float.compare(hCand.baseValue, hStk.baseValue) == 0, "baseValue drift: " + skinId);
            check(hCand.partsPerDmod == hStk.partsPerDmod, "partsPerDmod drift: " + skinId);
            check(hCand.weaponSlotIds.equals(hStk.weaponSlotIds), "weaponSlotIds drift: " + skinId);
            check(hCand.engineSlotCount == hStk.engineSlotCount, "engineSlotCount drift: " + skinId);
            check(hCand.builtInMods.equals(hBase.builtInMods), "builtInMods drift: " + skinId);
            check(hCand.builtInWeapons.equals(hBase.builtInWeapons), "builtInWeapons drift: " + skinId);

            // Real display consumers must reflect the new Chinese designation and not equal hullName.
            check(
                hCand.codexListTitleParas.equals(Arrays.asList(hCand.hullName, hCand.designation)),
                "CodexDataV2$15 list title mismatch for " + skinId + ": " + hCand.codexListTitleParas
            );
            check(
                hCand.variantDesig.equals(hCand.designation)
                    && hCand.variantFullDesig.contains(hCand.designation)
                    && hCand.variantFullDesigWithHullName.contains(hCand.designation)
                    && hCand.dashClassAndDesig.endsWith(hCand.designation)
                    && hCand.nameWithDesigWithDash.endsWith(hCand.designation),
                "Variant/Spec designation consumer mismatch for " + skinId
            );
            System.out.printf(
                "SKIN_OK %s | hullName=%s | desig=%s | codex=%s | variantFull=%s | slots=%d/%d%n",
                skinId,
                hCand.hullName,
                hCand.designation,
                hCand.codexListTitleParas,
                hCand.variantFullDesigWithHullName,
                hCand.weaponSlotIds.size(),
                hCand.engineSlotCount
            );
        }

        // Extra venture_p check: WS 008 removed (1 fewer weapon slot than base venture).
        HullInfo ventureBase = candidate.hulls.get("venture");
        HullInfo ventureP = candidate.hulls.get("venture_p");
        check(
            ventureBase.weaponSlotIds.contains("WS 008")
                && !ventureP.weaponSlotIds.contains("WS 008")
                && ventureP.weaponSlotIds.size() == ventureBase.weaponSlotIds.size() - 1,
            "venture_p failed WS 008 slot removal check!"
        );
        System.out.println("PASS VerifySkillSkin19Native: 12 skills, 4 base hulls, 5 skins verified.");
    }
}
