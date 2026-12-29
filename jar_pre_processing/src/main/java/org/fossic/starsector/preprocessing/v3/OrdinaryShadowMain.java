package org.fossic.starsector.preprocessing.v3;

import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Base64;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;
import java.util.zip.ZipOutputStream;
import net.fabricmc.mappingio.MappingReader;
import net.fabricmc.mappingio.tree.MemoryMappingTree;
import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodNode;

/** Isolated RC10 pilot: writes approved String LDC operands on an already patched Jar. */
public final class OrdinaryShadowMain {
    private static final Set<String> JARS = Set.of("starfarer.api.jar", "starfarer_obf.jar");

    private static final Set<String> RETIRED_HELPERS = Set.of(
            "cn$codexHullmodTitle", "cn$keyboardDisplayName", "cn$bountyMapLabelText", "cn$intelTagDisplay");
    private static final Set<String> RETIRED_TAG_KEYS = Set.of(
            "starfarer_obf.jar#005065", "starfarer_obf.jar#005066", "starfarer_obf.jar#005067", "starfarer_obf.jar#005068");

    private OrdinaryShadowMain() {}

    private record Site(String owner, String method, String desc, int ordinal) {}
    private record Write(String key, Site site, String expected, String translated) {}

    record LiteralChange(String expected, String translated) {}

    static final class WritePlan {
        private final String jar;
        private final Map<String, List<Write>> byOwner;
        private final Map<String, LiteralChange> changes;

        private WritePlan(String jar, Map<String, List<Write>> byOwner, Map<String, LiteralChange> changes) {
            this.jar = jar;
            this.byOwner = byOwner;
            this.changes = Map.copyOf(changes);
        }

        LiteralChange change(String key) {
            return changes.get(key);
        }
    }

    public static void main(String[] args) throws IOException {
        require(args.length == 4, "usage: patched.jar display.tiny writes.tsv new-temp-output.jar");
        run(Path.of(args[0]), Path.of(args[1]), Path.of(args[2]), Path.of(args[3]));
    }

    static int run(Path input, Path tiny, Path manifest, Path output) throws IOException {
        var jar = input.toRealPath().getFileName().toString();
        var plan = readManifest(tiny, manifest, jar);
        WriteDependencies.requireStandalone(plan);
        return apply(input, plan, output);
    }

    static int apply(Path input, WritePlan plan, Path output) throws IOException {
        input = input.toRealPath();
        var jar = input.getFileName().toString();
        require(plan.jar.equals(jar), "write plan Jar does not match input: " + jar);
        require(input.getParent().getFileName().toString().equals("patched"), "use the post-patch baseline Jar");
        output = output.toAbsolutePath().normalize();
        var parent = output.getParent().toRealPath();
        var temp = Path.of(System.getProperty("java.io.tmpdir")).toRealPath();
        require(parent.startsWith(temp) && !parent.equals(temp), "output parent must be in an isolated TEMP directory");
        require(output.getFileName().toString().equals(jar), "output Jar name must match input");
        output = parent.resolve(jar);
        require(!Files.exists(output, LinkOption.NOFOLLOW_LINKS), "output already exists: " + output);
        var stage = Files.createTempFile(parent, "ordinary-", ".tmp");
        try {
            rewrite(input, stage, plan);
            Files.move(stage, output);
        } finally {
            Files.deleteIfExists(stage);
        }
        return plan.changes.size(); // Count manifest entries, not their internal predicate operands.
    }

