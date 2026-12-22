import com.fs.starfarer.loading.ResourceLoaderState;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.nio.file.Path;
import java.util.List;
import org.json.JSONObject;

/** Reads the actual RC9 mission specs without starting the game or loading a save. */
public final class VerifyMissionDifficulty {
    private static final String[][] FIELDS = {
        {"id", "\u00d500000"}, {"background", "Object"}, {"extra1", "\u00f600000"},
        {"extra2", "\u00d200000"}, {"icon", "\u00d400000"}, {"difficulty", "o00000"},
        {"title", "\u00d800000"}, {"briefing", "int"}, {"extras", "return"},
    };

    public static void main(String[] args) throws Exception {
        Class<?> res = Class.forName("com.fs.util.C");
        Object registry = res.getMethod("Object").invoke(null);
        ((List<?>) res.getMethod("\u00d400000").invoke(registry)).clear();
        res.getMethod("\u00d500000", String.class)
            .invoke(registry, Path.of(args[0]).toAbsolutePath().toString());
        for (int i = 1; i < args.length; i++) {
            res.getMethod("o00000", String.class, boolean.class, Object.class)
                .invoke(registry, Path.of(args[i]).toAbsolutePath().toString(), true, null);
        }
        Class<?> store = Class.forName("com.fs.starfarer.loading.SpecStore");
        Method read = store.getDeclaredMethod("\u00d500000", ResourceLoaderState.class);
        read.setAccessible(true);
        read.invoke(null, new ResourceLoaderState());
        Field missions = store.getDeclaredField("class");
        missions.setAccessible(true);
        for (Object mission : (List<?>) missions.get(null)) {
            JSONObject row = new JSONObject();
            Class<?> type = mission.getClass();
            for (String[] field : FIELDS) {
                Object value = type.getMethod(field[1]).invoke(mission);
                row.put(field[0], value == null ? JSONObject.NULL : value);
            }
            Field script = type.getDeclaredField("\u00d300000");
            script.setAccessible(true);
            row.put("script", script.get(mission));
            System.out.println("MISSION " + row);
        }
    }
}
