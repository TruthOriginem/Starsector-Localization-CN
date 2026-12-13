import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.jar.JarEntry;
import java.util.jar.JarFile;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.MethodVisitor;
import org.objectweb.asm.Opcodes;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TypeInsnNode;

/** Replays packaged simulator personality-description substitutions off screen. */
public final class VerifySimDescriptions implements Opcodes {
    private static final String OWNER = "com/fs/starfarer/api/impl/SimulatorPluginImpl";
    private static final String OPTION = "com/fs/starfarer/api/plugins/SimulatorPlugin$SimOptionData";
    private static final String METHOD_DESC = "(Lcom/fs/starfarer/api/plugins/SimulatorPlugin$SimCategoryData;)Ljava/util/List;";
    private static final String REPLACE_DESC = "(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;";
    private static final String OPTION_DESC = "(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;)V";
    private static final Map<String, Expected> EXPECTED = Map.of(
            "AGGRO_DEFAULT", new Expected("steady", "behavior_default"),
            "AGGRO_CAUTIOUS", new Expected("cautious", "behavior_cautious"),
            "AGGRO_STEADY", new Expected("steady", "behavior_steady"),
            "AGGRO_AGGRESSIVE", new Expected("aggressive", "behavior_aggressive"),
            "AGGRO_RECKLESS", new Expected("reckless", "behavior_reckelss"));

    private record Expected(String personality, String icon) {}
    private record Site(String field, String personality, String icon,
                        AbstractInsnNode pattern, AbstractInsnNode replacement,
                        MethodInsnNode replace) {}

    private static void check(boolean condition, String message) {
        if (!condition) throw new IllegalStateException(message);
    }

    private static AbstractInsnNode step(AbstractInsnNode node, boolean forward) {
        do {
            check(node != null, "unexpected end of bytecode");
            node = forward ? node.getNext() : node.getPrevious();
        } while (node != null && node.getOpcode() < 0);
        check(node != null, "unexpected end of bytecode");
        return node;
    }

    private static AbstractInsnNode previous(AbstractInsnNode node) {
        return step(node, false);
    }

    private static AbstractInsnNode next(AbstractInsnNode node) {
        return step(node, true);
    }

    private static String literal(AbstractInsnNode node) {
        check(node instanceof LdcInsnNode && ((LdcInsnNode) node).cst instanceof String,
                "expected string constant");
        return (String) ((LdcInsnNode) node).cst;
    }

    private static void requireCall(AbstractInsnNode node, int opcode, String owner,
                                    String name, String descriptor) {
        check(node instanceof MethodInsnNode, "expected call " + owner + "." + name);
        MethodInsnNode call = (MethodInsnNode) node;
        check(call.getOpcode() == opcode && call.owner.equals(owner)
                        && call.name.equals(name) && call.desc.equals(descriptor),
                "unexpected call signature " + call.owner + "." + call.name + call.desc);
    }

    private static List<String> parseCsvLine(String line) {
        List<String> fields = new ArrayList<>();
        StringBuilder field = new StringBuilder();
        boolean quoted = false;
        for (int i = 0; i < line.length(); i++) {
            char c = line.charAt(i);
            if (c == '"') {
                if (quoted && i + 1 < line.length() && line.charAt(i + 1) == '"') {
                    field.append(c);
                    i++;
                } else {
                    quoted = !quoted;
                }
            } else if (c == ',' && !quoted) {
                fields.add(field.toString());
                field.setLength(0);
            } else {
                field.append(c);
            }
        }
        check(!quoted, "multiline CSV is unsupported");
        fields.add(field.toString());
        return fields;
    }

    private static Map<String, String> descriptions(Path file) throws Exception {
        Map<String, String> result = new LinkedHashMap<>();
        List<String> lines = Files.readAllLines(file, StandardCharsets.UTF_8);
        check(!lines.isEmpty(), "empty CSV");
        List<String> header = parseCsvLine(lines.get(0));
        check(header.size() >= 3 && header.subList(0, 3).equals(List.of("id", "name", "desc")),
                "unexpected CSV header");
        for (int i = 1; i < lines.size(); i++) {
            List<String> fields = parseCsvLine(lines.get(i));
            check(fields.size() >= 3 && !fields.get(0).isEmpty(), "invalid CSV row " + (i + 1));
            check(result.putIfAbsent(fields.get(0), fields.get(2)) == null,
                    "duplicate CSV ID: " + fields.get(0));
        }
        return result;
    }