    static WritePlan readManifest(Path tiny, Path manifest, String jar) throws IOException {
        require(JARS.contains(jar), "not a v3 core Jar: " + jar);
        var tree = new MemoryMappingTree();
        MappingReader.read(tiny, tree);
        require("obf".equals(tree.getSrcNamespace()) && List.of("intermediary").equals(tree.getDstNamespaces()),
                "unexpected Tiny namespaces");
        var byOwner = new LinkedHashMap<String, List<Write>>();
        var changes = new LinkedHashMap<String, LiteralChange>();
        var sites = new HashSet<Site>();
        var story = new StoryPointReadDisplayPatch.Plan(jar);
        var keyPattern = Pattern.compile(Pattern.quote(jar) + "#[0-9]{6}");
        var mid = tree.getNamespaceId("intermediary");
        int lineNumber = 0;
        for (var row : Files.readAllLines(manifest, StandardCharsets.UTF_8)) {
            ++lineNumber;
            var col = row.split("\t", -1);
            require(col.length == 7 && keyPattern.matcher(col[0]).matches() && !changes.containsKey(col[0]),
                    "invalid or duplicate key on manifest line " + lineNumber);
            var owners = tree.getClasses().stream().filter(c -> col[1].equals(c.getName(mid))).toList();
            require(owners.size() == 1, "missing or ambiguous intermediary owner: " + col[0]);
            var owner = owners.get(0);
            var members = owner.getMethods().stream()
                    .filter(m -> col[2].equals(m.getName(mid)) && col[3].equals(m.getDesc(mid))).toList();
            require(members.size() == 1 && members.get(0).getSrcDesc() != null,
                    "missing or ambiguous intermediary method: " + col[0]);
            var member = members.get(0);
            require(col[4].matches("0|[1-9][0-9]*"), "invalid ordinal: " + col[0]);
            int ordinal = Integer.parseInt(col[4]);
            AutosaveTitleDisplayPatch.checkOrdinaryBinding(col[0], col[1], col[2], col[3], ordinal);
            CodexHullmodTableDisplayPatch.checkOrdinaryBinding(col[0], col[1], col[2], col[3], ordinal);
            CommonManufacturerDisplayPatch.checkOrdinaryBinding(col[0], col[1], col[2], col[3], ordinal);
            require(!RETIRED_TAG_KEYS.contains(col[0]) && !"patch_intelTagDisplay".equals(col[2]),
                    "intel tag captions belong to tag_data.json: " + col[0]);
            ShipClassSuffixDisplayPatch.checkOrdinaryBinding(col[0], col[1], col[2], col[3], ordinal);
            BackgroundShipTitleDisplayPatch.checkOrdinaryBinding(col[0], col[1], col[2], col[3], ordinal);
            KeyboardNameDisplayPatch.checkOrdinaryBinding(col[0], col[1], col[2], col[3], ordinal);
            HonorificDisplayPatch.checkOrdinaryBinding(col[0], col[1], col[2], col[3], ordinal);
            MonthlyReportRowDisplayPatch.checkOrdinaryBinding(col[0], col[1], col[2], col[3], ordinal);
            HyperspaceDisplayPatch.checkOrdinaryBinding(col[0], col[1], col[2], col[3], ordinal);
            LocatedStringRegexDisplayPatch.checkOrdinaryBinding(col[0], col[1], col[2], col[3], ordinal);
            BountyMapTargetDisplayPatch.checkOrdinaryBinding(col[0], col[1], col[2], col[3], ordinal);
            PlanetIntelTitleDisplayPatch.checkOrdinaryBinding(col[0], col[1], col[2], col[3], ordinal);
            PlayerXpStoryDisplayPatch.checkOrdinaryBinding(col[0], col[1], col[2], col[3], ordinal);
            SkillTooltipHeaderDisplayPatch.checkOrdinaryBinding(col[0], col[1], col[2], col[3], ordinal);
            BreadcrumbStarDisplayPatch.checkOrdinaryBinding(col[0], col[1], col[2], col[3], ordinal);
            BaseIndustryShortageDisplayPatch.checkOrdinaryBinding(col[0], col[1], col[2], col[3], ordinal);
            MarketAdminDisplayPatch.checkOrdinaryBinding(col[0], col[1], col[2], col[3], ordinal);
            var site = new Site(owner.getSrcName(), member.getSrcName(), member.getSrcDesc(), ordinal);
            require(!RETIRED_HELPERS.contains(site.method()), "retired display helper: " + col[0]);
            CodexHullmodTableDisplayPatch.checkOrdinaryBinding(col[0], site.owner(), site.method(), site.desc(), ordinal);
            BountyMapTargetDisplayPatch.checkOrdinaryBinding(col[0], site.owner(), site.method(), site.desc(), ordinal);
            MarketAdminDisplayPatch.checkOrdinaryBinding(col[0], site.owner(), site.method(), site.desc(), ordinal);
            AutosaveTitleDisplayPatch.checkOrdinaryBinding(col[0], site.owner(), site.method(), site.desc(), ordinal);
            SkillTooltipHeaderDisplayPatch.checkOrdinaryBinding(col[0], site.owner(), site.method(), site.desc(), ordinal);
            CommonManufacturerDisplayPatch.checkOrdinaryBinding(col[0], site.owner(), site.method(), site.desc(), ordinal);
            ShipClassSuffixDisplayPatch.checkOrdinaryBinding(col[0], site.owner(), site.method(), site.desc(), ordinal);
            BackgroundShipTitleDisplayPatch.checkOrdinaryBinding(col[0], site.owner(), site.method(), site.desc(), ordinal);
            KeyboardNameDisplayPatch.checkOrdinaryBinding(col[0], site.owner(), site.method(), site.desc(), ordinal);
            HonorificDisplayPatch.checkOrdinaryBinding(col[0], site.owner(), site.method(), site.desc(), ordinal);
            HyperspaceDisplayPatch.checkOrdinaryBinding(col[0], site.owner(), site.method(), site.desc(), ordinal);
            LocatedStringRegexDisplayPatch.checkOrdinaryBinding(col[0], site.owner(), site.method(), site.desc(), ordinal);
            UnidentifiedVesselDisplayPatch.checkOrdinaryBinding(col[0], site.owner(), site.method(), site.desc(), ordinal);
            MonthlyReportRowDisplayPatch.checkOrdinaryBinding(col[0], site.owner(), site.method(), site.desc(), ordinal);
            BaseIndustryShortageDisplayPatch.checkOrdinaryBinding(col[0], site.owner(), site.method(), site.desc(), ordinal);
            BreadcrumbStarDisplayPatch.checkOrdinaryBinding(col[0], site.owner(), site.method(), site.desc(), ordinal);
            AskoniaResolutionPatch.checkOrdinaryBinding(col[0], site.owner(), site.method(), site.desc(), ordinal);
            require(!detailControl(site), "display-owned ship or wing operand: " + col[0]);
            require(sites.add(site), "duplicate resolved write site: " + col[0]);
            var expected = decode(col[5]);
            var translated = story.accept(col[0], site.owner(), site.method(), site.desc(), ordinal, expected, decode(col[6]));
            require(!expected.isEmpty() && !expected.equals(translated), "empty source or no-op: " + col[0]);
            checkUiControls(site, translated);
            changes.put(col[0], new LiteralChange(expected, translated));
            byOwner.computeIfAbsent(site.owner() + ".class", key -> new ArrayList<>())
                    .add(new Write(col[0], site, expected, translated));
        }
        AutosaveTitleDisplayPatch.targetTitle(changes.get(AutosaveTitleDisplayPatch.KEY));
        BreadcrumbStarDisplayPatch.checkLabels(changes);
        BountyMapTargetDisplayPatch.checkPrefix(changes.get(BountyMapTargetDisplayPatch.KEY));
        // Internal controls have no platform keys. Only the reviewed display source can select them.
        for (var control : KeyboardNameDisplayPatch.derivedWrites(changes.get(KeyboardNameDisplayPatch.SOURCE))) {
            addDerived(byOwner, sites, control.key(), control.owner(), control.method(), control.desc(),
                    control.ordinal(), control.expected(), control.translated());
        }
        for (var control : BaseIndustryShortageDisplayPatch.derivedWrites(changes)) {
            addDerived(byOwner, sites, control.key(), control.owner(), control.method(), control.desc(),
                    control.ordinal(), control.expected(), control.translated());
        }
        for (var control : story.derivedWrites()) {
            addDerived(byOwner, sites, control.key(), control.owner(), control.method(), control.desc(),
                    control.ordinal(), control.expected(), control.translated());
        }
        return new WritePlan(jar, byOwner, changes);
    }

