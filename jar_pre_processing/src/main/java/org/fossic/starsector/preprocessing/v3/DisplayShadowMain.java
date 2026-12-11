package org.fossic.starsector.preprocessing.v3;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;
import java.util.zip.ZipOutputStream;
import net.fabricmc.mappingio.MappingReader;
import net.fabricmc.mappingio.tree.MemoryMappingTree;
import org.fossic.starsector.preprocessing.BytecodeVerifier;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.Opcodes;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodNode;

/** RC9-only display ASM for an isolated build. Never distributes to the game. */
public final class DisplayShadowMain {
    private static final String API = "starfarer.api.jar";
    private static final String OBF = "starfarer_obf.jar";

    private DisplayShadowMain() {}

    public static void main(String[] args) throws Exception {
        boolean beforeOrdinary = args.length == 6 && "--before-ordinary".equals(args[5]);
        require(args.length == 5 || beforeOrdinary,
                "usage: stock-dir input-dir api.tiny obf.tiny new-temp-output-dir [--before-ordinary]");
        var sites = beforeOrdinary ? new ArrayList<OrdinarySiteEvidence.Row>() : null;
        var stock = Path.of(args[0]).toRealPath();
        var input = Path.of(args[1]).toRealPath();
        var destination = Path.of(args[4]).toAbsolutePath().normalize();
        var parent = destination.getParent().toRealPath();
        var temp = Path.of(System.getProperty("java.io.tmpdir")).toRealPath();
        var output = parent.resolve(destination.getFileName());
        require(parent.startsWith(temp) && !parent.equals(temp), "output parent must be in an isolated TEMP directory");
        require(!Files.exists(output, LinkOption.NOFOLLOW_LINKS), "output already exists: " + output);
        require(!stock.equals(input), "stock and input overlay must be distinct");

        var apiMap = Symbols.load(Path.of(args[2]));
        var obfMap = Symbols.load(Path.of(args[3]));
        var api = apiMap.owner(SkillDisplayPatch.API_OWNER);
        var skill = obfMap.owner(SkillDisplayPatch.OBF_OWNER);
        var skillHeader = obfMap.owner(SkillTooltipHeaderDisplayPatch.OWNER);
        var picker = obfMap.owner(ModPickerDisplayPatch.OWNER);
        var adminProducer = apiMap.owner(MarketAdminDisplayPatch.PRODUCER_OWNER);
        var adminCommodity = obfMap.owner(MarketAdminDisplayPatch.COMMODITY_OWNER);
        var adminMarket = obfMap.owner(MarketAdminDisplayPatch.MARKET_OWNER);
        var codex = obfMap.owner(CodexTooltipDisplayPatch.OWNER);
        var bountyProducer = apiMap.owner(BountyMapTargetDisplayPatch.PRODUCER);
        var bountyPanel = obfMap.owner(BountyMapTargetDisplayPatch.PANEL);
        var bountyMarker = obfMap.owner(BountyMapTargetDisplayPatch.MARKER);
        var bountyLabel = obfMap.owner(BountyMapTargetDisplayPatch.LABEL);
        var codexHullmodCaller = obfMap.owner(CodexHullmodTableDisplayPatch.CALLER);
        var codexHullmodTable = obfMap.owner(CodexHullmodTableDisplayPatch.TABLE);
        var stockObf = stock.resolve(OBF);
        var inputObf = input.resolve(OBF);
        BountyMapTargetDisplayPatch.checkPanel(bountyPanel,
                parse(new ClassReader(read(stockObf, bountyPanel.entry()))),
                parse(new ClassReader(read(inputObf, bountyPanel.entry()))), bountyMarker);
        var hullmodCommonRow = obfMap.owner(HullmodCommonDisplayPatch.OWNER);
        var hullmodCommonLoader = obfMap.owner(HullmodCommonDisplayPatch.LOADER);
        HullmodCommonDisplayPatch.checkPicker(hullmodCommonRow,
                parse(new ClassReader(read(stockObf, picker.entry()))),
                parse(new ClassReader(read(inputObf, picker.entry()))));
        HullmodCommonDisplayPatch.checkDefaults(hullmodCommonLoader,
                parse(new ClassReader(read(stockObf, hullmodCommonLoader.entry()))),
                parse(new ClassReader(read(inputObf, hullmodCommonLoader.entry()))));
        HullmodCommonDisplayPatch.checkCodexPredicate(codexHullmodCaller,
                parse(new ClassReader(read(stockObf, codexHullmodCaller.entry()))),
                parse(new ClassReader(read(inputObf, codexHullmodCaller.entry()))));
        var hullmodReceiver = CodexHullmodTableDisplayPatch.receiverEntry(codexHullmodTable,
                parse(new ClassReader(read(stockObf, codexHullmodTable.entry()))),
                parse(new ClassReader(read(inputObf, codexHullmodTable.entry()))));
        CodexHullmodTableDisplayPatch.checkReceiver(codexHullmodTable, hullmodReceiver,
                parse(new ClassReader(read(stockObf, hullmodReceiver))),
                parse(new ClassReader(read(inputObf, hullmodReceiver))));
        var planetTitle = obfMap.owner(MarketPlanetTitleDisplayPatch.OWNER);
        var planetIntel = obfMap.owner(PlanetIntelTitleDisplayPatch.OWNER);
        var playerXp = obfMap.owner(PlayerXpStoryDisplayPatch.OWNER);
        var codexProducer = obfMap.owner(CodexTooltipDisplayPatch.PRODUCER_OWNER);
        var personNone = obfMap.owner(PersonNoneDisplayPatch.OWNER);
        var crNoun = obfMap.owner(CombatReadinessNounDisplayPatch.OWNER);
        var shipDetail = obfMap.owner(ShipDetailStatDisplayPatch.OWNER);
        var fighterWing = obfMap.owner(FighterWingPhaseDisplayPatch.OWNER);
        var saveManager = obfMap.owner(AutosaveTitleDisplayPatch.MANAGER);
        var saveWidget = obfMap.owner(AutosaveTitleDisplayPatch.WIDGET);
        var colony = obfMap.owner(ColonyWarningDisplayPatch.OWNER);
        var colonyTooltip = obfMap.owner(ColonyWarningDisplayPatch.TOOLTIP);
        var colonyLabel = obfMap.owner(ColonyWarningDisplayPatch.LABEL);
        var colonyRenderer = obfMap.owner(ColonyWarningDisplayPatch.RENDERER);
        ColonyWarningDisplayPatch.checkDependencies(colony,
                parse(new ClassReader(read(input.resolve(OBF), colonyTooltip.entry()))),
                parse(new ClassReader(read(input.resolve(OBF), colonyLabel.entry()))),
                parse(new ClassReader(read(stock.resolve("fs.common_obf.jar"), colonyRenderer.entry()))));
        CodexTooltipDisplayPatch.checkProducer(codexProducer,
                parse(new ClassReader(read(stock.resolve(OBF), codexProducer.entry()))),
                parse(new ClassReader(read(input.resolve(OBF), codexProducer.entry()))));
        MarketAdminDisplayPatch.checkProducers(adminProducer,
                parse(new ClassReader(read(stock.resolve(API), adminProducer.entry()))),
                parse(new ClassReader(read(input.resolve(API), adminProducer.entry()))));
        var fuelEntry = MarketAdminDisplayPatch.FUEL + ".class";
        MarketAdminDisplayPatch.checkFuel(
                parse(new ClassReader(read(stock.resolve(API), fuelEntry))),
                parse(new ClassReader(read(input.resolve(API), fuelEntry))));
        SkillDisplayPatch.checkStoryConstant(read(input.resolve(API), SkillDisplayPatch.MISC + ".class"));
        var baseIndustry = apiMap.owner(BaseIndustryShortageDisplayPatch.OWNER);
        var installReq = apiMap.owner(InstallRequirementDisplayPatch.OWNER);
        var installReqUi = InstallRequirementDisplayPatch.preflight(obfMap,
                parse(new ClassReader(read(inputObf, colonyTooltip.entry()))),
                parse(new ClassReader(read(inputObf, colonyLabel.entry()))),
                parse(new ClassReader(read(stock.resolve("fs.common_obf.jar"), colonyRenderer.entry()))),
                parse(new ClassReader(read(input.resolve(API), InstallRequirementDisplayPatch.REPO + ".class"))),
                parse(new ClassReader(read(inputObf, InstallRequirementDisplayPatch.UI_ELEMENT_PRODUCER + ".class"))),
                parse(new ClassReader(read(inputObf, InstallRequirementDisplayPatch.CARGO_PRODUCER + ".class"))),
                parse(new ClassReader(read(inputObf, InstallRequirementDisplayPatch.PLANET_SEARCH_PRODUCER + ".class"))));
        var monthlyRow = obfMap.owner(MonthlyReportRowDisplayPatch.OWNER);
        var monthlyPanel = obfMap.owner(MonthlyReportRowDisplayPatch.PANEL);
        var monthlyLabel = obfMap.owner(MonthlyReportRowDisplayPatch.LABEL);
        for (var layer : List.of(stock, input)) {
            var monthlyObf = layer.resolve(OBF);
            var monthlyApi = layer.resolve(API);
            MonthlyReportRowDisplayPatch.preflight(monthlyRow,
                    parse(new ClassReader(read(monthlyObf, monthlyPanel.entry()))),
                    parse(new ClassReader(read(monthlyObf, monthlyLabel.entry()))),
                    parse(new ClassReader(read(monthlyApi, MonthlyReportRowDisplayPatch.REPORT + ".class"))),
                    parse(new ClassReader(read(monthlyApi, MonthlyReportRowDisplayPatch.NODE + ".class"))));
            MonthlyReportRowDisplayPatch.checkCrewProducer(
                    parse(new ClassReader(read(monthlyApi, MonthlyReportRowDisplayPatch.CORE_SCRIPT + ".class"))));
        }
        var apiEdits = Map.of(
                api.entry(), bake(stock.resolve(API), input.resolve(API), api, sites,
                        beforeOrdinary ? SkillDisplayPatch::aptitudeBeforeOrdinary : SkillDisplayPatch::aptitude),
                bountyProducer.entry(), bake(stock.resolve(API), input.resolve(API), bountyProducer, sites,
                        (map, before, after) -> BountyMapTargetDisplayPatch.producer(map, before, after, bountyPanel, bountyMarker)),
                installReq.entry(), bake(stock.resolve(API), input.resolve(API), installReq, sites,
                        (map, before, after) -> InstallRequirementDisplayPatch.apply(map, before, after, installReqUi)),
                baseIndustry.entry(), bake(stock.resolve(API), input.resolve(API), baseIndustry, sites,
                        BaseIndustryShortageDisplayPatch::apply));
        var obfEdits = Map.ofEntries(
                Map.entry(playerXp.entry(), bake(stockObf, inputObf, playerXp, sites, PlayerXpStoryDisplayPatch::apply)),
                Map.entry(monthlyRow.entry(), bake(stockObf, inputObf, monthlyRow, sites,
                        MonthlyReportRowDisplayPatch::apply)),
                Map.entry(bountyMarker.entry(), bake(stockObf, inputObf, bountyMarker, sites,
                        (map, before, after) -> BountyMapTargetDisplayPatch.marker(map, before, after, bountyPanel, bountyLabel))),
                Map.entry(hullmodCommonRow.entry(), bake(stockObf, inputObf, hullmodCommonRow, sites,
                        HullmodCommonDisplayPatch::apply)),
                Map.entry(codexHullmodCaller.entry(), bake(stockObf, inputObf, codexHullmodCaller, sites,
                        CodexHullmodTableDisplayPatch::caller)),
                Map.entry(codexHullmodTable.entry(), bake(stockObf, inputObf, codexHullmodTable, sites,
                        CodexHullmodTableDisplayPatch::table)),
                Map.entry(skill.entry(), bake(stock.resolve(OBF), input.resolve(OBF), skill, sites, SkillDisplayPatch::panel)),
                Map.entry(skillHeader.entry(), bake(stockObf, inputObf, skillHeader, sites,
                        SkillTooltipHeaderDisplayPatch::apply)),
                Map.entry(picker.entry(), bake(stock.resolve(OBF), input.resolve(OBF), picker, sites, ModPickerDisplayPatch::apply)),
                Map.entry(adminCommodity.entry(), bake(stock.resolve(OBF), input.resolve(OBF), adminCommodity, sites, MarketAdminDisplayPatch::commodity)),
                Map.entry(adminMarket.entry(), bake(stock.resolve(OBF), input.resolve(OBF), adminMarket, sites, MarketAdminDisplayPatch::market)),
                Map.entry(codex.entry(), bake(stock.resolve(OBF), input.resolve(OBF), codex, sites, CodexTooltipDisplayPatch::apply)),
                Map.entry(planetTitle.entry(), bake(stock.resolve(OBF), input.resolve(OBF), planetTitle, sites, MarketPlanetTitleDisplayPatch::apply)),
                Map.entry(planetIntel.entry(), bake(stock.resolve(OBF), input.resolve(OBF), planetIntel, sites, PlanetIntelTitleDisplayPatch::apply)),
                Map.entry(colony.entry(), bake(stock.resolve(OBF), input.resolve(OBF), colony, sites, ColonyWarningDisplayPatch::apply)),
                Map.entry(personNone.entry(), bake(stock.resolve(OBF), input.resolve(OBF), personNone, sites, PersonNoneDisplayPatch::apply)),
                Map.entry(crNoun.entry(), bake(stock.resolve(OBF), input.resolve(OBF), crNoun, sites, CombatReadinessNounDisplayPatch::apply)),
                Map.entry(shipDetail.entry(), bake(stock.resolve(OBF), input.resolve(OBF), shipDetail, sites, (map, before, after) -> {
                    ShipDetailStatDisplayPatch.apply(map, before, after);
                    ShipDetailPhaseDisplayPatch.apply(map, before, after);
                })),
                Map.entry(fighterWing.entry(), bake(stock.resolve(OBF), input.resolve(OBF), fighterWing, sites,
                        FighterWingPhaseDisplayPatch::apply)),
                Map.entry(saveManager.entry(), bake(stock.resolve(OBF), input.resolve(OBF), saveManager, sites,
                        AutosaveTitleDisplayPatch::manager)),
                Map.entry(saveWidget.entry(), bake(stock.resolve(OBF), input.resolve(OBF), saveWidget, sites,
                        AutosaveTitleDisplayPatch::widget)));
        var stage = Files.createTempDirectory(parent, "display-");
        try {
            rewrite(input.resolve(API), stage.resolve(API), apiEdits, Map.of());
            rewrite(input.resolve(OBF), stage.resolve(OBF), obfEdits, Map.of(
                    BountyMapTargetDisplayPatch.carrierEntry(bountyMarker), BountyMapTargetDisplayPatch.carrierBytes(bountyMarker)));
            if (sites != null) OrdinarySiteEvidence.write(stage.resolve("ordinary-site-delta.tsv"), sites);
            Files.move(stage, output); // No replacement; publish only after both staged archives are complete.
        } finally {
            if (Files.exists(stage)) {
                Files.deleteIfExists(stage.resolve(API));
                Files.deleteIfExists(stage.resolve(OBF));
                Files.deleteIfExists(stage.resolve("ordinary-site-delta.tsv"));
                Files.deleteIfExists(stage);
            }
        }
        System.out.println("Display ASM verified: " + api.entry() + ", " + skill.entry() + ", " + picker.entry()
                + ", " + adminCommodity.entry() + ", " + adminMarket.entry() + ", " + codex.entry() + ", " + planetTitle.entry()
                + ", " + colony.entry() + ", " + personNone.entry() + ", " + crNoun.entry() + ", " + shipDetail.entry()
                + ", " + fighterWing.entry() + ", " + saveManager.entry() + ", " + saveWidget.entry()
                + ", " + codexHullmodCaller.entry() + ", " + codexHullmodTable.entry() + ", " + hullmodCommonRow.entry()
                + ", " + bountyProducer.entry() + ", " + bountyMarker.entry() + ", " + BountyMapTargetDisplayPatch.carrierEntry(bountyMarker)
                + ", " + installReq.entry() + ", " + baseIndustry.entry() + ", " + monthlyRow.entry() + ", " + skillHeader.entry());
    }

