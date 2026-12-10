import java.awt.image.BufferedImage;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;
import java.util.zip.CRC32;
import java.util.zip.ZipFile;
import java.util.zip.ZipInputStream;
import javax.imageio.ImageIO;

import static java.nio.charset.StandardCharsets.ISO_8859_1;
import static java.nio.charset.StandardCharsets.UTF_8;

/** Build one new, standalone Windows RC9 TEMP overlay from a reviewed Git tree. JDK 17+. */
public final class MigrateStaticFontsRc9 {
    private static final String CORE = "starsector/starsector-core/";
    private static final String FONTS = "graphics/fonts/";
    private static final String VERSION = "0.98.5a-RC9";
    private static final String ORBITRON = "orbitron12condensed";
    private static final String NORMAL_ORBITRON = "orbitron12.fnt";
    private static final int MAX_FNT = 2 * 1024 * 1024;
    private static final int MAX_PNG = 16 * 1024 * 1024;
    private static final Pattern FIELD = Pattern.compile("([A-Za-z][A-Za-z0-9]*)=(?:\"([^\"]*)\"|([^\\s\"]+))");
    private static final Pattern PAGE_NAME = Pattern.compile("[A-Za-z0-9_-]+\\.png");
    private static final byte[] PNG_SIGNATURE = {(byte) 137, 80, 78, 71, 13, 10, 26, 10};

    private static final Map<String, String> DONORS = Map.of(
            "lanting", "45c0cedee773748fae73f79a1c422a2df6f9a930",
            "simsong", "f388fc6992df92f24de3e9f2f750ae4e267f6ddf",
            "zongyi", "023e8222bed8c11a4a89c087cdf23a42bbeaacfc");

    record Asset(String name, String stockPage) {
        Asset(String name) { this(name, name + "_0.png"); }
        String fnt() { return name + ".fnt"; }
        String donorPage() { return name + "_0.png"; }
    }

    // Deliberately exclude victor10: the vanilla victor10-1.fnt still uses its atlas.
    static final List<Asset> ASSETS = List.of(
            new Asset("insignia15LTaa"), new Asset("insignia21LTaa"), new Asset("insignia25LTaa"),
            new Asset(ORBITRON, "orbitron12_0.png"), new Asset("orbitron20aa"), new Asset("orbitron20aabold"),
            new Asset("orbitron24aa"), new Asset("orbitron24aabold"), new Asset("victor14"), new Asset("victor16"));

    @FunctionalInterface
    interface ReadFont { byte[] get(String file) throws IOException; }

    record Pair(String page, int width, int height, int glyphs, long clear, long partial, long opaque) {}
    record Plan(Map<String, byte[]> files, List<String> ledger) {}

    private static void require(boolean ok, String problem) {
        if (!ok) throw new IllegalArgumentException(problem);
    }

    private static byte[] readBounded(InputStream in, int cap, String label) throws IOException {
        byte[] bytes = in.readNBytes(cap + 1);
        require(bytes.length <= cap, "input too large: " + label);
        return bytes;
    }

    private static Map<String, String> fields(String raw, String kind, String label) {
        var m = FIELD.matcher(raw);
        var fields = new LinkedHashMap<String, String>();
        int offset = kind.length();
        require(raw.startsWith(kind + " ") || raw.startsWith(kind + "\t"), label + ": expected " + kind);
        while (m.find()) {
            require(offset < m.start() && raw.substring(offset, m.start()).isBlank(), label + ": malformed " + kind);
            require(fields.putIfAbsent(m.group(1), m.group(2) != null ? m.group(2) : m.group(3)) == null,
                    label + ": duplicate " + m.group(1));
            offset = m.end();
        }
        require(!fields.isEmpty() && raw.substring(offset).isBlank(), label + ": malformed " + kind);
        return fields;
    }

