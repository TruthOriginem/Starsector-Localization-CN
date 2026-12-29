package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.require;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.requireStockShape;
import static org.objectweb.asm.Opcodes.*;

import java.util.List;
import java.util.Set;
import org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ResolvedClass;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FrameNode;
import org.objectweb.asm.tree.JumpInsnNode;
import org.objectweb.asm.tree.LabelNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.LookupSwitchInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TableSwitchInsnNode;
import org.objectweb.asm.tree.VarInsnNode;

/**
 * RC10-only display ASM for located-string regex control sites in:
 * - {@code PersonBountyIntel#createSmallDescription} (API#002102..002105)
 * - {@code SurveyDataSpecial#initPlanetSurveyData} (API#005994)
 *
 * Keep the English substitutions at the start of the template only. Chinese bounty text
 * supplies the hiding context before the shared location, never inside a generated name.
 */
final class LocatedStringRegexDisplayPatch {
    static final String BOUNTY_OWNER = "shadow/starfarer_api/class_000220";
    static final String BOUNTY_SOURCE = "com/fs/starfarer/api/impl/campaign/intel/PersonBountyIntel";
    static final String BOUNTY_METHOD = "method_000530";
    static final String BOUNTY_SOURCE_METHOD = "createSmallDescription";
    static final String BOUNTY_DESC = "(Lcom/fs/starfarer/api/ui/TooltipMakerAPI;FF)V";
    static final int BOUNTY_OPS = 642;
    // Reject stale injected methods and bindings. No helpers are emitted.
    static final String BOUNTY_HELPER = "cn$replaceLocatedString";

    static final String SURVEY_OWNER = "shadow/starfarer_api/class_000589";
    static final String SURVEY_SOURCE = "com/fs/starfarer/api/impl/campaign/rulecmd/salvage/special/SurveyDataSpecial";
    static final String SURVEY_METHOD = "method_001553";
    static final String SURVEY_SOURCE_METHOD = "initPlanetSurveyData";
    static final String SURVEY_DESC = "()V";
    static final int SURVEY_OPS = 274;
    static final String SURVEY_HELPER = "cn$stripLocatedPrefix";

    static final String SURVEY_PREFIX = "\\A(?:located |正(?=在|沿轨道))";
    static final String ORBIT_PREFIX = "\\Aorbiting(?= )";
    // "located inside ..." also uses the stock replacement, leaving "side ..." intact.
    static final String LOCATED_PREFIX = "\\Alocated in(?= |side )";

    private static final String STRING = "java/lang/String";
    private static final String STR = "Ljava/lang/String;";
    private static final String REGEX_DESC = "(" + STR + STR + ")" + STR;
    private static final String BREADCRUMB = "com/fs/starfarer/api/impl/campaign/rulecmd/salvage/special/BreadcrumbSpecial";
    private static final String TOKEN = "Lcom/fs/starfarer/api/campaign/SectorEntityToken;";

    private static final Set<String> RESERVED_KEYS = Set.of(
            "starfarer.api.jar#002102",
            "starfarer.api.jar#002103",
            "starfarer.api.jar#002104",
            "starfarer.api.jar#002105",
            "starfarer.api.jar#005994");
    private static final Set<Integer> BOUNTY_ORDINALS = Set.of(184, 185, 189, 190);
    private static final Set<Integer> SURVEY_ORDINALS = Set.of(48, 49);

    private LocatedStringRegexDisplayPatch() {}

