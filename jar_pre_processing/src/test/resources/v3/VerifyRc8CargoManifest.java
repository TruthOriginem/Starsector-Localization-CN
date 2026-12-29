import java.awt.Color;
import java.lang.reflect.Field;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.PlanetAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.econ.CommoditySpecAPI;
import com.fs.starfarer.api.impl.campaign.rulecmd.salvage.special.CargoManifestSpecial;

public class VerifyRc8CargoManifest {
    private static final class Captured extends RuntimeException {
        private static final long serialVersionUID = 1L;
    }

    private static final class Probe extends CargoManifestSpecial {
        private String captured;

        private void setEntity(SectorEntityToken value) {
            entity = value;
        }

        @Override
        public void addText(String value) {
            captured = value;
            throw new Captured();
        }
    }

    private static <T> T proxy(Class<T> type, InvocationHandler handler) {
        return type.cast(Proxy.newProxyInstance(type.getClassLoader(), new Class<?>[] {type}, handler));
    }

    private static Object unexpected(Method method) {
        throw new AssertionError("Unexpected call: " + method);
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 3) {
            throw new IllegalArgumentException("Expected three addText arguments: default, debris, planet");
        }

        SettingsAPI previousSettings = Global.getSettings();
        try {
            CommoditySpecAPI[] commodity = new CommoditySpecAPI[1];
            Global.setSettings(proxy(SettingsAPI.class, (instance, method, arguments) -> {
                switch (method.getName()) {
                    case "getCommoditySpec": return commodity[0];
                    case "getFloat": return 1f;
                    case "getBoolean": return false;
                    case "getColor": return Color.WHITE;
                    case "getInt": return 1;
                    default: return unexpected(method);
                }
            }));
            commodity[0] = proxy(CommoditySpecAPI.class, (instance, method, arguments) -> {
                if (method.getName().equals("getName")) return "supplies";
                return unexpected(method);
            });

            Field data = CargoManifestSpecial.class.getDeclaredField("data");
            data.setAccessible(true);
            Method init = CargoManifestSpecial.class.getDeclaredMethod("initManifest");
            init.setAccessible(true);
            String[] branches = {"default", "debris", "planet"};
            for (int i = 0; i < branches.length; i++) {
                String branch = branches[i];
                Class<? extends SectorEntityToken> type = branch.equals("planet")
                        ? PlanetAPI.class : SectorEntityToken.class;
                SectorEntityToken entity = proxy(type, (instance, method, arguments) -> {
                    if (method.getName().equals("getCustomEntityType")) {
                        return branch.equals("debris") ? "debris_field_shared" : "probe";
                    }
                    return unexpected(method);
                });
                Probe probe = new Probe();
                probe.setEntity(entity);
                data.set(probe, new CargoManifestSpecial.CargoManifestSpecialData("probe", 1, 1));
                try {
                    init.invoke(probe);
                    throw new AssertionError(branch + ": addText was not called");
                } catch (InvocationTargetException exception) {
                    if (!(exception.getCause() instanceof Captured)) throw exception;
                }
                if (!args[i].equals(probe.captured)) {
                    throw new AssertionError(branch + ": expected <" + args[i]
                            + "> but got <" + probe.captured + ">");
                }
            }
        } finally {
            Global.setSettings(previousSettings);
        }
        System.out.println("PASS RC8 cargo: branches=3");
    }
}
