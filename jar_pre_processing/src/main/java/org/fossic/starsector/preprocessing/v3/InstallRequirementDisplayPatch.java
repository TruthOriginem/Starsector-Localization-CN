package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.require;
import static org.objectweb.asm.Opcodes.*;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.IntInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.TypeInsnNode;

/** RC10: ordinary literals initialize the shared requirement labels. Never translate market IDs. */
final class InstallRequirementDisplayPatch {
    static final String SOURCE = "com/fs/starfarer/api/campaign/impl/items/GenericSpecialItemPlugin";
    private static final String IMPL = "com/fs/starfarer/api/impl/campaign/econ/impl/";
    static final String REPO = IMPL + "ItemEffectsRepo";
    static final String BASE = IMPL + "BaseInstallableItemEffect";
    static final String INDUSTRY = "com/fs/starfarer/api/campaign/econ/Industry";
    static final String EFFECT = IMPL + "InstallableItemEffect";
    static final String TOOLTIP = "com/fs/starfarer/api/ui/TooltipMakerAPI";
    static final String LABEL = "com/fs/starfarer/api/ui/LabelAPI";
    static final String DESC = "(L" + INDUSTRY + ";L" + EFFECT + ";L" + TOOLTIP + ";ZF)V";
    private static final String STR = "Ljava/lang/String;";
    private static final String BUILDER = "java/lang/StringBuilder";
    private static final String RANGE = "CORONAL_TAP_RANGE";
    private static final String DISTANCE = "CORONAL_TAP_LIGHT_YEARS";

    // In initializer order, paired with the reads in the two business methods (-1: no market condition).
    private record Requirement(String field, String source, int unmet, int related) {}
    private static final List<Requirement> FIXED = List.of(
            new Requirement("NOT_A_GAS_GIANT", "not a gas giant", 108, -1),
            new Requirement("NOT_HABITABLE", "not habitable", 77, 32),
            new Requirement("HABITABLE", "habitable", 62, 23),
            new Requirement("GAS_GIANT", "gas giant", 92, -1),
            new Requirement("NO_ATMOSPHERE", "no atmosphere", 47, 14),
            new Requirement("NOT_EXTREME_WEATHER", "no extreme weather", 124, 41),
            new Requirement("NOT_EXTREME_TECTONIC_ACTIVITY", "no extreme tectonic activity", 139, 50),
            new Requirement("NO_TRANSPLUTONIC_ORE_DEPOSITS", "no transplutonic ore deposits", 154, 59),
            new Requirement("NO_VOLATILES_DEPOSITS", "no volatiles deposits", 185, 84),
            new Requirement("HOT_OR_EXTREME_HEAT", "hot or extreme heat", 212, 105),
            new Requirement("COLD_OR_EXTREME_COLD", "cold or extreme cold", 231, 118));

    private InstallRequirementDisplayPatch() {}

    static void verify(ClassNode node, Map<LdcInsnNode, String> edits) {
        switch (node.name) {
            case REPO -> initializer(node, edits);
            case BASE -> consumers(node, edits);
            case SOURCE -> paragraph(node, edits);
        }
    }

    private static void initializer(ClassNode node, Map<LdcInsnNode, String> edits) {
        var code = method(node, "<clinit>", "()V", ACC_STATIC, 131);
        var sites = new HashSet<LdcInsnNode>();
        var labels = new ArrayList<String>();
        int at = 0;
        for (var requirement : FIXED) {
            var literal = literal(code, at++, requirement.source);
            sites.add(literal);
            store(node, code, at++, requirement.field, STR);
            labels.add(edits.getOrDefault(literal, requirement.source));
        }
        require(code.get(22) instanceof IntInsnNode n && n.getOpcode() == BIPUSH && n.operand == 10,
                "coronal tap distance drift");
        store(node, code, 23, DISTANCE, "I");
        require(code.get(24) instanceof TypeInsnNode type && type.getOpcode() == NEW && type.desc.equals(BUILDER)
                && code.get(25).getOpcode() == DUP, "coronal tap range builder drift");
        var prefix = literal(code, 26, "coronal hypershunt within ");
        call(code, 27, INVOKESPECIAL, BUILDER, "<init>", "(" + STR + ")V");
        field(code, 28, GETSTATIC, DISTANCE, "I");
        call(code, 29, INVOKEVIRTUAL, BUILDER, "append", "(I)L" + BUILDER + ";");
        var suffix = literal(code, 30, " light-years");
        call(code, 31, INVOKEVIRTUAL, BUILDER, "append", "(" + STR + ")L" + BUILDER + ";");
        call(code, 32, INVOKEVIRTUAL, BUILDER, "toString", "()" + STR);
        store(node, code, 33, RANGE, STR);
        sites.add(prefix);
        sites.add(suffix);
        var left = edits.getOrDefault(prefix, (String) prefix.cst);
        var right = edits.getOrDefault(suffix, (String) suffix.cst);
        checkLabels(labels, left, ((IntInsnNode) code.get(22)).operand, right);
        // Later strings feed condition and commodity lists, including cold, very_cold and volatiles.
        var selected = code.stream().filter(edits::containsKey).toList();
        require(selected.isEmpty() || selected.size() == sites.size() && sites.containsAll(selected),
                "expected exactly the 13 requirement literals, no condition or commodity IDs");
    }

