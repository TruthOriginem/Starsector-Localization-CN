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

/** RC10-only display ASM for an isolated build. Never distributes to the game. */
public final class DisplayShadowMain {
    private static final String API = "starfarer.api.jar";
    private static final String OBF = "starfarer_obf.jar";

    private DisplayShadowMain() {}

    public static void main(String[] args) throws Exception {
        boolean beforeOrdinary = (args.length == 6 || args.length == 7) && "--before-ordinary".equals(args[5]);
        require(args.length == 5 || beforeOrdinary,
                "usage: stock-dir input-dir api.tiny obf.tiny new-temp-output-dir [--before-ordinary [unidentified-vessel.txt]]");
        var vesselCheck = args.length == 7 ? UnidentifiedVesselDisplayPatch.readSentinel(Path.of(args[6])) : null;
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
        var vessel = obfMap.owner(UnidentifiedVesselDisplayPatch.OWNER);
        var skillHeader = obfMap.owner(SkillTooltipHeaderDisplayPatch.OWNER);
        var picker = obfMap.owner(ModPickerDisplayPatch.OWNER);
        var adminFuel = apiMap.owner(MarketAdminDisplayPatch.FUEL_OWNER);
        var adminCommodity = obfMap.owner(MarketAdminDisplayPatch.COMMODITY_OWNER);
        var adminMarket = obfMap.owner(MarketAdminDisplayPatch.MARKET_OWNER);
        var codex = obfMap.owner(CodexTooltipDisplayPatch.OWNER);
        var bountyProducer = apiMap.owner(BountyMapTargetDisplayPatch.PRODUCER);
        var codexHullmodCaller = obfMap.owner(CodexHullmodTableDisplayPatch.CALLER);
        var codexHullmodTable = obfMap.owner(CodexHullmodTableDisplayPatch.TABLE);
        var stockObf = stock.resolve(OBF);
        var inputObf = input.resolve(OBF);
        var commonHull = obfMap.owner(CommonManufacturerDisplayPatch.HULL);
        var commonWeapon = obfMap.owner(CommonManufacturerDisplayPatch.WEAPON);
        var commonMod = obfMap.owner(CommonManufacturerDisplayPatch.HULLMOD);
        var commonTooltip = obfMap.owner(CommonManufacturerDisplayPatch.TOOLTIP);
        var hullmodReceiver = CodexHullmodTableDisplayPatch.receiverEntry(codexHullmodTable,
                parse(new ClassReader(read(stockObf, codexHullmodTable.entry()))),
                parse(new ClassReader(read(inputObf, codexHullmodTable.entry()))));
        CodexHullmodTableDisplayPatch.checkReceiver(codexHullmodTable, hullmodReceiver,
                parse(new ClassReader(read(stockObf, hullmodReceiver))),
                parse(new ClassReader(read(inputObf, hullmodReceiver))));
        var planetTitle = obfMap.owner(MarketPlanetTitleDisplayPatch.OWNER);
        var planetIntel = obfMap.owner(PlanetIntelTitleDisplayPatch.OWNER);
        var playerXp = obfMap.owner(PlayerXpStoryDisplayPatch.OWNER);
        var personNone = obfMap.owner(PersonNoneDisplayPatch.OWNER);
        var crNoun = obfMap.owner(CombatReadinessNounDisplayPatch.OWNER);
        var shipDetail = obfMap.owner(ShipDetailStatDisplayPatch.OWNER);
        var fighterWing = obfMap.owner(FighterWingPhaseDisplayPatch.OWNER);
        var saveManager = obfMap.owner(AutosaveTitleDisplayPatch.MANAGER);
        var saveWidget = obfMap.owner(AutosaveTitleDisplayPatch.WIDGET);
        inspect(stockObf, inputObf, codexHullmodTable, sites, CodexHullmodTableDisplayPatch::table);
        inspect(stockObf, inputObf, saveManager, sites, AutosaveTitleDisplayPatch::manager);
        inspect(stockObf, inputObf, saveWidget, sites, AutosaveTitleDisplayPatch::widget);
        SkillDisplayPatch.checkStoryConstant(read(input.resolve(API), SkillDisplayPatch.MISC + ".class"));
        var baseIndustry = apiMap.owner(BaseIndustryShortageDisplayPatch.OWNER);
        var monthlyCore = apiMap.owner(MonthlyReportRowDisplayPatch.OWNER);
        var crImpl = apiMap.owner(CombatReadinessNounDisplayPatch.IMPL);
        var breadcrumb = apiMap.owner(BreadcrumbStarDisplayPatch.OWNER);
        var honorifics = apiMap.owner(HonorificDisplayPatch.MISC_OWNER);
        var locatedBounty = apiMap.owner(LocatedStringRegexDisplayPatch.BOUNTY_OWNER);
        var locatedSurvey = apiMap.owner(LocatedStringRegexDisplayPatch.SURVEY_OWNER);
        var stockApi = stock.resolve(API);
        var inputApi = input.resolve(API);
        inspect(stockApi, inputApi, crImpl, sites, CombatReadinessNounDisplayPatch::implementation);
        inspect(stockObf, inputObf, crNoun, sites, CombatReadinessNounDisplayPatch::apply);
        inspect(stockApi, inputApi, apiMap.owner(BaseIndustryShortageDisplayPatch.POPULATION_OWNER), sites,
                BaseIndustryShortageDisplayPatch::population);
        inspect(stockApi, inputApi, bountyProducer, sites, BountyMapTargetDisplayPatch::producer);
        inspect(stockApi, inputApi, api, sites, SkillDisplayPatch::aptitude);
        inspect(stockObf, inputObf, skill, sites, SkillDisplayPatch::panel);
        inspect(stockObf, inputObf, playerXp, sites, PlayerXpStoryDisplayPatch::apply);
        inspect(stockObf, inputObf, picker, sites, ModPickerDisplayPatch::apply);
        var resolution = apiMap.owner(AskoniaResolutionPatch.OWNER);
        var apiEdits = Map.ofEntries(
                Map.entry(resolution.entry(), bake(stockApi, inputApi, resolution, sites, AskoniaResolutionPatch::apply)),
                Map.entry(honorifics.entry(), bake(stockApi, inputApi, honorifics, sites,
                        HonorificDisplayPatch::apply)),
                Map.entry(monthlyCore.entry(), bake(stockApi, inputApi, monthlyCore, sites,
                        MonthlyReportRowDisplayPatch::apply)),
                Map.entry(breadcrumb.entry(), bake(stockApi, inputApi, breadcrumb, sites,
                        BreadcrumbStarDisplayPatch::apply)),
                Map.entry(baseIndustry.entry(), bake(stockApi, inputApi, baseIndustry, sites,
                        (map, before, after) -> {
                            MarketAdminDisplayPatch.producers(map, before, after);
                            BaseIndustryShortageDisplayPatch.apply(map, before, after);
                        })),
                Map.entry(adminFuel.entry(), bake(stockApi, inputApi, adminFuel, sites, MarketAdminDisplayPatch::fuel)),
                Map.entry(locatedBounty.entry(), bake(stockApi, inputApi, locatedBounty, sites,
                        LocatedStringRegexDisplayPatch::personBounty)),
                Map.entry(locatedSurvey.entry(), bake(stockApi, inputApi, locatedSurvey, sites,
                        LocatedStringRegexDisplayPatch::surveyData)));
        var productionRow = obfMap.owner(ShipClassSuffixDisplayPatch.PRODUCTION_OWNER);
        var shipTooltipTitle = obfMap.owner(ShipClassSuffixDisplayPatch.TOOLTIP_OWNER);
        var saveTitleBg = obfMap.owner(BackgroundShipTitleDisplayPatch.SAVE_OWNER);
        var combatTitleBg = obfMap.owner(BackgroundShipTitleDisplayPatch.COMBAT_OWNER);
        var location = obfMap.owner(HyperspaceDisplayPatch.LOCATION);
        var obfEdits = Map.ofEntries(
                Map.entry(commonHull.entry(), bake(stockObf, inputObf, commonHull, sites, CommonManufacturerDisplayPatch::apply)),
                Map.entry(commonWeapon.entry(), bake(stockObf, inputObf, commonWeapon, sites, CommonManufacturerDisplayPatch::apply)),
                Map.entry(commonMod.entry(), bake(stockObf, inputObf, commonMod, sites, CommonManufacturerDisplayPatch::apply)),
                Map.entry(commonTooltip.entry(), bake(stockObf, inputObf, commonTooltip, sites, CommonManufacturerDisplayPatch::apply)),
                Map.entry(codexHullmodCaller.entry(), bake(stockObf, inputObf, codexHullmodCaller, sites, (map, before, after) -> {
                    CodexHullmodTableDisplayPatch.caller(map, before, after);
                    CommonManufacturerDisplayPatch.apply(map, before, after);
                })),
                Map.entry(location.entry(), bake(stockObf, inputObf, location, sites, HyperspaceDisplayPatch::apply)),
                Map.entry(productionRow.entry(), bake(stockObf, inputObf, productionRow, sites,
                        ShipClassSuffixDisplayPatch::applyProductionRow)),
                Map.entry(shipTooltipTitle.entry(), bake(stockObf, inputObf, shipTooltipTitle, sites,
                        ShipClassSuffixDisplayPatch::applyTooltipTitle)),
                Map.entry(saveTitleBg.entry(), bake(stockObf, inputObf, saveTitleBg, sites,
                        BackgroundShipTitleDisplayPatch::applySaveBackground)),
                Map.entry(combatTitleBg.entry(), bake(stockObf, inputObf, combatTitleBg, sites,
                        BackgroundShipTitleDisplayPatch::applyCombatBackground)),
                Map.entry(vessel.entry(), bake(stockObf, inputObf, vessel, sites,
                        vesselCheck == null ? UnidentifiedVesselDisplayPatch::patch
                                : (map, before, after) -> UnidentifiedVesselDisplayPatch.patch(map, before, after, vesselCheck))),
                Map.entry(skillHeader.entry(), bake(stockObf, inputObf, skillHeader, sites,
                        SkillTooltipHeaderDisplayPatch::apply)),
                Map.entry(adminCommodity.entry(), bake(stockObf, inputObf, adminCommodity, sites, (map, before, after) -> {
                    MarketAdminDisplayPatch.commodity(map, before, after);
                    CodexTooltipDisplayPatch.localizeProducer(map, before, after);
                })),
                Map.entry(adminMarket.entry(), bake(stock.resolve(OBF), input.resolve(OBF), adminMarket, sites, MarketAdminDisplayPatch::market)),
                Map.entry(codex.entry(), bake(stock.resolve(OBF), input.resolve(OBF), codex, sites, CodexTooltipDisplayPatch::apply)),
                Map.entry(planetTitle.entry(), bake(stock.resolve(OBF), input.resolve(OBF), planetTitle, sites, MarketPlanetTitleDisplayPatch::apply)),
                Map.entry(planetIntel.entry(), bake(stock.resolve(OBF), input.resolve(OBF), planetIntel, sites, PlanetIntelTitleDisplayPatch::apply)),
                Map.entry(personNone.entry(), bake(stock.resolve(OBF), input.resolve(OBF), personNone, sites, PersonNoneDisplayPatch::apply)),
                Map.entry(shipDetail.entry(), bake(stock.resolve(OBF), input.resolve(OBF), shipDetail, sites, (map, before, after) -> {
                    ShipDetailStatDisplayPatch.apply(map, before, after);
                    ShipDetailPhaseDisplayPatch.apply(map, before, after);
                })),
                Map.entry(fighterWing.entry(), bake(stock.resolve(OBF), input.resolve(OBF), fighterWing, sites,
                        FighterWingPhaseDisplayPatch::apply)));
        var stage = Files.createTempDirectory(parent, "display-");
        try {
            rewrite(input.resolve(API), stage.resolve(API), apiEdits, Map.of());
            rewrite(input.resolve(OBF), stage.resolve(OBF), obfEdits, Map.of());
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
        System.out.println("Display ASM verified: " + apiEdits.size() + " API classes, " + obfEdits.size() + " OBF classes");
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

    // Pin the stock call paths and retain identity evidence without re-emitting these classes.
    private static void inspect(Path stock, Path overlay, ResolvedClass map,
                                List<OrdinarySiteEvidence.Row> sites, Edit check) throws Exception {
        var base = parse(new ClassReader(read(stock, map.entry())));
        var node = parse(new ClassReader(read(overlay, map.entry())));
        require(base.name.equals(map.source()) && node.name.equals(map.source()), "jar class identity mismatch");
        if (sites != null) {
            sites.addAll(OrdinarySiteEvidence.rebind(overlay.getFileName().toString(), map.intermediary(), node, OrdinarySiteEvidence.capture(node)));
        }
        check.apply(map, base, node);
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
                "unexpected RC10 method structure: " + overlay.name + overlay.desc);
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
