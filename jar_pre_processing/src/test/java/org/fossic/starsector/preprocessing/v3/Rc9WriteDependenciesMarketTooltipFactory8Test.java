package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.JarWorkspace.API_JAR;
import static org.fossic.starsector.preprocessing.JarWorkspace.OBF_JAR;
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.ByteArrayOutputStream;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Base64;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

final class Rc9WriteDependenciesMarketTooltipFactory8Test {
    private static final String MAP = """
            tiny\t2\t0\tobf\tintermediary
            c\tfixture/MarketTooltipFactory8\tclass_000057
            \tm\t(Z)V\ta\tmethod_000126
            """;

    private record Entry(String id, int ordinal, String original, String translated) {
        String key() { return OBF_JAR + "#" + id; }

        String manifestLine() {
            return String.join("\t", key(), "class_000057", "method_000126", "(Z)V",
                    Integer.toString(ordinal), encode(original), encode(translated));
        }
    }

    private static final Map<String, Entry> VALID_HEADER = new LinkedHashMap<>();
    private static final Map<String, Entry> VALID_STANDALONE = new LinkedHashMap<>();

    static {
        VALID_HEADER.put("000579", new Entry("000579", 53, "in the ", " "));
        VALID_HEADER.put("000580", new Entry("000580", 67, "in hyperspace", " 超空间内"));
        VALID_HEADER.put("000581", new Entry("000581", 79,
                " is a size %s %s colony located ", "是一个规模为 %s 的 %s 殖民地，位于"));
        VALID_HEADER.put("000582", new Entry("000582", 83,
                ". Its current stability is %s.", "。其目前的稳定性为 %s 。"));

        VALID_STANDALONE.put("000585", new Entry("000585", 312, "Available: %s", "库存量： %s"));
        VALID_STANDALONE.put("000587", new Entry("000587", 533, "Maximum demand: %s", "最大需求量： %s"));
        VALID_STANDALONE.put("000588", new Entry("000588", 659,
                "Excess stockpiles: %s units.", "库存过剩： %s 单位。"));
        VALID_STANDALONE.put("000589", new Entry("000589", 677,
                "Local deficit: %s units.", "库存缺口： %s 单位。"));
        VALID_STANDALONE.put("000590", new Entry("000590", 692,
                "Can be bought for %s and sold for %s per unit, assuming a batch of %s units traded.",
                "能以 %s 的价格买进，或以 %s 的价格卖出，按每批交易 %s 单位计算。"));
        VALID_STANDALONE.put("000592", new Entry("000592", 741, "Accessibility: %s", "流通性： %s"));
        VALID_STANDALONE.put("000593", new Entry("000593", 793,
                "Same-faction imports and exports limited to %s units",
                "势力内部的进出口量被限制为 %s 单位"));
        VALID_STANDALONE.put("000594", new Entry("000594", 817,
                "Other imports and exports limited to %s units",
                "其他方向的进出口量被限制为 %s 单位"));
        VALID_STANDALONE.put("000595", new Entry("000595", 850,
                "Market share of exports multiplied by %s", "出口市场份额乘以 %s"));
    }

    @TempDir Path temp;

    @Test
    void acceptsAll13EntriesAndIndependentStandaloneSubset() throws Exception {
        var all = new LinkedHashMap<>(VALID_HEADER);
        all.putAll(VALID_STANDALONE);
        prepare(all);
        String errValidate = captureErr(this::validate);
        String errStandalone = captureErr(() -> Rc9WriteDependencies.requireStandalone(
                OrdinaryShadowMain.readManifest(tiny(), manifest(OBF_JAR), OBF_JAR)));
        assertFalse(errValidate.contains("SS_WARN:"), errValidate);
        assertFalse(errStandalone.contains("SS_WARN:"), errStandalone);

        prepare(VALID_STANDALONE);
        assertFalse(captureErr(this::validate).contains("SS_WARN:"));
    }

    @Test
    void rejectsAnySingleMissingHeaderMemberBeforeBuildStage() throws Exception {
        for (var missingId : VALID_HEADER.keySet()) {
            var partial = new LinkedHashMap<>(VALID_HEADER);
            partial.remove(missingId);
            prepare(partial);
            var output = temp.resolve("release-" + missingId);
            var absent = temp.resolve("not-needed");
            var error = assertThrows(IllegalArgumentException.class,
                    () -> Rc9BuildMain.run(absent, absent, tiny(), tiny(), temp, output));
            assertTrue(error.getMessage().contains("colony-header-location"));
            assertTrue(error.getMessage().contains("#" + missingId));
            assertFalse(Files.exists(output));
            try (var names = Files.list(temp)) {
                assertTrue(names.noneMatch(p -> p.getFileName().toString().startsWith("rc9-v3-")));
            }
            assertThrows(IllegalArgumentException.class, () -> Rc9WriteDependencies.requireStandalone(
                    OrdinaryShadowMain.readManifest(tiny(), manifest(OBF_JAR), OBF_JAR)));
        }
    }

