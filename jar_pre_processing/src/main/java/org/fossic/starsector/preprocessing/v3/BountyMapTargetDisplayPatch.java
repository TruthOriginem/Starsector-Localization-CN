package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.require;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.requireStockShape;
import static org.objectweb.asm.Opcodes.*;

import org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ResolvedClass;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;

/** Read-only checks for the ordinary title prefix. The native marker crops and sorts the resulting title. */
final class BountyMapTargetDisplayPatch {
    static final String PRODUCER = "shadow/starfarer_api/class_000480";
    static final String ACTION = "method_001266";
    static final String ACTION_DESC = "(Ljava/lang/String;Ljava/lang/String;"
            + "Lcom/fs/starfarer/api/campaign/InteractionDialogAPI;Ljava/util/List;Ljava/util/Map;)Z";
    private static final String ROOT = "com/fs/starfarer/api/campaign/";
    private static final String PANEL_API = ROOT + "VisualPanelAPI";
    private static final String STRING = "Ljava/lang/String;";
    private static final String SET = "Ljava/util/Set;";
    private static final String COLOR = "Ljava/awt/Color;";
    private static final String MARKER_ARGS = "L" + ROOT + "SectorEntityToken;" + STRING + COLOR + "Z"
            + STRING + STRING + SET;
    private static final String SHOW = "showMapMarker";
    private static final String SHOW_DESC = "(" + MARKER_ARGS + ")V";
    private static final String RETIRED_KEY = "starfarer.api.jar#004976";
    static final String KEY = "starfarer.api.jar#007479";
    private static final int TITLE_PREFIX_SITE = 178;
    private static final String PREFIX = "Target: ";

    private BountyMapTargetDisplayPatch() {}

    static void checkOrdinaryBinding(String key, String owner, String method, String desc, int ordinal) {
        boolean producer = PRODUCER.equals(owner) && ACTION.equals(method)
                || "com/fs/starfarer/api/impl/campaign/missions/cb/BaseCustomBounty".equals(owner) && "callAction".equals(method);
        check(!RETIRED_KEY.equals(key) && KEY.equals(key) == (producer && ACTION_DESC.equals(desc)
                && TITLE_PREFIX_SITE == ordinal), "unexpected prefix binding: " + key);
    }

    static void checkPrefix(OrdinaryShadowMain.LiteralChange change) {
        if (change == null) return; // No ordinary write: keep the stock prefix.
        var text = change.translated();
        // createMap highlights the text before the first ASCII colon; the system name follows the space.
        check(PREFIX.equals(change.expected()) && text.endsWith(": ") && text.indexOf(':') == text.length() - 2
                && !text.substring(0, text.length() - 2).isBlank(), "expected a label followed by ': '");
    }

    static void producer(ResolvedClass map, ClassNode stock, ClassNode overlay) {
        check(PRODUCER.equals(map.intermediary()) && stock != overlay && map.source().equals(stock.name)
                && stock.name.equals(overlay.name), "wrong bounty producer");
        var base = map.method(stock, ACTION, ACTION_DESC);
        var method = map.method(overlay, ACTION, ACTION_DESC);
        requireStockShape(base, method, 219);
        literal(ops(base).get(TITLE_PREFIX_SITE), PREFIX);
        var code = ops(method);
        literal(code.get(TITLE_PREFIX_SITE), PREFIX);
        call(code.get(171), INVOKEINTERFACE, ROOT + "InteractionDialogAPI", "getVisualPanel", "()L" + PANEL_API + ";");
        var data = "com/fs/starfarer/api/impl/campaign/missions/cb/CustomBountyCreator$CustomBountyData";
        sameField(code.get(181), GETFIELD, field(code.get(173), GETFIELD, overlay.name, "L" + data + ";"));
        var system = field(code.get(174), GETFIELD, data, "L" + ROOT + "StarSystemAPI;");
        sameField(code.get(182), GETFIELD, system);
        call(code.get(175), INVOKEINTERFACE, ROOT + "StarSystemAPI", "getCenter", "()L" + ROOT + "SectorEntityToken;");
        call(code.get(179), INVOKESPECIAL, "java/lang/StringBuilder", "<init>", "(" + STRING + ")V");
        call(code.get(183), INVOKEINTERFACE, ROOT + "StarSystemAPI", "getNameWithLowercaseTypeShort", "()" + STRING);
        call(code.get(184), INVOKEVIRTUAL, "java/lang/StringBuilder", "append", "(" + STRING + ")Ljava/lang/StringBuilder;");
        call(code.get(185), INVOKEVIRTUAL, "java/lang/StringBuilder", "toString", "()" + STRING);
        call(code.get(191), INVOKEINTERFACE, PANEL_API, SHOW, SHOW_DESC);
        check(code.stream().filter(n -> isCall(n, INVOKEINTERFACE, PANEL_API, SHOW, SHOW_DESC)).count() == 1,
                "more than one map-marker producer in callAction");
    }

    private static void literal(AbstractInsnNode n, String text) {
        check(n instanceof LdcInsnNode l && text.equals(l.cst), "expected literal " + text);
    }

    private static FieldInsnNode field(AbstractInsnNode n, int opcode, String owner, String desc) {
        check(n instanceof FieldInsnNode f && f.getOpcode() == opcode && f.owner.equals(owner) && f.desc.equals(desc),
                "field shape drift: " + owner + " " + desc);
        return (FieldInsnNode) n;
    }

    private static void sameField(AbstractInsnNode n, int opcode, FieldInsnNode original) {
        check(field(n, opcode, original.owner, original.desc).name.equals(original.name), "model field drift");
    }

    private static void call(AbstractInsnNode n, int opcode, String owner, String name, String desc) {
        check(isCall(n, opcode, owner, name, desc), "call drift: " + owner + "." + name + desc);
    }

    private static boolean isCall(AbstractInsnNode n, int opcode, String owner, String name, String desc) {
        return n instanceof MethodInsnNode m && m.getOpcode() == opcode && m.itf == (opcode == INVOKEINTERFACE)
                && m.owner.equals(owner) && m.name.equals(name) && m.desc.equals(desc);
    }

    private static void check(boolean ok, String reason) { require(ok, "bounty map target: " + reason); }
}
