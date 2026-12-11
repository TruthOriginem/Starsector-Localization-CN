import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.*;
import com.fs.starfarer.api.campaign.listeners.ListenerManagerAPI;
import com.fs.starfarer.api.campaign.rules.*;
import com.fs.starfarer.api.characters.*;
import com.fs.starfarer.api.combat.MutableStat;
import com.fs.starfarer.api.impl.campaign.events.OfficerManagerEvent;
import com.fs.starfarer.api.impl.campaign.rulecmd.CallEvent;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireAll;
import com.fs.starfarer.api.util.Misc;
import com.fs.starfarer.api.util.MutableValue;
import com.fs.starfarer.campaign.rules.Memory;
import com.fs.starfarer.campaign.rules.Rules;
import com.fs.util.C;
import java.awt.Color;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;
import org.json.JSONArray;
import org.json.JSONObject;

/** RC9 native rules and native OfficerManagerEvent verification (retired publishers + active flow). */
public final class VerifyOfficerRetiredPublishers {
    static final String HIRE="PopulateOptionsHire", PICK="DialogOptionSelected", INTERCEPT="FireAllIntercept";
    static final String GREET="PickGreeting", HIRE_OPT="HireOptionSet";
    static final String ASK="ome_askHire", END="ome_convEnd", SKILLS="ome_askSkills";
    static final String DENY="ome_cantHire", ALIAS="ome_wontHireMerc", GENERIC="ome_wontHire";
    static final Color STORY=Color.CYAN;
    static final List<String> trace=new ArrayList<>();
    static final Map<String,List<String>> displays=new TreeMap<>();
    static final Map<String,Object> activeFlowChecks=new LinkedHashMap<>();
    static Method best;
    static JSONObject rows;
    static boolean historical;
    static String oldCaption;
    static void eq(Object actual,Object expected,String test) { if(!Objects.equals(actual,expected)) throw new AssertionError(test+": "+actual+" != "+expected); }
    static void check(boolean b,String test) { if(!b) throw new AssertionError(test); }
    static String id(RuleAPI r) { return r==null?"none":r.getId(); }
    static List<String> ids(Collection<? extends RuleAPI> list) { return list.stream().map(RuleAPI::getId).toList(); }

    // Seed candidate into the correct list with deterministic hiringBonus=5000, salary=1000.
    static final class SeededEvent extends OfficerManagerEvent {
        SeededEvent(PersonAPI person,boolean admin) {
            (admin?availableAdmins:available).add(new AvailableOfficer(person,"test",5000,1000));
        }
    }
    record OptionIn(String id,String caption) {}
    static final class Scene {
        final String kind, key;
        final boolean merc, admin, limit, asked, hireable;
        final Map<String,MemoryAPI> mem=new LinkedHashMap<>();
        final List<OptionIn> options=new ArrayList<>();
        final List<String> textParas=new ArrayList<>();
        final MutableValue credits=new MutableValue(10000f);
        int callbacks, shortcuts, colors, listeners;
        List<String> matched;
        final InteractionDialogAPI dialog;
        final OfficerManagerEvent event;

