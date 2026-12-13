import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.impl.campaign.intel.events.BaseEventIntel;
import com.fs.starfarer.api.impl.campaign.intel.events.BaseEventIntel.EventStageData;
import com.fs.starfarer.api.ui.TooltipMakerAPI;
import java.awt.Color;
import java.lang.reflect.Proxy;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

/** Exercise the real RC8 anonymous tooltip creator, without loading a campaign. */
public class VerifyRc8EventArguments {
    public static void main(String[] args) throws Exception {
        if (args.length != 2 || !List.of("stock", "shadow", "candidate").contains(args[0])) {
            throw new IllegalArgumentException("Expected mode and template");
        }
        boolean shadow = args[0].equals("shadow");
        if (args[1].split("%s", -1).length != (shadow ? 2 : 3)) {
            throw new AssertionError("Unexpected number of thresholds");
        }
        Color highlight = new Color(12, 34, 56);
        SettingsAPI previous = Global.getSettings();
        try {
            Global.setSettings((SettingsAPI) Proxy.newProxyInstance(SettingsAPI.class.getClassLoader(),
                    new Class<?>[]{SettingsAPI.class}, (p, method, values) -> switch (method.getName()) {
                        case "getColor" -> "buttonShortcut".equals(values[0]) ? highlight : Color.GRAY;
                        case "getFloat" -> 0f;
                        case "getInt" -> 0;
                        case "getBoolean" -> false;
                        default -> throw new AssertionError(method);
                    }));
            EventStageData stage = new EventStageData("probe", 83, false);
            stage.progressToRollAt = 27;
            Class<?> impl = Class.forName(BaseEventIntel.class.getName() + "$2");
            var ctor = impl.getDeclaredConstructor(BaseEventIntel.class, EventStageData.class);
            ctor.setAccessible(true);
            Object creator = ctor.newInstance(null, stage);
            var create = impl.getDeclaredMethod("createTooltip", TooltipMakerAPI.class, boolean.class, Object.class);
            create.setAccessible(true);
            for (boolean repeat : new boolean[]{true, false}) {
                stage.isRepeatable = repeat;
                List<Object[]> calls = new ArrayList<>();
                Object tooltip = Proxy.newProxyInstance(TooltipMakerAPI.class.getClassLoader(),
                        new Class<?>[]{TooltipMakerAPI.class}, (p, method, values) -> {
                            if (!method.getName().equals("addPara")) throw new AssertionError(method);
                            calls.add(values.clone());
                            return null;
                        });
                create.invoke(creator, tooltip, false, null);
                if (calls.size() != 2) throw new AssertionError("Expected two paragraphs");
                Object[] first = calls.get(0), second = calls.get(1);
                if (first.length != 4 || !args[1].equals(first[0]) || first[2] != highlight
                        || !Arrays.equals((String[]) first[3], new String[]{"83", "27"})) {
                    throw new AssertionError("Unexpected event arguments: " + Arrays.deepToString(first));
                }
                String expected = shadow ? (repeat ? "此事件可重复发生。" : "此事件不可重复发生。")
                        : (repeat ? "This event is repeatable." : "This event is not repeatable.");
                if (second.length != 2 || !expected.equals(second[0])) {
                    throw new AssertionError("Unexpected repeatability paragraph");
                }
            }
            System.out.println("PASS " + args[0] + " event: 83,27 x 2");
        } finally {
            Global.setSettings(previous);
        }
    }
}
