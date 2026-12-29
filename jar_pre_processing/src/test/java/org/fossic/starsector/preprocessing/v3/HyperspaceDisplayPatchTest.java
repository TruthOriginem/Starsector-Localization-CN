package org.fossic.starsector.preprocessing.v3;

import static org.fossic.starsector.preprocessing.v3.DisplayShadowMain.*;
import static org.fossic.starsector.preprocessing.v3.HyperspaceDisplayPatch.*;
import static org.junit.jupiter.api.Assertions.*;
import static org.junit.jupiter.api.Assumptions.assumeTrue;
import static org.objectweb.asm.Opcodes.*;

import java.nio.file.Path;
import java.util.List;
import java.util.zip.ZipFile;
import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.junit.jupiter.api.Test;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.tree.*;

class HyperspaceDisplayPatchTest {
    private static final String CAMPAIGN = "com/fs/starfarer/campaign/";
    private static final String BASE = CAMPAIGN + "BaseLocation";
    private static final String TEXT = "()Ljava/lang/String;";
    private static final List<String> NAMES = List.of("getName", "getNameWithLowercaseTypeShort", "getNameWithTypeShort",
            "getNameWithLowercaseType", "getNameWithTypeIfNebula", "getNameWithNoType");

    @Test
    void protectsSourceGetterAndRetiredHelpers() {
        assertThrows(IllegalArgumentException.class, () ->
                checkOrdinaryBinding("starfarer_obf.jar#000051", "alias", "other", "()V", 1));
        for (var owner : List.of("shadow/starfarer_obf/class_000007", CAMPAIGN + "CampaignEngine")) {
            assertThrows(IllegalArgumentException.class, () ->
                    checkOrdinaryBinding("alias", owner, "<init>", "()V", 185));
            checkOrdinaryBinding("other", owner, "<init>", "()V", 184);
            checkOrdinaryBinding("other", owner, "<init>", "(I)V", 185);
        }
        for (var owner : List.of(LOCATION, BASE)) {
            assertThrows(IllegalArgumentException.class, () ->
                    checkOrdinaryBinding("alias", owner, "getDisplayName", TEXT, 6));
            checkOrdinaryBinding("other", owner, "getNameWithNoType", TEXT, 6);
        }
        for (var owner : List.of(LOCATION, BASE, "shadow/starfarer_obf/class_000099",
                CAMPAIGN + "save/LoadGameDialog$o")) {
            assertThrows(IllegalArgumentException.class, () ->
                    checkOrdinaryBinding("alias", owner, "cn$locationLabel", "()V", 3));
        }
    }

    @Test
    void changesOnlyTheGetterAndRejectsDriftBeforeEditing() throws Exception {
        var file = System.getProperty("classSuffix.stockObf");
        var tiny = System.getProperty("classSuffix.tiny");
        assumeTrue(file != null && tiny != null);
        var map = Symbols.load(Path.of(tiny)).owner(LOCATION);
        try (var zip = new ZipFile(file)) {
            var reader = new ClassReader(zip.getInputStream(zip.getEntry(map.entry())));
            var stock = parse(reader);
            var target = parse(reader);
            var sites = OrdinarySiteEvidence.capture(target);
            apply(map, stock, target);
            assertEquals(stock.methods.size(), target.methods.size());
            for (int i = 0; i < stock.methods.size(); i++) {
                var method = stock.methods.get(i);
                if (!method.name.equals("getDisplayName")) {
                    requireStockShape(method, target.methods.get(i), ops(method).size());
                }
            }
            assertTrue(OrdinarySiteEvidence.rebind("starfarer_obf.jar", LOCATION, target, sites).stream()
                    .allMatch(site -> site.before() == site.after()));
            var writer = new ClassWriter(reader, 0);
            target.accept(writer);
            BytecodeVerifier.verify(writer.toByteArray());
            verifyNames(target);
            assertThrows(IllegalArgumentException.class, () -> apply(map, stock, target));

            for (String name : List.of("getDisplayName", "getId")) {
                var drift = parse(reader);
                ((FieldInsnNode) body(drift, name, TEXT).get(1)).name = "backgroundTextureFilename";
                assertThrows(IllegalArgumentException.class, () -> apply(map, stock, drift));
                assertEquals(3, body(drift, "getDisplayName", TEXT).size());
            }
        }
    }

