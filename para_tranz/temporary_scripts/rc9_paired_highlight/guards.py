from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from para_tranz.temporary_scripts.migrate_data_batch import RULES, Candidate, normalize
from para_tranz.temporary_scripts.rc9_simple_text8.guards import (
    NON_UTF8_ESCAPE_RE,
    _normalize_inventory_source,
)
from para_tranz.temporary_scripts.rule_data_guards import (
    VARIABLE,
    check_rule_text,
)
from para_tranz.temporary_scripts.rule_options_first_batch import Approval

PACKAGE_DIR = Path(__file__).resolve().parent
MANIFEST_PATH = PACKAGE_DIR / 'manifest.json'
TARGET_PATH = RULES

EXPECTED_TOTAL = 193
EXPECTED_APPROVED = 15
EXPECTED_HELD = 178
EXPECTED_GROUP = 'B7_pending_coupled_braces_and_highlight'

_HL_LINE_RE = re.compile(
    r'^([ \t]*)(Highlight|SetTextHighlights)([ \t]+)(.+?)([ \t]*)$'
)
_ARG_RE = re.compile(r'"((?:[^"\\]|\\.)*)"|\'((?:[^\'\\]|\\.)*)\'|(\S+)')

KNOWN_EXTERNAL_LOCKED_KEYS = frozenset(
    {
        'rules.csv#lkeMazBarAgentRespArchcurate$script',
        'rules.csv#gaATGluddicScan41$script',
        'rules.csv#fwtOpenCommPirates$script',
        'rules.csv#AVIPTtextBar2$script',
        'rules.csv#gaDAMissionTextBasic$script',
        'rules.csv#gaDAMissionTextRemnants2$script',
        'rules.csv#gaDataMissionTextDeciv$script',
        'rules.csv#gaDataMissionTextPulsar$script',
        'rules.csv#gaOpMissionText$script',
        'rules.csv#rdsmOfferTextContact$script',
        'rules.csv#rdsmOfferTextContactDeciv$script',
        'rules.csv#gaATGgetScanner5$script',
        'rules.csv#sdtuPostCadenInt2$script',
        'rules.csv#PLLeaveThreatsC2$text',
        'rules.csv#PLLeaveThreatsD$text',
        'rules.csv#SubstrateWeaponsPicked$text',
        'rules.csv#ShroudedHullmodItemRCMantle6$text',
        'rules.csv#ShroudedHullmodItemRCTH4$text',
        'rules.csv#ShroudedHullmodItemRCL5$text',
        'rules.csv#gh_deployGateSel$text',
        # second40 / third40 / fourth40 held locks overlapping B7
        'rules.csv#BFINaskConflicts$text',
        'rules.csv#tut_mainGetDataEBurn$text',
        'rules.csv#lppVolturnOfficialBribe2$text',
        'rules.csv#lppVolturnOfficialBribe2offer1k$text',
        'rules.csv#igr_offerBribeSelNotEnough$text',
        'rules.csv#BFFImmBornDoRaid2$text',
        'rules.csv#BFFIonBoardYarb3$text',
        'rules.csv#BFFIonBoardYarbStart$text',
        'rules.csv#BFFItalkToEngineer12$text',
        'rules.csv#BFINaskConflicts2$text',
        'rules.csv#BFINaskCredits$text',
        'rules.csv#BFINremindReward$text',
        'rules.csv#LKEmazQMTryYaribayA3$text',
        'rules.csv#LKEmazalotFreebieAdvance2$text',
        'rules.csv#cTap_printEffect$text',
        'rules.csv#generic_refuseToDealKnownInhospitable$text',
        'rules.csv#igr_greetingTOn$text',
        'rules.csv#ise_greetingTOn$text',
        'rules.csv#ise_offerBribeSelNotEnough$text',
        'rules.csv#lkeChalcedonBarBribeWalk$text',
        'rules.csv#lkeChalcedonBarBribeWalkB$text',
        'rules.csv#lkeJaspisStart$text',
        'rules.csv#lkeMazBarAgentRespArchcurate$text',
        'rules.csv#lkeMazBarAgentRespSiyavong4$text',
        'rules.csv#lkeMazBarFineEyeContact$text',
        'rules.csv#lppBeholderShrineOfferingEnough$text',
        'rules.csv#lppBeholderShrineOfferingNotEnough$text',
        'rules.csv#mercs_leavingInitial$text',
        'rules.csv#mpm_greetingNeedTOff$text',
        'rules.csv#scavBuyHTDataSel2$text',
        'rules.csv#tOffCargoScanClean$text',
        'rules.csv#tut_mainContactProbe3$text',
        'rules.csv#tut_mainContactStabilized2$text',
        'rules.csv#tut_mainGetDataGoDark$text',
    }
)


