import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.characters.MutableCharacterStatsAPI;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.impl.campaign.rulecmd.CallEvent.CallableEvent;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireAll;
import com.fs.starfarer.api.impl.campaign.rulecmd.SetStoryOption.StoryOptionParams;
import com.fs.starfarer.campaign.rules.Memory;
import com.fs.starfarer.campaign.rules.Rules;
import com.fs.util.C;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;
import org.json.JSONArray;
import org.json.JSONObject;

/** Actual RC9 merger and native dispatch at the two Umbra extraction publishers. */
public final class VerifySdtuUmbra {
    static final String A="sdtuUmbraVIPoptA", B="sdtuUmbraVIPoptB", ASK="sdtu_umbraAskAgent", TRICK="sdtu_umbraTrickVIP";
    static final String POP="PopulateOptions", INTERCEPT="FireAllIntercept", WARN="SDTUUmbraVIPwarnCheck";
    static final String WARN_A="sdtuUmbraImoinuWarning", WARN_B="sdtuUmbraImoinuWarningHerself";
    static final List<String> TRACE=new ArrayList<>();
    static final Map<String,String> EXPECT=new TreeMap<>(), SEEN=new TreeMap<>();
    static Method best;

    static void check(boolean ok,String msg) { VerifyAddTextSmall.check(ok,msg); }
    static void eq(Object got,Object want,String what) { if(!Objects.equals(got,want)) throw new AssertionError(what+": got="+got+", want="+want); }
    static void see(String key,String value) {
        eq(value,EXPECT.get(key),"native display "+key);
        String old=SEEN.putIfAbsent(key,value);
        if(old!=null) eq(value,old,"repeat display "+key);
    }
    static final class Scene {
        final Map<String,MemoryAPI> mem=new LinkedHashMap<>();
        final Map<String,String> menu=new LinkedHashMap<>();
        final Map<String,Boolean> enabled=new LinkedHashMap<>();
        final Set<String> warningTooltips=new LinkedHashSet<>();
        final List<String> calls=new ArrayList<>();
        List<String> matches=List.of();
        String warning="none";
        int storyCalls=0;
        final InteractionDialogAPI dialog;
        Scene(String name,String post,String market,String faction,String stage,boolean asked,
              boolean lied,boolean support,boolean didWarn,boolean willWarn,boolean hasMission,int points) {
            TRACE.add("scene:"+name);
            for(String s:List.of("local","entity","global","player","market","faction","personFaction","person","target","sourceMarket","ship")) mem.put(s,new Memory());
            put("local","$id",post.equals("supplyOfficer")?"imoinu_kato":"fixture_"+post);
            put("local","$postId",post);
            put("market","$id",market);
            put("personFaction","$id",faction);
            if(asked) put("market","$sdtu_askedAgentWithSDcom",true);
            if(lied) put("local","$liedAboutSDTUagent",true);
            if(support) put("local","$expressedSupport",true);
            if(didWarn) put("market","$imoinuDidWarn",true);
            if(willWarn) put("market","$imoinuWillWarn",true);
            if(hasMission) put("global","$sdtu_ref",(CallableEvent)(rid,d,t,m)->{
                eq(d,dialogRef(),"Callable target dialog"); check(m==mem,"Callable memory context");
                eq(t.size(),1,"updateData arity"); eq(t.get(0).getString(m),"updateData","mission operation");
                check(List.of(A,B,"sdtuUmbraImoinuCheck").contains(rid),"unexpected mission update caller "+rid);
                if(List.of(A,B).contains(rid)) { calls.add(rid); TRACE.add("updateData:"+rid); }
                put("local","$sdtu_stage",stage); return true;
            });
            var person=VerifyAddTextSmall.proxy(PersonAPI.class,(p,m,a)->switch(m.getName()) {
                case "getPostId" -> post;
                default -> throw new AssertionError("person API "+m);
            });
            var target=VerifyAddTextSmall.proxy(SectorEntityToken.class,(p,m,a)->switch(m.getName()) {
                case "getActivePerson" -> person;
                default -> throw new AssertionError("entity API "+m);
            });
            var panel=VerifyAddTextSmall.proxy(OptionPanelAPI.class,(p,m,a)->switch(m.getName()) {
                case "clearOptions" -> { menu.clear(); enabled.clear(); TRACE.add("clear"); yield null; }
                case "hasOption" -> menu.containsKey(a[0]);
                case "addOption" -> {
                    String id=(String)a[1]; check(List.of(ASK,TRICK).contains(id) && !menu.containsKey(id),"unexpected option "+id);
                    check(a[2]==null,"unexpected tooltip on add");
                    menu.put(id,(String)a[0]); enabled.put(id,true); see(id,(String)a[0]); TRACE.add("add:"+id); yield null;
                }
                case "setEnabled" -> {
                    check(menu.containsKey(a[0]),"setEnabled on missing option "+a[0]);
                    enabled.put((String)a[0],(Boolean)a[1]); TRACE.add("enabled:"+a[0]+":"+a[1]); yield null;
                }
                case "setTooltip" -> {
                    check(menu.containsKey(a[0]) && ((String)a[1]).length()>0,"bad warning tooltip");
                    check(warningTooltips.add((String)a[0]),"duplicate warning tooltip"); TRACE.add("tooltip:"+a[0]); yield null;
                }
                case "addOptionTooltipAppender", "addOptionConfirmation" -> {
                    eq(a[0],TRICK,"story callback option"); check(menu.containsKey(a[0]) && a[1]!=null,"bad story callback");
                    TRACE.add(m.getName()+":"+a[0]); yield null;
                }
                case "setStoryOptionParams" -> {
                    eq(a[0],TRICK,"story params option");
                    var params=(StoryOptionParams)a[1]; eq(params.optionId,TRICK,"params ID");
                    eq(params.bonusXPID,TRICK,"params XP ID"); eq(params.soundId,"general","params sound ID"); eq(params.numPoints,1,"story cost");
                    check(a[2]!=null,"missing story delegate");
                    see("storyLog",params.logText); ++storyCalls;
                    TRACE.add("storyParams:"+params.numPoints+":"+params.bonusXPID+":"+params.soundId); yield null;
                }
                default -> throw new AssertionError("option API "+m);
            });
            dialog=VerifyAddTextSmall.proxy(InteractionDialogAPI.class,(p,m,a)->switch(m.getName()) {
                case "getOptionPanel" -> panel;
                case "getInteractionTarget" -> target;
                case "getPlugin" -> null;
                case "makeStoryOption" -> {
                    eq(a[0],TRICK,"make story option ID"); eq(a[1],1,"make story cost"); eq(a[2],0.5f,"fixture bonus XP");
                    TRACE.add("makeStory:"+a[0]+":"+a[1]+":"+a[2]+":"+a[3]); yield null;
                }
                default -> throw new AssertionError("dialog API "+m);
            });
            var rules=VerifyAddTextSmall.proxy(RulesAPI.class,(p,m,a)->switch(m.getName()) {
                case "getAllMatching" -> {
                    eq(a[1],POP,"FireAll bucket"); check(a[2]==dialog && a[3]==mem,"FireAll context");
                    // Try the complete RC9 bucket; do not execute unrelated matched scripts.
                    List<? extends RuleAPI> all=Rules.Ò00000((String)a[0],POP,dialog,mem);
                    var our=all.stream().filter(r->List.of(A,B).contains(r.getId())).toList();
                    matches=our.stream().map(RuleAPI::getId).toList(); TRACE.add("matches:"+matches); yield our;
                }
                case "getBestMatching" -> {
                    check(a[2]==dialog && a[3]==mem,"FireBest context"); String trigger=(String)a[1];
                    check(List.of(INTERCEPT,WARN).contains(trigger),"unexpected best bucket "+trigger);
                    var win=(RuleAPI)best.invoke(null,a[0],trigger,dialog,mem);
                    String id=win==null?"none":win.getId(); TRACE.add("best:"+a[0]+":"+trigger+":"+id);
                    if(trigger.equals(INTERCEPT)) {
                        eq(id,"none","FireAll intercepted"); eq(mem.get("entity").getString("$fireAllTrigger"),POP,"intercept scope");
                    } else { eq(a[0],B,"warning caller"); warning=id; }
                    yield win;
                }
                case "performTokenReplacement" -> { check(a[3]==mem,"display context"); yield a[1]; }
                default -> throw new AssertionError("rules API "+m);
            });
            var stats=VerifyAddTextSmall.proxy(MutableCharacterStatsAPI.class,(p,m,a)->switch(m.getName()) {
                case "getStoryPoints" -> points;
                default -> throw new AssertionError("stats API "+m);
            });
            Global.setSector(VerifyAddTextSmall.proxy(SectorAPI.class,(p,m,a)->switch(m.getName()) {
                case "getRules" -> rules;
                case "getPlayerStats" -> stats;
                default -> throw new AssertionError("sector API "+m);
            }));
        }
        InteractionDialogAPI dialogRef() { return dialog; }
        void put(String scope,String key,Object value) { mem.get(scope).set(key,value,0); }
        void run(List<String> pubs, List<String> missionCalls,String warn, boolean usable) {
            FireAll.fire(null,dialog,mem,POP);
            eq(matches,pubs,"matched native publishers");
            eq(calls,missionCalls,"native updateData calls");
            var options=new ArrayList<String>();
            if(pubs.contains(A)) options.add(ASK);
            if(pubs.contains(B)) options.add(TRICK);
            eq(new ArrayList<>(menu.keySet()),options,"published IDs");
            eq(storyCalls,pubs.contains(B)?1:0,"story callback count");
            eq(warning,warn,"winning warning rule");
            eq(warningTooltips.isEmpty(),warn.equals("none"),"warning callbacks");
            if(!warn.equals("none")) eq(warningTooltips,new LinkedHashSet<>(options),"warning tooltip IDs");
            if(menu.containsKey(ASK)) eq(enabled.get(ASK),warn.equals("none"),"ask enabled");
            if(menu.containsKey(TRICK)) eq(enabled.get(TRICK),usable,"trick enabled");
        }
    }

