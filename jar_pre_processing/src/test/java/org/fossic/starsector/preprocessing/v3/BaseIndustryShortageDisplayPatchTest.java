package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.BaseIndustryShortageDisplayPatch.*;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.junit.jupiter.api.Assertions.*;
import static org.junit.jupiter.api.Assumptions.assumeTrue;
import static org.objectweb.asm.Opcodes.*;

import java.net.URL;
import java.net.URLClassLoader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Base64;
import java.util.List;
import java.util.zip.ZipFile;
import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.fossic.starsector.preprocessing.v3.OrdinaryShadowMain.LiteralChange;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.InsnNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;

class BaseIndustryShortageDisplayPatchTest {
    private static final String API = "starfarer.api.jar";
    private static final String OBF = "starfarer_obf.jar";
    @TempDir Path temp;

    private static final LiteralChange MULTIPLE = new LiteralChange("Various shortages", "全面短缺");
    private static final LiteralChange SINGLE = new LiteralChange(" shortage", " 短缺");

    @Test void bothControlsFollowTheTwoEffectiveDeficitTextsOrStayEnglish() {
        assertTrue(derivedWrites(Map.of()).isEmpty());
        var writes = derivedWrites(Map.of(VARIOUS, MULTIPLE, SUFFIX, SINGLE));
        assertEquals(List.of(new DerivedWrite(SOURCE, "createTooltip", DESC, 907),
                new DerivedWrite(POPULATION, "apply", "()V", 481)), writes);
        for (var write : writes) {
            assertEquals("shortage", write.expected());
            assertEquals("短缺", write.translated());
            assertEquals(SUFFIX, write.key());
        }
        for (var bad : List.of(Map.of(VARIOUS, MULTIPLE), Map.of(SUFFIX, SINGLE),
                Map.of(VARIOUS, MULTIPLE, SUFFIX, new LiteralChange(" shortage", "短缺")),
                Map.of(VARIOUS, MULTIPLE, SUFFIX, new LiteralChange(" shortage", " x 短缺")),
                Map.of(VARIOUS, new LiteralChange("other", "全面短缺"), SUFFIX, SINGLE),
                Map.of(VARIOUS, new LiteralChange("Various shortages", "各种短缺"), SUFFIX, SINGLE))) {
            assertThrows(IllegalArgumentException.class, () -> derivedWrites(bad));
        }
    }

    @Test void protectsResolvedSourcesAndPopulationPattern() {
        assertThrows(IllegalArgumentException.class, () -> checkOrdinaryBinding("alias", SOURCE, "createTooltip", DESC, 907));
        for (int at : List.of(465, 479, 481, 482)) {
            assertThrows(IllegalArgumentException.class, () -> checkOrdinaryBinding("alias", POPULATION, "apply", "()V", at));
            assertThrows(IllegalArgumentException.class, () -> checkOrdinaryBinding("alias", POPULATION_OWNER, "method_000345", "()V", at));
        }
        assertDoesNotThrow(() -> checkOrdinaryBinding(API + "#001532", POPULATION, "apply", "()V", 482));
        assertThrows(IllegalArgumentException.class, () -> checkOrdinaryBinding(VARIOUS, SOURCE, "getDeficitText", DEFICIT_DESC, 15));
        assertThrows(IllegalArgumentException.class, () -> checkOrdinaryBinding("alias", SOURCE, "getDeficitText", DEFICIT_DESC, 2));
        assertThrows(IllegalArgumentException.class, () -> checkOrdinaryBinding(SUFFIX, "other", "getDeficitText", DEFICIT_DESC, 15));
    }

    @Test
    void shortagePredicateCannotBeWrittenByKeyOrByAliasedSite() throws Exception {
        var tiny = symbolsPath();
        var byKey = manifest("by-key.tsv", List.of(
                row(API, "001342", METHOD, DESC, 907, "shortage", "短缺")));
        var errKey = assertThrows(IllegalArgumentException.class,
                () -> OrdinaryShadowMain.readManifest(tiny, byKey, API));
        assertTrue(errKey.getMessage().contains("reserved shortage predicate input"), errKey.getMessage());

        var bySite = manifest("by-site.tsv", List.of(
                row(API, "099999", METHOD, DESC, 907, "shortage", "短缺")));
        var errSite = assertThrows(IllegalArgumentException.class,
                () -> OrdinaryShadowMain.readManifest(tiny, bySite, API));
        assertTrue(errSite.getMessage().contains("reserved shortage predicate input"), errSite.getMessage());

        var downstream = manifest("downstream.tsv", List.of(
                row(API, "001343", METHOD, DESC, 977, "Demand & effects", "需求与影响"),
                row(API, "001344", METHOD, DESC, 1109, "*Shown...", "* 所示...")));
        var plan = OrdinaryShadowMain.readManifest(tiny, downstream, API);
        assertEquals("需求与影响", plan.change(API + "#001343").translated());
        assertEquals("* 所示...", plan.change(API + "#001344").translated());
    }

