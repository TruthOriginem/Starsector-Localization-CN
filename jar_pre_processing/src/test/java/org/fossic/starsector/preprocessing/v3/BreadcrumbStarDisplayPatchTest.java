package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.BreadcrumbStarDisplayPatch.*;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.parse;
import static org.junit.jupiter.api.Assertions.*;
import static org.junit.jupiter.api.Assumptions.assumeTrue;

import java.lang.reflect.Proxy;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.regex.Pattern;
import java.util.zip.ZipFile;
import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.fossic.starsector.preprocessing.v3.OrdinaryShadowMain.LiteralChange;
import org.junit.jupiter.api.Test;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.VarInsnNode;

class BreadcrumbStarDisplayPatchTest {
    private static final String PREFIX = "starfarer.api.jar#";
    private static final Map<Integer, String> KEYS = Map.of(9, PREFIX + "005864", 21, PREFIX + "005867", 27, PREFIX + "005869");

    @Test void onlyTheThreeOriginalTypeReturnsAreWritable() {
        KEYS.forEach((at, key) -> {
            checkOrdinaryBinding(key, SOURCE, "getStarTypeName", STAR_DESC, at);
            checkOrdinaryBinding(key, OWNER, "method_001534", STAR_DESC, at);
            for (int wrong : List.of(at - 3, 5, 9, 13, 21, 27)) {
                if (wrong != at) assertThrows(IllegalArgumentException.class,
                        () -> checkOrdinaryBinding(key, SOURCE, "getStarTypeName", STAR_DESC, wrong));
            }
            assertThrows(IllegalArgumentException.class, () -> checkOrdinaryBinding(key, SOURCE, "getStarTypeName", "()V", at));
            assertThrows(IllegalArgumentException.class, () -> checkOrdinaryBinding(key, "other", "getStarTypeName", STAR_DESC, at));
            assertThrows(IllegalArgumentException.class, () -> checkOrdinaryBinding(PREFIX + "005863", SOURCE, "getStarTypeName", STAR_DESC, at));
        });
        for (String name : List.of("getStarTypeName", "getStarColorName", "cn$starClueName", "cn$starArticle",
                "cn$starColor", "cn$starTypeLabel", "patch_starTypeLabel", "method_001533", "method_001534")) {
            assertThrows(IllegalArgumentException.class, () -> checkOrdinaryBinding(PREFIX + "005855", SOURCE, name, STAR_DESC, 6));
        }
        for (int at : List.of(147, 179, 192, 193)) assertThrows(IllegalArgumentException.class,
                () -> checkOrdinaryBinding(PREFIX + "005846", OWNER, "method_001531", LOCATION_DESC, at));
        checkOrdinaryBinding(PREFIX + "005852", SOURCE, "getLocationDescription", LOCATION_DESC, 202);
    }

    @Test void typeLabelsMustNotMergeCountsWithColorsOrOtherTypes() {
        checkLabels(Map.of());
        checkLabels(Map.of(KEYS.get(9), new LiteralChange("dwarf", "矮星"),
                KEYS.get(21), new LiteralChange("giant", "巨星"), KEYS.get(27), new LiteralChange("supergiant", "超巨星")));
        for (String bad : List.of("", " ", "红", "中子", "orange", "supergiant", "矮星")) {
            assertThrows(IllegalArgumentException.class, () -> checkLabels(Map.of(
                    KEYS.get(9), new LiteralChange("dwarf", "矮星"), KEYS.get(21), new LiteralChange("giant", bad))));
        }
    }

    @Test void articleIsStrippedOnlyAtTheChineseCluePrefix() {
        for (String article : List.of("a", "an", "一颗", "")) {
            String text = "，位于一个拥有" + article + " 橙主星的星系内";
            assertEquals("，位于一个拥有橙主星的星系内", text.replaceFirst(ARTICLE, "$1"));
            assertEquals("名字" + text, ("名字" + text).replaceFirst(ARTICLE, "$1"));
        }
        String english = "a system with an orange primary star ";
        assertEquals(english, english.replaceFirst(ARTICLE, "$1"));
    }

