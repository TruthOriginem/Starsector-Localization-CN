package transaction.freighter;

import java.awt.Color;
import java.lang.reflect.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import java.util.regex.Pattern;
import org.json.*;
import com.fs.starfarer.api.*;
import com.fs.starfarer.api.campaign.*;
import com.fs.starfarer.api.campaign.rules.*;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.combat.*;
import com.fs.starfarer.api.fleet.*;
import com.fs.starfarer.api.impl.campaign.missions.HandMeDownFreighter;
import com.fs.starfarer.api.impl.campaign.missions.hub.*;
import com.fs.starfarer.api.impl.campaign.rulecmd.*;
import com.fs.starfarer.api.impl.campaign.rulecmd.salvage.MiscCMD;
import com.fs.starfarer.api.ui.LabelAPI;
import com.fs.starfarer.api.util.*;
import com.fs.starfarer.campaign.rules.A;
import com.fs.starfarer.campaign.rules.Memory;
import com.fs.starfarer.campaign.rules.Rules;

public final class Replay {
    static Path root;
    static boolean ext;
    static float[] sizeMult;
    static float worse;
    static final List<String[]> rows = new ArrayList<>();
    static final String TARGET = "hmdfLookAtFreighterAristo";
    static final Pattern TOK = Pattern.compile("\\$[a-zA-Z0-9_]+");
    static State current;
    public static Object command(String name) {
        try { return Class.forName(name).getConstructor().newInstance(); }
        catch(ReflectiveOperationException e){throw new AssertionError(name,e);}
    }
    public static boolean extended(){return ext;}
    public static boolean noDev(){return false;}
    public static JSONObject json() throws Exception {
        var a = new JSONArray();
        for(String p:Files.readAllLines(root.resolve("ruleCommandPackages.txt")))a.put(p);
        return new JSONObject().put("rules",new JSONArray()).put("ruleCommandPackages",a);
    }
    static String replace(String s, Map<String,MemoryAPI> m) {
        return TOK.matcher(s).replaceAll(k->{var v=m.get("local").get(k.group());return java.util.regex.Matcher.quoteReplacement(v==null?k.group():v.toString());});
    }
    static void eq(Object a,Object b) { if(!Objects.equals(a,b))throw new AssertionError("expected "+b+" but got "+a); }
    static void yes(boolean a) { eq(a,true); }
    static void log(String fmt,Object...a){System.out.printf(Locale.ROOT,fmt+"%n",a);}
    static AssertionError unknown(Method m,Object[] a) {return new AssertionError(m+" "+Arrays.toString(a));}
    @FunctionalInterface interface Handler {Object call(Method m,Object[] a) throws Throwable;}
    static <T> T p(Class<T> type,Handler h) {
        return type.cast(Proxy.newProxyInstance(type.getClassLoader(),new Class<?>[]{type},(o,m,a)->{
            if(m.getDeclaringClass()==Object.class) return switch(m.getName()){
                case "equals" -> o==a[0]; case "toString" -> "fixture:"+type.getSimpleName(); case "hashCode" -> System.identityHashCode(o);
                default -> throw unknown(m,a);};
            return h.call(m,a==null?new Object[0]:a);
        }));
    }
    // All credits and fleet mutations terminate in these process-local fixtures.
    static class Bank extends MutableValue {
        final List<Float> deltas=new ArrayList<>();
        Bank(float x){super(x);}
        public void subtract(float x){deltas.add(-x);super.subtract(x);}
        public void add(float x){deltas.add(x);super.add(x);}
    }
    static class State {
        final Bank bank;
        final Memory local=new Memory(), globals=new Memory(), player=new Memory();
        final Map<String,MemoryAPI> map=new LinkedHashMap<>();
        final Map<Object,String> labels=new LinkedHashMap<>();
        final Map<Object,Boolean> enabled=new LinkedHashMap<>();
        final List<String> events=new ArrayList<>(), dispatch=new ArrayList<>();
        final List<Object> preview=new ArrayList<>(), ships=new ArrayList<>();
        final InteractionDialogAPI dlg;
        final SectorEntityToken target;
        @SuppressWarnings("unchecked") State(){
            bank=new Bank(0);
            map.put("local",local); map.put("global",globals); map.put("player",player);
            target=p(SectorEntityToken.class,(m,a)->switch(m.getName()){
                case "setActivePerson" -> {eq(a[0],null);events.add("clear-person");yield null;}
                case "getId" -> "fixture-contact";
                case "getName" -> "Fixture Contact";
                case "getMemoryWithoutUpdate", "getMemory" -> local;
                default -> throw unknown(m,a);
            });
            var rules=p(RulesAPI.class,(m,a)->switch(m.getName()){
                case "getBestMatching" -> {
                    var b=Rules.o00000((String)a[0],(String)a[1],(InteractionDialogAPI)a[2],(Map<String,MemoryAPI>)a[3]);
                    if(b!=null)dispatch.add(b.getId());
                    yield b;
                }
                case "performTokenReplacement" -> replace((String)a[1],(Map<String,MemoryAPI>)a[3]);
                default -> throw unknown(m,a);
            });
            var cargo=p(CargoAPI.class,(m,a)->switch(m.getName()){case "getCredits" -> bank; case "getStacksCopy" -> new ArrayList<>();case "clear", "sort" -> null;case "isEmpty" -> true;default -> throw unknown(m,a);});
            var fleetData=p(FleetDataAPI.class,(m,a)->switch(m.getName()){
                case "addFleetMember" -> {ships.add(a[0]);events.add("add-ship");yield null;}
                default -> throw unknown(m,a);
            });
            var fleet=p(CampaignFleetAPI.class,(m,a)->switch(m.getName()){
                case "getCargo" -> cargo; case "getFleetData" -> fleetData;default -> throw unknown(m,a);
            });
            Global.setSector(p(SectorAPI.class,(m,a)->switch(m.getName()){
                case "getPlayerFleet" -> fleet; case "getRules" -> rules; case "getCharacterData" -> p(CharacterDataAPI.class,(cm,ca)->{eq(cm.getName(),"getMemoryWithoutUpdate");return player;});
                case "getMemoryWithoutUpdate", "getMemory" -> globals;
                default -> throw unknown(m,a);
            }));
            var options=p(OptionPanelAPI.class,(m,a)->switch(m.getName()){
                case "clearOptions" -> {labels.clear();enabled.clear();yield null;}
                case "addOption" -> {eq(labels.put(a[1],(String)a[0]),null);enabled.put(a[1],true);yield null;}
                case "setEnabled" -> {yes(labels.containsKey(a[0]));enabled.put(a[0],(Boolean)a[1]);yield null;}
                case "setTooltip", "addOptionTooltipAppender" -> {yes(labels.containsKey(a[0]));yield null;}
                default -> throw unknown(m,a);
            });
            var label=p(LabelAPI.class,(m,a)->switch(m.getName()){
                case "setHighlight", "setHighlightColors", "setHighlightColor" -> null;
                default -> throw unknown(m,a);
            });
            var txt=p(TextPanelAPI.class,(m,a)->switch(m.getName()){
                case "addPara", "addParagraph" -> label;
                case "setFontSmallInsignia", "setFontInsignia", "highlightInLastPara", "setHighlightsInLastPara", "setHighlightColorsInLastPara" -> null;
                default -> throw unknown(m,a);
            });
            var vis=p(VisualPanelAPI.class,(m,a)->switch(m.getName()){
                case "showFleetMemberInfo" -> {preview.add(a[0]);eq(a[1],true);yield null;}
                default -> throw unknown(m,a);
            });
            dlg=p(InteractionDialogAPI.class,(m,a)->switch(m.getName()){
                case "getTextPanel" -> txt; case "getOptionPanel" -> options;case "getVisualPanel" -> vis;
                case "getInteractionTarget" -> target;
                default -> throw unknown(m,a);
            });
            Global.setFactory(p(FactoryAPI.class,(m,a)->{eq(m.getName(),"createCargo");return cargo;})); current=this;
        }
        boolean fire(String trigger, String option, String... expected){
            if(option!=null) local.set("$option",option);
            dispatch.clear();
            var fired=FireBest.fire("probe",dlg,map,trigger);
            eq(dispatch,List.of(expected)); eq(fired,expected.length!=0);
            return fired;
        }
    }
    // Narrowly scoped sinks. All real finance/fleet commands and rule expressions are left intact.
    public static class PersonVisual extends BaseCommandPlugin {
        public boolean execute(String id,InteractionDialogAPI d,List<Misc.Token> p,Map<String,MemoryAPI> m){current.events.add("person-visual");return true;}
    }
    public static class Highlights extends BaseCommandPlugin {
        public boolean execute(String id,InteractionDialogAPI d,List<Misc.Token> p,Map<String,MemoryAPI> m){
            current.events.add("highlights:"+p.stream().map(i->i.getString(m)).toList());return true;
        }
    }
    static PersonAPI person(){return p(PersonAPI.class,(m,a)->switch(m.getName()){
        case "getManOrWoman" -> "woman"; case "getHisOrHer" -> "her"; case "getHeOrShe" -> "she";
        case "getHimOrHer" -> "her"; case "getNameString" -> "Fixture NPC";
        default -> throw unknown(m,a);
    });}
    static class Freighter extends HandMeDownFreighter {
        final State s;
        Freighter(State s,FleetMemberAPI member){this.s=s;this.member=member;}
        public void set(String id,Object value){s.local.set(id,value);}
        public PersonAPI getPerson(){return person();}
        void publish(){super.updateInteractionDataImpl();s.local.set("$hmdf_ref",this);}
        // Actual Raw CallEvent dispatcher. ShowShip is shipped mission code; unrelated post-accept endpoints are logged.
        public boolean callEvent(String id,InteractionDialogAPI d,List<Misc.Token> params,Map<String,MemoryAPI> map){
            String command=params.get(0).getString(map);
            if(command.equals("showShip"))return super.callAction(command,id,d,params,map);
            yes(Set.of("repSuccess","addContacts").contains(command));s.events.add(command);return true;
        }
    }
    // Seed the checked rule buckets. A parses conditions/commands and FireBest
    // executes the original rules. The option cells come from the CSV and writer.
    static Map<String, String> register(boolean chinese) throws Exception {
        if (rows.isEmpty()) for (String line : Files.readAllLines(root.resolve("rules.tsv"))) {
            var fields = Arrays.stream(line.split("\t", -1))
                    .map(x -> new String(Base64.getDecoder().decode(x), StandardCharsets.UTF_8))
                    .toArray(String[]::new);
            eq(fields.length, 7);
            rows.add(fields);
        }
        for (var row : rows) Rules.o00000(row[1]).clear();
        var targetLabels = new LinkedHashMap<String, String>();
        for (var row : rows) {
            var rule = new com.fs.starfarer.campaign.rules.Object(row[0], row[1], row[2]);
            for (var pred : row[2].lines().map(String::strip).filter(Replay::code).toList()) {
                rule.getConditions().add(new A(pred));
            }
            for (var cmd : row[3].lines().map(String::strip).filter(Replay::code).toList()) {
                rule.getScript().add(new A(cmd));
            }
            if (!row[4].isEmpty()) rule.getText().add(row[4]);
            for (var line : row[chinese ? 6 : 5].lines().filter(Replay::code).toList()) {
                String[] opt = line.split(":", -1);
                yes(opt.length == 2 || opt.length == 3);
                var o = new Option();
                o.id = opt[opt.length - 2];
                o.text = opt[opt.length - 1];
                o.order = opt.length == 3 ? Float.parseFloat(opt[0]) : 0;
                if (TARGET.equals(row[0])) targetLabels.put(o.id, o.text);
                rule.getOptions().add(o);
            }
            Rules.o00000(row[1]).add(rule);
        }
        eq(new ArrayList<>(targetLabels.keySet()), List.of("contact_accept", "contact_decline"));
        return targetLabels;
    }

