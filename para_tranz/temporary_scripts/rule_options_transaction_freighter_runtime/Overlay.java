package transaction.freighter;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;
import java.util.zip.ZipFile;
import org.objectweb.asm.*;
import org.objectweb.asm.tree.*;

// Temporary classpath overlay, never edits the shipped JARs.
public final class Overlay {
    static final String H = "com/fs/starfarer/api/impl/campaign/missions/HandMeDownFreighter";
    static final String VAR = "Lcom/fs/starfarer/api/combat/ShipVariantAPI;";
    static final String MISC = "com/fs/starfarer/api/util/Misc";
    static final String SETTINGS = "com/fs/starfarer/settings/StarfarerSettings";
    public static void main(String[] a) throws Exception {
        for (var c : List.of("com/fs/starfarer/campaign/rules/A", "com/fs/starfarer/campaign/rules/Rules", H)) {
            var path=Path.of(a[2], c+".class");
            Files.createDirectories(path.getParent());
            var node = new ClassNode();
            try (var z = new ZipFile(c.equals(H) ? a[1] : a[0])) {
                try (var entry = z.getInputStream(z.getEntry(c + ".class"))) {
                    new ClassReader(entry).accept(node, 0);
                }
            }
            if (!c.equals(node.name)) throw new AssertionError(node.name);
            if (c.equals(H)) priceProbe(node);
            else {
                int configs = 0, devChecks = 0;
                for (var m : node.methods) for (var insn : m.instructions) {
                    if (insn instanceof MethodInsnNode i && i.getOpcode()==Opcodes.INVOKESTATIC && i.owner.equals(SETTINGS)) {
                        if (m.name.equals("<clinit>") && i.desc.equals("()Lorg/json/JSONObject;")) {
                            i.owner="transaction/freighter/Replay"; i.name="json"; configs++;
                        } else if (m.name.equals("o00000") && m.desc.startsWith("(Ljava/lang/String;Ljava/lang/String;") && i.desc.equals("()Z")) {
                            i.owner="transaction/freighter/Replay"; i.name="noDev"; devChecks++;
                        }
                    }
                }
                if(c.endsWith("/A")) {
                    int replacements=0;
                    for(var m:node.methods) for(var insn:m.instructions) if(insn instanceof MethodInsnNode i && i.owner.equals("com/fs/starfarer/loading/scripts/ScriptStore") && i.desc.equals("(Ljava/lang/String;)Ljava/lang/Object;")) {
                        i.owner="transaction/freighter/Replay";i.name="command";replacements++;
                    }
                    if(replacements!=3)throw new AssertionError("command loader call count "+replacements);
                }
                if (configs != 1 || devChecks != (c.endsWith("/Rules") ? 1 : 0)) {
                    throw new AssertionError(c + " unexpected settings/dev calls: " + configs + "/" + devChecks);
                }
            }
            var w = new ClassWriter(ClassWriter.COMPUTE_MAXS);
            node.accept(w);
            Files.write(path, w.toByteArray());
        }
    }
    static void priceProbe(ClassNode node) {
        var create = node.methods.stream().filter(m -> m.name.equals("create") && m.desc.endsWith("Z)Z")).findFirst().orElseThrow();
        var calls=new ArrayList<MethodInsnNode>();
        FieldInsnNode end=null;
        for(var i:create.instructions) {
            if(i instanceof MethodInsnNode m && m.owner.equals(MISC) && m.name.equals("isExtended")) calls.add(m);
            if(i instanceof FieldInsnNode f && f.getOpcode()==Opcodes.PUTFIELD && f.owner.equals(H) && f.name.equals("price")) {
                if(end!=null) throw new AssertionError("duplicate price write"); end=f;
            }
        }
        if(calls.size()!=3 || end==null) throw new AssertionError("unexpected price range; "+calls.size());
        var labels=new HashMap<LabelNode,LabelNode>();
        for(AbstractInsnNode i=calls.get(1); i!=end; i=i.getNext()) {
            if(i==null)throw new AssertionError("unclosed price range");
            if(i instanceof LabelNode l) labels.put(l,new LabelNode());
        }
        var add=new MethodNode(Opcodes.ACC_PUBLIC,"fixturePrice","("+VAR+")I",null,null);
        for(AbstractInsnNode i=calls.get(1); i!=null; i=i.getNext()) {
            if(i instanceof FrameNode || i instanceof LineNumberNode)continue;
            if(i instanceof JumpInsnNode j && !labels.containsKey(j.label))throw new AssertionError("price jumps outside slice");
            if(i instanceof VarInsnNode v) {
                int n = switch(v.var){ case 0 -> 0; case 7 -> 1; case 10 -> 2; default -> throw new AssertionError(v.var); };
                add.instructions.add(new VarInsnNode(v.getOpcode(),n));
            } else if(i instanceof MethodInsnNode m && m.owner.equals(MISC) && m.name.equals("isExtended")) {
                add.instructions.add(new MethodInsnNode(Opcodes.INVOKESTATIC,"transaction/freighter/Replay","extended","()Z",false));
            } else {
                add.instructions.add(i.clone(labels));
            }
            if(i==end)break;
        }
        // Compute stack frames for the extracted method only; leave the shipped methods intact.
        add.instructions.add(new VarInsnNode(Opcodes.ALOAD,0));
        add.instructions.add(new FieldInsnNode(Opcodes.GETFIELD,H,"price","I"));
        add.instructions.add(new InsnNode(Opcodes.IRETURN));
        var mini=new ClassWriter(ClassWriter.COMPUTE_FRAMES);
        mini.visit(Opcodes.V1_7,Opcodes.ACC_PUBLIC,H,null,node.superName,null);
        add.accept(mini.visitMethod(add.access,add.name,add.desc,null,null));
        mini.visitEnd();
        var result=new ClassNode(); new ClassReader(mini.toByteArray()).accept(result,0);
        node.methods.add(result.methods.get(0));
    }
}
