import com.fs.starfarer.api.impl.campaign.rulecmd.Wait;
import com.fs.starfarer.api.util.Misc.Token;
import com.fs.starfarer.api.util.RuleException;
import java.util.AbstractList;
import java.util.List;

/** Stop at the first parameter read, before any campaign operation. */
public class VerifyRc8WaitUsage {
    private static final class FirstRead extends RuntimeException {}

    public static void main(String[] args) {
        if (args.length != 2 || !List.of("base", "shadow").contains(args[0])) {
            throw new IllegalArgumentException("Expected mode and complete diagnostic");
        }
        String syntax = "Wait $handle duration $finished $interrupted $inProgress <text>";
        boolean preserved = args[1].endsWith(syntax);
        if (preserved != args[0].equals("base")) throw new AssertionError("Unexpected syntax");
        for (int count = 0; count <= 7; count++) {
            final int size = count;
            List<Token> tokens = new AbstractList<>() {
                @Override public int size() { return size; }
                @Override public Token get(int index) {
                    if (index != 0) throw new AssertionError("Expected handle first");
                    throw new FirstRead();
                }
            };
            try {
                new Wait().execute(null, null, tokens, null);
                throw new AssertionError("Unexpected return for " + count + " arguments");
            } catch (RuleException ex) {
                if (count == 6 || !args[1].equals(ex.getMessage())) throw new AssertionError(ex);
            } catch (FirstRead ex) {
                if (count != 6) throw new AssertionError("Accepted " + count + " arguments");
            }
        }
        System.out.println("PASS Wait " + args[0] + ": counts=8 syntax=" + preserved);
    }
}
