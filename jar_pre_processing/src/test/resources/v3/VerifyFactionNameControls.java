import static org.objectweb.asm.Opcodes.*;

import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import java.util.zip.ZipFile;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.Label;
import org.objectweb.asm.MethodVisitor;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;

/** Compare RC9 stock, the affected rehearsal and the isolated 25-key hold. No game classes invoked. */
public final class VerifyFactionNameControls extends ClassLoader {
    private static final String OWNER = "com/fs/starfarer/campaign/ui/marketinfo/o0Oo";
    private static final String GENERATOR = "ØÒ0000";

    private static ClassNode read(String file) throws Exception {
        var node = new ClassNode();
        try (var zip = new ZipFile(Path.of(file).toFile()); var in = zip.getInputStream(zip.getEntry(OWNER + ".class"))) {
            new ClassReader(in).accept(node, 0);
        }
        if (!OWNER.equals(node.name)) throw new IllegalArgumentException(file);
        return node;
    }

    private static List<AbstractInsnNode> ops(ClassNode node, String name) {
        var desc = name.equals(GENERATOR) ? "()Ljava/lang/String;" : "()V";
        return ops(node, name, desc);
    }

    private static List<AbstractInsnNode> ops(ClassNode node, String name, String desc) {
        var method = node.methods.stream().filter(m -> m.name.equals(name) && m.desc.equals(desc)).findFirst().orElseThrow();
        return Arrays.stream(method.instructions.toArray()).filter(op -> op.getOpcode() >= 0).toList();
    }

    private static byte[] normalized(ClassNode node) {
        var writer = new ClassWriter(0);
        node.accept(writer);
        return writer.toByteArray();
    }

    // Execute just the LDC and comparison from the real method, supplying the receiver.
    private static void compare(List<AbstractInsnNode> code, int at, String positive, String negative,
                                boolean equals, boolean affected) throws Exception {
        var call = (MethodInsnNode) code.get(at + 1);
        if (call.getOpcode() != INVOKEVIRTUAL || !call.owner.equals("java/lang/String")
                || !call.name.equals(equals ? "equals" : "startsWith")) throw new AssertionError(at);
        var cw = new ClassWriter(ClassWriter.COMPUTE_MAXS);
        cw.visit(V17, ACC_PUBLIC, "PredicateSlice", null, "java/lang/Object", null);
        var mv = cw.visitMethod(ACC_PUBLIC | ACC_STATIC, "test", "(Ljava/lang/String;)Z", null, null);
        mv.visitCode();
        mv.visitVarInsn(ALOAD, 0);
        code.get(at).accept(mv);
        call.accept(mv);
        mv.visitInsn(IRETURN);
        mv.visitMaxs(0, 0);
        mv.visitEnd();
        cw.visitEnd();
        byte[] bytes = cw.toByteArray();
        var test = new VerifyFactionNameControls().defineClass(null, bytes, 0, bytes.length).getMethod("test", String.class);
        if (!test.invoke(null, positive).equals(!affected || !equals)
                || !test.invoke(null, negative).equals(affected && !equals)
                || !test.invoke(null, "").equals(affected)) throw new AssertionError("predicate @" + at);
    }

    private static int destination(List<AbstractInsnNode> code, JumpInsnNode jump) {
        var target = jump.label.getNext();
        while (target.getOpcode() < 0) target = target.getNext();
        return code.indexOf(target);
    }

    // Rebind original jump targets to fresh labels; never reuse labels across writers.
    private static void emit(List<AbstractInsnNode> code, int i, MethodVisitor mv, java.util.Map<Integer, Label> labels) {
        if (code.get(i) instanceof JumpInsnNode jump) {
            var label = labels.get(destination(code, jump));
            if (label == null) throw new AssertionError("unexpected jump @" + i);
            mv.visitJumpInsn(jump.getOpcode(), label);
        } else code.get(i).accept(mv);
    }

