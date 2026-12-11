import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.*;
import com.fs.starfarer.api.campaign.rules.*;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import java.awt.Color;
import java.lang.reflect.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import org.json.JSONObject;
import org.json.JSONArray;

public final class VerifyArroyoZgrOptions {
    static final String PICK="DialogOptionSelected", INTERCEPT="FireAllIntercept";
    static final Set<String> MENUS=Set.of("ArroyoAskAboutZGR1opts", "ArroyoAskAboutZGR2opts");
    static final String FOUND="ArroyoAskAboutZGR4found", HINT="ArroyoAskAboutZGR4noOMKI", ALT="ArroyoAskAboutZGR4b";
    static final Set<String> APPROVED=Set.of(FOUND,HINT,ALT);
    static final Map<String,RuleAPI> rows=new HashMap<>();
    static final Map<String,String> pinned=new HashMap<>();
    static Method best,all;
    static JSONObject captions;
    static String mode;
    static final List<String> TRACE=new ArrayList<>();
    static final Map<String,List<String>> SEEN=new TreeMap<>();
    static final String Q="arroyo_askAboutZGR4", A="arroyo_askAboutZGR5a", B="arroyo_askAboutZGR5b", C="arroyo_askAboutZGR5c";

    static void require(boolean b,String msg) { VerifyAddTextSmall.check(b,msg); }
    static <T>T proxy(Class<T> c,InvocationHandler h) { return VerifyAddTextSmall.proxy(c,h); }
    static String id(RuleAPI r) { return r==null?"none":r.getId(); }
    static Object invoke(Method m,Object instance,Object[] a) throws Throwable {
        try { return m.invoke(instance,a); } catch(InvocationTargetException e) { throw e.getCause(); }
    }
    static List<String> ids(Collection<? extends RuleAPI> rs) {return rs.stream().map(RuleAPI::getId).toList();}

    static final class Conversation {
        final Map<String,MemoryAPI> scope=new LinkedHashMap<>();
        final List<String> trace=new ArrayList<>(), bodies=new ArrayList<>();
        final Map<String,String> options=new LinkedHashMap<>();
        final InteractionDialogAPI dialog;
        String pendingId,pendingText;
        int askedWrites;
        Conversation(boolean found,boolean hint,boolean mercs,boolean met,boolean weird) {
            for(String n:List.of("local","global","player","entity","market","faction","person","target","sourceMarket")) scope.put(n,new com.fs.starfarer.campaign.rules.Memory());
            var player=mem("player");
            scope.put("player",proxy(MemoryAPI.class,(p,m,a)->{
                var outcome=invoke(m,player,a);
                if(m.getName().equals("set")&&a[0].equals("$askedArroyoAboutZGR")) {
                    require(player.getBoolean("$askedArroyoAboutZGR"),"asked flag became false");
                    askedWrites++;
                    trace.add("asked");
                }
                return outcome;
            }));
            mem("global").set("$foundOneslaught",found);
            mem("global").set("$gaDHO_zgrHintedButDidNotNameThreat",hint);
            mem("global").set("$foundZGRabyssMercs",mercs);
            player.set("$metZGR",met);
            player.set("$encounteredWeird",weird);
            var text=proxy(TextPanelAPI.class,(p,m,a)->{
                require(m.getName().equals("addParagraph")&&a.length==1&&pendingId!=null&&Objects.equals(a[0],pendingText),"unexpected text callback "+m);
                bodies.add(pendingId); trace.add("text:"+pendingId); pendingId=null; pendingText=null;
                return null;
            });
            var optionPanel=proxy(OptionPanelAPI.class,(p,m,a)->switch(m.getName()){
                case "clearOptions" -> { options.clear(); trace.add("clear"); yield null; }
                case "addOption" -> {
                    require(a.length==3&&a[2]==null,"unsupported option callback "+m);
                    String aid=(String)a[1],label=(String)a[0];
                    require(options.put(aid,label)==null,"duplicate option "+aid); trace.add("publish:"+aid);
                    yield null;
                }
                case "hasOption" -> options.containsKey(a[0]);
                default -> throw new AssertionError(m);
            });
            var target=proxy(SectorEntityToken.class,(p,m,a)->switch(m.getName()){
                case "getActivePerson","getMarket" -> null;
                case "getMemoryWithoutUpdate","getMemory" -> mem("entity");
                default -> throw new AssertionError(m);
            });
            dialog=proxy(InteractionDialogAPI.class,(p,m,a)->switch(m.getName()){
                case "getTextPanel" -> text;
                case "getOptionPanel" -> optionPanel;
                case "getInteractionTarget" -> target;
                case "getPlugin" -> null;
                default -> throw new AssertionError(m);
            });
            var rules=proxy(RulesAPI.class,(p,m,a)->switch(m.getName()){
                case "getBestMatching" -> {
                    require(a[3]==scope,"best scope drift");
                    var hit=(RuleAPI)invoke(best,null,a);
                    if(INTERCEPT.equals(a[1])) require(hit==null,"unexpected intercept");
                    trace.add("best:"+a[1]+":"+id(hit)); yield hit;
                }
                case "getAllMatching" -> {
                    require(a[3]==scope&&MENUS.contains(a[1]),"unexpected FireAll scope");
                    @SuppressWarnings("unchecked") var hits=(List<RuleAPI>)invoke(all,null,a);
                    trace.add("all:"+a[1]+":"+ids(hits)); yield hits;
                }
                case "performTokenReplacement" -> {
                    String rid=(String)a[0],value=(String)a[1];
                    if(rows.containsKey(rid)&&rows.get(rid).getText().contains(value)) {
                        require(pendingId==null,"pending text overwritten");
                        if(pinned.containsKey(rid)) require(pinned.get(rid).equals(value),"wrong exact payload "+rid);
                        pendingId=rid; pendingText=value.replace("$shipOrFleet","fleet").replace("$playerFirstName","Captain");
                        yield pendingText;
                    }
                    yield value;
                }
                default -> throw new AssertionError(m);
            });
            Global.setSector(proxy(SectorAPI.class,(p,m,a)->{require(m.getName().equals("getRules"),m.toString());return rules;}));
        }
        MemoryAPI mem(String name) { return scope.get(name); }
        void setSelection(String name) { mem("local").set("$option",name); }
        boolean step(String option,boolean wasPublished) {
            if(wasPublished) require(options.containsKey(option),"option not published "+option+" "+options.keySet());
            trace.add("pick:"+option);setSelection(option);
            return FireBest.fire(null,dialog,scope,PICK);
        }
        void lastBody(String expected) {
            require(!bodies.isEmpty()&&bodies.get(bodies.size()-1).equals(expected),"unexpected body "+expected+" "+bodies);
            require(bodies.stream().filter(APPROVED::contains).count()==(APPROVED.contains(expected)?1:0),"unexpected target multiplicity");
        }
        void lastBodyAfterFollowup(String menuRule) {
            require(bodies.size()>=2&&bodies.get(bodies.size()-1).equals("ArroyoAskAboutZGR5c")
                    &&bodies.get(bodies.size()-2).equals(menuRule),"unexpected 5c follow-up bodies "+bodies);
        }
        void collect(String label) {
            require(pendingId==null,"lost paragraph "+pendingId);
            TRACE.add("scene:"+label); TRACE.addAll(trace); TRACE.add("final:"+options.keySet());
        }
        List<String> matches(String option) throws Throwable {
            setSelection(option);
            @SuppressWarnings("unchecked") var hits=(List<RuleAPI>)invoke(all,null,new Object[]{null,PICK,dialog,scope});
            var result=ids(hits); trace.add("matched:"+option+":"+result); return result;
        }
    }

