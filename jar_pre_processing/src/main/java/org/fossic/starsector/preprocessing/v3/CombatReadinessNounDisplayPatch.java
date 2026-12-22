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
import org.objectweb.asm.tree.IincInsnNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.TypeInsnNode;
import org.objectweb.asm.tree.VarInsnNode;

/** RC10: preflight checks for the CR panel nouns (ordinary entries) and stock CR plugin, never a control key. */
final class CombatReadinessNounDisplayPatch {
    static final String OWNER = "shadow/starfarer_obf/class_000510";
    static final String METHOD = "method_000843";
    static final String DESC = "(Z)V";
    static final String IMPL = "shadow/starfarer_api/class_000927";
    private static final String FORMAT_DESC = "(Ljava/lang/String;[Ljava/lang/Object;)Ljava/lang/String;";
    private static final String LABEL = "shadow/starfarer_obf/class_000481";
    private static final String LABEL_CTOR = "(Ljava/lang/String;Ljava/lang/String;Ljava/awt/Color;ZLcom/fs/starfarer/api/ui/Alignment;)V";
    private static final String STRING = "java/lang/String";
    private static final String FLEET_MEMBER = "com/fs/starfarer/campaign/fleet/FleetMember";
    private static final String WING_SPEC = "com/fs/starfarer/loading/specs/FighterWingSpec";
    private static final String PLUGIN = "com/fs/starfarer/api/combat/CombatReadinessPlugin";
    private static final String DESCRIPTION = PLUGIN + "$CREffectDescriptionForTooltip";
    private static final int NOUN_SLOT = 10;

    private record Noun(int literal, String english) {}
    private static final List<Noun> NOUNS = List.of(
            new Noun(79, "ship"), new Noun(85, "fighter wing"), new Noun(97, "fighter"));
    private record Site(int template, int use, int format, String english, List<String> specifiers) {}
    private static final List<Site> SITES = List.of(
            new Site(234, 239, 241, "This %s is currently mothballed. It can not be deployed in battle.", List.of("%s")),
            new Site(294, 299, 306, "The maximum CR for this %s is %d%%.", List.of("%s", "%d", "%%")),
            new Site(358, 363, 370, "The maximum CR for this %s is %d%%. The factors contributing to it are:",
                    List.of("%s", "%d", "%%")),
            new Site(608, 617, 623, "The current CR is %s. However, this %s's crew is under strength, and its CR when deployed is only %s.",
                    List.of("%s", "%s", "%s")),
            // The recent-events heading passes the noun and CR too, but its format ignores both.
            new Site(1344, 1349, 1356, "Recent events affecting CR:", List.of()));

    private CombatReadinessNounDisplayPatch() {}

    static void apply(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        check(OWNER.equals(map.intermediary()) && map.source().equals(stock.name) && stock.name.equals(overlay.name), "owner");
        var source = map.method(stock, METHOD, DESC);
        var target = map.method(overlay, METHOD, DESC);
        requireStockShape(source, target, 1648);
        var label = new DisplayShadowMain.Symbols(map.tree(), map.mid()).owner(LABEL);
        var ctor = label.tree().getClass(label.intermediary(), label.mid()).getMethod("<init>", LABEL_CTOR, label.mid());
        check(ctor != null && "<init>".equals(ctor.getSrcName()) && LABEL_CTOR.equals(ctor.getSrcDesc()), "label constructor map");

        var before = ops(source);
        var code = ops(target);
        checkNounAndPlugin(before, stock.name, true);
        checkNounAndPlugin(code, overlay.name, false);
        for (var site : SITES) {
            check(site.english().equals(text(before.get(site.template()))), "English template @" + site.template());
            checkDisplay(code, site, label.source());
        }
    }

    // The only vanilla dispatcher passes the same slot to all six tiers. Leave String.format
    // intact even on English fallback: the noun remains localized, as in the panel itself.
    static void implementation(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        check(IMPL.equals(map.intermediary()) && "com/fs/starfarer/api/impl/combat/CRPluginImpl".equals(map.source())
                && map.source().equals(stock.name) && stock.name.equals(overlay.name), "default plugin");
        var desc = "(FLjava/lang/String;Lcom/fs/starfarer/api/fleet/FleetMemberAPI;)L" + DESCRIPTION + ";";
        var source = map.method(stock, "method_002052", desc);
        var target = map.method(overlay, "method_002052", desc);
        requireStockShape(source, target, 263);
        check(source.name.equals("getCREffectDescription") && (source.access & ACC_STATIC) == 0, "default plugin method");
        var code = ops(target);
        var formats = List.of(58, 75, 92, 111, 130, 140);
        check(localUses(code, 2).equals(formats.stream().map(at -> at + 5).toList()), "default plugin noun consumers");
        for (int at : formats) {
            var template = text(code.get(at));
            check(template != null && specifiers(template).equals(List.of("%s"))
                    && code.get(at + 1).getOpcode() == ICONST_1 && type(code.get(at + 2), ANEWARRAY, "java/lang/Object")
                    && arrayStore(code, at + 5, ICONST_0) && local(code.get(at + 5), ALOAD, 2)
                    && call(code.get(at + 7), INVOKESTATIC, STRING, "format", FORMAT_DESC)
                    && local(code.get(at + 8), ASTORE, 10), "default plugin format @" + at);
        }
    }

    private static void checkNounAndPlugin(List<AbstractInsnNode> code, String owner, boolean requireEnglish) {
        for (var noun : NOUNS) {
            var value = text(code.get(noun.literal()));
            boolean valid = requireEnglish ? noun.english().equals(value) : value != null && !value.isBlank();
            check(valid && local(code.get(noun.literal() + 1), ASTORE, NOUN_SLOT), "raw noun @" + noun.literal());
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
        var uses = localUses(code, NOUN_SLOT);
        check(uses.equals(List.of(80, 86, 98, 239, 299, 363, 617, 775, 1349)), "noun consumers " + uses);
    }

    private static List<Integer> localUses(List<AbstractInsnNode> code, int slot) {
        var uses = new ArrayList<Integer>();
        for (int i = 0; i < code.size(); i++) {
            var n = code.get(i);
            if ((n instanceof VarInsnNode v && (v.var == slot || (v.var == slot - 1 && wide(v))))
                    || (n instanceof IincInsnNode incr && incr.var == slot)) uses.add(i);
        }
        return uses;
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
        check(call(code.get(f), INVOKESTATIC, STRING, "format", FORMAT_DESC)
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
        require(condition, "unexpected RC10 CR panel " + part);
    }
}
