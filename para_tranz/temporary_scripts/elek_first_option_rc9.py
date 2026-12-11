"""Exact reviewed option and entry-route witnesses for Elek #13089."""

import csv
import json
from pathlib import Path

OLD_ID = 'gaDHOvisitElekIntroz'
RID = 'gaDHOvisitElekIntroArrayFirst'
EN = (
    'gaDHO_visitElekIntro2y:"I\'m $playerName. '
    'I found your modified sensor array on the Fringe."'
)
ZH = (
    'gaDHO_visitElekIntro2y:"我是 $playerName，'
    '我在边缘星区找到了你那个改装过的传感器阵列。"'
)
ROUTES = (RID, 'gaDHOvisitElekIntroMetz', 'gaDHOvisitElekIntroRejected')


def route_witness() -> dict[str, tuple[dict[str, str], dict[str, str]]]:
    path = Path(__file__).with_name('rule_gadho_visit_elek_rc9.tsv')
    with path.open(encoding='utf-8', newline='') as handle:
        rows = csv.DictReader(handle, delimiter='\t')
        result = {
            row['id']: (
                json.loads(row['stock_json']),
                json.loads(row['baseline_display_json']),
            )
            for row in rows
            if row['id'] in ROUTES
        }
    if set(result) != set(ROUTES) or result[RID][0]['options'] != EN:
        raise ValueError('Elek 分流见证缺失或原文漂移')
    return result
