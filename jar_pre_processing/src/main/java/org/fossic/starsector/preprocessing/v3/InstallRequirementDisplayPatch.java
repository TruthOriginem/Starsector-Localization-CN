package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.parse;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.require;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.requireStockShape;
import static org.objectweb.asm.Opcodes.*;

import java.io.IOException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Set;
import org.fossic.starsector.preprocessing.FrameSupport;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.Type;
import org.objectweb.asm.commons.GeneratorAdapter;
import org.objectweb.asm.commons.Method;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.FrameNode;
import org.objectweb.asm.tree.IincInsnNode;
import org.objectweb.asm.tree.InsnList;
import org.objectweb.asm.tree.InsnNode;
import org.objectweb.asm.tree.IntInsnNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TypeInsnNode;
import org.objectweb.asm.tree.VarInsnNode;
import org.objectweb.asm.tree.analysis.Analyzer;
import org.objectweb.asm.tree.analysis.AnalyzerException;
import org.objectweb.asm.tree.analysis.BasicInterpreter;
import org.objectweb.asm.tree.analysis.BasicValue;

/** RC9 Windows: display-only projection for legacy API keys #001430–#001442. */
final class InstallRequirementDisplayPatch {
    static final String OWNER = "shadow/starfarer_api/class_000010";
    static final String SOURCE = "com/fs/starfarer/api/campaign/impl/items/GenericSpecialItemPlugin";
    static final String TARGET = "method_000017";
    static final String INDUSTRY = "com/fs/starfarer/api/campaign/econ/Industry";
    static final String EFFECT = "com/fs/starfarer/api/impl/campaign/econ/impl/InstallableItemEffect";
    static final String REPO = "com/fs/starfarer/api/impl/campaign/econ/impl/ItemEffectsRepo";
    static final String TOOLTIP = "com/fs/starfarer/api/ui/TooltipMakerAPI";
    static final String LABEL = "com/fs/starfarer/api/ui/LabelAPI";
    static final String UI_ELEMENT_PRODUCER = "com/fs/starfarer/ui/impl/StandardTooltipV2Expandable$8";
    static final String CARGO_PRODUCER = "com/fs/starfarer/campaign/ui/trade/CargoDataGridView$1";
    static final String PLANET_SEARCH_PRODUCER = "com/fs/starfarer/campaign/ui/intel/OooO$4";
    private static final List<String> PRODUCERS = List.of(UI_ELEMENT_PRODUCER, CARGO_PRODUCER, PLANET_SEARCH_PRODUCER);
    static final String DESC = "(L" + INDUSTRY + ";L" + EFFECT + ";L" + TOOLTIP + ";ZF)V";
    private static final String MISC = "com/fs/starfarer/api/util/Misc";
    private static final String LIST = "java/util/List";
    private static final String STR = "Ljava/lang/String;";
    private static final String STRINGS = "[" + STR;
    private static final String BUILDER = "java/lang/StringBuilder";
    private static final String APPEND = "(" + STR + ")L" + BUILDER + ";";
    private static final String RANGE_PREFIX = "coronal hypershunt within ";
    private static final String RANGE_SUFFIX = " light-years";
    private static final String COLOR = "Ljava/awt/Color;";
    private static final String RANGE_FIELD = "CORONAL_TAP_RANGE";
    private static final String RECIPE_OWNER = Type.getInternalName(InstallRequirementDisplayPatch.class);
    private static final String DISPLAY = "cn$installRequirementDisplay";
    private static final String INIT = "cn$installReqRanges";
    private static final String APPEND_DISPLAY = "cn$installReqAppendDisplay";
    private static final String DELTA = "cn$installReqFirstDelta";
    private static final String PUBLIC_TERMS = "cn$installReqPublicTerms";
    private static final String RECORD = "cn$installReqRecord";
    private static final String GUARD = "cn$installReqCheckFirst";
    private static final String PROJECT = "cn$installReqProject";
    private static final String MASK = "cn$installReqMask";
    private static final String PAINT = "cn$installReqPaint";
    private static final String DISPLAY_DESC = "(" + STR + ")" + STR;
    private static final String INIT_DESC = "(L" + TOOLTIP + ";I)[I";
    private static final String APPEND_DISPLAY_DESC = "(" + STR + "[I)" + STR;
    private static final String DELTA_DESC = "(" + STR + "[I" + STRINGS + ")I";
    private static final String PUBLIC_TERMS_DESC = "(" + STR + "[I" + STRINGS + ")" + STRINGS;
    private static final String RECORD_DESC = "(" + STR + STR + "I[I)V";
    private static final String FIRST_DESC = "(" + STR + STR + "[I)V";
    private static final String PROJECT_DESC = "(" + STR + STR + "[I" + STRINGS + ")[I";
    private static final String MASK_DESC = "([I)[Z";
    private static final String PAINT_DESC = "(L" + LABEL + ";" + STRINGS + STR + "[I)V";
    private static final String ADD_PARA_ARGS = "(" + STR + COLOR + "F)";
    private static final int HELPER_ACCESS = ACC_PRIVATE | ACC_STATIC | ACC_SYNTHETIC;
    private static final Set<String> RECIPE_NAMES = Set.of(DISPLAY, APPEND_DISPLAY, RECORD, GUARD, DELTA, PROJECT, MASK, PUBLIC_TERMS);

