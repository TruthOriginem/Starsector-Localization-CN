import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.*;
import com.fs.starfarer.api.campaign.listeners.ListenerManagerAPI;
import com.fs.starfarer.api.campaign.rules.*;
import com.fs.starfarer.api.characters.*;
import com.fs.starfarer.api.combat.MutableStat;
import com.fs.starfarer.api.impl.campaign.events.OfficerManagerEvent;
import com.fs.starfarer.api.impl.campaign.rulecmd.*;
import com.fs.starfarer.api.impl.campaign.rulecmd.SetStoryOption.StoryOptionParams;
import com.fs.starfarer.api.util.Misc;
import com.fs.starfarer.api.util.MutableValue;
import com.fs.starfarer.campaign.rules.Memory;
import com.fs.starfarer.campaign.rules.Rules;
import com.fs.util.C;
import java.awt.Color;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Full RC9 native execution probe for the 8 active non-body ome_* keys:
 * 6 pure-display migrations + 2 held keys (stock preserved).
 */
public final class VerifyOmeNonBody8Keys {
    static final String HIRE = "PopulateOptionsHire", PICK = "DialogOptionSelected",
            INTERCEPT = "FireAllIntercept", HIRE_OPT = "HireOptionSet";
    static final Color H_COLOR = new Color(255, 200, 0),
            STORY_COLOR = Color.CYAN,
            POS_COLOR = Color.GREEN,
            NEG_COLOR = Color.RED,
            GRAY_COLOR = Color.GRAY;

    static final List<String> TRACE = new ArrayList<>();
    static final Map<String, Object> DISPLAYS = new LinkedHashMap<>();
    static Method bestMethod;
    static String mode;

    static void check(boolean ok, String msg) {
        if (!ok) throw new AssertionError(msg);
    }

    static void eq(Object actual, Object expected, String msg) {
        if (!Objects.equals(actual, expected)) {
            throw new AssertionError(msg + ": actual=" + actual + " != expected=" + expected);
        }
    }

    static String substitute(String raw) {
        if (raw == null) return null;
        String s = raw
                .replace("$personName", "Kira Vance")
                .replace("$hisOrHer", "her")
                .replace("$heOrShe", "she")
                .replace("$himOrHer", "her")
                .replace("$ome_hiringBonus", "5,000")
                .replace("$ome_salary", "1,000")
                .replace("$mercContractDurStr", "365")
                .replace("$player.creditsStr", "10,000");
        check(!s.contains("$"), "Unmodeled display variable in: " + s);
        return s;
    }

    static final class SeededEvent extends OfficerManagerEvent {
        SeededEvent(PersonAPI person, boolean admin) {
            (admin ? availableAdmins : available)
                    .add(new AvailableOfficer(person, "test", 5000, 1000));
        }
    }

    interface RuleDialogPlugin extends InteractionDialogPlugin, RuleBasedDialog {}

    static final class Scene {
        final String name;
        final boolean merc, admin, limit;
        final Map<String, MemoryAPI> mem = new LinkedHashMap<>();
        final List<String> paras = new ArrayList<>();
        final List<String> optionsOrder = new ArrayList<>();
        final Map<String, String> optionCaptions = new LinkedHashMap<>();
        final List<List<String>> highlightBatches = new ArrayList<>();
        final List<Integer> highlightColorCounts = new ArrayList<>();
        final MutableValue credits;
        int addedOfficers = 0, addedAdmins = 0, storyCalls = 0, updateMemCalls = 0, notifyPersonCalls = 0;
        String storyLogText = null;
        final InteractionDialogAPI dialog;
        final OfficerManagerEvent event;
        final PersonAPI candidate;

