import java.lang.reflect.Proxy;
import java.util.*;
import java.util.function.BiFunction;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.econ.*;
import com.fs.starfarer.api.characters.*;
import com.fs.starfarer.api.combat.MutableStat;
import com.fs.starfarer.api.combat.MutableStat.StatMod;
import com.fs.starfarer.api.impl.campaign.econ.impl.*;
import com.fs.starfarer.api.loading.IndustrySpecAPI;
import com.fs.starfarer.api.util.*;

/** Standalone fixture: compile against the extracted slice and RC9 jars, not the Maven test classpath. */
public class MarketAdminRuntimeProbe {
    static final String EN="Administrator", CN="管理员";
    static int names, contains, cases;
    static final List<String> stats = new ArrayList<>();
    static final String[] HEAD = {"case", "path", "raw", "source", "value", "desc", "name_calls", "from_other_checks"};
    @SuppressWarnings("unchecked") static <T> T proxy(Class<T> c, BiFunction<String,Object[],Object> h) {
        return (T) Proxy.newProxyInstance(c.getClassLoader(),new Class[]{c},(p,m,a)->h.apply(m.getName(),a));
    }
    static void check(boolean test,String msg) { if(!test) throw new AssertionError(msg); }
    static class Tracked extends MutableStat {
        Tracked() { super(0); }
        @Override public java.util.HashMap<String,StatMod> getFlatMods() { contains++; return super.getFlatMods(); }
    }
    static class Ordinary extends BaseIndustry {
        final Tracked other = new Tracked();
        @Override public void apply() { super.apply(false); supply("ships",3); demand("ore",6); }
        @Override public String getCurrentName(){ names++; return "Ordinary"; }
        @Override public MutableStat getSupplyBonusFromOther(){return other;}
    }
    static class TestedFuel extends FuelProduction {
        final Tracked other = new Tracked();
        @Override public void updateIncomeAndUpkeep() {}
        @Override public Pair<String,Integer> getMaxDeficit(String... ignored){return new Pair<>("volatiles",0);}
        @Override public boolean isFunctional(){return true;}
        @Override public String getCurrentName(){ names++; return "Fuel Production"; }
        @Override public MutableStat getSupplyBonusFromOther(){return other;}
    }
    static String repr(Object value){return value==null?"<null>":value.toString();}
    static void row(Object... values) { System.out.println(String.join("\t",Arrays.stream(values).map(MarketAdminRuntimeProbe::repr).toList())); }
    static void render(String path,String name,Industry industry,StatMod mod,String expected,int n,int c) throws Exception {
        names=contains=0;
        var output = new MutableStat(0);
        var oldSource=mod.source; var oldDesc=mod.desc; var oldValue=mod.value;
        String label;
        if (path.equals("market")) {
            label=MarketAdminProbeSlice.marketPreTrim(industry,mod,output);
        } else {
            if(path.equals("raw")) MarketAdminProbeSlice.raw(industry,mod,output); else MarketAdminProbeSlice.bonus(industry,mod,output);
            var entries=output.getFlatMods();
            if (entries.isEmpty()) {
                check(expected.equals("<skip>"),"unexpected skip: "+name);
                label="<skip>";
            } else {
                check(entries.size()==1,"expected one mod copy");
                String key=(path.equals("raw")?"supply_ ":"bonus_ ")+oldSource;
                check(entries.containsKey(key),"display stat key drift: "+entries.keySet());
                var rendered=entries.get(key);
                check(rendered.value==oldValue,"display magnitude drift");
                label=rendered.desc;
            }
        }
        check(mod.source==oldSource && mod.desc==oldDesc && mod.value==oldValue,"raw StatMod mutated");
        check(Objects.equals(label,expected),name+"/"+path+": expected "+expected+" but got "+label);
        check(names==n && contains==c,name+"/"+path+": unexpected branch calls "+names+" "+contains);
        row(name,path,oldDesc,oldSource,oldValue,label,names,contains); cases++;
    }
    static void producer(String name, BaseIndustry v, boolean fuel, String baseLabel, int value, int demand) {
        String prefix="ind_"+v.getId()+"_";
        var supply=v.getSupplyBonus().getFlatMods(); var reduction=v.getDemandReduction().getFlatMods();
        check(supply.size()==(fuel?2:1) && reduction.size()==1, "producer count drift");
        check(supply.get(prefix+"1").desc.equals(baseLabel) && supply.get(prefix+"1").value==2,"ordinary admin supply drift");
        check(reduction.get(prefix+"1").desc.equals(baseLabel) && reduction.get(prefix+"1").value==1,"ordinary admin reduction drift");
        if (fuel) check(supply.get(prefix+"2").desc.equals(EN) && supply.get(prefix+"2").value==3,"fuel extra supply drift");
        var s=v.getSupply(fuel?"fuel":"ships").getQuantity();
        var d=v.getDemand(fuel?"volatiles":"ore").getQuantity();
        check(s.getModifiedInt()==value && d.getModifiedInt()==demand,name+" quantity drift " + s.getModifiedInt()+"/"+d.getModifiedInt());
        check(s.getFlatMods().get("ind_sb").desc==null && d.getFlatMods().get("ind_dr").desc==null,"aggregates unexpectedly carry desc");
        check(s.getFlatMods().get("ind_sb").value==(fuel?5:2) && d.getFlatMods().get("ind_dr").value==-1,"aggregate value drift");
        row(name,"producer",baseLabel,prefix+"1",value,demand,0,0);
    }
    public static void main(String[] args) throws Exception {
        if (args.length != 1 || !Set.of("before", "after").contains(args[0])) throw new IllegalArgumentException("usage: before|after");
        String variant = args[0];
        boolean patched = variant.equals("after");
        String base = EN;
        Global.setSettings(proxy(SettingsAPI.class,(key,a)->{
            if (key.equals("getFloat")) return 1f; if (key.equals("getBoolean")) return false; if (key.equals("getColor")) return java.awt.Color.WHITE; if (key.equals("getInt")) return 1;
            if (key.equals("getIndustrySpec")) return proxy(IndustrySpecAPI.class,(k,x)->{throw new AssertionError(k);});
            if(key.equals("getCommoditySpec")) return proxy(CommoditySpecAPI.class,(k,x)->{if(k.equals("getName")) return "Volatiles"; throw new AssertionError(k);});
            throw new AssertionError(key);
        }));
        var dynamic=proxy(DynamicStatsAPI.class,(key,a)->{
            check(key.equals("getValue"),key); stats.add((String)a[0]);
            return switch((String)a[0]) { case "supply_bonus" -> 2f; case "demand_reduction" -> 1f; case "fuel_supply_bonus" -> 3f; default -> throw new AssertionError(a[0]); };
        });
        var charStats=proxy(MutableCharacterStatsAPI.class,(key,a)->{
            check(key.equals("getDynamic"),key); return dynamic;
        });
        var admin=proxy(PersonAPI.class,(key,a)->{
            check(key.equals("getStats"),key); return charStats;
        });
        var market=proxy(MarketAPI.class,(key,a)->switch(key){case "getAdmin"->admin;case "getSize"->6;default->throw new AssertionError(key);});
        var o=new Ordinary(); o.init("ordinary_fixture",market); o.apply();
        var f=new TestedFuel(); f.init("fuelprod",market); f.apply();
        check(stats.equals(List.of("supply_bonus","demand_reduction","supply_bonus","demand_reduction","fuel_supply_bonus")),"producer read drift: "+stats);
        row((Object[])HEAD);
        producer("ordinary",o,false,base,5,5);
        producer("fuel",f,true,base,9,5);
        render("bonus","ordinary-base",o,o.getSupplyBonus().getFlatMods().get("ind_ordinary_fixture_1"),patched?CN:base,0,0);
        render("bonus","fuel-base",f,f.getSupplyBonus().getFlatMods().get("ind_fuelprod_1"),patched?CN:base,0,0);
        render("bonus","fuel-extra",f,f.getSupplyBonus().getFlatMods().get("ind_fuelprod_2"),patched?CN:EN,0,0);
        render("market","ordinary-base",o,o.getSupplyBonus().getFlatMods().get("ind_ordinary_fixture_1"),(patched?CN:base)+" (Ordinary)",1,0);
        render("market","fuel-extra",f,f.getSupplyBonus().getFlatMods().get("ind_fuelprod_2"),(patched?CN:EN)+" (Fuel Production)",1,0);
        render("raw","aggregate",o,o.getSupply("ships").getQuantity().getFlatMods().get("ind_sb"),"<skip>",0,0);
        render("raw","base-size",o,o.getSupply("ships").getQuantity().getFlatMods().get("ind_ordinary_fixture_0"), o.getSupply("ships").getQuantity().getFlatMods().get("ind_ordinary_fixture_0").desc+" (Ordinary)",1,0);
        var third=proxy(Industry.class,(key,a)->switch(key){case "getCurrentName"->{names++;yield "Mod Industry";} case "getSupplyBonusFromOther" -> o.other; default->throw new AssertionError(key);});
        render("bonus","external-exact",third,mod("ind_some_external_1", EN),EN,0,0);
        render("market","external-exact",third,mod("ind_some_external_1", EN),EN+" (Mod Industry)",1,0);
        for(String path:List.of("raw","bonus")) {
            int checks=path.equals("bonus")?1:0;
            render(path,"third-party-exact",o,mod("mod-owned",EN),EN,0,0);
            render(path,"third-party-en-prefix",o,mod("mod-en","Administrator relay"),"Administrator relay",0,0);
            render(path,"third-party-cn-prefix",o,mod("mod-cn","管理员协议"),"管理员协议 (Ordinary)",1,checks);
            render(path,"third-party-already-suffixed",o,mod("mod-suffixed","Machine (Elsewhere)"),"Machine (Elsewhere)",0,0);
            render(path,"third-party-null",o,mod("mod-null",null),null,0,0);
        }
        o.other.modifyFlat("imported",2,"Third party shared");
        render("bonus","third-party-from-other",o,o.other.getFlatMods().get("imported"),"Third party shared",0,1);
        render("raw","third-party-from-other",o,o.other.getFlatMods().get("imported"),"Third party shared (Ordinary)",1,0);
        render("market","third-party-exact",o,mod("mod-owned",EN),EN+" (Ordinary)",1,0);
        render("bonus","nonfuel-slot2",o,mod("ind_ordinary_fixture_2",EN),EN,0,0);
        render("bonus","third-party-other-slot1",o,mod("ind_other_industry_1",EN),EN,0,0);
        render("bonus","third-party-own-prefix",o,mod("ind_ordinary_fixture_1","Administrator relay"),"Administrator relay",0,0);
        System.err.println(variant+": passed "+cases+" tooltip cases + 2 real producer/quantity runs");
    }
    static StatMod mod(String key,String text) {
        var v=new MutableStat(0); v.modifyFlat(key, 4, text); return v.getFlatMods().get(key);
    }
}
