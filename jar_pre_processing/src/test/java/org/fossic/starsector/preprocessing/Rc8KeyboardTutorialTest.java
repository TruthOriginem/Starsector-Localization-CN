package org.fossic.starsector.preprocessing;

import static org.junit.jupiter.api.Assertions.*;
import static org.junit.jupiter.api.Assumptions.assumeTrue;
import static org.objectweb.asm.Opcodes.*;

import java.nio.file.Path;
import java.util.*;
import java.util.function.Consumer;
import java.util.zip.ZipFile;
import org.junit.jupiter.api.Test;
import org.objectweb.asm.*;
import org.objectweb.asm.tree.*;
import org.objectweb.asm.tree.analysis.Analyzer;
import org.objectweb.asm.tree.analysis.BasicVerifier;

class Rc8KeyboardTutorialTest {
    @Test void syntheticRoundTripAndAtomicRejections() {
        for (String owner : Rc8KeyboardTutorial.OWNERS) {
            ClassNode n = fixture(owner);
            byte[] before = encode(n);
            Rc8KeyboardTutorial.apply(n);
            long chosen = Rc8KeyboardTutorial.sites(owner).stream().filter(s -> !s.uses().isEmpty()).count();
            assertEquals(chosen, calls(n, owner, Rc8KeyboardDisplay.HELPER).size());
            Rc8KeyboardTutorial.undo(n);
            assertArrayEquals(before, encode(n));
            reject(n, c -> calls(c, Rc8KeyboardDisplay.OWNER, "getName").get(0).name = "other", Rc8KeyboardTutorial::apply);
            reject(n, c -> firstUse(c).var++, Rc8KeyboardTutorial::apply);
            reject(n, c -> firstUse(c).setOpcode(ASTORE), Rc8KeyboardTutorial::apply);
            reject(n, c -> method(c).instructions.set(firstUse(c).getNext(), new InsnNode(NOP)), Rc8KeyboardTutorial::apply);
            reject(n, c -> calls(c, Rc8KeyboardDisplay.OWNER, "getName").get(0).itf = true, Rc8KeyboardTutorial::apply);
            Rc8KeyboardTutorial.apply(n);
            reject(n, c -> helper(c).access &= ~ACC_PRIVATE, Rc8KeyboardTutorial::undo);
            reject(n, c -> calls(c, owner, Rc8KeyboardDisplay.HELPER).get(0).name = "getName", Rc8KeyboardTutorial::undo);
            reject(n, c -> method(c).instructions.insert(new LdcInsnNode(new Handle(H_INVOKESTATIC,
                    owner, Rc8KeyboardDisplay.HELPER, Rc8KeyboardDisplay.DESC, false))), Rc8KeyboardTutorial::undo);
        }
    }
    @Test void realClassesRoundTrip() throws Exception {
        String path = System.getProperty("rc8.tutorial.jar");
        assumeTrue(path != null && !path.isBlank(), "RC8 shadow jar not supplied");
        int calls = 0, selected = 0;
        try (ZipFile zip = new ZipFile(Path.of(path).toFile())) {
            for (String owner : Rc8KeyboardTutorial.OWNERS) {
                ClassNode n = new ClassNode();
                try (var input = zip.getInputStream(Objects.requireNonNull(zip.getEntry(owner + ".class")))) {
                    new ClassReader(input).accept(n, 0);
                }
                byte[] before = encode(n);
                calls += calls(n, Rc8KeyboardDisplay.OWNER, "getName").size();
                Rc8KeyboardTutorial.apply(n);
                int count = calls(n, owner, Rc8KeyboardDisplay.HELPER).size();
                assertEquals(switch (owner.substring(owner.lastIndexOf('/') + 1)) {
                    case "OoOO" -> 3; case "super" -> 16; case "void" -> 2;
                    default -> throw new AssertionError(owner);
                }, count, owner);
                selected += count;
                for (MethodNode candidate : n.methods) {
                    if ((candidate.access & (ACC_ABSTRACT | ACC_NATIVE)) == 0)
                        new Analyzer<>(new BasicVerifier()).analyze(n.name, candidate);
                }
                ClassNode reread = new ClassNode();
                new ClassReader(encode(n)).accept(reread, 0);
                Rc8KeyboardTutorial.undo(reread);
                assertArrayEquals(before, encode(reread), owner);
            }
        }
        assertEquals(60, calls);
        assertEquals(21, selected);
    }
    private static void reject(ClassNode original, Consumer<ClassNode> damage, Consumer<ClassNode> action) {
        ClassNode copy = new ClassNode();
        original.accept(copy);
        damage.accept(copy);
        byte[] before = encode(copy);
        assertThrows(IllegalStateException.class, () -> action.accept(copy));
        assertArrayEquals(before, encode(copy));
    }
    private static byte[] encode(ClassNode n) { ClassWriter w = new ClassWriter(0); n.accept(w); return w.toByteArray(); }
    private static MethodNode method(ClassNode n) { return n.methods.stream().filter(m -> m.name.equals("createScript")).findFirst().orElseThrow(); }
    private static MethodNode helper(ClassNode n) { return n.methods.stream().filter(m -> m.name.equals(Rc8KeyboardDisplay.HELPER)).findFirst().orElseThrow(); }
    private static VarInsnNode firstUse(ClassNode n) {
        var use = Rc8KeyboardTutorial.sites(n.name).stream().flatMap(s -> s.uses().stream()).findFirst().orElseThrow();
        return (VarInsnNode) method(n).instructions.get(use.position());
    }
    private static List<MethodInsnNode> calls(ClassNode n, String owner, String name) {
        List<MethodInsnNode> result = new ArrayList<>();
        for (AbstractInsnNode i : method(n).instructions) if (i instanceof MethodInsnNode m && m.owner.equals(owner) && m.name.equals(name)) result.add(m);
        return result;
    }
    private static ClassNode fixture(String owner) {
        ClassNode n = new ClassNode(); n.visit(V17, ACC_PUBLIC, owner, null, "java/lang/Object", null);
        MethodNode m = new MethodNode(ACC_PUBLIC, "createScript", "()V", null, null);
        int last = Rc8KeyboardTutorial.sites(owner).stream().flatMap(s -> s.uses().stream()).mapToInt(u -> u.position() + 1).max().orElse(0) + 1;
        AbstractInsnNode[] ops = new AbstractInsnNode[last + 1];
        Arrays.setAll(ops, i -> new InsnNode(NOP));
        for (var site : Rc8KeyboardTutorial.sites(owner)) {
            ops[site.position()] = new MethodInsnNode(INVOKESTATIC, Rc8KeyboardDisplay.OWNER, "getName", Rc8KeyboardDisplay.DESC, false);
            ops[site.position()+1] = new VarInsnNode(ASTORE, site.local());
            for (var use : site.uses()) {
                ops[use.position()] = new VarInsnNode(ALOAD, site.local());
                ops[use.position()+1] = switch (use.kind()) {
                    case 'A' -> new InsnNode(AASTORE);
                    case 'B' -> new MethodInsnNode(INVOKEVIRTUAL, "java/lang/StringBuilder", "append", "(Ljava/lang/String;)Ljava/lang/StringBuilder;", false);
                    case 'V' -> new MethodInsnNode(INVOKESTATIC, "java/lang/String", "valueOf", "(Ljava/lang/Object;)Ljava/lang/String;", false);
                    case 'C' -> new MethodInsnNode(INVOKESPECIAL, owner + "$8", "<init>", "(L" + owner + ";Ljava/lang/String;)V", false);
                    default -> throw new AssertionError();
                };
            }
        }
        for (var op : ops) m.instructions.add(op);
        m.maxLocals = 32; m.maxStack = 8; n.methods.add(m); return n;
    }
}
