import java.io.InputStream;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Random;
import java.util.Set;
import java.util.jar.JarEntry;
import java.util.jar.JarFile;

import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassVisitor;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.FieldVisitor;
import org.objectweb.asm.MethodVisitor;
import org.objectweb.asm.Opcodes;
import org.objectweb.asm.Type;
import org.objectweb.asm.commons.MethodRemapper;
import org.objectweb.asm.commons.Remapper;
import org.objectweb.asm.commons.SimpleRemapper;

/** Executes packaged pool initialization and selection bytecode with a recording picker. */
public final class VerifyVipPools {
    private static final String OWNER =
            "com/fs/starfarer/api/impl/campaign/missions/academy/GADeliverVIP";
    private static final String DATA = OWNER + "$FactionData";
    private static final String PICKER = "com/fs/starfarer/api/util/WeightedRandomPicker";
    private static final String SELECT_DESCRIPTOR = "(Ljava/lang/String;)Ljava/lang/String;";
    private static final String UNKNOWN_FACTION = "__vip_probe_missing_faction__";
    private static final Map<String, List<Integer>> POOL_LENGTHS = Map.of(
            "hegemony", List.of(1, 7),
            "luddic_church", List.of(4, 12),
            "persean", List.of(1, 7),
            "pirates", List.of(2, 6),
            "tritachyon", List.of(1, 5));

    public static final class Data {
        public String[] subjects;
        public String[] events;

        public Data() {}
    }

    public static final class Picker {
        private static List<Object> values;
        private static List<Float> weights;
        private static int selected;

        public Picker(Random random) {
            values = new ArrayList<>();
            weights = new ArrayList<>();
        }

        public void add(Object value, float weight) {
            values.add(value);
            weights.add(weight);
        }

        public float getTotal() {
            float sum = 0;
            for (float weight : weights) {
                sum += weight;
            }
            return sum;
        }

        public Object pick() {
            return values.get(selected);
        }
    }

    private static final class Loader extends ClassLoader {
        Class<?> define(byte[] bytes) {
            return defineClass("VipExtract", bytes, 0, bytes.length);
        }
    }

    private record Pools(Data common, Map<String, Data> factions, float factor) {}

