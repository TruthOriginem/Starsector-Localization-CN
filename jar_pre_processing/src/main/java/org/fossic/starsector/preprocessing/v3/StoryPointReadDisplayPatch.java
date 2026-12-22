package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.JarWorkspace.API_JAR;
import static org.fossic.starsector.preprocessing.JarWorkspace.OBF_JAR;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.require;
import static org.objectweb.asm.Opcodes.*;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.fossic.starsector.preprocessing.v3.OrdinaryShadowMain.WritePlan;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.VarInsnNode;

/** RC10: one mutable default, native field reads and ordinary display strings in both Jars. */
final class StoryPointReadDisplayPatch {
    private static final String STORY_CN = "故事";
    private static final String MISC = SkillDisplayPatch.MISC;
    private static final String STR = "Ljava/lang/String;";
    private static final String BUILDER = "java/lang/StringBuilder";
    private static final String API_ANCHOR = API_JAR + "#006029";
    private static final String APTITUDE_BODY = API_JAR + "#006030";
    private static final String OBF_ANCHOR = OBF_JAR + "#003081";
    private static final String RETIRED = API_JAR + "#007391";
    private static final int DEFAULT = 122;

    private StoryPointReadDisplayPatch() {}

    // Membership uses resolved sites, excluding unrelated labels, multipliers and sound IDs.
    // A nonzero nounLocal marks STORY + " " + local(point/points). Spaces after numbers stay untouched.
    record Display(String owner, String method, String desc, int size, List<Integer> reads, Set<Integer> literals,
                   int nounLocal, List<Integer> spaces) {
        Display(String owner, String method, String desc, int size, List<Integer> reads, Set<Integer> literals) {
            this(owner, method, desc, size, reads, literals, 0, List.of());
        }

        Display {
            owner = "com/fs/starfarer/" + owner;
        }

        String jar() { return owner.startsWith("com/fs/starfarer/api/") ? API_JAR : OBF_JAR; }
    }

