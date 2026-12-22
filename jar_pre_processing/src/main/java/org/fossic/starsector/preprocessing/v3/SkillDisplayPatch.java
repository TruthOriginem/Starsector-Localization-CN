package org.fossic.starsector.preprocessing.v3;

import java.util.HashSet;
import java.util.List;
import java.util.Set;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LabelNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.LookupSwitchInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TableSwitchInsnNode;
import org.objectweb.asm.tree.TypeInsnNode;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.require;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.requireStockShape;
import static org.objectweb.asm.Opcodes.*;

/** Validate the stock builders without taking ownership of the panel or aptitude display strings. */
final class SkillDisplayPatch {
    static final String OBF_OWNER = "shadow/starfarer_obf/class_000316";
    static final String API_OWNER = "shadow/starfarer_api/class_000598";
    static final String MISC = "com/fs/starfarer/api/util/Misc";
    private static final String STRING = "Ljava/lang/String;";
    private static final String BUILDER = "java/lang/StringBuilder";
    private static final String POINT = " point";
    private static final String ELITE = " point to make elite";
    private static final String PARA1 = "Reassigning your skills uses a ";
    private static final String PARA2 = "Elite skills that are unassigned can be re-made elite later without requiring another ";

    private SkillDisplayPatch() {}

    // All offsets are counted on pinned RC10 source methods, and checked against stock and literal inputs.
    // IDs in the audit ledger, not these offsets, are the migration identities.
    private record Slice(int start, int read, int end, List<String> expected) {
        static Slice term(int start) {
            return new Slice(start, start + 3, start + 7, List.of(POINT));
        }

        static Slice requires(int start) {
            return new Slice(start, start + 4, start + 8, List.of("Requires a ", ELITE));
        }
    }

    static void panel(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        checkPanelMethod(map, stock, overlay, "method_000542", "(Ljava/lang/String;)Lcom/fs/starfarer/coreui/k$oo;", 323,
                List.of(new Slice(178, 182, 186, List.of("Spend a ", ELITE)),
                        Slice.term(190), Slice.requires(244), Slice.requires(306)));
        checkPanelMethod(map, stock, overlay, "method_000544", "()V", 923,
                List.of(new Slice(180, 182, 188, List.of(" points"))));
        checkPanelMethod(map, stock, overlay, "method_000545", "()V", 150,
                List.of(new Slice(54, 56, 59, List.of(PARA1, " point and will not grant bonus experience.\n\n")),
                        new Slice(60, 62, 65, List.of(PARA2, " point.\n\n")),
                        Slice.term(100), Slice.term(111)));
    }

    private static void checkPanelMethod(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay,
                                         String name, String desc, int count, List<Slice> slices) {
        var original = map.method(stock, name, desc);
        var method = map.method(overlay, name, desc);
        requireStockShape(original, method, count);
        for (var source : List.of(original, method)) {
            require(source.tryCatchBlocks.isEmpty(), "unexpected handler in " + name);
            var code = ops(source);
            var targets = branchTargets(source);
            require(code.stream().filter(n -> isStoryField(n, GETSTATIC)).count() == slices.size(),
                    "unexpected STORY read count in " + name);
            for (var slice : slices) {
                var nodes = code.subList(slice.start, slice.end + 1);
                var literals = nodes.stream().filter(LdcInsnNode.class::isInstance).map(n -> ((LdcInsnNode) n).cst).toList();
                require(slice.expected.equals(literals),
                        "story source literal drift at " + slice.start);
                require(nodes.stream().allMatch(SkillDisplayPatch::isProducer) && nodes.stream().noneMatch(targets::contains),
                        "non-display opcode or branch destination in slice " + slice.start);
                require(isStoryField(code.get(slice.read), GETSTATIC), "STORY read drift at " + slice.read);
                for (int i = 1; i < nodes.size(); i++) {
                    require(nodes.get(i - 1).getNext() == nodes.get(i), "metadata inside display slice " + slice.start);
                }
            }
        }
    }

