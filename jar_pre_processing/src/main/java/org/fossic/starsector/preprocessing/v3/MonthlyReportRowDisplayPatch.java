package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.requireStockShape;
import static org.objectweb.asm.Opcodes.*;

import java.util.List;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.Label;
import org.objectweb.asm.MethodVisitor;
import org.objectweb.asm.Type;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.InsnList;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TypeInsnNode;
import org.objectweb.asm.tree.VarInsnNode;

/** Windows RC9 monthly accounts: project the stock row caption, never the report model. */
final class MonthlyReportRowDisplayPatch {
    static final String OWNER = "patch/MonthlyReportRow";
    static final String METHOD = "patch_monthlyReportRowSizeChanged";
    static final String NODE_FIELD = "patch_monthlyReportRowNode";
    static final String LABEL = "shadow/starfarer_obf/class_000481";
    static final String LABEL_CREATE = "patch_monthlyReportRowCreateLabel";
    static final String PANEL = "shadow/starfarer_obf/class_000045";
    static final String DESC = "(FF)V";
    static final String HELPER = "cn$monthlyReportRowLabel";
    static final String CORE_SCRIPT = "com/fs/starfarer/api/impl/campaign/CoreScript";
    private static final String ECONOMY_TICK = "reportEconomyTick";
    private static final String TICK_DESC = "(I)V";
    private static final int CREW_LDC = 66;
    private static final String CREW_KEY = "starfarer.api.jar#000520";
    private static final String ACTIVE_PAYROLL = "Active-duty crew payroll";
    static final String REPORT = "com/fs/starfarer/api/campaign/econ/MonthlyReport";
    static final String NODE = REPORT + "$FDNode";
    static final String NODE_DESC = "L" + NODE + ";";
    static final String TOOLTIP = "com/fs/starfarer/api/impl/campaign/MonthlyReportNodeTooltipCreator";
    static final String MARKET = "com/fs/starfarer/api/campaign/econ/MarketAPI";
    private static final String STR = "Ljava/lang/String;";
    private static final String OBJ = "Ljava/lang/Object;";
    private static final String TOOLTIP_DESC = "Lcom/fs/starfarer/api/ui/TooltipMakerAPI$TooltipCreator;";
    private static final String MAP = "java/util/LinkedHashMap";
    private static final String CHILDREN = "()L" + MAP + ";";
    private static final String LABEL_ARGS = "(" + STR + STR + ")";
    private static final String CTOR = "(" + NODE_DESC + "ZLcom/fs/starfarer/campaign/ui/Y;Lcom/fs/starfarer/campaign/Faction;)V";
    private static final String STOCK_NODE = "cn$monthlyReportStockNode";
    private static final String ROOT = "cn$monthlyReportRoot";
    private static final String HAZARD = "cn$monthlyReportHazard";
    private static final String PAYROLL = "cn$monthlyReportCrewPayroll";
    static final String HELPER_DESC = "(" + STR + NODE_DESC + ")" + STR;
    private static final String NODE_KEY_TEST = "(" + NODE_DESC + STR + ")Z";
    private static final String NODE_TEST = "(" + NODE_DESC + ")Z";
    private static final int ROW_OPS = 1230;
    private static final int TEXT_LOAD = 43;
    private static final int FONT_LOAD = 44;
    private static final int LABEL_CALL = 45;
    private static final List<String> HELPERS = List.of(HELPER, STOCK_NODE, ROOT, HAZARD, PAYROLL);

    private MonthlyReportRowDisplayPatch() {}

    private record Refs(String field, String labelOwner, String create, String createDesc) {}

    private static void check(boolean condition, String what) {
        DisplayShadowMain.require(condition, "monthly report row: " + what);
    }

