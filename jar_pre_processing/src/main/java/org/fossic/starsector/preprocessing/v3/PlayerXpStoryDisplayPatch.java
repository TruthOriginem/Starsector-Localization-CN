package org.fossic.starsector.preprocessing.v3;

import java.util.List;
import java.util.Set;
import org.fossic.starsector.preprocessing.FrameSupport;
import org.objectweb.asm.Opcodes;
import org.objectweb.asm.tree.*;

/** Projects the first player XP story-point paragraph, never the shared STORY term. */
public final class PlayerXpStoryDisplayPatch implements Opcodes {
    static final String OWNER = "shadow/starfarer_obf/class_000327";
    private static final String METHOD = "method_000559";
    private static final String DESC = "(Z)V";
    private static final String STR = "Ljava/lang/String;";
    private static final String BUILDER = "java/lang/StringBuilder";
    private static final String MISC = "com/fs/starfarer/api/util/Misc";
    private static final String PLUGIN = "com/fs/starfarer/api/plugins/LevelupPlugin";
    private static final String PARA = "(Ljava/lang/String;FLjava/awt/Color;[Ljava/lang/String;)Lcom/fs/starfarer/ui/oO0o;";
    private static final Set<Integer> LOCAL_LITERALS = Set.of(185, 189, 191, 195, 197, 201, 205);
    private static final Set<String> KEYS = Set.of("starfarer_obf.jar#003068", "starfarer_obf.jar#003069",
            "starfarer_obf.jar#003070", "starfarer_obf.jar#003071", "starfarer_obf.jar#003072");
    private static final String P0 = "You will gain %s ";
    private static final String P1 = " points over the course of each level. ";
    private static final String P2 = "In addition, you will continue to gain ";
    private static final String P3 = " points ";
    private static final String P4 = "after reaching the maximum level.";
    static final String ORIGINAL = P0 + "story" + P1 + P2 + "story" + P3 + P4;
    static final String PROJECTED = "每级的经验积累过程中可获得 %s 个故事点。达到最高等级后，仍可继续获得故事点。";

    private PlayerXpStoryDisplayPatch() {}

    static void apply(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        check(OWNER.equals(map.intermediary()) && map.source().equals(stock.name) && map.source().equals(overlay.name), "owner identity");
        var base = map.method(stock, METHOD, DESC);
        var method = map.method(overlay, METHOD, DESC);
        DisplayShadowMain.requireStockShape(base, method, 393);
        frameAtStoryEntry(stock.name, base);
        var locals = frameAtStoryEntry(overlay.name, method);
        var body = DisplayShadowMain.ops(method);

        // Stack after the original toString(): [original receiver, original format].
        // Keep the original format when a third party uses a different shared term.
        var keep = new LabelNode();
        var block = new InsnList();
        block.add(new InsnNode(DUP));
        block.add(new LdcInsnNode(ORIGINAL));
        block.add(new MethodInsnNode(INVOKEVIRTUAL, "java/lang/String", "equals", "(Ljava/lang/Object;)Z", false));
        block.add(new JumpInsnNode(IFEQ, keep));
        block.add(new InsnNode(POP));
        block.add(new LdcInsnNode(PROJECTED));
        block.add(keep);
        block.add(new FrameSupport.State(locals, List.of(overlay.name, "java/lang/String")).fullFrame());
        method.instructions.insert(body.get(199), block);
        method.maxStack = Math.max(method.maxStack, 4);
    }

    static void checkOrdinaryBinding(String key, String owner, String method, String desc, int ordinal) {
        check(!KEYS.contains(key), "display-owned key cannot be an ordinary binding: " + key);
        check(!(OWNER.equals(owner) && METHOD.equals(method) && DESC.equals(desc) && LOCAL_LITERALS.contains(ordinal)),
                "display-owned ordinal cannot be ordinary: " + key + " @" + ordinal);
    }

