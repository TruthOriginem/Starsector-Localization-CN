import java.io.InputStream;
import java.lang.reflect.Proxy;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.zip.ZipFile;

import com.fs.starfarer.api.campaign.events.CampaignEventPlugin;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.util.Misc;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.Opcodes;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;

/** Run with: stock-core problem-reviewed candidate-reviewed. No game state is initialized. */
public class VerifyMissionMemoryControls implements Opcodes {
    private static final String OWNER = "com/fs/starfarer/api/impl/campaign/FleetInteractionDialogPluginImpl";
    private static final String DELEGATE = "com/fs/starfarer/api/impl/campaign/RuleBasedInteractionDialogPluginImpl";
    private static final String DESC = "(Lcom/fs/starfarer/api/campaign/events/CampaignEventPlugin;)V";
    private static final String SLICE = "MissionMemorySlice";

    private static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    private static byte[] extract(Path directory) throws Exception {
        Path jar = directory.resolve("starfarer.api.jar");
        try (ZipFile zip = new ZipFile(jar.toFile())) {
            var entry = zip.getEntry(OWNER + ".class");
            check(entry != null, "missing class in " + jar);
            try (InputStream in = zip.getInputStream(entry)) {
                ClassNode source = new ClassNode();
                new ClassReader(in).accept(source, 0);
                var matches = source.methods.stream().filter(m -> m.name.equals("setActiveMission")
                        && m.desc.equals(DESC)).toList();
                check(matches.size() == 1, "expected one setActiveMission in " + jar);
                MethodNode method = matches.get(0);
                int fields = 0, getters = 0;
                for (AbstractInsnNode n = method.instructions.getFirst(); n != null; ) {
                    AbstractInsnNode next = n.getNext();
                    if (n instanceof FieldInsnNode f) {
                        check(f.getOpcode() == GETFIELD && f.owner.equals(OWNER)
                                && f.name.equals("conversationDelegate")
                                && f.desc.equals("L" + DELEGATE + ";"), "unexpected field dependency");
                        f.owner = SLICE;
                        f.name = "memoryMap";
                        f.desc = "Ljava/util/Map;";
                        fields++;
                    } else if (n instanceof MethodInsnNode m && m.owner.equals(DELEGATE)) {
                        check(m.getOpcode() == INVOKEVIRTUAL && m.name.equals("getMemoryMap")
                                && m.desc.equals("()Ljava/util/Map;"), "unexpected delegate call");
                        method.instructions.remove(m);
                        getters++;
                    } else if (n instanceof MethodInsnNode m) {
                        check((m.owner.equals("java/util/Map") && (m.name.equals("put") || m.name.equals("remove")))
                                || (m.owner.equals("com/fs/starfarer/api/campaign/events/CampaignEventPlugin")
                                && m.name.equals("getMemory") && m.desc.equals("()Lcom/fs/starfarer/api/campaign/rules/MemoryAPI;")),
                                "unexpected method dependency: " + m.owner + "." + m.name);
                    }
                    n = next;
                }
                check(fields == 3 && getters == 3, "unexpected delegate access count: " + fields + "/" + getters);
                ClassWriter out = new ClassWriter(ClassWriter.COMPUTE_MAXS);
                out.visit(V17, ACC_PUBLIC, SLICE, null, "java/lang/Object", null);
                out.visitField(ACC_PUBLIC, "memoryMap", "Ljava/util/Map;", null, null).visitEnd();
                var init = out.visitMethod(ACC_PUBLIC, "<init>", "(Ljava/util/Map;)V", null, null);
                init.visitCode();
                init.visitVarInsn(ALOAD, 0);
                init.visitMethodInsn(INVOKESPECIAL, "java/lang/Object", "<init>", "()V", false);
                init.visitVarInsn(ALOAD, 0);
                init.visitVarInsn(ALOAD, 1);
                init.visitFieldInsn(PUTFIELD, SLICE, "memoryMap", "Ljava/util/Map;");
                init.visitInsn(RETURN);
                init.visitMaxs(0, 0);
                init.visitEnd();
                method.accept(out);
                out.visitEnd();
                return out.toByteArray();
            }
        }
    }

