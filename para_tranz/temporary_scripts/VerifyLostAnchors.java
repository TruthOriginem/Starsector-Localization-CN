import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.campaign.rules.Memory;
import com.fs.starfarer.campaign.rules.Rules;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;
import org.codehaus.janino.JavaSourceClassLoader;
import org.json.JSONArray;
import org.json.JSONObject;

public final class VerifyLostAnchors {
    private static final String HANNAN = "RHannanSecretaryMessageResp";
    private static final String SDTU = "SDTURamWeaponCheck";
    private static final List<String> KINDS = List.of("Grenade", "Pistol", "Knife", "Spray", "Wire", "Sword");
    private static Method selector;

    static void need(boolean ok, String reason) { VerifyAddTextSmall.check(ok, reason); }

    static Map<String, MemoryAPI> scopes() {
        var result = new LinkedHashMap<String, MemoryAPI>();
        for (var key : List.of("local", "entity", "player", "faction", "market", "global", "personFaction")) {
            result.put(key, new Memory());
        }
        return result;
    }

    static RuleAPI select(String trigger, Map<String, MemoryAPI> mem) throws Exception {
        var target = VerifyAddTextSmall.proxy(SectorEntityToken.class, (p,m,a) -> switch(m.getName()) {
            case "getMemory", "getMemoryWithoutUpdate" -> mem.get("entity");
            case "getId" -> "test_dialog";
            case "getActivePerson", "getMarket", "getStarSystem", "getFaction", "getContainingLocation" -> null;
            default -> throw new AssertionError(m);
        });
        var dialog = VerifyAddTextSmall.proxy(InteractionDialogAPI.class, (p,m,a) -> switch(m.getName()) {
            case "getInteractionTarget" -> target;
            case "getPlugin" -> null;
            default -> throw new AssertionError(m);
        });
        return (RuleAPI) selector.invoke(null, null, trigger, dialog, mem);
    }

