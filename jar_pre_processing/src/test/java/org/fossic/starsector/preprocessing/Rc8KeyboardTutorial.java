package org.fossic.starsector.preprocessing;

import java.util.*;
import org.objectweb.asm.*;
import org.objectweb.asm.tree.*;

/** Pinned RC8 tutorial display sites; instruction offsets exclude labels, frames and line numbers. */
final class Rc8KeyboardTutorial implements Opcodes {
    private static final String PREFIX = "com/fs/starfarer/tutorial/";
    record Use(int position, char kind) {}
    record Site(int position, int local, List<Use> uses) {}

    // Each site pins the getName ordinal, its ASTORE local, then every ALOAD and
    // its immediate consumer. An empty list means the local is never read.
    private static Site site(int position, int local, Use... uses) {
        return new Site(position, local, List.of(uses));
    }
    private static Use array(int i) { return new Use(i, 'A'); }
    private static Use append(int i) { return new Use(i, 'B'); }
    private static Use callback(int i) { return new Use(i, 'C'); }
    private static Use valueOf(int i) { return new Use(i, 'V'); }

    private static final Map<String, List<Site>> SITES = Map.of(
            PREFIX + "OoOO", List.of(
                site(2, 1), site(6, 2), site(10, 3), site(14, 4), site(18, 5), site(22, 6),
                site(26, 7), site(30, 8),
                site(34, 9, array(300), array(310)),
                site(38, 10), site(42, 11), site(46, 12), site(50, 13), site(54, 14),
                site(58, 15), site(62, 16), site(66, 17), site(70, 18), site(74, 19),
                site(78, 20), site(82, 21), site(86, 22), site(90, 23), site(94, 24),
                site(98, 25), site(102, 26),
                site(652, 27, array(672), array(691)),
                site(656, 28, array(676), array(695))),
            PREFIX + "super", List.of(
                site(2, 1, array(185), array(216), array(303), append(332)),
                site(6, 2, array(189), array(220), array(307), append(336)),
                site(10, 3, array(299), valueOf(327)),
                site(14, 4, array(193), array(224), array(311), append(340)),
                site(18, 5, array(197), array(228), array(315), append(344)),
                site(22, 6, array(201), array(232)),
                site(26, 7, array(447), array(457), array(478), valueOf(490)),
                site(30, 8, array(383), array(410)),
                site(34, 9, array(506), valueOf(518), array(636), callback(645),
                        valueOf(719), array(732), array(757), array(767)),
                site(38, 10, array(874), array(884)),
                site(42, 11, array(1118), valueOf(1130)),
                site(46, 12), site(50, 13),
                site(54, 14, array(1017), valueOf(1029)),
                site(58, 15), site(62, 16), site(66, 17), site(70, 18),
                site(74, 19, array(371), array(398)),
                site(78, 20, array(375), array(402)),
                site(82, 21, array(379), array(406)),
                site(86, 22), site(90, 23), site(94, 24), site(98, 25),
                site(102, 26, append(164), array(176)),
                site(106, 27), site(110, 28)),
            PREFIX + "void", List.of(
                site(16, 5, append(246), array(258), append(500), append(516)),
                site(22, 6, append(343), append(359)),
                site(28, 7), site(34, 8)));
    static final Set<String> OWNERS = SITES.keySet();

    private Rc8KeyboardTutorial() {}

    static List<Site> sites(String owner) {
        return SITES.get(owner);
    }

