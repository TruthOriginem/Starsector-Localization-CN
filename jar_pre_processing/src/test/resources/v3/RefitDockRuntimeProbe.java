import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.util.Misc;
import java.awt.Color;
import java.lang.reflect.Proxy;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.zip.ZipFile;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.InsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import static org.objectweb.asm.Opcodes.*;

public final class RefitDockRuntimeProbe {
    private static final String OWNER = "com/fs/starfarer/coreui/refit/interface$2";
    private static final String MISC = "com/fs/starfarer/api/util/Misc";
    private static final List<Paragraph> paragraphs = new ArrayList<>();
    private record Paragraph(String text, float padding) {}

    static void check(boolean result, String detail) {
        if (!result) throw new AssertionError(detail);
    }

    public static Object addParagraph(Object ignored, String text, float padding) {
        paragraphs.add(new Paragraph(text, padding));
        return null;
    }

    static Class<?> isolate(Path jar) throws Exception {
        var source = new ClassNode();
        try (var zip = new ZipFile(jar.toFile()); var in = zip.getInputStream(zip.getEntry(OWNER + ".class"))) {
            new ClassReader(in).accept(source, ClassReader.SKIP_DEBUG | ClassReader.SKIP_FRAMES);
        }
        check(OWNER.equals(source.name), "stock method owner");
        var creator = source.methods.stream().filter(m -> m.name.equals("createImpl") && m.desc.equals("(Z)V")).toList();
        check(creator.size() == 1, "tooltip creator");
        var method = creator.get(0);
        var calls = Arrays.stream(method.instructions.toArray()).filter(n -> n instanceof MethodInsnNode)
                .map(n -> (MethodInsnNode) n).toList();
        check(calls.stream().map(c -> c.owner + "#" + c.name + c.desc).toList().equals(List.of(
                OWNER + "#setParaSmallInsignia()V", MISC + "#usePartsBasedDModRepairs()Z",
                OWNER + "#addPara(Ljava/lang/String;F)Lcom/fs/starfarer/ui/oO0o;",
                OWNER + "#addPara(Ljava/lang/String;F)Lcom/fs/starfarer/ui/oO0o;")), "unexpected calls in the UI slice");
        // Substitute only the typography setup and the two display sinks. The actual branch and its literal loads run intact.
        method.instructions.set(calls.get(0), new InsnNode(POP));
        for (var c : calls.subList(2, 4)) {
            method.instructions.set(c, new MethodInsnNode(INVOKESTATIC, "RefitDockRuntimeProbe", "addParagraph",
                    "(Ljava/lang/Object;Ljava/lang/String;F)Ljava/lang/Object;", false));
        }
        method.access = ACC_PUBLIC | ACC_STATIC;
        method.desc = "(Ljava/lang/Object;Z)V";
        var writer = new ClassWriter(ClassWriter.COMPUTE_FRAMES | ClassWriter.COMPUTE_MAXS);
        writer.visit(V17, ACC_PUBLIC | ACC_SUPER, "RefitDockSlice", null, "java/lang/Object", null);
        method.accept(writer);
        writer.visitEnd();
        var bytes = writer.toByteArray();
        return new ClassLoader(RefitDockRuntimeProbe.class.getClassLoader()) {
            Class<?> loadSlice() { return defineClass("RefitDockSlice", bytes, 0, bytes.length); }
        }.loadSlice();
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 2, "usage: RefitDockRuntimeProbe <before-obf.jar> <after-obf.jar>");
        Global.setSettings((SettingsAPI) Proxy.newProxyInstance(SettingsAPI.class.getClassLoader(),
                new Class<?>[]{SettingsAPI.class}, (p, m, a) -> switch (m.getName()) {
                    case "getBoolean" -> false;
                    case "getColor" -> Color.WHITE;
                    case "getInt" -> 0;
                    case "getFloat" -> 0f;
                    default -> throw new AssertionError(m);
                }));
        var before = List.of("Must be legally docked at a market to perform ship restoration.",
                "Must be legally docked at a market to repair d-mods.");
        var after = List.of("必须合法停靠在殖民地船坞，才能修复船体。", "必须合法停靠在殖民地船坞，才能修复 D-插件。");
        for (int build = 0; build < args.length; build++) {
            var run = isolate(Path.of(args[build])).getMethod("createImpl", Object.class, boolean.class);
            for (int branch = 0; branch < 2; branch++) {
                Misc.USE_DMOD_REPAIR_IN_EXTENDED_MODE_ONLY = branch == 0;
                check(Misc.usePartsBasedDModRepairs() == (branch == 1), "real Misc settings branch");
                for (boolean expanded : new boolean[] {false, true}) {
                    paragraphs.clear();
                    run.invoke(null, null, expanded);
                    var expected = new Paragraph((build == 0 ? before : after).get(branch), 3f);
                    check(paragraphs.equals(List.of(expected)), "wrong paragraph: " + paragraphs);
                    System.out.println(build + "\t" + branch + "\t" + expanded + "\t" + paragraphs.get(0));
                }
            }
        }
    }
}
