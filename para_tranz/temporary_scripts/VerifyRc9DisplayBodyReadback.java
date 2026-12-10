import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import org.json.JSONArray;
import org.json.JSONObject;

/** RC9 shipped reader/normalizer/parser; compare semantic fields, not just CSV bytes. */
public final class VerifyRc9DisplayBodyReadback {
    private static void check(boolean ok, String reason) {
        if (!ok) throw new AssertionError(reason);
    }

    private static Set<String> keys(JSONObject row) {
        var keys = new HashSet<String>();
        for (var it = row.keys(); it.hasNext();) keys.add((String) it.next());
        return keys;
    }

    private static Map<String, JSONObject> parse(Path path) throws Exception {
        var read = Class.forName("com.fs.starfarer.loading.LoadingUtils")
                .getMethod("o00000", InputStream.class);
        var normalize = Class.forName("com.fs.starfarer.loading.SpecStore")
                .getMethod("Ó00000", String.class);
        var csv = Class.forName("com.fs.starfarer.loading.G").getMethod("super", String.class);
        String nativeText;
        try (var in = Files.newInputStream(path)) {
            nativeText = (String) normalize.invoke(null, read.invoke(null, in));
        }
        var joined = new String(Files.readAllBytes(path), StandardCharsets.UTF_8);
        // The shipped reader also drops CR from CRLF; preserve that known behavior.
        check(nativeText.equals(normalize.invoke(null, joined.replace("\r\n", "\n"))),
                "RC9 UTF-8 read boundary disagrees with contiguous decoding: " + path);
        var rows = (JSONArray) csv.invoke(null, nativeText);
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

    public static void main(String[] args) throws Exception {
        check(args.length == 3, "baseline.csv localized.csv expected-rule-ids.txt");
        VerifyAddTextSmall.bootParser();
        var expected = Files.readAllLines(Path.of(args[2]));
        var ids = new HashSet<>(expected);
        check(!ids.isEmpty() && ids.size() == expected.size(), "invalid target inventory");
        var before = parse(Path.of(args[0]));
        var after = parse(Path.of(args[1]));
        check(before.size() == 10627 && before.keySet().equals(after.keySet()),
                "native RC9 rule IDs changed");
        var changed = new HashSet<String>();
        for (var entry : before.entrySet()) {
            var id = entry.getKey();
            var a = entry.getValue();
            var b = after.get(id);
            check(keys(a).equals(keys(b)), id + ": fields changed");
            for (var field : keys(a)) {
                if (!a.getString(field).equals(b.getString(field))) {
                    check(field.equals("text") && ids.contains(id), id + ": unexpected " + field);
                    changed.add(id);
                }
            }
        }
        check(changed.equals(ids), "approved rule missing from native diff");
        System.out.printf("PASS RC9 native readback: %d rule IDs; exactly %d text changes.%n",
                before.size(), changed.size());
    }
}
