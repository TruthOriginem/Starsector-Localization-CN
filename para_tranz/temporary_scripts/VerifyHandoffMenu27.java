import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.impl.campaign.rulecmd.CallEvent.CallableEvent;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import java.awt.Color;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;
import org.json.JSONArray;
import org.json.JSONObject;

public final class VerifyHandoffMenu27 {
    static final String DISPATCH="DialogOptionSelected", INTERCEPT="FireAllIntercept", KANTA="gaATGkantasDenHostileOverride1";
    static final List<String> SCOPES=List.of("local","entity","player","global","market");
    final JSONObject entries,mids,roots,middle,hubs,leaves;
    final Map<String,RuleAPI> byId=new LinkedHashMap<>();
    final Map<String,String> labels=new TreeMap<>();
    final java.lang.reflect.Method best,all;
    final Set<String> rootsSeen=new HashSet<>(),midsSeen=new HashSet<>(),leavesSeen=new HashSet<>();
    int runs,tieControls,rootFlags,midFlags;

    static void check(boolean ok,String why){VerifyAddTextSmall.check(ok,why);}
    static <T>T proxy(Class<T> c,InvocationHandler h){return VerifyAddTextSmall.proxy(c,h);}
    static List<String> words(JSONArray a)throws Exception{
        var x=new ArrayList<String>(); for(int i=0;i<a.length();i++)x.add(a.getString(i));return x;
    }
    static List<String> keys(JSONObject a){var t=new TreeSet<String>();for(var it=a.keys();it.hasNext();)t.add((String)it.next());return new ArrayList<>(t);}
    record Bit(String scope,String key){}
    static Bit key(String cond){
        String x=cond.startsWith("!")?cond.substring(1):cond;
        var v=x.split("\\.",2);
        return new Bit(v.length==1?"local":v[0].substring(1),v.length==1?x:"$"+v[1]);
    }
    static boolean matches(List<String> cond,Map<String,MemoryAPI> vars){
        for(String c:cond){var bit=key(c); if(vars.get(bit.scope()).getBoolean(bit.key())==c.startsWith("!"))return false;}
        return true;
    }
    List<String> cond(JSONObject rows,String id)throws Exception{return words(rows.getJSONObject(id).getJSONArray("cond"));}

    VerifyHandoffMenu27(String dir,String witness,String mode)throws Exception{
        VerifyAddTextSmall.bootParser();
        Global.setSettings(proxy(SettingsAPI.class,(p,m,a)->switch(m.getName()){
            case "getBoolean","isDevMode"->false;case "getFloat"->1f;case "getInt"->1;case "getColor"->Color.WHITE;
            default -> throw new AssertionError(m);
        }));
        var engine=com.fs.starfarer.campaign.rules.Rules.class;
        org.apache.log4j.Logger.getLogger(engine).setLevel(org.apache.log4j.Level.ERROR);
        var paths=Class.forName("com.fs.util.C");
        paths.getMethod("o00000",String.class,boolean.class,Object.class).invoke(paths.getMethod("Object").invoke(null),dir,false,null);
        engine.getMethod("o00000",String.class,Class.forName("com.fs.starfarer.loading.ResourceLoaderState")).invoke(null,"data/campaign/rules.csv",null);
        var types=new Class<?>[]{String.class,String.class,InteractionDialogAPI.class,Map.class};
        best=engine.getMethod("o00000",types); all=engine.getMethod("Ò00000",types);
        var doc=new JSONObject(Files.readString(Path.of(witness),StandardCharsets.UTF_8));
        entries=doc.getJSONObject("entries");mids=doc.getJSONObject("mids");roots=doc.getJSONObject("roots");middle=doc.getJSONObject("middle");hubs=doc.getJSONObject("hubs");leaves=doc.getJSONObject("leaves");
        var bucket=com.fs.starfarer.campaign.rules.Rules.o00000(DISPATCH);
        check(bucket.size()==6546,"incomplete native main bucket");
        for(var r:bucket)check(byId.put(r.getId(),r)==null,r.getId());
        for(String id:keys(entries))check(byId.get(id).getText().equals(words(entries.getJSONObject(id).getJSONArray(mode.equals("zh")?"zh":"en"))),"root body spelling: "+id);
        for(String id:keys(mids))check(body(byId.get(id)).equals(words(mids.getJSONObject(id).getJSONArray(mode.equals("stock")?"en":"base"))),"middle body spelling: "+id);
        var allByTrigger=engine.getMethod("o00000",String.class);
        for(String target:keys(hubs)){
            var rows=(Collection<?>)allByTrigger.invoke(null,target);var ids=new ArrayList<String>();
            for(Object obj:rows){var row=(RuleAPI)obj; var id=row.getId();ids.add(id);
                if(target.equals(INTERCEPT))continue;
                check(row.getText().stream().allMatch(String::isBlank),"unexpected leaf body "+id);
                var cells=new JSONArray();for(var opt:row.getOptions())cells.put(new JSONArray().put(opt.id).put(opt.order).put(opt.text));
                check(cells.length()!=0&&labels.put(id,cells.toString())==null,"invalid option-only leaf "+id);
            }
            check(ids.equals(words(hubs.getJSONArray(target))),"incomplete native FireAll bucket "+target);
        }
    }

