package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.*;
import static org.objectweb.asm.Opcodes.*;

import java.util.List;
import org.objectweb.asm.Type;
import org.objectweb.asm.tree.*;

/** Keep the two civil-war ownership decisions independent of translated display names. */
final class AskoniaResolutionPatch {
    static final String OWNER = "shadow/starfarer_api/class_001001";
    private static final String API = "com/fs/starfarer/api/";
    private static final String FLEETS = API + "impl/campaign/fleets/";
    private static final String ENTITY = API + "campaign/SectorEntityToken";
    private static final String FLEET = API + "campaign/CampaignFleetAPI";
    private static final String TEXT = "()Ljava/lang/String;";
    static final String SOURCE = API + "impl/campaign/intel/events/sd/SDResolution";
    static final String HYDER = "triggerHyderChangesSides";
    static final String VOLTURN = "achillesArrivedAtVolturn";

    private AskoniaResolutionPatch() {}

    static void checkOrdinaryBinding(String key, String owner, String method, String desc, int ordinal) {
        // These two methods contain just one translatable literal: the training assignment.
        boolean guarded = SOURCE.equals(owner) && "()V".equals(desc) && (HYDER.equals(method) || VOLTURN.equals(method));
        boolean training = "starfarer.api.jar#007818".equals(key);
        if (!guarded && !training) return;
        require(guarded && training && HYDER.equals(method) && ordinal == 147,
                "reserved Askonia resolution site: " + key);
    }

    static void apply(ResolvedClass map, ClassNode stock, ClassNode node) {
        require(OWNER.equals(map.intermediary()) && SOURCE.equals(map.source())
                && SOURCE.equals(stock.name) && SOURCE.equals(node.name), "unexpected Askonia owner");
        var hyder = map.method(node, "review_site_007818", "()V");
        var arrival = map.method(node, "patch_volturnArrival", "()V");
        require(HYDER.equals(hyder.name) && VOLTURN.equals(arrival.name), "unexpected Askonia method");
        requireStockShape(map.method(stock, "review_site_007818", "()V"), hyder, 158);
        requireStockShape(map.method(stock, "patch_volturnArrival", "()V"), arrival, 105);
        for (var owner : List.of(stock, node)) {
            var patrol = ops(map.method(owner, "review_site_007818", "()V"));
            var objectives = ops(map.method(owner, "patch_volturnArrival", "()V"));
            checkNameTest(patrol, 60, 7, FLEET, "lion's guard");
            checkNameTest(objectives, 51, 5, ENTITY, "navigation");
            require(patrol.get(56) instanceof LdcInsnNode side && "sindrian_diktat".equals(side.cst)
                    && patrol.get(143) instanceof LdcInsnNode text && (owner != stock || "conducting training exercise".equals(text.cst)),
                    "unexpected Hyder patrol literals");
            require(objectives.get(42) instanceof LdcInsnNode tag && "objective".equals(tag.cst)
                    && objectives.get(58) instanceof LdcInsnNode side && "diktat_achilles".equals(side.cst),
                    "unexpected Volturn objective literals");
        }
        var h = ops(hyder);
        var v = ops(arrival);
        require(jumpsTo(h, 58, IFNE, 60) && jumpsTo(h, 59, GOTO, 98) && jumpsTo(h, 48, GOTO, 98)
                && h.get(65) instanceof VarInsnNode flag && flag.getOpcode() == ISTORE && flag.var == 9,
                "unexpected Hyder patrol loop");
        require(jumpsTo(v, 56, IFEQ, 61) && v.get(57) instanceof VarInsnNode obj && obj.getOpcode() == ALOAD && obj.var == 5
                && v.get(59) instanceof MethodInsnNode set && ENTITY.equals(set.owner) && "setFaction".equals(set.name)
                && "(Ljava/lang/String;)V".equals(set.desc), "unexpected Volturn objective transfer");

        // Reuse the existing loop continuation for both random selection and the first-patrol fallback.
        var exclude = new InsnList();
        exclude.add(new VarInsnNode(ALOAD, 7));
        exclude.add(new LdcInsnNode(Type.getObjectType(FLEETS + "PersonalFleetHoracioCaden")));
        exclude.add(new MethodInsnNode(INVOKESTATIC, FLEETS + "PersonalFleetScript", "getFleet",
                "(Ljava/lang/Class;)L" + FLEET + ";", false));
        exclude.add(new JumpInsnNode(IF_ACMPEQ, ((JumpInsnNode) h.get(59)).label));
        hyder.instructions.insertBefore(h.get(60), exclude);

        // "askonia_nav_buoy".equals(obj.getId()), including when another objective has a null ID.
        arrival.instructions.insertBefore(v.get(51), new LdcInsnNode("askonia_nav_buoy"));
        ((MethodInsnNode) v.get(52)).name = "getId";
        arrival.instructions.remove(v.get(53));
        arrival.instructions.remove(v.get(54));
        arrival.instructions.set(v.get(55), new MethodInsnNode(INVOKEVIRTUAL, "java/lang/String", "equals",
                "(Ljava/lang/Object;)Z", false));
    }

    private static boolean jumpsTo(List<AbstractInsnNode> code, int at, int opcode, int dest) {
        if (!(code.get(at) instanceof JumpInsnNode jump) || jump.getOpcode() != opcode) return false;
        AbstractInsnNode target = jump.label;
        while (target != null && target.getOpcode() < 0) target = target.getNext();
        return target == code.get(dest);
    }

    private static void checkNameTest(List<AbstractInsnNode> code, int at, int slot, String owner, String needle) {
        require(code.get(at) instanceof VarInsnNode load && load.getOpcode() == ALOAD && load.var == slot
                && code.get(at + 1) instanceof MethodInsnNode get && get.getOpcode() == INVOKEINTERFACE
                && owner.equals(get.owner) && "getName".equals(get.name) && TEXT.equals(get.desc)
                && code.get(at + 2) instanceof MethodInsnNode lower && lower.getOpcode() == INVOKEVIRTUAL
                && "java/lang/String".equals(lower.owner) && "toLowerCase".equals(lower.name) && TEXT.equals(lower.desc)
                && code.get(at + 3) instanceof LdcInsnNode literal && needle.equals(literal.cst)
                && code.get(at + 4) instanceof MethodInsnNode contains && contains.getOpcode() == INVOKEVIRTUAL
                && "java/lang/String".equals(contains.owner) && "contains".equals(contains.name)
                && "(Ljava/lang/CharSequence;)Z".equals(contains.desc), "unexpected Askonia name test: " + needle);
    }
}
