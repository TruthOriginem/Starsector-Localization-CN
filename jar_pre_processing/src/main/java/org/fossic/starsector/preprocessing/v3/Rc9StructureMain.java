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
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.zip.ZipFile;
import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.fossic.starsector.preprocessing.JarPatch;
import org.fossic.starsector.preprocessing.JarRewriter;
import org.fossic.starsector.preprocessing.PatchRegistry;
import org.fossic.starsector.preprocessing.patches.CampaignDateWidthPatch;
import org.fossic.starsector.preprocessing.patches.CampaignEntityTooltipHighlightLayoutPatch;
import org.fossic.starsector.preprocessing.patches.CombatDeploymentFontPatch;
import org.fossic.starsector.preprocessing.patches.IntelPutFirstTagIdPatch;
import org.fossic.starsector.preprocessing.patches.RendererChineseHighlightPatch;
import org.fossic.starsector.preprocessing.patches.RendererHighlightColorNullPatch;
import org.fossic.starsector.preprocessing.patches.ShipInfoSeparatorPatch;
import org.fossic.starsector.preprocessing.patches.StarSystemMapFontPatch;
import org.fossic.starsector.preprocessing.patches.TerrainStatusBarSeparatorPatch;
import org.fossic.starsector.preprocessing.patches.TopMessageHighlightLayoutPatch;
import org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ResolvedClass;
import org.fossic.starsector.preprocessing.v3.DisplayShadowMain.Symbols;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.tree.ClassNode;

/** No-decoupling structural baseline for the RC10 v3 build. Does not modify installed or tracked Jars. */
public final class Rc9StructureMain {
    private static final List<String> JARS = List.of(API_JAR, OBF_JAR, COMMON_OBF_JAR, SOUND_OBF_JAR);
    private static final String TEXT = "Ljava/lang/String;";
    private static final String COLOR = "Ljava/awt/Color;";

    private Rc9StructureMain() {}

    public static void main(String[] args) throws IOException {
        require(args.length == 3, "usage: stock-core rc9-structure-maps new-temp-output-dir");
        run(Path.of(args[0]), Path.of(args[1]), Path.of(args[2]));
    }

    static void run(Path stock, Path mappings, Path destination) throws IOException {
        stock = stock.toRealPath();
        destination = destination.toAbsolutePath().normalize();
        var parent = destination.getParent().toRealPath();
        var temp = Path.of(System.getProperty("java.io.tmpdir")).toRealPath();
        var output = parent.resolve(destination.getFileName());
        require(parent.startsWith(temp) && !parent.equals(temp), "output parent must be an isolated TEMP directory");
        require(!Files.exists(output, LinkOption.NOFOLLOW_LINKS), "output already exists: " + output);
        for (var jar : JARS) require(Files.isRegularFile(stock.resolve(jar)), "missing stock Jar: " + jar);

        var patches = patches(stock, mappings);
        var rewriter = new JarRewriter(patches);
        var stage = Files.createTempDirectory(parent, "structure-");
        try {
            var report = new ArrayList<String>();
            for (var jar : JARS) {
                var results = rewriter.rewrite(jar, stock.resolve(jar), stage.resolve(jar));
                for (var r : results) report.add(String.join("\t", jar, r.patchId(), r.classPath(), Integer.toString(r.applied())));
                var classes = BytecodeVerifier.verifyJar(jar, stage.resolve(jar), patches);
                System.out.println(jar + ": ASM verified " + classes + " classes");
            }
            Files.write(stage.resolve("patches.tsv"), report);
            Files.move(stage, output);
        } finally {
            for (var jar : JARS) Files.deleteIfExists(stage.resolve(jar));
            Files.deleteIfExists(stage.resolve("patches.tsv"));
            Files.deleteIfExists(stage);
        }
    }

