package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.BountyMapTargetDisplayPatch.*;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.junit.jupiter.api.Assertions.*;
import static org.junit.jupiter.api.Assumptions.assumeTrue;

import java.io.IOException;
import java.lang.reflect.Proxy;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Base64;
import java.util.Comparator;
import java.util.List;
import java.util.Set;
import java.util.zip.ZipFile;
import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ResolvedClass;
import org.fossic.starsector.preprocessing.v3.DisplayShadowMain.Symbols;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.VarInsnNode;

class BountyMapTargetDisplayPatchTest {
    private static final String API = "starfarer.api.jar";
    private static final String OBF = "starfarer_obf.jar";

    @Test
    void onlyTheNewKeyCanWriteTheExactPrefixSite() {
        checkOrdinaryBinding(KEY, PRODUCER, ACTION, ACTION_DESC, 178);
        checkOrdinaryBinding(KEY, "com/fs/starfarer/api/impl/campaign/missions/cb/BaseCustomBounty",
                "callAction", ACTION_DESC, 178);
        assertThrows(IllegalArgumentException.class, () -> checkOrdinaryBinding(KEY, PRODUCER, ACTION, ACTION_DESC, 177));
        assertThrows(IllegalArgumentException.class,
                () -> checkOrdinaryBinding("starfarer.api.jar#004976", PRODUCER, ACTION, ACTION_DESC, 178));
        assertThrows(IllegalArgumentException.class,
                () -> checkOrdinaryBinding("starfarer.api.jar#004976", PRODUCER, ACTION, ACTION_DESC, 177));
        assertThrows(IllegalArgumentException.class,
                () -> checkOrdinaryBinding("starfarer.api.jar#999998", PRODUCER, ACTION, ACTION_DESC, 178));
        assertDoesNotThrow(() -> checkOrdinaryBinding("starfarer_obf.jar#004976",
                "shadow/starfarer_obf/class_000551", "method_000917", "()V", 8));
    }

    @Test
    void ordinaryPrefixKeepsTheNativeHighlightDelimiter() {
        checkPrefix(null);
        checkPrefix(new OrdinaryShadowMain.LiteralChange("Target: ", "悬赏目标: "));
        assertThrows(IllegalArgumentException.class,
                () -> checkPrefix(new OrdinaryShadowMain.LiteralChange("Target:", "目标: ")));
        for (String text : List.of("", ": ", "  : ", "目标： ", "目标:", "目标: : ")) {
            assertThrows(IllegalArgumentException.class,
                    () -> checkPrefix(new OrdinaryShadowMain.LiteralChange("Target: ", text)), text);
        }
    }

    /** RC9_BOUNTY_INPUT points at the isolated RC10 structure stage, before display and ordinary writes. */
    @Test
    void onlyOrdinaryWritesThePrefix(@TempDir Path temp) throws Exception {
        var stock = stockDir();
        var input = Path.of(System.getenv("RC9_BOUNTY_INPUT"));
        var maps = Path.of(System.getenv("RC9_BOUNTY_MAPPINGS"));
        var bounty = Symbols.load(maps.resolve(API + ".tiny")).owner(PRODUCER);
        var base = node(stock, API, bounty);
        var target = node(input, API, bounty);
        var before = encode(target);
        var snapshot = OrdinarySiteEvidence.capture(target);
        var action = bounty.method(target, ACTION, ACTION_DESC);
        var prefix = (LdcInsnNode) ops(action).get(178);
        producer(bounty, base, target);
        assertSame(prefix, ops(action).get(178));
        assertEquals("Target: ", prefix.cst);
        assertArrayEquals(before, encode(target), "display preflight must be read-only");
        var sites = OrdinarySiteEvidence.rebind(API, PRODUCER, target, snapshot);
        assertTrue(sites.stream().allMatch(row -> row.before() == row.after()));
        assertEquals(1, sites.stream().filter(row -> row.before() == 178 && row.source().equals("Target: ")
                && row.method().equals("callAction") && row.descriptor().equals(ACTION_DESC)).count());

        var baseline = Files.copy(input.resolve(API), Files.createDirectory(temp.resolve("patched")).resolve(API));
        var output = Files.createDirectory(temp.resolve("ordinary"));
        var manifest = temp.resolve("writes.tsv");
        Files.writeString(manifest, String.join("\t", KEY, PRODUCER, ACTION, ACTION_DESC, "178",
                base64("Target: "), base64("目标: ")) + "\n", StandardCharsets.UTF_8);
        assertEquals(1, OrdinaryShadowMain.run(baseline, maps.resolve(API + ".tiny"), manifest, output.resolve(API)));
        var written = node(output, API, bounty);
        BytecodeVerifier.verify(encode(written));
        var translated = (LdcInsnNode) ops(bounty.method(written, ACTION, ACTION_DESC)).get(178);
        assertEquals("目标: ", translated.cst);
        assertThrows(IllegalArgumentException.class, () -> producer(bounty, base, written));
        translated.cst = "Target: ";
        assertArrayEquals(before, encode(written), "only the ordinary prefix operand changed");
        prefix.cst = "Target:";
        assertThrows(IllegalArgumentException.class, () -> producer(bounty, base, target));
        prefix.cst = "Target: ";
        ((MethodInsnNode) ops(action).get(175)).name = "getOtherCenter";
        assertThrows(IllegalArgumentException.class, () -> producer(bounty, base, target));
        assertEquals("Target: ", prefix.cst);
        checkNativePath(stock, input, Symbols.load(maps.resolve(OBF + ".tiny")));
    }

