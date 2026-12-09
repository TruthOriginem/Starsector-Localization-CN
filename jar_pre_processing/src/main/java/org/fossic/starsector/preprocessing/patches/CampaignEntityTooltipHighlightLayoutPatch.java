package org.fossic.starsector.preprocessing.patches;

import org.fossic.starsector.preprocessing.AsmUtil;
import org.fossic.starsector.preprocessing.InstructionRanges;
import org.fossic.starsector.preprocessing.JarPatch;
import org.fossic.starsector.preprocessing.JarWorkspace;
import org.fossic.starsector.preprocessing.PatchContext;
import org.fossic.starsector.preprocessing.PatchException;
import org.fossic.starsector.preprocessing.PatchGroup;
import org.fossic.starsector.preprocessing.PatchResult;
import org.objectweb.asm.Opcodes;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.InsnList;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TypeInsnNode;
import org.objectweb.asm.tree.VarInsnNode;

import java.util.List;
import java.util.Set;

/** Lays out the campaign-entity faction line before resolving its highlights. */
public final class CampaignEntityTooltipHighlightLayoutPatch implements JarPatch {
    private static final String RC8_OWNER = "com/fs/starfarer/ui/impl/F$2";
    static final String TARGET_CLASS = RC8_OWNER + ".class";
    private static final String TARGET_METHOD_DESC = "()V";
    private final Target target;
    private final String labelDescriptor;
    private final String getRendererDescriptor;
    private final String autoSizeDescriptor;

    /** Names resolved from the target version's symbol mappings. */
    public record Target(String owner, String method, String label, String position,
                         String renderer, String highlightMethod, String setColorsMethod) {}

    public CampaignEntityTooltipHighlightLayoutPatch() {
        this(new Target(RC8_OWNER, "while.float",
                "com/fs/starfarer/ui/d", "com/fs/starfarer/ui/OO0O",
                "com/fs/graphics/A/oo" + "O".repeat(254), "o00000", "o00000"));
    }

    public CampaignEntityTooltipHighlightLayoutPatch(Target target) {
        this.target = target;
        this.labelDescriptor = "L" + target.label() + ";";
        this.getRendererDescriptor = "()L" + target.renderer() + ";";
        this.autoSizeDescriptor = "(F)L" + target.position() + ";";
    }

    @Override
    public String id() {
        return "campaign-entity-tooltip-highlight-after-layout";
    }

    @Override
    public PatchGroup group() {
        return PatchGroup.LOCALIZATION;
    }

    @Override
    public String targetJar() {
        return JarWorkspace.OBF_JAR;
    }

    @Override
    public Set<String> targetClasses() {
        return Set.of(target.owner() + ".class");
    }

    @Override
    public PatchResult applyAndVerify(ClassNode classNode, PatchContext context) {
        if (!target.owner().equals(classNode.name)) {
            throw failure(context, "unexpected class " + classNode.name);
        }

        MethodNode method = requireTargetMethod(classNode, context);
        MethodInsnNode highlight = uniqueCall(
                method, target.renderer(), target.highlightMethod(), "([Ljava/lang/String;)V", context);
        FieldInsnNode labelField = requireRendererReceiver(method, highlight, context);
        requireStringTargets(highlight, context);

        MethodInsnNode colors = uniqueCall(
                method, target.renderer(), target.setColorsMethod(), "([Ljava/awt/Color;)V", context);
        FieldInsnNode colorLabelField = requireRendererReceiver(method, colors, context);
        if (!sameField(labelField, colorLabelField)) {
            throw failure(context, "highlight colors use a different label field");
        }

        LayoutBlock layout = requireLayoutBlock(method, labelField, context);
        if (!(indexOf(method, highlight) < indexOf(method, colors)
                && indexOf(method, colors) < indexOf(method, layout.call()))) {
            throw failure(context, "expected highlight, colors, then layout ordering");
        }

        InsnList moved = detachRange(
                method, layout.start(), layout.end(), context);
        method.instructions.insertBefore(
                requireRendererLoadStart(method, highlight, context), moved);

        int verified = indexOf(method, layout.call()) < indexOf(method, highlight)
                && indexOf(method, highlight) < indexOf(method, colors)
                ? 1 : 0;
        return PatchResult.of(id(), context.classPath(), 1, 1, verified,
                "layout campaign entity faction text before resolving faction and relation highlights");
    }

