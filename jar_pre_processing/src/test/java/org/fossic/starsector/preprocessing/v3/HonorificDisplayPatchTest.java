package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.ops;
import static org.fossic.starsector.preprocessing.v3.HonorificDisplayPatch.*;
import static org.junit.jupiter.api.Assertions.*;
import static org.junit.jupiter.api.Assumptions.assumeTrue;
import static org.objectweb.asm.Opcodes.*;

import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;
import java.util.zip.ZipFile;
import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.Type;
import org.objectweb.asm.commons.ClassRemapper;
import org.objectweb.asm.commons.SimpleRemapper;
import org.objectweb.asm.tree.*;

class HonorificDisplayPatchTest {
    private static final String API = "starfarer.api.jar";
    private static final String OBF = "starfarer_obf.jar";

    private record OrdinarySample(String key, int ordinal, String original, String translated) {}

    private static final List<OrdinarySample> TEN_PLAYER_LDC_WRITES = List.of(
            new OrdinarySample("starfarer.api.jar#000455", 167, "sir", "先生"),
            new OrdinarySample("starfarer.api.jar#000456", 172, "Sir", "先生"),
            new OrdinarySample("starfarer.api.jar#000457", 177, "brother", "兄弟"),
            new OrdinarySample("starfarer.api.jar#000458", 182, "Brother", "兄弟"),
            new OrdinarySample("starfarer.api.jar#000465", 218, "ma'am", "女士"),
            new OrdinarySample("starfarer.api.jar#000466", 223, "Ma'am", "女士"),
            new OrdinarySample("starfarer.api.jar#000467", 228, "sister", "姐妹"),
            new OrdinarySample("starfarer.api.jar#000468", 233, "Sister", "姐妹"),
            new OrdinarySample("starfarer.api.jar#000475", 296, "walker", "求道者"),
            new OrdinarySample("starfarer.api.jar#000476", 301, "Walker", "求道者"));

    private static final List<OrdinarySample> PANEL_LUDDIC_WRITES = List.of(
            new OrdinarySample("starfarer_obf.jar#001159", 11, "luddic: walker", "卢德敬称：修行者"),
            new OrdinarySample("starfarer_obf.jar#001160", 18, "luddic: brother", "卢德敬称：修士"),
            new OrdinarySample("starfarer_obf.jar#001161", 25, "luddic: sister", "卢德敬称：修女"));

    @TempDir
    Path temp;

    public static final class DropdownStub {
        private String selected;

        public DropdownStub(float width, String selected, List<String> options, String font) {
            this.selected = selected;
        }

        public void setSelected(String s) {
            this.selected = s;
        }

        public String getSelected() {
            return selected;
        }
    }

    public enum GenderStub {
        MALE, FEMALE, ANY
    }

    public static final class CharacterDataStub {
        public String name;
        public GenderStub gender;
        public String portraitName;
        public String honorific;

        public void setName(String name, GenderStub gender) {
            this.name = name;
            this.gender = gender;
        }

        public void setPortraitName(String portraitName) {
            this.portraitName = portraitName;
        }

        public void setHonorific(String honorific) {
            this.honorific = honorific;
        }
    }

    public static final class NewGameDataStub {
        public final CharacterDataStub data = new CharacterDataStub();

        public CharacterDataStub getCharacterData() {
            return data;
        }
    }

    public static final class TextFieldStub {
        public String text = "Alex Mercer";

        public String getText() {
            return text;
        }
    }

    public static final class LabelStub {
        public String text = "";

        public void setText(String text) {
            this.text = text;
        }
    }

    private static ClassNode miscFixture() {
        var node = new ClassNode();
        node.visit(V17, ACC_PUBLIC, MISC, null, "java/lang/Object", null);
        var init = node.visitMethod(ACC_STATIC, "<clinit>", "()V", null, null);
        for (int i = 0; i < 10; i++) init.visitInsn(NOP);
        for (String[] item : List.of(new String[]{"SIR", "Sir"}, new String[]{"MAAM", "Ma'am"},
                new String[]{"CAPTAIN", "Captain"})) {
            node.visitField(ACC_PUBLIC | ACC_STATIC, item[0], "Ljava/lang/String;", null, null).visitEnd();
            init.visitLdcInsn(item[1]);
            init.visitFieldInsn(PUTSTATIC, MISC, item[0], "Ljava/lang/String;");
        }
        for (int i = 16; i < 229; i++) init.visitInsn(NOP);
        init.visitInsn(RETURN);
        init.visitMaxs(1, 0);
        return node;
    }

    @Test
    void editsOnlyThreeDefaultsAndRejectsPartialOrRepeatedEditsAtomically() {
        var map = new DisplayShadowMain.ResolvedClass(null, 0, MISC_OWNER, MISC);
        var stock = miscFixture();
        var overlay = miscFixture();
        byte[] original = bytes(stock);
        apply(map, stock, overlay);
        assertArrayEquals(original, bytes(stock));
        assertOnlyDefaultsChanged(stock, overlay);
        var applied = bytes(overlay);
        assertThrows(IllegalArgumentException.class, () -> apply(map, stock, overlay));
        assertArrayEquals(applied, bytes(overlay));
        assertThrows(IllegalArgumentException.class, () -> apply(map, stock, stock));

        for (int at : List.of(10, 12, 14)) {
            var drift = miscFixture();
            ((LdcInsnNode) ops(drift.methods.get(0)).get(at)).cst = "custom";
            var before = bytes(drift);
            assertThrows(IllegalArgumentException.class, () -> apply(map, stock, drift));
            assertArrayEquals(before, bytes(drift));
            assertThrows(IllegalArgumentException.class, () -> apply(map, drift, stock));
            assertArrayEquals(original, bytes(stock));
        }
        var wrongField = miscFixture();
        ((FieldInsnNode) ops(wrongField.methods.get(0)).get(15)).name = "SIR";
        var before = bytes(wrongField);
        assertThrows(IllegalArgumentException.class, () -> apply(map, parseBytes(before), wrongField));
        assertArrayEquals(before, bytes(wrongField));
    }

