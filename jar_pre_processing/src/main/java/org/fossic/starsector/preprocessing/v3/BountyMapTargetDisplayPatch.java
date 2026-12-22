package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.require;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.requireStockShape;
import static org.objectweb.asm.Opcodes.*;

import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ResolvedClass;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.Label;
import org.objectweb.asm.Type;
import org.objectweb.asm.tree.*;

/** #004976: translate the map label only; the cropped English title is still the intel sort key. */
final class BountyMapTargetDisplayPatch {
    static final String PRODUCER = "shadow/starfarer_api/class_000480";
    static final String ACTION = "method_001266";
    static final String ACTION_DESC = "(Ljava/lang/String;Ljava/lang/String;"
            + "Lcom/fs/starfarer/api/campaign/InteractionDialogAPI;Ljava/util/List;Ljava/util/Map;)Z";
    static final String PANEL = "shadow/starfarer_obf/class_000573";
    static final String MARKER = "shadow/starfarer_obf/class_000282";
    static final String MAP = "method_000491";
    static final String LABEL = "shadow/starfarer_obf/class_000481";

    private static final String ROOT = "com/fs/starfarer/api/campaign/";
    private static final String PANEL_API = ROOT + "VisualPanelAPI";
    private static final String STRING = "Ljava/lang/String;";
    private static final String SET = "Ljava/util/Set;";
    private static final String COLOR = "Ljava/awt/Color;";
    private static final String MARKER_ARGS = "L" + ROOT + "SectorEntityToken;" + STRING + COLOR + "Z"
            + STRING + STRING + SET;
    private static final String SHOW = "showMapMarker";
    private static final String SHOW_DESC = "(" + MARKER_ARGS + ")V";
    private static final String KEY = "starfarer.api.jar#004976";
    private static final int TITLE_PREFIX_SITE = 178;
    private static final String PREFIX = "Target: ";
    private static final String TRANSLATED = "目标: ";
    private static final String FONT = "graphics/fonts/orbitron12condensed.fnt";
    private static final String BRIDGE = "cn$showBountyMapTarget";
    private static final String BRIDGE_DESC = "(L" + PANEL_API + ";" + MARKER_ARGS + STRING
            + "Ljava/lang/Object;)V";
    private static final String FLAG = "cn$bountyMapTitle";
    private static final String UNPACK = "cn$unpackMapTargetSource";
    private static final String TITLE = "cn$bountyMapLabelText";
    private static final String SET_TO_SET = "(" + SET + ")" + SET;
    private static final String TITLE_DESC = "(" + STRING + ")" + STRING;

    private BountyMapTargetDisplayPatch() {}

    static void checkOrdinaryBinding(String key, String owner, String method, String desc, int ordinal) {
        check(!KEY.equals(key) && !(PRODUCER.equals(owner) && ACTION.equals(method) && ACTION_DESC.equals(desc)
                && TITLE_PREFIX_SITE == ordinal), "reserved stock title/sort key: " + key);
    }

    static void producer(ResolvedClass map, ClassNode stock, ClassNode overlay,
                         ResolvedClass panel, ResolvedClass marker) {
        identity(map, PRODUCER, stock, overlay);
        absent(overlay, BRIDGE);
        var method = map.method(overlay, ACTION, ACTION_DESC);
        requireStockShape(map.method(stock, ACTION, ACTION_DESC), method, 219);
        var code = ops(method);
        literal(code.get(TITLE_PREFIX_SITE), PREFIX);
        call(code.get(171), INVOKEINTERFACE, ROOT + "InteractionDialogAPI", "getVisualPanel", "()L" + PANEL_API + ";");
        call(code.get(179), INVOKESPECIAL, "java/lang/StringBuilder", "<init>", "(" + STRING + ")V");
        call(code.get(183), INVOKEINTERFACE, ROOT + "StarSystemAPI", "getNameWithLowercaseTypeShort", "()" + STRING);
        call(code.get(184), INVOKEVIRTUAL, "java/lang/StringBuilder", "append", "(" + STRING + ")Ljava/lang/StringBuilder;");
        call(code.get(191), INVOKEINTERFACE, PANEL_API, SHOW, SHOW_DESC);
        check(code.stream().filter(n -> isCall(n, INVOKEINTERFACE, PANEL_API, SHOW, SHOW_DESC)).count() == 1,
                "more than one map-marker producer in callAction");
        noFrameBetween(code.get(183), code.get(191));
        int name = method.maxLocals++;
        var capture = new InsnList();
        capture.add(new InsnNode(DUP));
        capture.add(new VarInsnNode(ASTORE, name));
        method.instructions.insert(code.get(183), capture);
        var args = new InsnList();
        args.add(new VarInsnNode(ALOAD, name));
        args.add(new VarInsnNode(ALOAD, 0));
        method.instructions.insertBefore(code.get(191), args);
        method.instructions.set(code.get(191), new MethodInsnNode(INVOKESTATIC, overlay.name, BRIDGE, BRIDGE_DESC, false));
        method.maxStack += 2;
        overlay.methods.add(bridge(overlay.name, panel.source(), carrier(marker)));
    }

