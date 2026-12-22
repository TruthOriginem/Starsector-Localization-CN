package com.fs.starfarer.api.characters;

import com.fs.starfarer.api.*;
import com.fs.starfarer.api.campaign.*;
import com.fs.starfarer.api.combat.*;
import com.fs.starfarer.api.fleet.*;
import com.fs.starfarer.api.impl.campaign.plog.SModRecord;
import com.fs.starfarer.api.loading.HullModSpecAPI;
import com.fs.starfarer.api.ui.*;
import java.awt.Color;
import java.lang.reflect.Proxy;
import java.util.*;

public final class VerifySmodSlots {
    static final String CHEAP = "cheap_original_id", DEAR = "dear_original_id";
    static final Color NEG = new Color(204, 64, 33);
    static final String EN_PARA = "Ships that you've built s-mods into that now have more than their maximum number of s-mods will have the cheapest s-mods removed.";
    static final String EN_SPAN = "cheapest s-mods removed";
    static final String CN_PARA = "系统会优先移除 装配点最低 的 S-插件，但仅限超出上限的舰船，且只移除你内置的插件。";
    static final String CN_SPAN = "装配点最低";
    static void check(boolean ok, Object detail) { if (!ok) throw new AssertionError(detail); }
    interface Response { Object call(String name, Object[] args); }
    static <T> T proxy(Class<T> t, Response response) {
        return t.cast(Proxy.newProxyInstance(t.getClassLoader(), new Class<?>[]{t}, (p,m,a) -> {
            return switch (m.getName()) {
                case "equals" -> p == a[0];
                case "hashCode" -> System.identityHashCode(p);
                case "toString" -> t.getSimpleName();
                default -> response.call(m.getName(), a == null ? new Object[0] : a);
            };
        }));
    }
    static AssertionError unhandled(String name) { return new AssertionError("Unexpected API call: " + name); }
    static final class Subject extends SkillsChangeRemoveSmodsEffect {
        final SmodDataMap effects = new SmodDataMap();
        @Override public SmodDataMap getEffects(MutableCharacterStatsAPI prev, MutableCharacterStatsAPI next) {
            return effects;
        }
    }
    static final class Button {
        final String label;
        final Object id;
        boolean checked;
        final ButtonAPI button = proxy(ButtonAPI.class, (m,a) -> switch (m) {
            case "getPosition" -> POSITION;
            case "isChecked" -> checked;
            case "setChecked" -> { checked = (Boolean) a[0]; yield null; }
            default -> throw unhandled(m);
        });
        Button(String label, Object id) { this.label = label; this.id = id; }
    }
    static final PositionAPI POSITION = proxy(PositionAPI.class, (m,a) -> {
        if (m.equals("setXAlignOffset")) return null;
        throw unhandled(m);
    });
    static final UIComponentAPI SPACER = proxy(UIComponentAPI.class, (m,a) -> {
        if (m.equals("getPosition")) return POSITION;
        throw unhandled(m);
    });
    static HullModSpecAPI mod(String id, int cost) {
        return proxy(HullModSpecAPI.class, (m,a) -> switch (m) {
            case "getId" -> id;
            case "getDisplayName" -> "Same mod name";
            case "getCostFor" -> { check(a[0] == ShipAPI.HullSize.CRUISER, a[0]); yield cost; }
            default -> throw unhandled(m);
        });
    }
    static void run(String version, String kind) {
        boolean cn = version.equals("rc9-zh"), duplicate = kind.equals("duplicate"), noChoice = kind.equals("without-choice");
        var specs = Map.of(CHEAP, mod(CHEAP, 5), DEAR, mod(DEAR, kind.equals("same-label") ? 5 : 13));
        Global.setSettings(proxy(SettingsAPI.class, (m,a) -> switch (m) {
            case "getBasePlayerColor", "getBrightPlayerColor", "getDarkPlayerColor", "getColor" -> NEG;
            case "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getHullModSpec" -> specs.get(a[0]);
            default -> throw unhandled(m);
        }));
        var clock = proxy(CampaignClockAPI.class, (m,a) -> { if (m.equals("getTimestamp")) return 42L; throw unhandled(m); });
        Global.setSector(proxy(SectorAPI.class, (m,a) -> { if (m.equals("getClock")) return clock; throw unhandled(m); }));
        var removed = new ArrayList<String>();
        var variant = proxy(ShipVariantAPI.class, (m,a) -> {
            if (m.equals("removePermaMod")) { removed.add((String) a[0]); return null; }
            if (m.equals("setSource")) { check(a[0].toString().equals("REFIT"), a[0]); return null; }
            throw unhandled(m);
        });
        var source = proxy(ShipVariantAPI.class, (m,a) -> { if (m.equals("clone")) return variant; throw unhandled(m); });
        var hull = proxy(ShipHullSpecAPI.class, (m,a) -> switch (m) {
            case "getHullNameWithDashClass" -> "Falcon-class";
            case "getHullSize" -> ShipAPI.HullSize.CRUISER;
            default -> throw unhandled(m);
        });
        var setVariant = new ArrayList<ShipVariantAPI>();
        var member = proxy(FleetMemberAPI.class, (m,a) -> switch (m) {
            case "getShipName" -> "ISS Aurora";
            case "getHullSpec" -> hull;
            case "getVariant" -> source;
            case "setVariant" -> { check(!(Boolean)a[1] && !(Boolean)a[2], Arrays.toString(a)); setVariant.add((ShipVariantAPI)a[0]); yield null; }
            default -> throw unhandled(m);
        });
        var subject = new Subject();
        var data = new SkillsChangeRemoveSmodsEffect.SmodRemovalEffectData();
        data.member = member;
        data.offerChoice = !noChoice;
        data.remove = 1;
        if (noChoice) data.removeList.add(DEAR);
        String[] mods = duplicate ? new String[]{CHEAP,CHEAP,DEAR} : new String[]{CHEAP,DEAR};
        for (String id : mods) { var record = new SModRecord(member); record.getSMods().add(id); data.records.add(record); }
        subject.effects.map.put(member,data);
        var paras = new ArrayList<String>();
        var buttons = new ArrayList<Button>();
        var state = new HashMap<String,Object>();
        var ui = proxy(TooltipMakerAPI.class, (m,a) -> switch (m) {
            case "addSectionHeading" -> null;
            case "addPara" -> {
                String para = (String)a[0];
                if (paras.isEmpty()) {
                    var high = a.length == 4 ? (String[])a[3] : null;
                    check(para.equals(cn ? CN_PARA : EN_PARA) && a[2].equals(NEG)
                            && Arrays.equals(high, new String[]{cn ? CN_SPAN : EN_SPAN}), Arrays.deepToString(a));
                    System.out.printf("HIGHLIGHT\t%s\t%s\t%s\t%s%n", version, kind, para, high[0]);
                }
                paras.add(para);
                yield null;
            }
            case "addAreaCheckbox" -> {
                check(a.length == 9 && a[1].getClass() == Object.class && (Float)a[5] == 470f && (Boolean)a[8], Arrays.deepToString(a));
                for (Button b : buttons) check(b.id != a[1], "same payload object");
                Button b = new Button((String)a[0],a[1]);
                buttons.add(b);
                yield b.button;
            }
            case "addSpacer" -> SPACER;
            default -> throw unhandled(m);
        });
        subject.printEffects(null,null,ui,state);
        String want;
        if (noChoice) {
            check(paras.size() == 2 && buttons.isEmpty(), paras);
            want = DEAR;
        } else {
            String expected = cn ? "请选择要从 ISS Aurora (Falcon-class) 移除的 S-插件：" : "The ISS Aurora (Falcon-class), will lose its built-in...";
            check(paras.size() == 3 && paras.get(2).equals(expected), paras);
            System.out.printf("SHIP\t%s\t%s\t%s%n", version,kind,paras.get(2));
            boolean onlyRc8 = duplicate && version.equals("rc8-en");
            check(buttons.size() == (onlyRc8 ? 3 : 2), buttons.size());
            for (int i=0;i<buttons.size();i++) {
                int cost = !(onlyRc8 && i==1) && i!=0 && !kind.equals("same-label") ? 13 : 5;
                String text = "Same mod name (" + cost + (cn ? " 装配点)" : " OP)");
                check(buttons.get(i).label.equals(text) && buttons.get(i).checked == (i==0), text);
                System.out.printf("CHECKBOX\t%s\t%s\t%d\t%s\t%b%n", version,kind,i,text,buttons.get(i).checked);
            }
            var unknown = new Button("", new Object());
            subject.infoButtonPressed(unknown.button, buttons.get(0).id, state);
            check(buttons.get(0).checked && !buttons.get(1).checked, "Unknown button with valid payload changed selection");
            // UI toggles the clicked checkbox before callback. Deliberately pass the wrong payload.
            int pick = kind.equals("default") ? 0 : 1;
            buttons.get(pick).checked = true;
            subject.infoButtonPressed(buttons.get(pick).button, buttons.get(1-pick).id, state);
            for (int i=0;i<buttons.size();i++) check(buttons.get(i).checked == (i==pick), "selection " + i);
            want = pick==0 || duplicate ? CHEAP : DEAR;
        }
        subject.applyEffects(null,null,state);
        check(removed.equals(List.of(want)) && setVariant.equals(List.of(variant)), "removed="+removed + " installed=" + setVariant);
        System.out.printf("REMOVED\t%s\t%s\t%s%n",version,kind,want);
    }
    public static void main(String[] args) {
        check(args.length == 1 && Set.of("rc8-en","rc9-en","rc9-zh").contains(args[0]), Arrays.toString(args));
        for (String kind : List.of("default","choose-second","same-label","without-choice","duplicate")) run(args[0],kind);
    }
}
