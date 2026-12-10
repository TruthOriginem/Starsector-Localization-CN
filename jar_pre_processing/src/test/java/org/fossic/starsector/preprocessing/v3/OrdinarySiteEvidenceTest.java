package org.fossic.starsector.preprocessing.v3;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.objectweb.asm.Opcodes.*;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.InsnNode;
import org.objectweb.asm.tree.LabelNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodNode;

class OrdinarySiteEvidenceTest {
    @Test
    void onlyIdenticalUnmodifiedNodesRetainSites() {
        var owner = new ClassNode();
        owner.name = "game/Foo";
        var method = new MethodNode(ACC_PUBLIC, "show", "()V", null, null);
        owner.methods.add(method);
        var replaced = new LdcInsnNode("Same");
        var retained = new LdcInsnNode("Same");
        var changed = new LdcInsnNode("Other");
        method.instructions.add(replaced);
        method.instructions.add(retained);
        method.instructions.add(changed);
        var before = OrdinarySiteEvidence.capture(owner);
        method.instructions.set(replaced, new LdcInsnNode("Same"));
        method.instructions.insertBefore(retained, new LabelNode());
        method.instructions.insertBefore(retained, new InsnNode(NOP));
        changed.cst = "不同";

        var rows = OrdinarySiteEvidence.rebind("starfarer_obf.jar", "class_1", owner, before);
        assertEquals(List.of(0, 1, 2), rows.stream().map(OrdinarySiteEvidence.Row::before).toList());
        assertEquals(List.of(-1, 2, -1), rows.stream().map(OrdinarySiteEvidence.Row::after).toList());
        assertEquals(List.of("Same", "Same", "Other"), rows.stream().map(OrdinarySiteEvidence.Row::source).toList());
        assertEquals("starfarer_obf.jar\tclass_1\tgame/Foo\tshow\t()V\t1\t2\tU2FtZQ==", rows.get(1).tsv());

        owner.methods.clear();
        assertEquals(List.of(-1, -1, -1), OrdinarySiteEvidence.rebind("starfarer_obf.jar", "class_1", owner, before)
                .stream().map(OrdinarySiteEvidence.Row::after).toList());
    }
}
