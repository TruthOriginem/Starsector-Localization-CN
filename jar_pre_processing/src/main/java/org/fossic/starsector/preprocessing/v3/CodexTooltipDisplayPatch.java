package org.fossic.starsector.preprocessing.v3;

import java.util.List;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TypeInsnNode;
import org.objectweb.asm.tree.VarInsnNode;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.require;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.requireStockShape;
import static org.objectweb.asm.Opcodes.*;

/** RC10 template producers and the matching Codex-only predicate. No changes to key handling or formatting. */
final class CodexTooltipDisplayPatch {
    static final String OWNER = "shadow/starfarer_obf/class_000520";
    static final String PRODUCER_OWNER = "shadow/starfarer_obf/class_000149";
    private static final String MAKE = "patch_makeExpandable";
    private static final String ADD_CODEX = "patch_addCodexExpandability";
    private static final String TOGGLE = "method_000858";
    private static final String PRODUCE = "method_000267";
    private static final String VOID = "()V";
    private static final String EXPAND = "expandString";
    private static final String BACK = "unexpandString";
    private static final String KEY = "expandHotkeyStr";
    private static final String KEY2 = "expandHotkeyStr2";
    private static final String STR = "Ljava/lang/String;";
    private static final String STRING = "java/lang/String";
    private static final String BUILDER = "java/lang/StringBuilder";
    private static final String FORMAT = "(" + STR + "[Ljava/lang/Object;)" + STR;
    private static final String CODEX_CN = "数据百科";
    private static final String SUFFIX = "  %s open Codex";
    private static final String LEGEND = "Press %s to show legend";
    private static final String LEGEND_BACK = "Press %s to go back";
    private static final String DEFAULT = "Press %s for more info";
    private static final String DEFAULT_BACK = "Press %s to hide";
    private static final String CODEX_ONLY = "Press %s to open Codex";

    private CodexTooltipDisplayPatch() {}

    private record Templates(LdcInsnNode expand, LdcInsnNode back) {}
    private record CodexOnly(LdcInsnNode predicate, LdcInsnNode template) {}

    static void localizeProducer(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        identities(map, stock, overlay);
        require(PRODUCER_OWNER.equals(map.intermediary()), "unexpected Codex legend producer");
        // The administrator patch edits the same method outside these consecutive stores.
        legend(stock.name, map.method(stock, PRODUCE, "(Z)V"));
        var sites = legend(overlay.name, map.method(overlay, PRODUCE, "(Z)V"));
        sites.expand().cst = "按 %s 显示图例";
        sites.back().cst = "按 %s 返回";
    }

    private static Templates legend(String owner, MethodNode method) {
        var bindings = ops(method);
        var expand = store(owner, method, EXPAND, LEGEND, "#001461");
        var back = store(owner, method, BACK, LEGEND_BACK, "#001462");
        require(bindings.indexOf(back) == bindings.indexOf(expand) + 3, "Codex producer template store order changed");
        return new Templates(expand, back);
    }

    static void apply(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        identities(map, stock, overlay);
        require(OWNER.equals(map.intermediary()), "unexpected Codex tooltip owner");
        var stockMake = map.method(stock, MAKE, VOID);
        var make = map.method(overlay, MAKE, VOID);
        var stockToggle = map.method(stock, TOGGLE, VOID);
        var toggle = map.method(overlay, TOGGLE, VOID);
        var stockAdd = map.method(stock, ADD_CODEX, VOID);
        var add = map.method(overlay, ADD_CODEX, VOID);
        shape(stockMake, make);
        shape(stockToggle, toggle);
        shape(stockAdd, add);
        guardCodexOnly(stock.name, stockAdd);
        var codex = guardCodexOnly(overlay.name, add);
        var defaults = guardDefaults(stock, overlay);
        single(stock.name, stockMake, EXPAND);
        single(overlay.name, make, EXPAND);
        checkedToggle(stock.name, stockToggle);
        var suffix = checkedToggle(overlay.name, toggle);

        // Keep the contains predicate in lockstep with the template it recognizes on repeat calls.
        defaults.expand().cst = "按 %s 展开更多信息";
        defaults.back().cst = "按 %s 隐藏上述额外信息";
        codex.predicate().cst = CODEX_CN;
        codex.template().cst = "按 %s 打开" + CODEX_CN;
        suffix.cst = "  %s 打开" + CODEX_CN;
    }

