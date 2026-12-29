package org.fossic.starsector.preprocessing.patches;

import static org.objectweb.asm.Opcodes.*;

import java.io.IOException;
import java.util.Arrays;
import java.util.List;
import java.util.Set;
import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.fossic.starsector.preprocessing.JarPatch;
import org.fossic.starsector.preprocessing.JarWorkspace;
import org.fossic.starsector.preprocessing.PatchContext;
import org.fossic.starsector.preprocessing.PatchException;
import org.fossic.starsector.preprocessing.PatchGroup;
import org.fossic.starsector.preprocessing.PatchResult;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.IincInsnNode;
import org.objectweb.asm.tree.InsnList;
import org.objectweb.asm.tree.InsnNode;
import org.objectweb.asm.tree.IntInsnNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LabelNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.VarInsnNode;

/** RC10: match Chinese text across soft wraps, keeping masks and ranges in display coordinates. */
public final class RendererChineseHighlightPatch implements JarPatch {
    private static final String ID = "renderer-chinese-highlight";
    private static final String STRING = "java/lang/String";
    private static final String TEXT = "Ljava/lang/String;";
    private static final String MANY = "([Ljava/lang/String;)V";
    private static final String MATCH = "(Z[Ljava/lang/String;)V";
    private static final String ONE = "(Ljava/lang/String;)V";
    private static final String MAP = "fossic$highlightLineMap";
    private static final String MAP_DESC = "(Ljava/lang/String;Ljava/lang/String;)[I";
    private static final String BOUNDARY = "fossic$highlightBoundary";
    private static final String BOUNDARY_DESC = "(Ljava/lang/String;IIZ)C";
    private static final int RELAXED = -2;

    public record Target(String owner, String highlightMany, String highlightMatch, String highlightFirst,
                         String highlightLast, String highlightRange, String sourceText, String layoutText,
                         String highlightMask, String highlightIndices, String highlightStart) {}

    private final Target target;

    public RendererChineseHighlightPatch(Target target) { this.target = target; }

    @Override public String id() { return ID; }
    @Override public PatchGroup group() { return PatchGroup.LOCALIZATION; }
    @Override public String targetJar() { return JarWorkspace.COMMON_OBF_JAR; }
    @Override public Set<String> targetClasses() { return Set.of(target.owner() + ".class"); }

    // Self-contained templates. A null map leaves the original display-based search intact.
    static int[] lineMap(String source, String shown) {
        if (source == null || shown.length() <= source.length() || shown.indexOf('\n') < 0) return null;
        int first = 0;
        while (first < source.length() && !Character.isIdeographic(source.codePointAt(first))) first++;
        if (first == source.length()) return null;

        int[] offsets = new int[source.length()];
        int j = 0;
        for (int i = 0; i < source.length(); i++) {
            if (j >= shown.length()) return null;
            char c = source.charAt(i);
            // A LF may replace a space, precede a retained space, or already be in the input.
            if (shown.charAt(j) == '\n' && c != '\n') {
                if (c == ' ') {
                    int end = i + 1;
                    while (end < source.length() && source.charAt(end) == ' ') end++;
                    if (!shown.regionMatches(j + 1, source, i, end - i)) {
                        offsets[i] = j++;
                        continue;
                    }
                }
                if (++j == shown.length()) return null;
            }
            if (c != shown.charAt(j)) return null;
            offsets[i] = j++;
        }
        return j == shown.length() ? offsets : null;
    }