    static void proveMenu(Conversation c,String row) throws Exception {
        var actual=c.options.entrySet().stream().map(e->e.getKey()+":"+e.getValue()).toList();
        var expected=List.of(captions.getJSONObject(row).getString(mode).split("\n",-1));
        require(actual.equals(expected),"native caption mismatch for "+row+": "+actual);
        var prior=SEEN.putIfAbsent(row,actual);
        require(prior==null||prior.equals(actual),"repeat caption mismatch "+row);
    }
    static void arroyo(String label,boolean found,boolean hint,boolean mercs,boolean met,String choice,String expected) throws Throwable {
        var c=new Conversation(found,hint,mercs,met,found);
        require(c.step("arroyo_askAboutZGR",false),"Arroyo intro");
        require(c.askedWrites==1,"intro flag missing");
        if(mercs&&!met) {
            require(c.step("arroyo_askAboutZGRoptEresp",true),"report ship");
            require(c.mem("local").getBoolean("$toldAboutMercs"),"ship report state not written");
            require(c.step("arroyo_askAboutZGR2",true),"ship report menu");
        } else require(c.step("arroyo_askAboutZGRoptAresp",true),"Arroyo option A");
        require(c.step("arroyo_askAboutZGR3"+choice,true),"Arroyo continuation source");
        require(List.copyOf(c.options.keySet()).equals(List.of(Q)),"Continue wasn't actually published");
        boolean shown=c.step(Q,true);
        require(shown==!expected.equals("none"),"unexpected continuation outcome");
        require(c.askedWrites==(shown?2:1)&&c.mem("player").getBoolean("$askedArroyoAboutZGR"),"asked writes changed");
        if(shown) {
            c.lastBody(expected);
            var menu=expected.equals(ALT)?List.of(C,"arroyo_askAboutZGR6c","arroyo_askAboutZGR6d"):List.of(A,B,C);
            require(List.copyOf(c.options.keySet()).equals(menu),"Arroyo continuation IDs changed "+c.options.keySet());
            proveMenu(c,expected);
            if(!expected.equals(ALT)) {
                require(c.matches(A).equals(List.of("ArroyoAskAboutZGR5a")),"5a native match");
                // The unquoted CSV condition spells 5b-a; do not infer native semantics by string equality.
                require(c.matches(B).equals(List.of("ArroyoAskAboutZGR5b")),"published 5b lost its RC9 match");
                require(c.matches(B+"-a").isEmpty(),"literal suffixed value unexpectedly matched");
            }
            require(c.matches(C).equals(List.of("ArroyoAskAboutZGR5c")),"5c native match");
            require(c.step(C,true),"5c native follow-up missing");
            c.lastBodyAfterFollowup(expected);
            require(List.copyOf(c.options.keySet()).equals(List.of("arroyo_askAboutZGR6b","arroyo_askAboutZGR6a")),"5c follow-up IDs changed");
        } else {
            require(c.bodies.stream().noneMatch(APPROVED::contains),"unexpected approved text without branch");
            require(List.copyOf(c.options.keySet()).equals(List.of(Q)),"no-route screen changed");
        }
        c.collect(label);
    }

