package org.fossic.starsector.preprocessing;

import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Base64;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.zip.ZipFile;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.Opcodes;
import org.objectweb.asm.Type;
import org.objectweb.asm.commons.Remapper;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.InvokeDynamicInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.analysis.AnalyzerException;

/** Collects read-only evidence for every string LDC in the mapped methods. */
public final class TargetSiteEvidence {
    private TargetSiteEvidence() {}

    private record Method(String owner, String name, String desc, String targetOwner, String targetName) {}
    private static final String STRING = "Ljava/lang/String;";
    private record Mappings(List<Method> methods, Remapper remapper, Map<String, Map<String, String>> fields) {}

    public static void main(String[] args) throws Exception {
        if (args.length != 3 && args.length != 4) {
            throw new IllegalArgumentException("Usage: TargetSiteEvidence <patched.jar> <mapping.tiny> <new-output.tsv> [sibling-api.jar]");
        }
        Path output = Path.of(args[2]).toAbsolutePath();
        if (Files.exists(output, LinkOption.NOFOLLOW_LINKS)) {
            throw new IllegalArgumentException("Output already exists: " + output);
        }
        Mappings mappings = readMappings(Path.of(args[1]));
        boolean factionPicker = args.length == 4;
        if (factionPicker) verifySiblingPicker(Path.of(args[0]), Path.of(args[3]));
        Path stage = Files.createTempFile(output.getParent(), ".site-evidence-", ".tmp");
        try {
            try (var jar = new ZipFile(args[0]);
                    var writer = Files.newBufferedWriter(stage, StandardCharsets.UTF_8)) {
                emitJar(jar, writer, mappings, factionPicker);
            }
            Files.move(stage, output);
        } finally {
            Files.deleteIfExists(stage);
        }
    }

    /** The RC8 subset admits only String fields with provisional intermediary names. */
    private static Mappings readMappings(Path tiny) throws IOException {
        List<String> lines = Files.readAllLines(tiny, StandardCharsets.UTF_8);
        if (lines.isEmpty() || !lines.get(0).equals("tiny\t2\t0\tobf\tintermediary")) {
            throw new IllegalArgumentException("Expected Tiny v2 obf -> intermediary");
        }
        Map<String, String> classes = new HashMap<>();
        Set<String> targetClasses = new HashSet<>();
        Set<String> sourceMethods = new HashSet<>();
        Map<String, Map<String, String>> byOwner = new HashMap<>();
        Set<String> targetFields = new HashSet<>();
        List<Method> methods = new ArrayList<>();
        String owner = null;
        String target = null;
        for (int i = 1; i < lines.size(); i++) {
            String[] fields = lines.get(i).split("\t", -1);
            if (fields.length == 3 && fields[0].equals("c")) {
                if (fields[1].isEmpty() || fields[2].isEmpty()
                        || classes.putIfAbsent(fields[1], fields[2]) != null || !targetClasses.add(fields[2])) {
                    throw new IllegalArgumentException("Invalid or duplicate class on line " + (i + 1));
                }
                owner = fields[1];
                target = fields[2];
            } else if (fields.length == 5 && fields[0].isEmpty() && fields[1].equals("f")) {
                if (owner == null || !fields[2].equals(STRING) || fields[3].isEmpty()
                        || !fields[4].matches("field_[0-9]{6}") || fields[4].equals("field_000000")
                        || !targetFields.add(fields[4])
                        || byOwner.computeIfAbsent(owner, k -> new HashMap<>())
                                .putIfAbsent(fields[3], fields[4]) != null) {
                    throw new IllegalArgumentException("Invalid or duplicate field on line " + (i + 1));
                }
            } else if (fields.length == 5 && fields[0].isEmpty() && fields[1].equals("m")) {
                if (owner == null || fields[2].isEmpty() || fields[3].isEmpty() || fields[4].isEmpty()
                        || !sourceMethods.add(owner + "\t" + fields[3] + "\t" + fields[2])) {
                    throw new IllegalArgumentException("Invalid or duplicate method on line " + (i + 1));
                }
                methods.add(new Method(owner, fields[3], fields[2], target, fields[4]));
            } else {
                throw new IllegalArgumentException("Unsupported Tiny record on line " + (i + 1));
            }
        }
        if (methods.isEmpty()) {
            throw new IllegalArgumentException("Tiny contains no methods");
        }
        Remapper remapper = new Remapper() {
            @Override public String map(String name) {
                return classes.getOrDefault(name, name);
            }
        };
        Set<String> targetMethods = new HashSet<>();
        for (Method method : methods) {
            String key = method.targetOwner + "\t" + method.targetName + "\t"
                    + remapper.mapMethodDesc(method.desc);
            if (!targetMethods.add(key)) {
                throw new IllegalArgumentException("Duplicate intermediary method: " + key);
            }
        }
        return new Mappings(methods, remapper, byOwner);
    }

