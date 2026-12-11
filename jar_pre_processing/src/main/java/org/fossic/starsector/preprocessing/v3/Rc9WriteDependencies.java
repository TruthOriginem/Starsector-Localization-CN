package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.JarWorkspace.API_JAR;
import static org.fossic.starsector.preprocessing.JarWorkspace.OBF_JAR;
import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.require;

import java.util.List;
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

    private Rc9WriteDependencies() {}

    static void validate(WritePlan api, WritePlan obf) {
        validatePlanetHazard(obf);
        validateBaseIndustryShortage(api);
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
        validatePlanetHazard(plan);
        validateBaseIndustryShortage(plan);
        for (var group : GROUPS) {
            require(!group.selected(plan), "write dependency " + group.name() + " requires Rc9BuildMain");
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

    private static Prerequisite prerequisite(String jar, String id, String expected, String translated) {
        return new Prerequisite(jar + "#" + id, new LiteralChange(expected, translated));
    }
}