    private static String base64(String text) {
        return Base64.getEncoder().encodeToString(text.getBytes(StandardCharsets.UTF_8));
    }

    private static void checkNativePath(Path stock, Path input, Symbols maps) throws IOException {
        var panel = maps.owner("shadow/starfarer_obf/class_000573");
        var marker = maps.owner("shadow/starfarer_obf/class_000282");
        var nativePanel = node(input, OBF, panel);
        var nativeMarker = node(input, OBF, marker);
        assertArrayEquals(encode(node(stock, OBF, panel)), encode(nativePanel));
        assertArrayEquals(encode(node(stock, OBF, marker)), encode(nativeMarker));
        var show = ops(nativePanel.methods.stream().filter(m -> m.name.equals("showMapMarker")).findFirst().orElseThrow());
        assertEquals(marker.source(), ((MethodInsnNode) show.get(20)).owner);
        assertEquals(1, ((VarInsnNode) show.get(10)).var);
        assertEquals(2, ((VarInsnNode) show.get(11)).var);
        var ctor = ops(nativeMarker.methods.stream().filter(m -> m.name.equals("<init>")).findFirst().orElseThrow());
        var map = ops(marker.method(nativeMarker, "method_000491", "(FF)V"));
        var action = ops(nativeMarker.methods.stream().filter(m -> m.name.equals("actionPerformed")).findFirst().orElseThrow());
        assertEquals(1, ((VarInsnNode) ctor.get(18)).var);
        assertEquals(2, ((VarInsnNode) ctor.get(21)).var);
        assertEquals(7, ((VarInsnNode) ctor.get(12)).var);
        assertEquals("Location marker.", ((LdcInsnNode) ctor.get(31)).cst);
        assertEquals("show intel", ((LdcInsnNode) map.get(373)).cst);
        var title = ((FieldInsnNode) ctor.get(22)).name;
        for (int i : new int[] {318, 320, 333, 340, 345, 348}) assertEquals(title, ((FieldInsnNode) map.get(i)).name);
        assertEquals("(Ljava/lang/String;)Ljava/lang/String;", ((MethodInsnNode) map.get(319)).desc);
        for (int i : new int[] {341, 349}) assertEquals(":", ((LdcInsnNode) map.get(i)).cst);
        assertEquals("contains", ((MethodInsnNode) map.get(342)).name);
        assertEquals("indexOf", ((MethodInsnNode) map.get(350)).name);
        assertEquals("substring", ((MethodInsnNode) map.get(351)).name);
        assertEquals("highlightFirst", ((MethodInsnNode) map.get(358)).name);
        assertEquals(((FieldInsnNode) ctor.get(19)).name, ((FieldInsnNode) action.get(13)).name);
        assertEquals(title, ((FieldInsnNode) action.get(17)).name);
        assertEquals(((FieldInsnNode) ctor.get(13)).name, ((FieldInsnNode) action.get(21)).name);
        assertTrue(((MethodInsnNode) action.get(22)).owner.endsWith("/IntelMarkerIntel"));
        // addIntel, showCore and the close listener receive the same object, never the title as an ID.
        assertEquals("addIntel", ((MethodInsnNode) action.get(27)).name);
        assertEquals("showCore", ((MethodInsnNode) action.get(38)).name);
        for (int i : new int[] {23, 26, 32, 36}) assertEquals(3, ((VarInsnNode) action.get(i)).var);
    }

