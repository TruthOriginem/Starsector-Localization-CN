package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.require;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.requireStockShape;
import static org.objectweb.asm.Opcodes.*;

import java.util.List;
import java.util.Set;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodNode;

/** RC10 uses the same three Misc fields for selection, persistence and player token comparisons. */
final class HonorificDisplayPatch {
    static final String MISC_OWNER = "shadow/starfarer_api/class_000993";
    static final String MISC = "com/fs/starfarer/api/util/Misc";
    private static final String STRING = "Ljava/lang/String;";

    private record Default(int ordinal, String field, String original, String translated) {}

    private static final List<Default> DEFAULTS = List.of(
            new Default(10, "SIR", "Sir", "先生"),
            new Default(12, "MAAM", "Ma'am", "女士"),
            new Default(14, "CAPTAIN", "Captain", "舰长"));

    static final String CORE_RULE_OWNER = "shadow/starfarer_api/class_000053";
    static final String CORE_RULE_SOURCE = "com/fs/starfarer/api/impl/campaign/CoreRuleTokenReplacementGeneratorImpl";
    static final String CORE_RULE_METHOD = "method_000088";
    static final String CORE_RULE_METHOD_NAME = "getTokenReplacements";
    static final String CORE_RULE_DESC = "(Ljava/lang/String;Ljava/lang/Object;Ljava/util/Map;)Ljava/util/Map;";

    static final String NEW_GAME_PANEL_OWNER = "shadow/starfarer_obf/class_000106";
    static final String NEW_GAME_PANEL_SOURCE = "com/fs/starfarer/campaign/save/oooO";
    static final String INIT_NAME = "<init>";
    static final String INIT_DESC = "(Lcom/fs/starfarer/campaign/save/OOoO;Lcom/fs/starfarer/ui/interfacenew;)V";
    static final String INIT_INTERMEDIARY_DESC =
            "(Lcom/fs/starfarer/campaign/save/return;Lcom/fs/starfarer/ui/interfacenew;)V";
    static final String ADVANCE_METHOD = "method_000210";
    static final String ADVANCE_NAME = "advanceImpl";
    static final String ADVANCE_DESC = "(F)V";
    static final String DIALOG_DISMISSED_NAME = "dialogDismissed";
    static final String DIALOG_DISMISSED_DESC = "(Lcom/fs/starfarer/ui/oo0OOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOO;I)V";
    static final String UPDATE_GAME_DATA_NAME = "updateGameData";
    static final String UPDATE_GAME_DATA_DESC = "()V";

    // Keep retired helper targets and control sites out of ordinary manifests in both namespaces.
    private static final Set<String> CORE_RULE_HELPERS = Set.of("cn$honorificDisplay",
            "cn$playerHonorificLower", "cn$putPlayerHonorificUpper", "cn$matchesSirOrCn",
            "cn$matchesMaamOrCn", "cn$matchesHonorificOrCn");
    private static final Set<String> NEW_GAME_PANEL_HELPERS = Set.of("cn$selectedProtocolHonorific");
    private static final Set<String> RESERVED_KEYS = Set.of(
            "starfarer.api.jar#007388",
            "starfarer.api.jar#007389",
            "starfarer.api.jar#007390");

    private static final Set<Integer> CORE_RULE_PROTECTED_ORDINALS = Set.of(
            158, 166, 171, 176, 181,
            217, 222, 227, 232,
            272, 274, 278, 280, 282, 286, 288, 292,
            295, 300);

    private static final Set<Integer> PANEL_INIT_PROTECTED_ORDINALS = Set.of(52, 56, 60, 179, 202);
    private static final Set<Integer> PANEL_ADVANCE_PROTECTED_ORDINALS = Set.of(7, 8);
    private static final Set<Integer> PANEL_DISMISSED_PROTECTED_ORDINALS = Set.of(33, 45, 53);
    private static final Set<Integer> PANEL_UPDATE_PROTECTED_ORDINALS = Set.of(2, 4, 11, 37);

    private HonorificDisplayPatch() {}

