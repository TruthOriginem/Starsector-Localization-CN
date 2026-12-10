package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.require;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.requireStockShape;
import static org.objectweb.asm.Opcodes.*;

import java.util.ArrayList;
import java.util.List;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.FrameNode;
import org.objectweb.asm.tree.IincInsnNode;
import org.objectweb.asm.tree.InsnNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LabelNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TypeInsnNode;
import org.objectweb.asm.tree.VarInsnNode;

/** Translate the noun only when the CR panel passes it to its own four String.format calls. */
final class CombatReadinessNounDisplayPatch {
    static final String OWNER = "shadow/starfarer_obf/class_000510";
    static final String METHOD = "method_000843";
    static final String DESC = "(Z)V";
    static final String HELPER = "cn$crPanelNoun";
    static final String HELPER_DESC = "(Ljava/lang/String;)Ljava/lang/String;";
    private static final String LABEL = "shadow/starfarer_obf/class_000481";
    private static final String LABEL_CTOR = "(Ljava/lang/String;Ljava/lang/String;Ljava/awt/Color;ZLcom/fs/starfarer/api/ui/Alignment;)V";
    private static final String STRING = "java/lang/String";
    private static final String FLEET_MEMBER = "com/fs/starfarer/campaign/fleet/FleetMember";
    private static final String WING_SPEC = "com/fs/starfarer/loading/specs/FighterWingSpec";
    private static final String PLUGIN = "com/fs/starfarer/api/combat/CombatReadinessPlugin";
    private static final String DESCRIPTION = PLUGIN + "$CREffectDescriptionForTooltip";
    private static final int NOUN_SLOT = 10;

    private record Noun(int literal, String english, String chinese) {}
    private static final List<Noun> NOUNS = List.of(
            new Noun(79, "ship", "舰船"), new Noun(85, "fighter wing", "战机联队"), new Noun(97, "fighter", "战机"));
    private record Site(int template, int use, int format, String english, List<String> specifiers) {}
    private static final List<Site> SITES = List.of(
            new Site(234, 239, 241, "This %s is currently mothballed. It can not be deployed in battle.", List.of("%s")),
            new Site(294, 299, 306, "The maximum CR for this %s is %d%%.", List.of("%s", "%d", "%%")),
            new Site(358, 363, 370, "The maximum CR for this %s is %d%%. The factors contributing to it are:",
                    List.of("%s", "%d", "%%")),
            new Site(608, 617, 623, "The current CR is %s. However, this %s's crew is under strength, and its CR when deployed is only %s.",
                    List.of("%s", "%s", "%s")));

    private CombatReadinessNounDisplayPatch() {}

    static void apply(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        check(OWNER.equals(map.intermediary()) && map.source().equals(stock.name) && stock.name.equals(overlay.name), "owner");
        var source = map.method(stock, METHOD, DESC);
        var target = map.method(overlay, METHOD, DESC);
        requireStockShape(source, target, 1648);
        check(overlay.methods.stream().noneMatch(m -> m.name.equals(HELPER)), "helper already present");
        var label = new DisplayShadowMain.Symbols(map.tree(), map.mid()).owner(LABEL);
        var ctor = label.tree().getClass(label.intermediary(), label.mid()).getMethod("<init>", LABEL_CTOR, label.mid());
        check(ctor != null && "<init>".equals(ctor.getSrcName()) && LABEL_CTOR.equals(ctor.getSrcDesc()), "label constructor map");

        var before = ops(source);
        var code = ops(target);
        checkNounAndPlugin(before, stock.name);
        checkNounAndPlugin(code, overlay.name);
        for (var site : SITES) {
            check(site.english().equals(text(before.get(site.template()))), "English template @" + site.template());
            checkDisplay(code, site, label.source());
        }
        for (var site : SITES) {
            // Stack-neutral and local-free: do not change the stored noun consumed by the plugin.
            target.instructions.insert(code.get(site.use()),
                    new MethodInsnNode(INVOKESTATIC, overlay.name, HELPER, HELPER_DESC, false));
        }
        overlay.methods.add(translator());
    }