    static char boundary(String text, int i, int retry, boolean left) {
        char c = text.charAt(i);
        // The non-empty match lies immediately inside this edge. For e.g. 100|能量,
        // use the Han side in both directions: still reject on the strict pass, but
        // signal a Chinese retry even when the outside character itself is ASCII.
        if (c < 128 && Character.isLetterOrDigit(c)
                && Character.isIdeographic(left ? text.codePointAt(i + 1) : text.codePointBefore(i))) {
            return retry == RELAXED ? ' ' : text.charAt(left ? i + 1 : i - 1);
        }
        if (retry != RELAXED) return c;
        // Stock permits a comma or dot on the left. Do not expose a fractional or thousands
        // suffix just because the character on the right became a Chinese word boundary.
        if ((c == ',' || c == '.' || c == '，' || c == '．') && i > 0 && i + 1 < text.length()
                && Character.isDigit(text.charAt(i - 1)) && Character.isDigit(text.charAt(i + 1))) return '0';
        if (c < 128) return c;
        int cp = Character.isLowSurrogate(c) ? text.codePointBefore(i + 1) : text.codePointAt(i);
        return Character.isIdeographic(cp) || "，。；：？！、（）【】《》〈〉［］「」『』“”‘’…—·％．".indexOf(c) >= 0 ? ' ' : c;
    }

    @Override
    public PatchResult applyAndVerify(ClassNode node, PatchContext context) {
        require(target.owner().equals(node.name) && targetJar().equals(context.jarName())
                && targetClasses().contains(context.classPath()), "unexpected target " + context);
        require(node.methods.stream().noneMatch(m -> m.name.equals(MAP) || m.name.equals(BOUNDARY)),
                "helper already exists");
        require(!target.sourceText().equals(target.layoutText()), "aliased text fields");
        field(node, target.sourceText(), TEXT);
        field(node, target.layoutText(), TEXT);
        field(node, target.highlightMask(), "[Z");
        field(node, target.highlightIndices(), "[I");
        var wrapper = ops(method(node, target.highlightMany(), MANY), 5);
        require(local(wrapper[0], ALOAD, 0) && wrapper[1].getOpcode() == ICONST_1 && local(wrapper[2], ALOAD, 1)
                && call(wrapper[3], node.name, target.highlightMatch(), MATCH) && wrapper[4].getOpcode() == RETURN,
                "strict wrapper drift");
        var range = ops(method(node, target.highlightRange(), "(II)V"), 13);
        require(local(range[1], ILOAD, 1) && local(range[4], ILOAD, 2) && range[10].getOpcode() == ACONST_NULL
                && field(range[11], PUTFIELD, target.highlightMask(), "[Z"), "range setter drift");
        var match = method(node, target.highlightMatch(), MATCH);
        var first = method(node, target.highlightFirst(), ONE);
        var last = method(node, target.highlightLast(), ONE);
        var start = method(node, target.highlightStart(), "(I)Z");

        // JarRewriter uses ClassWriter(0). Reframe only edited copies; publish after verification.
        var writer = new ClassWriter(ClassWriter.COMPUTE_FRAMES);
        writer.visit(node.version, node.access, node.name, null, node.superName, null);
        editMatch(copy(match)).accept(writer);
        editEdge(copy(first), "indexOf").accept(writer);
        editEdge(copy(last), "lastIndexOf").accept(writer);
        editStart(copy(start)).accept(writer);
        var recipe = templates();
        template(recipe, "lineMap", MAP_DESC, MAP).accept(writer);
        template(recipe, "boundary", BOUNDARY_DESC, BOUNDARY).accept(writer);
        writer.visitEnd();
        byte[] bytes = writer.toByteArray();
        BytecodeVerifier.verify(bytes);
        var edited = new ClassNode();
        new ClassReader(bytes).accept(edited, 0);
        var originals = List.of(match, first, last, start);
        for (var original : originals) {
            var result = method(edited, original.name, original.desc);
            require(calls(result, MAP, MAP_DESC) == (original == start ? 0 : 1)
                    && calls(result, BOUNDARY, BOUNDARY_DESC) == (original == match ? 2 : 0),
                    "injected calls drift: " + original.name);
        }
        for (var original : originals) {
            node.methods.set(node.methods.indexOf(original), method(edited, original.name, original.desc));
        }
        node.methods.add(method(edited, MAP, MAP_DESC));
        node.methods.add(method(edited, BOUNDARY, BOUNDARY_DESC));
        return PatchResult.of(ID, context.classPath(), 4, 4, 4,
                "Chinese boundaries, soft-wrap coordinates, range indices and adjacent color starts");
    }

