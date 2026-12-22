import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.campaign.rules.Memory;
import com.fs.starfarer.campaign.rules.Rules;
import com.fs.util.C;
import java.awt.Color;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import org.json.JSONArray;
import org.json.JSONObject;

/** RC9 native gate/matching and dispatch for the seven relocated Rao/Dolos captions. */
public final class VerifyRaoDolos {
    private static final String GATE="raoAskDiktatDolos", ENTRY="rao_askDiktatName", CLICK="DialogOptionSelected";
    private static final String FIRE_ALL="RaoAskDiktatDolosOpts1", INTERCEPT="FireAllIntercept", PREFIX="RaoAskDolosOpts";
    private static final String CONTINUE="rao_askDolosOptEsel2";
    private static final List<String> ABC=List.of("A", "B", "C", "D", "E", "F");
    private static final List<String> TRACE=new ArrayList<>();
    private static final Map<String,String> EXPECT=new LinkedHashMap<>(), SHOWN=new TreeMap<>();
    private static Method nativeBest;

    private static void check(boolean ok,String context) { VerifyAddTextSmall.check(ok,context); }
    private static void eq(Object got,Object expected,String context) {
        check(Objects.equals(got,expected),context+": expected="+expected+", got="+got);
    }
    private static String selection(String suffix) { return "rao_askDolosOpt"+suffix+"sel1"; }
    private static List<String> ids(List<RuleAPI> rows) { return rows.stream().map(RuleAPI::getId).toList(); }
    private static RuleAPI queryBest(String caller,String trigger,InteractionDialogAPI dialog,Map<String,MemoryAPI> mem) throws Exception {
        return (RuleAPI)nativeBest.invoke(null,caller,trigger,dialog,mem);
    }
    private static void see(String id,String caption) {
        eq(caption,EXPECT.get(id),"native caption "+id);
        String prev=SHOWN.putIfAbsent(id,caption);
        if(prev!=null) eq(prev,caption,"repeated caption "+id);
    }
    private static final class Scene {
        final Map<String,MemoryAPI> mem=new LinkedHashMap<>();
        final Map<String,String> menu=new LinkedHashMap<>();
        final List<String> wins=new ArrayList<>();
        final List<String> paragraphs=new ArrayList<>();
        final InteractionDialogAPI dialog;
        int clears;
        Scene(String name,String id,boolean told,boolean alreadyAsked,boolean standoff) {
            TRACE.add("scene:"+name);
            for(String s:List.of("local","entity","global","player","market","faction","personFaction",
                    "person","target","sourceMarket")) mem.put(s,new Memory());
            set("local","$id",id);
            if(told) set("player","$macarioMentionedOrcusRao",true);
            if(alreadyAsked) set("local","$saidWhyDolosInterested",true);
            if(standoff) set("global","$askoniaStandoffCompleted",true);
            var text=VerifyAddTextSmall.proxy(TextPanelAPI.class,(p,m,a)->{
                check(m.getName().equals("addParagraph") && a.length==1,"unmodeled text API "+m);
                paragraphs.add((String)a[0]);
                TRACE.add("paragraph");
                return null;
            });
            var opts=VerifyAddTextSmall.proxy(OptionPanelAPI.class,(p,m,a)->switch(m.getName()) {
                case "clearOptions" -> { ++clears;menu.clear();TRACE.add("clear");yield null; }
                case "hasOption" -> menu.containsKey(a[0]);
                case "addOption" -> {
                    check(a.length==3 && a[2]==null,"unmodeled option shape "+m);
                    String key=(String)a[1];
                    check(!menu.containsKey(key),"duplicate option "+key);
                    menu.put(key,(String)a[0]);TRACE.add("add:"+key);yield null;
                }
                default -> throw new AssertionError("unmodeled option API "+m);
            });
            dialog=VerifyAddTextSmall.proxy(InteractionDialogAPI.class,(p,m,a)->switch(m.getName()) {
                case "getTextPanel" -> text;
                case "getOptionPanel" -> opts;
                case "getInteractionTarget", "getPlugin" -> null;
                default -> throw new AssertionError("unmodeled dialog API "+m);
            });
            var rules=VerifyAddTextSmall.proxy(RulesAPI.class,(p,m,a)->{
                check(a[3]==mem,"native memory-map rebound");
                return switch(m.getName()) {
                    case "getBestMatching" -> {
                        var trigger=(String)a[1];
                        check(List.of(CLICK,"SetHegTitle",INTERCEPT).contains(trigger),"unexpected firebest "+trigger);
                        var row=queryBest((String)a[0],trigger,dialog,mem);
                        String hit=row==null?"none":row.getId();
                        TRACE.add("best:"+a[0]+":"+trigger+":"+hit);
                        if (trigger.equals(INTERCEPT)) {
                            check(row==null,"unexpected interceptor "+hit);
                            eq(mem.get("entity").getString("$fireAllTrigger"),FIRE_ALL,"native FireAll scope");
                            check(!mem.get("local").contains("$fireAllTrigger"),"native FireAll trigger leaked to local");
                        } else { check(row!=null,"no route for "+trigger);wins.add(hit); }
                        yield row;
                    }
                    case "getAllMatching" -> {
                        eq(a[0],GATE+"2","actual FireAll caller");
                        eq(a[1],FIRE_ALL,"actual FireAll trigger");
                        var rows=Rules.Ò00000((String)a[0],FIRE_ALL,dialog,mem);
                        var order=ids(rows);
                        eq(order,ABC.stream().map(s->PREFIX+s).toList(),"publishers/order");
                        TRACE.add("all:"+order);yield rows;
                    }
                    case "performTokenReplacement" -> {
                        var shown=(String)a[1];
                        check(!shown.contains("$"),"unmodeled display token at "+a[0]);
                        yield shown;
                    }
                    default -> throw new AssertionError("unmodeled rules API "+m);
                };
            });
            Global.setSector(VerifyAddTextSmall.proxy(SectorAPI.class,(p,m,a)->{
                check(m.getName().equals("getRules"),"unmodeled sector API "+m);
                return rules;
            }));
        }
        void set(String scope,String k,Object v){mem.get(scope).set(k,v,0f);}
        RuleAPI gate(boolean enabled) {
            // Evaluate the four parsed RC9 predicates directly. Matching the unrelated
            // PopulateOptions bucket would also evaluate other Rao/Commission rules.
            var rows=Rules.o00000("PopulateOptions").stream().filter(r->r.getId().equals(GATE)).toList();
            eq(rows.size(),1,"Rao gate rule uniqueness");
            var row=rows.get(0);
            eq(row.getConditions().size(),4,"Rao gate predicate count");
            var result=row.getConditions().stream().map(c->c.isTrueFor(row.getId(),dialog,mem)).toList();
            boolean actual=result.stream().allMatch(Boolean::booleanValue);
            eq(actual,enabled,"Rao parsed gate");
            TRACE.add("gate:"+result);
            return actual?row:null;
        }
        void click(String option,String... expected) {
            check(menu.containsKey(option),"unpublished click "+option);
            set("local","$option",option);
            int from=wins.size();
            TRACE.add("click:"+option);
            check(FireBest.fire(null,dialog,mem,CLICK),"failed native firebest "+option);
            eq(wins.subList(from,wins.size()),List.of(expected),"dispatch "+option);
        }
        void matchOption(String oid,String expected) throws Exception {
            check(menu.containsKey(oid),"unpublished match "+oid);
            set("local","$option",oid);
            var winner=queryBest(null,CLICK,dialog,mem);
            check(winner!=null,"unmatched "+oid);
            eq(winner.getId(),expected,"native destination "+oid);
            TRACE.add("destination:"+oid+":"+winner.getId());
        }
        void route(boolean commission) throws Exception {
            var row=gate(true);
            // Only the title/dispatch phase needs commission state; avoid unrelated commission gates.
            if(commission) set("player","$fcm_faction","hegemony");
            eq(row.getOptions().size(),1,"opening option count");
            var option=row.getOptions().get(0);
            eq(option.id,ENTRY,"opening option id");eq(option.order,6f,"opening option order");
            menu.put(option.id,option.text);
            click(ENTRY,GATE+"2",commission?"SetHegTitleA":"SetHegTitleB");
            String lower=commission?"captain-auxiliary":"captain";
            String upper=commission?"Captain-auxiliary":"Captain";
            eq(mem.get("local").getString("$titleHeg"),lower,"lower title memory");
            eq(mem.get("local").getString("$TitleHeg"),upper,"upper title memory");
            TRACE.add("titles:"+lower+":"+upper);
            eq(new ArrayList<>(menu.keySet()),ABC.stream().map(VerifyRaoDolos::selection).toList(),"native menu/order");
            eq(clears,1,"entry clear count");eq(paragraphs.size(),1,"entry paragraph count");
            for(var letter:ABC){
                String oid=selection(letter);
                see(oid,menu.get(oid));
                matchOption(oid,PREFIX+letter+"sel1");
            }
            click(selection("E"),PREFIX+"Esel1");
            eq(new ArrayList<>(menu.keySet()),List.of(CONTINUE),"E continuation menu");
            eq(paragraphs.size(),2,"E paragraph count");
            see(CONTINUE,menu.get(CONTINUE));
            click(CONTINUE,PREFIX+"Esel2");
            eq(new ArrayList<>(menu.keySet()),List.of("rao_askDiktatDolosYourTurnSel"),"post-E menu");
            eq(paragraphs.size(),3,"post-E paragraph count");
            eq(clears,3,"all clear count");
            eq(mem.get("local").getString("$option"),CONTINUE,"final selected E option");
            TRACE.add("exit:"+menu.keySet());
        }
    }
    public static void main(String[] args) throws Exception {
        check(args.length==5,"mode input-root manifest output-folder expected-rules-jar");
        String mode=args[0];
        check(List.of("stock","baseline","overlay").contains(mode),"mode");
        var input=Path.of(args[1]).toRealPath();var out=Path.of(args[3]).toRealPath();
        var expectedJar=Path.of(args[4]).toRealPath();
        eq(Path.of(Rules.class.getProtectionDomain().getCodeSource().getLocation().toURI()).toRealPath(),expectedJar,"Rules class source");
        var moves=new JSONObject(Files.readString(Path.of(args[2]),StandardCharsets.UTF_8)).getJSONArray("moves");
        check(moves.length()==7,"oracle count");
        for(int i=0;i<moves.length();++i){
            var item=moves.getJSONObject(i);
            String id=item.getString("new_id");
            check(EXPECT.put(id,item.getString(mode.equals("overlay")?"chinese":"english"))==null,"duplicate oracle "+id);
        }
        VerifyAddTextSmall.bootParser();
        Global.setSettings(VerifyAddTextSmall.proxy(SettingsAPI.class,(p,m,a)->switch(m.getName()){
            case "isDevMode", "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getColor" -> Color.WHITE;
            default -> throw new AssertionError("unmodeled settings API "+m);
        }));
        C.Object().Õ00000(input.toString());
        Rules.class.getMethod("o00000",String.class,Class.forName("com.fs.starfarer.loading.ResourceLoaderState"))
                .invoke(null,"data/campaign/rules.csv",null);
        nativeBest=Rules.class.getMethod("o00000",String.class,String.class,InteractionDialogAPI.class,Map.class);
        for(var e:Map.of(CLICK,6546,"PopulateOptions",371,FIRE_ALL,6,INTERCEPT,1,"SetHegTitle",2).entrySet())
            eq(Rules.o00000(e.getKey()).size(),e.getValue(),"native rule bucket "+e.getKey());
        new Scene("wrong-id","other",true,false,false).gate(false);
        new Scene("macario-not-mentioned","rao",false,false,false).gate(false);
        new Scene("already-asked","rao",true,true,false).gate(false);
        new Scene("standoff-complete","rao",true,false,true).gate(false);
        new Scene("regular-captain","rao",true,false,false).route(false);
        new Scene("hegemony-auxiliary","rao",true,false,false).route(true);
        eq(SHOWN.keySet(),EXPECT.keySet(),"all caption callbacks must be observed");
        Files.writeString(out.resolve("trace-"+mode+".json"),new JSONArray(TRACE).toString(2)+"\n",StandardCharsets.UTF_8);
        var seen=new JSONArray();
        for(var e:SHOWN.entrySet()) seen.put(new JSONArray(List.of(e.getKey(),e.getValue())));
        Files.writeString(out.resolve("displays-"+mode+".json"),seen.toString(2)+"\n",StandardCharsets.UTF_8);
        System.out.printf("PASS %s: %d control events, %d captions%n",mode,TRACE.size(),SHOWN.size());
    }
}
