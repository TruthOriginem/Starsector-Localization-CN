import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;
import java.util.zip.ZipFile;
import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.tree.*;

public class VerifyRelease525 {
    static void check(boolean ok, String msg) {
        if (!ok) throw new AssertionError(msg);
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
        throw new AssertionError("missing createImpl(Z)V");
    }

    static byte[] readClass(Path jar) throws Exception {
        try (var zf = new ZipFile(jar.toFile());
             InputStream is = zf.getInputStream(zf.getEntry("com/fs/starfarer/ui/impl/StandardTooltipV2$3.class"))) {
            return is.readAllBytes();
        }
    }

    public static void main(String[] args) throws Exception {
        Path stockJar = Path.of(args[0]);
        Path baseJar = Path.of(args[1]);
        Path releaseJar = Path.of(args[2]);
        Path outTsv = Path.of(args[3]);

        byte[] stockBytes = readClass(stockJar);
        byte[] baseBytes = readClass(baseJar);
        byte[] relBytes = readClass(releaseJar);

        BytecodeVerifier.verify(relBytes);

        ClassNode stockCn = new ClassNode();
        new ClassReader(stockBytes).accept(stockCn, 0);
        ClassNode baseCn = new ClassNode();
        new ClassReader(baseBytes).accept(baseCn, 0);
        ClassNode relCn = new ClassNode();
        new ClassReader(relBytes).accept(relCn, 0);

        // Verify only synthetic cn$skillGroupHeader added at class level
        List<String> baseMethods = baseCn.methods.stream().map(m -> m.name + m.desc).toList();
        List<String> relMethods = relCn.methods.stream().map(m -> m.name + m.desc).toList();
        check(relMethods.size() == baseMethods.size() + 1, "unexpected method count");
        check(relMethods.contains("cn$skillGroupHeader(Ljava/lang/String;)Ljava/lang/String;"), "missing helper");

        var stockOps = ops(findCreateImpl(stockCn));
        var baseOps = ops(findCreateImpl(baseCn));
        var relOps = ops(findCreateImpl(relCn));
        check(stockOps.size() == 2948 && baseOps.size() == 2948 && relOps.size() == 2950,
                "unexpected ops count: " + stockOps.size() + "/" + baseOps.size() + "/" + relOps.size());

        // Verify the 5 target keys retain their stock English/ASCII LDC values
        record Entry(String key, int stockOrd, int relOrd, String stockVal, String disp, String note) {}
        List<Entry> five = List.of(
                new Entry("starfarer_obf.jar#004715", 550, 550, "Level ", "asm",
                        "保留@550英文与@599 equals；在EQ显示支路@655(含@656调helper)与Codex @669(含@671调helper)投影「等级 」"),
                new Entry("starfarer_obf.jar#004716", 561, 561, "Mastery", "internal_control",
                        "仅作@562 String.equals谓词，从不流向标签显示，保留英文Mastery"),
                new Entry("starfarer_obf.jar#004717", 564, 564, "Mastery", "asm",
                        "保留@564英文与@599 equals；在EQ显示支路@655与Codex @669投影「精通」"),
                new Entry("starfarer_obf.jar#004726", 1394, 1396, ".", "internal_control",
                        "仅作HULLMOD_UNLOCK @1395(release @1397) String.endsWith('.')裁剪末尾ASCII句点谓词，保留英文句点"),
                new Entry("starfarer_obf.jar#004729", 1559, 1561, ".", "internal_control",
                        "仅作ABILITY_UNLOCK @1560(release @1562) String.endsWith('.')裁剪末尾ASCII句点谓词，保留英文句点")
        );

        List<String> lines = new ArrayList<>();
        lines.add("key\tstock_ordinal\trelease_ordinal\tstock_literal\tdisposition\tverification_note");
        for (var e : five) {
            Object sVal = ((LdcInsnNode) stockOps.get(e.stockOrd())).cst;
            Object bVal = ((LdcInsnNode) baseOps.get(e.stockOrd())).cst;
            Object rVal = ((LdcInsnNode) relOps.get(e.relOrd())).cst;
            check(e.stockVal().equals(sVal) && e.stockVal().equals(bVal) && e.stockVal().equals(rVal),
                    "literal mismatch for " + e.key());
            lines.add(String.join("\t", e.key(), String.valueOf(e.stockOrd()), String.valueOf(e.relOrd()),
                    e.stockVal(), e.disp(), e.note()));
        }

        // Verify the remaining 16 hold LDCs remain completely untouched
        Map<Integer, String> otherHolds = new LinkedHashMap<>();
        otherHolds.put(686, "per skill level");
        otherHolds.put(690, "per aptitude level");
        otherHolds.put(899, ", ");
        otherHolds.put(920, ", ");
        otherHolds.put(1100, ", ");
        otherHolds.put(1121, ", ");
        otherHolds.put(1776, ", ");
        otherHolds.put(1797, ", ");
        otherHolds.put(2055, ", ");
        otherHolds.put(2076, ", ");
        otherHolds.put(2337, ", ");
        otherHolds.put(2358, ", ");
        otherHolds.put(2480, "skills");
        otherHolds.put(2485, "skill");
        otherHolds.put(2507, "Requires at least ");
        otherHolds.put(2511, " lower tier ");
        for (var h : otherHolds.entrySet()) {
            int relOrd = h.getKey() + 2; // all 16 are after @669
            check(h.getValue().equals(((LdcInsnNode) stockOps.get(h.getKey())).cst), "stock hold @" + h.getKey());
            check(h.getValue().equals(((LdcInsnNode) relOps.get(relOrd)).cst), "release hold @" + relOrd);
        }

        // Verify all 10 ordinary migrated writes in StandardTooltipV2$3#createImpl match base
        Map<Integer, Integer> ordinaryPreToPost = new LinkedHashMap<>();
        ordinaryPreToPost.put(336, 336);
        ordinaryPreToPost.put(354, 354);
        ordinaryPreToPost.put(1241, 1243);
        ordinaryPreToPost.put(1250, 1252);
        ordinaryPreToPost.put(1487, 1489);
        ordinaryPreToPost.put(1496, 1498);
        ordinaryPreToPost.put(2581, 2583);
        ordinaryPreToPost.put(2741, 2743);
        ordinaryPreToPost.put(2758, 2760);
        ordinaryPreToPost.put(2780, 2782);
        for (var o : ordinaryPreToPost.entrySet()) {
            Object bVal = ((LdcInsnNode) baseOps.get(o.getKey())).cst;
            Object rVal = ((LdcInsnNode) relOps.get(o.getValue())).cst;
            check(Objects.equals(bVal, rVal) && !Objects.equals(bVal, ((LdcInsnNode) stockOps.get(o.getKey())).cst),
                    "ordinary write mismatch at " + o);
        }

        // Verify the two inserted INVOKESTATIC calls
        check(relOps.get(656) instanceof MethodInsnNode m1 && "cn$skillGroupHeader".equals(m1.name), "missing @656 call");
        check(relOps.get(671) instanceof MethodInsnNode m2 && "cn$skillGroupHeader".equals(m2.name), "missing @671 call");

        Files.write(outTsv, lines, StandardCharsets.UTF_8);
        System.out.println("PASS_RELEASE_BYTECODE_AUDIT|5keys_intact=true|16holds_intact=true|10ordinary_intact=true|ops=2950");
    }
}