    private InstallRequirementDisplayPatch() {}

    static void apply(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay, NativeUi ui)
            throws IOException {
        require(ui != null, "install requirement native UI preflight required");
        require(stock != overlay && OWNER.equals(map.intermediary()) && SOURCE.equals(map.source())
                        && SOURCE.equals(stock.name) && SOURCE.equals(overlay.name), "install requirement owner mismatch");
        require(overlay.methods.stream().noneMatch(m -> RECIPE_NAMES.contains(m.name) || m.name.equals(PAINT) || m.name.equals(INIT)),
                "install requirement already patched");
        var original = map.method(stock, TARGET, DESC);
        var target = map.method(overlay, TARGET, DESC);
        requireStockShape(original, target, 123);
        shape(original);
        var code = shape(target);
        var helpers = recipes();
        helpers.add(rangeInitializer(ui));
        helpers.add(bridge(ui));
        capture(target, code);
        overlay.methods.addAll(helpers);
    }

    private static void capture(MethodNode target, List<AbstractInsnNode> code) {
        int ranges = target.maxLocals;
        var instructions = target.instructions;
        // The palette local is assigned before all later branch targets. Preserve existing frame types.
        var frames = new LinkedHashMap<FrameNode, FrameNode>();
        for (var i = code.get(23).getNext(); i != null; i = i.getNext()) {
            if (!(i instanceof FrameNode frame)) continue;
            var state = FrameSupport.expandAt(SOURCE, target, frame);
            var locals = new ArrayList<>(state.locals());
            while (FrameSupport.slots(locals) < ranges) locals.add(TOP);
            require(FrameSupport.slots(locals) == ranges, "install requirement range local drift");
            locals.add("[I");
            frames.put(frame, new FrameSupport.State(locals, state.stack()).fullFrame());
        }
        frames.forEach(instructions::set);
        target.maxLocals++;
        var init = new InsnList();
        init.add(new VarInsnNode(ALOAD, 2));
        init.add(new VarInsnNode(ALOAD, 7));
        init.add(new InsnNode(ARRAYLENGTH));
        init.add(call(INIT, INIT_DESC));
        init.add(new VarInsnNode(ASTORE, ranges));
        instructions.insert(code.get(23), init);

        // Only translate the value on the stack for append; slot 10 still has the original English key.
        instructions.insertBefore(code.get(42), new VarInsnNode(ALOAD, ranges));
        instructions.insertBefore(code.get(42), call(APPEND_DISPLAY, APPEND_DISPLAY_DESC));
        var record = new InsnList();
        record.add(new InsnNode(DUP));
        record.add(new VarInsnNode(ALOAD, 9)); // before append
        record.add(new VarInsnNode(ILOAD, 8)); // the original palette slot
        record.add(new VarInsnNode(ALOAD, ranges));
        record.add(call(RECORD, RECORD_DESC));
        instructions.insertBefore(code.get(46), record);

        var first = new InsnList();
        first.add(new InsnNode(DUP));
        first.add(new VarInsnNode(ALOAD, 9)); // trimmed paragraph before ucFirst
        first.add(new VarInsnNode(ALOAD, ranges));
        first.add(call(GUARD, FIRST_DESC));
        instructions.insertBefore(code.get(77), first);

        // Keep the stock List.toArray and palette assignment. Replace only the substring search.
        var search = code.get(116);
        instructions.insertBefore(search, new VarInsnNode(ALOAD, 9));
        instructions.insertBefore(search, new VarInsnNode(ALOAD, ranges));
        instructions.set(search, call(PAINT, PAINT_DESC));
        target.maxStack = Math.max(target.maxStack, 5);
    }

    private static MethodInsnNode call(String name, String desc) {
        return new MethodInsnNode(INVOKESTATIC, SOURCE, name, desc, false);
    }

