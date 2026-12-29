import com.fs.starfarer.api.campaign.PlanetAPI;
import com.fs.starfarer.api.campaign.PlanetSpecAPI;
import com.fs.starfarer.api.campaign.StarSystemAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.impl.campaign.procgen.StarAge;
import com.fs.starfarer.api.impl.campaign.abilities.GenerateSlipsurgeAbility;
import com.fs.starfarer.api.impl.campaign.procgen.Constellation;
import com.fs.starfarer.api.impl.campaign.rulecmd.salvage.special.BreadcrumbSpecial;
import java.lang.reflect.Proxy;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;
import java.util.regex.*;

/** Run with the tested API jar first on the classpath, followed by stock core/*. */
public final class VerifyStarControls {
    private record Star(String id, String name, String localized, String type, String color) {}
    private static final List<Star> STARS = List.of(
        new Star("star_neutron", "Neutron Star", "中子星", null, "neutron"),
        new Star("star_yellow", "Yellow Star", "黄矮星", null, "yellow"),
        new Star("star_white", "White Dwarf", "白矮星", "dwarf", "white"),
        new Star("star_blue_giant", "Blue Giant", "蓝巨星", "giant", "blue"),
        new Star("star_blue_supergiant", "Blue Supergiant", "蓝超巨星", "supergiant", "blue"),
        new Star("star_orange", "Orange Star", "橙矮星", null, "orange"),
        new Star("star_orange_giant", "Orange Giant", "橙巨星", "giant", "orange"),
        new Star("star_red_supergiant", "Red Supergiant", "红超巨星", "supergiant", "red"),
        new Star("star_red_giant", "Red Giant", "红巨星", "giant", "red"),
        new Star("star_red_dwarf", "Red Dwarf", "红矮星", "dwarf", "red"),
        new Star("star_browndwarf", "Brown Dwarf", "褐矮星", "dwarf", "brown")
    );
    private static int failures;

    private static void check(String label, Object actual, Object expected) {
        boolean ok = Objects.equals(actual, expected);
        System.out.printf("%s %s: actual=%s expected=%s%n", ok ? "PASS" : "FAIL", label, actual, expected);
        if (!ok) failures++;
    }

    private static <T> T proxy(Class<T> type, Map<String, Object> values) {
        return type.cast(Proxy.newProxyInstance(type.getClassLoader(), new Class<?>[]{type}, (obj, method, args) -> {
            if (method.getName().equals("toString")) return type.getSimpleName();
            if (values.containsKey(method.getName())) return values.get(method.getName());
            throw new AssertionError("Unexpected call: " + method);
        }));
    }

    private static PlanetAPI planet(String id, String name, boolean gas, boolean pulsar) {
        PlanetSpecAPI spec = proxy(PlanetSpecAPI.class, Map.of(
            "getPlanetType", id, "getName", name, "isGasGiant", gas, "isPulsar", pulsar,
            "isBlackHole", id.equals("black_hole"), "getAOrAn", id.startsWith("star_orange") ? "an" : "a"));
        return proxy(PlanetAPI.class, Map.of("getSpec", spec));
    }

    private static StarSystemAPI system(PlanetAPI star, boolean nebula, boolean multi) {
        Map<String, Object> values = new HashMap<>();
        values.put("getStar", star);
        values.put("isHyperspace", false);
        values.put("getNameWithLowercaseType", "EXACT_SYSTEM");
        values.put("isNebula", nebula);
        values.put("getSecondary", multi ? star : null);
        values.put("getTertiary", null);
        return proxy(StarSystemAPI.class, values);
    }

    private static Map<String, Integer> counts(List<StarSystemAPI> systems) {
        Constellation constellation = new Constellation(null, null);
        constellation.getSystems().addAll(systems);
        return new TreeMap<>(BreadcrumbSpecial.getTypeAndColorCounts(constellation));
    }

    private static void checkLocations(Map<String, String> names) {
        for (var group : List.of(
                List.of("yellow", "blue_giant", "red_giant"),
                List.of("blue_giant", "blue_giant", "red_giant", "red_giant", "blue_supergiant"),
                List.of("orange", "orange_giant", "red_dwarf"),
                List.of("neutron", "white", "red_giant"),
                List.of("black_hole", "red_supergiant", "yellow"))) {
            var c = new Constellation(Constellation.ConstellationType.NORMAL, StarAge.ANY);
            c.setNameOverride("CLUSTER");
            for (String key : group) {
                String id = key.equals("black_hole") ? key : "star_" + key;
                c.getSystems().add(system(planet(id, names.getOrDefault(id, "Black Hole"), false, false), false, false));
            }
            var buckets = counts(c.getSystems());
            for (var system : c.getSystems()) {
                var entity = proxy(SectorEntityToken.class, Map.of("getContainingLocation", system,
                        "getConstellation", c, "isInCurrentLocation", false));
                var star = system.getStar();
                String type = BreadcrumbSpecial.getStarTypeName(star), color = BreadcrumbSpecial.getStarColorName(star);
                int colors = color == null ? 0 : buckets.get(color), types = type == null ? 0 : buckets.get(type);
                String hint = BreadcrumbSpecial.getLocationDescription(entity, false);
                String label = star.getSpec().getPlanetType() + " " + group;
                check("hidden " + label, hint.contains("EXACT_SYSTEM"), false);
                if (hint.startsWith("，位于一个拥有")) {
                    check("no English article " + label, hint.matches(".*拥有(?:an? | ).*"), false);
                    if ((colors > 1 && types > colors) || types == 0) {
                        var localized = Map.of("yellow", "黄", "orange", "橙", "neutron", "中子", "blue", "蓝", "red", "红");
                        check("color " + label, hint.startsWith("，位于一个拥有" + localized.get(color)), true);
                    }
                }
                check("explicit " + label, BreadcrumbSpecial.getLocationDescription(entity, true).contains("EXACT_SYSTEM"), true);
                System.out.println("CLUE " + label + " " + type + "/" + color + " " + types + "/" + colors + " " + hint);
            }
        }
    }