    private static int number(Map<String, String> fields, String name, String label) {
        try {
            return Integer.parseInt(fields.get(name));
        } catch (NumberFormatException exc) {
            throw new IllegalArgumentException(label + ": invalid integer " + name, exc);
        }
    }

    private static List<String> lines(byte[] bytes) throws IOException {
        return UTF_8.newDecoder().decode(ByteBuffer.wrap(bytes)).toString().lines()
                .map(String::strip).filter(s -> !s.isEmpty()).toList();
    }

    private static String pageFile(Map<String, String> page, String label) {
        String name = page.getOrDefault("file", "");
        require(PAGE_NAME.matcher(name).matches(), label + ": unsafe or missing page file: " + name);
        return name;
    }

    private static BufferedImage png(byte[] bytes, int w, int h, String label) throws IOException {
        require(w > 0 && h > 0 && w <= 2048 && h <= 2048, label + ": unreviewed dimensions");
        require(bytes.length >= 33 && Arrays.equals(PNG_SIGNATURE, Arrays.copyOf(bytes, 8)), label + ": not a PNG");
        var header = ByteBuffer.wrap(bytes);
        require(header.getInt(8) == 13 && header.getInt(12) == 0x49484452
                && header.getInt(16) == w && header.getInt(20) == h
                && bytes[24] == 8 && bytes[25] == 6, label + ": PNG must be matching 8-bit RGBA");
        var crc = new CRC32();
        boolean ended = false;
        for (int offset = 8; offset < bytes.length;) {
            require(bytes.length - offset >= 12, label + ": truncated PNG chunk");
            int size = header.getInt(offset);
            require(size >= 0 && size <= bytes.length - offset - 12, label + ": invalid PNG chunk length");
            crc.reset();
            crc.update(bytes, offset + 4, size + 4);
            require(crc.getValue() == Integer.toUnsignedLong(header.getInt(offset + 8 + size)),
                    label + ": PNG chunk CRC mismatch");
            int type = header.getInt(offset + 4);
            offset += 12 + size;
            if (type == 0x49454E44) { // IEND
                require(size == 0 && offset == bytes.length, label + ": invalid PNG end");
                ended = true;
                break;
            }
        }
        require(ended, label + ": missing PNG end");
        var reader = ImageIO.getImageReadersByFormatName("PNG").next();
        try (var input = new ByteArrayInputStream(bytes);
             var memory = new javax.imageio.stream.MemoryCacheImageInputStream(input)) {
            reader.setInput(memory, true, true);
            BufferedImage image = reader.read(0);
            require(image.getWidth() == w && image.getHeight() == h && image.getColorModel().hasAlpha(),
                    label + ": ImageIO did not decode matching RGBA");
            return image;
        } finally {
            reader.dispose();
        }
    }

