import com.fs.starfarer.api.util.Misc;
import com.fs.starfarer.ui.impl.StandardTooltipV2Expandable;
import com.fs.starfarer.ui.oO0o;
import java.awt.Color;
import java.lang.reflect.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import org.lwjgl.opengl.*;

public class VerifySmodHighlight {
    static class T extends StandardTooltipV2Expandable {
        float labelWidth;
        String labelFont;
        T(float w) { super(w, false); }
        public void createImpl(boolean expanded) {}
        @Override public oO0o addPara(String text, Color color, float padding) {
            var l = new oO0o(text, labelFont, color, true, com.fs.starfarer.api.ui.Alignment.TL);
            l.autoSizeToWidth(labelWidth);
            return l;
        }
    }
    static Field field(Class<?> c, String n) throws Exception {
        var f = c.getDeclaredField(n); f.setAccessible(true); return f;
    }
    static String clean(String s) { return s.replace("\\", "\\\\").replace("\r", "\\r").replace("\n", "\\n").replace("\t", "\\t"); }
    static int[] indexMap(String source, String layout) {
        var idx = new int[source.length()]; Arrays.fill(idx, -1);
        for (int a = 0, b = 0;;) {
            while (a < source.length() && Character.isWhitespace(source.charAt(a))) a++;
            while (b < layout.length() && Character.isWhitespace(layout.charAt(b))) b++;
            if (a == source.length() && b == layout.length()) return idx;
            if (a == source.length() || b == layout.length() || source.charAt(a) != layout.charAt(b))
                throw new AssertionError(clean(source) + " != " + clean(layout) + " @" + a + "/" + b);
            idx[a++] = b++;
        }
    }
    public static void main(String[] args) throws Exception {
        var rows = new ArrayList<String[]>();
        for (int i = 1; i < args.length; i++) {
            var once = Files.readAllLines(Path.of(args[i]), StandardCharsets.UTF_8).stream()
                .filter(s -> s.startsWith("HIGHLIGHT\t") && s.contains("\tdefault\t")).findFirst().orElseThrow();
            rows.add(once.split("\t",-1));
        }
        var buf = new Pbuffer(900,384,new PixelFormat(),null,null);
        try {
            buf.makeCurrent();
            Class<?> res = Class.forName("com.fs.util.C");
            Object loader = res.getMethod("Object").invoke(null);
            res.getMethod("Õ00000").invoke(loader);
            res.getMethod("Õ00000",String.class).invoke(loader,"../starfarer.res/res");
            res.getMethod("Ò00000").invoke(loader);
            Class.forName("com.fs.starfarer.launcher.ModManager").getMethod("getInstance").invoke(null);
            Class.forName("com.fs.starfarer.settings.StarfarerSettings").getMethod("øÔ0000").invoke(null);
            var settings = (com.fs.starfarer.api.SettingsAPI)Class.forName("com.fs.starfarer.settings.StarfarerSettings").getMethod("ôO0000").invoke(null);
            com.fs.starfarer.api.Global.setSettings(settings);
            final Color normal = Misc.getHighlightColor(), negative = Misc.getNegativeHighlightColor();
            var tt = (sun.misc.Unsafe)field(sun.misc.Unsafe.class,"theUnsafe").get(null);
            var get = oO0o.class.getMethod("getRenderer"); var render = get.getReturnType();
            var lookup = Class.forName(render.getPackageName()+".String").getMethod("o00000",String.class,String.class);
            var layout = render.getMethod("int");
            var indexes = field(render,"Oo0000"); var palette = field(render,"õÓ0000");
            var fallback = field(render,"String");
            var start = render.getDeclaredMethod("Ô00000",int.class); start.setAccessible(true);
            var end = render.getDeclaredMethod("Ø00000",int.class); end.setAccessible(true);
            var cjkSetting = field(render,"ÖÓ0000");
            String font = (String)field(Class.forName("com.fs.starfarer.settings.StarfarerSettings"),"for.new").get(null);
            System.out.println("FONT\t"+font);
            lookup.invoke(null,font,font);
            for (boolean cjk : new boolean[]{false,true}) {
                cjkSetting.setBoolean(null,cjk);
                for (int width : new int[]{200,240,280,300,320,340,360,380,400,420,440,450,460,470,480,490,500,510,520,540,560,600,700}) {
                    for (String[] data : rows) {
                        String src=data[3].replace("\\n","\n"), span=data[4];
                        var t = (T)tt.allocateInstance(T.class); t.labelWidth=width; t.labelFont=font;
                        field(StandardTooltipV2Expandable.class,"paraFontColor").set(t,com.fs.starfarer.UIColors.TEXT_GRAY_READABLE);
                        var label = t.addPara(src, 10f, negative, new String[]{span});
                        var rend = get.invoke(label); var drawn = (String)layout.invoke(rend);
                        int[] idx = indexMap(src,drawn);
                        int[] ci = (int[])indexes.get(rend); Color[] pc = (Color[])palette.get(rend);
                        int first=src.indexOf(span), last=first+span.length(), hits=0, needed=0, spill=0;
                        if (first<0 || first!=src.lastIndexOf(span)) throw new AssertionError(span);
                        boolean[] marked = new boolean[drawn.length()];
                        boolean active=false;
                        for (int p=0;p<drawn.length();p++) {
                            char ch=drawn.charAt(p);
                            if (ch!='\n' && ch!='\r' && (boolean)start.invoke(rend,p)) {
                                int pi=ci!=null && p<ci.length ? ci[p] : -1;
                                Color c=pc!=null && pi>=0 && pi<pc.length ? pc[pi] : (Color)fallback.get(rend);
                                if (!negative.equals(c)) throw new AssertionError(c);
                                active=true;
                            }
                            marked[p]=active;
                            if ((boolean)end.invoke(rend,p)) active=false;
                        }
                        for (int p=0;p<src.length();p++) {
                            if (idx[p]<0) continue;
                            if (p>=first && p<last) { needed++; if(marked[idx[p]]) hits++; }
                            else if(marked[idx[p]]) spill++;
                        }
                        System.out.printf("RENDER\t%s\t%s\t%b\t%d\t%d\t%d\t%d\t%s%n",args[0],data[1],cjk,width,hits,needed,spill,clean(drawn));
                    }
                }
            }
        } finally { buf.destroy(); }
    }
}
