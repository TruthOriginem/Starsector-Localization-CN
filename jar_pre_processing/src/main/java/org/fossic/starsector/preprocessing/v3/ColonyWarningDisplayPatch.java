package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.require;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.requireStockShape;
import static org.objectweb.asm.Opcodes.*;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.util.List;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.Type;
import org.objectweb.asm.commons.GeneratorAdapter;
import org.objectweb.asm.commons.Method;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TypeInsnNode;
import org.objectweb.asm.tree.VarInsnNode;

/** RC9 colony warning, only the non-commission paragraph (#001942–#001945). */
final class ColonyWarningDisplayPatch {
    static final String OWNER = "shadow/starfarer_obf/class_000195";
    static final String TOOLTIP = "shadow/starfarer_obf/class_000532";
    static final String LABEL = "shadow/starfarer_obf/class_000481";
    // External runtime dependency in fs.common_obf.jar; this class is never rewritten.
    static final String RENDERER = "shadow/fs_common/colonyWarningRenderer";
    private static final String CREATE = "method_000336";
    private static final String HELPER = "cn$colonyWarningHighlights";
    private static final String SPANS = "cn$colonyWarningSpans";
    private static final String PREFIX = "该星系由";
    private static final String BRIDGE = "控制。在这里建立的殖民地很可能在";
    private static final String RISK = "短期内被摧毁";
    private static final String END = "。";
    private static final String STRING = "java/lang/String";
    private static final String STR = "Ljava/lang/String;";
    private static final String BUILDER = "java/lang/StringBuilder";
    private static final String COLOR = "Ljava/awt/Color;";
    private static final String FACTION = "com/fs/starfarer/api/campaign/FactionAPI";
    private static final String MISC = "com/fs/starfarer/api/util/Misc";
    private static final String SPANS_DESC = "(" + STR + "[" + STR + ")[I";

    private ColonyWarningDisplayPatch() {}

    static void apply(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        require(stock != overlay && OWNER.equals(map.intermediary()) && map.source().equals(stock.name)
                && map.source().equals(overlay.name), "colony warning owner mismatch");
        require(overlay.methods.stream().noneMatch(m -> m.name.equals(HELPER) || m.name.equals(SPANS)),
                "colony warning already patched");
        var refs = bindings(map);
        var original = map.method(stock, CREATE, "()V");
        var method = map.method(overlay, CREATE, "()V");
        requireStockShape(original, method, 422);
        shape(original, refs);
        var site = shape(method, refs);
        var helpers = helpers(overlay.name, refs);

        site.prefix.cst = PREFIX;
        site.separator.cst = BRIDGE;
        site.suffix.cst = RISK + END;
        site.risk.cst = RISK;
        method.instructions.set(site.search, new MethodInsnNode(INVOKESTATIC, overlay.name, HELPER,
                helpers.get(0).desc, false));
        overlay.methods.addAll(helpers);
    }

    /** Optional preflight for the pinned runtime jars, including the external renderer. Reads only. */
    static void checkDependencies(DisplayShadowMain.ResolvedClass map, ClassNode tooltip,
                                  ClassNode label, ClassNode renderer) {
        var r = bindings(map);
        for (var call : List.of(r.addPara, r.tooltipCreate, r.paraFont)) call.checkPublic(tooltip);
        for (var call : List.of(r.search, r.palette, r.clear, r.getRenderer)) call.checkPublic(label);
        for (var call : List.of(r.layout, r.mask, r.indices)) call.checkPublic(renderer);
        // The mapped mask/palette-index mutators must be direct, per-instance array stores.
        var mask = r.mask.checkPublic(renderer);
        var indices = r.indices.checkPublic(renderer);
        checkArrayStore(mask, renderer.name, "[Z");
        checkArrayStore(indices, renderer.name, "[I");
        var getLayout = ops(r.layout.checkPublic(renderer));
        require(getLayout.size() == 3 && getLayout.get(0) instanceof VarInsnNode v && v.getOpcode() == ALOAD
                && v.var == 0 && getLayout.get(1) instanceof FieldInsnNode f && f.getOpcode() == GETFIELD
                && f.owner.equals(renderer.name) && f.desc.equals(STR) && getLayout.get(2).getOpcode() == ARETURN,
                "colony warning renderer layout getter drift");
    }

