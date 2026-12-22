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

/** Opt-in, isolated Windows RC8 matcher and optional layout probe. No GL or drawing. */
public final class Rc8HighlightProbe {
    private static final String RENDERER = "com.fs.graphics.A.oo" + "O".repeat(254);
    private final Class<?> type;
    private final Method setText, highlight;
    private final Field text, mask, slots;

    private Rc8HighlightProbe(Path common, String mode) throws Exception {
        ClassLoader loader = ClassLoader.getSystemClassLoader();
        type = fromCommon(RENDERER, common, loader);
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

    private static Class<?> fromCommon(String name, Path common, ClassLoader loader) throws Exception {
        Class<?> cls = Class.forName(name, false, loader);
        String resource = name.replace('.', '/') + ".class";
        Path source = Path.of(cls.getProtectionDomain().getCodeSource().getLocation().toURI());
        if (!Files.isSameFile(source, common) || Collections.list(loader.getResources(resource)).size() != 1)
            throw new IllegalArgumentException("Ambiguous RC8 class: " + name);
        return cls;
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
        return readMask(renderer, formatted, values);
    }

    private String readMask(Object renderer, String formatted, String[] values) throws Exception {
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
                || !match("前{多\n词}后", "多 词").equals("..000..")
                || !match("前{多\n词}后", "多词").equals(".......")
                || !match("前{多 \n词}后", "多 词").equals("........")
                || !match("1.0 {1}", "1").equals(".....0.")
                || !match("-5% {同}", null, "", "5%", "同").equals(".00..1."))
            throw new IllegalStateException("RC8 highlight controls failed");
    }

    private final class Layout {
        private final Method wrap, measure, glyph;
        private final Object font;

        Layout(Path common, Path file) throws Exception {
            checkRetry("{多词} {多词}", "{多词} {多\n词}", true, "多词", "多词");
            checkRetry("{多 词}", "{多 \n词}", true, "多 词");
            checkRetry("{1} {10}", "{1} {1\n0}", true, "", "1", "10");
            // The newly spaced phrase would hit an earlier, unrelated literal.
            checkRetry("{多 词} {多词}", "{多 词} {多\n词}", false, "多词");
            ClassLoader loader = type.getClassLoader();
            Class<?> paths = fromCommon("com.fs.util.C", common, loader);
            Class<?> textures = fromCommon("com.fs.graphics.oOoO", common, loader);
            Class<?> parser = fromCommon("com.fs.graphics.A.D", common, loader);
            Class<?> metrics = fromCommon("com.fs.graphics.A.F", common, loader);
            // RC8's own headless texture mode. The native parser reads the .fnt, not a bitmap.
            textures.getMethod("super", boolean.class).invoke(null, true);
            Object fs = paths.getMethod("Ó00000").invoke(null);
            paths.getMethod("class", String.class).invoke(fs, file.getParent().getParent().toString());
            String resource = file.getParent().getFileName() + "/" + file.getFileName();
            parser.getMethod("super", String.class, String.class).invoke(null, resource, resource);
            font = parser.getMethod("Ò00000", String.class).invoke(null, resource);
            glyph = metrics.getMethod("oO0000", int.class);
            type.getField("ÔÓ0000").setBoolean(null, true);
            wrap = type.getMethod("return", float.class, float.class);
            measure = type.getMethod("Õ00000", String.class);
            Object control = render("舰队已经完成任务，请立即返回基地领取 {补给品}，然后向指挥官报告所有行动结果。", 200);
            String wrapped = (String) text.get(control);
            int start = wrapped.indexOf("补给品");
            if (start < 0 || !wrapped.substring(0, start).contains("\n")
                    || width(control, "中{文}") != width(control, "中文")
                    || width(control, "中 文") <= width(control, "中文")
                    || !readMask(control, wrapped, new String[]{"补给品"}).equals(
                            ".".repeat(start) + "000" + ".".repeat(wrapped.length() - start - 3)))
                throw new IllegalStateException("RC8 layout controls failed");
        }

