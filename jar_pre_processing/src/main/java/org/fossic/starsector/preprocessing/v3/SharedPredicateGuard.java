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

    static void check(String owner, MethodNode method, Map<Integer, Change> changes) {
        var ops = DisplayShadowMain.ops(method);
        boolean fleet = owner.equals(FLEET) && isFleetMethod(method);
        boolean price = owner.equals(PRICE) && method.name.equals("advance") && method.desc.equals("(F)V");
        if (fleet) {
            for (int prefix : List.of(391, 456)) {
                if (changes.containsKey(prefix)) {
                    throw new IllegalArgumentException("shared predicate: fixed fleet prefix " + changes.get(prefix).key());
                }
            }
        }
        if (!fleet && !price && ops.stream().noneMatch(SharedPredicateGuard::predicate)) return;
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
            // At known sites, losing the comparison or a consumer also invalidates the exception.
            if (fleet && (at == 386 || at == 451)) {
                if (fleetSuffix(ops, at, change, uses)) continue;
            } else if (price && PRICE_SITES.containsKey(at)) {
                if (priceCache(ops, at, change, uses)) continue;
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

    // These exact RC9 preview fragments keep the sell/buy labels distinct. New translations
    // need another cache-collision review; do not infer exceptions from other UI methods.
    private static final Map<Integer, Change> PRICE_SITES = Map.of(
            87, new Change("starfarer_obf.jar#004706", "Sells for: ", "出售：每单位 "),
            93, new Change("starfarer_obf.jar#004707", " per unit.", " 。"),
            116, new Change("starfarer_obf.jar#004708", "Price: ", "购买：每单位 "),
            122, new Change("starfarer_obf.jar#004709", " per unit.", " 。"),
            148, new Change("starfarer_obf.jar#004711", " per unit.", " 。"));

    // The only comparison is against this label's previous text. On a miss it is displayed and cached.
    private static boolean priceCache(List<AbstractInsnNode> ops, int at, Change change, Set<Use> uses) {
        if (ops.size() != 210 || !change.equals(PRICE_SITES.get(at))
                || !uses.equals(Set.of(new Use(164, 0), new Use(168, 1), new Use(171, 1)))) return false;
        return local(ops.get(161), ALOAD, 2) && local(ops.get(162), ALOAD, 0)
                && cache(ops.get(163), GETFIELD) && call(ops.get(164), "java/lang/String", "equals", "(Ljava/lang/Object;)Z")
                && ops.get(165) instanceof JumpInsnNode jump && jump.getOpcode() == IFNE
                && destination(jump) == ops.get(209) && ops.get(209).getOpcode() == RETURN
                && local(ops.get(166), ALOAD, 0) && local(ops.get(167), ALOAD, 2)
                && call(ops.get(168), PRICE, "setText", "(Ljava/lang/String;)V")
                && local(ops.get(169), ALOAD, 0) && local(ops.get(170), ALOAD, 2) && cache(ops.get(171), PUTFIELD);
    }

    private static AbstractInsnNode destination(JumpInsnNode jump) {
        var target = jump.label.getNext();
        while (target != null && target.getOpcode() < 0) target = target.getNext();
        return target;
    }

    private static boolean cache(AbstractInsnNode op, int opcode) {
        return op instanceof FieldInsnNode f && f.getOpcode() == opcode && f.owner.equals(PRICE)
                && f.name.equals("interface.public$private") && f.desc.equals("Ljava/lang/String;");
    }

    private static boolean call(AbstractInsnNode op, String owner, String name, String desc) {
        return op instanceof MethodInsnNode m && m.getOpcode() == INVOKEVIRTUAL
                && m.owner.equals(owner) && m.name.equals(name) && m.desc.equals(desc);
    }

    private static boolean local(AbstractInsnNode op, int opcode, int slot) {
        return op instanceof VarInsnNode v && op.getOpcode() == opcode && v.var == slot;
    }
}
