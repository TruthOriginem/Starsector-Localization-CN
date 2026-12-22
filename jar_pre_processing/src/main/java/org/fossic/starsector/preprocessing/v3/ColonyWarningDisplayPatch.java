package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.require;
import static org.objectweb.asm.Opcodes.*;

import java.util.List;
import java.util.Map;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.TypeInsnNode;
import org.objectweb.asm.tree.VarInsnNode;

/** RC10: check the ordinary warning as one group, independent of the commission paragraph. */
final class ColonyWarningDisplayPatch {
    static final String SOURCE = "com/fs/starfarer/campaign/ui/marketinfo/g";
    private static final String TOOLTIP = "com/fs/starfarer/ui/impl/StandardTooltipV2Expandable";
    private static final String LABEL = "com/fs/starfarer/ui/d";
    private static final String STRING = "java/lang/String";
    private static final String STR = "Ljava/lang/String;";
    private static final String BUILDER = "java/lang/StringBuilder";
    private static final String COLOR = "Ljava/awt/Color;";
    private static final String FACTION = "com/fs/starfarer/api/campaign/FactionAPI";
    private static final String MISC = "com/fs/starfarer/api/util/Misc";
    private static final String PREFIX = "This star system is claimed by ";
    private static final String SEPARATOR = ", ";
    private static final String SUFFIX = "and a colony established here would likely be eradicated in short order.";
    private static final String RISK = "eradicated in short order";

    private ColonyWarningDisplayPatch() {}

    private record Sites(LdcInsnNode prefix, LdcInsnNode bridge, LdcInsnNode suffix, LdcInsnNode risk) {
        int originals() {
            return (SEPARATOR.equals(bridge.cst) ? 1 : 0) + (SUFFIX.equals(suffix.cst) ? 1 : 0)
                    + (RISK.equals(risk.cst) ? 1 : 0);
        }
    }

    /** Keep the faction first: even the prefix can be a faction name. Only the visible fragments are bound. */
    static void derive(ClassNode node, Map<LdcInsnNode, String> edits) {
        if (!SOURCE.equals(node.name)) return;
        var s = warning(node);
        require(PREFIX.equals(s.prefix.cst) && s.originals() == 3, "colony warning source drift");
        require(!edits.containsKey(s.prefix), "colony warning prefix @177 is derived only");
        var group = List.of(s.bridge, s.suffix, s.risk);
        if (group.stream().noneMatch(edits::containsKey)) return;
        require(group.stream().allMatch(l -> edits.get(l) != null && !l.cst.equals(edits.get(l))),
                "incomplete colony warning translation");
        checkText(edits.get(s.bridge), edits.get(s.suffix), edits.get(s.risk));
        edits.put(s.prefix, "");
    }

    /** Undo only the derived write on the re-parsed copy, before restoring ordinary sites. */
    static void restore(ClassNode observed) {
        if (!SOURCE.equals(observed.name)) return;
        var s = warning(observed);
        if (s.originals() == 3) {
            require(PREFIX.equals(s.prefix.cst), "unexpected unselected colony warning prefix");
            return;
        }
        require(s.originals() == 0 && "".equals(s.prefix.cst), "missing or invalid derived colony warning prefix");
        checkText((String) s.bridge.cst, (String) s.suffix.cst, (String) s.risk.cst);
        s.prefix.cst = PREFIX;
    }

