import java.lang.reflect.*;
import java.util.*;
import java.util.jar.JarFile;
import org.objectweb.asm.*;
import org.objectweb.asm.tree.*;

/** Run with the tested API jar first on the classpath; argument: jar and en-en, zh-zh, or zh-en. */
public final class VerifyUsurpersFleetNames {
    private static final String API = "com.fs.starfarer.api.";
    private static final String CREATOR = "com/fs/starfarer/api/impl/campaign/missions/FleetCreatorMission";
    private static final String[] PEOPLE = {"Hyder", "Caden"};
    private static final String[] CLASSES = {"PersonalFleetOxanaHyder", "PersonalFleetHoracioCaden"};
    private static final String[] EN = {"Askonia System Defense Armada", "Lion's Guard Grand Armada"};
    private static final String[] ZH = {"Askonia 星系防御无敌舰队", "狮心卫队大无敌舰队"};
    private static final String FLAG = "$missionImportant";
    private static final String REASON = "$missionImportant_$sdtu_ref";

    private interface Answer { Object call(Method method, Object[] args) throws Throwable; }
    private static Class<?> type(String name) throws ClassNotFoundException { return Class.forName(API + name); }
    private static void eq(Object expected, Object actual, String context) {
        if (!Objects.equals(expected, actual)) throw new AssertionError(context + ": expected " + expected + ", got " + actual);
    }
    private static Object proxy(Class<?> type, Answer answer) {
        return Proxy.newProxyInstance(type.getClassLoader(), new Class<?>[] {type}, (p, m, a) -> {
            if (m.getDeclaringClass() == Object.class) return switch (m.getName()) {
                case "toString" -> "probe " + type.getSimpleName();
                case "hashCode" -> System.identityHashCode(p);
                case "equals" -> p == a[0];
                default -> throw new AssertionError(m);
            };
            return answer.call(m, a);
        });
    }

    /** Inspect the actual constant passed to the naming call and its following fleet creation. */
    private static String generatedName(String jarPath, String suffix) throws Exception {
        String path = "com/fs/starfarer/api/impl/campaign/fleets/" + suffix + ".class";
        ClassNode node = new ClassNode();
        try (JarFile jar = new JarFile(jarPath)) {
            var entry = Objects.requireNonNull(jar.getJarEntry(path), "missing " + path);
            try (var in = jar.getInputStream(entry)) { new ClassReader(in).accept(node, 0); }
        }
        List<String> names = new ArrayList<>();
        for (MethodNode method : node.methods) {
            if (!method.name.equals("spawnFleet") || !method.desc.equals("()Lcom/fs/starfarer/api/campaign/CampaignFleetAPI;")) continue;
            for (AbstractInsnNode insn : method.instructions) {
                if (!(insn instanceof MethodInsnNode call) || !call.owner.equals(CREATOR)
                        || !call.name.equals("triggerFleetSetName") || !call.desc.equals("(Ljava/lang/String;)V")) continue;
                AbstractInsnNode previous = insn.getPrevious();
                while (previous != null && previous.getOpcode() < 0) previous = previous.getPrevious();
                if (!(previous instanceof LdcInsnNode ldc) || !(ldc.cst instanceof String name))
                    throw new AssertionError(path + " naming argument is not a direct string constant");
                boolean create = false;
                for (AbstractInsnNode next = insn.getNext(); next != null; next = next.getNext()) {
                    if (next instanceof MethodInsnNode c && c.owner.equals(CREATOR)
                            && c.name.equals("createFleet") && c.desc.equals("()Lcom/fs/starfarer/api/campaign/CampaignFleetAPI;")) {
                        create = true; break;
                    }
                }
                if (!create) throw new AssertionError(path + " naming call has no subsequent createFleet");
                names.add(name);
            }
        }
        eq(1, names.size(), path + " naming calls");
        return names.get(0);
    }

