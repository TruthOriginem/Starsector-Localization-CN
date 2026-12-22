import com.fs.starfarer.campaign.CampaignEngine;
import com.fs.starfarer.campaign.Faction;
import com.fs.starfarer.loading.specs.HullVariantSpec;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.nio.file.Path;
import org.apache.log4j.BasicConfigurator;
import org.apache.log4j.Level;
import org.apache.log4j.Logger;
import org.json.JSONArray;
import org.json.JSONObject;
import java.nio.file.Files;
import sun.misc.Unsafe;

/** Exercises the real SpecStore faction loader and Faction rank/post getters. */
public class VerifyFactionRanks {
    public static class Shell extends CampaignEngine {
        @Override public HullVariantSpec getSavedVariant(String id) { return null; }
    }

    public static void main(String[] args) throws Exception {
        BasicConfigurator.configure();
        Logger.getRootLogger().setLevel(Level.WARN);
        Method setup = Class.forName("VerifyFactionResources").getDeclaredMethod(
                "setupResourceRoot", Path.class, Path.class);
        setup.setAccessible(true);
        setup.invoke(null, Path.of(args[0]), Path.of(args[1]));
        Field unsafeField = Unsafe.class.getDeclaredField("theUnsafe");
        unsafeField.setAccessible(true);
        Unsafe unsafe = (Unsafe) unsafeField.get(null);
        Field instance = CampaignEngine.class.getDeclaredField("instance");
        instance.setAccessible(true);
        instance.set(null, unsafe.allocateInstance(Shell.class));
        Class<?> state = Class.forName("com.fs.starfarer.loading.ResourceLoaderState");
        Object rls = state.getConstructor().newInstance();
        Class<?> store = Class.forName("com.fs.starfarer.loading.SpecStore");
        store.getMethod("\u00d200000", state).invoke(null, rls);
        store.getMethod("\u00f400000", state).invoke(null, rls);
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
        store.getMethod("do").invoke(null);
        store.getMethod("\u00d600000", state).invoke(null, rls);
        store.getMethod("void.super", state).invoke(null, rls);
        JSONArray entries = new JSONArray(Files.readString(Path.of(args[2])));
        for (int i = 0; i < entries.length(); i++) {
            JSONObject row = entries.getJSONObject(i);
            Faction f = new Faction(row.getString("faction"));
            String id = row.getString("id");
            String actual = switch (row.getString("group")) {
                case "fleet" -> f.getFleetTypeName(id);
                case "posts" -> f.getPost(id);
                case "ranks" -> f.getRank(id);
                case "display" -> switch (id) {
                    case "entityNamePrefix" -> f.getEntityNamePrefix();
                    case "personNamePrefix" -> f.getPersonNamePrefix();
                    case "displayName" -> f.getDisplayName();
                    case "displayNameWithArticle" -> f.getDisplayNameWithArticle();
                    default -> throw new IllegalArgumentException(id);
                };
                default -> throw new IllegalArgumentException(row.getString("group"));
            };
            String expected = row.getString(args[3]);
            if (!expected.equals(actual)) throw new AssertionError(row.getString("key")
                    + ": expected " + expected + ", got " + actual);
            if (args[3].equals("candidate") && row.has("candidate_display")) {
                var fleet = VerifyFleetTypeNamesRc9.nameProbe(f);
                fleet.setName(actual);
                String display = fleet.getNameWithFaction();
                if (!row.getString("candidate_display").equals(display)) {
                    throw new AssertionError(row.getString("key") + ": unexpected name " + display);
                }
            }
            System.out.println("PASS " + row.getString("key") + " = " + actual);
        }
    }
}
