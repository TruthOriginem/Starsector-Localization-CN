package org.fossic.starsector.preprocessing.v3;

import static org.objectweb.asm.Opcodes.*;

import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;
import org.fossic.starsector.preprocessing.LiteralUseEvidence;
import org.fossic.starsector.preprocessing.LiteralUseEvidence.Edge;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.VarInsnNode;
import org.objectweb.asm.tree.analysis.AnalyzerException;

/** Reject a shared control/display load before editing the class, not after publishing a Jar. */
final class SharedPredicateGuard {
    private static final String FLEET = "com/fs/starfarer/api/impl/campaign/FleetInteractionDialogPluginImpl";
    private static final String OFFICER = "com/fs/starfarer/coreui/t";
    private static final String ADMIN = "com/fs/starfarer/campaign/command/H";
    private static final String LABEL = "com/fs/starfarer/ui/d";
    private static final String PRICE = "com/fs/starfarer/ui/impl/StandardTooltipV2$15";
    private static final Set<String> COMPARISONS = Set.of("equals", "equalsIgnoreCase", "startsWith", "endsWith",
            "contains", "matches", "compareTo", "compareToIgnoreCase", "regionMatches", "contentEquals",
            "indexOf", "lastIndexOf");

    private SharedPredicateGuard() {}

    record Change(String key, String source, String translation) {}
    private record Use(int at, int operand) {}

    private static boolean predicate(AbstractInsnNode op) {
        if (op.getOpcode() == IF_ACMPEQ || op.getOpcode() == IF_ACMPNE) return true;
        if (!(op instanceof MethodInsnNode m)) return false;
        return switch (m.owner) {
            case "java/lang/String" -> COMPARISONS.contains(m.name);
            case "java/lang/Object", "java/util/Objects" -> m.name.equals("equals");
            default -> false;
        };
    }

    private static boolean replacementCall(AbstractInsnNode op) {
        return op instanceof MethodInsnNode m && m.owner.equals("java/lang/String")
                && (m.name.equals("replaceFirst") || m.name.equals("replaceAll"));
    }

    // Localized fragments in these two arguments are literal text, not regex or group syntax.
    // The receiver is ordinary prose and can contain arbitrary punctuation and $tokens.
    private static void checkReplacement(Change change, int operand) {
        var text = change.translation();
        if (operand == 1 && (text.isEmpty() || text.chars().anyMatch(c -> "\\.^$|?*+()[]{}".indexOf(c) >= 0))) {
            throw new IllegalArgumentException("unsafe literal search pattern: " + change.key());
        }
        if (operand == 2 && (text.contains("$") || text.contains("\\"))) {
            throw new IllegalArgumentException("unsafe literal replacement: " + change.key());
        }
    }

    static void check(String owner, MethodNode method, Map<Integer, Change> changes) {
        var ops = DisplayShadowMain.ops(method);
        boolean fleet = owner.equals(FLEET) && isFleetMethod(method);
        boolean price = owner.equals(PRICE) && method.name.equals("advance") && method.desc.equals("(F)V");
        boolean admin = owner.equals(ADMIN) && method.name.equals("Øo0000") && method.desc.equals("()V");
        boolean officer = owner.equals(OFFICER) && method.name.equals("updateStatusString") && method.desc.equals("()V");
        if (fleet) {
            for (int prefix : List.of(391, 456)) {
                if (changes.containsKey(prefix)) {
                    throw new IllegalArgumentException("shared predicate: fixed fleet prefix " + changes.get(prefix).key());
                }
            }
        }
        if (!fleet && !price && !admin && !officer
                && ops.stream().noneMatch(op -> predicate(op) || replacementCall(op))) return;
        Map<Integer, List<Edge>> graph;
        try {
            graph = LiteralUseEvidence.analyze(owner, method, changes.keySet());
        } catch (AnalyzerException ex) {
            throw new IllegalArgumentException("cannot trace predicate uses in " + owner + "#" + method.name + method.desc, ex);
        }
        for (var entry : graph.entrySet()) {
            // A merged local can reach the same consumer along several paths. Intermediate
            // append/constructor/toString operations do not by themselves add terminal uses.
            var uses = entry.getValue().stream().filter(e -> e.forwardTo() == null)
                    .map(e -> new Use(e.instruction(), e.operand())).collect(Collectors.toCollection(LinkedHashSet::new));
            int at = entry.getKey();
            var change = changes.get(at);
            for (var edge : entry.getValue()) {
                if (edge.from() == at && replacementCall(ops.get(edge.instruction()))) {
                    checkReplacement(change, edge.operand());
                }
            }
            // At known sites, losing the comparison or a consumer also invalidates the exception.
            if (fleet && (at == 386 || at == 451)) {
                if (fleetSuffix(ops, at, change, uses)) continue;
            } else if (price && PRICE_SITES.containsKey(at)) {
                if (priceCache(ops, at, change, uses)) continue;
            } else if (admin && ADMIN_SITES.containsKey(at)) {
                if (adminLabel(ops, at, change, uses)) continue;
            } else if (officer && SALARY_SITES.containsKey(at)) {
                if (salaryLabel(ops, at, change, uses)) continue;
            } else if (officer && OFFICER_SITES.containsKey(at)) {
                if (officerLabel(ops, at, change, uses)) continue;
            } else if (uses.size() < 2 || uses.stream().noneMatch(u -> predicate(ops.get(u.at())))) {
                continue;
            }
            throw new IllegalArgumentException("shared predicate: " + change.key() + " " + owner + "#"
                    + method.name + method.desc + "@" + at + " uses=" + uses);
        }
    }

