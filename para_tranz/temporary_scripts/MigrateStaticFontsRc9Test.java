import java.awt.image.BufferedImage;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.LinkedHashMap;
import javax.imageio.ImageIO;

import static java.nio.charset.StandardCharsets.UTF_8;

/** Dependency-free isolated checks; all filesystem fixtures live under TEMP. */
public final class MigrateStaticFontsRc9Test {
    private static final String PRIVATE = "orbitron12condensed_0.png";
    private static final String SHARED = "orbitron12_0.png";
    private static final String CONDENSED = "orbitron12condensed.fnt";
    private static final String NORMAL = "orbitron12.fnt";
    private static int tests;

    @FunctionalInterface
    private interface Attempt { void run() throws Exception; }

    private static void equal(Object got, Object expected) {
        if (!got.equals(expected)) throw new AssertionError("expected " + expected + ", got " + got);
    }

    private static void rejected(String reason, Attempt action) throws Exception {
        try {
            action.run();
        } catch (IllegalArgumentException e) {
            if (!e.getMessage().contains(reason)) throw new AssertionError("expected " + reason, e);
            tests++;
            return;
        }
        throw new AssertionError("unexpected pass: " + reason);
    }

    private static byte[] image(boolean transparent) throws IOException {
        var image = new BufferedImage(2, 2, BufferedImage.TYPE_INT_ARGB);
        image.setRGB(0, 0, 0xff112233);
        image.setRGB(1, 0, transparent ? 0xaa223344 : 0xff223344);
        if (!transparent) {
            image.setRGB(0, 1, 0xff223344);
            image.setRGB(1, 1, 0xff223344);
        }
        var out = new ByteArrayOutputStream();
        if (!ImageIO.write(image, "PNG", out)) throw new AssertionError("PNG writer unavailable");
        return out.toByteArray();
    }

    private static byte[] fnt(String page) {
        return ("""
                info face="测试" size=-12
                common lineHeight=2 base=1 scaleW=2 scaleH=2 pages=1 packed=0
                page id=0 file="%s"
                chars count=2
                char id=65 x=0 y=0 width=1 height=1 xoffset=0 yoffset=0 xadvance=1 page=0 chnl=15
                char id=66 x=1 y=0 width=1 height=1 xoffset=0 yoffset=0 xadvance=1 page=0 chnl=15
                kernings count=1
                kerning first=65 second=66 amount=-1
                """.formatted(page)).getBytes(UTF_8);
    }

    public static void main(String[] args) throws Exception {
        byte[] image = image(true);
        var stock = new LinkedHashMap<String, byte[]>();
        var donor = new LinkedHashMap<String, byte[]>();
        for (var asset : MigrateStaticFontsRc9.ASSETS) {
            stock.put(asset.fnt(), fnt(asset.stockPage()));
            stock.put(asset.stockPage(), image);
            donor.put(asset.fnt(), fnt(asset.donorPage()));
            donor.put(asset.donorPage(), image);
        }
        stock.put(NORMAL, fnt(SHARED));
        for (String f : new String[] {"victor10.fnt", "victor10-1.fnt"}) stock.put(f, fnt("victor10_0.png"));
        stock.put("victor10_0.png", image);
        var plan = MigrateStaticFontsRc9.plan(stock, donor::get, "fixture", "test");
        equal(plan.files().size(), 20);
        equal(plan.files().keySet(), donor.keySet());
        equal(plan.ledger().size(), 11);
        equal(plan.files().containsKey(SHARED), false);
        equal(plan.files().containsKey(NORMAL), false);
        equal(plan.files().containsKey("victor10_0.png"), false);
        equal(stock.get(SHARED), image);
        var pair = MigrateStaticFontsRc9.validate(fnt(PRIVATE), image, PRIVATE, CONDENSED);
        equal(pair.clear(), 2L);
        equal(pair.partial(), 1L);
        equal(pair.opaque(), 1L);
        tests++;

        var drift = new LinkedHashMap<>(stock);
        drift.put(PRIVATE.toUpperCase(java.util.Locale.ROOT), image);
        rejected("Orbitron private page", () -> MigrateStaticFontsRc9.plan(drift, donor::get, "fixture", "test"));
        drift.remove(PRIVATE.toUpperCase(java.util.Locale.ROOT));
        drift.put("other.fnt", fnt(PRIVATE));
        rejected("Orbitron private page", () -> MigrateStaticFontsRc9.plan(drift, donor::get, "fixture", "test"));
        drift.put("other.fnt", fnt("victor14_0.png"));
        rejected("unexpected RC9 page owners", () -> MigrateStaticFontsRc9.plan(drift, donor::get, "fixture", "test"));
        drift.remove("other.fnt");
        drift.put("VICTOR14.FNT", fnt("victor14_0.png"));
        rejected("case-folded RC9 font filename collision", () -> MigrateStaticFontsRc9.plan(drift, donor::get, "fixture", "test"));
        rejected("page must be", () -> MigrateStaticFontsRc9.validate(fnt(SHARED), image, PRIVATE, CONDENSED));
        rejected("unsafe or missing page", () -> MigrateStaticFontsRc9.validate(fnt("../" + PRIVATE), image, PRIVATE, CONDENSED));
        rejected("glyph out of bounds", () -> mutate(image, "x=1 y=0", "x=2 y=0"));
        rejected("invalid or duplicate glyph", () -> mutate(image, "id=66", "id=65"));
        rejected("invalid or duplicate kerning pair", () -> mutate(image, "second=66", "second=31"));
        rejected("PNG must be", () -> mutate(image, "scaleW=2", "scaleW=3"));
        rejected("transparent background", () -> MigrateStaticFontsRc9.validate(fnt(PRIVATE), image(false), PRIVATE, CONDENSED));
        byte[] corrupt = image.clone();
        corrupt[corrupt.length - 1] ^= 1;
        rejected("PNG chunk CRC", () -> MigrateStaticFontsRc9.validate(fnt(PRIVATE), corrupt, PRIVATE, CONDENSED));

        Path temporary = Files.createTempDirectory("MigrateStaticFontsRc9Test-");
        Path repo = Files.createDirectory(temporary.resolve("input"));
        Path archive = Files.createFile(temporary.resolve("stock.zip"));
        Path output = MigrateStaticFontsRc9.freshOutput(temporary.resolve("fresh"), repo, archive);
        MigrateStaticFontsRc9.writeOverlay(output, plan);
        Path result = output.resolve("overlay/graphics/fonts");
        try (var stream = Files.list(result)) { equal(stream.count(), 20L); }
        equal(Arrays.equals(Files.readAllBytes(result.resolve(CONDENSED)), donor.get(CONDENSED)), true);
        rejected("new TEMP directory", () -> MigrateStaticFontsRc9.freshOutput(output, repo, archive));
        rejected("new TEMP directory", () -> MigrateStaticFontsRc9.freshOutput(repo.resolve("new"), repo, archive));
        rejected("new TEMP directory", () -> MigrateStaticFontsRc9.freshOutput(archive, repo, archive));
        rejected("do not nest overlays", () -> MigrateStaticFontsRc9.freshOutput(output.resolve("new"), repo, archive));
        System.out.println("MigrateStaticFontsRc9Test: " + tests + " positive/rejection cases PASS");
    }

    private static void mutate(byte[] image, String before, String after) throws IOException {
        byte[] edited = new String(fnt(PRIVATE), UTF_8).replace(before, after).getBytes(UTF_8);
        MigrateStaticFontsRc9.validate(edited, image, PRIVATE, CONDENSED);
    }
}