    @Test
    void warnsOnSpacesAndBracesAndRejectsInvalidPlaceholdersOrBlankMembersOnHeaderGroup() throws Exception {
        Map<String, List<String>> warningById = Map.of(
                "000579", List.of("  ", "\u00a0", "在", "{ }"),
                "000580", List.of("超空间内", "  超空间内", "\u00a0超空间内", "{超空间内}"),
                "000581", List.of(
                        "是一个规模为 %s 的 %s 殖民地，位于 ",
                        "是一个规模为 {%s} 的 {%s} 殖民地，位于",
                        "是一个规模为 {%s} 的 {%s} 殖民地，位于 ",
                        "是一个规模为%s的 %s 殖民地，位于"),
                "000582", List.of(
                        "。其目前的稳定性为 %s。",
                        "。其目前的稳定性为 {%s}。",
                        "。其目前的稳定性为%s 。",
                        "。其目前的稳定性为 %s  。"));
        for (var entry : warningById.entrySet()) {
            var orig = VALID_HEADER.get(entry.getKey());
            for (var warnTr : entry.getValue()) {
                var rows = new LinkedHashMap<>(VALID_HEADER);
                rows.put(entry.getKey(), new Entry(orig.id(), orig.ordinal(), orig.original(), warnTr));
                prepare(rows);
                String err = captureErr(this::validate);
                assertTrue(err.contains("SS_WARN: " + OBF_JAR + "#" + entry.getKey()), err);
            }
        }

        Map<String, List<String>> invalidById = Map.of(
                "000579", List.of("", "%s", "100%"),
                "000580", List.of(" ", "%s", "超空间内 100%"),
                "000581", List.of(
                        " ",
                        "是一个规模为 %s 的 %d 殖民地，位于",
                        "是一个规模为 %1$s 的 %1$s 殖民地，位于",
                        "是一个规模为 %s 的 殖民地，位于"),
                "000582", List.of(
                        " ",
                        "。其目前的稳定性为 %d 。",
                        "。其目前的稳定性为 %1$s 。",
                        "。其目前的稳定性为 %2$s 。",
                        "。其目前的稳定性为 %s %s 。",
                        "。其目前的稳定性为 100% %s 。",
                        "。其目前的稳定性未知。"));
        for (var entry : invalidById.entrySet()) {
            var orig = VALID_HEADER.get(entry.getKey());
            for (var badTr : entry.getValue()) {
                var rows = new LinkedHashMap<>(VALID_HEADER);
                rows.put(entry.getKey(), new Entry(orig.id(), orig.ordinal(), orig.original(), badTr));
                prepare(rows);
                var error = assertThrows(IllegalArgumentException.class, this::validate);
                assertTrue(error.getMessage().contains("colony-header-location"), error.getMessage());
                assertTrue(error.getMessage().contains("#" + entry.getKey()), error.getMessage());
            }
        }

        var driftRows = new LinkedHashMap<>(VALID_HEADER);
        var orig580 = VALID_HEADER.get("000580");
        driftRows.put("000580", new Entry(orig580.id(), orig580.ordinal(), "in deep space", orig580.translated()));
        prepare(driftRows);
        assertThrows(IllegalArgumentException.class, this::validate);
    }

