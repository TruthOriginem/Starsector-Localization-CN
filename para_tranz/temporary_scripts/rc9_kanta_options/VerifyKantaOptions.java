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

public final class VerifyKantaOptions {
    static final String PICK = "DialogOptionSelected", AUDIENCE = "KDaudienceIntro", HUB = "kdKantaAudienceHubOpts";
    static final String TOKEN = "kdKantaAudienceInGAATG", PROTECTED = "kdKantaAudienceInProt", LOST = "kdKantaAudienceInProtLost";
    static final Set<String> TARGETS = Set.of(TOKEN, PROTECTED, LOST);
    static final String INTERCEPT = "FireAllIntercept";
    static Method best, all;
    static JSONObject witness;
    static String lang;
    static final Map<String,RuleAPI> allRows = new LinkedHashMap<>();
    static void check(boolean b, String s) { VerifyAddTextSmall.check(b, s); }
    static <T>T proxy(Class<T> c, InvocationHandler h) { return VerifyAddTextSmall.proxy(c,h); }
    static String id(RuleAPI r) { return r == null ? "none" : r.getId(); }
    static List<String> ids(Collection<? extends RuleAPI> rules) { return rules.stream().map(RuleAPI::getId).toList(); }

    record State(String name, boolean prot, boolean ever, int cols, boolean market, boolean token, boolean used,
                 boolean bluffed, boolean bluffDone, boolean stole, boolean raid, boolean zalDone, String expected) {}