    private MethodNode requireTargetMethod(
            ClassNode classNode, PatchContext context) {
        List<MethodNode> matches = classNode.methods.stream()
                .filter(method -> target.method().equals(method.name)
                        && TARGET_METHOD_DESC.equals(method.desc))
                .toList();
        if (matches.size() != 1) {
            throw failure(context, "expected one tooltip method, found " + matches.size());
        }
        return matches.get(0);
    }

    private FieldInsnNode requireRendererReceiver(
            MethodNode method, MethodInsnNode highlightCall, PatchContext context) {
        MethodInsnNode getRenderer = previousMatchingCall(
                method, highlightCall, target.label(), "getRenderer", getRendererDescriptor, context);
        AbstractInsnNode fieldNode = previousExecutable(getRenderer);
        AbstractInsnNode loadNode = previousExecutable(fieldNode);
        if (!(fieldNode instanceof FieldInsnNode field)
                || field.getOpcode() != Opcodes.GETFIELD
                || !target.owner().equals(field.owner)
                || !labelDescriptor.equals(field.desc)
                || !(loadNode instanceof VarInsnNode load)
                || load.getOpcode() != Opcodes.ALOAD
                || load.var != 0) {
            throw failure(context, "highlight label receiver has drifted");
        }
        return field;
    }

    private AbstractInsnNode requireRendererLoadStart(
            MethodNode method, MethodInsnNode highlightCall, PatchContext context) {
        MethodInsnNode getRenderer = previousMatchingCall(
                method, highlightCall, target.label(), "getRenderer", getRendererDescriptor, context);
        AbstractInsnNode field = previousExecutable(getRenderer);
        AbstractInsnNode load = previousExecutable(field);
        if (load == null) {
            throw failure(context, "missing renderer receiver load");
        }
        return load;
    }

    private static void requireStringTargets(
            MethodInsnNode highlight, PatchContext context) {
        AbstractInsnNode node = requireOpcode(
                previousExecutable(highlight), Opcodes.AASTORE,
                context, "second highlight target");
        node = requireVar(previousExecutable(node), Opcodes.ALOAD, 22,
                context, "relationship text local");
        node = requireOpcode(previousExecutable(node), Opcodes.ICONST_1,
                context, "second highlight index");
        node = requireOpcode(previousExecutable(node), Opcodes.DUP,
                context, "second highlight array duplicate");
        node = requireOpcode(previousExecutable(node), Opcodes.AASTORE,
                context, "first highlight target");
        node = requireVar(previousExecutable(node), Opcodes.ALOAD, 20,
                context, "faction text local");
        node = requireOpcode(previousExecutable(node), Opcodes.ICONST_0,
                context, "first highlight index");
        node = requireOpcode(previousExecutable(node), Opcodes.DUP,
                context, "first highlight array duplicate");
        node = previousExecutable(node);
        if (!(node instanceof TypeInsnNode type)
                || type.getOpcode() != Opcodes.ANEWARRAY
                || !"java/lang/String".equals(type.desc)) {
            throw failure(context, "highlight String array creation has drifted");
        }
        requireOpcode(previousExecutable(node), Opcodes.ICONST_2,
                context, "highlight target count");
    }

    private LayoutBlock requireLayoutBlock(
            MethodNode method, FieldInsnNode labelField, PatchContext context) {
        List<LayoutBlock> matches = calls(method, this.target.label(), "autoSizeToWidth", autoSizeDescriptor)
                .stream()
                .map(call -> matchLayoutBlock(call, labelField))
                .filter(java.util.Objects::nonNull)
                .toList();
        if (matches.size() != 1) {
            throw failure(context, "expected one matching faction-line layout, found "
                    + matches.size());
        }
        return matches.get(0);
    }