    @Test
    void warnsOnHighlightSpacesAndBracesAndRejectsFormatErrorsOnStandaloneEntries() throws Exception {
        Map<String, List<String>> warningById = Map.of(
                "000585", List.of("库存量：%s", "库存量：{%s}", "库存量：  %s"),
                "000587", List.of("最大需求量：%s", "最大需求量：{%s}"),
                "000588", List.of("库存过剩：%s 单位。", "库存过剩： %s单位。", "库存过剩：{%s} 单位。"),
                "000589", List.of("库存缺口：%s 单位。", "库存缺口： {%s} 单位。"),
                "000590", List.of(
                        "能以%s的价格买进，或以 %s 的价格卖出，按每批交易 %s 单位计算。",
                        "能以 %s 的价格买进，或以 %s 的价格卖出，按每批交易 %s单位计算。",
                        "能以 {%s} 的价格买进，或以 {%s} 的价格卖出，交易量如果超过 {%s} 单位，价格将会有所波动。"),
                "000592", List.of("流通性：%s", "流通性：\u00a0%s", "流通性：{%s}"),
                "000593", List.of("势力内部的进出口量被限制为%s 单位", "势力内部的进出口量被限制为 {%s} 单位"),
                "000594", List.of("其他方向的进出口量被限制为 %s单位", "其他方向的进出口量被限制为 {%s} 单位"),
                "000595", List.of("出口市场份额乘以%s", "出口市场份额乘以 {%s}", "出口市场份额 {%s}"));
        for (var entry : warningById.entrySet()) {
            var orig = VALID_STANDALONE.get(entry.getKey());
            for (var warnTr : entry.getValue()) {
                var rows = new LinkedHashMap<>(VALID_STANDALONE);
                rows.put(entry.getKey(), new Entry(orig.id(), orig.ordinal(), orig.original(), warnTr));
                prepare(rows);
                String err = captureErr(this::validate);
                assertTrue(err.contains("SS_WARN: " + OBF_JAR + "#" + entry.getKey()), err);
            }
        }

        Map<String, List<String>> invalidById = Map.of(
                "000585", List.of(" ", "库存量： %d", "库存量： %2$s"),
                "000587", List.of("最大需求量： %d", "最大需求量： 100% %s"),
                "000588", List.of("库存过剩： %s %s 单位。"),
                "000590", List.of(
                        "能以 %s 的价格买进，或以 %s 的价格卖出。",
                        "能以 %1$s 的价格买进，或以 %2$s 的价格卖出，按每批交易 %2$s 单位计算。"),
                "000593", List.of("势力内部的进出口量被限制为 %s 单位 %s"),
                "000594", List.of("其他方向的进出口量被限制为"),
                "000595", List.of("出口市场份额乘以 %d"));
        for (var entry : invalidById.entrySet()) {
            var orig = VALID_STANDALONE.get(entry.getKey());
            for (var badTr : entry.getValue()) {
                var rows = new LinkedHashMap<>(VALID_STANDALONE);
                rows.put(entry.getKey(), new Entry(orig.id(), orig.ordinal(), orig.original(), badTr));
                prepare(rows);
                var error = assertThrows(IllegalArgumentException.class, this::validate);
                assertTrue(error.getMessage().contains("market-tooltip-8"), error.getMessage());
                assertTrue(error.getMessage().contains("#" + entry.getKey()), error.getMessage());
            }
        }
    }

    @Test
    void acceptsValidIndexedWidthAndEscapedPercentOnHeaderAndStandalone() throws Exception {
        var rows = new LinkedHashMap<>(VALID_HEADER);
        rows.put("000581", new Entry("000581", 79, VALID_HEADER.get("000581").original(),
                "是一个规模为 %2$s 的 %1$s 殖民地，位于"));
        rows.put("000582", new Entry("000582", 83, VALID_HEADER.get("000582").original(),
                "。其目前的稳定性为 %3$40s 。（100%%）"));
        rows.put("000590", new Entry("000590", 692, VALID_STANDALONE.get("000590").original(),
                "能以 %3$s 单位为基准，按 %1$s 买进、 %2$40s 卖出（100%%）。"));
        rows.put("000595", new Entry("000595", 850, VALID_STANDALONE.get("000595").original(),
                "出口市场份额乘以 %1$s"));
        prepare(rows);
        String err = captureErr(this::validate);
        assertFalse(err.contains("SS_WARN:"), err);

        // After two explicit arguments a plain %s would reuse the first one.
        rows.put("000582", VALID_HEADER.get("000582"));
        prepare(rows);
        var error = assertThrows(IllegalArgumentException.class, this::validate);
        assertTrue(error.getMessage().contains("#000582"));
    }

    @FunctionalInterface
    private interface ThrowingRunnable {
        void run() throws Exception;
    }

    private static String captureErr(ThrowingRunnable action) throws Exception {
        var previous = System.err;
        var buffer = new ByteArrayOutputStream();
        try {
            System.setErr(new PrintStream(buffer, true, StandardCharsets.UTF_8));
            assertDoesNotThrow(action::run);
            return buffer.toString(StandardCharsets.UTF_8);
        } finally {
            System.setErr(previous);
        }
    }

    private void prepare(Map<String, Entry> rows) throws Exception {
        Files.writeString(tiny(), MAP);
        Files.writeString(manifest(API_JAR), "");
        Files.write(manifest(OBF_JAR), rows.values().stream().map(Entry::manifestLine).toList());
    }

    private void validate() throws Exception {
        Rc9WriteDependencies.validate(OrdinaryShadowMain.readManifest(tiny(), manifest(API_JAR), API_JAR),
                OrdinaryShadowMain.readManifest(tiny(), manifest(OBF_JAR), OBF_JAR));
    }

    private Path tiny() { return temp.resolve("map.tiny"); }
    private Path manifest(String jar) { return temp.resolve(jar + ".writes.tsv"); }

    private static String encode(String value) {
        return Base64.getEncoder().encodeToString(value.getBytes(StandardCharsets.UTF_8));
    }
}
