"""Rehome two old Horus Yaribay captions without changing RC9 routing."""

import argparse
import json
import shutil
from pathlib import Path
from tempfile import gettempdir

from .migrate_nonrule_followup import require
from .rule_body_display_overlay_rc9 import verify_readback, write_json
from .rule_body_firebest50 import files_in
from .rule_body_firebest_handoff_rc9 import ROOT, read_ledger
from .rule_data_guards import check_options, rule_rows
from .rule_options_first_batch import RULES, Approval, apply_batch, read_rules_file

MOVED = {
    'YaribayFollowup': 'YaribayDaudFollowup',
    'HYaribayTalkAboutReynardOption': 'HorusTalkAboutReynardOption',
}
WITNESS = Path(__file__).with_name('rule_yaribay_options_rc9.json')


def write_layer(
    baseline: Path, stock: Path, output: Path, reviewed_jars: Path
) -> tuple[int, int]:
    baseline, stock, output = (p.resolve() for p in (baseline, stock, output))
    core = stock.parents[2]
    temp = Path(gettempdir()).resolve()
    require(
        output != temp
        and output.is_relative_to(temp)
        and not output.exists()
        and not any(output.is_relative_to(p) for p in (baseline, ROOT, core)),
        '输出须为仓库和输入之外的全新 TEMP 目录',
    )
    require(stock == core / RULES, '须指定原版核心目录内的 rules.csv')
    tree = baseline / 'overlay'
    files = files_in(tree)
    previous = tree / RULES
    raw_stock, raw_before = map(read_rules_file, (stock, previous))
    stock_rows, before_rows = map(rule_rows, (raw_stock, raw_before))
    old_rows, donor_rows = (
        rule_rows(read_rules_file(ROOT / name / RULES))
        for name in ('original', 'localization')
    )
    frozen = json.loads(WITNESS.read_text(encoding='utf-8'))
    approvals = []
    for old, new in MOVED.items():
        [move] = [
            m for m in frozen['moves'] if m['old'][2] == f'rules.csv#{old}$options'
        ]
        key = f'rules.csv#{new}$options'
        require(move['target'][2] == key, f'{old}：旧锚与冻结目标不符')
        english, chinese = move['english'], move['chinese']
        prefix = f'{move["priority"]}:'
        require(
            old not in stock_rows
            and old not in before_rows
            and old_rows[old] == frozen['rc8_rows'][old]
            and english == prefix + old_rows[old]['options']
            and chinese == prefix + donor_rows[old]['options'],
            f'{old}：旧键、原文或译文与冻结证据不符',
        )
        require(
            stock_rows[new] == frozen['rc9_rows'][new]
            and before_rows[new] == stock_rows[new],
            f'{new}：目标字段或上下文偏离冻结原版',
        )
        reason = check_options(english, chinese)
        require(reason is None, f'{new}：{reason}')
        approvals.append(Approval(key, new, english, chinese))
    keys = {a.key for a in approvals} | {f'rules.csv#{old}$options' for old in MOVED}
    ledger = read_ledger(baseline, files, keys)
    patched, changes, already = apply_batch(raw_before, raw_stock, approvals)
    require(not already and len(changes) == len(MOVED), '并非两条全新的迁位写入')
    target = output / 'overlay'
    output.mkdir(parents=True, exist_ok=False)
    shutil.copytree(tree, target)
    dest = target / RULES
    dest.write_bytes(patched.encode('utf-8', 'surrogateescape'))
    after = files_in(target)
    require(
        files.keys() == after.keys()
        and {k for k, p in files.items() if p.read_bytes() != after[k].read_bytes()}
        == {RULES},
        '输出文件集或非规则文件发生变化',
    )
    fields = output / 'approved-fields.tsv'
    fields.write_text(
        ''.join(f'{new}\toptions\n' for new in MOVED.values()),
        encoding='utf-8',
        newline='\n',
    )
    log = verify_readback(core, previous, dest, fields, reviewed_jars.resolve())
    (output / 'native-readback.log').write_text(log, encoding='utf-8')
    delta = [['csv', RULES, c.key, 'verified_write'] for c in changes]
    write_json(output / 'result.json', delta)
    write_json(output / 'verified-mapped.json', ledger + delta)
    print(log.strip())
    return len(delta), len(ledger) + len(delta)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('baseline', 'stock', 'output', 'reviewed-jars'):
        parser.add_argument(f'--{name}', required=True, type=Path)
    args = parser.parse_args()
    new, total = write_layer(args.baseline, args.stock, args.output, args.reviewed_jars)
    print(f'已验证 {new} 条迁位；合计 {total} 个写入回执。')


if __name__ == '__main__':
    main()