    static Pair validate(byte[] desc, byte[] atlas, String expectedPage, String label) throws IOException {
        List<String> rows = lines(desc);
        require(rows.size() >= 5, label + ": incomplete FNT");
        fields(rows.get(0), "info", label);
        var common = fields(rows.get(1), "common", label);
        int width = number(common, "scaleW", label), height = number(common, "scaleH", label);
        require(number(common, "pages", label) == 1 && number(common, "packed", label) == 0
                && number(common, "lineHeight", label) > 0 && number(common, "base", label) > 0,
                label + ": expected single unpacked font page and positive line metrics");
        var page = fields(rows.get(2), "page", label);
        String filename = pageFile(page, label);
        require(number(page, "id", label) == 0 && filename.equals(expectedPage),
                label + ": page must be id=0 file=" + expectedPage + " (found " + filename + ")");
        int count = number(fields(rows.get(3), "chars", label), "count", label);
        require(count > 0 && count <= rows.size() - 4, label + ": invalid chars count");
        var ids = new HashSet<Integer>();
        for (int i = 4; i < 4 + count; i++) {
            var glyph = fields(rows.get(i), "char", label);
            int cp = number(glyph, "id", label);
            int x = number(glyph, "x", label), y = number(glyph, "y", label);
            int w = number(glyph, "width", label), h = number(glyph, "height", label);
            require(Character.isValidCodePoint(cp) && !(cp >= 0xD800 && cp <= 0xDFFF) && ids.add(cp),
                    label + ": invalid or duplicate glyph " + cp);
            require(number(glyph, "page", label) == 0 && x >= 0 && y >= 0 && w >= 0 && h >= 0
                    && (long) x + w <= width && (long) y + h <= height, label + ": glyph out of bounds: " + cp);
            for (String metric : List.of("xoffset", "yoffset", "xadvance", "chnl")) number(glyph, metric, label);
        }
        int next = 4 + count;
        if (next < rows.size()) {
            int kerns = number(fields(rows.get(next++), "kernings", label), "count", label);
            require(kerns == rows.size() - next, label + ": invalid kernings count");
            var seen = new HashSet<Long>();
            for (int i = next; i < rows.size(); i++) {
                var k = fields(rows.get(i), "kerning", label);
                int a = number(k, "first", label), b = number(k, "second", label);
                require(ids.contains(a) && ids.contains(b) && seen.add(((long) a << 32) | b),
                        label + ": invalid or duplicate kerning pair");
                number(k, "amount", label);
            }
        }
        BufferedImage image = png(atlas, width, height, label);
        long clear = 0, partial = 0, opaque = 0;
        int[] pixels = new int[width];
        for (int y = 0; y < height; y++) {
            image.getRGB(0, y, width, 1, pixels, 0, width);
            for (int argb : pixels) {
                int a = argb >>> 24;
                if (a == 0) clear++;
                else if (a == 255) opaque++;
                else partial++;
            }
        }
        require(clear > 0 && partial + opaque > 0, label + ": expected transparent background and visible pixels");
        return new Pair(filename, width, height, count, clear, partial, opaque);
    }

    private static String lower(String s) { return s.toLowerCase(Locale.ROOT); }

    static Plan plan(Map<String, byte[]> stock, ReadFont donor, String variant, String revision) throws IOException {
        var names = new HashSet<String>();
        var owners = new HashMap<String, Set<String>>();
        for (var file : stock.entrySet()) {
            String key = file.getKey();
            require(names.add(lower(key)), "case-folded RC9 font filename collision: " + key);
            if (!lower(key).endsWith(".fnt")) continue;
            for (String row : lines(file.getValue())) {
                if (!row.equals("page") && !row.startsWith("page ") && !row.startsWith("page\t")) continue;
                var p = fields(row, "page", key);
                owners.computeIfAbsent(lower(pageFile(p, key)), ignored -> new HashSet<>()).add(key);
            }
        }
        var files = new LinkedHashMap<String, byte[]>();
        var ledger = new ArrayList<String>();
        ledger.add("variant\tdonor_commit\tdescriptor\tstock_page\toverlay_page\twidth\theight\tglyphs"
                + "\talpha_zero\talpha_partial\talpha_full");
        for (Asset asset : ASSETS) {
            String fnt = asset.fnt(), original = asset.stockPage(), translated = asset.donorPage();
            require(stock.containsKey(fnt) && stock.containsKey(original), "missing exact RC9 assets: " + fnt + "/" + original);
            Set<String> found = owners.getOrDefault(lower(original), Set.of());
            if (asset.name().equals(ORBITRON)) {
                require(found.equals(Set.of(fnt, NORMAL_ORBITRON)), "unexpected RC9 Orbitron shared-page owners: " + found);
                require(!names.contains(lower(translated)) && !owners.containsKey(lower(translated)),
                        "Orbitron private page already exists or is referenced by RC9: " + translated);
                validate(stock.get(NORMAL_ORBITRON), stock.get(original), original, "RC9 " + NORMAL_ORBITRON);
            } else {
                require(found.equals(Set.of(fnt)), "unexpected RC9 page owners for " + original + ": " + found);
            }
            validate(stock.get(fnt), stock.get(original), original, "RC9 " + fnt);
            byte[] desc = donor.get(fnt), png = donor.get(translated);
            Pair data = validate(desc, png, translated, variant + " " + fnt);
            require(files.putIfAbsent(fnt, desc) == null && files.putIfAbsent(translated, png) == null,
                    "duplicate output asset: " + fnt);
            ledger.add(String.join("\t", variant, revision, FONTS + fnt, original, data.page(),
                    Integer.toString(data.width()), Integer.toString(data.height()), Integer.toString(data.glyphs()),
                    Long.toString(data.clear()), Long.toString(data.partial()), Long.toString(data.opaque())));
        }
        require(files.size() == 20 && !files.containsKey(NORMAL_ORBITRON) && !files.containsKey("orbitron12_0.png")
                && !files.containsKey("victor10.fnt") && !files.containsKey("victor10_0.png"), "unsafe overlay write set");
        return new Plan(files, ledger);
    }