    static void run(State s, boolean first) throws Exception {
        var scope = new LinkedHashMap<String,MemoryAPI>();
        for(String n:List.of("local","global","player","entity","market","faction","person","target","sourceMarket")) {
            scope.put(n,new com.fs.starfarer.campaign.rules.Memory());
        }
        var local=scope.get("local");
        var glob=scope.get("global");
        var player=scope.get("player");
        var market=scope.get("market");
        local.set("$option",first ? "kd_kantaIntro5" : "kd_kantaRevisit3");
        if(s.used) local.set("$didNashyanToken",true);
        if(s.bluffDone) local.set("$didBluffResponse",true);
        if(s.zalDone) local.set("$didZalResponse",true);
        player.set("$kantaProtection",s.prot);
        player.set("$everHadKantaProtection",s.ever);
        player.set("$numColonies",s.cols);
        player.set("$kantaBluffs",0);
        player.set("$playerName","TEST_CAPTAIN");
        market.set("$gaATG_talkToKanta",s.market);
        market.set("$id","kantas_den");
        glob.set("$kd_usedNasyanToken",s.token);
        glob.set("$gaATG_missionCompleted",s.stole);
        glob.set("$gaATG_gotZalViaRaid",s.raid);
        glob.set("$kantaPettyRevenge",0);
        var events=new ArrayList<String>();
        var displayed=new ArrayList<String>();
        var options=new LinkedHashMap<String,String>();
        var nextBody=new String[2];
        var text=proxy(TextPanelAPI.class,(p,m,a)->{
            check(m.getName().equals("addParagraph")&&a.length==1,m.toString());
            check(nextBody[0]!=null&&Objects.equals(nextBody[1],a[0]),"unexpected callback");
            events.add("body:"+nextBody[0]); displayed.add(nextBody[0]);
            nextBody[0]=null; nextBody[1]=null; return null;
        });
        var opts=proxy(OptionPanelAPI.class,(p,m,a)->switch(m.getName()){
            case "clearOptions" -> { events.add("clear"); options.clear(); yield null; }
            case "addOption" -> {
                check(a.length==3&&a[2]==null,m.toString());
                var option=(String)a[1]; options.put(option,(String)a[0]); events.add("option:"+option); if(Set.of("gaATG_kantaMeeting2","kp_audienceBluffs2").contains(option)) events.add("label:"+option+"="+a[0]); yield null;
            }
            case "hasOption" -> options.containsKey(a[0]);
            default -> throw new AssertionError(m);
        });
        var target=proxy(SectorEntityToken.class,(p,m,a)->switch(m.getName()){
            case "getMarket", "getActivePerson" -> null;
            case "getMemoryWithoutUpdate", "getMemory" -> scope.get("entity");
            default -> throw new AssertionError(m);
        });
        var dialog=proxy(InteractionDialogAPI.class,(p,m,a)->switch(m.getName()){
            case "getTextPanel" -> text;
            case "getInteractionTarget" -> target;
            case "getOptionPanel" -> opts;
            case "getPlugin" -> null;
            default -> throw new AssertionError(m);
        });
        var rules=proxy(RulesAPI.class,(p,m,a)->switch(m.getName()){
            case "getBestMatching" -> {
                check(a[3]==scope,"best scope drift");
                var hit=(RuleAPI)best.invoke(null,a);
                events.add("best:"+a[1]+":"+id(hit));
                if(AUDIENCE.equals(a[1])) check(s.expected.equals(id(hit)),"wrong winner: "+s+" "+id(hit));
                if(INTERCEPT.equals(a[1])) check(hit==null,"unexpected interception");
                yield hit;
            }
            case "getAllMatching" -> {
                check(a[3]==scope&&HUB.equals(a[1]),"all scope drift");
                @SuppressWarnings("unchecked") var hits=(List<RuleAPI>)all.invoke(null,a);
                events.add("all:"+ids(hits)); yield hits;
            }
            case "performTokenReplacement" -> {
                var origin=(String)a[0]; var body=(String)a[1];
                if(allRows.containsKey(origin)&&allRows.get(origin).getText().contains(body)) {
                    check(nextBody[0]==null,"unconsumed body");
                    if(TARGETS.contains(origin)&&witness!=null) {
                        check(witness.getJSONObject("texts").getJSONObject(origin).getString(lang).equals(body),"wrong payload "+origin);
                    }
                    nextBody[0]=origin;
                    nextBody[1]=body.replace("$playerName","TEST_CAPTAIN");
                    yield nextBody[1];
                }
                yield body;
            }
            default -> throw new AssertionError(m);
        });
        var person=proxy(com.fs.starfarer.api.characters.PersonAPI.class,(p,m,a)->{throw new AssertionError(m);});
        var people=proxy(com.fs.starfarer.api.characters.ImportantPeopleAPI.class,(p,m,a)->{check(m.getName().equals("getPerson") && a[0].equals("cydonia"),m.toString()); return person;});
        Global.setSector(proxy(SectorAPI.class,(p,m,a)->switch(m.getName()) {
            case "getRules" -> rules;
            case "getImportantPeople" -> people;
            case "adjustPlayerReputation" -> { var env=(com.fs.starfarer.api.impl.campaign.CoreReputationPlugin.RepActionEnvelope)a[0]; var impact=(com.fs.starfarer.api.impl.campaign.CoreReputationPlugin.CustomRepImpact)env.param; check(a[1]==person && impact.limit==RepLevel.VENGEFUL && Math.abs(impact.delta+0.02f)<0.00001,"rep drift"); events.add("rep:cydonia:VENGEFUL:-0.02"); yield new ReputationActionResponsePlugin.ReputationAdjustmentResult(impact.delta); }
            default -> throw new AssertionError(m);
        }));
        if(s.bluffed) {
            local.set("$option", "gaDA_kantaSentMe");
            check(FireBest.fire(null,dialog,scope,PICK),"producer failed");
            check(player.getInt("$kantaBluffs")==1,"producer did not increment bluff");
            check(displayed.contains("gaDAKantaSentMe"),"producer not selected");
            events.add("producer:gaDAKantaSentMe");
            local.set("$option", first ? "kd_kantaIntro5" : "kd_kantaRevisit3");
            displayed.clear();
        }
        check(FireBest.fire(null,dialog,scope,PICK),"entry failed");
        check(displayed.contains(s.expected),"missing audience body "+s);
        check(displayed.stream().filter(TARGETS::contains).count()==(TARGETS.contains(s.expected)?1:0),"unexpected approved body "+s);
        check(glob.getBoolean("$didKantasDenIntro")==first,"intro state drift");
        if(s.expected.equals(TOKEN)) {
            check(local.getBoolean("$didNashyanToken")&&local.getBoolean("$doingNashyanTokenIntro")&&local.getExpire("$doingNashyanTokenIntro")==0f,"token flags drift");
            check(options.keySet().equals(Set.of("gaATG_kantaMeeting2")),"wrong token options "+options);
            events.add("token-followup");
            local.set("$option","gaATG_kantaMeeting2");
            check(FireBest.fire(null,dialog,scope,PICK),"token followup failed");
            check(displayed.contains("gaATGkantaMeeting2"),"token followup body absent");
        }
        if(s.expected.equals("kdKantaAudience1Bluffs")) {
            check(options.keySet().equals(Set.of("kp_audienceBluffs2")),"wrong bluff menu "+options);
            String picked=options.keySet().iterator().next();
            events.add("bluff-followup"); local.set("$option", picked);
            check(FireBest.fire(null,dialog,scope,PICK),"bluff followup failed");
            check(displayed.contains("kdKantaAudience1Bluffs2"),"bluff response absent");
            check(local.getBoolean("$didBluffResponse") && local.getBoolean("$makeUseOfYou") && local.getBoolean("$presumedVisitPurpose"),"bluff flags absent");
            events.add("bluff-flags:"+local.getBoolean("$didBluffResponse")+":"+local.getBoolean("$makeUseOfYou")+":"+local.getBoolean("$presumedVisitPurpose"));
        }
        if(s.expected.equals(PROTECTED)||s.expected.equals(LOST)||s.expected.equals(TOKEN)) {
            check(events.contains("best:DialogOptionSelected:none")&&local.getString("$option").equals("kpAudience1"),"legacy tail dispatch changed");
            check(options.containsKey("kpLeave")&&options.containsKey("kpAudienceStart")==!s.prot,"protection hub options changed");
            check(glob.getInt("$kantaPettyRevenge")==0,"unrelated revenge side effect");
        }
        if(s.expected.equals("kpAudience1StoleZal")||s.expected.equals("kpAudience1StoleZalRaid")) {
            check(local.getBoolean("$didZalResponse")&&local.getBoolean("$assumeGift")&&local.getBoolean("$presumedVisitPurpose")
                &&glob.getInt("$kantaPettyRevenge")==1,"Zal neighbor side effects changed");
        }
        System.out.println("TRACE "+s.name+" "+(first?"first":"return")+" "+events+" finalOption="+local.getString("$option")+
            " finalMenu="+options+" petty="+glob.getInt("$kantaPettyRevenge"));
    }