    private static Refs resolve(DisplayShadowMain.ResolvedClass map) {
        check(OWNER.equals(map.intermediary()), "unexpected intermediary owner");
        var field = map.tree().getClass(OWNER, map.mid()).getField(NODE_FIELD, NODE_DESC, map.mid());
        check(field != null && field.getSrcName() != null && NODE_DESC.equals(field.getSrcDesc()), "missing node field mapping");
        var label = new DisplayShadowMain.Symbols(map.tree(), map.mid()).owner(LABEL);
        var create = map.tree().getClass(LABEL, map.mid()).getMethod(LABEL_CREATE, LABEL_ARGS + "L" + LABEL + ";", map.mid());
        check(create != null && create.getSrcName() != null && (LABEL_ARGS + "L" + label.source() + ";").equals(create.getSrcDesc()),
                "missing two-string Label.create mapping");
        return new Refs(field.getSrcName(), label.source(), create.getSrcName(), create.getSrcDesc());
    }

    /** Read-only native caller and dependency preflight for DisplayShadowMain. */
    static void preflight(DisplayShadowMain.ResolvedClass map, ClassNode panel, ClassNode label, ClassNode report, ClassNode node) {
        var refs = resolve(map);
        var panelMap = new DisplayShadowMain.Symbols(map.tree(), map.mid()).owner(PANEL);
        check(panelMap.source().equals(panel.name), "wrong income panel class");
        var callers = panel.methods.stream().filter(m -> m.name.equals("addRowsFor") && m.desc.equals("(" + NODE_DESC + ")V")).toList();
        check(callers.size() == 1, "missing or ambiguous addRowsFor");
        var code = ops(callers.get(0));
        check(code.size() == 202 && code.get(5) instanceof TypeInsnNode allocation && allocation.getOpcode() == NEW
                && allocation.desc.equals(map.source()) && variable(code.get(7), ALOAD, 1)
                && call(code.get(13), INVOKESPECIAL, map.source(), "<init>", CTOR)
                && variable(code.get(14), ASTORE, 3) && variable(code.get(17), ALOAD, 3)
                && call(code.get(18), INVOKEVIRTUAL, "com/fs/starfarer/campaign/ui/UITable", "addRow", "(Lcom/fs/starfarer/campaign/ui/new;)V")
                && panel.methods.stream().flatMap(m -> ops(m).stream()).filter(n -> n instanceof MethodInsnNode c
                        && c.owner.equals(map.source()) && c.name.equals("<init>")).count() == 1,
                "native addRowsFor constructor/receiver drift");
        check(refs.labelOwner().equals(label.name) && label.methods.stream().filter(m -> m.name.equals(refs.create())
                && m.desc.equals(refs.createDesc()) && (m.access & (ACC_PUBLIC | ACC_STATIC)) == (ACC_PUBLIC | ACC_STATIC)).count() == 1,
                "Label.create is not a public static method");
        check(REPORT.equals(report.name) && NODE.equals(node.name), "wrong MonthlyReport API dependencies");
        for (var key : List.of("OUTPOSTS", "FLEET", "INCENTIVES", "CREW")) requireField(report, key, STR, ACC_PUBLIC | ACC_STATIC, 0);
        requireField(node, "name", STR, ACC_PUBLIC, ACC_STATIC | ACC_TRANSIENT);
        requireField(node, "parent", NODE_DESC, ACC_PUBLIC, ACC_STATIC);
        requireField(node, "custom", OBJ, ACC_PUBLIC, ACC_STATIC);
        requireField(node, "custom2", OBJ, ACC_PUBLIC, ACC_STATIC);
        requireField(node, "tooltipCreator", TOOLTIP_DESC, ACC_PUBLIC, ACC_STATIC);
        // Guard the getter body as well as its descriptor: an upstream lazy-initializing
        // getter would turn this display read into a mutation of a historical node.
        var getters = node.methods.stream().filter(m -> m.name.equals("getChildren") && m.desc.equals(CHILDREN)
                && (m.access & (ACC_PUBLIC | ACC_STATIC)) == ACC_PUBLIC).toList();
        check(getters.size() == 1, "FDNode.getChildren API drift");
        var getter = getters.get(0);
        var childOps = ops(getter);
        var childrenDesc = "L" + MAP + ";";
        check(getter.tryCatchBlocks.isEmpty() && childOps.size() == 10
                && variable(childOps.get(0), ALOAD, 0) && field(childOps.get(1), NODE, "children", childrenDesc)
                && childOps.get(2) instanceof JumpInsnNode branch && branch.getOpcode() == IFNONNULL
                && nextInstruction(branch.label) == childOps.get(7)
                && childOps.get(3) instanceof TypeInsnNode allocation && allocation.getOpcode() == NEW
                && allocation.desc.equals(MAP) && childOps.get(4).getOpcode() == DUP
                && call(childOps.get(5), INVOKESPECIAL, MAP, "<init>", "()V") && childOps.get(6).getOpcode() == ARETURN
                && variable(childOps.get(7), ALOAD, 0) && field(childOps.get(8), NODE, "children", childrenDesc)
                && childOps.get(9).getOpcode() == ARETURN, "FDNode.getChildren no longer matches the read-only RC9 getter");
    }

