import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.PlanetAPI;
import com.fs.starfarer.api.campaign.PlanetSpecAPI;
import com.fs.starfarer.api.impl.campaign.procgen.MarkovNames;
import com.fs.starfarer.api.impl.campaign.procgen.NameGenData;
import com.fs.starfarer.api.impl.campaign.rulecmd.salvage.special.BreadcrumbSpecial;
import java.lang.reflect.Proxy;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Random;
import java.util.Set;
import java.util.regex.Pattern;

/** Characterize translated control operands. Passing in zh mode reproduces known mismatches. */
public final class VerifyNameOperands {
    private static void check(Object expected, Object actual, String label) {
        if (!Objects.equals(expected, actual)) {
            throw new AssertionError(label + ": expected " + expected + ", got " + actual);
        }
    }

    private static void verifyFilter(boolean zh) {
        check(zh ? 41 : 42, MarkovNames.blocked.size(), "distinct blocked words");
        check(zh, MarkovNames.blocked.contains("他"), "Chinese entry");
        for (String word : new String[] {"him", "his"}) {
            check(!zh, MarkovNames.blocked.contains(word), word);
        }
        for (String name : new String[] {"him", "HIM", "his", "His", "him his", "him-the"}) {
            check(!zh, MarkovNames.containsBad(name), name);
            check(zh, MarkovNames.sanityCheck(name), name);
        }
        for (String name : new String[] {"him star", "Jahim", "hims", "his,", "他 star"}) {
            check(false, MarkovNames.containsBad(name), name);
            check(true, MarkovNames.sanityCheck(name), name);
        }
        check(zh, MarkovNames.containsBad("他-他"), "all Chinese tokens blocked");
        check(!zh, MarkovNames.sanityCheck("他-他"), "Chinese compound");
        check(false, MarkovNames.sanityCheck("他"), "one-character name");
    }

    private static void verifySamples(boolean zh) {
        // The standalone main trains on createNames(); the game loads specs instead.
        List<String> samples = MarkovNames.createNames();
        check(837, samples.size(), "sample count");
        int[] indices = {105, 106, 112, 732};
        String[] expected = zh ? new String[]{"行星环", "吸积盘", "小行星带", "放弃"}
                : new String[]{"Ring System", "Accretion Disk", "Asteroid Belt", "Abandon"};
        int[] weights = zh ? new int[]{4, 4, 5, 3} : new int[]{12, 0, 0, 8};
        for (int i = 0; i < indices.length; i++) {
            String sample = samples.get(indices[i]);
            check(expected[i], sample, "sample " + indices[i]);
            MarkovNames.load(List.of(sample), 2);
            float total = 0;
            for (float[] row : MarkovNames.prob) for (float value : row) total += value;
            check((float) weights[i], total, "training weight for " + sample);
        }
        int[] requests = {0};
        Global.setSettings((SettingsAPI) Proxy.newProxyInstance(SettingsAPI.class.getClassLoader(),
                new Class<?>[]{SettingsAPI.class}, (p, m, args) -> {
                    if (!m.getName().equals("getAllSpecs")) throw new AssertionError(m);
                    check(NameGenData.class, args[0], "settings source");
                    requests[0]++;
                    return List.of(new NameGenData("Abandon", ""));
                }));
        MarkovNames.clear();
        for (int i = 0; i < 2; i++) {
            MarkovNames.loadIfNeeded();
            check(3, MarkovNames.order, "settings order");
            check("Abandon", MarkovNames.generate(new Random(0)).name, "settings only");
        }
        check(1, requests[0], "cached settings");
    }

    // Read the eleven named star fixtures only. Reject changed layout or missing samples.
    private static Map<String, String> stars(Path config) throws Exception {
        var names = new LinkedHashMap<String, String>();
        var pattern = Pattern.compile("(?m)^\\t\"(star_[a-z_]+)\":\\{\\R\\t\\t\"name\":\"([^\"\\r\\n]+)\",");
        var matcher = pattern.matcher(Files.readString(config));
        while (matcher.find()) {
            check(null, names.put(matcher.group(1), matcher.group(2)), matcher.group(1));
        }
        check(11, names.size(), "star samples in " + config);
        return names;
    }

    private static <T> T getter(Class<T> type, String name, Object value) {
        return type.cast(Proxy.newProxyInstance(type.getClassLoader(), new Class<?>[]{type}, (p, m, args) -> {
            if (!m.getName().equals(name) || m.getParameterCount() != 0) throw new AssertionError(m);
            return value;
        }));
    }

    private static String color(String name) {
        var spec = getter(PlanetSpecAPI.class, "getName", name);
        return BreadcrumbSpecial.getStarColorName(getter(PlanetAPI.class, "getSpec", spec));
    }

    private static void verifyStars(boolean zh, Path original, Path translated) throws Exception {
        var english = stars(original);
        var chinese = stars(translated);
        check(english.keySet(), chinese.keySet(), "star IDs");
        for (var entry : english.entrySet()) {
            String name = entry.getValue();
            String prefix = name.substring(0, name.indexOf(' ')).toLowerCase(Locale.ROOT);
            check(zh ? null : prefix, color(name), name);
            String localized = chinese.get(entry.getKey());
            check(null, color(localized), localized);
        }
        check(zh ? "蓝" : null, color("蓝 恒星"), "spaced star");
        check(zh ? "红" : null, color("红 巨星"), "spaced giant");
        check(zh ? "蓝" : null, color("蓝 超巨星"), "spaced supergiant");
        check(zh ? "红 恒星" : "red star", color(zh ? "红 矮星 恒星" : "red dwarf star"), "first branch");
        check(zh ? "红群" : "redfish", color(zh ? "红 巨星群" : "red starfish"), "substring");
        check(zh ? "" : null, color(" 恒星"), "empty is distinct from null");
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 4 || !Set.of("en", "zh").contains(args[1])) {
            throw new IllegalArgumentException("<api.jar> <en|zh> <original planets.json> <translated planets.json>");
        }
        Locale.setDefault(Locale.ROOT);
        for (Class<?> cls : new Class<?>[]{MarkovNames.class, BreadcrumbSpecial.class, PlanetAPI.class, PlanetSpecAPI.class}) {
            Path loaded = Path.of(cls.getProtectionDomain().getCodeSource().getLocation().toURI());
            check(Path.of(args[0]).toRealPath(), loaded.toRealPath(), cls.getName());
        }
        boolean zh = args[1].equals("zh");
        verifyFilter(zh);
        verifySamples(zh);
        verifyStars(zh, Path.of(args[2]), Path.of(args[3]));
        System.out.println("PASS name operands " + args[1] + ": blocked=" + MarkovNames.blocked.size()
                + " English star matches=" + (zh ? 0 : 11) + " Chinese star matches=0");
    }
}