    /** Guards reserved Misc constants and honorific control/helper sites against ordinary writes. */
    static void checkOrdinaryBinding(String key, String owner, String method, String desc, int ordinal) {
        check(!RESERVED_KEYS.contains(key), "reserved honorific key: " + key);
        if (CORE_RULE_OWNER.equals(owner) || CORE_RULE_SOURCE.equals(owner)) {
            check(!CORE_RULE_HELPERS.contains(method), "reserved honorific helper: " + key);
            boolean targetMethod = (CORE_RULE_METHOD.equals(method) || CORE_RULE_METHOD_NAME.equals(method))
                    && CORE_RULE_DESC.equals(desc);
            check(!(targetMethod && CORE_RULE_PROTECTED_ORDINALS.contains(ordinal)),
                    "reserved CoreRule honorific site: " + key + " @" + ordinal);
            return;
        }
        if (NEW_GAME_PANEL_OWNER.equals(owner) || NEW_GAME_PANEL_SOURCE.equals(owner)) {
            check(!NEW_GAME_PANEL_HELPERS.contains(method), "reserved honorific helper: " + key);
            if (INIT_NAME.equals(method) && (INIT_DESC.equals(desc) || INIT_INTERMEDIARY_DESC.equals(desc))) {
                check(!PANEL_INIT_PROTECTED_ORDINALS.contains(ordinal),
                        "reserved new-game honorific option site: " + key + " @" + ordinal);
            } else if ((ADVANCE_METHOD.equals(method) || ADVANCE_NAME.equals(method)) && ADVANCE_DESC.equals(desc)) {
                check(!PANEL_ADVANCE_PROTECTED_ORDINALS.contains(ordinal),
                        "reserved new-game honorific preview control: " + key + " @" + ordinal);
            } else if (DIALOG_DISMISSED_NAME.equals(method) && DIALOG_DISMISSED_DESC.equals(desc)) {
                check(!PANEL_DISMISSED_PROTECTED_ORDINALS.contains(ordinal),
                        "reserved new-game dialogDismissed honorific site: " + key + " @" + ordinal);
            } else if (UPDATE_GAME_DATA_NAME.equals(method) && UPDATE_GAME_DATA_DESC.equals(desc)) {
                check(!PANEL_UPDATE_PROTECTED_ORDINALS.contains(ordinal),
                        "reserved new-game updateGameData honorific site: " + key + " @" + ordinal);
            }
            return;
        }
        if (MISC_OWNER.equals(owner) || MISC.equals(owner)) {
            boolean clinit = "<clinit>".equals(method) && "()V".equals(desc);
            check(!(clinit && DEFAULTS.stream().anyMatch(d -> d.ordinal() == ordinal)),
                    "reserved Misc honorific constant: " + key + " @" + ordinal);
        }
    }

    static void apply(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        check(MISC_OWNER.equals(map.intermediary()) && MISC.equals(map.source())
                && MISC.equals(stock.name) && MISC.equals(overlay.name)
                && stock != overlay && stock.version == overlay.version, "Misc identity/version mismatch");
        var before = initializer(stock);
        var target = initializer(overlay);
        requireStockShape(before, target, 230);
        verifyDefaults(stock, before);
        verifyDefaults(overlay, target);

        // Change only the producers. The native setter/getter also carry arbitrary player text.
        var code = ops(target);
        for (var d : DEFAULTS) ((LdcInsnNode) code.get(d.ordinal())).cst = d.translated();
    }

    private static MethodNode initializer(ClassNode node) {
        // JVM-defined name and descriptor; no ordinary Tiny member for this initializer.
        var methods = node.methods.stream().filter(m -> "<clinit>".equals(m.name)).toList();
        check(methods.size() == 1 && "()V".equals(methods.get(0).desc)
                && methods.get(0).access == ACC_STATIC, "unexpected Misc initializer");
        return methods.get(0);
    }

    private static void verifyDefaults(ClassNode node, MethodNode method) {
        var code = ops(method);
        for (var d : DEFAULTS) {
            check(node.fields.stream().filter(f -> d.field().equals(f.name) && STRING.equals(f.desc)
                    && f.access == (ACC_PUBLIC | ACC_STATIC)).count() == 1, "Misc field drift: " + d.field());
            check(code.get(d.ordinal()) instanceof LdcInsnNode l && d.original().equals(l.cst)
                    && code.get(d.ordinal() + 1) instanceof FieldInsnNode f && f.getOpcode() == PUTSTATIC
                    && MISC.equals(f.owner) && d.field().equals(f.name) && STRING.equals(f.desc),
                    "Misc initializer drift: " + d.field());
        }
    }

    private static void check(boolean ok, String message) {
        require(ok, "HonorificDisplayPatch: " + message);
    }
}