    private static void assertOnlyDefaultsChanged(ClassNode stock, ClassNode target) {
        var copy = parseBytes(bytes(target));
        var code = ops(findMethod(copy, "<clinit>", "()V"));
        var original = ops(findMethod(stock, "<clinit>", "()V"));
        Map.of(10, "先生", 12, "女士", 14, "舰长").forEach((at, text) -> {
            var ldc = assertInstanceOf(LdcInsnNode.class, code.get(at));
            assertEquals(text, ldc.cst);
            ldc.cst = ((LdcInsnNode) original.get(at)).cst;
        });
        assertArrayEquals(bytes(stock), bytes(copy));
    }

    @Test
    void checkOrdinaryBindingAllowsTenPlayerDisplayLdcAndProtectsControlSitesAndHelpers() {
        // Ten player honorific display LDCs must be allowed for ordinary manifest writes.
        for (var s : TEN_PLAYER_LDC_WRITES) {
            assertDoesNotThrow(() -> checkOrdinaryBinding(
                    s.key(), CORE_RULE_OWNER, CORE_RULE_METHOD, CORE_RULE_DESC, s.ordinal()), s.key());
            assertDoesNotThrow(() -> checkOrdinaryBinding(
                    s.key(), CORE_RULE_SOURCE, CORE_RULE_METHOD_NAME, CORE_RULE_DESC, s.ordinal()), s.key());
        }

        for (String reservedKey : List.of(
                "starfarer.api.jar#007388", "starfarer.api.jar#007389", "starfarer.api.jar#007390")) {
            assertThrows(IllegalArgumentException.class,
                    () -> checkOrdinaryBinding(reservedKey, "other/Owner", "otherMethod", "()V", 0), reservedKey);
        }

        for (int ord : List.of(158, 166, 171, 176, 181, 217, 222, 227, 232, 272, 274, 278, 280, 282, 286, 288, 292, 295, 300)) {
            assertThrows(IllegalArgumentException.class, () -> checkOrdinaryBinding(
                    "starfarer.api.jar#099999", CORE_RULE_OWNER, CORE_RULE_METHOD, CORE_RULE_DESC, ord));
            assertThrows(IllegalArgumentException.class, () -> checkOrdinaryBinding(
                    "starfarer.api.jar#099999", CORE_RULE_SOURCE, CORE_RULE_METHOD_NAME, CORE_RULE_DESC, ord));
        }
        for (String helper : List.of(
                "cn$playerHonorificLower", "cn$putPlayerHonorificUpper", "cn$honorificDisplay",
                "cn$matchesSirOrCn", "cn$matchesMaamOrCn", "cn$matchesHonorificOrCn")) {
            assertThrows(IllegalArgumentException.class, () -> checkOrdinaryBinding(
                    "starfarer.api.jar#099999", CORE_RULE_SOURCE, helper, "()V", 0));
        }

        for (int ord : List.of(52, 56, 60, 179, 202)) {
            assertThrows(IllegalArgumentException.class, () -> checkOrdinaryBinding(
                    "starfarer_obf.jar#099999", NEW_GAME_PANEL_OWNER, INIT_NAME, INIT_INTERMEDIARY_DESC, ord));
            assertThrows(IllegalArgumentException.class, () -> checkOrdinaryBinding(
                    "starfarer_obf.jar#099999", NEW_GAME_PANEL_SOURCE, INIT_NAME, INIT_DESC, ord));
        }
        for (int ord : List.of(7, 8)) {
            assertThrows(IllegalArgumentException.class, () -> checkOrdinaryBinding(
                    "starfarer_obf.jar#099999", NEW_GAME_PANEL_OWNER, ADVANCE_METHOD, ADVANCE_DESC, ord));
            assertThrows(IllegalArgumentException.class, () -> checkOrdinaryBinding(
                    "starfarer_obf.jar#099999", NEW_GAME_PANEL_SOURCE, ADVANCE_NAME, ADVANCE_DESC, ord));
        }
        for (int ord : List.of(33, 45, 53)) {
            assertThrows(IllegalArgumentException.class, () -> checkOrdinaryBinding(
                    "starfarer_obf.jar#099999", NEW_GAME_PANEL_SOURCE, DIALOG_DISMISSED_NAME, DIALOG_DISMISSED_DESC, ord));
        }
        for (int ord : List.of(2, 4, 11, 37)) {
            assertThrows(IllegalArgumentException.class, () -> checkOrdinaryBinding(
                    "starfarer_obf.jar#099999", NEW_GAME_PANEL_SOURCE, UPDATE_GAME_DATA_NAME, UPDATE_GAME_DATA_DESC, ord));
        }
        assertThrows(IllegalArgumentException.class, () -> checkOrdinaryBinding(
                "starfarer_obf.jar#099999", NEW_GAME_PANEL_SOURCE, "cn$selectedProtocolHonorific", "()V", 0));
        for (int ord : List.of(10, 12, 14)) {
            assertThrows(IllegalArgumentException.class, () -> checkOrdinaryBinding(
                    "starfarer.api.jar#099999", MISC, "<clinit>", "()V", ord));
            assertThrows(IllegalArgumentException.class, () -> checkOrdinaryBinding(
                    "starfarer.api.jar#099999", MISC_OWNER, "<clinit>", "()V", ord));
        }

        // Ordinary sibling slots in CoreRule and save/oooO remain allowed.
        for (int ord : List.of(187, 192, 197, 202, 207, 212, 238, 243, 248, 253, 258, 263,
                851, 856, 861, 866, 922, 927, 932, 937)) {
            assertDoesNotThrow(() -> checkOrdinaryBinding(
                    "starfarer.api.jar#000492", CORE_RULE_OWNER, CORE_RULE_METHOD, CORE_RULE_DESC, ord));
        }
        assertDoesNotThrow(() -> checkOrdinaryBinding(
                "starfarer_obf.jar#001134", NEW_GAME_PANEL_OWNER, INIT_NAME, INIT_DESC, 223));
        for (int ord : List.of(11, 18, 25, 63)) {
            assertDoesNotThrow(() -> checkOrdinaryBinding(
                    "starfarer_obf.jar#001159", NEW_GAME_PANEL_OWNER, ADVANCE_METHOD, ADVANCE_DESC, ord));
        }
    }

