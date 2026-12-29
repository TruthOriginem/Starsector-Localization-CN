package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.require;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.requireStockShape;
import static org.objectweb.asm.Opcodes.*;

import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.VarInsnNode;

/** RC10: classify localized spec names in the original four branches, before both counting and lookup. */
final class BreadcrumbStarDisplayPatch {
    static final String OWNER = "shadow/starfarer_api/class_000584";
    static final String SOURCE = "com/fs/starfarer/api/impl/campaign/rulecmd/salvage/special/BreadcrumbSpecial";
    private static final String CAMPAIGN = "com/fs/starfarer/api/campaign/";
    private static final String SPEC = CAMPAIGN + "PlanetSpecAPI";
    private static final String STRING = "java/lang/String";
    private static final String STR = "Ljava/lang/String;";
    static final String STAR_DESC = "(L" + CAMPAIGN + "PlanetAPI;)" + STR;
    static final String LOCATION_DESC = "(L" + CAMPAIGN + "SectorEntityToken;Z)" + STR;
    private static final String REGEX_DESC = "(" + STR + STR + ")" + STR;
    private static final String TYPE = "getStarTypeName", COLOR = "getStarColorName";
    private static final String TYPE_ID = "method_001534", COLOR_ID = "method_001533";
    private static final Set<String> CLASSIFIERS = Set.of(TYPE, COLOR, TYPE_ID, COLOR_ID);
    private static final Set<String> RETIRED = Set.of("cn$starClueName", "cn$starArticle", "cn$starColor",
            "cn$starTypeLabel", "patch_starTypeLabel");
    private static final Map<Integer, String> LABELS = Map.of(9, "starfarer.api.jar#005864",
            21, "starfarer.api.jar#005867", 27, "starfarer.api.jar#005869");

    // The same suffix drives the test and the removal. Anchor only the Chinese alternatives:
    // Yellow/Orange Star have no type, and the giant branch runs BEFORE supergiant.
    record Bucket(String english, String chinese) {
        String suffix() { return english + "|" + chinese; }
        String predicate() { return "(?s).*(?:" + suffix() + ").*"; }
    }

    static final List<Bucket> BUCKETS = List.of(
            new Bucket(" dwarf", "(?<=\\A[白红褐])矮星\\z"),
            new Bucket(" star", "(?<=\\A[黄橙])矮星\\z|(?<=\\A中子)星\\z"),
            new Bucket(" giant", "(?<=\\A[蓝橙红])巨星\\z"),
            new Bucket(" supergiant", "(?<=\\A[蓝红])超巨星\\z"));
    static final String ARTICLE = "\\A(，位于一个拥有)(?:an?|一颗)? ";

    private BreadcrumbStarDisplayPatch() {}

    static void apply(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        require(OWNER.equals(map.intermediary()) && SOURCE.equals(map.source()) && SOURCE.equals(stock.name)
                && SOURCE.equals(overlay.name), "unexpected star clue owner");
        require(overlay.methods.stream().noneMatch(m -> RETIRED.contains(m.name)), "stale star clue helper");
        var type = map.method(overlay, TYPE_ID, STAR_DESC);
        var color = map.method(overlay, COLOR_ID, STAR_DESC);
        requireStockShape(map.method(stock, TYPE_ID, STAR_DESC), type, 31);
        requireStockShape(map.method(stock, COLOR_ID, STAR_DESC), color, 55);
        require(TYPE.equals(type.name) && COLOR.equals(color.name), "star classifier mapping");
        var types = ops(type);
        var colors = ops(color);
        for (var code : List.of(types, colors)) checkCall(code.get(2), INVOKEINTERFACE, SPEC, "getName", "()" + STR);
        checkCall(colors.get(47), INVOKEINTERFACE, SPEC, "getName", "()" + STR);
        for (int i = 0; i < BUCKETS.size(); i++) {
            var bucket = BUCKETS.get(i);
            int t = 6 + 6 * i, c = 6 + 10 * i;
            if (" star".equals(bucket.english())) require(types.get(t + 3).getOpcode() == ACONST_NULL, "star type must be null");
            else literal(types, t + 3, bucket.english().stripLeading());
            require(types.get(t + 4).getOpcode() == ARETURN, "star type return drift");
            predicate(types, t, bucket);
            predicate(colors, c, bucket);
            literal(colors, c + 4, bucket.english()).cst = bucket.suffix();
            literal(colors, c + 5, "");
            var replace = checkCall(colors.get(c + 6), INVOKEVIRTUAL, STRING, "replace",
                    "(Ljava/lang/CharSequence;Ljava/lang/CharSequence;)" + STR);
            replace.name = "replaceAll";
            replace.desc = REGEX_DESC;
        }

        var method = map.method(overlay, "method_001531", LOCATION_DESC);
        requireStockShape(map.method(stock, "method_001531", LOCATION_DESC), method, 211);
        var code = ops(method);
        checkCall(code.get(115), INVOKESTATIC, SOURCE, TYPE, STAR_DESC);
        checkCall(code.get(118), INVOKESTATIC, SOURCE, COLOR, STAR_DESC);
        for (int at : List.of(145, 177)) {
            checkCall(code.get(at), INVOKEINTERFACE, SPEC, "getAOrAn", "()" + STR);
            literal(code, at + 2, " ");
            checkLoad(code.get(at + 4), 8);
        }
        checkLoad(code.get(162), 7);
        // Slot 9 holds only the clue. Both color branches append getAOrAn() + " " even
        // for Chinese specs (一颗). Keep English a/an and never run the regex on names.
        checkLoad(code.get(187), 9);
        require(code.get(188).getOpcode() == IFNULL, "star clue null guard");
        checkLoad(code.get(191), 9);
        checkLoad(code.get(194), 5); // Constellation is appended after the cleanup; exact systems bypass it.
        var value = checkCall(code.get(192), INVOKESTATIC, STRING, "valueOf", "(Ljava/lang/Object;)" + STR);
        method.instructions.insertBefore(value, new LdcInsnNode(ARTICLE));
        method.instructions.insertBefore(value, new LdcInsnNode("$1"));
        method.instructions.set(value, new MethodInsnNode(INVOKEVIRTUAL, STRING, "replaceFirst", REGEX_DESC, false));
        method.maxStack = Math.max(method.maxStack, 5);
    }