    static void apply(ClassNode node) {
        List<MethodInsnNode> calls = validate(node, false);
        for (MethodInsnNode call : calls) { call.owner = node.name; call.name = Rc8KeyboardDisplay.HELPER; }
        node.methods.add(Rc8KeyboardDisplay.helper());
    }
    static void undo(ClassNode node) {
        List<MethodInsnNode> calls = validate(node, true);
        MethodNode helper = node.methods.stream().filter(m -> m.name.equals(Rc8KeyboardDisplay.HELPER)).findFirst().orElseThrow();
        for (MethodInsnNode call : calls) { call.owner = Rc8KeyboardDisplay.OWNER; call.name = "getName"; }
        node.methods.remove(helper);
    }
    private static List<MethodInsnNode> validate(ClassNode node, boolean undo) {
        require(OWNERS.contains(node.name), "owner");
        List<Site> expected = sites(node.name);
        List<MethodInsnNode> selected = new ArrayList<>();
        int methods = 0, helpers = 0, allCalls = 0;
        for (MethodNode method : node.methods) {
            if (method.name.equals(Rc8KeyboardDisplay.HELPER)) {
                helpers++;
                require(undo && Arrays.equals(Rc8KeyboardDisplay.encoded(method),
                        Rc8KeyboardDisplay.encoded(Rc8KeyboardDisplay.helper())), "helper drift");
                continue;
            }
            boolean target = method.name.equals("createScript") && method.desc.equals("()V");
            if (target) methods++;
            List<AbstractInsnNode> ops = Rc8KeyboardDisplay.instructions(method, node.name);
            Map<Integer, Site> positions = new HashMap<>();
            Map<Integer, Site> locals = new HashMap<>();
            if (target) for (Site site : expected) { positions.put(site.position(), site); locals.put(site.local(), site); }
            Map<Integer, List<Use>> actual = new HashMap<>();
            for (int i = 0; i < ops.size(); i++) {
                AbstractInsnNode op = ops.get(i);
                if (op instanceof MethodInsnNode call && ((call.owner.equals(Rc8KeyboardDisplay.OWNER) && call.name.equals("getName") && call.desc.equals(Rc8KeyboardDisplay.DESC))
                        || (call.owner.equals(node.name) && call.name.equals(Rc8KeyboardDisplay.HELPER)))) {
                    allCalls++;
                    Site site = positions.get(i);
                    require(site != null && call.getOpcode() == INVOKESTATIC && !call.itf && call.desc.equals(Rc8KeyboardDisplay.DESC), "unexpected call position or signature");
                    boolean chosen = !site.uses().isEmpty();
                    require(call.owner.equals(undo && chosen ? node.name : Rc8KeyboardDisplay.OWNER)
                            && call.name.equals(undo && chosen ? Rc8KeyboardDisplay.HELPER : "getName"), "partial or unexpected redirect");
                    require(i + 1 < ops.size() && ops.get(i + 1) instanceof VarInsnNode store
                            && store.getOpcode() == ASTORE && store.var == site.local(), "store drift");
                    if (chosen) selected.add(call);
                }
                if (op instanceof VarInsnNode var && locals.containsKey(var.var)) {
                    Site site = locals.get(var.var);
                    if (i == site.position() + 1) continue;
                    require(var.getOpcode() == ALOAD && i > site.position() && i + 1 < ops.size(), "local write or use drift");
                    actual.computeIfAbsent(var.var, k -> new ArrayList<>()).add(new Use(i, sink(ops.get(i + 1), node.name)));
                }
                if (op instanceof IincInsnNode inc && locals.containsKey(inc.var)) require(false, "local write drift");
            }
            if (target) for (Site site : expected)
                require(site.uses().equals(actual.getOrDefault(site.local(), List.of())), "read position or sink drift: " + site.local());
        }
        require(methods == 1 && helpers == (undo ? 1 : 0) && allCalls == expected.size()
                && selected.size() == expected.stream().filter(s -> !s.uses().isEmpty()).count(), "class shape drift");
        return selected;
    }
    private static char sink(AbstractInsnNode op, String owner) {
        if (op.getOpcode() == AASTORE) return 'A';
        if (op instanceof MethodInsnNode m && !m.itf) {
            if (m.getOpcode() == INVOKEVIRTUAL && m.owner.equals("java/lang/StringBuilder") && m.name.equals("append")
                    && m.desc.equals("(Ljava/lang/String;)Ljava/lang/StringBuilder;")) return 'B';
            if (m.getOpcode() == INVOKESTATIC && m.owner.equals("java/lang/String") && m.name.equals("valueOf")
                    && m.desc.equals("(Ljava/lang/Object;)Ljava/lang/String;")) return 'V';
            if (m.getOpcode() == INVOKESPECIAL && m.owner.equals(owner + "$8") && m.name.equals("<init>")
                    && m.desc.equals("(L" + owner + ";Ljava/lang/String;)V")) return 'C';
        }
        throw new IllegalStateException("RC8 tutorial: unexpected read sink");
    }
    private static void require(boolean condition, String reason) {
        if (!condition) throw new IllegalStateException("RC8 tutorial: " + reason);
    }
}
