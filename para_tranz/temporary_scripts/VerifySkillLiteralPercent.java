import com.fs.starfarer.api.characters.CharacterStatsSkillEffect;
import com.fs.starfarer.api.characters.FleetStatsSkillEffect;

import java.nio.file.Path;
import java.util.List;
import java.util.Objects;

/** Verifies the real RC9 skill description producers, without initializing the game UI. */
public final class VerifySkillLiteralPercent {
    private static final String ROOT = "com.fs.starfarer.api.impl.campaign.skills.";

    private record Spec(String name, String english, String chinese) {}

    private static final List<Spec> CASES = List.of(
        new Spec("CommandAndControl$Level1B", "50% faster command point recovery",
            "指挥点恢复速度提高 50%"),
        new Spec("CommandAndControl$Level3A", "5% maximum bonus from Coordinated Maneuvers",
            "协调机动的最大加成为 5%"),
        new Spec("CommandAndControl$Level3B", "5% maximum bonus from Electronic Warfare",
            "电子战的最大加成为 5%"),
        new Spec("FieldRepairs$Level5A", "Recovered ships start with 30-40% hull integrity",
            "打捞回收的舰船初始船体结构值为 30-40%。"),
        new Spec("FieldRepairs$Level5B",
            "Recovered ships start with 30-40% combat readiness; capped to pre-combat CR minus deployment cost",
            "打捞回收的舰船初始战备值为 30-40%，且不超过战前战备值减去部署消耗后的值。")
    );

    public static void main(String[] args) throws Exception {
        if (args.length != 2 || !(args[0].equals("en") || args[0].equals("zh"))) {
            throw new IllegalArgumentException("Usage: VerifySkillLiteralPercent <en|zh> <expected-api-jar>");
        }
        Path expectedJar = Path.of(args[1]).toRealPath();
        int calls = 0;
        for (Spec spec : CASES) {
            Class<?> cls = Class.forName(ROOT + spec.name());
            var container = Path.of(cls.getProtectionDomain().getCodeSource().getLocation().toURI());
            if (!expectedJar.equals(container.toRealPath())) throw new AssertionError(container);
            Object effect = cls.getConstructor().newInstance();
            String expected = args[0].equals("zh") ? spec.chinese() : spec.english();
            for (float level : new float[] {0, 1, 2, 3}) {
                String actual = spec.name().startsWith("CommandAndControl$")
                    ? ((CharacterStatsSkillEffect) effect).getEffectDescription(level)
                    : ((FleetStatsSkillEffect) effect).getEffectDescription(level);
                if (!Objects.equals(expected, actual)) {
                    throw new AssertionError(spec.name() + " @" + level + ": " + actual);
                }
                calls++;
            }
        }
        System.out.println("PASS " + calls + " built-in description calls: " + args[0]);
    }
}