    /** The public API and its stock implementation remain unmodified. Check that slot 7 goes only to this constructor. */
    static void checkPanel(ResolvedClass map, ClassNode stock, ClassNode overlay, ResolvedClass marker) {
        identity(map, PANEL, stock, overlay);
        check(overlay.interfaces.contains(PANEL_API), "native panel no longer directly implements VisualPanelAPI");
        var method = named(overlay, SHOW, SHOW_DESC);
        requireStockShape(named(stock, SHOW, SHOW_DESC), method, 83);
        var code = ops(method);
        check(code.stream().filter(n -> n instanceof VarInsnNode v && v.var == 7).count() == 1,
                "native panel must forward the Set without inspecting or retaining it");
        check(code.get(8) instanceof TypeInsnNode n && n.getOpcode() == NEW && n.desc.equals(marker.source()),
                "native marker allocation drifted");
        local(code.get(16), ALOAD, 7);
        call(code.get(20), INVOKESPECIAL, marker.source(), "<init>", ctorDesc(map.source()));
    }

    static void marker(ResolvedClass map, ClassNode stock, ClassNode overlay,
                       ResolvedClass panel, ResolvedClass label) {
        identity(map, MARKER, stock, overlay);
        absent(overlay, UNPACK);
        absent(overlay, TITLE);
        check(overlay.fields.stream().noneMatch(f -> f.name.equals(FLAG)), "source flag already exists");
        String ct = ctorDesc(PANEL);
        var ctor = map.method(overlay, "<init>", ct);
        requireStockShape(map.method(stock, "<init>", ct), ctor, 74);
        var create = map.method(overlay, MAP, "(FF)V");
        requireStockShape(map.method(stock, MAP, "(FF)V"), create, 412);
        var code = ops(create);
        var init = ops(ctor);
        call(init.get(59), INVOKEVIRTUAL, overlay.name, create.name, "(FF)V");
        check(ctor.desc.equals(ctorDesc(panel.source())), "native constructor panel descriptor drifted");
        local(init.get(11), ALOAD, 0);
        local(init.get(12), ALOAD, 7);
        var tags = field(init.get(13), PUTFIELD, overlay.name, SET);
        check(init.stream().filter(n -> n instanceof VarInsnNode v && v.var == 7).count() == 1,
                "marker constructor consumes the Set elsewhere");
        var original = field(code.get(320), PUTFIELD, overlay.name, STRING);
        sameField(init.get(22), PUTFIELD, original);
        var intel = named(overlay, "actionPerformed", "(Ljava/lang/Object;Ljava/lang/Object;)V");
        requireStockShape(named(stock, intel.name, intel.desc), intel, 66);
        var action = ops(intel);
        sameField(action.get(17), GETFIELD, original);
        sameField(action.get(21), GETFIELD, tags);
        call(action.get(22), INVOKESPECIAL, "com/fs/starfarer/api/impl/campaign/missions/hub/IntelMarkerIntel",
                "<init>", "(L" + ROOT + "FactionAPI;L" + ROOT + "SectorEntityToken;" + STRING.repeat(3) + SET + ")V");
        literal(code.get(306), FONT);
        sameField(code.get(313), GETFIELD, original);
        sameField(code.get(318), GETFIELD, original);
        sameField(code.get(330), GETFIELD, original);
        check(code.get(331).getOpcode() == IFNULL, "null title branch drifted");
        literal(code.get(334), FONT);
        literal(code.get(341), ":");
        literal(code.get(349), ":");
        call(code.get(337), INVOKESTATIC, label.source(), "create", "(" + STRING.repeat(2) + COLOR + ")L" + label.source() + ";");
        call(code.get(342), INVOKEVIRTUAL, "java/lang/String", "contains", "(Ljava/lang/CharSequence;)Z");
        call(code.get(350), INVOKEVIRTUAL, "java/lang/String", "indexOf", "(" + STRING + ")I");
        call(code.get(351), INVOKEVIRTUAL, "java/lang/String", "substring", "(II)" + STRING);
        call(code.get(358), INVOKEVIRTUAL, label.source(), "highlightFirst", "(" + STRING + ")V");
        noFrameBetween(code.get(332), code.get(348));
        for (int i : new int[] {333, 340, 345, 348}) {
            local(code.get(i - 1), ALOAD, 0);
            sameField(code.get(i), GETFIELD, original);
        }

        // Unwrap the exact transport before any semantic read; retain the identical nullable Set in the model.
        overlay.fields.add(new FieldNode(ACC_PRIVATE | ACC_SYNTHETIC, FLAG, "Z", null, null));
        ctor.instructions.insertBefore(init.get(12), new VarInsnNode(ALOAD, 0));
        ctor.instructions.insert(init.get(12), new MethodInsnNode(INVOKESPECIAL, overlay.name, UNPACK, SET_TO_SET, false));
        ctor.maxStack++;
        overlay.methods.add(unpack(overlay.name, carrier(map)));

        // One render local, shared with the original prefix finder. Do not write back to the title field.
        int display = create.maxLocals++;
        var prepare = new InsnList();
        prepare.add(new VarInsnNode(ALOAD, 0));
        prepare.add(new InsnNode(SWAP));
        prepare.add(new MethodInsnNode(INVOKESPECIAL, overlay.name, TITLE, TITLE_DESC, false));
        prepare.add(new InsnNode(DUP));
        prepare.add(new VarInsnNode(ASTORE, display));
        create.instructions.insert(code.get(333), prepare);
        for (int i : new int[] {340, 345, 348}) {
            create.instructions.remove(code.get(i - 1));
            create.instructions.set(code.get(i), new VarInsnNode(ALOAD, display));
        }
        create.maxStack++;
        overlay.methods.add(displayTitle(overlay.name));
    }