    @Test
    void realBindingsAllowAllRealOrdinarySitesWhenConfigured() throws Exception {
        String apiBindingsProp = System.getProperty("honorific.apiBindings");
        String obfBindingsProp = System.getProperty("honorific.obfBindings");
        String apiTinyProp = System.getProperty("honorific.apiTiny");
        String obfTinyProp = System.getProperty("honorific.obfTiny");
        assumeTrue(hasAll(apiBindingsProp, obfBindingsProp, apiTinyProp, obfTinyProp),
                "set honorific.apiBindings, honorific.obfBindings, honorific.apiTiny, honorific.obfTiny");

        checkAllBindingsFile(Path.of(apiBindingsProp), DisplayShadowMain.Symbols.load(Path.of(apiTinyProp)));
        checkAllBindingsFile(Path.of(obfBindingsProp), DisplayShadowMain.Symbols.load(Path.of(obfTinyProp)));
    }

    @Test
    void realDefaultsFeedNativePanelAndStoryTokensAfterOrdinaryWritesWhenConfigured() throws Exception {
        String stockProp = System.getProperty("honorific.stockDir");
        String apiTinyProp = System.getProperty("honorific.apiTiny");
        String obfTinyProp = System.getProperty("honorific.obfTiny");
        assumeTrue(hasAll(stockProp, apiTinyProp, obfTinyProp),
                "set honorific.stockDir, honorific.apiTiny, honorific.obfTiny");

        Path stockDir = Path.of(stockProp);
        Path apiTiny = Path.of(apiTinyProp);
        Path obfTiny = Path.of(obfTinyProp);
        assumeTrue(Files.isRegularFile(stockDir.resolve(API)) && Files.isRegularFile(stockDir.resolve(OBF)),
                "RC10 stock jars required");

        var map = DisplayShadowMain.Symbols.load(apiTiny).owner(MISC_OWNER);
        var stock = readClass(stockDir.resolve(API), map.entry());
        var target = readClass(stockDir.resolve(API), map.entry());
        var evidence = OrdinarySiteEvidence.capture(target);
        apply(map, stock, target);
        assertOnlyDefaultsChanged(stock, target);
        var retired = OrdinarySiteEvidence.rebind(API, MISC_OWNER, target, evidence).stream()
                .filter(row -> row.before() != row.after()).toList();
        assertEquals(List.of(10, 12, 14), retired.stream().map(OrdinarySiteEvidence.Row::before).toList());
        assertTrue(retired.stream().allMatch(row -> "<clinit>".equals(row.method()) && row.after() == -1));
        var patched = bytes(target);
        BytecodeVerifier.verify(patched);
        SkillDisplayPatch.checkStoryConstant(patched);

        Path work = Files.createTempDirectory(temp, "real-ord-");
        Path patchedDir = Files.createDirectory(work.resolve("patched"));
        Path releaseDir = Files.createDirectory(work.resolve("release"));
        DisplayShadowMain.rewrite(stockDir.resolve(API), patchedDir.resolve(API),
                Map.of(map.entry(), patched), Map.of());
        Files.copy(stockDir.resolve(OBF), patchedDir.resolve(OBF));
        Path apiWrites = writeManifest(work.resolve("api.writes.tsv"), TEN_PLAYER_LDC_WRITES,
                CORE_RULE_OWNER, CORE_RULE_METHOD, CORE_RULE_DESC);
        Path obfWrites = writeManifest(work.resolve("obf.writes.tsv"), PANEL_LUDDIC_WRITES,
                NEW_GAME_PANEL_OWNER, ADVANCE_METHOD, ADVANCE_DESC);
        assertEquals(TEN_PLAYER_LDC_WRITES.size(), OrdinaryShadowMain.apply(
                patchedDir.resolve(API), OrdinaryShadowMain.readManifest(apiTiny, apiWrites, API), releaseDir.resolve(API)));
        assertEquals(PANEL_LUDDIC_WRITES.size(), OrdinaryShadowMain.apply(
                patchedDir.resolve(OBF), OrdinaryShadowMain.readManifest(obfTiny, obfWrites, OBF), releaseDir.resolve(OBF)));

        var finalCore = readClass(releaseDir.resolve(API), CORE_RULE_SOURCE + ".class");
        var finalPanel = readClass(releaseDir.resolve(OBF), NEW_GAME_PANEL_SOURCE + ".class");
        BytecodeVerifier.verify(bytes(finalCore));
        BytecodeVerifier.verify(bytes(finalPanel));
        assertOnlyDefaultsChanged(stock, readClass(releaseDir.resolve(API), map.entry()));
        assertOnlyOrdinaryWrites(stockDir.resolve(API), finalCore, CORE_RULE_METHOD_NAME, CORE_RULE_DESC,
                TEN_PLAYER_LDC_WRITES);
        assertOnlyOrdinaryWrites(stockDir.resolve(OBF), finalPanel, ADVANCE_NAME, ADVANCE_DESC, PANEL_LUDDIC_WRITES);
        assertNativeStorage(releaseDir.resolve(OBF));
        replay(releaseDir, stockDir, finalPanel);
    }