    private static void identities(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        require(stock != overlay && map.source().equals(stock.name) && map.source().equals(overlay.name),
                "Codex class identity mismatch: " + map.intermediary());
    }

    private static void shape(MethodNode stock, MethodNode overlay) {
        requireStockShape(stock, overlay, ops(stock).size());
    }

    private static Templates guardDefaults(ClassNode stock, ClassNode overlay) {
        var ctors = stock.methods.stream().filter(m -> m.name.equals("<init>")
                && ops(m).stream().anyMatch(i -> literal(i, DEFAULT))).toList();
        require(ctors.size() == 1, "expected one RC10 default tooltip constructor");
        var before = ctors.get(0);
        var after = overlay.methods.stream().filter(m -> m.name.equals("<init>") && m.desc.equals(before.desc)).toList();
        require(after.size() == 1, "missing RC10 default tooltip constructor in ordinary overlay");
        shape(before, after.get(0));
        store(stock.name, before, EXPAND, DEFAULT, "#004633");
        store(stock.name, before, BACK, DEFAULT_BACK, "#004634");
        return new Templates(store(overlay.name, after.get(0), EXPAND, DEFAULT, "#004633"),
                store(overlay.name, after.get(0), BACK, DEFAULT_BACK, "#004634"));
    }

    private static CodexOnly guardCodexOnly(String owner, MethodNode method) {
        var code = ops(method);
        LdcInsnNode predicate = null;
        for (int i = 0; i + 6 < code.size(); i++) {
            if (local(code.get(i), ALOAD, 0) && field(code.get(i + 1), GETFIELD, owner, EXPAND)
                    && literal(code.get(i + 2), "Codex")
                    && call(code.get(i + 3), INVOKEVIRTUAL, STRING, "contains", "(Ljava/lang/CharSequence;)Z")
                    && code.get(i + 4) instanceof JumpInsnNode jump && jump.getOpcode() == IFEQ
                    && code.get(i + 5).getOpcode() == RETURN && nextOp(jump.label) == code.get(i + 6)) {
                require(predicate == null, "ambiguous Codex predicate #004635");
                predicate = (LdcInsnNode) code.get(i + 2);
            }
        }
        require(predicate != null, "Codex predicate #004635 changed");
        return new CodexOnly(predicate, store(owner, method, EXPAND, CODEX_ONLY, "#004636"));
    }

    private static LdcInsnNode store(String owner, MethodNode method, String field, String text, String key) {
        var code = ops(method);
        LdcInsnNode store = null;
        for (int i = 2; i < code.size(); i++) {
            if (field(code.get(i), PUTFIELD, owner, field) && literal(code.get(i - 1), text) && local(code.get(i - 2), ALOAD, 0)) {
                require(store == null, "ambiguous Codex template store " + key + " in " + method.name);
                store = (LdcInsnNode) code.get(i - 1);
            }
        }
        require(store != null, "Codex template " + key + " must retain its stock store in " + method.name);
        return store;
    }

