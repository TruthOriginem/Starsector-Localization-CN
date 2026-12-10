import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.econ.MarketAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.impl.campaign.rulecmd.salvage.AddBarEvent;
import com.fs.starfarer.api.util.Misc.Token;
import java.awt.Color;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.Base64;
import java.util.List;
import java.util.Map;
import java.util.Objects;

/** Uses only an isolated temporary bar-event collection, without running a campaign. */
public final class VerifyBarEventLiterals {
    private final AddBarEvent plugin = new AddBarEvent();
    private final AddBarEvent.TempBarEvents events = new AddBarEvent.TempBarEvents();
    private final InteractionDialogAPI dialog;

    VerifyBarEventLiterals() {
        var rules = VerifyAddTextSmall.proxy(RulesAPI.class, (p, m, a) -> {
            if (!m.getName().equals("performTokenReplacement")) throw new AssertionError(m);
            return a[1];
        });
        Global.setSector(VerifyAddTextSmall.proxy(SectorAPI.class, (p, m, a) -> {
            if (!m.getName().equals("getRules")) throw new AssertionError(m);
            return rules;
        }));
        Global.setSettings(VerifyAddTextSmall.proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getColor" -> new Color(a[0].hashCode());
            default -> throw new AssertionError(m);
        }));
        var memory = VerifyAddTextSmall.proxy(MemoryAPI.class, (p, m, a) -> {
            if (!m.getName().equals("get") || !AddBarEvent.KEY.equals(a[0])) {
                throw new AssertionError(m);
            }
            return events;
        });
        var market = VerifyAddTextSmall.proxy(MarketAPI.class, (p, m, a) -> {
            if (!m.getName().equals("getMemoryWithoutUpdate")) throw new AssertionError(m);
            return memory;
        });
        var target = VerifyAddTextSmall.proxy(SectorEntityToken.class, (p, m, a) -> {
            if (!m.getName().equals("getMarket")) throw new AssertionError(m);
            return market;
        });
        dialog = VerifyAddTextSmall.proxy(InteractionDialogAPI.class, (p, m, a) -> {
            if (!m.getName().equals("getInteractionTarget")) throw new AssertionError(m);
            return target;
        });
    }

    AddBarEvent.BarEventData execute(String rule, String id, List<Token> params) {
        VerifyAddTextSmall.check(plugin.execute(rule, dialog, params, Map.of()), rule + ": return");
        VerifyAddTextSmall.check(events.events.keySet().equals(java.util.Set.of(id)), rule + ": id");
        var event = events.events.get(id);
        VerifyAddTextSmall.check(event.optionId.equals(id), rule + ": dispatch id");
        return event;
    }

    public static void main(String[] args) throws Exception {
        VerifyAddTextSmall.check(args.length == 1, "usage: VerifyBarEventLiterals display-commands.tsv");
        VerifyAddTextSmall.bootParser();
        var command = Class.forName("com.fs.starfarer.campaign.rules.A");
        var ctor = command.getConstructor(String.class);
        var params = command.getMethod("getCommandParams");
        var commandClass = command.getMethod("getCommandClass");
        int count = 0;
        String pluginName = AddBarEvent.class.getName();
        for (String line : Files.readAllLines(Path.of(args[0]), StandardCharsets.UTF_8)) {
            var f = Arrays.stream(line.split("\t", -1))
                    .map(v -> new String(Base64.getDecoder().decode(v), StandardCharsets.UTF_8))
                    .toArray(String[]::new);
            VerifyAddTextSmall.check(f.length == 7, line);
            var fixture = new VerifyBarEventLiterals();
            var original = ctor.newInstance(f[1].trim());
            var translated = ctor.newInstance(f[2].trim());
            VerifyAddTextSmall.check(pluginName.equals(commandClass.invoke(original))
                    && pluginName.equals(commandClass.invoke(translated)), f[0] + ": command");
            @SuppressWarnings("unchecked") var oldArgs = (List<Token>) params.invoke(original);
            @SuppressWarnings("unchecked") var newArgs = (List<Token>) params.invoke(translated);
            int size = f[4].isEmpty() ? 3 : 4;
            VerifyAddTextSmall.check(oldArgs.size() == size && newArgs.size() == size,
                    f[0] + ": args");
            var before = fixture.execute(f[0], f[3], oldArgs);
            var after = fixture.execute(f[0], f[3], newArgs);
            VerifyAddTextSmall.check(before != after && after.option.equals(f[5])
                    && after.blurb.equals(f[6]) && before.blurb.isEmpty() == after.blurb.isEmpty()
                    && Objects.equals(before.optionColor, after.optionColor), f[0] + ": display");
            count++;
        }
        VerifyAddTextSmall.check(count > 0, "no cases");
        System.out.println("Verified RC9 AddBarEvent registration and overwrite: " + count);
    }
}