    static String carrierEntry(ResolvedClass marker) { return carrier(marker) + ".class"; }

    /** An explicit per-call source bit, with no global state, model metadata, or public API change. */
    static byte[] carrierBytes(ResolvedClass marker) {
        String owner = carrier(marker);
        var w = new ClassWriter(ClassWriter.COMPUTE_MAXS);
        w.visit(V17, ACC_PUBLIC | ACC_FINAL | ACC_SUPER | ACC_SYNTHETIC, owner, null, "java/util/AbstractSet", null);
        w.visitField(ACC_FINAL, "original", SET, null, null).visitEnd();
        var ct = new MethodNode(ACC_PUBLIC | ACC_SYNTHETIC, "<init>", "(" + SET + ")V", null, null);
        ct.visitVarInsn(ALOAD, 0);
        ct.visitMethodInsn(INVOKESPECIAL, "java/util/AbstractSet", "<init>", "()V", false);
        ct.visitVarInsn(ALOAD, 0);
        ct.visitVarInsn(ALOAD, 1);
        ct.visitFieldInsn(PUTFIELD, owner, "original", SET);
        ct.visitInsn(RETURN);
        ct.accept(w);
        for (String[] sig : new String[][] {{"iterator", "()Ljava/util/Iterator;"}, {"size", "()I"}}) {
            var m = new MethodNode(ACC_PUBLIC, sig[0], sig[1], null, null);
            m.visitTypeInsn(NEW, "java/lang/AssertionError");
            m.visitInsn(DUP);
            m.visitLdcInsn("Bounty map source escaped the native constructor");
            m.visitMethodInsn(INVOKESPECIAL, "java/lang/AssertionError", "<init>", "(Ljava/lang/Object;)V", false);
            m.visitInsn(ATHROW);
            m.accept(w);
        }
        w.visitEnd();
        byte[] bytes = w.toByteArray();
        BytecodeVerifier.verify(bytes);
        return bytes;
    }

