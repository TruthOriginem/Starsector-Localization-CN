import java.nio.file.*;
import java.nio.charset.StandardCharsets;
import java.lang.reflect.*;
import java.util.*;

public class AnhHighlightProbe {
  static Class<?> renderer;
  static Field textField, maskField;
  static Method match;
  static List<String> spans(String text, String word) throws Exception {
    Object r = renderer.getConstructor().newInstance();
    textField.set(r, text);
    match.invoke(r, (Object) new String[] {word});
    boolean[] mask = (boolean[]) maskField.get(r);
    List<String> out = new ArrayList<>();
    for (int i=0; i<text.length();) {
      if (!mask[i]) { i++; continue; }
      int j=i+1; while (j<text.length() && mask[j]) j++;
      out.add(text.substring(i,j)); i=j;
    }
    return out;
  }
  static void check(String label, String text, String word, List<String> expected) throws Exception {
    List<String> actual = spans(text, word);
    System.out.println(label + " | " + word + " | " + actual);
    if (!actual.equals(expected)) throw new AssertionError(label + " expected " + expected + " got " + actual);
  }
  public static void main(String[] args) throws Exception {
    if (args.length != 1) throw new IllegalArgumentException("expected reviewed directory");
    Path reviewed = Path.of(args[0]);
    Class<?> ui = Class.forName("com.fs.starfarer.ui.oO0o");
    Path uiJar = Path.of(ui.getProtectionDomain().getCodeSource().getLocation().toURI());
    if (!Files.isSameFile(uiJar, reviewed.resolve("starfarer_obf.jar"))) {
      throw new AssertionError("oO0o not loaded from reviewed starfarer_obf.jar");
    }
    renderer = ui.getMethod("getRenderer").getReturnType();
    Path rendererJar = Path.of(renderer.getProtectionDomain().getCodeSource().getLocation().toURI());
    if (!Files.isSameFile(rendererJar, reviewed.resolve("fs.common_obf.jar"))) {
      throw new AssertionError("renderer not loaded from reviewed fs.common_obf.jar");
    }
    System.out.println("OO0O_SOURCE=" + uiJar);
    System.out.println("RENDERER=" + renderer.getName());
    System.out.println("CODE_SOURCE=" + renderer.getProtectionDomain().getCodeSource().getLocation());
    match=renderer.getMethod("o00000", String[].class);
    textField=renderer.getDeclaredField("õo0000"); textField.setAccessible(true);
    maskField=renderer.getDeclaredField("if.new"); maskField.setAccessible(true);
    for (String[] c : new String[][] {{"11155", "10,000"},{"11160", "17,000"}}) {
      String old=Files.readString(Path.of(c[0]+"-zh.txt"), StandardCharsets.UTF_8);
      String stock=Files.readString(Path.of(c[0]+"-en.txt"), StandardCharsets.UTF_8);
      check(c[0]+" RC9 原文", stock,c[1],List.of(c[1]));
      check(c[0]+" 旧译原样",old,c[1],List.of(c[1]));
      String glued=old.replace(" " + c[1] + " ", "钱" + c[1] + "币");
      if (glued.equals(old)) throw new AssertionError("negative mutation failed");
      check(c[0]+" 中文粘连负控",glued,c[1],List.of());
      check(c[0]+" 错误金额负控",old,c[0].equals("11155") ? "17,000" : "10,000",List.of());
    }
    System.out.println("ALL_CONTROLS_PASSED");
  }
}
