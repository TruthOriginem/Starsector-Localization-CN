import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.campaign.rules.Memory;
import com.fs.starfarer.campaign.rules.Rules;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

/** Exercise native dispatch, display and flag assignment; stop before creating a campaign mission. */
public final class VerifyDhoArray {
    static final String BASE = "gaDHOjustFoundArray5";
    static final String CHOICE = "gaDHO_justFoundArray5";
    static final String FLAG = "$gaDHO_foundArrayFirst";

    static void eq(Object actual, Object expected) {
        if (!Objects.equals(actual, expected)) throw new AssertionError(actual + " != " + expected);
    }

    static List<String> exercise(Map<String, RuleAPI> rows, boolean translated) throws Exception {
        var best = Rules.class.getMethod("o00000", String.class, String.class, InteractionDialogAPI.class, Map.class);
        var output = new ArrayList<String>();
        var panel = VerifyAddTextSmall.proxy(TextPanelAPI.class, (p,m,a) -> {
            if (m.getName().equals("addParagraph")) output.add((String)a[0]);
            else if (!m.getName().startsWith("setFont")) throw new AssertionError(m);
            return null;
        });
        var dialog = VerifyAddTextSmall.proxy(InteractionDialogAPI.class, (p,m,a) -> switch(m.getName()) {
            case "getTextPanel" -> panel;
            case "getInteractionTarget" -> null;
            default -> throw new AssertionError(m);
        });
        var rules = VerifyAddTextSmall.proxy(RulesAPI.class, (p,m,a) -> {
            if (!m.getName().equals("performTokenReplacement")) throw new AssertionError(m);
            return a[1];
        });
        Global.setSector(VerifyAddTextSmall.proxy(SectorAPI.class, (p,m,a) -> {
            if (!m.getName().equals("getRules")) throw new AssertionError(m);
            return rules;
        }));
        eq(rows.get("gaDHOjustFoundArray4").getOptions().stream().map(o -> o.id).toList(), List.of(CHOICE));
        var signatures = new ArrayList<String>();
        for (String id : List.of(BASE, BASE+"alt", BASE+"alt2")) {
            var r = rows.get(id);
            var expr = r.getScriptCopy();
            eq(expr.size(), 3);
            for (int i = 0; i < 3; i++) {
                String sig = VerifyScript5Batch8Native.exprSignature(expr.get(i), i == 0);
                if (i == 0) eq(sig.contains(".AddTextSmall|"), true);
                if (i == 2) eq(sig.contains("raw=BeginMission gaDHO|"), true);
                signatures.add(sig);
            }
            if (!id.equals(BASE)) {
                eq(r.getText().size(), 1);
                signatures.add(r.getText().get(0));
                for (var opt : r.getOptions()) signatures.add(opt.order+":"+opt.id+":"+opt.text);
            }
        }
        for (int flags = 0; flags < 5; flags++) {
            var mem = new HashMap<String, MemoryAPI>();
            for (String scope : List.of("local", "global", "player", "entity", "market", "person", "faction", "personFaction"))
                mem.put(scope, new Memory());
            mem.get("local").set("$option", flags == 4 ? "invalidArrayChoice" : CHOICE, 0);
            if ((flags & 1) != 0) mem.get("global").set("$gaDHO_rejectedOffer", true, 0);
            if ((flags & 2) != 0) mem.get("global").set("$gaDHO_declinedTwice2", true, 0);
            var hit = (RuleAPI)best.invoke(null, null, "DialogOptionSelected", dialog, mem);
            if (flags == 4) { eq(hit, null); continue; }
            eq(hit.getId(), BASE + (flags >= 2 ? "alt2" : flags == 1 ? "alt" : ""));
            var options = hit.getOptions().stream().map(o -> o.id).toList();
            String abyss = "gaDHO_justFoundArrayEndAbyss", elek = "gaDHO_justFoundArrayEndElek";
            eq(options, flags >= 2 ? List.of(abyss) : flags == 1 ? List.of(abyss, elek) : List.of(elek, abyss));
            output.clear();
            var script = hit.getScriptCopy();
            script.get(0).execute(hit.getId(), dialog, mem);
            eq(output, List.of(translated ? "获得深渊中某颗流浪行星的坐标" : "Acquired coordinates for rogue planet in the Abyss"));
            eq(mem.get("global").contains(FLAG), false);
            script.get(1).execute(hit.getId(), dialog, mem);
            eq(mem.get("global").getBoolean(FLAG), true);
        }
        return signatures;
    }

    public static void main(String[] args) throws Exception {
        VerifyScript5Batch8Native.bootParser();
        List<String> baseline = null, warnings = null;
        for (int i = 0; i < 3; i++) {
            var loaded = VerifyScript5Batch8Native.loadRulesNative(Path.of(args[i]), Path.of(args[3], "root" + i));
            eq(loaded.byId.size(), 10627);
            var signatures = exercise(loaded.byId, i == 2);
            if (i == 0) { baseline = signatures; warnings = loaded.warnings; }
            eq(signatures, baseline);
            eq(loaded.warnings, warnings);
        }
        System.out.println("PASS DHO: rules=10627, scripts=3, expressions=9, routes=5, warnings=" + warnings.size());
    }
}
