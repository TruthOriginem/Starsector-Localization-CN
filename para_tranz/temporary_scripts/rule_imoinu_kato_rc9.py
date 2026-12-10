"""Append the eight reviewed Imoinu/Umbra bodies to an isolated RC9 Windows layer."""

import argparse
import csv
import json
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory, gettempdir

from .audit_rc9_data_dispositions import rule_key, verify_rule_receipts
from .rule_body_display_overlay_rc9 import HERE, write_json, write_layer
from .rule_body_firebest_handoff_rc9 import ROOT, Rows
from .rule_body_greetings_rc9 import require
from .rule_bornanew_buyer_rc9 import JARS, display_only_script, options_shape
from .rule_data_guards import check_rule_text, rule_text_alternatives
from .rule_options_first_batch import RULES, Approval, read_rules_file, rule_rows

MANIFEST = Path(__file__).with_suffix('.tsv')
REF = re.compile(
    r'\b(?:imoinuUmbra_?(?:Go\w*|NotHelpful\w*)|imoinu_go\w+'
    r'|imoinuKato_(?:BackOffSel|saySalute2[ab])|ImoinuKantoUmbraOpts)\b',
    re.I,
)
BUCKETS = {
    'DialogOptionSelected': 6546,
    'FireAllIntercept': 1,
    'ImoinuKantoUmbraOpts': 9,
    'ImoinuUmbraGoOpts': 8,
}
FIELDS = ('trigger', 'conditions', 'script', 'text', 'options', 'notes')
DISPLAY = ('script', 'text', 'options')
TARGETS = {
    'ImoinuKatoUmbraOptBackOffSel',
    'ImoinuUmbraGoKazeron',
    'imoinuUmbraGoCavin2a',
    'imoinuUmbraGoCavin2b',
    'imoinuUmbraGoOfferPassage',
    'imoinuUmbraGoVolturnBoth2',
    'imoinuUmbraGoVolturnKid2',
    'ImoinuUmbraNotHelpful2',
}
LOCAL_SCRIPT_DISPLAY = {'ImoinuUmbraGoOptA', 'ImoinuUmbraGoOptH'}
KNOWN_OTHER_SCRIPTS = {
    'lppHesperusShrineWaitCancelShuttle',
    'lppHesperusShrineDeniedCancelShuttle',
    'lppHesperusShrineFirstTime1c',
    'gaATGmeetCottonAvoid',
}
GARGOYLE_ACTION = 'imoinuUmbra_goGargoyle'
MIN_BASELINE_RECEIPTS = 13938
PROBE_CLASS = 'VerifyImoinuDialogue'


@dataclass
class Witness:
    stock: Rows
    previous: Rows
    bucket_scripts: dict[str, tuple[str, str]]
    approvals: list[Approval]