    // Only the picker implementation comes from the API. No API mappings or translation keys cross over.
    private static void verifySiblingPicker(Path target, Path api) throws IOException {
        Path source = target.toRealPath();
        Path dependency = api.toRealPath();
        if (!source.getFileName().toString().equals("starfarer_obf.jar")
                || !dependency.equals(source.resolveSibling("starfarer.api.jar"))
                || Files.isSameFile(source, dependency)) {
            throw new IllegalArgumentException("Expected obfuscated Jar and its sibling starfarer.api.jar");
        }
        try (var jar = new ZipFile(dependency.toFile())) {
            if (!uniqueEntries(jar).contains(BasePostfixWitness.PICKER + ".class")) {
                throw new IllegalArgumentException("Missing API picker");
            }
            if (!BasePostfixWitness.appendsInOrder(readClass(jar, BasePostfixWitness.PICKER))) {
                throw new IllegalArgumentException("Unsupported API picker append contract");
            }
        }
    }

    private static Set<String> uniqueEntries(ZipFile jar) {
        Set<String> entries = new HashSet<>();
        var allEntries = jar.entries();
        while (allEntries.hasMoreElements()) {
            if (!entries.add(allEntries.nextElement().getName())) {
                throw new IllegalArgumentException("Duplicate Jar entry");
            }
        }
        return entries;
    }

    private static void emitJar(ZipFile jar, BufferedWriter writer, Mappings mappings, boolean factionPicker)
            throws IOException, AnalyzerException {
        Set<String> entries = uniqueEntries(jar);
        if (factionPicker && entries.contains(BasePostfixWitness.PICKER + ".class")) {
            throw new IllegalArgumentException("Ambiguous picker in both Jars");
        }
        String currentOwner = null;
        ClassNode currentClass = null;
        Set<String> stages = null;
        Map<Integer, String> tutorial = Map.of();
        Boolean pickerAppends = null;
        // Validate even records on classes without a mapped method. Never infer a field by its value.
        for (var entry : mappings.fields.entrySet()) {
            var node = readClass(jar, entry.getKey());
            for (var name : entry.getValue().keySet()) {
                var matches = node.fields.stream().filter(f -> f.name.equals(name) && f.desc.equals(STRING)).toList();
                if (matches.size() != 1 || (matches.get(0).access & Opcodes.ACC_STATIC) == 0) {
                    throw new IllegalArgumentException("Missing or ambiguous static String: " + node.name + "." + name);
                }
            }
        }
        for (Method mapping : mappings.methods) {
            if (!mapping.owner.equals(currentOwner)) {
                currentOwner = mapping.owner;
                currentClass = readClass(jar, currentOwner);
                stages = null;
                tutorial = TutorialStageWitness.OWNER.equals(currentOwner)
                        && entries.contains(TutorialStageWitness.ENUM + ".class")
                        ? TutorialSwitchTable.collect(currentClass, StageEnumNames.collect(readClass(jar, TutorialStageWitness.ENUM)))
                        : Map.of();
            }
            var matches = currentClass.methods.stream()
                    .filter(method -> method.name.equals(mapping.name) && method.desc.equals(mapping.desc)).toList();
            if (matches.size() != 1) {
                throw new IllegalArgumentException("Missing or ambiguous method: " + mapping);
            }
            MethodNode method = matches.get(0);
            if (stages == null && StageBranchWitness.supports(currentOwner, method)) {
                String stage = currentOwner + "$Stage";
                stages = entries.contains(stage + ".class") ? StageEnumNames.collect(readClass(jar, stage)) : Set.of();
            }
            boolean faction = BasePostfixWitness.FACTION.equals(currentOwner);
            if (!faction && pickerAppends == null && BasePostfixWitness.supports(currentOwner, method)) {
                pickerAppends = entries.contains(BasePostfixWitness.PICKER + ".class")
                        && BasePostfixWitness.appendsInOrder(readClass(jar, BasePostfixWitness.PICKER));
            }
            boolean monthly = MonthlyReportWitness.supports(currentOwner, method)
                    && entries.contains(MonthlyReportWitness.REPORT + ".class")
                    && MonthlyReportWitness.hasNodeIds(readClass(jar, MonthlyReportWitness.REPORT));
            emitMethod(writer, mapping, currentClass, method, mappings.remapper, monthly,
                    faction ? factionPicker : Boolean.TRUE.equals(pickerAppends),
                    mappings.fields.getOrDefault(currentOwner, Map.of()), stages == null ? Set.of() : stages, tutorial);
        }
    }

