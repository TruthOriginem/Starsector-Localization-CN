package org.fossic.starsector.preprocessing.v3;

import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.UnsupportedEncodingException;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Set;
import org.fossic.starsector.preprocessing.JarPatch;
import org.fossic.starsector.preprocessing.JarWorkspace;
import org.fossic.starsector.preprocessing.PatchContext;
import org.fossic.starsector.preprocessing.PatchException;
import org.fossic.starsector.preprocessing.PatchGroup;
import org.fossic.starsector.preprocessing.PatchResult;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.Opcodes;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.VarInsnNode;

/** Keep a decoder across short reads of the localized campaign rules CSV only. */
final class Rc9RulesUtf8Patch implements JarPatch {
    static final String MERGE_DESC = "(Ljava/util/List;Ljava/lang/String;ZZ)Lorg/json/JSONArray;";
    static final String READER_DESC = "(Ljava/io/InputStream;)Ljava/lang/String;";
    static final String SCOPED_DESC = "(Ljava/io/InputStream;Ljava/lang/String;)Ljava/lang/String;";
    static final String SCOPED_READER = "fossic$readCampaignRulesText";
    private static final String ID = "campaign-rules-utf8-stream";
    private final String owner;
    private final String merge;
    private final String reader;

    Rc9RulesUtf8Patch(String owner, String merge, String reader) {
        this.owner = owner;
        this.merge = merge;
        this.reader = reader;
    }

    @Override public String id() { return ID; }
    @Override public PatchGroup group() { return PatchGroup.LOCALIZATION; }
    @Override public String targetJar() { return JarWorkspace.OBF_JAR; }
    @Override public Set<String> targetClasses() { return Set.of(owner + ".class"); }

    @Override
    public PatchResult applyAndVerify(ClassNode node, PatchContext context) {
        check(owner.equals(node.name), context, "unexpected loader class");
        check(node.methods.stream().noneMatch(m -> m.name.equals(SCOPED_READER)),
                context, "scoped reader already exists");
        MethodNode merger = requireStatic(node, merge, MERGE_DESC, context);
        MethodNode original = requireStatic(node, reader, READER_DESC, context);
        check(Arrays.stream(original.instructions.toArray())
                        .anyMatch(i -> i instanceof LdcInsnNode ldc && Integer.valueOf(1 << 20).equals(ldc.cst))
                && countCalls(original, "java/io/InputStream", "read", "([B)I") == 1
                && countCalls(original, "java/lang/String", "<init>", "([BIILjava/lang/String;)V") == 1,
                context, "old reader no longer uses the audited per-block decoder");
        var calls = Arrays.stream(merger.instructions.toArray())
                .filter(i -> i instanceof MethodInsnNode call && matches(call, owner, reader, READER_DESC))
                .map(MethodInsnNode.class::cast).toList();
        check(calls.size() == 1, context, "expected exactly one reader call in CSV merger");
        MethodInsnNode call = calls.get(0);
        check(call.getOpcode() == Opcodes.INVOKESTATIC && !call.itf
                        && local(nextOpcode(call, false), Opcodes.ALOAD, 11)
                        && local(nextOpcode(call, true), Opcodes.ASTORE, 13),
                context, "stream load or decoded-text store differs from RC10");

        // The path is already in slot 1 of the static merge method. No branch/frame or resolver changes here.
        MethodNode scoped = copyTemplate(context);
        merger.instructions.insertBefore(call, new VarInsnNode(Opcodes.ALOAD, 1));
        call.name = SCOPED_READER;
        call.desc = SCOPED_DESC;
        merger.maxStack++;
        node.methods.add(scoped);
        int verified = countCalls(merger, owner, SCOPED_READER, SCOPED_DESC) == 1
                && countCalls(scoped, owner, reader, READER_DESC) == 1 ? 1 : 0;
        return PatchResult.of(ID, context.classPath(), 1, 1, verified,
                "stream UTF-8 for data/campaign/rules.csv; retain the original reader for other paths");
    }