    private static MethodNode bridge(String bounty, String panel, String carrier) {
        var m = helper(ACC_STATIC, BRIDGE, BRIDGE_DESC);
        var plain = new Label();
        var vanilla = new Label();
        m.visitVarInsn(ALOAD, 0);
        m.visitJumpInsn(IFNULL, plain); // Preserve the original invokeinterface null behavior.
        m.visitVarInsn(ALOAD, 0);
        getClassOf(m);
        m.visitLdcInsn(Type.getObjectType(panel));
        m.visitJumpInsn(IF_ACMPNE, plain); // Keep overrides and custom VisualPanelAPI dispatch intact.
        String bountyPackage = bounty.substring(0, bounty.lastIndexOf('/') + 1);
        for (String type : new String[] {bounty, bountyPackage + "MilitaryCustomBounty", bountyPackage + "UnderworldCustomBounty"}) {
            m.visitVarInsn(ALOAD, 9);
            getClassOf(m);
            m.visitLdcInsn(Type.getObjectType(type));
            m.visitJumpInsn(IF_ACMPEQ, vanilla);
        }
        m.visitJumpInsn(GOTO, plain);
        m.visitLabel(vanilla);
        m.visitFrame(F_SAME, 0, null, 0, null);
        m.visitVarInsn(ALOAD, 8);
        m.visitJumpInsn(IFNULL, plain);
        m.visitVarInsn(ALOAD, 8);
        m.visitMethodInsn(INVOKEVIRTUAL, "java/lang/String", "isBlank", "()Z", false);
        m.visitJumpInsn(IFNE, plain);
        m.visitTypeInsn(NEW, carrier);
        m.visitInsn(DUP);
        m.visitVarInsn(ALOAD, 7);
        m.visitMethodInsn(INVOKESPECIAL, carrier, "<init>", "(" + SET + ")V", false);
        m.visitVarInsn(ASTORE, 7);
        m.visitLabel(plain);
        m.visitFrame(F_SAME, 0, null, 0, null);
        for (int i = 0; i < 8; i++) m.visitVarInsn(i == 4 ? ILOAD : ALOAD, i);
        m.visitMethodInsn(INVOKEINTERFACE, PANEL_API, SHOW, SHOW_DESC, true);
        m.visitInsn(RETURN);
        m.visitMaxs(8, 10);
        return m;
    }

    private static MethodNode unpack(String marker, String carrier) {
        var m = helper(0, UNPACK, SET_TO_SET);
        var plain = new Label();
        m.visitVarInsn(ALOAD, 1);
        m.visitTypeInsn(INSTANCEOF, carrier);
        m.visitJumpInsn(IFEQ, plain);
        m.visitVarInsn(ALOAD, 0);
        m.visitInsn(ICONST_1);
        m.visitFieldInsn(PUTFIELD, marker, FLAG, "Z");
        m.visitVarInsn(ALOAD, 1);
        m.visitTypeInsn(CHECKCAST, carrier);
        m.visitFieldInsn(GETFIELD, carrier, "original", SET);
        m.visitInsn(ARETURN);
        m.visitLabel(plain);
        m.visitFrame(F_SAME, 0, null, 0, null);
        m.visitVarInsn(ALOAD, 1);
        m.visitInsn(ARETURN);
        m.visitMaxs(2, 2);
        return m;
    }

    private static MethodNode displayTitle(String marker) {
        var m = helper(0, TITLE, TITLE_DESC);
        var plain = new Label();
        var noSuffix = new Label();
        m.visitVarInsn(ALOAD, 0);
        m.visitFieldInsn(GETFIELD, marker, FLAG, "Z");
        m.visitJumpInsn(IFEQ, plain);
        m.visitVarInsn(ALOAD, 1);
        m.visitJumpInsn(IFNULL, plain);
        m.visitVarInsn(ALOAD, 1);
        m.visitLdcInsn(PREFIX);
        m.visitMethodInsn(INVOKEVIRTUAL, "java/lang/String", "startsWith", "(" + STRING + ")Z", false);
        m.visitJumpInsn(IFEQ, plain);
        m.visitVarInsn(ALOAD, 1);
        m.visitIntInsn(BIPUSH, PREFIX.length());
        m.visitMethodInsn(INVOKEVIRTUAL, "java/lang/String", "substring", "(I)" + STRING, false);
        m.visitVarInsn(ASTORE, 2);
        m.visitVarInsn(ALOAD, 2);
        m.visitMethodInsn(INVOKEVIRTUAL, "java/lang/String", "isBlank", "()Z", false);
        m.visitJumpInsn(IFNE, noSuffix);
        m.visitLdcInsn("...");
        m.visitVarInsn(ALOAD, 2);
        m.visitMethodInsn(INVOKEVIRTUAL, "java/lang/String", "equals", "(Ljava/lang/Object;)Z", false);
        m.visitJumpInsn(IFNE, noSuffix);
        m.visitLdcInsn(TRANSLATED);
        m.visitVarInsn(ALOAD, 2);
        m.visitMethodInsn(INVOKEVIRTUAL, "java/lang/String", "concat", "(" + STRING + ")" + STRING, false);
        m.visitInsn(ARETURN);
        m.visitLabel(noSuffix);
        m.visitFrame(F_APPEND, 1, new Object[] {"java/lang/String"}, 0, null);
        m.visitVarInsn(ALOAD, 1);
        m.visitInsn(ARETURN);
        m.visitLabel(plain);
        m.visitFrame(F_CHOP, 1, null, 0, null);
        m.visitVarInsn(ALOAD, 1);
        m.visitInsn(ARETURN);
        m.visitMaxs(2, 3);
        return m;
    }

