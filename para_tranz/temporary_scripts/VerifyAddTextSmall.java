import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.impl.campaign.rulecmd.AddText;
import com.fs.starfarer.api.impl.campaign.rulecmd.AddTextSmall;
import com.fs.starfarer.api.impl.campaign.rulecmd.BaseCommandPlugin;
import com.fs.starfarer.api.util.Misc.Token;
import java.awt.Color;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Proxy;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Base64;
import java.util.List;
import java.util.Map;
import org.codehaus.janino.JavaSourceClassLoader;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/** Windows RC9 isolation fixture. Never executed or packaged by the project build. */
public final class VerifyAddTextSmall {
    private record Paragraph(String text, Color color) {}

    static <T> T proxy(Class<T> type, InvocationHandler handler) {
        return type.cast(Proxy.newProxyInstance(
                type.getClassLoader(), new Class<?>[] {type}, handler));
    }

    static void check(boolean ok, String context) {
        if (!ok) throw new AssertionError(context);
    }

    static void bootParser() throws ReflectiveOperationException, JSONException {
        // Initialize only the RC9 parser's command configuration and class resolver.
        var settings = Class.forName("com.fs.starfarer.settings.StarfarerSettings");
        var config = settings.getDeclaredField("öØ0000");
        config.setAccessible(true);
        var packages = new JSONArray();
        for (String suffix : List.of("", ".salvage", ".newgame", ".missions", ".academy")) {
            packages.put("com.fs.starfarer.api.impl.campaign.rulecmd" + suffix);
        }
        config.set(null, new JSONObject()
                .put("ruleCommandPackages", packages)
                .put("rules", new JSONArray())
                .put("devMode", false));
        var store = Class.forName("com.fs.starfarer.loading.scripts.ScriptStore");
        var loader = store.getDeclaredField("ø00000");
        loader.setAccessible(true);
        loader.set(null, new JavaSourceClassLoader(VerifyAddTextSmall.class.getClassLoader()));
    }

    private static InteractionDialogAPI isolatedDialog(List<Paragraph> output) {
        var panel = proxy(TextPanelAPI.class, (p, m, a) -> {
            if (m.getName().equals("addParagraph")) {
                output.add(new Paragraph((String) a[0], a.length == 2 ? (Color) a[1] : null));
            } else if (!m.getName().startsWith("setFont")) {
                throw new AssertionError(m);
            }
            return null;
        });
        var rules = proxy(RulesAPI.class, (p, m, a) -> {
            if (!m.getName().equals("performTokenReplacement")) throw new AssertionError(m);
            return a[1]; // Compare the actual pre-substitution value delivered to the text panel.
        });
        Global.setSector(proxy(SectorAPI.class, (p, m, a) -> {
            if (!m.getName().equals("getRules")) throw new AssertionError(m);
            return rules;
        }));
        Global.setSettings(proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getColor" -> new Color(a[0].hashCode());
            default -> throw new AssertionError(m);
        }));
        return proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getTextPanel" -> panel;
            case "getInteractionTarget" -> null;
            default -> throw new AssertionError(m);
        });
    }

    private static Paragraph render(BaseCommandPlugin plugin, List<Token> params, String id,
                                    InteractionDialogAPI dialog, List<Paragraph> output) {
        output.clear();
        check(plugin.execute(id, dialog, params, Map.of()), id + ": return value");
        check(output.size() == 1, id + ": paragraph count");
        return output.get(0);
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 1, "usage: VerifyAddTextSmall <add-text-small.tsv>");
        bootParser();
        var expression = Class.forName("com.fs.starfarer.campaign.rules.A");
        var ctor = expression.getConstructor(String.class);
        var params = expression.getMethod("getCommandParams");
        var command = expression.getMethod("getCommandClass");
        var output = new ArrayList<Paragraph>();
        var dialog = isolatedDialog(output);
        var small = new AddTextSmall();
        var normal = new AddText();
        int count = 0;
        for (String line : Files.readAllLines(Path.of(args[0]), StandardCharsets.UTF_8)) {
            var fields = Arrays.stream(line.split("\t", -1))
                    .map(s -> new String(Base64.getDecoder().decode(s), StandardCharsets.UTF_8))
                    .toArray(String[]::new);
            check(fields.length == 4, line);
            String id = fields[0];
            var old = ctor.newInstance(fields[1].trim());
            var patched = ctor.newInstance(fields[2].trim());
            BaseCommandPlugin plugin = switch (fields[1].trim().split("\\s+", 2)[0]) {
                case "AddText" -> normal;
                case "AddTextSmall" -> small;
                default -> throw new AssertionError("Unsupported display command: " + fields[1]);
            };
            var name = plugin.getClass().getName();
            check(name.equals(command.invoke(old)) && name.equals(command.invoke(patched)),
                    id + ": command name");
            @SuppressWarnings("unchecked") var a = (List<Token>) params.invoke(old);
            @SuppressWarnings("unchecked") var b = (List<Token>) params.invoke(patched);
            check(a.size() == b.size() && a.get(0).isLiteral() && b.get(0).isLiteral(),
                    id + ": parameter types");
            for (int i = 1; i < a.size(); i++) {
                check(a.get(i).type == b.get(i).type && a.get(i).string.equals(b.get(i).string),
                        id + ": parameter " + i);
            }
            var before = render(plugin, a, id, dialog, output);
            var after = render(plugin, b, id, dialog, output);
            check(b.get(0).string.equals(fields[3])
                    && after.equals(new Paragraph(fields[3], before.color())), id + ": paragraph");
            count++;
        }
        check(count > 0, "empty witness file");
        System.out.println("Verified actual RC9 parser + literal display commands: " + count + " commands");
    }
}
