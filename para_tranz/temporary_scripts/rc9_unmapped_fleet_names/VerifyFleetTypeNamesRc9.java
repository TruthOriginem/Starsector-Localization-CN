import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.campaign.Faction;
import com.fs.starfarer.campaign.fleet.CampaignFleet;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;
import org.lwjgl.opengl.Pbuffer;
import org.lwjgl.opengl.PixelFormat;
import org.apache.log4j.BasicConfigurator;
import org.apache.log4j.Level;
import org.apache.log4j.Logger;

public final class VerifyFleetTypeNamesRc9 {
    private static void check(boolean ok, String msg) {
        if (!ok) throw new AssertionError(msg);
    }

    private static void setResourceRoot(Path root) throws Exception {
        var resources = Class.forName("com.fs.util.C");
        var registry = resources.getMethod("Object").invoke(null);
        ((List<?>) resources.getMethod("\u00d400000").invoke(registry)).clear();
        resources.getMethod("\u00d500000", String.class).invoke(registry, root.toAbsolutePath().toString());
        resources.getMethod("\u00d200000").invoke(registry);
    }

    private static void initSettings(Path root) throws Exception {
        setResourceRoot(root);
        var settingsCls = Class.forName("com.fs.starfarer.settings.StarfarerSettings");
        settingsCls.getMethod("\u00f8\u00d40000").invoke(null);
        SettingsAPI settings = (SettingsAPI) settingsCls.getMethod("\u00f4O0000").invoke(null);
        Global.setSettings(settings);
    }