    private static void checkArrayStore(MethodNode m, String owner, String desc) {
        var code = ops(m);
        require(code.size() == 4 && code.get(0) instanceof VarInsnNode v0 && v0.getOpcode() == ALOAD && v0.var == 0
                && code.get(1) instanceof VarInsnNode v1 && v1.getOpcode() == ALOAD && v1.var == 1
                && code.get(2) instanceof FieldInsnNode f && f.getOpcode() == PUTFIELD && f.owner.equals(owner)
                && f.desc.equals(desc) && code.get(3).getOpcode() == RETURN, "colony warning renderer array setter drift");
    }

    private static Refs bindings(DisplayShadowMain.ResolvedClass map) {
        var symbols = new DisplayShadowMain.Symbols(map.tree(), map.mid());
        var tooltip = symbols.owner(TOOLTIP);
        var label = symbols.owner(LABEL);
        var renderer = symbols.owner(RENDERER);
        return new Refs(
                Call.resolve(tooltip, "patch_colonyAddPara", "(" + STR + "F" + COLOR + "[" + STR + ")L" + LABEL + ";", INVOKEVIRTUAL),
                Call.resolve(tooltip, "patch_colonyCreateTooltip", "(F)L" + TOOLTIP + ";", INVOKESTATIC),
                Call.resolve(tooltip, "patch_colonyParaFont", "()V", INVOKEVIRTUAL),
                Call.resolve(label, "patch_colonyLabelSearch", "([" + STR + ")V", INVOKEVIRTUAL),
                Call.resolve(label, "patch_colonyLabelPalette", "([" + COLOR + ")V", INVOKEVIRTUAL),
                Call.resolve(label, "patch_colonyLabelClear", "(II)V", INVOKEVIRTUAL),
                Call.resolve(label, "patch_colonyLabelRenderer", "()L" + RENDERER + ";", INVOKEVIRTUAL),
                Call.resolve(renderer, "patch_colonyLayout", "()" + STR, INVOKEVIRTUAL),
                Call.resolve(renderer, "patch_colonyMask", "([Z)V", INVOKEVIRTUAL),
                Call.resolve(renderer, "patch_colonyPaletteIndices", "([I)V", INVOKEVIRTUAL));
    }

    private static Sites shape(MethodNode target, Refs refs) {
        var code = ops(target);
        var c = new Cursor(code, 134);
        c.call(INVOKESTATIC, MISC, "getClaimingFaction", "(Lcom/fs/starfarer/api/campaign/SectorEntityToken;)L" + FACTION + ";");
        c.var(ASTORE, 16).var(ALOAD, 16).jump(IFNULL, 231).var(FLOAD, 7);
        c.constant(20f); c.op(FSUB); c.call(refs.tooltipCreate);
        c.var(ASTORE, 15).var(ALOAD, 15).call(refs.paraFont);
        c.call(INVOKESTATIC, MISC, "getCommissionFaction", "()L" + FACTION + ";").var(ALOAD, 16).jump(IF_ACMPNE, 174);
        // Commission path stays intact. Verify both calls and its jump over the warning path.
        var commissionEnd = new Cursor(code, 171);
        commissionEnd.call(refs.addPara).op(POP).jump(GOTO, 225);
        c = new Cursor(code, 174);
        c.var(ALOAD, 15).type(NEW, BUILDER).op(DUP);
        var prefix = c.constant("This star system is claimed by ");
        c.call(INVOKESPECIAL, BUILDER, "<init>", "(" + STR + ")V");
        c.faction("getDisplayNameWithArticle", STR).append();
        var separator = c.constant(", "); c.append();
        var suffix = c.constant("and a colony established here would likely be eradicated in short order."); c.append();
        c.call(INVOKEVIRTUAL, BUILDER, "toString", "()" + STR).op(FCONST_0).faction("getBaseUIColor", COLOR);
        c.op(ICONST_1).type(ANEWARRAY, STRING).op(DUP).op(ICONST_0);
        c.faction("getDisplayNameWithArticleWithoutArticle", STR).op(AASTORE).call(refs.addPara).var(ASTORE, 17);
        c.var(ALOAD, 17).op(ICONST_2).type(ANEWARRAY, STRING).op(DUP).op(ICONST_0);
        c.faction("getDisplayNameWithArticle", STR).op(AASTORE).op(DUP).op(ICONST_1);
        var risk = c.constant("eradicated in short order"); c.op(AASTORE);
        int searchIndex = c.position;
        c.call(refs.search).var(ALOAD, 17).op(ICONST_2).type(ANEWARRAY, "java/awt/Color");
        c.op(DUP).op(ICONST_0).faction("getBaseUIColor", COLOR).op(AASTORE).op(DUP).op(ICONST_1);
        c.call(INVOKESTATIC, MISC, "getNegativeHighlightColor", "()" + COLOR).op(AASTORE).call(refs.palette);
        require(c.position == 225, "colony warning window size drift");
        return new Sites(prefix, separator, suffix, risk, (MethodInsnNode) code.get(searchIndex));
    }

