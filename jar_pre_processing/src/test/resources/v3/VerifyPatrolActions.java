import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import java.util.jar.JarFile;

import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassVisitor;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.MethodVisitor;
import org.objectweb.asm.Opcodes;

/** Executes the original getActionText bytecode from each supplied Jar with strict API proxies. */
public final class VerifyPatrolActions {
    private static final String OWNER = "com/fs/starfarer/api/impl/campaign/fleets/PatrolAssignmentAIV4";
    private static final String DESCRIPTOR = "(Lcom/fs/starfarer/api/campaign/CampaignFleetAPI;)Ljava/lang/String;";
    private static final String API = "com.fs.starfarer.api.campaign.";

    private record Case(String label, boolean pirate, String stage, String target, String english, String shadow) {}
    private interface Answer { Object call(Method method, Object[] args) throws Throwable; }

    private static final class ProbeLoader extends ClassLoader {
        ProbeLoader() { super(VerifyPatrolActions.class.getClassLoader()); }
        Class<?> define(byte[] bytes) { return defineClass("PatrolActionExtract", bytes, 0, bytes.length); }
    }

    private static Method extract(String path) throws Exception {
        byte[] bytes;
        try (JarFile jar = new JarFile(path)) {
            var entry = Objects.requireNonNull(jar.getJarEntry(OWNER + ".class"), "missing patrol class in " + path);
            try (var input = jar.getInputStream(entry)) { bytes = input.readAllBytes(); }
        }
        ClassWriter writer = new ClassWriter(0);
        writer.visit(Opcodes.V17, Opcodes.ACC_PUBLIC, "PatrolActionExtract", null, "java/lang/Object", null);
        int[] count = {0};
        new ClassReader(bytes).accept(new ClassVisitor(Opcodes.ASM9) {
            @Override public MethodVisitor visitMethod(int access, String name, String descriptor, String signature, String[] exceptions) {
                if (!name.equals("getActionText") || !descriptor.equals(DESCRIPTOR)) return null;
                if ((access & Opcodes.ACC_STATIC) != 0) throw new AssertionError("unexpected static source method");
                count[0]++;
                MethodVisitor out = writer.visitMethod(Opcodes.ACC_PUBLIC | Opcodes.ACC_STATIC, "run",
                        "(Ljava/lang/Object;Lcom/fs/starfarer/api/campaign/CampaignFleetAPI;)Ljava/lang/String;", null, exceptions);
                return new MethodVisitor(Opcodes.ASM9, out) {
                    @Override public void visitFieldInsn(int opcode, String owner, String name, String desc) {
                        if (owner.equals(OWNER)) throw new AssertionError("extracted method accesses original instance field: " + name);
                        super.visitFieldInsn(opcode, owner, name, desc);
                    }
                    @Override public void visitMethodInsn(int opcode, String owner, String name, String desc, boolean itf) {
                        if (owner.equals(OWNER)) throw new AssertionError("extracted method calls original class: " + name);
                        super.visitMethodInsn(opcode, owner, name, desc, itf);
                    }
                };
            }
        }, 0);
        if (count[0] != 1) throw new AssertionError("expected one getActionText in " + path + ", found " + count[0]);
        writer.visitEnd();
        return new ProbeLoader().define(writer.toByteArray()).getMethod("run", Object.class, type("CampaignFleetAPI"));
    }

    private static Class<?> type(String name) throws ClassNotFoundException { return Class.forName(API + name); }
    private static Object proxy(Class<?> type, Answer answer) {
        return Proxy.newProxyInstance(type.getClassLoader(), new Class<?>[]{type}, (object, method, args) -> {
            if (method.getDeclaringClass() == Object.class) {
                return switch (method.getName()) {
                    case "toString" -> "probe " + type.getSimpleName();
                    case "hashCode" -> System.identityHashCode(object);
                    case "equals" -> object == args[0];
                    default -> throw new AssertionError(method);
                };
            }
            return answer.call(method, args);
        });
    }
    private static AssertionError unexpected(Method method) { return new AssertionError("unexpected API call: " + method); }
    private static void equal(Object expected, Object actual, String message) {
        if (!Objects.equals(expected, actual)) throw new AssertionError(message + ": expected <" + expected + ">, got <" + actual + ">");
    }