    private static void checkCallers(ClassNode node) {
        var action = ops(node, "actionPerformed", "(Ljava/lang/Object;Ljava/lang/Object;)V");
        for (var call : List.of((MethodInsnNode) ops(node, "createUI").get(112), (MethodInsnNode) action.get(5))) {
            if (!call.owner.equals(OWNER) || !call.name.equals(GENERATOR) || !call.desc.equals("()Ljava/lang/String;")) {
                throw new AssertionError("generator call");
            }
        }
        var branch = (JumpInsnNode) action.get(8);
        var set = (MethodInsnNode) action.get(12);
        if (branch.getOpcode() != IFNULL || destination(action, branch) != 15
                || !set.name.equals("setText") || !set.desc.equals("(Ljava/lang/String;)V")) {
            throw new AssertionError("null must skip setText");
        }
    }

    // Keep real jumps, locals, limit and exhaustion path. Supply a fixed stream of
    // names and accept immediately past the prefix test (no graphics or font filter).
    private static void retry(ClassNode node, boolean affected) throws Exception {
        var code = ops(node, GENERATOR);
        var writer = new ClassWriter(ClassWriter.COMPUTE_FRAMES);
        writer.visit(V17, ACC_PUBLIC, "RetrySlice", null, "java/lang/Object", null);
        var mv = writer.visitMethod(ACC_PUBLIC | ACC_STATIC, "pick", "([Ljava/lang/String;)Ljava/lang/String;", null, null);
        mv.visitCode();
        var labels = java.util.Map.of(6, new Label(), 20, new Label(), 77, new Label(), 78, new Label());
        for (int i = 3; i < code.size(); i++) {
            if (labels.containsKey(i)) mv.visitLabel(labels.get(i));
            if (i == 6) {
                mv.visitVarInsn(ALOAD, 0);
                mv.visitVarInsn(ILOAD, 2);
                mv.visitInsn(AALOAD);
                mv.visitVarInsn(ASTORE, 3);
                i = 13;
            } else if (i == 20) {
                mv.visitVarInsn(ALOAD, 3);
                mv.visitInsn(ARETURN);
                i = 76;
            } else emit(code, i, mv, labels);
        }
        mv.visitMaxs(0, 0);
        mv.visitEnd();
        writer.visitEnd();
        var bytes = writer.toByteArray();
        var pick = new VerifyFactionNameControls().defineClass(null, bytes, 0, bytes.length).getMethod("pick", String[].class);
        var names = new String[21];
        Arrays.fill(names, "The League");
        names[20] = "Too late";
        if (pick.invoke(null, (Object) names) != null) throw new AssertionError("accepted 21st candidate");
        for (int i : new int[]{19, 0}) {
            names[i] = "League";
            if (!java.util.Objects.equals(pick.invoke(null, (Object) names), affected ? null : "League")) {
                throw new AssertionError("prefix retry @" + i);
            }
        }
    }

    // Run int.new's original selection and concatenation instructions. Replace
    // the three widget reads by bits; capture the inputs instead of calling Faction.
    private static void settings(List<AbstractInsnNode> save, boolean affected) throws Exception {
        var writer = new ClassWriter(ClassWriter.COMPUTE_FRAMES);
        writer.visit(V17, ACC_PUBLIC, "SettingsSlice", null, "java/lang/Object", null);
        var mv = writer.visitMethod(ACC_PUBLIC | ACC_STATIC, "values", "(ILjava/lang/String;)[Ljava/lang/String;", null, null);
        mv.visitCode();
        var labels = java.util.Map.of(19, new Label(), 27, new Label(), 35, new Label());
        for (int i = 5; i < 35; i++) {
            if (labels.containsKey(i)) mv.visitLabel(labels.get(i));
            if (i == 7 || i == 21 || i == 29) {
                if (!((MethodInsnNode) save.get(i + 2)).name.equals("isChecked")) throw new AssertionError(i);
                mv.visitVarInsn(ILOAD, 0);
                mv.visitLdcInsn(i == 7 ? 1 : i == 21 ? 2 : 4);
                mv.visitInsn(IAND);
                i += 2;
            } else emit(save, i, mv, labels);
        }
        mv.visitLabel(labels.get(35));
        mv.visitInsn(ICONST_3);
        mv.visitTypeInsn(ANEWARRAY, "java/lang/String");
        int index = 0;
        for (int at : new int[]{55, 43, 47}) {
            mv.visitInsn(DUP);
            mv.visitLdcInsn(index++);
            save.get(at - 1).accept(mv);
            mv.visitInsn(AASTORE);
        }
        mv.visitInsn(ARETURN);
        mv.visitMaxs(0, 0);
        mv.visitEnd();
        writer.visitEnd();
        var bytes = writer.toByteArray();
        var values = new VerifyFactionNameControls().defineClass(null, bytes, 0, bytes.length)
                .getMethod("values", int.class, String.class);
        for (int bits = 0; bits < 8; bits++) {
            String[] expected = affected ? new String[]{"League", "", ""} : new String[]{
                    (bits & 1) == 0 ? "League" : "the League", (bits & 2) == 0 ? "is" : "are", (bits & 4) == 0 ? "an" : "a"};
            if (!Arrays.equals(expected, (String[]) values.invoke(null, bits, "League"))) throw new AssertionError("settings " + bits);
        }
    }

