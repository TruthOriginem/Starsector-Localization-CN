import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.impl.campaign.rulecmd.SetEnabled;
import com.fs.starfarer.api.impl.campaign.rulecmd.SetTooltip;
import com.fs.starfarer.api.util.Misc.Token;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;

public final class VerifyRuleTooltip {
    static void check(boolean yes, String description) { VerifyAddTextSmall.check(yes, description); }
    static <T> T proxy(Class<T> cls, java.lang.reflect.InvocationHandler h) { return VerifyAddTextSmall.proxy(cls,h); }

    public static void main(String[] argv) throws Exception {
        VerifyAddTextSmall.bootParser();
        Global.setSettings(proxy(com.fs.starfarer.api.SettingsAPI.class, (p,m,a) -> switch(m.getName()) {
            case "getBoolean" -> false;
            case "getInt" -> 1;
            case "getFloat" -> 1f; case "getColor" -> new java.awt.Color(a[0].hashCode());
            default -> throw new AssertionError(m);
        }));
        var rules = proxy(RulesAPI.class, (p,m,a) -> {
            check(m.getName().equals("performTokenReplacement"), m.toString());
            check(!((String) a[1]).contains("$"), "a placeholder reached literal-only proof");
            return a[1];
        });
        Global.setSector(proxy(SectorAPI.class, (p,m,a) -> {
            check(m.getName().equals("getRules"), m.toString());
            return rules;
        }));
        var effects = new ArrayList<List<?>>();
        var panel = proxy(OptionPanelAPI.class, (p,m,a) -> {
            check(Set.of("setTooltip", "setEnabled").contains(m.getName()), m.toString());
            effects.add(List.of(m.getName(), a[0], a[1])); return null;
        });
        var dialog = proxy(InteractionDialogAPI.class, (p,m,a) -> switch(m.getName()) {
            case "getOptionPanel" -> panel;
            case "getInteractionTarget" -> null;
            default -> throw new AssertionError(m);
        });
        var expr = Class.forName("com.fs.starfarer.campaign.rules.A");
        var ctor = expr.getConstructor(String.class);
        var params = expr.getMethod("getCommandParams");
        var className = expr.getMethod("getCommandClass");
        int tooltips = 0, enables = 0;
        for (var line : Files.readAllLines(Path.of(argv[0]), StandardCharsets.UTF_8)) {
            var row = Arrays.stream(line.split("\t", -1)).map(s -> new String(Base64.getDecoder().decode(s), StandardCharsets.UTF_8)).toArray(String[]::new);
            var id = row[0];
            boolean enable = row[4].isEmpty();
            String event = enable ? "setEnabled" : "setTooltip";
            var plugin = enable ? new SetEnabled() : new SetTooltip();
            for (int i = 0; i < 2; i++) {
                var x = ctor.newInstance(row[1+i].strip());
                check(plugin.getClass().getName().equals(className.invoke(x)), id + ": command identity");
                @SuppressWarnings("unchecked") var tokens = (List<Token>) params.invoke(x);
                check(tokens.size() == 2 && row[3].equals(tokens.get(0).string) && tokens.get(1).isLiteral(), id+": token identity");
                effects.clear();
                check(plugin.execute(id,dialog,tokens,Map.of()), id+": return changed");
                check(effects.equals(List.of(List.of(event,row[3],enable ? false : row[4+i]))), id+": effect trace "+effects);
                effects.clear();
                check(!plugin.execute(id,null,tokens,Map.of()) && effects.isEmpty(), id+": null dialog branch");
            }
            if(enable) enables++; else tooltips++;
        }
        check(tooltips == 67 && enables == 52, "unexpected witness coverage");
        System.out.println("PASS RC9 expression parser and plugin calls: "+tooltips+" SetTooltip pairs; "+enables+" unchanged SetEnabled pairs; null dialog is inert");
    }
}
