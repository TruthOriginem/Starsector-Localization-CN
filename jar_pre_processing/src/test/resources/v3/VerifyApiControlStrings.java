import java.util.Arrays;
import java.util.List;
import java.util.zip.ZipFile;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.tree.*;
import static org.objectweb.asm.Opcodes.*;

/** Runs the three API helpers and the two casualty highlight paths, without loading the game. */
public class VerifyApiControlStrings extends ClassLoader {
    private static final String ROOT = "com/fs/starfarer/api/impl/campaign/";
    private static final String FLEET = "FleetInteractionDialogPluginImpl";
    private static final String STRING = "(Ljava/lang/String;)Ljava/lang/String;";
    private static final String APPROX = "(F)Ljava/lang/String;";
    private static final String COPY = "ControlSample";

    private static void require(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    private static MethodNode read(ZipFile jar, String owner, String name, String desc) throws Exception {
        var node = new ClassNode();
        try (var input = jar.getInputStream(jar.getEntry(ROOT + owner + ".class"))) {
            new ClassReader(input).accept(node, ClassReader.SKIP_DEBUG | ClassReader.SKIP_FRAMES);
        }
        require(node.name.equals(ROOT + owner), owner);
        var methods = node.methods.stream().filter(m -> m.name.equals(name) && m.desc.equals(desc)).toList();
        require(methods.size() == 1, name);
        return methods.get(0);
    }

    // Keep slot 0 for the unused receiver, with no dependency on the abstract game classes.
    private static void helper(ClassWriter writer, MethodNode m) {
        m.access = ACC_PUBLIC | ACC_STATIC;
        m.desc = "(Ljava/lang/Object;" + m.desc.substring(1);
        m.accept(writer);
    }

    private static void highlight(ClassWriter writer, MethodNode m) {
        var out = writer.visitMethod(ACC_PUBLIC | ACC_STATIC, "highlight", "(II)[Ljava/lang/String;", null, null);
        out.visitCode();
        out.visitVarInsn(ILOAD, 0);
        out.visitVarInsn(ISTORE, 8);
        out.visitVarInsn(ILOAD, 1);
        out.visitVarInsn(ISTORE, 9);
        out.visitInsn(ACONST_NULL);
        out.visitVarInsn(ASTORE, 0);
        var calls = Arrays.stream(m.instructions.toArray()).filter(n -> n instanceof MethodInsnNode c
                && c.owner.equals(ROOT + FLEET) && c.name.equals("getApproximate") && c.desc.equals(APPROX)).toList();
        require(calls.size() == 2, "missing casualty cases");
        var start = calls.get(0).getPrevious().getPrevious().getPrevious();
        require(start instanceof VarInsnNode v && v.getOpcode() == ALOAD && v.var == 0, "receiver");
        int forwarded = 0;
        for (var n = start; n != null; n = n.getNext()) {
            if (calls.contains(n)) {
                out.visitMethodInsn(INVOKESTATIC, COPY, "getApproximate", "(Ljava/lang/Object;F)Ljava/lang/String;", false);
                forwarded++;
            } else if (n instanceof FieldInsnNode f && f.name.equals("textPanel")) {
                // Drop the panel receiver and skip the color, leaving the real String[] construction.
                out.visitInsn(POP);
                n = n.getNext();
                require(n instanceof FieldInsnNode color && color.name.equals("HIGHLIGHT_COLOR"), "color");
            } else if (n instanceof MethodInsnNode c && c.name.equals("highlightInLastPara")) {
                require(forwarded == 2 && c.desc.equals("(Ljava/awt/Color;[Ljava/lang/String;)V"), "highlight");
                out.visitInsn(ARETURN);
                out.visitMaxs(0, 0);
                out.visitEnd();
                return;
            } else {
                n.accept(out);
            }
        }
        throw new AssertionError("highlight call missing");
    }

    private Class<?> extract(ZipFile jar) throws Exception {
        var writer = new ClassWriter(ClassWriter.COMPUTE_FRAMES);
        writer.visit(V17, ACC_PUBLIC, COPY, null, "java/lang/Object", null);
        helper(writer, read(jar, "missions/hub/BaseHubMission", "getWithoutArticle", STRING));
        helper(writer, read(jar, "intel/group/FleetGroupIntel", "getNameWithNoType", STRING));
        helper(writer, read(jar, FLEET, "getApproximate", APPROX));
        highlight(writer, read(jar, FLEET, "backFromEngagement", "(Lcom/fs/starfarer/api/combat/EngagementResultAPI;)V"));
        writer.visitEnd();
        byte[] bytes = writer.toByteArray();
        return defineClass(COPY, bytes, 0, bytes.length);
    }

    public static void main(String[] args) throws Exception {
        require(args.length == 2 && List.of("en", "shadow", "reviewed").contains(args[1]), "expected API Jar and mode");
        boolean en = args[1].equals("en");
        Class<?> sample;
        try (var jar = new ZipFile(args[0])) {
            sample = new VerifyApiControlStrings().extract(jar);
        }
        var article = sample.getMethod("getWithoutArticle", Object.class, String.class);
        var suffix = sample.getMethod("getNameWithNoType", Object.class, String.class);
        for (var pair : List.of(new String[]{"a base", "base", "a base"}, new String[]{"an apple", "apple", "an apple"},
                new String[]{"the station", "station", "the station"}, new String[]{" an apple", " an apple", "an apple"},
                new String[]{"theater", "theater", "theater"})) {
            require(pair[en ? 1 : 2].equals(article.invoke(null, null, pair[0])), "article: " + pair[0]);
        }
        for (var pair : List.of(new String[]{"Orion nebula", "Orion", "Orion nebula"},
                new String[]{"Alpha star system", "Alpha star", "Alpha star system"},
                new String[]{"甲 星系", "甲 星系", "甲"}, new String[]{"甲星系", "甲星系", "甲星系"},
                new String[]{"甲 星云", "甲 星云", "甲"}, new String[]{"甲 星系 星云", "甲 星系 星云", "甲"})) {
            require(pair[en ? 1 : 2].equals(suffix.invoke(null, null, pair[0])), "suffix: " + pair[0]);
        }
        require(suffix.invoke(null, null, null) == null, "system null");
        var highlight = sample.getMethod("highlight", int.class, int.class);
        String zero = args[1].equals("reviewed") ? "0" : "";
        for (int[] counts : List.of(new int[]{0, 7}, new int[]{7, 0}, new int[]{7, 9}, new int[]{10, 0})) {
            String[] actual = (String[]) highlight.invoke(null, counts[0], counts[1]);
            String[] expected = Arrays.stream(counts).mapToObj(i -> i == 0 ? zero : Integer.toString(i)).toArray(String[]::new);
            require(Arrays.equals(expected, actual), "highlight: " + Arrays.toString(actual));
        }
        System.out.println(args[1] + ": 12 name cases, 4 highlight pairs; zero highlight=[" + zero + "]");
    }
}