    static void checkOrdinaryBinding(String key, String owner, String method, String desc, int ordinal) {
        check(!RESERVED_KEYS.contains(key), "reserved located-string regex key: " + key);
        if (BOUNTY_OWNER.equals(owner) || BOUNTY_SOURCE.equals(owner)) {
            // RC10: the surname is compared with person data. Only the resulting fleet name is display text.
            check(!(("method_000534".equals(method) || "spawnFleet".equals(method))
                    && "()V".equals(desc) && ordinal == 38),
                    "reserved PersonBountyIntel surname predicate: " + key);
            check(!BOUNTY_HELPER.equals(method), "reserved located-string helper: " + key);
            check(!((BOUNTY_METHOD.equals(method) || BOUNTY_SOURCE_METHOD.equals(method))
                    && BOUNTY_DESC.equals(desc) && BOUNTY_ORDINALS.contains(ordinal)),
                    "reserved PersonBountyIntel regex control site: " + key + " @" + ordinal);
        }
        if (SURVEY_OWNER.equals(owner) || SURVEY_SOURCE.equals(owner)) {
            check(!SURVEY_HELPER.equals(method), "reserved located-string helper: " + key);
            check(!((SURVEY_METHOD.equals(method) || SURVEY_SOURCE_METHOD.equals(method))
                    && SURVEY_DESC.equals(desc) && SURVEY_ORDINALS.contains(ordinal)),
                    "reserved SurveyDataSpecial regex control site: " + key + " @" + ordinal);
        }
    }

    static void personBounty(ResolvedClass map, ClassNode stock, ClassNode overlay) {
        var target = prepare(map, BOUNTY_OWNER, BOUNTY_SOURCE, BOUNTY_METHOD, BOUNTY_SOURCE_METHOD,
                BOUNTY_DESC, BOUNTY_OPS, BOUNTY_HELPER, stock, overlay);
        verifyBounty(map.method(stock, BOUNTY_METHOD, BOUNTY_DESC));
        var code = verifyBounty(target);
        ((LdcInsnNode) code.get(184)).cst = ORBIT_PREFIX;
        ((LdcInsnNode) code.get(189)).cst = LOCATED_PREFIX;
    }

    static void surveyData(ResolvedClass map, ClassNode stock, ClassNode overlay) {
        var target = prepare(map, SURVEY_OWNER, SURVEY_SOURCE, SURVEY_METHOD, SURVEY_SOURCE_METHOD,
                SURVEY_DESC, SURVEY_OPS, SURVEY_HELPER, stock, overlay);
        verifySurvey(map.method(stock, SURVEY_METHOD, SURVEY_DESC));
        var code = verifySurvey(target);
        ((LdcInsnNode) code.get(48)).cst = SURVEY_PREFIX;
    }

    private static MethodNode prepare(ResolvedClass map, String stable, String source, String methodId,
                                      String methodName, String desc, int opCount, String helper,
                                      ClassNode stock, ClassNode overlay) {
        check(stable.equals(map.intermediary()) && source.equals(map.source())
                && source.equals(stock.name) && source.equals(overlay.name)
                && stock.version == overlay.version, "owner identity");
        check(overlay.methods.stream().noneMatch(m -> helper.equals(m.name))
                && overlay.fields.stream().noneMatch(f -> helper.equals(f.name)), "already patched");
        var original = map.method(stock, methodId, desc);
        var target = map.method(overlay, methodId, desc);
        check(methodName.equals(target.name) && desc.equals(target.desc)
                && (target.access & (ACC_STATIC | ACC_ABSTRACT | ACC_NATIVE)) == 0, "method signature");
        requireStockShape(original, target, opCount);
        return target;
    }

    private static List<AbstractInsnNode> verifyBounty(MethodNode method) {
        var code = ops(method);
        check(code.size() == BOUNTY_OPS, "PersonBountyIntel instruction count");
        local(code, 180, ALOAD, 10);
        call(code, 181, INVOKESTATIC, BREADCRUMB, "getLocatedString", "(" + TOKEN + ")" + STR);
        local(code, 182, ASTORE, 11);
        checkRegexWindow(code, 183, 11, "orbiting", "hiding out near", "replaceAll");
        checkRegexWindow(code, 188, 11, "located in", "hiding out in", "replaceAll");
        var calls = code.stream().filter(n -> isRegexCall(n, "replaceAll")).toList();
        check(calls.size() == 2 && calls.get(0) == code.get(186) && calls.get(1) == code.get(191),
                "unexpected replaceAll sites");
        guardWindow(method, code, 180, 192);
        return code;
    }