    static MethodNode translator() {
        var method = new MethodNode(ACC_PRIVATE | ACC_STATIC | ACC_SYNTHETIC, HELPER, HELPER_DESC, null, null);
        var code = method.instructions;
        for (var noun : NOUNS) {
            var next = new LabelNode();
            code.add(new LdcInsnNode(noun.english()));
            code.add(new VarInsnNode(ALOAD, 0));
            code.add(new MethodInsnNode(INVOKEVIRTUAL, STRING, "equals", "(Ljava/lang/Object;)Z", false));
            code.add(new JumpInsnNode(IFEQ, next));
            code.add(new LdcInsnNode(noun.chinese()));
            code.add(new InsnNode(ARETURN));
            code.add(next);
            code.add(new FrameNode(F_SAME, 0, null, 0, null));
        }
        code.add(new VarInsnNode(ALOAD, 0));
        code.add(new InsnNode(ARETURN));
        method.maxStack = 2;
        method.maxLocals = 1;
        return method;
    }

    private static void checkNounAndPlugin(List<AbstractInsnNode> code, String owner) {
        for (var noun : NOUNS) {
            check(noun.english().equals(text(code.get(noun.literal())))
                    && local(code.get(noun.literal() + 1), ASTORE, NOUN_SLOT), "raw noun @" + noun.literal());
        }
        check(code.get(82) instanceof FieldInsnNode member && member.getOpcode() == GETFIELD
                && member.owner.equals(owner) && member.desc.equals("L" + FLEET_MEMBER + ";"), "fleet member field");
        var member = (FieldInsnNode) code.get(82);
        for (int i : new int[]{82, 88, 92, 777}) {
            check(local(code.get(i - 1), ALOAD, 0) && code.get(i) instanceof FieldInsnNode field
                    && field.getOpcode() == GETFIELD && field.owner.equals(owner) && field.name.equals(member.name)
                    && field.desc.equals(member.desc), "fleet member source @" + i);
        }
        check(call(code.get(83), INVOKEVIRTUAL, FLEET_MEMBER, "isFighterWing", "()Z") && jumps(code, 84, IFEQ, 87)
                && call(code.get(89), INVOKEVIRTUAL, FLEET_MEMBER, "isFighterWing", "()Z") && jumps(code, 90, IFEQ, 99)
                && call(code.get(93), INVOKEVIRTUAL, FLEET_MEMBER, "getWingSpec", "()L" + WING_SPEC + ";")
                && call(code.get(94), INVOKEVIRTUAL, WING_SPEC, "getNumFighters", "()I")
                && code.get(95).getOpcode() == ICONST_1 && jumps(code, 96, IF_ICMPNE, 99), "noun selection");
        check("combatReadinessPlugin".equals(text(code.get(769)))
                && code.get(770) instanceof MethodInsnNode lookup && lookup.getOpcode() == INVOKESTATIC && !lookup.itf
                && lookup.owner.equals("com/fs/starfarer/settings/StarfarerSettings")
                && lookup.desc.equals("(Ljava/lang/String;)Ljava/lang/Object;")
                && type(code.get(771), CHECKCAST, PLUGIN) && local(code.get(772), ASTORE, 20)
                && local(code.get(773), ALOAD, 20) && local(code.get(774), FLOAD, 13)
                && local(code.get(775), ALOAD, NOUN_SLOT)
                && call(code.get(778), INVOKEINTERFACE, PLUGIN, "getCREffectDescription",
                        "(FLjava/lang/String;Lcom/fs/starfarer/api/fleet/FleetMemberAPI;)L" + DESCRIPTION + ";"), "plugin dispatch");
        var localUses = new ArrayList<Integer>();
        for (int i = 0; i < code.size(); i++) {
            var n = code.get(i);
            if ((n instanceof VarInsnNode v && (v.var == NOUN_SLOT || (v.var == NOUN_SLOT - 1 && wide(v))))
                    || (n instanceof IincInsnNode incr && incr.var == NOUN_SLOT)) localUses.add(i);
        }
        check(localUses.equals(List.of(80, 86, 98, 239, 299, 363, 617, 775, 1349)), "noun consumers " + localUses);
    }

