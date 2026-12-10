import java.awt.Color;
import java.io.*;
import java.nio.file.*;
import java.lang.reflect.Method;
import java.util.*;
import java.util.zip.ZipFile;
import org.objectweb.asm.*;
import org.objectweb.asm.tree.*;

/** Runs the unmodified formatting and range-matching logic, without creating game UI/GL. */
public class CodexHighlightProbe implements Opcodes {
    static final String PANEL = "com/fs/starfarer/codex2/CodexDetailPanel";
    static final String TOOLTIP = "com/fs/starfarer/ui/impl/StandardTooltipV2Expandable";
    static final String PARAMS = "(Ljava/lang/String;FLjava/awt/Color;Ljava/awt/Color;[Ljava/lang/String;)";
    static final String SIMPLE = "(Ljava/lang/String;Ljava/awt/Color;F)";
    static final String STR = "Ljava/lang/String;", COLOR = "Ljava/awt/Color;";
    static String label, renderer;
    static final class Loader extends ClassLoader {
        Class<?> install(String name, ClassWriter cw) { byte[] b = cw.toByteArray(); return defineClass(name.replace('/', '.'), b, 0, b.length); }
    }
    static ClassNode read(String zip, String name) throws IOException {
        try (var z = new ZipFile(zip); var in = z.getInputStream(Objects.requireNonNull(z.getEntry(name+".class"), name))) {
            var n = new ClassNode(); new ClassReader(in).accept(n, 0); return n;
        }
    }
    static MethodNode method(ClassNode n, String name, String desc) {
        var ms = n.methods.stream().filter(m -> m.name.equals(name) && m.desc.equals(desc)).toList();
        check(ms.size() == 1, n.name+"#"+name+desc); return ms.get(0);
    }
    static ClassWriter shell(String name) {
        var cw = new ClassWriter(0); cw.visit(V17, ACC_PUBLIC, name, null, "java/lang/Object", null); return cw;
    }
    static MethodVisitor start(ClassWriter cw, String name, String desc) {
        var mv = cw.visitMethod(ACC_PUBLIC, name, desc, null, null); mv.visitCode(); return mv;
    }
    static void finish(MethodVisitor mv, int stack, int locals) { mv.visitMaxs(stack, locals); mv.visitEnd(); }
    static MethodVisitor ctor(ClassWriter cw, String desc) {
        var m = start(cw, "<init>", desc); m.visitVarInsn(ALOAD, 0);
        m.visitMethodInsn(INVOKESPECIAL, "java/lang/Object", "<init>", "()V", false); return m;
    }
    static MethodVisitor construct(MethodVisitor m, String target) {
        m.visitTypeInsn(NEW, target); m.visitInsn(DUP); m.visitVarInsn(ALOAD, 1);
        m.visitMethodInsn(INVOKESPECIAL, target, "<init>", "("+STR+")V", false); return m;
    }
    static void field(ClassWriter cw, String name, String desc) { cw.visitField(ACC_PUBLIC, name, desc, null, null).visitEnd(); }
    static void check(boolean ok, String label) { if (!ok) throw new AssertionError(label); }
    static void installRenderer(Loader l, ClassNode input) {
        var body = method(input, "o00000", "(Z[Ljava/lang/String;)V");
        var cw = shell(renderer);
        var fs = new LinkedHashMap<String,String>(); int hooks = 0;
        for (var i : body.instructions) {
            if (i instanceof FieldInsnNode f) { check(f.owner.equals(renderer), f.owner); fs.put(f.name, f.desc); }
            if (i instanceof MethodInsnNode m && m.owner.equals("com/fs/graphics/util/GLListManager")) {
                check(m.getOpcode() == INVOKESTATIC && m.name.equals("invalidateList") &&
                      m.desc.equals("(Lcom/fs/graphics/util/GLListManager$GLListToken;)V"), "wrong GL hook");
                var prev = m.getPrevious(); check(prev instanceof FieldInsnNode f && f.owner.equals(renderer) && f.name.equals("if.super"), "GL token");
                // Discard receiver in place of loading its native GL-list token; leave the matching bytecode/frames intact.
                body.instructions.set(prev, new InsnNode(POP)); body.instructions.set(m, new InsnNode(NOP)); hooks++;
            }
        }
        check(hooks == 1 && fs.containsKey("õo0000") && Objects.equals(fs.get("if.new"), "[Z"), "renderer field shape");
        fs.remove("if.super");
        // RC9 permits dots in obfuscated field names with its verifier disabled. The
        // projection renames only those fields so a normal JVM can verify the bytecode.
        Map<String,String> names = Map.of("if.new", "highlightMask", "super.Object", "mockRangeOffset");
        for (var i : body.instructions) if (i instanceof FieldInsnNode f) f.name = names.getOrDefault(f.name,f.name);
        fs.forEach((n,d) -> field(cw,names.getOrDefault(n,n),d));
        var m = ctor(cw, "("+STR+")V"); m.visitVarInsn(ALOAD, 0); m.visitVarInsn(ALOAD, 1);
        m.visitFieldInsn(PUTFIELD, renderer, "õo0000", STR); m.visitInsn(RETURN); finish(m,2,2);
        m = start(cw, "Object", "("+COLOR+")V"); m.visitInsn(RETURN); finish(m,0,2);
        method(input, "o00000", "([Ljava/lang/String;)V").accept(cw); body.accept(cw);
        l.install(renderer, cw);
    }
    static Class<?> installTooltip(Loader l, MethodNode add) {
        String r = "L"+renderer+";", d = "L"+label+";";
        var cw = shell(label); field(cw, "renderer", r);
        var m = ctor(cw, "("+STR+")V"); m.visitVarInsn(ALOAD, 0); construct(m, renderer);
        m.visitFieldInsn(PUTFIELD, label, "renderer", r); m.visitInsn(RETURN); finish(m,4,2);
        m = start(cw,"getRenderer","()"+r); m.visitVarInsn(ALOAD,0); m.visitFieldInsn(GETFIELD,label,"renderer",r);
        m.visitInsn(ARETURN); finish(m,1,1); l.install(label,cw);
        cw = shell(TOOLTIP);
        m = ctor(cw, "()V"); m.visitInsn(RETURN); finish(m,1,1);
        m = start(cw,"addPara",SIMPLE+d); construct(m, label); m.visitInsn(ARETURN); finish(m,3,4);
        add.accept(cw); return l.install(TOOLTIP,cw);
    }
    static String readSite(ClassNode panel, int ordinal) {
        var m=method(panel,"showDetail","(Lcom/fs/starfarer/api/impl/codex/CodexEntryPlugin;Lcom/fs/starfarer/codex2/CodexDialog;)V");
        var i=Arrays.stream(m.instructions.toArray()).filter(n->n.getOpcode()>=0).toList().get(ordinal);
        check(i instanceof LdcInsnNode,"showDetail @"+ordinal); return (String)((LdcInsnNode)i).cst;
    }
    static void test(Object ui, Method add, String name, String format, String arg, int expectedStart) throws Exception {
        Object box = add.invoke(ui, format, 4f, Color.WHITE, Color.RED, new String[] {arg});
        Object r = box.getClass().getMethod("getRenderer").invoke(box);
        String text = (String) r.getClass().getField("õo0000").get(r);
        check(text.equals(String.format(format, arg)),"format output drift");
        var mask = (boolean[])r.getClass().getField("highlightMask").get(r);
        check(mask.length == text.length(), name+" text length");
        for(int j=0; j<mask.length; ++j) {
            boolean expected = expectedStart >= 0 && j>=expectedStart && j<expectedStart+arg.length();
            check(expected == mask[j], name+" mask at "+j+" for «"+text+"»");
        }
        System.out.println(name+" mask="+ (expectedStart<0?"none":expectedStart+":"+(expectedStart+arg.length()))+" text="+text);
    }
    public static void main(String[] args) throws Exception {
        check(args.length == 3, "baseline-obf.jar common.jar reviewed-obf.jar");
        var before = read(args[0], PANEL); var after = read(args[2], PANEL);
        var tooltip = read(args[0], TOOLTIP);
        var methods = tooltip.methods.stream().filter(m->m.name.equals("addPara") && m.desc.startsWith(PARAMS) && (m.access&ACC_BRIDGE)==0).toList();
        check(methods.size()==1, "addPara overload"); var source = methods.get(0);
        label = Type.getReturnType(source.desc).getInternalName();
        renderer=Arrays.stream(source.instructions.toArray()).filter(i->i instanceof MethodInsnNode m && m.owner.equals(label) && m.name.equals("getRenderer"))
            .map(i->Type.getReturnType(((MethodInsnNode)i).desc).getInternalName()).distinct().reduce((a,b)->{throw new AssertionError("two renderers");}).orElseThrow();
        var l = new Loader(); installRenderer(l,read(args[1],renderer));
        var tc=installTooltip(l,source); var ui=tc.getConstructor().newInstance();
        Method add=tc.getMethod("addPara",String.class,float.class,Color.class,Color.class,String[].class);
        String en=readSite(before,1193), zh=readSite(after,1193), fallback=readSite(after,1186);
        test(ui,add,"stock fallback",en,readSite(before,1186),"Type: ".length());
        test(ui,add,"candidate fallback",zh,fallback,"类型： ".length());
        test(ui,add,"no-space counterexample","类型：%s",fallback,-1);
        for (String value : List.of("Third-party 50% $raw", "自定义，子类 (A)", "Special", "特殊", "", "Type", "类型")) {
            test(ui,add,"stock external",en,value,value.isEmpty()?-1:value.equals("Type")?0:6);
            test(ui,add,"candidate external",zh,value,value.isEmpty()?-1:4);
        }
        test(ui,add,"stock full restoration",readSite(before,1527),readSite(before,1535),10);
        test(ui,add,"candidate full restoration",readSite(after,1527),readSite(after,1535),5);
        test(ui,add,"unchanged parts-based",readSite(after,1512),readSite(after,1520),10);
        test(ui,add,"old sentence, old highlight", "这是一个 D-插件，它代表船体已经遭受了永久性的损伤，只能在船坞内通过全面修复将其移除。", "d-mod",-1);
        test(ui,add,"old sentence, new highlight","这是一个 D-插件，它代表船体已经遭受了永久性的损伤，只能在船坞内通过全面修复将其移除。", "D-插件",-1);
        System.out.println("PASS: real RC9 addPara + renderer highlight masks (stub widget creation, color sink, GL invalidation)");
    }
}
