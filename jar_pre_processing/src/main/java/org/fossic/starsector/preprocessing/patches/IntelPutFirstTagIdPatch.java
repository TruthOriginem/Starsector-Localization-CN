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
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TypeInsnNode;
import org.objectweb.asm.tree.VarInsnNode;

import java.util.ArrayList;
import java.util.List;
import java.util.Set;

public final class IntelPutFirstTagIdPatch implements JarPatch {

    private static final String STRING_GETTER_DESC = "()Ljava/lang/String;";
    private static final String COUNTING_MAP = "com/fs/starfarer/api/util/CountingMap";
    private static final String COUNTING_MAP_ADD_DESC = "(Ljava/lang/Object;I)V";

    /** Game-internal symbols resolved from the target version's symbol mapping. */
    public record Target(String owner, String name, String descriptor,
                         String tagSpec, String nameGetter, String idGetter) {
        public Target {
            if (nameGetter.equals(idGetter)) {
                throw new IllegalArgumentException("intel tag name and id getters must be distinct");
            }
        }
    }

    private static final String COMMAND = "com/fs/starfarer/campaign/command/M";
    private static final Target RC10 = new Target("com/fs/starfarer/campaign/comms/v2/EventsPanel", "o00000",
            "(L" + COMMAND + ";Z)V", "com/fs/starfarer/loading/C", "Object", "Õ00000");
    private static final String TAG = COMMAND + "$Oo";
    private static final String NAME_FIELD = "Ò00000";
    private static final String ID_FIELD = "do";
    private static final String BUTTON = "com/fs/starfarer/ui/o0O0";
    private static final String ACTION = "com/fs/starfarer/title/Oo" + "O".repeat(254) + "/B$oo";
    private static final String MAJOR_EVENTS = "Major events";

    private final Target target;

    public IntelPutFirstTagIdPatch() {
        this(RC10);
    }

    public IntelPutFirstTagIdPatch(Target target) {
        this.target = target;
    }

    @Override
    public String id() {
        return "intel-put-first-tag-id";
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
            throw new PatchException(id() + " received unexpected class " + classNode.name);
        }

        MethodNode method = findTargetMethod(classNode, context);
        List<MethodInsnNode> matches = findCountingKeyGetterCalls(method, target.nameGetter());
        int nameGetterCallsBefore = countTagSpecCalls(method, target.nameGetter());
        if (matches.size() != 1 || nameGetterCallsBefore != 3) {
            throw new PatchException(id() + " failed for " + context.classPath()
                    + ": expected one putFirst name-key sequence and three name getter calls, found "
                    + matches.size() + " and " + nameGetterCallsBefore);
        }

        // Only the reviewed RC10 mapping has a known shortcut layout. Validate both sites before editing.
        MethodInsnNode getter = matches.get(0);
        FieldInsnNode shortcut = RC10.equals(target) ? requireShortcut(method, getter, NAME_FIELD) : null;
        getter.name = target.idGetter();
        if (shortcut != null) shortcut.name = ID_FIELD;

        int oldSequences = findCountingKeyGetterCalls(method, target.nameGetter()).size();
        int patchedSequences = findCountingKeyGetterCalls(method, target.idGetter()).size();
        int remainingDisplayNameCalls = countTagSpecCalls(method, target.nameGetter());
        if (oldSequences != 0 || patchedSequences != 1 || remainingDisplayNameCalls != 2) {
            throw new PatchException(id() + " verification failed for " + context.classPath()
                    + ": oldSequences=" + oldSequences
                    + ", patchedSequences=" + patchedSequences
                    + ", displayNameCalls=" + remainingDisplayNameCalls);
        }

