import java.lang.reflect.Method;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Random;
import java.util.Set;
import java.util.TreeSet;
import org.json.JSONArray;
import org.json.JSONObject;

/** From the repository root or jar_pre_processing/, compare a patched English API Jar and its RC8 shadow. */
public final class VerifyAcademyDepartments {
    private static final Path SNAPSHOTS = Files.isDirectory(Path.of("jar_pre_processing"))
            ? Path.of("data/snapshots") : Path.of("../data/snapshots");

    private static final String OWNER =
            "com.fs.starfarer.api.impl.campaign.missions.academy.GADepartments";
    private static final String MODE =
            "com.fs.starfarer.api.impl.campaign.missions.hub.ReqMode";
    private static final String KEY_PREFIX = "starfarer.api.jar:"
            + "com/fs/starfarer/api/impl/campaign/missions/academy/GADepartments.class#";
    private static final Path TRANSLATIONS = SNAPSHOTS.resolve("starfarer.api.json");
    private static final String[] TAGS = {"social", "industrial", "military", "science", "weird"};
    private static final String UNKNOWN = "__unknown_probe_tag__";
    private static final long[] SEEDS = {0, 1, 2, 17, 99, 123456789};
    private static final int COUNT = 35;

    private record Entry(String name, Set<String> tags) {}

    private static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    private static Map<String, String> translations() throws Exception {
        String text = Files.readString(TRANSLATIONS, StandardCharsets.UTF_8);
        JSONArray rows = new JSONArray(text);
        Map<String, String> result = new LinkedHashMap<>();
        Set<String> translatedNames = new HashSet<>();
        for (int i = 0; i < rows.length(); i++) {
            JSONObject row = rows.getJSONObject(i);
            String key = row.getString("key");
            if (!key.startsWith(KEY_PREFIX)) continue;
            String original = row.getString("original");
            String translation = row.getString("translation");
            check(key.equals(KEY_PREFIX + JSONObject.quote(original)), "wrong v2 key: " + key);
            check(row.getString("context").contains("词条格式：v2"), "not v2: " + key);
            check(!original.isBlank() && !translation.isBlank(), "empty pair: " + key);
            check(!original.equals(translation), "untranslated: " + original);
            check(result.put(original, translation) == null, "duplicate original: " + original);
            check(translatedNames.add(translation), "duplicate translation: " + translation);
        }
        check(result.size() == COUNT, "expected 35 translation pairs, got " + result.size());
        return result;
    }

    private static final class Game implements AutoCloseable {
        final URLClassLoader loader;
        final Class<?> mode;
        final List<Entry> entries = new ArrayList<>();
        final Method byMode;
        final Method any;
        final Method all;

        Game(Path jar) throws Exception {
            URL json = JSONObject.class.getProtectionDomain().getCodeSource().getLocation();
            loader = new URLClassLoader(new URL[] {jar.toUri().toURL(), json},
                    ClassLoader.getPlatformClassLoader());
            Class<?> type = Class.forName(OWNER, true, loader);
            mode = Class.forName(MODE, true, loader);
            for (String tag : TAGS) {
                Object value = type.getField(tag.toUpperCase(Locale.ROOT)).get(null);
                check(tag.equals(value), "tag constant: " + tag);
            }
            for (Object item : (List<?>) type.getField("departments").get(null)) {
                Class<?> department = item.getClass();
                String name = (String) department.getField("name").get(item);
                Set<String> tags = new HashSet<>();
                for (Object tag : (Set<?>) department.getField("tags").get(item)) {
                    tags.add((String) tag);
                }
                entries.add(new Entry(name, Set.copyOf(tags)));
            }
            byMode = type.getMethod("pick", Random.class, mode, String[].class);
            any = type.getMethod("pick", Random.class, String[].class);
            all = type.getMethod("pickWithAllTags", Random.class, String[].class);
        }

        String select(Method method, Random random, Object modeValue, String[] tags)
                throws Exception {
            if (modeValue == null) return (String) method.invoke(null, random, tags);
            return (String) method.invoke(null, random, modeValue, tags);
        }

        @Override
        public void close() throws Exception {
            loader.close();
        }
    }

    private static void verifyRegistrations(Game en, Game zh, Map<String, String> pairs) {
        check(en.entries.size() == COUNT && zh.entries.size() == COUNT,
                "both registries must contain 35 entries");
        Set<String> names = new HashSet<>();
        Set<String> allTags = new HashSet<>();
        for (int i = 0; i < COUNT; i++) {
            Entry original = en.entries.get(i);
            Entry translated = zh.entries.get(i);
            check(names.add(original.name()), "duplicate registered name: " + original.name());
            check(!original.tags().isEmpty(), "missing tags: " + original.name());
            allTags.addAll(original.tags());
            check(original.tags().equals(translated.tags()), "tags or order mismatch at " + i);
            check(translated.name().equals(pairs.get(original.name())),
                    "translation or order mismatch at " + i + ": " + original.name());
        }
        check(names.equals(pairs.keySet()), "registered names differ from translation pairs");
        check(allTags.equals(Set.of(TAGS)), "unexpected registration tags: " + allTags);
    }

    private static boolean matches(String mode, Set<String> requested, Set<String> actual) {
        boolean all = actual.containsAll(requested);
        boolean any = !Collections.disjoint(requested, actual);
        return switch (mode) {
            case "ALL" -> all;
            case "ANY" -> any;
            case "NOT_ALL" -> !all;
            case "NOT_ANY" -> !any;
            default -> throw new AssertionError("unknown mode: " + mode);
        };
    }