    @Test void windowsRc10CleansOnlyTheClueBeforeAppendingNames() throws Exception {
        var reader = stockReader();
        var map = symbols();
        var overlay = parse(reader);
        var location = map.method(overlay, "method_001531", LOCATION_DESC);
        var before = ops(location);
        apply(map, parse(reader), overlay);
        var after = ops(location);
        // Only the non-null clue's valueOf is replaced. Even a player name beginning
        // with the complete Chinese template must never be passed to replaceFirst.
        assertEquals(213, after.size());
        assertEquals(before.subList(0, 192), after.subList(0, 192));
        assertEquals(9, ((VarInsnNode) after.get(191)).var);
        assertEquals(ARTICLE, ((LdcInsnNode) after.get(192)).cst);
        assertEquals("$1", ((LdcInsnNode) after.get(193)).cst);
        assertEquals("replaceFirst", ((MethodInsnNode) after.get(194)).name);
        assertEquals(before.subList(193, 211), after.subList(195, 213));
        assertEquals(5, ((VarInsnNode) after.get(196)).var);
        assertEquals("getNameWithLowercaseType", ((MethodInsnNode) after.get(205)).name);
    }

    @Test void windowsRc10StockRejectsDriftAndReapplication() throws Exception {
        var reader = stockReader();
        var map = symbols();
        var stock = parse(reader);
        var overlay = parse(reader);
        var before = OrdinarySiteEvidence.capture(overlay);
        apply(map, stock, overlay);
        emit(reader, overlay);
        assertEquals(stock.methods.size(), overlay.methods.size());
        var callers = overlay.methods.stream().flatMap(m -> ops(m).stream()
                .filter(i -> i instanceof MethodInsnNode call && SOURCE.equals(call.owner) && STAR_DESC.equals(call.desc))
                .map(i -> m.name + ":" + ((MethodInsnNode) i).name)).sorted().toList();
        assertEquals(List.of("getLocationDescription:getStarColorName", "getLocationDescription:getStarTypeName",
                "getTypeAndColorCounts:getStarColorName", "getTypeAndColorCounts:getStarTypeName"), callers);
        var sites = OrdinarySiteEvidence.rebind("starfarer.api.jar", OWNER, overlay, before);
        for (var site : sites) {
            if (site.method().equals("getStarTypeName") && KEYS.containsKey(site.before())) assertEquals(site.before(), site.after());
            if (site.method().equals("getLocationDescription")) {
                assertEquals(site.before() < 192 ? site.before() : site.before() + 2, site.after());
            }
        }
        assertThrows(IllegalArgumentException.class, () -> apply(map, stock, overlay));
        for (String name : List.of("getStarTypeName", "getStarColorName")) {
            var changed = parse(reader);
            var method = changed.methods.stream().filter(m -> name.equals(m.name)).findFirst().orElseThrow();
            ((LdcInsnNode) ops(method).get(6)).cst = "drift";
            assertThrows(IllegalArgumentException.class, () -> apply(map, stock, changed));
        }
        var changed = parse(reader);
        var location = changed.methods.stream().filter(m -> m.name.equals("getLocationDescription")).findFirst().orElseThrow();
        ((MethodInsnNode) ops(location).get(192)).name = "drift";
        assertThrows(IllegalArgumentException.class, () -> apply(map, stock, changed));
    }

    private record Star(String id, String english, String chinese, String type, String color) {}
    private static final List<Star> STARS = List.of(
            new Star("star_neutron", "Neutron Star", "中子星", null, "中子"),
            new Star("star_yellow", "Yellow Star", "黄矮星", null, "黄"),
            new Star("star_orange", "Orange Star", "橙矮星", null, "橙"),
            new Star("star_white", "White Dwarf", "白矮星", "矮星", "白"),
            new Star("star_red_dwarf", "Red Dwarf", "红矮星", "矮星", "红"),
            new Star("star_browndwarf", "Brown Dwarf", "褐矮星", "矮星", "褐"),
            new Star("star_blue_giant", "Blue Giant", "蓝巨星", "巨星", "蓝"),
            new Star("star_orange_giant", "Orange Giant", "橙巨星", "巨星", "橙"),
            new Star("star_red_giant", "Red Giant", "红巨星", "巨星", "红"),
            new Star("star_blue_supergiant", "Blue Supergiant", "蓝超巨星", "超巨星", "蓝"),
            new Star("star_red_supergiant", "Red Supergiant", "红超巨星", "超巨星", "红"));

    @Test void chineseNamesMatchExactlyOneStockBucketAndKeepTheColor() {
        for (var star : STARS) {
            var matches = BUCKETS.stream().filter(b -> star.chinese().matches(b.predicate())).toList();
            assertEquals(1, matches.size(), star.id());
            var bucket = matches.get(0);
            assertTrue(star.english().toLowerCase(Locale.ROOT).endsWith(bucket.english()), star.id());
            assertEquals(star.color(), star.chinese().replaceAll(bucket.suffix(), ""), star.id());
        }
        for (String name : List.of("黑洞", "虫洞星", "蓝巨星群", "暗红矮星")) {
            assertTrue(BUCKETS.stream().noneMatch(b -> name.matches(b.predicate())), name);
        }
    }

