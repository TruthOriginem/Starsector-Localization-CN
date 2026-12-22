package org.fossic.starsector.preprocessing.v3;

import java.awt.Color;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.Objects;
import java.util.zip.ZipFile;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.tree.*;
import static org.objectweb.asm.Opcodes.*;

/** Optional integration probe; expects an ordinary RC9 Jar and a display-patched RC9 Jar. */
public final class ModPickerStoryProbe {
    private static final String SELF = "org/fossic/starsector/preprocessing/v3/ModPickerStoryProbe";
    private static final String ENTRY = "com/fs/starfarer/coreui/refit/ModPickerDialogV3.class";
    private static final String TEXT = "Ljava/lang/String;";
    private static final String COLOR = "Ljava/awt/Color;";
    private static final String DISPLAY = "com/fs/starfarer/api/campaign/MessageDisplayAPI";
    public static final Color ENEMY_SENTINEL = new Color(23, 43, 61);
    private static List<Object> actual;

    public static void capture(String message, Color color) {
        if (actual != null) throw new AssertionError("display called twice");
        actual = List.of(message, color);
    }

    static ClassNode from(Path jar) throws Exception {
        try (var zip = new ZipFile(jar.toFile()); var in = zip.getInputStream(zip.getEntry(ENTRY))) {
            var c = new ClassNode();
            new ClassReader(in).accept(c, 0);
            return c;
        }
    }

    static List<AbstractInsnNode> ops(MethodNode m) {
        return Arrays.stream(m.instructions.toArray()).filter(x -> x.getOpcode() >= 0).toList();
    }

    static MethodNode target(ClassNode c) {
        return c.methods.stream().filter(m -> m.name.equals("tableRowSelected")
            && m.desc.equals("(Lcom/fs/starfarer/campaign/ui/UITable;Lcom/fs/starfarer/campaign/ui/new;Ljava/lang/Object;)V"))
            .findFirst().orElseThrow();
    }

    static byte[] canonical(ClassNode c) {
        var writer = new ClassWriter(0);
        c.accept(writer);
        return writer.toByteArray();
    }

    static void need(boolean check, Object msg) {
        if (!check) throw new AssertionError(msg);
    }

    static int anchor(MethodNode m, String prefix) {
        var os = ops(m);
        var indices = new ArrayList<Integer>();
        for (int i = 0; i < os.size(); i++) if (os.get(i) instanceof LdcInsnNode l && prefix.equals(l.cst)
            && i + 8 < os.size() && os.get(i + 8) instanceof MethodInsnNode call
            && call.owner.equals(DISPLAY) && call.name.equals("addMessage")) indices.add(i);
        need(indices.size() == 1, "message not unique");
        return indices.get(0);
    }

