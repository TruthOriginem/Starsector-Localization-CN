package org.fossic.starsector.preprocessing;

import java.nio.file.Path;
import static org.junit.jupiter.api.Assumptions.assumeTrue;

public final class StockFixture {
    private StockFixture() {}

    public static Path rc8(String jar) {
        String core = System.getProperty("rc8.stockDir");
        assumeTrue(core != null && !core.isBlank(), "set -Drc8.stockDir for historical RC8 fixtures");
        return Path.of(core).resolve(jar);
    }
}
