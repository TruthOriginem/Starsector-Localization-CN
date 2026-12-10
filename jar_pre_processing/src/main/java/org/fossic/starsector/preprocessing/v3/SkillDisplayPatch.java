package org.fossic.starsector.preprocessing.v3;

import java.util.IdentityHashMap;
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
import org.objectweb.asm.tree.analysis.Analyzer;
import org.objectweb.asm.tree.analysis.BasicVerifier;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.require;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.requireStockShape;
import static org.objectweb.asm.Opcodes.*;

/** Local display construction only. Do not change shared STORY or the original color/control flow. */
final class SkillDisplayPatch {
    static final String OBF_OWNER = "shadow/starfarer_obf/class_000316";
    static final String API_OWNER = "shadow/starfarer_api/class_000598";
    static final String MISC = "com/fs/starfarer/api/util/Misc";
    private static final String STRING = "Ljava/lang/String;";
    private static final String BUILDER = "java/lang/StringBuilder";
    static final String STORY_CN = "故事";
    private static final String TERM = STORY_CN + "点";
    private static final String POINT = " point";
    private static final String ELITE = " point to make elite";
    private static final String PARA1 = "Reassigning your skills uses a ";
    private static final String PARA2 = "Elite skills that are unassigned can be re-made elite later without requiring another ";
    private static final String LEGACY = "\"精英化\"}，这需要一个 ";
    private static final String CORRECT = "“精英化”，这需要一个 ";

    private SkillDisplayPatch() {}

    // All offsets are counted on pinned RC9 source methods, and checked against stock and literal inputs.
    // IDs in the audit ledger, not these offsets, are the migration identities.
    record Slice(int start, int end, int retain, List<String> expected, String translated) {
        Slice(int start, int end, List<String> expected, String translated) {
            this(start, end, -1, expected, translated);
        }
    }

    static void panel(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) throws Exception {
        var need = new Slice(244, 252, List.of("Requires a ", ELITE), "需要一个故事点才能将其升级为精英技能");
        patchPanelMethod(map, stock, overlay, "method_000542", "(Ljava/lang/String;)Lcom/fs/starfarer/coreui/k$oo;", 323,
                List.of(new Slice(178, 186, List.of("Spend a ", ELITE), "花费一个 故事点 来将其升级为精英技能"),
                        new Slice(190, 197, List.of(POINT), TERM), need,
                        new Slice(306, 314, need.expected, need.translated)));
        patchPanelMethod(map, stock, overlay, "method_000544", "()V", 923,
                List.of(new Slice(180, 188, List.of(" points"), TERM)));
        patchPanelMethod(map, stock, overlay, "method_000545", "()V", 150,
                List.of(new Slice(54, 59, 55, List.of(PARA1, " point and will not grant bonus experience.\n\n"),
                                "重新分配技能会消耗一个 故事点 且不会获得额外经验。\n\n"),
                        new Slice(60, 65, 61, List.of(PARA2, " point.\n\n"),
                                "已取消分配的精英技能日后可以不消耗 故事点 就重新升级为精英。\n\n"),
                        new Slice(100, 107, List.of(POINT), TERM), new Slice(111, 118, List.of(POINT), TERM)));
    }

    private static void patchPanelMethod(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay,
                                         String name, String desc, int count, List<Slice> slices) throws Exception {
        var original = map.method(stock, name, desc);
        var method = map.method(overlay, name, desc);
        requireStockShape(original, method, count);
        require(method.tryCatchBlocks.isEmpty(), "unexpected handler in " + name);
        var before = ops(method);
        var targetLabels = branchTargets(method);
        var stackBefore = new Analyzer<>(new BasicVerifier()).analyze(overlay.name, method);
        var entryFrames = new IdentityHashMap<AbstractInsnNode, String>();
        var translated = new IdentityHashMap<Slice, LdcInsnNode>();
        for (var slice : slices) {
            var covered = before.subList(slice.start, slice.end + 1);
            expectProducer(covered, slice, targetLabels.keySet());
            var first = covered.get(0);
            var next = before.get(slice.end + 1);
            var enter = stackBefore[method.instructions.indexOf(first)];
            var leave = stackBefore[method.instructions.indexOf(next)];
            require(enter != null && leave != null, "unreachable story display slice " + slice.start);
            var replacement = new LdcInsnNode(slice.translated);
            translated.put(slice, replacement);
            entryFrames.put(replacement, enter.toString());
            entryFrames.put(next, leave.toString());
        }
        for (var slice : slices) {
            var first = before.get(slice.start);
            var replacement = translated.get(slice);
            var adjacent = entryFrames.remove(first);
            if (adjacent != null) require(adjacent.equals(entryFrames.get(replacement)), "adjacent stack boundary mismatch");
            method.instructions.set(first, replacement);
            for (int i = slice.start + 1; i <= slice.end; i++) {
                if (i != slice.retain) method.instructions.remove(before.get(i));
            }
        }
        var stackAfter = new Analyzer<>(new BasicVerifier()).analyze(overlay.name, method);
        entryFrames.forEach((insn, frame) -> {
            int index = method.instructions.indexOf(insn);
            require(index >= 0 && stackAfter[index] != null && frame.equals(stackAfter[index].toString()),
                    "stack boundary drift in " + name);
        });
        var after = ops(method);
        require(after.stream().noneMatch(n -> isStoryField(n, GETSTATIC)), "unexpected remaining STORY read in " + name);
        targetLabels.forEach((target, labels) -> labels.forEach(l -> require(firstOp(l) == target, "branch target drift in " + name)));
        int cursor = 0;
        for (int i = 0; i < before.size(); i++) {
            var slice = cursor < slices.size() ? slices.get(cursor) : null;
            if (slice != null && i == slice.start) {
                require(method.instructions.contains(translated.get(slice)), "missing localized producer");
                if (slice.retain >= 0) require(method.instructions.contains(before.get(slice.retain)), "lost retained invocation");
                cursor++;
                i = slice.end;
            } else {
                require(method.instructions.contains(before.get(i)), "removed an unrelated instruction in " + name);
            }
        }
    }

