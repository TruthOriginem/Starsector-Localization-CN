package org.fossic.starsector.preprocessing.v3;

import java.util.List;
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

/** RC10: localize the three recomputed bonus descriptions together with both commodity predicates. */
final class MarketAdminDisplayPatch {
    static final String COMMODITY_OWNER = "shadow/starfarer_obf/class_000149", COMMODITY_METHOD = "method_000267";
    static final String MARKET_OWNER = "shadow/starfarer_obf/class_000057", MARKET_METHOD = "method_000126";
    static final String PRODUCER_OWNER = "shadow/starfarer_api/class_000126", PRODUCER_METHOD = "method_000278";
    static final String FUEL_OWNER = "shadow/starfarer_api/fuelProduction", FUEL_METHOD = "applyFuelProduction";
    static final String DISPLAY_DESC = "(Z)V";
    static final String BASE = "com/fs/starfarer/api/impl/campaign/econ/impl/BaseIndustry";
    static final String FUEL = "com/fs/starfarer/api/impl/campaign/econ/impl/FuelProduction";
    static final String INDUSTRY = "com/fs/starfarer/api/campaign/econ/Industry";
    static final String STAT = "com/fs/starfarer/api/combat/MutableStat", MOD = STAT + "$StatMod";
    static final String TEXT = "Ljava/lang/String;", ENGLISH = "Administrator";
    static final String CHINESE = "管理员";
    static final String COMMODITY = "com/fs/starfarer/campaign/ui/marketinfo/CommodityTooltipFactory$1";
    static final String MARKET = "com/fs/starfarer/campaign/command/MarketTooltipFactory$8";
    // The standalone pre-slim probe also uses these to identify the former injected methods.
    static final String HELPER = "scLoc$administratorDisplay";
    static final String HELPER_DESC = "(" + TEXT + "L" + MOD + ";L" + INDUSTRY + ";)" + TEXT;
    private static final String FLAT = "(" + TEXT + "F" + TEXT + ")V";
    private static final String STRING = "java/lang/String";
    private static final String STRING_TEST = "(" + TEXT + ")Z";
    private static final String OBJECT_TEST = "(Ljava/lang/Object;)Z";

    private MarketAdminDisplayPatch() {}

    static void checkOrdinaryBinding(String key, String owner, String method, String desc, int ordinal) {
        boolean base = (PRODUCER_OWNER.equals(owner) && PRODUCER_METHOD.equals(method))
                || (BASE.equals(owner) && "updateSupplyAndDemandModifiers".equals(method));
        boolean fuel = (FUEL_OWNER.equals(owner) && FUEL_METHOD.equals(method))
                || (FUEL.equals(owner) && "apply".equals(method));
        boolean market = (MARKET_OWNER.equals(owner) && MARKET_METHOD.equals(method))
                || (MARKET.equals(owner) && "createImpl".equals(method));
        boolean commodity = (COMMODITY_OWNER.equals(owner) && COMMODITY_METHOD.equals(method))
                || (COMMODITY.equals(owner) && "createImpl".equals(method));
        require(!List.of("starfarer.api.jar#001369", "starfarer.api.jar#001370",
                        "starfarer_obf.jar#001474", "starfarer_obf.jar#001475").contains(key)
                && !(base && "()V".equals(desc) && (ordinal == 20 || ordinal == 23 || ordinal == 35 || ordinal == 38))
                && !(fuel && "()V".equals(desc) && ordinal >= 0 && ordinal < 64)
                && !(commodity && DISPLAY_DESC.equals(desc) && ordinal >= 387 && ordinal <= 493)
                && !(market && DISPLAY_DESC.equals(desc) && ordinal >= 420 && ordinal <= 450),
                "reserved administrator input: " + key);
    }

