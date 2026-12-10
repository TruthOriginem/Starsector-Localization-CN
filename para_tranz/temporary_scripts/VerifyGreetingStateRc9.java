import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.*;
import com.fs.starfarer.api.campaign.rules.*;
import com.fs.starfarer.api.characters.ImportantPeopleAPI;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import java.awt.Color;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;
import org.json.JSONArray;
import org.json.JSONObject;

public final class VerifyGreetingStateRc9 {
    static final String TRIGGER = "OpenCommLink";
    static final String INFAMOUS = "greetingDefaultInfamousFriendly";
    static final String PIRATE = "greetingPirateHostileStronger";
    static final String DISTRESS = "dcall_openCommsInhospitable";
    static Method best;
    static void check(boolean b, String reason) { VerifyAddTextSmall.check(b, reason); }
    static <T> T proxy(Class<T> c, java.lang.reflect.InvocationHandler h) { return VerifyAddTextSmall.proxy(c,h); }
    record Context(String faction, boolean friendly, boolean hostile, float strength,
                   int atrocities, long seed, boolean distress, boolean inhospitable) {}

    static final class Fixture {
        final List<String> trace = new ArrayList<>();
        final List<String> seen = new ArrayList<>();
        final Map<String,MemoryAPI> scope = new LinkedHashMap<>();
        final MemoryAPI entity, local;
        final InteractionDialogAPI dialog;
        final FactionAPI enemy;
        final CampaignFleetAPI fleet;

        MemoryAPI memory(String area) {
            MemoryAPI m = new com.fs.starfarer.campaign.rules.Memory();
            return proxy(MemoryAPI.class, (o, method, a) -> {
                if (Set.of("set", "unset", "expire", "clear", "removeAllRequired").contains(method.getName()))
                    trace.add(area + ":" + method.getName() + ":" + Arrays.toString(a));
                try { return method.invoke(m, a); }
                catch (InvocationTargetException e) { throw e.getCause(); }
            });
        }