    private static Class<?> extract(String path) throws Exception {
        byte[] bytes;
        try (JarFile jar = new JarFile(path)) {
            JarEntry entry = Objects.requireNonNull(jar.getJarEntry(OWNER + ".class"), path);
            try (InputStream input = jar.getInputStream(entry)) {
                bytes = input.readAllBytes();
            }
        }

        ClassWriter out = new ClassWriter(0);
        out.visit(Opcodes.V17, Opcodes.ACC_PUBLIC, "VipExtract", null, "java/lang/Object", null);
        out.visitField(Opcodes.ACC_PUBLIC, "genRandom", "Ljava/util/Random;", null, null).visitEnd();
        MethodVisitor ctor = out.visitMethod(Opcodes.ACC_PUBLIC, "<init>", "()V", null, null);
        ctor.visitCode();
        ctor.visitVarInsn(Opcodes.ALOAD, 0);
        ctor.visitMethodInsn(Opcodes.INVOKESPECIAL, "java/lang/Object", "<init>", "()V", false);
        ctor.visitInsn(Opcodes.RETURN);
        ctor.visitMaxs(1, 1);
        ctor.visitEnd();

        Map<String, String> names = Map.of(
                OWNER, "VipExtract",
                DATA, Type.getInternalName(Data.class),
                PICKER, Type.getInternalName(Picker.class));
        Remapper remap = new SimpleRemapper(names);
        int[] found = new int[3];
        new ClassReader(bytes).accept(new ClassVisitor(Opcodes.ASM9) {
            @Override
            public FieldVisitor visitField(int access, String name, String desc, String sig, Object value) {
                if ((access & Opcodes.ACC_STATIC) == 0) {
                    return null;
                }
                return out.visitField(Opcodes.ACC_PUBLIC | Opcodes.ACC_STATIC,
                        name, remap.mapDesc(desc), null, value);
            }

            @Override
            public MethodVisitor visitMethod(int access, String name, String desc,
                    String signature, String[] exceptions) {
                int index = -1;
                if (name.equals("<clinit>") && desc.equals("()V")) {
                    index = 0;
                } else if (name.equals("pickSubject") && desc.equals(SELECT_DESCRIPTOR)) {
                    index = 1;
                } else if (name.equals("pickEvent") && desc.equals(SELECT_DESCRIPTOR)) {
                    index = 2;
                }
                if (index < 0) {
                    return null;
                }
                found[index]++;
                int newAccess = index == 0 ? Opcodes.ACC_STATIC : Opcodes.ACC_PUBLIC;
                MethodVisitor target = out.visitMethod(newAccess, name, desc, null, null);
                return new MethodRemapper(target, remap);
            }
        }, 0);
        check(Arrays.equals(found, new int[] {1, 1, 1}),
                "missing or duplicate target methods: " + Arrays.toString(found));
        out.visitEnd();
        return new Loader().define(out.toByteArray());
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static void checkPool(String[] pool, int expectedLength, String label) {
        check(pool != null, label + " is null");
        check(pool.length == expectedLength, label + " length: " + pool.length);
        for (int i = 0; i < pool.length; i++) {
            check(pool[i] != null && !pool[i].isBlank(), label + " empty slot " + i);
        }
    }

    private static Pools readPools(Class<?> type, String label) throws Exception {
        Data common = (Data) type.getField("ALL_FACTIONS").get(null);
        @SuppressWarnings("unchecked")
        Map<String, Data> factions = (Map<String, Data>) type.getField("FACTION_DATA").get(null);
        float factor = type.getField("SPECIFIC_FACTION_SUBJECT_EVENT_LIKELIHOOD").getFloat(null);
        check(common != null, label + " common data is null");
        check(factions != null, label + " faction map is null");
        check(factions.keySet().equals(POOL_LENGTHS.keySet()), label + " faction keys: " + factions.keySet());
        check(Float.floatToIntBits(factor) == Float.floatToIntBits(2f), label + " factor: " + factor);
        checkPool(common.subjects, 6, label + " common subjects");
        checkPool(common.events, 7, label + " common events");
        for (String faction : POOL_LENGTHS.keySet()) {
            Data data = factions.get(faction);
            check(data != null, label + " null data for " + faction);
            List<Integer> lengths = POOL_LENGTHS.get(faction);
            checkPool(data.subjects, lengths.get(0), label + " " + faction + " subjects");
            checkPool(data.events, lengths.get(1), label + " " + faction + " events");
        }
        return new Pools(common, factions, factor);
    }

    private static void comparePool(String[] english, String[] shadow, String label) {
        check(english.length == shadow.length, label + " length mismatch");
        for (int i = 0; i < english.length; i++) {
            check(!english[i].equals(shadow[i]), label + " identical slot " + i);
        }
    }

    private static void comparePools(Pools english, Pools shadow) {
        comparePool(english.common.subjects, shadow.common.subjects, "common subjects");
        comparePool(english.common.events, shadow.common.events, "common events");
        for (String faction : POOL_LENGTHS.keySet()) {
            Data e = english.factions.get(faction);
            Data s = shadow.factions.get(faction);
            comparePool(e.subjects, s.subjects, faction + " subjects");
            comparePool(e.events, s.events, faction + " events");
        }
    }

    private static int verify(Class<?> type, Pools pools, String label) throws Exception {
        Object instance = type.getConstructor().newInstance();
        int cases = 0;
        for (String methodName : List.of("pickSubject", "pickEvent")) {
            Method method = type.getMethod(methodName, String.class);
            boolean subjects = methodName.equals("pickSubject");
            String[] shared = subjects ? pools.common.subjects : pools.common.events;
            Map<String, Data> factionCases = new LinkedHashMap<>(pools.factions);
            check(!factionCases.containsKey(UNKNOWN_FACTION), "negative faction collision");
            factionCases.put(UNKNOWN_FACTION, null);
            for (Map.Entry<String, Data> entry : factionCases.entrySet()) {
                Data data = entry.getValue();
                String[] specific = new String[0];
                if (data != null) {
                    specific = subjects ? data.subjects : data.events;
                }
                List<String> expected = new ArrayList<>(Arrays.asList(shared));
                expected.addAll(Arrays.asList(specific));
                float weight = Math.max(1f, specific.length) / Math.max(1f, shared.length) * pools.factor;
                for (int slot = 0; slot < expected.size(); slot++) {
                    Picker.selected = slot;
                    Object result = method.invoke(instance, entry.getKey());
                    String context = label + " " + methodName + " " + entry.getKey();
                    check(Picker.values.equals(expected), context + " input order");
                    check(Picker.weights.size() == expected.size(), context + " weight count");
                    for (int i = 0; i < expected.size(); i++) {
                        float expectedWeight = i < shared.length ? 1f : weight;
                        check(Float.floatToIntBits(Picker.weights.get(i)) == Float.floatToIntBits(expectedWeight),
                                context + " weight at slot " + i);
                    }
                    check(Objects.equals(result, expected.get(slot)), context + " selected slot " + slot);
                    cases++;
                }
                System.out.printf("%s %s faction=%s shared=%d specific=%d%n",
                        label, methodName, entry.getKey(), shared.length, specific.length);
            }
        }
        check(cases == 124, label + " selection count: " + cases);
        return cases;
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException("expected English and shadow jar paths");
        }
        Class<?> englishType = extract(args[0]);
        Class<?> shadowType = extract(args[1]);
        Pools english = readPools(englishType, "English");
        Pools shadow = readPools(shadowType, "shadow");
        comparePools(english, shadow);
        int englishCases = verify(englishType, english, "English");
        int shadowCases = verify(shadowType, shadow, "shadow");
        System.out.printf("PASS English selections=%d shadow selections=%d; 12 pools differ slot by slot%n",
                englishCases, shadowCases);
    }
}
