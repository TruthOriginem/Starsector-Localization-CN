import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.*;
import com.fs.starfarer.api.campaign.rules.*;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireAll;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.campaign.rules.Memory;
import com.fs.starfarer.campaign.rules.Rules;
import com.fs.util.C;
import java.awt.Color;
import java.lang.reflect.*;
import java.nio.file.*;
import java.util.*;
import org.json.*;

/** Runs native matching and command application; UI/sector are observation stubs. */
public final class VerifyDaudDispatch {
    static final String P="TseenKeAskDaud", A="tseenKe_askDaud", HUB=P+"Opts",
        CLICK="DialogOptionSelected", ROOT="PopulateOptions", IN="FireAllIntercept";
    static final Set<String> BODY=Set.of("2","OptF","SelA","SelB","SelC","OpA","OpB","OpC2","OpD","OpE","OpF");
    static final Set<String> covered=new TreeSet<>();
    static final List<String> cases=new ArrayList<>();
    static Method best, all;
    static JSONObject expected;
    static String label;
    static void ck(boolean ok,String message) { if(!ok) throw new AssertionError(message); }
    static <T> T proxy(Class<T> t,InvocationHandler h) {return VerifyAddTextSmall.proxy(t,h);}

    static class Scene {
        final Map<String,MemoryAPI> mem=new HashMap<>();
        final Map<String,String> options=new LinkedHashMap<>();
        final List<String> steps=new ArrayList<>(), bodies=new ArrayList<>(), rowIds=new ArrayList<>(), rawText=new ArrayList<>();
        final InteractionDialogAPI dialog;