    static final List<Display> DISPLAYS = List.of(
            new Display("api/characters/SkillsChangeOfficerEffect$2", "createTooltip", "(Lcom/fs/starfarer/api/ui/TooltipMakerAPI;ZLjava/lang/Object;)V",
                    66, List.of(56), Set.of(47, 59)),
            new Display("api/impl/campaign/econ/impl/BaseIndustry", "addImproveDesc", "(Lcom/fs/starfarer/api/ui/TooltipMakerAPI;Lcom/fs/starfarer/api/campaign/econ/Industry$ImprovementDescriptionMode;)V",
                    117, List.of(85, 98), Set.of(83, 87, 101)),
            new Display("api/impl/campaign/rulecmd/SetStoryOption$1", "createTooltip", "(Lcom/fs/starfarer/api/ui/TooltipMakerAPI;Z)V",
                    58, List.of(33), Set.of(21, 26, 31, 39), 6, List.of(35)),
            new Display("api/impl/campaign/rulecmd/SetStoryOption$BaseOptionStoryPointActionDelegate", "addActionCostSection", "(Lcom/fs/starfarer/api/ui/TooltipMakerAPI;)V",
                    192, List.of(31, 51, 89, 114, 140, 166), Set.of(21, 33, 41, 53, 74, 91, 99, 116, 138, 142, 154, 159, 164, 172), 6, List.of(168)),
            new Display("api/impl/campaign/skills/AptitudeDesc$Level0", "getString", "()Ljava/lang/String;",
                    14, List.of(4), Set.of(2, 6, 10)),
            new Display("api/impl/campaign/skills/AptitudeDesc$Level0", "getHighlights", "()[Ljava/lang/String;",
                    26, List.of(19), Set.of(21)),
            new Display("api/impl/campaign/tutorial/TutorialLevelUpDialogPluginImpl", "optionSelected", "(Ljava/lang/String;Ljava/lang/Object;)V",
                    172, List.of(44, 60, 90, 102), Set.of(42, 46, 48, 50, 63, 88, 92, 105)),
            new Display("campaign/CharacterStats", "spendStoryPoints", "(IZLcom/fs/starfarer/api/campaign/TextPanelAPI;ZFLjava/lang/String;)V",
                    195, List.of(51, 88), Set.of(36, 41, 45), 8, List.of(53, 90)),
            new Display("campaign/CharacterStats", "addStoryPoints", "(ILcom/fs/starfarer/api/campaign/TextPanelAPI;Z)V",
                    108, List.of(23, 48, 75), Set.of(8, 13, 17), 4, List.of(25, 50, 77)),
            new Display("campaign/CharacterStats", "levelUpIfNeeded", "(Lcom/fs/starfarer/api/campaign/TextPanelAPI;)V",
                    508, List.of(187, 320, 348, 376), Set.of(181, 185, 189, 303, 309, 313, 326), 8, List.of(322, 350, 378)),
            new Display("coreui/Oo0o$1", "createImpl", "(Z)V",
                    393, List.of(187, 193, 227, 250, 353, 359), Set.of(185, 189, 191, 195, 197, 225, 229, 252, 341, 346, 351, 355, 357, 365), 23, List.of(361)),
            new Display("coreui/R", "sizeChanged", "(FF)V",
                    691, List.of(351, 650), Set.of(341, 353, 640, 652)),
            new Display("coreui/l$4", "createImpl", "(Z)V",
                    52, List.of(43), Set.of(41, 45)),
            new Display("coreui/l$5", "createImpl", "(Z)V",
                    130, List.of(34, 47), Set.of(32, 36, 50)),
            new Display("coreui/l$6", "createImpl", "(Z)V",
                    177, List.of(51, 65, 83, 89, 123, 150, 156), Set.of(49, 53, 67, 81, 85, 87, 91, 93, 121, 125, 127, 141, 148, 152, 154, 158)),
            new Display("coreui/l", "ÓØ0000", "()V",
                    923, List.of(182), Set.of(186)),
            new Display("coreui/l", "float.class", "()V",
                    150, List.of(56, 62, 103, 114), Set.of(54, 58, 60, 64, 105, 116)),
            new Display("coreui/l", "getRequirementsText", "(Ljava/lang/String;)Lcom/fs/starfarer/coreui/l$oo;",
                    323, List.of(182, 193, 248, 310), Set.of(180, 184, 195, 246, 250, 308, 312)),
            new Display("coreui/refit/ModPickerDialogV3$PermaModInfoWidget$3", "createImpl", "(Z)V",
                    48, List.of(9, 15), Set.of(7, 11, 13, 17, 31, 36)),
            new Display("coreui/refit/ModPickerDialogV3$PermaModInfoWidget$8", "createImpl", "(Z)V",
                    36, List.of(9, 15), Set.of(7, 11, 13, 17)),
            new Display("coreui/refit/ModPickerDialogV3$PermaModInfoWidget$9", "createImpl", "(Z)V",
                    320, List.of(50, 65, 243, 256), Set.of(48, 52, 54, 68, 241, 245, 259)),
            new Display("coreui/refit/ModPickerDialogV3$PermaModInfoWidget", "<init>", "(Lcom/fs/starfarer/coreui/refit/ModPickerDialogV3;FF)V",
                    602, List.of(25), Set.of(29)),
            new Display("coreui/refit/ModPickerDialogV3", "tableRowSelected", "(Lcom/fs/starfarer/campaign/ui/UITable;Lcom/fs/starfarer/campaign/ui/new;Ljava/lang/Object;)V",
                    409, List.of(322), Set.of(320, 324)),
            new Display("coreui/refit/ModWidget$1", "createImpl", "(Z)V",
                    145, List.of(9, 24, 67, 82), Set.of(7, 11, 13, 27, 65, 69, 71, 85)),
            new Display("ui/d$1", "advanceImpl", "(F)V",
                    36, List.of(9), Set.of(13)),
            new Display("ui/d", "createStoryPointsLabel", "(Ljava/lang/String;F)Lcom/fs/starfarer/ui/d;",
                    76, List.of(11, 26), Set.of(15, 30)),
            new Display("ui/d", "createRemainingStoryPointsLabel", "(Ljava/lang/String;FLcom/fs/starfarer/ui/d$o;)Lcom/fs/starfarer/ui/interfacenew;",
                    90, List.of(10, 25), Set.of(14, 29)),
            new Display("ui/impl/StandardTooltipV2$1", "beforeShown", "()V",
                    1232, List.of(621, 647), Set.of(619, 623, 627, 641, 649, 653)),
            new Display("ui/impl/StandardTooltipV2Expandable", "addStoryPointUseInfo", "(FIFZ)V",
                    187, List.of(27, 47, 84, 108, 136, 161), Set.of(17, 29, 37, 49, 70, 86, 94, 110, 134, 138, 149, 154, 159, 167), 8, List.of(163)),
            new Display("ui/newui/FleetMemberRecoveryDialog$7", "createImpl", "(Z)V",
                    48, List.of(9, 15), Set.of(7, 11, 13, 17, 43)),
            new Display("ui/newui/FleetMemberRecoveryDialog", "<init>", "(Ljava/lang/String;Lcom/fs/starfarer/api/campaign/TextPanelAPI;Ljava/util/List;Ljava/util/List;Lcom/fs/starfarer/ui/interfacenew;Lcom/fs/starfarer/ui/oo0OOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOO$o;Lcom/fs/starfarer/api/campaign/FleetMemberPickerListener;)V",
                    1411, List.of(667, 1244, 1259), Set.of(671, 1242, 1246, 1262)));