    private static boolean isFleetMethod(MethodNode method) {
        return method.name.equals("getString") && method.desc.equals("(Ljava/lang/String;)Ljava/lang/String;");
    }

    // The test is for a leading space when the dynamic faction prefix is empty.
    // Pin the other comparison operand too: changing it in this batch invalidates the proof.
    private static boolean fleetSuffix(List<AbstractInsnNode> ops, int at, Change change, Set<Use> uses) {
        String suffix = change.translation();
        if (!change.source().equals(" forces") || !suffix.startsWith(" ")
                || suffix.isBlank() || suffix.contains("$") || suffix.contains("\\")
                || !(at == 386 && change.key().equals("starfarer.api.jar#000587")
                     || at == 451 && change.key().equals("starfarer.api.jar#000590"))) return false;
        return uses.equals(Set.of(new Use(at + 6, 0), new Use(at + 54, 2)))
                && factionName(ops.get(at - 3), "getEntityNamePrefix")
                && ops.get(at + 5) instanceof LdcInsnNode prefix && " ".equals(prefix.cst)
                && call(ops.get(at + 1), "java/lang/StringBuilder", "append", "(Ljava/lang/String;)Ljava/lang/StringBuilder;")
                && call(ops.get(at + 2), "java/lang/StringBuilder", "toString", "()Ljava/lang/String;")
                && local(ops.get(at + 3), ASTORE, 15) && local(ops.get(at + 4), ALOAD, 15)
                && call(ops.get(at + 6), "java/lang/String", "startsWith", "(Ljava/lang/String;)Z")
                && ops.get(at + 7) instanceof JumpInsnNode jump && jump.getOpcode() == IFEQ
                && destination(jump) == ops.get(at + 19) && factionName(ops.get(at + 12), "getDisplayName")
                && local(ops.get(at + 18), ASTORE, 15) && local(ops.get(at + 53), ALOAD, 15)
                && call(ops.get(at + 54), "java/lang/String", "replaceAll", "(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;");
    }

    private static boolean factionName(AbstractInsnNode op, String name) {
        return op instanceof MethodInsnNode m && m.getOpcode() == INVOKEINTERFACE
                && m.owner.equals("com/fs/starfarer/api/campaign/FactionAPI")
                && m.name.equals(name) && m.desc.equals("()Ljava/lang/String;");
    }

    // Only the boundary next to the dynamic price may differ. Keep the three cache labels distinct.
    private record PriceSite(String key, String source, String originalTranslation, String compactTranslation) {
        boolean accepts(Change change) {
            return key.equals(change.key()) && source.equals(change.source())
                    && (originalTranslation.equals(change.translation()) || compactTranslation.equals(change.translation()));
        }
    }

    private static final Map<Integer, PriceSite> PRICE_SITES = Map.of(
            87, new PriceSite("starfarer_obf.jar#004706", "Sells for: ", "出售：每单位 ", "出售：每单位"),
            93, new PriceSite("starfarer_obf.jar#004707", " per unit.", " 。", "。"),
            116, new PriceSite("starfarer_obf.jar#004708", "Price: ", "购买：每单位 ", "购买：每单位"),
            122, new PriceSite("starfarer_obf.jar#004709", " per unit.", " 。", "。"),
            142, new PriceSite("starfarer_obf.jar#004710", "Base value: ", "基础价值：{", "基础价值："),
            148, new PriceSite("starfarer_obf.jar#004711", " per unit.", " 。", "。"));

