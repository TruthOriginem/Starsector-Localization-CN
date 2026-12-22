package org.fossic.starsector.preprocessing.v3;

import java.util.ArrayList;
import java.util.List;
import org.fossic.starsector.preprocessing.FrameSupport;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.FrameNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LabelNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.LookupSwitchInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TableSwitchInsnNode;
import org.objectweb.asm.tree.TypeInsnNode;
import org.objectweb.asm.tree.VarInsnNode;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.require;
import static org.objectweb.asm.Opcodes.*;

/** #001226: localize the live market suffix and giant predicate. */
final class MarketPlanetTitleDisplayPatch {
    static final String OWNER = "shadow/starfarer_obf/class_000119";
    static final String METHOD = "method_000228";
    static final String DESC = "(FF)V";
    static final String HELPER = "cn$marketPlanetTitleType";
    private static final String MARKET = "com/fs/starfarer/campaign/econ/Market";
    private static final String ENTITY = "com/fs/starfarer/api/campaign/SectorEntityToken";
    private static final String LOCATION = "com/fs/starfarer/api/campaign/LocationAPI";
    private static final String SYSTEM = "com/fs/starfarer/api/campaign/StarSystemAPI";
    private static final String PLANET = "com/fs/starfarer/campaign/CampaignPlanet";
    static final String SPEC = "com/fs/starfarer/loading/specs/PlanetSpec";
    private static final String STRING = "java/lang/String";
    private static final String STR = "Ljava/lang/String;";
    private static final String GET_STRING = "()" + STR;
    private static final String STRING_TEST = "(" + STR + ")Z";
    private static final String BUILDER = "java/lang/StringBuilder";
    private static final String APPEND = "(" + STR + ")L" + BUILDER + ";";
    private static final String GET_SPEC = "()L" + SPEC + ";";
    private static final String GET_PRIMARY = "()L" + ENTITY + ";";
    private static final String VALUE_OF = "(Ljava/lang/Object;)" + STR;
    static final String WORLD = "行星";
    static final String GIANT = "巨" + WORLD;

    private MarketPlanetTitleDisplayPatch() {}

    static void apply(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        check(OWNER.equals(map.intermediary()) && map.source().equals(stock.name) && stock.name.equals(overlay.name),
                "class identity");
        check(overlay.methods.stream().noneMatch(m -> HELPER.equals(m.name)), "already patched");
        var original = map.method(stock, METHOD, DESC);
        var method = map.method(overlay, METHOD, DESC);
        check(DESC.equals(method.desc) && (method.access & ACC_STATIC) == 0, "instance sizeChanged descriptor");
        DisplayShadowMain.requireStockShape(original, method, 1420);
        site(stock.name, original);
        var site = site(overlay.name, method);

        site.world().cst = WORLD;
        site.giant().cst = GIANT;
    }

    private record Site(LdcInsnNode world, LdcInsnNode giant) {}