    private static void checkDisplay(List<AbstractInsnNode> code, Site site, String label) {
        int t = site.template(), u = site.use(), f = site.format();
        var format = text(code.get(t));
        check(format != null && specifiers(format).equals(site.specifiers()), "placeholder contract @" + t);
        check(type(code.get(t - 2), NEW, label) && code.get(t - 1).getOpcode() == DUP
                && code.get(t + 1).getOpcode() == ICONST_0 + (t == 234 ? 1 : t == 608 ? 3 : 2)
                && type(code.get(t + 2), ANEWARRAY, "java/lang/Object")
                && code.get(u - 2).getOpcode() == DUP && code.get(u - 1).getOpcode() == (t == 608 ? ICONST_1 : ICONST_0)
                && local(code.get(u), ALOAD, NOUN_SLOT) && code.get(u + 1).getOpcode() == AASTORE, "noun format slot @" + u);
        if (t == 608) {
            check(local(code.get(613), ALOAD, 20) && local(code.get(621), ALOAD, 21)
                    && arrayStore(code, 613, ICONST_0) && arrayStore(code, 621, ICONST_2), "current/deployment percentages");
        } else if (t != 234) {
            check(local(code.get(u + 4), ILOAD, 14) && code.get(u + 2).getOpcode() == DUP
                    && code.get(u + 3).getOpcode() == ICONST_1 && code.get(u + 6).getOpcode() == AASTORE
                    && call(code.get(u + 5), INVOKESTATIC, "java/lang/Integer", "valueOf", "(I)Ljava/lang/Integer;"),
                    "maximum percentage @" + u);
        }
        check(call(code.get(f), INVOKESTATIC, STRING, "format", "(Ljava/lang/String;[Ljava/lang/Object;)Ljava/lang/String;")
                && local(code.get(f + 1), ALOAD, 9) && local(code.get(f + 2), ALOAD, 15)
                && code.get(f + 3).getOpcode() == ICONST_1
                && code.get(f + 4) instanceof FieldInsnNode align && align.getOpcode() == GETSTATIC
                && align.owner.equals("com/fs/starfarer/api/ui/Alignment") && align.name.equals("LMID")
                && align.desc.equals("Lcom/fs/starfarer/api/ui/Alignment;")
                && call(code.get(f + 5), INVOKESPECIAL, label, "<init>", LABEL_CTOR), "display-only label sink @" + f);
    }

    private static List<String> specifiers(String format) {
        var result = new ArrayList<String>();
        for (int i = format.indexOf('%'); i >= 0; i = format.indexOf('%', i + 2)) {
            result.add(format.substring(i, Math.min(i + 2, format.length())));
        }
        return result;
    }

    private static boolean arrayStore(List<AbstractInsnNode> code, int load, int index) {
        return code.get(load - 2).getOpcode() == DUP && code.get(load - 1).getOpcode() == index
                && code.get(load + 1).getOpcode() == AASTORE;
    }

    private static boolean wide(VarInsnNode n) {
        int op = n.getOpcode();
        return op == DLOAD || op == LLOAD || op == DSTORE || op == LSTORE;
    }

    private static boolean jumps(List<AbstractInsnNode> code, int index, int opcode, int destination) {
        if (!(code.get(index) instanceof JumpInsnNode jump) || jump.getOpcode() != opcode) return false;
        AbstractInsnNode n = jump.label;
        while (n != null && n.getOpcode() < 0) n = n.getNext();
        return n == code.get(destination);
    }

    private static boolean call(AbstractInsnNode n, int opcode, String owner, String name, String desc) {
        return n instanceof MethodInsnNode m && m.getOpcode() == opcode && m.itf == (opcode == INVOKEINTERFACE)
                && m.owner.equals(owner) && m.name.equals(name) && m.desc.equals(desc);
    }

    private static boolean local(AbstractInsnNode n, int opcode, int slot) {
        return n instanceof VarInsnNode v && v.getOpcode() == opcode && v.var == slot;
    }

    private static boolean type(AbstractInsnNode n, int opcode, String name) {
        return n instanceof TypeInsnNode t && t.getOpcode() == opcode && t.desc.equals(name);
    }

    private static String text(AbstractInsnNode n) {
        return n instanceof LdcInsnNode l && l.cst instanceof String s ? s : null;
    }

    private static void check(boolean condition, String part) {
        require(condition, "unexpected RC9 CR panel " + part);
    }
}
