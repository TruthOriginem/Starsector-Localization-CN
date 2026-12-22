import com.fs.util.C;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.json.JSONArray;
import org.json.JSONObject;

/** Compare each RC9 rule's fields against contiguous UTF-8 and the approved diff. */
public final class VerifyRc9DisplayBodyReadback {
    private static final Set<String> DISPLAY_FIELDS = Set.of("text", "options", "script");
    private record Site(String id, String field) {}

    private static final String RULES = "data/campaign/rules.csv";

    private static void check(boolean ok, String reason) {
        if (!ok) throw new AssertionError(reason);
    }

    private static Set<String> keys(JSONObject row) {
        var keys = new HashSet<String>();
        for (var it = row.keys(); it.hasNext();) keys.add((String) it.next());
        return keys;
    }

    private static Map<String, JSONObject> index(JSONArray rows) throws Exception {
        var indexed = new HashMap<String, JSONObject>();
        for (int n = 0; n < rows.length(); n++) {
            var row = rows.getJSONObject(n);
            var id = row.optString("id");
            if (!id.isEmpty() && !id.startsWith("#")) {
                check(indexed.put(id, row) == null, "duplicate id " + id);
            }
        }
        return indexed;
    }

    private static Map<String, JSONObject> parse(Path path, Path isolatedRoot) throws Exception {
        var loading = Class.forName("com.fs.starfarer.loading.LoadingUtils");
        var normalize = Class.forName("com.fs.starfarer.loading.SpecStore")
                .getMethod("Ó00000", String.class);
        var csv = Class.forName("com.fs.starfarer.loading.G").getMethod("super", String.class);
        var joined = new String(Files.readAllBytes(path), StandardCharsets.UTF_8).replace("\r", "");
        if (joined.startsWith("\ufeff")) joined = joined.substring(1);
        var expected = (String) normalize.invoke(null, joined);
        if (isolatedRoot == null) {
            var read = loading.getMethod("o00000", InputStream.class);
            String nativeText = (String) normalize.invoke(null, read.invoke(null, Files.newInputStream(path)));
            check(nativeText.equals(expected), "RC9 UTF-8 read boundary disagrees with contiguous decoding: " + path);
            return index((JSONArray) csv.invoke(null, nativeText));
        }

        var resolved = isolatedRoot.resolve(RULES);
        Files.copy(path, resolved, StandardCopyOption.REPLACE_EXISTING);
        var merge = loading.getMethod("o00000", List.class, String.class, boolean.class, boolean.class);
        var actual = index((JSONArray) merge.invoke(null, List.of("id"), RULES, true, true));
        var reference = index((JSONArray) csv.invoke(null, expected));
        check(actual.keySet().equals(reference.keySet()), "CSV merger IDs disagree with contiguous decoding: " + path);
        var provenance = (isolatedRoot + "/" + RULES).replace('\\', '/');
        for (var entry : actual.entrySet()) {
            String id = entry.getKey();
            JSONObject row = entry.getValue();
            var source = row.getString("fs_rowSource").replace('\\', '/');
            check(provenance.equals(source), id + ": unexpected resolver source " + source);
            row.remove("fs_rowSource");
            var oracle = reference.get(id);
            check(keys(row).equals(keys(oracle)), id + ": CSV merger fields changed");
            for (var field : keys(oracle)) {
                check(row.getString(field).equals(oracle.getString(field)),
                        id + ": CSV merger disagrees with contiguous decoding in " + field);
            }
        }
        return actual;
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 3 || args.length == 5,
                "baseline.csv localized.csv expected-sites.tsv [rebuilt-obf.jar scratch-dir]");
        VerifyAddTextSmall.bootParser();
        Path scratch = null;
        if (args.length == 5) {
            var loading = Class.forName("com.fs.starfarer.loading.LoadingUtils");
            var loadedFrom = Path.of(loading.getProtectionDomain().getCodeSource().getLocation().toURI());
            check(Files.isSameFile(loadedFrom, Path.of(args[3])), "game loader did not come from the rebuilt Jar");
            loading.getDeclaredMethod("fossic$readCampaignRulesText", InputStream.class, String.class);
            scratch = Path.of(args[4]).resolve("isolated-data");
            Files.createDirectories(scratch.resolve(RULES).getParent());
            // The resolver stores source roots; register exactly one and replace only its fixture file.
            C.Object().Õ00000(scratch.toString());
        }
        var expected = new HashSet<Site>();
        for (String line : Files.readAllLines(Path.of(args[2]))) {
            var cols = line.split("\t", -1);
            // Legacy body manifests provide IDs only, and can still change only text.
            String field = cols.length == 1 ? "text" : cols[1];
            check(cols.length <= 2 && !cols[0].isBlank() && DISPLAY_FIELDS.contains(field)
                    && expected.add(new Site(cols[0], field)), "invalid target site: " + line);
        }
        check(!expected.isEmpty(), "empty target inventory");
        var before = parse(Path.of(args[0]), scratch);
        var after = parse(Path.of(args[1]), scratch);
        check(before.size() == 10627 && before.keySet().equals(after.keySet()), "native RC9 rule IDs changed");
        var changed = new HashSet<Site>();
        for (var entry : before.entrySet()) {
            var id = entry.getKey();
            var a = entry.getValue();
            var b = after.get(id);
            check(keys(a).equals(keys(b)), id + ": fields changed");
            for (var field : keys(a)) {
                if (!a.getString(field).equals(b.getString(field))) {
                    var site = new Site(id, field);
                    check(expected.contains(site), id + ": unexpected " + field);
                    changed.add(site);
                }
            }
        }
        check(changed.equals(expected), "approved field missing from native diff");
        String kind = expected.stream().allMatch(site -> site.field().equals("text")) ? "text" : "display field";
        System.out.printf("PASS RC9 %s readback: %d rule IDs; exactly %d %s changes.%n",
                scratch == null ? "native" : "patched merger", before.size(), changed.size(), kind);
    }
}
