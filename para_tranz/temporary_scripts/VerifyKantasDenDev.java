import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.campaign.rules.Memory;
import com.fs.starfarer.campaign.rules.Rules;
import com.fs.util.C;
import java.awt.Color;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeSet;
import java.util.regex.Pattern;
import org.json.JSONArray;
import org.json.JSONObject;

/** Windows RC9. Uses actual merged Rules, native matchers, command dispatch and Memory. */
public final class VerifyKantasDenDev {
    private static final String RULES = "data/campaign/rules.csv";
    private static final String PREFIX = "DEVkantasDen", SEL = "DEV_kantasDenSel";
    private static final String ENTRY = "DEV_kantasDenOptions", CLICK = "DialogOptionSelected";
    private static final String POPULATE = "PopulateOptions", PUB = PREFIX + "Opts", INTERCEPT = "FireAllIntercept";
    private static final String DUMP = "DumpMemory.option_dump_memory", DEV_TOP = "DMO_top";
    private static final List<String> PUBLISHERS = List.of("A", "B", "C", "D", "E", "F", "G", "Back");
    private static final Set<String> MOVES = Set.of(PUB + "D", PUB + "E", PUB + "F", PUB + "G",
            PREFIX + "SelG", PREFIX + "SelGb");
    private static final Map<String, Color> COLORS = Map.of("textGrayColor", new Color(121, 123, 125),
            "textFriendColor", new Color(21, 93, 45), "textEnemyColor", new Color(179, 37, 41));
    private static final Pattern SMALL = Pattern.compile("(?m)^AddTextSmall \"([^\"\\r\\n]+)\" (good|bad)$");
    private static final List<String> TRACE = new ArrayList<>();
    private static final Map<String, String> EXPECT = new LinkedHashMap<>(), DISPLAY = new LinkedHashMap<>();
    private static JSONObject stock;

    private static void check(boolean ok, String reason) { VerifyAddTextSmall.check(ok, reason); }
    private static void eq(Object actual, Object expected, String where) {
        check(Objects.equals(actual, expected), where + ": expected=" + expected + ", got=" + actual);
    }
    private static List<String> ids(List<RuleAPI> rules) { return rules.stream().map(RuleAPI::getId).toList(); }
    private static List<String> publishers() { return PUBLISHERS.stream().map(s -> PUB + s).toList(); }
    private static String oid(String suffix) { return suffix.equals("Back") ? "defaultBack" : SEL + suffix; }
    private static String row(String id, String field) throws Exception { return stock.getJSONObject(id).getString(field); }
    private static String caption(String cell, String id, boolean ordered) {
        String prefix = (ordered ? "101:" : "") + id + ":";
        check(cell.startsWith(prefix) && cell.length() > prefix.length(), "option oracle " + cell);
        return cell.substring(prefix.length());
    }
    private static String message(String cell, String color) {
        var match = SMALL.matcher(cell);
        check(match.find() && match.group(2).equals(color), "AddTextSmall oracle " + cell);
        String result = match.group(1);
        check(!match.find(), "several AddTextSmall messages " + cell);
        return result;
    }
    private static void loadOracle(Path path, boolean localized) throws Exception {
        var input = new JSONObject(Files.readString(path, StandardCharsets.UTF_8));
        stock = input.getJSONObject("rc9_routes");
        var moves = input.getJSONArray("moves");
        var seen = new TreeSet<String>();
        for (int i = 0; i < moves.length(); i++) {
            var move = moves.getJSONObject(i);
            String id = move.getString("new"), field = move.getString("field");
            check(MOVES.contains(id) && seen.add(id), "unexpected move " + id);
            boolean option = id.startsWith(PUB);
            eq(field, option ? "options" : "script", "move field " + id);
            String en = row(id, field), zh = move.getString("target_translation");
            String selector = option ? oid(id.substring(PUB.length())) : id.endsWith("Gb") ? "bad" : "good";
            String before = option ? caption(en, selector, false) : message(en, selector);
            String after = option ? caption(zh, selector, false) : message(zh, selector);
            check(!before.equals(after) && after.codePoints().anyMatch(cp ->
                    Character.UnicodeScript.of(cp) == Character.UnicodeScript.HAN), "unlocalized move " + id);
            EXPECT.put(id, localized ? after : before);
        }
        eq(seen, MOVES, "oracle move set");
    }
    private static void display(String rowId, String actual) {
        eq(actual, EXPECT.get(rowId), "visible text " + rowId);
        if (DISPLAY.containsKey(rowId)) eq(DISPLAY.get(rowId), actual, "repeated display " + rowId);
        DISPLAY.put(rowId, actual);
    }