    @Test
    void writeDependenciesAcceptExpectedDeficitTextsAndRejectDrift() throws Exception {
        var tiny = symbolsPath();
        var emptyObf = manifest("empty-obf.tsv", List.of());
        var validApi = manifest("valid-api.tsv", List.of(
                row(API, "001360", "method_000271", DEFICIT_DESC, 2,
                        "Various shortages", "全面短缺"),
                row(API, "001361", "method_000271", DEFICIT_DESC, 15,
                        " shortage", " 短缺")));
        assertDoesNotThrow(() -> Rc9WriteDependencies.validate(
                OrdinaryShadowMain.readManifest(tiny, validApi, API),
                OrdinaryShadowMain.readManifest(tiny, emptyObf, OBF)));

        var bad1360 = manifest("bad-1360.tsv", List.of(
                row(API, "001361", "method_000271", DEFICIT_DESC, 15, " shortage", " 短缺"),
                row(API, "001360", "method_000271", DEFICIT_DESC, 2,
                        "Various shortages", "各种短缺")));
        var err1360 = assertThrows(IllegalArgumentException.class, () -> Rc9WriteDependencies.validate(
                OrdinaryShadowMain.readManifest(tiny, bad1360, API),
                OrdinaryShadowMain.readManifest(tiny, emptyObf, OBF)));
        assertTrue(err1360.getMessage().contains("001360"), err1360.getMessage());

        var bad1361 = manifest("bad-1361.tsv", List.of(
                row(API, "001360", "method_000271", DEFICIT_DESC, 2, "Various shortages", "全面短缺"),
                row(API, "001361", "method_000271", DEFICIT_DESC, 15,
                        " shortage", "短缺")));
        var err1361 = assertThrows(IllegalArgumentException.class, () -> Rc9WriteDependencies.validate(
                OrdinaryShadowMain.readManifest(tiny, bad1361, API),
                OrdinaryShadowMain.readManifest(tiny, emptyObf, OBF)));
        assertTrue(err1361.getMessage().contains("001361"), err1361.getMessage());
    }

