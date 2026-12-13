package org.fossic.starsector.preprocessing;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Map;
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.objectweb.asm.Opcodes;
import org.objectweb.asm.tree.*;

class TutorialSwitchTableTest implements Opcodes {
    private static final String OWNER = "com/fs/starfarer/api/impl/campaign/tutorial/TutorialMissionIntel";
    private static final String STAGE = OWNER + "$TutorialMissionStage";
    private static final String TABLE = "$SWITCH_TABLE$" + STAGE.replace('/', '$');
    private static final Set<String> NAMES = Set.of("DELIVER_REPORT", "DONE", "INIT");

    private static ClassNode fixture() {
        ClassNode owner = new ClassNode();
        owner.version = V17;
        owner.access = ACC_PUBLIC;
        owner.name = OWNER;
        owner.superName = "java/lang/Object";
        owner.fields.add(new FieldNode(ACC_PROTECTED, "stage", "L" + STAGE + ";", null, null));
        owner.fields.add(new FieldNode(ACC_PRIVATE | ACC_STATIC | ACC_VOLATILE | ACC_SYNTHETIC,
                TABLE, "[I", null, null));
        MethodNode method = new MethodNode(ACC_STATIC | ACC_SYNTHETIC, TABLE, "()[I", null, null);
        owner.methods.add(method);
        InsnList code = method.instructions;
        LabelNode init = new LabelNode();
        code.add(new FieldInsnNode(GETSTATIC, OWNER, TABLE, "[I"));
        code.add(new InsnNode(DUP));
        code.add(new JumpInsnNode(IFNULL, init));
        code.add(new InsnNode(ARETURN));
        code.add(init);
        code.add(new InsnNode(POP));
        code.add(new MethodInsnNode(INVOKESTATIC, STAGE, "values", "()[L" + STAGE + ";", false));
        code.add(new InsnNode(ARRAYLENGTH));
        code.add(new IntInsnNode(NEWARRAY, T_INT));
        code.add(new VarInsnNode(ASTORE, 0));
        assignment(method, "DELIVER_REPORT", 10);
        assignment(method, "DONE", 11);
        assignment(method, "INIT", 1);
        code.add(new VarInsnNode(ALOAD, 0));
        code.add(new InsnNode(DUP));
        code.add(new FieldInsnNode(PUTSTATIC, OWNER, TABLE, "[I"));
        code.add(new InsnNode(ARETURN));
        method.maxStack = 3;
        method.maxLocals = 1;
        return owner;
    }

    private static void assignment(MethodNode method, String name, int value) {
        InsnList code = method.instructions;
        LabelNode start = new LabelNode();
        LabelNode end = new LabelNode();
        LabelNode handler = new LabelNode();
        LabelNode next = new LabelNode();
        code.add(start);
        code.add(new VarInsnNode(ALOAD, 0));
        code.add(new FieldInsnNode(GETSTATIC, STAGE, name, "L" + STAGE + ";"));
        code.add(new MethodInsnNode(INVOKEVIRTUAL, STAGE, "ordinal", "()I", false));
        code.add(value <= 5 ? new InsnNode(ICONST_0 + value) : new IntInsnNode(BIPUSH, value));
        code.add(new InsnNode(IASTORE));
        code.add(end);
        code.add(new JumpInsnNode(GOTO, next));
        code.add(handler);
        code.add(new InsnNode(POP));
        code.add(next);
        method.tryCatchBlocks.add(new TryCatchBlockNode(start, end, handler, "java/lang/NoSuchFieldError"));
    }

    private static MethodNode helper(ClassNode owner) {
        return owner.methods.get(0);
    }

    @Test void readsAssignedNumbersInsteadOfInstructionOrder() {
        assertEquals(Map.of(10, "DELIVER_REPORT", 11, "DONE", 1, "INIT"),
                TutorialSwitchTable.collect(fixture(), NAMES));
    }

    @Test void rejectsDuplicateNumbersAndUnknownNames() {
        ClassNode duplicate = fixture();
        for (AbstractInsnNode insn : helper(duplicate).instructions) {
            if (insn instanceof IntInsnNode number && number.getOpcode() == BIPUSH && number.operand == 11) {
                number.operand = 10;
            }
        }
        assertEquals(Map.of(), TutorialSwitchTable.collect(duplicate, NAMES));

        ClassNode unknown = fixture();
        for (AbstractInsnNode insn : helper(unknown).instructions) {
            if (insn instanceof FieldInsnNode field && field.name.equals("INIT")) field.name = "UNKNOWN";
        }
        assertEquals(Map.of(), TutorialSwitchTable.collect(unknown, NAMES));
    }

    @Test void rejectsWrongOrdinalInvocation() {
        ClassNode owner = fixture();
        for (AbstractInsnNode insn : helper(owner).instructions) {
            if (insn instanceof MethodInsnNode call && call.name.equals("ordinal")) {
                call.owner = "java/lang/Enum";
                break;
            }
        }
        assertEquals(Map.of(), TutorialSwitchTable.collect(owner, NAMES));
    }

    @Test void rejectsWrongCatchAndJump() {
        ClassNode wrongCatch = fixture();
        helper(wrongCatch).tryCatchBlocks.get(0).type = "java/lang/Exception";
        assertEquals(Map.of(), TutorialSwitchTable.collect(wrongCatch, NAMES));

        ClassNode wrongJump = fixture();
        MethodNode method = helper(wrongJump);
        for (AbstractInsnNode insn : method.instructions) {
            if (insn instanceof JumpInsnNode jump && jump.getOpcode() == GOTO) {
                jump.label = method.tryCatchBlocks.get(0).handler;
                break;
            }
        }
        assertEquals(Map.of(), TutorialSwitchTable.collect(wrongJump, NAMES));
    }

    @Test void rejectsExtraArrayWrite() {
        ClassNode owner = fixture();
        MethodNode method = helper(owner);
        InsnList extra = new InsnList();
        extra.add(new VarInsnNode(ALOAD, 0));
        extra.add(new InsnNode(ICONST_0));
        extra.add(new InsnNode(ICONST_1));
        extra.add(new InsnNode(IASTORE));
        method.instructions.insertBefore(method.instructions.getLast().getPrevious().getPrevious().getPrevious(), extra);
        assertEquals(Map.of(), TutorialSwitchTable.collect(owner, NAMES));
    }

    @Test void rejectsEscapingTableAndMissingStageDeclaration() {
        ClassNode owner = fixture();
        MethodNode leak = new MethodNode(ACC_STATIC, "leak", "()[I", null, null);
        leak.visitMethodInsn(INVOKESTATIC, OWNER, TABLE, "()[I", false);
        leak.visitInsn(ARETURN);
        owner.methods.add(leak);
        assertEquals(Map.of(), TutorialSwitchTable.collect(owner, NAMES));
        ClassNode missing = fixture();
        missing.fields.removeIf(f -> f.name.equals("stage"));
        assertEquals(Map.of(), TutorialSwitchTable.collect(missing, NAMES));
    }
}