    static boolean code(String line) {
        return !line.isBlank() && !line.stripLeading().startsWith("#");
    }

    static void ship(boolean cn, boolean mode, float offset, boolean accept, Map<String, String> labels) throws Exception {
        ext=mode; float base=30900f;
        var hull=p(ShipHullSpecAPI.class,(m,a)->switch(m.getName()){
            case "getBaseValue" -> base; case "getHullSize" -> ShipAPI.HullSize.DESTROYER;
            case "getHullNameWithDashClass" -> "Fixture Freighter-Class";default -> throw unknown(m,a);
        });
        var variant=p(ShipVariantAPI.class,(m,a)->switch(m.getName()){
            case "getHullSpec" -> hull;case "getFullDesignationWithHullNameForShip" -> "Fixture Freighter";default -> throw unknown(m,a);
        });
        var ship=p(FleetMemberAPI.class,(m,a)->switch(m.getName()){
            case "getHullSpec" -> hull;case "getVariant" -> variant;default -> throw unknown(m,a);
        });
        var s=new State();
        var mission=new Freighter(s,ship);
        int price=(Integer)HandMeDownFreighter.class.getMethod("fixturePrice",ShipVariantAPI.class).invoke(mission,variant);
        float mult=mode?sizeMult[ShipAPI.HullSize.DESTROYER.ordinal()-2]*worse:1;
        eq(price,BaseHubMission.getRoundNumber(base*0.4f*mult));
        eq(price, mode ? 77000 : 12000);
        s.bank.set(price+offset);
        mission.publish();
        s.local.set("$voice","aristo");
        s.local.set("$mHub",(CallEvent.CallableEvent)(id,d,params,map)->{
            String cmd=params.get(0).getString(map);
            if(cmd.equals("accept"))eq(params.get(1).getString(map),"hmdf");else eq(cmd,"returnToList");
            s.events.add("hub:"+cmd);return true;
        });
        s.fire("DialogOptionSelected","hmdf_start","hmdfOfferTextContactAristo");
        s.fire("DialogOptionSelected","hmdf_look","hmdfLookAtFreighterAristo");
        var formatted=Misc.getWithDGS(price);
        eq(s.local.get("$hmdf_price"),formatted);eq(s.local.getFloat("$hmdf_price"),(float)price);
        yes(formatted.contains(","));
        eq(s.preview, List.of(ship));
        eq(s.local.get("$hmdf_member"), ship);
        eq(s.local.get("$missionId"), "hmdf");
        eq(new ArrayList<>(s.labels.keySet()), List.of("contact_accept", "contact_decline"));
        eq(s.labels.get("contact_accept"), labels.get("contact_accept").replace("$hmdf_price", formatted));
        yes(s.labels.get("contact_accept").contains(formatted));
        eq(s.labels.get("contact_decline"), labels.get("contact_decline"));
        eq(s.enabled.get("contact_decline"), true);
        eq(s.bank.get(), price + offset);
        eq(s.bank.deltas, List.of());
        eq(s.ships, List.of());
        boolean enabled=offset>=0;eq(s.enabled.get("contact_accept"), enabled);
        if(accept && enabled){
            s.fire("DialogOptionSelected","contact_accept","contactMissionAcceptGeneric","contactPrintAcceptTextAristo","hmdfPostAccept");
            eq(s.bank.deltas,List.of(-(float)price));eq(s.bank.get(),offset);eq(s.ships,List.of(ship));
            eq(s.events.subList(s.events.size()-6,s.events.size()),List.of("hub:accept","person-visual","add-ship","repSuccess","addContacts","hub:returnToList"));
        }else{
            s.fire("DialogOptionSelected","contact_decline","contactMissionDeclineGeneric","contactPrintDeclineTextGeneric");
            eq(s.bank.deltas,List.of());eq(s.bank.get(),price+offset);eq(s.ships,List.of());
            eq(s.events.subList(s.events.size()-2,s.events.size()),List.of("person-visual","hub:returnToList"));
        }
        log("ship %s %s P=%s offset=%s enabled=%s selected=%s delta=%s ships=%s",cn?"ZH":"EN",mode?"Extended":"Normal",formatted,offset,enabled,accept&&enabled?"buy":"decline",s.bank.deltas,s.ships.size());
    }
    static void init() throws Exception {
        sizeMult = new float[4];var raw=Files.readAllLines(root.resolve("ext_shipBuyPriceMult.txt"));eq(raw.size(),4);
        for(int i=0;i<4;i++)sizeMult[i]=Float.parseFloat(raw.get(i));
        worse=Float.parseFloat(Files.readString(root.resolve("ext_worseHandMeDownFreighterPriceMult.txt")).strip());
        Global.setSettings(p(SettingsAPI.class,(m,a)->switch(m.getName()){
            case "getColor" -> Color.WHITE; case "getBarEventSpec" -> null;case "getAllBarEventSpecs" -> List.of(); case "getCurrentState" -> GameState.CAMPAIGN;case "isDevMode" -> false; case "getBoolean" -> {yield false;} case "getInt" -> {yes(Set.of("maxColonySize","overMaxIndustriesPenalty","maxPermanentHullmods").contains(a[0]));yield 1;}
            case "optFloatFromArray" -> {eq(a[0],"ext_shipBuyPriceMult");yield sizeMult[(Integer)a[1]];}
            case "getFloat" -> switch((String)a[0]) {case "ext_worseHandMeDownFreighterPriceMult" -> worse;case "fluxPerCapacitor","dissipationPerVent","gateTransitFuelCostMult","officerMaxLevel","minTerrainEffectMult","standardBurnPenaltyMult","accessibilitySameFactionBonus","accessibilityPerUnitShipping","sneakBurnMult","impactSoundVolumeMult" -> 1f;default -> throw unknown(m,a);};
            default -> throw unknown(m,a);
        }));
        for (var f:A.class.getDeclaredFields()) if(Modifier.isStatic(f.getModifiers())&&Map.class.isAssignableFrom(f.getType())){
            f.setAccessible(true);
            @SuppressWarnings("unchecked") var c=(Map<String,String>)f.get(null);
            for(var k:List.of(FireBest.class,Call.class,DoCanAffordCheck.class,RemoveCommodity.class,AddShip.class,AddCommodity.class,MiscCMD.class)) c.put(k.getSimpleName(),k.getName());
            c.put("ShowPersonVisual",PersonVisual.class.getName());c.put("SetTextHighlights", Highlights.class.getName());
        }
    }
    public static void main(String[] a) throws Exception {
        root=Path.of(a[0]);init();
        log("JVM %s %s",System.getProperty("java.vendor"),System.getProperty("java.version"));
        for(boolean cn:List.of(false,true)){
            var labels = register(cn);
            for(boolean mode:List.of(false,true)){
                for(float off:new float[]{-1,-0.5f,0,1})ship(cn,mode,off,true,labels);
                ship(cn,mode,1,false,labels);
            }
        }
        Global.setSector(null);Global.setSettings(null);Global.setFactory(null);
    }
}