    record DerivedWrite(String key, String owner, String method, String desc, int ordinal,
                        String expected, String translated) {}

    /** One per manifest. Feed resolved ordinary operands only, before adding derived writes. */
    static final class Plan {
        private final String jar;
        private final Set<Site> missing = new HashSet<>();
        private final Set<Site> reserved = new HashSet<>();
        private final List<DerivedWrite> derived = new ArrayList<>();
        private boolean selected;

        private record Site(String owner, String method, String desc, int ordinal) {}

        private static final String APTITUDE = "com/fs/starfarer/api/impl/campaign/skills/AptitudeDesc$Level0";
        private static final Site HIGHLIGHT = new Site(APTITUDE, "getHighlights", "()[Ljava/lang/String;", 21);
        private static final Site BODY = new Site(APTITUDE, "getString", "()Ljava/lang/String;", 2);
        private static final Site PLURAL = new Site("com/fs/starfarer/coreui/Oo0o$1", "createImpl", "(Z)V", 341);

        Plan(String jar) {
            require(API_JAR.equals(jar) || OBF_JAR.equals(jar), "unexpected STORY Jar: " + jar);
            this.jar = jar;
            if (API_JAR.equals(jar)) {
                derived.add(new DerivedWrite(API_ANCHOR, MISC, "<clinit>", "()V", DEFAULT, "story", STORY_CN));
            }
            for (var d : DISPLAYS) if (jar.equals(d.jar())) {
                for (var at : d.literals) missing.add(new Site(d.owner, d.method, d.desc, at));
                for (var at : d.reads) reserved.add(new Site(d.owner, d.method, d.desc, at));
                for (var at : d.spaces) {
                    require(d.reads.contains(at - 2), "unpaired STORY separator @" + at);
                    derived.add(new DerivedWrite(API_JAR.equals(jar) ? API_ANCHOR : OBF_ANCHOR,
                            d.owner, d.method, d.desc, at, " ", ""));
                }
            }
            for (var w : derived) reserved.add(new Site(w.owner, w.method, w.desc, w.ordinal));
        }

