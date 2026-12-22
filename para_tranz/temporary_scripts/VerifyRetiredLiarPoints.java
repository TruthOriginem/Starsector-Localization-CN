import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.HashSet;
import java.util.List;

/** Compile with rc9_addtextsmall_batch8/VerifyScript5Batch8Native.java. */
public final class VerifyRetiredLiarPoints {
    private static final String FIRST = "sdPunExCommsSDcomLiarPoint";
    private static final String CALLER = "sdPunExCommsSDcomSubmitLie";
    private static final String DISPATCH = "FireBest SDpunExCommsSDcomLiarPoint";

    public static void main(String[] args) throws Exception {
        Path stock = Path.of(args[0]), layer = Path.of(args[1]);
        Path scratch = Files.createDirectory(Path.of(args[2]));
        VerifyScript5Batch8Native.bootParser();
        var original = VerifyScript5Batch8Native.loadRulesNative(stock, scratch.resolve("stock"));
        var current = VerifyScript5Batch8Native.loadRulesNative(layer, scratch.resolve("current"));
        if (!current.warnings.equals(original.warnings) || original.warnings.size() != 502 ||
                !original.byId.keySet().equals(current.byId.keySet()) || original.byId.size() != 10627) {
            throw new AssertionError("Unexpected rule IDs or warnings");
        }
        for (var table : List.of(original, current)) {
            if (!table.byId.get(CALLER).getScriptCopy().isEmpty() || table.byId.containsKey(FIRST) ||
                    table.byId.containsKey(FIRST + "B")) throw new AssertionError("Retired dialogue active");
        }
        // Byte-preserving fixture: remove exactly three ASCII '#' markers.
        String raw = Files.readString(stock, StandardCharsets.ISO_8859_1);
        for (String marker : List.of("#" + FIRST + ",", "#" + FIRST + "B,", "#" + DISPATCH)) {
            if (raw.indexOf(marker) < 0 || raw.indexOf(marker) != raw.lastIndexOf(marker)) {
                throw new AssertionError("Ambiguous comment: " + marker);
            }
            raw = raw.replace(marker, marker.substring(1));
        }
        Path control = Files.writeString(scratch.resolve("uncommented.csv"), raw,
                StandardCharsets.ISO_8859_1, StandardOpenOption.CREATE_NEW);
        var enabled = VerifyScript5Batch8Native.loadRulesNative(control, scratch.resolve("enabled"));
        var expected = new HashSet<>(original.byId.keySet());
        expected.addAll(List.of(FIRST, FIRST + "B"));
        var calls = enabled.byId.get(CALLER).getScriptCopy();
        if (!expected.equals(enabled.byId.keySet()) || calls.size() != 1 ||
                !VerifyScript5Batch8Native.exprSignature(calls.get(0), false).startsWith("EXPR[raw=" + DISPATCH + "|cmd=")) {
            throw new AssertionError("Positive control did not re-enable the two rules and dispatch");
        }
        for (String id : List.of(FIRST, FIRST + "B")) {
            var rule = enabled.byId.get(id);
            if (rule.getText().size() != 1 || !rule.getText().get(0).contains("venal farce") ||
                    rule.getScriptCopy().size() != 2) {
                throw new AssertionError("Unexpected positive control: " + id);
            }
        }
        System.out.println("PASS: 10627 rules; 502 warnings; 2 retired texts; 1 disabled dispatch; 10629 rules in positive control");
    }
}