    private static void predicate(List<AbstractInsnNode> code, int at, Bucket bucket) {
        literal(code, at, bucket.english()).cst = bucket.predicate();
        var call = checkCall(code.get(at + 1), INVOKEVIRTUAL, STRING, "contains", "(Ljava/lang/CharSequence;)Z");
        call.name = "matches";
        call.desc = "(" + STR + ")Z";
    }

    static void checkOrdinaryBinding(String key, String owner, String method, String desc, int ordinal) {
        boolean mapped = OWNER.equals(owner), source = SOURCE.equals(owner);
        boolean type = (mapped && TYPE_ID.equals(method)) || (source && TYPE.equals(method));
        if (LABELS.containsValue(key)) {
            require(type && STAR_DESC.equals(desc) && key.equals(LABELS.get(ordinal)), "misbound star clue label: " + key);
        } else if (mapped || source) {
            boolean location = "getLocationDescription".equals(method) || "method_001531".equals(method);
            require(!RETIRED.contains(method) && !CLASSIFIERS.contains(method)
                    && !(location && (ordinal == 147 || ordinal == 179 || ordinal == 192 || ordinal == 193)),
                    "reserved star clue operand: " + key);
        }
    }

    // CountingMap shares a namespace for types and colors. Check final values, including English fallbacks.
    static void checkLabels(Map<String, OrdinaryShadowMain.LiteralChange> changes) {
        var names = new HashSet<>(List.of("白", "红", "褐", "黄", "橙", "中子", "蓝",
                "white", "red", "brown", "yellow", "orange", "neutron", "blue"));
        LABELS.forEach((at, key) -> {
            var change = changes.get(key);
            var original = BUCKETS.get((at - 9) / 6).english().stripLeading();
            var text = change == null ? original : change.translated();
            require((change == null || original.equals(change.expected())) && !text.isBlank() && names.add(text),
                    "invalid or colliding star clue label: " + key);
        });
    }

    private static LdcInsnNode literal(List<AbstractInsnNode> code, int at, String expected) {
        require(code.get(at) instanceof LdcInsnNode s && expected.equals(s.cst), "star clue literal drift: " + at);
        return (LdcInsnNode) code.get(at);
    }

    private static MethodInsnNode checkCall(AbstractInsnNode i, int op, String owner, String name, String desc) {
        require(i instanceof MethodInsnNode m && m.getOpcode() == op && m.owner.equals(owner) && m.name.equals(name)
                && m.desc.equals(desc) && m.itf == (op == INVOKEINTERFACE), "star clue call drift: " + name);
        return (MethodInsnNode) i;
    }

    private static void checkLoad(AbstractInsnNode i, int slot) {
        require(i instanceof VarInsnNode v && v.getOpcode() == ALOAD && v.var == slot, "star clue local drift");
    }
}