        Scene(String kind,boolean limit,boolean asked,boolean hireable) {
            this.kind=kind; this.limit=limit; this.asked=asked; this.hireable=hireable;
            merc=kind.equals("merc"); admin=kind.equals("admin");
            key=kind+":limit="+limit+":asked="+asked+":hireable="+hireable;
            trace.add("scene:"+key);
            for(String s:List.of("local","entity","global","player","market","faction","personFaction","person","target","sourceMarket","ship")) mem.put(s,new Memory());
            var l=mem.get("local");
            l.set("$id","candidate",0); l.set("$isMercenary",merc,0); l.set("$ome_isAdmin",admin,0);
            l.set("$ome_hireable",hireable,0); l.set("$askedSkills",asked,0);
            l.set("$ome_adminTier",admin?1:0,0);
            l.set("$postId",merc?"mercenary":admin?"freelanceAdmin":"officer_for_hire",0);
            var candidate=person("candidate",merc,null);
            var stat=new MutableStat(1f);
            var stats=VerifyAddTextSmall.proxy(MutableCharacterStatsAPI.class,(p,m,a)->switch(m.getName()) {
                case "getOfficerNumber","getAdminNumber" -> stat;
                default -> throw new AssertionError("unmodeled stat "+m);
            });
            var commander=person("commander",false,stats);
            var hiredMerc=officer(person("hiredMerc",true,null),true);
            var hiredNormal=officer(person("hiredNormal",false,null),true);
            var playerFleetData=VerifyAddTextSmall.proxy(FleetDataAPI.class,(p,m,a)->{
                eq(m.getName(),"getOfficersCopy","fleet count endpoint");
                return limit&&!admin?List.of(hiredMerc,hiredNormal):List.of(hiredMerc);
            });
            var cargo=VerifyAddTextSmall.proxy(CargoAPI.class,(p,m,a)->{
                eq(m.getName(),"getCredits","cargo credits endpoint");
                return credits;
            });
            var playerFleet=VerifyAddTextSmall.proxy(CampaignFleetAPI.class,(p,m,a)->switch(m.getName()) {
                case "getCommander" -> commander; case "getFleetData" -> playerFleetData; case "getCargo" -> cargo;
                default -> throw new AssertionError("unmodeled fleet "+m);
            });
            var charData=VerifyAddTextSmall.proxy(CharacterDataAPI.class,(p,m,a)->{
                eq(m.getName(),"getAdmins","admin count endpoint");
                return admin&&limit?List.of(person("existingAdmin",false,null)):List.of();
            });
            var lm=VerifyAddTextSmall.proxy(ListenerManagerAPI.class,(p,m,a)->{
                eq(m.getName(),"addListener","event registration path"); check(a[0] instanceof OfficerManagerEvent,"wrong listener"); listeners++; return null;
            });
            var textPanel=VerifyAddTextSmall.proxy(TextPanelAPI.class,(p,m,a)->switch(m.getName()) {
                case "addPara","addParagraph" -> { textParas.add((String)a[0]); yield null; }
                default -> throw new AssertionError("unmodeled text panel "+m);
            });
            var optionPanel=VerifyAddTextSmall.proxy(OptionPanelAPI.class,(p,m,a)->switch(m.getName()) {
                case "clearOptions" -> { options.clear(); trace.add("clear"); yield null; }
                case "addOption" -> {
                    options.add(new OptionIn((String)a[1],(String)a[0])); trace.add("add:"+a[1]); yield null;
                }
                case "setShortcut" -> {
                    eq(Arrays.asList(a),List.of(END,1,false,false,false,true),"native Escape shortcut");
                    shortcuts++; trace.add("shortcut:"+END+":ESCAPE"); yield null;
                }
                default -> throw new AssertionError("unmodeled option panel "+m);
            });
            dialog=VerifyAddTextSmall.proxy(InteractionDialogAPI.class,(p,m,a)->switch(m.getName()) {
                case "getOptionPanel" -> optionPanel;
                case "getTextPanel" -> textPanel;
                case "getInteractionTarget", "getPlugin" -> null;
                case "setOptionColor" -> {
                    eq(Arrays.asList(a),List.of(ASK,STORY),"native story color");
                    colors++; trace.add("story-color:"+ASK); yield null;
                }
                default -> throw new AssertionError("unmodeled dialog "+m);
            });
            var rules=VerifyAddTextSmall.proxy(RulesAPI.class,(p,m,a)->switch(m.getName()) {
                case "getAllMatching" -> {
                    eq(a[1],HIRE,"native FireAll bucket"); check(a[2]==dialog&&a[3]==mem,"native matcher context");
                    var hits=Rules.Ò00000((String)a[0],HIRE,dialog,mem); matched=ids(hits); trace.add("matched:"+matched); yield hits;
                }
                case "getBestMatching" -> {
                    eq(a[1],INTERCEPT,"native FireAll intercept bucket"); check(a[2]==dialog&&a[3]==mem,"native intercept context");
                    var hit=(RuleAPI)best.invoke(null,a[0],INTERCEPT,dialog,mem); eq(id(hit),"none","intercept result"); trace.add("intercept:none"); yield hit;
                }
                case "performTokenReplacement" -> { check(a[3]==mem,"token readback context"); yield a[1]; }
                default -> throw new AssertionError("unmodeled rules "+m);
            });
            Global.setSector(VerifyAddTextSmall.proxy(SectorAPI.class,(p,m,a)->switch(m.getName()) {
                case "getRules" -> rules; case "getPlayerFleet" -> playerFleet; case "getListenerManager" -> lm;
                case "getCharacterData" -> charData;
                default -> throw new AssertionError("unmodeled sector "+m);
            }));
            event=new SeededEvent(candidate,admin);
            eq(listeners,1,"native event constructed and registered");
            l.set("$ome_eventRef", (CallEvent.CallableEvent)(rid,d,params,mm)->{
                check(d==dialog&&mm==mem,"event scope changed");
                String op=params.get(0).getString(mem);
                boolean actual=event.callEvent(rid,d,params,mm);
                if("atLimit".equals(op)) {
                    eq(params.size(),2,"native atLimit arity");
                    eq(params.get(1).getString(mem),"candidate","event candidate");
                    eq(actual,limit,"native atLimit result");
                    trace.add("atLimit:"+rid+":"+actual); callbacks++;
                } else {
                    trace.add("callEvent:"+op+":"+rid+":"+actual);
                }
                return actual;
            },0);
        }
        static PersonAPI person(String id,boolean merc,MutableCharacterStatsAPI stats) {
            var personMem=new Memory(); personMem.set("$isMercenary",merc,0);
            return VerifyAddTextSmall.proxy(PersonAPI.class,(p,m,a)->switch(m.getName()) {
                case "getId" -> id; case "getStats" -> stats; case "getMemoryWithoutUpdate" -> personMem;
                default -> throw new AssertionError("unmodeled person "+m);
            });
        }
        static OfficerDataAPI officer(PersonAPI person,boolean active) {
            return VerifyAddTextSmall.proxy(OfficerDataAPI.class,(p,m,a)->switch(m.getName()) {
                case "getPerson" -> person;
                case "isActivated" -> active;
                default -> throw new AssertionError("unmodeled officer "+m);
            });
        }
        void scenario() throws Exception {
            eq(new CallEvent().execute("isolated-native-limit-check",dialog,Misc.tokenize("$ome_eventRef atLimit $id"),mem),limit,"positive/negative native limit control");
            int before=callbacks;
            String caller=asked?"ome_askSkillsSel":merc?"ome_greetingMerc":admin?"ome_greetingAdmin":"ome_greeting";
            FireAll.fire(caller,dialog,mem,HIRE);
            var want=new ArrayList<String>();
            if(hireable) {
                if(!asked) want.add(SKILLS);
                if(merc || !historical || !limit) want.add(merc?"ome_askHireMerc":ASK);
                if(limit&&!merc&&!admin&&historical) want.add(DENY);
                if(limit&&admin) want.add("ome_cantHireAdmin");
                if(!historical||!limit) want.add(GENERIC);
                else if(merc) want.add(ALIAS);
            }
            eq(matched,want,"complete native publisher matches "+key);
            eq(callbacks-before,!hireable?0:!historical?1:merc?3:5,"atLimit calls inside native matcher");
            eq(shortcuts,(want.contains(GENERIC)||want.contains(ALIAS))?1:0,"shortcut count");
            eq(colors,want.contains("ome_askHireMerc")?1:0,"story color count");
            record Expected(int order,OptionIn option) {}
            var expected=new ArrayList<Expected>();
            for(String r:want) {
                String[] f=rows.getJSONObject(r).getString("options").split(":",3);
                expected.add(new Expected(Integer.parseInt(f[0]),new OptionIn(f[1],f[2])));
            }
            expected.sort(Comparator.comparingInt(Expected::order));
            eq(options,expected.stream().map(Expected::option).toList(),"native option-panel callbacks "+key);
            eq(options.stream().anyMatch(o->o.caption().contains(oldCaption)),historical&&hireable&&limit&&!merc&&!admin,"legacy caption visibility");
            displays.put(key,options.stream().map(o->o.id()+":"+o.caption()).toList());
            if(!historical) {
                if(want.contains(ASK)||want.contains("ome_askHireMerc")) pick(ASK,merc?"ome_askHireSelMerc":admin?"ome_askHireSelAdmin":"ome_askHireSel");
                if(want.contains(GENERIC)) {
                    pick(END,"ome_hireNoSel");
                    if(merc) {mem.get("player").set("$wasJerkToMerc",true,0); pick(END,"ome_hireNoSelJerk");}
                }
            }
        }
        void pick(String opt,String expected) throws Exception {
            check(options.stream().anyMatch(o->o.id().equals(opt)),"selection absent from native publications");
            mem.get("local").set("$option",opt,0);
            var hit=(RuleAPI)best.invoke(null,null,PICK,dialog,mem);
            eq(id(hit),expected,"actual selection matcher "+opt); trace.add("pick:"+opt+":"+id(hit));
        }
    }