def read_witness(path: Path = MANIFEST) -> Witness:
    stock: Rows = {}
    previous: Rows = {}
    outside: dict[str, tuple[str, str]] = {}
    approvals: list[Approval] = []
    seen: set[str] = set()
    columns = ('scope', 'id', *FIELDS, 'baseline_display', 'approved_zh')
    # The data cells are UTF-8 JSON literals, so literal quotes and newlines are
    # distinguishable and the TSV still has exactly one physical line per rule.
    with path.open(encoding='utf-8', newline='') as stream:
        reader = csv.DictReader(stream, delimiter='\t', quoting=csv.QUOTE_NONE)
        require(reader.fieldnames == list(columns), 'Imoinu 见证列漂移')
        for row in reader:
            require(
                set(row) == set(columns) and None not in row.values(), '见证行列不符'
            )
            rid = row['id']
            require(bool(rid) and rid not in seen, f'{rid}: 见证 ID 无效或重复')
            seen.add(rid)
            fields: dict[str, str] = {
                key: json.loads(row[key]) if row[key] else '' for key in FIELDS
            }
            prior: dict[str, str] = json.loads(row['baseline_display'] or '{}')
            require(
                all(isinstance(value, str) for value in fields.values())
                and isinstance(prior, dict)
                and set(prior) <= set(DISPLAY)
                and all(
                    isinstance(v, str) and v != fields[k] for k, v in prior.items()
                ),
                f'{rid}: 见证含非显示差分或无效值',
            )
            approved: str | None = json.loads(row['approved_zh'])
            require(
                approved is None or isinstance(approved, str) and bool(approved),
                f'{rid}: 批准正文必须是非空译文或 null',
            )
            if row['scope'] == 'bucket-script':
                require(
                    bool(fields['script'])
                    and set(prior) == {'script'}
                    and approved is None
                    and all(not val for key, val in fields.items() if key != 'script'),
                    f'{rid}: 桶脚本见证无效',
                )
                outside[rid] = (fields['script'], prior['script'])
                continue
            require(row['scope'] == 'route', f'{rid}: 未知见证范围')
            stock[rid] = {'id': rid, **fields}
            if prior:
                previous[rid] = prior
            if approved is not None:
                require(not prior, f'{rid}: 批准正文与既有回执冲突')
                approvals.append(
                    Approval(rule_key(rid, 'text')[2], rid, fields['text'], approved)
                )
    require(
        len(stock) == 49
        and sum(map(len, previous.values())) == 43
        and {a.rule_id for a in approvals} == TARGETS
        and outside.keys() == KNOWN_OTHER_SCRIPTS
        and {rid for rid, patch in previous.items() if 'script' in patch}
        == LOCAL_SCRIPT_DISPLAY | {'imoinuUmbraGoGargoyle2'},
        'Imoinu 路由、正文或既有回执见证集合漂移',
    )
    return Witness(stock, previous, outside, approvals)


def closure(rows: Rows) -> Rows:
    return {
        rid: row
        for rid, row in rows.items()
        if any(
            REF.search(row[key])
            for key in ('id', 'trigger', 'conditions', 'script', 'options')
        )
    }


def check_buckets(w: Witness, stock: Rows, base: Rows, keys: set[str]) -> None:
    def shape(rows: Rows, trigger: str) -> list[tuple[str, str, list[tuple[str, ...]]]]:
        return [
            (rid, row['conditions'], options_shape(row['options']))
            for rid, row in rows.items()
            if row['trigger'] == trigger
        ]

    allowed = w.bucket_scripts | {
        rid: (w.stock[rid]['script'], w.previous[rid]['script'])
        for rid in LOCAL_SCRIPT_DISPLAY
    }
    found: set[str] = set()
    for trigger, count in BUCKETS.items():
        ordered = shape(stock, trigger)
        require(
            len(ordered) == count and ordered == shape(base, trigger),
            f'{trigger}: 匹配桶规则顺序、谓词、选项 ID 或优先级漂移',
        )
        for rid, _, _ in ordered:
            pair = stock[rid]['script'], base[rid]['script']
            if pair[0] == pair[1]:
                continue
            require(rule_key(rid, 'script')[2] in keys, f'{rid}: 脚本差分缺回执')
            if rid in allowed:
                require(pair == allowed[rid], f'{rid}: 既有显示命令差分漂移')
                found.add(rid)
            else:
                require(display_only_script(*pair), f'{rid}: 匹配桶脚本控制结构漂移')
    require(found == allowed.keys(), '既有脚本差分集合漂移')


