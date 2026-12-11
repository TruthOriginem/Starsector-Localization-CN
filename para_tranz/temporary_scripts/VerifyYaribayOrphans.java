import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.*;
import com.fs.starfarer.api.campaign.rules.*;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireAll;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.campaign.Relationship;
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

/** Native RC9 two-caption verification and narrow read-only evidence for the Yaribay holds. */
public final class VerifyYaribayOrphans {
    static final String POP="PopulateOptions", PICK="DialogOptionSelected", INTERCEPT="FireAllIntercept";
    static final String D="YaribayDaudFollowup", R="HorusTalkAboutReynardOption", N="HorusPostGAATGnoDealNag", DEV="DEVYaribayOptions";
    static final String ASK_D="yaribay_followup1", ASK_R="hyaribay_askReynardHub", OPEN_DEV="dev_yaribayOptions";
    static final String UNHIDE="dev_horusSetUnhidden", OLD_UNHIDE="hyaribay_devUnhideOption";
    static final Set<String> FOCUS=Set.of(D,R,N,DEV);
    static final List<String> TRACE=new ArrayList<>();
    static final Map<String,String> EXPECT=new TreeMap<>(), SEEN=new TreeMap<>();
    static Method best;
    static String nagBody,devCaption,unhideCaption;

    static void check(boolean ok,String what) { VerifyAddTextSmall.check(ok,what); }
    static void eq(Object actual,Object expected,String what) {
        if(!Objects.equals(actual,expected)) throw new AssertionError(what+": got="+actual+", expected="+expected);
    }
    static String id(RuleAPI rule) { return rule==null?"none":rule.getId(); }
    static List<String> ids(Collection<? extends RuleAPI> rows) {return rows.stream().map(RuleAPI::getId).toList();}
    static void see(String id,String val) {
        eq(val,EXPECT.get(id),"actual option display "+id);
        String previous=SEEN.putIfAbsent(id,val);
        if(previous!=null) eq(val,previous,"stable display "+id);
    }
    static String caption(String optionLine) { return optionLine.matches("^[0-9]+:.*")?optionLine.split(":",3)[2]:optionLine.split(":",2)[1]; }

