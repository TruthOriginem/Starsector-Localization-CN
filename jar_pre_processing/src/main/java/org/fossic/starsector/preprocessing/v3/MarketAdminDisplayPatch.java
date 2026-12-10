package org.fossic.starsector.preprocessing.v3;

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
import org.objectweb.asm.tree.VarInsnNode;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.require;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.requireStockShape;
import static org.objectweb.asm.Opcodes.*;

/** Keeps #001474–001475 as predicates; translates only copies of vanilla administrator bonus descriptions. */
final class MarketAdminDisplayPatch {
    static final String COMMODITY_OWNER = "shadow/starfarer_obf/class_000149", COMMODITY_METHOD = "method_000267";
    static final String MARKET_OWNER = "shadow/starfarer_obf/class_000057", MARKET_METHOD = "method_000126";
    static final String PRODUCER_OWNER = "shadow/starfarer_api/class_000126", PRODUCER_METHOD = "method_000278";
    static final String DISPLAY_DESC = "(Z)V";
    static final String BASE = "com/fs/starfarer/api/impl/campaign/econ/impl/BaseIndustry";
    static final String FUEL = "com/fs/starfarer/api/impl/campaign/econ/impl/FuelProduction";
    static final String INDUSTRY = "com/fs/starfarer/api/campaign/econ/Industry";
    static final String STAT = "com/fs/starfarer/api/combat/MutableStat", MOD = STAT + "$StatMod";
    static final String TEXT = "Ljava/lang/String;", ENGLISH = "Administrator";
    static final String HELPER = "scLoc$administratorDisplay";
    static final String HELPER_DESC = "(" + TEXT + "L" + MOD + ";L" + INDUSTRY + ";)" + TEXT;
    private static final String FLAT = "(" + TEXT + "F" + TEXT + ")V";
    private static final String STRING = "java/lang/String";
    private static final Type STR = Type.getType(String.class);
    private static final Method EQUALS = new Method("equals", "(Ljava/lang/Object;)Z");
    private static final Method STARTS = new Method("startsWith", "(" + TEXT + ")Z");
    private static final Method ENDS = new Method("endsWith", "(" + TEXT + ")Z");
    private static final Method CONCAT = new Method("concat", "(" + TEXT + ")" + TEXT);

    private MarketAdminDisplayPatch() {}

    static void checkProducers(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        require(BASE.equals(stock.name) && BASE.equals(overlay.name), "wrong administrator producer class");
        var original = map.method(stock, PRODUCER_METHOD, "()V");
        var target = map.method(overlay, PRODUCER_METHOD, "()V");
        requireStockShape(original, target, ops(original).size());
        checkProducer(original, "supply_bonus");
        checkProducer(original, "demand_reduction");
        checkProducer(target, "supply_bonus");
        checkProducer(target, "demand_reduction");
    }

    static void checkFuel(ClassNode stock, ClassNode overlay) {
        // The public API class is referenced by the helper, not patched or remapped here.
        var before = fuelApply(stock);
        var after = fuelApply(overlay);
        requireStockShape(before, after, ops(before).size());
        checkProducer(before, "fuel_supply_bonus");
        checkProducer(after, "fuel_supply_bonus");
    }

    private static MethodNode fuelApply(ClassNode node) {
        require(FUEL.equals(node.name), "wrong FuelProduction class");
        return only(node.methods.stream().filter(m -> m.name.equals("apply") && m.desc.equals("()V")).toList(),
                "FuelProduction.apply");
    }

    static void checkProducer(MethodNode method, String key) {
        var code = ops(method);
        var reads = code.stream().filter(n -> literal(n, key)).toList();
        require(reads.size() == 1, "expected one administrator producer key: " + key);
        var zero = next(reads.get(0));
        var read = next(zero);
        var text = next(read);
        require(zero != null && zero.getOpcode() == FCONST_0
                && call(read, "com/fs/starfarer/api/util/DynamicStatsAPI", "getValue", "(" + TEXT + "F)F")
                && modifyFlat(next(text)), "administrator producer shape drift: " + key);
        require(literal(text, ENGLISH), "administrator raw description must stay English (" + key
                + "); exclude starfarer.api.jar#001369–001370 from ordinary writes; keep FuelProduction unchanged");
    }

