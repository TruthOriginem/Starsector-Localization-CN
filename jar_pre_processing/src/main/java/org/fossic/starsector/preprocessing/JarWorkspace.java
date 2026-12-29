package org.fossic.starsector.preprocessing;

/** 四包名称及构建顺序。输入、输出路径由调用方显式指定。 */
public final class JarWorkspace {
    private JarWorkspace() {}

    public static final String API_JAR = "starfarer.api.jar";
    public static final String OBF_JAR = "starfarer_obf.jar";
    public static final String COMMON_OBF_JAR = "fs.common_obf.jar";
    public static final String SOUND_OBF_JAR = "fs.sound_obf.jar";

    public static String[] allJars() {
        return new String[]{API_JAR, OBF_JAR, COMMON_OBF_JAR, SOUND_OBF_JAR};
    }
}