    private static Site site(String owner, MethodNode method) {
        var code = ops(method);
        var hits = code.stream().filter(n -> n instanceof LdcInsnNode ldc && " World".equals(ldc.cst)).toList();
        check(hits.size() == 1, "live World anchor must be unique");
        int anchor = code.indexOf(hits.get(0));
        check(anchor == 104 && method.maxStack >= 2, "RC10 title position/stack");
        var c = new Cursor(code, anchor - 35);
        var start = c.op(ALOAD, 0);
        var market = c.field(owner, "L" + MARKET + ";");
        c.call(INVOKEVIRTUAL, MARKET, "getName", GET_STRING);
        int marketName = c.local(ASTORE);
        c.literal("");
        int fragment = c.local(ASTORE);
        c.op(ALOAD, 0); check(c.field(owner, market.desc).name.equals(market.name), "market field");
        c.call(INVOKEVIRTUAL, MARKET, "getPrimaryEntity", GET_PRIMARY);
        c.type(INSTANCEOF, PLANET);
        var nonPlanet = c.jump(IFEQ);
        c.op(ALOAD, 0); check(c.field(owner, market.desc).name.equals(market.name), "primary market field");
        c.call(INVOKEVIRTUAL, MARKET, "getPrimaryEntity", GET_PRIMARY);
        c.type(CHECKCAST, PLANET);
        int planet = c.local(ASTORE);
        c.builderFromSpec(planet, true, " world", fragment);
        var world = c.builderFromSpec(planet, false, " World", fragment);
        c.op(ALOAD, planet);
        c.call(INVOKEVIRTUAL, PLANET, "getSpec", GET_SPEC);
        c.call(INVOKEVIRTUAL, SPEC, "getName", GET_STRING);
        c.call(INVOKEVIRTUAL, STRING, "toLowerCase", GET_STRING);
        var giant = c.literal("giant");
        c.call(INVOKEVIRTUAL, STRING, "endsWith", STRING_TEST);
        var giantTest = c.jump(IFEQ);
        c.op(ALOAD, planet);
        c.call(INVOKEVIRTUAL, PLANET, "getSpec", GET_SPEC);
        c.call(INVOKEVIRTUAL, SPEC, "getName", GET_STRING);
        var lastStore = c.op(ASTORE, fragment);
        var join = c.literal("");
        c.op(ASTORE, planet); // The stock code immediately reuses the planet slot for location text.
        check(next(nonPlanet.label) == join && next(giantTest.label) == join, "planet/non-planet join");
        var frames = new ArrayList<FrameNode>();
        for (var n = lastStore.getNext(); n != join; n = n.getNext()) {
            if (n instanceof FrameNode frame) frames.add(frame);
        }
        check(frames.size() == 1, "unique stock join frame");
        var frame = frames.get(0);
        var state = FrameSupport.expandAt(owner, method, frame);
        check(state.stack().isEmpty() && state.locals().size() == FrameSupport.slots(state.locals())
                && state.locals().size() == planet && marketName < planet && fragment < planet
                && STRING.equals(state.locals().get(marketName)) && STRING.equals(state.locals().get(fragment)),
                "stock title frame locals");
        check(marketName != fragment && planet != fragment && planet != marketName, "distinct title locals");

        // Follow the fragment to the title append. An ordinary overlay may already have translated the delimiter.
        c.op(ALOAD, 0);
        var entityField = c.field(owner, "L" + ENTITY + ";");
        c.call(INVOKEINTERFACE, ENTITY, "getContainingLocation", "()L" + LOCATION + ";");
        c.type(INSTANCEOF, SYSTEM);
        var noSystem = c.jump(IFEQ);
        c.op(ALOAD, 0); check(c.field(owner, entityField.desc).name.equals(entityField.name), "location field");
        c.call(INVOKEINTERFACE, ENTITY, "getContainingLocation", "()L" + LOCATION + ";");
        c.call(INVOKEINTERFACE, LOCATION, "getName", GET_STRING);
        c.literal(null); c.literal(null);
        c.call(INVOKEVIRTUAL, STRING, "replace", "(Ljava/lang/CharSequence;Ljava/lang/CharSequence;)" + STR);
        c.op(ASTORE, planet);
        var hasSystem = c.jump(GOTO);
        check(next(noSystem.label) == c.literal(null), "location alternative");
        c.op(ASTORE, planet);
        check(next(hasSystem.label) == code.get(c.index), "location join");
        c.op(ALOAD, fragment);
        c.call(INVOKEVIRTUAL, STRING, "isEmpty", "()Z");
        var skip = c.jump(IFNE);
        c.type(NEW, BUILDER); c.op(DUP); c.op(ALOAD, marketName);
        c.call(INVOKESTATIC, STRING, "valueOf", VALUE_OF);
        c.call(INVOKESPECIAL, BUILDER, "<init>", "(" + STR + ")V");
        c.literal(null);
        c.call(INVOKEVIRTUAL, BUILDER, "append", APPEND);
        c.op(ALOAD, fragment);
        c.call(INVOKEVIRTUAL, BUILDER, "append", APPEND);
        c.call(INVOKEVIRTUAL, BUILDER, "toString", GET_STRING);
        c.op(ASTORE, marketName);
        check(next(skip.label) == code.get(c.index), "market title append join");

        // Require the checked title block to have no external entry points.
        var core = code.subList(code.indexOf(start) + 1, code.indexOf(join));
        for (var n : method.instructions) {
            if (n instanceof JumpInsnNode jump) check(!core.contains(next(jump.label)), "external title branch");
            if (n instanceof TableSwitchInsnNode sw) checkSwitch(core, sw.dflt, sw.labels);
            if (n instanceof LookupSwitchInsnNode sw) checkSwitch(core, sw.dflt, sw.labels);
        }
        for (var handler : method.tryCatchBlocks) check(!core.contains(next(handler.handler)), "title catcher");
        return new Site(world, giant);
    }

