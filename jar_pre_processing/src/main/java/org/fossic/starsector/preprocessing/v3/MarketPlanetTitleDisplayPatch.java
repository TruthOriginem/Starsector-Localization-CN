package org.fossic.starsector.preprocessing.v3;

import java.util.ArrayList;
import java.util.List;
import org.fossic.starsector.preprocessing.FrameSupport;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.Label;
import org.objectweb.asm.MethodVisitor;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.FrameNode;
import org.objectweb.asm.tree.InsnList;
import org.objectweb.asm.tree.InsnNode;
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

/** #001226: format approved live PlanetSpec names at the market title's display boundary. */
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
    static final String HELPER_DESC = "(L" + SPEC + ";" + STR + ")" + STR;

    private enum Kind { PLANET, GIANT, STAR }
    private record Names(Kind kind, String name, String... ids) {}

    // Exact effective data-overlay values, grouped only when name and both flags are identical.
    // No wildcard and no language or suffix heuristic. No table is allocated in the game class.
    private static final List<Names> APPROVED = List.of(
            planet("干旱", "arid"),
            planet("荒芜", "barren", "barren2", "barren3", "barren_castiron", "barren_venuslike"),
            planet("荒芜-轰击地貌", "barren-bombarded"),
            planet("荒芜-沙漠地貌", "barren-desert"),
            planet("冰火山", "cryovolcanic"),
            planet("沙漠", "desert", "desert1"),
            planet("冰冻", "frozen", "frozen1", "frozen2", "frozen3"),
            planet("辐射", "irradiated"),
            planet("丛林", "jungle"),
            planet("火山", "lava", "lava_minor"),
            planet("冰岩", "rocky_ice"),
            planet("金属-岩质地貌", "rocky_metallic"),
            planet("不稳定岩质", "rocky_unstable"),
            planet("类地", "terran"),
            planet("异常类地", "terran-eccentric"),
            planet("剧毒", "toxic", "toxic_cold"),
            planet("苔原", "tundra"),
            planet("海洋", "water"),
            new Names(Kind.GIANT, "气态巨行星", "gas_giant"),
            new Names(Kind.GIANT, "冰态巨行星", "ice_giant"),
            star("黑洞", "black_hole"),
            star("星云", "nebula_center_average"),
            star("星云 (古老)", "nebula_center_old"),
            star("星云 (年轻)", "nebula_center_young"),
            star("蓝巨星", "star_blue_giant"),
            star("蓝超巨星", "star_blue_supergiant"),
            star("褐矮星", "star_browndwarf"),
            star("中子星", "star_neutron"),
            star("橙矮星", "star_orange"),
            star("橙巨星", "star_orange_giant"),
            star("红矮星", "star_red_dwarf"),
            star("红巨星", "star_red_giant"),
            star("红超巨星", "star_red_supergiant"),
            star("白矮星", "star_white"),
            star("黄矮星", "star_yellow"));

    private MarketPlanetTitleDisplayPatch() {}
    private static Names planet(String name, String... ids) { return new Names(Kind.PLANET, name, ids); }
    private static Names star(String name, String id) { return new Names(Kind.STAR, name, id); }

    static void apply(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        check(OWNER.equals(map.intermediary()) && map.source().equals(stock.name) && stock.name.equals(overlay.name),
                "class identity");
        check(overlay.methods.stream().noneMatch(m -> HELPER.equals(m.name)), "already patched");
        var original = map.method(stock, METHOD, DESC);
        var method = map.method(overlay, METHOD, DESC);
        check(DESC.equals(method.desc) && (method.access & ACC_STATIC) == 0, "instance sizeChanged descriptor");
        DisplayShadowMain.requireStockShape(original, method, ops(original).size());
        var site = site(overlay.name, method);

        // Reuse the actual spec consumed by the original suffix predicate. In particular,
        // CampaignPlanet#getSpec clones its result; don't add another call or change any of the old calls.
        int savedSpec = method.maxLocals;
        var planetLocals = new ArrayList<>(site.state().locals());
        planetLocals.add(PLANET);
        check(FrameSupport.slots(planetLocals) <= savedSpec, "spec temporary overlaps frame");
        while (FrameSupport.slots(planetLocals) < savedSpec) planetLocals.add(TOP);
        planetLocals.add(SPEC);
        var planetFrame = new FrameSupport.State(planetLocals, List.of()).fullFrame();
        var helper = makeHelper(overlay.name);

        var save = new InsnList();
        save.add(new InsnNode(DUP));
        save.add(new VarInsnNode(ASTORE, savedSpec));
        method.instructions.insert(site.spec(), save);
        var planetJoin = new LabelNode();
        var edit = new InsnList();
        edit.add(planetJoin);
        edit.add(planetFrame);
        edit.add(new VarInsnNode(ALOAD, savedSpec));
        edit.add(new VarInsnNode(ALOAD, site.fragment()));
        edit.add(new MethodInsnNode(INVOKESTATIC, overlay.name, HELPER, HELPER_DESC, false));
        edit.add(new VarInsnNode(ASTORE, site.fragment()));
        method.instructions.insert(site.lastPlanetStore(), edit);
        site.giantTest().label = planetJoin;
        // The non-planet edge still skips the entire fragment, including the helper.
        // Restore the old frame's expanded state after inserting the new predecessor frame.
        method.instructions.set(site.joinFrame(), site.state().fullFrame());
        method.maxLocals++;
        method.maxStack = Math.max(method.maxStack, 2);
        overlay.methods.add(helper);
    }

    private record Site(MethodInsnNode spec, JumpInsnNode giantTest, AbstractInsnNode lastPlanetStore,
                        FrameNode joinFrame, FrameSupport.State state, int planet, int fragment) {}

    private static Site site(String owner, MethodNode method) {
        var code = ops(method);
        var hits = code.stream().filter(n -> n instanceof LdcInsnNode ldc && " World".equals(ldc.cst)).toList();
        check(hits.size() == 1, "live World anchor must be unique");
        int anchor = code.indexOf(hits.get(0));
        check(anchor >= 35 && code.size() > anchor + 47, "title bounds");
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
        c.builderFromSpec(planet, false, " World", fragment);
        c.op(ALOAD, planet);
        var spec = c.call(INVOKEVIRTUAL, PLANET, "getSpec", GET_SPEC);
        c.call(INVOKEVIRTUAL, SPEC, "getName", GET_STRING);
        c.call(INVOKEVIRTUAL, STRING, "toLowerCase", GET_STRING);
        c.literal("giant");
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

        // The rewritten edge may only be reached through the checked cast and spec capture.
        var core = code.subList(code.indexOf(start) + 1, code.indexOf(join));
        for (var n : method.instructions) {
            if (n instanceof JumpInsnNode jump) check(!core.contains(next(jump.label)), "external title branch");
            if (n instanceof TableSwitchInsnNode sw) checkSwitch(core, sw.dflt, sw.labels);
            if (n instanceof LookupSwitchInsnNode sw) checkSwitch(core, sw.dflt, sw.labels);
        }
        for (var handler : method.tryCatchBlocks) check(!core.contains(next(handler.handler)), "title catcher");
        return new Site(spec, giantTest, lastStore, frame, state, planet, fragment);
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
        MethodInsnNode call(int opcode, String owner, String method, String desc) {
            var n = (MethodInsnNode) op(opcode);
            check(owner.equals(n.owner) && method.equals(n.name) && desc.equals(n.desc) && n.itf == (opcode == INVOKEINTERFACE),
                    "expected " + owner + "#" + method + desc);
            return n;
        }
        void builderFromSpec(int planet, boolean lowerCase, String suffix, int fragment) {
            type(NEW, BUILDER); op(DUP); op(ALOAD, planet);
            call(INVOKEVIRTUAL, PLANET, "getSpec", GET_SPEC);
            call(INVOKEVIRTUAL, SPEC, "getName", GET_STRING);
            if (lowerCase) call(INVOKEVIRTUAL, STRING, "toLowerCase", GET_STRING);
            call(INVOKESTATIC, STRING, "valueOf", VALUE_OF);
            call(INVOKESPECIAL, BUILDER, "<init>", "(" + STR + ")V");
            literal(suffix);
            call(INVOKEVIRTUAL, BUILDER, "append", APPEND);
            call(INVOKEVIRTUAL, BUILDER, "toString", GET_STRING);
            op(ASTORE, fragment);
        }
    }

    private static MethodNode makeHelper(String owner) {
        return makeHelper(owner, HELPER, false);
    }

    // Used by planet intel, where only the surviving stock " World" fragment may change.
    static MethodNode makeHelper(String owner, String helper, boolean worldOnly) {
        // Compute frames for the generated helper in isolation, never for the game's method/class.
        var writer = new ClassWriter(ClassWriter.COMPUTE_FRAMES);
        writer.visit(V17, ACC_SUPER, owner, null, "java/lang/Object", null);
        var m = writer.visitMethod(ACC_PRIVATE | ACC_STATIC | ACC_SYNTHETIC, helper, HELPER_DESC, null, null);
        var fallback = new Label();
        m.visitCode();
        specGetter(m, "getPlanetType", GET_STRING);
        m.visitVarInsn(ASTORE, 2);
        for (var names : APPROVED) {
            var hit = new Label();
            var next = new Label();
            for (int i = 0; i < names.ids().length; i++) {
                m.visitLdcInsn(names.ids()[i]);
                m.visitVarInsn(ALOAD, 2);
                equals(m);
                if (i + 1 < names.ids().length) m.visitJumpInsn(IFNE, hit);
                else m.visitJumpInsn(IFEQ, next);
            }
            m.visitLabel(hit);
            specGetter(m, "getName", GET_STRING);
            m.visitVarInsn(ASTORE, 3);
            m.visitLdcInsn(names.name());
            m.visitVarInsn(ALOAD, 3);
            equals(m);
            m.visitJumpInsn(IFEQ, fallback);
            if (worldOnly) {
                m.visitVarInsn(ALOAD, 3);
                m.visitLdcInsn(" World");
                m.visitMethodInsn(INVOKEVIRTUAL, STRING, "concat", "(" + STR + ")" + STR, false);
                m.visitVarInsn(ALOAD, 1);
                equals(m);
                m.visitJumpInsn(IFEQ, fallback);
            }
            specGetter(m, "isStar", "()Z");
            m.visitJumpInsn(names.kind() == Kind.STAR ? IFEQ : IFNE, fallback);
            specGetter(m, "isGasGiant", "()Z");
            m.visitJumpInsn(names.kind() == Kind.GIANT ? IFEQ : IFNE, fallback);
            m.visitVarInsn(ALOAD, 3);
            if (names.kind() == Kind.PLANET) {
                m.visitLdcInsn("行星");
                m.visitMethodInsn(INVOKEVIRTUAL, STRING, "concat", "(" + STR + ")" + STR, false);
            }
            m.visitInsn(ARETURN);
            m.visitLabel(next);
        }
        m.visitLabel(fallback);
        m.visitVarInsn(ALOAD, 1);
        m.visitInsn(ARETURN);
        m.visitMaxs(0, 0);
        m.visitEnd();
        writer.visitEnd();
        return DisplayShadowMain.parse(new ClassReader(writer.toByteArray())).methods.get(0);
    }

    private static void specGetter(MethodVisitor m, String method, String desc) {
        m.visitVarInsn(ALOAD, 0);
        m.visitMethodInsn(INVOKEVIRTUAL, SPEC, method, desc, false);
    }

    private static void equals(MethodVisitor m) {
        m.visitMethodInsn(INVOKEVIRTUAL, STRING, "equals", "(Ljava/lang/Object;)Z", false);
    }
}