    static final class Scene {
        final Map<String,MemoryAPI> mem=new LinkedHashMap<>();
        final Map<String,String> menu=new LinkedHashMap<>();
        final Set<String> tooltips=new LinkedHashSet<>();
        final InteractionDialogAPI dialog;
        final Relationship relationship=new Relationship(null);
        List<String> matched=List.of();
        int paragraphs;
        Scene(String name,String id,float rep) {
            TRACE.add("scene:"+name);
            for(String s:List.of("local","entity","global","player","market","faction","personFaction","person","target","sourceMarket","ship")) mem.put(s,new Memory());
            put("local","$id",id);
            relationship.setRel(rep);
            TRACE.add("rep:"+relationship.getLevel());
            var person=VerifyAddTextSmall.proxy(PersonAPI.class,(p,m,a)->switch(m.getName()) {
                case "getRelToPlayer" -> relationship;
                case "getId" -> id;
                default -> throw new AssertionError("unmodeled person call "+m);
            });
            var target=VerifyAddTextSmall.proxy(SectorEntityToken.class,(p,m,a)->switch(m.getName()) {
                case "getActivePerson" -> person;
                case "getMarket", "getFaction" -> null;
                case "getMemoryWithoutUpdate","getMemory" -> mem.get("entity");
                default -> throw new AssertionError("unmodeled target call "+m);
            });
            var panel=VerifyAddTextSmall.proxy(OptionPanelAPI.class,(p,m,a)->switch(m.getName()) {
                case "clearOptions" -> { menu.clear(); tooltips.clear(); TRACE.add("clear"); yield null; }
                case "hasOption" -> menu.containsKey(a[0]);
                case "addOption" -> {
                    String oid=(String)a[1], val=(String)a[0];
                    check(menu.put(oid,val)==null,"duplicate option "+oid);
                    if(EXPECT.containsKey(oid)) see(oid,val);
                    if(OPEN_DEV.equals(oid)) eq(val,devCaption,"unchanged DEV entry caption");
                    if(UNHIDE.equals(oid)) eq(val,unhideCaption,"unchanged DEV unhide caption");
                    TRACE.add("add:"+oid); yield null;
                }
                case "setTooltip" -> {
                    eq(a[0],ASK_D,"tooltip ID"); eq(a[1],"Ask if the High Hegemon has made contact.","unchanged tooltip text");
                    check(menu.containsKey(a[0])&&tooltips.add((String)a[0]),"stray or duplicate tooltip");
                    TRACE.add("tooltip:"+a[0]); yield null;
                }
                default -> throw new AssertionError("unmodeled option API "+m);
            });
            var text=VerifyAddTextSmall.proxy(TextPanelAPI.class,(p,m,a)->{
                eq(m.getName(),"addParagraph","text callback"); eq(a.length,1,"paragraph arity");
                eq(a[0],nagBody,"unchanged RC9 reminder"); ++paragraphs; TRACE.add("paragraph:"+N);
                return null;
            });
            dialog=VerifyAddTextSmall.proxy(InteractionDialogAPI.class,(p,m,a)->switch(m.getName()) {
                case "getOptionPanel" -> panel;
                case "getTextPanel" -> text;
                case "getInteractionTarget" -> target;
                case "getPlugin" -> null;
                case "setOptionColor" -> {
                    eq(a[0],OPEN_DEV,"colored DEV option ID"); eq(a[1],Color.GRAY,"DEV option color");
                    TRACE.add("color:"+a[0]+":"+((Color)a[1]).getRGB()); yield null;
                }
                default -> throw new AssertionError("unmodeled dialog API "+m);
            });
            var rules=VerifyAddTextSmall.proxy(RulesAPI.class,(p,m,a)->switch(m.getName()) {
                case "getAllMatching" -> {
                    check(a[2]==dialog && a[3]==mem,"native matcher context changed");
                    String trigger=(String)a[1]; check(List.of(POP,DEV).contains(trigger),"unmodeled rule bucket "+trigger);
                    var all=Rules.Ò00000((String)a[0],trigger,dialog,mem);
                    var selected=trigger.equals(POP)?all.stream().filter(r->FOCUS.contains(r.getId())).toList():all;
                    matched=ids(selected); TRACE.add("matching:"+trigger+":"+matched);
                    if(trigger.equals(DEV)) eq(a[0],"DEVYaribayOptionsSel","native DEV submenu caller");
                    yield selected;
                }
                case "getBestMatching" -> {
                    check(a[2]==dialog && a[3]==mem,"native FireBest context changed");
                    String trigger=(String)a[1]; check(List.of(PICK,INTERCEPT).contains(trigger),"unmodeled FireBest "+trigger);
                    var hit=(RuleAPI)best.invoke(null,a[0],trigger,dialog,mem);
                    if(trigger.equals(INTERCEPT)) eq(id(hit),"none","unexpected intercept");
                    TRACE.add("best:"+a[0]+":"+trigger+":"+id(hit)); yield hit;
                }
                case "performTokenReplacement" -> {
                    check(a[3]==mem,"replacement scope changed");
                    check(!((String)a[1]).contains("$"),"unmodeled display variables at "+a[0]); yield a[1];
                }
                default -> throw new AssertionError("unmodeled rules API "+m);
            });
            Global.setSector(VerifyAddTextSmall.proxy(SectorAPI.class,(p,m,a)->{
                eq(m.getName(),"getRules","unmodeled sector root"); return rules;
            }));
        }
        Scene put(String scope,String key,Object val) { mem.get(scope).set(key,val,0); return this; }
        void populate(List<String> rows,List<String> options,int newParagraphs) {
            int start=paragraphs;
            FireAll.fire(null,dialog,mem,POP);
            eq(matched,rows,"target publishers/order"); eq(List.copyOf(menu.keySet()),options,"native option IDs/order");
            eq(paragraphs-start,newParagraphs,"nag paragraph delta");
            eq(tooltips.contains(ASK_D),options.contains(ASK_D),"Daud tooltip presence");
            if(newParagraphs>0) {
                var m=mem.get("local"); eq(m.getBoolean("$buggedAboutNoDeal"),true,"native cooldown value");
                eq(m.getExpire("$buggedAboutNoDeal"),3f,"native cooldown duration"); TRACE.add("cooldown:3.0");
            }
        }
        void pickMatch(String oid,String expected,boolean published) throws Exception {
            if(published) check(menu.containsKey(oid),"option wasn't actually published "+oid);
            put("local","$option",oid);
            var picked=(RuleAPI)best.invoke(null,null,PICK,dialog,mem);
            eq(id(picked),expected,"native selection dispatch "+oid);
            TRACE.add("pick-match:"+oid+":"+id(picked));
        }
        void openDev(boolean hasKey) throws Exception {
            pickMatch(OPEN_DEV,"DEVYaribayOptionsSel",true);
            check(FireBest.fire(null,dialog,mem,PICK),"DEV menu actual selection failed");
            eq(matched,hasKey?List.of("DEVhorusUnhideOpt","DEVyaribayAbusedTrust","DEVhorusTestPostSDRtalkOpt",
                "DEVhorusSupportReynardOpt","DEVhorusSupportFortunaOpt","DEVhorusSupportHegemonyOpt","DEVYaribayBackOpt"):
                List.of("DEVhorusUnhideOpt","DEVYaribayDaudCryptokeyOpt","DEVyaribayAbusedTrust","DEVhorusTestPostSDRtalkOpt",
                "DEVhorusSupportReynardOpt","DEVhorusSupportFortunaOpt","DEVhorusSupportHegemonyOpt","DEVYaribayBackOpt"),"DEV publishers");
            check(!menu.containsKey(OLD_UNHIDE),"obsolete option published");
            pickMatch(UNHIDE,"DEVhorusSetUnhidden",true);
            pickMatch(OLD_UNHIDE,"none",false);
        }
    }
    static Scene horus(String name,float rep) { return new Scene(name,"horus_yaribay",rep); }
    public static void main(String[] args) throws Exception {
        check(args.length==5,"mode input manifest output expected-rules-jar");
        String mode=args[0]; check(Set.of("stock","baseline","overlay").contains(mode),"wrong mode");
        check(Files.isSameFile(Path.of(Rules.class.getProtectionDomain().getCodeSource().getLocation().toURI()),Path.of(args[4])),"Rules class provenance");
        var witness=new JSONObject(Files.readString(Path.of(args[2]),StandardCharsets.UTF_8));
        for(String oid:List.of(ASK_D,ASK_R)) EXPECT.put(oid,witness.getJSONObject("captions").getJSONObject(oid).getString(mode));
        var held=witness.getJSONObject(mode.equals("stock")?"rc9_rows":"tested_base");
        // Native text storage trims trailing ASCII whitespace, not internal paragraph separators.
        nagBody=held.getJSONObject(N).getString("text").stripTrailing();
        devCaption=caption(held.getJSONObject(DEV).getString("options"));
        unhideCaption=caption(held.getJSONObject("DEVhorusUnhideOpt").getString("options"));
        VerifyAddTextSmall.bootParser();
        Global.setSettings(VerifyAddTextSmall.proxy(SettingsAPI.class,(p,m,a)->switch(m.getName()) {
            case "isDevMode", "getBoolean" -> false; case "getFloat" -> 1f; case "getInt" -> 1; case "getColor" -> Color.GRAY;
            default -> throw new AssertionError("unmodeled settings API "+m);
        }));
        C.Object().Õ00000(Path.of(args[1]).toRealPath().toString());
        Rules.class.getMethod("o00000",String.class,Class.forName("com.fs.starfarer.loading.ResourceLoaderState")).invoke(null,"data/campaign/rules.csv",null);
        best=Rules.class.getMethod("o00000",String.class,String.class,InteractionDialogAPI.class,Map.class);
        var actual=new LinkedHashMap<String,RuleAPI>();
        var bucketOrder=new JSONObject();
        for(String bucket:List.of(POP,PICK,INTERCEPT,DEV)) {
            var rows=Rules.o00000(bucket);
            for(var row:rows) actual.put(row.getId(),row);
            bucketOrder.put(bucket,new JSONArray(ids(rows)));
            TRACE.add("bucket:"+bucket+":"+rows.size());
        }
        for(var rule:List.of(D,R)) {
            var options=actual.get(rule).getOptions(); eq(options.size(),1,"one option "+rule);
            var o=options.get(0); boolean daud=rule.equals(D);
            eq(o.id,daud?ASK_D:ASK_R,"native option id"); eq(o.order,daud?2f:5f,"native priority");
            TRACE.add("priority:"+o.id+":"+o.order);
        }
        var both=horus("both-neutral",0).put("player","$metReynardHannan",true);
        both.populate(List.of(D,R),List.of(ASK_D,ASK_R),0);
        both.pickMatch(ASK_D,"YaribayFollowup2",true);
        both.put("player","$gaveDaudYaribayContact",true).pickMatch(ASK_D,"YaribayFollowup1",true);
        both.pickMatch(ASK_R,"HYaribayAskReynardHub",true);
        both.put("player","$talkedToHorusYaribayAboutReynard",true).pickMatch(ASK_R,"HYaribayAskReynardHubAgain",true);
        horus("neutral-not-met",0).populate(List.of(D),List.of(ASK_D),0);
        horus("below-neutral",-0.3f).put("player","$metReynardHannan",true).populate(List.of(D),List.of(ASK_D),0);
        horus("above-neutral",0.6f).put("player","$metReynardHannan",true).populate(List.of(D,R),List.of(ASK_D,ASK_R),0);
        horus("already-followed-up",0).put("local","$didCryptokeyFollowUp",true).put("player","$metReynardHannan",true)
             .populate(List.of(R),List.of(ASK_R),0);
        new Scene("wrong-person","not_yaribay",0.6f).put("player","$metReynardHannan",true).put("global","$isDevMode",true)
             .populate(List.of(),List.of(),0);
        var nag=horus("deal-pending-met-daud",0).put("global","$gaATG_returnWithDeal",true).put("player","$metDaud",true);
        nag.populate(List.of(N),List.of(),1);
        nag.populate(List.of(),List.of(),0);
        horus("deal-pending-never-met-daud",0).put("global","$gaATG_returnWithDeal",true).populate(List.of(),List.of(),0);
        horus("standoff-suppresses-nag",0).put("global","$gaATG_returnWithDeal",true).put("player","$metDaud",true)
             .put("global","$askoniaStandoff",true).populate(List.of(),List.of(),0);
        var dev=horus("dev-hub",0).put("global","$isDevMode",true);
        dev.populate(List.of(D,DEV),List.of(ASK_D,OPEN_DEV),0); dev.openDev(false);
        var devKey=horus("dev-hub-keys-already-given",0).put("global","$isDevMode",true).put("player","$gaveDaudYaribayContact",true);
        devKey.populate(List.of(D,DEV),List.of(ASK_D,OPEN_DEV),0); devKey.openDev(true);
        eq(SEEN,EXPECT,"all caption payloads");
        var out=Path.of(args[3]);
        Files.writeString(out.resolve("buckets-"+mode+".json"),bucketOrder.toString()+"\n",StandardCharsets.UTF_8);
        Files.writeString(out.resolve("trace-"+mode+".json"),new JSONArray(TRACE).toString(2)+"\n",StandardCharsets.UTF_8);
        Files.writeString(out.resolve("displays-"+mode+".json"),new JSONObject(SEEN).toString(2)+"\n",StandardCharsets.UTF_8);
        System.out.printf("PASS %s: %d control events and %d exact native caption payloads%n",mode,TRACE.size(),SEEN.size());
    }
}
