package org.fossic.starsector.preprocessing.patches;

import org.fossic.starsector.preprocessing.AsmUtil;
import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.fossic.starsector.preprocessing.PatchContext;
import org.fossic.starsector.preprocessing.PatchException;
import org.fossic.starsector.preprocessing.PatchResult;
import org.junit.jupiter.api.Test;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.Opcodes;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.InsnNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LabelNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TypeInsnNode;
import org.objectweb.asm.tree.VarInsnNode;

import java.io.IOException;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import java.util.function.Consumer;
import java.util.zip.ZipFile;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assumptions.assumeTrue;

final class IntelPutFirstTagIdPatchTest {
    private static final String TARGET_METHOD_DESC = "(Lcom/fs/starfarer/campaign/command/M;Z)V";
    private static final String TAG_SPEC = "com/fs/starfarer/loading/C";
    private static final String NAME_GETTER = "Object";
    private static final String ID_GETTER = "Õ00000";
    private static final String STRING_GETTER_DESC = "()Ljava/lang/String;";

    @Test
    void switchesOnlyPutFirstAndMajorEventsShortcutToId() {
        ClassNode classNode = rc10Panel();

        PatchResult result = apply(classNode);
        result.requireSuccess();
        assertEquals(2, result.applied());
        var code = code(classNode);
        assertEquals("Major events", ((LdcInsnNode) code.get(80)).cst);
        assertEquals("Ò00000", ((FieldInsnNode) code.get(273)).name);
        assertEquals("do", ((FieldInsnNode) code.get(325)).name);

        MethodNode method = classNode.methods.get(0);
        assertEquals(1, countCalls(method, TAG_SPEC, ID_GETTER, STRING_GETTER_DESC));
        assertEquals(2, countCalls(method, TAG_SPEC, NAME_GETTER, STRING_GETTER_DESC));
    }

    @Test
    void rejectsShortcutDriftBeforeChangingEitherSite() {
        reject(code -> ((LdcInsnNode) code.get(80)).cst = "Other");
        reject(code -> ((LdcInsnNode) code.get(323)).cst = "Other");
        reject(code -> ((VarInsnNode) code.get(324)).var++);
        reject(code -> ((FieldInsnNode) code.get(325)).setOpcode(Opcodes.GETSTATIC));
        reject(code -> ((FieldInsnNode) code.get(325)).name = "do");
        reject(code -> ((FieldInsnNode) code.get(325)).owner += "Other");
        reject(code -> ((FieldInsnNode) code.get(325)).desc = "Ljava/lang/Object;");
        reject(code -> ((MethodInsnNode) code.get(326)).name = "equalsIgnoreCase");
        reject(code -> ((JumpInsnNode) code.get(327)).label = new LabelNode());
        reject(code -> ((VarInsnNode) code.get(328)).var++);
        reject(code -> ((FieldInsnNode) code.get(330)).name = "otherKey");
        reject(code -> ((MethodInsnNode) code.get(332)).name = "otherAction");
    }

    @Test
    void rejectsDuplicateShortcutEvenAtTheSameInstructionCount() {
        var panel = rc10Panel();
        var code = code(panel);
        var insns = panel.methods.get(0).instructions;
        insns.set(code.get(0), code.get(332).clone(null));
        assertThrows(PatchException.class, () -> apply(panel));
        assertEquals(NAME_GETTER, ((MethodInsnNode) code.get(101)).name);
        assertEquals("Ò00000", ((FieldInsnNode) code.get(325)).name);
    }

    private static void reject(Consumer<List<AbstractInsnNode>> drift) {
        var panel = rc10Panel();
        var code = code(panel);
        drift.accept(code);
        var original = ((FieldInsnNode) code.get(325)).name;
        assertThrows(PatchException.class, () -> apply(panel));
        assertEquals(NAME_GETTER, ((MethodInsnNode) code.get(101)).name);
        assertEquals(original, ((FieldInsnNode) code.get(325)).name);
    }