    private MethodNode editMatch(MethodNode m) {
        var op = ops(m, 375);
        // RC10 slots: color 3, cursor 4, search text 6, term 7, term index 8, array 10,
        // scan position 11, found 12, start/end 13/14, output index 15.
        require(m.maxLocals == 17 && layout(op[2]) && layout(op[8]) && layout(op[25])
                && field(op[5], PUTFIELD, target.highlightMask(), "[Z")
                && field(op[11], PUTFIELD, target.highlightIndices(), "[I"), "display allocation drift");
        require(normalize(op, 26, 6) && normalize(op, 49, 7) && local(op[32], ASTORE, 10)
                && local(op[39], ILOAD, 8) && local(op[53], ILOAD, 4) && local(op[54], ISTORE, 11)
                && local(op[56], ISTORE, 12) && local(op[58], ALOAD, 6) && local(op[59], ALOAD, 7)
                && call(op[61], STRING, "indexOf", "(Ljava/lang/String;I)I") && local(op[62], ISTORE, 13)
                && local(op[70], ISTORE, 14) && local(op[71], ILOAD, 1)
                && local(op[338], ISTORE, 12) && local(op[340], ISTORE, 4) && local(op[360], ISTORE, 12)
                && op[366] instanceof IincInsnNode color && color.var == 3 && color.incr == 1, "term loop drift");
        require(local(op[81], ILOAD, 13) && local(op[195], ILOAD, 14)
                && call(op[84], STRING, "charAt", "(I)C") && call(op[196], STRING, "charAt", "(I)C")
                && call(op[212], STRING, "charAt", "(I)C") && call(op[191], STRING, "length", "()I")
                && call(op[205], STRING, "length", "()I"), "boundary drift");
        require(field(op[345], GETFIELD, target.highlightMask(), "[Z") && local(op[346], ILOAD, 15)
                && op[347].getOpcode() == ICONST_1 && op[348].getOpcode() == BASTORE
                && field(op[350], GETFIELD, target.highlightIndices(), "[I") && local(op[351], ILOAD, 15)
                && local(op[352], ILOAD, 3) && op[353].getOpcode() == IASTORE, "output store drift");

        int map = m.maxLocals, retry = map + 1;
        var body = m.instructions;
        var keep = new LabelNode();
        body.insert(op[25], seq(new InsnNode(DUP), load(0), text(target.sourceText()), new InsnNode(SWAP),
                helper(MAP, MAP_DESC), new InsnNode(DUP), new VarInsnNode(ASTORE, map), new JumpInsnNode(IFNULL, keep),
                new InsnNode(POP), load(0), text(target.sourceText()), keep));
        // Boundary and numeric lookahead must use the same coordinates as String.indexOf.
        for (int i : new int[]{80, 190, 194, 204, 208}) {
            require(local(op[i - 1], ALOAD, 0) && layout(op[i]), "layout read drift at " + i);
            body.remove(op[i - 1]);
            body.set(op[i], load(6));
        }
        for (int i : new int[]{84, 196}) {
            body.insertBefore(op[i], seq(iload(retry), new InsnNode(i == 84 ? ICONST_1 : ICONST_0)));
            body.set(op[i], helper(BOUNDARY, BOUNDARY_DESC));
        }
        for (int i : new int[]{346, 351}) {
            var direct = new LabelNode();
            body.insert(op[i], seq(load(map), new JumpInsnNode(IFNULL, direct), load(map), new InsnNode(SWAP),
                    new InsnNode(IALOAD), direct));
        }
        addStrictPriority(body, op, retry);
        return m;
    }