    private static List<AbstractInsnNode> shape(MethodNode method) {
        require(method.name.equals("addReqsSection") && method.desc.equals(DESC)
                        && method.access == (ACC_PUBLIC | ACC_STATIC) && method.tryCatchBlocks.isEmpty(),
                "unexpected install requirement method");
        var code = ops(method);
        require(code.size() == 123 && method.maxLocals == 12, "install requirement RC9 layout drift");
        String getter = "(L" + INDUSTRY + ";)Ljava/util/List;";
        invocation(code, 2, INVOKEINTERFACE, EFFECT, "getRequirements", getter);
        invocation(code, 6, INVOKEINTERFACE, EFFECT, "getUnmetRequirements", getter);
        local(code, 3, ASTORE, 5);
        local(code, 7, ASTORE, 6);
        branch(code, 9, IFNONNULL, 14);
        branch(code, 15, IFNONNULL, 20);
        local(code, 20, ALOAD, 5);
        invocation(code, 21, INVOKEINTERFACE, LIST, "size", "()I");
        type(code, 22, ANEWARRAY, "java/awt/Color");
        local(code, 23, ASTORE, 7);
        opcode(code, 24, ICONST_0);
        local(code, 25, ISTORE, 8);
        local(code, 27, ASTORE, 9);
        local(code, 28, ALOAD, 5);
        invocation(code, 29, INVOKEINTERFACE, LIST, "iterator", "()Ljava/util/Iterator;");
        local(code, 30, ASTORE, 11);
        branch(code, 31, GOTO, 61);
        local(code, 32, ALOAD, 11);
        invocation(code, 33, INVOKEINTERFACE, "java/util/Iterator", "next", "()Ljava/lang/Object;");
        type(code, 34, CHECKCAST, "java/lang/String");
        local(code, 35, ASTORE, 10);
        type(code, 36, NEW, BUILDER);
        opcode(code, 37, DUP);
        local(code, 38, ALOAD, 9);
        invocation(code, 39, INVOKESTATIC, "java/lang/String", "valueOf", "(Ljava/lang/Object;)" + STR);
        invocation(code, 40, INVOKESPECIAL, BUILDER, "<init>", "(" + STR + ")V");
        local(code, 41, ALOAD, 10);
        invocation(code, 42, INVOKEVIRTUAL, BUILDER, "append", APPEND);
        literal(code, 26, "");
        literal(code, 43, ", ");
        invocation(code, 44, INVOKEVIRTUAL, BUILDER, "append", APPEND);
        invocation(code, 45, INVOKEVIRTUAL, BUILDER, "toString", "()" + STR);
        local(code, 46, ASTORE, 9);
        local(code, 47, ALOAD, 6);
        local(code, 48, ALOAD, 10);
        invocation(code, 49, INVOKEINTERFACE, LIST, "contains", "(Ljava/lang/Object;)Z");
        branch(code, 50, IFEQ, 56);
        local(code, 51, ALOAD, 7);
        local(code, 52, ILOAD, 8);
        invocation(code, 53, INVOKESTATIC, MISC, "getNegativeHighlightColor", "()Ljava/awt/Color;");
        opcode(code, 54, AASTORE);
        branch(code, 55, GOTO, 60);
        local(code, 56, ALOAD, 7);
        local(code, 57, ILOAD, 8);
        invocation(code, 58, INVOKESTATIC, MISC, "getBasePlayerColor", "()Ljava/awt/Color;");
        opcode(code, 59, AASTORE);
        require(code.get(60) instanceof IincInsnNode inc && inc.var == 8 && inc.incr == 1,
                "install requirement palette slot increment drift");
        local(code, 61, ALOAD, 11);
        invocation(code, 62, INVOKEINTERFACE, "java/util/Iterator", "hasNext", "()Z");
        branch(code, 63, IFNE, 32);
        local(code, 64, ALOAD, 9);
        invocation(code, 65, INVOKEVIRTUAL, "java/lang/String", "isEmpty", "()Z");
        branch(code, 66, IFNE, 122);
        local(code, 67, ALOAD, 9);
        opcode(code, 68, ICONST_0);
        local(code, 69, ALOAD, 9);
        invocation(code, 70, INVOKEVIRTUAL, "java/lang/String", "length", "()I");
        opcode(code, 71, ICONST_2);
        opcode(code, 72, ISUB);
        invocation(code, 73, INVOKEVIRTUAL, "java/lang/String", "substring", "(II)" + STR);
        local(code, 74, ASTORE, 9);
        local(code, 75, ALOAD, 9);
        invocation(code, 76, INVOKESTATIC, MISC, "ucFirst", DISPLAY_DESC);
        local(code, 77, ASTORE, 9);
        local(code, 78, ALOAD, 5);
        opcode(code, 79, ICONST_0);
        local(code, 80, ALOAD, 5);
        opcode(code, 81, ICONST_0);
        invocation(code, 82, INVOKEINTERFACE, LIST, "get", "(I)Ljava/lang/Object;");
        type(code, 83, CHECKCAST, "java/lang/String");
        invocation(code, 84, INVOKESTATIC, MISC, "ucFirst", DISPLAY_DESC);
        invocation(code, 85, INVOKEINTERFACE, LIST, "set", "(ILjava/lang/Object;)Ljava/lang/Object;");
        opcode(code, 86, POP);
        local(code, 89, ILOAD, 3);
        branch(code, 90, IFEQ, 101);
        local(code, 101, ALOAD, 2);
        local(code, 102, ALOAD, 9);
        invocation(code, 105, INVOKEINTERFACE, TOOLTIP, "addPara", "(" + STR + "Ljava/awt/Color;F)L" + LABEL + ";");
        local(code, 106, ASTORE, 11);
        local(code, 107, ALOAD, 11);
        local(code, 108, ALOAD, 7);
        invocation(code, 109, INVOKEINTERFACE, LABEL, "setHighlightColors", "([Ljava/awt/Color;)V");
        local(code, 110, ALOAD, 11);
        local(code, 111, ALOAD, 5);
        opcode(code, 112, ICONST_0);
        type(code, 113, ANEWARRAY, "java/lang/String");
        invocation(code, 114, INVOKEINTERFACE, LIST, "toArray", "([Ljava/lang/Object;)[Ljava/lang/Object;");
        type(code, 115, CHECKCAST, STRINGS);
        invocation(code, 116, INVOKEINTERFACE, LABEL, "setHighlight", "(" + STRINGS + ")V");
        local(code, 117, ILOAD, 3);
        branch(code, 118, IFEQ, 122);
        opcode(code, 122, RETURN);
        return code;
    }

