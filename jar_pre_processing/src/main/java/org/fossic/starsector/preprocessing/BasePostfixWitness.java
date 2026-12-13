package org.fossic.starsector.preprocessing;

import static org.objectweb.asm.Opcodes.*;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.objectweb.asm.tree.*;

/** Windows RC8 only. Prove storage slots by following the fresh picker and its unit-weight appends. */
final class BasePostfixWitness {
    static final String PICKER = "com/fs/starfarer/api/util/WeightedRandomPicker";
    static final String FACTION = "com/fs/starfarer/campaign/ui/marketinfo/o0Oo";
    private static final String BASE = "com/fs/starfarer/api/impl/campaign/intel/bases/";
    private static final String ADD = "(Ljava/lang/Object;)V";
    private static final String WEIGHTED = "(Ljava/lang/Object;F)V";
    private static final String ARRAY = "java/util/ArrayList";
    private record Pool(String name, int size, int access, String method) {}
    private static final Map<String, Pool> POOLS = Map.of(
            BASE + "PirateBaseIntel", new Pool("pirates", 52, ACC_PROTECTED, "pickPostfix"),
            BASE + "LuddicPathBaseIntel", new Pool("luddic_path", 22, ACC_PRIVATE, "pickPostfix"),
            FACTION, new Pool("faction", 78, ACC_PRIVATE, "OÖ0000"));

    private final List<AbstractInsnNode> code;
    private int pos;

    private BasePostfixWitness(List<AbstractInsnNode> code) {
        this.code = code;
    }

    static boolean supports(String owner, MethodNode method) {
        Pool pool = POOLS.get(owner);
        return pool != null && method.name.equals(pool.method()) && method.desc.equals("()Ljava/lang/String;");
    }

    static Map<Integer, String> collect(String owner, MethodNode method, List<AbstractInsnNode> real,
            Map<Integer, List<LiteralUseEvidence.Edge>> evidence) {
        if (!supports(owner, method) || method.access != POOLS.get(owner).access() || !method.tryCatchBlocks.isEmpty()) {
            return Map.of();
        }
        try {
            return new BasePostfixWitness(real).pool(POOLS.get(owner), evidence);
        } catch (Mismatch ex) {
            return Map.of();
        }
    }

    private Map<Integer, String> pool(Pool pool, Map<Integer, List<LiteralUseEvidence.Edge>> evidence) {
        construct(PICKER);
        int local = variable(ASTORE);
        require(local > 0);
        Map<Integer, String> slots = new LinkedHashMap<>();
        for (int slot = 0; slot < pool.size(); slot++) {
            require(variable(ALOAD) == local);
            int site = pos;
            require(take(LDC) instanceof LdcInsnNode ldc && ldc.cst instanceof String);
            var edge = new LiteralUseEvidence.Edge(site, pos, 1, PICKER + "#add#" + ADD, null, false);
            require(List.of(edge).equals(evidence.get(site)));
            call(INVOKEVIRTUAL, PICKER, "add", ADD);
            slots.put(site, pool.name() + ":" + pool.size() + ":" + slot);
        }
        require(variable(ALOAD) == local);
        call(INVOKEVIRTUAL, PICKER, "pick", "()Ljava/lang/Object;");
        require(take(CHECKCAST) instanceof TypeInsnNode cast && cast.desc.equals("java/lang/String"));
        end(ARETURN);
        return slots;
    }

    // Do not infer a list index merely from the number of preceding calls named add.
    static boolean appendsInOrder(ClassNode picker) {
        if (!PICKER.equals(picker.name)) return false;
        try {
            var init = body(picker, "<init>", "()V");
            init.self();
            init.take(ICONST_0);
            init.call(INVOKESPECIAL, PICKER, "<init>", "(Z)V");
            init.end(RETURN);
            body(picker, "<init>", "(Z)V").initialize();
            var add = body(picker, "add", ADD);
            add.self();
            require(add.variable(ALOAD) == 1);
            add.take(FCONST_1);
            add.call(INVOKEVIRTUAL, PICKER, "add", WEIGHTED);
            add.end(RETURN);
            body(picker, "add", WEIGHTED).append();
            return true;
        } catch (Mismatch ex) {
            return false;
        }
    }

