package org.fossic.starsector.preprocessing.v3;

import java.util.List;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.FrameNode;
import org.objectweb.asm.tree.InsnNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LabelNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TypeInsnNode;
import org.objectweb.asm.tree.VarInsnNode;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.require;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.requireStockShape;
import static org.objectweb.asm.Opcodes.*;

/** RC9 label-boundary patch for legend, default and Codex-only templates, and the dual-key suffix. */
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
    private static final String HELPER = "cn$codexShortcutText";
    private static final String HELPER_DESC = "(" + STR + ")" + STR;
    private static final String SUFFIX = "  %s open Codex";
    private static final String LEGEND = "Press %s to show legend";
    private static final String LEGEND_BACK = "Press %s to go back";
    private static final String DEFAULT = "Press %s for more info";
    private static final String DEFAULT_BACK = "Press %s to hide";
    private static final String CODEX_ONLY = "Press %s to open Codex";

    private CodexTooltipDisplayPatch() {}

    // The caller can run this read-only producer check before baking the tooltip class. It guards only
    // this producer's stores; same-text ordinary writes in other producers remain independent.
    static void checkProducer(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        identities(map, stock, overlay);
        var before = map.method(stock, PRODUCE, "(Z)V");
        var after = map.method(overlay, PRODUCE, "(Z)V");
        // The administrator patch also edits createImpl, well outside these consecutive stores.
        require(producerStoreOwners(before).equals(producerStoreOwners(after)), "Codex producer field owner drift");
    }

    private static List<String> producerStoreOwners(MethodNode method) {
        var bindings = ops(method);
        var expand = store(method, EXPAND, LEGEND, "#001461");
        var back = store(method, BACK, LEGEND_BACK, "#001462");
        require(bindings.indexOf(back) == bindings.indexOf(expand) + 3, "Codex producer template store order changed");
        return List.of(expand.owner, back.owner);
    }

    static void apply(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        identities(map, stock, overlay);
        require(overlay.methods.stream().noneMatch(m -> m.name.equals(HELPER)), "Codex tooltip already patched");
        var stockMake = map.method(stock, MAKE, VOID);
        var make = map.method(overlay, MAKE, VOID);
        var stockToggle = map.method(stock, TOGGLE, VOID);
        var toggle = map.method(overlay, TOGGLE, VOID);
        var stockAdd = map.method(stock, ADD_CODEX, VOID);
        var add = map.method(overlay, ADD_CODEX, VOID);
        shape(stockMake, make);
        shape(stockToggle, toggle);
        shape(stockAdd, add);
        for (var m : List.of(stockAdd, add)) guardCodexOnly(overlay.name, m);
        guardDefaults(stock, overlay);
        single(stock.name, stockMake, EXPAND);
        var initial = single(overlay.name, make, EXPAND);
        checkedToggle(stock.name, stockToggle);
        var sites = checkedToggle(overlay.name, toggle);

        // Same String stack shape at every insertion. The source fields and the original regex
        // invocations stay intact, including for any unmatched or already localized template.
        insert(make, initial, overlay.name);
        for (var site : List.of(sites.expand(), sites.back(), sites.dual())) insert(toggle, site, overlay.name);
        sites.suffix().cst = "  %s 打开数据百科";
        overlay.methods.add(buildHelper());
    }

    private static void identities(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        require(stock != overlay && map.source().equals(stock.name) && map.source().equals(overlay.name),
                "Codex class identity mismatch: " + map.intermediary());
    }

    private static void shape(MethodNode stock, MethodNode overlay) {
        requireStockShape(stock, overlay, ops(stock).size());
    }

    private static void guardDefaults(ClassNode stock, ClassNode overlay) {
        var ctors = stock.methods.stream().filter(m -> m.name.equals("<init>")
                && ops(m).stream().anyMatch(i -> literal(i, DEFAULT))).toList();
        require(ctors.size() == 1, "expected one RC9 default tooltip constructor");
        var before = ctors.get(0);
        var after = overlay.methods.stream().filter(m -> m.name.equals("<init>") && m.desc.equals(before.desc)).toList();
        require(after.size() == 1, "missing RC9 default tooltip constructor in ordinary overlay");
        shape(before, after.get(0));
        for (var m : List.of(before, after.get(0))) {
            store(m, EXPAND, DEFAULT, "#004633");
            store(m, BACK, DEFAULT_BACK, "#004634");
        }
    }

    private static void guardCodexOnly(String owner, MethodNode method) {
        var code = ops(method);
        var guards = 0;
        for (int i = 0; i + 6 < code.size(); i++) {
            if (local(code.get(i), ALOAD, 0) && field(code.get(i + 1), GETFIELD, owner, EXPAND)
                    && literal(code.get(i + 2), "Codex")
                    && call(code.get(i + 3), INVOKEVIRTUAL, STRING, "contains", "(Ljava/lang/CharSequence;)Z")
                    && code.get(i + 4) instanceof JumpInsnNode jump && jump.getOpcode() == IFEQ
                    && code.get(i + 5).getOpcode() == RETURN && nextOp(jump.label) == code.get(i + 6)) guards++;
        }
        require(guards == 1, "Codex predicate #004635 changed; keep stock contains(\"Codex\")");
        store(method, EXPAND, CODEX_ONLY, "#004636");
    }

    private static FieldInsnNode store(MethodNode method, String field, String text, String key) {
        var code = ops(method);
        FieldInsnNode store = null;
        for (int i = 2; i < code.size(); i++) {
            if (code.get(i) instanceof FieldInsnNode f && f.getOpcode() == PUTFIELD && f.name.equals(field)
                    && f.desc.equals(STR) && literal(code.get(i - 1), text) && local(code.get(i - 2), ALOAD, 0)) {
                require(store == null, "ambiguous Codex template store " + key + " in " + method.name);
                store = f;
            }
        }
        require(store != null, "Codex template " + key + " must retain its stock store in " + method.name);
        return store;
    }

    private record Sites(AbstractInsnNode expand, AbstractInsnNode back, AbstractInsnNode dual, LdcInsnNode suffix) {}

    private static Sites checkedToggle(String owner, MethodNode method) {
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
                "unexpected RC9 Codex dual-key template selection");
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
                "unexpected RC9 Codex dual-key format or key order");
        return new Sites(single(owner, method, EXPAND), single(owner, method, BACK), code.get(dual), suffix);
    }

    private static boolean cleanup(List<AbstractInsnNode> code, int at, String pattern) {
        return local(code.get(at), ALOAD, 1) && literal(code.get(at + 1), pattern) && literal(code.get(at + 2), "")
                && call(code.get(at + 3), INVOKEVIRTUAL, STRING, "replaceAll", "(" + STR + STR + ")" + STR)
                && local(code.get(at + 4), ASTORE, 1);
    }

    private static AbstractInsnNode single(String owner, MethodNode method, String template) {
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
        return site;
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

    private static void insert(MethodNode method, AbstractInsnNode site, String owner) {
        method.instructions.insert(site, new MethodInsnNode(INVOKESTATIC, owner, HELPER, HELPER_DESC, false));
    }

    private static MethodNode buildHelper() {
        var m = new MethodNode(ACC_PRIVATE | ACC_STATIC | ACC_SYNTHETIC, HELPER, HELPER_DESC, null, null);
        template(m, LEGEND, "按 %s 显示图例");
        template(m, LEGEND_BACK, "按 %s 返回");
        // Supporting default/Codex-only templates #004633–004634 and #004636. Count separately.
        template(m, DEFAULT, "按 %s 展开更多信息");
        template(m, DEFAULT_BACK, "按 %s 隐藏上述额外信息");
        template(m, CODEX_ONLY, "按 %s 打开数据百科");
        m.instructions.add(new VarInsnNode(ALOAD, 0));
        m.instructions.add(new InsnNode(ARETURN));
        m.maxLocals = 1;
        m.maxStack = 2;
        return m;
    }

    private static void template(MethodNode m, String source, String localized) {
        var next = new LabelNode();
        m.instructions.add(new LdcInsnNode(source));
        m.instructions.add(new VarInsnNode(ALOAD, 0));
        m.instructions.add(new MethodInsnNode(INVOKEVIRTUAL, STRING, "equals", "(Ljava/lang/Object;)Z", false));
        m.instructions.add(new JumpInsnNode(IFEQ, next));
        m.instructions.add(new LdcInsnNode(localized));
        m.instructions.add(new InsnNode(ARETURN));
        m.instructions.add(next);
        m.instructions.add(new FrameNode(F_SAME, 0, null, 0, null));
    }
}