def parse_highlight_line(line: str) -> tuple[str, list[str]] | None:
    """Parse a single Highlight/SetTextHighlights line into (command, tokens)."""
    m = _HL_LINE_RE.match(line)
    if m is None:
        return None
    cmd = m.group(2)
    rest = m.group(4)
    tokens: list[str] = []
    pos = 0
    while pos < len(rest):
        while pos < len(rest) and rest[pos] in ' \t':
            pos += 1
        if pos >= len(rest):
            break
        am = _ARG_RE.match(rest, pos)
        if am is None or am.end() <= pos:
            return None
        if am.group(1) is not None:
            val = am.group(1)
        elif am.group(2) is not None:
            val = am.group(2)
        else:
            val = am.group(3)
        tokens.append(val.replace('\\"', '"'))
        pos = am.end()
    return (cmd, tokens) if tokens else None


def parse_highlight_tokens(script: str) -> list[str]:
    """Extract all highlight argument strings in appearance order from a script."""
    tokens: list[str] = []
    for line in script.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith('#'):
            continue
        parsed = parse_highlight_line(line)
        if parsed is not None:
            tokens.extend(parsed[1])
    return tokens


def highlight_script_error(before: str, after: str) -> str | None:
    """Ensure a script edit changes only Highlight/SetTextHighlights arguments."""
    if not after.strip():
        return 'EMPTY_SCRIPT'
    if NON_UTF8_ESCAPE_RE.search(after):
        return 'NON_UTF8_BYTE'
    if '{' in after or '}' in after:
        return 'CURLY_BRACES_IN_SCRIPT'

    before_lines = before.splitlines()
    after_lines = after.splitlines()
    if len(before_lines) != len(after_lines):
        return f'SCRIPT_LINE_COUNT_DIFF({len(before_lines)}!={len(after_lines)})'

    if before == after:
        return 'UNCHANGED_SCRIPT'

    changed_hl_lines = 0
    for b_line, a_line in zip(before_lines, after_lines, strict=True):
        if b_line == a_line:
            continue
        b_parsed = parse_highlight_line(b_line)
        a_parsed = parse_highlight_line(a_line)
        if b_parsed is None or a_parsed is None:
            return f'NON_HIGHLIGHT_LINE_MODIFIED({b_line!r}->{a_line!r})'
        b_cmd, b_tokens = b_parsed
        a_cmd, a_tokens = a_parsed
        if b_cmd != a_cmd:
            return f'HIGHLIGHT_CMD_MISMATCH({b_cmd}!={a_cmd})'
        if len(b_tokens) != len(a_tokens):
            return f'HIGHLIGHT_TOKEN_COUNT_DIFF({len(b_tokens)}!={len(a_tokens)})'
        if Counter(VARIABLE.findall(b_line)) != Counter(VARIABLE.findall(a_line)):
            return 'HIGHLIGHT_VARIABLE_MISMATCH'
        b_indent = b_line[: len(b_line) - len(b_line.lstrip(' \t'))]
        a_indent = a_line[: len(a_line) - len(a_line.lstrip(' \t'))]
        if b_indent != a_indent:
            return 'HIGHLIGHT_INDENT_MODIFIED'
        changed_hl_lines += 1

    if changed_hl_lines == 0:
        return 'NO_HIGHLIGHT_LINE_CHANGED'
    return None