    private static void assertNativeStorage(Path jar) throws Exception {
        var data = readClass(jar, "com/fs/starfarer/campaign/PlayerCharacterData.class");
        var field = data.fields.stream().filter(f -> "honorific".equals(f.name)).findFirst().orElseThrow();
        assertEquals("Ljava/lang/String;", field.desc);
        assertEquals(0, field.access & (ACC_TRANSIENT | ACC_STATIC));
        assertNull(field.value);
        var get = findMethod(data, "getHonorific", "()Ljava/lang/String;");
        var set = findMethod(data, "setHonorific", "(Ljava/lang/String;)V");
        assertEquals(List.of(ALOAD, GETFIELD, ARETURN), ops(get).stream().map(AbstractInsnNode::getOpcode).toList());
        assertEquals(List.of(ALOAD, ALOAD, PUTFIELD, RETURN), ops(set).stream().map(AbstractInsnNode::getOpcode).toList());
        // In particular, neither <init> nor readResolve supplies a second English default.
        var accesses = data.methods.stream().flatMap(m -> ops(m).stream())
                .filter(i -> i instanceof FieldInsnNode f && data.name.equals(f.owner) && field.name.equals(f.name))
                .toList();
        assertEquals(Set.of(ops(get).get(1), ops(set).get(2)), new HashSet<>(accesses));
    }

    private static void assertOnlyOrdinaryWrites(Path jar, ClassNode target, String method, String desc,
                                                  List<OrdinarySample> samples) throws Exception {
        var expected = readClass(jar, target.name + ".class");
        var code = ops(findMethod(expected, method, desc));
        for (var sample : samples) {
            var ldc = assertInstanceOf(LdcInsnNode.class, code.get(sample.ordinal()));
            assertEquals(sample.original(), ldc.cst, sample.key());
            ldc.cst = sample.translated();
        }
        assertArrayEquals(bytes(expected), bytes(target));
    }

    private static boolean hasAll(String... props) {
        for (String p : props) {
            if (p == null || p.isBlank()) return false;
        }
        return true;
    }

    private static void checkAllBindingsFile(Path bindings, DisplayShadowMain.Symbols symbols) throws Exception {
        for (String line : Files.readAllLines(bindings, StandardCharsets.UTF_8)) {
            if (line.isBlank() || line.startsWith("key\t")) continue;
            String[] col = line.split("\t", -1);
            if (col.length < 5) continue;
            String key = col[0];
            String owner = col[1];
            String method = col[2];
            String desc = col[3];
            int ordinal = Integer.parseInt(col[4]);
            assertDoesNotThrow(() -> checkOrdinaryBinding(key, owner, method, desc, ordinal),
                    "real ordinary binding blocked (intermediary): " + key);
            var resolved = symbols.owner(owner);
            var member = symbols.tree().getClass(owner, symbols.mid()).getMethod(method, desc, symbols.mid());
            assertNotNull(member, "missing mapping for " + key);
            assertDoesNotThrow(() -> checkOrdinaryBinding(
                    key, resolved.source(), member.getSrcName(), member.getSrcDesc(), ordinal),
                    "real ordinary binding blocked (source): " + key);
        }
    }