    @Test
    void realRc10ClassDiffersOnlyAtTheTwoReviewedOperands() throws IOException {
        String stock = System.getProperty("rc10.guard.stock");
        assumeTrue(stock != null, "provide -Drc10.guard.stock=<core> for the RC10 panel");
        var panel = new ClassNode();
        var tag = new ClassNode();
        try (var jar = new ZipFile(Path.of(stock, "starfarer_obf.jar").toFile())) {
            var entry = jar.getEntry("com/fs/starfarer/campaign/comms/v2/EventsPanel.class");
            new ClassReader(jar.getInputStream(entry)).accept(panel, 0);
            var tagEntry = jar.getEntry("com/fs/starfarer/campaign/command/M$Oo.class");
            new ClassReader(jar.getInputStream(tagEntry)).accept(tag, 0);
        }
        byte[] before = serialize(panel);
        var original = code(panel);
        assertEquals(NAME_GETTER, ((MethodInsnNode) original.get(101)).name);
        assertEquals("Ò00000", ((FieldInsnNode) original.get(325)).name);
        apply(panel).requireSuccess();
        BytecodeVerifier.verify(serialize(panel));
        var patched = code(panel);
        assertEquals(ID_GETTER, ((MethodInsnNode) patched.get(101)).name);
        assertEquals("do", ((FieldInsnNode) patched.get(325)).name);
        checkShortcutSelection(tag, patched);
        ((MethodInsnNode) patched.get(101)).name = NAME_GETTER;
        ((FieldInsnNode) patched.get(325)).name = "Ò00000";
        assertArrayEquals(before, serialize(panel));
    }

    // Model the verified String.equals branch with fields taken from the real tag constructor.
    private static void checkShortcutSelection(ClassNode tag, List<AbstractInsnNode> code) {
        var ctor = AsmUtil.requireMethod(tag, "<init>", "(Ljava/lang/String;Ljava/lang/String;IF)V");
        var stores = AsmUtil.instructions(ctor).stream().filter(n -> n.getOpcode() == Opcodes.PUTFIELD)
                .map(FieldInsnNode.class::cast).filter(f -> f.desc.equals("Ljava/lang/String;")).toList();
        assertEquals(2, stores.size());
        for (int i = 0; i < 2; i++) {
            var source = AsmUtil.requireVar(AsmUtil.previousReal(stores.get(i)), Opcodes.ALOAD, "tag argument");
            assertEquals(i + 1, source.var);
        }
        String id = stores.get(0).name;
        String name = stores.get(1).name;
        assertEquals(id, ((FieldInsnNode) code.get(271)).name);
        assertEquals(name, ((FieldInsnNode) code.get(273)).name);
        String field = ((FieldInsnNode) code.get(325)).name;
        Object key = ((LdcInsnNode) code.get(323)).cst;
        for (String label : List.of("Major events", "重大事件", "Renamed")) {
            var tags = List.of(Map.of(id, "Other", name, "Major events"), Map.of(id, "Major events", name, label));
            assertEquals(List.of("Major events"), tags.stream().filter(t -> key.equals(t.get(field)))
                    .map(t -> t.get(id)).toList());
        }
    }

    private static byte[] serialize(ClassNode panel) {
        var writer = new ClassWriter(0);
        panel.accept(writer);
        return writer.toByteArray();
    }

    private static List<AbstractInsnNode> code(ClassNode panel) {
        var method = AsmUtil.requireMethod(panel, "o00000", TARGET_METHOD_DESC);
        return AsmUtil.instructions(method).stream().filter(n -> n.getOpcode() >= 0).toList();
    }

    @Test
    void rejectsClassWithoutExpectedPutFirstSequence() {
        ClassNode classNode = classWithMethod(0, true);

        assertThrows(PatchException.class, () -> apply(classNode));
    }