    private static void strength(GenerateSlipsurgeAbility ability, String id, String name,
                                 boolean gas, boolean pulsar, float expected) {
        float actual = ability.getStrengthForStellarObject(planet(id, name, gas, pulsar));
        check("strength " + id + "/" + name + " gas=" + gas + " pulsar=" + pulsar,
              Math.round(actual * 1000), Math.round(expected * 1000));
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2) throw new IllegalArgumentException("Usage: VerifyStarControls API.jar planets.json");
        Locale.setDefault(Locale.ROOT);
        Path expectedJar = Path.of(args[0]).toRealPath();
        for (Class<?> type : List.of(PlanetAPI.class, BreadcrumbSpecial.class,
                                     Constellation.class, GenerateSlipsurgeAbility.class)) {
            Path loaded = Path.of(type.getProtectionDomain().getCodeSource().getLocation().toURI()).toRealPath();
            check("source " + type.getSimpleName(), loaded, expectedJar);
        }
        if (failures != 0) throw new AssertionError("Wrong API jar loaded");
        String json = Files.readString(Path.of(args[1]), StandardCharsets.UTF_8);
        Matcher matcher = Pattern.compile("(?m)^\\s*\"(star_[a-z_]+)\"\\s*:\\s*\\{\\s*\"name\"\\s*:\\s*\"([^\"\\r\\n]*)\"").matcher(json);
        Map<String, String> names = new LinkedHashMap<>();
        while (matcher.find()) {
            String previous = names.putIfAbsent(matcher.group(1), matcher.group(2));
            if (previous != null) throw new AssertionError("Duplicate star ID: " + matcher.group(1));
        }
        check("star IDs", names.keySet(), new LinkedHashSet<>(STARS.stream().map(Star::id).toList()));
        List<StarSystemAPI> systems = new ArrayList<>();
        boolean localized = STARS.get(0).localized().equals(names.get("star_neutron"));
        for (Star star : STARS) {
            String name = names.get(star.id());
            check(star.id() + " name", name, localized ? star.localized() : star.name());
            if (name == null) continue;
            PlanetAPI object = planet(star.id(), name, false, false);
            check(star.id() + " type", BreadcrumbSpecial.getStarTypeName(object), star.type());
            check(star.id() + " color", BreadcrumbSpecial.getStarColorName(object), star.color());
            Map<String, Integer> expected = new TreeMap<>();
            if (star.type() != null) expected.put(star.type(), 1);
            if (star.color() != null) expected.put(star.color(), 1);
            StarSystemAPI system = system(object, false, false);
            check(star.id() + " counts", counts(List.of(system)), expected);
            systems.add(system);
        }
        check("combined counts", counts(systems), Map.of("blue", 2, "brown", 1, "dwarf", 3,
            "giant", 3, "neutron", 1, "orange", 2, "red", 3, "supergiant", 2, "white", 1, "yellow", 1));
        PlanetAPI blue = planet("star_blue_giant", "Blue Giant", false, false);
        check("skip nebula", counts(List.of(system(blue, true, false))), Map.of());
        check("skip multiple stars", counts(List.of(system(blue, false, true))), Map.of());
        PlanetAPI mod = planet("mod_custom", "Violet Supergiant", false, false);
        check("mod type", BreadcrumbSpecial.getStarTypeName(mod), "supergiant");
        check("mod color", BreadcrumbSpecial.getStarColorName(mod), "violet");
        check("unknown mod", counts(List.of(system(planet("mod_unknown", "虫洞星", false, false), false, false))), Map.of());
        checkLocations(names);
        GenerateSlipsurgeAbility ability = new GenerateSlipsurgeAbility();
        strength(ability, "star_blue_supergiant", "Blue Supergiant", false, false, 0.8f);
        strength(ability, "star_blue_giant", "蓝巨星", false, false, 0.6f);
        strength(ability, "black_hole", "黑洞", false, false, 1f);
        strength(ability, "mod_custom", "Blue Supergiant", false, false, 0.8f);
        strength(ability, "mod_custom", "Blue Giant", false, false, 0.6f);
        strength(ability, "mod_custom", "Black Hole", false, false, 1f);
        strength(ability, "mod_custom", "Neutron Star", false, false, 0.9f);
        strength(ability, "mod_custom", "White Dwarf", false, false, 0.25f);
        strength(ability, "mod_custom", "Brown Star", false, false, 0.1f);
        for (String name : List.of("蓝超巨星", "蓝巨星", "黑洞", "中子星", "白矮星", "褐星", "虫洞"))
            strength(ability, "mod_custom", name, false, false, 0.4f);
        strength(ability, "mod_custom", "Blue Giant", true, false, 0f);
        strength(ability, "mod_custom", "Blue Giant", false, true, 0.9f);
        if (failures != 0) throw new AssertionError(failures + " checks failed");
        System.out.println("PASS all star controls");
    }
}
