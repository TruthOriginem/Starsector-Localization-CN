"""Compare Caden native scene controls while allowing translated labels."""

import argparse
import json
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('logs', type=Path)
    args = parser.parse_args()
    stock, baseline, candidate = (
        json.loads((args.logs / f'native-{mode}.json').read_text(encoding='utf-8'))
        for mode in ('stock', 'baseline', 'candidate')
    )
    assert (
        stock['loadedCadenOpenComm']
        == baseline['loadedCadenOpenComm']
        == candidate['loadedCadenOpenComm']
    )
    assert len(stock['loadedCadenOpenComm']) == 6
    assert (
        stock['scenes'].keys()
        == baseline['scenes'].keys()
        == candidate['scenes'].keys()
    )
    assert len(stock['scenes']) == 12
    for key in stock['scenes']:
        s, b, c = (x['scenes'][key] for x in (stock, baseline, candidate))
        for field in (
            'winner',
            'downstream',
            'endMode',
            'secondaryWinner',
            'shortcuts',
        ):
            assert s[field] == b[field] == c[field], (key, field)
        assert (
            s['greetingOptions'].keys()
            == b['greetingOptions'].keys()
            == c['greetingOptions'].keys()
        )
        assert b == c, key
    print(
        'PASS 12 Caden scenes: controls and option IDs match; baseline/candidate equal'
    )


if __name__ == '__main__':
    main()