    private static void scenario(Object mission, Field volturn, Method action, String who, boolean important,
                                 String name, boolean hit, boolean seeded) throws Throwable {
        Map<String, Object> values = new LinkedHashMap<>();
        if (seeded) { values.put(FLAG, true); values.put(REASON, true); }
        List<String> writes = new ArrayList<>();
        Object memory = proxy(type("campaign.rules.MemoryAPI"), (m, a) -> switch (m.getName()) {
            case "set" -> { writes.add("set " + a[0] + "=" + a[1]); values.put((String) a[0], a[1]); yield null; }
            case "addRequired" -> { writes.add("required " + a[0] + " " + a[1]); yield null; }
            case "unset" -> { writes.add("unset " + a[0]); values.remove(a[0]); yield null; }
            case "get" -> values.get(a[0]);
            case "contains" -> values.containsKey(a[0]);
            case "getBoolean" -> Boolean.TRUE.equals(values.get(a[0]));
            case "getKeys" -> new ArrayList<>(values.keySet());
            default -> throw new AssertionError("unexpected memory call " + m);
        });
        int[] accesses = {0};
        Object fleet = proxy(type("campaign.CampaignFleetAPI"), (m, a) -> switch (m.getName()) {
            case "getName" -> name;
            case "getMemoryWithoutUpdate" -> { accesses[0]++; yield memory; }
            default -> throw new AssertionError("unexpected fleet call " + m);
        });
        Object system = proxy(type("campaign.StarSystemAPI"), (m, a) -> {
            if (!m.getName().equals("getFleets")) throw new AssertionError(m);
            return List.of(fleet);
        });
        Object market = proxy(type("campaign.econ.MarketAPI"), (m, a) -> {
            if (!m.getName().equals("getStarSystem")) throw new AssertionError(m);
            return system;
        });
        volturn.set(mission, market);
        String label = who + (important ? "Important" : "Unimportant") + " name=" + name + " seeded=" + seeded;
        Object result;
        try { result = action.invoke(mission, "tryMake" + who + (important ? "Important" : "Unimportant"), null, null, null, null); }
        catch (InvocationTargetException e) { throw e.getCause(); }
        eq(true, result, label + " return");
        eq(hit ? 1 : 0, accesses[0], label + " memory access");
        List<String> expected = !hit ? List.of() : important
                ? List.of("set " + FLAG + "=true", "set " + REASON + "=true", "required " + FLAG + " " + REASON)
                : List.of("unset " + REASON);
        eq(expected, writes, label + " writes");
        eq(hit && important || seeded, values.containsKey(FLAG), label + " flag");
        eq(hit ? important : seeded, values.containsKey(REASON), label + " reason");
    }

    public static void main(String[] args) throws Throwable {
        if (args.length != 2 || !Set.of("en-en", "zh-zh", "zh-en").contains(args[1]))
            throw new IllegalArgumentException("usage: VerifyUsurpersFleetNames <api.jar> <en-en|zh-zh|zh-en>");
        String loaded = new java.io.File(type("impl.campaign.missions.askonia.TheUsurpers").getProtectionDomain().getCodeSource().getLocation().toURI()).getCanonicalPath();
        eq(new java.io.File(args[0]).getCanonicalPath(), loaded, "classpath API jar");
        boolean generatedZh = args[1].startsWith("zh");
        boolean lookupZh = args[1].endsWith("zh");
        Class<?> settings = type("SettingsAPI");
        type("Global").getMethod("setSettings", settings).invoke(null, proxy(settings, (m, a) -> {
            if (m.getName().equals("getFloat")) return 0f;
            if (m.getName().equals("getBoolean")) return false;
            if (m.getName().equals("getColor")) return null;
            if (m.getName().equals("getInt")) return 0;
            throw new AssertionError("unexpected settings call " + m);
        }));
        Class<?> missionType = type("impl.campaign.missions.askonia.TheUsurpers");
        Field unsafeField = Class.forName("sun.misc.Unsafe").getDeclaredField("theUnsafe");
        unsafeField.setAccessible(true);
        Object unsafe = unsafeField.get(null);
        Object mission = unsafe.getClass().getMethod("allocateInstance", Class.class).invoke(unsafe, missionType);
        Field volturn = missionType.getDeclaredField("volturn"); volturn.setAccessible(true);
        Method action = missionType.getDeclaredMethod("callAction", String.class, String.class,
                type("campaign.InteractionDialogAPI"), List.class, Map.class);
        action.setAccessible(true);
        int count = 0;
        for (int i = 0; i < PEOPLE.length; i++) {
            String generated = generatedName(args[0], CLASSES[i]);
            eq(generatedZh ? ZH[i] : EN[i], generated, PEOPLE[i] + " generated name");
            for (boolean important : new boolean[] {true, false}) {
                for (boolean seeded : new boolean[] {true, false}) {
                    for (String name : List.of(EN[i], ZH[i], EN[1-i], ZH[1-i], "unrelated fleet")) {
                        scenario(mission, volturn, action, PEOPLE[i], important, name,
                                name.equals(lookupZh ? ZH[i] : EN[i]), seeded);
                        count++;
                    }
                    scenario(mission, volturn, action, PEOPLE[i], important, generated,
                            generated.equals(lookupZh ? ZH[i] : EN[i]), seeded);
                    count++;
                }
            }
            System.out.println(PEOPLE[i] + " generated=" + generated + " lookup=" + (lookupZh ? ZH[i] : EN[i])
                    + " match=" + generated.equals(lookupZh ? ZH[i] : EN[i]));
        }
        System.out.println("PASS " + args[1] + " scenarios=" + count);
    }
}