    private static List<JarPatch> patches(Path stock, Path mappings) throws IOException {
        var obf = Symbols.load(mappings.resolve(OBF_JAR + ".tiny"));
        var common = Symbols.load(mappings.resolve(COMMON_OBF_JAR + ".tiny"));
        var obfJar = stock.resolve(OBF_JAR);
        var commonJar = stock.resolve(COMMON_OBF_JAR);
        var label = obf.owner("patch/Label").source();
        var position = obf.owner("patch/Position").source();
        var date = obf.owner("patch/CampaignDate");
        var terrain = obf.owner("patch/TerrainBar");
        var intel = obf.owner("patch/IntelPanel");
        var tags = obf.owner("patch/IntelTag");
        var top = obf.owner("patch/TopMessage");
        var entity = obf.owner("patch/EntityTooltip");
        var renderer = common.owner("patch/TextRenderer");
        var terrainMethod = terrain.method(read(obfJar, terrain), "refresh", "()V");
        var build = intel.method(read(obfJar, intel), "buildTags", "(Lpatch/IntelCommand;Z)V");
        var tagNode = read(obfJar, tags);
        var tagName = tags.method(tagNode, "displayName", "()" + TEXT);
        var tagId = tags.method(tagNode, "identifier", "()" + TEXT);
        var topNode = read(obfJar, top);
        var topMethod = top.method(topNode, "buildLabel", "()V");
        var entityMethod = entity.method(read(obfJar, entity), "buildTooltip", "()V");
        var rendererNode = read(commonJar, renderer);
        var single = renderer.method(rendererNode, "highlightOne", "(" + TEXT + ")V");
        var multi = renderer.method(rendererNode, "highlightMany", "([" + TEXT + ")V");
        var colors = renderer.method(rendererNode, "setHighlightColors", "([" + COLOR + ")V");

        var mapped = List.of(
                new CombatDeploymentFontPatch(obf.owner("patch/CombatDeployment").source()),
                new ShipInfoSeparatorPatch(obf.owner("patch/MarketShipInfo").source(), obf.owner("patch/FleetShipInfo").source()),
                new StarSystemMapFontPatch(obf.owner("patch/SystemMap").source()),
                new CampaignDateWidthPatch(date.source(), position),
                new TerrainStatusBarSeparatorPatch(terrain.source(), terrainMethod.name, label),
                new IntelPutFirstTagIdPatch(new IntelPutFirstTagIdPatch.Target(
                        intel.source(), build.name, build.desc, tags.source(), tagName.name, tagId.name)),
                new TopMessageHighlightLayoutPatch(new TopMessageHighlightLayoutPatch.Target(
                        top.source(), topMethod.name, label, position, renderer.source(),
                        field(top, topNode, "highlightText", TEXT), single.name)),
                new CampaignEntityTooltipHighlightLayoutPatch(new CampaignEntityTooltipHighlightLayoutPatch.Target(
                        entity.source(), entityMethod.name, label, position, renderer.source(), multi.name, colors.name)),
                new RendererHighlightColorNullPatch(new RendererHighlightColorNullPatch.Target(
                        renderer.source(), colors.name, field(renderer, rendererNode, "defaultHighlightColor", COLOR),
                        field(renderer, rendererNode, "highlightColors", "[" + COLOR))));

        var replacements = new HashMap<String, JarPatch>();
        for (JarPatch patch : mapped) require(replacements.put(patch.id(), patch) == null, "duplicate patch id " + patch.id());
        var patches = new ArrayList<JarPatch>();
        for (var patch : PatchRegistry.patches()) {
            var replacement = replacements.remove(patch.id());
            require(replacement != null || hasStableTargets(patch.id()), "missing RC10 structural mapping for " + patch.id());
            patches.add(replacement == null ? patch : replacement);
        }
        require(replacements.isEmpty() && patches.size() == 15, "unexpected inherited RC10 structural patch set");

        patches.add(new RendererChineseHighlightPatch(new RendererChineseHighlightPatch.Target(
                renderer.source(), multi.name,
                renderer.method(rendererNode, "highlightMatch", "(Z[" + TEXT + ")V").name,
                single.name, renderer.method(rendererNode, "highlightLast", "(" + TEXT + ")V").name,
                renderer.method(rendererNode, "highlightRange", "(II)V").name,
                field(renderer, rendererNode, "sourceText", TEXT), field(renderer, rendererNode, "layoutText", TEXT),
                field(renderer, rendererNode, "highlightMask", "[Z"), field(renderer, rendererNode, "highlightIndices", "[I"),
                renderer.method(rendererNode, "highlightStart", "(I)Z").name)));

        var csvLoader = obf.owner("patch/CampaignRulesCsvLoader");
        var csvNode = read(obfJar, csvLoader);
        var merge = csvLoader.method(csvNode, "mergeCsv", Rc9RulesUtf8Patch.MERGE_DESC);
        var readText = csvLoader.method(csvNode, "readText", Rc9RulesUtf8Patch.READER_DESC);
        patches.add(new Rc9RulesUtf8Patch(csvLoader.source(), merge.name, readText.name));
        return List.copyOf(patches);
    }

    // Identity mapping only for the RC10 public or named classes reviewed against the original patch shapes.
    private static boolean hasStableTargets(String id) {
        return switch (id) {
            case "faction-hostility-no-manual", "save-date-locale", "planet-list-column-width",
                    "window-decoration-physical-resolution", "tow-cable-tooltip-width", "codex-special-weapon-type-filter" -> true;
            default -> false;
        };
    }

    private static String field(ResolvedClass owner, ClassNode node, String name, String desc) {
        var member = owner.tree().getClass(owner.intermediary(), owner.mid()).getField(name, desc, owner.mid());
        require(member != null && member.getSrcDesc() != null, "missing intermediary field: " + owner.intermediary() + "#" + name);
        require(node.fields.stream().filter(f -> f.name.equals(member.getSrcName()) && f.desc.equals(member.getSrcDesc())).count() == 1,
                "resolved field missing or ambiguous: " + name + " " + desc);
        return member.getSrcName();
    }

    private static ClassNode read(Path jar, ResolvedClass owner) throws IOException {
        try (var zip = new ZipFile(jar.toFile())) {
            var entry = zip.getEntry(owner.entry());
            require(entry != null, "missing " + owner.entry() + " in " + jar);
            try (var stream = zip.getInputStream(entry)) {
                var node = new ClassNode();
                new ClassReader(stream).accept(node, ClassReader.SKIP_CODE);
                require(node.name.equals(owner.source()), "unexpected class identity for " + owner.entry());
                return node;
            }
        }
    }
}