    private static LayoutBlock matchLayoutBlock(
            MethodInsnNode call, FieldInsnNode labelField) {
        AbstractInsnNode subtract = previousExecutable(call);
        AbstractInsnNode multiply = previousExecutable(subtract);
        AbstractInsnNode two = previousExecutable(multiply);
        AbstractInsnNode margin = previousExecutable(two);
        AbstractInsnNode width = previousExecutable(margin);
        AbstractInsnNode fieldNode = previousExecutable(width);
        AbstractInsnNode loadNode = previousExecutable(fieldNode);
        AbstractInsnNode end = nextExecutable(call);
        if (subtract == null || subtract.getOpcode() != Opcodes.FSUB
                || multiply == null || multiply.getOpcode() != Opcodes.FMUL
                || two == null || two.getOpcode() != Opcodes.FCONST_2
                || !(margin instanceof VarInsnNode marginLoad)
                || marginLoad.getOpcode() != Opcodes.FLOAD || marginLoad.var != 18
                || !(width instanceof VarInsnNode widthLoad)
                || widthLoad.getOpcode() != Opcodes.FLOAD || widthLoad.var != 4
                || !(fieldNode instanceof FieldInsnNode field)
                || !sameField(labelField, field)
                || !(loadNode instanceof VarInsnNode load)
                || load.getOpcode() != Opcodes.ALOAD || load.var != 0
                || end == null || end.getOpcode() != Opcodes.POP) {
            return null;
        }
        return new LayoutBlock(loadNode, call, end);
    }

    private static InsnList detachRange(
            MethodNode method, AbstractInsnNode start, AbstractInsnNode end,
            PatchContext context) {
        return InstructionRanges.detachStraightLine(method, start, end);
    }

    private static boolean sameField(FieldInsnNode left, FieldInsnNode right) {
        return left.getOpcode() == right.getOpcode()
                && left.owner.equals(right.owner)
                && left.name.equals(right.name)
                && left.desc.equals(right.desc);
    }

    private static MethodInsnNode uniqueCall(
            MethodNode method, String owner, String name, String desc,
            PatchContext context) {
        List<MethodInsnNode> matches = calls(method, owner, name, desc);
        if (matches.size() != 1) {
            throw failure(context, "expected one call to " + owner + "." + name
                    + desc + ", found " + matches.size());
        }
        return matches.get(0);
    }

    private static MethodInsnNode previousMatchingCall(
            MethodNode method, AbstractInsnNode target,
            String owner, String name, String desc, PatchContext context) {
        MethodInsnNode result = null;
        for (AbstractInsnNode node : AsmUtil.instructions(method)) {
            if (node == target) break;
            if (node instanceof MethodInsnNode call
                    && owner.equals(call.owner)
                    && name.equals(call.name)
                    && desc.equals(call.desc)) {
                result = call;
            }
        }
        if (result == null) {
            throw failure(context, "missing renderer lookup before highlight call");
        }
        return result;
    }

    private static List<MethodInsnNode> calls(
            MethodNode method, String owner, String name, String desc) {
        return AsmUtil.calls(method, owner, name, desc);
    }

    private static AbstractInsnNode requireOpcode(
            AbstractInsnNode node, int opcode, PatchContext context, String detail) {
        if (node == null || node.getOpcode() != opcode) {
            throw failure(context, detail + " has drifted");
        }
        return node;
    }

    private static AbstractInsnNode requireVar(
            AbstractInsnNode node, int opcode, int var,
            PatchContext context, String detail) {
        if (!(node instanceof VarInsnNode load)
                || load.getOpcode() != opcode || load.var != var) {
            throw failure(context, detail + " has drifted");
        }
        return node;
    }

    private static int indexOf(MethodNode method, AbstractInsnNode target) {
        return AsmUtil.instructions(method).indexOf(target);
    }

    private static AbstractInsnNode previousExecutable(AbstractInsnNode node) {
        return AsmUtil.previousReal(node);
    }

    private static AbstractInsnNode nextExecutable(AbstractInsnNode node) {
        return AsmUtil.nextReal(node);
    }

    private static PatchException failure(PatchContext context, String detail) {
        return new PatchException("campaign-entity-tooltip-highlight-after-layout failed for "
                + context.classPath() + ": " + detail);
    }

    private record LayoutBlock(
            AbstractInsnNode start, MethodInsnNode call, AbstractInsnNode end) {
    }
}
