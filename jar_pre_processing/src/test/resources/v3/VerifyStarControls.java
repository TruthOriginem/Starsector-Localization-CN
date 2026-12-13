import com.fs.starfarer.api.campaign.PlanetAPI;
import com.fs.starfarer.api.campaign.PlanetSpecAPI;
import com.fs.starfarer.api.campaign.StarSystemAPI;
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
    private record Star(String id, String name, String type, String color) {}
    private static final List<Star> STARS = List.of(
        new Star("star_neutron", "Neutron Star", null, "neutron"),
        new Star("star_yellow", "Yellow Star", null, "yellow"),
        new Star("star_white", "White Dwarf", "dwarf", "white"),
        new Star("star_blue_giant", "Blue Giant", "giant", "blue"),
        new Star("star_blue_supergiant", "Blue Supergiant", "supergiant", "blue"),
        new Star("star_orange", "Orange Star", null, "orange"),
        new Star("star_orange_giant", "Orange Giant", "giant", "orange"),
        new Star("star_red_supergiant", "Red Supergiant", "supergiant", "red"),
        new Star("star_red_giant", "Red Giant", "giant", "red"),
        new Star("star_red_dwarf", "Red Dwarf", "dwarf", "red"),
        new Star("star_browndwarf", "Brown Dwarf", "dwarf", "brown")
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
            "getPlanetType", id, "getName", name, "isGasGiant", gas, "isPulsar", pulsar));
        return proxy(PlanetAPI.class, Map.of("getSpec", spec));
    }

    private static StarSystemAPI system(PlanetAPI star, boolean nebula, boolean multi) {
        Map<String, Object> values = new HashMap<>();
        values.put("getStar", star);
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
        for (Star star : STARS) {
            String name = names.get(star.id());
            check(star.id() + " name", name, star.name());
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