    private static void checkSwitch(List<AbstractInsnNode> core, LabelNode dflt, List<LabelNode> labels) {
        check(!core.contains(next(dflt)) && labels.stream().noneMatch(label -> core.contains(next(label))),
                "external title switch");
    }

    private static AbstractInsnNode next(AbstractInsnNode n) {
        while (n != null && n.getOpcode() < 0) n = n.getNext();
        return n;
    }

    private static void check(boolean condition, String context) { require(condition, "#001226: " + context); }

    private static final class Cursor {
        private final List<AbstractInsnNode> code;
        private int index;
        Cursor(List<AbstractInsnNode> code, int index) { this.code = code; this.index = index; }
        AbstractInsnNode op(int opcode) {
            var n = code.get(index++);
            check(n.getOpcode() == opcode, "unexpected title opcode at " + (index - 1));
            return n;
        }
        int local(int opcode) { return ((VarInsnNode) op(opcode)).var; }
        AbstractInsnNode op(int opcode, int local) {
            var n = op(opcode);
            check(((VarInsnNode) n).var == local, "title local");
            return n;
        }
        void type(int opcode, String type) {
            check(((TypeInsnNode) op(opcode)).desc.equals(type), "expected " + type);
        }
        JumpInsnNode jump(int opcode) { return (JumpInsnNode) op(opcode); }
        LdcInsnNode literal(String text) {
            var n = (LdcInsnNode) op(LDC);
            check(n.cst instanceof String && (text == null || text.equals(n.cst)), "expected title literal " + text);
            return n;
        }
        FieldInsnNode field(String owner, String desc) {
            var n = (FieldInsnNode) op(GETFIELD);
            check(owner.equals(n.owner) && desc.equals(n.desc), "title field receiver");
            return n;
        }
        void call(int opcode, String owner, String method, String desc) {
            var n = (MethodInsnNode) op(opcode);
            check(owner.equals(n.owner) && method.equals(n.name) && desc.equals(n.desc) && n.itf == (opcode == INVOKEINTERFACE),
                    "expected " + owner + "#" + method + desc);
        }
        LdcInsnNode builderFromSpec(int planet, boolean lowerCase, String suffix, int fragment) {
            type(NEW, BUILDER); op(DUP); op(ALOAD, planet);
            call(INVOKEVIRTUAL, PLANET, "getSpec", GET_SPEC);
            call(INVOKEVIRTUAL, SPEC, "getName", GET_STRING);
            if (lowerCase) call(INVOKEVIRTUAL, STRING, "toLowerCase", GET_STRING);
            call(INVOKESTATIC, STRING, "valueOf", VALUE_OF);
            call(INVOKESPECIAL, BUILDER, "<init>", "(" + STR + ")V");
            var literal = literal(suffix);
            call(INVOKEVIRTUAL, BUILDER, "append", APPEND);
            call(INVOKEVIRTUAL, BUILDER, "toString", GET_STRING);
            op(ASTORE, fragment);
            return literal;
        }
    }
}