    static MemoryAPI wrapped(String s,Map<String,Object> v,List<String> log){
        var real=new com.fs.starfarer.campaign.rules.Memory();v.forEach(real::set);
        return proxy(MemoryAPI.class,(p,m,a)->{
            String n=m.getName();
            if(n.equals("set")||n.equals("expire"))log.add(n+":"+s+":"+Arrays.toString(a));
            else check(!List.of("unset","clear","removeAllRequired","addRequired","removeRequired","advance").contains(n),"unexpected mutation "+n);
            try{return m.invoke(real,a);}catch(InvocationTargetException ex){throw ex.getCause();}
        });
    }
    static List<String> body(RuleAPI r){return r.getText().stream().filter(s->!s.isBlank()).toList();}
    Set<String> expectedWinners(JSONObject spec,List<String> ids,Map<String,MemoryAPI> mem)throws Exception{
        var winners=new LinkedHashSet<String>();int score=-1;
        for(String id:ids){var c=cond(spec,id);if(!matches(c,mem))continue;
            if(c.size()>score){winners.clear();score=c.size();}
            if(c.size()==score)winners.add(id);
        }
        check(!winners.isEmpty(),"no approved winner "+ids);return winners;
    }
    void flags(JSONObject spec,List<String> events,Map<String,MemoryAPI> mem,boolean phase)throws Exception{
        for(var flag:words(spec.getJSONArray("flags"))){
            check(events.stream().anyMatch(s->s.equals("set:local:["+flag+", true]")||s.equals("set:local:["+flag+", true, 0.0]")),"missing original flag write at dispatch: "+flag+" "+events);
            check(mem.get("local").getBoolean(flag),"flag not true before dispatch: "+flag);
            if(phase)rootFlags++;else midFlags++;
        }
    }
    void execute(String gate,List<Bit> vars,int variant,boolean alias,boolean negative)throws Exception{
        var vals=new LinkedHashMap<String,Map<String,Object>>();for(String s:SCOPES)vals.put(s,new HashMap<>());
        for(int i=0;i<vars.size();i++)vals.get(vars.get(i).scope()).put(vars.get(i).key(),(variant&(1<<i))!=0);
        final boolean tie=Boolean.TRUE.equals(vals.get("player").get("$soe_lostDuel"))&&Boolean.TRUE.equals(vals.get("player").get("$soe_wonDuel"));
        if(tie)check(gate.equals("rao_metNeriene2"),"unreviewed contradiction "+gate);
        var log=new ArrayList<String>();var shown=new ArrayList<String>();var order=new ArrayList<String>();var gotLeaves=new ArrayList<String>();
        vals.get("local").putAll(Map.of("$option",gate,"$fireAllTrigger","PopulateOptions","$menuState","main","$gaATG_stage","GO_TO_MAGEC_GATE"));
        vals.get("market").put("$id",alias||negative?"kantas_den":"fixture_market");
        var mem=new LinkedHashMap<String,MemoryAPI>();vals.forEach((s,v)->mem.put(s,wrapped(s,v,log)));if(alias)mem.put("entity",mem.get("local"));
        mem.get("global").set("$gaATG_ref",(CallableEvent)(who,dlg,args,scope)->{check(negative&&args.size()==1&&args.get(0).getString(scope).equals("updateData"),"unexpected mission callback");log.add("interceptMissionLookup");return true;},0f);log.clear();
        if(negative){
            var winner=(RuleAPI)best.invoke(null,null,INTERCEPT,null,mem);
            check(winner!=null&&winner.getId().equals(KANTA)&&log.equals(List.of("interceptMissionLookup")),"Kanta stale-scope control did not match");
            System.out.println("CONTROL "+gate+" "+KANTA+" "+log);return;
        }
        var rootWinners=expectedWinners(entries,words(roots.getJSONArray(gate)),mem);
        check(rootWinners.size()==1,"unexpected root tie "+gate);
        String rid=rootWinners.iterator().next();var r=entries.getJSONObject(rid);String target=r.getString("target");
        final RuleAPI[] mid={null};
        var routes=proxy(RulesAPI.class,(p,m,a)->switch(m.getName()){
            case "getBestMatching" -> {
                check(a[3]==mem,"memory map rebound");
                var hit=(RuleAPI)best.invoke(null,a);
                if(INTERCEPT.equals(a[1])){check(hit==null&&mid[0]!=null,"unexpected or early intercept");log.add("intercept:none");}
                else {
                    check(DISPATCH.equals(a[1])&&hit!=null,"unexpected best dispatch "+a[1]);
                    String opt=mem.get("local").getString("$option");
                    if(opt.equals(gate)){
                        check(shown.isEmpty()&&hit.getId().equals(rid),"wrong native root: "+gate+" "+hit.getId()+" expected "+rid);
                        log.add("root:"+hit.getId());
                    }else{
                        check(opt.equals(target)&&mid[0]==null&&shown.equals(byId.get(rid).getText()),"handoff executed without showing original root body");
                        flags(r,log,mem,true);
                        var allowable=expectedWinners(mids,words(middle.getJSONArray(target)),mem);
                        check(tie?allowable.equals(Set.of("raoMetNeriene3Lost","raoMetNeriene3Won")):allowable.size()==1,"unexpected middle tie "+rid+" "+allowable);
                        check(allowable.contains(hit.getId()),"wrong native middle "+rid+" "+hit.getId());
                        mid[0]=hit;log.add("middle:"+hit.getId());
                    }
                }
                yield hit;
            }
            case "getAllMatching" -> {
                check(a[3]==mem&&mid[0]!=null,"unexpected FireAll dispatch");
                var entry=mids.getJSONObject(mid[0].getId());String hub=entry.getString("target");
                var bodies=new ArrayList<>(byId.get(rid).getText());bodies.addAll(body(mid[0]));
                check(a[1].equals(hub)&&hub.equals(mem.get("entity").getString("$fireAllTrigger"))&&shown.equals(bodies),"wrong display ordering or FireAll destination");
                flags(entry,log,mem,false); var expectation=new HashSet<String>();
                for(var leaf:words(hubs.getJSONArray(hub)))if(matches(words(leaves.getJSONArray(leaf)),mem))expectation.add(leaf);
                var rows=(Collection<?>)all.invoke(null,a);
                for(var leaf:rows)gotLeaves.add(((RuleAPI)leaf).getId());
                check(new HashSet<>(gotLeaves).equals(expectation),"native leaf predicates disagree: "+hub+" "+gotLeaves+" "+expectation);
                log.add("all:"+hub+":"+gotLeaves);yield rows;
            }
            case "performTokenReplacement" -> {check(a[3]==mem,"memory map rebound while displaying");yield a[1];}
            default -> throw new AssertionError(m);
        });
        Global.setSector(proxy(SectorAPI.class,(p,m,a)->{check(m.getName().equals("getRules"),m.toString());return routes;}));
        var panel=proxy(TextPanelAPI.class,(p,m,a)->{check(m.getName().equals("addParagraph")&&a.length==1,"unexpected panel method "+m);shown.add((String)a[0]);log.add("body");return null;});
        var opts=proxy(OptionPanelAPI.class,(p,m,a)->switch(m.getName()){
            case "clearOptions"->{check(log.stream().anyMatch(s->s.startsWith("all:")),"options cleared before dispatch");log.add("clear");yield null;}
            case "addOption"->{check(a.length==3&&a[2]==null,"unexpected option data");order.add((String)a[1]);log.add("option:"+a[1]);yield null;}
            default->throw new AssertionError(m);
        });
        var dlg=proxy(InteractionDialogAPI.class,(p,m,a)->switch(m.getName()){
            case "getInteractionTarget"->null;case "getTextPanel"->panel;case "getOptionPanel"->opts;default->throw new AssertionError(m);
        });
        check(FireBest.fire(null,dlg,mem,DISPATCH)&&mid[0]!=null&&log.stream().filter(s->s.startsWith("all:")).count()==1,"handoff did not fully execute "+gate);
        check(!order.isEmpty(),"native option hub did not publish "+gate);
        rootsSeen.add(rid);midsSeen.add(mid[0].getId());leavesSeen.addAll(gotLeaves);runs++;
        if(tie){
            System.out.println("TIE_DETAIL "+gate+" "+variant+" "+alias+" "+log);
            System.out.println("TIE "+gate+" "+variant+" "+alias+" checked both permitted stock winners; actual winner was legal and full menu matched");tieControls++;
        }else System.out.println("TRACE "+gate+" "+variant+" "+alias+" "+log);
    }