        Scene(String name, boolean merc, boolean admin, boolean limit, int adminTier, float startCredits) {
            this.name = name;
            this.merc = merc;
            this.admin = admin;
            this.limit = limit;
            this.credits = new MutableValue(startCredits);
            TRACE.add("scene:" + name);

            for (String s : List.of("local", "entity", "global", "player", "market", "faction", "personFaction", "person", "target", "sourceMarket", "ship")) {
                mem.put(s, new Memory());
            }
            var l = mem.get("local");
            l.set("$id", "candidate", 0);
            l.set("$isMercenary", merc, 0);
            l.set("$ome_isAdmin", admin, 0);
            l.set("$ome_hireable", true, 0);
            l.set("$askedSkills", false, 0);
            l.set("$ome_adminTier", adminTier, 0);
            l.set("$postId", merc ? "mercenary" : admin ? "freelanceAdmin" : "officer_for_hire", 0);
            l.set("$doNotFireOnConvEnd", true, 0);
            l.set("$ome_hiringBonus", "5,000", 0);
            l.set("$ome_salary", "1,000", 0);
            l.set("$mercContractDurStr", "365", 0);
            mem.get("player").set("$creditsStr", "10,000", 0);

            var personality = VerifyAddTextSmall.proxy(PersonalityAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "steady";
                case "getDisplayName" -> "Steady";
                case "getDescription" -> "Steady officer.";
                default -> throw new AssertionError("unmodeled personality " + m);
            });
            var fullName = new FullName("Kira", "Vance", FullName.Gender.FEMALE);
            var candMem = new Memory();
            candMem.set("$isMercenary", merc, 0);
            var candStats = VerifyAddTextSmall.proxy(MutableCharacterStatsAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getLevel" -> 3;
                default -> throw new AssertionError("unmodeled candStats " + m);
            });
            candidate = VerifyAddTextSmall.proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getId" -> "candidate";
                case "getMemoryWithoutUpdate" -> candMem;
                case "getStats" -> candStats;
                case "getPersonalityAPI" -> personality;
                case "getName" -> fullName;
                case "getRank" -> "Officer";
                case "setPostId" -> { TRACE.add("setPostId:" + a[0]); yield null; }
                default -> throw new AssertionError("unmodeled candidate " + m);
            });

            var stat = new MutableStat(1f);
            var cmdStats = VerifyAddTextSmall.proxy(MutableCharacterStatsAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getOfficerNumber", "getAdminNumber" -> stat;
                case "getStoryPoints" -> 2;
                default -> throw new AssertionError("unmodeled cmdStats " + m);
            });
            var commander = VerifyAddTextSmall.proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getStats" -> cmdStats;
                default -> throw new AssertionError("unmodeled commander " + m);
            });
            var hiredMerc = VerifyAddTextSmall.proxy(OfficerDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getPerson" -> {
                    var pm = new Memory(); pm.set("$isMercenary", true, 0);
                    yield VerifyAddTextSmall.proxy(PersonAPI.class, (p2, m2, a2) -> switch (m2.getName()) {
                        case "getMemoryWithoutUpdate" -> pm;
                        default -> throw new AssertionError("unmodeled pm " + m2);
                    });
                }
                case "isActivated" -> true;
                default -> throw new AssertionError("unmodeled officerData " + m);
            });
            var hiredNormal = VerifyAddTextSmall.proxy(OfficerDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getPerson" -> {
                    var pm = new Memory(); pm.set("$isMercenary", false, 0);
                    yield VerifyAddTextSmall.proxy(PersonAPI.class, (p2, m2, a2) -> switch (m2.getName()) {
                        case "getMemoryWithoutUpdate" -> pm;
                        default -> throw new AssertionError("unmodeled pm " + m2);
                    });
                }
                case "isActivated" -> true;
                default -> throw new AssertionError("unmodeled officerData " + m);
            });
            var fleetData = VerifyAddTextSmall.proxy(FleetDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getOfficersCopy" -> limit && !admin ? List.of(hiredMerc, hiredNormal) : List.of(hiredMerc);
                case "addOfficer" -> { addedOfficers++; TRACE.add("addOfficer:" + ((PersonAPI) a[0]).getId()); yield null; }
                default -> throw new AssertionError("unmodeled fleetData " + m);
            });
            var cargo = VerifyAddTextSmall.proxy(CargoAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getCredits" -> credits;
                default -> throw new AssertionError("unmodeled cargo " + m);
            });
            var playerFleet = VerifyAddTextSmall.proxy(CampaignFleetAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getCommander" -> commander;
                case "getFleetData" -> fleetData;
                case "getCargo" -> cargo;
                default -> throw new AssertionError("unmodeled fleet " + m);
            });
            var charData = VerifyAddTextSmall.proxy(CharacterDataAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getAdmins" -> admin && limit ? List.of(candidate) : List.of();
                case "addAdmin" -> { addedAdmins++; TRACE.add("addAdmin:" + ((PersonAPI) a[0]).getId()); yield null; }
                case "getMemoryWithoutUpdate" -> mem.get("player");
                default -> throw new AssertionError("unmodeled charData " + m);
            });
            var lm = VerifyAddTextSmall.proxy(ListenerManagerAPI.class, (p, m, a) -> {
                eq(m.getName(), "addListener", "listener");
                return null;
            });
            var clock = VerifyAddTextSmall.proxy(CampaignClockAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getTimestamp" -> 123456L;
                default -> throw new AssertionError("unmodeled clock " + m);
            });
            var labelProxy = VerifyAddTextSmall.proxy(com.fs.starfarer.api.ui.LabelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "setHighlightColors", "setHighlight" -> null;
                default -> throw new AssertionError("unmodeled label " + m);
            });
            var textPanel = VerifyAddTextSmall.proxy(TextPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "addParagraph", "addPara" -> {
                    paras.add((String) a[0]);
                    TRACE.add("para#" + paras.size());
                    yield labelProxy;
                }
                case "addSkillPanel" -> { TRACE.add("skillPanel:" + a[1]); yield null; }
                case "setFontSmallInsignia", "setFontInsignia" -> null;
                case "setHighlightColorsInLastPara" -> {
                    Color[] cols = (Color[]) a[0];
                    highlightColorCounts.add(cols.length);
                    for (Color c : cols) eq(c, H_COLOR, "highlight color");
                    TRACE.add("hlColors:" + cols.length);
                    yield null;
                }
                case "highlightInLastPara" -> {
                    String[] toks;
                    if (a.length == 2 && a[0] instanceof Color) {
                        toks = (String[]) a[1];
                    } else {
                        toks = (String[]) a[0];
                    }
                    String last = paras.get(paras.size() - 1);
                    List<String> nonEmpty = new ArrayList<>();
                    for (String t : toks) {
                        if (!t.isEmpty()) {
                            check(last.contains(t), "Highlight token '" + t + "' missing in para: " + last);
                            nonEmpty.add(t);
                        }
                    }
                    if (!nonEmpty.isEmpty()) {
                        highlightBatches.add(nonEmpty);
                        String joined = String.join("|", nonEmpty);
                        if (joined.equals("Administrator Kira Vance") || joined.equals("管理员 Kira Vance")) {
                            DISPLAYS.put("addAdminGainText:highlight", joined);
                            TRACE.add("hlTokens:adminGain:Kira Vance");
                        } else {
                            TRACE.add("hlTokens:" + joined);
                        }
                    }
                    yield null;
                }
                default -> throw new AssertionError("unmodeled textPanel " + m);
            });
            var optionPanel = VerifyAddTextSmall.proxy(OptionPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "clearOptions" -> { optionsOrder.clear(); optionCaptions.clear(); TRACE.add("clearOpts"); yield null; }
                case "addOption" -> {
                    String caption = (String) a[0], id = (String) a[1];
                    optionsOrder.add(id);
                    optionCaptions.put(id, caption);
                    TRACE.add("addOpt:" + id);
                    yield null;
                }
                case "setShortcut" -> { TRACE.add("shortcut:" + a[0] + ":" + a[1]); yield null; }
                case "addOptionTooltipAppender", "addOptionConfirmation" -> { TRACE.add(m.getName() + ":" + a[0]); yield null; }
                case "setStoryOptionParams" -> {
                    var params = (StoryOptionParams) a[1];
                    eq(params.optionId, "ome_hireYes", "story optionId");
                    eq(params.numPoints, 1, "story numPoints");
                    eq(params.bonusXPID, "hireMerc", "story bonusXPID");
                    eq(params.soundId, "ui_char_spent_story_point_leadership", "story soundId");
                    storyLogText = params.logText;
                    storyCalls++;
                    TRACE.add("storyParams:" + params.optionId + ":" + params.numPoints + ":" + params.bonusXPID + ":" + params.soundId);
                    yield null;
                }
                default -> throw new AssertionError("unmodeled optionPanel " + m);
            });
            var target = VerifyAddTextSmall.proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
                case "getCustomInteractionDialogImageVisual", "getMarket" -> null;
                case "setActivePerson" -> { eq(a[0], null, "clear activePerson"); TRACE.add("setActivePerson:null"); yield null; }
                default -> throw new AssertionError("unmodeled target " + m);
            });
            var plugin = (RuleDialogPlugin) Proxy.newProxyInstance(
                    RuleDialogPlugin.class.getClassLoader(),
                    new Class<?>[] {RuleDialogPlugin.class},
                    (p, m, a) -> switch (m.getName()) {
                        case "updateMemory" -> { updateMemCalls++; TRACE.add("updateMemory"); yield null; }
                        case "notifyActivePersonChanged" -> { notifyPersonCalls++; TRACE.add("notifyActivePersonChanged"); yield null; }
                        default -> throw new AssertionError("unmodeled plugin " + m);
                    });
            dialog = VerifyAddTextSmall.proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getOptionPanel" -> optionPanel;
                case "getTextPanel" -> textPanel;
                case "getInteractionTarget" -> target;
                case "getPlugin" -> plugin;
                case "setOptionColor" -> { TRACE.add("optColor:" + a[0]); yield null; }
                case "makeStoryOption" -> { TRACE.add("makeStory:" + a[0] + ":" + a[1] + ":" + a[2] + ":" + a[3]); yield null; }
                default -> throw new AssertionError("unmodeled dialog " + m);
            });
            var rules = VerifyAddTextSmall.proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getAllMatching" -> {
                    var hits = Rules.Ò00000((String) a[0], (String) a[1], dialog, mem);
                    TRACE.add("allMatch:" + a[1] + ":" + hits.stream().map(RuleAPI::getId).toList());
                    yield hits;
                }
                case "getBestMatching" -> {
                    var hit = (RuleAPI) bestMethod.invoke(null, a[0], a[1], dialog, mem);
                    TRACE.add("bestMatch:" + a[1] + ":" + (hit == null ? "none" : hit.getId()));
                    yield hit;
                }
                case "performTokenReplacement" -> substitute((String) a[1]);
                default -> throw new AssertionError("unmodeled rules " + m);
            });
            var economy = VerifyAddTextSmall.proxy(com.fs.starfarer.api.campaign.econ.EconomyAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getMarket" -> null;
                default -> throw new AssertionError("unmodeled economy " + m);
            });
            Global.setSector(VerifyAddTextSmall.proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getRules" -> rules;
                case "getPlayerFleet" -> playerFleet;
                case "getListenerManager" -> lm;
                case "getCharacterData" -> charData;
                case "getPlayerStats" -> cmdStats;
                case "getClock" -> clock;
                case "getFaction" -> null;
                case "getEconomy" -> economy;
                default -> throw new AssertionError("unmodeled sector " + m);
            }));

            event = new SeededEvent(candidate, admin);
            l.set("$ome_eventRef", (CallEvent.CallableEvent) (rid, d, params, mm) -> {
                String op = params.get(0).getString(mem);
                boolean res = event.callEvent(rid, d, params, mm);
                TRACE.add("callEvent:" + rid + ":" + op + ":" + res);
                return res;
            }, 0);
        }

        RuleAPI runPick(String optId, String expectedRule) throws Exception {
            mem.get("local").set("$option", optId, 0);
            var hit = (RuleAPI) bestMethod.invoke(null, null, PICK, dialog, mem);
            check(hit != null, "Expected rule for option " + optId);
            eq(hit.getId(), expectedRule, "DialogOptionSelected winner");
            hit.runScript(dialog, mem);
            return hit;
        }
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 6, "mode csv-root manifest trace expected-obf expected-api");
        mode = args[0];
        check(Set.of("stock", "candidate").contains(mode), "mode must be stock or candidate");
        for (var c : List.of(Rules.class, FireAll.class, FireBest.class, OfficerManagerEvent.class, AddText.class, SetTextHighlightColors.class, SetTextHighlights.class, SetStoryOption.class)) {
            var onDisk = Path.of(c.getProtectionDomain().getCodeSource().getLocation().toURI());
            check(Files.isSameFile(onDisk, Path.of(c == Rules.class ? args[4] : args[5])), "Jar provenance " + c);
        }

        VerifyAddTextSmall.bootParser();
        Global.setSettings(VerifyAddTextSmall.proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getBoolean", "isDevMode", "isInGame" -> false;
            case "getCurrentState" -> com.fs.starfarer.api.GameState.CAMPAIGN;
            case "getFloat" -> a[0].equals("officerSalaryMultInPopulatedSystems") ? 0.5f : 1f;
            case "getInt" -> 1;
            case "getBonusXP" -> 0.5f;
            case "getColor" -> switch ((String) a[0]) {
                case "hColor" -> H_COLOR;
                case "storyOptionColor" -> STORY_COLOR;
                case "textFriendColor" -> POS_COLOR;
                case "textEnemyColor" -> NEG_COLOR;
                case "textGrayColor" -> GRAY_COLOR;
                default -> Color.WHITE;
            };
            case "getCodeFor" -> 1;
            default -> throw new AssertionError("unmodeled settings " + m);
        }));
        C.Object().Õ00000(Path.of(args[1]).toRealPath().toString());
        Rules.class.getMethod("o00000", String.class, Class.forName("com.fs.starfarer.loading.ResourceLoaderState"))
                .invoke(null, "data/campaign/rules.csv", null);
        bestMethod = Rules.class.getMethod("o00000", String.class, String.class, InteractionDialogAPI.class, Map.class);

        // 1. ome_askHire$options (both limit=false and limit=true)
        for (boolean limit : List.of(false, true)) {
            var s = new Scene("askHire_limit_" + limit, false, false, limit, 0, 10000f);
            FireAll.fire("ome_greeting", s.dialog, s.mem, HIRE);
            check(s.optionCaptions.containsKey("ome_askHire"), "ome_askHire published");
            DISPLAYS.put("ome_askHire$options:limit=" + limit, s.optionCaptions.get("ome_askHire"));
        }

        // 2. ome_askSkillsSel$script (standard officer)
        {
            var s = new Scene("askSkillsSel", false, false, false, 0, 10000f);
            s.runPick("ome_askSkills", "ome_askSkillsSel");
            check(!s.mem.get("local").contains("$askedSkills"), "$askedSkills unset after script");
            check(!s.optionCaptions.containsKey("ome_askSkills"), "ome_askSkills hidden after FireAll");
            DISPLAYS.put("ome_askSkillsSel$script:firstPara", s.paras.get(0));
            DISPLAYS.put("ome_askSkillsSel$script:allParas", s.paras);
        }

        // 3. ome_askSkillsSelNoSkillAdmin$script (HELD)
        {
            var s = new Scene("askSkillsSelNoSkillAdmin", false, true, false, 0, 10000f);
            s.runPick("ome_askSkills", "ome_askSkillsSelNoSkillAdmin");
            check(!s.mem.get("local").contains("$askedSkills"), "$askedSkills unset after admin script");
            eq(s.paras.size(), 1, "no-skill admin single paragraph");
            DISPLAYS.put("ome_askSkillsSelNoSkillAdmin$script:para", s.paras.get(0));
        }

        // 4. ome_askHireSel$script (officer affordable & unaffordable, includes RC9 printActive)
        {
            var s = new Scene("askHireSel_affordable", false, false, true, 0, 10000f);
            s.runPick("ome_askHire", "ome_askHireSel");
            eq(s.paras.size(), 4, "ome_askHireSel 4 paragraphs (quote + 2 printActive + credits)");
            eq(s.highlightColorCounts, List.of(2, 1), "ome_askHireSel highlight color counts");
            eq(s.highlightBatches, List.of(List.of("5,000", "1,000"), List.of("10,000")), "ome_askHireSel highlights");
            check(s.optionCaptions.containsKey("ome_hireYes"), "FireBest ome_hireOptionsNormal");
            DISPLAYS.put("ome_askHireSel$script:paras", s.paras);
            DISPLAYS.put("ome_askHireSel$script:highlights", s.highlightBatches);

            var poor = new Scene("askHireSel_poor", false, false, true, 0, 1000f);
            poor.runPick("ome_askHire", "ome_askHireSel");
            check(!poor.optionCaptions.containsKey("ome_hireYes"), "FireBest ome_hireOptionsCantAfford");
        }

        // 5. ome_askHireSelMerc$script (HELD) + ome_hireOptionsNormalMerc$script (MIGRATED)
        {
            var s = new Scene("askHireSelMerc_affordable", true, false, false, 0, 10000f);
            s.runPick("ome_askHire", "ome_askHireSelMerc");
            eq(s.paras.size(), 2, "ome_askHireSelMerc 2 paragraphs");
            eq(s.highlightColorCounts, List.of(3, 1), "ome_askHireSelMerc highlight color counts");
            eq(s.highlightBatches, List.of(List.of("365", "5,000", "1,000"), List.of("10,000")), "ome_askHireSelMerc highlights");
            eq(s.storyCalls, 1, "ome_hireOptionsNormalMerc SetStoryOption invoked");
            DISPLAYS.put("ome_askHireSelMerc$script:paras", s.paras);
            DISPLAYS.put("ome_hireOptionsNormalMerc$script:logText", s.storyLogText);
            DISPLAYS.put("ome_hireOptionsNormalMerc$script:options", s.optionCaptions);

            var poor = new Scene("askHireSelMerc_poor", true, false, false, 0, 1000f);
            poor.runPick("ome_askHire", "ome_askHireSelMerc");
            eq(poor.storyCalls, 0, "unaffordable merc must not invoke SetStoryOption");
        }

        // 6. ome_askHireSelAdmin$script (MIGRATED)
        {
            var s = new Scene("askHireSelAdmin", false, true, false, 1, 10000f);
            s.runPick("ome_askHire", "ome_askHireSelAdmin");
            eq(s.paras.size(), 2, "ome_askHireSelAdmin 2 paragraphs");
            eq(s.highlightColorCounts, List.of(2, 1), "ome_askHireSelAdmin highlight color counts");
            eq(s.highlightBatches, List.of(List.of("5,000", "1,000"), List.of("10,000")), "ome_askHireSelAdmin highlights");
            DISPLAYS.put("ome_askHireSelAdmin$script:paras", s.paras);
        }

        // 7. ome_hireYesSel$script (officer, merc, admin)
        {
            var off = new Scene("hireYes_officer", false, false, false, 0, 10000f);
            off.runPick("ome_hireYes", "ome_hireYesSel");
            eq(off.credits.get(), 5000f, "officer credits deducted");
            eq(off.addedOfficers, 1, "officer added");
            eq(off.updateMemCalls, 1, "updateMemory called");
            eq(off.notifyPersonCalls, 1, "notifyActivePersonChanged called");
            DISPLAYS.put("ome_hireYesSel$script:officerFirstPara", off.paras.get(0));

            var merc = new Scene("hireYes_merc", true, false, false, 0, 10000f);
            merc.runPick("ome_hireYes", "ome_hireYesSel");
            eq(merc.credits.get(), 5000f, "merc credits deducted");
            eq(merc.addedOfficers, 1, "merc officer added");
            check(merc.candidate.getMemoryWithoutUpdate().contains("$mercHireTS"), "mercHireTS set");
            DISPLAYS.put("ome_hireYesSel$script:mercFirstPara", merc.paras.get(0));

            var adm = new Scene("hireYes_admin", false, true, false, 1, 10000f);
            adm.runPick("ome_hireYes", "ome_hireYesSel");
            eq(adm.credits.get(), 5000f, "admin credits deducted");
            eq(adm.addedAdmins, 1, "admin added");
            DISPLAYS.put("ome_hireYesSel$script:adminFirstPara", adm.paras.get(0));
        }

        // Assert exact candidate vs stock display contract
        if ("candidate".equals(mode)) {
            eq(DISPLAYS.get("ome_askHire$options:limit=false"), "出价雇佣her", "candidate ome_askHire$options");
            eq(DISPLAYS.get("ome_askHire$options:limit=true"), "出价雇佣her", "candidate ome_askHire$options limit=true");
            eq(DISPLAYS.get("ome_askSkillsSel$script:firstPara"),
                    "你问了 Kira Vance 一些问题以评估her的能力水平。", "candidate ome_askSkillsSel");
            eq(DISPLAYS.get("ome_askSkillsSelNoSkillAdmin$script:para"),
                    "You ask Kira Vance some questions to establish where her skills lie. It quickly becomes apparent that she has no special talents, but is nonetheless a capable administrator, whose services can be had for a very reasonable fee.",
                    "HELD ome_askSkillsSelNoSkillAdmin must remain RC9 stock");
            @SuppressWarnings("unchecked")
            var selParas = (List<String>) DISPLAYS.get("ome_askHireSel$script:paras");
            eq(selParas.get(0),
                    "\"我希望能立刻得到 5,000 星币的签约佣金。且每月底薪至少 1,000 星币。在首笔转账完成之后，我可以在一小时内做好登舰准备。\"",
                    "candidate ome_askHireSel para 0");
            check(selParas.get(1).contains("populated systems") || selParas.get(1).contains("人口") || selParas.get(1).contains("%"),
                    "candidate ome_askHireSel printActive para 1: " + selParas.get(1));
            check(selParas.get(2).contains("Active duty officers") || selParas.get(2).contains("现役") || selParas.get(2).contains("1 / 1"),
                    "candidate ome_askHireSel printActive para 2: " + selParas.get(2));
            eq(selParas.get(3), "你有 10,000 星币可用。", "candidate ome_askHireSel para 3");

            @SuppressWarnings("unchecked")
            var mercParas = (List<String>) DISPLAYS.get("ome_askHireSelMerc$script:paras");
            eq(mercParas.get(0),
                    "\"The typical contract length is 365 days, with some allowances for when we get back to port. Can be terminated early by either party, and so on - the standard stuff. When it's up, we can talk about extending it if both parties are agreeable.\n\nI'll expect a 5,000 credit hiring bonus, and a salary of 1,000 credits per month. Once the initial transfer is complete, I can be ready to board within the hour.\"",
                    "HELD ome_askHireSelMerc para 0 must remain RC9 stock");
            eq(mercParas.get(1),
                    "You have 10,000 credits available.\n\nThis officer is a highly professional mercenary and does not count against the normal officer limit.",
                    "HELD ome_askHireSelMerc para 1 must remain RC9 stock");

            @SuppressWarnings("unchecked")
            var admParas = (List<String>) DISPLAYS.get("ome_askHireSelAdmin$script:paras");
            eq(admParas.get(0),
                    "\"我希望能立刻得到 5,000 星币的签约佣金。且每月底薪至少是 1,000 星币。在首笔转账完成之后，我将随时恭候差遣。\"",
                    "candidate ome_askHireSelAdmin para 0");
            eq(admParas.get(1), "你有 10,000 星币。", "candidate ome_askHireSelAdmin para 1");

            eq(DISPLAYS.get("ome_hireOptionsNormalMerc$script:logText"), "聘用雇佣军官", "candidate ome_hireOptionsNormalMerc story log");
            eq(DISPLAYS.get("ome_hireYesSel$script:officerFirstPara"), "你在寒暄了几句后切断了通讯链接。", "candidate ome_hireYesSel officer");
            eq(DISPLAYS.get("ome_hireYesSel$script:mercFirstPara"), "你在寒暄了几句后切断了通讯链接。", "candidate ome_hireYesSel merc");
            eq(DISPLAYS.get("ome_hireYesSel$script:adminFirstPara"), "你在寒暄了几句后切断了通讯链接。", "candidate ome_hireYesSel admin");
        }

        Files.writeString(Path.of(args[3]), new JSONArray(TRACE).toString(2) + "\n", StandardCharsets.UTF_8);
        Files.writeString(Path.of(args[3] + ".displays.json"), new JSONObject(DISPLAYS).toString(2) + "\n", StandardCharsets.UTF_8);
        System.out.printf("PASS %s: %d native trace events verified across all 8 ome_* keys%n", mode, TRACE.size());
    }
}