    @FunctionalInterface
    interface Edit {
        void apply(ResolvedClass map, ClassNode before, ClassNode after) throws Exception;
    }

    record Symbols(MemoryMappingTree tree, int mid) {
        static Symbols load(Path path) throws IOException {
            var tree = new MemoryMappingTree();
            MappingReader.read(path, tree);
            require("obf".equals(tree.getSrcNamespace()) && List.of("intermediary").equals(tree.getDstNamespaces()),
                    "unexpected Tiny namespaces: " + path);
            return new Symbols(tree, tree.getNamespaceId("intermediary"));
        }

        ResolvedClass owner(String name) {
            var owner = tree.getClass(name, mid);
            require(owner != null, "missing intermediary class: " + name);
            return new ResolvedClass(tree, mid, name, owner.getSrcName());
        }
    }

    record ResolvedClass(MemoryMappingTree tree, int mid, String intermediary, String source) {
        String entry() { return source + ".class"; }

        MethodNode method(ClassNode node, String name, String descriptor) {
            var owner = tree.getClass(intermediary, mid);
            var member = owner.getMethod(name, descriptor, mid);
            require(member != null && member.getSrcDesc() != null,
                    "missing intermediary method: " + intermediary + "#" + name + descriptor);
            var methods = node.methods.stream().filter(m -> m.name.equals(member.getSrcName())
                    && m.desc.equals(member.getSrcDesc())).toList();
            require(methods.size() == 1, "resolved method missing or ambiguous: " + name + descriptor);
            return methods.get(0);
        }
    }