def guard(
    w: Witness, stock: Rows, base: Rows, old: Rows, donor: Rows, keys: set[str]
) -> None:
    require(
        len(stock) == 10627 and list(stock) == list(base), '规则 ID、数量或顺序漂移'
    )
    wanted_base = {rid: row | w.previous.get(rid, {}) for rid, row in w.stock.items()}
    for name, rows, expected in [
        ('RC9 原版', stock, w.stock),
        ('参与基底', base, wanted_base),
    ]:
        route = closure(rows)
        require(
            route == expected and list(route) == list(expected),
            f'{name}: 同族路由引用、显示内容或控制字段漂移',
        )
    expected_keys = {
        rule_key(rid, field)[2] for rid, patch in w.previous.items() for field in patch
    }
    require(
        expected_keys
        == {
            rule_key(rid, field)[2]
            for rid in w.stock
            for field in DISPLAY
            if rule_key(rid, field)[2] in keys
        },
        '同族 43 条既有回执漂移',
    )
    check_buckets(w, stock, base, keys)
    gargoyle = re.compile(rf'\b{GARGOYLE_ACTION}\b', re.I)
    publisher = re.compile(rf'^\s*(?:[+-]?[\d.]+:)?{GARGOYLE_ACTION}\s*:', re.I | re.M)
    require(
        not any(
            publisher.search(row['options']) or gargoyle.search(row['script'])
            for rows in (stock, base)
            for row in rows.values()
        ),
        'Gargoyle 前置动作的发布者或脚本转接发生变化',
    )
    for a in w.approvals:
        rid = a.rule_id
        source, translation = a.source, a.translation
        require(
            stock[rid] == base[rid] == old.get(rid)
            and donor.get(rid) == stock[rid] | {'text': translation}
            and stock[rid]['text'] == source
            and stock[rid]['trigger'] == 'DialogOptionSelected'
            and not stock[rid]['options']
            and source != translation,
            f'{rid}: RC9 原版、参与基底、RC8 原文或旧译精确门槛不符',
        )
        require(
            len(rule_text_alternatives(source))
            == len(rule_text_alternatives(translation))
            == 1
            and source.count('\n') == translation.count('\n')
            and not check_rule_text(source, translation),
            f'{rid}: 正文段落、变量或显示标记漂移',
        )
    verify_rule_receipts(stock, base, {('csv', RULES, key) for key in keys})


def dispatch(
    w: Witness, stock: Path, baseline: Path, structured: Path, out: Path
) -> None:
    core = stock.parents[2]
    java = core.parent / 'jre/bin/java.exe'
    classes = out / 'classes'
    classes.mkdir()
    source = out / f'{PROBE_CLASS}.java'
    source.write_text(JAVA_PROBE, encoding='utf-8', newline='\n')
    log4j = out / 'log4j.properties'
    log4j.write_text('log4j.rootLogger=OFF\n', encoding='ascii')
    subprocess.run(
        [
            'javac',
            '-J-Dfile.encoding=UTF-8',
            '--release',
            '17',
            '-encoding',
            'UTF-8',
            '-d',
            str(classes),
            '-cp',
            str(core / '*'),
            str(HERE / 'VerifyAddTextSmall.java'),
            str(source),
        ],
        cwd=out,
        check=True,
    )
    traces = []
    for label, table in (
        ('stock', stock),
        ('baseline', baseline / 'overlay' / RULES),
        ('overlay', out / 'overlay' / RULES),
    ):
        root = out / f'input-{label}'
        target = root / RULES
        target.parent.mkdir(parents=True)
        shutil.copyfile(table, target)
        rows = rule_rows(read_rules_file(table))
        oracle = out / f'expected-{label}.json'
        trace = out / f'trace-{label}.json'
        write_json(
            oracle,
            {
                'targets': [a.rule_id for a in w.approvals],
                'rows': {
                    rid: {f: rows[rid][f] for f in ('text', 'script')}
                    for rid in w.stock
                },
            },
        )
        jars = [] if label == 'stock' else [structured / name for name in JARS]
        log_path = out / f'dispatch-{label}.log'
        with log_path.open('wb') as log:
            result = subprocess.run(
                [
                    str(java),
                    '-Dfile.encoding=UTF-8',
                    f'-Dlog4j.configuration={log4j.as_uri()}',
                    f'-Djava.library.path={core / "native/windows"}',
                    '--enable-preview',
                    '-noverify',
                    '-Xmx700m',
                    '-cp',
                    ';'.join(map(str, [classes, *jars, core / '*'])),
                    PROBE_CLASS,
                    str(root),
                    str(oracle),
                    str(trace),
                    str(out / f'bodies-{label}.json'),
                ],
                cwd=out,
                stdout=log,
                stderr=subprocess.STDOUT,
            )
        if result.returncode:
            tail = log_path.read_text(encoding='utf-8', errors='replace').splitlines()
            raise ValueError(f'{label} 原生派发失败:\n' + '\n'.join(tail[-12:]))
        traces.append(trace.read_bytes())
    require(
        traces[0] == traces[1] == traces[2]
        and sum(event.startswith('scene:') for event in json.loads(traces[0])) == 5,
        '三方原生派发、选项或状态轨迹不一致',
    )