    private static BasePostfixWitness body(ClassNode picker, String name, String desc) {
        var matches = picker.methods.stream().filter(m -> name.equals(m.name) && desc.equals(m.desc)).toList();
        require(matches.size() == 1);
        var method = matches.get(0);
        require(method.access == ACC_PUBLIC && method.tryCatchBlocks.isEmpty());
        var real = new ArrayList<AbstractInsnNode>();
        for (var insn : method.instructions) if (insn.getOpcode() >= 0) real.add(insn);
        return new BasePostfixWitness(real);
    }

    private void initialize() {
        self();
        call(INVOKESPECIAL, "java/lang/Object", "<init>", "()V");
        for (String list : List.of("items", "weights")) {
            self();
            construct(ARRAY);
            field(PUTFIELD, list, "Ljava/util/List;");
        }
        self();
        take(FCONST_0);
        field(PUTFIELD, "total", "F");
        self();
        take(ACONST_NULL);
        field(PUTFIELD, "random", "Ljava/util/Random;");
        self();
        require(variable(ILOAD) == 1);
        field(PUTFIELD, "ignoreWeights", "Z");
        end(RETURN);
    }

    private void append() {
        require(variable(FLOAD) == 2);
        take(FCONST_0);
        take(FCMPG);
        var jump = take(IFGT);
        take(RETURN);
        require(jump instanceof JumpInsnNode branch && branch.label != null && pos < code.size());
        var target = ((JumpInsnNode) jump).label.getNext();
        while (target != null && target.getOpcode() < 0) target = target.getNext();
        require(target == code.get(pos));
        for (String list : List.of("items", "weights")) {
            self();
            field(GETFIELD, list, "Ljava/util/List;");
            if (list.equals("items")) {
                require(variable(ALOAD) == 1);
            } else {
                require(variable(FLOAD) == 2);
                call(INVOKESTATIC, "java/lang/Float", "valueOf", "(F)Ljava/lang/Float;");
            }
            call(INVOKEINTERFACE, "java/util/List", "add", "(Ljava/lang/Object;)Z");
            take(POP);
        }
        self();
        take(DUP);
        field(GETFIELD, "total", "F");
        require(variable(FLOAD) == 2);
        take(FADD);
        field(PUTFIELD, "total", "F");
        end(RETURN);
    }

    private void construct(String owner) {
        require(take(NEW) instanceof TypeInsnNode type && type.desc.equals(owner));
        take(DUP);
        call(INVOKESPECIAL, owner, "<init>", "()V");
    }

    private void self() { require(variable(ALOAD) == 0); }

    private int variable(int opcode) {
        if (take(opcode) instanceof VarInsnNode v) return v.var;
        throw new Mismatch();
    }

    private void call(int opcode, String owner, String name, String desc) {
        require(take(opcode) instanceof MethodInsnNode m && m.itf == (opcode == INVOKEINTERFACE)
                && owner.equals(m.owner) && name.equals(m.name) && desc.equals(m.desc));
    }

    private void field(int opcode, String name, String desc) {
        require(take(opcode) instanceof FieldInsnNode f && PICKER.equals(f.owner)
                && name.equals(f.name) && desc.equals(f.desc));
    }

    private AbstractInsnNode take(int opcode) {
        require(pos < code.size() && code.get(pos).getOpcode() == opcode);
        return code.get(pos++);
    }

    private void end(int opcode) {
        take(opcode);
        require(pos == code.size());
    }

    private static void require(boolean condition) {
        if (!condition) throw new Mismatch();
    }

    private static final class Mismatch extends RuntimeException {}
}