    static String optionText(RuleAPI r) {
        try {
            var m=r.getClass().getMethod("getOptions");
            Object v=m.invoke(r);
            return v==null?"":v.toString();
        } catch(Exception e) {
            throw new RuntimeException(e);
        }
    }

    static void verifyActiveFlow(String mode) throws Exception {
        // 1. PickGreeting routing across all 5 ome_greeting* rules
        for(String kind:List.of("officer","merc","admin")) {
            var s=new Scene(kind,false,false,true);
            var g=(RuleAPI)best.invoke(null,null,GREET,s.dialog,s.mem);
            String wantGreet=kind.equals("merc")?"ome_greetingMerc":kind.equals("admin")?"ome_greetingAdmin":"ome_greeting";
            eq(id(g),wantGreet,"PickGreeting "+kind);
            trace.add("greet:"+kind+":"+id(g));
            activeFlowChecks.put("PickGreeting:"+kind,id(g));
        }
        // Jerk merc accept vs reject
        {
            var s=new Scene("merc",false,false,true);
            s.mem.get("player").set("$wasJerkToMerc",true,0);
            s.mem.get("local").set("$level",3,0);
            var g=(RuleAPI)best.invoke(null,null,GREET,s.dialog,s.mem);
            eq(id(g),"ome_greetingMercPlayerWasJerk","PickGreeting jerk level 3");
            trace.add("greet:mercJerkLow:"+id(g));
            activeFlowChecks.put("PickGreeting:mercJerkLow",id(g));

            var allLow=ids(Rules.Ò00000(null,GREET,s.dialog,s.mem));
            check(!allLow.contains("ome_greetingMercPlayerWasJerkReject"),"PickGreeting jerk level 3 must not match Reject");
            s.mem.get("local").set("$level",6,0);
            var allHigh=ids(Rules.Ò00000(null,GREET,s.dialog,s.mem));
            check(allHigh.contains("ome_greetingMercPlayerWasJerkReject"),"PickGreeting jerk level 6 must match Reject");
            var rej=(RuleAPI)best.invoke(null,null,GREET,s.dialog,s.mem);
            trace.add("greet:mercJerkHighAll:"+allHigh+":best:"+id(rej));
            activeFlowChecks.put("PickGreeting:mercJerkHighAll",allHigh);
            activeFlowChecks.put("PickGreeting:mercJerkHighBest",id(rej));
            s.mem.get("local").set("$option","ome_convEnd2",0);
            var end2=(RuleAPI)best.invoke(null,null,PICK,s.dialog,s.mem);
            eq(id(end2),"ome_hireNoSel2","DialogOptionSelected ome_convEnd2");
            trace.add("pick:ome_convEnd2:"+id(end2));
            activeFlowChecks.put("Pick:ome_convEnd2",id(end2));
        }
        // 2. ome_askSkills selection: standard vs tier-0 no-skill admin
        {
            var s=new Scene("officer",false,false,true);
            s.mem.get("local").set("$option",SKILLS,0);
            var hit=(RuleAPI)best.invoke(null,null,PICK,s.dialog,s.mem);
            eq(id(hit),"ome_askSkillsSel","ome_askSkills standard");
            trace.add("pick:ome_askSkills:standard:"+id(hit));
            activeFlowChecks.put("Pick:ome_askSkills:standard",id(hit));

            var a0=new Scene("admin",false,false,true);
            a0.mem.get("local").set("$ome_adminTier",0,0);
            a0.mem.get("local").set("$option",SKILLS,0);
            var hit0=(RuleAPI)best.invoke(null,null,PICK,a0.dialog,a0.mem);
            eq(id(hit0),"ome_askSkillsSelNoSkillAdmin","ome_askSkills tier-0 admin");
            trace.add("pick:ome_askSkills:adminTier0:"+id(hit0));
            activeFlowChecks.put("Pick:ome_askSkills:adminTier0",id(hit0));
        }
        // 3. HireOptionSet routing (affordable officer, affordable merc, unaffordable) + ome_hireYesSel
        {
            var off=new Scene("officer",true,false,true);
            off.credits.set(10000f);
            var hOff=(RuleAPI)best.invoke(null,null,HIRE_OPT,off.dialog,off.mem);
            eq(id(hOff),"ome_hireOptionsNormal","HireOptionSet officer affordable");
            trace.add("hireOpt:officerAffordable:"+id(hOff));
            activeFlowChecks.put("HireOptionSet:officerAffordable",id(hOff));
            off.mem.get("local").set("$option","ome_hireYes",0);
            var yes=(RuleAPI)best.invoke(null,null,PICK,off.dialog,off.mem);
            eq(id(yes),"ome_hireYesSel","DialogOptionSelected ome_hireYes");
            trace.add("pick:ome_hireYes:"+id(yes));
            activeFlowChecks.put("Pick:ome_hireYes",id(yes));

            var merc=new Scene("merc",true,false,true);
            merc.credits.set(10000f);
            var hMerc=(RuleAPI)best.invoke(null,null,HIRE_OPT,merc.dialog,merc.mem);
            eq(id(hMerc),"ome_hireOptionsNormalMerc","HireOptionSet merc affordable");
            trace.add("hireOpt:mercAffordable:"+id(hMerc));
            activeFlowChecks.put("HireOptionSet:mercAffordable",id(hMerc));

            var poor=new Scene("officer",true,false,true);
            poor.credits.set(1000f);
            var hPoor=(RuleAPI)best.invoke(null,null,HIRE_OPT,poor.dialog,poor.mem);
            eq(id(hPoor),"ome_hireOptionsCantAfford","HireOptionSet unaffordable");
            trace.add("hireOpt:unaffordable:"+id(hPoor));
            activeFlowChecks.put("HireOptionSet:unaffordable",id(hPoor));
        }
        // 4. OfficerManagerEvent printActive (RC9 new active-officer readout called by ome_askHireSel)
        {
            var s=new Scene("officer",true,false,true);
            boolean ok=new CallEvent().execute("native-printActive",s.dialog,Misc.tokenize("$ome_eventRef printActive"),s.mem);
            check(ok,"printActive return");
            eq(s.textParas.size(),2,"printActive paragraph count");
            check(s.textParas.get(0).contains("populated systems")||s.textParas.get(0).contains("人口")||s.textParas.get(0).contains("%s"),"printActive salary para: "+s.textParas.get(0));
            check(s.textParas.get(1).contains("Active duty officers")||s.textParas.get(1).contains("%s"),"printActive count para: "+s.textParas.get(1));
            trace.add("printActive:2paras");
            activeFlowChecks.put("OfficerManagerEvent:printActive",s.textParas);
        }
    }

