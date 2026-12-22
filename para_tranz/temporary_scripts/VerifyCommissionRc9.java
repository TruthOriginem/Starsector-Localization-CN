import com.fs.starfarer.api.campaign.rules.*;
import com.fs.starfarer.campaign.CampaignEngine;
import com.fs.starfarer.campaign.rules.Memory;
import com.thoughtworks.xstream.converters.reflection.SunUnsafeReflectionProvider;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;

/** Compile with rc9_addtextsmall_batch8/VerifyScript5Batch8Native.java. */
public final class VerifyCommissionRc9 {
    private static final List<String> TRIGGERS = List.of(
            "CMSNTextSuitedPart1", "CMSNTextSuitedPart2", "CMSNTextWelcomePart1");
    private static final List<String> FACTIONS = List.of(
            "independent", "luddic_church", "hegemony", "tritachyon", "persean", "sindrian_diktat");

    private static List<String> probe(Path csv, Path scratch) throws Exception {
        var table = VerifyScript5Batch8Native.loadRulesNative(csv, scratch);
        if (table.byId.size() != 10627 || table.warnings.size() != 502) throw new AssertionError("RC9 table drift");
        var shell = (CampaignEngine) new SunUnsafeReflectionProvider().newInstance(CampaignEngine.class);
        var rules = shell.getRules();
        List<String> result = new ArrayList<>();
        for (String trigger : TRIGGERS) {
            for (String faction : FACTIONS) {
                Map<String, MemoryAPI> memory = new HashMap<>();
                memory.put(MemKeys.LOCAL, new Memory());
                memory.put(MemKeys.FACTION, new Memory());
                memory.get(MemKeys.FACTION).set("$id", faction);
                var best = rules.getBestMatching(null, trigger, null, memory);
                String suffix = switch (faction) {
                    case "independent" -> "default";
                    case "luddic_church" -> "luddic";
                    default -> faction;
                };
                String expected = trigger + "_" + suffix;
                if (best == null || !expected.equals(best.getId())) throw new AssertionError(expected);
                var rule = table.byId.get(expected);
                if (rule.getText().size() != 1 || rule.getText().get(0).isBlank()
                        || !rule.getScriptCopy().isEmpty()) throw new AssertionError(expected);
                if (faction.equals("tritachyon")) result.add(rule.getText().get(0));
            }
        }
        return result;
    }

    public static void main(String[] args) throws Exception {
        Path scratch = Files.createDirectory(Path.of(args[2]));
        VerifyScript5Batch8Native.bootParser();
        var stock = probe(Path.of(args[0]), scratch.resolve("stock"));
        var current = probe(Path.of(args[1]), scratch.resolve("current"));
        if (!stock.equals(current) || !stock.get(0).contains("$hisOrHer eyes")
                || !stock.get(1).contains("friendly ping") || !stock.get(2).contains("contractual service")) {
            throw new AssertionError("Commission revisions changed");
        }
        System.out.println("PASS: 10627 rules; 502 warnings; 3 revised bodies; 18 dispatch checks per table");
    }
}