    @Test void stockRoundTripChangesOnlyLiteralValuesAndRetainsBothConsumers() throws Exception {
        var stockPath = System.getProperty("baseIndustry.stockApi");
        assumeTrue(stockPath != null);
        var overlayPath = System.getProperty("baseIndustry.overlayApi", stockPath);
        var symbols = symbols();
        var base = symbols.owner(OWNER);
        var pop = symbols.owner(POPULATION_OWNER);
        var stock = read(stockPath, base);
        var stockPop = read(stockPath, pop);
        for (boolean chinese : List.of(false, true)) {
            var industry = read(overlayPath, base);
            var population = read(overlayPath, pop);
            var oldBase = classBytes(industry);
            var oldPop = classBytes(population);
            var evidence = OrdinarySiteEvidence.capture(industry);
            apply(base, stock, industry);
            population(pop, stockPop, population);
            assertArrayEquals(oldBase, classBytes(industry));
            assertArrayEquals(oldPop, classBytes(population));
            for (var row : OrdinarySiteEvidence.rebind(API, OWNER, industry, evidence)) {
                assertEquals(row.before(), row.after(), row.method() + ":" + row.source());
            }
            var tooltip = base.method(industry, METHOD, DESC);
            var deficit = base.method(industry, "method_000271", DEFICIT_DESC);
            var ships = pop.method(population, "method_000345", "()V");
            assertEquals(STOCK_OP_COUNT, ops(tooltip).size());
            assertEquals("Demand & effects", ldc(tooltip, 977).cst);
            assertTrue(ldc(tooltip, 1109).cst.toString().startsWith("*Shown production"));
            var baseEdits = new LinkedHashMap<LdcInsnNode, String>();
            var popEdits = new LinkedHashMap<LdcInsnNode, String>();
            if (chinese) {
                baseEdits.put(ldc(deficit, 2), MULTIPLE.translated());
                baseEdits.put(ldc(deficit, 15), SINGLE.translated());
                assertThrows(IllegalArgumentException.class, () -> verify(industry, baseEdits));
                popEdits.put(ldc(ships, 482), "需求得到满足");
                for (var write : derivedWrites(Map.of(VARIOUS, MULTIPLE, SUFFIX, SINGLE))) {
                    var site = ldc(write.owner().equals(SOURCE) ? tooltip : ships, write.ordinal());
                    assertEquals(write.expected(), site.cst);
                    (write.owner().equals(SOURCE) ? baseEdits : popEdits).put(site, write.translated());
                }
            }
            verify(industry, baseEdits);
            verify(population, popEdits);
            baseEdits.forEach((site, text) -> site.cst = text);
            popEdits.forEach((site, text) -> site.cst = text);
            var output = classBytes(industry);
            BytecodeVerifier.verify(output);
            BytecodeVerifier.verify(classBytes(population));
            linkWithGameDependencies(industry.name, output, overlayPath);
            String token = (String) ldc(tooltip, 907).cst;
            assertEquals(chinese ? "短缺" : "shortage", token);
            assertEquals(token, ldc(ships, 481).cst);
            assertEquals("contains", ((MethodInsnNode) ops(tooltip).get(908)).name);
            assertEquals("replaceAll", ((MethodInsnNode) ops(ships).get(483)).name);
            assertTrue(ldc(deficit, 2).cst.toString().contains(token));
            String shortage = (chinese ? "舰船" : "Ships") + ldc(deficit, 15).cst;
            assertTrue(shortage.contains(token));
            assertEquals(chinese ? "舰船 需求得到满足" : "Ships demand met",
                    shortage.replaceAll((String) ldc(ships, 481).cst, (String) ldc(ships, 482).cst));
            ldc(deficit, 2).cst = MULTIPLE.expected();
            ldc(deficit, 15).cst = SINGLE.expected();
            ldc(tooltip, 907).cst = "shortage";
            ldc(ships, 481).cst = "shortage";
            ldc(ships, 482).cst = "demand met";
            assertArrayEquals(oldBase, classBytes(industry));
            assertArrayEquals(oldPop, classBytes(population));
        }
    }

    private static LdcInsnNode ldc(MethodNode method, int ordinal) {
        return assertInstanceOf(LdcInsnNode.class, ops(method).get(ordinal));
    }

    @Test void rejectsPopulationDriftAndInvalidReplacementOperands() throws Exception {
        var path = System.getProperty("baseIndustry.stockApi");
        assumeTrue(path != null);
        var map = symbols().owner(POPULATION_OWNER);
        var stock = read(path, map);
        var ships = map.method(stock, "method_000345", "()V");
        for (int at : List.of(465, 466, 467, 479, 480, 481, 482, 483, 484)) {
            var bad = read(path, map);
            var op = ops(map.method(bad, "method_000345", "()V")).get(at);
            if (op instanceof LdcInsnNode ldc) ldc.cst = "other";
            else ((MethodInsnNode) op).name = "other";
            var before = classBytes(bad);
            assertThrows(IllegalArgumentException.class, () -> population(map, stock, bad));
            assertThrows(IllegalArgumentException.class, () -> verify(bad, Map.of()));
            assertArrayEquals(before, classBytes(bad));
        }
        assertThrows(IllegalArgumentException.class, () -> verify(stock, Map.of(ldc(ships, 481), ".*")));
        assertThrows(IllegalArgumentException.class, () -> verify(stock, Map.of(ldc(ships, 482), "$1")));
        assertThrows(IllegalArgumentException.class, () -> verify(stock, Map.of(ldc(ships, 479), "舰船")));
    }