    private static void addDerived(Map<String, List<Write>> byOwner, Set<Site> sites, String key, String owner,
                                   String method, String desc, int ordinal, String expected, String translated) {
        var site = new Site(owner, method, desc, ordinal);
        require(sites.add(site), "duplicate derived site: " + key);
        byOwner.computeIfAbsent(owner + ".class", ignored -> new ArrayList<>())
                .add(new Write(key, site, expected, translated));
    }

    private static void checkUiControls(Site site, String text) {
        // The button constructor tests this caption before substituting the actual order label.
        if (site.method().equals("<init>")) {
            require(!(site.owner().equals("com/fs/starfarer/ui/impl/O") && site.ordinal() == 423
                    && site.desc().equals("(Lcom/fs/starfarer/combat/new/B;)V")), "order switch input: " + site);
            require(!(site.owner().equals("com/fs/starfarer/ui/intnew") && site.ordinal() == 31
                    && site.desc().equals("(Ljava/lang/String;Ljava/lang/String;Lcom/fs/graphics/Sprite;)V")),
                    "order switch comparison: " + site);
        }
        // The weapon grid halves speed deltas and hides maneuverability deltas by lower-cased label.
        if (site.owner().equals("com/fs/starfarer/ui/_") && site.method().equals("add")
                && site.desc().equals("(IILjava/lang/String;Ljava/lang/String;Lcom/fs/starfarer/api/combat/MutableStat;ZZ)"
                        + "Lcom/fs/starfarer/ui/_$o;")) {
            require(site.ordinal() != 8 && site.ordinal() != 23, "grid stat comparison: " + site);
        }
        if (site.owner().equals("com/fs/starfarer/ui/impl/CargoTooltipFactory") && site.method().equals("o00000")
                && (site.ordinal() == 1168 || site.ordinal() == 1211)
                && site.desc().equals("(Lcom/fs/starfarer/loading/specs/BaseWeaponSpec;Lcom/fs/starfarer/campaign/CharacterStats;"
                        + "Lcom/fs/starfarer/combat/entities/ship/E;Lcom/fs/starfarer/ui/impl/CargoTooltipFactory$o;)"
                        + "Lcom/fs/starfarer/ui/impl/StandardTooltipV2Expandable;")) {
            require(!text.equalsIgnoreCase("travel speed") && !text.equalsIgnoreCase("maneuverability"),
                    "weapon label changes grid behavior: " + site);
        }
    }

