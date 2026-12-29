package org.fossic.starsector.preprocessing;

import static org.objectweb.asm.Opcodes.*;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeSet;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TypeInsnNode;

/** RC8 registration context. Repeated tag windows deliberately have the same witness. */
final class AcademyDepartmentWitness {
    private static final String OWNER = "com/fs/starfarer/api/impl/campaign/missions/academy/GADepartments";
    private static final String STRING = "Ljava/lang/String;";
    private static final String ADD = "(" + STRING + "[" + STRING + ")V";
    private static final List<String> TAGS = List.of("social", "industrial", "military", "science", "weird");
    private static final int REGISTRATIONS = 35;
    private final List<AbstractInsnNode> code;
    private int pos;

    private AcademyDepartmentWitness(List<AbstractInsnNode> code) {
        this.code = code;
    }

    static boolean supports(String owner, MethodNode method) {
        return OWNER.equals(owner) && method.name.equals("<clinit>") && method.desc.equals("()V");
    }

    static Map<Integer, String> collect(String owner, MethodNode method, List<AbstractInsnNode> real,
            Map<Integer, List<LiteralUseEvidence.Edge>> evidence) {
        if (!supports(owner, method) || (method.access & ACC_STATIC) == 0 || !method.tryCatchBlocks.isEmpty()) {
            return Map.of();
        }
        try {
            return new AcademyDepartmentWitness(real).parse(evidence);
        } catch (Mismatch ex) {
            return Map.of();
        }
    }

    private Map<Integer, String> parse(Map<Integer, List<LiteralUseEvidence.Edge>> evidence) {
        // Prove every tag's actual value, then require a fresh list and nothing but registrations.
        for (String tag : TAGS) {
            require(take(LDC) instanceof LdcInsnNode value && tag.equals(value.cst));
            require(field(PUTSTATIC, STRING).equals(tag.toUpperCase(Locale.ROOT)));
        }
        require(take(NEW) instanceof TypeInsnNode t && t.desc.equals("java/util/ArrayList"));
        take(DUP);
        require(take(INVOKESPECIAL) instanceof MethodInsnNode init && !init.itf
                && init.owner.equals("java/util/ArrayList") && init.name.equals("<init>") && init.desc.equals("()V"));
        require(field(PUTSTATIC, "Ljava/util/List;").equals("departments"));

        var sites = new ArrayList<Integer>();
        var tags = new ArrayList<>(List.of("_", "_"));
        for (int i = 0; i < REGISTRATIONS; i++) {
            int site = pos;
            require(take(LDC) instanceof LdcInsnNode name && name.cst instanceof String);
            sites.add(site);
            tags.add(tagSet());
            var edge = new LiteralUseEvidence.Edge(site, pos, 0, OWNER + "#add#" + ADD, null, false);
            require(take(INVOKESTATIC) instanceof MethodInsnNode add && !add.itf
                    && add.owner.equals(OWNER) && add.name.equals("add") && add.desc.equals(ADD));
            require(List.of(edge).equals(evidence.get(site)));
        }
        take(RETURN);
        require(pos == code.size());
        tags.addAll(List.of("_", "_"));
        Map<Integer, String> result = new LinkedHashMap<>();
        for (int i = 0; i < sites.size(); i++) {
            result.put(sites.get(i), String.join("/", tags.subList(i, i + 5)));
        }
        return result;
    }

    private String tagSet() {
        int size = index();
        require(size > 0);
        require(take(ANEWARRAY) instanceof TypeInsnNode type && type.desc.equals("java/lang/String"));
        var slots = new HashSet<Integer>();
        var tags = new TreeSet<String>();
        for (int i = 0; i < size; i++) {
            take(DUP);
            int slot = index();
            require(slot < size && slots.add(slot));
            String name = field(GETSTATIC, STRING);
            String tag = name.toLowerCase(Locale.ROOT);
            require(TAGS.contains(tag) && name.equals(tag.toUpperCase(Locale.ROOT)) && tags.add(tag));
            take(AASTORE);
        }
        // Department stores a set. The order of stores and the order of tags are immaterial.
        return String.join("+", tags);
    }

    private int index() {
        require(pos < code.size());
        int op = code.get(pos++).getOpcode();
        require(op >= ICONST_0 && op <= ICONST_5);
        return op - ICONST_0;
    }

    private String field(int op, String desc) {
        if (take(op) instanceof FieldInsnNode f && f.owner.equals(OWNER) && f.desc.equals(desc)) return f.name;
        throw new Mismatch();
    }

    private AbstractInsnNode take(int op) {
        require(pos < code.size() && code.get(pos).getOpcode() == op);
        return code.get(pos++);
    }

    private static void require(boolean ok) {
        if (!ok) throw new Mismatch();
    }

    private static final class Mismatch extends RuntimeException {}
}