    /** The active payroll producer stays stock. No translation may write its persisted name site. */
    static void checkCrewProducer(ClassNode core) {
        check(CORE_SCRIPT.equals(core.name), "wrong crew payroll producer class");
        var methods = core.methods.stream().filter(m -> m.name.equals(ECONOMY_TICK) && m.desc.equals(TICK_DESC)).toList();
        check(methods.size() == 1, "missing or ambiguous crew payroll producer");
        var insns = ops(methods.get(0));
        check(insns.size() > 74 && variable(insns.get(55), ALOAD, 6) && variable(insns.get(56), ALOAD, 7)
                && crewMarker(insns.get(61)) && call(insns.get(63), INVOKEVIRTUAL, REPORT, "getNode",
                    "(" + NODE_DESC + "[Ljava/lang/String;)" + NODE_DESC)
                && variable(insns.get(64), ASTORE, 8) && variable(insns.get(65), ALOAD, 8)
                && insns.get(CREW_LDC) instanceof LdcInsnNode literal && ACTIVE_PAYROLL.equals(literal.cst)
                && apiNodeWrite(insns.get(67), "name", STR)
                && variable(insns.get(68), ALOAD, 8) && crewMarker(insns.get(69)) && apiNodeWrite(insns.get(70), "custom", OBJ)
                && variable(insns.get(71), ALOAD, 8) && variable(insns.get(72), ALOAD, 6)
                && call(insns.get(73), INVOKEVIRTUAL, REPORT, "getMonthlyReportTooltip", "()L" + TOOLTIP + ";")
                && apiNodeWrite(insns.get(74), "tooltipCreator", TOOLTIP_DESC), "stock CREW production anchor @55..74 drift");
    }

    static void checkOrdinaryBinding(String key, String sourceOwner, String sourceMethod, String sourceDesc, int ordinal) {
        check(!CREW_KEY.equals(key) && !(CORE_SCRIPT.equals(sourceOwner) && ECONOMY_TICK.equals(sourceMethod)
                && TICK_DESC.equals(sourceDesc) && ordinal == CREW_LDC), "display-only crew payroll: " + key);
    }

    private static boolean crewMarker(AbstractInsnNode insn) {
        return insn instanceof FieldInsnNode f && f.getOpcode() == GETSTATIC && f.owner.equals(REPORT)
                && f.name.equals("CREW") && f.desc.equals(STR);
    }

    private static boolean apiNodeWrite(AbstractInsnNode insn, String name, String desc) {
        return insn instanceof FieldInsnNode f && f.getOpcode() == PUTFIELD && f.owner.equals(NODE)
                && f.name.equals(name) && f.desc.equals(desc);
    }

    private static AbstractInsnNode nextInstruction(AbstractInsnNode node) {
        while (node != null && node.getOpcode() < 0) node = node.getNext();
        return node;
    }

    private static void requireField(ClassNode clazz, String name, String desc, int access, int forbidden) {
        check(clazz.fields.stream().filter(f -> f.name.equals(name) && f.desc.equals(desc)
                && (f.access & (access | forbidden)) == access).count() == 1, clazz.name + " field drift: " + name);
    }

