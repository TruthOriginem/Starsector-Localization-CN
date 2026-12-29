package org.fossic.starsector.preprocessing.v3;

import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Arrays;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.zip.ZipFile;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.tree.*;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.require;
import static org.fossic.starsector.preprocessing.v3.MarketAdminDisplayPatch.*;
import static org.objectweb.asm.Opcodes.*;

/** Extracts real select/format/copy instructions for the headless test fixture; no game UI is replaced in the jars. */
public final class MarketAdminDisplayProbe {
    private static final String SLICE = "MarketAdminProbeSlice";
    private static final String INPUTS = "(L" + INDUSTRY + ";L" + MOD + ";L" + STAT + ";)";
    private static final String RAW = "raw";

    private MarketAdminDisplayProbe() {}

    public static void main(String[] args) throws Exception {
        require(args.length == 4, "usage: ordinary-obf.jar display-obf.jar obf.tiny new-slices-dir");
        var symbols = DisplayShadowMain.Symbols.load(Path.of(args[2]));
        var commodityMap = symbols.owner(COMMODITY_OWNER);
        var marketMap = symbols.owner(MARKET_OWNER);
        byte[] before, after;
        try (var a = new ZipFile(args[0]); var b = new ZipFile(args[1])) {
            var commodity = read(a, commodityMap);
            var market = read(a, marketMap);
            var patchedCommodity = read(b, commodityMap);
            var patchedMarket = read(b, marketMap);
            before = extract(commodityMap, commodity, marketMap, market, false);
            after = extract(commodityMap, patchedCommodity, marketMap, patchedMarket, true);
            assertUnchanged(commodity, patchedCommodity, commodityMap.method(patchedCommodity, COMMODITY_METHOD, DISPLAY_DESC));
            assertUnchanged(market, patchedMarket, marketMap.method(patchedMarket, MARKET_METHOD, DISPLAY_DESC));
        }
        var dir = Files.createDirectory(Path.of(args[3]));
        write(dir, "before", before);
        write(dir, "after", after);
        System.out.println("Administrator extracts written; injected operations aside, both original classes are unchanged");
    }

    private static ClassNode read(ZipFile zip, DisplayShadowMain.ResolvedClass map) throws Exception {
        var entry = zip.getEntry(map.entry());
        require(entry != null, "missing " + map.entry());
        try (var in = zip.getInputStream(entry)) {
            return DisplayShadowMain.parse(new ClassReader(in));
        }
    }

    private static void write(Path dir, String name, byte[] bytes) throws Exception {
        var sub = Files.createDirectory(dir.resolve(name));
        Files.write(sub.resolve(SLICE + ".class"), bytes, StandardOpenOption.CREATE_NEW);
    }

    private static byte[] extract(DisplayShadowMain.ResolvedClass commodityMap, ClassNode commodity,
                                  DisplayShadowMain.ResolvedClass marketMap, ClassNode market, boolean patched) {
        var cm = commodityMap.method(commodity, COMMODITY_METHOD, DISPLAY_DESC);
        var mm = marketMap.method(market, MARKET_METHOD, DISPLAY_DESC);
        var sites = commoditySites(cm, patched);
        var node = new ClassNode();
        node.version = V17;
        node.access = ACC_PUBLIC;
        node.name = SLICE;
        node.superName = "java/lang/Object";
        node.methods.add(slice(commodity, cm, sites.direct(), RAW));
        node.methods.add(slice(commodity, cm, sites.bonus(), "bonus"));
        node.methods.add(slice(market, mm, marketSite(mm, patched), "marketPreTrim"));
        if (patched) {
            require(Arrays.equals(renderHelper(commodity), renderHelper(market)), "different display helpers in the two game classes");
            node.methods.add(injectedHelper(commodity));
        }
        var writer = new ClassWriter(ClassWriter.COMPUTE_FRAMES);
        node.accept(writer);
        return writer.toByteArray();
    }

    private static MethodNode slice(ClassNode owner, MethodNode original, Site site, String name) {
        boolean market = site.output() < 0;
        var out = new MethodNode(ACC_PUBLIC | ACC_STATIC, name, INPUTS + (market ? TEXT : "V"), null, null);
        var labels = new IdentityHashMap<LabelNode, LabelNode>();
        for (var a : original.instructions) if (a instanceof LabelNode l) labels.put(l, new LabelNode());
        var body = Arrays.asList(original.instructions.toArray()).subList(
                original.instructions.indexOf(site.start()), original.instructions.indexOf(site.end()) + 1);
        LabelNode skip = null;
        moveArgument(out, 0, site.industry());
        moveArgument(out, 1, site.mod());
        if (!market) moveArgument(out, 2, site.output());
        for (var a : body) {
            if (a instanceof FrameNode || a instanceof LineNumberNode) continue;
            if (a instanceof JumpInsnNode j && !body.contains(j.label)) {
                require(name.equals(RAW) && skip == null && j.getOpcode() == GOTO && next(j.label) == next(site.end()),
                        "unexpected control-flow exit in " + name);
                skip = labels.get(j.label);
            }
            if (a instanceof MethodInsnNode m && m.name.equals(HELPER)) {
                require(m.owner.equals(owner.name) && m.desc.equals(HELPER_DESC), "unexpected display helper reference");
                out.instructions.add(new MethodInsnNode(INVOKESTATIC, SLICE, HELPER, HELPER_DESC, false));
            } else {
                out.instructions.add(a.clone(labels));
            }
        }
        require(name.equals(RAW) == (skip != null), "ind_sb skip drift");
        if (skip != null) out.instructions.add(skip);
        out.instructions.add(new InsnNode(market ? ARETURN : RETURN));
        return out;
    }

    private static void moveArgument(MethodNode out, int arg, int local) {
        require(local >= 3, "fixture argument clobbers another argument");
        out.instructions.add(new VarInsnNode(ALOAD, arg));
        out.instructions.add(new VarInsnNode(ASTORE, local));
    }

    private static MethodNode injectedHelper(ClassNode owner) {
        List<MethodNode> methods = owner.methods.stream().filter(m -> m.name.equals(HELPER) && m.desc.equals(HELPER_DESC)).toList();
        require(methods.size() == 1 && methods.get(0).access == (ACC_PRIVATE | ACC_STATIC | ACC_SYNTHETIC),
                "administrator helper must be private and synthetic");
        return methods.get(0);
    }

    private static byte[] renderHelper(ClassNode owner) {
        var writer = new ClassWriter(0);
        writer.visit(V17, ACC_PUBLIC, SLICE, null, "java/lang/Object", null);
        injectedHelper(owner).accept(writer);
        return writer.toByteArray();
    }

    private static void assertUnchanged(ClassNode before, ClassNode after, MethodNode edited) {
        require(after.methods.remove(injectedHelper(after)), "missing helper");
        var calls = DisplayShadowMain.ops(edited).stream()
                .filter(n -> n instanceof MethodInsnNode m && m.owner.equals(after.name) && m.name.equals(HELPER)).toList();
        require(calls.size() == 1, "expected exactly one injected call");
        var call = calls.get(0);
        edited.instructions.remove(previous(call));
        edited.instructions.remove(previous(call));
        edited.instructions.remove(call);
        edited.maxStack -= 2;
        require(Arrays.equals(canonical(before), canonical(after)), "non-patch change in " + before.name);
    }

    private static byte[] canonical(ClassNode node) {
        var writer = new ClassWriter(0);
        node.accept(writer);
        return writer.toByteArray();
    }
}