    public static void main(String[] args) throws Exception {
        check(args.length==6,"mode csv-root manifest trace expected-obf expected-api");
        String mode=args[0]; historical=mode.equals("historical"); check(Set.of("historical","stock","baseline").contains(mode),"mode");
        for(var clazz:List.of(Rules.class,FireAll.class,OfficerManagerEvent.class)) {
            var onDisk=Path.of(clazz.getProtectionDomain().getCodeSource().getLocation().toURI());
            check(Files.isSameFile(onDisk,Path.of(clazz==Rules.class?args[4]:args[5])),"Jar provenance "+clazz);
        }
        var frozen=new JSONObject(Files.readString(Path.of(args[2]),StandardCharsets.UTF_8));
        oldCaption=frozen.getString("legacy_option_text"); rows=frozen.getJSONObject(historical?"rc8":mode);
        VerifyAddTextSmall.bootParser();
        Global.setSettings(VerifyAddTextSmall.proxy(SettingsAPI.class,(p,m,a)->switch(m.getName()) {
            case "getBoolean","isDevMode","isInGame" -> false;
            case "getFloat" -> a[0].equals("officerSalaryMultInPopulatedSystems")?0.5f:1f;
            case "getInt" -> 1;
            case "getColor" -> a[0].equals("storyOptionColor")?STORY:Color.GRAY;
            case "getCodeFor" -> {eq(a[0],"ESCAPE","shortcut key"); yield 1;}
            default -> throw new AssertionError("unmodeled settings "+m);
        }));
        C.Object().Õ00000(Path.of(args[1]).toRealPath().toString());
        Rules.class.getMethod("o00000",String.class,Class.forName("com.fs.starfarer.loading.ResourceLoaderState")).invoke(null,"data/campaign/rules.csv",null);
        best=Rules.class.getMethod("o00000",String.class,String.class,InteractionDialogAPI.class,Map.class);
        var buckets=frozen.getJSONObject(historical?"old_buckets":"buckets");
        for(var bucket:historical?List.of(HIRE):List.of(HIRE,INTERCEPT,PICK)) {
            var got=ids(Rules.o00000(bucket)); var expected=buckets.getJSONArray(bucket);
            eq(got.size(),expected.length(),"full loaded bucket "+bucket);
            for(int i=0;i<got.size();i++) eq(got.get(i),expected.getString(i),"loaded order "+bucket+"/"+i);
            trace.add("bucket:"+bucket+":"+got.size());
        }
        int scenes=0;
        for(String kind:List.of("officer","merc","admin")) {
            for(boolean limit:List.of(false,true)) for(boolean asked:List.of(false,true)) {
                new Scene(kind,limit,asked,true).scenario(); scenes++;
            }
            new Scene(kind,true,false,false).scenario(); scenes++;
        }
        if(!historical) {
            verifyActiveFlow(mode);
        }
        Files.writeString(Path.of(args[3]),new JSONArray(trace).toString(2)+"\n",StandardCharsets.UTF_8);
        Files.writeString(Path.of(args[3]+".displays.json"),new JSONObject(displays).toString(2)+"\n",StandardCharsets.UTF_8);
        if(!historical) {
            Files.writeString(Path.of(args[3]+".active_flow.json"),new JSONObject(activeFlowChecks).toString(2)+"\n",StandardCharsets.UTF_8);
        }
        System.out.printf("PASS %s: %d buckets, %d scenes, %d native events%n",mode,buckets.length(),scenes,trace.size());
    }
}