        Fixture(Context c) {
            for (var s : List.of("local","entity","faction","player","global","market","sourceMarket","person","target"))
                scope.put(s, memory(s));
            entity = scope.get("entity"); local = scope.get("local");
            entity.set("$isHostile", c.hostile);
            entity.set("$relativeStrength", c.strength);
            entity.set("$salvageSeed", c.seed);
            entity.set("$distressResponse", c.distress);
            entity.set("$ignorePlayerCommRequests", false);
            entity.set("$sawPlayerTransponderOn", true);
            local.set("$isHostile", c.hostile);
            var fact = scope.get("faction");
            fact.set("$id", c.faction); fact.set("$friendlyToPlayer", c.friendly);
            fact.set("$neutralToPlayer", !c.friendly && !c.hostile);
            fact.set("$isHostile", c.hostile);
            scope.get("player").set("$transponderOn", true);
            scope.get("player").set("$atrocities", c.atrocities);
            trace.clear();

            enemy = proxy(FactionAPI.class,(p,m,a)->switch(m.getName()) {
                case "getId" -> c.faction;
                case "isAtBest" -> c.inhospitable && a[0].equals(c.faction) && a[1] == RepLevel.INHOSPITABLE;
                case "isAtWorst" -> !c.inhospitable && a[0].equals(c.faction);
                default -> throw new AssertionError(m);
            });
            var officer = proxy(PersonAPI.class,(p,m,a)-> switch(m.getName()) {
                case "getFaction" -> enemy;
                default -> throw new AssertionError(m);
            });
            var destination = proxy(SectorEntityToken.class,(p,m,a)-> { throw new AssertionError(m); });
            fleet = proxy(CampaignFleetAPI.class,(p,m,a)->switch(m.getName()) {
                case "getId" -> "fleet_fixture";
                case "getMemoryWithoutUpdate", "getMemory" -> entity;
                case "getFaction" -> enemy;
                case "getActivePerson" -> officer;
                case "getAI", "getCargo" -> null;
                case "setInteractionTarget" -> { check(a[0]==null,"unexpected fleet target"); trace.add("cleared_target"); yield null; }
                case "clearAssignments" -> { trace.add("cleared_assignments"); yield null; }
                case "removeScriptsOfClass" -> { trace.add("removed:"+((Class<?>)a[0]).getSimpleName()); yield null; }
                case "addAssignment" -> {
                    check(a[0]==FleetAssignment.GO_TO_LOCATION_AND_DESPAWN && a[1]==destination && (float)a[2]==1000f,"wrong assignment");
                    trace.add("go_despawn");yield null;
                }
                default -> throw new AssertionError(m);
            });
            var rules = proxy(RulesAPI.class,(p,m,a)->switch(m.getName()) {
                case "getBestMatching" -> {
                    var row = (RuleAPI) invokeBest(a);
                    trace.add("best:"+a[1]+":"+(row==null?"none":row.getId()));
                    yield row;
                }
                case "getAllMatching" -> {
                    check("PopulateOptions".equals(a[1]), "unexpected menu"); trace.add("menu");
                    yield List.of();
                }
                case "performTokenReplacement" -> a[1];
                default -> throw new AssertionError(m);
            });
            var people=proxy(ImportantPeopleAPI.class,(p,m,a)->{
                check(m.getName().equals("getPerson"),"people:"+m);return null;
            });
            var clock=proxy(CampaignClockAPI.class,(p,m,a)-> switch(m.getName()) {
                case "getMonth" -> 5;
                default -> throw new AssertionError(m);
            });
            var hyperspace=proxy(LocationAPI.class,(p,m,a)-> {
                check(m.getName().equals("createToken"), "location:"+m);return destination;
            });
            Global.setSector(proxy(SectorAPI.class,(p,m,a)->switch(m.getName()) {
                case "getRules" -> rules;
                case "getImportantPeople" -> people;
                case "getFaction", "getPlayerFaction" -> enemy;
                case "getClock" -> clock;
                case "getPlayerFleet" -> fleet;
                case "getHyperspace" -> hyperspace;
                default -> throw new AssertionError(m);
            }));
            var text=proxy(TextPanelAPI.class,(p,m,a)->{
                check(m.getName().equals("addParagraph")&&a.length==1,"text method:"+m);
                seen.add((String)a[0]);trace.add("display");return null;
            });
            dialog=proxy(InteractionDialogAPI.class,(p,m,a)->switch(m.getName()) {
                case "getInteractionTarget" -> fleet;
                case "getTextPanel" -> text;
                case "getOptionPanel" -> null;
                default -> throw new AssertionError(m);
            });
        }

        String match() throws Throwable {
            var r=(RuleAPI)invokeBest(new Object[]{"proofCaller",TRIGGER,dialog,scope});
            return r==null?"<none>":r.getId();
        }
        void apply(String id, List<String> allowed) throws Throwable {
            check(FireBest.fire("proofCaller",dialog,scope,TRIGGER),id+": trigger failed");
            check(seen.size()==1&&allowed.contains(seen.get(0)),id+": no expected body "+seen);
            check(trace.get(0).equals("best:"+TRIGGER+":"+id) && trace.get(1).equals("display"), id+": wrong display path "+trace);
            check(trace.get(trace.size()-1).equals("menu"),id+": no menu dispatch "+trace);
            if (INFAMOUS.equals(id)) {
                check(local.getString("$menuState").equals("fleetConvMain"),id+": no menu state "+trace);
                check(!entity.getBoolean("$ignorePlayerCommRequests"),id+": unexpected ignore flag");
            } else if (PIRATE.equals(id)) {
                check(entity.getBoolean("$ignorePlayerCommRequests") && entity.getExpire("$ignorePlayerCommRequests")==1f,
                        id+": ignore flag or TTL "+trace);
            } else {
                check(!entity.contains("$distressResponse") && entity.getBoolean("$ignorePlayerCommRequests")
                        && entity.getBoolean("$core_fleetReturningToDespawn")
                        && trace.containsAll(List.of("cleared_target","cleared_assignments","go_despawn")),id+": incomplete changes "+trace);
            }
            if (!INFAMOUS.equals(id)) {
                check("greetingNoComms".equals(match()),id+": second contact no longer suppressed");
                trace.add("second_contact:greetingNoComms");
            }
            System.out.println("TRACE "+id+" "+trace);
        }
    }

