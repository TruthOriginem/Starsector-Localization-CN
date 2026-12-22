package org.fossic.starsector.preprocessing.v3;

import java.util.List;
import org.fossic.starsector.preprocessing.FrameSupport;
import org.objectweb.asm.tree.*;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.MarketPlanetTitleDisplayPatch.SPEC;
import static org.objectweb.asm.Opcodes.*;

/** #001267: project only the native planet-intel heading's final type fragment. */
final class PlanetIntelTitleDisplayPatch {
    static final String OWNER = "shadow/starfarer_obf/class_000132";
    static final String METHOD = "method_000243";
    static final String DESC = "(FF)V";
    static final String HELPER = "cn$planetIntelTitleType";
    private static final String PLANET = "com/fs/starfarer/campaign/CampaignPlanet";
    private static final String STRING = "java/lang/String";
    private static final String GET_SPEC = "()L" + SPEC + ";";
    private static final String GET_NAME = "()Ljava/lang/String;";

    private PlanetIntelTitleDisplayPatch() {}

    static void checkOrdinaryBinding(String key, String owner, String method, String desc, int ordinal) {
        boolean reservedKey = key.equals("starfarer_obf.jar#001266") || key.equals("starfarer_obf.jar#001267")
                || key.equals("starfarer_obf.jar#001268");
        // Protect the in-place pair and the previous post-display ordinals.
        boolean reservedSite = OWNER.equals(owner) && METHOD.equals(method) && DESC.equals(desc)
                && (ordinal == 65 || ordinal == 76 || ordinal == 78 || ordinal == 84 || ordinal == 86);
        check(!reservedKey && !reservedSite, "reserved stock planet-intel title input: " + key);
    }

    static void apply(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        check(OWNER.equals(map.intermediary()) && map.source().equals(stock.name) && stock.name.equals(overlay.name),
                "class identity");
        check(overlay.methods.stream().noneMatch(m -> HELPER.equals(m.name)), "already patched");
        var base = map.method(stock, METHOD, DESC);
        var method = map.method(overlay, METHOD, DESC);
        DisplayShadowMain.requireStockShape(base, method, 1083);
        var code = ops(method);
        check(DESC.equals(method.desc) && (method.access & ACC_STATIC) == 0, "method descriptor/access");
        for (var input : List.of(ops(base), code)) {
            literal(input, 65, " world"); // overwritten before display
            literal(input, 76, " World");
            literal(input, 84, "giant");
        }

        local(code, 71, ALOAD, 9);
        var spec = call(code, 72, INVOKEVIRTUAL, PLANET, "getSpec", GET_SPEC);
        call(code, 73, INVOKEVIRTUAL, SPEC, "getName", GET_NAME);
        call(code, 77, INVOKEVIRTUAL, "java/lang/StringBuilder", "append", "(Ljava/lang/String;)Ljava/lang/StringBuilder;");
        call(code, 78, INVOKEVIRTUAL, "java/lang/StringBuilder", "toString", GET_NAME);
        local(code, 79, ASTORE, 10);
        local(code, 80, ALOAD, 9);
        call(code, 81, INVOKEVIRTUAL, PLANET, "getSpec", GET_SPEC);
        call(code, 82, INVOKEVIRTUAL, SPEC, "getName", GET_NAME);
        call(code, 83, INVOKEVIRTUAL, STRING, "toLowerCase", GET_NAME);
        call(code, 85, INVOKEVIRTUAL, STRING, "endsWith", "(Ljava/lang/String;)Z");
        var giant = edge(code, 86, IFNE, 90);
        local(code, 87, ALOAD, 9);
        call(code, 88, INVOKEVIRTUAL, PLANET, "isStar", "()Z");
        var notStar = edge(code, 89, IFEQ, 94);
        local(code, 90, ALOAD, 9);
        call(code, 91, INVOKEVIRTUAL, PLANET, "getSpec", GET_SPEC);
        call(code, 92, INVOKEVIRTUAL, SPEC, "getName", GET_NAME);
        local(code, 93, ASTORE, 10);
        local(code, 94, ALOAD, 10);
        call(code, 95, INVOKEVIRTUAL, STRING, "isEmpty", "()Z");
        edge(code, 96, IFNE, 118);
        local(code, 104, ALOAD, 10);
        local(code, 107, ASTORE, 7);
        edge(code, 108, GOTO, 118);
        local(code, 151, ALOAD, 7);
        call(code, 159, INVOKESTATIC, "com/fs/starfarer/ui/d", "createHeading",
                "(Ljava/lang/String;Ljava/lang/String;FFLjava/awt/Color;Ljava/awt/Color;Lcom/fs/starfarer/api/ui/Alignment;)Lcom/fs/starfarer/ui/d;");

        check(code.get(42) instanceof TypeInsnNode cast && cast.getOpcode() == INSTANCEOF && PLANET.equals(cast.desc),
                "planet-only branch");
        edge(code, 43, IFEQ, 109);
        var capStart = code.indexOf(spec);
        var core = code.subList(capStart, 109);
        for (var insn : method.instructions) {
            if (insn instanceof JumpInsnNode jump) {
                check(jump == giant || jump == notStar || !core.contains(next(jump.label)), "unproved type branch");
            } else if (insn instanceof TableSwitchInsnNode sw) {
                noSwitchInto(core, sw.dflt, sw.labels);
            } else if (insn instanceof LookupSwitchInsnNode sw) {
                noSwitchInto(core, sw.dflt, sw.labels);
            }
        }
        for (var handler : method.tryCatchBlocks) {
            check(!core.contains(next(handler.handler)), "handler enters type projection");
        }

        var giantFrame = frameAt(code.get(90));
        var joinFrame = frameAt(code.get(94));
        var otherFrame = frameAt(code.get(109));
        for (var insn = spec.getNext(); insn != code.get(109); insn = insn.getNext()) {
            check(!(insn instanceof FrameNode) || insn == giantFrame || insn == joinFrame || insn == otherFrame,
                    "additional type frame");
        }
        var state = FrameSupport.expandAt(overlay.name, method, joinFrame);
        var locals = state.locals();
        check(state.stack().isEmpty() && FrameSupport.slots(locals) == locals.size() && locals.size() == 11
                && PLANET.equals(locals.get(9)) && STRING.equals(locals.get(10)) && method.maxLocals >= locals.size(),
                "type locals at join");

        // The native giant and isStar edges already select the unmodified name.
        ((LdcInsnNode) code.get(76)).cst = MarketPlanetTitleDisplayPatch.WORLD;
        ((LdcInsnNode) code.get(84)).cst = MarketPlanetTitleDisplayPatch.GIANT;
    }

