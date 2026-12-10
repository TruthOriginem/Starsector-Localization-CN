package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.BountyMapTargetDisplayPatch.*;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.junit.jupiter.api.Assertions.*;
import static org.junit.jupiter.api.Assumptions.assumeTrue;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.Map;
import java.util.Set;
import java.util.zip.ZipFile;
import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ResolvedClass;
import org.fossic.starsector.preprocessing.v3.DisplayShadowMain.Symbols;
import org.junit.jupiter.api.Test;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.Opcodes;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;

class BountyMapTargetDisplayPatchTest {
    private static final String API = "starfarer.api.jar";
    private static final String OBF = "starfarer_obf.jar";

    @Test
    void reservesEnglishModelSiteButNotTheSameNumberInTheOtherJar() {
        assertThrows(IllegalArgumentException.class,
                () -> checkOrdinaryBinding("starfarer.api.jar#004976", PRODUCER, ACTION, ACTION_DESC, 177));
        assertThrows(IllegalArgumentException.class,
                () -> checkOrdinaryBinding("starfarer.api.jar#999998", PRODUCER, ACTION, ACTION_DESC, 178));
        assertDoesNotThrow(() -> checkOrdinaryBinding("starfarer_obf.jar#004976",
                "shadow/starfarer_obf/class_000551", "method_000917", "()V", 8));
    }

    @Test
    void carrierPreservesOriginalNullableSetAndFailsIfItEscapes() throws Exception {
        String owner = "fixture/MapMarker";
        var symbol = new ResolvedClass(null, 0, MARKER, owner);
        byte[] bytes = carrierBytes(symbol);
        var loader = new ClassLoader(getClass().getClassLoader()) {
            Class<?> loadCarrier() {
                return defineClass(carrierEntry(symbol).replace('/', '.').replace(".class", ""), bytes, 0, bytes.length);
            }
        };
        var carrier = loader.loadCarrier();
        var ctor = carrier.getConstructor(Set.class);
        var field = carrier.getDeclaredField("original");
        field.setAccessible(true);
        var set = Set.of("unchanged");
        var wrapped = (Set<?>) ctor.newInstance(set);
        assertSame(set, field.get(wrapped));
        assertNull(field.get(ctor.newInstance((Object) null)));
        assertThrows(AssertionError.class, wrapped::iterator);
        assertThrows(AssertionError.class, wrapped::size);
    }