    private static boolean isProducer(AbstractInsnNode node) {
        if (isStoryField(node, GETSTATIC) || node.getOpcode() == DUP) return true;
        if (node instanceof LdcInsnNode literal) return literal.cst instanceof String;
        if (node instanceof TypeInsnNode type) return type.getOpcode() == NEW && BUILDER.equals(type.desc);
        if (!(node instanceof MethodInsnNode call)) return false;
        return call(call, INVOKEVIRTUAL, BUILDER, "append", "(" + STRING + ")L" + BUILDER + ";")
                || call(call, INVOKEVIRTUAL, BUILDER, "toString", "()" + STRING)
                || call(call, INVOKESPECIAL, BUILDER, "<init>", "()V")
                || call(call, INVOKESPECIAL, BUILDER, "<init>", "(" + STRING + ")V")
                || call(call, INVOKESTATIC, MISC, "ucFirst", "(" + STRING + ")" + STRING)
                || call(call, INVOKESTATIC, "java/lang/String", "valueOf", "(Ljava/lang/Object;)" + STRING);
    }

    private static boolean call(AbstractInsnNode node, int opcode, String owner, String name, String desc) {
        return node instanceof MethodInsnNode m && m.getOpcode() == opcode && !m.itf
                && owner.equals(m.owner) && name.equals(m.name) && desc.equals(m.desc);
    }

    private static boolean isStoryField(AbstractInsnNode node, int opcode) {
        return node instanceof FieldInsnNode f && f.getOpcode() == opcode && MISC.equals(f.owner)
                && "STORY".equals(f.name) && STRING.equals(f.desc);
    }

    private static AbstractInsnNode firstOp(LabelNode label) {
        AbstractInsnNode node = label;
        while (node != null && node.getOpcode() < 0) node = node.getNext();
        require(node != null, "branch target has no opcode");
        return node;
    }

    private static Set<AbstractInsnNode> branchTargets(MethodNode method) {
        var targets = new HashSet<AbstractInsnNode>();
        java.util.function.Consumer<LabelNode> add = label -> targets.add(firstOp(label));
        for (var node : method.instructions) {
            if (node instanceof JumpInsnNode jump) add.accept(jump.label);
            if (node instanceof TableSwitchInsnNode table) { add.accept(table.dflt); table.labels.forEach(add); }
            if (node instanceof LookupSwitchInsnNode lookup) { add.accept(lookup.dflt); lookup.labels.forEach(add); }
        }
        return targets;
    }

    static void aptitude(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        checkAptitudeMethod(map, stock, overlay, "method_001563", "()[Ljava/lang/String;", 26, 19, " point");
        checkAptitudeMethod(map, stock, overlay, "method_001564", "()Ljava/lang/String;", 14, 4, " point\n");
    }

    private static void checkAptitudeMethod(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay,
                                            String name, String desc, int count, int at, String suffix) {
        var original = map.method(stock, name, desc);
        var method = map.method(overlay, name, desc);
        requireStockShape(original, method, count);
        var code = ops(method);
        var reads = code.stream().filter(n -> isStoryField(n, GETSTATIC)).toList();
        require(reads.size() == 1, "aptitude STORY read drift: " + name);
        var read = reads.get(0);
        require(code.get(at) == read, "aptitude STORY offset drift: " + name);
        var append = "(" + STRING + ")L" + BUILDER + ";";
        require(call(code.get(at + 1), INVOKEVIRTUAL, BUILDER, "append", append)
                        && code.get(at + 2) instanceof LdcInsnNode l && suffix.equals(l.cst)
                        && call(code.get(at + 3), INVOKEVIRTUAL, BUILDER, "append", append)
                        && !branchTargets(method).contains(read),
                "aptitude local construction drift: " + name);
        if (at == 4) {
            require(code.get(at - 2) instanceof LdcInsnNode prefix && prefix.cst instanceof String
                    && ops(original).get(at - 2) instanceof LdcInsnNode raw && prefix.cst.equals(raw.cst)
                    && call(code.get(at - 1), INVOKESPECIAL, BUILDER, "<init>", "(" + STRING + ")V"),
                    "aptitude prefix drift");
        }
    }

    static void checkStoryConstant(byte[] bytes) {
        StoryPointReadDisplayPatch.initializer(DisplayShadowMain.parse(new ClassReader(bytes)));
    }
}