    static void producers(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        identity(map, PRODUCER_OWNER, BASE, stock, overlay);
        var original = map.method(stock, PRODUCER_METHOD, "()V");
        var target = map.method(overlay, PRODUCER_METHOD, "()V");
        requireStockShape(original, target, 57);
        baseSites(original);
        baseSites(target).forEach(site -> site.cst = CHINESE);
    }

    private static List<LdcInsnNode> baseSites(MethodNode method) {
        // Loading a campaign runs Economy.tripleStep -> Market.reapplyIndustries. Both saved
        // maps are cleared here, before the same source slots are repopulated (even for equal values).
        var code = ops(method);
        require(method.name.equals("updateSupplyAndDemandModifiers")
                && statField(code.get(1), BASE, "supplyBonus") && call(code.get(2), STAT, "unmodify", "()V")
                && statField(code.get(4), BASE, "demandReduction") && call(code.get(5), STAT, "unmodify", "()V"),
                "administrator bonus reset drift");
        return List.of(producer(code, 23, BASE, "supplyBonus", ICONST_1, "supply_bonus"),
                producer(code, 38, BASE, "demandReduction", ICONST_1, "demand_reduction"));
    }

    static void fuel(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        identity(map, FUEL_OWNER, FUEL, stock, overlay);
        require(BASE.equals(stock.superName) && BASE.equals(overlay.superName), "wrong FuelProduction superclass");
        var before = map.method(stock, FUEL_METHOD, "()V");
        var after = map.method(overlay, FUEL_METHOD, "()V");
        requireStockShape(before, after, 64);
        fuelSite(before);
        fuelSite(after).cst = CHINESE;
    }

    private static LdcInsnNode fuelSite(MethodNode method) {
        var code = ops(method);
        require(method.name.equals("apply") && code.get(2).getOpcode() == INVOKESPECIAL && call(code.get(2), BASE, "apply", "(Z)V"),
                "FuelProduction must apply the base bonuses first");
        require(literal(code.get(23), "volatiles") && literal(code.get(27), "heavy_machinery")
                && literal(code.get(33), "fuel") && literal(code.get(43), "volatiles") && literal(code.get(54), "fuel"),
                "FuelProduction commodity key drift");
        return producer(code, 16, FUEL, "supplyBonus", ICONST_2, "fuel_supply_bonus");
    }

    private static boolean statField(AbstractInsnNode node, String owner, String name) {
        return node instanceof FieldInsnNode f && f.getOpcode() == GETFIELD && f.owner.equals(owner)
                && f.name.equals(name) && f.desc.equals("L" + STAT + ";");
    }

    private static LdcInsnNode producer(List<AbstractInsnNode> code, int at, String owner, String stat, int slot, String key) {
        require(statField(code.get(at - 12), owner, stat) && code.get(at - 10).getOpcode() == slot
                && call(code.get(at - 9), owner, "getModId", "(I)" + TEXT)
                && code.stream().filter(n -> literal(n, key)).count() == 1 && literal(code.get(at - 3), key)
                && code.get(at - 2).getOpcode() == FCONST_0
                && call(code.get(at - 1), "com/fs/starfarer/api/util/DynamicStatsAPI", "getValue", "(" + TEXT + "F)F")
                && literal(code.get(at), ENGLISH) && modifyFlat(code.get(at + 1)),
                "administrator producer drift: " + key);
        return (LdcInsnNode) code.get(at);
    }

    private static void identity(DisplayShadowMain.ResolvedClass map, String intermediary, String owner,
                                 ClassNode stock, ClassNode overlay) {
        require(intermediary.equals(map.intermediary()) && owner.equals(map.source())
                && owner.equals(stock.name) && owner.equals(overlay.name)
                && overlay.methods.stream().noneMatch(m -> HELPER.equals(m.name)), "wrong or patched administrator owner");
    }