def replay(baseline: Path, stock: Path, structured: Path, out: Path) -> tuple[int, int]:
    baseline, stock, structured, out = (
        path.resolve() for path in (baseline, stock, structured, out)
    )
    temp = Path(gettempdir()).resolve()
    core = stock.parents[2]
    require(
        out != temp
        and out.is_relative_to(temp)
        and not out.exists()
        and out.parent.is_dir()
        and not any(out.is_relative_to(p) for p in (ROOT, baseline, core, structured)),
        '输出须为仓库和输入之外的全新 TEMP 子目录，父目录须存在',
    )
    require(
        stock == core / RULES and stock.is_file(), '须指定 RC9 原版核心的 rules.csv'
    )
    w = read_witness()
    old, donor = (
        rule_rows(read_rules_file(ROOT / folder / RULES))
        for folder in ('original', 'localization')
    )

    def check(raw_stock: str, raw_base: str, keys: set[str]) -> dict[str, object]:
        guard(w, rule_rows(raw_stock), rule_rows(raw_base), old, donor, keys)
        return {}

    # write_layer preserves the entire input ledger and overlay, appending only
    # the absent Imoinu keys. The baseline need not have exactly 13938 receipts.
    with TemporaryDirectory(prefix='imoinu-stage-', dir=out.parent) as directory:
        staged = Path(directory) / 'layer'
        count, total = write_layer(
            baseline,
            stock,
            staged,
            w.approvals,
            check,
            structured_jars=structured,
        )
        require(
            count == len(TARGETS) and total - count >= MIN_BASELINE_RECEIPTS,
            '基底须为 13938 或其后续数据层',
        )
        dispatch(w, stock, baseline, structured, staged)
        staged.rename(out)
    return count, total


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('baseline', 'stock', 'structured-jars', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    try:
        count, total = replay(
            args.baseline, args.stock, args.structured_jars, args.output
        )
    except (
        OSError,
        KeyError,
        ValueError,
        IndexError,
        subprocess.CalledProcessError,
    ) as exc:
        parser.error(str(exc))
    print(f'PASS {total - count} + {count} = {total}; 5 equal native scenario traces')


# Kept here so this replay needs only its Python entry point and TSV. The shared
# verifier performs the merger readback; this probe runs real dialogue commands.
JAVA_PROBE = r"""
import com.fs.starfarer.api.Global;
import com.fs.starfarer.api.SettingsAPI;
import com.fs.starfarer.api.campaign.InteractionDialogAPI;
import com.fs.starfarer.api.campaign.OptionPanelAPI;
import com.fs.starfarer.api.campaign.SectorAPI;
import com.fs.starfarer.api.campaign.TextPanelAPI;
import com.fs.starfarer.api.campaign.rules.MemoryAPI;
import com.fs.starfarer.api.campaign.rules.RuleAPI;
import com.fs.starfarer.api.campaign.rules.RulesAPI;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireBest;
import com.fs.starfarer.api.impl.campaign.rulecmd.FireAll;
import com.fs.starfarer.campaign.rules.Memory;
import com.fs.starfarer.campaign.rules.Rules;
import com.fs.util.C;
import java.awt.Color;
import java.lang.reflect.Method;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeSet;
import org.json.JSONArray;
import org.json.JSONObject;

/** RC9 loader, matchers and rule commands; UI and starting state are fixtures. */
public final class VerifyImoinuDialogue {
    private static final String CLICK = "DialogOptionSelected";
    private static final String INTERCEPT = "FireAllIntercept";
    private static final String APPROACH = "ImoinuKantoUmbraOpts";
    private static final String HUB = "ImoinuUmbraGoOpts";
    private static final Map<String, Integer> BUCKETS =
        Map.of(CLICK, 6546, INTERCEPT, 1, APPROACH, 9, HUB, 8);
    private static final Set<String> COVERED = new TreeSet<>();
    private static final List<String> TRACE = new ArrayList<>();
    private static final List<String> BODIES = new ArrayList<>();
    private static Method best, all;
    private static JSONObject expect;
    private static Set<String> targets;

    private static void check(boolean ok, String context) {
        VerifyAddTextSmall.check(ok, context);
    }

    private static String substitute(String text) {
        check(!text.contains("$"), "unmodeled display token: " + text);
        return text;
    }

    private static final class Scene {
        final Map<String, MemoryAPI> mem = new HashMap<>();
        final Map<String, Boolean> menu = new LinkedHashMap<>();
        final List<String> matches = new ArrayList<>(), text = new ArrayList<>();
        List<RuleAPI> publishers = List.of();
        final InteractionDialogAPI dialog;

        Scene(String name) {
            TRACE.add("scene:" + name);
            var scopes = List.of(
                "local", "entity", "global", "player",
                "market", "faction", "personFaction"
            );
            for (var scope : scopes) {
                mem.put(scope, new Memory());
            }
            set("entity", "$option", "wrong-scope");
            var panel = VerifyAddTextSmall.proxy(TextPanelAPI.class, (p, m, a) -> {
                check(m.getName().equals("addParagraph") && a[0] instanceof String,
                    "text API: " + m);
                text.add((String) a[0]);
                return null;
            });
            var options = VerifyAddTextSmall.proxy(
                OptionPanelAPI.class, (p, m, a) -> switch (m.getName()) {
                case "clearOptions" -> { menu.clear(); TRACE.add("clear"); yield null; }
                case "addOption" -> {
                    String id = (String) a[1], shown = (String) a[0];
                    check(id.toLowerCase(java.util.Locale.ROOT).startsWith("imoinu"),
                        "out-of-family option " + id);
                    check(publishers.stream().flatMap(r -> r.getOptions().stream())
                        .anyMatch(opt -> opt.id.equals(id)
                            && substitute(opt.text).equals(shown)),
                        "wrong display for " + id + ": " + shown);
                    menu.put(id, true);
                    TRACE.add("add:" + id);
                    yield null;
                }
                case "removeOption" -> {
                    menu.remove(a[0]);
                    TRACE.add("remove:" + a[0]);
                    yield null;
                }
                case "setEnabled" -> {
                    if (menu.containsKey(a[0])) menu.put((String) a[0], (Boolean) a[1]);
                    TRACE.add("enabled:" + a[0] + ":" + a[1]);
                    yield null;
                }
                case "setTooltip" -> {
                    String command = "SetTooltip " + a[0] + " \"" + a[1] + "\"";
                    boolean found = false;
                    for (var r : publishers) {
                        var row = expect.getJSONObject(r.getId());
                        var script = row.getString("script");
                        if (script.strip().equals(command)) found = true;
                    }
                    check(found, "wrong tooltip " + command);
                    TRACE.add("tooltip:" + a[0]);
                    yield null;
                }
                default -> throw new AssertionError("unmodeled option API " + m);
            });
            dialog = VerifyAddTextSmall.proxy(
                InteractionDialogAPI.class, (p, m, a) -> switch (m.getName()) {
                case "getTextPanel" -> panel;
                case "getOptionPanel" -> options;
                case "getInteractionTarget" -> null;
                default -> throw new AssertionError("unmodeled dialog API " + m);
            });
            var rules = VerifyAddTextSmall.proxy(RulesAPI.class, (p, m, a) -> {
                check(a.length >= 4 && a[3] == mem, "memory scopes rebound: " + m);
                String trigger = (String) a[1];
                return switch (m.getName()) {
                    case "getBestMatching" -> {
                        check(trigger.equals(CLICK) || trigger.equals(INTERCEPT),
                            "unexpected best " + trigger);
                        var winner = (RuleAPI) best.invoke(null, a);
                        if (trigger.equals(CLICK)) {
                            check(winner != null, "no click winner");
                            record("best:", List.of(winner));
                        } else {
                            check(winner == null, "unplanned global intercept");
                        }
                        yield winner;
                    }
                    case "getAllMatching" -> {
                        check(!trigger.equals(CLICK) && !trigger.equals(INTERCEPT)
                                && BUCKETS.containsKey(trigger),
                            "out-of-scope FireAll: " + trigger);
                        check(trigger.equals(mem.get("entity").getString("$fireAllTrigger")),
                            "wrong callback scope");
                        @SuppressWarnings("unchecked")
                        var active = (List<RuleAPI>) all.invoke(null, a);
                        record("all:" + trigger + ":", active);
                        yield active;
                    }
                    case "performTokenReplacement" -> substitute((String) a[1]);
                    default -> throw new AssertionError("unmodeled rules API " + m);
                };
            });
            Global.setSector(VerifyAddTextSmall.proxy(SectorAPI.class, (p, m, a) -> {
                check(m.getName().equals("getRules"), "campaign side effect " + m);
                return rules;
            }));
        }

        void record(String label, List<RuleAPI> rules) {
            var ids = rules.stream().map(RuleAPI::getId).toList();
            for (var id : ids) check(expect.has(id), "out-of-family winner: " + id);
            matches.addAll(ids);
            publishers = rules;
            TRACE.add(label + ids);
        }
        void set(String scope, String key, Object value) {
            mem.get(scope).set(key, value, 0f);
        }
        void flag(String scope, String key, boolean expected) {
            var flag = mem.get(scope).getBoolean(key);
            check(flag == expected, "wrong flag " + key + ": " + flag);
            TRACE.add("flag:" + scope + ":" + key + ":" + flag);
        }
        void number(String key, float expected) {
            float value = mem.get("local").getFloat(key);
            check(value == expected, "wrong number " + key + ": " + value);
            TRACE.add("number:" + key + ":" + value);
        }
        void option(String id, Boolean expected) {
            check(Objects.equals(menu.get(id), expected),
                "wrong menu " + id + "=" + expected + ": " + menu);
            TRACE.add("menu:" + id + ":" + expected);
        }
        void backOff() throws Exception {
            set("local", "$judged", true);
            FireAll.fire(null, dialog, mem, APPROACH);
            fire("imoinuKato_BackOffSel", "ImoinuKatoUmbraOptBackOffSel");
        }
        // Seed the Difficulties? option already offered upstream by Salute1.
        void fire(String id, String... winners) throws Exception {
            check(id.equals("imoinuKato_saySalute2a")
                    || Boolean.TRUE.equals(menu.get(id)),
                "unavailable click " + id + " " + menu);
            set("local", "$option", id);
            int before = matches.size(), beforeText = text.size();
            check(FireBest.fire(null, dialog, mem, CLICK), "no handler " + id);
            var selected = matches.subList(before, matches.size());
            int prev = -1;
            for (var expected : winners) {
                var exact = expected;
                int pos = selected.indexOf(exact);
                check(pos > prev && (prev != -1 || pos == 0),
                    "wrong selection/order: wanted " + exact + " for " + id
                        + ", got " + selected);
                prev = pos;
            }
            var expectedBodies = new ArrayList<String>();
            var bodyIds = new ArrayList<String>();
            for (var winner : selected) {
                var wanted = expect.getJSONObject(winner).getString("text").trim();
                if (wanted.isEmpty()) continue;
                check(!wanted.contains("\nOR\n"), "unexpected alternative " + winner);
                expectedBodies.add(substitute(wanted));
                bodyIds.add(winner);
            }
            var actual = text.subList(beforeText, text.size());
            check(expectedBodies.equals(actual),
                "body mismatch " + id + ": " + actual);
            for (int i = 0; i < bodyIds.size(); ++i) {
                var winner = bodyIds.get(i);
                if (targets.contains(winner)) {
                    COVERED.add(winner);
                    BODIES.add(winner + ": " + actual.get(i));
                }
            }
        }
    }

    private static void examine() throws Exception {
        var k = new Scene("salute / Kazeron");
        k.fire("imoinuKato_saySalute2a", "ImoinuKatoUmbraSalute2a");
        k.fire("imoinu_goKazeron", "ImoinuUmbraGoKazeron");
        k.option("imoinuUmbra_goCavin", null);
        k.option("imoinuUmbra_goGargoyle", null);

        var vol = new Scene("salute / Volturn unchanged negative control");
        vol.fire("imoinuKato_saySalute2a", "ImoinuKatoUmbraSalute2a");
        vol.fire("imoinu_goVolturn", "ImoinuUmbraGoVolturn");
        vol.option("imoinuUmbra_goOfferPassage", true);

        var ca = new Scene("support / Cavin A / passage");
        ca.set("player", "$metCavin", true);
        ca.backOff();
        ca.fire("imoinuUmbra_goCavin", "imoinuUmbraGoCavin");
        ca.fire("imoinuUmbra_goCavin2a", "imoinuUmbraGoCavin2a");
        ca.number("$notHelpful", 1);
        ca.flag("player", "$offeredImoinuCavinConnection", true);
        ca.option("imoinuUmbra_goCavin", null);
        ca.fire("imoinuUmbra_goOfferPassage", "imoinuUmbraGoOfferPassage");
        ca.flag("player", "$offeredImoinuPassage", true);
        ca.option("imoinuUmbra_goOfferPassage", null);

        var both = new Scene("support / Cavin B / two passengers / threshold");
        both.set("player", "$metCavin", true);
        both.set("global", "$anh_completed", true);
        both.set("global", "$anh_deliveredBoth", true);
        both.backOff();
        both.option("imoinuUmbra_goVolturnKid", null);
        both.fire("imoinuUmbra_goCavin", "imoinuUmbraGoCavin");
        both.fire("imoinuUmbra_goCavin2b", "imoinuUmbraGoCavin2b");
        both.number("$notHelpful", 1);
        both.fire("imoinuUmbra_goVolturnBoth", "imoinuUmbraGoVolturnBoth");
        both.fire(
            "imoinuUmbra_goVolturnBoth2", "imoinuUmbraGoVolturnBoth2",
            "ImoinuUmbraNotHelpful "
        );
        both.number("$notHelpful", 2);
        both.flag("local", "$mentionedANHboth", true);
        both.fire("imoinuUmbra_notHelpful2", "ImoinuUmbraNotHelpful2");
        both.number("$notHelpful", 0);
        both.option("imoinuUmbra_goVolturnBoth", null);

        var kid = new Scene("support / child only");
        kid.set("global", "$anh_completed", true);
        kid.set("global", "$anh_deliveredKid", true);
        kid.backOff();
        kid.option("imoinuUmbra_goVolturnBoth", null);
        kid.fire("imoinuUmbra_goVolturnKid", "imoinuUmbraGoVolturnKid");
        kid.fire("imoinuUmbra_goVolturnKid2", "imoinuUmbraGoVolturnKid2");
        kid.flag("local", "$mentionedANHkid", true);
        kid.number("$notHelpful", 1);
        kid.option("imoinuUmbra_goVolturnKid", null);
    }

    public static void main(String[] args) throws Exception {
        VerifyAddTextSmall.bootParser();
        var settings = VerifyAddTextSmall.proxy(SettingsAPI.class, (p, m, a) ->
            switch (m.getName()) {
            case "isDevMode", "getBoolean" -> false;
            case "getFloat" -> 1f;
            case "getInt" -> 1;
            case "getColor" -> Color.WHITE;
            default -> throw new AssertionError(m);
        });
        Global.setSettings(settings);
        var input = new JSONObject(Files.readString(Path.of(args[1])));
        expect = input.getJSONObject("rows");
        var wanted = input.getJSONArray("targets");
        targets = new TreeSet<>();
        for (int i = 0; i < wanted.length(); ++i) targets.add(wanted.getString(i));
        C.Object().Õ00000(Path.of(args[0]).toString());
        var loaderState = Class.forName("com.fs.starfarer.loading.ResourceLoaderState");
        Rules.class.getMethod("o00000", String.class, loaderState)
            .invoke(null, "data/campaign/rules.csv", null);
        var sig = new Class<?>[] {
            String.class, String.class, InteractionDialogAPI.class, Map.class
        };
        best = Rules.class.getMethod("o00000", sig);
        all = Rules.class.getMethod("Ò00000", sig);
        for (var e : BUCKETS.entrySet()) {
            check(Rules.o00000(e.getKey()).size() == e.getValue(),
                "full RC9 bucket " + e.getKey());
        }
        examine();
        var missing = new TreeSet<>(targets); missing.removeAll(COVERED);
        check(targets.size() == 8 && missing.isEmpty(), "coverage missing " + missing);
        Files.writeString(Path.of(args[2]), new JSONArray(TRACE).toString(2) + "\n");
        Files.writeString(Path.of(args[3]), new JSONArray(BODIES).toString(2) + "\n");
        System.out.println("PASS " + COVERED.size() + " target bodies; 5 scenarios; "
            + TRACE.size() + " control events");
    }
}
"""


if __name__ == '__main__':
    main()