    private static void opcode(List<AbstractInsnNode> code, int i, int op) {
        require(code.get(i).getOpcode() == op, "unexpected install requirement opcode @" + i);
    }

    private static void local(List<AbstractInsnNode> code, int i, int op, int var) {
        require(code.get(i) instanceof VarInsnNode v && v.getOpcode() == op && v.var == var,
                "unexpected install requirement local @" + i);
    }

    private static void type(List<AbstractInsnNode> code, int i, int op, String name) {
        require(code.get(i) instanceof TypeInsnNode t && t.getOpcode() == op && t.desc.equals(name),
                "unexpected install requirement type @" + i);
    }

    private static void literal(List<AbstractInsnNode> code, int i, String value) {
        require(code.get(i) instanceof LdcInsnNode l && value.equals(l.cst),
                "unexpected install requirement literal @" + i);
    }

    private static void invocation(List<AbstractInsnNode> code, int i, int op, String owner, String name, String desc) {
        require(code.get(i) instanceof MethodInsnNode m && m.getOpcode() == op && m.owner.equals(owner)
                        && m.name.equals(name) && m.desc.equals(desc) && m.itf == (op == INVOKEINTERFACE),
                "unexpected install requirement call @" + i);
    }

    private static void branch(List<AbstractInsnNode> code, int i, int op, int target) {
        require(code.get(i) instanceof JumpInsnNode jump && jump.getOpcode() == op
                        && nextOp(jump.label) == code.get(target), "unexpected install requirement branch @" + i);
    }

    private static AbstractInsnNode nextOp(AbstractInsnNode node) {
        while (node != null && node.getOpcode() < 0) node = node.getNext();
        return node;
    }

    private static List<MethodNode> recipes() throws IOException {
        try (var in = InstallRequirementDisplayPatch.class.getResourceAsStream("InstallRequirementDisplayPatch.class")) {
            require(in != null, "missing install requirement recipes");
            var methods = new ArrayList<>(parse(new ClassReader(in)).methods.stream()
                    .filter(m -> RECIPE_NAMES.contains(m.name)).toList());
            require(methods.size() == RECIPE_NAMES.size(), "missing install requirement recipe method");
            int rewrites = 0;
            for (var method : methods) {
                method.access = HELPER_ACCESS;
                method.localVariables = null;
                for (var insn : method.instructions.toArray()) {
                    if (!(insn instanceof MethodInsnNode invoke) || !RECIPE_OWNER.equals(invoke.owner)) continue;
                    if (invoke.getOpcode() == INVOKESTATIC && RECIPE_NAMES.contains(invoke.name)) {
                        invoke.owner = SOURCE;
                        continue;
                    }
                    require(method.name.equals(DISPLAY) && invoke.getOpcode() == INVOKESTATIC
                                    && invoke.name.equals("liveRangeKey") && invoke.desc.equals("()" + STR),
                            "recipe references build-time code: " + invoke.name);
                    method.instructions.set(insn, new FieldInsnNode(GETSTATIC, REPO, RANGE_FIELD, STR));
                    rewrites++;
                }
            }
            require(rewrites == 1, "install requirement live English range binding drift");
            return methods;
        }
    }

    // The compiler emits these self-contained recipes; only the liveRangeKey call is rebound at bake time.
    private static String liveRangeKey() {
        throw new AssertionError("build-time recipe stub");
    }

    private static String cn$installRequirementDisplay(String raw) {
        if (raw == null) return null;
        switch (raw) {
            case "not a gas giant", "Not a gas giant": return "非气态巨行星";
            case "not habitable", "Not habitable": return "不宜居住";
            case "habitable", "Habitable": return "宜居";
            case "gas giant", "Gas giant": return "气态巨行星";
            case "no atmosphere", "No atmosphere": return "没有大气层";
            case "no extreme weather", "No extreme weather": return "没有极端气候";
            case "no extreme tectonic activity", "No extreme tectonic activity": return "没有极端构造活动性";
            case "no transplutonic ore deposits", "No transplutonic ore deposits": return "无稀有矿石矿床";
            case "no volatiles deposits", "No volatiles deposits": return "无挥发物储量";
            case "hot or extreme heat", "Hot or extreme heat": return "炎热或极端炎热";
            case "cold or extreme cold", "Cold or extreme cold": return "寒冷或极端寒冷";
            default: break;
        }
        String canonical;
        if (raw.startsWith(RANGE_PREFIX)) canonical = raw;
        else if (raw.startsWith("Coronal hypershunt within ")) canonical = RANGE_PREFIX + raw.substring(RANGE_PREFIX.length());
        else return raw;
        if (!canonical.endsWith(RANGE_SUFFIX) || canonical.length() <= RANGE_PREFIX.length() + RANGE_SUFFIX.length()
                || !canonical.equals(liveRangeKey())) return raw;
        String digits = canonical.substring(RANGE_PREFIX.length(), canonical.length() - RANGE_SUFFIX.length());
        try {
            // Exact canonical digits from the live English key, not the independently mutable threshold.
            if (Integer.toString(Integer.parseInt(digits)).equals(digits)) return "星冕分流器在 " + digits + " 光年以内";
        } catch (NumberFormatException ignored) {
            // A non-stock-looking custom key keeps its spelling.
        }
        return raw;
    }