    private static Sites warning(ClassNode node) {
        var targets = node.methods.stream().filter(m -> m.name.equals("createUI") && m.desc.equals("()V")).toList();
        require(targets.size() == 1 && targets.get(0).access == ACC_PUBLIC, "unexpected colony warning method");
        var code = ops(targets.get(0));
        require(code.size() == 422, "colony warning layout drift");
        var c = new Cursor(code, 134);
        c.call(INVOKESTATIC, MISC, "getClaimingFaction", "(Lcom/fs/starfarer/api/campaign/SectorEntityToken;)L" + FACTION + ";");
        c.var(ASTORE, 16).var(ALOAD, 16).jump(IFNULL, 231).var(FLOAD, 7);
        c.constant(20f); c.op(FSUB); c.call(INVOKESTATIC, TOOLTIP, "createAsUIElement", "(F)L" + TOOLTIP + ";");
        c.var(ASTORE, 15).var(ALOAD, 15).call(INVOKEVIRTUAL, TOOLTIP, "setParaInsigniaLarge", "()V");
        c.call(INVOKESTATIC, MISC, "getCommissionFaction", "()L" + FACTION + ";").var(ALOAD, 16).jump(IF_ACMPNE, 174);
        // Commission path stays intact. Verify both calls and its jump over the warning path.
        var commissionEnd = new Cursor(code, 171);
        commissionEnd.addPara().op(POP).jump(GOTO, 225);
        c = new Cursor(code, 174);
        c.var(ALOAD, 15).type(NEW, BUILDER).op(DUP);
        var prefix = c.string();
        c.call(INVOKESPECIAL, BUILDER, "<init>", "(" + STR + ")V");
        c.faction("getDisplayNameWithArticle", STR).append();
        var separator = c.string(); c.append();
        var suffix = c.string(); c.append();
        c.call(INVOKEVIRTUAL, BUILDER, "toString", "()" + STR).op(FCONST_0).faction("getBaseUIColor", COLOR);
        c.op(ICONST_1).type(ANEWARRAY, STRING).op(DUP).op(ICONST_0);
        c.faction("getDisplayNameWithArticleWithoutArticle", STR).op(AASTORE).addPara().var(ASTORE, 17);
        c.var(ALOAD, 17).op(ICONST_2).type(ANEWARRAY, STRING).op(DUP).op(ICONST_0);
        c.faction("getDisplayNameWithArticle", STR).op(AASTORE).op(DUP).op(ICONST_1);
        var risk = c.string(); c.op(AASTORE);
        c.call(INVOKEVIRTUAL, LABEL, "setHighlight", "([" + STR + ")V");
        c.var(ALOAD, 17).op(ICONST_2).type(ANEWARRAY, "java/awt/Color");
        c.op(DUP).op(ICONST_0).faction("getBaseUIColor", COLOR).op(AASTORE).op(DUP).op(ICONST_1);
        c.call(INVOKESTATIC, MISC, "getNegativeHighlightColor", "()" + COLOR).op(AASTORE);
        c.call(INVOKEVIRTUAL, LABEL, "setHighlightColors", "([" + COLOR + ")V");
        require(c.position == 225, "colony warning window size drift");
        return new Sites(prefix, separator, suffix, risk);
    }

    static void checkText(String bridge, String suffix, String risk) {
        require(!bridge.isBlank() && !suffix.isBlank() && !risk.isBlank(), "blank colony warning fragment");
        var text = bridge + suffix;
        require(text.indexOf(risk) >= 0 && text.indexOf(risk) == text.lastIndexOf(risk),
                "colony warning needs exactly one matching risk phrase");
    }

    private static final class Cursor {
        private final List<AbstractInsnNode> code;
        private int position;
        Cursor(List<AbstractInsnNode> code, int position) { this.code = code; this.position = position; }
        private void check(boolean condition) { require(condition, "colony warning unexpected instruction at " + (position - 1)); }
        Cursor op(int opcode) { check(code.get(position++).getOpcode() == opcode); return this; }
        Cursor var(int opcode, int slot) {
            check(code.get(position++) instanceof VarInsnNode v && v.getOpcode() == opcode && v.var == slot); return this;
        }
        Cursor type(int opcode, String desc) {
            check(code.get(position++) instanceof TypeInsnNode t && t.getOpcode() == opcode && t.desc.equals(desc)); return this;
        }
        Cursor jump(int opcode, int destination) {
            var insn = code.get(position++);
            check(insn instanceof JumpInsnNode && insn.getOpcode() == opcode);
            AbstractInsnNode next = ((JumpInsnNode) insn).label;
            while (next != null && next.getOpcode() < 0) next = next.getNext();
            check(next == code.get(destination)); return this;
        }
        LdcInsnNode string() {
            var insn = code.get(position++);
            check(insn instanceof LdcInsnNode l && l.cst instanceof String);
            return (LdcInsnNode) insn;
        }
        void constant(Object expected) {
            var insn = code.get(position++);
            check(insn instanceof LdcInsnNode l && expected.equals(l.cst));
        }
        Cursor addPara() {
            return call(INVOKEVIRTUAL, TOOLTIP, "addPara", "(" + STR + "F" + COLOR + "[" + STR + ")L" + LABEL + ";");
        }
        Cursor call(int opcode, String owner, String name, String desc) {
            check(code.get(position++) instanceof MethodInsnNode m && m.getOpcode() == opcode
                    && m.itf == (opcode == INVOKEINTERFACE) && m.owner.equals(owner) && m.name.equals(name) && m.desc.equals(desc));
            return this;
        }
        Cursor faction(String name, String desc) { return var(ALOAD, 16).call(INVOKEINTERFACE, FACTION, name, "()" + desc); }
        Cursor append() { return call(INVOKEVIRTUAL, BUILDER, "append", "(" + STR + ")L" + BUILDER + ";"); }
    }
}