    // The panel labels and the comparisons in their formatters are localized together in display.
    // Check the resolved site so a second Tiny name cannot split a pair during ordinary writes.
    private static boolean detailControl(Site site) {
        int at = site.ordinal();
        // Both size rows test the monster tag and the common design ID before rendering.
        if (site.owner().equals("com/fs/starfarer/api/util/Misc")) {
            return site.method().equals("addDesignTypeParaWithHullSize") && (at == 32 || at == 43)
                    && site.desc().equals("(Lcom/fs/starfarer/api/ui/TooltipMakerAPI;Ljava/lang/String;"
                            + "Lcom/fs/starfarer/api/fleet/FleetMemberAPI;F)Lcom/fs/starfarer/api/ui/LabelAPI;");
        }
        if (site.owner().equals("com/fs/starfarer/prototype/Utils")) {
            return site.method().equals("o00000") && (at == 38 || at == 49)
                    && site.desc().equals("(Lcom/fs/starfarer/api/fleet/FleetMemberAPI;)Lcom/fs/starfarer/ui/d;");
        }
        if (site.owner().equals("com/fs/starfarer/campaign/ui/trade/String")) {
            return site.method().equals("class.if") && site.desc().equals("()V") && (at == 348 || at == 361);
        }
        if (!site.owner().equals("com/fs/starfarer/campaign/ui/trade/B")) return false;
        if (site.method().equals("ÓoO000") && site.desc().equals("()V")) {
            return Set.of(365, 378, 446, 531, 1617, 1630, 1698).contains(at);
        }
        if (!site.method().equals("o00000")) return false;
        return switch (site.desc()) {
            case "(IILjava/lang/String;Lcom/fs/starfarer/api/combat/StatBonus;FFZZZ)V" -> at == 86 || at == 110;
            case "(IILjava/lang/String;Ljava/lang/String;Lcom/fs/starfarer/api/combat/MutableStat;Z)V" -> at == 23;
            default -> false;
        };
    }

    private static String decode(String value) throws IOException {
        return StandardCharsets.UTF_8.newDecoder().decode(ByteBuffer.wrap(Base64.getDecoder().decode(value))).toString();
    }

    // Resolve the pair before streaming entries: the widget can precede its manager in the archive.
    private static Map<String, byte[]> autosaveEdits(ZipFile zip, WritePlan plan) throws IOException {
        if (plan.change(AutosaveTitleDisplayPatch.KEY) == null) return Map.of();
        var manager = AutosaveTitleDisplayPatch.MANAGER_SOURCE + ".class";
        var widget = AutosaveTitleDisplayPatch.WIDGET_SOURCE + ".class";
        var title = ordinaryBytes(zip, manager, plan);
        var display = ordinaryBytes(zip, widget, plan);
        return Map.of(manager, title, widget, AutosaveTitleDisplayPatch.afterOrdinary(title, display));
    }

    private static byte[] ordinaryBytes(ZipFile zip, String name, WritePlan plan) throws IOException {
        var entry = zip.getEntry(name);
        require(entry != null, "missing autosave class: " + name);
        try (var stream = zip.getInputStream(entry)) {
            var bytes = stream.readAllBytes();
            var writes = plan.byOwner.get(name);
            return writes == null ? bytes : edit(bytes, writes);
        }
    }