        String accept(String key, String owner, String method, String desc, int ordinal, String source, String text) {
            var site = new Site(owner, method, desc, ordinal);
            require(!RETIRED.equals(key) && !reserved.contains(site), "reserved STORY operand: " + key + " @" + ordinal);
            // Pin both anchors in both directions: a Tiny alias must not bypass the paired-plan check.
            require(API_ANCHOR.equals(key) == HIGHLIGHT.equals(site) && OBF_ANCHOR.equals(key) == PLURAL.equals(site)
                    && APTITUDE_BODY.equals(key) == BODY.equals(site), "STORY binding drift: " + key);
            if (!missing.contains(site)) return text;
            checkFormat(key, source, text);
            require(!source.equals(text) && !text.isBlank() && text.codePoints().anyMatch(c ->
                    Character.UnicodeScript.of(c) == Character.UnicodeScript.HAN || c == '。'),
                    "missing Chinese STORY fragment: " + key);
            if (source.strip().equals("point") || source.strip().equals("points")) {
                require(text.equals(source.endsWith("\n") ? "点\n" : "点"), "invalid STORY noun: " + key);
            } else if (source.startsWith(" point")) {
                require(text.startsWith("点"), "invalid STORY suffix: " + key);
            }
            missing.remove(site);
            selected = true;
            return text;
        }

        List<DerivedWrite> derivedWrites() {
            if (!selected) return List.of();
            if (!missing.isEmpty()) throw new IllegalArgumentException("incomplete STORY group in " + jar
                    + ": missing " + missing.size() + " including " + missing.iterator().next());
            return List.copyOf(derived);
        }
    }

    private static void checkFormat(String key, String source, String text) {
        if (source.equals("% bonus XP")) {
            require(text.startsWith("%") && text.lastIndexOf('%') == 0 && !text.startsWith("%s"), "invalid STORY bonus percent: " + key);
        } else {
            require(source.split("%s", -1).length == text.split("%s", -1).length
                    && !text.replace("%s", "").contains("%"), "invalid STORY format slots: " + key);
        }
        if (source.endsWith("\n")) {
            require(text.endsWith(source.endsWith("\n\n") ? "\n\n" : "\n"), "missing STORY line break: " + key);
        }
        if (APTITUDE_BODY.equals(key)) {
            require(text.lines().count() == source.lines().count() && !text.contains("{") && !text.contains("}"),
                    "invalid aptitude prefix format: " + key);
        }
    }

    static void validate(WritePlan api, WritePlan obf) {
        require((api.change(API_ANCHOR) != null) == (obf.change(OBF_ANCHOR) != null),
                "STORY requires both API and OBF translations or neither");
    }

    static void requireStandalone(WritePlan plan) {
        require(plan.change(API_ANCHOR) == null && plan.change(OBF_ANCHOR) == null,
                "STORY requires a paired Jar build");
    }

    static LdcInsnNode initializer(ClassNode node) {
        require(MISC.equals(node.name), "unexpected Misc class identity");
        var fields = node.fields.stream().filter(f -> "STORY".equals(f.name)).toList();
        require(fields.size() == 1 && STR.equals(fields.get(0).desc) && fields.get(0).value == null
                && fields.get(0).access == (ACC_PUBLIC | ACC_STATIC), "Misc.STORY must remain public static and mutable");
        var initializers = node.methods.stream().filter(m -> "<clinit>".equals(m.name)).toList();
        require(initializers.size() == 1 && "()V".equals(initializers.get(0).desc)
                && initializers.get(0).access == ACC_STATIC, "Misc initializer drift");
        var code = ops(initializers.get(0));
        require(code.size() == 230 && code.get(DEFAULT) instanceof LdcInsnNode l && "story".equals(l.cst)
                && code.get(DEFAULT).getNext() == code.get(DEFAULT + 1)
                && field(code.get(DEFAULT + 1), PUTSTATIC), "Misc.STORY producer drift");
        for (var method : node.methods) for (var op : method.instructions) {
            if (op instanceof FieldInsnNode f && MISC.equals(f.owner) && "STORY".equals(f.name)) {
                require(field(f, GETSTATIC) || f == code.get(DEFAULT + 1), "unexpected Misc.STORY access");
            }
        }
        return (LdcInsnNode) code.get(DEFAULT);
    }