    static List<MethodNode> helpers(String owner, DisplayShadowMain.ResolvedClass map) {
        return helpers(owner, bindings(map));
    }

    private static List<MethodNode> helpers(String owner, Refs refs) {
        return List.of(helper(owner, refs), spansRecipe());
    }

    private static MethodNode helper(String owner, Refs r) {
        var writer = new ClassWriter(ClassWriter.COMPUTE_FRAMES);
        writer.visit(V17, ACC_PUBLIC, owner, null, "java/lang/Object", null);
        var g = new GeneratorAdapter(ACC_PRIVATE | ACC_STATIC | ACC_SYNTHETIC,
                new Method(HELPER, "(L" + r.getRenderer.owner + ";[" + STR + ")V"), null, null, writer);
        var rendererType = Type.getObjectType(r.layout.owner);
        var arrays = Type.getType(java.util.Arrays.class);
        var intArray = Type.getType("[I"); var boolArray = Type.getType("[Z");
        int renderer = g.newLocal(rendererType);
        g.loadArg(0); r.getRenderer.emit(g); g.storeLocal(renderer);
        g.loadLocal(renderer); r.layout.emit(g);
        int layout = g.newLocal(Type.getType(String.class)); g.storeLocal(layout);
        g.loadLocal(layout); g.loadArg(1);
        g.invokeStatic(Type.getObjectType(owner), new Method(SPANS, SPANS_DESC));
        int spans = g.newLocal(intArray); g.storeLocal(spans);
        // Reset existing single-range state and invalidate the cache before supplying the private arrays.
        // The original setHighlightColors immediately follows and invalidates after their installation.
        g.loadArg(0); g.push(-1); g.push(-1); r.clear.emit(g);
        var done = g.newLabel();
        g.loadLocal(spans); g.ifNull(done);
        g.loadLocal(layout); g.invokeVirtual(Type.getType(String.class), new Method("length", "()I"));
        int length = g.newLocal(Type.INT_TYPE); g.storeLocal(length);
        int mask = g.newLocal(boolArray);
        g.loadLocal(length); g.newArray(Type.BOOLEAN_TYPE); g.storeLocal(mask);
        for (int offset : new int[]{0, 2}) {
            g.loadLocal(mask); loadSpan(g, spans, offset); g.push(true);
            g.invokeStatic(arrays, new Method("fill", "([ZIIZ)V"));
        }
        int paletteIndices = g.newLocal(intArray);
        g.loadLocal(length); g.newArray(Type.INT_TYPE); g.storeLocal(paletteIndices);
        g.loadLocal(paletteIndices); loadSpan(g, spans, 2); g.push(1);
        g.invokeStatic(arrays, new Method("fill", "([IIII)V"));
        g.loadLocal(renderer); g.loadLocal(mask); r.mask.emit(g);
        g.loadLocal(renderer); g.loadLocal(paletteIndices); r.indices.emit(g);
        g.mark(done); g.returnValue(); g.endMethod(); writer.visitEnd();
        return DisplayShadowMain.parse(new ClassReader(writer.toByteArray())).methods.get(0);
    }

    private static void loadSpan(GeneratorAdapter g, int local, int offset) {
        g.loadLocal(local); g.push(offset); g.arrayLoad(Type.INT_TYPE);
        g.loadLocal(local); g.push(offset + 1); g.arrayLoad(Type.INT_TYPE);
    }

