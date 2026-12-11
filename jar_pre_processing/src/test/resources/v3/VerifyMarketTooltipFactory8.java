import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeSet;
import java.util.zip.ZipFile;
import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodNode;

public class VerifyMarketTooltipFactory8 {
    private static final String MTF8_ENTRY = "com/fs/starfarer/campaign/command/MarketTooltipFactory$8.class";
    private static final String MTF7_ENTRY = "com/fs/starfarer/campaign/command/MarketTooltipFactory$7.class";
    private static final List<String> ALL_JARS = List.of(
            "starfarer.api.jar", "starfarer_obf.jar", "fs.common_obf.jar", "fs.sound_obf.jar");

    private record TargetLdc(String key, int ordinal, String baseLiteral, String candLiteral) {}

    private static final List<TargetLdc> TARGET_13 = List.of(
            new TargetLdc("starfarer_obf.jar#000579", 53, "in the ", " "),
            new TargetLdc("starfarer_obf.jar#000580", 67, "in hyperspace", " 超空间内"),
            new TargetLdc("starfarer_obf.jar#000581", 79,
                    " is a size %s %s colony located ", "是一个规模为 %s 的 %s 殖民地，位于"),
            new TargetLdc("starfarer_obf.jar#000582", 83,
                    ". Its current stability is %s.", "。其目前的稳定性为 %s 。"),
            new TargetLdc("starfarer_obf.jar#000585", 312, "Available: %s", "库存量： %s"),
            new TargetLdc("starfarer_obf.jar#000587", 533, "Maximum demand: %s", "最大需求量： %s"),
            new TargetLdc("starfarer_obf.jar#000588", 659,
                    "Excess stockpiles: %s units.", "库存过剩： %s 单位。"),
            new TargetLdc("starfarer_obf.jar#000589", 677,
                    "Local deficit: %s units.", "库存缺口： %s 单位。"),
            new TargetLdc("starfarer_obf.jar#000590", 692,
                    "Can be bought for %s and sold for %s per unit, assuming a batch of %s units traded.",
                    "能以 %s 的价格买进，或以 %s 的价格卖出，按每批交易 %s 单位计算。"),
            new TargetLdc("starfarer_obf.jar#000592", 741, "Accessibility: %s", "流通性： %s"),
            new TargetLdc("starfarer_obf.jar#000593", 793,
                    "Same-faction imports and exports limited to %s units",
                    "势力内部的进出口量被限制为 %s 单位"),
            new TargetLdc("starfarer_obf.jar#000594", 817,
                    "Other imports and exports limited to %s units",
                    "其他方向的进出口量被限制为 %s 单位"),
            new TargetLdc("starfarer_obf.jar#000595", 850,
                    "Market share of exports multiplied by %s",
                    "出口市场份额乘以 %s"));

    private static final Map<Integer, String> PRESERVED_5_NEIGHBORS = Map.of(
            176, "收益补正：",
            206, " 的生产 & 流通性",
            518, "无本地需求。",
            718, "殖民地的流通性",
            873, "势力内部贸易不会提高市场份额或出口收益。");

    private static final Map<Integer, String> PRESERVED_MTF7 = Map.of(
            112, "同势力进出口限额：%s 单位",
            136, "跨势力进出口限额：%s 单位",
            169, "出口市场份额修正：%s",
            192, "势力内部贸易不会提高市场份额或出口收益。");

    static void check(boolean ok, String msg) {
        if (!ok) throw new AssertionError(msg);
    }

    static byte[] readEntry(Path jar, String entry) throws Exception {
        try (var zf = new ZipFile(jar.toFile());
             InputStream is = zf.getInputStream(Objects.requireNonNull(zf.getEntry(entry), entry))) {
            return is.readAllBytes();
        }
    }

    static Set<String> changedEntries(Path baseJar, Path candJar) throws Exception {
        Set<String> changed = new TreeSet<>();
        try (var zb = new ZipFile(baseJar.toFile()); var zc = new ZipFile(candJar.toFile())) {
            Set<String> namesB = new LinkedHashSet<>();
            for (var e = zb.entries(); e.hasMoreElements();) namesB.add(e.nextElement().getName());
            Set<String> namesC = new LinkedHashSet<>();
            for (var e = zc.entries(); e.hasMoreElements();) namesC.add(e.nextElement().getName());
            check(namesB.equals(namesC), "Archive entry set mismatch for " + baseJar.getFileName());
            for (String n : namesB) {
                try (var ib = zb.getInputStream(zb.getEntry(n)); var ic = zc.getInputStream(zc.getEntry(n))) {
                    if (!Arrays.equals(ib.readAllBytes(), ic.readAllBytes())) changed.add(n);
                }
            }
        }
        return changed;
    }

    static List<AbstractInsnNode> ops(MethodNode m) {
        List<AbstractInsnNode> list = new ArrayList<>();
        for (var n = m.instructions.getFirst(); n != null; n = n.getNext()) {
            if (n.getOpcode() >= 0) list.add(n);
        }
        return list;
    }

    static MethodNode findCreateImpl(ClassNode cn) {
        for (var m : cn.methods) {
            if ("createImpl".equals(m.name) && "(Z)V".equals(m.desc)) return m;
        }
        throw new AssertionError("missing createImpl(Z)V in " + cn.name);
    }

    static ClassNode parse(byte[] bytes) {
        var cn = new ClassNode();
        new ClassReader(bytes).accept(cn, 0);
        return cn;
    }

