import com.fs.starfarer.api.campaign.PlanetAPI;
import com.fs.starfarer.api.campaign.PlanetSpecAPI;
import com.fs.starfarer.api.impl.campaign.abilities.GenerateSlipsurgeAbility;
import java.lang.reflect.Proxy;
import java.nio.file.Path;
import java.util.Locale;

/** Characterize the RC8 shadow's control-text drift. This is not an approval of its behavior. */
public final class VerifySlipsurgeLookup {
    private final GenerateSlipsurgeAbility ability = new GenerateSlipsurgeAbility();
    private final boolean shadow;
    private int cases;

    private VerifySlipsurgeLookup(boolean shadow) {
        this.shadow = shadow;
    }

    private void check(String id, String name, boolean gas, boolean pulsar, float english, float translated) {
        var loader = VerifySlipsurgeLookup.class.getClassLoader();
        var spec = (PlanetSpecAPI) Proxy.newProxyInstance(loader, new Class<?>[]{PlanetSpecAPI.class},
                (p, method, args) -> switch (method.getName()) {
                    case "getPlanetType" -> id;
                    case "getName" -> name;
                    case "isGasGiant" -> gas;
                    case "isPulsar" -> pulsar;
                    default -> throw new AssertionError(method);
                });
        var planet = (PlanetAPI) Proxy.newProxyInstance(loader, new Class<?>[]{PlanetAPI.class},
                (p, method, args) -> {
                    if (method.getName().equals("getSpec")) return spec;
                    throw new AssertionError(method);
                });
        float value = ability.getStrengthForStellarObject(planet);
        float expected = shadow ? translated : english;
        if (value != expected) throw new AssertionError(id + "/" + name + ": " + value + " != " + expected);
        cases++;
    }

    private void fallback(String en, String zh, float value) {
        check("unknown", en, false, false, value, .4f);
        check("unknown", zh, false, false, .4f, value);
    }

    private void run() {
        if (!GenerateSlipsurgeAbility.REQUIRE_GIANT_STARS_OR_STRONGER
                || GenerateSlipsurgeAbility.SLIPSURGE_STRENGTH.get("star_yellow") != .4f) {
            throw new AssertionError("Unexpected RC8 defaults");
        }
        // Known types and independent gas/pulsar checks do not depend on spelling.
        check("star_red_giant", "anything", false, false, .6f, .6f);
        check("star_red_dwarf", "Giant", false, false, .2f, .2f);
        check("unknown", "Supergiant 超巨星", true, false, 0, 0);
        check("unknown", "anything", false, true, .9f, .9f);
        check("unknown", "anything", false, false, .4f, .4f);
        fallback("Neutron star", "中子星", .9f);
        fallback("White dwarf", "白矮星", .25f);
        fallback("Blue supergiant", "蓝超巨星", .8f);
        fallback("Red giant", "巨行星", .6f);
        fallback("Black hole", "黑洞", 1f);
        fallback("Brown", "褐", .1f);
        check("unknown", "红巨星", false, false, .4f, .4f);
        check("unknown", "Brown dwarf", false, false, .25f, .4f);
        check("unknown", "褐矮星", false, false, .4f, .25f);
        System.out.println((shadow ? "shadow" : "English") + ": " + cases + " RC8 lookup checks passed");
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2 || !(args[1].equals("en") || args[1].equals("shadow"))) {
            throw new IllegalArgumentException("Expected <api.jar> en|shadow");
        }
        var source = GenerateSlipsurgeAbility.class.getProtectionDomain().getCodeSource().getLocation();
        if (!Path.of(source.toURI()).toRealPath().equals(Path.of(args[0]).toRealPath())) {
            throw new AssertionError("Unexpected API source " + source);
        }
        Locale.setDefault(Locale.ROOT);
        new VerifySlipsurgeLookup(args[1].equals("shadow")).run();
    }
}