    private static String cn$installReqAppendDisplay(String raw, int[] ranges) {
        return ranges == null ? raw : cn$installRequirementDisplay(raw);
    }

    private static void cn$installReqRecord(String after, String before, int index, int[] ranges) {
        if (ranges == null || index < 0 || index >= ranges.length / 2) return;
        ranges[index * 2] = before.length();
        ranges[index * 2 + 1] = after.length() - 2; // exclude only the append's delimiter
    }

    private static void cn$installReqCheckFirst(String after, String before, int[] ranges) {
        // The checked stock call may expand e.g. ß -> SS. Do not trust offsets if the suffix changed.
        if (ranges != null && ranges.length > 0 && (after == null || before == null
                || (before.isEmpty() ? !after.isEmpty() : after.length() < before.length()
                || !after.endsWith(before.substring(1))))) ranges[0] = -1;
    }

    private static int cn$installReqFirstDelta(String body, int[] ranges, String[] terms) {
        if (body == null || ranges == null || terms == null || ranges.length < 2
                || (ranges.length & 1) != 0 || ranges.length / 2 != terms.length) return -1;
        int prior = ranges[ranges.length - 1];
        if (prior < 0 || prior > body.length()) return -1;
        int firstDelta = body.length() - prior;
        for (int i = 0; i < ranges.length; i += 2) {
            int start = ranges[i], end = ranges[i + 1];
            if (start < 0 || end < start || end > prior) return -1;
            if (i == 0) {
                if (start != 0 || (end == 0 && firstDelta != 0)) return -1;
            } else {
                int previousEnd = ranges[i - 1];
                if (start - previousEnd != 2 || !body.startsWith(", ", previousEnd + firstDelta)) return -1;
            }
        }
        return firstDelta;
    }

    private static String[] cn$installReqPublicTerms(String body, int[] ranges, String[] terms) {
        int delta = cn$installReqFirstDelta(body, ranges, terms);
        if (delta < 0) return terms; // Includes the untouched Mod path, with the original array identity.
        var visible = terms.clone();
        for (int i = 0; i < visible.length; i++) {
            if (visible[i] == null || visible[i].isEmpty()) continue;
            int start = i == 0 ? 0 : ranges[2 * i] + delta;
            visible[i] = body.substring(start, ranges[2 * i + 1] + delta);
        }
        return visible;
    }

    private static int[] cn$installReqProject(String body, String layout, int[] ranges, String[] terms) {
        if (layout == null) return null;
        int firstDelta = cn$installReqFirstDelta(body, ranges, terms);
        if (firstDelta < 0) return null;
        int[] palette = new int[layout.length()];
        Arrays.fill(palette, -1);
        int segment = 0, p = 0, q = 0;
        // Align the entire paragraph by UTF-16 offsets. Only layout whitespace may move or disappear.
        while (true) {
            while (p < body.length() && Character.isWhitespace(body.charAt(p))) p++;
            while (q < layout.length() && Character.isWhitespace(layout.charAt(q))) q++;
            if (p == body.length() && q == layout.length()) return palette;
            if (p == body.length() || q == layout.length() || body.charAt(p) != layout.charAt(q)) return null;
            while (segment < terms.length && p >= ranges[2 * segment + 1] + firstDelta) segment++;
            if (segment < terms.length && terms[segment] != null && !terms[segment].isEmpty()
                    && (segment == 0 || p >= ranges[2 * segment] + firstDelta)) palette[q] = segment;
            p++;
            q++;
        }
    }

    private static boolean[] cn$installReqMask(int[] palette) {
        var result = new boolean[palette.length];
        for (int i = 0; i < palette.length; i++) {
            if (palette[i] >= 0) result[i] = true;
            else palette[i] = 0;
        }
        return result;
    }