        private void checkRetry(String original, String wrapped, boolean accept, String... values) throws Exception {
            var plan = Rc8WrapRecovery.plan(original, match(original, values), wrapped, match(wrapped, values), values);
            if (plan == null || match(wrapped, plan.arguments()).equals(plan.expected()) != accept)
                throw new IllegalStateException("Unexpected RC8 retry control: " + original);
        }

        private Object render(String formatted, int limit) throws Exception {
            Object renderer = type.getConstructor(font.getClass()).newInstance(font);
            setText.invoke(renderer, formatted);
            // Label.autoSizeToWidth runs before StandardTooltipV2Expandable applies highlights.
            wrap.invoke(renderer, (float) limit, 1_000_000f);
            return renderer;
        }

        private float width(Object renderer, String line) throws Exception {
            return (float) measure.invoke(renderer, line);
        }

        void record(StringBuilder out, String[] row, String formatted, String[] values) throws Exception {
            String before = match(formatted, values);
            StringBuilder missing = new StringBuilder();
            for (int ch : formatted.chars().distinct().sorted().toArray()) {
                if (ch != '\n' && glyph.invoke(font, ch) == null) missing.append((char) ch);
            }
            for (int limit : new int[]{200, 300, 400}) {
                Object renderer = render(formatted, limit);
                String wrapped = (String) text.get(renderer);
                String baseline = readMask(renderer, wrapped, values);
                String observed = "";
                String outcome = "unchanged";
                var plan = Rc8WrapRecovery.plan(formatted, before, wrapped, baseline, values);
                Object trial = null;
                if (plan != null) {
                    // A second native match resets both arrays. Keep the baseline instance intact.
                    trial = render(formatted, limit);
                    observed = readMask(trial, wrapped, plan.arguments());
                    outcome = observed.equals(plan.expected()) ? "recovered" : "rejected";
                }
                float max = 0;
                for (String line : wrapped.split("\n", -1)) {
                    float measured = width(renderer, line);
                    if (trial != null && width(trial, line) != measured)
                        throw new IllegalStateException("Retry changed line width");
                    max = Math.max(max, measured);
                }
                out.append(row[0]).append('\t').append(row[1]).append('\t').append(limit).append('\t')
                        .append(Base64.getEncoder().encodeToString(wrapped.getBytes(UTF_8))).append('\t')
                        .append(baseline).append('\t').append(max).append('\t')
                        .append(Base64.getEncoder().encodeToString(missing.toString().getBytes(UTF_8))).append('\t')
                        .append(outcome).append('\t').append(observed).append('\n');
            }
        }
    }

    public static void main(String[] args) throws Exception {
        var stdout = System.out;
        System.setOut(System.err); // RC8 logs texture registration to stdout.
        var probe = new Rc8HighlightProbe(Path.of(args[0]), args[1]);
        probe.controls();
        Layout layout = args.length == 4 ? probe.new Layout(Path.of(args[0]), Path.of(args[3])) : null;
        StringBuilder out = new StringBuilder("RC8\t" + args[1] + (layout == null ? "\n" : "\tlayout\n"));
        for (String line : Files.readAllLines(Path.of(args[2]), UTF_8)) {
            String[] row = line.split("\t", -1);
            String[] fields = Arrays.stream(row).skip(2)
                    .map(s -> new String(Base64.getDecoder().decode(s), UTF_8)).toArray(String[]::new);
            String[] values = Arrays.copyOfRange(fields, 2, fields.length);
            if (values.length < 1 || values.length > 5 || fields[0].replace("%s", "").contains("%")
                    || !String.format(Locale.ROOT, fields[0], (Object[]) values).equals(fields[1]))
                throw new IllegalArgumentException("Unexpected format at " + row[0]);
            if (layout == null) {
                out.append(row[0]).append('\t').append(row[1]).append('\t')
                        .append(probe.match(fields[1], values)).append('\n');
            } else {
                layout.record(out, row, fields[1], values);
            }
        }
        stdout.write(out.toString().getBytes(UTF_8));
        stdout.flush();
    }
}
