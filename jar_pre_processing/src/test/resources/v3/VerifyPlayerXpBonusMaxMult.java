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

public class VerifyPlayerXpBonusMaxMult {
    private static final String OO0O_1_ENTRY = "com/fs/starfarer/coreui/Oo0o$1.class";
    private static final String OO0O_ENTRY = "com/fs/starfarer/coreui/Oo0o.class";
    private static final String MTF8_ENTRY =
            "com/fs/starfarer/campaign/command/MarketTooltipFactory$8.class";
    private static final List<String> ALL_JARS =
            List.of("starfarer.api.jar", "starfarer_obf.jar", "fs.common_obf.jar", "fs.sound_obf.jar");

    private record TargetLdc(String key, int ordinal, String baseLiteral, String candLiteral) {}

    private static final List<TargetLdc> TARGET_4 = List.of(
            new TargetLdc("starfarer_obf.jar#003077", 284, "triples", "三倍"),
            new TargetLdc("starfarer_obf.jar#003078", 290, "quadruples", "四倍"),
            new TargetLdc("starfarer_obf.jar#003079", 296,
                    "After reaching the maximum level, bonus experience %s your experience gains instead.",
                    "到达最高等级后，额外经验会将您的经验获得提高至原来的 %s 。"),
            new TargetLdc("starfarer_obf.jar#003080", 309,
                    "After reaching the maximum level, bonus experience increases your experience gains by %s instead.",
                    "到达最高等级后，额外经验会将您的经验获取量提高至 %s 。"));

    private static final Map<Integer, String> PRESERVED_OO0O_1 = new LinkedHashMap<>();

    static {
        PRESERVED_OO0O_1.put(51, "当前等级： %s （已达上限）。");
        PRESERVED_OO0O_1.put(68, "已获得 %s / %s 点经验。");
        PRESERVED_OO0O_1.put(93, "当前等级： %s ，最高等级： %s 。");
        PRESERVED_OO0O_1.put(119, "距离下一级：已获得 %s / %s 点经验。");
        PRESERVED_OO0O_1.put(150, "个技能点");
        PRESERVED_OO0O_1.put(155, "个技能点");
        PRESERVED_OO0O_1.put(160, "升级时将获得 %s ");
        PRESERVED_OO0O_1.put(164, "。");
        PRESERVED_OO0O_1.put(201,
                "You will gain %s story points over the course of each level. "
                        + "In addition, you will continue to gain story points after reaching the maximum level.");
        PRESERVED_OO0O_1.put(205, "每级的经验积累过程中可获得 %s 个故事点。达到最高等级后，仍可继续获得故事点。");
        PRESERVED_OO0O_1.put(223, "额外经验");
        // Group A (pending_locations, untouched English)
        PRESERVED_OO0O_1.put(231,
                "You have %s bonus experience. Bonus experience doubles your experience gains until it's used up, "
                        + "and is acquired by using ");
        PRESERVED_OO0O_1.put(235, " points in certain ways.");
        PRESERVED_OO0O_1.put(258, " points");
        // Unmapped literal
        PRESERVED_OO0O_1.put(277, "×");
        // Group C (pending_locations, untouched English)
        PRESERVED_OO0O_1.put(347, "points");
        PRESERVED_OO0O_1.put(352, "point");
        PRESERVED_OO0O_1.put(357,
                "You will gain %s additional bonus experience on reaching the maximum level, "
                        + "based on your use of ");
        PRESERVED_OO0O_1.put(361, " points so far. This is enough to gain ");
        PRESERVED_OO0O_1.put(363, "%s additional ");
        PRESERVED_OO0O_1.put(367, " ");
        PRESERVED_OO0O_1.put(371, " when this bonus XP is used up.");
    }

