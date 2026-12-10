import com.fs.starfarer.api.FactoryAPI;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.InteractionDialogImageVisual;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.FleetDataAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.InteractionDialogPlugin;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.VisualPanelAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.impl.campaign.FleetInteractionDialogPluginImpl;
import com.fs.starfarer.api.impl.campaign.RuleBasedInteractionDialogPluginImpl;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import java.awt.Color;
import java.util.ArrayList;
import java.util.Collection;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/** RC9 command regression; seeds a dialog and observes the API calls without a live campaign. */
public final class VerifyEndConversation {
    private static void seed(Class<?> type, Object object, String field, Object value)
            throws ReflectiveOperationException {
        var member = type.getDeclaredField(field);
        member.setAccessible(true);
        member.set(object, value);
    }

    @SuppressWarnings("unchecked")
    private static RuleAPI rule(String command, String body) throws ReflectiveOperationException {
        var type = Class.forName("com.fs.starfarer.campaign.rules.Object");
        var row = (RuleAPI) type.getConstructor(String.class, String.class, String.class)
                .newInstance("sample", "Root", "");
        var expression = Class.forName("com.fs.starfarer.campaign.rules.A")
                .getConstructor(String.class).newInstance(command);
        ((Collection<Object>) type.getMethod("getScript").invoke(row)).add(expression);
        row.getText().add(body);
        return row;
    }

    private static void run(String command, String body, boolean fleet, boolean market,
                            List<String> expected) throws Exception {
        var row = rule(command, body);
        var events = new ArrayList<String>();
        var rules = VerifyAddTextSmall.proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getBestMatching" -> {
                if (a[1].equals("Root")) yield row;
                events.add("FireBest:" + a[1]);
                yield null;
            }
            case "getAllMatching" -> { events.add("FireAll:" + a[1]); yield List.of(); }
            case "performTokenReplacement" -> a[1];
            default -> throw new AssertionError(m);
        });
        var data = VerifyAddTextSmall.proxy(FleetDataAPI.class, (p, m, a) -> {
            VerifyAddTextSmall.check(m.getName().equals("getMembersListCopy"), m.toString());
            return List.of();
        });
        var player = VerifyAddTextSmall.proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getFleetData" -> data;
            case "getFlagship" -> null;
            default -> throw new AssertionError(m);
        });
        Global.setSector(VerifyAddTextSmall.proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getRules" -> rules;
            case "getPlayerFleet" -> player;
            default -> throw new AssertionError(m);
        }));
        var entityMemory = VerifyAddTextSmall.proxy(MemoryAPI.class, (p, m, a) -> {
            VerifyAddTextSmall.check(m.getName().equals("set") && a[0].equals("$fireAllTrigger"), m.toString());
            events.add("set:" + a[1]);
            return null;
        });
        var local = VerifyAddTextSmall.proxy(MemoryAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getBoolean" -> market && a[0].equals("$hasMarket");
            case "contains" -> false;
            default -> throw new AssertionError(m);
        });
        var scope = new HashMap<>(Map.of("local", local, "entity", entityMemory, "personFaction", local));
        var person = new PersonAPI[] {VerifyAddTextSmall.proxy(PersonAPI.class, (p, m, a) -> {
            throw new AssertionError(m);
        })};
        var image = new InteractionDialogImageVisual("fixture", 1, 1);
        var target = VerifyAddTextSmall.proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
            case "getActivePerson" -> person[0];
            case "getCustomInteractionDialogImageVisual" -> image;
            case "getMemory" -> entityMemory;
            case "setActivePerson" -> { person[0] = (PersonAPI) a[0]; events.add("person:clear"); yield null; }
            default -> throw new AssertionError(m);
        });
        var text = VerifyAddTextSmall.proxy(TextPanelAPI.class, (p, m, a) -> {
            VerifyAddTextSmall.check(m.getName().equals("addParagraph"), m.toString());
            events.add("text:" + a[0]);
            return null;
        });
        var visual = VerifyAddTextSmall.proxy(VisualPanelAPI.class, (p, m, a) -> {
            VerifyAddTextSmall.check(m.getName().equals("showImageVisual") && a[0] == image, m.toString());
            events.add("visual:default");
            return null;
        });
        var delegate = new RuleBasedInteractionDialogPluginImpl();
        InteractionDialogPlugin plugin = delegate;
        if (fleet) {
            var fleetPlugin = new FleetInteractionDialogPluginImpl() {
                @Override public void reinit(boolean withContinue) { events.add("reinit:" + withContinue); }
            };
            seed(FleetInteractionDialogPluginImpl.class, fleetPlugin, "conversationDelegate", delegate);
            plugin = fleetPlugin;
        }
        var chosen = plugin;
        var dialog = VerifyAddTextSmall.proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getInteractionTarget" -> target;
            case "getPlugin" -> chosen;
            case "getTextPanel" -> text;
            case "getVisualPanel" -> visual;
            default -> throw new AssertionError(m);
        });
        // Keep the original command scopes separate from the dialog delegate's memory.
        var delegateScopes = new HashMap<>(scope);
        seed(RuleBasedInteractionDialogPluginImpl.class, delegate, "dialog", dialog);
        seed(RuleBasedInteractionDialogPluginImpl.class, delegate, "memoryMap", delegateScopes);
        FleetInteractionDialogPluginImpl.inConversation = true;
        VerifyAddTextSmall.check(FireBest.fire(null, dialog, scope, "Root"), "root dispatch");
        VerifyAddTextSmall.check(!FleetInteractionDialogPluginImpl.inConversation && person[0] == null
                && delegateScopes.size() == 1 && delegateScopes.get("local") == entityMemory, command + ": conversation state");
        VerifyAddTextSmall.check(events.equals(expected), command + ": " + events);
    }

    public static void main(String[] args) throws Exception {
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
            return null; // The fixture never uses the fleet's loot cargo.
        }));
        for (var body : List.of("English body", "中文正文")) {
            for (boolean fleet : List.of(false, true)) {
                run("EndConversation DO_NOT_FIRE", body, fleet, false,
                        List.of("text:" + body, "person:clear"));
            }
        }
        run("EndConversation", "Control", false, true,
                List.of("text:Control", "person:clear", "FireBest:MarketPostOpen"));
        run("EndConversation NO_CONTINUE", "Control", false, false,
                List.of("text:Control", "visual:default", "person:clear", "set:PopulateOptions",
                        "FireBest:FireAllIntercept", "FireAll:PopulateOptions"));
        run("EndConversation", "Control", true, false,
                List.of("text:Control", "person:clear", "reinit:true"));
        System.out.println("Verified RC9 EndConversation: DO_NOT_FIRE preserves body and skips dispatch; 3 control routes fire");
    }
}
