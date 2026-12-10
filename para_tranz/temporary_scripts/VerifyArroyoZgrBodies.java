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

public final class VerifyArroyoZgrBodies {
    static final String PICK="DialogOptionSelected", INTERCEPT="FireAllIntercept";
    static final Set<String> MENUS=Set.of("ArroyoAskAboutZGR1opts", "ArroyoAskAboutZGR2opts", "ZGRstartPitch8opts");
    static final String FOUND="ArroyoAskAboutZGR4found", HINT="ArroyoAskAboutZGR4noOMKI", MERCS="ZGRstartPitch10mercs", NORMAL="ZGRstartPitch10";
    static final Set<String> APPROVED=Set.of(FOUND,HINT,MERCS);
    static final Map<String,RuleAPI> rows=new HashMap<>();
    static final Map<String,String> pinned=new HashMap<>();
    static Method best,all;

    static void require(boolean b,String msg) { VerifyAddTextSmall.check(b,msg); }
    static <T>T proxy(Class<T> c,InvocationHandler h) { return VerifyAddTextSmall.proxy(c,h); }
    static String id(RuleAPI r) { return r==null?"none":r.getId(); }
    static Object invoke(Method m,Object instance,Object[] a) throws Throwable {
        try { return m.invoke(instance,a); } catch(InvocationTargetException e) { throw e.getCause(); }
    }
    static List<String> ids(Collection<? extends RuleAPI> rs) {return rs.stream().map(RuleAPI::getId).toList();}

    static final class Conversation {
        final Map<String,MemoryAPI> scope=new LinkedHashMap<>();
        final List<String> trace=new ArrayList<>(), bodies=new ArrayList<>(), optionLabels=new ArrayList<>();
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
                    options.put(aid,label); trace.add("publish:"+aid); optionLabels.add(aid+":"+label);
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
        void print(String label) {
            require(pendingId==null,"lost paragraph "+pendingId);
            System.out.println("TRACE "+label+" "+trace+" final="+options.keySet());
            System.out.println("LABEL "+label+" "+optionLabels.stream().map(s->s.replace("\r","\\r").replace("\n","\\n")).toList());
        }
    }

    static void arroyo(String label,boolean found,boolean hint,boolean mercs,boolean met,String choice,String expected) {
        var c=new Conversation(found,hint,mercs,met,found);
        require(c.step("arroyo_askAboutZGR",false),"Arroyo intro");
        require(c.askedWrites==1,"intro flag missing");
        if(mercs&&!met) {
            require(c.step("arroyo_askAboutZGRoptEresp",true),"report ship");
            require(c.mem("local").getBoolean("$toldAboutMercs"),"ship report state not written");
            require(c.step("arroyo_askAboutZGR2",true),"ship report menu");
        } else require(c.step("arroyo_askAboutZGRoptAresp",true),"Arroyo option A");
        require(c.step("arroyo_askAboutZGR3"+choice,true),"Arroyo continuation source");
        boolean shown=c.step("arroyo_askAboutZGR4",true);
        require(shown==!expected.equals("none"),"unexpected continuation outcome");
        require(c.askedWrites==(shown?2:1)&&c.mem("player").getBoolean("$askedArroyoAboutZGR"),"asked writes changed");
        if(shown) {
            c.lastBody(expected);
            var menu=expected.equals("ArroyoAskAboutZGR4b")?List.of("arroyo_askAboutZGR5c","arroyo_askAboutZGR6c","arroyo_askAboutZGR6d"):
                List.of("arroyo_askAboutZGR5a","arroyo_askAboutZGR5b","arroyo_askAboutZGR5c");
            require(List.copyOf(c.options.keySet()).equals(menu),"Arroyo continuation menu changed "+c.options.keySet());
        } else require(c.bodies.stream().noneMatch(APPROVED::contains),"unexpected approved text without branch");
        c.print(label);
    }

    static void pitch(String label,boolean found,boolean mercs,boolean weird,String question,String expected) {
        var c=new Conversation(found,false,mercs,true,weird);
        require(c.step("zgr_makePitch7",false),"pitch intro");
        require(c.mem("global").getBoolean("$gaDHO_zgrHintedButDidNotNameThreat"),"intro did not write Arroyo flag");
        require(c.step("zgr_makePitch8",true),"pitch menu");
        if(question!=null) {
            require(c.step("zgr_makePitch9"+question,true),"pitch continuation");
            c.lastBody(expected);
            require(c.options.keySet().equals(Set.of("zgr_makePitch11")),"pitch continuation changed");
            require(c.mem("local").getString("$option").equals("zgr_makePitch10"),"pitch option state drift");
        } else {
            require(!c.options.containsKey("zgr_makePitch9a")&&!c.options.containsKey("zgr_makePitch9b"),"non-published stale options now reachable");
            require(c.bodies.stream().noneMatch(APPROVED::contains),"unselected pitch text appeared");
        }
        c.print(label);
    }

