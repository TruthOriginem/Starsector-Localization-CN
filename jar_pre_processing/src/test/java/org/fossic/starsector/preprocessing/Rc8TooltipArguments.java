package org.fossic.starsector.preprocessing;

import static org.objectweb.asm.Opcodes.*;

import java.util.*;
import org.objectweb.asm.Type;
import org.objectweb.asm.tree.*;
import org.objectweb.asm.tree.analysis.*;

/** Read-only evidence for two RC8 tooltip signatures. This never approves a write. */
final class Rc8TooltipArguments {
    static final String HEADER = "key\tldc\tcall\tcolors\tstatus\tarray\tlength\tstores\tformat\n";
    private static final String OWNER = "com/fs/starfarer/api/ui/TooltipMakerAPI";
    private static final String ONE = "(Ljava/lang/String;FLjava/awt/Color;[Ljava/lang/String;)Lcom/fs/starfarer/api/ui/LabelAPI;";
    private static final String TWO = ONE.replace("[Ljava/lang/String;", "Ljava/awt/Color;[Ljava/lang/String;");
    private final List<AbstractInsnNode> ops;
    private final Map<AbstractInsnNode, Frame<SourceValue>> frames = new IdentityHashMap<>();

    Rc8TooltipArguments(String owner, MethodNode method, List<AbstractInsnNode> ops) throws AnalyzerException {
        this.ops = ops;
        // ASM marks both results of DUP as copies. Preserve just that alias;
        // locals, casts and other stack shuffles must not prove an inline array.
        var interpreter = new SourceInterpreter(ASM9) {
            @Override public SourceValue copyOperation(AbstractInsnNode op, SourceValue value) {
                return op.getOpcode() == DUP ? value : super.copyOperation(op, value);
            }
        };
        var values = new Analyzer<>(interpreter).analyze(owner, method);
        int i = 0;
        for (var op : method.instructions) frames.put(op, values[i++]);
    }

    private static AbstractInsnNode source(Frame<SourceValue> frame, int slot) {
        if (frame == null || slot < 0 || slot >= frame.getStackSize()) return null;
        var sources = frame.getStack(slot).insns;
        return sources.size() == 1 ? sources.iterator().next() : null;
    }

    private static int number(AbstractInsnNode op) {
        if (op instanceof InsnNode && op.getOpcode() >= ICONST_0 && op.getOpcode() <= ICONST_5)
            return op.getOpcode() - ICONST_0;
        if (op instanceof IntInsnNode n && (n.getOpcode() == BIPUSH || n.getOpcode() == SIPUSH)) return n.operand;
        if (op instanceof LdcInsnNode n && n.cst instanceof Integer value) return value;
        return -1;
    }

    String inspect(int ldc, List<LiteralUseEvidence.Edge> edges) {
        var ends = edges.stream().filter(edge -> edge.forwardTo() == null).toList();
        if (ends.size() != 1 || ends.get(0).operand() != 1 || ends.get(0).merged())
            throw new IllegalArgumentException("Not an exclusive format operand: " + ldc);
        int call = ends.get(0).instruction();
        if (!(ops.get(call) instanceof MethodInsnNode invoke) || invoke.getOpcode() != INVOKEINTERFACE
                || !invoke.itf || !invoke.owner.equals(OWNER) || !invoke.name.equals("addPara")
                || !(invoke.desc.equals(ONE) || invoke.desc.equals(TWO)))
            throw new IllegalArgumentException("Unexpected tooltip signature at " + call);
        String prefix = call + "\t" + (invoke.desc.equals(ONE) ? 1 : 2) + "\t";
        if (edges.size() != 1 || ends.get(0).from() != ldc) return prefix + "indirect_template\t\t\t\t";
        Frame<SourceValue> frame = frames.get(invoke);
        int base = frame.getStackSize() - 1;
        int format = frame.getStackSize() - Type.getArgumentTypes(invoke.desc).length;
        if (source(frame, format) != ops.get(ldc)) return prefix + "indirect_template\t\t\t\t";
        var array = source(frame, base);
        if (!(array instanceof TypeInsnNode type) || type.getOpcode() != ANEWARRAY || !type.desc.equals("java/lang/String"))
            return prefix + "indirect_array\t\t\t\t";
        int start = ops.indexOf(array);
        int length = number(source(frames.get(array), base));
        if (length < 0 || length > call - start) return prefix + "unknown_length\t\t\t\t";
        var stores = stores(start, call, base, length);
        if (stores == null) return prefix + "unproven_stores\t\t\t\t";
        String text = (String) ((LdcInsnNode) ops.get(ldc)).cst;
        String sample = sample(text, stores, base);
        StringJoiner positions = new StringJoiner(",");
        for (int store : stores) positions.add(Integer.toString(store));
        return prefix + "inline\t" + start + "\t" + length + "\t" + positions + "\t" + sample;
    }