    // The only comparison is against this label's previous text. On a miss it is displayed and cached.
    private static boolean priceCache(List<AbstractInsnNode> ops, int at, Change change, Set<Use> uses) {
        var site = PRICE_SITES.get(at);
        if (ops.size() != 210 || site == null || !site.accepts(change)
                || !uses.equals(Set.of(new Use(164, 0), new Use(168, 1), new Use(171, 1)))) return false;
        return local(ops.get(161), ALOAD, 2) && local(ops.get(162), ALOAD, 0)
                && cache(ops.get(163), GETFIELD) && call(ops.get(164), "java/lang/String", "equals", "(Ljava/lang/Object;)Z")
                && ops.get(165) instanceof JumpInsnNode jump && jump.getOpcode() == IFNE
                && destination(jump) == ops.get(209) && ops.get(209).getOpcode() == RETURN
                && local(ops.get(166), ALOAD, 0) && local(ops.get(167), ALOAD, 2)
                && call(ops.get(168), PRICE, "setText", "(Ljava/lang/String;)V")
                && local(ops.get(169), ALOAD, 0) && local(ops.get(170), ALOAD, 2) && cache(ops.get(171), PUTFIELD);
    }

    // Both administrator status paths compare the proposed text to the same label before repainting.
    // A collision would skip color and highlight updates too. Pin the reviewed RC8 fragments.
    private static final Map<Integer, Change> ADMIN_SITES = Map.of(
            92, new Change("starfarer_obf.jar#000597", "Maximum number of administrators exceeded", "管理员的聘用数量已达到上限"),
            146, new Change("starfarer_obf.jar#000598", "Unassigned (reduced salary)", "未分配 (减薪中) "),
            152, new Change("starfarer_obf.jar#000599", "Unassigned", "未分配"),
            164, new Change("starfarer_obf.jar#000600", "(size ", " (规模 "),
            179, new Change("starfarer_obf.jar#000601", "Assigned to govern ", "正在治理 "),
            193, new Change("starfarer_obf.jar#000602", "Assigned to govern ", "正在治理 "),
            221, new Change("starfarer_obf.jar#000603", "(size ", " (规模 "),
            235, new Change("starfarer_obf.jar#000604", "Personally governing ", "亲自管理着 "),
            245, new Change("starfarer_obf.jar#000605", " colonies", " 处殖民地"),
            308, new Change("starfarer_obf.jar#000606", ", including ", "，包括 "));

    private static boolean adminLabel(List<AbstractInsnNode> ops, int at, Change change, Set<Use> uses) {
        int eq = at == 92 ? 98 : 326;
        int slot = at == 92 ? 3 : 4;
        int end = at == 92 ? 112 : 357;
        return ops.size() == 540 && change.equals(ADMIN_SITES.get(at))
                && uses.equals(Set.of(new Use(eq, 1), new Use(eq + 5, 1)))
                && refreshesSameLabel(ops, ADMIN, "õØÒ000", eq, slot, end);
    }

    private record SalarySite(String key, String source) {}
    private static final Map<Integer, SalarySite> SALARY_SITES = Map.of(
            34, new SalarySite("starfarer_obf.jar#005211", "Monthly salary: "),
            49, new SalarySite("starfarer_obf.jar#005212", ", combat pay: "));

    // Salary uses proposed.equals(label.getText()). A hit also skips the amount highlights.
    // Keep digits out of both captions so neither can capture a numeric highlight.
    private static boolean salaryLabel(List<AbstractInsnNode> ops, int at, Change change, Set<Use> uses) {
        var site = SALARY_SITES.get(at);
        String field = "while.float$super";
        return ops.size() == 467 && site.key().equals(change.key()) && site.source().equals(change.source())
                && !change.translation().isBlank() && change.translation().codePoints().noneMatch(Character::isDigit)
                && ops.get(at) instanceof LdcInsnNode ldc && change.source().equals(ldc.cst)
                && uses.equals(Set.of(new Use(59, 0), new Use(64, 1)))
                && local(ops.get(39), ASTORE, 6) && local(ops.get(46), ALOAD, 6)
                && local(ops.get(54), ASTORE, 6) && local(ops.get(55), ALOAD, 6)
                && labelField(ops, OFFICER, field, 56) && call(ops.get(58), LABEL, "getText", "()Ljava/lang/String;")
                && refreshOnMismatch(ops, OFFICER, field, 59, 6, 99)
                && ops.get(72) instanceof JumpInsnNode single && single.getOpcode() == IFLE
                && destination(single) == ops.get(91)
                && labelField(ops, OFFICER, field, 73) && local(ops.get(79), ALOAD, 4) && local(ops.get(83), ALOAD, 5)
                && call(ops.get(85), LABEL, "setHighlight", "([Ljava/lang/String;)V")
                && labelField(ops, OFFICER, field, 86) && call(ops.get(89), LABEL, "setHighlightColor", "(Ljava/awt/Color;)V")
                && ops.get(90) instanceof JumpInsnNode done && done.getOpcode() == GOTO && destination(done) == ops.get(99)
                && labelField(ops, OFFICER, field, 91) && local(ops.get(93), ALOAD, 4)
                && call(ops.get(94), LABEL, "highlightLast", "(Ljava/lang/String;)V")
                && labelField(ops, OFFICER, field, 95) && call(ops.get(98), LABEL, "setHighlightColor", "(Ljava/awt/Color;)V");
    }