    static void checkLabels(List<String> labels, String left, int distance, String right) {
        require(!left.isBlank() && !right.isBlank() && (left + right).codePoints().noneMatch(Character::isDigit),
                "coronal tap range needs two text fragments around the live number");
        var distinct = new HashSet<>(labels);
        require(labels.size() == FIXED.size() && labels.stream().noneMatch(String::isBlank)
                && distinct.size() == labels.size() && distinct.add(left + distance + right),
                "blank or duplicate install requirement");
    }

    private static void consumers(ClassNode node, Map<LdcInsnNode, String> edits) {
        var unmet = method(node, "getUnmetRequirements", "(L" + INDUSTRY + ";Z)Ljava/util/List;", ACC_PUBLIC, 282);
        var related = method(node, "getConditionsRelatedToRequirements", "(L" + INDUSTRY + ";)Ljava/util/Set;", ACC_PUBLIC, 135);
        for (var requirement : FIXED) {
            comparison(unmet, requirement.unmet, requirement.field);
            if (requirement.related >= 0) comparison(related, requirement.related, requirement.field);
        }
        comparison(unmet, 250, RANGE);
        field(unmet, 269, GETSTATIC, DISTANCE, "I");
        literal(unmet, 67, "habitable");
        literal(unmet, 82, "habitable");
        literal(related, 28, "habitable");
        literal(related, 37, "habitable");
        require(unmet.stream().noneMatch(edits::containsKey) && related.stream().noneMatch(edits::containsKey),
                "market condition IDs cannot be localized");
    }

    private static void comparison(List<AbstractInsnNode> code, int at, String field) {
        field(code, at, GETSTATIC, field, STR);
        call(code, at + 2, INVOKEVIRTUAL, "java/lang/String", "equals", "(Ljava/lang/Object;)Z");
    }

    private static void paragraph(ClassNode node, Map<LdcInsnNode, String> edits) {
        var code = method(node, "addReqsSection", DESC, ACC_PUBLIC | ACC_STATIC, 123);
        require(!edits.containsKey(literal(code, 26, "")) && !edits.containsKey(literal(code, 43, ", ")),
                "install requirement joiner must match substring trimming");
        call(code, 49, INVOKEINTERFACE, "java/util/List", "contains", "(Ljava/lang/Object;)Z");
        var bullet = literal(code, 99, "Requires:");
        require(!edits.getOrDefault(bullet, (String) bullet.cst).isBlank(), "blank requirement heading");
        call(code, 100, INVOKEINTERFACE, TOOLTIP, "setBulletedListMode", "(" + STR + ")V");
        call(code, 105, INVOKEINTERFACE, TOOLTIP, "addPara", "(" + STR + "Ljava/awt/Color;F)L" + LABEL + ";");
        call(code, 109, INVOKEINTERFACE, LABEL, "setHighlightColors", "([Ljava/awt/Color;)V");
        call(code, 116, INVOKEINTERFACE, LABEL, "setHighlight", "([" + STR + ")V");
    }

    private static List<AbstractInsnNode> method(ClassNode node, String name, String desc, int access, int size) {
        var found = node.methods.stream().filter(m -> m.name.equals(name) && m.desc.equals(desc)).toList();
        require(found.size() == 1 && found.get(0).access == access, "missing or unexpected requirement method: " + name);
        var code = ops(found.get(0));
        require(code.size() == size, "install requirement layout drift: " + name);
        return code;
    }

    private static void store(ClassNode node, List<AbstractInsnNode> code, int at, String name, String desc) {
        var fields = node.fields.stream().filter(f -> f.name.equals(name)).toList();
        require(fields.size() == 1 && fields.get(0).desc.equals(desc) && fields.get(0).access == (ACC_PUBLIC | ACC_STATIC)
                && fields.get(0).value == null, "unexpected requirement field: " + name);
        field(code, at, PUTSTATIC, name, desc);
    }

    private static void field(List<AbstractInsnNode> code, int at, int opcode, String name, String desc) {
        require(code.get(at) instanceof FieldInsnNode f && f.getOpcode() == opcode && f.owner.equals(REPO)
                && f.name.equals(name) && f.desc.equals(desc), "unexpected requirement field access @" + at);
    }

    private static LdcInsnNode literal(List<AbstractInsnNode> code, int at, String expected) {
        require(code.get(at) instanceof LdcInsnNode ldc && expected.equals(ldc.cst), "unexpected requirement literal @" + at);
        return (LdcInsnNode) code.get(at);
    }

    private static void call(List<AbstractInsnNode> code, int at, int opcode, String owner, String name, String desc) {
        require(code.get(at) instanceof MethodInsnNode m && m.getOpcode() == opcode && m.owner.equals(owner)
                && m.name.equals(name) && m.desc.equals(desc) && m.itf == (opcode == INVOKEINTERFACE),
                "unexpected install requirement call @" + at);
    }
}
