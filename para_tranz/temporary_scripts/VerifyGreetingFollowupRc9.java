import java.awt.Color;
import java.lang.reflect.InvocationTargetException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.VisualPanelAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import org.json.JSONArray;
import org.json.JSONObject;

public final class VerifyGreetingFollowupRc9 {
    static void check(boolean ok, String reason){ VerifyAddTextSmall.check(ok,reason); }
    static <T> T proxy(Class<T> t, java.lang.reflect.InvocationHandler h){return VerifyAddTextSmall.proxy(t,h);}
    static List<String> strings(JSONArray j) throws Exception {
        var list=new ArrayList<String>(); for(int i=0;i<j.length();i++) list.add(j.getString(i)); return list;
    }
    static void run(RuleAPI row, JSONObject fixture) throws Exception {
        String id=row.getId(), trig=fixture.getString("trigger"), script=fixture.getString("script");
        List<String> events = new ArrayList<>();
        List<String> writes = new ArrayList<>();
        var mem = new com.fs.starfarer.campaign.rules.Memory();
        var wrapped=proxy(MemoryAPI.class,(p,m,a)->{
            if(m.getName().equals("set")||m.getName().equals("expire")) writes.add(m.getName()+Arrays.toString(a));
            check(!List.of("unset","clear","removeAllRequired","addRequired","removeRequired","advance").contains(m.getName()),"unexpected memory mutation "+m);
            try{return m.invoke(mem,a);}catch(InvocationTargetException e){throw e.getCause();}
        });
        Map<String,MemoryAPI> scope = new LinkedHashMap<>(); scope.put("local",wrapped); scope.put("entity",wrapped);
        // Explicit display-boundary probe: known active rule and noop menu body.
        // No claim about full candidate eligibility or executing the shared menu.
        var rules=proxy(RulesAPI.class,(p,m,a)->switch(m.getName()) {
            case "getBestMatching" -> {
                check(a[3]==scope,"best scope");
                if(trig.equals(a[1])){events.add("select:"+id);yield row;}
                check("FireAllIntercept".equals(a[1]),"unexpected best "+a[1]);
                events.add("intercept");yield null;
            }
            case "getAllMatching" -> {
                check(a[3]==scope&&"PopulateOptions".equals(a[1]),"unexpected successor "+a[1]);
                events.add("menu:"+a[1]);yield List.of();
            }
            case "performTokenReplacement" -> {
                check(a[3]==scope&&row.getText().contains(a[1]),"unexpected string use "+a[1]);
                events.add("replace");yield a[1];
            }
            default -> throw new AssertionError(m);
        });
        Global.setSector(proxy(SectorAPI.class,(p,m,a)->{check(m.getName().equals("getRules"),m.toString());return rules;}));
        var person=proxy(PersonAPI.class,(p,m,a)->{throw new AssertionError(m);});
        var target=proxy(SectorEntityToken.class,(p,m,a)->{check(m.getName().equals("getActivePerson"),m.toString());return person;});
        var visual=proxy(VisualPanelAPI.class,(p,m,a)->{
            check(m.getName().equals("showPersonInfo")&&a[0]==person,"unexpected visual "+m);events.add("person");return null;
        });
        var text=proxy(TextPanelAPI.class,(p,m,a)->{
            check(m.getName().equals("addParagraph")&&a.length==1&&row.getText().contains(a[0]),"unexpected display output");
            events.add("body");return null;
        });
        var dialog=proxy(InteractionDialogAPI.class,(p,m,a)->switch(m.getName()) {
            case "getInteractionTarget" -> target;
            case "getTextPanel" -> text;
            case "getVisualPanel" -> visual;
            default -> throw new AssertionError(m);
        });
        check(FireBest.fire(null,dialog,scope,trig),"expected body "+id);
        var expected=new ArrayList<>(List.of("select:"+id,"replace","body"));
        if(script.contains("ShowPersonVisual"))expected.add("person");
        expected.addAll(List.of("intercept","menu:PopulateOptions"));
        check(events.equals(expected),id+": wrong trace "+events);
        var expectedWrites=new ArrayList<String>();
        if(script.startsWith("$menuState"))expectedWrites.addAll(List.of("set[$menuState, fleetConvMain]","expire[$menuState, 0.0]"));
        if(script.startsWith("$contact_printed"))expectedWrites.addAll(List.of("set[$contact_printedFirstReturnGreeting, true]","expire[$contact_printedFirstReturnGreeting, 0.0]"));
        expectedWrites.add("set[$fireAllTrigger, PopulateOptions, 0.0]");
        check(writes.equals(expectedWrites),id+": wrong memory scope/values "+writes);
        System.out.println("TRACE "+id+" "+events+" "+writes);
    }
    public static void main(String[] args) throws Exception {
        VerifyAddTextSmall.bootParser();
        Global.setSettings(proxy(SettingsAPI.class,(p,m,a)->switch(m.getName()) {
            case "getBoolean","isDevMode" -> false;
            case "getFloat" -> 1f;case "getInt" -> 1;case "getColor" -> Color.WHITE;default -> throw new AssertionError(m);
        }));
        var engine=com.fs.starfarer.campaign.rules.Rules.class;
        org.apache.log4j.Logger.getLogger(engine).setLevel(org.apache.log4j.Level.ERROR);
        var paths=Class.forName("com.fs.util.C");
        paths.getMethod("o00000",String.class,boolean.class,java.lang.Object.class).invoke(paths.getMethod("Object").invoke(null),args[0],false,null);
        engine.getMethod("o00000",String.class,Class.forName("com.fs.starfarer.loading.ResourceLoaderState")).invoke(null,"data/campaign/rules.csv",null);
        var f=new JSONObject(Files.readString(Path.of(args[1]),StandardCharsets.UTF_8));
        var groups=f.getJSONObject("buckets");var candidates=f.getJSONObject("cases");
        var rows=new LinkedHashMap<String,RuleAPI>();
        for(String tr:List.of("OpenCommLink","PickGreeting","PopulateOptions","FireAllIntercept")){
            var nativeRows=(Collection<?>)engine.getMethod("o00000",String.class).invoke(null,tr);
            var ids=new ArrayList<String>();
            for(Object o:nativeRows){
                var row=(RuleAPI)o;String id=row.getId();ids.add(id);rows.put(id,row);
                System.out.println("CONTROL "+tr+" "+id+" "+row.getOptions().stream().map(x->x.id+":"+Float.toHexString(x.order)).toList());
            }
            check(ids.equals(strings(groups.getJSONArray(tr))),"wrong ordered native bucket "+tr);
        }
        check(candidates.length()==6,"bad candidate census");int variants=0;
        var order=new java.util.TreeSet<String>();for(var keys=candidates.keys();keys.hasNext();)order.add((String)keys.next());
        for(String id:order){
            var candidate=candidates.getJSONObject(id);var row=rows.get(id);
            var expected=strings(candidate.getJSONArray(args[2]));
            check(row!=null&&row.getText().equals(expected)&&row.getOptions().isEmpty(),id+": wrong native variants / row "+(row==null?null:row.getText()));
            variants+=expected.size();run(row,candidate);
        }
        System.out.println("PASS 6 display callbacks; "+variants+" alternatives; "+rows.size()+" native controls in four ordered buckets");
    }
}