    private static void checkVersion(ZipFile zip) throws IOException {
        var jar = zip.getEntry(CORE + "starfarer_obf.jar");
        require(jar != null && !jar.isDirectory(), "missing Windows RC9 starfarer_obf.jar");
        try (var input = new ZipInputStream(zip.getInputStream(jar))) {
            for (var member = input.getNextEntry(); member != null; member = input.getNextEntry()) {
                if (!member.getName().equals("com/fs/starfarer/Version.class")) continue;
                // Exact CONSTANT_Utf8 encoding, rather than a substring of a longer version.
                String marker = "\u0001\u0000" + (char) VERSION.length() + VERSION;
                byte[] bytes = readBounded(input, 64 * 1024, member.getName());
                require(bytes.length >= 10 && ByteBuffer.wrap(bytes).getInt() == 0xCAFEBABE
                        && new String(bytes, ISO_8859_1).contains(marker), "Windows stock archive is not " + VERSION);
                return;
            }
        }
        throw new IllegalArgumentException("Windows archive is missing com/fs/starfarer/Version.class");
    }

    static Map<String, byte[]> readStock(Path archive) throws IOException {
        try (var zip = new ZipFile(archive.toFile(), UTF_8)) {
            checkVersion(zip);
            var fonts = new LinkedHashMap<String, byte[]>();
            Set<String> wantedPages = new HashSet<>();
            for (Asset a : ASSETS) wantedPages.add(a.stockPage());
            String prefix = CORE + FONTS;
            for (var members = zip.entries(); members.hasMoreElements();) {
                var entry = members.nextElement();
                String full = entry.getName();
                if (entry.isDirectory() || !full.regionMatches(true, 0, prefix, 0, prefix.length())) continue;
                require(full.startsWith(prefix), "wrong case of Windows stock font directory: " + full);
                String relative = full.substring(prefix.length());
                String key = lower(relative);
                if (!key.endsWith(".fnt") && !key.endsWith(".png")) continue;
                require(!relative.contains("/") && !relative.contains("\\"), "unexpected nested stock font: " + full);
                try (var stream = zip.getInputStream(entry)) {
                    byte[] bytes = key.endsWith(".fnt") || wantedPages.contains(relative)
                            ? readBounded(stream, key.endsWith(".fnt") ? MAX_FNT : MAX_PNG, full) : new byte[0];
                    require(fonts.putIfAbsent(relative, bytes) == null, "duplicate archive member: " + full);
                }
            }
            return fonts;
        }
    }