    private static void replay(Path jarDir, Path depsDir, ClassNode panel) throws Exception {
        var jars = new ArrayList<URL>();
        var seenNames = new HashSet<String>();
        for (Path dir : List.of(jarDir, depsDir)) {
            try (var list = Files.list(dir)) {
                for (var p : list.filter(f -> f.toString().endsWith(".jar")).sorted().toList()) {
                    if (seenNames.add(p.getFileName().toString())) {
                        jars.add(p.toUri().toURL());
                    }
                }
            }
        }
        try (var cl = new URLClassLoader(jars.toArray(URL[]::new), HonorificDisplayPatchTest.class.getClassLoader())) {
            Class<?> globalCls = cl.loadClass("com.fs.starfarer.api.Global");
            Class<?> settingsApiCls = cl.loadClass("com.fs.starfarer.api.SettingsAPI");
            Class<?> miscCls = cl.loadClass("com.fs.starfarer.api.util.Misc");
            Object settings = Proxy.newProxyInstance(cl, new Class<?>[]{settingsApiCls}, (p, m, a) -> defaultVal(m.getReturnType()));
            globalCls.getMethod("setSettings", settingsApiCls).invoke(null, settings);

            assertEquals("先生", miscCls.getField("SIR").get(null));
            assertEquals("女士", miscCls.getField("MAAM").get(null));
            assertEquals("舰长", miscCls.getField("CAPTAIN").get(null));
            assertNewGamePanelSlices(panel, cl);

            Class<?> fullNameCls = cl.loadClass("com.fs.starfarer.api.characters.FullName");
            Class<?> genderCls = cl.loadClass("com.fs.starfarer.api.characters.FullName$Gender");
            Object male = genderCls.getField("MALE").get(null);
            Object female = genderCls.getField("FEMALE").get(null);
            Object playerFullName = fullNameCls.getConstructor(String.class, String.class, genderCls).newInstance("Alex", "Mercer", male);
            Object npcFullName = fullNameCls.getConstructor(String.class, String.class, genderCls).newInstance("Elena", "Vance", female);

            final boolean[] playerPresent = {true};
            final Object[] playerGender = {male};
            final String[] playerHonorific = {null};

            Class<?> personApiCls = cl.loadClass("com.fs.starfarer.api.characters.PersonAPI");
            Object playerPerson = Proxy.newProxyInstance(cl, new Class<?>[]{personApiCls}, (p, m, a) -> switch (m.getName()) {
                case "getName" -> playerFullName;
                case "isMale" -> playerGender[0] == male;
                case "isFemale" -> playerGender[0] == female;
                default -> defaultVal(m.getReturnType());
            });
            Object npcPerson = Proxy.newProxyInstance(cl, new Class<?>[]{personApiCls}, (p, m, a) -> switch (m.getName()) {
                case "getName" -> npcFullName;
                case "isMale" -> false;
                case "isFemale" -> true;
                case "getRank" -> "Officer";
                case "getPost" -> "Commander";
                default -> defaultVal(m.getReturnType());
            });
            Class<?> charDataCls = cl.loadClass("com.fs.starfarer.api.campaign.CharacterDataAPI");
            Object charData = Proxy.newProxyInstance(cl, new Class<?>[]{charDataCls}, (p, m, a) -> switch (m.getName()) {
                case "getName" -> "Alex Mercer";
                case "getPerson" -> playerPerson;
                case "getHonorific" -> playerHonorific[0];
                default -> defaultVal(m.getReturnType());
            });
            Class<?> fleetDataCls = cl.loadClass("com.fs.starfarer.api.campaign.FleetDataAPI");
            Object emptyFleetData = Proxy.newProxyInstance(cl, new Class<?>[]{fleetDataCls},
                    (p, m, a) -> "getMembersListCopy".equals(m.getName()) ? Collections.emptyList() : defaultVal(m.getReturnType()));
            Class<?> fleetCls = cl.loadClass("com.fs.starfarer.api.campaign.CampaignFleetAPI");
            Object playerFleet = Proxy.newProxyInstance(cl, new Class<?>[]{fleetCls},
                    (p, m, a) -> "getFleetData".equals(m.getName()) ? emptyFleetData : defaultVal(m.getReturnType()));
            Class<?> entityCls = cl.loadClass("com.fs.starfarer.api.campaign.SectorEntityToken");
            Object entity = Proxy.newProxyInstance(cl, new Class<?>[]{entityCls}, (p, m, a) -> switch (m.getName()) {
                case "getActivePerson" -> npcPerson;
                case "getName" -> "Target";
                default -> defaultVal(m.getReturnType());
            });
            Class<?> sectorApiCls = cl.loadClass("com.fs.starfarer.api.campaign.SectorAPI");
            Object sector = Proxy.newProxyInstance(cl, new Class<?>[]{sectorApiCls}, (p, m, a) -> switch (m.getName()) {
                case "getCharacterData" -> charData;
                case "getPlayerPerson" -> playerPresent[0] ? playerPerson : null;
                case "getPlayerFleet" -> playerFleet;
                default -> defaultVal(m.getReturnType());
            });
            globalCls.getMethod("setSector", sectorApiCls).invoke(null, sector);

            Class<?> genCls = cl.loadClass("com.fs.starfarer.api.impl.campaign.CoreRuleTokenReplacementGeneratorImpl");
            Object gen = genCls.getConstructor().newInstance();
            Method getTokens = genCls.getMethod("getTokenReplacements", String.class, Object.class, Map.class);

            record Case(Object gender, String honorific, String lower, String upper, String luddic) {}
            var cases = List.of(
                    new Case(male, null, "先生", "先生", "兄弟"),
                    new Case(female, null, "女士", "女士", "姐妹"),
                    new Case(male, "", "先生", "先生", "兄弟"),
                    new Case(female, "", "女士", "女士", "姐妹"),
                    new Case(male, "先生", "先生", "先生", "兄弟"),
                    new Case(female, "先生", "先生", "先生", "姐妹"),
                    new Case(male, "女士", "女士", "女士", "兄弟"),
                    new Case(female, "女士", "女士", "女士", "姐妹"),
                    new Case(male, "舰长", "舰长", "舰长", "求道者"),
                    new Case(female, "舰长", "舰长", "舰长", "求道者"),
                    new Case(male, "Sir", "sir", "Sir", "求道者"),
                    new Case(female, "Ma'am", "ma'am", "Ma'am", "求道者"),
                    new Case(male, "Captain", "captain", "Captain", "求道者"),
                    new Case(male, "Commander", "commander", "Commander", "求道者"),
                    new Case(male, "ſir", "ſir", "ſir", "求道者"),
                    new Case(female, "指挥官", "指挥官", "指挥官", "求道者"),
                    new Case(male, " 先生 ", " 先生 ", " 先生 ", "求道者"));

            for (Case c : cases) {
                playerGender[0] = c.gender();
                playerHonorific[0] = c.honorific();
                @SuppressWarnings("unchecked")
                Map<String, String> tok = (Map<String, String>) getTokens.invoke(gen, "test", entity, Collections.emptyMap());
                assertEquals(c.lower(), tok.get("$playerSirOrMadam"), c.toString());
                assertEquals(c.upper(), tok.get("$PlayerSirOrMadam"), c.toString());
                assertEquals(c.luddic(), tok.get("$playerBrotherOrSister"), c.toString());
                assertEquals(c.luddic(), tok.get("$PlayerBrotherOrSister"), c.toString());
            }

            playerPresent[0] = false;
            playerHonorific[0] = "先生";
            @SuppressWarnings("unchecked")
            Map<String, String> noPlayer = (Map<String, String>) getTokens.invoke(gen, "test", entity, Collections.emptyMap());
            assertNull(noPlayer.get("$playerSirOrMadam"));
            assertNull(noPlayer.get("$PlayerSirOrMadam"));
            assertNull(noPlayer.get("$playerBrotherOrSister"));
            assertNull(noPlayer.get("$PlayerBrotherOrSister"));
        }
    }

