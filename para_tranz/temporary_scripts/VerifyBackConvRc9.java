import com.fs.starfarer.api.campaign.rules.*;
import com.fs.starfarer.campaign.CampaignEngine;
import com.fs.starfarer.campaign.rules.Memory;
import com.thoughtworks.xstream.converters.reflection.SunUnsafeReflectionProvider;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;

/** Compile with rc9_addtextsmall_batch8/VerifyScript5Batch8Native.java. */
public final class VerifyBackConvRc9 {
    private static final String BASE = "defaultBackConv";
    private static final String ARROYO = "RayanArroyoDefaultBack";
    private static final String[] SUFFIX = {"", "Aristo", "Spacer", "Soldier", "Scientist",
            "Business", "Official", "Villain", "Faithful", "Pather"};
    private static final int[] SIZES = {3, 6, 2, 3, 3, 4, 3, 4, 2, 2};

    private static void check(RulesAPI rules, String id, String voice, String option, String expected) {
        Map<String, MemoryAPI> memory = new HashMap<>();
        for (String key : List.of(MemKeys.LOCAL, MemKeys.PLAYER, MemKeys.ENTITY, MemKeys.GLOBAL, MemKeys.MARKET)) {
            memory.put(key, new Memory());
        }
        var local = memory.get(MemKeys.LOCAL);
        local.set("$id", id);
        local.set("$voice", voice);
        local.set("$option", option);
        var best = rules.getBestMatching(null, "DialogOptionSelected", null, memory);
        if (!Objects.equals(best == null ? null : best.getId(), expected)) {
            throw new AssertionError(id + ":" + voice + ":" + option + " -> " + (best == null ? null : best.getId()));
        }
    }

    private static Map<String, List<String>> probe(Path csv, Path scratch) throws Exception {
        var table = VerifyScript5Batch8Native.loadRulesNative(csv, scratch);
        if (table.byId.size() != 10627 || table.warnings.size() != 502) throw new AssertionError("RC9 table drift");
        var shell = (CampaignEngine) new SunUnsafeReflectionProvider().newInstance(CampaignEngine.class);
        var rules = shell.getRules();
        Map<String, List<String>> result = new LinkedHashMap<>();
        for (int i = 0; i < SUFFIX.length; i++) {
            String voice = i == 0 ? "fallback" : SUFFIX[i].toLowerCase(Locale.ROOT);
            String rid = BASE + SUFFIX[i];
            check(rules, "other", voice, BASE, rid);
            check(rules, "arroyo", voice, BASE, ARROYO);
            check(rules, "other", voice, "invalid_back_option", null);
            var texts = table.byId.get(rid).getText();
            if (texts.size() != SIZES[i]) throw new AssertionError(rid + ": " + texts);
            result.put(rid, List.copyOf(texts));
        }
        result.put(ARROYO, List.copyOf(table.byId.get(ARROYO).getText()));
        if (result.get(ARROYO).size() != 5) throw new AssertionError(ARROYO);
        for (String rid : result.keySet()) {
            var script = table.byId.get(rid).getScriptCopy();
            if (script.size() != 1 || !VerifyScript5Batch8Native.exprSignature(script.get(0), false)
                    .startsWith("EXPR[raw=FireAll PopulateOptions|cmd=")) throw new AssertionError(rid);
        }
        return result;
    }

    public static void main(String[] args) throws Exception {
        Path scratch = Files.createDirectory(Path.of(args[2]));
        VerifyScript5Batch8Native.bootParser();
        var stock = probe(Path.of(args[0]), scratch.resolve("stock"));
        var current = probe(Path.of(args[1]), scratch.resolve("current"));
        if (!stock.equals(current)) throw new AssertionError("Changed display alternatives");
        System.out.println("PASS: 10627 rules; 502 warnings; 11 replies; 37 alternatives; 30 dispatch checks per table");
    }
}