    private static final class SliceLoader extends ClassLoader {
        SliceLoader() { super(VerifyMissionMemoryControls.class.getClassLoader()); }
        Class<?> define(byte[] bytes) { return defineClass(null, bytes, 0, bytes.length); }
    }

    private static <T> T fixture(Class<T> type, Object result) {
        return type.cast(Proxy.newProxyInstance(type.getClassLoader(), new Class<?>[]{type}, (p, m, a) -> {
            if (type == CampaignEventPlugin.class && m.getName().equals("getMemory")) return result;
            throw new AssertionError("unexpected fixture call: " + m);
        }));
    }

    private static final class TrackedMap extends HashMap<String, MemoryAPI> {
        String lastOperation;
        String lastKey;
        int writes;
        @Override public MemoryAPI put(String key, MemoryAPI value) {
            lastOperation = "put"; lastKey = key; writes++;
            return super.put(key, value);
        }
        @Override public MemoryAPI remove(Object key) {
            lastOperation = "remove"; lastKey = (String) key; writes++;
            return super.remove(key);
        }
        void expect(String operation, String key, int count) {
            check(Objects.equals(lastOperation, operation) && Objects.equals(lastKey, key) && writes == count,
                    "unexpected map operation: " + lastOperation + " " + lastKey + " #" + writes);
        }
    }

    private static void run(String label, Path directory, boolean broken) throws Exception {
        Class<?> slice = new SliceLoader().define(extract(directory));
        var method = slice.getMethod("setActiveMission", CampaignEventPlugin.class);
        var memory = fixture(MemoryAPI.class, null);
        var other = fixture(MemoryAPI.class, null);
        var local = fixture(MemoryAPI.class, null);
        var map = new TrackedMap();
        map.put("local", local);
        map.put("sentinel", other);
        int base = map.writes;
        Object instance = slice.getConstructor(Map.class).newInstance(map);
        String key = broken ? "任务" : "mission";

        method.invoke(instance, fixture(CampaignEventPlugin.class, memory));
        map.expect("put", key, base + 1);
        check(map.get(key) == memory && map.get("local") == local && map.get("sentinel") == other && map.size() == 3,
                label + ": put changed unexpected entries");
        var token = new Misc.Token("$mission.test", Misc.TokenType.VARIABLE);
        var resolved = token.getVarNameAndMemory(map);
        check("mission".equals(token.varMemoryKey), label + ": token scope changed");
        check(resolved.memory == (broken ? local : memory), label + ": wrong resolved memory");
        check((broken ? "$mission.test" : "$test").equals(resolved.name), label + ": wrong resolved name");

        method.invoke(instance, fixture(CampaignEventPlugin.class, other));
        map.expect("put", key, base + 2);
        check(map.get(key) == other && map.size() == 3, label + ": replacement failed");
        check(token.getVarNameAndMemory(map).memory == (broken ? local : other), label + ": replacement scope failed");
        method.invoke(instance, new Object[]{null});
        map.expect("remove", key, base + 3);
        check(!map.containsKey(key) && map.get("local") == local && map.get("sentinel") == other && map.size() == 2,
                label + ": null mission failed to clear");
        check(token.getVarNameAndMemory(map).memory == local, label + ": clear did not resolve to local");

        method.invoke(instance, fixture(CampaignEventPlugin.class, memory));
        map.expect("put", key, base + 4);
        check(map.get(key) == memory, label + ": second put failed");
        method.invoke(instance, fixture(CampaignEventPlugin.class, null));
        map.expect("remove", key, base + 5);
        check(!map.containsKey(key) && map.get("local") == local && map.get("sentinel") == other && map.size() == 2,
                label + ": null mission memory failed to remove");
        check(token.getVarNameAndMemory(map).memory == local, label + ": remove did not resolve to local");
        System.out.println(label + ": put/replace/clear/remove OK; $mission.test -> "
                + (broken ? "local/$mission.test" : "mission/$test") + "; key=" + key);
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 3) throw new IllegalArgumentException("usage: stock-core problem-reviewed candidate-reviewed");
        run("stock", Path.of(args[0]), false);
        run("problem", Path.of(args[1]), true);
        run("candidate", Path.of(args[2]), false);
    }
}
