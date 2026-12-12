import com.fs.starfarer.api.campaign.rules.*;
import com.fs.starfarer.campaign.CampaignEngine;
import com.fs.starfarer.campaign.rules.Memory;
import com.thoughtworks.xstream.converters.reflection.SunUnsafeReflectionProvider;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;

/** Compile with rc9_addtextsmall_batch8/VerifyScript5Batch8Native.java. */
public final class VerifyImoinuGreeting {
    private static void probe(Path csv, Path scratch) throws Exception {
        var table = VerifyScript5Batch8Native.loadRulesNative(csv, scratch);
        if (table.byId.size() != 10627 || table.warnings.size() != 502) throw new AssertionError("RC9 table drift");
        var rules = ((CampaignEngine) new SunUnsafeReflectionProvider().newInstance(CampaignEngine.class)).getRules();
        Set<String> excluded = Set.of("Default", "DefaultNice", "PostSDRhappy", "PostSDRblowup");
        for (int flags = 0; flags < 128; flags++) {
            Map<String, MemoryAPI> memory = new HashMap<>();
            for (var k : List.of(MemKeys.LOCAL, MemKeys.PLAYER, MemKeys.GLOBAL)) memory.put(k, new Memory());
            var local = memory.get(MemKeys.LOCAL);
            var global = memory.get(MemKeys.GLOBAL);
            var player = memory.get(MemKeys.PLAYER);
            local.set("$contact_printedFirstReturnGreeting", (flags & 1) != 0);
            global.set("$askoniaStandoffCompleted", (flags & 2) != 0);
            global.set("$sdse_achillesDeclared", (flags & 4) != 0);
            global.set("$sindrianDiktatCollapsed", (flags & 8) != 0);
            global.set("$cadenBlowsUpSindria", (flags & 16) != 0);
            player.set("$helpedUmbraARC", (flags & 32) != 0);
            player.set("$sdtu_liedToImoinuAboutAgent", (flags & 64) != 0);
            var best = rules.getBestMatching(null, "ImoinuGreeting", null, memory);
            String name = best.getId().substring("ImoinuGreet".length());
            // Do not require any particular winner when the best score is tied.
            if ((flags & 1) != 0 && excluded.contains(name)) throw new AssertionError(flags + ": " + name);
            if ((flags & 2) != 0 && !name.equals((flags & 32) == 0 ? "PostSDR" : "PostSDRsad")) {
                throw new AssertionError(flags + ": " + name);
            }
            if (flags == 0 && !name.equals("Default")) throw new AssertionError("Missing negative control");
            if (flags == 1 && !name.equals("DefaultAgain")) throw new AssertionError("Missing return greeting");
        }
    }

    public static void main(String[] args) throws Exception {
        Path scratch = Files.createDirectory(Path.of(args[2]));
        VerifyScript5Batch8Native.bootParser();
        probe(Path.of(args[0]), scratch.resolve("stock"));
        probe(Path.of(args[1]), scratch.resolve("current"));
        System.out.println("PASS: 10627 rules; 502 warnings; 128 greeting combinations per table; 4 shadowed after flag");
    }
}