    @Test
    void rejectsAmbiguousMultiplePutFirstSequences() {
        ClassNode classNode = classWithMethod(2, true);

        assertThrows(PatchException.class, () -> apply(classNode));
    }

    @Test
    void rejectsUnexpectedDisplayNameGetterCount() {
        ClassNode classNode = classWithMethod(1, false);

        assertThrows(PatchException.class, () -> apply(classNode));
    }

    @Test
    void usesResolvedTagGettersWithoutChangingDisplayReads() {
        ClassNode node = classWithMethod(1, true);
        MethodNode method = node.methods.get(0);
        node.name = "mapped/Events";
        method.name = "populate";
        method.desc = "(Lmapped/IntelCommand;Z)V";
        for (var instruction : method.instructions) {
            if (instruction instanceof TypeInsnNode type && TAG_SPEC.equals(type.desc)) {
                type.desc = "mapped/Tag";
            }
            if (instruction instanceof MethodInsnNode call && TAG_SPEC.equals(call.owner)) {
                call.owner = "mapped/Tag";
                call.name = "display";
            }
        }
        var patch = new IntelPutFirstTagIdPatch(new IntelPutFirstTagIdPatch.Target(
                node.name, method.name, method.desc, "mapped/Tag", "display", "identifier"));
        var result = patch.applyAndVerify(node, new PatchContext("starfarer_obf.jar", "mapped/Events.class"));
        result.requireSuccess();
        assertEquals(1, result.applied());
        assertEquals(1, countCalls(method, "mapped/Tag", "identifier", STRING_GETTER_DESC));
        assertEquals(2, countCalls(method, "mapped/Tag", "display", STRING_GETTER_DESC));
    }

    private static PatchResult apply(ClassNode classNode) {
        return new IntelPutFirstTagIdPatch().applyAndVerify(
                classNode,
                new PatchContext("starfarer_obf.jar", classNode.name + ".class")
        );
    }

    // Keep only the reviewed RC10 windows at their executable ordinals; no stock Jar needed in CI.
    private static ClassNode rc10Panel() {
        var panel = classWithMethod(0, false);
        var method = panel.methods.get(0);
        var insns = method.instructions;
        insns.clear();
        String command = "com/fs/starfarer/campaign/command/M";
        String tag = command + "$Oo";
        String button = "com/fs/starfarer/ui/o0O0";
        String action = "com/fs/starfarer/title/Oo" + "O".repeat(254) + "/B$oo";
        while (insns.size() < 80) insns.add(new InsnNode(Opcodes.NOP));
        insns.add(new LdcInsnNode("Major events"));
        insns.add(new InsnNode(Opcodes.ICONST_0));
        insns.add(new MethodInsnNode(Opcodes.INVOKEVIRTUAL, "com/fs/starfarer/api/util/CountingMap",
                "add", "(Ljava/lang/Object;I)V", false));
        while (insns.size() < 97) insns.add(new InsnNode(Opcodes.NOP));
        addPutFirstSequence(method);
        addDisplayNameRead(method);
        addDisplayNameRead(method);
        while (insns.size() < 271) insns.add(new InsnNode(Opcodes.NOP));
        insns.add(new FieldInsnNode(Opcodes.GETFIELD, tag, "do", "Ljava/lang/String;"));
        insns.add(new VarInsnNode(Opcodes.ALOAD, 9));
        insns.add(new FieldInsnNode(Opcodes.GETFIELD, tag, "Ò00000", "Ljava/lang/String;"));
        while (insns.size() < 309) insns.add(new InsnNode(Opcodes.NOP));
        insns.add(new MethodInsnNode(Opcodes.INVOKEVIRTUAL, command, "getGroups", "()Ljava/util/List;", false));
        insns.add(new InsnNode(Opcodes.ICONST_0));
        while (insns.size() < 321) insns.add(new InsnNode(Opcodes.NOP));
        insns.add(new TypeInsnNode(Opcodes.CHECKCAST, tag));
        insns.add(new VarInsnNode(Opcodes.ASTORE, 10));
        insns.add(new LdcInsnNode("Major events"));
        insns.add(new VarInsnNode(Opcodes.ALOAD, 10));
        insns.add(new FieldInsnNode(Opcodes.GETFIELD, tag, "Ò00000", "Ljava/lang/String;"));
        insns.add(new MethodInsnNode(Opcodes.INVOKEVIRTUAL, "java/lang/String", "equals", "(Ljava/lang/Object;)Z", false));
        var skip = new LabelNode();
        insns.add(new JumpInsnNode(Opcodes.IFEQ, skip));
        insns.add(new VarInsnNode(Opcodes.ALOAD, 10));
        insns.add(new FieldInsnNode(Opcodes.GETFIELD, tag, "void", "L" + button + ";"));
        insns.add(new FieldInsnNode(Opcodes.GETSTATIC, action, "ö0O000", "L" + action + ";"));
        insns.add(new InsnNode(Opcodes.ICONST_1));
        insns.add(new MethodInsnNode(Opcodes.INVOKEVIRTUAL, button, "setShortcut", "(L" + action + ";Z)V", false));
        insns.add(skip);
        while (insns.size() < 342) insns.add(new InsnNode(Opcodes.NOP));
        insns.add(new InsnNode(Opcodes.RETURN));
        return panel;
    }

