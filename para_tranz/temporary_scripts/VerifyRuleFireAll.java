import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.Option;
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
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Replays the exact stock RC9 FireAll body batch with the game's dispatchers,
 * matchers, expression parser and memory. Pass the fire-all-routes.json from
 * migrate_data_batch --rules --fire-all-baseline &lt;v11 batch&gt;. Compile alongside
 * VerifyAddTextSmall on the stock RC9 classpath and run on its bundled JRE.
 * UI and token substitution are observation boundaries, not a full game startup.
 */
public final class VerifyRuleFireAll {
    private static final String[] SCOPES = {"local-only", "aliased", "split"};
    private static final String INTERCEPT = "FireAllIntercept";
    private static final String INTERCEPT_RULE = "gaATGkantasDenHostileOverride1";
    private static final String SCAVENGER = "gaATGscavScanDialog";
    private final Map<String, RuleAPI> rulesById = new LinkedHashMap<>();
    private final Map<String, JSONObject> candidate = new LinkedHashMap<>();
    private final Map<String, Set<String>> expectedOptionIds = new HashMap<>();
    private final Map<String, Set<String>> coverage = new HashMap<>();

    private static void check(boolean ok, String context) {
        VerifyAddTextSmall.check(ok, context);
    }

    private static <T> T proxy(Class<T> type, InvocationHandler handler) {
        return VerifyAddTextSmall.proxy(type, handler);
    }

