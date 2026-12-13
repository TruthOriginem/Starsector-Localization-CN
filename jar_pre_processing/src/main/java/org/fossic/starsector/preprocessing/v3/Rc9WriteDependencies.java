package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.JarWorkspace.API_JAR;
import static org.fossic.starsector.preprocessing.JarWorkspace.OBF_JAR;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.require;

import java.util.List;
import java.util.Map;
import org.fossic.starsector.preprocessing.v3.OrdinaryShadowMain.LiteralChange;
import org.fossic.starsector.preprocessing.v3.OrdinaryShadowMain.WritePlan;

/** RC9 display sentences whose reviewed fragments depend on actual writes in one or both core Jars. */
final class Rc9WriteDependencies {
    private record Prerequisite(String key, LiteralChange change) {}
    private record Group(String name, List<String> members, List<Prerequisite> prerequisites) {
        boolean selected(WritePlan api) {
            return members.stream().anyMatch(key -> api.change(key) != null);
        }
    }

    // Exact strings are intentional: the visible sentences are checked with these spaces and empty translations.
    private static final List<Group> GROUPS = List.of(
            new Group("luddic-doubled", List.of(api("001214"), api("001215"), api("001216"), api("001217")),
                    List.of(prerequisite(OBF_JAR, "000835", "at", ""), prerequisite(OBF_JAR, "000836", "on", ""))),
            new Group("coureuse-probe", List.of(api("004821")), List.of(
                    prerequisite(API_JAR, "005094", "Go to the ", "前往 "),
                    prerequisite(OBF_JAR, "000013", "Nebula", "星云"),
                    prerequisite(OBF_JAR, "000014", "nebula", "星云"),
                    prerequisite(OBF_JAR, "000015", "Star System", "星系"),
                    prerequisite(OBF_JAR, "000016", "system", "星系"))),
            salvorsTally("004029", emptyPlural("004027"), emptyPlural("004028")),
            salvorsTally("004031", emptyPlural("004030")),
            salvorsTally("004033", emptyPlural("004032")),
            salvorsTally("004035", emptyPlural("004034")),
            salvorsTally("004037", emptyPlural("004036"), prerequisite(API_JAR, "004038", " of salvage", "打捞来源")),
            salvorsTally("004042", prerequisite(API_JAR, "004041",
                    "A log of the salvage known to be available in the ", "一份记录，列出了已知在 ")));

    private static final Map<String, String> COMMODITY_CAPACITY_ORIGINALS = Map.of(
            "002265", "Your fleet's fuel tanks can hold an additional %s units of fuel.",
            "002267", "Your fleet's crew quarters can accommodate an additional %s personnel.",
            "002269", "Your fleet's holds can accommodate an additional %s units of cargo.");
    private static final String COMMODITY_TOTAL_PRICE_ID = "002271";
    private static final String COMMODITY_TOTAL_PRICE_ORIGINAL = "The total price is %s. You have %s available.";
    private static final List<String> COMMODITY_SHOW_TOTAL_IDS = List.of("002265", "002267", "002269", "002271");

    private Rc9WriteDependencies() {}

    static void validate(WritePlan api, WritePlan obf) {
        validateTutorialDeploy(obf);
        validatePlanetHazard(obf);
        validateMarketTooltipFactory8(obf);
        validatePlayerXpBonusMaxMult(obf);
        validateBaseIndustryShortage(api);
        validateCommodityShowTotal(api);
        validateFactionCommissionName(api);
        validateCoreRuleActivePersonHonorifics(api);
        for (var group : GROUPS) {
            if (!group.selected(api)) continue;
            for (var key : group.members()) {
                var change = api.change(key);
                require(change != null && !change.translated().isBlank(),
                        "write dependency " + group.name() + ": missing or blank member " + key);
            }
            for (var item : group.prerequisites()) {
                var actual = item.key().startsWith(API_JAR + "#") ? api.change(item.key()) : obf.change(item.key());
                require(item.change().equals(actual),
                        "write dependency " + group.name() + ": missing or changed prerequisite " + item.key());
            }
            if (group.name().equals("luddic-doubled")) {
                var body = api.change(api("001214")).translated();
                var highlight = api.change(api("001217")).translated();
                require(body.contains(highlight), "write dependency luddic-doubled: #001217 must match #001214");
            }
        }
    }

    static void requireStandalone(WritePlan plan) {
        validateTutorialDeploy(plan);
        validatePlanetHazard(plan);
        validateMarketTooltipFactory8(plan);
        validatePlayerXpBonusMaxMult(plan);
        validateBaseIndustryShortage(plan);
        validateCommodityShowTotal(plan);
        validateFactionCommissionName(plan);
        validateCoreRuleActivePersonHonorifics(plan);
        for (var group : GROUPS) {
            require(!group.selected(plan), "write dependency " + group.name() + " requires Rc9BuildMain");
        }
    }