    private static void assertNewGamePanelSlices(ClassNode patchedPanel, ClassLoader loader) throws Exception {
        String fixtureName = "fixture.NewGamePanelSlice";
        String internal = fixtureName.replace('.', '/');
        String dropdownField = patchedPanel.fields.stream()
                .filter(f -> "Lcom/fs/starfarer/ui/Y;".equals(f.desc)).findFirst().orElseThrow().name;
        String genderField = patchedPanel.fields.stream()
                .filter(f -> "Lcom/fs/starfarer/api/characters/FullName$Gender;".equals(f.desc)).findFirst().orElseThrow().name;
        String dataField = patchedPanel.fields.stream()
                .filter(f -> "Lcom/fs/starfarer/campaign/save/OOoO;".equals(f.desc)).findFirst().orElseThrow().name;
        String textField = ops(findMethod(patchedPanel, UPDATE_GAME_DATA_NAME, UPDATE_GAME_DATA_DESC)).get(22) instanceof FieldInsnNode fi
                ? fi.name : fail("missing text field");
        String portraitField = ops(findMethod(patchedPanel, UPDATE_GAME_DATA_NAME, UPDATE_GAME_DATA_DESC)).get(31) instanceof FieldInsnNode fi
                ? fi.name : fail("missing portrait field");
        String labelField = ops(findMethod(patchedPanel, ADVANCE_NAME, ADVANCE_DESC)).get(28) instanceof FieldInsnNode fi
                ? fi.name : fail("missing label field");

        Map<String, String> remap = new HashMap<>();
        remap.put(NEW_GAME_PANEL_SOURCE, internal);
        remap.put("com/fs/starfarer/ui/Y", Type.getInternalName(DropdownStub.class));
        remap.put("com/fs/starfarer/api/characters/FullName$Gender", Type.getInternalName(GenderStub.class));
        remap.put("com/fs/starfarer/campaign/save/OOoO", Type.getInternalName(NewGameDataStub.class));
        remap.put("com/fs/starfarer/campaign/PlayerCharacterData", Type.getInternalName(CharacterDataStub.class));
        remap.put("com/fs/starfarer/ui/new", Type.getInternalName(TextFieldStub.class));
        remap.put("com/fs/starfarer/ui/d", Type.getInternalName(LabelStub.class));

        var cw = new ClassWriter(ClassWriter.COMPUTE_FRAMES);
        var out = new ClassRemapper(cw, new SimpleRemapper(remap));
        out.visit(V17, ACC_PUBLIC, NEW_GAME_PANEL_SOURCE, null, "java/lang/Object", null);
        out.visitField(ACC_PUBLIC, dropdownField, "Lcom/fs/starfarer/ui/Y;", null, null).visitEnd();
        out.visitField(ACC_PUBLIC, genderField, "Lcom/fs/starfarer/api/characters/FullName$Gender;", null, null).visitEnd();
        out.visitField(ACC_PUBLIC, dataField, "Lcom/fs/starfarer/campaign/save/OOoO;", null, null).visitEnd();
        out.visitField(ACC_PUBLIC, textField, "Lcom/fs/starfarer/ui/new;", null, null).visitEnd();
        out.visitField(ACC_PUBLIC, portraitField, "Ljava/lang/String;", null, null).visitEnd();
        out.visitField(ACC_PUBLIC, labelField, "Lcom/fs/starfarer/ui/d;", null, null).visitEnd();

        var ctor = new MethodNode(ACC_PUBLIC, "<init>", "()V", null, null);
        ctor.visitVarInsn(ALOAD, 0);
        ctor.visitMethodInsn(INVOKESPECIAL, "java/lang/Object", "<init>", "()V", false);
        ctor.visitVarInsn(ALOAD, 0);
        ctor.visitTypeInsn(NEW, "com/fs/starfarer/campaign/save/OOoO");
        ctor.visitInsn(DUP);
        ctor.visitMethodInsn(INVOKESPECIAL, "com/fs/starfarer/campaign/save/OOoO", "<init>", "()V", false);
        ctor.visitFieldInsn(PUTFIELD, NEW_GAME_PANEL_SOURCE, dataField, "Lcom/fs/starfarer/campaign/save/OOoO;");
        ctor.visitVarInsn(ALOAD, 0);
        ctor.visitTypeInsn(NEW, "com/fs/starfarer/ui/new");
        ctor.visitInsn(DUP);
        ctor.visitMethodInsn(INVOKESPECIAL, "com/fs/starfarer/ui/new", "<init>", "()V", false);
        ctor.visitFieldInsn(PUTFIELD, NEW_GAME_PANEL_SOURCE, textField, "Lcom/fs/starfarer/ui/new;");
        ctor.visitVarInsn(ALOAD, 0);
        ctor.visitTypeInsn(NEW, "com/fs/starfarer/ui/d");
        ctor.visitInsn(DUP);
        ctor.visitMethodInsn(INVOKESPECIAL, "com/fs/starfarer/ui/d", "<init>", "()V", false);
        ctor.visitFieldInsn(PUTFIELD, NEW_GAME_PANEL_SOURCE, labelField, "Lcom/fs/starfarer/ui/d;");
        ctor.visitInsn(RETURN);
        ctor.visitMaxs(0, 0);
        ctor.accept(out);

        var initOps = ops(findMethod(patchedPanel, INIT_NAME, INIT_DESC));
        var initSlice = new MethodNode(ACC_PUBLIC, "initOptionsSlice", "(Z)Ljava/util/List;", null, null);
        var initFemale = new LabelNode();
        var initDone = new LabelNode();
        cloneSlice(initOps.get(47), initOps.get(75), initSlice, initDone);
        initSlice.visitVarInsn(ILOAD, 1);
        initSlice.instructions.add(new JumpInsnNode(IFEQ, initFemale));
        cloneSlice(initOps.get(174), initOps.get(181), initSlice, initDone);
        initSlice.instructions.add(new JumpInsnNode(GOTO, initDone));
        initSlice.instructions.add(initFemale);
        cloneSlice(initOps.get(197), initOps.get(204), initSlice, initDone);
        initSlice.instructions.add(initDone);
        initSlice.visitVarInsn(ALOAD, 6);
        initSlice.visitInsn(ARETURN);
        initSlice.visitMaxs(0, 0);
        initSlice.accept(out);

        var advOps = ops(findMethod(patchedPanel, ADVANCE_NAME, ADVANCE_DESC));
        var advSlice = new MethodNode(ACC_PUBLIC, "advanceSlice", "()V", null, null);
        var advEnd = new LabelNode();
        advSlice.visitLdcInsn("");
        advSlice.visitVarInsn(ASTORE, 2);
        cloneSlice(advOps.get(5), advOps.get(31), advSlice, advEnd);
        advSlice.instructions.add(advEnd);
        advSlice.visitInsn(RETURN);
        advSlice.visitMaxs(0, 0);
        advSlice.accept(out);

        var ddOps = ops(findMethod(patchedPanel, DIALOG_DISMISSED_NAME, DIALOG_DISMISSED_DESC));
        var ddSlice = new MethodNode(ACC_PUBLIC, "dismissedSlice", "()V", null, null);
        var ddEnd = new LabelNode();
        cloneSlice(ddOps.get(27), ddOps.get(55), ddSlice, ddEnd);
        ddSlice.instructions.add(ddEnd);
        ddSlice.visitInsn(RETURN);
        ddSlice.visitMaxs(0, 0);
        ddSlice.accept(out);

        var updOps = ops(findMethod(patchedPanel, UPDATE_GAME_DATA_NAME, UPDATE_GAME_DATA_DESC));
        var updSlice = new MethodNode(ACC_PUBLIC, "updateSlice", "()V", null, null);
        var updEnd = new LabelNode();
        cloneSlice(updOps.get(0), updOps.get(38), updSlice, updEnd);
        updSlice.instructions.add(updEnd);
        updSlice.visitInsn(RETURN);
        updSlice.visitMaxs(0, 0);
        updSlice.accept(out);

        out.visitEnd();
        byte[] bytes = cw.toByteArray();
        BytecodeVerifier.verify(bytes);

        Class<?> cls = define(loader, fixtureName, bytes);
        Object panel = cls.getConstructor().newInstance();
        var fDropdown = cls.getField(dropdownField);
        var fGender = cls.getField(genderField);
        var fData = cls.getField(dataField);
        var fLabel = cls.getField(labelField);
        Method initOptions = cls.getMethod("initOptionsSlice", boolean.class);
        Method advanceSlice = cls.getMethod("advanceSlice");
        Method dismissedSlice = cls.getMethod("dismissedSlice");
        Method updateSlice = cls.getMethod("updateSlice");

        assertEquals(List.of("先生", "女士", "舰长"), initOptions.invoke(panel, true));
        DropdownStub picker = (DropdownStub) fDropdown.get(panel);
        assertEquals("先生", picker.getSelected());
        assertEquals(List.of("先生", "女士", "舰长"), initOptions.invoke(panel, false));
        picker = (DropdownStub) fDropdown.get(panel);
        assertEquals("女士", picker.getSelected());

        fGender.set(panel, GenderStub.MALE);
        dismissedSlice.invoke(panel);
        assertEquals("先生", picker.getSelected());
        fGender.set(panel, GenderStub.FEMALE);
        dismissedSlice.invoke(panel);
        assertEquals("女士", picker.getSelected());
        fGender.set(panel, GenderStub.ANY);
        dismissedSlice.invoke(panel);
        assertEquals("舰长", picker.getSelected());

        LabelStub label = (LabelStub) fLabel.get(panel);
        picker.setSelected("舰长");
        fGender.set(panel, GenderStub.MALE);
        advanceSlice.invoke(panel);
        assertEquals("卢德敬称：修行者", label.text);
        picker.setSelected("Captain");
        advanceSlice.invoke(panel);
        assertEquals("卢德敬称：修士", label.text);
        picker.setSelected("先生");
        fGender.set(panel, GenderStub.FEMALE);
        advanceSlice.invoke(panel);
        assertEquals("卢德敬称：修女", label.text);
        picker.setSelected("女士");
        fGender.set(panel, GenderStub.MALE);
        advanceSlice.invoke(panel);
        assertEquals("卢德敬称：修士", label.text);

        NewGameDataStub gameData = (NewGameDataStub) fData.get(panel);
        ((TextFieldStub) cls.getField(textField).get(panel)).text = "Captain";
        cls.getField(portraitField).set(panel, "portrait/test.png");
        record Selection(String value, GenderStub start, GenderStub result, String preview) {}
        for (var c : List.of(
                new Selection("先生", GenderStub.FEMALE, GenderStub.MALE, "卢德敬称：修士"),
                new Selection("女士", GenderStub.MALE, GenderStub.FEMALE, "卢德敬称：修女"),
                new Selection("舰长", GenderStub.MALE, GenderStub.MALE, "卢德敬称：修行者"),
                new Selection("舰长", GenderStub.FEMALE, GenderStub.FEMALE, "卢德敬称：修行者"),
                new Selection("舰长", GenderStub.ANY, GenderStub.ANY, "卢德敬称：修行者"))) {
            picker.setSelected(c.value());
            fGender.set(panel, c.start());
            updateSlice.invoke(panel);
            assertEquals("Captain", gameData.data.name);
            assertEquals("portrait/test.png", gameData.data.portraitName);
            assertEquals(c.result(), gameData.data.gender);
            assertEquals(c.value(), gameData.data.honorific);
            advanceSlice.invoke(panel);
            assertEquals(c.preview(), label.text);
        }

        for (String custom : Arrays.asList("Sir", "sir", "Ma'am", "Captain", "Commander", "指挥官", " 先生 ", "", null)) {
            picker.setSelected(custom);
            fGender.set(panel, GenderStub.ANY);
            updateSlice.invoke(panel);
            assertEquals(GenderStub.ANY, gameData.data.gender);
            assertEquals(custom, gameData.data.honorific);
        }
    }