    // Exercise only the name methods without creating a commander or running scripts.
    private static CampaignFleet nameProbe(Faction faction) throws Exception {
        var field = Class.forName("sun.misc.Unsafe").getDeclaredField("theUnsafe");
        field.setAccessible(true);
        Object unsafe = field.get(null);
        CampaignFleet fleet = (CampaignFleet) unsafe.getClass()
                .getMethod("allocateInstance", Class.class).invoke(unsafe, CampaignFleet.class);
        var owner = Class.forName("com.fs.starfarer.campaign.BaseCampaignEntity").getDeclaredField("owner");
        owner.setAccessible(true);
        owner.set(fleet, faction);
        return fleet;
    }
    public static void main(String[] args) throws Exception {
        BasicConfigurator.configure();
        Logger.getRootLogger().setLevel(Level.ERROR);
        if (args.length < 3) {
            throw new IllegalArgumentException("Usage: VerifyFleetTypeNamesRc9 <root> <keys_tsv> <out_tsv>");
        }
        Path root = Path.of(args[0]);
        Path keysTsv = Path.of(args[1]);
        Path outTsv = Path.of(args[2]);

        Pbuffer surface = new Pbuffer(800, 600, new PixelFormat(), null, null);
        surface.makeCurrent();
        initSettings(root);
        var store = Class.forName("com.fs.starfarer.loading.SpecStore");
        var stateCls = Class.forName("com.fs.starfarer.loading.ResourceLoaderState");

        Object state = stateCls.getConstructor().newInstance();
        store.getMethod("\u00d200000", stateCls).invoke(null, state);
        store.getMethod("\u00f400000", stateCls).invoke(null, state);
        store.getMethod("\u00f500000", stateCls).invoke(null, state);
        store.getMethod("\u00f8O0000", stateCls).invoke(null, state);
        var weapons = Class.forName("com.fs.starfarer.loading.WeaponSpecLoader");
        weapons.getMethod("o00000").invoke(null);
        weapons.getMethod("new").invoke(null);
        Class.forName("com.fs.starfarer.loading.WeaponSpreadsheetLoader").getMethod("\u00d200000").invoke(null);
        var hulls = Class.forName("com.fs.starfarer.loading.ShipHullSpecLoader");
        hulls.getMethod("\u00d200000").invoke(null);
        Class.forName("com.fs.starfarer.loading.ShipHullSpreadsheetLoader").getMethod("o00000").invoke(null);
        hulls.getMethod("\u00d300000").invoke(null);
        store.getMethod("do").invoke(null);
        store.getMethod("\u00d600000", stateCls).invoke(null, state);
        // Load SpecStore faction definitions + default_fleet_type_names.json using real RC9 loader
        var voidSuper = store.getDeclaredMethod("void.super", stateCls);
        voidSuper.setAccessible(true);
        voidSuper.invoke(null, new Object[]{null});
        Class.forName("com.fs.starfarer.loading.PersonNameStore").getMethod("o00000").invoke(null);

        var jCls = Class.forName("com.fs.starfarer.loading.J");
        var getSpec = store.getMethod("super", Class.class, String.class);
        @SuppressWarnings("unchecked")
        var loadedFactionIds = (Collection<String>) store.getMethod("String", Class.class).invoke(null, jCls);
        System.out.println("Loaded factions count: " + loadedFactionIds.size());

        List<String> lines = Files.readAllLines(keysTsv, StandardCharsets.UTF_8);
        List<String> outLines = new ArrayList<>();
        outLines.add(String.join("\t",
                "stable_key",
                "faction_id",
                "fleet_type_key",
                "spec_fleet_name_raw",
                "default_fleet_name_raw",
                "faction_get_fleet_type_name",
                "unknown_key_fallback",
                "faction_display_name",
                "entity_name_prefix",
                "person_name_prefix",
                "person_name_prefix_a_or_an",
                "campaign_fleet_with_faction",
                "campaign_fleet_keep_case",
                "campaign_fleet_no_faction"));

        Map<String, Faction> factionCache = new HashMap<>();
        Method getFleetNamesMethod = jCls.getMethod("getFleetNames");
        Method getDefaultFleetNamesMethod = jCls.getMethod("getDefaultFleetNames");
        Object defaultFleetNamesObj = getDefaultFleetNamesMethod.invoke(null);
        Method lookupFleetName = defaultFleetNamesObj.getClass().getMethod("o00000", String.class);

        for (int i = 1; i < lines.size(); i++) {
            String line = lines.get(i).trim();
            if (line.isEmpty()) continue;
            String[] cols = line.split("\t", -1);
            String stableKey = cols[0];
            String path = stableKey.substring(0, stableKey.indexOf('$'));
            var json = (org.json.JSONObject) Class.forName("com.fs.starfarer.loading.LoadingUtils")
                    .getMethod("Object", String.class).invoke(null, path);
            String factionId = json.getString("id");
            String fleetTypeKey = cols[2];

            Object spec = getSpec.invoke(null, jCls, factionId);
            check(spec != null, "Missing FactionSpec for " + factionId);
            Object factionFleetNamesObj = getFleetNamesMethod.invoke(spec);
            String specRaw = (String) lookupFleetName.invoke(factionFleetNamesObj, fleetTypeKey);
            String defaultRaw = (String) lookupFleetName.invoke(defaultFleetNamesObj, fleetTypeKey);

            Faction faction = factionCache.computeIfAbsent(factionId, Faction::new);
            String resolved = faction.getFleetTypeName(fleetTypeKey);
            String unknownFallback = faction.getFleetTypeName("__probe_missing_type__");
            check(unknownFallback.equals("no name for type [__probe_missing_type__]"),
                    "Unexpected unknown fallback for " + factionId + ": " + unknownFallback);

            CampaignFleet fleetDefault = nameProbe(faction);
            fleetDefault.setName(resolved);
            String withFaction = fleetDefault.getNameWithFaction();
            String keepCase = fleetDefault.getNameWithFactionKeepCase();

            CampaignFleet fleetNoFac = nameProbe(faction);
            fleetNoFac.setName(resolved);
            fleetNoFac.setNoFactionInName(true);
            String noFaction = fleetNoFac.getNameWithFaction();

            outLines.add(String.join("\t",
                    stableKey,
                    factionId,
                    fleetTypeKey,
                    specRaw == null ? "<NULL>" : specRaw,
                    defaultRaw == null ? "<NULL>" : defaultRaw,
                    resolved,
                    unknownFallback,
                    faction.getDisplayName(),
                    faction.getEntityNamePrefix(),
                    faction.getPersonNamePrefix(),
                    faction.getPersonNamePrefixAOrAn(),
                    withFaction,
                    keepCase,
                    noFaction));
        }

        // Also probe default fallback path: a faction missing a default key (e.g. player/hegemony -> patrolSmall, battlestation)
        for (String[] probe : new String[][]{{"hegemony", "patrolSmall"}, {"hegemony", "taskForce"}, {"dweller", "trade"}}) {
            Faction f = factionCache.computeIfAbsent(probe[0], Faction::new);
            Object spec = getSpec.invoke(null, jCls, probe[0]);
            String sRaw = (String) lookupFleetName.invoke(getFleetNamesMethod.invoke(spec), probe[1]);
            String dRaw = (String) lookupFleetName.invoke(defaultFleetNamesObj, probe[1]);
            String expectedFallback = sRaw != null ? sRaw : dRaw;
            check(expectedFallback != null && expectedFallback.equals(f.getFleetTypeName(probe[1])), "Fallback mismatch: " + Arrays.toString(probe));
            System.out.println("FALLBACK_CHECK\t" + probe[0] + "\t" + probe[1]
                    + "\tspecRaw=" + (sRaw == null ? "<NULL>" : sRaw)
                    + "\tdefaultRaw=" + (dRaw == null ? "<NULL>" : dRaw)
                    + "\tresolved=" + f.getFleetTypeName(probe[1]));
        }

        Files.write(outTsv, outLines, StandardCharsets.UTF_8);
        System.out.println("Wrote " + (outLines.size() - 1) + " probe rows to " + outTsv);
        surface.destroy();
    }
}