    public static void main(String[] args) throws Exception {
        VerifyAddTextSmall.bootParser();
        Global.setSettings(proxy(SettingsAPI.class,(p,m,a)->switch(m.getName()){
            case "getBoolean","isDevMode" -> false; case "getFloat" -> 1f; case "getInt" -> 1; case "getColor" -> Color.WHITE;
            default -> throw new AssertionError(m);
        }));
        var E=com.fs.starfarer.campaign.rules.Rules.class;
        var paths=Class.forName("com.fs.util.C");
        paths.getMethod("o00000",String.class,boolean.class,Object.class).invoke(paths.getMethod("Object").invoke(null),args[0],false,null);
        E.getMethod("o00000",String.class,Class.forName("com.fs.starfarer.loading.ResourceLoaderState")).invoke(null,"data/campaign/rules.csv",null);
        best=E.getMethod("o00000",String.class,String.class,InteractionDialogAPI.class,Map.class);
        all=E.getMethod("Ò00000",String.class,String.class,InteractionDialogAPI.class,Map.class);
        if(args.length>1) {
            witness=new JSONObject(Files.readString(Path.of(args[1]), StandardCharsets.UTF_8));
            lang=args[2];
        }
        for(String bucket : List.of(PICK,AUDIENCE,HUB,INTERCEPT)) {
            var rows=com.fs.starfarer.campaign.rules.Rules.o00000(bucket);
            for(RuleAPI row:rows) allRows.put(row.getId(), row);
            if(witness!=null) {
                var expected=witness.getJSONObject("buckets").getJSONArray(bucket);
                check(expected.length()==rows.size(),"incomplete "+bucket);
                int i=0;for(var row:rows)check(row.getId().equals(expected.getString(i++)),"ordered bucket drift: "+bucket);
            }
            System.out.println("BUCKET "+bucket+" "+rows.size());
        }
        if(witness!=null) for(String id:TARGETS) check(allRows.get(id).getText().equals(List.of(witness.getJSONObject("texts").getJSONObject(id).getString(lang))),"parser payload drift "+id);
        var cases=List.of(
            new State("protected",true,true,1,false,false,false,false,false,false,false,false,PROTECTED),
            new State("lost",false,true,1,false,false,false,false,false,false,false,false,LOST),
            new State("token",false,false,0,true,true,false,false,false,false,false,false,TOKEN),
            new State("token-preempts",true,true,1,true,true,false,true,false,true,true,false,TOKEN),
            new State("token-already-used",true,true,1,true,true,true,false,false,false,false,false,PROTECTED),
            new State("market-without-token",false,true,1,true,false,false,false,false,false,false,false,LOST),
            new State("never-protected",false,false,0,false,false,false,false,false,false,false,false,"kdKantaAudienceIn"),
            new State("unprotected-colony",false,false,1,false,false,false,false,false,false,false,false,"kdKantaAudienceInColNoProt"),
            new State("bluff",true,true,0,false,false,false,true,false,false,false,false,"kdKantaAudience1Bluffs"),
            new State("bluff-addressed",false,true,1,false,false,false,true,true,false,false,false,LOST),
            new State("stole",true,true,1,false,false,false,false,false,true,false,false,"kpAudience1StoleZal"),
            new State("raided",false,true,1,false,false,false,false,false,true,true,false,"kpAudience1StoleZalRaid"),
            new State("zal-addressed",false,true,1,false,false,false,false,false,true,true,true,LOST)
        );
        for(var s:cases) for(boolean first:List.of(false,true)) run(s,first);
        System.out.println("PASS 26 first/return traces with full native buckets");
    }
}