    /** Template copied into the game class. The placeholder is rebound to its original reader. */
    private static String readScopedTemplate(InputStream input, String path) throws IOException {
        if (!"data/campaign/rules.csv".equals(path)) return originalRead(input);
        StringBuilder text = new StringBuilder();
        try {
            var decoder = new InputStreamReader(input, StandardCharsets.UTF_8);
            char[] buffer = new char[8192];
            for (int count; (count = decoder.read(buffer)) != -1;) text.append(buffer, 0, count);
        } catch (UnsupportedEncodingException ignored) {
            // UTF-8 is guaranteed; preserve the original behavior if a custom input stream throws it.
        } finally {
            // The original owns the stream, and a close failure takes precedence over a read failure.
            input.close();
        }
        String result = text.toString().replace("\r", "");
        return result.startsWith("\ufeff") ? result.substring(1) : result;
    }

    private static String originalRead(InputStream input) throws IOException {
        throw new AssertionError("placeholder must be rebound to the original game method");
    }

    private MethodNode copyTemplate(PatchContext context) {
        ClassNode source = new ClassNode();
        try (InputStream in = Rc9RulesUtf8Patch.class.getResourceAsStream("Rc9RulesUtf8Patch.class")) {
            check(in != null, context, "missing scoped reader template");
            new ClassReader(in).accept(source, ClassReader.SKIP_DEBUG);
        } catch (IOException e) {
            throw new PatchException(ID + ": unable to load reader template", e);
        }
        MethodNode template = requireStatic(source, "readScopedTemplate", SCOPED_DESC, context);
        MethodNode result = new MethodNode(Opcodes.ASM9,
                Opcodes.ACC_PRIVATE | Opcodes.ACC_STATIC | Opcodes.ACC_SYNTHETIC,
                SCOPED_READER, SCOPED_DESC, null, new String[] {"java/io/IOException"});
        template.accept(result);
        int rebound = 0;
        for (var insn : result.instructions) {
            if (insn instanceof MethodInsnNode call && source.name.equals(call.owner)) {
                check(matches(call, source.name, "originalRead", READER_DESC)
                                && call.getOpcode() == Opcodes.INVOKESTATIC && !call.itf,
                        context, "template contains a build-only method call");
                call.owner = owner;
                call.name = reader;
                rebound++;
            }
            if (insn instanceof FieldInsnNode field) {
                check(!source.name.equals(field.owner), context, "template contains a build-only field");
            }
        }
        check(rebound == 1, context, "template must have one original-reader fallback");
        return result;
    }

    private static MethodNode requireStatic(ClassNode node, String name, String desc, PatchContext context) {
        var methods = node.methods.stream().filter(m -> m.name.equals(name) && m.desc.equals(desc)).toList();
        check(methods.size() == 1 && (methods.get(0).access & Opcodes.ACC_STATIC) != 0,
                context, "expected one static method " + name + desc);
        return methods.get(0);
    }

    private static AbstractInsnNode nextOpcode(AbstractInsnNode insn, boolean forward) {
        do { insn = forward ? insn.getNext() : insn.getPrevious(); }
        while (insn != null && insn.getOpcode() < 0);
        return insn;
    }

    private static boolean local(AbstractInsnNode insn, int opcode, int slot) {
        return insn instanceof VarInsnNode var && var.getOpcode() == opcode && var.var == slot;
    }

    private static boolean matches(MethodInsnNode call, String owner, String name, String desc) {
        return call.owner.equals(owner) && call.name.equals(name) && call.desc.equals(desc);
    }

    private static int countCalls(MethodNode method, String owner, String name, String desc) {
        int count = 0;
        for (var insn : method.instructions) {
            if (insn instanceof MethodInsnNode call && matches(call, owner, name, desc)) count++;
        }
        return count;
    }

    private static void check(boolean condition, PatchContext context, String reason) {
        if (!condition) throw new PatchException(ID + " failed for " + context.classPath() + ": " + reason);
    }
}