    private static MethodNode readMethod(Path jar) throws Exception {
        ClassNode cls = new ClassNode();
        try (JarFile file = new JarFile(jar.toFile())) {
            JarEntry entry = file.getJarEntry(OWNER + ".class");
            check(entry != null, "missing simulator class in " + jar);
            try (var input = file.getInputStream(entry)) {
                new ClassReader(input).accept(cls, 0);
            }
        }
        List<MethodNode> named = cls.methods.stream()
                .filter(method -> method.name.equals("getSimOptions")).toList();
        check(named.size() == 1 && named.get(0).desc.equals(METHOD_DESC),
                "missing, duplicate, or wrong getSimOptions signature");
        return named.get(0);
    }

    private static Site readSite(MethodInsnNode replace) {
        requireCall(replace, INVOKEVIRTUAL, "java/lang/String", "replaceAll", REPLACE_DESC);
        AbstractInsnNode replacement = previous(replace);
        AbstractInsnNode pattern = previous(replacement);
        AbstractInsnNode description = previous(pattern);
        requireCall(description, INVOKEINTERFACE, "com/fs/starfarer/api/characters/PersonalityAPI",
                "getDescription", "()Ljava/lang/String;");
        AbstractInsnNode lookup = previous(description);
        requireCall(lookup, INVOKEINTERFACE, "com/fs/starfarer/api/SettingsAPI", "getPersonaltySpec",
                "(Ljava/lang/String;)Lcom/fs/starfarer/api/characters/PersonalityAPI;");
        AbstractInsnNode personality = previous(lookup);
        AbstractInsnNode settings = previous(personality);
        requireCall(settings, INVOKESTATIC, "com/fs/starfarer/api/Global", "getSettings",
                "()Lcom/fs/starfarer/api/SettingsAPI;");
        AbstractInsnNode dup = previous(settings);
        AbstractInsnNode builder = previous(dup);
        check(dup.getOpcode() == DUP && builder instanceof TypeInsnNode
                        && builder.getOpcode() == NEW
                        && ((TypeInsnNode) builder).desc.equals("java/lang/StringBuilder"),
                "unexpected description construction");
        AbstractInsnNode title = previous(builder);
        literal(title);
        AbstractInsnNode fieldNode = previous(title);
        check(fieldNode instanceof FieldInsnNode, "missing option GETSTATIC");
        FieldInsnNode field = (FieldInsnNode) fieldNode;
        check(field.getOpcode() == GETSTATIC && field.owner.equals(OWNER)
                        && field.desc.equals("Ljava/lang/String;"), "wrong option GETSTATIC");
        AbstractInsnNode optionDup = previous(field);
        AbstractInsnNode optionNew = previous(optionDup);
        check(optionDup.getOpcode() == DUP && optionNew instanceof TypeInsnNode
                        && optionNew.getOpcode() == NEW && ((TypeInsnNode) optionNew).desc.equals(OPTION),
                "GETSTATIC is not constructor first argument");

        AbstractInsnNode cursor = next(replace);
        requireCall(cursor, INVOKESTATIC, "java/lang/String", "valueOf",
                "(Ljava/lang/Object;)Ljava/lang/String;");
        cursor = next(cursor);
        requireCall(cursor, INVOKESPECIAL, "java/lang/StringBuilder", "<init>",
                "(Ljava/lang/String;)V");
        cursor = next(cursor);
        check(cursor.getOpcode() == ALOAD, "missing suffix load");
        cursor = next(cursor);
        requireCall(cursor, INVOKEVIRTUAL, "java/lang/StringBuilder", "append",
                "(Ljava/lang/String;)Ljava/lang/StringBuilder;");
        cursor = next(cursor);
        requireCall(cursor, INVOKEVIRTUAL, "java/lang/StringBuilder", "toString", "()Ljava/lang/String;");
        cursor = next(cursor);
        String icon = literal(cursor);
        requireCall(next(cursor), INVOKESPECIAL, OPTION, "<init>", OPTION_DESC);
        return new Site(field.name, literal(personality), icon, pattern, replacement, replace);
    }

