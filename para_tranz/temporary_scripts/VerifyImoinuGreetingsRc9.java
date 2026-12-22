import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.SectorEntityToken;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.VisualPanelAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.characters.PersonAPI;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.campaign.rules.Memory;
import com.fs.starfarer.campaign.rules.Rules;
import com.fs.util.C;
import java.awt.Color;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Native RC9 branch replay for Imoinu Kato greetings starting from OpenCDE (convDefault).
 * Proves reachability of ImoinuGreetDefaultAgain and ImoinuGreetDefaultAgainNice without
 * setting isolated internal flags, and proves shadowing of ImoinuGreetDefaultNice.
 */
public final class VerifyImoinuGreetingsRc9 {
    static final String OPEN_CDE = "OpenCDE";
    static final String PICK_GREETING = "PickGreeting";
    static final String IMO_GREETING = "ImoinuGreeting";
    static final String INTERCEPT = "FireAllIntercept";
    static final String POP = "PopulateOptions";
    static Method getBestMethod;
    static Method getAllMethod;

    static void check(boolean ok, String msg) {
        VerifyAddTextSmall.check(ok, msg);
    }

    static List<String> strings(JSONArray arr) throws Exception {
        var out = new ArrayList<String>(arr.length());
        for (int i = 0; i < arr.length(); i++) {
            out.add(arr.getString(i));
        }
        return out;
    }

    static final class RunResult {
        final String pickWinner;
        final String imoinuWinner;
        final List<String> paragraphs = new ArrayList<>();
        final List<String> trace = new ArrayList<>();
        final boolean printedFirstReturnFlag;

        RunResult(
                String pickWinner,
                String imoinuWinner,
                List<String> paragraphs,
                List<String> trace,
                boolean printedFirstReturnFlag) {
            this.pickWinner = pickWinner;
            this.imoinuWinner = imoinuWinner;
            this.paragraphs.addAll(paragraphs);
            this.trace.addAll(trace);
            this.printedFirstReturnFlag = printedFirstReturnFlag;
        }
    }