    static void commodity(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        identity(map, COMMODITY_OWNER, COMMODITY, stock, overlay);
        var original = map.method(stock, COMMODITY_METHOD, DISPLAY_DESC);
        var target = map.method(overlay, COMMODITY_METHOD, DISPLAY_DESC);
        require(original.name.equals("createImpl"), "wrong commodity method");
        requireStockShape(original, target, 954);
        commoditySites(original, false);
        commoditySites(target, false);
        var code = ops(target);
        ((LdcInsnNode) code.get(403)).cst = CHINESE;
        ((LdcInsnNode) code.get(457)).cst = CHINESE;
    }

    static void market(DisplayShadowMain.ResolvedClass map, ClassNode stock, ClassNode overlay) {
        identity(map, MARKET_OWNER, MARKET, stock, overlay);
        var original = map.method(stock, MARKET_METHOD, DISPLAY_DESC);
        var target = map.method(overlay, MARKET_METHOD, DISPLAY_DESC);
        require(original.name.equals("createImpl"), "wrong market method");
        requireStockShape(original, target, 875);
        marketSite(original, false);
        marketSite(target, false);
    }

    // The test probe uses these same anchors to replay exact instruction slices from the real jars.
    record Site(AbstractInsnNode start, AbstractInsnNode end, AbstractInsnNode rawDescription,
                int industry, int mod, int output) {}
    record CommoditySites(Site direct, Site bonus) {}

    static CommoditySites commoditySites(MethodNode method, boolean patched) {
        var code = ops(method);
        var comparisons = code.stream().filter(n -> call(n, STRING, "startsWith", STRING_TEST)).toList();
        require(comparisons.size() == 2, "expected two RC10 Administrator predicates");
        require(comparisons.stream().allMatch(n -> literal(previous(n), ENGLISH)),
                "RC10 Administrator predicate value drift (#001474–001475)");
        require(code.indexOf(comparisons.get(0)) == 404 && code.indexOf(comparisons.get(1)) == 458,
                "administrator predicate ordinal drift");
        return new CommoditySites(commoditySite(code, comparisons.get(0), false, false),
                commoditySite(code, comparisons.get(1), true, patched));
    }

    private static Site commoditySite(List<AbstractInsnNode> code, AbstractInsnNode comparison, boolean bonus,
                                      boolean patched) {
        var tail = code.subList(code.indexOf(comparison) + 1, code.size());
        var end = tail.stream().filter(MarketAdminDisplayPatch::modifyFlat).findFirst()
                .orElseThrow(() -> new IllegalArgumentException("missing commodity modifier copy"));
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
        require(literal(previous(endsWith), ")") && call(endsWith, STRING, "endsWith", STRING_TEST),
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
                    && call(contains, "java/util/HashMap", "containsKey", OBJECT_TEST),
                    "administrator from-other check drift");
            requireTo(next(contains), IFNE, merge);
        } else {
            int index = code.indexOf(start) - 6;
            require(index >= 0, "missing ind_sb guard");
            var guard = code.subList(index, index + 6);
            require(literal(guard.get(0), "ind_sb") && local(guard.get(1), ALOAD) == mod
                    && field(guard.get(2), "source", TEXT) && call(guard.get(3), STRING, "equals", OBJECT_TEST),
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
        var copy = tail.stream().filter(MarketAdminDisplayPatch::modifyFlat).findFirst()
                .orElseThrow(() -> new IllegalArgumentException("missing market modifier copy"));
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
        require(literal(relative(copy, -9), "bonus_ ") && field(relative(copy, -6), "source", TEXT)
                && field(relative(copy, -2), "value", "F"), "market bonus copy drift");
        if (patched) checkHelperLoads(helperCall, mod, industry);
        return new Site(start, end, desc, industry, mod, -1);
    }

    private static int industryLocal(List<AbstractInsnNode> body) {
        var name = only(body.stream().filter(n -> call(n, INDUSTRY, "getCurrentName", "()" + TEXT)).toList(),
                "administrator industry suffix");
        require(literal(relative(name, -3), " (") && literal(relative(name, 2), ")"), "administrator suffix delimiters");
        return local(previous(name), ALOAD);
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