    private static void getClassOf(MethodNode m) {
        m.visitMethodInsn(INVOKEVIRTUAL, "java/lang/Object", "getClass", "()Ljava/lang/Class;", false);
    }

    private static MethodNode helper(int access, String name, String desc) {
        return new MethodNode(ACC_PRIVATE | ACC_SYNTHETIC | access, name, desc, null, null);
    }

    private static String carrier(ResolvedClass marker) {
        check(marker.intermediary().equals(MARKER), "wrong source carrier owner");
        return marker.source() + "$$CnBountyMapSource";
    }

    private static String ctorDesc(String panel) { return "(" + MARKER_ARGS + "FFL" + panel + ";)V"; }

    private static void identity(ResolvedClass map, String stable, ClassNode before, ClassNode after) {
        check(map.intermediary().equals(stable) && before.name.equals(map.source()) && after.name.equals(map.source()),
                "wrong class for " + stable);
    }

    private static void absent(ClassNode node, String name) {
        check(node.methods.stream().noneMatch(m -> m.name.equals(name)), "synthetic method already exists: " + name);
    }

    private static MethodNode named(ClassNode node, String name, String desc) {
        var found = node.methods.stream().filter(m -> m.name.equals(name) && m.desc.equals(desc)).toList();
        check(found.size() == 1 && (found.get(0).access & (ACC_STATIC | ACC_ABSTRACT | ACC_NATIVE)) == 0,
                "missing/ambiguous instance method " + node.name + "." + name + desc);
        return found.get(0);
    }

    private static void noFrameBetween(AbstractInsnNode start, AbstractInsnNode end) {
        for (var n = start.getNext(); n != end; n = n.getNext())
            check(n != null && !(n instanceof FrameNode), "unexpected branch boundary in local lifetime");
    }

    private static void literal(AbstractInsnNode n, String text) {
        check(n instanceof LdcInsnNode l && text.equals(l.cst), "expected literal " + text);
    }

    private static void local(AbstractInsnNode n, int opcode, int slot) {
        check(n instanceof VarInsnNode v && v.getOpcode() == opcode && v.var == slot, "local drift: " + slot);
    }

    private static FieldInsnNode field(AbstractInsnNode n, int opcode, String owner, String desc) {
        check(n instanceof FieldInsnNode f && f.getOpcode() == opcode && f.owner.equals(owner) && f.desc.equals(desc),
                "field shape drift: " + owner + " " + desc);
        return (FieldInsnNode) n;
    }

    private static void sameField(AbstractInsnNode n, int opcode, FieldInsnNode original) {
        check(field(n, opcode, original.owner, original.desc).name.equals(original.name), "model field drift");
    }

    private static void call(AbstractInsnNode n, int opcode, String owner, String name, String desc) {
        check(isCall(n, opcode, owner, name, desc), "call drift: " + owner + "." + name + desc);
    }

    private static boolean isCall(AbstractInsnNode n, int opcode, String owner, String name, String desc) {
        return n instanceof MethodInsnNode m && m.getOpcode() == opcode && m.itf == (opcode == INVOKEINTERFACE)
                && m.owner.equals(owner) && m.name.equals(name) && m.desc.equals(desc);
    }

    private static void check(boolean ok, String reason) { require(ok, "#004976: " + reason); }
}