    static void commodity(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        var original = map.method(stock, COMMODITY_METHOD, DISPLAY_DESC);
        var target = map.method(overlay, COMMODITY_METHOD, DISPLAY_DESC);
        requireStockShape(original, target, ops(original).size());
        commoditySites(original, false);
        var sites = commoditySites(target, false);
        inject(overlay, target, sites.bonus(), sites.bonus().end());
    }

    static void market(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        var original = map.method(stock, MARKET_METHOD, DISPLAY_DESC);
        var target = map.method(overlay, MARKET_METHOD, DISPLAY_DESC);
        requireStockShape(original, target, ops(original).size());
        marketSite(original, false);
        var site = marketSite(target, false);
        inject(overlay, target, site, next(site.rawDescription()));
    }

    // The test probe uses these same anchors to replay exact instruction slices from the real jars.
    record Site(AbstractInsnNode start, AbstractInsnNode end, AbstractInsnNode rawDescription,
                int industry, int mod, int output) {}
    record CommoditySites(Site direct, Site bonus) {}

    static CommoditySites commoditySites(MethodNode method, boolean patched) {
        var code = ops(method);
        var comparisons = code.stream().filter(n -> call(n, STRING, "startsWith", STARTS.getDescriptor())).toList();
        require(comparisons.size() == 2, "expected two RC9 Administrator predicates");
        require(comparisons.stream().allMatch(n -> literal(previous(n), ENGLISH)),
                "RC9 Administrator predicate value drift (#001474–001475)");
        return new CommoditySites(commoditySite(code, comparisons.get(0), false, false),
                commoditySite(code, comparisons.get(1), true, patched));
    }

    private static Site commoditySite(List<AbstractInsnNode> code, AbstractInsnNode comparison, boolean bonus,
                                      boolean patched) {
        var tail = code.subList(code.indexOf(comparison) + 1, code.size());
        var end = tail.stream().filter(MarketAdminDisplayPatch::modifyFlat).findFirst().orElseThrow();
        var descriptionArgument = previous(end);
        var helperCall = descriptionArgument;
        if (patched) {
            require(isHelper(helperCall), "missing administrator display helper call");
            descriptionArgument = previous(previous(previous(helperCall)));
        }
        int text = local(descriptionArgument, ALOAD);
        var valueField = previous(descriptionArgument);
        int mod = local(previous(valueField), ALOAD);
        require(field(valueField, "value", "F") && field(relative(valueField, -4), "source", TEXT),
                "administrator modifier copy must retain the source and value");
        require(local(previous(previous(comparison)), ALOAD) == text, "administrator comparison local drift");
        var predicate = next(comparison);
        require(predicate instanceof JumpInsnNode, "missing administrator predicate branch");
        var merge = next(((JumpInsnNode) predicate).label);
        requireTo(predicate, IFNE, merge);
        require(literal(relative(merge, 3), bonus ? "bonus_ " : "supply_ "), "administrator modifier copy kind drift");
        var nullCheck = relative(comparison, -7);
        requireTo(nullCheck, IFNULL, merge);
        var endsWith = next(next(next(nullCheck)));
        require(literal(previous(endsWith), ")") && call(endsWith, STRING, "endsWith", ENDS.getDescriptor()),
                "administrator existing suffix check drift");
        requireTo(next(endsWith), IFNE, merge);
        var desc = previous(previous(previous(nullCheck)));
        require(field(desc, "desc", TEXT) && local(previous(desc), ALOAD) == mod && local(next(desc), ASTORE) == text,
                "administrator description source drift");
        var start = previous(desc);
        if (bonus) {
            var other = next(next(predicate));
            var contains = relative(other, 4);
            require(call(other, INDUSTRY, "getSupplyBonusFromOther", "()L" + STAT + ";")
                    && field(previous(contains), "source", TEXT)
                    && call(contains, "java/util/HashMap", "containsKey", EQUALS.getDescriptor()),
                    "administrator from-other check drift");
            requireTo(next(contains), IFNE, merge);
        } else {
            int index = code.indexOf(start) - 6;
            require(index >= 0, "missing ind_sb guard");
            var guard = code.subList(index, index + 6);
            require(literal(guard.get(0), "ind_sb") && local(guard.get(1), ALOAD) == mod
                    && field(guard.get(2), "source", TEXT) && call(guard.get(3), STRING, "equals", EQUALS.getDescriptor()),
                    "administrator ind_sb guard drift");
            requireTo(guard.get(4), IFEQ, start);
            requireTo(guard.get(5), GOTO, next(end));
            start = guard.get(0);
        }
        int industry = industryLocal(code.subList(code.indexOf(start), code.indexOf(end)));
        if (patched) checkHelperLoads(helperCall, mod, industry);
        return new Site(start, end, desc, industry, mod, local(merge, ALOAD));
    }