    private static List<Object> frameAtStoryEntry(String owner, MethodNode m) {
        var s = DisplayShadowMain.ops(m);
        check(m.tryCatchBlocks.isEmpty() && (m.access & ACC_STATIC) == 0, "method scope");
        local(s,142,ILOAD,5);
        check(s.get(143) instanceof JumpInsnNode j && j.getOpcode() == IFNE && next(j.label) == s.get(182), "story join from at-cap branch");
        check(s.get(181).getOpcode() == POP, "story join from below-cap path");
        FrameNode entry = null;
        for (var n = s.get(182).getPrevious(); n != s.get(181); n = n.getPrevious()) {
            if (n instanceof FrameNode f) { check(entry == null, "duplicate entry frame"); entry = f; }
        }
        check(entry != null, "absent story entry frame");
        for (var n = s.get(182); n != s.get(215); n = n.getNext()) {
            check(!(n instanceof FrameNode || n instanceof LabelNode), "unexpected incoming edge/frame in story paragraph");
        }
        var state = FrameSupport.expandAt(owner, m, entry);
        check(state.stack().isEmpty() && state.locals().equals(List.of(owner, INTEGER, PLUGIN, INTEGER, INTEGER, INTEGER,
                LONG, LONG, LONG, FLOAT, FLOAT, FLOAT, "java/awt/Color", "java/awt/Color", "java/awt/Color", "java/awt/Color")),
                "unexpected story frame locals: " + state.locals());

        local(s,182,ALOAD,0);
        type(s,183,NEW,BUILDER);
        op(s,184,DUP);
        literal(s,185,P0);
        call(s,186,INVOKESPECIAL,BUILDER,"<init>","(" + STR + ")V");
        story(s,187); append(s,188,STR);
        literal(s,189,P1); append(s,190,STR);
        literal(s,191,P2); append(s,192,STR);
        story(s,193); append(s,194,STR);
        literal(s,195,P3); append(s,196,STR);
        literal(s,197,P4); append(s,198,STR);
        call(s,199,INVOKEVIRTUAL,BUILDER,"toString","()" + STR);
        local(s,200,FLOAD,12); local(s,201,ALOAD,16);
        op(s,202,ICONST_1); type(s,203,ANEWARRAY,"java/lang/String");
        op(s,204,DUP); op(s,205,ICONST_0); type(s,206,NEW,BUILDER); op(s,207,DUP);
        call(s,208,INVOKESPECIAL,BUILDER,"<init>","()V");
        local(s,209,ALOAD,2);
        call(s,210,INVOKEINTERFACE,PLUGIN,"getStoryPointsPerLevel","()I");
        append(s,211,"I"); call(s,212,INVOKEVIRTUAL,BUILDER,"toString","()" + STR);
        op(s,213,AASTORE); call(s,214,INVOKEVIRTUAL,owner,"addPara",PARA); op(s,215,POP);
        return state.locals();
    }

    private static AbstractInsnNode next(AbstractInsnNode n) {
        while (n != null && n.getOpcode() < 0) n = n.getNext();
        return n;
    }
    private static void op(List<AbstractInsnNode> s,int i,int opcode) { check(s.get(i).getOpcode()==opcode,"instruction @"+i); }
    private static void local(List<AbstractInsnNode> s,int i,int opcode,int slot) {
        op(s,i,opcode); check(s.get(i) instanceof VarInsnNode v && v.var==slot,"local @"+i);
    }
    private static void type(List<AbstractInsnNode> s,int i,int opcode,String type) {
        op(s,i,opcode); check(s.get(i) instanceof TypeInsnNode t && type.equals(t.desc),"type @"+i);
    }
    private static void literal(List<AbstractInsnNode> s,int i,String text) {
        check(s.get(i) instanceof LdcInsnNode l && text.equals(l.cst),"literal @"+i);
    }
    private static void call(List<AbstractInsnNode> s,int i,int opcode,String owner,String name,String desc) {
        op(s,i,opcode);
        check(s.get(i) instanceof MethodInsnNode m && owner.equals(m.owner) && name.equals(m.name)
                && desc.equals(m.desc) && (opcode==INVOKEINTERFACE)==m.itf,"call @"+i+" "+name);
    }
    private static void story(List<AbstractInsnNode> s,int i) {
        op(s,i,GETSTATIC);
        check(s.get(i) instanceof FieldInsnNode f && MISC.equals(f.owner) && "STORY".equals(f.name)
                && STR.equals(f.desc), "shared term read @"+i);
    }
    private static void append(List<AbstractInsnNode> s,int i,String value) {
        call(s,i,INVOKEVIRTUAL,BUILDER,"append","("+value+")Ljava/lang/StringBuilder;");
    }
    private static void check(boolean ok,String what) { DisplayShadowMain.require(ok,"#003068–#003072: "+what); }
}
