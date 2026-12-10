import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.loading.Description;
import com.fs.starfarer.api.loading.Description.Type;
import java.nio.file.*;
import java.lang.reflect.Proxy;
import java.util.Collection;
import java.util.List;
import org.apache.log4j.BasicConfigurator;
import org.apache.log4j.Level;
import org.apache.log4j.Logger;
public final class VerifyCoronalGallery {
    private static void check(boolean condition, String message) { if (!condition) throw new AssertionError(message); }
    static Description get(Class<?> store, String id, Type type) throws Exception {
        return (Description) store.getMethod("super", String.class, Type.class, boolean.class).invoke(null, id, type, true);
    }
    static void run(Path source, int mode) throws Exception {
        var resources = Class.forName("com.fs.util.C");
        var registry = resources.getMethod("Object").invoke(null);
        ((List<?>) resources.getMethod("Ô00000").invoke(registry)).clear();
        resources.getMethod("Õ00000", String.class).invoke(registry, source.toAbsolutePath().toString());
        var store = Class.forName("com.fs.starfarer.loading.SpecStore");
        ((Collection<?>) store.getMethod("String", Class.class).invoke(null, Description.class)).clear();
        var loader = store.getDeclaredMethod("ø00000");
        loader.setAccessible(true);
        loader.invoke(null);
        var interior = get(store,"coronal_tap",Type.GALLERY);
        var exterior = get(store,"coronal_tap2",Type.GALLERY);
        var custom = get(store,"coronal_tap",Type.CUSTOM);
        check(exterior != null && custom != null, "Missing active Exterior/CUSTOM sibling");
        check((mode == 0) == (interior != null), "Unexpected Interior presence in " + source);
        if (mode == 0) {
            check(interior.getText1().contains("Interior"), "Not the old Interior title");
            check(interior.getText2().equals(exterior.getText2()), "Different historic body");
        } else if (mode == 1) {
            check(exterior.getText1().contains("Exterior"), "Not the active Exterior title");
            check(custom.getText1().contains("proper shut-down"), "Different CUSTOM caller text");
        } else {
            check(exterior.getText1().codePoints().anyMatch(cp -> Character.UnicodeScript.of(cp) == Character.UnicodeScript.HAN), "Exterior lost the translated title");
            check(exterior.getText2().codePoints().anyMatch(cp -> Character.UnicodeScript.of(cp) == Character.UnicodeScript.HAN), "Exterior lost the translated body");
        }
        System.out.printf("%s: Interior=%s; Exterior and CUSTOM are independently loaded%n", mode, interior != null);
    }
    public static void main(String[] args) throws Exception {
        check(args.length == 3, "Usage: VerifyCoronalGallery <RC8 core> <RC9 stock core> <RC9 merged overlay>");
        BasicConfigurator.configure(); Logger.getRootLogger().setLevel(Level.ERROR);
        Global.setSettings((SettingsAPI) Proxy.newProxyInstance(SettingsAPI.class.getClassLoader(),new Class<?>[]{SettingsAPI.class},(p,m,a) -> {
            if (m.getName().equals("isDevMode")) return false;
            throw new AssertionError(m);
        }));
        for(int i=0;i<args.length;i++) run(Path.of(args[i]),i);
    }
}