    private static void addStrictPriority(InsnList body, AbstractInsnNode[] op, int retry) {
        require(local(op[34], ISTORE, 9) && local(op[85], ISTORE, 15) && local(op[197], ISTORE, 15)
                && local(op[185], ILOAD, 14) && local(op[186], ISTORE, 11) && op[187].getOpcode() == GOTO
                && local(op[316], ILOAD, 14) && local(op[317], ISTORE, 11) && op[318].getOpcode() == GOTO
                && op[337].getOpcode() == ICONST_1 && op[55].getOpcode() == ICONST_0, "strict scan drift");
        // retry: -1 until a Chinese boundary rejection, then its position, -2 on the only retry.
        // The ordinary ASCII and loose paths never search twice.
        int first = retry + 1, request = retry + 2;
        var scan = new LabelNode();
        body.insert(op[52], seq(new InsnNode(ICONST_M1), istore(retry), new InsnNode(ICONST_M1), istore(first),
                iload(8), istore(request)));
        body.insertBefore(op[55], scan);
        var advance = new LabelNode();
        for (int i : new int[]{185, 316}) {
            body.insertBefore(op[i], seq(iload(15), new IntInsnNode(SIPUSH, 128), new JumpInsnNode(IF_ICMPLT, advance),
                    iload(retry), new InsnNode(ICONST_M1), new JumpInsnNode(IF_ICMPNE, advance), iload(13), istore(retry)));
        }
        body.insertBefore(op[185], advance);

        // With an earlier embedded candidate, reserve enough strict hits for all identical
        // requests. Walk the request array once during this lookahead, even for separated repeats.
        var accept = new LabelNode();
        var next = new LabelNode();
        var enough = new LabelNode();
        // Only a retry can revisit the first strict hit. Accept it before relaxed numeric checks.
        body.insertBefore(op[71], seq(iload(13), iload(first), new JumpInsnNode(IF_ICMPEQ, accept)));
        body.insertBefore(op[337], seq(iload(retry), new JumpInsnNode(IFLT, accept),
                iload(first), new JumpInsnNode(IFGE, next), iload(13), istore(first),
                next, new IincInsnNode(request, 1), iload(request), iload(9), new JumpInsnNode(IF_ICMPGE, enough),
                // Slot 7 already has stock LF-to-space normalization. Match it without modifying the array.
                load(10), iload(request), new InsnNode(AALOAD), new JumpInsnNode(IFNULL, next),
                load(7), load(10), iload(request), new InsnNode(AALOAD),
                new IntInsnNode(BIPUSH, '\n'), new IntInsnNode(BIPUSH, ' '),
                new MethodInsnNode(INVOKEVIRTUAL, STRING, "replace", "(CC)" + TEXT),
                new MethodInsnNode(INVOKEVIRTUAL, STRING, "equals", "(Ljava/lang/Object;)Z"),
                new JumpInsnNode(IFEQ, next), new JumpInsnNode(GOTO, advance),
                enough, iload(first), istore(13), iload(first), load(7),
                new MethodInsnNode(INVOKEVIRTUAL, STRING, "length", "()I"), new InsnNode(IADD), istore(14), accept));
        var done = new LabelNode();
        body.insertBefore(op[366], seq(iload(12), new JumpInsnNode(IFNE, done), iload(retry),
                new JumpInsnNode(IFLT, done), iload(retry), istore(11), new IntInsnNode(BIPUSH, RELAXED),
                istore(retry), new JumpInsnNode(GOTO, scan), done));
    }