    static void forced(String label,boolean found,boolean hint,String... candidates) throws Throwable {
        var c=new Conversation(found,hint,true,false,found);
        var actual=c.matches(Q);
        var expected=Set.of(candidates);
        require(actual.size()==expected.size()&&Set.copyOf(actual).equals(expected),"mixed-state matches changed "+actual);
        var hit=(RuleAPI)invoke(best,null,new Object[]{null,PICK,c.dialog,c.scope});
        require(expected.contains(id(hit)),"mixed-state winner outside expected eligibility");
        // Record the eligible set, not a tie winner from direct synthetic memory states.
        TRACE.add("forced:"+label+":"+new TreeSet<>(actual));
    }

    public static void main(String[] args) throws Throwable {
        require(args.length==5,"mode input-root witness output-folder expected-rules-jar");
        mode=args[0]; require(Set.of("stock","baseline","overlay").contains(mode),"invalid mode");
        VerifyAddTextSmall.bootParser();
        Global.setSettings(proxy(SettingsAPI.class,(p,m,a)->switch(m.getName()){
            case "getBoolean","isDevMode" -> false;case "getFloat" -> 1f;case "getInt" -> 1;case "getColor" -> Color.WHITE;
            default -> throw new AssertionError(m);
        }));
        var E=com.fs.starfarer.campaign.rules.Rules.class;
        require(Files.isSameFile(Path.of(E.getProtectionDomain().getCodeSource().getLocation().toURI()),Path.of(args[4])),"Rules class provenance");
        var paths=Class.forName("com.fs.util.C");
        paths.getMethod("o00000",String.class,boolean.class,Object.class).invoke(paths.getMethod("Object").invoke(null),args[1],false,null);
        E.getMethod("o00000",String.class,Class.forName("com.fs.starfarer.loading.ResourceLoaderState")).invoke(null,"data/campaign/rules.csv",null);
        best=E.getMethod("o00000",String.class,String.class,InteractionDialogAPI.class,Map.class);
        all=E.getMethod("Ò00000",String.class,String.class,InteractionDialogAPI.class,Map.class);
        JSONObject proof=new JSONObject(Files.readString(Path.of(args[2]),StandardCharsets.UTF_8));
        captions=proof.getJSONObject("captions");
        for(String trigger:List.of(PICK,"ArroyoAskAboutZGR1opts","ArroyoAskAboutZGR2opts",INTERCEPT)) {
            var candidates=com.fs.starfarer.campaign.rules.Rules.o00000(trigger);
            var expected=proof.getJSONObject("buckets").getJSONArray(trigger);
            require(expected.length()==candidates.size(),"incomplete bucket "+trigger);
            int i=0;
            for(var r:candidates) {
                rows.put(r.getId(),r);
                require(expected.getString(i++).equals(r.getId()),"ordered candidate drift: "+trigger+" "+r.getId());
            }
            TRACE.add("bucket:"+trigger+":"+candidates.size());
        }
        for(String rule:List.of(FOUND,HINT,ALT)) {
            String payload=proof.getJSONObject("bodies").getJSONObject(rule).getString(mode);
            require(rows.get(rule).getText().equals(List.of(payload)),"native parsed body differs "+rule);
            pinned.put(rule,payload);
        }
        arroyo("found-a",true,false,false,true,"a",FOUND);
        arroyo("found-both-flags",true,true,false,true,"b",FOUND);
        arroyo("found-after-meeting-mercs",true,false,true,true,"d",FOUND);
        arroyo("hint-only",false,true,false,true,"b",HINT);
        arroyo("hint-after-meeting-mercs",false,true,true,true,"a",HINT);
        arroyo("mercs-report",false,false,true,false,"c",ALT);
        arroyo("mercs-over-found",true,false,true,false,"c",ALT);
        arroyo("no-branch",false,false,false,true,"d","none");
        forced("hint-and-unmet-mercs",false,true,HINT,ALT);
        forced("found-and-unmet-mercs",true,true,FOUND,ALT);
        require(SEEN.keySet().equals(APPROVED),"missing native menu proof");
        var out=Path.of(args[3]);
        Files.writeString(out.resolve("trace-"+mode+".json"),new JSONArray(TRACE).toString(2)+"\n",StandardCharsets.UTF_8);
        Files.writeString(out.resolve("displays-"+mode+".json"),new JSONObject(SEEN).toString(2)+"\n",StandardCharsets.UTF_8);
        System.out.printf("PASS %s: %d control events; two target menus and mercs menu exact%n",mode,TRACE.size());
    }
}