def approved_entry_error(entry: dict[str, Any], stock_value: str) -> str | None:
    """Validate one approved manifest entry against stock rules.csv value."""
    field = entry['field']
    translation = entry['translation']
    if NON_UTF8_ESCAPE_RE.search(translation):
        return 'NON_UTF8_IN_TRANSLATION'
    if '{' in translation or '}' in translation:
        return 'CURLY_BRACES_IN_TRANSLATION'

    actual_non_utf8 = len(NON_UTF8_ESCAPE_RE.findall(stock_value))
    if actual_non_utf8 != entry['non_utf8_bytes']:
        return f'NON_UTF8_COUNT_MISMATCH({actual_non_utf8}!={entry["non_utf8_bytes"]})'
    if _normalize_inventory_source(stock_value) != entry['inv_source']:
        return 'INVENTORY_SOURCE_MISMATCH'

    if field == 'text':
        err = check_rule_text(stock_value, translation)
        if err is not None:
            return err
        return None
    if field == 'script':
        return highlight_script_error(stock_value, translation)
    return f'UNSUPPORTED_FIELD({field})'


def load_manifest(path: Path = MANIFEST_PATH) -> dict[str, Any]:
    """Load and validate structural invariants of the B7 manifest."""
    data: dict[str, Any] = json.loads(path.read_text(encoding='utf-8'))
    if data.get('group') != EXPECTED_GROUP:
        raise ValueError(f'Unexpected manifest group: {data.get("group")!r}')
    if data.get('target_path') != TARGET_PATH:
        raise ValueError(f'Unexpected target_path: {data.get("target_path")!r}')

    entries: list[dict[str, Any]] = data['entries']
    if len(entries) != EXPECTED_TOTAL:
        raise ValueError(f'Expected {EXPECTED_TOTAL} entries, got {len(entries)}')

    keys = [e['key'] for e in entries]
    if len(set(keys)) != len(keys):
        raise ValueError('Duplicate keys detected in manifest')

    approved = [e for e in entries if e['disposition'] == 'approved']
    held = [e for e in entries if e['disposition'] == 'held']
    if len(approved) != EXPECTED_APPROVED or len(held) != EXPECTED_HELD:
        raise ValueError(
            f'Unexpected counts: approved={len(approved)}, held={len(held)}'
        )

    for entry in approved:
        if entry['key'] in KNOWN_EXTERNAL_LOCKED_KEYS:
            raise ValueError(f'Approved key is externally locked: {entry["key"]}')
        if not isinstance(entry.get('translation'), str):
            raise ValueError(f'Missing translation on approved {entry["key"]}')

    return data


def build_approvals(
    manifest: dict[str, Any],
    stock_table: dict[str, dict[str, str]],
) -> dict[str, list[Approval]]:
    """Build per-column Approval lists validated against stock rules.csv."""
    by_col: dict[str, list[Approval]] = {'text': [], 'script': []}
    for entry in manifest['entries']:
        if entry['disposition'] != 'approved':
            continue
        rid = entry['rule_id']
        field = entry['field']
        if rid not in stock_table:
            raise ValueError(f'Rule missing from stock rules.csv: {rid}')
        stock_value = stock_table[rid][field]
        err = approved_entry_error(entry, stock_value)
        if err is not None:
            raise ValueError(f'{entry["key"]}: {err}')
        by_col[field].append(
            Approval(
                key=entry['key'],
                rule_id=rid,
                source=stock_value,
                translation=entry['translation'],
            )
        )
    return by_col