    // Both paint loops select a color at the start of a run. A change of color slot inside
    // an uninterrupted mask starts another run without requiring a gap or a line break.
    private MethodNode editStart(MethodNode m) {
        var op = ops(m, 37);
        require((m.access & ACC_PRIVATE) != 0 && field(op[20], GETFIELD, target.highlightMask(), "[Z")
                && local(op[21], ILOAD, 1) && op[22].getOpcode() == BALOAD && op[23].getOpcode() == IFEQ
                && local(op[24], ILOAD, 1) && op[25].getOpcode() == IFEQ
                && field(op[27], GETFIELD, target.highlightMask(), "[Z") && local(op[28], ILOAD, 1)
                && op[29].getOpcode() == ICONST_1 && op[30].getOpcode() == ISUB && op[31].getOpcode() == BALOAD
                && op[32].getOpcode() == IFNE && op[33].getOpcode() == ICONST_1 && op[34].getOpcode() == IRETURN
                && op[35].getOpcode() == ICONST_0 && op[36].getOpcode() == IRETURN, "highlight start drift");
        var no = ((JumpInsnNode) op[32]).label;
        var yes = ((JumpInsnNode) op[25]).label;
        require(no == ((JumpInsnNode) op[23]).label && no != yes, "highlight start branches drift");
        m.instructions.insertBefore(op[32], seq(new JumpInsnNode(IFEQ, yes), load(0), indices(), new JumpInsnNode(IFNULL, no),
                load(0), indices(), new InsnNode(ARRAYLENGTH), iload(1), new JumpInsnNode(IF_ICMPLE, no),
                load(0), indices(), iload(1), new InsnNode(IALOAD), load(0), indices(), iload(1),
                new InsnNode(ICONST_1), new InsnNode(ISUB), new InsnNode(IALOAD), new JumpInsnNode(IF_ICMPEQ, no)));
        m.instructions.remove(op[32]);
        return m;
    }

    private MethodNode editEdge(MethodNode m, String direction) {
        var op = ops(m, 60);
        require(layout(op[1]) && local(op[2], ALOAD, 1) && call(op[3], STRING, direction, "(" + TEXT + ")I")
                && call(op[16], target.owner(), target.highlightRange(), "(II)V") && layout(op[36]) && layout(op[46])
                && call(op[48], STRING, "indexOf", "(" + TEXT + ")I")
                && call(op[58], target.owner(), target.highlightRange(), "(II)V"), direction + " range drift");
        // Leave the original literal/regex path intact on a miss, empty term or uncertain layout.
        var fallback = new LabelNode();
        var range = new LabelNode();
        var ready = new LabelNode();
        // A prior multi-term mask can leave indices of any length and color. All successful
        // single-range paths use slot zero; a miss must not disturb the previous selection.
        m.instructions.insertBefore(op[16], seq(range, load(0), indices(), new JumpInsnNode(IFNULL, ready),
                load(0), load(0), text(target.layoutText()), new MethodInsnNode(INVOKEVIRTUAL, STRING, "length", "()I"),
                new IntInsnNode(NEWARRAY, T_INT), new FieldInsnNode(PUTFIELD, target.owner(), target.highlightIndices(), "[I"), ready));
        m.instructions.set(op[58], new JumpInsnNode(GOTO, range));
        int map = m.maxLocals, at = map + 1;
        m.instructions.insert(seq(load(0), text(target.sourceText()), load(0), text(target.layoutText()),
                helper(MAP, MAP_DESC), new VarInsnNode(ASTORE, map), load(map), new JumpInsnNode(IFNULL, fallback),
                load(1), new MethodInsnNode(INVOKEVIRTUAL, STRING, "isEmpty", "()Z"), new JumpInsnNode(IFNE, fallback),
                load(0), text(target.sourceText()), load(1), new MethodInsnNode(INVOKEVIRTUAL, STRING, direction, "(" + TEXT + ")I"),
                new VarInsnNode(ISTORE, at), iload(at), new JumpInsnNode(IFLT, fallback),
                load(0), load(map), iload(at), new InsnNode(IALOAD), load(map), iload(at), load(1),
                new MethodInsnNode(INVOKEVIRTUAL, STRING, "length", "()I"), new InsnNode(IADD), new InsnNode(ICONST_1),
                new InsnNode(ISUB), new InsnNode(IALOAD),
                new JumpInsnNode(GOTO, range), fallback));
        return m;
    }

    private static ClassNode templates() {
        var node = new ClassNode();
        try (var input = RendererChineseHighlightPatch.class.getResourceAsStream("RendererChineseHighlightPatch.class")) {
            require(input != null, "missing bytecode templates");
            new ClassReader(input).accept(node, ClassReader.SKIP_DEBUG);
        } catch (IOException e) {
            throw new PatchException(ID + ": cannot read bytecode templates", e);
        }
        return node;
    }

