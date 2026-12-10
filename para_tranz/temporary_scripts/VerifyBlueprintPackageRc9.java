import java.awt.Color;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Proxy;
import java.util.*;
import com.fs.starfarer.api.*;
import com.fs.starfarer.api.campaign.*;
import com.fs.starfarer.api.campaign.impl.items.MultiBlueprintItemPlugin;

public final class VerifyBlueprintPackageRc9 {
    private static final String[] KINDS = {"Ship", "Weapon", "Fighter"};
    private static final String[] ZH = {"舰船", "武器", "战机"};
    private static final Color TITLE = Color.BLUE, HIGHLIGHT = Color.ORANGE;
    private static <T> T proxy(Class<T> type, InvocationHandler body) {
        return type.cast(Proxy.newProxyInstance(type.getClassLoader(), new Class<?>[]{type}, body));
    }
    private static void check(boolean b, Object hint) { if (!b) throw new AssertionError(hint); }
    private static final class Pack extends MultiBlueprintItemPlugin {
        @Override public List<String> getProvidedShips() { return List.of("s1", "s2"); }
        @Override public List<String> getProvidedWeapons() { return List.of("w1", "w2"); }
        @Override public List<String> getProvidedFighters() { return List.of("f1", "f2"); }
        void setTestStack(CargoStackAPI s) { stack = s; }
    }
    public static void main(String[] args) {
        boolean zh = args[0].equals("zh"), stock = args[0].equals("stock");
        Global.setSettings(proxy(SettingsAPI.class, (p, m, a) -> {
            if (m.getName().equals("getBoolean")) return false;
            if (m.getName().equals("getFloat")) return 0f;
            if (m.getName().equals("getInt")) return 0;
            check(m.getName().equals("getColor"), m);
            return switch ((String) a[0]) {
                case "tooltipTitleAndLightHighlightColor" -> TITLE;
                case "buttonShortcut" -> HIGHLIGHT;
                default -> Color.BLACK;
            };
        }));
        for (int mask = 0; mask < 27; mask++) {
            List<String> trace = new ArrayList<>();
            List<Integer> expected=new ArrayList<>();
            Set<String> known = new LinkedHashSet<>(); String[] prefixes = {"s", "w", "f"};
            int code = mask;
            for (int i = 0; i < 3; i++, code /= 3) {
                expected.add(code % 3);
                for (int j = 1; j <= 2 - (code % 3); j++) known.add(prefixes[i] + j);
            }
            int[] message = {0}, sound = {0}, attempted = {0}, tag = {0};
            FactionAPI f = proxy(FactionAPI.class, (p,m,a) -> {
                String name = m.getName(), id = (String)a[0];
                if (name.startsWith("knows")) { trace.add(name+":"+id+":"+known.contains(id)); return known.contains(id); }
                check(name.startsWith("addKnown") && a[1].equals(Boolean.TRUE),m);
                attempted[0]++; known.add(id); trace.add(name+":"+id); return null;
            });
            Global.setSoundPlayer(proxy(SoundPlayerAPI.class, (p,m,a) -> {
                check(m.getName().equals("playUISound") && Arrays.equals(a, new Object[]{"ui_acquired_blueprint", 1.0f, 1.0f}),m);
                sound[0]++; trace.add("sound"); return null;
            }));
            List<Integer> remaining = new ArrayList<>();
            for(int i=0;i<3;i++) if(expected.get(i)>0)remaining.add(i);
            MessageDisplayAPI ui = proxy(MessageDisplayAPI.class, (p,m,a) -> {
                check(m.getName().equals("addMessage"),m);
                if (a.length == 1) {
                    String all = stock ? "All blueprints in package already known" : "此包中的蓝图已全部掌握。";
                    check(a[0].equals(all), a[0]); trace.add("all-known");
                } else {
                    int i = remaining.get(message[0]++), n = expected.get(i);
                    String body = zh ? "获得 " + n + " 种" + ZH[i] + "蓝图"
                                     : "Acquired " + n + " " + KINDS[i].toLowerCase(Locale.ROOT) + " blueprints";
                    check(Arrays.equals(a, new Object[]{body,TITLE,""+n,HIGHLIGHT}), Arrays.toString(a));
                    trace.add("notice:"+i+":"+n);
                }
                return null;
            });
            CampaignUIAPI campaign = proxy(CampaignUIAPI.class, (p,m,a) -> {
                check(m.getName().equals("getMessageDisplay"),m); return ui;
            });
            Global.setSector(proxy(SectorAPI.class, (p,m,a) -> switch(m.getName()) {
                case "getPlayerFaction" -> f; case "getCampaignUI" -> campaign;
                default -> throw new AssertionError(m);
            }));
            var spec = proxy(SpecialItemSpecAPI.class, (p,m,a) -> {
                check(m.getName().equals("hasTag") && a[0].equals("codex_unlockable"),m);
                tag[0]++; trace.add("tag"); return false;
            });
            var stack = proxy(CargoStackAPI.class, (p,m,a) -> {
                check(m.getName().equals("getSpecialItemSpecIfSpecial"),m); return spec;
            });
            var pack = new Pack(); pack.setTestStack(stack);
            pack.performRightClickAction(); pack.performRightClickAction();
            check(known.size()==6 && tag[0]==2 && message[0]==remaining.size(),trace);
            check(attempted[0]==(mask==0 ? 0 : 6) && sound[0]==(mask==0 ? 0 : 1),trace);
            System.out.println(mask+":"+trace);
        }
        System.out.println("PASS 27 three-way count cases; 54 actual learn and repeat calls");
    }
}
