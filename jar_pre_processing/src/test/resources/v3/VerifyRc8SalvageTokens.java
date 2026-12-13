import com.fs.starfarer.api.campaign.rules.RulesAPI;
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.nio.ByteBuffer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Base64;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import sun.misc.Unsafe;

public final class VerifyRc8SalvageTokens {
    private static RulesAPI createRules() throws Exception {
        // The real rules implementation only needs the engine's generator list here.
        // Allocate its container without running game initialization; replacement remains game code.
        Field field = Unsafe.class.getDeclaredField("theUnsafe");
        field.setAccessible(true);
        Unsafe unsafe = (Unsafe) field.get(null);
        Class<?> engineClass = Class.forName("com.fs.starfarer.campaign.CampaignEngine");
        Object engine = unsafe.allocateInstance(engineClass);
        Class<?> rulesClass = Class.forName("com.fs.starfarer.campaign.CampaignEngine$3");
        Constructor<?> constructor = rulesClass.getDeclaredConstructor(engineClass);
        constructor.setAccessible(true);
        RulesAPI rules = (RulesAPI) constructor.newInstance(engine);
        rules.addTokenReplacementGenerator((rule, entity, memory) -> Map.of(
                "$shortName", "探测船", "$nameInText", "废弃调查船", "$aOrAn", ""));
        return rules;
    }

    private static String decode(String encoded) throws Exception {
        return StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(Base64.getDecoder().decode(encoded))).toString();
    }

    private static void check(RulesAPI rules, String id, String input, String expected) {
        String actual = rules.performTokenReplacement(null, input, null, null);
        if (!expected.equals(actual)) {
            throw new AssertionError(id + ": expected [" + expected + "] but got [" + actual + "]");
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Expected one UTF-8 TSV path");
        }
        RulesAPI rules = createRules();
        check(rules, "control:adjacent", "该$shortName的$nameInText", "该探测船的废弃调查船");
        check(rules, "control:empty-article", "靠近 $aOrAn $nameInText。", "靠近  废弃调查船。");
        check(rules, "control:suffix", "$shortNameSuffix", "探测船Suffix");
        check(rules, "control:case", "$ShortName", "$ShortName");
        Set<String> ids = new HashSet<>();
        int count = 0;
        int patterns = 0;
        try (var reader = Files.newBufferedReader(Path.of(args[0]), StandardCharsets.UTF_8)) {
            String line;
            while ((line = reader.readLine()) != null) {
                int lineNumber = count + patterns + 1;
                String[] fields = line.split("\t", -1);
                if ((fields.length != 3 && fields.length != 4) || fields[0].isEmpty() || !ids.add(fields[0])) {
                    throw new IllegalArgumentException("Invalid or duplicate sample ID at line " + lineNumber);
                }
                try {
                    String text = decode(fields[1]);
                    String expected = decode(fields[2]);
                    if (fields.length == 4) {
                        String pattern = decode(fields[3]);
                        if (!(pattern.equals("located ") || pattern.equals("正"))
                                || !expected.equals(text.replaceFirst(pattern, ""))) {
                            throw new AssertionError(fields[0] + ": unexpected location replacement");
                        }
                        patterns++;
                    } else {
                        check(rules, fields[0], text, expected);
                        count++;
                    }
                } catch (IllegalArgumentException | java.nio.charset.CharacterCodingException ex) {
                    throw new IllegalArgumentException("Invalid encoded text at line " + lineNumber, ex);
                }
            }
        }
        System.out.println("PASS RC8 tokens: samples=" + count + " controls=4 patterns=" + patterns);
    }
}