    /** Check the unmodified class and planned operands. Never substitute an instruction or change the edits. */
    static void verify(ClassNode node, Map<LdcInsnNode, String> edits) {
        if (MISC.equals(node.name)) {
            var producer = initializer(node);
            require(!edits.containsKey(producer) || STORY_CN.equals(edits.get(producer)), "invalid STORY default");
        }
        for (var display : DISPLAYS) {
            if (!display.owner.equals(node.name)) continue;
            var methods = node.methods.stream().filter(m -> display.method.equals(m.name) && display.desc.equals(m.desc)).toList();
            require(methods.size() == 1, "missing or ambiguous STORY method: " + display.method);
            var code = ops(methods.get(0));
            require(code.size() == display.size, "STORY method size drift: " + display.method);
            var reads = new ArrayList<Integer>();
            for (int i = 0; i < code.size(); i++) {
                var op = code.get(i);
                if (op instanceof FieldInsnNode f && MISC.equals(f.owner) && "STORY".equals(f.name)) {
                    require(field(op, GETSTATIC) && i + 1 < code.size() && consumer(code.get(i + 1)),
                            "invalid STORY access: " + display.method + " @" + i);
                    reads.add(i);
                }
            }
            require(reads.equals(display.reads), "STORY read drift: " + display.method + " " + reads);
            int changed = 0;
            for (var at : display.literals) {
                require(code.get(at) instanceof LdcInsnNode l && l.cst instanceof String, "STORY literal drift @" + at);
                if (edits.containsKey(code.get(at))) changed++;
            }
            require(changed == 0 || changed == display.literals.size(), "partial STORY edits: " + display.method);
            if (changed > 0 && display.owner.equals("com/fs/starfarer/coreui/l$6")) {
                require(edits.get(code.get(125)).contains(edits.get(code.get(141))),
                        "STORY bonus experience highlight missing in body");
            }
            for (var at : display.spaces) {
                require(field(code.get(at - 2), GETSTATIC) && append(code.get(at - 1))
                        && code.get(at) instanceof LdcInsnNode l && " ".equals(l.cst) && append(code.get(at + 1))
                        && code.get(at + 2) instanceof VarInsnNode v && v.getOpcode() == ALOAD && v.var == display.nounLocal
                        && append(code.get(at + 3)), "STORY separator drift @" + at);
                for (int i = at - 2; i < at + 3; i++) {
                    require(code.get(i).getNext() == code.get(i + 1), "metadata in STORY join @" + at);
                }
                require(changed == 0 ? !edits.containsKey(code.get(at)) : "".equals(edits.get(code.get(at))),
                        "missing or unexpected STORY separator edit @" + at);
            }
        }
    }

    private static boolean field(AbstractInsnNode op, int opcode) {
        return op instanceof FieldInsnNode f && f.getOpcode() == opcode && MISC.equals(f.owner)
                && "STORY".equals(f.name) && STR.equals(f.desc);
    }

    private static boolean append(AbstractInsnNode op) {
        return op instanceof MethodInsnNode m && m.getOpcode() == INVOKEVIRTUAL && !m.itf && BUILDER.equals(m.owner)
                && "append".equals(m.name) && ("(" + STR + ")L" + BUILDER + ";").equals(m.desc);
    }

    private static boolean consumer(AbstractInsnNode op) {
        return append(op) || op instanceof MethodInsnNode m && m.getOpcode() == INVOKESTATIC && !m.itf
                && (MISC.equals(m.owner) && "ucFirst".equals(m.name) && ("(" + STR + ")" + STR).equals(m.desc)
                || "java/lang/String".equals(m.owner) && "valueOf".equals(m.name)
                        && ("(Ljava/lang/Object;)" + STR).equals(m.desc));
    }
}
