import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Set;
import org.json.JSONObject;
import com.fs.starfarer.loading.LoadingUtils;

/** Native RC9 SpecStore readback probe for data/config/tag_data.json. */
public final class VerifyIntelTagsRc9 {
    public static void main(String[] args) throws Exception {
        if (args.length != 3) {
            throw new IllegalArgumentException("usage: <core> <overlay> <expected-json>");
        }
        var registry = Class.forName("com.fs.util.C");
        var resources = registry.getMethod("Object").invoke(null);
        registry.getMethod("\u00d500000", String.class).invoke(resources, args[0]);
        registry.getMethod("o00000", String.class, boolean.class, Object.class)
                .invoke(resources, args[1], true, null);
        var settings = LoadingUtils.o00000("data/config/settings.json", Set.of());
        var settingsClass = Class.forName("com.fs.starfarer.settings.StarfarerSettings");
        var config = settingsClass.getDeclaredField("\u00f6\u00d80000");
        var graphics = settingsClass.getDeclaredField("\u00f6\u00d30000");
        config.setAccessible(true);
        graphics.setAccessible(true);
        config.set(null, settings);
        graphics.set(null, settings.getJSONObject("graphics"));

        var store = Class.forName("com.fs.starfarer.loading.SpecStore");
        var loaderState = Class.forName("com.fs.starfarer.loading.ResourceLoaderState");
        store.getMethod("\u00d300000", loaderState).invoke(null, (Object) null);
        var specType = Class.forName("com.fs.starfarer.loading.ooOO");
        var lookup = store.getMethod("super", Class.class, String.class, boolean.class);
        var actualCount = ((java.util.Collection<?>) store.getMethod("super", Class.class)
                .invoke(null, specType)).size();
        var expected = new JSONObject(Files.readString(Path.of(args[2])));
        if (expected.length() != actualCount) {
            throw new AssertionError("unexpected spec count " + actualCount);
        }
        for (var it = expected.keys(); it.hasNext();) {
            String id = (String) it.next();
            var spec = lookup.invoke(null, specType, id, true);
            var entry = expected.getJSONObject(id);
            boolean hasColor = entry.has("color");
            Object actualColor = spec == null ? null : specType.getMethod("\u00d400000").invoke(spec);
            if (spec == null
                    || !id.equals(specType.getMethod("\u00d500000").invoke(spec))
                    || !entry.getString("name").equals(specType.getMethod("Object").invoke(spec))
                    || (float) specType.getMethod("return").invoke(spec) != (float) entry.optDouble("width", 0)
                    || (float) specType.getMethod("\u00d200000").invoke(spec) != (float) entry.optDouble("sort", 0)
                    || (boolean) specType.getMethod("o00000").invoke(spec) != entry.optBoolean("putFirst", false)
                    || (hasColor ? actualColor == null : actualColor != null)) {
                throw new AssertionError("unexpected spec for " + id);
            }
        }
        for (String heldId : new String[] { "Commission", "Comm sniffers" }) {
            if (lookup.invoke(null, specType, heldId, true) != null) {
                throw new AssertionError("held spec added: " + heldId);
            }
        }
        System.out.println("INTEL_TAG_SPEC_OK count=" + actualCount);
    }
}
