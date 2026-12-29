package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.requireStockShape;
import static org.objectweb.asm.Opcodes.*;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Set;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.TypeInsnNode;
import org.objectweb.asm.tree.VarInsnNode;

/** RC10: localize fixed FDNode captions when created. Never match a player-supplied name. */
final class MonthlyReportRowDisplayPatch {
    static final String OWNER = "shadow/starfarer_api/class_000054";
    static final String CORE_SCRIPT = "com/fs/starfarer/api/impl/campaign/CoreScript";
    static final String REPORT = "com/fs/starfarer/api/campaign/econ/MonthlyReport";
    static final String NODE = REPORT + "$FDNode";
    static final String NODE_DESC = "L" + NODE + ";";
    private static final String STR = "Ljava/lang/String;";
    private static final Set<String> RETIRED_KEYS = Set.of("starfarer.api.jar#000511", "starfarer.api.jar#000516",
            "starfarer.api.jar#000519", "starfarer.api.jar#000520", "starfarer.api.jar#000523");

    // parent == 0 denotes getNode(path) from the report root. The two payrolls are siblings.
    private record Caption(int at, int parent, int node, String marker, String english, String chinese) {}
    private record Producer(String method, String source, String desc, int size, int report, List<Caption> captions) {}

    private static final Producer PRODUCTION = new Producer("method_000089", "doCustomProduction", "()V", 778, 6,
            List.of(new Caption(638, 0, 31, "OUTPOSTS", "Colonies", "殖民地")));
    private static final Producer MONTH_END = new Producer("method_000091", "reportEconomyMonthEnd", "()V", 308, 1,
            List.of(new Caption(66, 6, 7, "INCENTIVES", "Hazard pay", "危险津贴")));
    private static final Producer TICK = new Producer("method_000092", "reportEconomyTick", "(I)V", 785, 6, List.of(
            new Caption(46, 0, 7, "FLEET", "Fleet", "舰队"),
            new Caption(66, 7, 8, "CREW", "Active-duty crew payroll", "在役船员工资"),
            new Caption(181, 7, 12, "RESERVE_CREW", "Reserve crew payroll", "后备船员工资"),
            new Caption(380, 0, 15, "OUTPOSTS", "Colonies", "殖民地")));
    private static final List<Producer> PRODUCERS = List.of(PRODUCTION, MONTH_END, TICK);
    private static final int INCENTIVES_KEY = 61;

    private MonthlyReportRowDisplayPatch() {}

    static void checkOrdinaryBinding(String key, String owner, String method, String desc, int ordinal) {
        check(!RETIRED_KEYS.contains(key), "retired key: " + key);
        if ("patch/MonthlyReportRow".equals(owner) || "com/fs/starfarer/campaign/command/O".equals(owner)) {
            check(!method.startsWith("cn$monthlyReport"), "retired helper: " + key);
        }
        if (!CORE_SCRIPT.equals(owner) && !OWNER.equals(owner)) return;
        for (var p : PRODUCERS) {
            if (!p.desc.equals(desc) || !(p.source.equals(method) || p.method.equals(method))) continue;
            check(!(p == MONTH_END && ordinal == INCENTIVES_KEY) && p.captions.stream().noneMatch(c -> c.at == ordinal),
                    "reserved producer site: " + key);
        }
    }

    static void apply(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        check(stock != overlay && OWNER.equals(map.intermediary()) && CORE_SCRIPT.equals(map.source())
                && CORE_SCRIPT.equals(stock.name) && CORE_SCRIPT.equals(overlay.name), "wrong CoreScript owner");
        var edits = new LinkedHashMap<LdcInsnNode, String>();
        for (var p : PRODUCERS) {
            var original = map.method(stock, p.method, p.desc);
            var target = map.method(overlay, p.method, p.desc);
            check(p.source.equals(original.name) && p.desc.equals(original.desc), "method mapping: " + p.method);
            requireStockShape(original, target, p.size);
            var before = ops(original);
            var after = ops(target);
            for (var caption : p.captions) {
                anchor(before, p, caption);
                edits.put(anchor(after, p, caption), caption.chinese);
            }
        }
        // Do not partially localize a report if any producer has drifted.
        edits.forEach((literal, value) -> literal.cst = value);
    }

    private static LdcInsnNode anchor(List<AbstractInsnNode> code, Producer p, Caption c) {
        int at = c.at;
        // Custom production initializes OUTPOSTS only when its caption is still null.
        int get = at - (p == PRODUCTION ? 6 : 3);
        boolean root = c.parent == 0;
        var location = p.source + " " + c.marker + " @" + at;
        // The market child key is a literal, distinct from its tooltip marker.
        var edge = code.get(get - 2);
        check(p == MONTH_END ? get - 2 == INCENTIVES_KEY && edge instanceof LdcInsnNode key && "incentives".equals(key.cst)
                : field(edge, GETSTATIC, REPORT, c.marker, STR), "node key: " + location);
        check(local(code.get(get - (root ? 7 : 8)), ALOAD, p.report)
                && (root || local(code.get(get - 7), ALOAD, c.parent))
                && code.get(get - 6).getOpcode() == ICONST_1
                && code.get(get - 5) instanceof TypeInsnNode array && array.getOpcode() == ANEWARRAY
                && array.desc.equals("java/lang/String") && code.get(get - 4).getOpcode() == DUP
                && code.get(get - 3).getOpcode() == ICONST_0
                && code.get(get - 1).getOpcode() == AASTORE
                && code.get(get) instanceof MethodInsnNode call && call.getOpcode() == INVOKEVIRTUAL && !call.itf
                && REPORT.equals(call.owner) && "getNode".equals(call.name)
                && ("(" + (root ? "" : NODE_DESC) + "[" + STR + ")" + NODE_DESC).equals(call.desc)
                && local(code.get(get + 1), ASTORE, c.node), "getNode: " + location);
        if (p == PRODUCTION) {
            check(local(code.get(get + 2), ALOAD, c.node) && field(code.get(get + 3), GETFIELD, NODE, "name", STR)
                    && code.get(get + 4).getOpcode() == IFNONNULL, "initialization guard: " + location);
        }
        check(local(code.get(at - 1), ALOAD, c.node)
                && code.get(at) instanceof LdcInsnNode caption && c.english.equals(caption.cst)
                && field(code.get(at + 1), PUTFIELD, NODE, "name", STR)
                && local(code.get(at + 2), ALOAD, c.node) && field(code.get(at + 3), GETSTATIC, REPORT, c.marker, STR)
                && field(code.get(at + 4), PUTFIELD, NODE, "custom", "Ljava/lang/Object;"),
                "caption write: " + location);
        return (LdcInsnNode) code.get(at);
    }

    private static boolean local(AbstractInsnNode insn, int opcode, int slot) {
        return insn instanceof VarInsnNode v && v.getOpcode() == opcode && v.var == slot;
    }

    private static boolean field(AbstractInsnNode insn, int opcode, String owner, String name, String desc) {
        return insn instanceof FieldInsnNode f && f.getOpcode() == opcode && f.owner.equals(owner)
                && f.name.equals(name) && f.desc.equals(desc);
    }

    private static void check(boolean ok, String what) {
        DisplayShadowMain.require(ok, "monthly report: " + what);
    }
}