    private static final Map<Integer, String> PRESERVED_MTF8 = Map.of(
            53, " ",
            67, " 超空间内",
            79, "是一个规模为 %s 的 %s 殖民地，位于",
            83, "。其目前的稳定性为 %s 。",
            312, "库存量： %s");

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
                check(changed.equals(Set.of(OO0O_1_ENTRY)),
                        "Expected only Oo0o$1.class changed, got: " + changed);
            } else {
                check(changed.isEmpty(), "Expected 0 changes in " + jar + ", got: " + changed);
            }
        }

        byte[] baseOo0o1 = readEntry(baseDir.resolve("starfarer_obf.jar"), OO0O_1_ENTRY);
        byte[] candOo0o1 = readEntry(candDir.resolve("starfarer_obf.jar"), OO0O_1_ENTRY);
        BytecodeVerifier.verify(candOo0o1);

        ClassNode baseCn = parse(baseOo0o1);
        ClassNode candCn = parse(candOo0o1);
        List<String> baseMethods = baseCn.methods.stream().map(m -> m.name + m.desc).toList();
        List<String> candMethods = candCn.methods.stream().map(m -> m.name + m.desc).toList();
        check(baseMethods.equals(candMethods), "Method signatures changed: " + baseMethods + " vs " + candMethods);

        List<AbstractInsnNode> baseOps = ops(findCreateImpl(baseCn));
        List<AbstractInsnNode> candOps = ops(findCreateImpl(candCn));
        check(baseOps.size() == candOps.size() && candOps.size() == 399,
                "Opcode count mismatch: base=" + baseOps.size() + " cand=" + candOps.size());

        List<String> reportLines = new ArrayList<>();
        reportLines.add("key\tordinal\tbase_literal\tcandidate_literal\tstatus");

        Map<Integer, TargetLdc> byOrdinal = new LinkedHashMap<>();
        for (TargetLdc t : TARGET_4) {
            byOrdinal.put(t.ordinal(), t);
            Object bVal = ((LdcInsnNode) baseOps.get(t.ordinal())).cst;
            Object cVal = ((LdcInsnNode) candOps.get(t.ordinal())).cst;
            check(t.baseLiteral().equals(bVal), "Base mismatch for " + t.key() + ": " + bVal);
            check(t.candLiteral().equals(cVal), "Cand mismatch for " + t.key() + ": " + cVal);
            reportLines.add(String.join("\t", t.key(), Integer.toString(t.ordinal()),
                    t.baseLiteral(), t.candLiteral(), "VERIFIED_TARGET_LDC"));
        }

        for (var e : PRESERVED_OO0O_1.entrySet()) {
            Object bVal = ((LdcInsnNode) baseOps.get(e.getKey())).cst;
            Object cVal = ((LdcInsnNode) candOps.get(e.getKey())).cst;
            check(e.getValue().equals(bVal) && e.getValue().equals(cVal),
                    "Preserved Oo0o$1 literal mismatch at @" + e.getKey() + ": " + bVal + " / " + cVal);
        }

        // Verify Oo0o.class and MarketTooltipFactory$8.class intact
        check(Arrays.equals(
                readEntry(baseDir.resolve("starfarer_obf.jar"), OO0O_ENTRY),
                readEntry(candDir.resolve("starfarer_obf.jar"), OO0O_ENTRY)),
                "Oo0o.class bytes drifted");
        byte[] baseMtf8 = readEntry(baseDir.resolve("starfarer_obf.jar"), MTF8_ENTRY);
        byte[] candMtf8 = readEntry(candDir.resolve("starfarer_obf.jar"), MTF8_ENTRY);
        check(Arrays.equals(baseMtf8, candMtf8), "MarketTooltipFactory$8.class bytes drifted");
        List<AbstractInsnNode> mtf8Ops = ops(findCreateImpl(parse(candMtf8)));
        for (var e : PRESERVED_MTF8.entrySet()) {
            Object val = ((LdcInsnNode) mtf8Ops.get(e.getKey())).cst;
            check(e.getValue().equals(val), "MarketTooltipFactory$8 mismatch at @" + e.getKey() + ": " + val);
        }

        // Canonical reverse ASM verification: reverting ONLY the 4 LDCs restores base canonical bytes
        ClassNode reversed = parse(candOo0o1);
        List<AbstractInsnNode> revOps = ops(findCreateImpl(reversed));
        for (TargetLdc t : TARGET_4) {
            ((LdcInsnNode) revOps.get(t.ordinal())).cst = t.baseLiteral();
        }
        check(Arrays.equals(canonical(baseCn), canonical(reversed)),
                "Canonical reverse ClassWriter(0) mismatch after reverting 4 LDCs");

        // Check no other LDC in createImpl changed
        for (int i = 0; i < baseOps.size(); i++) {
            if (byOrdinal.containsKey(i)) continue;
            if (baseOps.get(i) instanceof LdcInsnNode bl && candOps.get(i) instanceof LdcInsnNode cl) {
                check(Objects.equals(bl.cst, cl.cst), "Unexpected LDC change at @" + i + ": " + bl.cst + " -> " + cl.cst);
            }
        }

        Files.write(outTsv, reportLines, StandardCharsets.UTF_8);
        System.out.println("VERIFY_PLAYER_XP_BONUS_MAX_MULT_OK|targets=4|preserved_oo0o1="
                + PRESERVED_OO0O_1.size() + "|preserved_mtf8=" + PRESERVED_MTF8.size()
                + "|ops=" + candOps.size() + "|reverse_canonical_match=true|bytecode_verifier=true");
    }
}
