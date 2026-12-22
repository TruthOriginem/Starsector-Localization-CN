"""Write the exact three-way rules.csv field diff for Volturn #1736/#1737."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from para_tranz.temporary_scripts.migrate_data_batch import RULES
from para_tranz.temporary_scripts.migrate_nonrule_followup import require
from para_tranz.temporary_scripts.rule_data_guards import rule_rows
from para_tranz.temporary_scripts.rule_options_first_batch import read_rules_file

HERE = Path(__file__).resolve().parent
DISPLAY_FIELDS = {'text', 'options', 'script'}
VOLTURN_SITES = {
    ('lppVolturnShrineOption', 'options'),
    ('lppVolturnShrineOptionAgain', 'options'),
}


def _write_sites(path: Path, sites: list[tuple[str, str]]) -> None:
    with path.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.writer(stream, delimiter='\t', lineterminator='\n')
        for rid, field in sites:
            writer.writerow([rid, field])


def main() -> None:
    anchors = json.loads((HERE / 'anchors.json').read_text(encoding='utf-8'))
    stock = rule_rows(read_rules_file(Path(anchors['stock'])))
    base = rule_rows(read_rules_file(Path(anchors['layer']) / 'overlay' / RULES))
    cand = rule_rows(read_rules_file(HERE / 'candidate' / 'overlay' / RULES))
    require(
        len(stock) == len(base) == len(cand) == 10627
        and list(stock) == list(base) == list(cand),
        '10,627 条规则 ID 或顺序不一致',
    )
    count = 0
    stock_base_sites: list[tuple[str, str]] = []
    stock_cand_sites: list[tuple[str, str]] = []
    with (HERE / 'stock-baseline-candidate-diff.tsv').open(
        'w', encoding='utf-8', newline=''
    ) as stream:
        writer = csv.writer(stream, delimiter='\t', lineterminator='\n')
        writer.writerow(
            ['id', 'field', 'stock_json', 'baseline_json', 'candidate_json']
        )
        for rid in stock:
            for field in stock[rid]:
                s_val, b_val, c_val = (
                    stock[rid][field],
                    base[rid][field],
                    cand[rid][field],
                )
                if s_val != b_val:
                    require(
                        field in DISPLAY_FIELDS,
                        f'stock->baseline 出现非显示字段差异：{rid}.{field}',
                    )
                    stock_base_sites.append((rid, field))
                if s_val != c_val:
                    require(
                        field in DISPLAY_FIELDS,
                        f'stock->candidate 出现非显示字段差异：{rid}.{field}',
                    )
                    stock_cand_sites.append((rid, field))
                if s_val != b_val or b_val != c_val:
                    writer.writerow(
                        [
                            rid,
                            field,
                            *(
                                json.dumps(v, ensure_ascii=True)
                                for v in (s_val, b_val, c_val)
                            ),
                        ]
                    )
                    count += 1
    base_set = set(stock_base_sites)
    cand_set = set(stock_cand_sites)
    require(
        base_set <= cand_set and cand_set - base_set == VOLTURN_SITES,
        'stock->candidate 与 stock->baseline 的站点差必须恰为 Volturn #1736/#1737',
    )
    _write_sites(HERE / 'stock-baseline-sites.tsv', stock_base_sites)
    _write_sites(HERE / 'stock-candidate-sites.tsv', stock_cand_sites)
    print(
        f'PASS exact three-way field diff: {count} fields '
        f'(stock->baseline {len(stock_base_sites)}, '
        f'stock->candidate {len(stock_cand_sites)})'
    )


if __name__ == '__main__':
    main()