    static Class<?> branchProbe(MethodNode source, int prefix) throws Exception {
        var owner = new ClassNode();
        owner.name = "org/fossic/starsector/preprocessing/v3/ModPickerStoryExtract";
        owner.version = V17;
        owner.access = ACC_PUBLIC;
        owner.superName = "java/lang/Object";
        var m = new MethodNode(ACC_PUBLIC | ACC_STATIC, "attempt", "(IIII)Z", null, null);
        owner.methods.add(m);
        var code = ops(source);
        var pass = new LabelNode();
        var labels = new IdentityHashMap<LabelNode, LabelNode>();
        var locals = new IdentityHashMap<AbstractInsnNode, Integer>();
        locals.put(code.get(prefix - 12), 1);
        locals.put(code.get(prefix - 9), 2);
        locals.put(code.get(prefix - 7), 3);
        // Substitute the external character-points read and the CampaignEngine UI receiver.
        // Arithmetic, three branch opcodes and their join, and message/color producers are originals.
        m.instructions.add(new VarInsnNode(ILOAD, 0));
        for (var op : code.subList(prefix - 12, prefix - 5)) {
            if (op instanceof JumpInsnNode jump) {
                var terminal = (AbstractInsnNode) jump.label;
                while (terminal != null && terminal.getOpcode() < 0) terminal = terminal.getNext();
                need(terminal == code.get(prefix + 10), "branches must share the same continuation");
                labels.put(jump.label, pass);
            }
            var index = locals.get(op);
            m.instructions.add(index == null ? op.clone(labels) : new VarInsnNode(ILOAD, index));
        }
        for (var op : code.subList(prefix - 2, prefix + 7)) m.instructions.add(op.clone(labels));
        var color = (FieldInsnNode) code.get(prefix + 7);
        need(color.owner.equals("com/fs/starfarer/UIColors") && color.name.equals("TEXT_ENEMY") && color.desc.equals(COLOR), "wrong color field");
        m.instructions.add(new FieldInsnNode(GETSTATIC, SELF, "ENEMY_SENTINEL", COLOR));
        var sink = (MethodInsnNode) code.get(prefix + 8);
        need(sink.owner.equals(DISPLAY) && sink.name.equals("addMessage") && sink.desc.equals("(" + TEXT + COLOR + ")V"), "wrong sink");
        m.instructions.add(new MethodInsnNode(INVOKESTATIC, SELF, "capture", sink.desc, false));
        need(code.get(prefix + 9).getOpcode() == RETURN, "reject should return after one message");
        m.instructions.add(new InsnNode(ICONST_0));
        m.instructions.add(new InsnNode(IRETURN));
        m.instructions.add(pass);
        m.instructions.add(new InsnNode(ICONST_1));
        m.instructions.add(new InsnNode(IRETURN));
        var out = new ClassWriter(ClassWriter.COMPUTE_FRAMES | ClassWriter.COMPUTE_MAXS);
        owner.accept(out);
        var bytes = out.toByteArray();
        return java.lang.invoke.MethodHandles.lookup().defineHiddenClass(bytes, true).lookupClass();
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2) throw new IllegalArgumentException("usage: ordinary-obf.jar display-obf.jar");
        var before = from(Path.of(args[0]));
        var after = from(Path.of(args[1]));
        var bm = target(before);
        var am = target(after);
        int bn = anchor(bm, "No "), an = anchor(am, "没有");
        need(bn == an, "changed opcode count or order");
        var beforeCases = branchProbe(bm, bn).getMethod("attempt", int.class, int.class, int.class, int.class);
        var afterCases = branchProbe(am, an).getMethod("attempt", int.class, int.class, int.class, int.class);
        var beforeOps = ops(bm);
        var afterOps = ops(am);
        need(beforeOps.size() == afterOps.size(), "changed method size");
        ((LdcInsnNode) afterOps.get(an)).cst = ((LdcInsnNode) beforeOps.get(bn)).cst;
        ((LdcInsnNode) afterOps.get(an + 4)).cst = ((LdcInsnNode) beforeOps.get(bn + 4)).cst;
        am.instructions.set(afterOps.get(an + 2), beforeOps.get(bn + 2).clone(null));
        need(Arrays.equals(canonical(before), canonical(after)), "restoring the three expected nodes must reproduce the whole class");
        var settings = Class.forName("com.fs.starfarer.api.SettingsAPI");
        var global = Class.forName("com.fs.starfarer.api.Global");
        var fallback = java.lang.reflect.Proxy.newProxyInstance(settings.getClassLoader(), new Class<?>[]{settings},
            (p, m, a) -> {
                var type = m.getReturnType();
                if (type == boolean.class) return false;
                if (type == float.class) return 0f;
                if (type == int.class) return 0;
                if (type == Color.class) return new Color(17, 33, 60);
                throw new AssertionError("unexpected SettingsAPI call " + m);
            });
        global.getMethod("setSettings", settings).invoke(null, fallback);
        var misc = Class.forName("com.fs.starfarer.api.util.Misc");
        need(misc.getField("STORY").get(null).equals("story"), "global STORY changed");
        var expectedColor = ENEMY_SENTINEL;
        for (int[] scenario : new int[][]{{0, 0, 0, 0}, {3, 3, 0, 0}, {2, 3, 0, 0}, {1, 0, 0, 0}, {0, 0, 1, 0}, {0, 0, 0, 1}}) {
            var inputs = Arrays.stream(scenario).boxed().toArray();
            actual = null;
            boolean basePass = (boolean) beforeCases.invoke(null, inputs);
            var baseMessage = actual;
            actual = null;
            boolean nextPass = (boolean) afterCases.invoke(null, inputs);
            var expected = scenario[0] > scenario[1] || scenario[2] != 0 || scenario[3] != 0;
            need(basePass == expected && nextPass == expected, "branch mismatch: " + Arrays.toString(scenario));
            need(Objects.equals(baseMessage, expected ? null : List.of("No story points available", expectedColor)), baseMessage);
            need(Objects.equals(actual, expected ? null : List.of("没有故事点可用", expectedColor)), actual);
            System.out.printf("case %s continued=%s message=%s%n", Arrays.toString(scenario), nextPass, actual);
        }
        System.out.println("Real RC9 slice: control flow and original color retained; exactly three nodes changed; global STORY=story");
    }
}
