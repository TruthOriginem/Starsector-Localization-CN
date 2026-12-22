import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireAll;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import java.lang.reflect.Constructor;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Base64;
import java.util.Collection;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.json.JSONArray;

/** Runs the RC9 dispatcher, matchers and expression parser with isolated in-memory rules. */
public final class VerifyRuleDispatch {
    private final Constructor<?> rule;
    private final Constructor<?> expression;
    private final Method bucket;
    private final Method conditions;
    private final Method script;
    private final List<String> output = new ArrayList<>();
    private final InteractionDialogAPI dialog;

    private VerifyRuleDispatch() throws Exception {
        VerifyAddTextSmall.bootParser();
        var row = Class.forName("com.fs.starfarer.campaign.rules.Object");
        rule = row.getConstructor(String.class, String.class, String.class);
        expression = Class.forName("com.fs.starfarer.campaign.rules.A").getConstructor(String.class);
        conditions = row.getMethod("getConditions");
        script = row.getMethod("getScript");
        var engine = Class.forName("com.fs.starfarer.campaign.rules.Rules");
        bucket = engine.getMethod("o00000", String.class);
        var signature = new Class<?>[] {String.class, String.class, InteractionDialogAPI.class, Map.class};
        var best = engine.getMethod("o00000", signature);
        var all = engine.getMethod("Ò00000", signature);
        var rules = VerifyAddTextSmall.proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getBestMatching" -> best.invoke(null, a);
            case "getAllMatching" -> all.invoke(null, a);
            case "performTokenReplacement" -> a[1];
            default -> throw new AssertionError(m);
        });
        Global.setSector(VerifyAddTextSmall.proxy(SectorAPI.class, (p, m, a) -> {
            if (!m.getName().equals("getRules")) throw new AssertionError(m);
            return rules;
        }));
        Global.setSettings(VerifyAddTextSmall.proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "isDevMode", "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getColor" -> java.awt.Color.WHITE;
            default -> throw new AssertionError(m);
        }));
        var panel = VerifyAddTextSmall.proxy(TextPanelAPI.class, (p, m, a) -> {
            if (!m.getName().equals("addParagraph")) throw new AssertionError(m);
            output.add((String) a[0]);
            return null;
        });
        dialog = VerifyAddTextSmall.proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getTextPanel" -> panel;
            case "getInteractionTarget" -> null;
            default -> throw new AssertionError(m);
        });
    }

    private static MemoryAPI memory(Map<String, Object> values) {
        return VerifyAddTextSmall.proxy(MemoryAPI.class, (p, m, a) -> switch (m.getName()) {
            case "get" -> values.get(a[0]);
            case "set" -> { values.put((String) a[0], a[1]); yield null; }
            default -> throw new AssertionError(m);
        });
    }

    @SuppressWarnings("unchecked")
    private RuleAPI add(String id, String trigger, String condition, String command, String text)
            throws Exception {
        var created = (RuleAPI) rule.newInstance(id, trigger, condition);
        if (!condition.isEmpty()) {
            ((Collection<Object>) conditions.invoke(created)).add(expression.newInstance(condition));
        }
        if (!command.isEmpty()) {
            ((Collection<Object>) script.invoke(created)).add(expression.newInstance(command));
        }
        created.getText().add(text);
        ((Collection<RuleAPI>) bucket.invoke(null, trigger)).add(created);
        return created;
    }

    private void run() throws Exception {
        var root = add("root", "Root", "", "FireBest Branch", "English");
        add("accept", "Branch", "$answer == yes score:20", "FireBest Leaf true", "accepted");
        add("decline", "Branch", "$answer == no", "", "declined");
        add("leaf", "Leaf", "", "", "completed");
        for (String label : List.of("English", "中文正文")) {
            root.getText().set(0, label);
            for (String answer : List.of("yes", "no")) {
                output.clear();
                var scope = new HashMap<>(Map.of("local", memory(new HashMap<>(Map.of("$answer", answer)))));
                VerifyAddTextSmall.check(FireBest.fire(null, dialog, scope, "Root"), answer);
                var expected = answer.equals("yes")
                        ? List.of(label, "accepted", "completed") : List.of(label, "declined");
                VerifyAddTextSmall.check(output.equals(expected), "FireBest: " + output);
            }
        }
        add("intercept", "FireAllIntercept", "$fireAllTrigger == PopulateOptions", "", "intercepted");
        add("ordinary", "Ordinary", "", "", "ordinary");
        for (boolean splitScopes : List.of(false, true)) {
            output.clear();
            var local = memory(new HashMap<>(Map.of("$fireAllTrigger", "PopulateOptions")));
            var entity = splitScopes ? memory(new HashMap<>()) : local;
            var scope = new HashMap<>(Map.of("local", local, "entity", entity));
            VerifyAddTextSmall.check(FireAll.fire(null, dialog, scope, "Ordinary"), "FireAll");
            VerifyAddTextSmall.check(output.equals(List.of(splitScopes ? "intercepted" : "ordinary")),
                    "FireAll memory scopes: " + output);
        }
        System.out.println("Verified actual RC9 FireBest branches and FireAll interceptor memory scopes");
    }

    private static Map<String, String> loadText(Path file) throws Exception {
        // Same stream decoding, normalization and CSV parser as the RC9 Rules merge path.
        var reading = Class.forName("com.fs.starfarer.loading.LoadingUtils")
                .getMethod("o00000", java.io.InputStream.class);
        var preprocess = Class.forName("com.fs.starfarer.loading.SpecStore")
                .getMethod("Ó00000", String.class);
        var parse = Class.forName("com.fs.starfarer.loading.G").getMethod("super", String.class);
        JSONArray rows;
        try (var stream = Files.newInputStream(file)) {
            rows = (JSONArray) parse.invoke(null, preprocess.invoke(null, reading.invoke(null, stream)));
        }
        var result = new HashMap<String, String>();
        for (int i = 0; i < rows.length(); i++) {
            var row = rows.getJSONObject(i);
            var id = row.getString("id");
            if (!id.isEmpty() && !id.startsWith("#")) {
                VerifyAddTextSmall.check(result.put(id, row.getString("text")) == null, id);
            }
        }
        return result;
    }

    private static String[] alternatives(String text) {
        // Rules removes trailing whitespace before splitting its random text pool.
        return text.replaceAll("\\s+$", "").split("\nOR\n");
    }

    private static void verifyAlternatives(Path base, Path patched, Path witnesses) throws Exception {
        var en = loadText(base);
        var zh = loadText(patched);
        var total = 0;
        var checks = Files.readAllLines(witnesses, StandardCharsets.UTF_8);
        VerifyAddTextSmall.check(!checks.isEmpty(), "empty alternative witness file");
        for (var line : checks) {
            var parts = Arrays.stream(line.split("\t", -1))
                    .map(value -> new String(Base64.getDecoder().decode(value), StandardCharsets.UTF_8))
                    .toArray(String[]::new);
            VerifyAddTextSmall.check(parts.length == 3, line);
            var id = parts[0];
            var a = alternatives(en.get(id));
            var b = alternatives(zh.get(id));
            VerifyAddTextSmall.check(a.length > 1 && a.length == b.length, id + ": alternative count");
            VerifyAddTextSmall.check(Arrays.equals(a, alternatives(parts[1]))
                    && Arrays.equals(b, alternatives(parts[2])), id + ": alternative content/order");
            total += a.length;
        }
        System.out.println("Verified RC9 CSV loading: " + checks.size() + " rules, " + total + " text alternatives");
    }

    public static void main(String[] args) throws Exception {
        if (args.length == 0) {
            new VerifyRuleDispatch().run();
        } else if (args.length == 3) {
            VerifyAddTextSmall.bootParser();
            verifyAlternatives(Path.of(args[0]), Path.of(args[1]), Path.of(args[2]));
        } else {
            throw new IllegalArgumentException("usage: VerifyRuleDispatch [base.csv patched.csv alternatives.tsv]");
        }
    }
}
