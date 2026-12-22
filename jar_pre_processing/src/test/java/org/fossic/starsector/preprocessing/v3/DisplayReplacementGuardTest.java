package org.fossic.starsector.preprocessing.v3;

import static org.junit.jupiter.api.Assertions.*;
import static org.objectweb.asm.Opcodes.*;

import java.util.List;
import java.util.Map;
import org.fossic.starsector.preprocessing.v3.SharedPredicateGuard.Change;
import org.junit.jupiter.api.Test;
import org.objectweb.asm.tree.MethodNode;

class DisplayReplacementGuardTest {
    private static void check(String method, String pattern, String replacement) {
        var m = new MethodNode(ACC_STATIC, "display", "()Ljava/lang/String;", null, null);
        m.visitLdcInsn("a star system");
        m.visitLdcInsn("star system");
        m.visitVarInsn(ASTORE, 0);
        m.visitVarInsn(ALOAD, 0);
        m.visitLdcInsn("system");
        m.visitMethodInsn(INVOKEVIRTUAL, "java/lang/String", method,
                "(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;", false);
        m.visitInsn(ARETURN);
        m.visitMaxs(3, 1);
        SharedPredicateGuard.check("Example", m, Map.of(
                0, new Change("body", "a star system", "$target [星系]"),
                1, new Change("pattern", "star system", pattern),
                4, new Change("replacement", "system", replacement)));
    }

    @Test void onlyLiteralPatternsAndReplacementTextMayReachRegexArguments() {
        for (var method : List.of("replaceAll", "replaceFirst")) {
            assertDoesNotThrow(() -> check(method, " 星系", ""));
            assertDoesNotThrow(() -> check(method, "星系", "[星系]."));
            for (var value : List.of("", "[", "星.*", "星|云", "\\d", "(星系)", "星系$")) {
                assertThrows(IllegalArgumentException.class, () -> check(method, value, "星系"));
            }
            for (var value : List.of("$1", "${name}", "末尾\\")) {
                assertThrows(IllegalArgumentException.class, () -> check(method, "星系", value));
            }
        }
    }
}