        if (shortcut != null) {
            requireShortcut(method, getter, ID_FIELD);
            return PatchResult.of(id(), context.classPath(), 2, 2, 2,
                    "use intel tag id for putFirst keys and the Major events TAB_4 shortcut");
        }
        return PatchResult.of(id(), context.classPath(), 1, 1, 1,
                "use intel tag id instead of display name when seeding putFirst tags");
    }

    private FieldInsnNode requireShortcut(MethodNode method, MethodInsnNode getter, String fieldName) {
        var code = AsmUtil.instructions(method).stream().filter(n -> n.getOpcode() >= 0).toList();
        // RC10 executable ordinals: keep the counting key (bci 218) and addTag(id, name, ...) intact.
        if (code.size() != 342 || code.get(101) != getter
                || code.stream().filter(n -> AsmUtil.isStringLdc(n, MAJOR_EVENTS)).count() != 2
                || !AsmUtil.isStringLdc(code.get(80), MAJOR_EVENTS) || code.get(81).getOpcode() != Opcodes.ICONST_0
                || !virtual(code.get(82), COUNTING_MAP, "add", COUNTING_MAP_ADD_DESC)
                || !field(code.get(271), Opcodes.GETFIELD, TAG, ID_FIELD, "Ljava/lang/String;")
                || !field(code.get(273), Opcodes.GETFIELD, TAG, NAME_FIELD, "Ljava/lang/String;")
                || !virtual(code.get(309), COMMAND, "getGroups", "()Ljava/util/List;")
                || code.get(310).getOpcode() != Opcodes.ICONST_0) {
            throw new PatchException(id() + ": unexpected RC10 Major events tag setup");
        }

        // Only the comparison at bci 830 may switch fields. A failed comparison skips setShortcut.
        if (!(code.get(321) instanceof TypeInsnNode cast) || cast.getOpcode() != Opcodes.CHECKCAST
                || !TAG.equals(cast.desc) || !tagLocal(code.get(322), Opcodes.ASTORE)
                || !AsmUtil.isStringLdc(code.get(323), MAJOR_EVENTS) || !tagLocal(code.get(324), Opcodes.ALOAD)
                || !field(code.get(325), Opcodes.GETFIELD, TAG, fieldName, "Ljava/lang/String;")
                || !virtual(code.get(326), "java/lang/String", "equals", "(Ljava/lang/Object;)Z")
                || !(code.get(327) instanceof JumpInsnNode skip) || skip.getOpcode() != Opcodes.IFEQ
                || AsmUtil.nextReal(skip.label) != code.get(333) || !tagLocal(code.get(328), Opcodes.ALOAD)
                || !field(code.get(329), Opcodes.GETFIELD, TAG, "void", "L" + BUTTON + ";")
                || !field(code.get(330), Opcodes.GETSTATIC, ACTION, "ö0O000", "L" + ACTION + ";")
                || code.get(331).getOpcode() != Opcodes.ICONST_1
                || !virtual(code.get(332), BUTTON, "setShortcut", "(L" + ACTION + ";Z)V")
                || AsmUtil.calls(method, BUTTON, "setShortcut", "(L" + ACTION + ";Z)V").size() != 1) {
            throw new PatchException(id() + ": unexpected RC10 Major events TAB_4 comparison");
        }
        return (FieldInsnNode) code.get(325);
    }

    private static boolean tagLocal(AbstractInsnNode node, int opcode) {
        return node instanceof VarInsnNode var && var.getOpcode() == opcode && var.var == 10;
    }

    private static boolean field(AbstractInsnNode node, int opcode, String owner, String name, String desc) {
        return node instanceof FieldInsnNode f && f.getOpcode() == opcode
                && owner.equals(f.owner) && name.equals(f.name) && desc.equals(f.desc);
    }

    private static boolean virtual(AbstractInsnNode node, String owner, String name, String desc) {
        return node instanceof MethodInsnNode call && call.getOpcode() == Opcodes.INVOKEVIRTUAL && !call.itf
                && owner.equals(call.owner) && name.equals(call.name) && desc.equals(call.desc);
    }

    private MethodNode findTargetMethod(ClassNode classNode, PatchContext context) {
        List<MethodNode> matches = new ArrayList<>();
        for (MethodNode method : classNode.methods) {
            if (target.name().equals(method.name) && target.descriptor().equals(method.desc)) {
                matches.add(method);
            }
        }
        if (matches.size() != 1) {
            throw new PatchException("intel-put-first-tag-id failed for " + context.classPath()
                    + ": expected one target method, found " + matches.size());
        }
        return matches.get(0);
    }

    private List<MethodInsnNode> findCountingKeyGetterCalls(MethodNode method, String getterName) {
        List<MethodInsnNode> matches = new ArrayList<>();
        for (AbstractInsnNode node : AsmUtil.instructions(method)) {
            if (!(node instanceof MethodInsnNode getter)
                    || getter.getOpcode() != Opcodes.INVOKEVIRTUAL
                    || !target.tagSpec().equals(getter.owner)
                    || !getterName.equals(getter.name)
                    || !STRING_GETTER_DESC.equals(getter.desc)) {
                continue;
            }

            AbstractInsnNode previous = previousExecutable(node);
            AbstractInsnNode next = nextExecutable(node);
            AbstractInsnNode afterNext = nextExecutable(next);
            if (previous instanceof TypeInsnNode cast
                    && cast.getOpcode() == Opcodes.CHECKCAST
                    && target.tagSpec().equals(cast.desc)
                    && next != null
                    && next.getOpcode() == Opcodes.ICONST_0
                    && afterNext instanceof MethodInsnNode add
                    && add.getOpcode() == Opcodes.INVOKEVIRTUAL
                    && COUNTING_MAP.equals(add.owner)
                    && "add".equals(add.name)
                    && COUNTING_MAP_ADD_DESC.equals(add.desc)) {
                matches.add(getter);
            }
        }
        return matches;
    }

    private int countTagSpecCalls(MethodNode method, String methodName) {
        int count = 0;
        for (AbstractInsnNode node : AsmUtil.instructions(method)) {
            if (node instanceof MethodInsnNode call
                    && call.getOpcode() == Opcodes.INVOKEVIRTUAL
                    && target.tagSpec().equals(call.owner)
                    && methodName.equals(call.name)
                    && STRING_GETTER_DESC.equals(call.desc)) {
                count++;
            }
        }
        return count;
    }

    private static AbstractInsnNode previousExecutable(AbstractInsnNode node) {
        return AsmUtil.previousReal(node);
    }

    private static AbstractInsnNode nextExecutable(AbstractInsnNode node) {
        return AsmUtil.nextReal(node);
    }
}