    /** Exercise real RC10 storage and the comparator without initializing the campaign or rendering UI. */
    @Test
    @SuppressWarnings("unchecked")
    void equalTitlesKeepIndependentLocationsAndTags() throws Exception {
        var dir = stockDir();
        var urls = new ArrayList<URL>();
        for (String file : List.of(API, OBF, "fs.common_obf.jar", "lwjgl.jar", "lwjgl_util.jar", "json.jar"))
            urls.add(dir.resolve(file).toUri().toURL());
        try (var loader = new URLClassLoader(urls.toArray(URL[]::new), ClassLoader.getPlatformClassLoader())) {
            var token = loader.loadClass("com.fs.starfarer.api.campaign.SectorEntityToken");
            var map = loader.loadClass("com.fs.starfarer.api.ui.SectorMapAPI");
            var intel = loader.loadClass("com.fs.starfarer.api.impl.campaign.missions.hub.IntelMarkerIntel");
            var repo = loader.loadClass("com.fs.util.container.repo.ObjectRepository");
            var comparator = loader.loadClass("com.fs.starfarer.campaign.comms.v2.IntelManager$1")
                    .getDeclaredConstructors()[0];
            comparator.setAccessible(true);
            var store = repo.getConstructor().newInstance();
            for (String title : List.of("目标: 目标: 星系", "目标: " + "同名星系".repeat(5) + "同...")) {
                var locations = new ArrayList<Object>();
                var items = new ArrayList<Object>();
                for (int i = 0; i < 2; i++) {
                    var loc = Proxy.newProxyInstance(loader, new Class<?>[] {token}, (p, m, a) -> null);
                    locations.add(loc);
                    var item = intel.getConstructors()[0].newInstance(null, loc, "icon", title, "text", Set.of("tag" + i));
                    assertEquals(title, intel.getMethod("getSortString").invoke(item));
                    assertTrue((boolean) repo.getMethod("add", Object.class).invoke(store, item));
                    items.add(item);
                }
                var list = (List<?>) repo.getMethod("getList", Class.class).invoke(store, intel);
                assertEquals(items, list);
                var sorted = new ArrayList<Object>(list);
                sorted.sort((Comparator<Object>) comparator.newInstance(null, list));
                assertEquals(List.of(items.get(1), items.get(0)), sorted, "same title and timestamp: reverse list index");
                for (var item : sorted) {
                    int i = items.indexOf(item);
                    assertSame(locations.get(i), intel.getMethod("getMapLocation", map).invoke(item, (Object) null));
                    var tags = (Set<?>) intel.getMethod("getIntelTags", map).invoke(item, (Object) null);
                    assertTrue(tags.contains("tag" + i));
                    assertFalse(tags.contains("tag" + (1 - i)));
                    assertTrue((boolean) repo.getMethod("remove", Object.class).invoke(store, item));
                    assertEquals(i, repo.getMethod("size").invoke(store));
                }
            }
        }
    }

    private static Path stockDir() {
        var path = System.getenv("RC9_BOUNTY_STOCK");
        assumeTrue(path != null, "requires RC10 stock");
        return Path.of(path);
    }

    private static ClassNode node(Path dir, String jar, ResolvedClass owner) throws IOException {
        try (var zip = new ZipFile(dir.resolve(jar).toFile()); var in = zip.getInputStream(zip.getEntry(owner.entry()))) {
            return DisplayShadowMain.parse(new ClassReader(in));
        }
    }

    private static byte[] encode(ClassNode node) {
        var writer = new ClassWriter(0);
        node.accept(writer);
        return writer.toByteArray();
    }
}