    private static byte[] gitBlob(Path repo, String revision, String file) throws IOException {
        var git = new ProcessBuilder("git", "--no-optional-locks", "--no-replace-objects", "-C", repo.toString(), "cat-file", "blob",
                revision + ":localization/" + FONTS + file).redirectError(ProcessBuilder.Redirect.INHERIT).start();
        try (var in = git.getInputStream()) {
            byte[] out = readBounded(in, file.endsWith(".fnt") ? MAX_FNT : MAX_PNG, file);
            require(git.waitFor() == 0, "cannot read reviewed Git blob " + revision + ":" + file);
            return out;
        } catch (InterruptedException exc) {
            Thread.currentThread().interrupt();
            throw new IOException("interrupted reading Git blob", exc);
        } finally {
            if (git.isAlive()) git.destroyForcibly();
        }
    }

    private static Path repositoryRoot(Path repo) throws IOException {
        var git = new ProcessBuilder("git", "--no-optional-locks", "-C", repo.toString(), "rev-parse", "--show-toplevel")
                .redirectError(ProcessBuilder.Redirect.INHERIT).start();
        try (var in = git.getInputStream()) {
            byte[] bytes = readBounded(in, 32 * 1024, "repository root");
            require(git.waitFor() == 0, "expected a Git working tree: " + repo);
            return Path.of(new String(bytes, UTF_8).strip()).toRealPath();
        } catch (InterruptedException exc) {
            Thread.currentThread().interrupt();
            throw new IOException("interrupted locating Git working tree", exc);
        } finally {
            if (git.isAlive()) git.destroyForcibly();
        }
    }

    static Path freshOutput(Path requested, Path repo, Path stock) throws IOException {
        Path absolute = requested.toAbsolutePath().normalize();
        require(absolute.getParent() != null, "output must be a new TEMP directory");
        Path parent = absolute.getParent().toRealPath();
        Path output = parent.resolve(absolute.getFileName());
        Path temp = Path.of(System.getProperty("java.io.tmpdir")).toRealPath();
        require(!output.equals(temp) && parent.startsWith(temp) && !Files.exists(output, LinkOption.NOFOLLOW_LINKS)
                && !output.startsWith(repo) && !repo.startsWith(output) && !stock.startsWith(output),
                "output must be a new TEMP directory outside the inputs: " + output);
        for (Path p = parent; p.startsWith(temp); p = p.getParent()) {
            require(!Files.exists(p.resolve("static-fonts.tsv"), LinkOption.NOFOLLOW_LINKS),
                    "do not nest overlays in a previously generated layer: " + p);
            if (p.equals(temp)) break;
        }
        return output;
    }

    static void writeOverlay(Path output, Plan plan) throws IOException {
        Files.createDirectory(output);  // Never replace or reuse even an empty old layer.
        Path stage = Files.createDirectory(output.resolve(".staging"));
        Path fonts = Files.createDirectories(stage.resolve(FONTS));
        for (var file : plan.files().entrySet()) {
            Files.write(fonts.resolve(file.getKey()), file.getValue(), StandardOpenOption.CREATE_NEW);
        }
        Files.writeString(output.resolve("static-fonts.tsv"), String.join("\n", plan.ledger()) + "\n", UTF_8,
                StandardOpenOption.CREATE_NEW);
        // Only the final move publishes an overlay tree; on I/O failure the partial layer is not an overlay.
        Files.move(stage, output.resolve("overlay"));
    }

    public static void main(String[] args) throws IOException {
        require(args.length == 4, "usage: <git repo> <lanting|simsong|zongyi> <Windows RC9 stock ZIP> <new TEMP output>");
        String variant = args[1], revision = DONORS.get(variant);
        require(revision != null, "unknown font variant: " + variant);
        Path repo = repositoryRoot(Path.of(args[0]).toRealPath()), archive = Path.of(args[2]).toRealPath();
        Path output = freshOutput(Path.of(args[3]), repo, archive);
        Plan plan = plan(readStock(archive), name -> gitBlob(repo, revision, name), variant, revision);
        writeOverlay(output, plan);
        System.out.println(variant + " " + revision + ": 10 static font pairs -> " + output.resolve("overlay"));
    }
}
