import java.lang.reflect.Proxy;
import java.util.Set;
import java.util.TreeSet;

import com.fs.starfarer.api.FactoryAPI;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.campaign.PlanetAPI;
import com.fs.starfarer.api.campaign.StarSystemAPI;
import com.fs.starfarer.api.campaign.econ.MarketAPI;
import com.fs.starfarer.api.impl.campaign.missions.hub.BaseHubMission;
import com.fs.starfarer.api.impl.campaign.rulecmd.salvage.special.BreadcrumbSpecial;
import com.fs.starfarer.loading.LoadingUtils;
import com.fs.starfarer.loading.specs.PlanetSpec;

/** Uses the RC9 JSON reader, PlanetSpec and two actual article consumers. */
public final class VerifyPlanetArticlesRc9 {
    private static final Set<String> TARGETS = Set.of(
            "arid", "ice_giant", "irradiated", "star_orange", "star_orange_giant");

    private static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    private static PlanetAPI planet(PlanetSpec spec, String name) {
        // CampaignPlanet adds the FORMAL suffix only for non-star, non-giant types.
        String type = spec.getName() + (spec.isStar || spec.isGasGiant ? "" : " 行星");
        StarSystemAPI system = (StarSystemAPI) Proxy.newProxyInstance(
                VerifyPlanetArticlesRc9.class.getClassLoader(), new Class<?>[] { StarSystemAPI.class },
                (proxy, method, args) -> switch (method.getName()) {
                    case "getNameWithLowercaseType" -> "示例星系";
                    default -> throw new AssertionError(method);
                });
        return (PlanetAPI) Proxy.newProxyInstance(VerifyPlanetArticlesRc9.class.getClassLoader(),
                new Class<?>[] { PlanetAPI.class }, (proxy, method, args) -> switch (method.getName()) {
                    case "getName" -> name;
                    case "getSpec" -> spec;
                    case "getTypeNameWithWorld", "getTypeNameWithLowerCaseWorld" -> type;
                    case "getStarSystem" -> system;
                    default -> throw new AssertionError(method);
                });
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 3 && Set.of("an", "一颗").contains(args[2]), "usage: <stock> <overlay> <article>");
        var registry = Class.forName("com.fs.util.C");
        var resources = registry.getMethod("Object").invoke(null);
        registry.getMethod("Õ00000", String.class).invoke(resources, args[0]);
        registry.getMethod("o00000", String.class, boolean.class, Object.class)
                .invoke(resources, args[1], true, null);
        var settings = LoadingUtils.o00000("data/config/settings.json", Set.of());
        var settingsClass = Class.forName("com.fs.starfarer.settings.StarfarerSettings");
        var configField = settingsClass.getDeclaredField("öØ0000");
        var graphicsField = settingsClass.getDeclaredField("öÓ0000");
        configField.setAccessible(true);
        graphicsField.setAccessible(true);
        configField.set(null, settings);
        graphicsField.set(null, settings.getJSONObject("graphics"));
        var config = LoadingUtils.o00000("data/config/planets.json", Set.of());
        Global.setFactory((FactoryAPI) Proxy.newProxyInstance(
                VerifyPlanetArticlesRc9.class.getClassLoader(), new Class<?>[] { FactoryAPI.class },
                (proxy, method, inputs) -> switch (method.getName()) {
                    case "createCargo" -> null;
                    default -> throw new AssertionError(method);
                }));
        BaseHubMission mission = new BaseHubMission() {
            @Override protected boolean create(MarketAPI market, boolean barEvent) {
                throw new AssertionError("Should not create a mission");
            }
        };
        var keys = new TreeSet<String>();
        var iter = config.keys();
        while (iter.hasNext()) keys.add((String) iter.next());
        check(keys.containsAll(TARGETS), "Missing target planet spec");
        for (String key : keys) {
            var spec = new PlanetSpec(key, config.getJSONObject(key));
            String article = TARGETS.contains(key) ? args[2] : "一颗";
            check(spec.getAOrAn().equals(article), key + ": unexpected article " + spec.getAOrAn());
            if (!TARGETS.contains(key)) continue;
            var planet = planet(spec, key);
            String type = planet.getTypeNameWithWorld();
            String phrase = BreadcrumbSpecial.getNameWithAOrAn(planet, null, false, true);
            check(phrase.equals(article + " " + type), key + ": unexpected breadcrumb: " + phrase);
            String destination = mission.getGoToPlanetTextPre(planet);
            check(destination.equals("前往 " + key + "，" + phrase + "，位于 示例星系"),
                    key + ": unexpected destination: " + destination);
            System.out.println(key + "\t" + phrase + "\t" + destination);
        }
        System.out.printf("PLANET_ARTICLES_OK specs=%d targets=%d%n", config.length(), TARGETS.size());
    }
}