    private static Map<String, Site> sites(MethodNode method) {
        Map<String, Site> sites = new HashMap<>();
        for (AbstractInsnNode node = method.instructions.getFirst(); node != null; node = node.getNext()) {
            if (!(node instanceof MethodInsnNode call) || !call.owner.equals("java/lang/String")
                    || !call.name.equals("replaceAll")) continue;
            Site site = readSite(call);
            Expected expected = EXPECTED.get(site.field());
            check(expected != null && expected.personality().equals(site.personality())
                            && expected.icon().equals(site.icon()),
                    "unexpected field/personality/icon association: " + site);
            check(sites.putIfAbsent(site.field(), site) == null, "duplicate site: " + site.field());
        }
        check(sites.keySet().equals(EXPECTED.keySet()), "missing replacement sites: " + sites.keySet());
        return sites;
    }

    private static final class FragmentLoader extends ClassLoader {
        Class<?> define(byte[] bytes) {
            return defineClass(null, bytes, 0, bytes.length);
        }
    }

    private static Method executable(Site site) throws Exception {
        ClassWriter writer = new ClassWriter(ClassWriter.COMPUTE_MAXS);
        writer.visit(V17, ACC_PUBLIC, "SimFragment", null, "java/lang/Object", null);
        MethodVisitor method = writer.visitMethod(ACC_PUBLIC | ACC_STATIC, "apply",
                "(Ljava/lang/String;)Ljava/lang/String;", null, null);
        method.visitCode();
        method.visitVarInsn(ALOAD, 0);
        site.pattern().accept(method);
        site.replacement().accept(method);
        site.replace().accept(method);
        method.visitInsn(ARETURN);
        method.visitMaxs(0, 0);
        method.visitEnd();
        writer.visitEnd();
        return new FragmentLoader().define(writer.toByteArray()).getMethod("apply", String.class);
    }

    private static void verifySite(Site site, Map<String, String> inputs, boolean shadow) throws Exception {
        String pattern = literal(site.pattern());
        String replacement = literal(site.replacement());
        check(pattern.equals(shadow ? "这名军官" : "officer"), "unexpected pattern for " + site.field());
        check(replacement.equals(shadow ? "这个侵略性等级" : "aggression level"),
                "unexpected replacement for " + site.field());
        String input = inputs.get(site.personality());
        check(input != null && input.contains(pattern), "missing or incompatible CSV input: " + site.personality());
        Method fragment = executable(site);
        String actual = (String) fragment.invoke(null, input);
        check(actual.equals(input.replace(pattern, replacement)) && !actual.equals(input),
                "incorrect real-input result for " + site.field());
        String repeated = "before " + pattern + " / " + pattern + " after";
        check(fragment.invoke(null, repeated).equals(repeated.replace(pattern, replacement)),
                "repeated-match control failed");
        check(fragment.invoke(null, "__NO_MATCH_123__").equals("__NO_MATCH_123__"),
                "no-match control failed");
        System.out.printf("%s %s icon=%s pattern=[%s] replacement=[%s]%n  input=[%s]%n  output=[%s]%n",
                site.field(), site.personality(), site.icon(), pattern, replacement, input, actual);
    }

    private static void run(Path jar, Path csv, boolean shadow) throws Exception {
        Map<String, Site> extracted = sites(readMethod(jar));
        Map<String, String> inputs = descriptions(csv);
        System.out.println(shadow ? "Shadow:" : "English:");
        for (String field : EXPECTED.keySet().stream().sorted().toList()) {
            verifySite(extracted.get(field), inputs, shadow);
        }
        System.out.println("all five sites, repeated-match and no-match controls: PASS");
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 4, "expected English jar, shadow jar, English CSV, Chinese CSV");
        run(Path.of(args[0]), Path.of(args[2]), false);
        run(Path.of(args[1]), Path.of(args[3]), true);
    }
}