    private static FrameNode frameAt(AbstractInsnNode insn) {
        FrameNode found = null;
        for (var n = insn.getPrevious(); n != null && n.getOpcode() < 0; n = n.getPrevious()) {
            if (n instanceof FrameNode frame) {
                check(found == null, "multiple type frames");
                found = frame;
            }
        }
        check(found != null, "missing type frame");
        return found;
    }

    private static void noSwitchInto(List<AbstractInsnNode> core, LabelNode dflt, List<LabelNode> labels) {
        check(!core.contains(next(dflt)) && labels.stream().noneMatch(l -> core.contains(next(l))), "switch enters type projection");
    }

    private static AbstractInsnNode next(AbstractInsnNode n) {
        while (n != null && n.getOpcode() < 0) n = n.getNext();
        return n;
    }

    private static JumpInsnNode edge(List<AbstractInsnNode> code, int at, int opcode, int to) {
        var node = code.get(at);
        check(node instanceof JumpInsnNode jump && jump.getOpcode() == opcode && next(jump.label) == code.get(to), "branch @" + at);
        return (JumpInsnNode) node;
    }

    private static void local(List<AbstractInsnNode> code, int at, int opcode, int slot) {
        check(code.get(at) instanceof VarInsnNode v && v.getOpcode() == opcode && v.var == slot, "local @" + at);
    }

    private static void literal(List<AbstractInsnNode> code, int at, String value) {
        check(code.get(at) instanceof LdcInsnNode l && value.equals(l.cst), "literal @" + at);
    }

    private static MethodInsnNode call(List<AbstractInsnNode> code, int at, int opcode, String owner, String name, String desc) {
        var node = code.get(at);
        check(node instanceof MethodInsnNode m && m.getOpcode() == opcode && !m.itf && owner.equals(m.owner)
                && name.equals(m.name) && desc.equals(m.desc), "call @" + at + " " + name);
        return (MethodInsnNode) node;
    }

    private static void check(boolean ok, String message) {
        DisplayShadowMain.require(ok, "#001267: " + message);
    }
}
