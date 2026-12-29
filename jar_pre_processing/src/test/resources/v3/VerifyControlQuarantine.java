import java.io.IOException;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import java.util.zip.ZipFile;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.Opcodes;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;

/** Checks the RC9 control quarantine against stock and the affected formal build.
 * Ordinals count only instructions with an opcode, starting at zero.
 * Usage: VerifyControlQuarantine stock-core formal/reviewed candidate/reviewed
 */
public final class VerifyControlQuarantine {
    private static final String API = "com/fs/starfarer/api/impl/campaign/FleetInteractionDialogPluginImpl";
    private static final String OBF = "com/fs/starfarer/campaign/ui/marketinfo/o0Oo";
    private static final String MARKET = "com/fs/starfarer/campaign/ui/marketinfo/privatesuper";
    private static final String VOID = "()V";
    private static final String GENERATOR = "ØÒ0000";
    private static final String MISSION_DESC = "(Lcom/fs/starfarer/api/campaign/events/CampaignEventPlugin;)V";

    private record Site(String key, String method, String desc, int ordinal, String stock, String formal) {}

    private static final List<Site> API_SITES = List.of(
        new Site("000575", "getApproximate", "(F)Ljava/lang/String;", 7, "no", "0"),
        new Site("000625", "setActiveMission", MISSION_DESC, 5, "mission", "任务"),
        new Site("000626", "setActiveMission", MISSION_DESC, 17, "mission", "任务"),
        new Site("000627", "setActiveMission", MISSION_DESC, 25, "mission", "任务")
    );
    private static final List<Site> OBF_SITES = List.of(
        new Site("002045", "createUI", VOID, 242, "Use \"a\"", "对，你不想"),
        new Site("002046", "createUI", VOID, 247, "Use \"an\"", "不，你不想"),
        new Site("002047", "createUI", VOID, 252, "Use \"the\"", "对，你不想"),
        new Site("002048", "createUI", VOID, 257, "No \"the\"", "不，你不想"),
        new Site("002049", "createUI", VOID, 262, "Use \"is\"", "对，你不想"),
        new Site("002050", "createUI", VOID, 267, "Use \"are\"", "不，你不想"),
        new Site("002051", "createUI", VOID, 307, "a", ""),
        new Site("002052", "createUI", VOID, 329, "the", ""),
        new Site("002053", "createUI", VOID, 351, "is", ""),
        new Site("002066", GENERATOR, "()Ljava/lang/String;", 16, "the ", ""),
        new Site("002067", "int.new", VOID, 13, "the ", ""),
        new Site("002068", "int.new", VOID, 19, "is", ""),
        new Site("002069", "int.new", VOID, 25, "are", ""),
        new Site("002070", "int.new", VOID, 27, "an", ""),
        new Site("002071", "int.new", VOID, 33, "a", ""),
        new Site("002072", "return.new", VOID, 0, "is", ""),
        new Site("002073", "return.new", VOID, 6, "are", ""),
        new Site("002074", "return.new", VOID, 8, "the", ""),
        new Site("002075", "return.new", VOID, 16, "a", ""),
        new Site("002076", "return.new", VOID, 22, "an", ""),
        new Site("002077", "return.new", VOID, 29, "Intrepid", "Intrepid，这艘隶属于"),
        new Site("002078", "return.new", VOID, 52, "The ", "根据 "),
        new Site("002079", "return.new", VOID, 56, ", ", "，"),
        new Site("002080", "return.new", VOID, 64, " courier ship, reports that after heavy fighting, ", " 的护卫舰带来的报告，在经过一场激烈战斗后，"),
        new Site("002081", "return.new", VOID, 93, " now in control of the Corvus star system.", " 已经获得了 Corvus 星系的控制权。")
    );
    private static final List<Site> MARKET_SITES = List.of(
        new Site("001951", "ÔÓ0000", "()Ljava/lang/String;", 16, "the ", "这 ")
    );
    private static final List<Site> MARKET_UNCHANGED = List.of(
        new Site("001949", "dismiss", "(I)V", 47, "Gravity Well", "重力井"),
        new Site("001950", "dismiss", "(I)V", 58, " Gravity Well", " 重力井")
    );

