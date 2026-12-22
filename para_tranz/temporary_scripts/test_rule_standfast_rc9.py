"""Unit tests for the portable RC9 Standfast retirement & relocation guards."""

from __future__ import annotations

import tempfile
import unittest
import zipfile
from pathlib import Path

from para_tranz.temporary_scripts import rule_standfast_rc9 as target
from para_tranz.temporary_scripts.audit_rc9_data_dispositions import (
    STANDFAST_RETIRED_RULES,
    STANDFAST_VSDC_RULES,
    rule_key,
    verify_rule_receipts,
    verify_standfast_retirement,
)


def _row(
    rid: str,
    trigger: str = 'Test',
    conditions: str = '',
    script: str = '',
    text: str = '',
    options: str = '',
) -> dict[str, str]:
    return {
        'id': rid,
        'trigger': trigger,
        'conditions': conditions,
        'script': script,
        'text': text,
        'options': options,
        'notes': '',
    }


def _make_base_rows() -> dict[str, dict[str, str]]:
    rows: dict[str, dict[str, str]] = {rid: _row(rid) for rid in STANDFAST_VSDC_RULES}
    rows['convOptionLeave'] = _row(
        'convOptionLeave',
        trigger='PopulateOptions',
        options='100:cutCommLink:切断通讯链接',
    )
    rows['convOptionLeavePolite'] = _row(
        'convOptionLeavePolite',
        trigger='PopulateOptions',
        options='100:cutCommLinkPolite:切断通讯链接',
    )
    rows['convEndPolite'] = _row('convEndPolite', trigger='DialogOptionSelected')
    rows['greetingStandfastDefault'] = _row(
        'greetingStandfastDefault',
        trigger='PickGreeting',
        text='The relays.\n\nNonetheless, Standfast appears.',
    )
    rows['greetingStandfastSDcom'] = _row(
        'greetingStandfastSDcom',
        trigger='PickGreeting',
        script='BeginConversation standfast\nFireAll PopulateOptions',
        text='The relays.\n\nNonetheless, Standfast appears.',
        options='0:cutCommLinkPolite:Cut the comm link',
    )
    return rows


class StandfastGuardTests(unittest.TestCase):
    def test_receipted_shared_text_only(self) -> None:
        stock = _make_base_rows()
        overlay = {k: dict(v) for k, v in stock.items()}
        overlay['convEndPolite']['text'] = '译文'
        receipt = {rule_key('convEndPolite', 'text')}
        verify_rule_receipts(stock, overlay, receipt)
        verify_standfast_retirement(stock, overlay, receipts=receipt)
        for receipts in (None, {rule_key('convEndPolite', 'options')}):
            with self.assertRaisesRegex(ValueError, 'convEndPolite 状态异常'):
                verify_standfast_retirement(stock, overlay, receipts=receipts)
        with self.assertRaisesRegex(ValueError, '规则字段与回执不符'):
            verify_rule_receipts(stock, overlay, {rule_key('convEndPolite', 'options')})
        overlay['convEndPolite']['conditions'] = 'changed'
        with self.assertRaisesRegex(ValueError, 'convEndPolite 状态异常'):
            verify_standfast_retirement(stock, overlay, receipts=receipt)

    def test_verify_standfast_retirement_accepts_clean_and_rejects_drift(self) -> None:
        stock = _make_base_rows()
        overlay = {k: dict(v) for k, v in stock.items()}
        with tempfile.TemporaryDirectory() as tmp:
            core = Path(tmp)
            api_jar = core / 'starfarer.api.jar'
            with zipfile.ZipFile(api_jar, 'w') as zf:
                zf.writestr(
                    'com/fs/starfarer/api/impl/campaign/rulecmd/salvage/MarketCMD.class',
                    b'clean-class-bytes',
                )
            verify_standfast_retirement(stock, overlay, core_dir=core)

            bad_vsdc = {k: dict(v) for k, v in overlay.items()}
            bad_vsdc[STANDFAST_VSDC_RULES[0]]['text'] = 'modified'
            with self.assertRaisesRegex(ValueError, 'VSDC 规则被意外修改'):
                verify_standfast_retirement(stock, bad_vsdc, core_dir=core)

            bad_retired = {k: dict(v) for k, v in overlay.items()}
            bad_retired[STANDFAST_RETIRED_RULES[0]] = _row(STANDFAST_RETIRED_RULES[0])
            with self.assertRaisesRegex(ValueError, '旧 Standfast 捐赠规则仍加载'):
                verify_standfast_retirement(stock, bad_retired, core_dir=core)

            bad_sig = {k: dict(v) for k, v in overlay.items()}
            bad_sig['convEndPolite']['script'] = 'FireBest StandfastOfferingOptionCheck'
            with self.assertRaisesRegex(ValueError, '旧 Standfast 捐赠标识符'):
                verify_standfast_retirement(stock, bad_sig, core_dir=core)

            with zipfile.ZipFile(api_jar, 'w') as zf:
                zf.writestr(
                    'com/fs/starfarer/api/impl/campaign/rulecmd/salvage/MarketCMD.class',
                    b'contains assistVolturnInsurgents method',
                )
            with self.assertRaisesRegex(ValueError, 'assistVolturnInsurgents'):
                verify_standfast_retirement(stock, overlay, core_dir=core)

    def test_build_candidate_texts_splits_paragraph_and_preserves_option(self) -> None:
        stock = _make_base_rows()
        rc8_loc = {
            'greetingStandfastDefault': _row(
                'greetingStandfastDefault',
                text='通过受损的中继设备一样。不论如何，Standfast 出现了。',
            ),
            'greetingStandfastDiktat': _row(
                'greetingStandfastDiktat',
                text='通过受损的中继设备一样。不论如何，Standfast 冷冷地说道。',
                options='0:cutCommLinkPolite:切断通讯链接',
            ),
        }
        a_def, a_sd_t, a_sd_o = target.build_candidate_texts(rc8_loc, stock)
        self.assertEqual(a_def.key, 'rules.csv#greetingStandfastDefault$text')
        self.assertIn('设备一样。\n\n不论如何，', a_def.translation)
        self.assertEqual(a_sd_t.key, 'rules.csv#greetingStandfastSDcom$text')
        self.assertIn('设备一样。\n\n不论如何，', a_sd_t.translation)
        self.assertEqual(a_sd_o.key, 'rules.csv#greetingStandfastSDcom$options')
        self.assertEqual(a_sd_o.translation, '0:cutCommLinkPolite:切断通讯链接')


if __name__ == '__main__':
    unittest.main()
