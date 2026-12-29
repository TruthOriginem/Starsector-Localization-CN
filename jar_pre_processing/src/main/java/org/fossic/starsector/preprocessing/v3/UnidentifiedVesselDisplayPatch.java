package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.require;
import static org.objectweb.asm.Opcodes.*;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FrameNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LabelNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TypeInsnNode;
import org.objectweb.asm.tree.VarInsnNode;

/** RC10: compare the lowercased description to the single sentinel selected by all twelve SHIP rows. */
final class UnidentifiedVesselDisplayPatch {
    static final String OWNER = "shadow/starfarer_obf/class_000497";
    static final String SOURCE = "com/fs/starfarer/ui/impl/L$1";
    static final String METHOD = "createImpl";
    static final String DESC = "(Z)V";
    private static final int STOCK_OP_COUNT = 395;
    private static final int EQUALS_OP = 229;
    private static final String STRING = "java/lang/String";
    private static final String STR = "Ljava/lang/String;";
    private static final String BUILDER = "java/lang/StringBuilder";
    private static final String DESCRIPTION = "com/fs/starfarer/api/loading/Description";
    private static final String EQUALS_DESC = "(Ljava/lang/Object;)Z";
    private static final String GET_TEXT_DESC = "()" + STR;
    private static final String NO_DESC = "No description... yet";
    private static final String ENGLISH = "unidentified vessel";
    private static final String CHINESE = "不明舰船";

    private UnidentifiedVesselDisplayPatch() {}

    static void checkOrdinaryBinding(String key, String owner, String method, String desc, int ordinal) {
        check(!"starfarer_obf.jar#004483".equals(key), "control key " + key);
        boolean create = SOURCE.equals(owner) && METHOD.equals(method)
                || OWNER.equals(owner) && "method_000830".equals(method);
        check(!(create && DESC.equals(desc) && (ordinal == 218 || ordinal == 228)), "control literal " + key);
    }

    static String readSentinel(Path file) throws IOException {
        return sentinel(Files.readString(file, StandardCharsets.UTF_8));
    }

    private static String sentinel(String value) {
        check(ENGLISH.equals(value) || CHINESE.equals(value), "invalid unidentified-vessel.txt");
        return value;
    }

    // Standalone display inspection has no localized descriptions. The build passes its explicit input below.
    static void patch(DisplayShadowMain.ResolvedClass map, ClassNode before, ClassNode after) {
        patch(map, before, after, ENGLISH);
    }

    static void patch(DisplayShadowMain.ResolvedClass map, ClassNode before, ClassNode after, String value) {
        check(OWNER.equals(map.intermediary()) && SOURCE.equals(map.source())
                && SOURCE.equals(before.name) && SOURCE.equals(after.name) && before.version == after.version,
                "owner identity");
        var original = map.method(before, "method_000830", DESC);
        var target = map.method(after, "method_000830", DESC);
        DisplayShadowMain.requireStockShape(original, target, STOCK_OP_COUNT);
        verify(before, original);
        var literal = verify(after, target);
        literal.cst = sentinel(value);
    }

    private static LdcInsnNode verify(ClassNode node, MethodNode method) {
        check(node.methods.stream().noneMatch(m -> "cn$equalsUnidentifiedVessel".equals(m.name)), "obsolete helper");
        check(METHOD.equals(method.name) && DESC.equals(method.desc) && method.tryCatchBlocks.isEmpty()
                && (method.access & ACC_STATIC) == 0 && method.maxStack >= 2, "method scope");
        var code = ops(method);
        guardDescriptionSlice(node.name, code);
        guardUniqueness(node, code);
        return (LdcInsnNode) code.get(228);
    }