    @Test
    void pinnedRc10RejectsDriftedSitesWithoutPartialEdits() throws Exception {
        var stockPath = System.getProperty("baseIndustry.stockApi");
        assumeTrue(stockPath != null, "set baseIndustry.stockApi for the RC10 guard test");
        var owner = symbols().owner(OWNER);
        var stock = read(stockPath, owner);

        for (String kind : List.of("literal", "call", "nullJump", "descField", "posJump", "dimRed", "extraOp")) {
            var bad = read(stockPath, owner);
            var m = owner.method(bad, METHOD, DESC);
            var code = ops(m);
            switch (kind) {
                case "literal" -> ((LdcInsnNode) code.get(ORDINAL)).cst = "短缺";
                case "call" -> ((MethodInsnNode) code.get(908)).name = "equals";
                case "nullJump" -> ((JumpInsnNode) code.get(904)).setOpcode(IFNONNULL);
                case "descField" -> ((FieldInsnNode) code.get(903)).name = "source";
                case "posJump" -> ((JumpInsnNode) code.get(894)).setOpcode(IFLT);
                case "dimRed" -> ((FieldInsnNode) code.get(936)).name = "NORMAL";
                case "extraOp" -> m.instructions.insertBefore(code.get(0), new InsnNode(NOP));
                default -> throw new AssertionError(kind);
            }
            var before = classBytes(bad);
            assertThrows(IllegalArgumentException.class, () -> apply(owner, stock, bad), kind);
            assertArrayEquals(before, classBytes(bad), "partial edit leaked for " + kind);
        }
    }

    private Path symbolsPath() throws Exception {
        var tiny = temp.resolve("BaseIndustryShortageDisplayPatch.tiny");
        if (!Files.exists(tiny)) {
            try (var in = getClass().getResourceAsStream("/v3/BaseIndustryShortageDisplayPatch.tiny")) {
                assertNotNull(in);
                Files.copy(in, tiny);
            }
            Files.writeString(tiny, "\nc\t" + POPULATION + "\t" + POPULATION_OWNER + "\n\tm\t()V\tapply\tmethod_000345\n",
                    StandardCharsets.UTF_8, java.nio.file.StandardOpenOption.APPEND);
        }
        return tiny;
    }

    private DisplayShadowMain.Symbols symbols() throws Exception {
        return DisplayShadowMain.Symbols.load(symbolsPath());
    }

    private Path manifest(String name, List<String> lines) throws Exception {
        return Files.write(temp.resolve(name), lines, StandardCharsets.UTF_8);
    }

    private static String row(String jar, String id, String method, String desc, int ordinal,
                              String expected, String translated) {
        var enc = Base64.getEncoder();
        return String.join("\t", jar + "#" + id, OWNER, method, desc, Integer.toString(ordinal),
                enc.encodeToString(expected.getBytes(StandardCharsets.UTF_8)),
                enc.encodeToString(translated.getBytes(StandardCharsets.UTF_8)));
    }

    private static ClassNode read(String path, DisplayShadowMain.ResolvedClass owner) throws Exception {
        try (var zip = new ZipFile(path)) {
            var e = zip.getEntry(owner.entry());
            assertNotNull(e);
            try (var in = zip.getInputStream(e)) {
                return DisplayShadowMain.parse(new ClassReader(in));
            }
        }
    }

    private static void linkWithGameDependencies(String owner, byte[] bytes, String apiJar) throws Exception {
        var runtime = System.getProperty("baseIndustry.runtimeDir");
        if (runtime == null) return;
        var input = Path.of(apiJar).toAbsolutePath();
        var jars = new ArrayList<URL>();
        jars.add(input.toUri().toURL());
        var obf = input.resolveSibling("starfarer_obf.jar");
        if (Files.isRegularFile(obf)) jars.add(obf.toUri().toURL());
        try (var deps = Files.list(Path.of(runtime))) {
            for (var path : deps.filter(p -> p.toString().endsWith(".jar")
                    && !p.getFileName().toString().equals("starfarer.api.jar")).sorted().toList()) {
                jars.add(path.toUri().toURL());
            }
        }
        try (var loader = new URLClassLoader(jars.toArray(URL[]::new), ClassLoader.getPlatformClassLoader()) {
            Class<?> link() {
                var cls = defineClass(owner.replace('/', '.'), bytes, 0, bytes.length);
                resolveClass(cls);
                return cls;
            }
        }) {
            var cls = loader.link();
            assertNotNull(cls.getDeclaredMethod("getDeficitText", String.class));
        }
    }

    private static byte[] classBytes(ClassNode node) {
        var writer = new ClassWriter(0);
        node.accept(writer);
        return writer.toByteArray();
    }
}