    static void apply(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        check(stock != overlay && map.source().equals(stock.name) && stock.name.equals(overlay.name), "owner mismatch");
        var refs = resolve(map);
        check(overlay.methods.stream().noneMatch(m -> HELPERS.contains(m.name)), "helper already present");
        requireField(stock, refs.field(), NODE_DESC, ACC_PRIVATE, ACC_STATIC);
        requireField(overlay, refs.field(), NODE_DESC, ACC_PRIVATE, ACC_STATIC);
        requireConstructorNode(stock, refs);
        requireConstructorNode(overlay, refs);
        var original = map.method(stock, METHOD, DESC);
        var target = map.method(overlay, METHOD, DESC);
        requireStockShape(original, target, ROW_OPS);
        anchor(stock.name, original, refs);
        var font = anchor(overlay.name, target, refs);
        var helpers = helpers(overlay.name);

        // At ALOAD 9 only the original label text is on the stack. Preserve local 10,
        // the font load and the exact native call. The inserted sequence needs at most two slots.
        var insert = new InsnList();
        insert.add(new VarInsnNode(ALOAD, 0));
        insert.add(new FieldInsnNode(GETFIELD, overlay.name, refs.field(), NODE_DESC));
        insert.add(new MethodInsnNode(INVOKESTATIC, overlay.name, HELPER, HELPER_DESC, false));
        target.instructions.insertBefore(font, insert);
        overlay.methods.addAll(helpers);
    }

    private static void requireConstructorNode(ClassNode row, Refs refs) {
        var constructors = row.methods.stream().filter(m -> m.name.equals("<init>")).toList();
        check(constructors.size() == 1 && CTOR.equals(constructors.get(0).desc), "row constructor drift");
        var code = ops(constructors.get(0));
        check(code.size() > 11 && variable(code.get(9), ALOAD, 0) && variable(code.get(10), ALOAD, 1)
                && nodeWrite(code.get(11), row.name, refs)
                && row.methods.stream().flatMap(m -> ops(m).stream()).filter(n -> nodeWrite(n, row.name, refs)).count() == 1,
                "row constructor no longer stores the original FDNode argument exactly once");
    }

    private static boolean nodeWrite(AbstractInsnNode insn, String owner, Refs refs) {
        return insn instanceof FieldInsnNode f && f.getOpcode() == PUTFIELD && f.owner.equals(owner)
                && f.name.equals(refs.field()) && f.desc.equals(NODE_DESC);
    }

    private static AbstractInsnNode anchor(String owner, MethodNode method, Refs refs) {
        var code = ops(method);
        check((method.access & ACC_STATIC) == 0 && method.maxLocals > 11 && method.maxStack >= 2
                && variable(code.get(39), ALOAD, 0)
                && field(code.get(40), owner, refs.field(), NODE_DESC)
                && field(code.get(41), NODE, "name", STR)
                && variable(code.get(42), ASTORE, 10)
                && variable(code.get(TEXT_LOAD), ALOAD, 10) && variable(code.get(FONT_LOAD), ALOAD, 9)
                && call(code.get(LABEL_CALL), INVOKESTATIC, refs.labelOwner(), refs.create(), refs.createDesc())
                && variable(code.get(46), ASTORE, 11)
                && code.stream().filter(n -> field(n, NODE, "name", STR)).count() == 1
                && code.stream().filter(n -> variable(n, ALOAD, 10)).count() == 1,
                "expected unique final name Label.create anchor @39..46");
        for (var n = code.get(TEXT_LOAD).getNext(); n != code.get(FONT_LOAD); n = n.getNext()) {
            check(n.getType() == AbstractInsnNode.LINE, "entry point/frame between text and font loads");
        }
        return code.get(FONT_LOAD);
    }

    private static boolean variable(AbstractInsnNode insn, int opcode, int slot) {
        return insn instanceof VarInsnNode v && v.getOpcode() == opcode && v.var == slot;
    }

    private static boolean field(AbstractInsnNode insn, String owner, String name, String desc) {
        return insn instanceof FieldInsnNode f && f.getOpcode() == GETFIELD && f.owner.equals(owner)
                && f.name.equals(name) && f.desc.equals(desc);
    }