    private static void verify(ClassNode node, boolean affected) throws Exception {
        var ui = ops(node, "createUI");
        compare(ui, 307, "a", "an", true, affected);
        compare(ui, 329, "the League", "League", false, affected);
        compare(ui, 351, "is", "are", false, affected);
        compare(ops(node, GENERATOR), 16, "the Empire", "Empire", false, affected);
        for (int at : new int[]{313, 321, 335, 343, 357, 365}) {
            if (!((MethodInsnNode) ui.get(at)).name.equals("setChecked")) throw new AssertionError(at);
        }
        checkCallers(node);
        retry(node, affected);
        var save = ops(node, "int.new");
        settings(save, affected);
        var values = List.of("the ", "is", "are", "an", "a");
        int i = 0;
        for (int at : new int[]{13, 19, 25, 27, 33}) {
            String expected = affected ? "" : values.get(i++);
            if (!expected.equals(((LdcInsnNode) save.get(at)).cst)) throw new AssertionError(at);
        }
        var setters = java.util.Map.of(55, "setDisplayNameWithArticleOverride", 43, "setDisplayIsOrAreOverride",
                47, "setPersonNamePrefixAOrAnOverride");
        setters.forEach((at, name) -> {
            var call = (MethodInsnNode) save.get(at);
            if (!call.owner.equals("com/fs/starfarer/campaign/Faction") || !call.name.equals(name)
                    || !call.desc.equals("(Ljava/lang/String;)V")) throw new AssertionError(name);
        });
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 3) throw new IllegalArgumentException("Expected stock, affected and candidate obf Jars");
        var stock = read(args[0]);
        var affected = read(args[1]);
        var candidate = read(args[2]);
        verify(stock, false);
        verify(affected, true);
        verify(candidate, false);
        // In-memory normalization only: no class or Jar is written.
        var names = List.of("createUI", GENERATOR, "int.new", "return.new");
        int[][] slots = {{242,247,252,257,262,267,307,329,351}, {16}, {13,19,25,27,33}, {0,6,8,16,22,29,52,56,64,93}};
        for (int i = 0; i < names.size(); i++) {
            var before = ops(affected, names.get(i));
            var after = ops(candidate, names.get(i));
            var original = ops(stock, names.get(i));
            for (int at : slots[i]) {
                var ldc = (LdcInsnNode) before.get(at);
                Object expected = ((LdcInsnNode) original.get(at)).cst;
                if (ldc.cst.equals(expected) || !((LdcInsnNode) after.get(at)).cst.equals(expected)) {
                    throw new AssertionError(names.get(i) + "@" + at);
                }
                ldc.cst = expected;
            }
        }
        if (!Arrays.equals(normalized(affected), normalized(candidate))) throw new AssertionError("unrelated change");
        System.out.println("PASS faction name: 25 exact reversions, 4 predicate slices x 3 inputs x 3 Jars, retry limit, 8 setting combinations");
    }
}
