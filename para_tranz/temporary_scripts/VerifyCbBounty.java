import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.*;
import com.fs.starfarer.api.campaign.rules.*;
import com.fs.starfarer.api.impl.campaign.missions.cb.*;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.api.util.Misc;
import java.awt.Color;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;
import org.json.*;

public final class VerifyCbBounty {
    static final Set<String> WRITES=Set.of("set","unset","expire","clear","removeAllRequired");
    static Method best;
    static <T> T proxy(Class<T> c, java.lang.reflect.InvocationHandler h) {return VerifyAddTextSmall.proxy(c,h);}
    static void check(boolean b,String why){ if(!b)throw new AssertionError(why); }
    static Object reflect(Method m,Object receiver,Object[] args) throws Throwable {
        try { return m.invoke(receiver,args); }
        catch(InvocationTargetException e){throw e.getCause();}
    }
    static MemoryAPI memory(Map<String,?> values){
        var m=new com.fs.starfarer.campaign.rules.Memory();
        values.forEach(m::set);
        return proxy(MemoryAPI.class,(p,method,args)->{
            check(!WRITES.contains(method.getName()),"unexpected memory write "+method);
            return reflect(method,m,args);
        });
    }
    record Render(String text,boolean[] mask) {}
    static Render render(String src, Map<String,String> mm, Set<String> hi) {
        var out=new StringBuilder(); var positions=new BitSet();
        int end=0; var m=VerifyRuleHighlightsRc9.VARIABLE.matcher(src);
        while(m.find()){
            out.append(src,end,m.start());
            String value=mm.getOrDefault(m.group(),m.group());
            if(hi.contains(m.group()))positions.set(out.length(),out.length()+value.length());
            out.append(value);end=m.end();
        }
        out.append(src.substring(end));var mask=new boolean[out.length()];
        positions.stream().forEach(i->mask[i]=true);
        return new Render(out.toString(),mask);
    }
    static Map<String,CustomBountyCreator> creators() throws ReflectiveOperationException {
        var out=new HashMap<String,CustomBountyCreator>();
        for(var root: List.of(MilitaryCustomBounty.class,UnderworldCustomBounty.class)){
            var f=root.getDeclaredField("CREATORS");f.setAccessible(true);
            for(var item:(List<?>)f.get(null)){
                var c=(CustomBountyCreator)item;
                out.put(c.getId()+"OfferDesc",c);
            }
        }
        return out;
    }
    static List<String> list(JSONArray a) throws JSONException {
        List<String> out=new ArrayList<>();for(int i=0;i<a.length();i++)out.add(a.getString(i));return out;
    }
    static void run(RuleAPI row, List<String> context, List<String> hi, int dist, int days, int reward) throws Throwable {
        String id=row.getId();String trigger=context.get(0);
        check(row.getText().size()==1&&row.getOptions().isEmpty(),id+": not single body or no-option");
        String raw=row.getText().get(0);var values=new HashMap<String,String>();
        var matches=VerifyRuleHighlightsRc9.VARIABLE.matcher(raw);
        while(matches.find())values.put(matches.group(),"Name");
        values.put("$bcb_dist",Integer.toString(dist));values.put("$bcb_days",Integer.toString(days));values.put("$bcb_reward",Misc.getWithDGS((float)reward));
        var locals=new HashMap<String,Object>(values);
        locals.put("$bcb_dist",dist); // original producer stores an integer here
        locals.put("$voice",context.get(1));
        var scope=new HashMap<>(Map.of("local",memory(locals), "personFaction",memory(Map.of("$id",context.get(2)))));
        var calls=new ArrayList<String>();var hiArgs=new ArrayList<String>();
        var rules=proxy(RulesAPI.class,(p,m,a)->switch(m.getName()) {
            case "getBestMatching" -> { check(a[1].equals(trigger)&&a[3]==scope,"unexpected trigger/scope");
                    var match=(RuleAPI)reflect(best,null,a);
                    check(match!=null&&id.equals(match.getId()),id+": selected "+(match==null?null:match.getId()));
                    yield match;
                }
            case "performTokenReplacement" -> {check(a[3]==scope,"replacement scope drift");yield render((String)a[1],values,Set.of()).text();}
            default -> throw new AssertionError(m);
        });
        Global.setSector(proxy(SectorAPI.class,(p,m,a)->{check(m.getName().equals("getRules"),m.toString());return rules;}));
        var text=proxy(TextPanelAPI.class,(p,m,a)-> {
            switch(m.getName()){
                case "addParagraph" -> {check(a.length==1&&calls.isEmpty(),m.toString());calls.add((String)a[0]);}
                case "highlightInLastPara" -> {check(a.length==1&&calls.size()==1&&hiArgs.isEmpty(),m.toString());hiArgs.addAll(Arrays.asList((String[])a[0]));}
                default -> throw new AssertionError(m);
            }
            return null;
        });
        var dialog=proxy(InteractionDialogAPI.class,(p,m,a)->switch(m.getName()){
            case "getTextPanel" -> text;case "getInteractionTarget" -> null;default -> throw new AssertionError(m);
        });
        check(FireBest.fire(null,dialog,scope,trigger),id+": native dispatch failed");
        var expected=render(raw,values,new HashSet<>(hi));
        check(calls.equals(List.of(expected.text())),id+": unexpected rendered text");
        check(hiArgs.equals(hi.stream().map(values::get).toList()),id+": wrong highlight arguments "+hiArgs);
        var actual=VerifyRuleHighlightsRc9.mask(calls.get(0),hiArgs.toArray(String[]::new));
        check(Arrays.equals(actual,expected.mask()),id+": wrong raw highlight positions: " + VerifyRuleHighlightsRc9.spans(calls.get(0),actual)+" wanted="+VerifyRuleHighlightsRc9.spans(calls.get(0),expected.mask()));
        System.out.println("PASS "+trigger+" "+id+" "+context.subList(1,3)+" "+hiArgs);
    }
    public static void main(String[] args) throws Throwable {
        VerifyAddTextSmall.bootParser();
        Global.setSettings(proxy(SettingsAPI.class,(p,m,a)->switch(m.getName()){
            case "getBoolean","isDevMode" -> false;case "getInt" -> 1;case "getFloat" -> 1f;case "getColor" -> Color.WHITE;default -> throw new AssertionError(m);
        }));
        var engine=Class.forName("com.fs.starfarer.campaign.rules.Rules");
        best=engine.getMethod("o00000",String.class,String.class,InteractionDialogAPI.class,Map.class);
        org.apache.log4j.Logger.getLogger(engine).setLevel(org.apache.log4j.Level.ERROR);
        var paths=Class.forName("com.fs.util.C");
        paths.getMethod("o00000",String.class,boolean.class,Object.class).invoke(paths.getMethod("Object").invoke(null),args[0],false,null);
        engine.getMethod("o00000",String.class,Class.forName("com.fs.starfarer.loading.ResourceLoaderState")).invoke(null,"data/campaign/rules.csv",null);
        var fixture=new JSONObject(Files.readString(Path.of(args[1]),StandardCharsets.UTF_8));
        var c=creators(); var buckets=fixture.getJSONObject("buckets");
        var cases=fixture.getJSONObject("cases");var approved=fixture.getJSONObject("highlighted");
        int total=0;var nativeRows=new TreeMap<String,RuleAPI>();
        for(var it=buckets.keys();it.hasNext();){
            var t=(String)it.next();check(c.containsKey(t),"creator path no longer registered: "+t);
            var rs=(Collection<?>)engine.getMethod("o00000",String.class).invoke(null,t);
            var ids=new ArrayList<String>();for (var item:rs){var row=(RuleAPI)item;ids.add(row.getId());nativeRows.put(row.getId(),row);}
            check(ids.equals(list(buckets.getJSONArray(t))),"native candidate-bucket drift: "+t+" "+ids);total+=ids.size();
            System.out.println("BUCKET "+t+" "+ids);
        }
        for(var entry:nativeRows.entrySet()){
            String id=entry.getKey();
            var context=list(cases.getJSONArray(id));var row=entry.getValue();
            List<String> hi=new ArrayList<>();
            if(approved.has(id)) {
                JSONArray a=approved.getJSONArray(id);for(int i=0;i<a.length();i++) hi.add(a.getJSONArray(i).getString(1));
            } else {hi=List.of("$bcb_dist","$bcb_reward","$bcb_days");}
            int days=(int)c.get(context.get(0)).getBountyDays();
            run(row,context,hi,7,days,17000);
            run(row,context,hi,23,days,230000);
            run(row,context,hi,days,days,1234567);
        }
        System.out.println("TOTAL "+approved.length()+" approved matches and "+(total-approved.length())+" controls; "+(total*3)+" native traces per input");
    }
}