        Scene(boolean metDaud, boolean metRao, boolean person) {
            for(String key:List.of("local","entity","global","player","market","faction","personFaction")) mem.put(key,new Memory());
            put("local","$id",person?"heg_ga_officer":"other_officer");
            if(metDaud) put("player","$metDaud",true);
            if(metRao) put("global","$metOrcusRao",true);
            put("entity","$option","not_the_clicked_option");
            var panel=proxy(TextPanelAPI.class,(p,m,a)->{
                ck(m.getName().equals("addParagraph") && a[0] instanceof String,"text panel "+m);
                bodies.add((String)a[0]); return null;
            });
            var opts=proxy(OptionPanelAPI.class,(p,m,a)->switch(m.getName()) {
                case "clearOptions" -> { options.clear(); steps.add("clear"); yield null; }
                case "addOption" -> { var id=(String)a[1]; var value=(String)a[0]; if(id.startsWith(A)) ck(value.equals(expectedLabel(id)),"label mismatch on add: "+id+" "+value); options.put(id,value); steps.add("add:"+id); yield null; }
                case "removeOption" -> { var id=(String)a[0]; options.remove(id); steps.add("remove:"+id); yield null; }
                default -> throw new AssertionError(m);
            });
            dialog=proxy(InteractionDialogAPI.class,(p,m,a)->switch(m.getName()) {
                case "getTextPanel" -> panel;
                case "getOptionPanel" -> opts;
                case "getInteractionTarget" -> null;
                default -> throw new AssertionError(m);
            });
            var rules=proxy(RulesAPI.class,(p,m,a)->switch(m.getName()) {
                case "getBestMatching" -> {
                    ck(mem==a[3],"scope changed");
                    String trigger=(String)a[1];
                    ck(trigger.equals(CLICK)||trigger.equals(IN),"unexpected matching "+trigger);
                    var r=(RuleAPI) best.invoke(null,a);
                    if(trigger.equals(CLICK)) {
                        var id=r==null?"none":r.getId(); steps.add("best:"+id);
                        if(r!=null) { ck(id.startsWith(P),"unexpected local winner "+id); rowIds.add(id); }
                    } else ck(r==null,"global FireAll intercept took over");
                    yield r;
                }
                case "getAllMatching" -> {
                    ck(mem==a[3],"scope changed");
                    String trigger=(String)a[1];
                    ck(List.of(ROOT,HUB).contains(trigger),"unexpected FireAll: "+trigger);
                    ck(trigger.equals(mem.get("entity").getString("$fireAllTrigger")),"wrong FireAll routing flag");
                    @SuppressWarnings("unchecked") var selected=(List<RuleAPI>)all.invoke(null,a);
                    // Run the native matcher for the complete bucket. The shared menu's other
                    // NPC/quest actions are out of scope and are not executed against UI stubs.
                    var scoped=selected.stream().filter(r->!trigger.equals(ROOT)||r.getId().startsWith("TseenKeAsk")).toList();
                    var ids=scoped.stream().map(RuleAPI::getId).toList();
                    steps.add("all:"+trigger+":"+ids);
                    rowIds.addAll(ids.stream().filter(i->i.startsWith(P)).toList());
                    yield scoped;
                }
                case "performTokenReplacement" -> {
                    ck(mem==a[3],"replacement memory changed"); var v=(String)a[1];
                    ck(!v.contains("$"),"unexpected display token "+v); rawText.add(v); yield v;
                }
                default -> throw new AssertionError(m);
            });
            Global.setSector(proxy(SectorAPI.class,(p,m,a)->switch(m.getName()) {
                case "getRules" -> rules;
                default -> throw new AssertionError(m);
            }));
        }
        void put(String scope,String key,java.lang.Object v){mem.get(scope).set(key,v,0f);}
        boolean flag(String key){return mem.get("local").getBoolean(key);}
        void populate(){FireAll.fire(null,dialog,mem,ROOT);}
        void click(String suffix){
            var id=A+suffix;
            ck(options.containsKey(id),"option not published: "+id+" visible="+options.keySet());
            put("local","$option",id);
            ck(FireBest.fire(null,dialog,mem,CLICK),"click did not fire: "+id);
        }
        void want(String... suffixes){
            var got=options.keySet().stream().filter(i->i.startsWith(A)).map(i->i.substring(A.length())).toList();
            ck(got.equals(Arrays.asList(suffixes)),"expected "+Arrays.toString(suffixes)+" got "+got+" "+steps);
        }
        void checkBodyAndOptions() throws JSONException {
            var oracle=new ArrayList<String>();
            for(var id:rowIds) {
                String text=expected.getJSONObject(id).getString("text").trim();
                if(!text.isEmpty()) {
                    if (BODY.contains(id.substring(P.length()))) covered.add(id);
                    oracle.add(text);
                }
            }
            ck(oracle.equals(bodies),"paragraphs differ expected="+oracle+" captured="+bodies+" events="+steps);
            for(var entry:options.entrySet()) {
                if(!entry.getKey().startsWith(A)) continue;
                String value=null;
                for(var i=expected.keys();i.hasNext();) {
                    var r=expected.getJSONObject((String)i.next());
                    for(var opt:r.getString("options").split("\\n"))
                        if (opt.startsWith(entry.getKey()+":")) value=opt.substring(opt.indexOf(':')+1).trim();
                }
                ck(entry.getValue().equals(value),"label mismatch "+entry+" expected "+value);
            }
        }
        void done(String name) throws JSONException {
            checkBodyAndOptions();
            var trace=name+" "+steps+" flags="+List.of(flag("$saidDaud"),flag("$gaveINTSECopinion"),flag("$saidINTSECreally"),flag("$gaveDaudOpinion"),flag("$saidDaudOp"))+" menu="+options.keySet();
            cases.add(trace);
            System.out.println("PASS "+label+" "+trace+" with "+bodies.size()+" paragraphs");
            for(String b:bodies) System.out.println("  "+b);
            if(options.containsKey(A)) System.out.println("  entry label="+options.get(A));
        }
    }
    static String expectedLabel(String id) throws JSONException {
        String value=null;
        for(var i=expected.keys();i.hasNext();) {
            var r=expected.getJSONObject((String)i.next());
            for(var opt:r.getString("options").split("\\n")) if(opt.startsWith(id+":")) {
                ck(value==null,"multiple labels for "+id);
                value=opt.substring(opt.indexOf(':')+1).trim();
            }
        }
        return value;
    }

