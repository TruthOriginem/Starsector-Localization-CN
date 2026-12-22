import csv
import io
import json
import sys
from pathlib import Path

repo = Path.cwd()
sys.path[:0] = [str(repo), str(repo / 'para_tranz')]
from para_tranz.temporary_scripts.rule_data_guards import rule_rows  # noqa: E402
from para_tranz.temporary_scripts.rule_options_first_batch import read_rules_file  # noqa: E402

d = Path(__file__).resolve().parent
p = Path(json.loads((d / 'anchors-start.json').read_text(encoding='utf-8'))['layer'])
receipt = json.loads((p / 'changes.json').read_text(encoding='utf-8-sig'))['writes']
base = rule_rows(read_rules_file(p / 'overlay/data/campaign/rules.csv'))
candidate = rule_rows(read_rules_file(d / 'candidate/overlay/data/campaign/rules.csv'))
targets = {
    'rules.csv#kdKantaAudienceInGAATG$options',
    'rules.csv#kdKantaAudience1Bluffs$options',
}
assert len(receipt) == 2039
keys = [x['key'] for x in receipt]
assert len(set(keys)) == 2039
assert not (targets & set(keys)), targets & set(keys)
for x in receipt:
    after = next(csv.reader(io.StringIO(x['after'], newline=''), strict=True))
    assert len(after) == 1
    expected = after[0].replace('\r\n', '\n').replace('\r', '\n')
    assert base[x['id']][x['field']] == expected, x['key']
    assert candidate[x['id']][x['field']] == expected, x['key']
print(
    'PASS 2039 unique receipt keys: both target keys unoccupied; '
    'every receipt after-value matches current overlay and candidate'
)