    private static ClassNode readClass(ZipFile jar, String owner) throws IOException {
        var entry = jar.getEntry(owner + ".class");
        if (entry == null) {
            throw new IllegalArgumentException("Missing class: " + owner);
        }
        var node = new ClassNode();
        try (var in = jar.getInputStream(entry)) {
            new ClassReader(in).accept(node, ClassReader.SKIP_DEBUG | ClassReader.SKIP_FRAMES);
        }
        if (!node.name.equals(owner)) {
            throw new IllegalArgumentException("Class name mismatch: " + owner);
        }
        return node;
    }

    private static void emitMethod(BufferedWriter writer, Method mapping, ClassNode owner,
            MethodNode method, Remapper remapper, boolean monthly, boolean pickerAppends, Map<String, String> fields,
            Set<String> stages, Map<Integer, String> tutorial)
            throws IOException, AnalyzerException {
        List<AbstractInsnNode> real = new ArrayList<>();
        Set<Integer> sites = new LinkedHashSet<>();
        for (var insn : method.instructions) {
            if (insn.getOpcode() >= 0) {
                if (insn instanceof LdcInsnNode ldc && ldc.cst instanceof String) {
                    sites.add(real.size());
                }
                real.add(insn);
            }
        }
        if (sites.isEmpty()) {
            return;
        }
        var evidence = LiteralUseEvidence.analyze(mapping.owner, method, sites);
        var constants = EnumSiteWitness.collect(owner, method, real, evidence);
        var arguments = ArgumentWitness.collect(real, evidence);
        var branches = TokenBranchWitness.collect(method, real, evidence, arguments);
        var options = StaticOptionWitness.collect(owner.name, method, real, evidence, fields);
        Map<Integer, String> roles;
        String roleKey;
        if (pickerAppends && BasePostfixWitness.supports(owner.name, method)) {
            roles = BasePostfixWitness.collect(owner.name, method, real, evidence);
            roleKey = BasePostfixWitness.FACTION.equals(owner.name) ? "factionPostfix" : "basePostfix";
        } else if (AbilityCostWitness.supports(owner.name, method)) {
            roles = AbilityCostWitness.collect(owner.name, method, real, evidence);
            roleKey = "sentencePart";
        } else if (DeliveryTextWitness.supports(owner.name, method)) {
            roles = DeliveryTextWitness.collect(owner.name, method, real, evidence);
            roleKey = "sentencePart";
        } else if (monthly) {
            roles = MonthlyReportWitness.collect(owner.name, method, real, evidence);
            roleKey = "monthlyReport";
        } else if (SlipsurgeTableWitness.supports(owner.name, method)) {
            roles = SlipsurgeTableWitness.collect(owner.name, method, real, evidence);
            roleKey = "slipsurgeCell";
        } else if (AcademyDepartmentWitness.supports(owner.name, method)) {
            roles = AcademyDepartmentWitness.collect(owner.name, method, real, evidence);
            roleKey = "departmentTags";
        } else if (SimulatorTextWitness.supports(owner.name, method)) {
            roles = SimulatorTextWitness.collect(owner.name, method, real, evidence, fields);
            roleKey = "simText";
        } else if (VipPoolWitness.supports(owner.name, method)) {
            roles = VipPoolWitness.collect(owner.name, method, real, evidence);
            roleKey = "vipPool";
        } else if (TutorialStageWitness.supports(owner.name, method)) {
            roles = TutorialStageWitness.collect(owner.name, method, real, evidence, tutorial);
            roleKey = "tutorialStage";
        } else if (StageBranchWitness.supports(owner.name, method)) {
            roles = StageBranchWitness.collect(owner.name, method, real, evidence, stages);
            roleKey = EventStageWitness.supports(owner.name, method) ? "eventStage" : "missionStage";
        } else {
            roles = PatrolActionWitness.collect(owner.name, method, real, evidence);
            roleKey = "patrolAction";
        }
        String descriptor = remapper.mapMethodDesc(mapping.desc);
        for (int site : sites) {
            String original = (String) ((LdcInsnNode) real.get(site)).cst;
            var edges = evidence.get(site);
            String field = options.get(site);
            if (field == null) field = storedField(mapping, fields, real, site, edges);
            writer.write(mapping.targetOwner + "\t" + mapping.targetName + "\t" + descriptor + "\t" + site + "\t"
                    + encode(original) + "\t" + encode(anchor(real, site, edges, constants.get(site),
                            arguments.get(site), branches.get(site), field, roles.get(site), roleKey)));
            writer.newLine();
        }
    }