    public static void main(String[] args) throws Exception {
        boolean old = args[1].equals("rc8");
        String lang = args[1].equals("zh") ? "zh" : "en";
        if (!old) VerifyAddTextSmall.bootParser();
        else {
            var pkgs=new JSONArray();
            for (var suffix:List.of("", ".salvage", ".newgame", ".missions", ".academy")) pkgs.put("com.fs.starfarer.api.impl.campaign.rulecmd"+suffix);
            var config=Class.forName("com.fs.starfarer.settings.StarfarerSettings").getDeclaredField("õØ0000");
            config.setAccessible(true);
            config.set(null,new JSONObject().put("ruleCommandPackages",pkgs).put("rules",new JSONArray()).put("devMode",false));
            var loader=Class.forName("com.fs.starfarer.loading.scripts.ScriptStore").getDeclaredField("ø00000");
            loader.setAccessible(true);
            loader.set(null,new JavaSourceClassLoader(VerifyLostAnchors.class.getClassLoader()));
        }
        Global.setSettings(VerifyAddTextSmall.proxy(SettingsAPI.class,(p,m,a)->switch(m.getName()) {
            case "getBoolean", "isDevMode" -> false;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getColor" -> java.awt.Color.WHITE;
            default -> throw new AssertionError(m);
        }));
        var path=Class.forName("com.fs.util.C");
        path.getMethod("o00000",String.class,boolean.class,Object.class).invoke(path.getMethod(old?"Ó00000":"Object").invoke(null),args[0],false,null);
        var state=Class.forName("com.fs.starfarer.loading.ResourceLoaderState");
        if (old) Rules.class.getMethod("o00000",state).invoke(null,new Object[]{null});
        else Rules.class.getMethod("o00000",String.class,state).invoke(null,"data/campaign/rules.csv",null);
        Rules.class.getField(old?"o00000":"super").set(null,new Random(0));
        selector=Rules.class.getMethod("o00000",String.class,String.class,InteractionDialogAPI.class,Map.class);
        var fixture=new JSONObject(Files.readString(Path.of(args[2]),StandardCharsets.UTF_8));
        var rulesField=Rules.class.getDeclaredField(old?"Ô00000":"ô00000");
        rulesField.setAccessible(true);
        var map=(Map<?,?>)rulesField.get(null);
        var all=new LinkedHashMap<String,RuleAPI>();
        for(var value:map.values())for(var object:(Collection<?>)value) {
            var rule=(RuleAPI)object;
            need(all.put(rule.getId(),rule)==null,"duplicate loaded ID "+rule.getId());
        }
        var ids=List.of("DevBarEventTests","DevBarEventTests2","DevBarOOCtest","DevBarHREtest","DevBarLREtest",
                        "DevBarSetMetEveryone","DevBarReturn","DevBarSetMetEveryone2");
        for(var id:ids) need(all.containsKey(id)==(old && !id.equals("DevBarEventTests")),"DevBar row load status "+id);
        var bucket=(Collection<?>)Rules.class.getMethod("o00000",String.class).invoke(null,"DevBarEventTests");
        need((bucket!=null&&!bucket.isEmpty())==old,"DevBar trigger load status");
        System.out.println("DevBar explicit entry + terms: "+(old ? "7 loaded; root already commented" : "all 8 absent")+"; bucket="+(bucket==null?0:bucket.size()));
        for(String tag:List.of("gaFCsiyavongStonewallOpt","DEVttMenuOption","DEVttOptionsBack")) {
            var e=fixture.getJSONObject((old?"rc8:":"rc9:")+tag);
            var row=all.get(e.getString("rid"));
            need(row!=null && row.getTrigger().equals(e.getString("trigger")),tag+" trigger");
            need(row.getOptions().size()==1,tag+" option count");
            var option=row.getOptions().get(0);
            var intended=e.getString(lang.equals("zh")?"translated":"label");
            need(option.id.equals(e.getString("act"))&&option.text.equals(intended)&&option.order==(float)e.getDouble("priority"),
                    tag+" parsed option "+option.id+"/"+option.text+"/"+option.order);
            var memory=scopes(); memory.get("local").set("$option",option.id);
            var handler=select("DialogOptionSelected",memory);
            var expected=tag.equals("gaFCsiyavongStonewallOpt")?"GAFCSiyavongStoneWallScylla":tag.equals("DEVttMenuOption")?
                         (old?"ttDevMenuOptionOpen":"DEVttOptionsOpen"):(old?"ttDevMenuOptionClose2":"defaultBack");
            need(handler!=null && handler.getId().equals(expected),tag+" dispatched to "+(handler==null?"<none>":handler.getId()));
            System.out.println(row.getId()+" @ "+row.getTrigger()+" -> "+option.id+" -> "+handler.getId()+" ("+option.order+")");
        }
        if (!old) {
            // Execute only the compiler's one pure memory predicate on this specific publisher.
            var r=all.get("ome_wontHire");
            var conditions=(List<?>)r.getClass().getMethod("getConditions").invoke(r);
            need(conditions.size()==1,"existing publisher does not have one predicate");
            var child=conditions.get(0);
            var test=child.getClass().getMethod("isTrueFor",String.class,InteractionDialogAPI.class,Map.class);
            for(var hire:List.of(false,true))for(var merc:List.of(false,true)) {
                var mem=scopes(); mem.get("local").set("$ome_hireable",hire);
                mem.get("local").set("$isMercenary",merc);
                var got=(boolean)test.invoke(child,r.getId(),null,mem);
                need(got==hire,"existing publisher condition "+hire+" "+merc);
            }
            var opt=r.getOptions().get(0);
            need(opt.id.equals("ome_convEnd")&&opt.order==2f,"alias option stable");
            if(lang.equals("zh"))need(opt.text.equals("结束谈话"),"alias not already covered");
            System.out.println("ome_wontHire native predicate: two-by-two hireable x mercenary, same visible action under both mercenary states");
        }
        System.out.println("PASS: real parser; DevBar load status; native dispatch for 3 moved options; no command scripts executed");
    }
}
