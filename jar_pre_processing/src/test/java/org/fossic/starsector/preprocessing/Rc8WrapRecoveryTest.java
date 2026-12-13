package org.fossic.starsector.preprocessing;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNotSame;
import static org.junit.jupiter.api.Assertions.assertNull;

import org.junit.jupiter.api.Test;

final class Rc8WrapRecoveryTest {
    private static void assertRecovery(String original, String before, String wrapped, String after,
            String[] values, String[] expectedArguments, String expectedMask) {
        String[] snapshot = values.clone();
        var result = Rc8WrapRecovery.plan(original, before, wrapped, after, values);
        assertNotNull(result);
        assertNotSame(values, result.arguments());
        assertArrayEquals(expectedArguments, result.arguments());
        assertEquals(expectedMask, result.expected());
        assertArrayEquals(snapshot, values);
    }

    @Test void recoversSplitWordWithoutMutatingInput() {
        assertRecovery("an alpha!", "...00000.", "an al\npha!", "..........",
                new String[] {"alpha"}, new String[] {"al pha"}, "...000000.");
        assertRecovery("多 词", "000", "多 \n词", "....", new String[] {"多 词"}, new String[] {"多  词"}, "0000");
    }

    @Test void recoversPhraseWithExistingSpacesAndMultipleBreaks() {
        assertRecovery("red blue green", "00000000000000", "red bl\nue gr\neen", "................",
                new String[] {"red blue green"}, new String[] {"red bl ue gr een"}, "0000000000000000");
    }

    @Test void recoversOnlySecondOfIdenticalArguments() {
        assertRecovery("alpha alpha", "00000.11111", "alpha al\npha", "00000.......",
                new String[] {"alpha", "alpha"}, new String[] {"alpha", "al pha"}, "00000.111111");
    }

    @Test void emptyValuesDoNotConsumeNativeSlots() {
        assertRecovery("alpha beta", "00000.1111", "al\npha be\nta", "............",
                new String[] {"", "alpha", "", "beta"}, new String[] {"", "al pha", "", "be ta"},
                "000000.11111");
    }

    @Test void preservesOtherSlotsAndRecoversMultipleSlots() {
        assertRecovery("alpha beta gamma", "00000.1111.22222", "al\npha beta gam\nma", ".......1111.......",
                new String[] {"alpha", "beta", "gamma"}, new String[] {"al pha", "beta", "gam ma"},
                "000000.1111.222222");
    }

    @Test void countsSurrogatePairsAsTwoUtf16Units() {
        assertRecovery("🚀alpha", "0000000", "🚀al\npha", "........",
                new String[] {"🚀alpha"}, new String[] {"🚀al pha"}, "00000000");
    }

    @Test void returnsNullWhenNothingNeedsRecovery() {
        assertNull(Rc8WrapRecovery.plan("alpha", "00000", "alpha", "00000", new String[] {"alpha"}));
        assertNull(Rc8WrapRecovery.plan("alpha beta", "00000.1111", "alpha\nbeta", "00000.1111",
                new String[] {"alpha", "beta"}));
        assertNull(Rc8WrapRecovery.plan("alpha", "00000", "alpha", ".....", new String[] {"alpha"}));
    }

    @Test void rejectsIncompleteOrMisalignedMatches() {
        assertNull(Rc8WrapRecovery.plan("alpha", "00000", "al\npha", "......", new String[] {"alpha", "other"}));
        assertNull(Rc8WrapRecovery.plan("多 词", "000", "多\n词", "...", new String[] {"多 词"}));
        assertNull(Rc8WrapRecovery.plan("🚀", "00", "\ud83d\n\ude80", "...", new String[] {"🚀"}));
        assertNull(Rc8WrapRecovery.plan("alpha", "0000.", "al\npha", "......", new String[] {"alpha"}));
        assertNull(Rc8WrapRecovery.plan("alpha", ".0000", "al\npha", "......", new String[] {"alpha"}));
        assertNull(Rc8WrapRecovery.plan("alpha", "00000", "al\npha", "0.....", new String[] {"alpha"}));
        assertNull(Rc8WrapRecovery.plan("alpha beta", "00000.1111", "al\npha beta", ".......0000",
                new String[] {"alpha", "beta"}));
    }

    @Test void rejectsExistingNewlinesAndChangedText() {
        assertNull(Rc8WrapRecovery.plan("al\npha", "000000", "al\npha", "......", new String[] {"al\npha"}));
        assertNull(Rc8WrapRecovery.plan("alpha", "00000", "al\npHa", "......", new String[] {"alpha"}));
        assertNull(Rc8WrapRecovery.plan("alpha!", "00000.", "al\npha?", ".......", new String[] {"alpha"}));
    }

    @Test void rejectsWhitespaceDriftOutsideSplit() {
        assertNull(Rc8WrapRecovery.plan("x alpha y", "..00000..", "x  al\npha y", "...........",
                new String[] {"alpha"}));
        assertNull(Rc8WrapRecovery.plan("x alpha y", "..00000..", "x al\npha  y", "...........",
                new String[] {"alpha"}));
    }
}
