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

/** Windows RC9: actual matching, display, memory, and menu commands for the buyer-planning branch. */
public final class VerifyBornanewBuyerDispatchRc9 {
    static final String P="BFFImmBorn", A="bffi_mmBorn", CLICK="DialogOptionSelected",
        HUB=P+"BuyerOptHub", TOP="BFFImeetMenesBornanewOpts", IN="FireAllIntercept";
    static final Set<String> approved=Set.of("BuyerOpt3","ArroyoA","ArroyoB","ArroyoC","ArroyoD",
        "BuyerChurch","BuyerPoor","BuyerDestroy","BuyerColony","BuyerLeague",
        "BuyerCheatA","BuyerCheatB","BuyerCheatC","BuyerOptSelAgain");
    static final Set<String> covered=new TreeSet<>();
    static final List<String> cases=new ArrayList<>();
    static Method best, all;
    static JSONObject expected;
    static String label;
    static void ck(boolean ok,String message) { if(!ok) throw new AssertionError(message); }
    static <T> T proxy(Class<T> t,InvocationHandler h) {return VerifyAddTextSmall.proxy(t,h);}
    static String subst(String s) {
        String out=s.replace("$global.jethroName","TEST-JETHRO");
        ck(!out.contains("$"),"unexpected display token "+s);
        return out;
    }
    static class Scene {
        final Map<String,MemoryAPI> mem=new HashMap<>();
        final Map<String,Boolean> options=new LinkedHashMap<>();
        final List<String> steps=new ArrayList<>(), body=new ArrayList<>(), rowIds=new ArrayList<>();
        List<String> publishers=List.of();
        final InteractionDialogAPI dialog;
        Scene(long credits, int colonies, boolean league, boolean arroyo, boolean proposedInAdvance) {
            for(String key:List.of("local","entity","global","player","market","faction","personFaction")) mem.put(key,new Memory());
            put("player","$credits",(float)credits); put("player","$numColonies",(float)colonies);
            if (league) put("player","$isLeagueMember",true);
            if (arroyo) put("global","$metArroyo",true);
            if (proposedInAdvance) put("global","$bffi_preproposedBuyerOption",true);
            for(var k:List.of("$ethosMercy","$ethosRuthless","$ethosLiar")) put("player",k,0f);
            put("entity","$option","wrong-scope-placeholder");
            var panel=proxy(TextPanelAPI.class,(p,m,a)->{
                ck(m.getName().equals("addParagraph") && a[0] instanceof String,"text panel "+m);
                body.add((String)a[0]); return null;
            });
            var opts=proxy(OptionPanelAPI.class,(p,m,a)->switch(m.getName()) {
                case "clearOptions" -> { options.clear(); steps.add("clear"); yield null; }
                case "addOption" -> {
                    var id=(String)a[1]; var shown=(String)a[0];
                    ck(labels(id).contains(shown),"option mismatch "+id+" "+shown+" publishers="+publishers);
                    options.put(id,true); steps.add("add:"+id); yield null;
                }
                case "setEnabled" -> {
                    var id=(String)a[0]; var value=(Boolean)a[1];
                    if(options.containsKey(id)) options.put(id,value);
                    steps.add("enabled:"+id+":"+value); yield null;
                }
                case "setTooltip" -> { steps.add("tooltip:"+a[0]+":"+a[1]); yield null; }
                case "setTooltipHighlights" -> { steps.add("highlights:"+a[0]+":"+Arrays.toString((String[])a[1])); yield null; }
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
                    var r=(RuleAPI)best.invoke(null,a);
                    if(trigger.equals(CLICK)) {
                        ck(r!=null && (r.getId().startsWith(P)||r.getId().equals("BFFImeetMenesOptInviteHtalkBack")), "unexpected click winner "+r);
                        steps.add("best:"+r.getId()); rowIds.add(r.getId()); publishers=List.of(r.getId());
                    } else ck(r==null,"global intercept took over");
                    yield r;
                }
                case "getAllMatching" -> {
                    ck(mem==a[3],"scope changed");
                    var trigger=(String)a[1];
                    ck(Set.of(TOP,HUB).contains(trigger),"unexpected callback "+trigger);
                    ck(trigger.equals(mem.get("entity").getString("$fireAllTrigger")),"wrong FireAll route");
                    @SuppressWarnings("unchecked") var selected=(List<RuleAPI>)all.invoke(null,a);
                    publishers=selected.stream().map(RuleAPI::getId).toList();
                    steps.add("all:"+trigger+":"+publishers); rowIds.addAll(publishers);
                    yield selected;
                }
                case "performTokenReplacement" -> { ck(mem==a[3],"replacement memory changed"); yield subst((String)a[1]); }
                default -> throw new AssertionError(m);
            });
            Global.setSector(proxy(SectorAPI.class,(p,m,a)->{
                ck(m.getName().equals("getRules"),"unexpected game effect "+m); return rules;
            }));
        }
        List<String> labels(String id) throws JSONException {
            var matches=new ArrayList<String>();
            for(var p:publishers) for(var opt:expected.getJSONObject(p).getString("options").split("\\n")) {
                if(opt.startsWith(id+":")) matches.add(subst(opt.substring(opt.indexOf(':')+1).trim()));
            }
            return matches;
        }
        void put(String scope,String key,java.lang.Object v){mem.get(scope).set(key,v,0f);}
        boolean flag(String key){return mem.get("local").getBoolean(key);}
        float ethos(String k){return mem.get("player").getFloat("$ethos"+k);}
        void top(){FireAll.fire(null,dialog,mem,TOP);}
        void click(String suffix,String expectedWinner){
            String id=A+suffix;
            ck(Boolean.TRUE.equals(options.get(id)),"attempted unavailable click "+id+" "+options);
            put("local","$option",id);
            int before=rowIds.size();
            ck(FireBest.fire(null,dialog,mem,CLICK),"no handler "+id);
            ck(rowIds.get(before).equals(expectedWinner.startsWith("BFFI")?expectedWinner:P+expectedWinner),"wrong click winner "+rowIds.get(before)+" for "+id);
        }
        void want(String suffix,Boolean enabled){ck(Objects.equals(options.get(A+suffix),enabled),"expected "+suffix+"="+enabled+" got "+options);}
        void done(String name) throws JSONException {
            var oracle=new ArrayList<List<String>>();
            for(var id:rowIds) {
                var s=expected.getJSONObject(id).getString("text").trim();
                if(!s.isEmpty()) {
                    var accepted=Arrays.stream(s.split("\\nOR\\n", -1)).map(String::trim).map(VerifyBornanewBuyerDispatchRc9::subst).toList();
                    ck(accepted.size()==1 || id.equals("BFFImeetMenesOptInviteHtalkBack"),"unexpected alternatives "+id);
                    oracle.add(accepted);
                    if(id.startsWith(P)&&approved.contains(id.substring(P.length()))) covered.add(id.substring(P.length()));
                }
            }
            ck(oracle.size()==body.size(),"body count mismatch: expected="+oracle+" actual="+body);
            for(int i=0;i<body.size();i++) ck(oracle.get(i).contains(body.get(i)),"body mismatch at "+i+" expected="+oracle.get(i)+" actual="+body.get(i));
            var flags = List.of("$proposedBuyerOption","$saidBuyerPoor","$saidBuyerColony","$saidBuyerDemarch","$saidArroyo","$mmBornBuyerSaidChurch","$instalmentPlanProposed","$instalmentPlanProposedReaction").stream().map(this::flag).toList();
            var trace=name+" "+steps+" flags="+flags+" ethos="+List.of(ethos("Mercy"),ethos("Ruthless"),ethos("Liar"))+" menu="+options;
            cases.add(trace); System.out.println("PASS "+label+" "+trace+" bodyCount="+body.size());
            body.forEach(t->System.out.println("  "+t));
        }
    }
    static void enter(Scene s,String mode){
        if(mode.equals("repeat")) s.put("local","$proposedBuyerOption",true);
        s.top();
        if(mode.equals("repeat")) { s.click("BuyerOpt","BuyerOptSelAgain"); return; }
        if(mode.equals("seller")) {s.click("BuyerOptB","BuyerOptBSel");s.click("BuyerOpt2","BuyerOpt2");}
        else s.click("BuyerOpt","BuyerOptSel");
        s.click("BuyerOpt3","BuyerOpt3");
    }
    static void examine() throws JSONException {
        var low=new Scene(499999,0,false,false,true); enter(low,"buyer");
        low.want("BuyerPoor",true); low.want("BuyerDestroy",null); low.want("DoBuyer",false);
        low.want("BuyerColony",false); low.want("BuyerLeague",false); low.want("Arroyo",null);
        ck(low.steps.stream().anyMatch(t->t.contains("alternate means"))&&low.steps.stream().anyMatch(t->t.startsWith("highlights:")),"missing original poor tooltip/highlight");
        low.click("BuyerChurch","BuyerChurch"); low.want("BuyerChurch",null);
        low.click("BuyerPoor","BuyerPoor"); low.want("BuyerPoor",null); low.want("BuyerCheat",true); low.want("DoBuyer",false);
        low.click("OptsBack","BFFImeetMenesOptInviteHtalkBack"); low.want("BuyerOpt",true);
        low.click("BuyerOpt","BuyerOptSelAgain"); low.done("499999 / no assets / return and repeat");
        var high=new Scene(500000,0,false,false,false); enter(high,"seller");
        high.want("BuyerPoor",null); high.want("BuyerDestroy",true); high.want("DoBuyer",true);
        high.click("BuyerDestroy","BuyerDestroy"); high.want("BuyerDestroy",null); high.want("DoBuyer",true); high.done("500000 / seller proposal");
        for(String asset:List.of("Colony","League")) {
            boolean colony=asset.equals("Colony");
            var s=new Scene(499999,colony?1:0,!colony,false,true); enter(s,"repeat");
            s.want("DoBuyer",false); s.want("Buyer"+asset,true); s.want("Buyer"+(colony?"League":"Colony"),false);
            s.click("Buyer"+asset,"Buyer"+asset); s.want("DoBuyer",true); s.want("Buyer"+asset,null);
            ck(s.flag("$instalmentPlanProposed"),"plan not set"); s.done("qualified via "+asset);
        }
        for(String suffix:List.of("A","B","C","D")) {
            var s=new Scene(499999,0,false,true,true); enter(s,"buyer");
            s.click("Arroyo","Arroyo"); s.click("Arroyo"+suffix,"Arroyo"+suffix);
            s.want("Arroyo",null); ck(s.flag("$saidArroyo"),"Arroyo should be asked once"); s.done("Arroyo "+suffix);
        }
        for(String suffix:List.of("A","B","C")) {
            var s=new Scene(499999,1,false,false,true); enter(s,"buyer");
            s.click("BuyerColony","BuyerColony"); s.click("BuyerPoor","BuyerPoor");
            s.click("BuyerCheat","BuyerCheat"); s.click("BuyerCheat"+suffix,"BuyerCheat"+suffix);
            s.want("BuyerCheat",null); s.want("DoBuyer",true);
            ck(s.ethos("Mercy")== (suffix.equals("B")?1:0) && s.ethos("Ruthless")== (suffix.equals("C")?1:0) && s.ethos("Liar")== (suffix.equals("C")?1:0), "unexpected ethos");
            s.done("integrity response "+suffix);
        }
        ck(covered.equals(approved),"coverage: "+covered+" expected "+approved);
        System.out.println("PASS "+label+" 14 approved bodies covered from published choices in "+cases.size()+" native scenarios; no purchase executed");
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
        for(var spec:Map.of(CLICK,6546,TOP,9,HUB,13,IN,1).entrySet())
            ck(Rules.o00000(spec.getKey()).size()==spec.getValue(),"bucket "+spec);
        examine();
        Files.writeString(Path.of(args[3]),new JSONArray(cases).toString(2)+"\n");
    }
}
