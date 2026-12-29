package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.require;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.requireStockShape;
import static org.fossic.starsector.preprocessing.v3.ShipClassSuffixDisplayPatch.call;
import static org.fossic.starsector.preprocessing.v3.ShipClassSuffixDisplayPatch.guardNoInteriorControlFlow;
import static org.fossic.starsector.preprocessing.v3.ShipClassSuffixDisplayPatch.literal;
import static org.fossic.starsector.preprocessing.v3.ShipClassSuffixDisplayPatch.local;
import static org.objectweb.asm.Opcodes.*;

import java.util.List;
import java.util.Set;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodNode;

/**
 * RC10-only display ASM for background ship-title line wrapping in:
 * - {@code save/O0OO#<init>} (OBF#001103..001106)
 * - {@code combat/E#<init>} (OBF#002553..002556)
 *
 * Both stock replaceAll calls stay intact. Match only at the start; after a dash match
 * the newline prevents the space pass from reaching a marker in the variant name.
 */
final class BackgroundShipTitleDisplayPatch {
    static final String SAVE_OWNER = "shadow/starfarer_obf/class_000103";
    static final String SAVE_SOURCE = "com/fs/starfarer/campaign/save/O0OO";
    static final String SAVE_DESC = "(Lcom/fs/starfarer/ui/interfacenew;Lcom/fs/starfarer/ui/oo0OOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOO$o;Lcom/fs/starfarer/campaign/save/O0OO$Oo;)V";
    static final int SAVE_OPS = 590;
    static final int SAVE_START = 503;

    static final String COMBAT_OWNER = "shadow/starfarer_obf/class_000244";
    static final String COMBAT_SOURCE = "com/fs/starfarer/combat/E";
    static final String COMBAT_DESC = "(Lcom/fs/starfarer/ui/interfacenew;Lcom/fs/starfarer/ui/oo0OOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOO$o;Lcom/fs/starfarer/combat/E$Oo;Lcom/fs/starfarer/combat/E$o;)V";
    static final int COMBAT_OPS = 445;
    static final int COMBAT_START = 358;

    static final String WRAP_DASH_HELPER = "cn$wrapDashClassSuffix";
    static final String WRAP_SPACE_HELPER = "cn$wrapSpaceClassSuffix";
    static final String WRAP_CORE_HELPER = "cn$wrapClassSuffix";

    private static final String STRING = "java/lang/String";
    private static final String VARIANT_OBF = "com/fs/starfarer/loading/specs/HullVariantSpec";

    static final String DASH_SUFFIX = "\\A(\\S+?-(?:class|级)) ";
    static final String SPACE_SUFFIX = "\\A(.+? (?:class|级)) ";
    static final String WRAP_REPLACEMENT = "$1\n";

    private static final Set<String> RESERVED_KEYS = Set.of(
            "starfarer_obf.jar#001103", "starfarer_obf.jar#001104",
            "starfarer_obf.jar#001105", "starfarer_obf.jar#001106",
            "starfarer_obf.jar#002553", "starfarer_obf.jar#002554",
            "starfarer_obf.jar#002555", "starfarer_obf.jar#002556");
    private static final Set<Integer> SAVE_ORDINALS = Set.of(507, 508, 512, 513);
    private static final Set<Integer> COMBAT_ORDINALS = Set.of(362, 363, 367, 368);
    // Reject stale injected methods and bindings. No helpers are emitted.
    private static final List<String> INJECTED = List.of(WRAP_DASH_HELPER, WRAP_SPACE_HELPER, WRAP_CORE_HELPER);

    private record Target(String owner, String source, String desc, int totalOps, int start, int variantVar, int textVar) {}

    private static final Target SAVE_TARGET = new Target(SAVE_OWNER, SAVE_SOURCE, SAVE_DESC, SAVE_OPS, SAVE_START, 17, 20);
    private static final Target COMBAT_TARGET = new Target(COMBAT_OWNER, COMBAT_SOURCE, COMBAT_DESC, COMBAT_OPS, COMBAT_START, 20, 23);

    private BackgroundShipTitleDisplayPatch() {}