    private static String storedField(Method mapping, Map<String, String> fields, List<AbstractInsnNode> real,
            int site, List<LiteralUseEvidence.Edge> edges) {
        if (fields.isEmpty() || !mapping.name.equals("<clinit>") || !mapping.desc.equals("()V")
                || edges.size() != 1) return null;
        var edge = edges.get(0);
        if (edge.from() != site || edge.merged() || edge.operand() != 0 || edge.forwardTo() != null
                || !(real.get(edge.instruction()) instanceof FieldInsnNode store)
                || store.getOpcode() != Opcodes.PUTSTATIC || !store.owner.equals(mapping.owner)
                || !store.desc.equals(STRING)) return null;
        return fields.get(store.name);
    }

    private static String anchor(List<AbstractInsnNode> real, int site, List<LiteralUseEvidence.Edge> edges,
            String enumName, String argument, Boolean isMale, String field, String role, String roleKey) {
        StringBuilder result = new StringBuilder("{\"kind\":\"ldc-flow\",\"before\":[");
        appendOpcodes(result, real, Math.max(0, site - 6), site);
        result.append("],\"after\":[");
        appendOpcodes(result, real, site + 1, Math.min(real.size(), site + 7));
        result.append("],\"uses\":[");
        // analyze also follows forwarding edges; only edges originating at this LDC are direct uses.
        List<String> uses = edges.stream().filter(edge -> edge.from() == site)
                .map(edge -> real.get(edge.instruction()).getOpcode() + ":" + edge.operand() + ":" + edge.merged())
                .sorted().toList();
        appendTokens(result, uses);
        result.append("],\"flow\":[");
        // A multiset of direct and forwarded uses, not the order in the method.
        appendTokens(result, edges.stream().map(edge -> {
            var insn = real.get(edge.instruction());
            return (edge.from() == site ? "D:" : "F:") + insn.getOpcode() + ":" + edge.operand() + ":"
                    + edge.merged() + ":" + shape(insn);
        }).sorted().toList());
        result.append(']');
        if (enumName != null) {
            result.append(",\"enumName\":\"").append(enumName).append('"');
        }
        if (argument != null) {
            result.append(",\"argument\":\"").append(argument).append('"');
        }
        if (isMale != null) {
            result.append(",\"isMale\":").append(isMale);
        }
        if (field != null) {
            result.append(",\"field\":\"").append(field).append('"');
        }
        if (role != null) {
            result.append(",\"").append(roleKey).append("\":\"").append(role).append('"');
        }
        return result.append('}').toString();
    }

    private static void appendTokens(StringBuilder result, List<String> tokens) {
        if (!tokens.isEmpty()) {
            result.append('"').append(String.join("\",\"", tokens)).append('"');
        }
    }

    // Keep primitive types, array rank and String vs other references. No physical game symbols.
    private static String shape(AbstractInsnNode insn) {
        if (insn instanceof FieldInsnNode f) return typeShape(Type.getType(f.desc));
        String desc;
        if (insn instanceof MethodInsnNode m) desc = m.desc;
        else if (insn instanceof InvokeDynamicInsnNode i) desc = i.desc;
        else return "-";
        StringBuilder shape = new StringBuilder("(");
        for (Type argument : Type.getArgumentTypes(desc)) shape.append(typeShape(argument));
        return shape.append(')').append(typeShape(Type.getReturnType(desc))).toString();
    }

    private static String typeShape(Type type) {
        return switch (type.getSort()) {
            case Type.ARRAY -> "[".repeat(type.getDimensions()) + typeShape(type.getElementType());
            case Type.OBJECT -> type.getInternalName().equals("java/lang/String") ? "T" : "R";
            default -> type.getDescriptor();
        };
    }

    private static void appendOpcodes(StringBuilder result, List<AbstractInsnNode> real, int start, int end) {
        for (int i = start; i < end; i++) {
            if (i > start) {
                result.append(',');
            }
            result.append(real.get(i).getOpcode());
        }
    }

    private static String encode(String value) throws CharacterCodingException {
        var bytes = StandardCharsets.UTF_8.newEncoder().encode(CharBuffer.wrap(value));
        return Base64.getEncoder().encodeToString(copyBytes(bytes));
    }

    private static byte[] copyBytes(java.nio.ByteBuffer bytes) {
        byte[] result = new byte[bytes.remaining()];
        bytes.get(result);
        return result;
    }
}