    private static boolean call(AbstractInsnNode insn, int opcode, String owner, String name, String desc) {
        return insn instanceof MethodInsnNode m && m.getOpcode() == opcode && !m.itf && m.owner.equals(owner)
                && m.name.equals(name) && m.desc.equals(desc);
    }

    private static List<MethodNode> helpers(String owner) {
        // Compute frames only for these four straight-line/branched helpers, never the native row.
        var writer = new ClassWriter(ClassWriter.COMPUTE_FRAMES);
        writer.visit(V17, ACC_PUBLIC, owner, null, "java/lang/Object", null);
        projection(writer, owner);
        stockNode(writer);
        root(writer, owner);
        hazard(writer, owner);
        payroll(writer, owner);
        writer.visitEnd();
        return DisplayShadowMain.parse(new ClassReader(writer.toByteArray())).methods;
    }

    private static MethodVisitor method(ClassWriter writer, String name, String desc) {
        var method = writer.visitMethod(ACC_PRIVATE | ACC_STATIC | ACC_SYNTHETIC, name, desc, null, null);
        method.visitCode();
        return method;
    }

    private static void end(MethodVisitor m) {
        m.visitMaxs(0, 0);
        m.visitEnd();
    }

    private static void projection(ClassWriter writer, String owner) {
        var m = method(writer, HELPER, HELPER_DESC);
        for (var caption : List.of(new String[]{"Colonies", "OUTPOSTS", "殖民地"},
                new String[]{"Fleet", "FLEET", "舰队"}, new String[]{"Hazard pay", "INCENTIVES", "危险津贴"},
                new String[]{ACTIVE_PAYROLL, "CREW", "在役船员工资"},
                // RC8's undivided payroll cannot be called active-duty in a historical report.
                new String[]{"Crew payroll", "CREW", "船员工资"})) {
            var next = new Label();
            m.visitLdcInsn(caption[0]);
            m.visitVarInsn(ALOAD, 0);
            m.visitMethodInsn(INVOKEVIRTUAL, "java/lang/String", "equals", "(" + OBJ + ")Z", false);
            m.visitJumpInsn(IFEQ, next);
            m.visitVarInsn(ALOAD, 1);
            switch (caption[1]) {
                case "INCENTIVES" -> m.visitMethodInsn(INVOKESTATIC, owner, HAZARD, NODE_TEST, false);
                case "CREW" -> m.visitMethodInsn(INVOKESTATIC, owner, PAYROLL, NODE_TEST, false);
                default -> {
                    m.visitFieldInsn(GETSTATIC, REPORT, caption[1], STR);
                    m.visitMethodInsn(INVOKESTATIC, owner, ROOT, NODE_KEY_TEST, false);
                }
            }
            m.visitJumpInsn(IFEQ, next);
            m.visitLdcInsn(caption[2]);
            m.visitInsn(ARETURN);
            m.visitLabel(next);
        }
        m.visitVarInsn(ALOAD, 0);
        m.visitInsn(ARETURN);
        end(m);
    }

    private static void stockNode(ClassWriter writer) {
        var m = method(writer, STOCK_NODE, NODE_KEY_TEST);
        var no = new Label();
        exactNode(m, 0, no);
        m.visitVarInsn(ALOAD, 1);
        m.visitJumpInsn(IFNULL, no);
        m.visitVarInsn(ALOAD, 1);
        nodeField(m, 0, "custom", OBJ);
        m.visitMethodInsn(INVOKEVIRTUAL, "java/lang/String", "equals", "(" + OBJ + ")Z", false);
        m.visitJumpInsn(IFEQ, no);
        nodeField(m, 0, "custom2", OBJ);
        m.visitJumpInsn(IFNONNULL, no);
        nodeField(m, 0, "tooltipCreator", TOOLTIP_DESC);
        m.visitVarInsn(ASTORE, 2);
        m.visitVarInsn(ALOAD, 2);
        m.visitJumpInsn(IFNULL, no);
        m.visitVarInsn(ALOAD, 2);
        getClass(m);
        m.visitLdcInsn(Type.getObjectType(TOOLTIP));
        m.visitJumpInsn(IF_ACMPNE, no);
        testReturn(m, no);
    }