    @Test
    void stockUsesTheDefaultNameAndSavesTheGetterResultForTheLoadRow() throws Exception {
        var file = System.getProperty("classSuffix.stockObf");
        assumeTrue(file != null);
        try (var zip = new ZipFile(file)) {
            var init = body(read(zip, "CampaignEngine"), "<init>", "()V");
            assertEquals("Hyperspace", ((LdcInsnNode) init.get(185)).cst);
            assertTrue(init.get(186) instanceof MethodInsnNode set && set.owner.equals(CAMPAIGN + "Hyperspace")
                    && set.name.equals("setName"));
            var save = body(read(zip, "save/CampaignGameManager"), "o00000",
                    "(L" + CAMPAIGN + "CampaignEngine$o;JZ)Ljava/lang/String;");
            assertTrue(save.get(343) instanceof MethodInsnNode get && get.owner.equals(BASE)
                    && get.name.equals("getDisplayName") && get.desc.equals(TEXT));
            assertTrue(save.get(344) instanceof MethodInsnNode set && set.owner.equals(CAMPAIGN + "save/SaveGameData")
                    && set.name.equals("setLocDesc"));
            var create = body(read(zip, "save/LoadGameDialog$o"), "createRow", "()V");
            assertTrue(create.get(133) instanceof MethodInsnNode get && get.owner.equals(CAMPAIGN + "save/SaveGameData")
                    && get.name.equals("getLocDesc") && get.desc.equals(TEXT));
        }
    }

    private static ClassNode read(ZipFile zip, String owner) throws java.io.IOException {
        try (var in = zip.getInputStream(zip.getEntry(CAMPAIGN + owner + ".class"))) {
            return parse(new ClassReader(in));
        }
    }

    private static List<AbstractInsnNode> body(ClassNode node, String name, String desc) {
        return ops(node.methods.stream().filter(m -> m.name.equals(name) && m.desc.equals(desc))
                .findFirst().orElseThrow());
    }

    // Run the actual RC10 getter, ID and formatters without loading a campaign or initializing graphics.
    private static void verifyNames(ClassNode target) throws Exception {
        var loader = new ClassLoader() {
            Class<?> fixture(String name, String parent) {
                var out = new ClassWriter(0);
                out.visit(V17, ACC_PUBLIC, name, null, parent, null);
                var ctor = out.visitMethod(ACC_PUBLIC, "<init>", "()V", null, null);
                ctor.visitCode();
                ctor.visitVarInsn(ALOAD, 0);
                ctor.visitMethodInsn(INVOKESPECIAL, parent, "<init>", "()V", false);
                ctor.visitInsn(RETURN);
                ctor.visitMaxs(1, 1);
                ctor.visitEnd();
                if (name.equals(BASE)) {
                    out.visitField(ACC_PRIVATE, "displayName", "Ljava/lang/String;", null, null).visitEnd();
                    var accessors = List.of("getDisplayName", "getId", "setDisplayName", "setName", "isNebula");
                    for (var method : target.methods) {
                        if (NAMES.contains(method.name) || accessors.contains(method.name)) method.accept(out);
                    }
                }
                out.visitEnd();
                var bytes = out.toByteArray();
                return defineClass(null, bytes, 0, bytes.length);
            }
        };
        var base = loader.fixture(BASE, "java/lang/Object");
        var other = base.getConstructor().newInstance();
        var hyper = loader.fixture(CAMPAIGN + "Hyperspace", BASE).getConstructor().newInstance();
        var set = base.getMethod("setName", String.class);
        var get = base.getMethod("getDisplayName");
        set.invoke(other, "Hyperspace");
        set.invoke(hyper, new String("Hyperspace"));
        assertEquals("Hyperspace", get.invoke(other));
        assertEquals("超空间", get.invoke(hyper));
        for (var name : NAMES) assertEquals("超空间", base.getMethod(name).invoke(hyper), name);
        assertEquals("hyperspace", base.getMethod("getId").invoke(hyper));
        set.invoke(hyper, "Other");
        assertEquals("Other", get.invoke(hyper));
        assertEquals("other", base.getMethod("getId").invoke(hyper));
        set.invoke(hyper, (Object) null);
        assertNull(get.invoke(hyper));
    }
}