    private static Path writeManifest(Path path, List<OrdinarySample> samples,
                                      String owner, String method, String desc) throws Exception {
        var enc = Base64.getEncoder();
        List<String> lines = new ArrayList<>();
        for (var s : samples) {
            lines.add(String.join("\t",
                    s.key(), owner, method, desc, Integer.toString(s.ordinal()),
                    enc.encodeToString(s.original().getBytes(StandardCharsets.UTF_8)),
                    enc.encodeToString(s.translated().getBytes(StandardCharsets.UTF_8))));
        }
        return Files.write(path, lines, StandardCharsets.UTF_8);
    }

    private static void cloneSlice(AbstractInsnNode start, AbstractInsnNode endExclusive,
                                   MethodNode target, LabelNode exitLabel) {
        var labels = new IdentityHashMap<LabelNode, LabelNode>();
        for (var p = start; p != endExclusive; p = p.getNext()) {
            if (p instanceof LabelNode l) labels.put(l, new LabelNode());
        }
        for (var p = start; p != endExclusive; p = p.getNext()) {
            if (p instanceof JumpInsnNode j && !labels.containsKey(j.label)) {
                labels.put(j.label, exitLabel);
            }
        }
        for (var p = start; p != endExclusive; p = p.getNext()) {
            if (!(p instanceof FrameNode || p instanceof LineNumberNode)) {
                target.instructions.add(p.clone(labels));
            }
        }
    }

