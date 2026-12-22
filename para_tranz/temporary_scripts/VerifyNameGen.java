import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.impl.campaign.procgen.NameGenData;
import com.fs.starfarer.api.impl.campaign.procgen.ProcgenUsedNames;
import com.fs.starfarer.api.impl.campaign.procgen.StarSystemGenerator.LagrangePointType;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;
import org.apache.log4j.BasicConfigurator;
import org.apache.log4j.Level;
import org.apache.log4j.Logger;

// RC9-only regression; the obfuscated entry points are not part of the migration format.
public final class VerifyNameGen {
    private static final String FILE = "data/campaign/procgen/name_gen_data.csv";
    private static final String SEP = "_|_";
    private final Map<String, Object> persistent = new HashMap<>();
    private List<NameGenData> pool = List.of();

    private VerifyNameGen() {
        Global.setSector(VerifyAddTextSmall.proxy(SectorAPI.class, (p, m, a) -> {
            if (m.getName().equals("getPersistentData")) return persistent;
            throw new AssertionError(m);
        }));
        Global.setSettings(VerifyAddTextSmall.proxy(SettingsAPI.class, (p, m, a) -> {
            if (m.getName().equals("getAllSpecs") && a[0] == NameGenData.class) return pool;
            if (m.getName().equals("isDevMode")) return false;
            throw new AssertionError(m);
        }));
    }

    private static void check(boolean condition, String context) {
        VerifyAddTextSmall.check(condition, context);
    }

    @SuppressWarnings("unchecked")
    private static Map<String, NameGenData> load(Path root) throws Exception {
        check(Files.isRegularFile(root.resolve(FILE)), root.toString());
        var resources = Class.forName("com.fs.util.C");
        var registry = resources.getMethod("Object").invoke(null);
        ((List<?>) resources.getMethod("Ô00000").invoke(registry)).clear();
        resources.getMethod("Õ00000", String.class).invoke(registry, root.toAbsolutePath().toString());
        var store = Class.forName("com.fs.starfarer.loading.SpecStore");
        var state = Class.forName("com.fs.starfarer.loading.ResourceLoaderState");
        var factory = Class.forName("com.fs.starfarer.loading.SpecStore$9").getDeclaredConstructor();
        factory.setAccessible(true);
        var callback = Class.forName("com.fs.starfarer.loading.SpecStore$o");
        var loader = store.getDeclaredMethod("super", List.class, String.class, Class.class, state, callback);
        loader.setAccessible(true);
        var keys = (Collection<String>) store.getMethod("String", Class.class).invoke(null, NameGenData.class);
        keys.clear();
        // NameGenData is instantiated by the real spec loader via the same callback as on startup.
        loader.invoke(null, List.of("name", "tags"), FILE, NameGenData.class, null, factory.newInstance());
        var get = store.getMethod("super", Class.class, String.class);
        var result = new HashMap<String, NameGenData>();
        for (var key : keys) result.put(key, (NameGenData) get.invoke(null, NameGenData.class, key));
        return result;
    }

    private static String read64(String data) {
        return new String(Base64.getDecoder().decode(data), StandardCharsets.UTF_8);
    }

    private static List<Object> attributes(NameGenData data) {
        return Arrays.asList(data.getSecondary(), data.getTags(), data.getParents(), data.getFrequency(), data.isReusable());
    }

    private static NameGenData named(Map<String, NameGenData> pool, String name) {
        var matches = pool.values().stream().filter(spec -> spec.getName().equals(name)).toList();
        check(matches.size() == 1, "Expected unique loaded name: " + name);
        return matches.get(0);
    }

    private void verify(Path original, Path localized, Path witness) throws Exception {
        var baseline = load(original);
        var localizedSpecs = load(localized);
        var expected = new HashSet<>(baseline.keySet());
        var changes = new HashMap<String, String>();
        for (var row : Files.readAllLines(witness, StandardCharsets.UTF_8)) {
            var fields = row.split("\t", -1);
            check(fields.length == 5, "Witness columns");
            var before = read64(fields[2]);
            var after = read64(fields[4]);
            var source = named(baseline, before);
            var sourceKeys = baseline.keySet().stream().filter(k -> k.startsWith(before + SEP)).toList();
            check(sourceKeys.size() == 1, "Expected unique load key: " + before);
            var oldKey = sourceKeys.get(0);
            var newKey = after + oldKey.substring(before.length());
            check(expected.remove(oldKey) && expected.add(newKey), "Spec key collision: " + newKey);
            check(changes.put(oldKey, newKey) == null, oldKey);
            var actual = localizedSpecs.get(newKey);
            check(actual != null && actual.getName().equals(after), newKey);
            check(attributes(source).equals(attributes(actual)), "Spec metadata changed: " + newKey);
            persistent.clear();
            pool = List.of(actual);
            var tag = actual.getTags().iterator().next();
            var parent = actual.getParents().stream().findFirst().orElse("TestParent");
            var result = ProcgenUsedNames.pickName(tag, parent, LagrangePointType.L4);
            check(result != null && result.spec == actual, "Not selectable: " + newKey);
            check(result.nameWithRomanSuffixIfAny.equals(after.replace("$parent", parent).replace("$L", "L4")),
                    "Unexpected expanded name: " + newKey);
        }
        check(changes.size() == 35, "Expected 35 migrated names");
        check(expected.equals(localizedSpecs.keySet()), "Unexpected spec key delta");
        for (var e : baseline.entrySet()) {
            var actual = localizedSpecs.get(changes.getOrDefault(e.getKey(), e.getKey()));
            check(attributes(e.getValue()).equals(attributes(actual)), "Spec metadata changed: " + e.getKey());
            if (!changes.containsKey(e.getKey())) check(e.getValue().getName().equals(actual.getName()), e.getKey());
        }
        var bridge = named(localizedSpecs, "奈何桥");
        pool = List.of(bridge, named(localizedSpecs, "星环结构"));
        persistent.clear();
        check(ProcgenUsedNames.pickName("ring", "Diyu", null).spec == bridge, "Diyu priority");
        check(ProcgenUsedNames.pickName("ring", "AnotherParent", null).spec != bridge, "Diyu guard");
        var belt = named(localizedSpecs, "小行星带");
        var field = named(localizedSpecs, "小行星群");
        pool = List.of(belt, field);
        check(belt.isReusable() && !field.isReusable(), "Terrain reuse flags");
        for (var first : pool) {
            persistent.clear();
            var second = first == belt ? field : belt;
            ProcgenUsedNames.notifyUsed(first.getName());
            check(ProcgenUsedNames.isUsed(first.getName()) && !ProcgenUsedNames.isUsed(second.getName()),
                    "Shared terrain occupancy");
            check(ProcgenUsedNames.pickName(second.getTags().iterator().next(), null, null).spec == second,
                    "Cross-tag terrain blocked");
        }
        System.out.printf("RC9 SpecStore: %d specs; 35 predictably selected and expanded; parent and occupancy passed%n",
                baseline.size());
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 3) throw new IllegalArgumentException("original-core translated-overlay name-gen.tsv");
        BasicConfigurator.configure();
        Logger.getRootLogger().setLevel(Level.WARN);
        new VerifyNameGen().verify(Path.of(args[0]), Path.of(args[1]), Path.of(args[2]));
    }
}
