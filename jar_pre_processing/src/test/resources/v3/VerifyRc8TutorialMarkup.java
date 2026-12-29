import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.nio.ByteBuffer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Base64;
import java.util.HashSet;
import java.util.Set;
import sun.misc.Unsafe;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.commons.ClassRemapper;
import org.objectweb.asm.commons.Remapper;

/** Exercises RC8's real text renderer parser without initializing fonts or a graphics context. */
public final class VerifyRc8TutorialMarkup {
    // RC8 uses dots in member names, which Java 17 rejects. Remap them in memory only.
    private static final class GameLoader extends ClassLoader {
        GameLoader() { super(VerifyRc8TutorialMarkup.class.getClassLoader()); }
        @Override protected Class<?> loadClass(String name, boolean resolve) throws ClassNotFoundException {
            synchronized (getClassLoadingLock(name)) {
                Class<?> c = findLoadedClass(name);
                if (c == null && name.startsWith("com.fs.")) {
                    String resource = name.replace('.', '/') + ".class";
                    try (var in = getParent().getResourceAsStream(resource)) {
                        if (in != null) {
                            ClassReader reader = new ClassReader(in);
                            ClassWriter writer = new ClassWriter(0);
                            reader.accept(new ClassRemapper(writer, new Remapper() {
                                @Override public String mapFieldName(String owner, String n, String desc) {
                                    return n.replace('.', '$');
                                }
                                @Override public String mapMethodName(String owner, String n, String desc) {
                                    return n.replace('.', '$');
                                }
                            }), 0);
                            byte[] bytes = writer.toByteArray();
                            c = defineClass(name, bytes, 0, bytes.length);
                        }
                    } catch (java.io.IOException e) { throw new ClassNotFoundException(name, e); }
                }
                if (c == null) c = super.loadClass(name, false);
                if (resolve) resolveClass(c);
                return c;
            }
        }
    }

    private static final class Parser {
        final Unsafe unsafe;
        final Class<?> type;
        final Method parse;
        final Field text, start, end;

        Parser() throws Exception {
            Field singleton = Unsafe.class.getDeclaredField("theUnsafe");
            singleton.setAccessible(true);
            unsafe = (Unsafe) singleton.get(null);
            type = Class.forName("com.fs.graphics.A.oo" + "O".repeat(254), true, new GameLoader());
            parse = type.getMethod("o00000", String.class, boolean.class);
            text = field("OÒ0000");
            start = field("interface$new");
            end = field("interface$super");
        }

        Field field(String name) throws Exception {
            Field f = type.getDeclaredField(name);
            f.setAccessible(true);
            return f;
        }

        void check(String id, String input, String expectedText, String expectedHighlight) throws Exception {
            Object renderer = unsafe.allocateInstance(type);
            // Match the constructor's initial selection; null font takes the game's fallback metric path.
            start.setInt(renderer, -1);
            end.setInt(renderer, -1);
            parse.invoke(renderer, input, true);
            String actual = (String) text.get(renderer);
            int from = start.getInt(renderer), to = end.getInt(renderer);
            if (!expectedText.equals(actual)) {
                throw new AssertionError(id + ": unexpected parsed text: [" + actual + "]");
            }
            String highlight;
            if (from == -1 && to == -1) {
                highlight = "";
            } else if (from >= 0 && from <= to && to <= actual.length()) {
                highlight = actual.substring(from, to);
            } else {
                throw new AssertionError(id + ": invalid highlight range " + from + "," + to);
            }
            if (from != input.indexOf("<highlight>") || !expectedHighlight.equals(highlight)) {
                throw new AssertionError(id + ": expected highlight [" + expectedHighlight + "] but got [" + highlight + "]");
            }
        }
    }

    private static String decode(String value) throws Exception {
        return StandardCharsets.UTF_8.newDecoder().onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(Base64.getDecoder().decode(value))).toString();
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) throw new IllegalArgumentException("Expected one UTF-8 TSV path");
        Parser parser = new Parser();
        parser.check("control:plain", "甲乙", "甲乙", "");
        parser.check("control:pair", "甲<highlight>乙</highlight>丙", "甲乙丙", "乙");
        parser.check("control:multiple", "a<highlight>b</highlight>c<highlight>d</highlight>e", "abcde", "b");
        Set<String> ids = new HashSet<>();
        int count = 0;
        try (var reader = Files.newBufferedReader(Path.of(args[0]), StandardCharsets.UTF_8)) {
            for (String line; (line = reader.readLine()) != null;) {
                int lineNumber = count + 1;
                String[] fields = line.split("\t", -1);
                if (fields.length < 4 || fields[0].isEmpty() || !ids.add(fields[0])) {
                    throw new IllegalArgumentException("Invalid or duplicate sample ID at line " + lineNumber);
                }
                try {
                    String input = decode(fields[1]);
                    Object[] keys = new Object[fields.length - 4];
                    for (int i = 0; i < keys.length; i++) {
                        String key = decode(fields[4 + i]);
                        keys[i] = key.isEmpty() ? null : key;
                    }
                    if (keys.length != 0) input = String.format(java.util.Locale.ROOT, input, keys);
                    parser.check(fields[0], input, decode(fields[2]), decode(fields[3]));
                } catch (IllegalArgumentException | java.nio.charset.CharacterCodingException ex) {
                    throw new IllegalArgumentException("Invalid encoded text at line " + lineNumber, ex);
                }
                count++;
            }
        }
        if (count == 0) throw new IllegalArgumentException("No samples");
        System.out.println("PASS RC8 markup: samples=" + count);
    }
}