    private static Class<?> define(ClassLoader parent, String binaryName, byte[] bytes) {
        return new ClassLoader(parent) {
            Class<?> load() {
                return defineClass(binaryName, bytes, 0, bytes.length);
            }
        }.load();
    }

    private static MethodNode findMethod(ClassNode node, String name, String desc) {
        return node.methods.stream()
                .filter(m -> name.equals(m.name) && desc.equals(m.desc))
                .findFirst().orElseThrow();
    }

    private static ClassNode readClass(Path jar, String entry) throws Exception {
        try (var zip = new ZipFile(jar.toFile())) {
            var ze = zip.getEntry(entry);
            assertNotNull(ze, "missing " + entry + " in " + jar);
            try (var in = zip.getInputStream(ze)) {
                return DisplayShadowMain.parse(new ClassReader(in));
            }
        }
    }

    private static ClassNode parseBytes(byte[] bytes) {
        return DisplayShadowMain.parse(new ClassReader(bytes));
    }

    private static byte[] bytes(ClassNode node) {
        var cw = new ClassWriter(0);
        node.accept(cw);
        return cw.toByteArray();
    }

    private static Object defaultVal(Class<?> rt) {
        if (rt == boolean.class) return false;
        if (rt == int.class) return 0;
        if (rt == float.class) return 0.0f;
        if (rt == double.class) return 0.0;
        if (rt == long.class) return 0L;
        return null;
    }
}