    private static ClassNode read(Path dir, String jar, String owner) throws IOException {
        try (var zip = new ZipFile(dir.resolve(jar).toFile())) {
            var entry = zip.getEntry(owner + ".class");
            if (entry == null) throw new IOException("Missing " + owner + " in " + zip.getName());
            try (var in = zip.getInputStream(entry)) {
                var node = new ClassNode();
                new ClassReader(in).accept(node, 0);
                if (!owner.equals(node.name)) throw new IOException("Unexpected class " + node.name);
                return node;
            }
        }
    }

    private static List<AbstractInsnNode> ops(ClassNode cls, String name, String desc) {
        List<MethodNode> methods = cls.methods.stream().filter(m -> m.name.equals(name) && m.desc.equals(desc)).toList();
        if (methods.size() != 1) throw new IllegalStateException(cls.name + "#" + name + desc + ": expected one method");
        return Arrays.stream(methods.get(0).instructions.toArray()).filter(n -> n.getOpcode() >= 0).toList();
    }

    private static LdcInsnNode literal(ClassNode cls, Site s, String expected, String role) {
        var code = ops(cls, s.method, s.desc);
        if (s.ordinal >= code.size() || !(code.get(s.ordinal) instanceof LdcInsnNode ldc)
                || !expected.equals(ldc.cst)) {
            throw new IllegalStateException(role + " " + cls.name + "#" + s.key + " " + s.method + s.desc
                    + " @" + s.ordinal + ": unexpected literal, expected " + printable(expected));
        }
        return ldc;
    }

    private static String printable(String text) {
        return '"' + text.replace("\n", "\\n") + '"';
    }

    private static void call(ClassNode cls, String method, String desc, int ordinal, int opcode,
                             String owner, String name, String signature) {
        var code = ops(cls, method, desc);
        if (ordinal >= code.size() || !(code.get(ordinal) instanceof MethodInsnNode m)
                || m.getOpcode() != opcode || !m.owner.equals(owner) || !m.name.equals(name)
                || !m.desc.equals(signature)) {
            throw new IllegalStateException(cls.name + "#" + method + desc + " @" + ordinal + ": unexpected consumer");
        }
    }

    private static void controls(ClassNode api, ClassNode obf, ClassNode market) {
        String map = "java/util/Map";
        for (int at : new int[]{6, 26})
            call(api, "setActiveMission", MISSION_DESC, at, Opcodes.INVOKEINTERFACE, map, "remove", "(Ljava/lang/Object;)Ljava/lang/Object;");
        call(api, "setActiveMission", MISSION_DESC, 19, Opcodes.INVOKEINTERFACE, map, "put", "(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;");
        for (int at : new int[]{243, 248, 253, 258, 263, 268})
            call(obf, "createUI", VOID, at, Opcodes.INVOKEVIRTUAL, OBF, "Ò00000", "(Ljava/lang/String;)Lcom/fs/starfarer/ui/classnew;");
        call(obf, "createUI", VOID, 308, Opcodes.INVOKEVIRTUAL, "java/lang/String", "equals", "(Ljava/lang/Object;)Z");
        for (int at : new int[]{330, 352})
            call(obf, "createUI", VOID, at, Opcodes.INVOKEVIRTUAL, "java/lang/String", "startsWith", "(Ljava/lang/String;)Z");
        call(obf, GENERATOR, "()Ljava/lang/String;", 17, Opcodes.INVOKEVIRTUAL, "java/lang/String", "startsWith", "(Ljava/lang/String;)Z");
        String faction = "com/fs/starfarer/campaign/Faction";
        call(obf, "int.new", VOID, 43, Opcodes.INVOKEVIRTUAL, faction, "setDisplayIsOrAreOverride", "(Ljava/lang/String;)V");
        call(obf, "int.new", VOID, 47, Opcodes.INVOKEVIRTUAL, faction, "setPersonNamePrefixAOrAnOverride", "(Ljava/lang/String;)V");
        call(obf, "int.new", VOID, 55, Opcodes.INVOKEVIRTUAL, faction, "setDisplayNameWithArticleOverride", "(Ljava/lang/String;)V");
        call(market, "ÔÓ0000", "()Ljava/lang/String;", 17, Opcodes.INVOKEVIRTUAL, "java/lang/String", "startsWith", "(Ljava/lang/String;)Z");
        call(market, "dismiss", "(I)V", 48, Opcodes.INVOKEVIRTUAL, "java/lang/String", "endsWith", "(Ljava/lang/String;)Z");
    }