    @SuppressWarnings("unchecked")
    private VerifyRuleFireAll(Path input, boolean useOverlayOptions) throws Exception {
        VerifyAddTextSmall.bootParser();
        Global.setSettings(proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "isDevMode", "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getColor" -> Color.WHITE;
            default -> throw new AssertionError(m);
        }));
        var rowClass = Class.forName("com.fs.starfarer.campaign.rules.Object");
        var expr = Class.forName("com.fs.starfarer.campaign.rules.A").getConstructor(String.class);
        var ctor = rowClass.getConstructor(String.class, String.class, String.class);
        var engine = Class.forName("com.fs.starfarer.campaign.rules.Rules");
        var bucket = engine.getMethod("o00000", String.class);
        var conditionsAccessor = rowClass.getMethod("getConditions");
        var scriptAccessor = rowClass.getMethod("getScript");
        var touched = new HashSet<String>();
        var corpus = new JSONArray(Files.readString(input, StandardCharsets.UTF_8));
        check(corpus.length() == 41, "requires all 18 reviewed roots and their full buckets");
        for (int i = 0; i < corpus.length(); i++) {
            var r = corpus.getJSONObject(i);
            String id = r.getString("id");
            String trigger = r.getString("trigger");
            String conditions = r.getString("conditions");
            var row = (RuleAPI) ctor.newInstance(id, trigger, conditions);
            var group = (Collection<RuleAPI>) bucket.invoke(null, trigger);
            if (touched.add(trigger)) group.clear();
            group.add(row);
            check(rulesById.put(id, row) == null, "duplicate row " + id);
            for (String field : List.of("conditions","script")) {
                var accessor = field.equals("conditions") ? conditionsAccessor : scriptAccessor;
                var dest = (Collection<Object>) accessor.invoke(row);
                for (String l : r.getString(field).split("\n")) {
                    l = l.strip();
                    if (!l.isEmpty() && !l.startsWith("#")) dest.add(expr.newInstance(l));
                }
            }
            String text = r.getString("text").replaceAll("\\s+$", "");
            if (!text.isEmpty()) row.getText().addAll(Arrays.asList(text.split("\nOR\n")));
            String newOpt = useOverlayOptions ? r.getString("overlay_options") : r.getString("options");
            check(addOptions(row, newOpt).equals(addOptions(null, r.getString("options"))), id + ": option structure");
            if (r.getBoolean("candidate")) {
                candidate.put(id, r);
            } else if (!trigger.equals(INTERCEPT)) {
                check(row.getText().isEmpty() && r.getString("script").isBlank(), id + ": target is not a leaf");
                for (var opt : row.getOptions()) {
                    check(expectedOptionIds.computeIfAbsent(trigger, k -> new HashSet<>()).add(opt.id), id + ": duplicate " + opt.id);
                }
            }
        }
        check(candidate.size() == 18 && rulesById.containsKey(INTERCEPT_RULE),
                "missing approved roots or stock interceptor");
        check(expectedOptionIds.keySet().equals(Set.of("LKEjethroOptions", "GAATGscavScanHub",
                "PopulateCoresTurnInOptions")), "unexpected leaf routes");
    }

    private static List<String> addOptions(RuleAPI row, String spec) {
        var identities = new ArrayList<String>();
        for (String l : spec.split("\n")) {
            l = l.strip();
            if (l.isEmpty() || l.startsWith("#")) continue;
            var fields = l.split(":",-1);
            check(fields.length==2 || fields.length==3, l);
            var opt = new Option();
            if (fields.length==3) opt.order = Float.parseFloat(fields[0]);
            opt.id = fields[fields.length-2]; opt.text = fields[fields.length-1];
            check(opt.id.matches("[A-Za-z_][A-Za-z_0-9]*") && !opt.text.isBlank() && !opt.text.contains("$"), l);
            identities.add(opt.id + ":" + opt.order);
            if (row != null) row.getOptions().add(opt);
        }
        return identities;
    }

    private static MemoryAPI memory(String scope, Map<String,Object> values, List<String> events) {
        var delegate = new com.fs.starfarer.campaign.rules.Memory();
        values.forEach(delegate::set);
        return proxy(MemoryAPI.class, (p, m, a) ->  {
            if (m.getName().equals("set") || m.getName().equals("expire")) {
                events.add(m.getName() + ":" + scope + ":" + Arrays.toString(a));
                if (m.getName().equals("set")) values.put((String)a[0],a[1]);
            }
            try { return m.invoke(delegate,a); }
            catch (InvocationTargetException e) { throw e.getCause(); }
        });
    }

    private record Trial(List<String> effects, List<String> body, List<String> options,
                         String caller, String interceptor,
                         Map<String, Object> local, Map<String, Object> entity) {
        Trial withoutBody() {
            return new Trial(effects, List.of(), options, caller, interceptor, local, entity);
        }
    }

    private Trial run(String id, String mode, String marketId, int state, String body,
                      boolean expectIntercept) throws Exception {
        var r = candidate.get(id);
        String root = r.getString("trigger");
        String target = r.getString("script").substring(r.getString("script").lastIndexOf("FireAll ")+8);
        String condition = r.getString("conditions");
        var row = rulesById.get(id);
        row.getText().clear(); row.getText().addAll(Arrays.asList(body.replaceAll("\\s+$", "").split("\nOR\n")));
        // Deliberately stale local state, even when FireAll writes into entity.
        var local = new HashMap<String,Object>(Map.of("$fireAllTrigger","PopulateOptions","$menuState","main","$gaATG_stage","GO_TO_MAGEC_GATE"));
        var market = new HashMap<String,Object>(Map.of("$id",marketId,"$lke_didMarines",id.equals("LKEjethroIntroB")));
        if (condition.startsWith("$option == ")) local.put("$option",condition.split("[\n ]")[2]);
        if (state == 1) local.putAll(Map.of("$didIntro",true,"$saidStuff",3f,"$saidAngels",true,"$cacheLie",true,"$askedWhyStay",true,"$whyLingering",true));
        if (state == 2) local.putAll(Map.of("$saidLetsGo",true,"$willingToLeave",true,"$whyGate",true));
        var events = new ArrayList<String>();
        var paragraphs = new ArrayList<String>();
        var options = new ArrayList<String>();
        var entity = mode.equals("split") ? new HashMap<String,Object>() : local;
        if (id.equals(SCAVENGER)) entity.put("$gaATG_scavScanFleet", true);
        var scope = new HashMap<String,MemoryAPI>();
        var lm = memory("local",local,events);
        scope.put("local",lm);
        if (!mode.equals("local-only")) scope.put("entity",mode.equals("split") ? memory("entity",entity,events) : lm);
        scope.put("market",memory("market",market,events));
        scope.put("faction",memory("faction",Map.of("$id","persean"),events));
        CallableEvent event = (rule,dialog,args,mem) -> {
            check(args.size()==1 && args.get(0).getString(mem).equals("updateData"),"unexpected mission call");
            events.add("mission:updateData");
            return true;
        };
        scope.put("global",memory("global",Map.of("$gaATG_ref",event,"$gatesActive",true),events));
        var engine = Class.forName("com.fs.starfarer.campaign.rules.Rules");
        var signature = new Class<?>[] {String.class,String.class,InteractionDialogAPI.class,Map.class};
        var best = engine.getMethod("o00000",signature);
        var all = engine.getMethod("Ò00000",signature);
        var picked = new HashMap<String,String>();
        var rules = proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getBestMatching" -> {
                check(a[3]==scope,"scope rebound");
                var match = (RuleAPI)best.invoke(null,a);
                String key=(String)a[1];
                check(picked.put(key,match==null?"none":match.getId())==null,"repeated best: " + key);
                events.add("best:" + key + ":" + picked.get(key));
                yield match;
            }
            case "getAllMatching" -> {
                check(a[3]==scope && target.equals(a[1]),"unexpected getAllMatching");
                events.add("all:" + target);
                yield all.invoke(null,a);
            }
            // Compare the actual rule text at the engine's substitution boundary. Rendered tokens are not mocked as state.
            case "performTokenReplacement" -> { check(a[3]==scope,"scope rebound on text"); yield a[1]; }
            default -> throw new AssertionError(m);
        });
        Global.setSector(proxy(SectorAPI.class, (p, m, a) -> {
            check(m.getName().equals("getRules"), m.toString()); return rules;
        }));
        var panel = proxy(TextPanelAPI.class, (p, m, a) -> switch(m.getName()) {
            case "addParagraph" -> { check(a.length==1,"unexpected colors"); paragraphs.add((String)a[0]); events.add("paragraph"); yield null; }
            case "clear" -> { paragraphs.clear(); events.add("clearText"); yield null; }
            default -> throw new AssertionError(m);
        });
        var optPanel = proxy(OptionPanelAPI.class, (p, m, a) -> switch(m.getName()) {
            case "clearOptions" -> { options.clear(); events.add("clearOptions"); yield null; }
            case "addOption" -> { check(a.length==3 && a[2]==null,Arrays.toString(a)); options.add((String)a[1]); events.add("option:"+a[1]+":"+a[0]); yield null; }
            default -> throw new AssertionError(m);
        });
        var dialog = proxy(InteractionDialogAPI.class, (p, m, a) -> switch(m.getName()) {
            case "getTextPanel" -> panel; case "getOptionPanel" -> optPanel; case "getInteractionTarget" -> null;
            default -> throw new AssertionError(m);
        });
        check(FireBest.fire(null, dialog, scope, root), "no root: " + id + " " + mode);
        check(id.equals(picked.get(root)), id + ": picked " + picked);
        check(target.equals(entity.get("$fireAllTrigger")), id + ": trigger not written to expected scope");
        int leafDispatch = events.indexOf("all:" + target);
        if (expectIntercept) {
            check(INTERCEPT_RULE.equals(picked.get(INTERCEPT)) && events.contains("clearText")
                    && events.contains("mission:updateData") && leafDispatch == -1,
                    id + ": negative interceptor not observed: " + events);
            check(options.equals(List.of("marketConsiderHostile", "defaultLeave"))
                    && paragraphs.size() == 3 && !paragraphs.contains(body),
                    id + ": unexpected intercepted UI");
        } else {
            check("none".equals(picked.get(INTERCEPT)) && !events.contains("mission:updateData")
                    && !events.contains("clearText") && leafDispatch >= 0,
                    id + ": interceptor escaped gate: " + events);
            check(paragraphs.size() == 1 && row.getText().contains(paragraphs.get(0)),
                    id + ": wrong body " + paragraphs);
            int paragraph = events.indexOf("paragraph");
            check(paragraph >= 0 && paragraph < leafDispatch, id + ": body after nested dispatch");
            check(!options.isEmpty() && expectedOptionIds.get(target).containsAll(options),
                    id + ": wrong options " + options);
            coverage.computeIfAbsent(target, k -> new HashSet<>()).addAll(options);
            if (id.equals(SCAVENGER)) {
                check("fleetConvMain".equals(local.get("$menuState"))
                        && (!mode.equals("split") || !entity.containsKey("$menuState")),
                        id + ": wrong menu write scope");
            }
        }
        return new Trial(List.copyOf(events), List.copyOf(paragraphs), List.copyOf(options),
                picked.get(root), picked.get(INTERCEPT), Map.copyOf(local), Map.copyOf(entity));
    }

    private void verify() throws Exception {
        int pairs = 0;
        for (var e : candidate.entrySet()) {
            var id = e.getKey();
            var r = e.getValue();
            String market = id.equals(SCAVENGER) ? "kantas_den"
                    : id.startsWith("aiCores") ? "kazeron" : "mazalot";
            for (String mode : SCOPES) {
                // The stock scavenger condition uses an entity-scoped flag. Do not seed
                // the synthetic local-only fixture with the fully qualified fallback key.
                if (id.equals(SCAVENGER) && mode.equals("local-only")) continue;
                for (int state = 0; state < 3; state++) {
                    var a = run(id, mode, market, state, r.getString("text"), false);
                    var b = run(id, mode, market, state, r.getString("localized"), false);
                    check(!a.body().equals(b.body()), id + ": no payload change");
                    check(a.withoutBody().equals(b.withoutBody()), id + ": side-effect diff");
                    pairs++;
                }
            }
            System.out.println("PASS " + id + " market=" + market);
        }
        check(coverage.equals(expectedOptionIds),"incomplete option branch coverage: " + coverage);
        // Deliberately violate the entry invariant. A trigger different from PopulateOptions is not enough.
        var base = candidate.get("LKEjethroIntroA");
        var negEn = run("LKEjethroIntroA","split","kantas_den",0,base.getString("text"),true);
        var negZh = run("LKEjethroIntroA","split","kantas_den",0,base.getString("localized"),true);
        check(negEn.equals(negZh), "interceptor negative control mismatch");
        run("LKEjethroIntroA","aliased","kantas_den",0,base.getString("localized"),false);
        System.out.println("PASS Kanta negative control: split erases both bodies; aliased dispatches leaf, with same initial local trigger");
        // Mutation test: removing just the original menu write must make the stock interceptor reachable.
        var scriptGetter = rulesById.get(SCAVENGER).getClass().getMethod("getScript");
        @SuppressWarnings("unchecked")
        var script = (List<Object>) scriptGetter.invoke(rulesById.get(SCAVENGER));
        check(script.size()==2,"wrong scavenger script");
        Object menuWrite = script.remove(0);
        try {
            run(SCAVENGER, "split", "kantas_den", 0,
                    candidate.get(SCAVENGER).getString("localized"), true);
        } finally {
            script.add(0,menuWrite);
        }
        System.out.println("PASS scavenger counterexample: removing menu write lets Kanta intercept");
        System.out.println("RC9 English/Chinese pairs: " + pairs + "; leaf option coverage: "
                + coverage.values().stream().mapToInt(Set::size).sum());
        check(pairs == 159, "incomplete route matrix: " + pairs);
    }
    public static void main(String[] args) throws Exception {
        check(args.length == 1, "usage: VerifyRuleFireAll <fire-all-routes.json>");
        for (boolean overlay : List.of(false, true)) {
            System.out.println(overlay ? "options=migrated overlay" : "options=stock RC9");
            new VerifyRuleFireAll(Path.of(args[0]), overlay).verify();
        }
    }
}