    private static void expectProducer(List<AbstractInsnNode> nodes, Slice slice, Set<AbstractInsnNode> targets) {
        var literals = nodes.stream().filter(LdcInsnNode.class::isInstance).map(n -> ((LdcInsnNode) n).cst).toList();
        require(slice.expected.equals(literals), "story source literal drift at " + slice.start);
        require(nodes.stream().allMatch(SkillDisplayPatch::isProducer) && nodes.stream().noneMatch(targets::contains),
                "non-display opcode or branch destination in slice " + slice.start);
        require(nodes.stream().filter(n -> isStoryField(n, GETSTATIC)).count() == 1, "STORY read drift at " + slice.start);
        for (int i = 1; i < nodes.size(); i++) {
            require(nodes.get(i - 1).getNext() == nodes.get(i), "metadata inside display slice " + slice.start);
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

    private static IdentityHashMap<AbstractInsnNode, Set<LabelNode>> branchTargets(MethodNode method) {
        var targets = new IdentityHashMap<AbstractInsnNode, Set<LabelNode>>();
        java.util.function.Consumer<LabelNode> add = label -> targets.computeIfAbsent(firstOp(label),
                ignored -> java.util.Collections.newSetFromMap(new IdentityHashMap<>())).add(label);
        for (var node : method.instructions) {
            if (node instanceof JumpInsnNode jump) add.accept(jump.label);
            if (node instanceof TableSwitchInsnNode table) { add.accept(table.dflt); table.labels.forEach(add); }
            if (node instanceof LookupSwitchInsnNode lookup) { add.accept(lookup.dflt); lookup.labels.forEach(add); }
        }
        return targets;
    }

    static void aptitude(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        patchAptitudeMethod(map, stock, overlay, "method_001563", "()[Ljava/lang/String;", "点", false, false);
        patchAptitudeMethod(map, stock, overlay, "method_001564", "()Ljava/lang/String;", "点\n", true, false);
    }

    static void aptitudeBeforeOrdinary(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode patched) {
        patchAptitudeMethod(map, stock, patched, "method_001563", "()[Ljava/lang/String;", " point", false, true);
        patchAptitudeMethod(map, stock, patched, "method_001564", "()Ljava/lang/String;", " point\n", true, true);
    }

    private static void patchAptitudeMethod(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay,
                                            String name, String desc, String suffix, boolean body,
                                            boolean beforeOrdinary) {
        var original = map.method(stock, name, desc);
        var method = map.method(overlay, name, desc);
        requireStockShape(original, method, ops(original).size());
        var code = ops(method);
        var reads = code.stream().filter(n -> isStoryField(n, GETSTATIC)).toList();
        require(reads.size() == 1, "aptitude STORY read drift: " + name);
        var read = reads.get(0);
        var at = code.indexOf(read);
        var append = "(" + STRING + ")L" + BUILDER + ";";
        require(at >= 2 && at + 3 < code.size() && call(code.get(at + 1), INVOKEVIRTUAL, BUILDER, "append", append)
                        && code.get(at + 2) instanceof LdcInsnNode l && suffix.equals(l.cst)
                        && call(code.get(at + 3), INVOKEVIRTUAL, BUILDER, "append", append)
                        && !branchTargets(method).containsKey(read),
                "aptitude local construction drift: " + name);
        if (body) {
            var prefixNode = code.get(at - 2);
            require(prefixNode instanceof LdcInsnNode literal && literal.cst instanceof String
                    && call(code.get(at - 1), INVOKESPECIAL, BUILDER, "<init>", "(" + STRING + ")V"),
                    "aptitude prefix structure drift");
            var prefix = (LdcInsnNode) prefixNode;
            var text = (String) prefix.cst;
            if (beforeOrdinary) {
                require(ops(original).get(at - 2) instanceof LdcInsnNode raw && text.equals(raw.cst),
                        "expected stock aptitude prefix; write its reviewed translation after this patch");
            } else {
                require(text.endsWith(LEGACY) && text.indexOf(LEGACY) == text.lastIndexOf(LEGACY),
                        "aptitude translated prefix drift");
                prefix.cst = text.substring(0, text.length() - LEGACY.length()) + CORRECT;
            }
        }
        method.instructions.set(read, new LdcInsnNode(STORY_CN));
    }

    static void checkStoryConstant(byte[] bytes) {
        var owner = DisplayShadowMain.parse(new ClassReader(bytes));
        require(MISC.equals(owner.name), "unexpected Misc class identity");
        int count = 0;
        for (var method : owner.methods) for (var node : ops(method)) {
            if (isStoryField(node, PUTSTATIC)) {
                count++;
                require("<clinit>".equals(method.name) && node.getPrevious() instanceof LdcInsnNode l
                        && "story".equals(l.cst), "global STORY value drift");
            }
        }
        require(count == 1, "global STORY writer count drift");
    }
}