    private static final Map<Integer, Change> OFFICER_SITES = Map.of(
            169, new Change("starfarer_obf.jar#003102", "Fearless", "无畏"),
            197, new Change("starfarer_obf.jar#003105", ", unassigned", "，未分配"),
            209, new Change("starfarer_obf.jar#003106", "Commanding from the ", "已指挥 "));

    // The assigned-officer path also fits the personality text to the available label width.
    private static boolean officerLabel(List<AbstractInsnNode> ops, int at, Change change, Set<Use> uses) {
        var read = new Use(334, 1);
        var write = new Use(339, 1);
        return ops.size() == 467 && change.equals(OFFICER_SITES.get(at))
                && uses.equals(at == 169 ? Set.of(read, write, new Use(300, 1)) : Set.of(read, write))
                && local(ops.get(298), ALOAD, 6) && local(ops.get(299), ALOAD, 5)
                && call(ops.get(300), "com/fs/starfarer/util/N", "o00000", "(Ljava/lang/String;)Ljava/lang/String;")
                && local(ops.get(301), ASTORE, 5)
                && refreshesSameLabel(ops, OFFICER, "ØÖÒ000", 334, 5, 344);
    }

    private static boolean refreshesSameLabel(List<AbstractInsnNode> ops, String owner, String field,
                                              int eq, int slot, int end) {
        return labelField(ops, owner, field, eq - 4) && call(ops.get(eq - 2), LABEL, "getText", "()Ljava/lang/String;")
                && local(ops.get(eq - 1), ALOAD, slot) && refreshOnMismatch(ops, owner, field, eq, slot, end);
    }

    private static boolean refreshOnMismatch(List<AbstractInsnNode> ops, String owner, String field,
                                             int eq, int slot, int end) {
        return call(ops.get(eq), "java/lang/String", "equals", "(Ljava/lang/Object;)Z")
                && ops.get(eq + 1) instanceof JumpInsnNode jump && jump.getOpcode() == IFNE
                && destination(jump) == ops.get(end)
                && labelField(ops, owner, field, eq + 2) && local(ops.get(eq + 4), ALOAD, slot)
                && call(ops.get(eq + 5), LABEL, "setText", "(Ljava/lang/String;)V")
                && labelField(ops, owner, field, eq + 6) && call(ops.get(eq + 8), LABEL, "autoSize", "()Lcom/fs/starfarer/ui/OO0O;")
                && ops.get(eq + 9).getOpcode() == POP;
    }

    private static boolean labelField(List<AbstractInsnNode> ops, String owner, String field, int at) {
        return local(ops.get(at), ALOAD, 0) && ops.get(at + 1) instanceof FieldInsnNode f
                && f.getOpcode() == GETFIELD && f.owner.equals(owner) && f.name.equals(field)
                && f.desc.equals("L" + LABEL + ";");
    }

    private static AbstractInsnNode destination(JumpInsnNode jump) {
        var target = jump.label.getNext();
        while (target != null && target.getOpcode() < 0) target = target.getNext();
        return target;
    }

    private static boolean cache(AbstractInsnNode op, int opcode) {
        return op instanceof FieldInsnNode f && f.getOpcode() == opcode && f.owner.equals(PRICE)
                && f.name.equals("new.private$private") && f.desc.equals("Ljava/lang/String;");
    }

    private static boolean call(AbstractInsnNode op, String owner, String name, String desc) {
        return op instanceof MethodInsnNode m && m.getOpcode() == INVOKEVIRTUAL
                && m.owner.equals(owner) && m.name.equals(name) && m.desc.equals(desc);
    }

    private static boolean local(AbstractInsnNode op, int opcode, int slot) {
        return op instanceof VarInsnNode v && op.getOpcode() == opcode && v.var == slot;
    }
}
