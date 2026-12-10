package org.fossic.starsector.preprocessing.v3;

import java.util.ArrayList;
import java.util.List;
import org.fossic.starsector.preprocessing.FrameSupport;
import org.objectweb.asm.tree.*;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.MarketPlanetTitleDisplayPatch.HELPER_DESC;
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
        boolean reservedSite = OWNER.equals(owner) && METHOD.equals(method) && DESC.equals(desc)
                && (ordinal == 65 || ordinal == 78 || ordinal == 86);
        check(!reservedKey && !reservedSite, "reserved stock planet-intel title input: " + key);
    }

    static void apply(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        check(OWNER.equals(map.intermediary()) && map.source().equals(stock.name) && stock.name.equals(overlay.name),
                "class identity");
        check(overlay.methods.stream().noneMatch(m -> HELPER.equals(m.name)), "already patched");
        var base = map.method(stock, METHOD, DESC);
        var method = map.method(overlay, METHOD, DESC);
        DisplayShadowMain.requireStockShape(base, method, ops(base).size());
        var code = ops(method);
        check(code.size() > 161 && (method.access & ACC_STATIC) == 0, "method bounds/access");
        literal(code, 65, " world");
        literal(code, 76, " World");
        literal(code, 84, "giant");

        var spec = call(code, 72, INVOKEVIRTUAL, PLANET, "getSpec", GET_SPEC);
        call(code, 73, INVOKEVIRTUAL, SPEC, "getName", GET_NAME);
        local(code, 71, ALOAD, 9);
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
        call(code, 159, INVOKESTATIC, "com/fs/starfarer/ui/oO0o", "createHeading",
                "(Ljava/lang/String;Ljava/lang/String;FFLjava/awt/Color;Ljava/awt/Color;Lcom/fs/starfarer/api/ui/Alignment;)Lcom/fs/starfarer/ui/oO0o;");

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
        int savedSpec = method.maxLocals;
        var originalJoin = FrameSupport.expandAt(overlay.name, method, joinFrame);
        var projectionState = withSpec(originalJoin, savedSpec);
        var helper = MarketPlanetTitleDisplayPatch.makeHelper(overlay.name, HELPER, true);

        // Use the exact spec from the capitalized World producer (getSpec clones).
        var save = new InsnList();
        save.add(new InsnNode(DUP));
        save.add(new VarInsnNode(ASTORE, savedSpec));
        method.instructions.insert(spec, save);
        // Only the stock non-star / not-endsWith(giant) edge can project. The raw
        // branch skips the helper even when a mod returns a different spec per call.
        var projection = new LabelNode();
        var project = new InsnList();
        project.add(new JumpInsnNode(GOTO, notStar.label));
        project.add(projection);
        project.add(projectionState.fullFrame());
        project.add(new VarInsnNode(ALOAD, savedSpec));
        project.add(new VarInsnNode(ALOAD, 10));
        project.add(new MethodInsnNode(INVOKESTATIC, overlay.name, HELPER, HELPER_DESC, false));
        project.add(new VarInsnNode(ASTORE, 10));
        method.instructions.insert(code.get(93), project);
        notStar.label = projection;
        method.instructions.set(joinFrame, originalJoin.fullFrame());
        method.maxLocals++;
        method.maxStack++;
        overlay.methods.add(helper);
    }

    private static FrameSupport.State withSpec(FrameSupport.State state, int slot) {
        var locals = new ArrayList<>(state.locals());
        check(state.stack().isEmpty() && FrameSupport.slots(locals) == locals.size() && locals.size() == 11
                && PLANET.equals(locals.get(9)) && STRING.equals(locals.get(10)) && slot >= locals.size(),
                "type locals at join");
        while (locals.size() < slot) locals.add(TOP);
        locals.add(SPEC);
        return new FrameSupport.State(locals, List.of());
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