    private static void guardDescriptionSlice(String owner, List<AbstractInsnNode> code) {
        local(code, 209, ALOAD, 7);
        call(code, 210, INVOKEVIRTUAL, DESCRIPTION, "getText2", GET_TEXT_DESC);
        local(code, 211, ASTORE, 9);
        local(code, 212, ALOAD, 9);
        jump(code, 213, IFNULL, 221);
        local(code, 214, ALOAD, 9);
        call(code, 215, INVOKEVIRTUAL, STRING, "isEmpty", "()Z");
        jump(code, 216, IFNE, 221);
        local(code, 217, ALOAD, 9);
        literal(code, 218, NO_DESC);
        call(code, 219, INVOKEVIRTUAL, STRING, "equals", EQUALS_DESC);
        jump(code, 220, IFEQ, 224);

        local(code, 221, ALOAD, 7);
        call(code, 222, INVOKEVIRTUAL, DESCRIPTION, "getText1FirstPara", GET_TEXT_DESC);
        local(code, 223, ASTORE, 9);

        local(code, 224, ALOAD, 9);
        jump(code, 225, IFNULL, 234);
        local(code, 226, ALOAD, 9);
        call(code, 227, INVOKEVIRTUAL, STRING, "toLowerCase", GET_TEXT_DESC);
        literal(code, 228, ENGLISH);
        call(code, EQUALS_OP, INVOKEVIRTUAL, STRING, "equals", EQUALS_DESC);
        jump(code, 230, IFEQ, 234);
        local(code, 231, ALOAD, 7);
        call(code, 232, INVOKEVIRTUAL, DESCRIPTION, "getText3", GET_TEXT_DESC);
        local(code, 233, ASTORE, 9);

        type(code, 234, NEW, BUILDER);
        op(code, 235, DUP);
        local(code, 236, ALOAD, 8);
        call(code, 237, INVOKESTATIC, STRING, "valueOf", "(Ljava/lang/Object;)" + STR);
        call(code, 238, INVOKESPECIAL, BUILDER, "<init>", "(" + STR + ")V");
        local(code, 239, ALOAD, 9);
        call(code, 240, INVOKEVIRTUAL, BUILDER, "append", "(" + STR + ")L" + BUILDER + ";");
        call(code, 241, INVOKEVIRTUAL, BUILDER, "toString", GET_TEXT_DESC);
        local(code, 242, ASTORE, 9);
        local(code, 243, ALOAD, 0);
        local(code, 244, ALOAD, 9);
        local(code, 245, FLOAD, 3);
        call(code, 246, INVOKEVIRTUAL, owner, "addPara", "(" + STR + "F)Lcom/fs/starfarer/ui/d;");
        op(code, 247, POP);

        noBoundary(code.get(209), code.get(220), "text2 fallback");
        noBoundary(code.get(221), code.get(223), "text1 fallback");
        noBoundary(code.get(224), code.get(233), "unidentified vessel predicate");
        noBoundary(code.get(234), code.get(247), "description paragraph sink");
    }

    private static void guardUniqueness(ClassNode node, List<AbstractInsnNode> code) {
        var equalsCalls = code.stream()
                .filter(n -> n instanceof MethodInsnNode m && m.getOpcode() == INVOKEVIRTUAL
                        && STRING.equals(m.owner) && "equals".equals(m.name) && EQUALS_DESC.equals(m.desc))
                .toList();
        check(equalsCalls.size() == 2 && equalsCalls.get(0) == code.get(219) && equalsCalls.get(1) == code.get(EQUALS_OP),
                "unexpected equals site");
        int sentinelCount = 0;
        for (var m : node.methods) {
            for (var insn : m.instructions) {
                if (insn instanceof LdcInsnNode l && ENGLISH.equals(l.cst)) sentinelCount++;
            }
        }
        check(sentinelCount == 1, "unexpected sentinel literal count: " + sentinelCount);
    }

    private static void noBoundary(AbstractInsnNode start, AbstractInsnNode end, String context) {
        for (var n = start.getNext(); n != end; n = n.getNext()) {
            check(!(n instanceof LabelNode || n instanceof FrameNode), "unexpected boundary in " + context);
        }
    }

    private static void op(List<AbstractInsnNode> code, int at, int opcode) {
        check(code.get(at).getOpcode() == opcode, "opcode @" + at);
    }

    private static void local(List<AbstractInsnNode> code, int at, int opcode, int slot) {
        check(code.get(at) instanceof VarInsnNode v && v.getOpcode() == opcode && v.var == slot,
                "local @" + at + " slot " + slot);
    }

    private static void type(List<AbstractInsnNode> code, int at, int opcode, String desc) {
        check(code.get(at) instanceof TypeInsnNode t && t.getOpcode() == opcode && desc.equals(t.desc),
                "type @" + at + " " + desc);
    }

    private static void literal(List<AbstractInsnNode> code, int at, String expected) {
        check(code.get(at) instanceof LdcInsnNode l && expected.equals(l.cst), "literal @" + at);
    }

    private static void call(List<AbstractInsnNode> code, int at, int opcode, String owner, String name, String desc) {
        check(code.get(at) instanceof MethodInsnNode m && m.getOpcode() == opcode && !m.itf
                && owner.equals(m.owner) && name.equals(m.name) && desc.equals(m.desc),
                "call @" + at + " " + name);
    }

    private static void jump(List<AbstractInsnNode> code, int at, int opcode, int targetAt) {
        check(code.get(at) instanceof JumpInsnNode j && j.getOpcode() == opcode && nextOp(j.label) == code.get(targetAt),
                "jump @" + at + " -> @" + targetAt);
    }

    private static AbstractInsnNode nextOp(LabelNode label) {
        AbstractInsnNode n = label;
        while (n != null && n.getOpcode() < 0) n = n.getNext();
        return n;
    }

    private static void check(boolean ok, String what) {
        require(ok, "unidentified vessel: " + what);
    }
}