    @Test void windowsRc10ClassifiesEveryStarWithoutReadingPlanetIds() throws Exception {
        var reader = stockReader();
        var root = Path.of(System.getProperty("starClue.stock"));
        assertNames(root.resolve("data/config/planets.json"), false);
        assertNames(Path.of(System.getProperty("starClue.localized", "../localization/data/config/planets.json")), true);
        var overlay = parse(reader);
        apply(symbols(), parse(reader), overlay);
        var types = ops(overlay.methods.stream().filter(m -> m.name.equals("getStarTypeName")).findFirst().orElseThrow());
        // Exercise the actual return operands with independent sample translations.
        Map.of(9, "矮星", 21, "巨星", 27, "超巨星").forEach((at, label) -> ((LdcInsnNode) types.get(at)).cst = label);
        var bytes = emit(reader, overlay);
        try (var files = Files.list(root)) {
            var jars = files.filter(p -> p.toString().endsWith(".jar")).toList();
            var urls = new URL[jars.size()];
            for (int i = 0; i < urls.length; i++) urls[i] = jars.get(i).toUri().toURL();
            try (var loader = new URLClassLoader(urls, ClassLoader.getPlatformClassLoader()) {
                Class<?> patched() { return defineClass(SOURCE.replace('/', '.'), bytes, 0, bytes.length); }
            }) {
                var cls = loader.patched();
                var planet = loader.loadClass("com.fs.starfarer.api.campaign.PlanetAPI");
                var spec = loader.loadClass("com.fs.starfarer.api.campaign.PlanetSpecAPI");
                for (var star : STARS) {
                    checkStar(cls, planet, spec, star.chinese(), star.type(), star.color());
                    checkStar(cls, planet, spec, star.english(), star.type(), star.english().split(" ")[0].toLowerCase(Locale.ROOT));
                }
                checkStar(cls, planet, spec, "Violet Supergiant", "超巨星", "violet");
                checkStar(cls, planet, spec, "Red Dwarf Star", "矮星", "red star");
                checkStar(cls, planet, spec, "虫洞星", null, null);
                checkStar(cls, planet, spec, "黑洞", null, null);
            }
        }
    }

    private static void assertNames(Path path, boolean chinese) throws Exception {
        var pattern = Pattern.compile("(?m)^\\s*\"(star_[a-z_]+)\"\\s*:\\s*\\{\\s*\"name\"\\s*:\\s*\"([^\"]+)\"");
        var matcher = pattern.matcher(Files.readString(path, StandardCharsets.UTF_8));
        var names = new HashMap<String, String>();
        while (matcher.find()) assertNull(names.put(matcher.group(1), matcher.group(2)));
        assertEquals(STARS.size(), names.size());
        for (var star : STARS) assertEquals(chinese ? star.chinese() : star.english(), names.get(star.id()), star.id());
    }

    private static void checkStar(Class<?> cls, Class<?> planet, Class<?> spec, String name, String type, String color) throws Exception {
        var object = getter(planet, "getSpec", getter(spec, "getName", name));
        assertEquals(type, cls.getMethod("getStarTypeName", planet).invoke(null, object), name);
        assertEquals(color, cls.getMethod("getStarColorName", planet).invoke(null, object), name);
    }

    private static Object getter(Class<?> api, String name, Object value) {
        return Proxy.newProxyInstance(api.getClassLoader(), new Class<?>[]{api}, (obj, method, args) -> {
            assertEquals(name, method.getName());
            return value;
        });
    }

    private static ClassReader stockReader() throws Exception {
        String game = System.getProperty("starClue.stock");
        assumeTrue(game != null && !game.isBlank());
        try (var jar = new ZipFile(Path.of(game, "starfarer.api.jar").toFile())) {
            return new ClassReader(jar.getInputStream(jar.getEntry(SOURCE + ".class")));
        }
    }

    private static DisplayShadowMain.ResolvedClass symbols() throws Exception {
        return DisplayShadowMain.Symbols.load(Path.of("../data/mappings/jar/tiny/0.98.5a-RC10/windows/display/starfarer.api.jar.tiny")).owner(OWNER);
    }

    private static byte[] emit(ClassReader reader, ClassNode node) {
        var writer = new ClassWriter(reader, 0);
        node.accept(writer);
        byte[] bytes = writer.toByteArray();
        BytecodeVerifier.verify(bytes);
        return bytes;
    }
}
