package org.fossic.starsector.preprocessing;

import java.io.IOException;
import java.nio.file.Path;
import java.util.*;
import java.util.zip.ZipFile;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.tree.*;
import static org.objectweb.asm.Opcodes.*;

/** Direct construction and title-menu routes only. Does not infer reflection or mod behavior. */
public final class Rc8TutorialRoutes {
    private static final String ROOT = "com/fs/starfarer/tutorial/";
    private static final String CONTROLLER = ROOT + "o0OO";
    private static final String TITLE = "com/fs/starfarer/title/TitleScreenState";
    private static final String MISSION = "com/fs/starfarer/title/Object/L";
    private static final String FACTORY = "()L" + MISSION + ";";
    private static final Map<String, String> PLUGINS = Map.of(
            "Óo0000", ROOT + "super", "ÖO0000", ROOT + "OoOO", "null.super", ROOT + "void");
    private static final List<String> STEPS = List.of(
            "combat/I", "combat/A", "combat/D", "combat/new", "combat/ooOO", "combat/OOoO",
            "combat/H", "combat/oOoO", "combat/class", "oOOO/G", "oOOO/F", "oOOO/o0OO",
            "oOOO/O0OO", "oOOO/C", "oOOO/B", "oOOO/o" + "O".repeat(255));
    private final Set<String> classes = new HashSet<>();
    private final List<String> steps = new ArrayList<>();
    private final Set<String> menu = new HashSet<>();
    private final Set<String> attached = new HashSet<>();

    private static void require(boolean ok, String message) {
        if (!ok) throw new IllegalArgumentException(message);
    }

    // Inspect symbolic method references too: even an unused constructor handle
    // or a bootstrap reference to the controller requires a new review.
    static void checkReferences(ClassReader reader) {
        char[] buf = new char[reader.getMaxStringLength()];
        for (int i = 1; i < reader.getItemCount(); i++) {
            int offset = reader.getItem(i);
            if (offset == 0) continue;
            int tag = reader.readByte(offset - 1);
            if (tag == 10 || tag == 11) { // Methodref or InterfaceMethodref
                String owner = reader.readClass(offset, buf);
                if (!owner.startsWith(ROOT)) continue;
                int nameAndType = reader.getItem(reader.readUnsignedShort(offset + 2));
                if (!"<init>".equals(reader.readUTF8(nameAndType, buf))) continue;
                require(!owner.equals(CONTROLLER), "Legacy controller constructor reference: " + reader.getClassName());
                if (STEPS.contains(owner.substring(ROOT.length()))) {
                    require(CONTROLLER.equals(reader.getClassName()), "Separate legacy step entry: " + owner);
                }
            } else if (tag == 8) { // CONSTANT_String
                String name = reader.readUTF8(offset, buf).replace('.', '/');
                require(!CONTROLLER.equals(name) && !(name.startsWith(ROOT) && STEPS.contains(name.substring(ROOT.length()))),
                        "Potential reflective tutorial entry: " + reader.getClassName());
            }
        }
    }

    private static boolean call(AbstractInsnNode op, int opcode, String owner, String name, String desc) {
        return op instanceof MethodInsnNode m && m.getOpcode() == opcode && m.owner.equals(owner)
                && m.name.equals(name) && m.desc.equals(desc);
    }

    private void inspect(ClassReader reader) {
        var node = new ClassNode();
        reader.accept(node, ClassReader.SKIP_DEBUG | ClassReader.SKIP_FRAMES);
        for (var method : node.methods) {
            var ops = Arrays.stream(method.instructions.toArray()).filter(op -> op.getOpcode() >= 0).toList();
            for (int i = 0; i < ops.size(); i++) {
                var op = ops.get(i);
                if (node.name.equals(TITLE) && op instanceof MethodInsnNode m && m.owner.equals(CONTROLLER)) {
                    require(method.name.equals("menuItemSelected") && m.getOpcode() == INVOKESTATIC
                            && PLUGINS.containsKey(m.name) && m.desc.equals(FACTORY) && menu.add(m.name)
                            && call(ops.get(i + 1), INVOKEVIRTUAL, TITLE, "missionAccepted", "(L" + MISSION + ";)V"),
                            "Title tutorial entry drift: " + m.name);
                }
                if (!node.name.equals(CONTROLLER)) continue;
                if (op instanceof TypeInsnNode type && type.getOpcode() == NEW && type.desc.startsWith(ROOT)) {
                    String name = type.desc.substring(ROOT.length());
                    if (STEPS.contains(name)) {
                        require(method.name.equals("<init>") && method.desc.equals("(L" + CONTROLLER + "$o;)V")
                                && ops.get(i + 1).getOpcode() == DUP
                                && call(ops.get(i + 2), INVOKESPECIAL, type.desc, "<init>", "()V")
                                && call(ops.get(i + 3), INVOKEVIRTUAL, CONTROLLER, "o00000", "(L" + CONTROLLER + "$Oo;)V"),
                                "Legacy step registration drift: " + name);
                        steps.add(name);
                    }
                }
                if (op instanceof MethodInsnNode m && m.name.equals("addPlugin")) {
                    String plugin = PLUGINS.get(method.name);
                    require(plugin != null && method.desc.equals(FACTORY) && (method.access & ACC_STATIC) != 0
                            && attached.add(method.name) && i >= 3
                            && ops.get(i - 3) instanceof TypeInsnNode type && type.getOpcode() == NEW && type.desc.equals(plugin)
                            && ops.get(i - 2).getOpcode() == DUP
                            && call(ops.get(i - 1), INVOKESPECIAL, plugin, "<init>", "()V")
                            && call(op, INVOKEVIRTUAL, MISSION, "addPlugin", "(Lcom/fs/starfarer/api/combat/EveryFrameCombatPlugin;)V"),
                            "Tutorial plugin drift: " + method.name);
                }
            }
        }
    }

    private void scan(Path path, int expected) throws IOException {
        int count = 0;
        try (var zip = new ZipFile(path.toFile())) {
            for (var entries = zip.entries(); entries.hasMoreElements();) {
                var entry = entries.nextElement();
                if (!entry.getName().endsWith(".class")) continue;
                try (var input = zip.getInputStream(entry)) {
                    var reader = new ClassReader(input);
                    String name = reader.getClassName();
                    require(entry.getName().equals(name + ".class") && classes.add(name), "Duplicate or misplaced class: " + name);
                    checkReferences(reader);
                    if (name.equals(CONTROLLER) || name.equals(TITLE)) inspect(reader);
                    count++;
                }
            }
        }
        require(count == expected, "Unexpected class count: " + path + " " + count);
    }

    public static void main(String[] args) throws IOException {
        require(args.length == 4, "Expected obf, api, common and sound jars");
        var audit = new Rc8TutorialRoutes();
        int[] sizes = {2818, 3450, 90, 24};
        for (int i = 0; i < sizes.length; i++) audit.scan(Path.of(args[i]), sizes[i]);
        require(audit.menu.equals(PLUGINS.keySet()) && audit.attached.equals(audit.menu)
                && audit.classes.containsAll(PLUGINS.values()) && audit.steps.equals(STEPS)
                && STEPS.stream().allMatch(step -> audit.classes.contains(ROOT + step)), "Tutorial route drift");
        System.out.println("PASS RC8 routes: classes=" + audit.classes.size() + " plugins=3 legacySteps=16 constructorRefs=0");
    }
}