    // Accept only a straight-line String[] initializer. The original array, its
    // duplicate, and each index must survive untouched while computing the value.
    private List<Integer> stores(int start, int call, int base, int length) {
        for (var op = ops.get(start).getNext(); op != ops.get(call); op = op.getNext()) {
            if (op == null || op instanceof LabelNode || op instanceof JumpInsnNode
                    || op instanceof TableSwitchInsnNode || op instanceof LookupSwitchInsnNode
                    || (op.getOpcode() >= DUP_X1 && op.getOpcode() <= SWAP)) return null;
        }
        var positions = new ArrayList<Integer>();
        int cursor = start + 1;
        for (int index = 0; index < length; index++) {
            if (cursor + 2 >= call) return null;
            var dup = ops.get(cursor++);
            var slot = ops.get(cursor++);
            if (dup.getOpcode() != DUP || frames.get(dup).getStackSize() != base + 1
                    || source(frames.get(dup), base) != ops.get(start) || number(slot) != index) return null;
            while (cursor < call) {
                var op = ops.get(cursor);
                var frame = frames.get(op);
                if (source(frame, base) != ops.get(start) || source(frame, base + 1) != ops.get(start)
                        || source(frame, base + 2) != slot) return null;
                if (op.getOpcode() == AASTORE && frame.getStackSize() == base + 4) break;
                cursor++;
            }
            if (cursor >= call) return null;
            positions.add(cursor++);
        }
        return cursor == call ? positions : null;
    }

    // String.format ignores extra arguments. Count all slots, not just the ones
    // that survived formatting; the renderer receives the entire array.
    private String sample(String text, List<Integer> stores, int base) {
        // Do not infer a missing argument from a truncated or uppercased marker.
        // Exclude user-specified widths before invoking Formatter, too.
        if (text.replaceAll("%(?:%|(?:[1-9][0-9]*\\$)?s)", "").contains("%")) return "unsupported_format";
        int length = stores.size();
        String[] values = new String[length];
        for (int i = 0; i < length; i++) {
            values[i] = "RC8_arg_" + i + "_end";
            if (text.contains(values[i])) return "collision";
        }
        String rendered;
        try { rendered = String.format(Locale.ROOT, text, (Object[]) values); }
        catch (IllegalFormatException ex) { return "format_error"; }
        if (length == 0) return "empty_array";
        int pos = 0;
        boolean wrapped = true;
        for (int i = 0; i < length; i++) {
            String value = values[i];
            int hit = rendered.indexOf(value);
            if (hit < 0) {
                // Extra arguments are still passed to the highlighter. Distinguish a
                // final literal present in the template from a lost substitution.
                var input = source(frames.get(ops.get(stores.get(i))), base + 3);
                if (i > 0 && i == length - 1 && input instanceof LdcInsnNode literal
                        && literal.cst instanceof String word && !word.isBlank()
                        && text.contains(" " + word + " ") && text.indexOf(word) == text.lastIndexOf(word))
                    return "literal_highlight_candidate:" + ops.indexOf(input) + ":" + Base64.getEncoder().encodeToString(
                            word.getBytes(java.nio.charset.StandardCharsets.UTF_8));
                return "unused_argument";
            }
            if (hit < pos || hit != rendered.lastIndexOf(value)) return "reordered_or_repeated";
            pos = hit + value.length();
            if (hit == 0 || rendered.charAt(hit - 1) != '{' || pos >= rendered.length()
                    || rendered.charAt(pos) != '}') wrapped = false;
        }
        return wrapped ? "wrapped_in_order" : "unwrapped";
    }
}
