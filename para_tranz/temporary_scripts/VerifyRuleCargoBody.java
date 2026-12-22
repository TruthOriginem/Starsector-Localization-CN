import com.fs.starfarer.api.FactoryAPI;
import com.fs.starfarer.api.GameState;
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.CampaignFleetAPI;
import com.fs.starfarer.api.campaign.CargoAPI;
import com.fs.starfarer.api.campaign.CargoStackAPI;
import com.fs.starfarer.api.campaign.CharacterDataAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SpecialItemData;
import com.fs.starfarer.api.campaign.SpecialItemSpecAPI;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.econ.CommoditySpecAPI;
import com.fs.starfarer.api.campaign.impl.items.BaseSpecialItemPlugin;
import com.fs.starfarer.api.campaign.impl.items.GenericSpecialItemPlugin;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.api.util.MutableValue;
import java.awt.Color;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Base64;
import java.util.Collection;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

/**
 * Replays the transaction commands from cargo-bodies.tsv using the actual RC9
 * matcher, rule parser, and rule commands. Cargo, dialogue, and panel sinks are
 * isolated; the Python guard separately pins the roots' complete scripts and
 * the single named options bucket. Run with the bundled RC9 Java and jars.
 */
public final class VerifyRuleCargoBody {
    private static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    private static MemoryAPI memory(String scope, Map<String, Object> values, List<String> events) {
        return VerifyAddTextSmall.proxy(MemoryAPI.class, (p, m, a) -> switch (m.getName()) {
            case "contains" -> values.containsKey(a[0]);
            case "get" -> values.get(a[0]);
            case "getFloat" -> {
                String k = (String) a[0];
                check(values.get(k) instanceof Number, "unseeded scope: " + scope + " " + k);
                events.add("read:" + scope + ":" + k + ":" + values.get(k));
                yield ((Number) values.get(k)).floatValue();
            }
            case "set" -> {
                values.put((String) a[0], a[1]);
                events.add("set:" + scope + ":" + a[0] + ":" + a[1]);
                yield null;
            }
            default -> throw new AssertionError(m);
        });
    }

    private record Trace(List<String> events, float credits, Map<String, Float> cargo) {}