    private static byte[] normalized(ClassNode cls) {
        var writer = new ClassWriter(0);
        cls.accept(writer);
        return writer.toByteArray();
    }

    private static void compare(ClassNode stock, ClassNode formal, ClassNode candidate, List<Site> sites) {
        for (var site : sites) {
            literal(stock, site, site.stock, "stock");
            var base = literal(formal, site, site.formal, "formal");
            literal(candidate, site, site.stock, "candidate");
            if (site.stock.equals(site.formal)) throw new IllegalStateException("Not a correction: " + site.key);
            base.cst = site.stock;
        }
        if (!Arrays.equals(normalized(formal), normalized(candidate)))
            throw new IllegalStateException(formal.name + ": additional structural difference after normalization");
    }

    private static void compareGroup(Path stock, Path formal, Path candidate, String jar, String owner,
                                     Site... sites) throws IOException {
        compare(read(stock, jar, owner), read(formal, jar, owner), read(candidate, jar, owner), List.of(sites));
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 3) throw new IllegalArgumentException("Expected: stock-core formal/reviewed candidate/reviewed");
        var stock = Path.of(args[0]);
        var formal = Path.of(args[1]);
        var candidate = Path.of(args[2]);
        var apiStock = read(stock, "starfarer.api.jar", API);
        var apiFormal = read(formal, "starfarer.api.jar", API);
        var apiCandidate = read(candidate, "starfarer.api.jar", API);
        var obfStock = read(stock, "starfarer_obf.jar", OBF);
        var obfFormal = read(formal, "starfarer_obf.jar", OBF);
        var obfCandidate = read(candidate, "starfarer_obf.jar", OBF);
        var marketStock = read(stock, "starfarer_obf.jar", MARKET);
        var marketFormal = read(formal, "starfarer_obf.jar", MARKET);
        var marketCandidate = read(candidate, "starfarer_obf.jar", MARKET);
        controls(apiStock, obfStock, marketStock);
        controls(apiFormal, obfFormal, marketFormal);
        controls(apiCandidate, obfCandidate, marketCandidate);
        for (var site : MARKET_UNCHANGED) {
            literal(marketStock, site, site.stock, "stock");
            literal(marketFormal, site, site.formal, "formal");
            literal(marketCandidate, site, site.formal, "candidate");
        }
        compareGroup(stock, formal, candidate, "starfarer.api.jar", "com/fs/starfarer/api/impl/campaign/fleets/PersonalFleetHoracioCaden",
            new Site("001853", "spawnFleet", "()Lcom/fs/starfarer/api/campaign/CampaignFleetAPI;", 41, "Lion's Guard Grand Armada", "狮心卫队大无敌舰队"));
        compareGroup(stock, formal, candidate, "starfarer.api.jar", "com/fs/starfarer/api/impl/campaign/fleets/PersonalFleetOxanaHyder",
            new Site("001854", "spawnFleet", "()Lcom/fs/starfarer/api/campaign/CampaignFleetAPI;", 43, "Askonia System Defense Armada", "Askonia 星系防御无敌舰队"));
        compareGroup(stock, formal, candidate, "starfarer_obf.jar", "com/fs/starfarer/campaign/ui/trade/o0OO",
            new Site("002169", "updateTransactionWidgetItems", "(Lcom/fs/starfarer/campaign/ui/J;)V", 217, "sell:", "出售："),
            new Site("002170", "updateTransactionWidgetItems", "(Lcom/fs/starfarer/campaign/ui/J;)V", 275, "buy:", "购买："),
            new Site("002171", "updateTransactionWidgetItems", "(Lcom/fs/starfarer/campaign/ui/J;)V", 577, "buy:", "购买："),
            new Site("002172", "updateTransactionWidgetItems", "(Lcom/fs/starfarer/campaign/ui/J;)V", 818, "sell:", "出售："));
        compareGroup(stock, formal, candidate, "starfarer.api.jar", "com/fs/starfarer/api/impl/campaign/abilities/GenerateSlipsurgeAbility",
            new Site("001018", "getStrengthForStellarObject", "(Lcom/fs/starfarer/api/campaign/SectorEntityToken;)F", 34, "neutron", "中子星"),
            new Site("001019", "getStrengthForStellarObject", "(Lcom/fs/starfarer/api/campaign/SectorEntityToken;)F", 44, "dwarf", "矮星"),
            new Site("001020", "getStrengthForStellarObject", "(Lcom/fs/starfarer/api/campaign/SectorEntityToken;)F", 51, "supergiant", "超巨星"),
            new Site("001021", "getStrengthForStellarObject", "(Lcom/fs/starfarer/api/campaign/SectorEntityToken;)F", 58, "giant", "巨行星"),
            new Site("001022", "getStrengthForStellarObject", "(Lcom/fs/starfarer/api/campaign/SectorEntityToken;)F", 65, " hole", "洞"),
            new Site("001023", "getStrengthForStellarObject", "(Lcom/fs/starfarer/api/campaign/SectorEntityToken;)F", 72, "brown", "褐"));
        compareGroup(stock, formal, candidate, "starfarer.api.jar", "com/fs/starfarer/api/impl/campaign/rulecmd/salvage/special/BreadcrumbSpecial",
            new Site("005855", "getStarColorName", "(Lcom/fs/starfarer/api/campaign/PlanetAPI;)Ljava/lang/String;", 6, " dwarf", " 矮星"),
            new Site("005856", "getStarColorName", "(Lcom/fs/starfarer/api/campaign/PlanetAPI;)Ljava/lang/String;", 10, " dwarf", " 矮星"),
            new Site("005857", "getStarColorName", "(Lcom/fs/starfarer/api/campaign/PlanetAPI;)Ljava/lang/String;", 16, " star", " 恒星"),
            new Site("005858", "getStarColorName", "(Lcom/fs/starfarer/api/campaign/PlanetAPI;)Ljava/lang/String;", 20, " star", " 恒星"),
            new Site("005859", "getStarColorName", "(Lcom/fs/starfarer/api/campaign/PlanetAPI;)Ljava/lang/String;", 26, " giant", " 巨星"),
            new Site("005860", "getStarColorName", "(Lcom/fs/starfarer/api/campaign/PlanetAPI;)Ljava/lang/String;", 30, " giant", " 巨星"),
            new Site("005861", "getStarColorName", "(Lcom/fs/starfarer/api/campaign/PlanetAPI;)Ljava/lang/String;", 36, " supergiant", " 超巨星"),
            new Site("005862", "getStarColorName", "(Lcom/fs/starfarer/api/campaign/PlanetAPI;)Ljava/lang/String;", 40, " supergiant", " 超巨星"),
            new Site("005863", "getStarTypeName", "(Lcom/fs/starfarer/api/campaign/PlanetAPI;)Ljava/lang/String;", 6, " dwarf", " 矮星"),
            new Site("005864", "getStarTypeName", "(Lcom/fs/starfarer/api/campaign/PlanetAPI;)Ljava/lang/String;", 9, "dwarf", "矮星"),
            new Site("005865", "getStarTypeName", "(Lcom/fs/starfarer/api/campaign/PlanetAPI;)Ljava/lang/String;", 12, " star", " 恒星"),
            new Site("005866", "getStarTypeName", "(Lcom/fs/starfarer/api/campaign/PlanetAPI;)Ljava/lang/String;", 18, " giant", " 巨星"),
            new Site("005867", "getStarTypeName", "(Lcom/fs/starfarer/api/campaign/PlanetAPI;)Ljava/lang/String;", 21, "giant", "巨行星"),
            new Site("005868", "getStarTypeName", "(Lcom/fs/starfarer/api/campaign/PlanetAPI;)Ljava/lang/String;", 24, " supergiant", " 超巨星"),
            new Site("005869", "getStarTypeName", "(Lcom/fs/starfarer/api/campaign/PlanetAPI;)Ljava/lang/String;", 27, "supergiant", "超巨星"));
        compare(apiStock, apiFormal, apiCandidate, API_SITES);
        compare(obfStock, obfFormal, obfCandidate, OBF_SITES);
        compare(marketStock, marketFormal, marketCandidate, MARKET_SITES);
        System.out.println("PASS: 27 API + 30 OBF exact corrections; no other normalized class differences");
    }
}