    private static List<AbstractInsnNode> verifySurvey(MethodNode method) {
        var code = ops(method);
        check(code.size() == SURVEY_OPS, "SurveyDataSpecial instruction count");
        local(code, 43, ALOAD, 1);
        check(code.get(44).getOpcode() == ICONST_1, "withSystem flag @44");
        call(code, 45, INVOKESTATIC, BREADCRUMB, "getLocatedString", "(" + TOKEN + "Z)" + STR);
        local(code, 46, ASTORE, 4);
        checkRegexWindow(code, 47, 4, "located ", "", "replaceFirst");
        var calls = code.stream().filter(n -> isRegexCall(n, "replaceFirst")).toList();
        check(calls.size() == 1 && calls.get(0) == code.get(50), "unexpected replaceFirst sites");
        guardWindow(method, code, 43, 51);
        return code;
    }

    private static void checkRegexWindow(List<AbstractInsnNode> code, int at, int slot,
                                         String regex, String replacement, String method) {
        local(code, at, ALOAD, slot);
        literal(code, at + 1, regex);
        literal(code, at + 2, replacement);
        call(code, at + 3, INVOKEVIRTUAL, STRING, method, REGEX_DESC);
        local(code, at + 4, ASTORE, slot);
    }

    private static void guardWindow(MethodNode method, List<AbstractInsnNode> code, int start, int end) {
        for (var n = code.get(start).getNext(); n != code.get(end); n = n.getNext()) {
            check(!(n instanceof FrameNode), "unexpected frame in regex window @" + start + ".." + end);
        }
        var interior = code.subList(start + 1, end + 1);
        for (var insn : method.instructions) {
            if (insn instanceof JumpInsnNode j) check(!interior.contains(nextOp(j.label)), "jump enters regex window");
            else if (insn instanceof TableSwitchInsnNode sw) checkSwitch(interior, sw.dflt, sw.labels);
            else if (insn instanceof LookupSwitchInsnNode sw) checkSwitch(interior, sw.dflt, sw.labels);
        }
        for (var tcb : method.tryCatchBlocks) check(!interior.contains(nextOp(tcb.handler)), "catch enters regex window");
    }

    private static void checkSwitch(List<AbstractInsnNode> interior, LabelNode dflt, List<LabelNode> labels) {
        check(!interior.contains(nextOp(dflt)) && labels.stream().noneMatch(l -> interior.contains(nextOp(l))),
                "switch enters regex window");
    }

    private static AbstractInsnNode nextOp(AbstractInsnNode n) {
        while (n != null && n.getOpcode() < 0) n = n.getNext();
        return n;
    }

    private static void local(List<AbstractInsnNode> code, int i, int op, int slot) {
        check(code.get(i) instanceof VarInsnNode v && v.getOpcode() == op && v.var == slot, "local @" + i);
    }

    private static void literal(List<AbstractInsnNode> code, int i, String text) {
        check(code.get(i) instanceof LdcInsnNode l && text.equals(l.cst), "literal @" + i);
    }

    private static void call(List<AbstractInsnNode> code, int i, int op, String owner, String name, String desc) {
        check(code.get(i) instanceof MethodInsnNode m && m.getOpcode() == op && m.itf == (op == INVOKEINTERFACE)
                && owner.equals(m.owner) && name.equals(m.name) && desc.equals(m.desc), "call @" + i + " " + name);
    }

    private static boolean isRegexCall(AbstractInsnNode n, String name) {
        return n instanceof MethodInsnNode m && m.getOpcode() == INVOKEVIRTUAL
                && STRING.equals(m.owner) && name.equals(m.name) && REGEX_DESC.equals(m.desc);
    }

    private static void check(boolean ok, String reason) {
        require(ok, "located-string regex RC10: " + reason);
    }
}