    private static Set<String> request(int mask) {
        Set<String> tags = new LinkedHashSet<>();
        for (int i = 0; i < TAGS.length; i++) {
            if ((mask & (1 << i)) != 0) tags.add(TAGS[i]);
        }
        if ((mask & 32) != 0) tags.add(UNKNOWN);
        return tags;
    }

    private static List<Integer> candidates(List<Entry> entries, Set<String> tags,
            boolean requireAll) {
        List<Integer> result = new ArrayList<>();
        for (int i = 0; i < entries.size(); i++) {
            Set<String> actual = entries.get(i).tags();
            if (requireAll ? actual.containsAll(tags) : !Collections.disjoint(tags, actual)) {
                result.add(i);
            }
        }
        return result;
    }

    private static int verifyMode(Game en, Game zh, Set<String> tags, Set<Integer> reached)
            throws Exception {
        Object[] modes = en.mode.getEnumConstants();
        Object[] translatedModes = zh.mode.getEnumConstants();
        check(Arrays.toString(modes).equals(Arrays.toString(translatedModes)), "mode mismatch");
        check(modes.length == 4, "unexpected number of modes");
        String[] arguments = tags.toArray(String[]::new);
        for (int m = 0; m < modes.length; m++) {
            String mode = modes[m].toString();
            int index = 0;
            while (index < COUNT && !matches(mode, tags, en.entries.get(index).tags())) index++;
            if (index == COUNT) index = 0;
            reached.add(index);
            for (long seed : SEEDS) {
                String original = en.select(en.byMode, new Random(seed), modes[m], arguments);
                String translated = zh.select(zh.byMode, new Random(seed), translatedModes[m], arguments);
                check(original.equals(en.entries.get(index).name()), "mode " + mode + " " + tags);
                check(translated.equals(zh.entries.get(index).name()), "translated mode " + mode);
            }
        }
        return modes.length * SEEDS.length;
    }

    private static int verifySeeded(Game en, Game zh, Set<String> tags, boolean requireAll)
            throws Exception {
        List<Integer> candidates = candidates(en.entries, tags, requireAll);
        String[] arguments = tags.toArray(String[]::new);
        for (long seed : SEEDS) {
            String value = en.select(requireAll ? en.all : en.any, new Random(seed), null, arguments);
            int index = -1;
            for (int i = 0; i < COUNT; i++) {
                if (en.entries.get(i).name().equals(value)) index = i;
            }
            check(index >= 0 && (candidates.isEmpty() ? index == 0 : candidates.contains(index)),
                    "seeded selection: " + tags);
            String translated = zh.select(requireAll ? zh.all : zh.any,
                    new Random(seed), null, arguments);
            check(translated.equals(zh.entries.get(index).name()), "translated selection: " + tags);
        }
        return SEEDS.length;
    }

    private static Random controlled(float draw) {
        return new Random(0) {
            @Override public float nextFloat() { return draw; }
        };
    }

    private static int verifyIntervals(Game en, Game zh, Set<String> tags,
            boolean requireAll, Set<Integer> singleTagReached) throws Exception {
        List<Integer> candidates = candidates(en.entries, tags, requireAll);
        String[] arguments = tags.toArray(String[]::new);
        for (int position = 0; position < candidates.size(); position++) {
            float draw = (position + 0.5f) / candidates.size();
            int index = candidates.get(position);
            Method originalMethod = requireAll ? en.all : en.any;
            Method translatedMethod = requireAll ? zh.all : zh.any;
            String original = en.select(originalMethod, controlled(draw), null, arguments);
            String translated = zh.select(translatedMethod, controlled(draw), null, arguments);
            check(original.equals(en.entries.get(index).name()), "interval: " + tags + " " + index);
            check(translated.equals(zh.entries.get(index).name()), "translated interval: " + tags);
            if (tags.size() == 1 && !tags.contains(UNKNOWN)) singleTagReached.add(index);
        }
        return candidates.size();
    }

    private static void verifySelection(Game en, Game zh) throws Exception {
        Set<Integer> reached = new TreeSet<>();
        Set<Integer> singleTagReached = new TreeSet<>();
        int seeded = 0;
        int intervals = 0;
        for (int mask = 0; mask < 64; mask++) {
            Set<String> tags = request(mask);
            seeded += verifyMode(en, zh, tags, reached);
            for (boolean all : new boolean[] {false, true}) {
                seeded += verifySeeded(en, zh, tags, all);
                intervals += verifyIntervals(en, zh, tags, all, singleTagReached);
            }
        }
        check(singleTagReached.size() == COUNT, "single-tag coverage incomplete");
        System.out.println("Registrations and unique v2 pairs: " + COUNT);
        System.out.println("Seeded cases: " + seeded + "; controlled intervals: " + intervals);
        System.out.println("Single-tag coverage: " + singleTagReached.size());
        System.out.println("ReqMode returned / not returned by enumerated inputs:");
        for (int i = 0; i < COUNT; i++) {
            String state = reached.contains(i) ? "RETURNED " : "NOT RETURNED ";
            System.out.println(state + i + ": " + en.entries.get(i).name()
                    + " / " + zh.entries.get(i).name());
        }
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 2, "expected original-api.jar shadow-api.jar");
        Map<String, String> pairs = translations();
        try (Game en = new Game(Path.of(args[0])); Game zh = new Game(Path.of(args[1]))) {
            verifyRegistrations(en, zh, pairs);
            verifySelection(en, zh);
        }
    }
}