    static byte[] canonical(ClassNode cn) {
        var cw = new ClassWriter(0);
        cn.accept(cw);
        return cw.toByteArray();
    }

    public static void main(String[] args) throws Exception {
        Path baseDir = Path.of(args[0]);
        Path candDir = Path.of(args[1]);
        Path outTsv = Path.of(args[2]);

        for (String jar : ALL_JARS) {
            Set<String> changed = changedEntries(baseDir.resolve(jar), candDir.resolve(jar));
            if ("starfarer_obf.jar".equals(jar)) {
                check(changed.equals(Set.of(MTF8_ENTRY)),
                        "Expected only MarketTooltipFactory$8.class changed, got: " + changed);
            } else {
                check(changed.isEmpty(), "Expected 0 changes in " + jar + ", got: " + changed);
            }
        }

        byte[] baseMtf8 = readEntry(baseDir.resolve("starfarer_obf.jar"), MTF8_ENTRY);
        byte[] candMtf8 = readEntry(candDir.resolve("starfarer_obf.jar"), MTF8_ENTRY);
        BytecodeVerifier.verify(candMtf8);

        ClassNode baseCn = parse(baseMtf8);
        ClassNode candCn = parse(candMtf8);
        List<String> baseMethods = baseCn.methods.stream().map(m -> m.name + m.desc).toList();
        List<String> candMethods = candCn.methods.stream().map(m -> m.name + m.desc).toList();
        check(baseMethods.equals(candMethods), "Method signatures changed: " + baseMethods + " vs " + candMethods);

        List<AbstractInsnNode> baseOps = ops(findCreateImpl(baseCn));
        List<AbstractInsnNode> candOps = ops(findCreateImpl(candCn));
        check(baseOps.size() == candOps.size(),
                "Opcode count mismatch: " + baseOps.size() + " != " + candOps.size());

        List<String> reportLines = new ArrayList<>();
        reportLines.add("key\tordinal\tbase_literal\tcandidate_literal\tstatus");

        Map<Integer, TargetLdc> byOrdinal = new LinkedHashMap<>();
        for (TargetLdc t : TARGET_13) {
            byOrdinal.put(t.ordinal(), t);
            Object bVal = ((LdcInsnNode) baseOps.get(t.ordinal())).cst;
            Object cVal = ((LdcInsnNode) candOps.get(t.ordinal())).cst;
            check(t.baseLiteral().equals(bVal), "Base mismatch for " + t.key() + ": " + bVal);
            check(t.candLiteral().equals(cVal), "Cand mismatch for " + t.key() + ": " + cVal);
            reportLines.add(String.join("\t", t.key(), Integer.toString(t.ordinal()),
                    t.baseLiteral().replace("\n", "\\n"),
                    t.candLiteral().replace("\n", "\\n"),
                    "VERIFIED_TARGET_LDC"));
        }

        for (var e : PRESERVED_5_NEIGHBORS.entrySet()) {
            Object bVal = ((LdcInsnNode) baseOps.get(e.getKey())).cst;
            Object cVal = ((LdcInsnNode) candOps.get(e.getKey())).cst;
            check(e.getValue().equals(bVal) && e.getValue().equals(cVal),
                    "Preserved neighbor mismatch at @" + e.getKey() + ": " + bVal + " / " + cVal);
        }

        // Verify MarketTooltipFactory$7 intact
        byte[] baseMtf7 = readEntry(baseDir.resolve("starfarer_obf.jar"), MTF7_ENTRY);
        byte[] candMtf7 = readEntry(candDir.resolve("starfarer_obf.jar"), MTF7_ENTRY);
        check(Arrays.equals(baseMtf7, candMtf7), "MarketTooltipFactory$7 bytes drifted");
        List<AbstractInsnNode> mtf7Ops = ops(findCreateImpl(parse(candMtf7)));
        for (var e : PRESERVED_MTF7.entrySet()) {
            Object val = ((LdcInsnNode) mtf7Ops.get(e.getKey())).cst;
            check(e.getValue().equals(val), "MarketTooltipFactory$7 mismatch at @" + e.getKey() + ": " + val);
        }

        // Canonical reverse ASM verification: reverting ONLY the 13 LDCs restores base canonical bytes
        ClassNode reversed = parse(candMtf8);
        List<AbstractInsnNode> revOps = ops(findCreateImpl(reversed));
        for (TargetLdc t : TARGET_13) {
            ((LdcInsnNode) revOps.get(t.ordinal())).cst = t.baseLiteral();
        }
        check(Arrays.equals(canonical(baseCn), canonical(reversed)),
                "Canonical reverse ClassWriter(0) mismatch after reverting 13 LDCs");

        // Also check no other String LDC in createImpl changed
        for (int i = 0; i < baseOps.size(); i++) {
            if (byOrdinal.containsKey(i)) continue;
            if (baseOps.get(i) instanceof LdcInsnNode bl && candOps.get(i) instanceof LdcInsnNode cl) {
                check(Objects.equals(bl.cst, cl.cst), "Unexpected LDC change at @" + i + ": " + bl.cst + " -> " + cl.cst);
            }
        }

        Files.write(outTsv, reportLines, StandardCharsets.UTF_8);
        System.out.println("VERIFY_MTF8_OK|targets=13|neighbors=5|mtf7=4|ops=" + candOps.size()
                + "|reverse_canonical_match=true|bytecode_verifier=true");
    }
}