    private static ClassNode classWithMethod(int putFirstSequences, boolean includeDisplayNameReads) {
        ClassNode classNode = new ClassNode();
        classNode.name = "com/fs/starfarer/campaign/comms/v2/EventsPanel";
        MethodNode method = new MethodNode(
                Opcodes.ACC_PRIVATE,
                "o00000",
                TARGET_METHOD_DESC,
                null,
                null
        );
        for (int i = 0; i < putFirstSequences; i++) {
            addPutFirstSequence(method);
        }
        if (includeDisplayNameReads) {
            addDisplayNameRead(method);
            addDisplayNameRead(method);
        }
        method.instructions.add(new InsnNode(Opcodes.RETURN));
        classNode.methods.add(method);
        return classNode;
    }

    private static void addPutFirstSequence(MethodNode method) {
        method.instructions.add(new InsnNode(Opcodes.ACONST_NULL));
        method.instructions.add(new TypeInsnNode(Opcodes.CHECKCAST, "com/fs/starfarer/api/util/CountingMap"));
        method.instructions.add(new InsnNode(Opcodes.ACONST_NULL));
        method.instructions.add(new TypeInsnNode(Opcodes.CHECKCAST, TAG_SPEC));
        method.instructions.add(new MethodInsnNode(
                Opcodes.INVOKEVIRTUAL, TAG_SPEC, NAME_GETTER, STRING_GETTER_DESC, false));
        method.instructions.add(new InsnNode(Opcodes.ICONST_0));
        method.instructions.add(new MethodInsnNode(
                Opcodes.INVOKEVIRTUAL,
                "com/fs/starfarer/api/util/CountingMap",
                "add",
                "(Ljava/lang/Object;I)V",
                false
        ));
    }

    private static void addDisplayNameRead(MethodNode method) {
        method.instructions.add(new InsnNode(Opcodes.ACONST_NULL));
        method.instructions.add(new TypeInsnNode(Opcodes.CHECKCAST, TAG_SPEC));
        method.instructions.add(new MethodInsnNode(
                Opcodes.INVOKEVIRTUAL, TAG_SPEC, NAME_GETTER, STRING_GETTER_DESC, false));
        method.instructions.add(new InsnNode(Opcodes.POP));
    }

    private static int countCalls(MethodNode method, String owner, String name, String desc) {
        int count = 0;
        for (var instruction : method.instructions) {
            if (instruction instanceof MethodInsnNode call
                    && owner.equals(call.owner)
                    && name.equals(call.name)
                    && desc.equals(call.desc)) {
                count++;
            }
        }
        return count;
    }
}
