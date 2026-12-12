import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.List;
import java.util.Map;

/** Compile alongside rc9_addtextsmall_batch8/VerifyScript5Batch8Native.java. */
public final class VerifyCommentedRuleScripts {
    private static final Map<String, List<String>> ACTIVE = Map.of(
            "gaATGreturnLokeZalShows2", List.of("Call $global.gaATG_ref zalCommHack"),
            "gaATGkillLokeKantaCheck", List.of("KantaCMD loseProtection"),
            "contactOpenMHOptionText", List.of(),
            "lptPostAccept", List.of());

    public static void main(String[] args) throws Exception {
        Path stock = Path.of(args[0]), layer = Path.of(args[1]);
        Path scratch = Files.createDirectory(Path.of(args[2]));
        VerifyScript5Batch8Native.bootParser();
        var original = VerifyScript5Batch8Native.loadRulesNative(stock, scratch.resolve("stock"));
        var current = VerifyScript5Batch8Native.loadRulesNative(layer, scratch.resolve("current"));
        if (!current.warnings.equals(original.warnings) || original.warnings.size() != 502) {
            throw new AssertionError("Unexpected load warnings");
        }
        // Strip only the five ASCII comment markers, preserving every other input byte.
        String raw = Files.readString(stock, StandardCharsets.ISO_8859_1);
        for (String marker : List.of("#AddText \"\"COMM FEED 0 INTERRUPTED", "#AddText \"\"COMM FEED 1 INTERRUPTED",
                "#AddTextSmall \"\"Kanta's Protection lost", "#SetOptionText mh_open \"\"Inquire about available jobs",
                "#AddTextSmall \"\"Luddic pilgrims boarded")) {
            if (raw.indexOf(marker) < 0 || raw.indexOf(marker) != raw.lastIndexOf(marker)) {
                throw new AssertionError("Ambiguous comment: " + marker);
            }
            raw = raw.replace(marker, marker.substring(1));
        }
        Path control = Files.writeString(scratch.resolve("uncommented.csv"), raw,
                StandardCharsets.ISO_8859_1, StandardOpenOption.CREATE_NEW);
        var enabled = VerifyScript5Batch8Native.loadRulesNative(control, scratch.resolve("enabled"));
        for (var table : List.of(original, current, enabled)) {
            if (table.byId.size() != 10627) throw new AssertionError("Rule count changed");
            for (var entry : ACTIVE.entrySet()) {
                String id = entry.getKey();
                var expressions = table.byId.get(id).getScriptCopy();
                int extra = table == enabled ? (id.equals("gaATGreturnLokeZalShows2") ? 2 : 1) : 0;
                if (expressions.size() != entry.getValue().size() + extra) throw new AssertionError(id);
                for (int i = 0; i < entry.getValue().size(); i++) {
                    String sig = VerifyScript5Batch8Native.exprSignature(expressions.get(i), false);
                    if (!sig.startsWith("EXPR[raw=" + entry.getValue().get(i) + "|cmd=") ||
                            !sig.equals(VerifyScript5Batch8Native.exprSignature(
                                    original.byId.get(id).getScriptCopy().get(i), false))) {
                        throw new AssertionError(id + ": " + sig);
                    }
                }
            }
        }
        System.out.println("PASS: 10627 rules; 502 warnings; 4 scripts; 2 active controls; 5 comments re-enabled only in fixture");
    }
}