    static Scene scenario(String name,String post,boolean asked,boolean lied,boolean support,boolean didWarn,boolean willWarn,int points) {
        return new Scene(name,post,"umbra","pirates","EXTRACT_AGENT",asked,lied,support,didWarn,willWarn,true,points);
    }
    public static void main(String[] args) throws Exception {
        check(args.length==5,"mode input manifest output expected-rules-jar");
        String mode=args[0]; check(List.of("stock","baseline","overlay").contains(mode),"invalid mode");
        eq(Path.of(Rules.class.getProtectionDomain().getCodeSource().getLocation().toURI()).toRealPath(),Path.of(args[4]).toRealPath(),"Rules class provenance");
        var manifest=new JSONObject(Files.readString(Path.of(args[2]),StandardCharsets.UTF_8)).getJSONObject("displays");
        for(String key:List.of(ASK,TRICK,"storyLog")) EXPECT.put(key,manifest.getJSONObject(key).getString(mode.equals("overlay")?"chinese":"english"));
        VerifyAddTextSmall.bootParser();
        Global.setSettings(VerifyAddTextSmall.proxy(SettingsAPI.class,(p,m,a)->switch(m.getName()) {
            case "isDevMode", "getBoolean" -> false; case "getFloat" -> 1f; case "getInt" -> 1; case "getColor" -> java.awt.Color.WHITE;
            case "getBonusXP" -> { eq(a[0],TRICK,"story Bonus XP query"); TRACE.add("bonusXP:"+a[0]); yield 0.5f; }
            default -> throw new AssertionError("settings API "+m);
        }));
        C.Object().Õ00000(Path.of(args[1]).toRealPath().toString());
        Rules.class.getMethod("o00000",String.class,Class.forName("com.fs.starfarer.loading.ResourceLoaderState")).invoke(null,"data/campaign/rules.csv",null);
        best=Rules.class.getMethod("o00000",String.class,String.class,InteractionDialogAPI.class,Map.class);
        eq(Rules.o00000(POP).size(),371,"native populate bucket"); eq(Rules.o00000(WARN).size(),2,"native warning bucket");
        var both=List.of(A,B); var none=List.<String>of();
        for(String post:List.of("administrator","supplyOfficer","baseCommander","portmaster","stationCommander"))
            scenario(post,post,false,false,false,false,false,1).run(both,both,"none",true);
        scenario("already-asked","administrator",true,false,false,false,false,1).run(none,none,"none",false);
        scenario("lied","administrator",false,true,false,false,false,1).run(List.of(A),both,"none",false);
        scenario("support","supplyOfficer",false,false,true,false,false,1).run(List.of(A),both,"none",false);
        scenario("support-and-warned","supplyOfficer",false,false,true,true,false,1).run(List.of(A),both,"none",false);
        scenario("warned","baseCommander",false,false,false,true,false,1).run(both,both,WARN_A,false);
        scenario("warned-herself","supplyOfficer",false,false,false,true,false,1).run(both,both,WARN_B,false);
        scenario("will-warn","administrator",false,false,false,true,true,1).run(both,both,"none",true);
        scenario("no-story-points","administrator",false,false,false,false,false,0).run(both,both,"none",false);
        scenario("non-default-post","merchant",false,false,false,false,false,1).run(none,none,"none",false);
        new Scene("wrong-market","administrator","elsewhere","pirates","EXTRACT_AGENT",false,false,false,false,false,true,1).run(none,none,"none",false);
        new Scene("wrong-faction","administrator","umbra","independent","EXTRACT_AGENT",false,false,false,false,false,true,1).run(none,none,"none",false);
        new Scene("wrong-stage","administrator","umbra","pirates","OTHER",false,false,false,false,false,true,1).run(none,both,"none",false);
        new Scene("missing-ref","administrator","umbra","pirates","EXTRACT_AGENT",false,false,false,false,false,false,1).run(none,none,"none",false);
        eq(SEEN,EXPECT,"all native displays");
        var out=Path.of(args[3]);
        Files.writeString(out.resolve("trace-"+mode+".json"),new JSONArray(TRACE).toString(2)+"\n",StandardCharsets.UTF_8);
        Files.writeString(out.resolve("displays-"+mode+".json"),new JSONObject(SEEN).toString(2)+"\n",StandardCharsets.UTF_8);
        System.out.printf("PASS %s: %d control events and %d native display payloads%n",mode,TRACE.size(),SEEN.size());
    }
}