    private static MethodNode rangeInitializer(NativeUi ui) {
        var cls = Type.getType(Class.class);
        var loader = Type.getType(ClassLoader.class);
        var base = Type.getObjectType(ui.tooltip);
        var w = new ClassWriter(ClassWriter.COMPUTE_FRAMES);
        w.visit(V17, ACC_PUBLIC, SOURCE, null, "java/lang/Object", null);
        var g = new GeneratorAdapter(HELPER_ACCESS, new Method(INIT, INIT_DESC), null, null, w);
        g.visitCode();
        var reject = g.newLabel();
        var allow = g.newLabel();
        g.loadArg(0); g.ifNull(reject);
        int actual = g.newLocal(cls);
        g.loadArg(0); g.invokeVirtual(Type.getType(Object.class), new Method("getClass", "()Ljava/lang/Class;"));
        g.storeLocal(actual);
        g.loadLocal(actual); g.invokeVirtual(cls, new Method("getSuperclass", "()Ljava/lang/Class;"));
        g.push(base); g.ifCmp(cls, GeneratorAdapter.NE, reject);
        // The concrete stock classes are package-private. Compare exact binary names in the native
        // defining loader, without linking them as class literals or admitting Mod subclasses.
        var getLoader = new Method("getClassLoader", "()Ljava/lang/ClassLoader;");
        g.loadLocal(actual); g.invokeVirtual(cls, getLoader);
        g.push(base); g.invokeVirtual(cls, getLoader); g.ifCmp(loader, GeneratorAdapter.NE, reject);
        int name = g.newLocal(Type.getType(String.class));
        g.loadLocal(actual); g.invokeVirtual(cls, new Method("getName", "()" + STR)); g.storeLocal(name);
        for (String producer : PRODUCERS) {
            g.push(producer.replace('/', '.')); g.loadLocal(name);
            g.invokeVirtual(Type.getType(String.class), new Method("equals", "(Ljava/lang/Object;)Z"));
            g.ifZCmp(GeneratorAdapter.NE, allow);
        }
        g.mark(reject); g.visitInsn(ACONST_NULL); g.returnValue();
        g.mark(allow); g.loadArg(1); g.push(2); g.math(GeneratorAdapter.MUL, Type.INT_TYPE);
        g.newArray(Type.INT_TYPE); g.returnValue();
        g.endMethod(); w.visitEnd();
        return parse(new ClassReader(w.toByteArray())).methods.get(0);
    }

    private static MethodNode bridge(NativeUi ui) {
        var lt = Type.getObjectType(ui.label);
        var rt = Type.getObjectType(ui.renderer);
        var ints = Type.getType("[I");
        var bools = Type.getType("[Z");
        var c = Type.getType(Class.class);
        var object = Type.getType(Object.class);
        var getClass = new Method("getClass", "()Ljava/lang/Class;");
        var w = new ClassWriter(ClassWriter.COMPUTE_FRAMES);
        w.visit(V17, ACC_PUBLIC, SOURCE, null, "java/lang/Object", null);
        var g = new GeneratorAdapter(HELPER_ACCESS, new Method(PAINT, PAINT_DESC), null, null, w);
        g.visitCode();
        var done = g.newLabel();
        var fallback = g.newLabel();
        g.loadArg(3); g.ifNull(fallback);
        g.loadArg(0); g.ifNull(fallback);
        g.loadArg(0); g.invokeVirtual(object, getClass); g.push(lt); g.ifCmp(c, GeneratorAdapter.NE, fallback);
        int instance = g.newLocal(lt);
        g.loadArg(0); g.checkCast(lt); g.storeLocal(instance);
        int render = g.newLocal(rt);
        g.loadLocal(instance);
        g.invokeVirtual(lt, ui.getRenderer);
        g.storeLocal(render);
        g.loadLocal(render); g.ifNull(fallback);
        g.loadLocal(render); g.invokeVirtual(object, getClass); g.push(rt); g.ifCmp(c, GeneratorAdapter.NE, fallback);
        int palette = g.newLocal(ints);
        int mask = g.newLocal(bools);
        g.loadArg(2);
        g.loadLocal(render); g.invokeVirtual(rt, ui.layout);
        g.loadArg(3);
        g.loadArg(1);
        g.invokeStatic(Type.getObjectType(SOURCE), new Method(PROJECT, PROJECT_DESC));
        g.storeLocal(palette);
        // Clears old single-range/mask and invalidates just this label's GL list; does not touch its palette.
        g.loadLocal(instance); g.push(-1); g.push(-1);
        g.invokeVirtual(lt, ui.clear);
        var valid = g.newLabel();
        g.loadLocal(palette); g.ifNonNull(valid);
        g.loadLocal(render); g.visitInsn(ACONST_NULL); g.invokeVirtual(rt, ui.indices);
        g.goTo(done);
        g.mark(valid);
        g.loadLocal(palette); g.invokeStatic(Type.getObjectType(SOURCE), new Method(MASK, MASK_DESC)); g.storeLocal(mask);
        g.loadLocal(render); g.loadLocal(palette); g.invokeVirtual(rt, ui.indices);
        g.loadLocal(render); g.loadLocal(mask); g.invokeVirtual(rt, ui.mask);
        g.goTo(done);
        g.mark(fallback);
        g.loadArg(0); g.loadArg(2); g.loadArg(3); g.loadArg(1);
        g.invokeStatic(Type.getObjectType(SOURCE), new Method(PUBLIC_TERMS, PUBLIC_TERMS_DESC));
        g.invokeInterface(Type.getObjectType(LABEL), new Method("setHighlight", "(" + STRINGS + ")V"));
        g.mark(done); g.returnValue(); g.endMethod(); w.visitEnd();
        return parse(new ClassReader(w.toByteArray())).methods.get(0);
    }