    @SuppressWarnings("unchecked")
    private static Trace run(String trigger, String id, String script, String body, float amount,
                             boolean expectCreditFloor) throws Exception {
        var events = new ArrayList<String>();
        var paragraphs = new ArrayList<String>();
        var credits = new MutableValue(expectCreditFloor ? 50f : 2000000f);
        var quantities = new TreeMap<String, Float>();
        var player = memory("player", new HashMap<>(Map.of(
                "$supplies", 100f, "$fuel", 100f, "$gamma_core", 100f, "$drugs", 100f,
                "$lobster", 10000f)), events);
        var localVars = new HashMap<String, Object>();
        var globalVars = new HashMap<String, Object>();
        for (String tok : script.split("\\s+")) {
            if (tok.startsWith("$global.")) {
                String k = "$" + tok.substring("$global.".length());
                globalVars.put(k, amount);
                localVars.put(k, 9001f);
            } else if (tok.startsWith("$")) {
                localVars.put(tok, amount);
                globalVars.put(tok, 9002f);
            }
        }
        var scopes = new HashMap<>(Map.of(
                "local", memory("local", localVars, events),
                "global", memory("global", globalVars, events),
                "player", player));
        var cargo = VerifyAddTextSmall.proxy(CargoAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getCredits" -> credits;
            case "getCommodityQuantity" -> quantities.getOrDefault((String)a[0], 10000f);
            case "addCommodity", "removeCommodity" -> {
                String kind = (String) a[0];
                float n = (float) a[1];
                float delta = m.getName().equals("addCommodity") ? n : -n;
                quantities.put(kind, quantities.getOrDefault(kind, 10000f) + delta);
                events.add(m.getName() + ":" + kind + ":" + n);
                yield null;
            }
            case "removeItems" -> {
                var item = (SpecialItemData) a[1];
                check(a[0] == CargoAPI.CargoItemType.SPECIAL && item.getData() == null
                        && ((float) a[2]) == 1f, "unexpected special item form");
                String key = "SPECIAL:" + item.getId();
                quantities.put(key, quantities.getOrDefault(key, 1f) - (float) a[2]);
                events.add("removeSpecial:" + item.getId() + ":" + a[2]);
                yield true;
            }
            default -> throw new AssertionError(m);
        });
        var fleet = VerifyAddTextSmall.proxy(CampaignFleetAPI.class, (p, m, a) -> {
            check(m.getName().equals("getCargo"), m.toString());
            return cargo;
        });
        var character = VerifyAddTextSmall.proxy(CharacterDataAPI.class, (p, m, a) -> {
            check(m.getName().equals("getMemoryWithoutUpdate"), m.toString());
            return player;
        });
        var settings = VerifyAddTextSmall.proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getColor" -> Color.WHITE;
            case "getBoolean", "isDevMode" -> false;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getCurrentState" -> GameState.CAMPAIGN;
            case "getSpecialItemSpec" -> VerifyAddTextSmall.proxy(SpecialItemSpecAPI.class, (q, n, b) -> {
                check(n.getName().equals("getName"),n.toString());
                return switch (a[0].toString()) {
                    case "drone_replicator" -> "Combat Drone Replicator";
                    case "dealmaker_holosuite" -> "Dealmaker Holosuite";
                    case "planetkiller" -> "Planetkiller";
                    default -> throw new AssertionError("unverified spec: " + a[0]);
                };
            });
            case "getCommoditySpec" -> VerifyAddTextSmall.proxy(CommoditySpecAPI.class, (q, n, b) -> {
                check(n.getName().equals("getLowerCaseName"),n.toString()); return a[0].toString();
            });
            default -> throw new AssertionError(m);
        });
        Global.setSettings(settings);
        Global.setFactory(VerifyAddTextSmall.proxy(FactoryAPI.class, (p, m, a) -> {
            check(m.getName().equals("createCargo"),m.toString());
            var item = new SpecialItemData[1];
            return VerifyAddTextSmall.proxy(CargoAPI.class, (q, n, b) -> switch(n.getName()) {
                case "addSpecial" -> { item[0]=(SpecialItemData)b[0]; yield null; }
                case "getStacksCopy" -> List.of(VerifyAddTextSmall.proxy(CargoStackAPI.class, (r, o, c) -> {
                    check(o.getName().equals("getDisplayName"),o.toString());
                    String key=item[0].getId();
                    var plugin=key.equals("planetkiller") ? new BaseSpecialItemPlugin() : new GenericSpecialItemPlugin();
                    plugin.setId(key); plugin.init((CargoStackAPI)r);
                    return plugin.getName();
                }));
                default -> throw new AssertionError(n);
            });
        }));
        var panel = VerifyAddTextSmall.proxy(TextPanelAPI.class, (p, m, a) -> switch (m.getName()) {
            case "addParagraph", "addPara" -> {
                var text=(String)a[0]; paragraphs.add(text);
                if (paragraphs.size()>1) events.add("paragraph:" + text); else check(text.equals(body),"body out of order");
                yield null;
            }
            case "setFontSmallInsignia", "setFontInsignia" -> {events.add(m.getName()); yield null;}
            case "highlightInLastPara" -> {
                check(paragraphs.size()>1,"BODY_READ_BY_HIGHLIGHT");
                events.add("highlight:"+(paragraphs.size()-1)+":"+Arrays.toString((String[])a[1])); yield null;
            }
            default -> throw new AssertionError("unexpected panel API " + m);
        });
        var dialog = VerifyAddTextSmall.proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getTextPanel" -> panel;
            case "getInteractionTarget" -> null;
            default -> throw new AssertionError(m);
        });
        var row = Class.forName("com.fs.starfarer.campaign.rules.Object");
        var expression = Class.forName("com.fs.starfarer.campaign.rules.A").getConstructor(String.class);
        var rule = (RuleAPI) row.getConstructor(String.class, String.class, String.class)
                .newInstance(id, trigger, "");
        var commands = (Collection<Object>) row.getMethod("getScript").invoke(rule);
        for (String line : script.split("\n")) commands.add(expression.newInstance(line));
        rule.getText().add(body);
        var engine = Class.forName("com.fs.starfarer.campaign.rules.Rules");
        var bucket = (Collection<RuleAPI>) engine.getMethod("o00000", String.class).invoke(null, trigger);
        bucket.clear();
        bucket.add(rule);
        var best = engine.getMethod("o00000", String.class, String.class, InteractionDialogAPI.class, Map.class);
        var rules = VerifyAddTextSmall.proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getBestMatching" -> best.invoke(null, a);
            case "performTokenReplacement" -> a[1]; // Compare before token substitution.
            default -> throw new AssertionError(m);
        });
        Global.setSector(VerifyAddTextSmall.proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getRules" -> rules;
            case "getPlayerFleet" -> fleet;
            case "getCharacterData" -> character;
            default -> throw new AssertionError(m);
        }));
        check(FireBest.fire(null, dialog, scopes, trigger), id + ": rule not found");
        check(!paragraphs.isEmpty(), id + ": missing root paragraph");
        if (expectCreditFloor) check(credits.get() == 0f, id + ": expected clamped credit balance");
        return new Trace(List.copyOf(events), credits.get(), Map.copyOf(quantities));
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 1, "usage: VerifyRuleCargoBody <cargo-bodies.tsv>");
        VerifyAddTextSmall.bootParser();
        int pairs = 0;
        var seen = new HashSet<String>();
        for (String line : Files.readAllLines(Path.of(args[0]), StandardCharsets.UTF_8)) {
            String[] fields = Arrays.stream(line.split("\t", -1))
                    .map(x -> new String(Base64.getDecoder().decode(x), StandardCharsets.UTF_8))
                    .toArray(String[]::new);
            check(fields.length == 5 && seen.add(fields[1]) && !fields[3].equals(fields[4]),
                    "invalid cargo witness");
            String id = fields[1];
            String script = fields[2];
            boolean scoped = fields[0].equals("amount_scope");
            check(scoped || fields[0].equals("literal"), "unknown witness type");
            for (float amount : scoped ? new float[]{200f, 0.5f, 0f, -20f} : new float[]{200f}) {
                String key = "CargoProof" + seen.size();
                var before = run(key, id, script, fields[3], amount, false);
                var after = run(key, id, script, fields[4], amount, false);
                check(before.equals(after), id + ": state/UI differs: " + before + "\n" + after);
                if (scoped) {
                    String var = script.split(" ")[2];
                    String address = var.startsWith("$global.")
                            ? "global:$" + var.substring("$global.".length()) : "local:" + var;
                    var reads = before.events.stream().filter(e -> e.startsWith("read:")).toList();
                    check(reads.equals(List.of("read:" + address + ":" + amount)),
                            id + ": amount lookup/scope");
                }
                boolean notice = before.events.stream().anyMatch(e -> e.startsWith("paragraph:"));
                check(notice == (!scoped || Math.abs(amount) >= 1f), id + ": notice boundary");
                pairs++;
            }
        }
        var a = run("CargoProofFloor", "floor", "RemoveCommodity credits 200", "English", 200f, true);
        var b = run("CargoProofFloor", "floor", "RemoveCommodity credits 200", "中文", 200f, true);
        check(a.equals(b), "clamped balance differs");
        try {
            run("CargoProofNegative", "negative", "Highlight word\nRemoveCommodity credits 10",
                    "English word", 200f, false);
            throw new AssertionError("failed to detect direct body highlight");
        } catch (AssertionError e) {
            if (!"BODY_READ_BY_HIGHLIGHT".equals(e.getMessage())) throw e;
        }
        check(seen.size() == 18 && pairs == 33, "incomplete fixtures");
        System.out.println("PASS: " + seen.size() + " rows, " + pairs
                + " EN/ZH trace pairs, credit floor, body-highlight negative");
    }
}