    static void checkOrdinaryBinding(String key, String owner, String method, String desc, int ordinal) {
        check(!RESERVED_KEYS.contains(key), "reserved background title control key: " + key);
        if (SAVE_OWNER.equals(owner) || SAVE_SOURCE.equals(owner) || COMBAT_OWNER.equals(owner) || COMBAT_SOURCE.equals(owner))
            check(!INJECTED.contains(method), "reserved background helper: " + key);
        boolean isSave = (SAVE_OWNER.equals(owner) || SAVE_SOURCE.equals(owner))
                && (SAVE_OWNER.equals(owner) || SAVE_DESC.equals(desc))
                && "<init>".equals(method) && SAVE_ORDINALS.contains(ordinal);
        check(!isSave, "reserved save background control site: " + key + " @" + ordinal);
        boolean isCombat = (COMBAT_OWNER.equals(owner) || COMBAT_SOURCE.equals(owner))
                && (COMBAT_OWNER.equals(owner) || COMBAT_DESC.equals(desc))
                && "<init>".equals(method) && COMBAT_ORDINALS.contains(ordinal);
        check(!isCombat, "reserved combat background control site: " + key + " @" + ordinal);
    }

    static void applySaveBackground(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        applyTarget(SAVE_TARGET, map, stock, overlay);
    }

    static void applyCombatBackground(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        applyTarget(COMBAT_TARGET, map, stock, overlay);
    }

    private static void applyTarget(Target spec, DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        check(spec.owner().equals(map.intermediary())
                && spec.source().equals(map.source())
                && spec.source().equals(stock.name)
                && spec.source().equals(overlay.name)
                && stock.version == overlay.version, "owner identity");
        check(overlay.methods.stream().noneMatch(m -> INJECTED.contains(m.name))
                && overlay.fields.stream().noneMatch(f -> INJECTED.contains(f.name)), "already patched");

        var original = findInit(stock, spec.desc());
        var target = findInit(overlay, spec.desc());
        requireStockShape(original, target, spec.totalOps());

        verifyInit(original, spec);
        verifyInit(target, spec);
        var code = ops(target);

        int at = spec.start() + 4;
        ((LdcInsnNode) code.get(at)).cst = DASH_SUFFIX;
        ((LdcInsnNode) code.get(at + 1)).cst = WRAP_REPLACEMENT;
        ((LdcInsnNode) code.get(at + 5)).cst = SPACE_SUFFIX;
        ((LdcInsnNode) code.get(at + 6)).cst = WRAP_REPLACEMENT;
    }

    private static MethodNode findInit(ClassNode owner, String desc) {
        var matches = owner.methods.stream().filter(m -> "<init>".equals(m.name) && desc.equals(m.desc)).toList();
        check(matches.size() == 1, "missing or ambiguous <init>" + desc);
        return matches.get(0);
    }

    private static void verifyInit(MethodNode method, Target spec) {
        check((method.access & (ACC_STATIC | ACC_ABSTRACT | ACC_NATIVE)) == 0 && method.tryCatchBlocks.isEmpty(),
                "init access/handlers");
        var code = ops(method);
        check(code.size() == spec.totalOps(), "instruction count");
        int s = spec.start();
        int v = spec.variantVar();
        int t = spec.textVar();

        local(code, s, ALOAD, v);
        call(code, s + 1, INVOKEVIRTUAL, VARIANT_OBF, "getFullDesignationWithHullNameForShip", "()Ljava/lang/String;");
        local(code, s + 2, ASTORE, t);
        local(code, s + 3, ALOAD, t);
        literal(code, s + 4, "-class ");
        literal(code, s + 5, "-class\n");
        call(code, s + 6, INVOKEVIRTUAL, STRING, "replaceAll", "(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;");
        local(code, s + 7, ASTORE, t);
        local(code, s + 8, ALOAD, t);
        literal(code, s + 9, " class ");
        literal(code, s + 10, " class\n");
        call(code, s + 11, INVOKEVIRTUAL, STRING, "replaceAll", "(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;");
        local(code, s + 12, ASTORE, t);
        guardNoInteriorControlFlow(code, s + 3, s + 12);
    }

    private static void check(boolean ok, String message) {
        require(ok, "background ship title RC10: " + message);
    }
}