    /** Read-only preflight against the actual incoming runtime jars, before baking the API class. */
    static NativeUi preflight(DisplayShadowMain.Symbols symbols, ClassNode tooltip, ClassNode label,
                              ClassNode renderer, ClassNode repo, ClassNode uiElement, ClassNode cargo,
                              ClassNode planetSearch) {
        var labelMap = symbols.owner(ColonyWarningDisplayPatch.LABEL);
        var renderMap = symbols.owner(ColonyWarningDisplayPatch.RENDERER);
        ColonyWarningDisplayPatch.checkDependencies(symbols.owner(ColonyWarningDisplayPatch.OWNER), tooltip, label, renderer);
        require(REPO.equals(repo.name) && repo.fields.stream().filter(f -> RANGE_FIELD.equals(f.name)
                        && STR.equals(f.desc) && (f.access & (ACC_PUBLIC | ACC_STATIC)) == (ACC_PUBLIC | ACC_STATIC)).count() == 1,
                "missing install requirement live English range field");
        require((label.access & ACC_PUBLIC) != 0 && (renderer.access & ACC_PUBLIC) != 0,
                "unusable native install requirement label or renderer class");
        String nativeLabel = "L" + label.name + ";";
        String nativeRenderer = "L" + renderer.name + ";";
        var api = ops(publicInstance(tooltip, "addPara", ADD_PARA_ARGS + "L" + LABEL + ";"));
        require(api.size() == 6, "install requirement native addPara bridge drift");
        local(api, 0, ALOAD, 0);
        local(api, 1, ALOAD, 1);
        local(api, 2, ALOAD, 2);
        local(api, 3, FLOAD, 3);
        invocation(api, 4, INVOKEVIRTUAL, tooltip.name, "addPara", ADD_PARA_ARGS + nativeLabel);
        opcode(api, 5, ARETURN);
        checkLayoutBoundary(tooltip, label, ADD_PARA_ARGS + nativeLabel);
        checkProducers(tooltip, List.of(uiElement, cargo, planetSearch));

        var getRenderer = mapped(labelMap, label, "patch_colonyLabelRenderer", "()L" + ColonyWarningDisplayPatch.RENDERER + ";");
        var clear = mapped(labelMap, label, "patch_colonyLabelClear", "(II)V");
        var layout = mapped(renderMap, renderer, "patch_colonyLayout", "()" + STR);
        var mask = mapped(renderMap, renderer, "patch_colonyMask", "([Z)V");
        var indices = mapped(renderMap, renderer, "patch_colonyPaletteIndices", "([I)V");
        var getter = ops(publicInstance(label, getRenderer.getName(), "()" + nativeRenderer));
        require(getter.size() == 3, "install requirement label renderer getter drift");
        local(getter, 0, ALOAD, 0);
        var labelField = field(getter, 1, GETFIELD, label.name, nativeRenderer);
        opcode(getter, 2, ARETURN);
        var clearLabel = ops(publicInstance(label, clear.getName(), clear.getDescriptor()));
        require(clearLabel.size() == 6, "install requirement label clear drift");
        local(clearLabel, 0, ALOAD, 0);
        require(field(clearLabel, 1, GETFIELD, label.name, nativeRenderer).name.equals(labelField.name),
                "install requirement label clear targets another renderer");
        local(clearLabel, 2, ILOAD, 1);
        local(clearLabel, 3, ILOAD, 2);
        invocation(clearLabel, 4, INVOKEVIRTUAL, renderer.name, "Object", "(II)V");
        opcode(clearLabel, 5, RETURN);
        var clearRenderer = ops(publicInstance(renderer, "Object", "(II)V"));
        require(clearRenderer.size() == 13, "install requirement renderer clear drift");
        local(clearRenderer, 0, ALOAD, 0);
        local(clearRenderer, 1, ILOAD, 1);
        var start = field(clearRenderer, 2, PUTFIELD, renderer.name, "I");
        local(clearRenderer, 3, ALOAD, 0);
        local(clearRenderer, 4, ILOAD, 2);
        require(!field(clearRenderer, 5, PUTFIELD, renderer.name, "I").name.equals(start.name),
                "install requirement renderer clear range fields alias");
        local(clearRenderer, 6, ALOAD, 0);
        String token = "Lcom/fs/graphics/util/GLListManager$GLListToken;";
        field(clearRenderer, 7, GETFIELD, renderer.name, token);
        invocation(clearRenderer, 8, INVOKESTATIC, "com/fs/graphics/util/GLListManager", "invalidateList", "(" + token + ")V");
        local(clearRenderer, 9, ALOAD, 0);
        opcode(clearRenderer, 10, ACONST_NULL);
        var maskStore = ops(publicInstance(renderer, mask.getName(), mask.getDescriptor()));
        require(field(clearRenderer, 11, PUTFIELD, renderer.name, "[Z").name
                        .equals(field(maskStore, 2, PUTFIELD, renderer.name, "[Z").name),
                "install requirement renderer clear targets another mask");
        opcode(clearRenderer, 12, RETURN);
        return new NativeUi(tooltip.name, label.name, renderer.name, getRenderer, clear, layout, mask, indices);
    }