    void directContrast()throws Exception{
        var hub="HEGtalkInspectDaudVictoryOpts";var hidden="hegTalkInspectDaudVictoryOptD";
        check(words(leaves.getJSONArray(hidden)).equals(List.of("$saidC","!$saidD")),"suppressed rule condition drift");
        check(words(mids.getJSONObject("hegTalkInspectDaudVictoryD3").getJSONArray("flags")).equals(List.of("$saidD")),"mid command no longer prevents repeat of victory question");
        for(boolean saidD:new boolean[]{false,true}){
            var events=new ArrayList<String>();var mem=new LinkedHashMap<String,MemoryAPI>();
            for(String s:SCOPES)mem.put(s,wrapped(s,s.equals("local")?Map.of("$saidC",true,"$saidD",saidD):Map.of(),events));
            var candidates=new ArrayList<String>();
            for(var leaf:(Collection<?>)all.invoke(null,null,hub,null,mem))candidates.add(((RuleAPI)leaf).getId());
            check(candidates.contains(hidden)==!saidD&&events.isEmpty(),"direct full bucket failed to isolate the read of $saidD");
            System.out.println("DIRECT "+hub+" $saidD="+saidD+" "+candidates);
        }
    }
    void run()throws Exception{
        for(String gate:keys(roots)){
            var bits=new LinkedHashSet<Bit>();
            for(String root:words(roots.getJSONArray(gate))){
                for(var c:cond(entries,root))bits.add(key(c));
                for(var leaf:words(middle.getJSONArray(entries.getJSONObject(root).getString("target")))){
                    for(var c:cond(mids,leaf))bits.add(key(c));
                    for(var finalLeaf:words(hubs.getJSONArray(mids.getJSONObject(leaf).getString("target"))))
                        for(var c:words(leaves.getJSONArray(finalLeaf)))bits.add(key(c));
                }
            }
            check(bits.size()<=9,"case is no longer a fixed small boolean family");
            var ordered=new ArrayList<>(bits);
            for(int m=0;m<(1<<bits.size());m++)for(boolean alias:new boolean[]{false,true})execute(gate,ordered,m,alias,false);
        }
        for(String gate:List.of("lpp_hookCurateThanks","gaFC_return6"))execute(gate,List.of(),0,false,true);
        labels.forEach((id,cell)->System.out.println("LABELS "+id+" "+cell));
        check(rootsSeen.size()==entries.length()&&midsSeen.size()==mids.length(),"missing selected or middle cases");
        var missing=new TreeSet<>(keys(leaves));missing.removeAll(leavesSeen);
        check(missing.equals(Set.of("hegTalkInspectDaudVictoryOptD"))&&leavesSeen.size()==79,"unexpected leaf coverage "+missing);
        check(runs==1920&&tieControls==4&&rootFlags==20&&midFlags==64,"fixture size or writes drift");
        directContrast();
        System.out.println("PASS 1916 exact traces + 4 tie controls; 27 roots, 18 middle winners, 79 reached leaves + 1 original conditional suppression; 2 intercept and 2 direct bucket controls");
    }
    public static void main(String[] a)throws Exception{new VerifyHandoffMenu27(a[0],a[1],a[2]).run();}
}