    /** Opt in with RC9_BOUNTY_STOCK, RC9_BOUNTY_INPUT, RC9_BOUNTY_MAPPINGS, and optional RC9_BOUNTY_OUTPUT. */
    @Test
    void realRc9RoundTripAndRebind() throws Exception {
        String stockPath = System.getenv("RC9_BOUNTY_STOCK");
        assumeTrue(stockPath != null, "requires isolated real RC9 inputs");
        Path stock = Path.of(stockPath);
        Path input = Path.of(System.getenv("RC9_BOUNTY_INPUT"));
        Path mappings = Path.of(System.getenv("RC9_BOUNTY_MAPPINGS"));
        var apiMap = Symbols.load(mappings.resolve(API + ".tiny"));
        var obfMap = Symbols.load(mappings.resolve(OBF + ".tiny"));
        var bounty = apiMap.owner(PRODUCER);
        var panel = obfMap.owner(PANEL);
        var marker = obfMap.owner(MARKER);
        var label = obfMap.owner(LABEL);
        var apiStock = node(stock, API, bounty);
        var apiInput = node(input, API, bounty);
        var obfStock = node(stock, OBF, marker);
        var obfInput = node(input, OBF, marker);
        var pStock = node(stock, OBF, panel);
        var pInput = node(input, OBF, panel);
        checkPanel(panel, pStock, pInput, marker);
        var expected = apiMap.owner(PRODUCER).method(apiInput, ACTION, ACTION_DESC);
        var titleLdc = ops(expected).get(178);
        var untouched = methodCode(obfInput.methods.stream().filter(m -> m.name.equals("actionPerformed")).findFirst().orElseThrow());
        var allOldObf = OrdinarySiteEvidence.capture(obfInput);
        producer(bounty, apiStock, apiInput, panel, marker);
        marker(marker, obfStock, obfInput, panel, label);
        assertSame(titleLdc, ops(expected).get(178));
        assertEquals("Target: ", ((LdcInsnNode) titleLdc).cst);
        assertEquals(1L, Arrays.stream(expected.instructions.toArray()).filter(n -> n instanceof MethodInsnNode m
                && m.name.equals("getNameWithLowercaseTypeShort")).count());
        assertArrayEquals(untouched, methodCode(obfInput.methods.stream()
                .filter(m -> m.name.equals("actionPerformed")).findFirst().orElseThrow()));
        var rebound = OrdinarySiteEvidence.rebind(OBF, MARKER, obfInput, allOldObf);
        assertTrue(rebound.stream().allMatch(row -> row.after() >= 0));
        assertTrue(rebound.stream().anyMatch(row -> row.method().equals("<init>") && row.before() == 31 && row.after() == 33));
        assertTrue(rebound.stream().anyMatch(row -> row.method().equals("createMap") && row.before() == 373 && row.after() == 375));
        assertThrows(IllegalArgumentException.class, () -> producer(bounty, apiStock, apiInput, panel, marker));
        assertThrows(IllegalArgumentException.class, () -> marker(marker, obfStock, obfInput, panel, label));
        var badApi = node(input, API, bounty);
        ((LdcInsnNode) ops(bounty.method(badApi, ACTION, ACTION_DESC)).get(178)).cst = "Target:";
        assertThrows(IllegalArgumentException.class, () -> producer(bounty, apiStock, badApi, panel, marker));
        var badMarker = node(input, OBF, marker);
        ((LdcInsnNode) ops(marker.method(badMarker, MAP, "(FF)V")).get(341)).cst = "：";
        assertThrows(IllegalArgumentException.class, () -> marker(marker, obfStock, badMarker, panel, label));
        var badPanel = node(input, OBF, panel);
        var show = badPanel.methods.stream().filter(m -> m.name.equals("showMapMarker")).findFirst().orElseThrow();
        show.instructions.set(ops(show).get(16), new org.objectweb.asm.tree.InsnNode(Opcodes.ACONST_NULL));
        assertThrows(IllegalArgumentException.class, () -> checkPanel(panel, pStock, badPanel, marker));

        byte[] api = encode(input, API, bounty, apiInput), obf = encode(input, OBF, marker, obfInput);
        String outPath = System.getenv("RC9_BOUNTY_OUTPUT");
        if (outPath != null) {
            Path out = Path.of(outPath);
            assertTrue(out.toAbsolutePath().normalize().startsWith(Path.of(System.getProperty("java.io.tmpdir")).toRealPath()));
            Files.createDirectory(out);
            DisplayShadowMain.rewrite(input.resolve(API), out.resolve(API), Map.of(bounty.entry(), api), Map.of());
            DisplayShadowMain.rewrite(input.resolve(OBF), out.resolve(OBF), Map.of(marker.entry(), obf),
                    Map.of(carrierEntry(marker), carrierBytes(marker)));
            OrdinarySiteEvidence.write(out.resolve("ordinary-site-delta.tsv"), rebound);
        }
    }

    private static ClassReader reader(Path dir, String jar, ResolvedClass owner) throws IOException {
        try (var zip = new ZipFile(dir.resolve(jar).toFile()); var in = zip.getInputStream(zip.getEntry(owner.entry()))) {
            return new ClassReader(in);
        }
    }

    private static ClassNode node(Path dir, String jar, ResolvedClass owner) throws IOException {
        return DisplayShadowMain.parse(reader(dir, jar, owner));
    }

    private static byte[] methodCode(MethodNode method) {
        var writer = new ClassWriter(0);
        writer.visit(Opcodes.V17, Opcodes.ACC_PUBLIC, "TestMethod", null, "java/lang/Object", null);
        method.accept(writer);
        return writer.toByteArray();
    }

    private static byte[] encode(Path dir, String jar, ResolvedClass owner, ClassNode edited) throws IOException {
        var writer = new ClassWriter(reader(dir, jar, owner), 0);
        edited.accept(writer);
        var bytes = writer.toByteArray();
        BytecodeVerifier.verify(bytes);
        return bytes;
    }

}