    // Copy only this pure-JDK implementation, with javac's frames, into the target class at build time.
    // The game does not load this patch class and does not call reflection or a global renderer hook.
    private static MethodNode spansRecipe() {
        try (var in = ColonyWarningDisplayPatch.class.getResourceAsStream("ColonyWarningDisplayPatch.class")) {
            require(in != null, "missing colony warning span recipe");
            var recipe = DisplayShadowMain.parse(new ClassReader(in)).methods.stream()
                    .filter(m -> m.name.equals(SPANS) && m.desc.equals(SPANS_DESC)).findFirst().orElseThrow();
            recipe.access = ACC_PRIVATE | ACC_STATIC | ACC_SYNTHETIC;
            return recipe;
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    private static int[] cn$colonyWarningSpans(String layout, String[] highlights) {
        if (layout == null || highlights == null || highlights.length != 2 || highlights[0] == null
                || !RISK.equals(highlights[1])) return null;
        var name = highlights[0];
        int nameEnd = PREFIX.length() + name.length();
        int riskStart = nameEnd + BRIDGE.length();
        int riskEnd = riskStart + RISK.length();
        var expected = PREFIX + name + BRIDGE + RISK + END;
        int[] ranges = {0, 0, -1, -1};
        int p = 0, q = 0;
        // Match the whole paragraph in order. Name and risk are grammatical slots, not substring searches.
        // Offsets stay UTF-16 offsets into the renderer's actual laid-out string, including inserted LF/space.
        while (p < expected.length() || q < layout.length()) {
            while (p < expected.length() && Character.isWhitespace(expected.charAt(p))) p++;
            while (q < layout.length() && Character.isWhitespace(layout.charAt(q))) q++;
            if (p == expected.length() && q == layout.length()) break;
            if (p == expected.length() || q == layout.length() || expected.charAt(p) != layout.charAt(q)) return null;
            if (p >= PREFIX.length() && p < nameEnd) {
                if (ranges[1] == 0) ranges[0] = q;
                ranges[1] = q + 1;
            }
            if (p >= riskStart && p < riskEnd) {
                if (ranges[2] < 0) ranges[2] = q;
                ranges[3] = q + 1;
            }
            p++; q++;
        }
        return ranges[2] < 0 ? null : ranges;
    }

    private record Sites(LdcInsnNode prefix, LdcInsnNode separator, LdcInsnNode suffix, LdcInsnNode risk,
                         MethodInsnNode search) {}
    private record Refs(Call addPara, Call tooltipCreate, Call paraFont, Call search, Call palette, Call clear,
                        Call getRenderer, Call layout, Call mask, Call indices) {}
    private record Call(int opcode, String owner, String name, String desc) {
        static Call resolve(DisplayShadowMain.ResolvedClass clazz, String name, String desc, int opcode) {
            var member = clazz.tree().getClass(clazz.intermediary(), clazz.mid()).getMethod(name, desc, clazz.mid());
            require(member != null && member.getSrcName() != null && member.getSrcDesc() != null,
                    "missing colony warning Tiny method: " + clazz.intermediary() + "#" + name + desc);
            return new Call(opcode, clazz.source(), member.getSrcName(), member.getSrcDesc());
        }
        MethodNode checkPublic(ClassNode clazz) {
            require(clazz.name.equals(owner) && (clazz.access & ACC_PUBLIC) != 0, "colony warning call owner mismatch: " + owner);
            var methods = clazz.methods.stream().filter(m -> m.name.equals(name) && m.desc.equals(desc)).toList();
            require(methods.size() == 1 && (methods.get(0).access & ACC_PUBLIC) != 0
                    && ((methods.get(0).access & ACC_STATIC) != 0) == (opcode == INVOKESTATIC),
                    "colony warning call declaration mismatch: " + owner + "#" + name + desc);
            return methods.get(0);
        }
        void emit(GeneratorAdapter g) { g.visitMethodInsn(opcode, owner, name, desc, false); }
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
        LdcInsnNode constant(Object expected) {
            var insn = code.get(position++);
            check(insn instanceof LdcInsnNode l && expected.equals(l.cst)); return (LdcInsnNode) insn;
        }
        Cursor call(Call c) { return call(c.opcode, c.owner, c.name, c.desc); }
        Cursor call(int opcode, String owner, String name, String desc) {
            check(code.get(position++) instanceof MethodInsnNode m && m.getOpcode() == opcode
                    && m.itf == (opcode == INVOKEINTERFACE) && m.owner.equals(owner) && m.name.equals(name) && m.desc.equals(desc));
            return this;
        }
        Cursor faction(String name, String desc) { return var(ALOAD, 16).call(INVOKEINTERFACE, FACTION, name, "()" + desc); }
        Cursor append() { return call(INVOKEVIRTUAL, BUILDER, "append", "(" + STR + ")L" + BUILDER + ";"); }
    }
}
