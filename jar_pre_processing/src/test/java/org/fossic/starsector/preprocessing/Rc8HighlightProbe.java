package org.fossic.starsector.preprocessing;

import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.Base64;
import java.util.Collections;
import java.util.Locale;

import static java.nio.charset.StandardCharsets.UTF_8;

/** Opt-in, isolated Windows RC8 matcher probe. No fonts, GL, layout or drawing. */
public final class Rc8HighlightProbe {
    private static final String RENDERER = "com.fs.graphics.A.oo" + "O".repeat(254);
    private final Class<?> type;
    private final Method setText, highlight;
    private final Field text, mask, slots;

    private Rc8HighlightProbe(Path common, String mode) throws Exception {
        ClassLoader loader = ClassLoader.getSystemClassLoader();
        String resource = RENDERER.replace('.', '/') + ".class";
        type = Class.forName(RENDERER, false, loader);
        Path source = Path.of(type.getProtectionDomain().getCodeSource().getLocation().toURI());
        if (!Files.isSameFile(source, common) || Collections.list(loader.getResources(resource)).size() != 1)
            throw new IllegalArgumentException("Ambiguous RC8 renderer: " + source);
        boolean patched = Arrays.stream(type.getDeclaredMethods())
                .anyMatch(m -> m.getName().equals("fossic$normalizeHighlightColors"));
        if (!mode.equals(patched ? "shadow" : "stock"))
            throw new IllegalArgumentException("Unexpected renderer version: " + mode);
        setText = type.getMethod("Object", String.class);
        highlight = type.getMethod("o00000", String[].class);
        text = field("while.super");
        mask = field("null.new");
        slots = field("Oo0000");
    }

    private Field field(String name) throws Exception {
        Field f = type.getDeclaredField(name);
        f.setAccessible(true);
        return f;
    }

    // '.' denotes an unhighlighted UTF-16 unit; a digit is the native slot, not an RGB value.
    private String match(String formatted, String... values) throws Exception {
        Object renderer = type.getConstructor().newInstance();
        setText.invoke(renderer, formatted);
        highlight.invoke(renderer, (Object) values);
        boolean[] hits = (boolean[]) mask.get(renderer);
        int[] indices = (int[]) slots.get(renderer);
        if (!formatted.equals(text.get(renderer)) || hits.length != formatted.length() || hits.length != indices.length)
            throw new IllegalStateException("Renderer text or mask length drift");
        StringBuilder result = new StringBuilder();
        for (int i = 0; i < hits.length; i++) {
            if (hits[i] && (indices[i] < 0 || indices[i] >= values.length))
                throw new IllegalStateException("Invalid slot");
            result.append(hits[i] ? (char) ('0' + indices[i]) : '.');
        }
        return result.toString();
    }

    private void controls() throws Exception {
        if (!match("{10} {10}", "10", "10").equals(".00...11.")
                || !match("10 {10}", "10").equals("00.....")
                || !match("前10后", "10").equals("....")
                || !match("1.0 {1}", "1").equals(".....0.")
                || !match("-5% {同}", null, "", "5%", "同").equals(".00..1."))
            throw new IllegalStateException("RC8 highlight controls failed");
    }

    public static void main(String[] args) throws Exception {
        var probe = new Rc8HighlightProbe(Path.of(args[0]), args[1]);
        probe.controls();
        StringBuilder out = new StringBuilder("RC8\t" + args[1] + "\n");
        for (String line : Files.readAllLines(Path.of(args[2]), UTF_8)) {
            String[] row = line.split("\t", -1);
            String[] fields = Arrays.stream(row).skip(2)
                    .map(s -> new String(Base64.getDecoder().decode(s), UTF_8)).toArray(String[]::new);
            String[] values = Arrays.copyOfRange(fields, 2, fields.length);
            if (values.length < 1 || values.length > 5 || fields[0].replace("%s", "").contains("%")
                    || !String.format(Locale.ROOT, fields[0], (Object[]) values).equals(fields[1]))
                throw new IllegalArgumentException("Unexpected format at " + row[0]);
            out.append(row[0]).append('\t').append(row[1]).append('\t')
                    .append(probe.match(fields[1], values)).append('\n');
        }
        System.out.write(out.toString().getBytes(UTF_8));
    }
}
