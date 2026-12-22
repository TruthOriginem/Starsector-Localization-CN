import com.fs.starfarer.api.FactoryAPI;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.CommDirectoryAPI;
import com.fs.starfarer.api.campaign.CommDirectoryEntryAPI;
import com.fs.starfarer.api.campaign.FactionAPI;
import com.fs.starfarer.api.campaign.FleetDataAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.InteractionDialogPlugin;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.VisualPanelAPI;
import com.fs.starfarer.api.campaign.econ.MarketAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.characters.ImportantPeopleAPI;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.impl.campaign.FleetInteractionDialogPluginImpl;
import com.fs.starfarer.api.impl.campaign.RuleBasedInteractionDialogPluginImpl;
import com.fs.starfarer.api.impl.campaign.rulecmd.BeginConversation;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.api.util.Misc.Token;
import java.awt.Color;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Collection;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/** RC9 parser, BeginConversation and the actual vanilla dialog memory callback. */
public final class VerifyBeginConversation {
    private enum Lookup { IMPORTANT, MARKET, DIRECTORY, MISSING }

    private static void seed(Class<?> type, Object object, String field, Object value)
            throws ReflectiveOperationException {
        var member = type.getDeclaredField(field);
        member.setAccessible(true);
        member.set(object, value);
    }

    private static MemoryAPI memory() {
        return VerifyAddTextSmall.proxy(MemoryAPI.class, (p, m, a) -> { throw new AssertionError(m); });
    }