    private static void rewrite(Path input, Path stage, WritePlan plan) throws IOException {
        var writes = plan.byOwner;
        var seen = new HashSet<String>();
        try (var zip = new ZipFile(input.toFile()); var target = new ZipOutputStream(Files.newOutputStream(stage))) {
            var autosave = autosaveEdits(zip, plan);
            target.setComment(zip.getComment());
            for (var entries = zip.entries(); entries.hasMoreElements();) {
                var entry = entries.nextElement();
                var name = entry.getName();
                require(seen.add(name), "duplicate Jar entry: " + name);
                require(writes.isEmpty() || !isSignatureEntry(name), "signed Jar is outside pilot scope: " + name);
                var item = new ZipEntry(name);
                if (entry.getLastModifiedTime() != null) item.setLastModifiedTime(entry.getLastModifiedTime());
                item.setComment(entry.getComment());
                target.putNextEntry(item);
                if (autosave.containsKey(name)) {
                    target.write(autosave.get(name));
                } else {
                    try (var stream = zip.getInputStream(entry)) {
                        if (writes.containsKey(name)) target.write(edit(stream.readAllBytes(), writes.get(name)));
                        else stream.transferTo(target);
                    }
                }
                target.closeEntry();
            }
            require(seen.containsAll(writes.keySet()), "one or more mapped classes are absent from the Jar");
        }
    }

    private static boolean isSignatureEntry(String name) {
        var path = name.toUpperCase(Locale.ROOT);
        if (!path.startsWith("META-INF/")) return false;
        var base = path.substring("META-INF/".length());
        return !base.contains("/") && (base.startsWith("SIG-") || base.endsWith(".SF")
                || base.endsWith(".RSA") || base.endsWith(".DSA") || base.endsWith(".EC"));
    }

    private static byte[] edit(byte[] input, List<Write> writes) {
        var reader = new ClassReader(input);
        var node = parse(reader);
        require(node.name.equals(writes.get(0).site().owner()), "resolved class identity mismatch");
        var canonical = emit(node, new ClassWriter(0));
        // Inspect the unmodified method once, even for a batch of co-located writes.
        var grouped = new LinkedHashMap<MethodNode, Map<Integer, SharedPredicateGuard.Change>>();
        var edits = new LinkedHashMap<LdcInsnNode, String>();
        for (var write : writes) {
            var method = resolve(node, write);
            var literal = locate(method, write, write.expected());
            grouped.computeIfAbsent(method, ignored -> new LinkedHashMap<>()).put(write.site().ordinal(),
                    new SharedPredicateGuard.Change(write.key(), write.expected(), write.translated()));
            edits.put(literal, write.translated());
        }
        grouped.forEach((method, batch) -> SharedPredicateGuard.check(node.name, method, batch));
        KeyboardNameDisplayPatch.verify(node, edits);
        InstallRequirementDisplayPatch.verify(node, edits);
        ColonyWarningDisplayPatch.derive(node, edits);
        BaseIndustryShortageDisplayPatch.verify(node, edits);
        StoryPointReadDisplayPatch.verify(node, edits);
        edits.forEach((literal, translated) -> literal.cst = translated);
        var output = emit(node, new ClassWriter(reader, 0));
        var observed = parse(new ClassReader(output));
        ColonyWarningDisplayPatch.restore(observed);
        for (var write : writes) locate(resolve(observed, write), write, write.translated()).cst = write.expected();
        require(Arrays.equals(canonical, emit(observed, new ClassWriter(0))), "unexpected class change: " + node.name);
        BytecodeVerifier.verify(output);
        return output;
    }

    private static ClassNode parse(ClassReader reader) {
        var node = new ClassNode();
        reader.accept(node, 0);
        return node;
    }

    private static byte[] emit(ClassNode node, ClassWriter writer) {
        node.accept(writer);
        return writer.toByteArray();
    }

    private static MethodNode resolve(ClassNode node, Write write) {
        var site = write.site();
        var methods = node.methods.stream().filter(m -> m.name.equals(site.method()) && m.desc.equals(site.desc())).toList();
        require(methods.size() == 1, "resolved method missing or ambiguous: " + write.key());
        return methods.get(0);
    }

    private static LdcInsnNode locate(MethodNode method, Write write, String expected) {
        var site = write.site();
        int count = 0;
        for (var op : method.instructions) {
            if (op.getOpcode() < 0 || count++ != site.ordinal()) continue;
            if (op instanceof LdcInsnNode literal && expected.equals(literal.cst)) return literal;
            break;
        }
        throw new IllegalArgumentException("String LDC or expected original drift: " + write.key());
    }

    private static void require(boolean success, String message) {
        if (!success) throw new IllegalArgumentException(message);
    }
}