    // The fleet tutorial locates the arrow target by exact button text, not by ID.
    private static void validateTutorialDeploy(WritePlan plan) {
        var lookup = plan.change(obf("004217"));
        var button = plan.change(obf("004887"));
        if (lookup == null && button == null) return;
        require(lookup != null && lookup.equals(button) && lookup.expected().equals("Deploy")
                        && lookup.translated().codePoints().anyMatch(c -> !Character.isWhitespace(c) && !Character.isSpaceChar(c)),
                "write dependency tutorial-deploy: #004217 and #004887 require identical nonblank rewrites of Deploy");
    }

    private record TokenBranch(String id, String expected) {}
    private record TokenPairGroup(String name, List<TokenBranch> members) {}

    private static final List<TokenPairGroup> CORE_RULE_HONORIFIC_PAIRS = List.of(
            new TokenPairGroup("corerule-active-brother-or-sister", List.of(
                    new TokenBranch("000492", "brother"),
                    new TokenBranch("000506", "sister"))),
            new TokenPairGroup("corerule-active-sir-or-madam", List.of(
                    new TokenBranch("000495", "Sir"),
                    new TokenBranch("000509", "Ma'am"))));

    private static void validateCoreRuleActivePersonHonorifics(WritePlan plan) {
        for (var pair : CORE_RULE_HONORIFIC_PAIRS) {
            boolean anySelected = pair.members().stream().anyMatch(m -> plan.change(api(m.id())) != null);
            if (!anySelected) continue;
            for (var member : pair.members()) {
                var key = api(member.id());
                var change = plan.change(key);
                require(change != null && !change.translated().isBlank(),
                        "write dependency " + pair.name() + ": missing or blank member " + key);
                require(member.expected().equals(change.expected()),
                        "write dependency " + pair.name() + ": expected source drift for " + key);
                require(!change.translated().startsWith("$"),
                        "write dependency " + pair.name() + ": must not write token key for " + key);
            }
        }
    }

    private record CommissionBranch(String id, String expected, String requiredPrefix) {}

    private static final List<CommissionBranch> COMMISSION_BRANCHES = List.of(
            new CommissionBranch("001996", " Commission", " "),
            new CommissionBranch("001997", " - Annulled", " - "),
            new CommissionBranch("001998", " - Annulled", " - "),
            new CommissionBranch("001999", " - Resigned", " - "),
            new CommissionBranch("002000", " - Accepted", " - "),
            new CommissionBranch("900003", " - Annulled", " - "));

    private static void validateFactionCommissionName(WritePlan plan) {
        boolean anySelected = COMMISSION_BRANCHES.stream().anyMatch(branch -> plan.change(api(branch.id())) != null);
        if (!anySelected) return;
        for (var branch : COMMISSION_BRANCHES) {
            var key = api(branch.id());
            var change = plan.change(key);
            require(change != null && !change.translated().isBlank(),
                    "write dependency faction-commission-name: missing or blank member " + key);
            require(branch.expected().equals(change.expected()),
                    "write dependency faction-commission-name: expected source drift for " + key);
            require(change.translated().startsWith(branch.requiredPrefix())
                            && !change.translated().substring(branch.requiredPrefix().length()).isBlank(),
                    "write dependency faction-commission-name: leading ASCII space prefix required for " + key);
        }
    }

    private static void validateBaseIndustryShortage(WritePlan plan) {
        var key1360 = api("001360");
        var t1360 = plan.change(key1360);
        if (t1360 != null) {
            require(t1360.expected().equals("Various shortages") && t1360.translated().equals("全面短缺"),
                    "write dependency base-industry-shortage: " + key1360 + " requires \"全面短缺\"");
        }
        var key1361 = api("001361");
        var t1361 = plan.change(key1361);
        if (t1361 != null) {
            require(t1361.expected().equals(" shortage") && t1361.translated().endsWith(" 短缺"),
                    "write dependency base-industry-shortage: " + key1361 + " requires suffix \" 短缺\"");
        }
    }