    private static byte[] bake(Path stock, Path overlay, ResolvedClass map,
                               List<OrdinarySiteEvidence.Row> sites, Edit edit) throws Exception {
        var base = parse(new ClassReader(read(stock, map.entry())));
        var reader = new ClassReader(read(overlay, map.entry()));
        var node = parse(reader);
        require(base.name.equals(map.source()) && node.name.equals(map.source()), "jar class identity mismatch");
        var snapshot = sites == null ? null : OrdinarySiteEvidence.capture(node);
        edit.apply(map, base, node);
        if (sites != null) {
            sites.addAll(OrdinarySiteEvidence.rebind(overlay.getFileName().toString(), map.intermediary(), node, snapshot));
        }
        var writer = new ClassWriter(reader, 0);
        node.accept(writer);
        var bytes = writer.toByteArray();
        BytecodeVerifier.verify(bytes);
        return bytes;
    }

    static void require(boolean ok, String message) {
        if (!ok) throw new IllegalArgumentException(message);
    }

    static List<AbstractInsnNode> ops(MethodNode method) {
        return Arrays.stream(method.instructions.toArray()).filter(n -> n.getOpcode() >= 0).toList();
    }

    static void requireStockShape(MethodNode stock, MethodNode overlay, int count) {
        require(ops(stock).size() == count && Arrays.equals(shape(stock), shape(overlay)),
                "unexpected RC9 method structure: " + overlay.name + overlay.desc);
    }