    private record Paragraph(String text, Color color, boolean small) {}
    private static final class Scene {
        final Map<String, MemoryAPI> mem = new LinkedHashMap<>();
        final Map<String, String> menu = new LinkedHashMap<>();
        final List<String> winners = new ArrayList<>();
        final List<Paragraph> paragraphs = new ArrayList<>();
        final InteractionDialogAPI dialog;
        int clearCount, fireAllCount;
        boolean small;

        Scene(String name, String id, Boolean dev, String menuState) {
            TRACE.add("scene:" + name);
            for (var scope : List.of("local", "entity", "global", "player", "market", "faction", "personFaction",
                    "person", "target", "sourceMarket")) mem.put(scope, new Memory());
            set("local", "$id", id);
            set("local", "$menuState", menuState);
            if (dev != null) set("global", "$isDevMode", dev);
            var text = VerifyAddTextSmall.proxy(TextPanelAPI.class, (p, m, a) -> {
                switch (m.getName()) {
                    case "setFontSmallInsignia" -> { check(!small, "font nesting"); small = true; TRACE.add("font:small"); }
                    case "setFontInsignia" -> { check(small, "unexpected font reset"); small = false; TRACE.add("font:normal"); }
                    case "addParagraph" -> {
                        check(a.length == 1 || (a.length == 2 && a[1] instanceof Color), "paragraph API " + m);
                        Color color = a.length == 2 ? (Color) a[1] : null;
                        paragraphs.add(new Paragraph((String) a[0], color, small));
                        TRACE.add("paragraph:" + (small ? "small" : "normal") + ":" + color);
                    }
                    default -> throw new AssertionError("unmodeled text API " + m);
                }
                return null;
            });
            var options = VerifyAddTextSmall.proxy(OptionPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "clearOptions" -> { menu.clear(); ++clearCount; TRACE.add("clear"); yield null; }
                case "addOption" -> {
                    String label = (String) a[0], key = (String) a[1];
                    check(!menu.containsKey(key), "duplicate option " + key);
                    boolean generic = key.equals(DUMP) || key.equals(DEV_TOP);
                    if (generic) {
                        check(a.length == 4 && a[3] == null, "generic option shape " + m);
                        eq(a[2], COLORS.get("textGrayColor"), "generic option color " + key);
                    } else {
                        check(a.length == 3 && a[2] == null, "rule option shape " + m);
                    }
                    menu.put(key, label);
                    TRACE.add("add:" + key + (generic ? ":gray" : ""));
                    yield null;
                }
                case "hasOption" -> menu.containsKey(a[0]);
                // Only written by DevMenuOptions; this fixture never enters the generic dev menu.
                case "getSavedOptionList" -> { TRACE.add("save-options:" + menu.keySet()); yield List.copyOf(menu.keySet()); }
                default -> throw new AssertionError("unmodeled option API " + m);
            });
            dialog = VerifyAddTextSmall.proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getTextPanel" -> text;
                case "getOptionPanel" -> options;
                case "getInteractionTarget", "getPlugin" -> null;
                case "setOptionColor" -> {
                    eq(a[0], ENTRY, "gray option id");
                    check(menu.containsKey(a[0]), "color set before option exists");
                    eq(a[1], COLORS.get("textGrayColor"), "entry color");
                    TRACE.add("entry-color:gray");
                    yield null;
                }
                default -> throw new AssertionError("unmodeled dialog API " + m);
            });
            var rules = VerifyAddTextSmall.proxy(RulesAPI.class, (p, m, a) -> {
                check(a[3] == mem, "memory scopes rebound " + m);
                return switch (m.getName()) {
                    case "getBestMatching" -> {
                        String t = (String) a[1];
                        check(t.equals(CLICK) || t.equals(INTERCEPT), "unexpected best trigger " + t);
                        RuleAPI r = best((String) a[0], t, dialog, mem);
                        String hit = r == null ? "none" : r.getId();
                        TRACE.add("best:" + a[0] + ":" + t + ":" + hit);
                        if (t.equals(INTERCEPT)) {
                            check(r == null, "unexpected FireAll intercept " + hit);
                            eq(mem.get("entity").getString("$fireAllTrigger"), PUB, "interceptor entity trigger");
                            check(!mem.get("local").contains("$fireAllTrigger"), "incorrect local trigger");
                        } else {
                            check(r != null && hit.startsWith(PREFIX), "unexpected click winner " + hit);
                            winners.add(hit);
                        }
                        yield r;
                    }
                    case "getAllMatching" -> {
                        eq(a[0], PREFIX + "Options", "submenu caller");
                        eq(a[1], PUB, "FireAll trigger");
                        var matches = Rules.Ò00000((String) a[0], PUB, dialog, mem);
                        eq(ids(matches), publishers(), "actual FireAll publishers/order");
                        ++fireAllCount;
                        TRACE.add("all:" + ids(matches));
                        yield matches;
                    }
                    case "performTokenReplacement" -> {
                        String content = (String) a[1];
                        if (!content.contains("$")) yield content;
                        eq(a[0], PREFIX + "SelEb", "token owner");
                        int count = mem.get("player").getInt("$kantaBluffs");
                        String replaced = content.replace("$player.kantaBluffs", Integer.toString(count));
                        check(!replaced.contains("$") && !replaced.equals(content), "unexpected display token " + content);
                        TRACE.add("display-token:$player.kantaBluffs=" + count);
                        yield replaced;
                    }
                    default -> throw new AssertionError("unmodeled rules API " + m);
                };
            });
            Global.setSector(VerifyAddTextSmall.proxy(SectorAPI.class, (p, m, a) -> {
                check(m.getName().equals("getRules"), "unmodeled sector API " + m);
                return rules;
            }));
        }

        void set(String scope, String key, Object value) { mem.get(scope).set(key, value, 0f); }
        void value(String scope, String key, Object expected) {
            var memory = mem.get(scope);
            eq(memory.contains(key), expected != null, "presence " + scope + ":" + key);
            Object actual = memory.get(key);
            if (expected instanceof Number n) {
                check(actual instanceof Number && ((Number) actual).doubleValue() == n.doubleValue(),
                        "number " + scope + ":" + key + "=" + actual);
            } else if (expected instanceof Boolean b) {
                // RC9 may store a rule literal as a String; getters evaluate it as a flag.
                eq(memory.getBoolean(key), b, scope + ":" + key);
            } else eq(actual, expected, scope + ":" + key);
        }
        void snapshot(String step) {
            List<String> state = new ArrayList<>();
            for (var e : mem.entrySet()) {
                var memory = e.getValue();
                for (String key : new TreeSet<>(memory.getKeys())) {
                    Object v = memory.get(key);
                    check(v instanceof String || v instanceof Boolean || v instanceof Number,
                            "unmodeled memory value " + v);
                    state.add(e.getKey() + ":" + key + "=" + v.getClass().getSimpleName() + ":" + v
                            + "@" + memory.getExpire(key));
                }
            }
            TRACE.add("memory:" + step + ":" + state);
        }
        RuleAPI gate(boolean open) {
            var matching = Rules.Ò00000(null, POPULATE, dialog, mem).stream()
                    .filter(r -> r.getId().startsWith(PREFIX)).toList();
            eq(ids(matching), open ? List.of(PREFIX + "Option") : List.of(), "PopulateOptions gate");
            TRACE.add("gate:" + ids(matching));
            return open ? matching.get(0) : null;
        }
        void click(String id, String... expected) {
            check(menu.containsKey(id), "click not present " + id);
            set("local", "$option", id); // The game dialog normally sets this before FireBest.
            int from = winners.size();
            TRACE.add("click:" + id);
            check(FireBest.fire(null, dialog, mem, CLICK), "click did not dispatch " + id);
            eq(winners.subList(from, winners.size()), List.of(expected), "winner sequence " + id);
            check(!small, "font did not reset " + id);
            snapshot(id);
        }
        void oneParagraph(String expected, Color color, boolean smallFont) {
            eq(paragraphs, List.of(new Paragraph(expected, color, smallFont)), "display callback");
            paragraphs.clear();
        }
        void enter() throws Exception {
            var opening = gate(true);
            eq(opening.getOptions().size(), 1, "entry option count");
            var opt = opening.getOptions().get(0);
            eq(opt.id, ENTRY, "entry option ID");
            eq(opt.order, 101f, "entry order");
            eq(opt.text, caption(row(opening.getId(), "options"), ENTRY, true), "entry caption");
            // Run the native gray-color script for just this matched row; do not run unrelated PopulateOptions.
            menu.put(opt.id, opt.text);
            TRACE.add("entry-option:" + opt.id + ":" + opt.order);
            int events = TRACE.size();
            opening.runScript(dialog, mem);
            eq(TRACE.subList(events, TRACE.size()), List.of("color-key:textGrayColor", "entry-color:gray"), "entry color callback");
            click(ENTRY, PREFIX + "Options"); // Its parsed script invokes actual FireAll, including generic dev options.
            eq(fireAllCount, 1, "submenu FireAll count");
            eq(clearCount, 1, "submenu clear count");
            var expectedIds = new ArrayList<>(PUBLISHERS.stream().map(VerifyKantasDenDev::oid).toList());
            expectedIds.addAll(List.of(DUMP, DEV_TOP));
            eq(new ArrayList<>(menu.keySet()), expectedIds, "actual option IDs/order");
            for (String suffix : PUBLISHERS) {
                String id = PUB + suffix, key = oid(suffix), text = menu.get(key);
                if (MOVES.contains(id)) display(id, text);
                else eq(text, caption(row(id, "options"), key, false), "held caption " + id);
            }
            eq(paragraphs, List.of(), "submenu displayed unexpected paragraph");
            value("entity", "$fireAllTrigger", PUB);
            value("local", "$option", ENTRY);
        }
        void bluff(int count) throws Exception {
            click(SEL + "E", PREFIX + "SelE", PREFIX + "SelEb");
            value("player", "$kantaBluffs", count);
            value("local", "$option", SEL + "Eb");
            oneParagraph(row(PREFIX + "SelEb", "text").replace("$player.kantaBluffs", "" + count), null, false);
        }
        void toggle(boolean gain) {
            String row = PREFIX + (gain ? "SelG" : "SelGb");
            click(SEL + "G", row);
            value("local", "$option", SEL + "G");
            value("player", "$kantaProtection", gain ? true : null);
            eq(paragraphs.size(), 1, "one result for " + row);
            display(row, paragraphs.get(0).text());
            oneParagraph(EXPECT.get(row), COLORS.get(gain ? "textFriendColor" : "textEnemyColor"), true);
        }
    }

    // Reflect the obfuscated concrete best-match return type, avoiding a Java name collision.
    private static java.lang.reflect.Method bestMethod;
    private static RuleAPI best(String caller, String trigger, InteractionDialogAPI dialog,
            Map<String, MemoryAPI> mem) throws Exception {
        return (RuleAPI) bestMethod.invoke(null, caller, trigger, dialog, mem);
    }

    private static void exercise() throws Exception {
        for (boolean id : List.of(true, false)) for (boolean dev : List.of(true, false))
            for (boolean main : List.of(true, false)) {
                new Scene("gates:" + id + ":" + dev + ":" + main,
                        id ? "kantas_den" : "elsewhere", dev, main ? "main" : "other").gate(id && dev && main);
            }
        new Scene("gate-dev-unset", "kantas_den", null, "main").gate(false);
        var s = new Scene("submenu D/E/F/G/G", "kantas_den", true, "main");
        s.set("player", "$kantaBluffs", 2);
        s.enter();
        var menu = new LinkedHashMap<>(s.menu);
        s.click(SEL + "D", PREFIX + "SelD");
        s.value("global", "$murderedCloneLoke", true);
        s.oneParagraph(row(PREFIX + "SelD", "text"), null, false);
        s.bluff(3);
        s.click(SEL + "F", PREFIX + "SelF");
        s.value("player", "$everHadKantaProtection", true);
        s.oneParagraph(row(PREFIX + "SelF", "text"), null, false);
        s.toggle(true);
        s.toggle(false);
        s.value("player", "$everHadKantaProtection", true);
        eq(s.menu, menu, "selection changed submenu");
        eq(s.clearCount, 1, "unexpected menu clear during selection");
        eq(s.fireAllCount, 1, "unexpected FireAll during selection");

        var first = new Scene("submenu E with count absent", "kantas_den", true, "main");
        first.enter();
        first.value("player", "$kantaBluffs", null);
        first.bluff(1);
        eq(first.clearCount, 1, "unexpected nested menu clear");
        eq(first.fireAllCount, 1, "unexpected nested FireAll");
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 5, "usage: VerifyKantasDenDev <stock|baseline|overlay> <core-or-data-root>"
                + " <manifest.json> <out-dir> <expected-starfarer_obf.jar>");
        String mode = args[0];
        check(Set.of("stock", "baseline", "overlay").contains(mode), "bad mode");
        var root = Path.of(args[1]).toRealPath();
        var out = Path.of(args[3]).toRealPath();
        var jar = Path.of(args[4]).toRealPath();
        eq(Path.of(Rules.class.getProtectionDomain().getCodeSource().getLocation().toURI()).toRealPath(),
                jar, "native Rules classpath");
        check(Files.isRegularFile(root.resolve(RULES)), "rules.csv not found under " + root);
        loadOracle(Path.of(args[2]), mode.equals("overlay"));
        VerifyAddTextSmall.bootParser();
        Global.setSettings(VerifyAddTextSmall.proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "isDevMode" -> true;
            case "getBoolean" -> false; // Misc bootstrap (unrelated game settings).
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getColor" -> {
                Color color = COLORS.get(a[0]);
                if (color == null && ((String) a[0]).startsWith("mount")) yield Color.WHITE;
                check(color != null, "unmodeled color " + a[0]);
                TRACE.add("color-key:" + a[0]);
                yield color;
            }
            default -> throw new AssertionError("unmodeled settings API " + m);
        }));
        C.Object().Õ00000(root.toString());
        var loading = Class.forName("com.fs.starfarer.loading.LoadingUtils");
        eq(Path.of(loading.getProtectionDomain().getCodeSource().getLocation().toURI()).toRealPath(),
                jar, "native loader classpath");
        if (!mode.equals("stock")) loading.getDeclaredMethod("fossic$readCampaignRulesText", java.io.InputStream.class, String.class);
        Rules.class.getMethod("o00000", String.class, Class.forName("com.fs.starfarer.loading.ResourceLoaderState"))
                .invoke(null, RULES, null);
        bestMethod = Rules.class.getMethod("o00000", String.class, String.class, InteractionDialogAPI.class, Map.class);
        for (var entry : Map.of(POPULATE, 371, CLICK, 6546, INTERCEPT, 1, PUB, 8).entrySet()) {
            eq(Rules.o00000(entry.getKey()).size(), entry.getValue(), "full RC9 bucket " + entry.getKey());
        }
        exercise();
        eq(DISPLAY.keySet(), MOVES, "all migrated displays must be observed");
        Files.writeString(out.resolve("trace-" + mode + ".json"), new JSONArray(TRACE).toString(2) + "\n", StandardCharsets.UTF_8);
        // Fixed order for portable comparison across processes.
        var rendered = new JSONArray();
        for (String id : new TreeSet<>(DISPLAY.keySet())) rendered.put(new JSONArray(List.of(id, DISPLAY.get(id))));
        Files.writeString(out.resolve("displays-" + mode + ".json"), rendered.toString(2) + "\n", StandardCharsets.UTF_8);
        System.out.println("PASS " + mode + ": " + DISPLAY.size() + " displays; " + TRACE.size() + " control events; " + jar);
    }
}