    private static void checkProducers(ClassNode tooltip, List<ClassNode> producers) {
        require((tooltip.access & ACC_PUBLIC) != 0, "unusable install requirement tooltip base");
        for (int i = 0; i < PRODUCERS.size(); i++) {
            var producer = producers.get(i);
            require(PRODUCERS.get(i).equals(producer.name) && tooltip.name.equals(producer.superName)
                            && (producer.access & (ACC_INTERFACE | ACC_ABSTRACT)) == 0 && producer.interfaces.isEmpty(),
                    "install requirement native producer drift: " + producer.name);
            publicInstance(producer, "createImpl", "(Z)V");
            require(producer.methods.size() == 2 && producer.methods.stream().filter(m -> m.name.equals("<init>")).count() == 1,
                    "install requirement native producer may override paragraph layout: " + producer.name);
        }
        var factory = tooltip.methods.stream().filter(m -> m.name.equals("createAsUIElement")
                        && m.desc.equals("(F)L" + tooltip.name + ";") && (m.access & ACC_STATIC) != 0)
                .findFirst().orElseThrow(() -> new IllegalArgumentException("missing install requirement tooltip factory"));
        var code = ops(factory);
        require(code.size() == 19, "install requirement tooltip factory drift");
        type(code, 0, NEW, UI_ELEMENT_PRODUCER);
        invocation(code, 6, INVOKESPECIAL, UI_ELEMENT_PRODUCER, "<init>", "(FZ)V");
        local(code, 7, ASTORE, 1);
        local(code, 17, ALOAD, 1);
        opcode(code, 18, ARETURN);
    }

    private static void checkLayoutBoundary(ClassNode tooltip, ClassNode label, String desc) {
        var method = publicInstance(tooltip, "addPara", desc);
        var code = ops(method);
        require(code.size() == 232 && method.tryCatchBlocks.isEmpty(), "install requirement native paragraph drift");
        String sizeDesc = "(F)Lcom/fs/starfarer/ui/M;";
        local(code, 109, ALOAD, 8);
        invocation(code, 116, INVOKEVIRTUAL, label.name, "autoSizeToWidth", sizeDesc);
        local(code, 135, ALOAD, 8);
        invocation(code, 139, INVOKEVIRTUAL, label.name, "autoSizeToWidth", sizeDesc);
        local(code, 230, ALOAD, 8);
        opcode(code, 231, ARETURN);
        // Both native branches must size the returned body, never just the adjacent bullet label.
        int bullet = method.instructions.indexOf(code.get(116));
        int plain = method.instructions.indexOf(code.get(139));
        var edges = new ArrayList<List<Integer>>(method.instructions.size());
        for (int i = 0; i < method.instructions.size(); i++) edges.add(new ArrayList<>());
        var analyzer = new Analyzer<BasicValue>(new BasicInterpreter()) {
            @Override protected void newControlFlowEdge(int from, int to) { edges.get(from).add(to); }
        };
        try {
            analyzer.analyze(tooltip.name, method);
        } catch (AnalyzerException ex) {
            throw new IllegalArgumentException("cannot verify native install requirement paragraph layout", ex);
        }
        var pending = new java.util.ArrayDeque<Integer>();
        var seen = new boolean[edges.size()];
        pending.add(0);
        while (!pending.isEmpty()) {
            int i = pending.removeLast();
            if (seen[i] || i == bullet || i == plain) continue;
            seen[i] = true;
            require(method.instructions.get(i).getOpcode() != ARETURN,
                    "native install requirement paragraph can return before sizing");
            pending.addAll(edges.get(i));
        }
    }

    private static Method mapped(DisplayShadowMain.ResolvedClass map, ClassNode owner, String name, String desc) {
        require(map.source().equals(owner.name), "wrong native install requirement class: " + owner.name);
        var method = map.method(owner, name, desc);
        publicInstance(owner, method.name, method.desc);
        return new Method(method.name, method.desc);
    }

    private static MethodNode publicInstance(ClassNode owner, String name, String desc) {
        var found = owner.methods.stream().filter(m -> name.equals(m.name) && desc.equals(m.desc)).toList();
        require(found.size() == 1 && (found.get(0).access & (ACC_PUBLIC | ACC_STATIC | ACC_ABSTRACT | ACC_NATIVE)) == ACC_PUBLIC,
                "unsupported native install requirement method: " + owner.name + "#" + name + desc);
        return found.get(0);
    }

    private static FieldInsnNode field(List<AbstractInsnNode> code, int index, int opcode, String owner, String desc) {
        require(code.get(index) instanceof FieldInsnNode f && f.getOpcode() == opcode
                        && owner.equals(f.owner) && desc.equals(f.desc), "unexpected install requirement field @" + index);
        return (FieldInsnNode) code.get(index);
    }

    static final class NativeUi {
        private final String tooltip;
        private final String label;
        private final String renderer;
        private final Method getRenderer;
        private final Method clear;
        private final Method layout;
        private final Method mask;
        private final Method indices;

        private NativeUi(String tooltip, String label, String renderer, Method getRenderer, Method clear, Method layout,
                         Method mask, Method indices) {
            this.tooltip = tooltip;
            this.label = label;
            this.renderer = renderer;
            this.getRenderer = getRenderer;
            this.clear = clear;
            this.layout = layout;
            this.mask = mask;
            this.indices = indices;
        }
    }
}