    private static void validateCommodityShowTotal(WritePlan plan) {
        // BaseGetCommodityBarEvent.showTotalAndOptions() highlights numbers with fs.common_obf.jar's
        // ASCII word-boundary matcher; in particular, #002271 requires one ASCII space before "。".
        if (COMMODITY_SHOW_TOTAL_IDS.stream().noneMatch(id -> plan.change(api(id)) != null)) return;
        for (var id : COMMODITY_SHOW_TOTAL_IDS) {
            var key = api(id);
            var change = plan.change(key);
            require(change != null && !change.translated().isBlank(),
                    "write dependency commodity-show-total: missing or blank member " + key);
            var translated = change.translated();
            require(!translated.contains("{") && !translated.contains("}"),
                    "write dependency commodity-show-total: " + key + " must not contain control braces");
            if (id.equals(COMMODITY_TOTAL_PRICE_ID)) {
                int first = translated.indexOf("%s");
                int second = first < 0 ? -1 : translated.indexOf("%s", first + 2);
                require(change.expected().equals(COMMODITY_TOTAL_PRICE_ORIGINAL)
                                && first >= 1 && second > first + 2
                                && translated.indexOf('%') == first
                                && translated.indexOf('%', first + 2) == second
                                && translated.lastIndexOf('%') == second
                                && translated.startsWith(" %s 。", first - 1)
                                && translated.startsWith(" %s ", second - 1),
                        "write dependency commodity-show-total: " + key
                                + " requires two %s placeholders with a single ASCII space before '。' after the first %s");
            } else {
                int idx = translated.indexOf("%s");
                require(change.expected().equals(COMMODITY_CAPACITY_ORIGINALS.get(id))
                                && idx >= 1
                                && translated.indexOf('%') == idx
                                && translated.lastIndexOf('%') == idx
                                && translated.startsWith(" %s ", idx - 1),
                        "write dependency commodity-show-total: " + key
                                + " requires one %s placeholder bounded by ASCII spaces");
            }
        }
    }

    private static void validatePlanetHazard(WritePlan plan) {
        // The PRELIMINARY and FULL labels use the same template but separate LDCs.
        // RC9's highlight matcher needs an ASCII word boundary after the dynamic percentage.
        for (var id : List.of("001274", "001279")) {
            var key = OBF_JAR + "#" + id;
            var text = plan.change(key);
            if (text == null) continue;
            int specifier = text.translated().indexOf('%');
            require(text.expected().equals(" has a hazard rating of %s.") && specifier >= 0
                            && specifier == text.translated().lastIndexOf('%')
                            && text.translated().startsWith("%s ", specifier),
                    "write dependency planet-hazard: " + key + " requires one %s followed by an ASCII space");
        }
    }

    private static final List<String> MTF8_HEADER_IDS = List.of("000579", "000580", "000581", "000582");

    private record Mtf8StandaloneRule(String id, String expected, int slots, boolean requireTrailingSpace) {}

    private static final List<Mtf8StandaloneRule> MTF8_STANDALONE_RULES = List.of(
            new Mtf8StandaloneRule("000585", "Available: %s", 1, false),
            new Mtf8StandaloneRule("000587", "Maximum demand: %s", 1, false),
            new Mtf8StandaloneRule("000588", "Excess stockpiles: %s units.", 1, true),
            new Mtf8StandaloneRule("000589", "Local deficit: %s units.", 1, true),
            new Mtf8StandaloneRule(
                    "000590",
                    "Can be bought for %s and sold for %s per unit, assuming a batch of %s units traded.",
                    3,
                    true),
            new Mtf8StandaloneRule("000592", "Accessibility: %s", 1, false),
            new Mtf8StandaloneRule("000593", "Same-faction imports and exports limited to %s units", 1, true),
            new Mtf8StandaloneRule("000594", "Other imports and exports limited to %s units", 1, true),
            new Mtf8StandaloneRule("000595", "Market share of exports multiplied by %s", 1, false));

    private static void validateMarketTooltipFactory8(WritePlan plan) {
        if (MTF8_HEADER_IDS.stream().anyMatch(id -> plan.change(obf(id)) != null)) {
            for (var id : MTF8_HEADER_IDS) {
                var key = obf(id);
                var change = plan.change(key);
                require(change != null && !change.translated().isEmpty(),
                        "write dependency colony-header-location: missing or empty member " + key);
                var translated = change.translated();
                require(!translated.contains("{") && !translated.contains("}"),
                        "write dependency colony-header-location: " + key + " must not contain control braces");
                switch (id) {
                    case "000579" -> require(change.expected().equals("in the ") && translated.equals(" "),
                            "write dependency colony-header-location: " + key
                                    + " requires single ASCII space \" \"");
                    case "000580" -> require(
                            change.expected().equals("in hyperspace")
                                    && translated.startsWith(" ")
                                    && !translated.startsWith("  ")
                                    && !translated.substring(1).isBlank(),
                            "write dependency colony-header-location: " + key
                                    + " requires single leading ASCII space");
                    case "000581" -> require(
                            change.expected().equals(" is a size %s %s colony located ")
                                    && !translated.isBlank()
                                    && !translated.endsWith(" ")
                                    && !translated.endsWith("\u00a0")
                                    && !translated.endsWith("\u3000")
                                    && hasAsciiBoundedPercentS(translated, 2, true),
                            "write dependency colony-header-location: " + key
                                    + " requires two ASCII-space-bounded %s slots and no trailing space");
                    case "000582" -> require(
                            change.expected().equals(". Its current stability is %s.")
                                    && !translated.isBlank()
                                    && hasAsciiBoundedPercentS(translated, 1, true)
                                    && translated.contains(" %s 。"),
                            "write dependency colony-header-location: " + key
                                    + " requires one %s bounded by \" %s 。\"");
                    default -> throw new IllegalStateException("unexpected header id: " + id);
                }
            }
        }
        for (var rule : MTF8_STANDALONE_RULES) {
            var key = obf(rule.id());
            var change = plan.change(key);
            if (change == null) continue;
            var translated = change.translated();
            require(!translated.isBlank() && !translated.contains("{") && !translated.contains("}"),
                    "write dependency market-tooltip-8: " + key + " must be non-blank without control braces");
            require(rule.expected().equals(change.expected())
                            && hasAsciiBoundedPercentS(translated, rule.slots(), rule.requireTrailingSpace()),
                    "write dependency market-tooltip-8: " + key
                            + " requires expected source and ASCII-space-bounded %s slot(s)");
        }
    }