    private static LdcInsnNode checkedToggle(String owner, MethodNode method) {
        var code = ops(method);
        var dual = -1;
        for (int i = 0; i + 14 < code.size(); i++) {
            if (cleanup(code, i, "Press ") && cleanup(code, i + 5, " to") && cleanup(code, i + 10, " for")) {
                require(dual == -1, "ambiguous Codex dual-key cleanup");
                dual = i;
            }
        }
        require(dual >= 0, "Codex cleanup #004671 changed; keep stock replaceAll patterns (Press , to, for)");
        // The two template field loads join at the ALOAD just before the first cleanup.
        require(dual >= 9 && local(code.get(dual - 9), ALOAD, 0)
                && field(code.get(dual - 8), GETFIELD, owner, EXPAND) && local(code.get(dual - 7), ASTORE, 1)
                && code.get(dual - 4) instanceof JumpInsnNode jump && jump.getOpcode() == IFEQ
                && nextOp(jump.label) == code.get(dual) && local(code.get(dual - 3), ALOAD, 0)
                && field(code.get(dual - 2), GETFIELD, owner, BACK) && local(code.get(dual - 1), ASTORE, 1),
                "unexpected RC10 Codex dual-key template selection");
        var suffixes = code.stream().filter(i -> literal(i, SUFFIX)).toList();
        require(suffixes.size() == 1, "Codex suffix #004672 already written or absent; rebuild ordinary overlay without it");
        var suffix = (LdcInsnNode) suffixes.get(0);
        int at = code.indexOf(suffix);
        require(at >= dual + 15 && at + 16 < code.size()
                && call(code.get(at + 1), INVOKEVIRTUAL, BUILDER, "append", "(" + STR + ")L" + BUILDER + ";")
                && call(code.get(at + 2), INVOKEVIRTUAL, BUILDER, "toString", "()" + STR)
                && code.get(at + 3).getOpcode() == ICONST_2 && type(code.get(at + 4), ANEWARRAY, "java/lang/Object")
                && keyArgument(code, at + 5, ICONST_0, owner, KEY) && keyArgument(code, at + 10, ICONST_1, owner, KEY2)
                && call(code.get(at + 15), INVOKESTATIC, STRING, "format", FORMAT),
                "unexpected RC10 Codex dual-key format or key order");
        single(owner, method, EXPAND);
        single(owner, method, BACK);
        return suffix;
    }

    private static boolean cleanup(List<AbstractInsnNode> code, int at, String pattern) {
        return local(code.get(at), ALOAD, 1) && literal(code.get(at + 1), pattern) && literal(code.get(at + 2), "")
                && call(code.get(at + 3), INVOKEVIRTUAL, STRING, "replaceAll", "(" + STR + STR + ")" + STR)
                && local(code.get(at + 4), ASTORE, 1);
    }

    private static void single(String owner, MethodNode method, String template) {
        var code = ops(method);
        AbstractInsnNode site = null;
        for (int i = 1; i + 8 < code.size(); i++) {
            if (local(code.get(i - 1), ALOAD, 0) && field(code.get(i), GETFIELD, owner, template)
                    && code.get(i + 1).getOpcode() == ICONST_1 && type(code.get(i + 2), ANEWARRAY, "java/lang/Object")
                    && keyArgument(code, i + 3, ICONST_0, owner, KEY)
                    && call(code.get(i + 8), INVOKESTATIC, STRING, "format", FORMAT)) {
                require(site == null, "ambiguous Codex single-key template: " + method.name + " / " + template);
                site = code.get(i);
            }
        }
        require(site != null, "missing Codex single-key format: " + method.name + " / " + template);
    }

    private static boolean keyArgument(List<AbstractInsnNode> code, int at, int index, String owner, String key) {
        return code.get(at).getOpcode() == DUP && code.get(at + 1).getOpcode() == index
                && local(code.get(at + 2), ALOAD, 0) && field(code.get(at + 3), GETFIELD, owner, key)
                && code.get(at + 4).getOpcode() == AASTORE;
    }

    private static boolean field(AbstractInsnNode n, int op, String owner, String name) {
        return n instanceof FieldInsnNode f && f.getOpcode() == op && f.owner.equals(owner) && f.name.equals(name) && f.desc.equals(STR);
    }

    private static boolean local(AbstractInsnNode n, int op, int index) {
        return n instanceof VarInsnNode v && v.getOpcode() == op && v.var == index;
    }

    private static boolean type(AbstractInsnNode n, int op, String name) {
        return n instanceof TypeInsnNode t && t.getOpcode() == op && t.desc.equals(name);
    }

    private static boolean literal(AbstractInsnNode n, String value) {
        return n instanceof LdcInsnNode ldc && value.equals(ldc.cst);
    }

    private static boolean call(AbstractInsnNode n, int op, String owner, String name, String desc) {
        return n instanceof MethodInsnNode m && m.getOpcode() == op && !m.itf && m.owner.equals(owner)
                && m.name.equals(name) && m.desc.equals(desc);
    }

    private static AbstractInsnNode nextOp(AbstractInsnNode n) {
        while (n != null && n.getOpcode() < 0) n = n.getNext();
        return n;
    }
}