    // Only ordinary string LDC values may differ from the stock method. This also compares branches,
    // labels, frames, other constants and invocation operands. The patch checks its own LDC values separately.
    private static byte[] shape(MethodNode source) {
        var writer = new ClassWriter(0);
        writer.visit(Opcodes.V17, Opcodes.ACC_PUBLIC, "MethodShape", null, "java/lang/Object", null);
        var copy = new MethodNode(source.access, source.name, source.desc, source.signature,
                source.exceptions.toArray(String[]::new));
        source.accept(copy);
        for (var insn : copy.instructions) {
            if (insn instanceof LdcInsnNode literal && literal.cst instanceof String) literal.cst = "";
        }
        copy.accept(writer);
        return writer.toByteArray();
    }

    static ClassNode parse(ClassReader reader) {
        var node = new ClassNode();
        reader.accept(node, 0);
        return node;
    }

    private static byte[] read(Path jar, String entry) throws IOException {
        try (var zip = new ZipFile(jar.toFile())) {
            var item = zip.getEntry(entry);
            require(item != null, "missing " + entry + " in " + jar);
            try (var in = zip.getInputStream(item)) { return in.readAllBytes(); }
        }
    }

    static void rewrite(Path input, Path output, Map<String, byte[]> edits,
                        Map<String, byte[]> additions) throws IOException {
        try (var zip = new ZipFile(input.toFile()); var out = new ZipOutputStream(Files.newOutputStream(output))) {
            out.setComment(zip.getComment());
            var names = new HashSet<String>();
            for (var it = zip.entries(); it.hasMoreElements();) {
                var old = it.nextElement();
                var name = old.getName();
                require(names.add(name), "duplicate archive entry: " + name);
                require(!additions.containsKey(name), "new entry already exists: " + name);
                var item = new ZipEntry(name);
                if (old.getLastModifiedTime() != null) item.setLastModifiedTime(old.getLastModifiedTime());
                item.setComment(old.getComment());
                out.putNextEntry(item);
                if (edits.containsKey(name)) {
                    out.write(edits.get(name));
                } else {
                    try (var in = zip.getInputStream(old)) { in.transferTo(out); }
                }
                out.closeEntry();
            }
            require(names.containsAll(edits.keySet()), "edited entry missing: " + input);
            for (var extra : additions.entrySet().stream().sorted(Map.Entry.comparingByKey()).toList()) {
                var item = new ZipEntry(extra.getKey());
                item.setTimeLocal(LocalDateTime.of(2000, 1, 1, 0, 0));
                out.putNextEntry(item);
                out.write(extra.getValue());
                out.closeEntry();
            }
        }
    }
}
