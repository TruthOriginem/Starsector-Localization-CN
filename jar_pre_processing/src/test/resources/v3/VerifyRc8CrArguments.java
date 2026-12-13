import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.FleetDataAPI;
import com.fs.starfarer.api.combat.CombatReadinessPlugin.CREffectDescriptionForTooltip;
import com.fs.starfarer.api.combat.CombatReadinessPlugin.CREffectDetail;
import com.fs.starfarer.api.combat.CombatReadinessPlugin.CREffectDetailType;
import com.fs.starfarer.api.combat.MutableShipStatsAPI;
import com.fs.starfarer.api.combat.ShipHullSpecAPI;
import com.fs.starfarer.api.combat.ShipVariantAPI;
import com.fs.starfarer.api.combat.StatBonus;
import com.fs.starfarer.api.fleet.FleetMemberAPI;
import com.fs.starfarer.api.impl.combat.CRPluginImpl;
import java.lang.reflect.Proxy;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.function.BiFunction;

/** Run against the RC8 API jar with six UTF-8 templates in #007086..#007091 order. */
public class VerifyRc8CrArguments {
    private static final class Plugin extends CRPluginImpl {
        CREffectDetailType type;
        @Override public List<CREffectDetail> getCREffectDetails(float cr, FleetMemberAPI member) {
            List<CREffectDetail> details = new ArrayList<>();
            if (type != null) details.add(new CREffectDetail("test", "test", type));
            return details;
        }
        @Override public float getCriticalMalfunctionThreshold(MutableShipStatsAPI stats) { return .2f; }
        @Override public float getMalfunctionThreshold(MutableShipStatsAPI stats) { return .4f; }
        @Override public float getDegradeThreshold(MutableShipStatsAPI stats) { return .5f; }
        @Override public float getImproveThreshold(MutableShipStatsAPI stats) { return .7f; }
    }

    private static <T> T stub(Class<T> api, BiFunction<String, Object[], Object> handler) {
        return api.cast(Proxy.newProxyInstance(api.getClassLoader(), new Class<?>[]{api}, (proxy, method, args) -> {
            if (method.getDeclaringClass() == Object.class) {
                return switch (method.getName()) {
                    case "toString" -> "stub(" + api.getSimpleName() + ")";
                    case "hashCode" -> System.identityHashCode(proxy);
                    case "equals" -> proxy == args[0];
                    default -> throw new AssertionError(method);
                };
            }
            return handler.apply(method.getName(), args);
        }));
    }
    private static AssertionError unexpected(String method) { return new AssertionError("Unexpected call: " + method); }
    private static FleetMemberAPI member(int mode) {
        ShipHullSpecAPI hull = stub(ShipHullSpecAPI.class, (m, a) -> {
            if (m.equals("getCRToDeploy")) return 10f;
            throw unexpected(m);
        });
        ShipVariantAPI variant = stub(ShipVariantAPI.class, (m, a) -> {
            if (m.equals("getHullSpec")) return hull;
            throw unexpected(m);
        });
        MutableShipStatsAPI stats = stub(MutableShipStatsAPI.class, (m, a) -> {
            if (m.equals("getCRPerDeploymentPercent")) return new StatBonus();
            throw unexpected(m);
        });
        FleetMemberAPI carrier = stub(FleetMemberAPI.class, (m, a) -> switch (m) {
            case "isMothballed" -> false;
            case "getNumFlightDecks" -> 1;
            default -> throw unexpected(m);
        });
        FleetDataAPI fleet = stub(FleetDataAPI.class, (m, a) -> {
            if (m.equals("getMembersListCopy")) return List.of(carrier);
            throw unexpected(m);
        });
        return stub(FleetMemberAPI.class, (m, a) -> switch (m) {
            case "getStats" -> stats;
            case "isFighterWing" -> mode != 0;
            case "getFleetData" -> mode == 2 ? fleet : null;
            case "getVariant" -> variant;
            default -> throw unexpected(m);
        });
    }
    public static void main(String[] args) throws Exception {
        if (args.length != 1) throw new IllegalArgumentException("Expected path to six UTF-8 templates");
        List<String> templates = Files.readAllLines(Path.of(args[0]), StandardCharsets.UTF_8);
        if (templates.size() != 6) throw new IllegalArgumentException("Expected exactly six template lines");
        for (String template : templates) {
            if (!template.contains("%s")) throw new IllegalArgumentException("Each template must contain %s");
        }
        SettingsAPI previous = Global.getSettings();
        try {
            Global.setSettings(stub(SettingsAPI.class, (m, a) -> {
                if (m.equals("getFloat") && "noDeployCRPercent".equals(a[0])) return 10f;
                throw unexpected(m);
            }));
            Plugin plugin = new Plugin();
            float[] cr = {.05f, .15f, .3f, .45f, .6f, .8f};
            String[] names = {"ship", "舰船", "战机联队", "战机", "未知自定义称谓%s"};
            int checks = 0;
            for (int i = 0; i < cr.length; i++) {
                plugin.type = i == 3 ? CREffectDetailType.PENALTY : i == 5 ? CREffectDetailType.BONUS : null;
                for (String name : names) {
                    String expected = String.format(templates.get(i), name);
                    for (int mode = 0; mode < 3; mode++) {
                        CREffectDescriptionForTooltip result = plugin.getCREffectDescription(cr[i], name, member(mode));
                        String actual = result.getString();
                        boolean valid = mode == 0 ? expected.equals(actual)
                                : actual.startsWith(expected) && actual.length() > expected.length();
                        if (!valid) throw new AssertionError("state=" + i + " name=" + name + " mode=" + mode
                                + " expected=" + expected + " actual=" + actual);
                        if (mode == 2) {
                            String count = Integer.toString((int) Math.ceil((int) (cr[i] * 100) / 10.0));
                            if (!result.getHighlights().contains(count)) throw new AssertionError("Missing replacement count " + count);
                        }
                        checks++;
                    }
                }
            }
            System.out.println("PASS " + checks + " checks (6 states x 5 names x 3 fleet modes)");
        } finally {
            Global.setSettings(previous);
        }
    }
}