    static void stalePitch(boolean mercs,String expected) {
        var c=new Conversation(true,false,mercs,true,true);
        require(c.step("zgr_makePitch10",false),"forced continuation missing");
        c.lastBody(expected);
        require(c.options.keySet().equals(Set.of("zgr_makePitch11")),"forced continuation menu changed");
        c.print("stale-pitch-"+mercs);
    }

    static void mixedArroyoControl() throws Throwable {
        var c=new Conversation(false,true,true,false,false);
        c.setSelection("arroyo_askAboutZGR4");
        var args=new Object[]{null,PICK,c.dialog,c.scope};
        @SuppressWarnings("unchecked") var matches=(List<RuleAPI>)invoke(all,null,args);
        var choices=Set.of(HINT,"ArroyoAskAboutZGR4b");
        require(matches.size()==2&&Set.copyOf(ids(matches)).equals(choices),"mixed-state matches changed "+ids(matches));
        var hit=(RuleAPI)invoke(best,null,args);
        require(choices.contains(id(hit)),"mixed-state winner outside exact two choices");
        System.out.println("CONTROL forced-hint-and-not-met-with-mercs: both original candidates; no assumption about tie winner");
    }

    public static void main(String[] args) throws Throwable {
        VerifyAddTextSmall.bootParser();
        Global.setSettings(proxy(SettingsAPI.class,(p,m,a)->switch(m.getName()){
            case "getBoolean","isDevMode" -> false;case "getFloat" -> 1f;case "getInt" -> 1;case "getColor" -> Color.WHITE;
            default -> throw new AssertionError(m);
        }));
        var E=com.fs.starfarer.campaign.rules.Rules.class;
        var paths=Class.forName("com.fs.util.C");
        paths.getMethod("o00000",String.class,boolean.class,Object.class).invoke(paths.getMethod("Object").invoke(null),args[0],false,null);
        E.getMethod("o00000",String.class,Class.forName("com.fs.starfarer.loading.ResourceLoaderState")).invoke(null,"data/campaign/rules.csv",null);
        best=E.getMethod("o00000",String.class,String.class,InteractionDialogAPI.class,Map.class);
        all=E.getMethod("Ò00000",String.class,String.class,InteractionDialogAPI.class,Map.class);
        JSONObject proof=args.length>1?new JSONObject(Files.readString(Path.of(args[1]),StandardCharsets.UTF_8)):null;
        for(String trigger:List.of(PICK,"ArroyoAskAboutZGR1opts","ArroyoAskAboutZGR2opts","ZGRstartPitch8opts",INTERCEPT)) {
            var candidates=com.fs.starfarer.campaign.rules.Rules.o00000(trigger);
            for(var r:candidates) rows.put(r.getId(),r);
            if(proof!=null) {
                var expected=proof.getJSONObject("buckets").getJSONArray(trigger);
                require(expected.length()==candidates.size(),"incomplete bucket "+trigger);
                int i=0;
                for(var r:candidates) require(expected.getString(i++).equals(r.getId()),"ordered candidate drift: "+trigger+" "+r.getId());
            }
            System.out.println("BUCKET "+trigger+" "+candidates.size());
        }
        if(proof!=null) for(String rule:List.of(FOUND,HINT,MERCS,NORMAL)) {
            String payload=proof.getJSONObject("texts").getJSONObject(rule).getString(args[2]);
            require(rows.get(rule).getText().equals(List.of(payload)),"native parsed body differs "+rule);
            pinned.put(rule,payload);
        }
        arroyo("arroyo-found-a",true,false,false,true,"a",FOUND);
        arroyo("arroyo-found-b",true,true,false,true,"b",FOUND);
        arroyo("arroyo-found-after-met-mercs",true,false,true,true,"d",FOUND);
        arroyo("arroyo-hint-b",false,true,false,true,"b",HINT);
        arroyo("arroyo-hint-after-met-mercs",false,true,true,true,"a",HINT);
        arroyo("arroyo-mercs-report",false,false,true,false,"c","ArroyoAskAboutZGR4b");
        arroyo("arroyo-mercs-over-found",true,false,true,false,"c","ArroyoAskAboutZGR4b");
        arroyo("arroyo-no-branch",false,false,false,true,"d","none");
        pitch("pitch-mercs-a",false,true,false,"a",MERCS);
        pitch("pitch-mercs-b",false,true,false,"b",MERCS);
        pitch("pitch-ordinary-a",false,false,false,"a",NORMAL);
        pitch("pitch-ordinary-b",false,false,false,"b",NORMAL);
        pitch("pitch-omki-menu",true,true,true,null,null);
        pitch("pitch-weird-menu",false,true,true,null,null);
        stalePitch(false,"ZGRstartPitch10another");
        stalePitch(true,"ZGRstartPitch10mercsAnother");
        mixedArroyoControl();
        System.out.println("PASS 16 complete scenario traces; 1 mixed-state control; 5 complete ordered buckets");
    }
}