    @SuppressWarnings("unchecked")
    private static void run(String command, String body, Lookup lookup, boolean fleet) throws Exception {
        var parts = command.split("[ \\t]+");
        var id = parts[1];
        var minimal = parts.length >= 3 && Boolean.parseBoolean(parts[2]);
        var relationBar = parts.length < 4 || Boolean.parseBoolean(parts[3]);
        var type = Class.forName("com.fs.starfarer.campaign.rules.A");
        var expression = type.getConstructor(String.class).newInstance(command);
        VerifyAddTextSmall.check(BeginConversation.class.getName().equals(
                type.getMethod("getCommandClass").invoke(expression)), command);
        var params = (List<Token>) type.getMethod("getCommandParams").invoke(expression);
        VerifyAddTextSmall.check(params.size() == parts.length - 1, command);
        for (int i = 0; i < params.size(); i++) {
            var param = params.get(i);
            VerifyAddTextSmall.check(param.isLiteral() && param.string.equals(parts[i + 1]), command);
        }
        var rowType = Class.forName("com.fs.starfarer.campaign.rules.Object");
        var rule = (RuleAPI) rowType.getConstructor(String.class, String.class, String.class)
                .newInstance("sample", "Root", "");
        ((Collection<Object>) rowType.getMethod("getScript").invoke(rule)).add(expression);
        rule.getText().add(body);
        var trace = new ArrayList<String>();
        var rules = VerifyAddTextSmall.proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getBestMatching" -> {
                VerifyAddTextSmall.check(a[0] == null && a[1].equals("Root"), "unexpected dispatch");
                trace.add("Root");
                yield rule;
            }
            // Isolate token expansion; the command supplies an unchanged, variable-free ID.
            case "performTokenReplacement" -> a[1];
            default -> throw new AssertionError(m);
        });
        var entityMemory = memory();
        var personMemory = memory();
        var factionMemory = memory();
        var faction = VerifyAddTextSmall.proxy(FactionAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getMemory" -> factionMemory;
            default -> throw new AssertionError(m);
        });
        var person = VerifyAddTextSmall.proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getId" -> id;
            case "getMemory" -> personMemory;
            case "getFaction" -> faction;
            default -> throw new AssertionError(m);
        });
        var personData = VerifyAddTextSmall.proxy(ImportantPeopleAPI.PersonDataAPI.class,
                (p, m, a) -> switch (m.getName()) {
                    case "getPerson" -> person;
                    default -> throw new AssertionError(m);
                });
        var people = VerifyAddTextSmall.proxy(ImportantPeopleAPI.class, (p, m, a) -> {
            VerifyAddTextSmall.check(m.getName().equals("getData") && id.equals(a[0]), "important ID");
            trace.add("important:" + a[0]);
            return lookup == Lookup.IMPORTANT ? personData : null;
        });
        var fleetData = VerifyAddTextSmall.proxy(FleetDataAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getMembersListCopy" -> List.of();
            default -> throw new AssertionError(m);
        });
        var playerFleet = VerifyAddTextSmall.proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getFleetData" -> fleetData;
            case "getFlagship" -> null;
            default -> throw new AssertionError(m);
        });
        Global.setSector(VerifyAddTextSmall.proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getRules" -> rules;
            case "getImportantPeople" -> people;
            case "getPlayerFleet" -> playerFleet;
            default -> throw new AssertionError(m);
        }));
        var entry = VerifyAddTextSmall.proxy(CommDirectoryEntryAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getEntryData" -> person;
            default -> throw new AssertionError(m);
        });
        var directory = VerifyAddTextSmall.proxy(CommDirectoryAPI.class, (p, m, a) -> {
            VerifyAddTextSmall.check(m.getName().equals("getEntryForPerson") && id.equals(a[0]), "directory ID");
            trace.add("directory:" + a[0]);
            return lookup == Lookup.DIRECTORY ? entry : null;
        });
        var market = VerifyAddTextSmall.proxy(MarketAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getPeopleCopy" -> {
                trace.add("market");
                yield lookup == Lookup.MARKET ? List.of(person) : List.of();
            }
            case "getCommDirectory" -> directory;
            default -> throw new AssertionError(m);
        });
        var active = new PersonAPI[1];
        var target = VerifyAddTextSmall.proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
            case "getActivePerson" -> active[0];
            case "getMemory" -> entityMemory;
            case "getMarket" -> market;
            case "setActivePerson" -> {
                VerifyAddTextSmall.check(a[0] == person, "active person");
                active[0] = person;
                trace.add("active");
                yield null;
            }
            default -> throw new AssertionError(m);
        });
        var scope = new HashMap<String, MemoryAPI>(Map.of("local", entityMemory));
        var text = VerifyAddTextSmall.proxy(TextPanelAPI.class, (p, m, a) -> {
            VerifyAddTextSmall.check(m.getName().equals("addParagraph") && a.length == 1, m.toString());
            trace.add("text:" + a[0]);
            return null;
        });
        var visual = VerifyAddTextSmall.proxy(VisualPanelAPI.class, (p, m, a) -> {
            VerifyAddTextSmall.check(m.getName().equals("showPersonInfo") && a.length == 3 && a[0] == person
                    && a[1].equals(minimal) && a[2].equals(relationBar), command + ": portrait");
            VerifyAddTextSmall.check(scope.get("local") == personMemory
                    && scope.get("personFaction") == factionMemory && scope.get("entity") == entityMemory,
                    command + ": memory must be updated before portrait");
            trace.add("portrait");
            return null;
        });
        var delegate = new RuleBasedInteractionDialogPluginImpl();
        InteractionDialogPlugin chosen = delegate;
        if (fleet) {
            var fleetPlugin = new FleetInteractionDialogPluginImpl();
            seed(FleetInteractionDialogPluginImpl.class, fleetPlugin, "conversationDelegate", delegate);
            chosen = fleetPlugin;
        }
        var plugin = chosen;
        var dialog = VerifyAddTextSmall.proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getInteractionTarget" -> target;
            case "getPlugin" -> plugin;
            case "getTextPanel" -> text;
            case "getVisualPanel" -> visual;
            default -> throw new AssertionError(m);
        });
        seed(RuleBasedInteractionDialogPluginImpl.class, delegate, "dialog", dialog);
        seed(RuleBasedInteractionDialogPluginImpl.class, delegate, "memoryMap", scope);

        VerifyAddTextSmall.check(FireBest.fire(null, dialog, scope, "Root"), "root dispatch");
        var expected = new ArrayList<>(List.of("Root", "text:" + body, "important:" + id));
        if (lookup != Lookup.IMPORTANT) expected.add("market");
        if (lookup == Lookup.DIRECTORY || lookup == Lookup.MISSING) expected.add("directory:" + id);
        if (lookup != Lookup.MISSING) {
            expected.addAll(List.of("active", "portrait"));
        } else {
            VerifyAddTextSmall.check(active[0] == null && scope.size() == 1 && scope.get("local") == entityMemory,
                    "lookup miss must not change person or scopes");
        }
        VerifyAddTextSmall.check(trace.equals(expected), command + ": " + lookup + ": " + trace);
    }

    public static void main(String[] args) throws Exception {
        VerifyAddTextSmall.check(args.length == 1, "usage: VerifyBeginConversation <command-lines.txt>");
        VerifyAddTextSmall.bootParser();
        Global.setSettings(VerifyAddTextSmall.proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getColor" -> Color.WHITE;
            case "getBoolean", "isDevMode" -> false;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            default -> throw new AssertionError(m);
        }));
        Global.setFactory(VerifyAddTextSmall.proxy(FactoryAPI.class, (p, m, a) -> {
            VerifyAddTextSmall.check(m.getName().equals("createCargo"), m.toString());
            return null; // Unused construction-time loot cargo.
        }));
        var commands = Files.readAllLines(Path.of(args[0]), StandardCharsets.UTF_8);
        VerifyAddTextSmall.check(!commands.isEmpty(), "empty command witness file");
        for (var body : List.of("English body", "中文正文")) {
            for (var command : commands) run(command, body, Lookup.IMPORTANT, false);
            for (var lookup : Lookup.values()) run("BeginConversation baird False False", body, lookup, true);
            run("BeginConversation baird true", body, Lookup.IMPORTANT, false);
        }
        System.out.println("Verified RC9 BeginConversation: " + commands.size()
                + " batch command forms, 5 fixture variants, each with both body languages");
    }
}