    private static boolean hasAsciiBoundedPercentS(String text, int expectedCount, boolean requireTrailingOnAll) {
        int count = 0;
        int idx = text.indexOf('%');
        while (idx != -1) {
            if (!text.startsWith("%s", idx)) return false;
            if (idx < 1 || text.charAt(idx - 1) != ' ') return false;
            if (idx >= 2 && text.charAt(idx - 2) == ' ') return false;
            int after = idx + 2;
            if (after < text.length()) {
                if (text.charAt(after) != ' ') return false;
                if (after + 1 < text.length() && text.charAt(after + 1) == ' ') return false;
            } else if (requireTrailingOnAll) {
                return false;
            }
            count++;
            idx = text.indexOf('%', after);
        }
        return count == expectedCount;
    }

    private static final List<String> PLAYER_XP_BONUS_MAX_MULT_IDS =
            List.of("003077", "003078", "003079", "003080");
    private static final Map<String, LiteralChange> PLAYER_XP_BONUS_MAX_MULT_EXPECTED = Map.of(
            "003077", new LiteralChange("triples", "三倍"),
            "003078", new LiteralChange("quadruples", "四倍"),
            "003079", new LiteralChange(
                    "After reaching the maximum level, bonus experience %s your experience gains instead.",
                    "到达最高等级后，额外经验会将您的经验获得提高至原来的 %s 。"),
            "003080", new LiteralChange(
                    "After reaching the maximum level, bonus experience increases your experience gains by %s instead.",
                    "到达最高等级后，额外经验会将您的经验获取量提高至 %s 。"));

    private static void validatePlayerXpBonusMaxMult(WritePlan plan) {
        if (PLAYER_XP_BONUS_MAX_MULT_IDS.stream().noneMatch(id -> plan.change(obf(id)) != null)) return;
        for (var id : PLAYER_XP_BONUS_MAX_MULT_IDS) {
            var key = obf(id);
            var change = plan.change(key);
            require(change != null && !change.translated().isBlank(),
                    "write dependency player-xp-bonus-max-mult: missing or blank member " + key);
            var translated = change.translated();
            require(!translated.contains("{") && !translated.contains("}"),
                    "write dependency player-xp-bonus-max-mult: " + key + " must not contain control braces");
            var rule = PLAYER_XP_BONUS_MAX_MULT_EXPECTED.get(id);
            require(rule.expected().equals(change.expected()),
                    "write dependency player-xp-bonus-max-mult: expected source drift for " + key);
            if (id.equals("003079") || id.equals("003080")) {
                require(hasAsciiBoundedPercentS(translated, 1, true)
                                && translated.contains(" %s 。")
                                && rule.translated().equals(translated),
                        "write dependency player-xp-bonus-max-mult: " + key
                                + " requires verified ASCII-space-bounded %s sentence");
            } else {
                require(rule.translated().equals(translated),
                        "write dependency player-xp-bonus-max-mult: " + key
                                + " requires verified multiplier translation \"" + rule.translated() + "\"");
            }
        }
    }

    // A body selects only its own prerequisites; existing fragment-only builds remain valid.
    private static Group salvorsTally(String member, Prerequisite... prerequisites) {
        return new Group("salvors-tally-" + member, List.of(api(member)), List.of(prerequisites));
    }

    private static Prerequisite emptyPlural(String id) {
        return prerequisite(API_JAR, id, "s", "");
    }

    private static String api(String id) {
        return API_JAR + "#" + id;
    }

    private static String obf(String id) {
        return OBF_JAR + "#" + id;
    }

    private static Prerequisite prerequisite(String jar, String id, String expected, String translated) {
        return new Prerequisite(jar + "#" + id, new LiteralChange(expected, translated));
    }
}
