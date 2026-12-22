package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.JarWorkspace.API_JAR;
import static org.fossic.starsector.preprocessing.JarWorkspace.OBF_JAR;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.require;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.regex.Pattern;
import org.fossic.starsector.preprocessing.v3.OrdinaryShadowMain.LiteralChange;
import org.fossic.starsector.preprocessing.v3.OrdinaryShadowMain.WritePlan;

/** RC10 display sentences whose reviewed fragments depend on actual writes in one or both core Jars. */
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
        validateApiLookups(api);
        validateTutorialDeploy(obf);
        validatePlanetHazard(obf);
        validateMarketTooltipFactory8(obf);
        validatePlayerXpBonusMaxMult(obf);
        StoryPointReadDisplayPatch.validate(api, obf);
        validateCommodityShowTotal(api);
        validateFactionCommissionName(api);
        validateCoreRuleActivePersonHonorifics(api);
        validateCoreUiTabs(obf);
        validateOrdnanceSlotLabels(obf);
        validateLauncherAaSamples(obf);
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
        validateApiLookups(plan);
        validateTutorialDeploy(plan);
        validatePlanetHazard(plan);
        validateMarketTooltipFactory8(plan);
        validatePlayerXpBonusMaxMult(plan);
        StoryPointReadDisplayPatch.requireStandalone(plan);
        validateCommodityShowTotal(plan);
        validateFactionCommissionName(plan);
        validateCoreRuleActivePersonHonorifics(plan);
        validateCoreUiTabs(plan);
        validateOrdnanceSlotLabels(plan);
        validateLauncherAaSamples(plan);
        for (var group : GROUPS) {
            require(!group.selected(plan), "write dependency " + group.name() + " requires Rc9BuildMain");
        }
    }

    // These consumers use String.equals outside the method that produces the display text.
    private static void validateApiLookups(WritePlan plan) {
        var caden = requireSameText(plan, "usurpers-caden-fleet-name", "Lion's Guard Grand Armada",
                api("001853"), api("004971"), api("004972"));
        var hyder = requireSameText(plan, "usurpers-hyder-fleet-name", "Askonia System Defense Armada",
                api("001854"), api("004969"), api("004970"));
        require(!caden.equals(hyder), "write dependency usurpers: #001853 and #001854 must remain distinct");
        requireSameText(plan, "fleet-casualty-zero", "no", api("000575"), api("000564"), api("000565"));
    }

    private static void validateTutorialDeploy(WritePlan plan) {
        requireSameText(plan, "tutorial-deploy", "Deploy", obf("004217"), obf("004887"));
    }

    private static String requireSameText(WritePlan plan, String group, String original, String... keys) {
        var first = plan.change(keys[0]);
        for (var key : keys) {
            var change = plan.change(key);
            if (first == null && change == null) continue;
            require(first != null && first.equals(change) && first.expected().equals(original)
                            && first.translated().codePoints().anyMatch(c -> !Character.isWhitespace(c) && !Character.isSpaceChar(c)),
                    "write dependency " + group + ": require identical nonblank rewrites of " + original + " at " + String.join(", ", keys));
        }
        return first == null ? original : first.translated();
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
            new CommissionBranch("007472", " - Annulled", " - "));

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

    // These five display families take only String arguments, once each. Parse
    // widths without rendering potentially enormous strings during validation.
    private static final Pattern FORMAT_SPECIFIER = Pattern.compile(
            "%(?:[%n]|(?:(?<index>[1-9][0-9]*)\\$)?(?:-?(?<width>[1-9][0-9]*))?"
                    + "(?:\\.(?<precision>[0-9]+))?[sS])");

    private record Span(int start, int end) {}

    private record ParsedFormat(List<Span> slots, int ordinary) {}

    private static void validateCommodityShowTotal(WritePlan plan) {
        // BaseGetCommodityBarEvent.showTotalAndOptions() formats every line via addPara(..., String...)
        // and highlights numbers with ASCII word boundaries; format slots are hard, braces/spaces warn.
        if (COMMODITY_SHOW_TOTAL_IDS.stream().noneMatch(id -> plan.change(api(id)) != null)) return;
        for (var id : COMMODITY_SHOW_TOTAL_IDS) {
            var key = api(id);
            var change = plan.change(key);
            require(change != null && !change.translated().isBlank(),
                    "write dependency commodity-show-total: missing or blank member " + key);
            var expectedOriginal = id.equals(COMMODITY_TOTAL_PRICE_ID)
                    ? COMMODITY_TOTAL_PRICE_ORIGINAL
                    : COMMODITY_CAPACITY_ORIGINALS.get(id);
            require(change.expected().equals(expectedOriginal),
                    "write dependency commodity-show-total: expected source drift for " + key);
            var translated = change.translated();
            var parsed = requireMatchingFormat("commodity-show-total", key, expectedOriginal, translated);
            warnIfBraces(key, translated);
            if (id.equals(COMMODITY_TOTAL_PRICE_ID)) {
                var slots = parsed.slots();
                boolean ok = slots.size() == 2
                        && isSlotPeriodPattern(translated, slots.get(0))
                        && isSlotAsciiBounded(translated, slots.get(1), true);
                if (!ok) {
                    warn(key + " 占位符缺少或异常 ASCII 空格边界，可能影响数字高亮或排版");
                }
            } else if (!areAllSlotsAsciiBounded(translated, parsed.slots(), true)) {
                warn(key + " 占位符缺少或异常 ASCII 空格边界，可能影响数字高亮或排版");
            }
        }
    }

    private static void validatePlanetHazard(WritePlan plan) {
        // The PRELIMINARY and FULL labels use the same template but separate LDCs.
        // Runtime passes 1 String arg to addPara; format parity is hard, braces and trailing ASCII space warn.
        final String expectedOriginal = " has a hazard rating of %s.";
        for (var id : List.of("001274", "001279")) {
            var key = OBF_JAR + "#" + id;
            var text = plan.change(key);
            if (text == null) continue;
            require(!text.translated().isBlank(),
                    "write dependency planet-hazard: missing or blank member " + key);
            require(text.expected().equals(expectedOriginal),
                    "write dependency planet-hazard: expected source drift for " + key);
            var translated = text.translated();
            var parsed = requireMatchingFormat("planet-hazard", key, expectedOriginal, translated);
            warnIfBraces(key, translated);
            var slot = parsed.slots().get(0);
            boolean hasTrailingAsciiSpace = slot.end() < translated.length()
                    && translated.charAt(slot.end()) == ' '
                    && (slot.end() + 1 >= translated.length() || translated.charAt(slot.end() + 1) != ' ');
            if (!hasTrailingAsciiSpace) {
                warn(key + " 占位符后缺少单个 ASCII 空格，可能影响危险度高亮或排版");
            }
        }
    }

    private static final List<String> MTF8_HEADER_IDS = List.of("000579", "000580", "000581", "000582");
    private static final Map<String, String> MTF8_HEADER_ORIGINALS = Map.of(
            "000579", "in the ",
            "000580", "in hyperspace",
            "000581", " is a size %s %s colony located ",
            "000582", ". Its current stability is %s.");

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
            int ordinary = 0;
            for (var id : MTF8_HEADER_IDS) {
                var key = obf(id);
                var change = plan.change(key);
                boolean present = change != null
                        && (id.equals("000579") ? !change.translated().isEmpty() : !change.translated().isBlank());
                require(present, "write dependency colony-header-location: missing or blank member " + key);
                var expectedOriginal = MTF8_HEADER_ORIGINALS.get(id);
                require(expectedOriginal.equals(change.expected()),
                        "write dependency colony-header-location: expected source drift for " + key);
                var translated = change.translated();
                // createImpl concatenates size + location + stability before one addPara.
                // Explicit indexes in the first fragment do not advance Formatter's ordinary index.
                var parsed = requireMatchingFormat("colony-header-location", key, expectedOriginal, translated,
                        id.equals("000582") ? 3 : 1, ordinary);
                ordinary = parsed.ordinary();
                warnIfBraces(key, translated);
                switch (id) {
                    case "000579" -> {
                        if (!translated.equals(" ")) {
                            warn(key + " 译文非单个 ASCII 空格，可能影响殖民地位置拼接排版");
                        }
                    }
                    case "000580" -> {
                        if (!translated.startsWith(" ") || translated.startsWith("  ")) {
                            warn(key + " 缺少或多余前导 ASCII 空格，可能影响殖民地位置拼接排版");
                        }
                    }
                    case "000581" -> {
                        if (!translated.isEmpty()) {
                            char last = translated.charAt(translated.length() - 1);
                            if (Character.isWhitespace(last) || Character.isSpaceChar(last)) {
                                warn(key + " 末尾含空白字符，可能与位置片段产生多余空格");
                            }
                        }
                        if (!areAllSlotsAsciiBounded(translated, parsed.slots(), true)) {
                            warn(key + " 占位符缺少或异常 ASCII 空格边界，可能影响数字高亮或排版");
                        }
                    }
                    case "000582" -> {
                        var slot = parsed.slots().get(0);
                        if (!isSlotPeriodPattern(translated, slot)) {
                            warn(key + " 占位符缺少 ASCII 空格边界或句号格式异常，可能影响高亮或排版");
                        }
                    }
                    default -> throw new IllegalStateException("unexpected header id: " + id);
                }
            }
        }
        for (var rule : MTF8_STANDALONE_RULES) {
            var key = obf(rule.id());
            var change = plan.change(key);
            if (change == null) continue;
            var translated = change.translated();
            require(!translated.isBlank(),
                    "write dependency market-tooltip-8: missing or blank member " + key);
            require(rule.expected().equals(change.expected()),
                    "write dependency market-tooltip-8: expected source drift for " + key);
            var parsed = requireMatchingFormat("market-tooltip-8", key, rule.expected(), translated);
            require(parsed.slots().size() == rule.slots(), "market-tooltip-8: invalid slot count for " + key);
            warnIfBraces(key, translated);
            if (!areAllSlotsAsciiBounded(translated, parsed.slots(), rule.requireTrailingSpace())) {
                warn(key + " 占位符缺少或异常 ASCII 空格边界，可能影响数字高亮或排版");
            }
        }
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
            var rule = PLAYER_XP_BONUS_MAX_MULT_EXPECTED.get(id);
            require(rule.expected().equals(change.expected()),
                    "write dependency player-xp-bonus-max-mult: expected source drift for " + key);
            var parsed = requireMatchingFormat("player-xp-bonus-max-mult", key, rule.expected(), translated);
            warnIfBraces(key, translated);
            if (id.equals("003079") || id.equals("003080")) {
                var slot = parsed.slots().get(0);
                if (!isSlotPeriodPattern(translated, slot)) {
                    warn(key + " 占位符缺少 ASCII 空格边界或句号格式异常，可能影响高亮或排版");
                }
                if (!normalizeSentenceForComparison(translated, parsed.slots())
                        .equals(normalizeSentenceForComparison(rule.translated(), List.of()))) {
                    warn(key + " 整句表述与已验证译文不同，请核对上下文衔接");
                }
            } else {
                String cnDigit = id.equals("003077") ? "三" : "四";
                String arabicDigit = id.equals("003077") ? "3" : "4";
                require(isValidMultiplierTranslation(translated, cnDigit, arabicDigit),
                        "write dependency player-xp-bonus-max-mult: " + key
                                + " must preserve multiplier meaning (" + rule.translated() + ")");
                if (hasAnyWhitespace(translated)) {
                    warn(key + " 译文含空白字符，可能影响拼接排版");
                }
                String withoutBracesAndSpace = stripBracesAndWhitespace(translated);
                if (!rule.translated().equals(withoutBracesAndSpace)) {
                    warn(key + " 倍数词与已验证译文 \"" + rule.translated() + "\" 不同，请核对显示效果");
                }
            }
        }
    }

    private static ParsedFormat requireMatchingFormat(
            String group, String key, String expectedOriginal, String translated) {
        return requireMatchingFormat(group, key, expectedOriginal, translated, 1, 0);
    }

    private static ParsedFormat requireMatchingFormat(
            String group, String key, String expectedOriginal, String translated, int first, int ordinary) {
        String error = "write dependency " + group + ": invalid or mismatched format placeholders for " + key;
        int count = expectedOriginal.split("%s", -1).length - 1;
        var used = new HashSet<Integer>();
        var slots = new ArrayList<Span>();
        var matcher = FORMAT_SPECIFIER.matcher(translated);
        for (int pos = translated.indexOf('%'); pos >= 0; pos = translated.indexOf('%', matcher.end())) {
            require(matcher.region(pos, translated.length()).lookingAt(), error);
            char conversion = translated.charAt(matcher.end() - 1);
            if (conversion == '%' || conversion == 'n') continue;
            int index;
            try {
                for (String field : List.of("width", "precision")) {
                    if (matcher.group(field) != null) Integer.parseInt(matcher.group(field));
                }
                index = matcher.group("index") == null ? ++ordinary : Integer.parseInt(matcher.group("index"));
            } catch (NumberFormatException ex) {
                throw new IllegalArgumentException(error, ex);
            }
            require(index >= first && index < first + count && used.add(index), error);
            slots.add(new Span(pos, matcher.end()));
        }
        require(used.size() == count, error);
        return new ParsedFormat(slots, ordinary);
    }

    private static boolean areAllSlotsAsciiBounded(String text, List<Span> slots, boolean requireTrailingOnAll) {
        for (var slot : slots) {
            if (!isSlotAsciiBounded(text, slot, requireTrailingOnAll)) return false;
        }
        return true;
    }

    private static boolean isSlotAsciiBounded(String text, Span slot, boolean requireTrailing) {
        int start = slot.start();
        int end = slot.end();
        if (start < 1 || text.charAt(start - 1) != ' ') return false;
        if (start >= 2 && text.charAt(start - 2) == ' ') return false;
        if (end < text.length()) {
            if (text.charAt(end) != ' ') return false;
            return end + 1 >= text.length() || text.charAt(end + 1) != ' ';
        }
        return !requireTrailing;
    }

    private static boolean isSlotPeriodPattern(String text, Span slot) {
        int start = slot.start();
        int end = slot.end();
        return start >= 1
                && text.charAt(start - 1) == ' '
                && (start < 2 || text.charAt(start - 2) != ' ')
                && text.startsWith(" 。", end);
    }

    private static boolean isValidMultiplierTranslation(
            String translated, String expectedCoreCn, String expectedDigit) {
        String compact = stripBracesAndWhitespace(translated);
        String cnToken = expectedCoreCn + "倍";
        String digitToken = expectedDigit + "倍";
        if (!compact.contains(cnToken) && !compact.contains(digitToken)) return false;
        String residual = compact.replace(cnToken, "").replace(digitToken, "");
        final String conflictingChars = "零〇一二两三四五六七八九十百千万亿壹贰叁肆伍陆柒捌玖拾双翻倍";
        for (int i = 0; i < residual.length(); ) {
            int cp = residual.codePointAt(i);
            i += Character.charCount(cp);
            if ((cp >= '0' && cp <= '9') || conflictingChars.indexOf(cp) >= 0) {
                return false;
            }
        }
        return true;
    }

    private static String normalizeSentenceForComparison(String text, List<Span> slots) {
        String replaced;
        if (slots.isEmpty()) {
            replaced = text;
        } else {
            var sb = new StringBuilder(text.length());
            int cursor = 0;
            for (var slot : slots) {
                sb.append(text, cursor, slot.start()).append("%s");
                cursor = slot.end();
            }
            sb.append(text, cursor, text.length());
            replaced = sb.toString();
        }
        return stripBracesAndWhitespace(replaced);
    }

    private static String stripBracesAndWhitespace(String text) {
        var sb = new StringBuilder(text.length());
        for (int i = 0; i < text.length(); ) {
            int cp = text.codePointAt(i);
            i += Character.charCount(cp);
            if (cp == '{' || cp == '}' || Character.isWhitespace(cp) || Character.isSpaceChar(cp)) {
                continue;
            }
            sb.appendCodePoint(cp);
        }
        return sb.toString();
    }

    private static boolean hasAnyWhitespace(String text) {
        return text.codePoints().anyMatch(cp -> Character.isWhitespace(cp) || Character.isSpaceChar(cp));
    }

    private static void warnIfBraces(String key, String translated) {
        if (translated.contains("{") || translated.contains("}")) {
            warn(key + " 译文含花括号，可能影响游戏内显示或高亮");
        }
    }

    private static void warn(String message) {
        System.err.println("SS_WARN: " + message);
    }

    // The dialog uses labels as IDs in both addTab and shortcut dispatch.
    private static void validateCoreUiTabs(WritePlan plan) {
        var tabs = List.of(
                requireSameText(plan, "tab-refit", "Refit", obf("000058"), obf("003568"), obf("003569"), obf("003570"), obf("003575")),
                requireSameText(plan, "tab-fleet", "Fleet", obf("000056"), obf("003574")),
                requireSameText(plan, "tab-cargo", "Cargo", obf("000057"), obf("003572")),
                requireSameText(plan, "tab-officers", "Officers", obf("000059"), obf("003576")),
                requireSameText(plan, "tab-outposts", "Outposts", obf("000060"), obf("003577")),
                requireSameText(plan, "tab-map", "Map", obf("000061"), obf("003571")),
                requireSameText(plan, "tab-character", "Character", obf("000062"), obf("003573")));
        require(new HashSet<>(tabs).size() == tabs.size(), "write dependency coreui-tab-lookup: duplicate tab label");
    }

    // Distinct components can still collide after concatenation. The comparator shares the bay key.
    private static void validateOrdnanceSlotLabels(WritePlan plan) {
        var sizes = List.of(
                requireSameText(plan, "slot-size", "Large", obf("004397")),
                requireSameText(plan, "slot-size", "Medium", obf("004398")),
                requireSameText(plan, "slot-size", "Small", obf("004399")));
        var types = List.of(
                requireSameText(plan, "slot-type", " Ballistic", obf("004400")),
                requireSameText(plan, "slot-type", " Energy", obf("004401")),
                requireSameText(plan, "slot-type", " Missile", obf("004402")),
                requireSameText(plan, "slot-type", " Universal", obf("004403")),
                requireSameText(plan, "slot-type", " Hybrid", obf("004404")),
                requireSameText(plan, "slot-type", " Synergy", obf("004405")),
                requireSameText(plan, "slot-type", " Composite", obf("004406")));
        var keys = new HashSet<String>();
        keys.add(requireSameText(plan, "fighter-bay", "Fighter Bay", obf("004407"), obf("004416"), obf("004417")));
        for (var size : sizes) {
            for (var type : types) {
                require(keys.add(size + type), "write dependency ordnance-slot-labels: duplicate key " + size + type);
            }
        }
    }

    // The launcher uses replaceAll, then Integer.parseInt. Off must take the non-numeric path.
    private static void validateLauncherAaSamples(WritePlan plan) {
        var suffix = requireSameText(plan, "aa-suffix", " samples", obf("003638"), obf("003654"), obf("003662"), obf("003664"));
        var off = requireSameText(plan, "aa-off", "Off", obf("003639"), obf("003655"), obf("003663"), obf("003665"));
        require(suffix.codePoints().noneMatch(c -> Character.isDigit(c) || "\\^$.|?*+()[]{}-".indexOf(c) >= 0),
                "write dependency aa-suffix: expected literal suffix without digits or signs");
        try {
            Integer.parseInt(off.replaceAll(suffix, ""));
        } catch (NumberFormatException expected) {
            return;
        }
        throw new IllegalArgumentException("write dependency aa-off: numeric label after stripping sample suffix");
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
