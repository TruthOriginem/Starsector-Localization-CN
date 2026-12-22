import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import org.json.JSONArray;
import org.json.JSONObject;
import org.codehaus.janino.JavaSourceClassLoader;
import com.fs.starfarer.campaign.rules.Memory;
import com.fs.starfarer.campaign.rules.Rules;
import java.util.*;

public class VerifyWreckOpen {
    static final String[] TYPES = {"AI_CORES", "TRI_TACHYON", "ADVENTURERS", "OPIS", "PIRATES", "ZGR_MERC", "ACADEMY"};
    static final String OPEN = "OpenInteractionDialog";

    static void require(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    static Map<String, MemoryAPI> scopes(String kind, boolean salvage, boolean explored) {
        var map = new HashMap<String, MemoryAPI>();
        for (var name : List.of("local", "entity", "player", "faction", "market", "global", "personFaction"))
            map.put(name, new Memory());
        for (var name : List.of("entity", "local")) {
            var memory = map.get(name);
            memory.set("$gsType", "GS_" + kind);
            memory.set("$explored", explored);
            memory.set("$tag:salvageable", salvage);
            memory.set("$id", "test_wreck");
        }
        return map;
    }

    static InteractionDialogAPI dialog(boolean salvage, Map<String,MemoryAPI> mem) {
        var target = VerifyAddTextSmall.proxy(SectorEntityToken.class, (p,m,a) -> switch (m.getName()) {
            case "hasTag" -> salvage && a[0].equals("salvageable");
            case "getTags" -> salvage ? Set.of("salvageable") : Set.of();
            case "getMemoryWithoutUpdate", "getMemory" -> mem.get("entity");
            case "getId" -> "test_wreck";
            case "getMarket", "getActivePerson", "getStarSystem", "getContainingLocation", "getFaction" -> null;
            default -> throw new AssertionError(m);
        });
        return VerifyAddTextSmall.proxy(InteractionDialogAPI.class, (p,m,a) -> switch (m.getName()) {
            case "getInteractionTarget" -> target;
            case "getPlugin" -> null;
            default -> throw new AssertionError(m);
        });
    }

    public static void main(String[] args) throws Exception {
        boolean rc8 = args[1].equals("rc8");
        if (!rc8) {
            VerifyAddTextSmall.bootParser();
        } else {
            var packages = new JSONArray();
            for (var suffix : List.of("", ".salvage", ".newgame", ".missions", ".academy"))
                packages.put("com.fs.starfarer.api.impl.campaign.rulecmd" + suffix);
            var config = Class.forName("com.fs.starfarer.settings.StarfarerSettings").getDeclaredField("õØ0000");
            config.setAccessible(true);
            config.set(null, new JSONObject().put("ruleCommandPackages",packages).put("rules",new JSONArray()).put("devMode",false));
            var loader = Class.forName("com.fs.starfarer.loading.scripts.ScriptStore").getDeclaredField("ø00000");
            loader.setAccessible(true);
            loader.set(null,new JavaSourceClassLoader(VerifyWreckOpen.class.getClassLoader()));
        }
        Global.setSettings(VerifyAddTextSmall.proxy(SettingsAPI.class, (p,m,a) -> switch (m.getName()) {
            case "getBoolean", "isDevMode" -> false;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getColor" -> java.awt.Color.WHITE;
            default -> throw new AssertionError(m);
        }));
        var path = Class.forName("com.fs.util.C");
        path.getMethod("o00000", String.class, boolean.class, Object.class)
            .invoke(path.getMethod(rc8 ? "Ó00000" : "Object").invoke(null), args[0], false, null);
        var state = Class.forName("com.fs.starfarer.loading.ResourceLoaderState");
        if (rc8) {
            Rules.class.getMethod("o00000", state).invoke(null, new Object[] {null});
        } else {
            Rules.class.getMethod("o00000", String.class, state).invoke(null,"data/campaign/rules.csv",null);
        }
        Rules.class.getField(rc8 ? "o00000" : "super").set(null, new Random(0));
        var select = Rules.class.getMethod("o00000", String.class, String.class, InteractionDialogAPI.class, Map.class);
        String text = args[1].equals("zh") ? "你的$shipOrFleet靠近了 $aOrAn $nameInText。"
            : "Your $shipOrFleet approaches $aOrAn $nameInText.";
        for (var kind : TYPES) {
            for (var salvage : new boolean[] {false, true}) {
                for (var explored : new boolean[] {false,true}) {
                    var mem = scopes(kind,salvage,explored);
                    var rule = (RuleAPI) select.invoke(null, null, OPEN, dialog(salvage, mem), mem);
                    var id = rule == null ? "<none>" : rule.getId();
                    if (salvage && !explored) {
                        require(id.equals("GS_" + kind + "_open"), kind + " -> " + id);
                        require(text.equals(rule.pickText()), id + " text -> " + rule.pickText());
                        require(rule.getOptions().stream().map(o -> o.id).toList()
                            .equals(List.of("GS_"+kind+"_cont1", "defaultLeave")), id + " options");
                    } else {
                        require(!id.equals("GS_" + kind + "_open"), kind + " selected outside gate");
                    }
                    System.out.println(kind + " salvage=" + salvage + " explored=" + explored + " -> " + id);
                }
            }
        }
        System.out.println("PASS: seven winners and 21 negative gates; parsed body and action IDs; no scripts executed");
    }
}