    static Object invokeBest(Object[] a) throws Throwable {
        try {return best.invoke(null,a);}catch(InvocationTargetException e){throw e.getCause();}
    }
    static List<String> list(JSONArray a) throws Exception {
        List<String> out=new ArrayList<>(); for(int i=0;i<a.length();i++)out.add(a.getString(i));return out;
    }
    static void positive(Context c, String id, JSONObject cases, String lang) throws Throwable {
        var f=new Fixture(c);
        check(id.equals(f.match()),"expected "+id+" got "+f.match());
        f.apply(id,list(cases.getJSONObject(id).getJSONArray(lang)));
    }
    public static void main(String[] args) throws Throwable {
        VerifyAddTextSmall.bootParser();
        Global.setSettings(proxy(SettingsAPI.class,(p,m,a)-> switch(m.getName()) {
            case "getBoolean","isDevMode" -> false;
            case "getFloat" -> 1f; case "getInt" -> 1; case "getColor" -> Color.WHITE;
            default -> throw new AssertionError(m);
        }));
        var engine=Class.forName("com.fs.starfarer.campaign.rules.Rules");
        best=engine.getMethod("o00000",String.class,String.class,InteractionDialogAPI.class,Map.class);
        org.apache.log4j.Logger.getLogger(engine).setLevel(org.apache.log4j.Level.ERROR);
        var paths=Class.forName("com.fs.util.C");
        paths.getMethod("o00000",String.class,boolean.class,Object.class).invoke(paths.getMethod("Object").invoke(null),args[0],false,null);
        engine.getMethod("o00000",String.class,Class.forName("com.fs.starfarer.loading.ResourceLoaderState")).invoke(null,"data/campaign/rules.csv",null);
        var f=new JSONObject(Files.readString(Path.of(args[1]),StandardCharsets.UTF_8));
        var cases=f.getJSONObject("cases");
        var order=new ArrayList<String>();int variants=0;
        for (var row:(Collection<?>)engine.getMethod("o00000",String.class).invoke(null,TRIGGER)) {
            RuleAPI r=(RuleAPI)row;order.add(r.getId());
            if(cases.has(r.getId())){
                var values=list(cases.getJSONObject(r.getId()).getJSONArray(args[2]));
                check(r.getText().equals(values)&&r.getOptions().isEmpty(),"candidate text/options drift "+r.getId());variants+=values.size();
            }
        }
        check(order.equals(list(f.getJSONObject("buckets").getJSONArray(TRIGGER)))&&order.size()==185&&variants==9,"bucket/variants drift");
        long yes=0,no=0;
        for(long i=1;i<=256 && (yes==0||no==0);i++) {
            long seed=i*104729;
            var id=new Fixture(new Context("fixture",true,false,1f,3,seed,false,false)).match();
            if(INFAMOUS.equals(id))yes=seed;
            else if("greetingDefaultFriendly".equals(id))no=seed;
            else throw new AssertionError("unexpected probability control "+id);
        }
        check(yes!=0&&no!=0,"could not find positive and negative for native RNG");
        System.out.println("NEGATIVE probability:"+no+" positive:"+yes);
        positive(new Context("fixture",true,false,1f,3,yes,false,false),INFAMOUS,cases,args[2]);
        var lower=new Fixture(new Context("fixture",true,false,1f,1,yes,false,false));
        check("greetingDefaultFriendly".equals(lower.match()),"atrocity gate failed "+lower.match());
        positive(new Context("pirates",false,true,1f,0,yes,false,false),PIRATE,cases,args[2]);
        var weak=new Fixture(new Context("pirates",false,true,-1f,0,yes,false,false));
        check("greetingPirateHostileWeaker".equals(weak.match()),"relative strength gate "+weak.match());
        positive(new Context("fixture",false,false,1f,0,yes,true,true),DISTRESS,cases,args[2]);
        var noDistress=new Fixture(new Context("fixture",false,false,1f,0,yes,false,true));
        check(!DISTRESS.equals(noDistress.match()), "distress condition ignored");
        var notInhospitable=new Fixture(new Context("fixture",false,false,1f,0,yes,true,false));
        check("dcall_openComms".equals(notInhospitable.match()),"rep condition ignored "+notInhospitable.match());
        System.out.println("PASS three positive cases; five negative/near-neighbor cases; 9 alternatives; native full 185-candidate bucket");
    }
}