    private static void verify(Method method, Case c, String expected, String jar) throws Throwable {
        List<String> tags = new ArrayList<>();
        int[] memoryCalls = {0};
        Object market = proxy(type("econ.MarketAPI"), (m, a) -> { throw unexpected(m); });
        Object spec = proxy(type("CustomEntitySpecAPI"), (m, a) -> switch (m.getName()) {
            case "getDefaultName" -> "Default";
            case "getNameInText" -> "display name";
            default -> throw unexpected(m);
        });
        boolean custom = c.target.startsWith("custom");
        Object target = c.target.equals("none") ? null : proxy(type(custom ? "CustomCampaignEntityAPI" : "SectorEntityToken"), (m, a) -> switch (m.getName()) {
            case "getName" -> custom ? (c.target.equals("custom-default") ? "Default" : "Renamed") : "Alpha";
            case "getCustomEntitySpec" -> spec;
            case "isSystemCenter" -> c.target.equals("center");
            case "isInHyperspace" -> c.target.equals("hyper");
            case "hasTag" -> {
                String tag = (String) a[0];
                if (!Set.of("objective", "jump_point").contains(tag)) throw new AssertionError("unexpected hasTag argument: " + tag);
                tags.add(tag);
                yield c.target.equals(tag);
            }
            case "getMarket" -> c.target.equals("market") ? market : null;
            default -> throw unexpected(m);
        });
        Object memory = proxy(type("rules.MemoryAPI"), (m, a) -> {
            if (!m.getName().equals("getBoolean")) throw unexpected(m);
            equal("$isPirate", a[0], "memory key");
            memoryCalls[0]++;
            return c.pirate;
        });
        Object assignment = proxy(type("ai.FleetAssignmentDataAPI"), (m, a) -> switch (m.getName()) {
            case "getActionText" -> c.stage;
            case "getTarget" -> target;
            default -> throw unexpected(m);
        });
        Object fleet = proxy(type("CampaignFleetAPI"), (m, a) -> switch (m.getName()) {
            case "getCurrentAssignment" -> c.target.equals("no-assignment") ? null : assignment;
            case "getMemoryWithoutUpdate" -> memory;
            default -> throw unexpected(m);
        });
        Object actual;
        try { actual = method.invoke(null, null, fleet); }
        catch (InvocationTargetException e) { throw e.getCause(); }
        equal(expected, actual, jar + " / " + c.label);
        equal(c.target.equals("no-assignment") ? 0 : 1, memoryCalls[0], jar + " / " + c.label + " memory calls");
        List<String> expectedTags = !Objects.equals(c.stage, "c") || target == null || c.target.equals("no-assignment")
                ? List.of() : c.target.equals("objective") ? List.of("objective") : List.of("objective", "jump_point");
        equal(expectedTags, tags, jar + " / " + c.label + " hasTag calls");
    }

    public static void main(String[] args) throws Throwable {
        if (args.length != 2) throw new IllegalArgumentException("usage: VerifyPatrolActions <english.jar> <shadow.jar>");
        Method english = extract(args[0]);
        Method shadow = extract(args[1]);
        List<Case> cases = new ArrayList<>();
        for (boolean pirate : new boolean[]{false, true}) {
            String kind = pirate ? "pirate" : "ordinary";
            add(cases, kind, pirate, "a", "normal", "preparing for patrol duty", "正准备巡逻执勤");
            add(cases, kind, pirate, "b", "normal", "traveling to Alpha", "正在前往 Alpha");
            for (String target : List.of("none", "center", "hyper")) add(cases, kind, pirate, "b", target, "traveling", "行动中");
            for (String target : List.of("objective", "jump_point")) add(cases, kind, pirate, "c", target, "guarding Alpha", "正在保护 Alpha");
            add(cases, kind, pirate, "c", "market", pirate ? "defending Alpha" : "patrolling around Alpha", pirate ? "正在保卫 Alpha" : "正在巡逻于 Alpha");
            add(cases, kind, pirate, "c", "normal", "patrolling", "正在巡逻");
            add(cases, kind, pirate, "c", "none", null, null);
            for (String target : List.of("normal", "hyper")) add(cases, kind, pirate, "d", target, "returning to Alpha", "正在返回 Alpha");
            for (String target : List.of("none", "center")) add(cases, kind, pirate, "d", target, null, null);
            add(cases, kind, pirate, "e", "normal", pirate ? "standing down" : "standing down from patrol duty", pirate ? "正在离开" : "巡逻结束，正在返回");
            add(cases, kind, pirate, "unknown", "normal", null, null);
            add(cases, kind, pirate, null, "normal", null, null);
            add(cases, kind, pirate, "d", "no-assignment", null, null);
            add(cases, kind, pirate, "b", "custom-default", "traveling to display name", "正在前往 display name");
            add(cases, kind, pirate, "b", "custom-renamed", "traveling to Renamed", "正在前往 Renamed");
        }
        for (Case c : cases) { verify(english, c, c.english, "english"); verify(shadow, c, c.shadow, "shadow"); }
        System.out.println("PASS: " + cases.size() + " scenarios per Jar; " + (cases.size() * 2) + " executions");
    }
    private static void add(List<Case> cases, String kind, boolean pirate, String stage, String target, String english, String shadow) {
        cases.add(new Case(kind + "/" + stage + "/" + target, pirate, stage, target, english, shadow));
    }
}