    static Site marketSite(MethodNode method, boolean patched) {
        var code = ops(method);
        var bonus = only(code.stream().filter(n -> call(n, INDUSTRY, "getSupplyBonus", "()L" + STAT + ";")).toList(),
                "market supply bonus producer");
        var tail = code.subList(code.indexOf(bonus) + 1, code.size());
        var copy = tail.stream().filter(MarketAdminDisplayPatch::modifyFlat).findFirst().orElseThrow();
        var loop = code.subList(code.indexOf(bonus) + 1, code.indexOf(copy));
        var desc = only(loop.stream().filter(n -> field(n, "desc", TEXT)).toList(), "market raw bonus description");
        int mod = local(previous(desc), ALOAD);
        var start = previous(previous(previous(desc)));
        var valueOf = next(desc);
        var helperCall = next(next(valueOf));
        if (patched) valueOf = next(helperCall);
        require(call(valueOf, STRING, "valueOf", "(Ljava/lang/Object;)" + TEXT), "market bonus format drift");
        var trim = only(loop.stream().filter(n -> n instanceof MethodInsnNode m && m.getOpcode() == INVOKESTATIC
                && m.desc.equals("(" + TEXT + TEXT + "F)" + TEXT)).toList(), "market font trim");
        var end = relative(trim, -3);
        require(call(end, "java/lang/StringBuilder", "toString", "()" + TEXT)
                && literal(previous(trim), 290f) && previous(previous(trim)).getOpcode() == GETSTATIC,
                "market bonus font trim operands drift");
        int industry = industryLocal(code.subList(code.indexOf(start), code.indexOf(end)));
        if (patched) checkHelperLoads(helperCall, mod, industry);
        return new Site(start, end, desc, industry, mod, -1);
    }

    private static void inject(ClassNode owner, MethodNode method, Site site, AbstractInsnNode before) {
        require(owner.methods.stream().noneMatch(m -> m.name.equals(HELPER)), "administrator display helper already present");
        method.instructions.insertBefore(before, new VarInsnNode(ALOAD, site.mod()));
        method.instructions.insertBefore(before, new VarInsnNode(ALOAD, site.industry()));
        method.instructions.insertBefore(before, new MethodInsnNode(INVOKESTATIC, owner.name, HELPER, HELPER_DESC, false));
        method.maxStack += 2;
        owner.methods.add(helper(owner.name));
    }

    static MethodNode helper(String owner) {
        // Compute frames for the self-contained private helper only; never recalculate the game's method frames.
        var writer = new ClassWriter(ClassWriter.COMPUTE_FRAMES);
        writer.visit(V17, ACC_PUBLIC, owner, null, "java/lang/Object", null);
        var g = new GeneratorAdapter(ACC_PRIVATE | ACC_STATIC | ACC_SYNTHETIC, new Method(HELPER, HELPER_DESC), null, null, writer);
        var unchanged = g.newLabel();
        var matchedSlotSuffix = g.newLabel();
        var translated = g.newLabel();
        g.push(ENGLISH);
        g.loadArg(0);
        g.invokeVirtual(STR, EQUALS);
        g.ifZCmp(GeneratorAdapter.EQ, unchanged);
        g.loadArg(2);
        g.instanceOf(Type.getObjectType(BASE));
        g.ifZCmp(GeneratorAdapter.EQ, unchanged);
        g.loadArg(1);
        g.getField(Type.getObjectType(MOD), "source", STR);
        int source = g.newLocal(STR);
        g.storeLocal(source);
        g.loadLocal(source);
        g.ifNull(unchanged);
        g.loadLocal(source);
        g.push("ind_");
        g.invokeVirtual(STR, STARTS);
        g.ifZCmp(GeneratorAdapter.EQ, unchanged);
        g.loadLocal(source);
        g.push("_1");
        g.invokeVirtual(STR, ENDS);
        g.ifZCmp(GeneratorAdapter.NE, matchedSlotSuffix);
        g.loadLocal(source);
        g.push("_2");
        g.invokeVirtual(STR, ENDS);
        g.ifZCmp(GeneratorAdapter.EQ, unchanged);
        g.mark(matchedSlotSuffix);
        g.push("ind_");
        g.loadArg(2);
        g.invokeInterface(Type.getObjectType(INDUSTRY), new Method("getId", "()" + TEXT));
        g.invokeStatic(STR, new Method("valueOf", "(Ljava/lang/Object;)" + TEXT));
        g.invokeVirtual(STR, CONCAT);
        g.push("_");
        g.invokeVirtual(STR, CONCAT);
        int prefix = g.newLocal(STR);
        g.storeLocal(prefix);
        equalsSlot(g, source, prefix, "1");
        g.ifZCmp(GeneratorAdapter.NE, translated);
        g.loadArg(2);
        g.instanceOf(Type.getObjectType(FUEL));
        g.ifZCmp(GeneratorAdapter.EQ, unchanged);
        equalsSlot(g, source, prefix, "2");
        g.ifZCmp(GeneratorAdapter.EQ, unchanged);
        g.mark(translated);
        g.push("管理员");
        g.returnValue();
        g.mark(unchanged);
        g.loadArg(0);
        g.returnValue();
        g.endMethod();
        return DisplayShadowMain.parse(new ClassReader(writer.toByteArray())).methods.get(0);
    }