    private static MethodNode template(ClassNode node, String name, String desc, String injected) {
        var m = method(node, name, desc);
        m.access = ACC_PRIVATE | ACC_STATIC | ACC_SYNTHETIC;
        m.name = injected;
        return m;
    }

    private static MethodNode method(ClassNode node, String name, String desc) {
        var matches = node.methods.stream().filter(m -> name.equals(m.name) && desc.equals(m.desc)).toList();
        require(matches.size() == 1, "missing or ambiguous method " + name + desc);
        return matches.get(0);
    }

    private static MethodNode copy(MethodNode m) {
        var result = new MethodNode(m.access, m.name, m.desc, m.signature, m.exceptions.toArray(String[]::new));
        m.accept(result);
        return result;
    }

    private static AbstractInsnNode[] ops(MethodNode m, int expected) {
        var ops = Arrays.stream(m.instructions.toArray()).filter(i -> i.getOpcode() >= 0).toArray(AbstractInsnNode[]::new);
        require(ops.length == expected && (m.access & ACC_STATIC) == 0 && m.tryCatchBlocks.isEmpty(),
                "unexpected shape of " + m.name + m.desc + ": " + ops.length);
        return ops;
    }

    private static void field(ClassNode node, String name, String desc) {
        require(node.fields.stream().filter(f -> f.name.equals(name) && f.desc.equals(desc)
                && (f.access & ACC_STATIC) == 0).count() == 1, "missing or ambiguous field " + name);
    }

    private boolean field(AbstractInsnNode op, int opcode, String name, String desc) {
        return op instanceof FieldInsnNode f && f.getOpcode() == opcode && f.owner.equals(target.owner())
                && f.name.equals(name) && f.desc.equals(desc);
    }

    private boolean layout(AbstractInsnNode op) { return field(op, GETFIELD, target.layoutText(), TEXT); }
    private FieldInsnNode indices() { return new FieldInsnNode(GETFIELD, target.owner(), target.highlightIndices(), "[I"); }
    private FieldInsnNode text(String name) { return new FieldInsnNode(GETFIELD, target.owner(), name, TEXT); }
    private MethodInsnNode helper(String name, String desc) { return new MethodInsnNode(INVOKESTATIC, target.owner(), name, desc); }

    private long calls(MethodNode method, String name, String desc) {
        return Arrays.stream(method.instructions.toArray()).filter(i -> i instanceof MethodInsnNode c
                && c.getOpcode() == INVOKESTATIC && c.owner.equals(target.owner()) && c.name.equals(name) && c.desc.equals(desc)).count();
    }

    private static boolean normalize(AbstractInsnNode[] op, int i, int slot) {
        return op[i] instanceof LdcInsnNode lf && "\n".equals(lf.cst) && op[i + 1] instanceof LdcInsnNode space
                && " ".equals(space.cst) && call(op[i + 2], STRING, "replaceAll", "(" + TEXT + TEXT + ")" + TEXT)
                && local(op[i + 3], ASTORE, slot);
    }

    private static boolean call(AbstractInsnNode op, String owner, String name, String desc) {
        return op instanceof MethodInsnNode m && m.getOpcode() == INVOKEVIRTUAL && m.owner.equals(owner)
                && m.name.equals(name) && m.desc.equals(desc);
    }

    private static boolean local(AbstractInsnNode op, int opcode, int slot) {
        return op instanceof VarInsnNode v && v.getOpcode() == opcode && v.var == slot;
    }

    private static VarInsnNode load(int slot) { return new VarInsnNode(ALOAD, slot); }
    private static VarInsnNode istore(int slot) { return new VarInsnNode(ISTORE, slot); }
    private static VarInsnNode iload(int slot) { return new VarInsnNode(ILOAD, slot); }

    private static InsnList seq(AbstractInsnNode... nodes) {
        var list = new InsnList();
        for (var node : nodes) list.add(node);
        return list;
    }

    private static void require(boolean ok, String message) {
        if (!ok) throw new PatchException(ID + ": " + message);
    }
}
