package org.fossic.starsector.preprocessing.v3;

import java.util.HashMap;
import java.util.Map;

/** Closed RC10 exception list. No owner prefixes, count budgets or release-wide checksums. */
final class Rc10StructureAllowlist {
    private Rc10StructureAllowlist() {}

    record Rule(String row) {
        boolean helper() { return row.startsWith("helper\t"); }
    }

    private static Map<String, Rule> parse(String table) {
        var rules = new HashMap<String, Rule>();
        for (String line : table.lines().toList()) {
            String[] fields = line.split("\t", -1);
            if (fields.length != 7) throw new IllegalArgumentException(line);
            String key = String.join("\t", fields[1], fields[2], fields[3]);
            if (rules.put(key, new Rule(line)) != null) throw new IllegalArgumentException("duplicate RC10 exception: " + key);
        }
        return Map.copyOf(rules);
    }

    // kind, Jar, internal name, method+descriptor, stock and localized instructions/calls/branches,
    // normalized pair fingerprint.
    // Review the call and branch deltas for each exception before changing these rows.
    static final Map<String, Rule> RULES = parse("""
            body	starfarer.api.jar	com/fs/starfarer/api/impl/campaign/intel/events/sd/SDResolution	achillesArrivedAtVolturn()V	105/43/9	104/42/9	830017eb0837d22bce1773357a967c739cd5a1e2bc34ebb61278823686167c7a
            body	starfarer.api.jar	com/fs/starfarer/api/impl/campaign/intel/events/sd/SDResolution	triggerHyderChangesSides()V	158/55/16	162/56/17	b03046ef6bc8c6e661b1bce02e3a4fcc9af500949013e68c2c170c127167d85f
            body	starfarer.api.jar	com/fs/starfarer/api/impl/codex/CodexDataV2$21	matchesTags(Ljava/util/Set;)Z	195/29/35	263/49/35	b05d19bcb73eea54e345ad0d17e3995d193d4c6b25046e716172950428a3f66c
            body	starfarer_obf.jar	com/fs/starfarer/campaign/BaseLocation	getDisplayName()Ljava/lang/String;	3/0/0	13/1/2	1b883569ca88258f5f2ac62738b4be873584ada726482b3dddf52e628a8054ca
            body	starfarer_obf.jar	com/fs/starfarer/campaign/ui/O00O$o	super()V	38/10/2	41/11/2	747fe9de28960de4179a81403797acb37e01e415eddc67c9fe800e23589afb6d
            body	starfarer_obf.jar	com/fs/starfarer/combat/CombatMain	main([Ljava/lang/String;)V	648/228/46	646/228/46	f08dd54ec308c041469c8501888d1ce00d991036d65d69dfcdf0e3bc706a4783
            body	starfarer_obf.jar	com/fs/starfarer/loading/LoadingUtils	super(Ljava/util/List;Ljava/lang/String;ZZ)Lorg/json/JSONArray;	283/71/27	284/71/27	1852213f2a4dca7945f4facde0e8ed9dab2fec9020250ff509c050002f382773
            helper	starfarer_obf.jar	com/fs/starfarer/loading/LoadingUtils	fossic$readCampaignRulesText(Ljava/io/InputStream;Ljava/lang/String;)Ljava/lang/String;	0/0/0	62/13/10	4cc8dba523a5c8979fe6952e5292ba31e85b5d5428d52e611ec7c2ad6300b3b0
            body	starfarer_obf.jar	com/fs/starfarer/ui/impl/return$2	float.int()V	562/130/31	562/130/31	046c28b1f16a0fc38fa91b03a3aae21b4711ff1811e9d716228e779ff639b74d
            body	fs.common_obf.jar	com/fs/graphics/A/Object	o00000([Ljava/awt/Color;)V	7/1/0	12/2/0	c11ae83739d3b2c82e7524489f8cae1e1f5e4fe0dc2ee5347ec22b4c6a66da70
            helper	fs.common_obf.jar	com/fs/graphics/A/Object	fossic$normalizeHighlightColors([Ljava/awt/Color;Ljava/awt/Color;)[Ljava/awt/Color;	0/0/0	53/1/11	b7d3c00c268c9d0c119b3c621a7fe93de81bf38b1fb60d0de2e3c45d6db9ad5a
            body	starfarer_obf.jar	com/fs/starfarer/campaign/comms/v2/EventsPanel	o00000(Lcom/fs/starfarer/campaign/command/M;Z)V	342/73/38	342/73/38	6e8ad49d94cf530dca04945a7615657a03f0de3b9cced5fdc2ad35c97921c8e7
            body	fs.common_obf.jar	com/fs/graphics/A/Object	Ø00000(Ljava/lang/String;)V	60/14/3	100/18/9	ec97bab541f68b2b3e80455a87245a1fbcb5307789d8033318ea32633f669fde
            body	fs.common_obf.jar	com/fs/graphics/A/Object	Ô00000(Ljava/lang/String;)V	60/14/3	100/18/9	a46d5108365a3fceef3bb85a0e668ac8a99c0532cab88d85af94ca6aa2cde6fe
            body	fs.common_obf.jar	com/fs/graphics/A/Object	o00000(Z[Ljava/lang/String;)V	375/17/91	460/21/108	18bb6738f7a04147d83a78c367ca5f395d28b88fea2c5ba198431d6a5a4384f9
            body	fs.common_obf.jar	com/fs/graphics/A/Object	Ô00000(I)Z	37/0/7	56/0/10	2e58763ab73c0b10fff87a44938081023b0a2bd2cbeaf97ee38bf999a25e587a
            helper	fs.common_obf.jar	com/fs/graphics/A/Object	fossic$highlightLineMap(Ljava/lang/String;Ljava/lang/String;)[I	0/0/0	126/18/22	0ccb3e195bb1f99b0f66445ddb48e2de76dfe37765c2ad6592ba778d68af5fb1
            helper	fs.common_obf.jar	com/fs/graphics/A/Object	fossic$highlightBoundary(Ljava/lang/String;IIZ)C	0/0/0	110/16/24	c34ffcf02be3eeb2fd2e8289f43d1b22ea2cc4fa1d98a162b6035b28678ea9f5
            body	starfarer.api.jar	com/fs/starfarer/api/impl/campaign/rulecmd/salvage/special/BreadcrumbSpecial	getLocationDescription(Lcom/fs/starfarer/api/campaign/SectorEntityToken;Z)Ljava/lang/String;	211/75/19	213/75/19	25c5bcecd3929827820002cac8680cee0bafef2a4cb2a36967be506aadee503d
            body	starfarer.api.jar	com/fs/starfarer/api/impl/campaign/rulecmd/salvage/special/BreadcrumbSpecial	getStarTypeName(Lcom/fs/starfarer/api/campaign/PlanetAPI;)Ljava/lang/String;	31/7/4	31/7/4	53c64445f779780377d46483a38bd96fc7aded89fd69ff40211d677117ba2dca
            body	starfarer.api.jar	com/fs/starfarer/api/impl/campaign/rulecmd/salvage/special/BreadcrumbSpecial	getStarColorName(Lcom/fs/starfarer/api/campaign/PlanetAPI;)Ljava/lang/String;	55/15/8	55/15/8	39ab2bc1d4c837b5c061135a1c7a3527e9ba06d70ca7120fcaf40671a9cfebc5
            """);
}