    static void begin(Scene s){s.populate();s.want("");s.click("");s.want("SelA","SelB","SelC");ck(s.flag("$saidDaud"),"entry did not mark spoken");}
    static void examine() throws JSONException {
        for(int n=0;n<4;n++) {
            var s=new Scene(n!=0,false,n!=1);
            if(n==2) s.put("local","$saidDaud",true);
            s.populate();
            if(n==3) s.want(""); else s.want();
            s.done(List.of("Daud not met","wrong officer","already asked","entry eligible").get(n));
        }
        for(boolean metRao:List.of(false,true)) {
            for(String choice:metRao?List.of("A","B","C","D","E","F"):List.of("A","B","C","D","E")) {
                var s=new Scene(true,metRao,true); begin(s);
                if(choice.equals("A")){s.click("SelA");s.want("SelB","SelC");}
                if(choice.equals("B")){s.click("SelB");s.want("SelC");}
                s.click("SelC");
                if(metRao) s.want("OpA","OpB","OpC","OpD","OpE","OpF");
                else s.want("OpA","OpB","OpC","OpD","OpE");
                s.click("Op"+choice);
                if(choice.equals("C")){s.want("OpC2");s.click("OpC2");}
                ck(s.flag("$gaveDaudOpinion")&&s.flag("$saidDaudOp"),"terminal state unchanged");
                var last=s.steps.lastIndexOf("best:"+P+"Op"+(choice.equals("C")?"C2":choice));
                ck(last>=0 && s.steps.subList(last+1,s.steps.size()).stream().noneMatch(l->l.startsWith("add:"+A)),"exit republished local options");
                ck(s.steps.stream().anyMatch(l->l.startsWith("all:"+ROOT) && l.endsWith(metRao?"[TseenKeAskRao]":"[]")),"back to root menu missing");
                ck(s.steps.stream().anyMatch(l->l.contains(P+"OptF")), "missing exit callback");
                s.done("Rao="+metRao+" opinion="+choice);
            }
        }
        var expectedIds=new TreeSet<String>(); for(var suffix:BODY) expectedIds.add(P+suffix);
        ck(covered.equals(expectedIds),"missing approved bodies "+covered);
        ck(!covered.contains(P+"OpE2"),"unpublished follow-up ran");
        System.out.println("PASS "+label+" 11 approved bodies, entry label, 15 native scenarios");
    }
    public static void main(String[] args)throws Exception {
        var root=Path.of(args[0]); label=args[1]; expected=new JSONObject(Files.readString(Path.of(args[2]))).getJSONObject(label);
        VerifyAddTextSmall.bootParser();
        Global.setSettings(proxy(SettingsAPI.class,(p,m,a)->switch(m.getName()) {
            case "isDevMode","getBoolean" -> false; case "getFloat" -> 1f; case "getInt" -> 1; case "getColor" -> Color.WHITE;
            default -> throw new AssertionError(m);
        }));
        C.Object().Õ00000(root.toString());
        Rules.class.getMethod("o00000",String.class,Class.forName("com.fs.starfarer.loading.ResourceLoaderState")).invoke(null,"data/campaign/rules.csv",null);
        var sig=new Class<?>[]{String.class,String.class,InteractionDialogAPI.class,Map.class};
        best=Rules.class.getMethod("o00000",sig); all=Rules.class.getMethod("Ò00000",sig);
        for(var spec:Map.of(CLICK,6546,ROOT,371,IN,1,HUB,6).entrySet())
            ck(Rules.o00000(spec.getKey()).size()==spec.getValue(),"bucket "+spec);
        examine();
        Files.writeString(Path.of(args[3]),new JSONArray(cases).toString(2)+"\n");
    }
}