    private static void root(ClassWriter writer, String owner) {
        var m = method(writer, ROOT, NODE_KEY_TEST);
        var no = new Label();
        m.visitVarInsn(ALOAD, 0);
        m.visitVarInsn(ALOAD, 1);
        m.visitMethodInsn(INVOKESTATIC, owner, STOCK_NODE, NODE_KEY_TEST, false);
        m.visitJumpInsn(IFEQ, no);
        nodeField(m, 0, "parent", NODE_DESC);
        m.visitVarInsn(ASTORE, 2);
        exactNode(m, 2, no);
        nodeField(m, 2, "parent", NODE_DESC);
        m.visitJumpInsn(IFNONNULL, no);
        children(m, 2, no);
        m.visitVarInsn(ALOAD, 1);
        matchChild(m, 0, 3, 4, 5, no);
        testReturn(m, no);
    }

    private static void hazard(ClassWriter writer, String owner) {
        var m = method(writer, HAZARD, NODE_TEST);
        var no = new Label();
        var loop = new Label();
        m.visitVarInsn(ALOAD, 0);
        m.visitFieldInsn(GETSTATIC, REPORT, "INCENTIVES", STR);
        m.visitMethodInsn(INVOKESTATIC, owner, STOCK_NODE, NODE_KEY_TEST, false);
        m.visitJumpInsn(IFEQ, no);
        nodeField(m, 0, "parent", NODE_DESC);
        m.visitVarInsn(ASTORE, 1); // historical market node
        exactNode(m, 1, no);
        nodeField(m, 1, "custom", OBJ);
        m.visitTypeInsn(INSTANCEOF, MARKET);
        m.visitJumpInsn(IFEQ, no);
        children(m, 1, no);
        m.visitLdcInsn("incentives");
        matchChild(m, 0, 3, 4, 5, no);
        nodeField(m, 1, "parent", NODE_DESC);
        m.visitVarInsn(ASTORE, 2); // OUTPOSTS within the same saved report
        m.visitVarInsn(ALOAD, 2);
        m.visitFieldInsn(GETSTATIC, REPORT, "OUTPOSTS", STR);
        m.visitMethodInsn(INVOKESTATIC, owner, ROOT, NODE_KEY_TEST, false);
        m.visitJumpInsn(IFEQ, no);
        children(m, 2, no);
        m.visitMethodInsn(INVOKEVIRTUAL, MAP, "values", "()Ljava/util/Collection;", false);
        m.visitMethodInsn(INVOKEINTERFACE, "java/util/Collection", "iterator", "()Ljava/util/Iterator;", true);
        m.visitVarInsn(ASTORE, 3);
        m.visitLabel(loop);
        m.visitVarInsn(ALOAD, 3);
        m.visitMethodInsn(INVOKEINTERFACE, "java/util/Iterator", "hasNext", "()Z", true);
        m.visitJumpInsn(IFEQ, no);
        m.visitVarInsn(ALOAD, 3);
        m.visitMethodInsn(INVOKEINTERFACE, "java/util/Iterator", "next", "()" + OBJ, true);
        m.visitVarInsn(ALOAD, 1);
        m.visitJumpInsn(IF_ACMPNE, loop);
        testReturn(m, no);
    }

    private static void payroll(ClassWriter writer, String owner) {
        var m = method(writer, PAYROLL, NODE_TEST);
        var no = new Label();
        m.visitVarInsn(ALOAD, 0);
        m.visitFieldInsn(GETSTATIC, REPORT, "CREW", STR);
        m.visitMethodInsn(INVOKESTATIC, owner, STOCK_NODE, NODE_KEY_TEST, false);
        m.visitJumpInsn(IFEQ, no);
        nodeField(m, 0, "parent", NODE_DESC);
        m.visitVarInsn(ASTORE, 1);
        // The fleet caption may already be localized in an older save. Its identity is structural.
        m.visitVarInsn(ALOAD, 1);
        m.visitFieldInsn(GETSTATIC, REPORT, "FLEET", STR);
        m.visitMethodInsn(INVOKESTATIC, owner, ROOT, NODE_KEY_TEST, false);
        m.visitJumpInsn(IFEQ, no);
        children(m, 1, no);
        m.visitFieldInsn(GETSTATIC, REPORT, "CREW", STR);
        matchChild(m, 0, 2, 3, 4, no);
        testReturn(m, no);
    }

