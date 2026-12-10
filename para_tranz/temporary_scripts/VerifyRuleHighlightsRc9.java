import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;
import java.util.regex.Pattern;
import org.json.*;

/** RC9 rule display, command and renderer matcher; no campaign or OpenGL startup. */
public class VerifyRuleHighlightsRc9 {
    static final Pattern VARIABLE = Pattern.compile("\\$[A-Za-z_][A-Za-z_0-9]*(?:\\.[A-Za-z_][A-Za-z_0-9]*)*");
    static final Class<?> RENDERER;
    static final Method MATCHER;
    static {
        try {
            RENDERER = Class.forName("com.fs.starfarer.ui.oO0o").getMethod("getRenderer").getReturnType();
            MATCHER = RENDERER.getMethod("o00000", String[].class);
        } catch (ReflectiveOperationException e) { throw new ExceptionInInitializerError(e); }
    }
    static void check(boolean ok, String message) { if(!ok) throw new AssertionError(message); }
    static <T> T proxy(Class<T> type, java.lang.reflect.InvocationHandler h) {return VerifyAddTextSmall.proxy(type,h);}
    static boolean[] mask(String body, String... words) throws Exception {
        var renderer = RENDERER.getConstructor().newInstance();
        var text = RENDERER.getDeclaredField("õo0000"); text.setAccessible(true); text.set(renderer, body);
        var mask = RENDERER.getDeclaredField("if.new"); mask.setAccessible(true);
        MATCHER.invoke(renderer, (Object) words);
        return (boolean[])mask.get(renderer);
    }
    static List<String> spans(String body, boolean[] mask) {
        String s=body;
        var out=new ArrayList<String>();
        for(int i=0;i<s.length();) {
            if(!mask[i]) { i++; continue; }
            int j=i+1; while(j<s.length() && mask[j])j++;
            out.add(s.substring(i,j)); i=j;
        }
        return out;
    }
    static List<String> strings(JSONArray array) throws JSONException {
        List<String> out=new ArrayList<>(); for(int i=0;i<array.length();i++) out.add(array.getString(i)); return out;
    }
    static String replacement(String input, Map<String,String> map) {
        return VARIABLE.matcher(input).replaceAll(m -> java.util.regex.Matcher.quoteReplacement(map.getOrDefault(m.group(),m.group())));
    }
    static void probe(RuleAPI row, JSONObject fixture, int probe) throws Exception {
        LinkedHashMap<String,String> variables=new LinkedHashMap<>(); var varMatcher=VARIABLE.matcher(row.getText().get(0));
        var ordered=new TreeSet<String>();while(varMatcher.find())ordered.add(varMatcher.group());
        for(String var:ordered) {

            int index=variables.size();
            String value=var.contains("dist") ? ((probe==0?36:128)+index+".4") :
                var.contains("Name") || var.contains("name") || var.contains("Person") ? (probe==0?"Anchor":"Dolos Macario ")+index :
                (probe==0?String.valueOf(47+index):String.format(Locale.US,"%,d",42702+index));
            variables.put(var,value);
        }
        var approved=new ArrayList<String>();
        for(var val: strings(fixture.getJSONArray("args"))) approved.add(replacement(val,variables));
        var rules=proxy(RulesAPI.class,(p,m,a)->switch(m.getName()) {
            case "getBestMatching" -> { check(a[1].equals(fixture.getString("trigger")),"trigger drift"); yield row; }
            case "performTokenReplacement" -> replacement((String)a[1],variables);
            default -> throw new AssertionError(m);
        });
        Global.setSector(proxy(SectorAPI.class,(p,m,a)-> {check(m.getName().equals("getRules"),m.toString());return rules;}));
        var calls=new ArrayList<String>();
        var args=new ArrayList<String>();
        var text=proxy(TextPanelAPI.class,(p,m,a)-> {
            switch(m.getName()) {
                case "addParagraph" -> { check(a.length==1 && calls.isEmpty(),m.toString());calls.add((String)a[0]); }
                case "highlightInLastPara" -> { check(a.length==1 && calls.size()==1 && args.isEmpty(),m.toString());args.addAll(Arrays.asList((String[])a[0])); }
                default -> throw new AssertionError(m);
            }
            return null;
        });
        var optionIds=new ArrayList<String>();
        var optionPanel=proxy(OptionPanelAPI.class,(p,m,a)->{
            switch (m.getName()) {
                case "clearOptions" -> { check(calls.isEmpty() && optionIds.isEmpty(),m.toString());optionIds.add("CLEAR"); }
                case "addOption" -> { check(calls.isEmpty() && a.length==3 && a[2]==null,m.toString());optionIds.add((String)a[1]); }
                default -> throw new AssertionError(m);
            }
            return null;
        });
        var dialog=proxy(InteractionDialogAPI.class,(p,m,a)->switch(m.getName()) {
            case "getTextPanel" -> text;
            case "getOptionPanel" -> optionPanel;
            case "getInteractionTarget" -> null;
            default -> throw new AssertionError(m);
        });
        var scope=new HashMap<String,MemoryAPI>();
        for(String ns:List.of("local","player","entity","person"))scope.put(ns,proxy(MemoryAPI.class,(p,m,a)-> {
            String name=(String)a[0]; check(m.getName().equals("getString") && name.startsWith("$"),m.toString());
            String key=ns.equals("local")?name:"$"+ns+"."+name.substring(1);
            check(variables.containsKey(key),"missing variable "+key);
            return variables.get(key);
        }));
        check(FireBest.fire(null,dialog,scope,fixture.getString("trigger")),row.getId()+" dispatch false");
        check(calls.equals(List.of(replacement(row.getText().get(0),variables))),row.getId()+" body/callback mismatch "+calls);
        check(args.equals(approved),row.getId()+" actual highlights "+args+" expected "+approved);
        var expectedOptions = strings(fixture.getJSONArray("optionIds"));
        if (!expectedOptions.isEmpty()) expectedOptions.add(0, "CLEAR");
        check(optionIds.equals(expectedOptions), row.getId() + " option callbacks " + optionIds);
        Map<String,Long> hits=new LinkedHashMap<>();
        var body=calls.get(0);
        for(String word: args) hits.put(word,spans(body,mask(body,word)).stream().filter(word::equals).count());
        var actual=spans(body,mask(body,args.toArray(String[]::new)));
        var expected=new ArrayList<>(new LinkedHashSet<>(args));
        var actualSort=new ArrayList<>(actual); Collections.sort(expected);Collections.sort(actualSort);
        check(actualSort.equals(expected), row.getId() + "/" + probe + " highlight spans " + actual + " != " + expected);
        System.out.println("PASS " + row.getId() + "/" + probe + " highlights=" + hits + " options=" + optionIds);
    }
    public static void main(String[] args) throws Exception {
        check(spans("Before {47}。\nLast line.",mask("Before {47}。\nLast line.","47")).equals(List.of("47")),"non-final line");
        check(spans("First line.\nChoose {47} ships.",mask("First line.\nChoose {47} ships.","47")).equals(List.of("47")),"after LF should retain raw renderer offsets");
        check(spans("约47舰",mask("约47舰","47")).isEmpty(),"CJK boundary negative control");
        check(spans("约{47}舰",mask("约{47}舰","47")).equals(List.of("47")),"CJK boundary positive control");
        VerifyAddTextSmall.bootParser();
        Global.setSettings(proxy(SettingsAPI.class,(p,m,a)->switch(m.getName()) {
            case "getBoolean","isDevMode" -> false; case "getFloat" -> 1f;case "getInt" -> 1;case "getColor" -> java.awt.Color.WHITE; default -> throw new AssertionError(m);
        }));
        var engine=com.fs.starfarer.campaign.rules.Rules.class;
        org.apache.log4j.Logger.getLogger(engine).setLevel(org.apache.log4j.Level.ERROR);
        var paths=Class.forName("com.fs.util.C");
        paths.getMethod("o00000",String.class,boolean.class,java.lang.Object.class).invoke(paths.getMethod("Object").invoke(null),args[0],false,null);
        engine.getMethod("o00000",String.class,Class.forName("com.fs.starfarer.loading.ResourceLoaderState")).invoke(null,"data/campaign/rules.csv",null);
        var candidates=new JSONArray(Files.readString(Path.of(args[1]),StandardCharsets.UTF_8));
        for(int i=0;i<candidates.length();i++) {
            var c=candidates.getJSONObject(i); var id=c.getString("id");
            var rows=(Collection<?>)engine.getMethod("o00000",String.class).invoke(null,c.getString("trigger"));
            var row=rows.stream().map(RuleAPI.class::cast).filter(r->r.getId().equals(id)).findFirst().orElseThrow();
            check(row.getText().size()==1,id+" unsupported variants/opts");
            for(int p=0;p<2;p++)probe(row,c,p);
        }
        System.out.println("PASS highlight fixtures=" + candidates.length() + ", probes=" + candidates.length()*2);
    }
}
