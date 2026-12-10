import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.CargoAPI;
import com.fs.starfarer.api.campaign.CommDirectoryAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.econ.MarketAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.api.impl.campaign.intel.bar.events.TriTachLoanBarEvent;
import com.fs.starfarer.api.impl.campaign.intel.bar.events.TriTachLoanIntel;
import com.fs.starfarer.campaign.rules.A;
import com.fs.starfarer.campaign.rules.Memory;
import com.fs.starfarer.campaign.rules.Rules;
import java.awt.Color;
import java.lang.reflect.Field;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Random;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * Replays the fixed RC9 Bornanew body batch with the stock CSV loader, full
 * rule bucket, expression parser, FireBest, Memory and TriTachLoanIntel.
 * Compile with VerifyAddTextSmall. Run against the stock and v13 roots using
 * "before", and against the new overlay using "after". The only substituted
 * inputs are the body under test, initial campaign state and deterministic
 * sampling of the real matcher's random picker. Text and UI are observations.
 */
public final class VerifyRuleBornanew {
    private static final String TRIGGER="DialogOptionSelected", CALL="ttli_noRepaymentMessageMajor", REF="$ttli_unpaidEventRef", FLAG="$siyavongStonewall";
    private static final Set<String> ARREST=Set.of("BFFIarrestOppo2","BFFIarrestOppo2bb");
    private static final Set<String> STONE=Set.of("GAFCSiyavongStonewall1","GAFCSiyavongStonewall1mem");
    private static final String INJURY="BFFIidolTalkInjuredMomentA";
    private static final String OPTION="bffi_arrestOpposition", OPTION2="bffi_arrestOppo2";
    private static final Map<String,com.fs.starfarer.campaign.rules.Object> rows=new LinkedHashMap<>();
    private static final String[] scopes={"local","entity","global","player","market","faction","personFaction"};
    private static final List<String> log = new ArrayList<>(), output = new ArrayList<>(), options = new ArrayList<>(), winners = new ArrayList<>();
    private static Map<String,MemoryAPI> scope;
    private static int rng=0, pairs=0;
    private static boolean loadedLocalized;
    private static InteractionDialogAPI dialog;
    private static CargoAPI cargo;
    private static RulesAPI rulesAPI;
    private static CampaignFleetAPI fleet;
    private static Field random;
    private static final Map<String,Set<String>> coverage=new TreeMap<>();
    private static <T> T proxy(Class<T> k, InvocationHandler h) { return VerifyAddTextSmall.proxy(k,h); }
    private static void check(boolean b,String s) { if (!b) throw new AssertionError(s+"\n"+log); }
    private static void load(String root) throws Exception {
        VerifyAddTextSmall.bootParser();
        org.apache.log4j.Logger.getLogger(Rules.class).setLevel(org.apache.log4j.Level.ERROR);
        Global.setSettings(proxy(SettingsAPI.class,(p,m,a)->switch(m.getName()) {
            case "getBoolean","isDevMode" -> false; case "getFloat" -> 1f; case "getInt" -> 1; case "getColor" -> Color.WHITE;
            default -> throw new AssertionError(m);
        }));
        var paths=Class.forName("com.fs.util.C");
        paths.getMethod("o00000",String.class,boolean.class,java.lang.Object.class).invoke(paths.getMethod("Object").invoke(null),root,false,null);
        Rules.class.getMethod("o00000",String.class,Class.forName("com.fs.starfarer.loading.ResourceLoaderState")).invoke(null,"data/campaign/rules.csv",null);
        for(var r:Rules.o00000(TRIGGER)) check(rows.put(r.getId(),r)==null,r.getId());
        random=Rules.class.getDeclaredField("super"); random.setAccessible(true);
    }
    private static void initDialog() {
        rulesAPI=proxy(RulesAPI.class,(p,m,a)->switch(m.getName()) {
            case "getBestMatching" -> {
                check(TRIGGER.equals(a[1]) && a[3]==scope,"dispatch rebound");
                var value=scope.get("local").getString("$option");
                log.add("match:"+a[0]+":"+value);
                random.set(null,new Random(0) { @Override public float nextFloat() { return rng==0?0.01f:0.99f; } });
                var r=Rules.o00000((String)a[0],(String)a[1],dialog,scope);
                var id=r==null?"none":r.getId(); winners.add(id); log.add("winner:"+id);
                yield r;
            }
            case "performTokenReplacement" -> {check(a[3]==scope,"token scope rebound");yield a[1];}
            default -> throw new AssertionError(m);
        });
        cargo=proxy(CargoAPI.class,(p,m,a)->{throw new AssertionError(m);});
        fleet=proxy(CampaignFleetAPI.class,(p,m,a)->{check(m.getName().equals("getCargo"),m.toString());log.add("loan:cargo");return cargo;});
        Global.setSector(proxy(SectorAPI.class,(p,m,a)->switch(m.getName()) {
            case "getRules" -> rulesAPI;
            case "getPlayerFleet" -> {log.add("loan:fleet");yield fleet;}
            case "addScript" -> null;
            default -> throw new AssertionError(m);
        }));
        var tp=proxy(TextPanelAPI.class,(p,m,a)->{
            check(m.getName().equals("addParagraph") && a.length==1,m.toString());
            output.add((String)a[0]); log.add("paragraph");return null;
        });
        var op=proxy(OptionPanelAPI.class,(p,m,a)->switch(m.getName()) {
            case "clearOptions" -> {options.clear();log.add("clearOptions");yield null;}
            case "addOption" -> {check(a.length==3,Arrays.toString(a));options.add((String)a[1]);log.add("option:"+a[1]+":"+a[0]);yield null;}
            default -> throw new AssertionError(m);
        });
        dialog=proxy(InteractionDialogAPI.class,(p,m,a)->switch(m.getName()) {
            case "getTextPanel" -> tp; case "getOptionPanel" -> op; case "getInteractionTarget" -> null;
            default -> throw new AssertionError(m);
        });
    }
    private static TriTachLoanIntel loan(boolean major) {
        var pm=new Memory();
        var person=proxy(PersonAPI.class,(p,m,a)->{check(m.getName().equals("getMemoryWithoutUpdate"),m.toString());log.add("loan:person-memory");return pm;});
        var loanPerson = person;
        var event = new TriTachLoanBarEvent() {
            { this.person = loanPerson; }
        };
        var comm=proxy(CommDirectoryAPI.class,(p,m,a)->{check(m.getName().equals("addPerson"),m.toString());return null;});
        var market=proxy(MarketAPI.class,(p,m,a)->switch(m.getName()) {case "getCommDirectory" -> comm; case "addPerson" -> null; default -> throw new AssertionError(m);});
        var l=new TriTachLoanIntel(event,market); l.setMajorLoan(major); return l;
    }
    private static MemoryAPI memory(String name) {
        var real=new Memory();
        return proxy(MemoryAPI.class,(p,m,a)->{
            if (Set.of("set","unset","expire","clear","addRequired").contains(m.getName())) {
                log.add(name+":"+m.getName()+":"+Arrays.toString(a));
            }
            if (name.equals("global")&&a!=null&&REF.equals(a[0])) log.add("loan:ref-"+m.getName());
            try {return m.invoke(real,a);} catch(InvocationTargetException e) {throw e.getCause();}
        });
    }
    record Run(List<String> log,List<String> body,List<String> options,List<String> winners,String local,String entity,boolean stone) {}
    private static Run run(String start,int choice,boolean shot,int badboy,boolean didInjury,boolean stone,boolean member,TriTachLoanIntel active) {
        scope=new HashMap<>();for(var name:scopes)scope.put(name,memory(name));
        scope.get("local").set("$option",start,0f);
        scope.get("entity").set("$option","stale_entity",0f);
        scope.get("local").set("$didInjuredTalk",didInjury,0f);
        scope.get("global").set("$bornanewWasShotBySedge",shot,0f);
        scope.get("global").set("$bornanewBadBoy",(float)badboy,0f);
        if(stone)scope.get("local").set(FLAG,true,0f);
        if(member)scope.get("player").set("$isLeagueMember",true,0f);
        if(active!=null)scope.get("global").set(REF,active,0f);
        log.clear();output.clear();options.clear();winners.clear();rng=choice;
        check(FireBest.fire(null,dialog,scope,TRIGGER),"unmatched root: "+start);
        return new Run(List.copyOf(log),List.copyOf(output),List.copyOf(options),List.copyOf(winners),scope.get("local").getString("$option"),scope.get("entity").getString("$option"),scope.get("local").contains(FLAG));
    }
    private static void nativeAudit(JSONObject manifest) throws Exception {
        var idx=manifest.getJSONArray("idx");var routes=manifest.getJSONObject("routes");
        check(idx.length()==rows.size()&&rows.size()==6546,"incomplete native bucket");
        check(routes.length()==9, "incorrect approved option set");
        var nativeIds=new ArrayList<>(rows.keySet()); int gates=0,pure=0,plugins=0,gateChecks=0,lexical=0;
        scope=new HashMap<>();for(var name:scopes)scope.put(name,memory(name));
        var seen = new TreeMap<String,List<String>>();
        for(String o:keys(routes))seen.put(o,new ArrayList<>());
        for(int i=0;i<idx.length();i++) {
            log.clear();var entry=idx.getJSONArray(i);String id=entry.getString(0);int gate=entry.getInt(2);
            check(id.equals(nativeIds.get(i)),"native bucket ID order "+i+": "+id);
            var r=rows.get(id);var actual=r.getConditions();var expected=entry.getJSONArray(1);
            check(actual.size()==expected.length(),"native condition size: "+id+": "+actual.size()+" != "+expected.length());
            for(int n=0;n<actual.size();n++)check(actual.get(n).getString().equals(new A(expected.getString(n)).getString()),"native condition text: "+id+"#"+n);
            int prefix=gate<0?actual.size():gate;
            for(int n=0;n<prefix;n++){
                var cmd=actual.get(n).getCommandClass();
                if (id.equals(CALL)&&n==0) {check(cmd.equals("com.fs.starfarer.api.impl.campaign.rulecmd.CallEvent"),"wrong loan plugin: "+cmd);plugins++;}
                else {check(cmd==null,"unexpected native plugin before gate: "+id+": "+cmd);pure++;}
            }
            if(gate<0){check(STONE.contains(id),"unexpected fallback "+id);continue;}
            var a=actual.get(gate);var first=a.getFirst();var second=a.getSecond();String option=entry.getString(3);
            check(a.getCommandClass()==null && first.isVariable() && first.string.equals("$option") && second.isLiteral(),"native gate differs: "+id+": "+a.getString()+" / "+second);
            if (!second.string.equals(option)) { check(!routes.has(option)&&!routes.has(second.string),"alias into target: "+id);lexical++;System.out.println("NATIVE token drift "+id+": "+option+" -> "+second.string); }
            for(String o:keys(routes)) {
                scope.get("local").set("$option",o);
                boolean matches=a.isTrueFor(id,dialog,scope);
                check(matches==o.equals(option),"native equality mismatch: "+id+" / "+o);
                if(matches)seen.get(o).add(id);
                gateChecks++;
            }
            gates++;
        }
        log.clear();
        for(String o:keys(routes)) {
            var expected=routes.getJSONArray(o);
            var actual=seen.get(o);
            check(expected.length()==actual.size(),"native route competitor count: "+o);
            for(int i=0;i<actual.size();i++)check(expected.getString(i).equals(actual.get(i)),"native route competitor: "+o);
        }
        check(gates==6544 && pure==59 && plugins==1 && lexical==3,"unexpected full bucket census");
        System.out.println("NATIVE bucket="+rows.size()+" gates="+gates+" gate evaluations="+gateChecks+" pure prefixes (incl. 3 fallback predicates)="+pure+" plugin prefixes="+plugins+" lexical drifts outside route="+lexical);
    }
    private static List<String> body(String text){return List.of(text.replaceAll("\\s+$",""));}
    private static void compare(Run en,Run zh,String id,String e,String z){
        check(en.log.equals(zh.log)&&en.winners.equals(zh.winners)&&en.options.equals(zh.options)&&Objects.equals(en.local,zh.local)&&Objects.equals(en.entity,zh.entity)&&en.stone==zh.stone,"side effects changed "+id);
        var expected=new ArrayList<>(en.body);
        if(en.winners.get(0).equals(id)) {
            var a=body(e);check(expected.size()>=a.size()&&expected.subList(0,a.size()).equals(a),"missing original body "+id+" / "+expected);
            expected.subList(0,a.size()).clear();expected.addAll(0,body(z));
        }
        check(expected.equals(zh.body),"unexpected body change "+id+" / "+expected+" <> "+zh.body);
        pairs++;
    }
    private static Run pair(String id,JSONObject approval,String start,int pick,boolean shot,int badboy,boolean did,boolean stone,boolean member,TriTachLoanIntel loan,String expectedRoot,Set<String> expectedLeaves) throws JSONException {
        var r=rows.get(id);var text=approval.getJSONArray(id);String en=text.getString(0),zh=text.getString(1);
        var original=List.copyOf(r.getText());
        String eng=body(en).get(0), chi=body(zh).get(0);
        check(original.equals(List.of(loadedLocalized?chi:eng)),"loaded root text differs: "+id);
        Run a,b;
        try {
            r.getText().set(0,eng);
            a=run(start,pick,shot,badboy,did,stone,member,loan);
            r.getText().set(0,chi);
            b=run(start,pick,shot,badboy,did,stone,member,loan);
        } finally {r.getText().set(0,original.get(0));}
        compare(a,b,id,en,zh);
        check(a.winners.get(0).equals(expectedRoot),"wrong root "+a.winners);
        if(expectedLeaves.isEmpty())check(a.winners.size()==1,"unexpected nested dispatch");
        else {
            check(a.winners.size()==2 && expectedLeaves.contains(a.winners.get(1)),"wrong leaf: "+a.winners);
            var expectedOptions=rows.get(a.winners.get(1)).getOptions().stream().map(o->o.id).toList();
            check(!expectedOptions.isEmpty() && expectedOptions.equals(a.options),"wrong options: "+a.options);
            var assigned=start.startsWith("bffi_idolTalk")?OPTION:OPTION2;
            check(a.local.equals(assigned)&&a.entity.equals("stale_entity")&&a.log.contains("match:"+id+":"+assigned),"wrong write scope or caller");
            if(!stone)check(a.body.equals(body(en))&&a.log.indexOf("paragraph")<a.log.indexOf("match:"+id+":"+assigned),"extra body or wrong display order");
            coverage.computeIfAbsent(id,k->new TreeSet<>()).add(a.winners.get(1));
        }
        if(loan!=null){long n=a.log.stream().filter(s->s.equals("loan:person-memory")).count();check(n==a.winners.size(),"active stock isMajorLoan was not observed: "+a.winners+" / "+n);}
        return a;
    }
    public static void main(String[] args)throws Exception {
        check(args.length==3 && Set.of("before","after").contains(args[2]),
                                        "usage: VerifyRuleBornanew <rules root> <bornanew-bodies.json> <before|after>");
        loadedLocalized=args[2].equals("after");
        load(args[0]);initDialog();var manifest=new JSONObject(Files.readString(Path.of(args[1]),StandardCharsets.UTF_8));
        nativeAudit(manifest);
        var approval=manifest.getJSONObject("roots");var routes=manifest.getJSONObject("routes");
        var minor=loan(false);var major=loan(true);check(!minor.isMajorLoan()&&major.isMajorLoan(),"loan branches");
        for(String id:List.of("BFFIidolTalkOpposition","BFFIidolTalkOppositionInjured","BFFIarrestOppo2","BFFIarrestOppo2bb")) {
            var leaf=rows.get(id);
            check(leaf.getText().stream().allMatch(String::isBlank)&&leaf.getScript().isEmpty(),"native leaf not option-only: "+id);
            System.out.println("NATIVE leaf "+id+" options="+leaf.getOptions().stream().map(o->o.id).toList());
        }
        for(var intel:new TriTachLoanIntel[]{null,minor,major}) {
            scope=new HashMap<>();for(var name:scopes)scope.put(name,memory(name));
            if(intel!=null)scope.get("global").set(REF,intel,0f);
            check(rows.get(CALL).getConditions().get(0).isTrueFor(CALL,dialog,scope)==(intel==major),"loan condition result");
        }
        for(String start:keys(routes)) {
            if(start.equals(OPTION)||start.equals(OPTION2))continue;
            var ids=routes.getJSONArray(start);
            for(int i=0;i<ids.length();i++) {
                String id=ids.getString(i);if(!approval.has(id))continue;
                boolean shot=id.endsWith("Inj")||start.equals("bffi_arrestOppoE");
                int bad=id.endsWith("bb")?3:2;
                var leaves=start.startsWith("bffi_idolTalk")?Set.of(shot?"BFFIidolTalkOppositionInjured":"BFFIidolTalkOpposition"):ARREST;
                for(int choice=0;choice<2;choice++)for(var intel:new TriTachLoanIntel[]{null,minor,major}) {
                    pair(id,approval,start,choice,shot,bad,true,false,false,intel,id,leaves);
                }
            }
        }
        check(coverage.size()==14 && covers(ARREST,10) && covers(Set.of("BFFIidolTalkOppositionInjured"),2) && covers(Set.of("BFFIidolTalkOpposition"),2),"insufficient route coverage "+coverage);
        System.out.println("NORMAL pairs="+pairs+" roots="+coverage.size()+" winners="+coverage);
        var intcp=pair("BFFIidolTalkTroubleInj",approval,"bffi_idolTalkTrouble",0,true,2,false,false,false,major,INJURY,Set.of());
        check(intcp.log.stream().anyMatch(s->s.startsWith("local:set:[$didInjuredTalk, true"))&&intcp.options.equals(List.of("bffi_idolTalkTrouble")),"injury interceptor effects");
        // Stress the local flag (not claimed reachable from this stock entry). The scoring/tie can choose a fallback at either dispatch.
        var nested=pair("BFFIarrestOppoAbb",approval,"bffi_arrestOppoA",1,false,3,true,true,false,major,"BFFIarrestOppoAbb",STONE);
        check(nested.winners.get(1).equals("GAFCSiyavongStonewall1")&&!nested.stone&&nested.options.equals(List.of("cutCommLinkNoText")),"nested no-gate fallback");
        var init=pair("BFFIarrestOppoA",approval,"bffi_arrestOppoA",1,false,2,true,true,true,major,"GAFCSiyavongStonewall1mem",Set.of());
        check(!init.stone&&init.options.equals(List.of("cutCommLinkNoText")),"entry no-gate fallback");
        var r=rows.get("BFFIidolTalkBoring");var exact=r.getScript().get(0);r.getScript().set(0,new A("$entity.option = bffi_arrestOpposition 0"));
        try {
            var wrong=run("bffi_idolTalkBoring",0,false,2,true,false,false,major);
            check(wrong.winners.equals(List.of("BFFIidolTalkBoring","none"))&&wrong.local.equals("bffi_idolTalkBoring")&&wrong.entity.equals(OPTION)&&wrong.options.isEmpty(),"wrong scope did not break the route: "+wrong);
            System.out.println("REJECT runtime wrong scope: "+wrong.winners+" local="+wrong.local+" entity="+wrong.entity);
        }finally{r.getScript().set(0,exact);}
        System.out.println("NEGATIVE injury="+intcp.winners+" nested fallback="+nested.winners+" entry fallback="+init.winners+" total body pairs="+pairs);
    }
    private static List<String> keys(JSONObject obj) {var r=new ArrayList<String>();for(var it=obj.keys();it.hasNext();)r.add((String)it.next());Collections.sort(r);return r;}
    private static boolean covers(Set<String> leaf,int n) {return coverage.values().stream().filter(s->s.equals(leaf)).count()==n;}
}
