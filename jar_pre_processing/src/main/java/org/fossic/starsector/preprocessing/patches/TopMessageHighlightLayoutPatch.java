package org.fossic.starsector.preprocessing.patches;

import org.fossic.starsector.preprocessing.AsmUtil;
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
import org.objectweb.asm.tree.InsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.VarInsnNode;

import java.util.List;
import java.util.Set;

/** Reflows top-of-screen messages before resolving their highlight range. */
public final class TopMessageHighlightLayoutPatch implements JarPatch {
    private static final String TARGET_METHOD_DESC = "()V";
    private final Target target;
    private final String autoSizeDescriptor;

    /** Names resolved from the target version's symbol mappings. */
    public record Target(String owner, String method, String label, String position,
                         String renderer, String textField, String highlightMethod) {}

    public TopMessageHighlightLayoutPatch() {
        this(new Target("com/fs/starfarer/campaign/ui/O00O$o", "o00000",
                "com/fs/starfarer/ui/d", "com/fs/starfarer/ui/OO0O",
                "com/fs/graphics/A/oo" + "O".repeat(254), "Ò00000", "Ø00000"));
    }

    public TopMessageHighlightLayoutPatch(Target target) {
        this.target = target;
        this.autoSizeDescriptor = "()L" + target.position() + ";";
    }

    @Override
    public String id() {
        return "top-message-highlight-after-layout";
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
        requireOriginalShape(method, context);

        MethodInsnNode setColor = calls(method, target.label(), "setColor", "(Ljava/awt/Color;)V")
                .get(0);
        InsnList layout = new InsnList();
        layout.add(new VarInsnNode(Opcodes.ALOAD, 1));
        layout.add(new MethodInsnNode(
                Opcodes.INVOKEVIRTUAL, target.label(), "autoSize", autoSizeDescriptor, false));
        layout.add(new InsnNode(Opcodes.POP));
        method.instructions.insert(setColor, layout);
        method.maxStack = Math.max(method.maxStack, 1);

        int verified = calls(method, target.label(), "autoSize", autoSizeDescriptor).size();
        return PatchResult.of(id(), context.classPath(), 1, 1, verified,
                "auto-size the final CJK text before resolving its highlight substring");
    }

    private MethodNode requireTargetMethod(ClassNode classNode, PatchContext context) {
        List<MethodNode> methods = classNode.methods.stream()
                .filter(method -> target.method().equals(method.name)
                        && TARGET_METHOD_DESC.equals(method.desc))
                .toList();
        if (methods.size() != 1) {
            throw failure(context, "expected one message creation method, found " + methods.size());
        }
        return methods.get(0);
    }

    private void requireOriginalShape(MethodNode method, PatchContext context) {
        requireCallCount(method, target.label(), "createSmallInsigniaLabel",
                "(Ljava/lang/String;Lcom/fs/starfarer/api/ui/Alignment;)L" + target.label() + ";",
                1, context);
        requireCallCount(method, target.label(), "setColor", "(Ljava/awt/Color;)V", 1, context);
        requireCallCount(method, target.label(), "autoSize", autoSizeDescriptor, 0, context);
        requireCallCount(method, target.renderer(), target.highlightMethod(),
                "(Ljava/lang/String;)V", 1, context);

        MethodInsnNode setColor = calls(method, target.label(), "setColor", "(Ljava/awt/Color;)V")
                .get(0);
        MethodInsnNode highlight = calls(method, target.renderer(), target.highlightMethod(),
                "(Ljava/lang/String;)V").get(0);
        if (indexOf(method, setColor) >= indexOf(method, highlight)) {
            throw failure(context, "highlight call no longer follows label color setup");
        }

        AbstractInsnNode textLoad = previousExecutable(highlight);
        AbstractInsnNode renderer = previousExecutable(textLoad);
        if (!(textLoad instanceof FieldInsnNode field)
                || field.getOpcode() != Opcodes.GETFIELD
                || !target.owner().equals(field.owner)
                || !target.textField().equals(field.name)
                || !"Ljava/lang/String;".equals(field.desc)
                || !(renderer instanceof VarInsnNode load)
                || load.getOpcode() != Opcodes.ALOAD
                || load.var != 0) {
            throw failure(context, "highlight target load has drifted");
        }
    }

    private static void requireCallCount(MethodNode method, String owner, String name,
                                         String desc, int expected, PatchContext context) {
        int actual = calls(method, owner, name, desc).size();
        if (actual != expected) {
            throw failure(context, "expected " + expected + " call(s) to " + owner + "."
                    + name + desc + ", found " + actual);
        }
    }

    private static List<MethodInsnNode> calls(
            MethodNode method, String owner, String name, String desc
    ) {
        return AsmUtil.calls(method, owner, name, desc);
    }

    private static int indexOf(MethodNode method, AbstractInsnNode target) {
        return AsmUtil.instructions(method).indexOf(target);
    }

    private static AbstractInsnNode previousExecutable(AbstractInsnNode node) {
        return AsmUtil.previousReal(node);
    }

    private static PatchException failure(PatchContext context, String detail) {
        return new PatchException("top-message-highlight-after-layout failed for "
                + context.classPath() + ": " + detail);
    }
}