    private static void testReturn(MethodVisitor m, Label no) {
        m.visitInsn(ICONST_1);
        m.visitInsn(IRETURN);
        m.visitLabel(no);
        m.visitInsn(ICONST_0);
        m.visitInsn(IRETURN);
        end(m);
    }

    private static void exactNode(MethodVisitor m, int slot, Label no) {
        m.visitVarInsn(ALOAD, slot);
        m.visitJumpInsn(IFNULL, no);
        m.visitVarInsn(ALOAD, slot);
        getClass(m);
        m.visitLdcInsn(Type.getObjectType(NODE));
        m.visitJumpInsn(IF_ACMPNE, no);
    }

    private static void getClass(MethodVisitor m) {
        m.visitMethodInsn(INVOKEVIRTUAL, "java/lang/Object", "getClass", "()Ljava/lang/Class;", false);
    }

    private static void nodeField(MethodVisitor m, int slot, String name, String desc) {
        m.visitVarInsn(ALOAD, slot);
        m.visitFieldInsn(GETFIELD, NODE, name, desc);
    }

    private static void children(MethodVisitor m, int slot, Label no) {
        var stockMap = new Label();
        m.visitVarInsn(ALOAD, slot);
        m.visitMethodInsn(INVOKEVIRTUAL, NODE, "getChildren", CHILDREN, false);
        m.visitInsn(DUP);
        getClass(m);
        m.visitLdcInsn(Type.getObjectType(MAP));
        m.visitJumpInsn(IF_ACMPEQ, stockMap);
        m.visitInsn(POP);
        m.visitJumpInsn(GOTO, no);
        m.visitLabel(stockMap);
    }

    // Input stack: (exact LinkedHashMap, expected String key). Iterating entries keeps
    // even an access-ordered LinkedHashMap unchanged; get(key) would reorder it.
    private static void matchChild(MethodVisitor m, int child, int key, int iterator, int entry, Label no) {
        var loop = new Label();
        m.visitVarInsn(ASTORE, key);
        m.visitMethodInsn(INVOKEVIRTUAL, MAP, "entrySet", "()Ljava/util/Set;", false);
        m.visitMethodInsn(INVOKEINTERFACE, "java/util/Set", "iterator", "()Ljava/util/Iterator;", true);
        m.visitVarInsn(ASTORE, iterator);
        m.visitLabel(loop);
        m.visitVarInsn(ALOAD, iterator);
        m.visitMethodInsn(INVOKEINTERFACE, "java/util/Iterator", "hasNext", "()Z", true);
        m.visitJumpInsn(IFEQ, no);
        m.visitVarInsn(ALOAD, iterator);
        m.visitMethodInsn(INVOKEINTERFACE, "java/util/Iterator", "next", "()" + OBJ, true);
        m.visitTypeInsn(CHECKCAST, "java/util/Map$Entry");
        m.visitVarInsn(ASTORE, entry);
        m.visitVarInsn(ALOAD, key);
        m.visitVarInsn(ALOAD, entry);
        m.visitMethodInsn(INVOKEINTERFACE, "java/util/Map$Entry", "getKey", "()" + OBJ, true);
        m.visitMethodInsn(INVOKEVIRTUAL, "java/lang/String", "equals", "(" + OBJ + ")Z", false);
        m.visitJumpInsn(IFEQ, loop);
        m.visitVarInsn(ALOAD, entry);
        m.visitMethodInsn(INVOKEINTERFACE, "java/util/Map$Entry", "getValue", "()" + OBJ, true);
        m.visitVarInsn(ALOAD, child);
        m.visitJumpInsn(IF_ACMPNE, no);
    }
}
