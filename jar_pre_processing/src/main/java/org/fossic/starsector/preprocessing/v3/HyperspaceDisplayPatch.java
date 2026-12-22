package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.*;
import static org.objectweb.asm.Opcodes.*;

import java.util.List;
import org.objectweb.asm.tree.*;

/** #000051: project the stock hyperspace name without changing the dN field used by getId(). */
final class HyperspaceDisplayPatch {
    static final String LOCATION = "shadow/starfarer_obf/class_000003";
    private static final String CAMPAIGN = "com/fs/starfarer/campaign/";
    private static final String BASE = CAMPAIGN + "BaseLocation";
    private static final String TEXT = "()Ljava/lang/String;";
    private static final String RETIRED = "cn$locationLabel";

    private HyperspaceDisplayPatch() {}

    static void checkOrdinaryBinding(String key, String owner, String name, String desc, int ordinal) {
        boolean source = (owner.equals(CAMPAIGN + "CampaignEngine")
                || owner.equals("shadow/starfarer_obf/class_000007"))
                && name.equals("<init>") && desc.equals("()V") && ordinal == 185;
        boolean location = owner.equals(BASE) || owner.equals(LOCATION);
        boolean getter = location && name.equals("getDisplayName") && desc.equals(TEXT);
        boolean retired = name.equals(RETIRED) && (location || owner.equals("shadow/starfarer_obf/class_000099")
                || owner.equals(CAMPAIGN + "save/LoadGameDialog$o"));
        require(!key.equals("starfarer_obf.jar#000051") && !source && !getter && !retired,
                "reserved hyperspace site: " + key);
    }

    static void apply(ResolvedClass map, ClassNode stock, ClassNode node) {
        require(LOCATION.equals(map.intermediary()) && BASE.equals(map.source()) && BASE.equals(stock.name)
                && BASE.equals(node.name) && node.methods.stream().noneMatch(m -> m.name.equals(RETIRED)),
                "unexpected hyperspace display owner or stale patch");
        var getter = method(node, "getDisplayName");
        var id = method(node, "getId");
        requireStockShape(method(stock, "getDisplayName"), getter, 3);
        requireStockShape(method(stock, "getId"), id, 4);
        var body = ops(getter);
        var identity = ops(id);
        require(readsName(body) && readsName(identity)
                && identity.get(2) instanceof MethodInsnNode lower && lower.getOpcode() == INVOKEVIRTUAL
                && lower.owner.equals("java/lang/String") && lower.name.equals("toLowerCase")
                && lower.desc.equals(TEXT) && !lower.itf,
                "location display name or ID drift");

        // All six name formatters and SaveGameData.setLocDesc consume this getter. Keep the raw
        // field value on the stack for other locations, renamed hyperspace and null names.
        var code = new InsnList();
        var done = new LabelNode();
        code.add(new VarInsnNode(ALOAD, 0));
        code.add(new TypeInsnNode(INSTANCEOF, CAMPAIGN + "Hyperspace"));
        code.add(new JumpInsnNode(IFEQ, done));
        code.add(new InsnNode(DUP));
        code.add(new LdcInsnNode("Hyperspace"));
        code.add(new InsnNode(SWAP));
        code.add(new MethodInsnNode(INVOKEVIRTUAL, "java/lang/String", "equals", "(Ljava/lang/Object;)Z", false));
        code.add(new JumpInsnNode(IFEQ, done));
        code.add(new InsnNode(POP));
        code.add(new LdcInsnNode("超空间"));
        code.add(done);
        code.add(new FrameNode(F_SAME1, 0, null, 1, new Object[]{"java/lang/String"}));
        getter.instructions.insertBefore(body.get(2), code);
        getter.maxStack = 3;
    }

    private static boolean readsName(List<AbstractInsnNode> body) {
        return body.get(0) instanceof VarInsnNode v && v.getOpcode() == ALOAD && v.var == 0
                && body.get(1) instanceof FieldInsnNode f && f.getOpcode() == GETFIELD && f.owner.equals(BASE)
                && f.name.equals("displayName") && f.desc.equals("Ljava/lang/String;")
                && body.get(body.size() - 1).getOpcode() == ARETURN;
    }

    private static MethodNode method(ClassNode node, String name) {
        var found = node.methods.stream().filter(m -> m.name.equals(name) && m.desc.equals(TEXT)).toList();
        require(found.size() == 1, "missing location method: " + name);
        return found.get(0);
    }
}
