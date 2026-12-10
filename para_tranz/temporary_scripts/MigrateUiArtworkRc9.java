import java.awt.image.BufferedImage;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import javax.imageio.ImageIO;

/** Copies the reviewed, same-dimension RC8 launcher/loading artwork to an isolated RC9 overlay. */
public final class MigrateUiArtworkRc9 {
    private record Asset(String name, int width, int height, boolean alpha) {}
    private static final Path UI = Path.of("graphics", "ui");
    private static final List<Asset> ASSETS = List.of(
            new Asset("launcher_bg.jpg", 597, 373, false),
            new Asset("loading_widget_glow.png", 414, 48, true),
            new Asset("play_button0.png", 172, 32, true),
            new Asset("play_button1.png", 172, 32, true));

    private static void require(boolean ok, String problem) {
        if (!ok) throw new IllegalArgumentException(problem);
    }

    private static BufferedImage read(Path path, Asset shape) throws IOException {
        require(Files.isRegularFile(path) && !Files.isSymbolicLink(path), "not a regular image: " + path);
        try (var in = ImageIO.createImageInputStream(path.toFile())) {
            var readers = ImageIO.getImageReaders(in);
            require(readers.hasNext(), "unrecognized image: " + path);
            var reader = readers.next();
            try {
                reader.setInput(in);
                require(reader.getFormatName().equalsIgnoreCase(shape.alpha ? "PNG" : "JPEG"),
                        "image format mismatch: " + path);
                BufferedImage image = reader.read(0);
                require(image.getWidth() == shape.width && image.getHeight() == shape.height
                        && image.getColorModel().hasAlpha() == shape.alpha, "image shape mismatch: " + path);
                return image;
            } finally {
                reader.dispose();
            }
        }
    }

    private static int compare(Path input, Path stock, Asset shape) throws IOException {
        BufferedImage old = read(input, shape);
        BufferedImage newer = read(stock, shape);
        int changed = 0;
        for (int y = 0; y < shape.height; y++) {
            for (int x = 0; x < shape.width; x++) {
                int oldArgb = old.getRGB(x, y), newArgb = newer.getRGB(x, y);
                require((oldArgb >>> 24) == (newArgb >>> 24), "alpha mismatch: " + shape.name);
                if ((oldArgb >>> 24) > 0 && oldArgb != newArgb) changed++;
            }
        }
        require(changed > 0, "expected distinct visible localized pixels: " + shape.name);
        return changed;
    }

    public static void main(String[] args) throws IOException {
        require(args.length == 3, "usage: <RC8 localization> <RC9 pristine core> <new TEMP output>");
        Path donor = Path.of(args[0]).toRealPath(), stock = Path.of(args[1]).toRealPath();
        Path output = Path.of(args[2]).toAbsolutePath().normalize();
        Path parent = output.getParent().toRealPath();
        output = parent.resolve(output.getFileName());
        Path temp = Path.of(System.getProperty("java.io.tmpdir")).toRealPath();
        Path cwd = Path.of("").toRealPath();
        require(!Files.exists(output) && parent.startsWith(temp)
                && !output.startsWith(donor) && !output.startsWith(stock) && !output.startsWith(cwd)
                && !donor.startsWith(output) && !stock.startsWith(output), "output must be a new isolated TEMP directory");

        List<String> ledger = new ArrayList<>();
        ledger.add("path\twidth\theight\talpha\tchanged_visible_pixels");
        for (Asset asset : ASSETS) {
            Path path = UI.resolve(asset.name);
            int count = compare(donor.resolve(path), stock.resolve(path), asset);
            ledger.add("graphics/ui/" + asset.name + "\t" + asset.width + "\t" + asset.height
                    + "\t" + asset.alpha + "\t" + count);
        }
        Files.createDirectory(output);
        Path dest = Files.createDirectories(output.resolve("overlay").resolve(UI));
        for (Asset asset : ASSETS) {
            Path input = donor.resolve(UI).resolve(asset.name);
            Path file = Files.copy(input, dest.resolve(asset.name));
            require(Files.mismatch(input, file) < 0, "output differs from donor: " + file);
        }
        Files.write(output.resolve("artwork.tsv"), ledger, StandardCharsets.UTF_8);
        System.out.println("RC9 artwork overlay: " + ASSETS.size() + " files; stock alpha preserved pixel-for-pixel");
    }
}