def verify_exclusions(
    manifest: dict[str, Any],
    batch_candidates_path: Path | None = None,
    locked_keys: set[str] | frozenset[str] | None = None,
) -> None:
    """Verify exact B7 coverage and zero overlap with B6/B8/B10 or external locks."""
    entries = manifest['entries']
    manifest_keys = {e['key'] for e in entries}
    approved_keys = {e['key'] for e in entries if e['disposition'] == 'approved'}

    if batch_candidates_path is not None:
        batch_data = json.loads(batch_candidates_path.read_text(encoding='utf-8'))
        b7_items = batch_data[EXPECTED_GROUP]['items']
        b7_keys = {item['key'] for item in b7_items}
        b7_rids = {item['rule_id'] for item in b7_items}
        if manifest_keys != b7_keys:
            raise ValueError('Manifest key set differs from B7 in batch_candidates')
        for name, block in batch_data.items():
            if not isinstance(block, dict) or 'items' not in block:
                continue
            if any(name.startswith(prefix) for prefix in ('B6', 'B8', 'B10')):
                other_keys = {item['key'] for item in block['items']}
                other_rids = {item['rule_id'] for item in block['items']}
                if manifest_keys & other_keys or b7_rids & other_rids:
                    raise ValueError(f'Overlap with excluded group {name}')

    locks = KNOWN_EXTERNAL_LOCKED_KEYS if locked_keys is None else locked_keys
    if overlap := (approved_keys & set(locks)):
        raise ValueError(f'Approved keys overlap locked keys: {sorted(overlap)}')


def verify_overlay(
    base_table: dict[str, dict[str, str]],
    overlay_table: dict[str, dict[str, str]],
    manifest: dict[str, Any],
) -> None:
    """Assert overlay edits only approved cells, keeping sibling columns free."""
    if set(base_table) != set(overlay_table):
        raise ValueError('Rule ID set changed between base and overlay')

    approved_map = {
        (e['rule_id'], e['field']): e['translation']
        for e in manifest['entries']
        if e['disposition'] == 'approved'
    }
    held_pairs = {
        (e['rule_id'], e['field'])
        for e in manifest['entries']
        if e['disposition'] == 'held'
    }

    for (rid, field), expected in approved_map.items():
        if overlay_table[rid][field] != expected:
            raise ValueError(f'{rid}${field}: overlay does not match approved text')

    for rid, base_row in base_table.items():
        over_row = overlay_table[rid]
        if set(base_row) != set(over_row):
            raise ValueError(f'{rid}: column set changed in overlay')
        for col, base_val in base_row.items():
            if (rid, col) in approved_map:
                continue
            if normalize(over_row[col]) != normalize(base_val):
                tag = 'HELD_B7_CELL' if (rid, col) in held_pairs else 'NON_TARGET_CELL'
                raise ValueError(f'{tag} modified unexpectedly: {rid}${col}')


def verify_audit_overlay(
    inventory: Mapping[tuple[str, str, str], Candidate],
    stock: Mapping[str, Mapping[str, str]],
    overlay: Mapping[str, Mapping[str, str]],
    receipts: set[tuple[str, str, str]],
) -> bool:
    """Allow the pre-batch layer, or the complete batch with its verified partners."""
    entries = [e for e in load_manifest()['entries'] if e['disposition'] == 'approved']
    required = {('csv', RULES, e['key']) for e in entries}
    if not required & receipts:
        return False
    if not required <= receipts:
        raise ValueError('B7 配对写入回执不完整')
    for e in entries:
        rid, field = e['rule_id'], e['field']
        key = ('csv', RULES, e['key'])
        row = inventory[key]
        raw = stock[rid][field]
        if (
            e['key'] != f'rules.csv#{rid}${field}'
            or row.source != row.target
            or row.source != e['inv_source']
            or row.translation != e['translation']
            or overlay[rid][field] != row.translation
            or approved_entry_error(e, raw)
        ):
            raise ValueError(f'B7 {key}: 核准原译或目标变化')
        if any(
            stock[rid][c] != overlay[rid][c]
            for c in ('id', 'trigger', 'conditions', 'notes')
        ):
            raise ValueError(f'B7 {rid}: 控制字段变化')
        other = 'script' if field == 'text' else 'text'
        partner = ('csv', RULES, f'rules.csv#{rid}${other}')
        if e['partner_state'] == 'unchanged_no_inv':
            if partner in receipts or overlay[rid][other] != stock[rid][other]:
                raise ValueError(f'B7 {rid}: 原版配对发生变化')
        elif (
            partner not in receipts
            or overlay[rid][other] != inventory[partner].translation
        ):
            raise ValueError(f'B7 {rid}: 缺失已验证配对或内容变化')
    return True
