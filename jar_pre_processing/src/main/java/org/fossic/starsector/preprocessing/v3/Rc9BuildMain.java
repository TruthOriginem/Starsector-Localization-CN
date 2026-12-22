package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.JarWorkspace.API_JAR;
import static org.fossic.starsector.preprocessing.JarWorkspace.COMMON_OBF_JAR;
import static org.fossic.starsector.preprocessing.JarWorkspace.OBF_JAR;
import static org.fossic.starsector.preprocessing.JarWorkspace.SOUND_OBF_JAR;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.require;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.util.Comparator;
import java.util.List;

/** Rebuilds the four RC10 Jars from stock plus validated v3 writes, in the supported build order. */
public final class Rc9BuildMain {
    private Rc9BuildMain() {}

    public static void main(String[] args) throws Exception {
        require(args.length == 6, "usage: stock-core structure-maps api.tiny obf.tiny writes-dir new-temp-output-dir");
        run(Path.of(args[0]), Path.of(args[1]), Path.of(args[2]), Path.of(args[3]), Path.of(args[4]), Path.of(args[5]));
    }

    static void run(Path stock, Path structureMaps, Path apiTiny, Path obfTiny, Path writes, Path destination) throws Exception {
        destination = destination.toAbsolutePath().normalize();
        var parent = destination.getParent().toRealPath();
        var output = parent.resolve(destination.getFileName());
        var temp = Path.of(System.getProperty("java.io.tmpdir")).toRealPath();
        require(parent.startsWith(temp) && !parent.equals(temp), "output parent must be an isolated TEMP directory");
        require(!Files.exists(output, LinkOption.NOFOLLOW_LINKS), "output already exists: " + output);
        var apiWrites = requiredFile(writes.resolve(API_JAR + ".writes.tsv"));
        var obfWrites = requiredFile(writes.resolve(OBF_JAR + ".writes.tsv"));
        var apiPlan = OrdinaryShadowMain.readManifest(requiredFile(apiTiny), apiWrites, API_JAR);
        var obfPlan = OrdinaryShadowMain.readManifest(requiredFile(obfTiny), obfWrites, OBF_JAR);
        Rc9WriteDependencies.validate(apiPlan, obfPlan);
        var vessel = requiredFile(writes.resolve("unidentified-vessel.txt"));

        try (var stage = new Stage(Files.createTempDirectory(parent, "rc9-v3-"))) {
            var structured = stage.root.resolve("structured");
            var patched = stage.root.resolve("patched");
            Rc9StructureMain.run(stock, structureMaps, structured);
            DisplayShadowMain.main(new String[] {stock.toString(), structured.toString(), apiTiny.toString(),
                    obfTiny.toString(), patched.toString(), "--before-ordinary", vessel.toString()});
            var release = Files.createDirectory(stage.root.resolve("release"));
            int api = OrdinaryShadowMain.apply(patched.resolve(API_JAR), apiPlan, release.resolve(API_JAR));
            int obf = OrdinaryShadowMain.apply(patched.resolve(OBF_JAR), obfPlan, release.resolve(OBF_JAR));
            for (var jar : List.of(COMMON_OBF_JAR, SOUND_OBF_JAR)) Files.copy(structured.resolve(jar), release.resolve(jar));
            Files.copy(structured.resolve("patches.tsv"), release.resolve("structure-patches.tsv"));
            Files.copy(patched.resolve("ordinary-site-delta.tsv"), release.resolve("ordinary-site-delta.tsv"));
            Files.write(release.resolve("ordinary-writes.tsv"), List.of("jar\twrites", API_JAR + "\t" + api, OBF_JAR + "\t" + obf));
            Rc10StructureGuard.verify(stock, release);
            Files.move(release, output);
        }
    }

    private static Path requiredFile(Path path) throws IOException {
        require(Files.isRegularFile(path), "missing input: " + path);
        return path.toRealPath();
    }

    private record Stage(Path root) implements AutoCloseable {
        @Override
        public void close() throws IOException {
            // Walk only the fresh child created under the checked output parent, without following symlinks.
            List<Path> paths;
            try (var stream = Files.walk(root)) {
                paths = stream.sorted(Comparator.reverseOrder()).toList();
            }
            for (var path : paths) Files.delete(path);
        }
    }
}