    private static void equalsSlot(GeneratorAdapter g, int source, int prefix, String slot) {
        g.loadLocal(source);
        g.loadLocal(prefix);
        g.push(slot);
        g.invokeVirtual(STR, CONCAT);
        g.invokeVirtual(STR, EQUALS);
    }

    private static int industryLocal(List<AbstractInsnNode> body) {
        return local(previous(only(body.stream().filter(n -> call(n, INDUSTRY, "getCurrentName", "()" + TEXT)).toList(),
                "administrator industry suffix")), ALOAD);
    }

    private static void checkHelperLoads(AbstractInsnNode call, int mod, int industry) {
        require(isHelper(call) && local(previous(call), ALOAD) == industry && local(previous(previous(call)), ALOAD) == mod,
                "administrator helper arguments drift");
    }

    private static boolean isHelper(AbstractInsnNode node) {
        return node instanceof MethodInsnNode m && m.getOpcode() == INVOKESTATIC && m.name.equals(HELPER) && m.desc.equals(HELPER_DESC);
    }

    private static <T> T only(List<T> matches, String description) {
        require(matches.size() == 1, "expected one " + description + ", found " + matches.size());
        return matches.get(0);
    }

    static AbstractInsnNode next(AbstractInsnNode node) {
        if (node == null) return null;
        do { node = node.getNext(); } while (node != null && node.getOpcode() < 0);
        return node;
    }

    static AbstractInsnNode previous(AbstractInsnNode node) {
        if (node == null) return null;
        do { node = node.getPrevious(); } while (node != null && node.getOpcode() < 0);
        return node;
    }

    private static AbstractInsnNode relative(AbstractInsnNode node, int offset) {
        for (int step = 0; step < Math.abs(offset); step++) node = offset < 0 ? previous(node) : next(node);
        return node;
    }

    private static int local(AbstractInsnNode node, int opcode) {
        require(node instanceof VarInsnNode && node.getOpcode() == opcode, "administrator local operand drift");
        return ((VarInsnNode) node).var;
    }

    private static void requireTo(AbstractInsnNode node, int opcode, AbstractInsnNode target) {
        require(node instanceof JumpInsnNode j && j.getOpcode() == opcode && next(j.label) == target,
                "administrator branch target drift");
    }

    private static boolean call(AbstractInsnNode node, String owner, String name, String descriptor) {
        return node instanceof MethodInsnNode m && m.owner.equals(owner) && m.name.equals(name) && m.desc.equals(descriptor);
    }

    private static boolean field(AbstractInsnNode node, String name, String descriptor) {
        return node instanceof FieldInsnNode f && f.getOpcode() == GETFIELD && f.owner.equals(MOD)
                && f.name.equals(name) && f.desc.equals(descriptor);
    }

    private static boolean modifyFlat(AbstractInsnNode node) { return call(node, STAT, "modifyFlat", FLAT); }
    private static boolean literal(AbstractInsnNode node, Object value) {
        return node instanceof LdcInsnNode l && value.equals(l.cst);
    }
}
