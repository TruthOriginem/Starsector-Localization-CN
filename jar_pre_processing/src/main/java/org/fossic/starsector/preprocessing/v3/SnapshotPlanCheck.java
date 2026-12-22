package org.fossic.starsector.preprocessing.v3;

import java.nio.file.Path;

public final class SnapshotPlanCheck {
    public static void main(String[] args) throws Exception {
        if (args.length != 4) {
            throw new IllegalArgumentException("需要两个映射和写入清单");
        }
        var api = OrdinaryShadowMain.readManifest(Path.of(args[0]), Path.of(args[1]), "starfarer.api.jar");
        var obf = OrdinaryShadowMain.readManifest(Path.of(args[2]), Path.of(args[3]), "starfarer_obf.jar");
        Rc9WriteDependencies.validate(api, obf);
    }
}