    static RunResult runOnce(
            boolean priorFirstReturnFlag,
            boolean helpedUmbraARC,
            boolean liedToImoinu,
            boolean standoffCompleted,
            boolean ignoreComm,
            boolean sdCommission)
            throws Exception {
        Map<String, MemoryAPI> mem = new LinkedHashMap<>();
        for (String scope : List.of("local", "entity", "global", "player", "market", "faction", "personFaction", "person", "target", "sourceMarket", "ship")) {
            mem.put(scope, new Memory());
        }
        MemoryAPI local = mem.get("local");
        MemoryAPI player = mem.get("player");
        MemoryAPI global = mem.get("global");
        local.set("$id", "imoinu_kato", 0);
        local.set("$postId", "supplyOfficer", 0);
        mem.get("market").set("$id", "umbra", 0);
        mem.get("personFaction").set("$id", "pirates", 0);
        player.set("$playerName", "TestCaptain", 0);
        if (priorFirstReturnFlag) {
            local.set("$contact_printedFirstReturnGreeting", true, 0);
        }
        if (helpedUmbraARC) {
            player.set("$helpedUmbraARC", true, 0);
        }
        if (liedToImoinu) {
            player.set("$sdtu_liedToImoinuAboutAgent", true, 0);
        }
        if (standoffCompleted) {
            global.set("$askoniaStandoffCompleted", true, 0);
        }
        if (ignoreComm) {
            local.set("$ignorePlayerCommRequests", true, 0);
        }
        if (sdCommission) {
            player.set("$fcm_faction", "sindrian_diktat", 0);
        }

        List<String> trace = new ArrayList<>();
        List<String> paragraphs = new ArrayList<>();
        String[] winners = new String[] {"none", "none"};

        PersonAPI person = VerifyAddTextSmall.proxy(PersonAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getId" -> "imoinu_kato";
            case "getPostId" -> "supplyOfficer";
            case "getMemoryWithoutUpdate", "getMemory" -> mem.get("person");
            default -> throw new AssertionError("unexpected PersonAPI call: " + m);
        });
        SectorEntityToken target = VerifyAddTextSmall.proxy(SectorEntityToken.class, (p, m, a) -> switch (m.getName()) {
            case "getActivePerson" -> person;
            case "getMarket" -> null;
            default -> throw new AssertionError("unexpected target call: " + m);
        });
        VisualPanelAPI visual = VerifyAddTextSmall.proxy(VisualPanelAPI.class, (p, m, a) -> {
            check(m.getName().equals("showPersonInfo") && a[0] == person, "unexpected visual: " + m);
            trace.add("visual:person");
            return null;
        });
        TextPanelAPI textPanel = VerifyAddTextSmall.proxy(TextPanelAPI.class, (p, m, a) -> {
            check(m.getName().equals("addParagraph"), "unexpected text call: " + m);
            String s = (String) a[0];
            paragraphs.add(s);
            trace.add("text:" + paragraphs.size());
            return null;
        });
        OptionPanelAPI optionPanel = VerifyAddTextSmall.proxy(OptionPanelAPI.class, (p, m, a) -> switch (m.getName()) {
            case "clearOptions" -> {
                trace.add("clearOptions");
                yield null;
            }
            case "addOption" -> {
                trace.add("addOption:" + a[1]);
                yield null;
            }
            default -> throw new AssertionError("unexpected optionPanel call: " + m);
        });
        InteractionDialogAPI dialog = VerifyAddTextSmall.proxy(InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getInteractionTarget" -> target;
            case "getVisualPanel" -> visual;
            case "getTextPanel" -> textPanel;
            case "getOptionPanel" -> optionPanel;
            case "getPlugin" -> null;
            default -> throw new AssertionError("unexpected dialog call: " + m);
        });

        RulesAPI rulesApi = VerifyAddTextSmall.proxy(RulesAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getBestMatching" -> {
                String caller = (String) a[0];
                String trigger = (String) a[1];
                check(a[2] == dialog && a[3] == mem, "context mismatch");
                RuleAPI win;
                try {
                    win = (RuleAPI) getBestMethod.invoke(null, caller, trigger, dialog, mem);
                } catch (java.lang.reflect.InvocationTargetException ite) {
                    Throwable cause = ite.getCause();
                    cause.printStackTrace();
                    throw (cause instanceof Exception ex) ? ex : new RuntimeException(cause);
                }
                String id = win == null ? "none" : win.getId();
                trace.add("best:" + trigger + ":" + id);
                if (PICK_GREETING.equals(trigger)) {
                    winners[0] = id;
                } else if (IMO_GREETING.equals(trigger)) {
                    winners[1] = id;
                    check(local.getBoolean("$contact_printedFirstReturnGreeting"),
                            "expected $contact_printedFirstReturnGreeting=true before FireBest ImoinuGreeting");
                }
                yield win;
            }
            case "getAllMatching" -> {
                String trigger = (String) a[1];
                check(POP.equals(trigger), "unexpected getAllMatching trigger: " + trigger);
                @SuppressWarnings("unchecked")
                List<? extends RuleAPI> all = (List<? extends RuleAPI>) getAllMethod.invoke(null, a[0], trigger, dialog, mem);
                var imoinuMatches = all.stream()
                        .map(RuleAPI::getId)
                        .filter(id -> id.startsWith("Imoinu") || id.startsWith("imoinu"))
                        .toList();
                trace.add("populate:" + imoinuMatches);
                // Return real matches so FireAll executes the actual publishers.
                yield all;
            }
            case "performTokenReplacement" -> {
                check(a[3] == mem, "token replacement context");
                yield a[1];
            }
            default -> throw new AssertionError("unexpected RulesAPI call: " + m);
        });

        Global.setSector(VerifyAddTextSmall.proxy(SectorAPI.class, (p, m, a) -> switch (m.getName()) {
            case "getRules" -> rulesApi;
            case "getFaction" -> null;
            default -> throw new AssertionError("unexpected SectorAPI call: " + m);
        }));

        check(FireBest.fire("proofCaller", dialog, mem, OPEN_CDE), "OpenCDE failed to fire");
        return new RunResult(
                winners[0],
                winners[1],
                paragraphs,
                trace,
                local.getBoolean("$contact_printedFirstReturnGreeting"));
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 5, "mode input witness output expected-rules-jar");
        String mode = args[0];
        check(List.of("stock", "baseline", "overlay").contains(mode), "invalid mode: " + mode);
        Path expectedJar = Path.of(args[4]).toRealPath();
        Path actualJar = Path.of(Rules.class.getProtectionDomain().getCodeSource().getLocation().toURI()).toRealPath();
        check(actualJar.equals(expectedJar), "Rules jar provenance mismatch: " + actualJar + " vs " + expectedJar);

        VerifyAddTextSmall.bootParser();
        Global.setSettings(VerifyAddTextSmall.proxy(SettingsAPI.class, (p, m, a) -> switch (m.getName()) {
            case "isDevMode", "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getColor" -> Color.WHITE;
            default -> throw new AssertionError("unexpected SettingsAPI call: " + m);
        }));

        C.Object().Õ00000(Path.of(args[1]).toRealPath().toString());
        Rules.class
                .getMethod("o00000", String.class, Class.forName("com.fs.starfarer.loading.ResourceLoaderState"))
                .invoke(null, "data/campaign/rules.csv", null);
        getBestMethod = Rules.class.getMethod("o00000", String.class, String.class, InteractionDialogAPI.class, Map.class);
        getAllMethod = Rules.class.getMethod("Ò00000", String.class, String.class, InteractionDialogAPI.class, Map.class);

        System.out.println("RUNTIME_BEGIN");
        var witness = new JSONObject(Files.readString(Path.of(args[2]), StandardCharsets.UTF_8));
        var buckets = witness.getJSONObject("buckets");
        for (String trig : List.of(OPEN_CDE, PICK_GREETING, IMO_GREETING, INTERCEPT)) {
            @SuppressWarnings("unchecked")
            Collection<RuleAPI> nativeBucket = (Collection<RuleAPI>) Rules.class.getMethod("o00000", String.class).invoke(null, trig);
            List<String> actualIds = nativeBucket.stream().map(RuleAPI::getId).toList();
            check(actualIds.equals(strings(buckets.getJSONArray(trig))), "bucket mismatch for " + trig);
        }

        var cases = witness.getJSONObject("cases");
        String langKey = mode.equals("overlay") ? "chinese" : "english";
        List<String> expectedAgain = strings(cases.getJSONObject("ImoinuGreetDefaultAgain").getJSONArray(langKey));
        List<String> expectedAgainNice = strings(cases.getJSONObject("ImoinuGreetDefaultAgainNice").getJSONArray(langKey));

        List<String> trace = new ArrayList<>();
        Map<String, List<String>> displays = new TreeMap<>();

        // 1. Default first visit (priorFirstReturnFlag=false): OpenCDE -> ImoinuUmbraGreeting -> ImoinuGreetDefaultAgain
        Set<String> seenAgainFirst = new TreeSet<>();
        List<String> firstTrace = null;
        for (int i = 0; i < 64; i++) {
            RunResult r = runOnce(false, false, false, false, false, false);
            check("ImoinuUmbraGreeting".equals(r.pickWinner), "default first pick winner: " + r.pickWinner + " trace=" + r.trace + " paragraphs=" + r.paragraphs);
            check("ImoinuGreetDefaultAgain".equals(r.imoinuWinner), "default first imoinu winner: " + r.imoinuWinner);
            check(r.printedFirstReturnFlag, "flag not set");
            check(r.paragraphs.size() == 3
                    && "You transmit the comms ID and wait for the system to establish a connection.".equals(r.paragraphs.get(0))
                    && "Establishing connection...".equals(r.paragraphs.get(1)),
                    "bad paragraphs: " + r.paragraphs);
            check(expectedAgain.contains(r.paragraphs.get(2)), "unexpected body for ImoinuGreetDefaultAgain: " + r.paragraphs.get(2));
            seenAgainFirst.add(r.paragraphs.get(2));
            if (firstTrace == null) firstTrace = r.trace;
        }
        check(seenAgainFirst.equals(new TreeSet<>(expectedAgain)), "did not observe both OR branches for Again (first)");
        trace.add("case:default-first-visit:" + firstTrace);
        displays.put("ImoinuGreetDefaultAgain_first", new ArrayList<>(seenAgainFirst));

        // 2. Default revisit (priorFirstReturnFlag=true)
        Set<String> seenAgainRevisit = new TreeSet<>();
        RunResult rRevisit = runOnce(true, false, false, false, false, false);
        check("ImoinuUmbraGreeting".equals(rRevisit.pickWinner) && "ImoinuGreetDefaultAgain".equals(rRevisit.imoinuWinner), "revisit mismatch");
        for (int i = 0; i < 64; i++) {
            RunResult r = runOnce(true, false, false, false, false, false);
            check("ImoinuGreetDefaultAgain".equals(r.imoinuWinner), "revisit winner mismatch: " + r.imoinuWinner);
            seenAgainRevisit.add(r.paragraphs.get(2));
        }
        check(seenAgainRevisit.equals(new TreeSet<>(expectedAgain)), "did not observe both OR branches for Again (revisit)");
        trace.add("case:default-revisit:" + rRevisit.trace);
        displays.put("ImoinuGreetDefaultAgain_revisit", new ArrayList<>(seenAgainRevisit));

        // 3. Helped first visit (priorFirstReturnFlag=false, helpedUmbraARC=true):
        //    Proves ImoinuGreetDefaultAgainNice (score 3) wins even on first visit and permanently shadows ImoinuGreetDefaultNice (score 1)!
        Set<String> seenNiceFirst = new TreeSet<>();
        List<String> niceFirstTrace = null;
        for (int i = 0; i < 64; i++) {
            RunResult r = runOnce(false, true, false, false, false, false);
            check("ImoinuUmbraGreeting".equals(r.pickWinner), "helped first pick winner: " + r.pickWinner);
            check("ImoinuGreetDefaultAgainNice".equals(r.imoinuWinner),
                    "expected ImoinuGreetDefaultAgainNice to shadow ImoinuGreetDefaultNice, got: " + r.imoinuWinner);
            check(r.paragraphs.size() == 3 && expectedAgainNice.contains(r.paragraphs.get(2)),
                    "unexpected body for ImoinuGreetDefaultAgainNice: " + r.paragraphs.get(2));
            seenNiceFirst.add(r.paragraphs.get(2));
            if (niceFirstTrace == null) niceFirstTrace = r.trace;
        }
        check(seenNiceFirst.equals(new TreeSet<>(expectedAgainNice)), "did not observe both OR branches for AgainNice (first)");
        trace.add("case:helped-first-visit-shadows-nice:" + niceFirstTrace);
        displays.put("ImoinuGreetDefaultAgainNice_first", new ArrayList<>(seenNiceFirst));

        // 4. Helped revisit (priorFirstReturnFlag=true, helpedUmbraARC=true)
        Set<String> seenNiceRevisit = new TreeSet<>();
        RunResult rNiceRev = runOnce(true, true, false, false, false, false);
        check("ImoinuGreetDefaultAgainNice".equals(rNiceRev.imoinuWinner), "helped revisit mismatch");
        for (int i = 0; i < 64; i++) {
            RunResult r = runOnce(true, true, false, false, false, false);
            check("ImoinuGreetDefaultAgainNice".equals(r.imoinuWinner), "helped revisit winner mismatch");
            seenNiceRevisit.add(r.paragraphs.get(2));
        }
        check(seenNiceRevisit.equals(new TreeSet<>(expectedAgainNice)), "did not observe both OR branches for AgainNice (revisit)");
        trace.add("case:helped-revisit:" + rNiceRev.trace);
        displays.put("ImoinuGreetDefaultAgainNice_revisit", new ArrayList<>(seenNiceRevisit));

        // 5. Negative/adjacent controls
        RunResult rIgnore = runOnce(false, false, false, false, true, false);
        check("defaultGreetingIgnoreB".equals(rIgnore.pickWinner) && "none".equals(rIgnore.imoinuWinner), "ignore control mismatch");
        trace.add("control:ignored:" + rIgnore.trace);

        RunResult rSdCom = runOnce(false, false, false, false, false, true);
        check("ImoinuUmbraGreetingSDcom".equals(rSdCom.pickWinner) && "none".equals(rSdCom.imoinuWinner), "SDcom control mismatch");
        trace.add("control:sdcom:" + rSdCom.trace);

        RunResult rPostSdr = runOnce(false, false, false, true, false, false);
        check("ImoinuGreetPostSDR".equals(rPostSdr.imoinuWinner), "PostSDR control mismatch");
        trace.add("control:post-sdr:" + rPostSdr.trace);
        displays.put("control_ImoinuGreetPostSDR", List.of(rPostSdr.paragraphs.get(2)));

        RunResult rPostSdrSad = runOnce(false, true, false, true, false, false);
        check("ImoinuGreetPostSDRsad".equals(rPostSdrSad.imoinuWinner), "PostSDRsad control mismatch");
        trace.add("control:post-sdr-sad:" + rPostSdrSad.trace);
        displays.put("control_ImoinuGreetPostSDRsad", List.of(rPostSdrSad.paragraphs.get(2)));

        // 6. Liar branch tie check (proves ImoinuGreetDefaultLiar IS reachable via score-2 tie with ImoinuGreetDefaultAgain,
        //    and remains untouched English in candidate because of 2-to-1 merge + copyedits)
        Set<String> liarWinners = new TreeSet<>();
        Set<String> liarTexts = new TreeSet<>();
        for (int i = 0; i < 64; i++) {
            RunResult r = runOnce(false, false, true, false, false, false);
            liarWinners.add(r.imoinuWinner);
            if ("ImoinuGreetDefaultLiar".equals(r.imoinuWinner)) {
                liarTexts.add(r.paragraphs.get(2));
            }
        }
        check(liarWinners.equals(Set.of("ImoinuGreetDefaultAgain", "ImoinuGreetDefaultLiar")),
                "expected score-2 tie between Again and Liar, got: " + liarWinners);
        check(liarTexts.size() == 2, "expected both OR variants of untouched ImoinuGreetDefaultLiar");
        trace.add("control:liar-tie-winners:" + liarWinners);
        displays.put("control_ImoinuGreetDefaultLiar_untouched", new ArrayList<>(liarTexts));

        Path outDir = Path.of(args[3]);
        Files.writeString(outDir.resolve("trace-" + mode + ".json"), new JSONArray(trace).toString(2) + "\n", StandardCharsets.UTF_8);
        Files.writeString(outDir.resolve("displays-" + mode + ".json"), new JSONObject(displays).toString(2) + "\n", StandardCharsets.UTF_8);
        System.out.printf("PASS %s: %d branch/control traces, %d display groups%n", mode, trace.size(), displays.size());
    }
}
