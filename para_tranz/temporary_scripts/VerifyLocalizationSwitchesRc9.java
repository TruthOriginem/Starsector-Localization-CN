import java.util.Set;

import com.fs.starfarer.loading.LoadingUtils;

/** Reads RC9's real settings resource and boolean accessor without launching the game. */
public final class VerifyLocalizationSwitchesRc9 {
    private static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 3, "usage: <core or overlay path> <false|true> <palette size>");
        check(Set.of("true", "false").contains(args[1]), "invalid expected boolean");
        boolean expected = Boolean.parseBoolean(args[1]);
        var registry = Class.forName("com.fs.util.C");
        registry.getMethod("o00000", String.class, boolean.class, Object.class)
                .invoke(registry.getMethod("Object").invoke(null), args[0], true, null);
        var config = LoadingUtils.o00000("data/config/settings.json", Set.of());
        check(config.getJSONObject("designTypeColors").length() == Integer.parseInt(args[2]),
                "wrong palette size");
        check(!config.has("cnTranslationCreditsStringOverride"), "unexpected credits override");
        var settings = Class.forName("com.fs.starfarer.settings.StarfarerSettings");
        var configField = settings.getDeclaredField("öØ0000");
        configField.setAccessible(true);
        configField.set(null, config);
        var getBoolean = settings.getMethod("Õ00000", String.class);
        for (String key : Set.of("cjkMode", "showCNTranslationCredits")) {
            check(config.getBoolean(key) == expected, key + " parsed value mismatch: " + config.get(key));
            check(Boolean.valueOf(expected).equals(getBoolean.invoke(null, key)), key + " accessor mismatch");
        }
        System.out.printf("RC9 settings parser and accessor: cjkMode=%s, showCNTranslationCredits=%s, palette=%s%n",
                expected, expected, args[2]);
    }
}
