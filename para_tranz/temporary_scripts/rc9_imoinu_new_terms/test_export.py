"""Isolated unit tests for RC9 Imoinu cluster verification and stage:0 export."""

from __future__ import annotations

import csv
import io
import json
import shutil
import tempfile
import unittest
import uuid
from copy import deepcopy
from pathlib import Path

from para_tranz.temporary_scripts.export_rc9_new_rule_terms import (
    FIELDS as BASE_FIELDS,
)
from para_tranz.temporary_scripts.rc9_imoinu_new_terms.export import (
    ExportRejected,
    _existing_base_export_keys,
    export_imoinu_terms,
)
from para_tranz.temporary_scripts.rc9_imoinu_new_terms.manifest import (
    ALREADY_COVERED_KEYS,
    DEV_DISPLAY_KEYS,
    NEW_VISIBLE_SPECS,
    NON_DISPLAY_CONTROL_KEYS,
    OLD_CONTROL_SOURCES,
    REUSABLE_LEGACY_SPECS,
    SHADOWED_GREETING_SPECS,
)

CSV_COLUMNS = ('id', 'trigger', 'conditions', 'script', 'text', 'options', 'notes')


def _read_csv_list(path: Path) -> list[dict[str, str]]:
    with path.open(encoding='utf-8', newline='') as stream:
        return list(csv.DictReader(stream))


def _write_rules_csv(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=CSV_COLUMNS, lineterminator='\n')
    writer.writeheader()
    for row in rows:
        full = {col: row.get(col, '') for col in CSV_COLUMNS}
        writer.writerow(full)
    path.write_text(buf.getvalue(), encoding='utf-8', newline='')


def _read_rules_dict(path: Path) -> dict[str, dict[str, str]]:
    with path.open(encoding='utf-8', newline='') as stream:
        return {
            r['id']: r
            for r in csv.DictReader(stream)
            if r.get('id') and not r['id'].startswith('#')
        }


def _build_fixture(root: Path) -> tuple[Path, Path, Path, Path]:
    repo = root / 'repo'
    core = root / 'core'
    candidate = root / 'candidate'
    audit = root / 'audit'

    # Minimal RC8 rules needed for donor verification & stage:5 control checks.
    rc8_rows: list[dict[str, str]] = [
        {
            'id': 'convOptionLeave',
            'trigger': 'PopulateOptions',
            'options': 'cutCommLink:Cut the comm link',
        },
        {
            'id': 'ImoinuUmbraGreeting',
            'trigger': 'PickGreeting',
            'text': 'After a short wait.\n\n"Death to Andrada," she says.',
        },
        {
            'id': 'ImoinuUmbraGreetingSupplied',
            'trigger': 'PickGreeting',
            'text': 'After a short wait.\n\n"Captain $playerName, good to see you."',
        },
        {
            'id': 'ImoinuUmbraGreeting2',
            'trigger': 'PickGreeting',
            'text': '"Back again."\nOR\n"Didn\'t you just comms?"',
        },
        {
            'id': 'ImoinuUmbraGreetingSupplied2',
            'trigger': 'PickGreeting',
            'text': '"Back again nice."\nOR\n"Well, out with it."',
        },
        {
            'id': 'ImoinuKatoSDcomConfront2',
            'trigger': 'DialogOptionSelected',
            'conditions': '$option == imoinuKato_SDcomConfront2',
            'text': 'Old SDcom text.',
        },
        {
            'id': 'ImoinuKatoUmbraSupported',
            'trigger': 'PopulateOptions',
            'conditions': '$id == imoinu_kato',
            'options': 'imoinuUmbra_offerHelp:"Old offer help."',
        },
        {
            'id': 'ImoinuUmbraMacarioHubSelA',
            'trigger': 'DialogOptionSelected',
            'options': 'imoinuUmbra_sayAndrada4b:Continue',
        },
        {
            'id': 'ImoinuKantoUmbraSaluteLiar',
            'trigger': 'DialogOptionSelected',
            'conditions': (
                '$option == imoinuKato_saySalute\n$player.sdtu_liedToImoinuAboutAgent'
            ),
            'text': 'Pathetic attempt to ingratiate yourself.',
            'options': (
                'imoinuKato_sayMother:"No idea."\n'
                'imoinuKato_sayMotherB:"Paid for this?"'
            ),
        },
        {
            'id': 'imoinuUmbraGoBackB',
            'trigger': 'DialogOptionSelected',
            'text': 'She nods.',
        },
        {
            'id': 'imoinuUmbraOfferHelpTooSoon',
            'trigger': 'DialogOptionSelected',
            'script': OLD_CONTROL_SOURCES['imoinuUmbraOfferHelpTooSoon'],
            'text': 'Old too soon text.',
        },
        {
            'id': 'imoinuUmbraOfferHelp',
            'trigger': 'DialogOptionSelected',
            'options': 'imoinuUmbra_offerHelpBack:"Maybe another time."',
            'text': 'Old offer help body.',
        },
        {
            'id': 'imoinuUmbraOfferHelpSupplies',
            'trigger': 'DialogOptionSelected',
            'script': OLD_CONTROL_SOURCES['imoinuUmbraOfferHelpSupplies'],
            'text': 'Old supplies text.',
        },
        {
            'id': 'imoinuUmbraOfferHelpWeapons',
            'trigger': 'DialogOptionSelected',
            'script': OLD_CONTROL_SOURCES['imoinuUmbraOfferHelpWeapons'],
            'text': 'Old weapons text.',
        },
    ]
    loc_rows: list[dict[str, str]] = [
        {**r, 'text': '旧译正文' if r.get('text') else ''} for r in rc8_rows
    ]
    for r in loc_rows:
        if r['id'] == 'convOptionLeave':
            r['options'] = 'cutCommLink:切断通讯链接'
        elif r['id'] == 'ImoinuUmbraMacarioHubSelA':
            r['options'] = 'imoinuUmbra_sayAndrada4b:继续'
        elif r['id'] == 'ImoinuKantoUmbraSaluteLiar':
            r['text'] = '可悲的讨好尝试。'
            r['options'] = (
                'imoinuKato_sayMother:"不知道。"\nimoinuKato_sayMotherB:"还有报酬？"'
            )
        elif r['id'] == 'imoinuUmbraGoBackB':
            r['text'] = '她点了点头。'
        elif r['id'] == 'imoinuUmbraOfferHelp':
            r['options'] = 'imoinuUmbra_offerHelpBack:"算了，下次吧。"'
        elif r['id'] == 'ImoinuUmbraGreeting2':
            r['text'] = '"又回来了。"\nOR\n"刚通讯过？"'
        elif r['id'] == 'ImoinuUmbraGreetingSupplied2':
            r['text'] = '"又回来了友好。"\nOR\n"有话直说。"'

    # RC9 stock rules: helper rows + complete Imoinu cluster.
    rc9_rows: list[dict[str, str]] = [
        {
            'id': 'convOptionLeave',
            'trigger': 'PopulateOptions',
            'options': 'cutCommLink:Cut the comm link',
        },
        {
            'id': 'convEnd',
            'trigger': 'DialogOptionSelected',
            'conditions': '$option == cutCommLink',
        },
        {
            'id': 'defaultBackConv',
            'trigger': 'DialogOptionSelected',
            'conditions': '$option == defaultBackConv',
            'script': 'FireAll PopulateOptions',
            'text': 'Back reply.',
        },
        # Cluster start
        {
            'id': 'ImoinuUmbraGreeting',
            'trigger': 'PickGreeting',
            'conditions': '$id == imoinu_kato score:1000\n!$ignorePlayerCommRequests',
            'script': (
                '$contact_printedFirstReturnGreeting = true 0\n'
                'ShowPersonVisual\n'
                'FireBest ImoinuGreeting\n'
                'FireAll PopulateOptions'
            ),
        },
        {
            'id': 'ImoinuGreetDefault',
            'trigger': 'ImoinuGreeting',
            'conditions': '!$global.askoniaStandoffCompleted',
            'text': 'After a short wait.\n\n"Death to Andrada," she says.',
        },
        {
            'id': 'ImoinuGreetDefaultNice',
            'trigger': 'ImoinuGreeting',
            'conditions': '$player.helpedUmbraARC',
            'text': 'After a short wait.\n\n"Captain $playerName, good to see you."',
        },
        {
            'id': 'ImoinuGreetDefaultLiar',
            'trigger': 'ImoinuGreeting',
            'conditions': (
                '$player.sdtu_liedToImoinuAboutAgent\n!$player.helpedUmbraARC'
            ),
            'text': (
                '"$playerName the liar."\nOR\n"The liar returns."\n\n"Waste my time?"'
            ),
        },
        {
            'id': 'ImoinuGreetDefaultAgain',
            'trigger': 'ImoinuGreeting',
            'conditions': '$contact_printedFirstReturnGreeting score:2',
            'text': '"Back again."\nOR\n"Didn\'t you just comms?"',
        },
        {
            'id': 'ImoinuGreetDefaultAgainNice',
            'trigger': 'ImoinuGreeting',
            'conditions': (
                '$contact_printedFirstReturnGreeting score:2\n$player.helpedUmbraARC'
            ),
            'text': '"Back again nice."\nOR\n"Well, out with it."',
        },
        {
            'id': 'ImoinuGreetDefaultSDR',
            'trigger': 'ImoinuGreeting',
            'conditions': (
                '$global.sdse_achillesDeclared\n!$global.askoniaStandoffCompleted'
            ),
            'text': '"Death to all Andradas," she greets.',
        },
        {
            'id': 'ImoinuGreetPostSDR',
            'trigger': 'ImoinuGreeting',
            'conditions': '$global.askoniaStandoffCompleted score:10',
            'text': '"Yeah, what is it?',
        },
        {
            'id': 'ImoinuGreetPostSDRsad',
            'trigger': 'ImoinuGreeting',
            'conditions': (
                '$global.askoniaStandoffCompleted score:10\n$player.helpedUmbraARC'
            ),
            'text': '"Oh. $PlayerName." Tired greeting.',
        },
        {
            'id': 'ImoinuGreetPostSDRhappy',
            'trigger': 'ImoinuGreeting',
            'conditions': '$global.sindrianDiktatCollapsed',
            'text': '"Captain," defiant greeting.',
        },
        {
            'id': 'ImoinuGreetPostSDRblowup',
            'trigger': 'ImoinuGreeting',
            'conditions': '$global.cadenBlowsUpSindria',
            'text': '"$PlayerName," defiant greeting.',
        },
        {
            'id': 'ImoinuKatoSDcomConfront2',
            'trigger': 'DialogOptionSelected',
            'conditions': '$option == imoinuKato_SDcomConfront2',
            'script': '$ignorePlayerCommRequests = true 30\nEndConversation',
            'text': 'RC9 SDcom text.',
        },
        {
            'id': 'ImoinuKatoUmbraSupported',
            'trigger': 'PopulateOptions',
            'conditions': (
                '$id == imoinu_kato\n!$player.imoinuCalledComrade\n'
                '$expressedSupport\n!$wasOffended\n!$global.askoniaStandoffCompleted'
            ),
            'script': 'FireAll ARCsupportedFirstChecks',
            'options': 'imoinuUmbra_offerHelp:"I\'d like to help your cause."',
        },
        {
            'id': 'ImoinuKatoUmbraAnnoyedSupport',
            'trigger': 'PopulateOptions',
            'conditions': (
                '$id == imoinu_kato\n$judged\n!$expressedSupport\n'
                '!$global.askoniaStandoffCompleted\n!$player.imoinuCalledComrade'
            ),
            'script': 'FireAll ARCsupportedFirstChecks',
            'options': 'imoinuUmbra_offerHelp:"Differences aside, provision the ARC."',
        },
        {
            'id': 'ImoinuKatoUmbraSupportedCheckA',
            'trigger': 'ARCsupportedFirstChecks',
            'conditions': (
                '$id == imoinu_kato\n!$player.imoinuCalledComrade\n'
                '$explainedSupportDelay\n!$global.askoniaStandoff'
            ),
            'script': (
                'SetEnabled imoinuUmbra_offerHelp false\n'
                'SetTooltip imoinuUmbra_offerHelp "Wait a month for ARC support."'
            ),
        },
        {
            'id': 'ImoinuKatoUmbraSupportedCheckB',
            'trigger': 'ARCsupportedFirstChecks',
            'conditions': (
                '$id == imoinu_kato\n!$player.imoinuCalledComrade\n'
                '$explainedSupportDelay\n$global.askoniaStandoff'
            ),
            'script': (
                'SetEnabled imoinuUmbra_offerHelp false\n'
                'SetTooltip imoinuUmbra_offerHelp "Wait a couple days for ARC support."'
            ),
        },
        {
            'id': 'ImoinuKatoUmbraSupportedCheckC',
            'trigger': 'ARCsupportedFirstChecks',
            'conditions': (
                '$id == imoinu_kato\n$global.askoniaStandoff\n$gaveSupportRecently'
            ),
            'script': '$gaveSupportRecently = true 1',
        },
        {
            'id': 'ImoinuKatoUmbraAskWhat',
            'trigger': 'PopulateOptions',
            'conditions': '$id == imoinu_kato\n!$saidGensKato',
            'options': 'imoinuKato_askWhatUmbra:"What doing on Umbra?"',
        },
        {
            'id': 'ImoinuKatoUmbraAskWhat2liar',
            'trigger': 'DialogOptionSelected',
            'conditions': '$option == imoinuKato_askWhatUmbra\n$liedAboutSDTUagent',
            'script': '$saidGensKato = true\nFireAll ImoinuKantoUmbraOpts',
            'text': '"Yeah, what of it? Got another blatant lie?"',
        },
        {
            'id': 'ImoinuKatoUmbraOptThrowAwaySel',
            'trigger': 'DialogOptionSelected',
            'conditions': '$option == imoinuKato_ThrowAwaySel',
            'script': '$ignorePlayerCommRequests = true 0\nEndConversation',
            'text': '"Nothing to talk about."',
        },
        {
            'id': 'ImoinuKantoUmbraSaluteLiar',
            'trigger': 'DialogOptionSelected',
            'conditions': (
                '$option == imoinuKato_saySalute\n$player.sdtu_liedToImoinuAboutAgent'
            ),
            'text': 'Pathetic attempt to ingratiate yourself.',
            'options': (
                'imoinuKato_sayMother:"No idea."\n'
                'imoinuKato_sayMotherB:"Paid for this?"'
            ),
        },
        {
            'id': 'ImoinuKantoUmbraSaluteLiarB',
            'trigger': 'DialogOptionSelected',
            'conditions': '$option == imoinuKato_saySalute\n$liedAboutSDTUagent',
            'script': '$judged = true\nAdjustRepActivePerson INHOSPITABLE -1',
            'text': 'Pathetic attempt to ingratiate yourself.',
            'options': (
                'imoinuKato_sayMother:"No idea."\n'
                'imoinuKato_sayMotherB:"Paid for this?"'
            ),
        },
        {
            'id': 'ImoinuKantoUmbraMother1',
            'trigger': 'DialogOptionSelected',
            'conditions': '$option == imoinuKato_sayMother',
            'text': 'Mother reply.',
        },
        {
            'id': 'ImoinuKantoUmbraMother1b',
            'trigger': 'DialogOptionSelected',
            'conditions': '$option == imoinuKato_sayMotherB',
            'text': 'Mother B reply.',
        },
        {'id': '#ImoinuUmbraGoOptB', 'trigger': 'ImoinuUmbraGoOpts'},
        {
            'id': 'imoinuUmbraGoBackB',
            'trigger': 'DialogOptionSelected',
            'conditions': '$option == imoinuUmbra_goBack\n$player.offeredHelpUmbraARC',
            'text': 'She nods.',
        },
        {
            'id': 'imoinuUmbraOfferHelpTooSoon',
            'trigger': 'DialogOptionSelected',
            'conditions': (
                '$option == imoinuUmbra_offerHelp\n'
                '$gaveSupportRecently\n$expressedSupport'
            ),
            'script': (
                'Highlight "month"\n'
                '$explainedSupportDelay = true 0\nFireAll PopulateOptions'
            ),
            'text': 'Takes about a month to distribute.',
        },
        {
            'id': 'imoinuUmbraOfferHelpTooSoonSDR',
            'trigger': 'DialogOptionSelected',
            'conditions': (
                '$option == imoinuUmbra_offerHelp\n$gaveSupportRecently\n'
                '$global.askoniaStandoff\n$expressedSupport'
            ),
            'script': (
                'Highlight "two days"\n'
                '$explainedSupportDelay = true 0\nFireAll PopulateOptions'
            ),
            'text': 'Takes about two days to distribute.',
        },
        {
            'id': 'imoinuUmbraOfferHelpFirstTime',
            'trigger': 'DialogOptionSelected',
            'conditions': (
                '$option == imoinuUmbra_offerHelp\n'
                '!$player.offeredHelpUmbraARC\n$expressedSupport'
            ),
            'script': (
                '$player.offeredHelpUmbraARC = true\nFireAll ImoinuKatoOfferCheck'
            ),
            'text': 'First time ARC help needed.',
        },
        {
            'id': 'imoinuUmbOfferHelpFirstTimeDuring',
            'trigger': 'DialogOptionSelected',
            'conditions': (
                '$option == imoinuUmbra_offerHelp\n!$player.offeredHelpUmbraARC\n'
                '$global.askoniaStandoff\n$expressedSupport'
            ),
            'script': (
                '$player.offeredHelpUmbraARC = true\nFireAll ImoinuKatoOfferCheck'
            ),
            'text': 'First time during standoff.',
        },
        {
            'id': 'imoinuUmbraOfferHelp',
            'trigger': 'DialogOptionSelected',
            'conditions': '$option == imoinuUmbra_offerHelp\n$expressedSupport',
            'script': 'FireAll ImoinuOfferAcknowledge\nFireAll ImoinuKatoOfferCheck',
            'text': 'Old offer help body.',
        },
        {
            'id': 'imoinuUmbraOfferHelpB',
            'trigger': 'DialogOptionSelected',
            'conditions': '$option == imoinuUmbra_offerHelp\n!$expressedSupport',
            'script': 'FireAll imoinuUmbraOfferHelpBopts',
            'text': 'Suspicious merc question.',
        },
        {
            'id': 'imoinuUmbraOfferHelpBoptsA',
            'trigger': 'imoinuUmbraOfferHelpBopts',
            'conditions': '$global.sdse_reynardDoneFirstTalk',
            'options': 'imoinu_umbraOfferHelpBoptsAsel:"Reynard sent me."',
        },
        {
            'id': 'imoinuUmbraOfferHelpBoptsB',
            'trigger': 'imoinuUmbraOfferHelpBopts',
            'conditions': '$player.sdse_itsIdealistic',
            'options': 'imoinu_umbraOfferHelpBoptsBsel:"Destroy the Diktat too."',
        },
        {
            'id': 'imoinuUmbraOfferHelpBoptsC',
            'trigger': 'imoinuUmbraOfferHelpBopts',
            'conditions': '$player.sdse_itsPersonal',
            'options': 'imoinu_umbraOfferHelpBoptsCsel:"Destroy Macario personally."',
        },
        {
            'id': 'imoinuUmbraOfferHelpBoptsD',
            'trigger': 'imoinuUmbraOfferHelpBopts',
            'conditions': '$global.sdse_agreedToHelpRao',
            'options': 'imoinu_umbraOfferHelpBoptsDsel:"Orcus Rao ordered this."',
        },
        {
            'id': 'imoinuUmbraOfferHelpBoptsNope',
            'trigger': 'imoinuUmbraOfferHelpBopts',
            'options': 'defaultBackConv:"Fine. Never mind." (back)',
        },
        {
            'id': 'imoinuUmbraOfferHelpBoptsAsel',
            'trigger': 'DialogOptionSelected',
            'conditions': '$option == imoinu_umbraOfferHelpBoptsAsel',
            'text': 'Petty betters reply.',
            'options': 'imoinu_umbraOfferHelpAccepted:"Then we\'re agreed."',
        },
        {
            'id': 'imoinuUmbraOfferHelpBoptsBsel',
            'trigger': 'DialogOptionSelected',
            'conditions': '$option == imoinu_umbraOfferHelpBoptsBsel',
            'text': 'Ideological basis reply.',
            'options': 'imoinu_umbraOfferHelpAccepted:"Then we\'re agreed."',
        },
        {
            'id': 'imoinuUmbraOfferHelpBoptsCsel',
            'trigger': 'DialogOptionSelected',
            'conditions': '$option == imoinu_umbraOfferHelpBoptsCsel',
            'text': 'Ownerist grievance reply.',
            'options': 'imoinu_umbraOfferHelpAccepted:"Then we\'re agreed."',
        },
        {
            'id': 'imoinuUmbraOfferHelpBoptsDsel',
            'trigger': 'DialogOptionSelected',
            'conditions': '$option == imoinu_umbraOfferHelpBoptsDsel',
            'text': 'Aristocratic caste reply.',
            'options': 'imoinu_umbraOfferHelpAccepted:"Then we\'re agreed."',
        },
        {
            'id': 'imoinuUmbraOfferHelpAccepted',
            'trigger': 'DialogOptionSelected',
            'conditions': '$option == imoinu_umbraOfferHelpAccepted',
            'script': (
                'AdjustRepActivePerson 1\n$expressedSupport = true\n'
                'unset $wasOffended\nFireAll ImoinuKatoOfferCheck'
            ),
            'text': '"Agreed."',
        },
        {
            'id': 'DEVimoinuARCoffersReset',
            'trigger': 'PopulateOptions',
            'conditions': (
                '$id == imoinu_kato\n$global.isDevMode\n!$player.imoinuCalledComrade'
            ),
            'script': 'SetOptionColor DEVimoinu_ARCoffersReset gray',
            'options': '101:DEVimoinu_ARCoffersReset:>> (dev) reset ARC timer',
        },
        {
            'id': 'DEVimoinuARCoffersReset2',
            'trigger': 'DialogOptionSelected',
            'conditions': '$option == DEVimoinu_ARCoffersReset',
            'script': 'unset $gaveSupportRecently',
            'text': 'DONE reset.',
        },
        {
            'id': 'DEVimoinuFulfillAllARCoffers',
            'trigger': 'PopulateOptions',
            'conditions': (
                '$id == imoinu_kato\n$global.isDevMode\n!$player.imoinuCalledComrade'
            ),
            'script': 'SetOptionColor DEVimoinu_fulfillARCoffers gray',
            'options': '102:DEVimoinu_fulfillARCoffers:>> (dev) fulfill all ARC',
        },
        {
            'id': 'DEVimoinuFulfillAllARCoffers2',
            'trigger': 'DialogOptionSelected',
            'conditions': '$option == DEVimoinu_fulfillARCoffers',
            'script': 'AddTextSmall "Provided fuel" highlight',
            'text': 'DONE fulfill.',
        },
        {
            'id': 'imoinuARCacknowledgeFuel',
            'trigger': 'ImoinuOfferAcknowledge',
            'conditions': '$global.sdse_playerGaveFuelARC\n!$didFuelAcknowledgement',
            'script': '$didFuelAcknowledgement = true',
            'text': 'Fuel ack.',
        },
        {
            'id': 'imoinuARCacknowledgeWeapons',
            'trigger': 'ImoinuOfferAcknowledge',
            'conditions': (
                '$global.sdse_playerGaveWeaponsARC\n'
                '!$didWeaponsAcknowledgement\n!$global.askoniaStandoff'
            ),
            'script': '$didWeaponsAcknowledgement = true',
            'text': 'Weapons ack pre-standoff.',
        },
        {
            'id': 'imoinuARCacknowledgeWeaponsB',
            'trigger': 'ImoinuOfferAcknowledge',
            'conditions': (
                '$global.sdse_playerGaveWeaponsARC\n'
                '!$didWeaponsAcknowledgement\n$global.askoniaStandoff'
            ),
            'script': '$didWeaponsAcknowledgement = true',
            'text': 'Weapons ack standoff.',
        },
        {
            'id': 'imoinuARCacknowledgeSupplies',
            'trigger': 'ImoinuOfferAcknowledge',
            'conditions': (
                '$global.sdse_playerGaveSuppliesARC\n!$didSuppliesAcknowledgement'
            ),
            'script': '$didSuppliesAcknowledgement = true',
            'text': 'Supplies ack.',
        },
        {
            'id': 'imoinuARCofferWeapons',
            'trigger': 'ImoinuKatoOfferCheck',
            'script': (
                'SetEnabled imoinuUmbra_offerHelpWeapons false\n'
                'SetTooltip imoinuUmbra_offerHelpWeapons '
                '"Requires 40 heavy armaments."\n'
                'SetTooltipHighlights imoinuUmbra_offerHelpWeapons 40'
            ),
            'options': 'imoinuUmbra_offerHelpWeapons:Give 40 units of heavy armaments',
        },
        {
            'id': 'imoinuARCofferFuel',
            'trigger': 'ImoinuKatoOfferCheck',
            'script': (
                'SetEnabled imoinuUmbra_offerHelpFuel false\n'
                'SetTooltip imoinuUmbra_offerHelpFuel "Requires 250 fuel."\n'
                'SetTooltipHighlights imoinuUmbra_offerHelpFuel 250'
            ),
            'options': 'imoinuUmbra_offerHelpFuel:Give 250 units of fuel',
        },
        {
            'id': 'imoinuARCofferSupplies',
            'trigger': 'ImoinuKatoOfferCheck',
            'script': (
                'SetEnabled imoinuUmbra_offerHelpSupplies false\n'
                'SetTooltip imoinuUmbra_offerHelpSupplies "Requires 200 supplies."\n'
                'SetTooltipHighlights imoinuUmbra_offerHelpSupplies 200'
            ),
            'options': 'imoinuUmbra_offerHelpSupplies:Give 200 units of supplies',
        },
        {
            'id': 'imoinuARCofferWeaponsDone',
            'trigger': 'ImoinuKatoOfferCheck',
            'conditions': '$global.sdse_playerGaveWeaponsARC',
            'script': (
                'SetEnabled imoinuUmbra_offerHelpWeapons false\n'
                'SetTooltip imoinuUmbra_offerHelpWeapons '
                '"Already provided heavy armamements."'
            ),
        },
        {
            'id': 'imoinuARCofferFuelDone',
            'trigger': 'ImoinuKatoOfferCheck',
            'conditions': '$global.sdse_playerGaveFuelARC',
            'script': (
                'SetEnabled imoinuUmbra_offerHelpFuel false\n'
                'SetTooltip imoinuUmbra_offerHelpFuel "Already provided fuel."'
            ),
        },
        {
            'id': 'imoinuARCofferSuppliesDone',
            'trigger': 'ImoinuKatoOfferCheck',
            'conditions': '$global.sdse_playerGaveSuppliesARC',
            'script': (
                'SetEnabled imoinuUmbra_offerHelpSupplies false\n'
                'SetTooltip imoinuUmbra_offerHelpSupplies "Already provided supplies."'
            ),
        },
        {
            'id': 'imoinuARCofferWeaponsCheck',
            'trigger': 'ImoinuKatoOfferCheck',
            'conditions': (
                'PlayerHasCargo hand_weapons 40\n!$global.sdse_playerGaveWeaponsARC'
            ),
            'script': 'SetEnabled imoinuUmbra_offerHelpWeapons true',
        },
        {
            'id': 'imoinuARCofferCreditsCheck',
            'trigger': 'ImoinuKatoOfferCheck',
            'conditions': 'PlayerHasCargo fuel 250\n!$global.sdse_playerGaveFuelARC',
            'script': 'SetEnabled imoinuUmbra_offerHelpFuel true',
        },
        {
            'id': 'imoinuARCofferSuppliesCheck',
            'trigger': 'ImoinuKatoOfferCheck',
            'conditions': (
                'PlayerHasCargo supplies 200\n!$global.sdse_playerGaveSuppliesARC'
            ),
            'script': 'SetEnabled imoinuUmbra_offerHelpSupplies true',
        },
        {
            'id': 'imoinuARCofferBack',
            'trigger': 'ImoinuKatoOfferCheck',
            'options': 'imoinuUmbra_offerHelpDoneCheck:"Maybe another time."',
        },
        {
            'id': 'ARCduringStandoffUnrest',
            'trigger': 'ARCduringStandoffUnrest',
            'conditions': '$global.askoniaStandoff',
            'script': 'SDR_CMD addSDInsurgentActivity 1 "ARC insurgent activity"',
        },
        {
            'id': 'imoinuUmbraOfferHelpFuel',
            'trigger': 'DialogOptionSelected',
            'conditions': '$option == imoinuUmbra_offerHelpFuel',
            'script': (
                'FireBest ARCduringStandoffUnrest\nAddCommodity fuel -250\n'
                'AddTextSmall "Provided fuel to the ARC" highlight\n'
                '$option = imoinuUmbra_offerHelpFuel2 0\nFireBest DialogOptionSelected'
            ),
        },
        {
            'id': 'imoinuUmbraOfferHelpFuel2',
            'trigger': 'DialogOptionSelected',
            'conditions': '$option == imoinuUmbra_offerHelpFuel2',
            'script': (
                '$option = imoinuUmbra_offerHelpDoneCheck 0\n'
                'FireBest DialogOptionSelected'
            ),
            'text': 'Fuel thanks.',
        },
        {
            'id': 'imoinuUmbraOfferHelpFuel2b',
            'trigger': 'DialogOptionSelected',
            'conditions': (
                '$option == imoinuUmbra_offerHelpFuel2\n$global.askoniaStandoff'
            ),
            'script': (
                '$option = imoinuUmbra_offerHelpDoneCheck 0\n'
                'FireBest DialogOptionSelected'
            ),
            'text': 'Fuel thanks standoff.',
        },
        {
            'id': 'imoinuUmbraOfferHelpSupplies',
            'trigger': 'DialogOptionSelected',
            'conditions': '$option == imoinuUmbra_offerHelpSupplies',
            'script': (
                'FireBest ARCduringStandoffUnrest\nAddCommodity supplies -200\n'
                'AddTextSmall "Provided supplies to the ARC" highlight\n'
                '$option = imoinuUmbra_offerHelpSupplies2 0\n'
                'FireBest DialogOptionSelected'
            ),
            'text': 'RC9 supplies thanks.',
        },
        {
            'id': 'imoinuUmbraOfferHelpSupplies2',
            'trigger': 'DialogOptionSelected',
            'conditions': '$option == imoinuUmbra_offerHelpSupplies2',
            'script': (
                '$option = imoinuUmbra_offerHelpDoneCheck 0\n'
                'FireBest DialogOptionSelected'
            ),
        },
        {
            'id': 'imoinuUmbraOfferHelpSupplies2b',
            'trigger': 'DialogOptionSelected',
            'conditions': (
                '$option == imoinuUmbra_offerHelpSupplies2\n$global.askoniaStandoff'
            ),
            'script': (
                '$option = imoinuUmbra_offerHelpDoneCheck 0\n'
                'FireBest DialogOptionSelected'
            ),
        },
        {
            'id': 'imoinuUmbraOfferHelpWeapons',
            'trigger': 'DialogOptionSelected',
            'conditions': '$option == imoinuUmbra_offerHelpWeapons',
            'script': (
                'FireBest ARCduringStandoffUnrest\nAddCommodity hand_weapons -40\n'
                'AddTextSmall "Provided heavy weapons to the ARC" highlight\n'
                '$option = imoinuUmbra_offerHelpWeapons2 0\n'
                'FireBest DialogOptionSelected'
            ),
            'text': 'RC9 weapons thanks.',
        },
        {
            'id': 'imoinuUmbraOfferHelpWeapons2',
            'trigger': 'DialogOptionSelected',
            'conditions': '$option == imoinuUmbra_offerHelpWeapons2',
            'script': (
                '$option = imoinuUmbra_offerHelpDoneCheck 0\n'
                'FireBest DialogOptionSelected'
            ),
        },
        {
            'id': 'imoinuUmbraOfferHelpWeapons2b',
            'trigger': 'DialogOptionSelected',
            'conditions': (
                '$option == imoinuUmbra_offerHelpWeapons2\n$global.askoniaStandoff'
            ),
            'script': (
                '$option = imoinuUmbra_offerHelpDoneCheck 0\n'
                'FireBest DialogOptionSelected'
            ),
        },
        {
            'id': 'imoinuUmbraOfferHelpDoneCheckA',
            'trigger': 'DialogOptionSelected',
            'conditions': '$option == imoinuUmbra_offerHelpDoneCheck',
            'script': 'FireAll PopulateOptions',
            'text': 'She nods.',
        },
        {
            'id': 'imoinuUmbraOfferHelpDoneCheckB',
            'trigger': 'DialogOptionSelected',
            'conditions': (
                '$option == imoinuUmbra_offerHelpDoneCheck\n'
                '$global.sdse_playerGaveWeaponsARC\n'
                '$global.sdse_playerGaveFuelARC\n'
                '$global.sdse_playerGaveSuppliesARC'
            ),
            'text': 'Pauses self-conscious.',
            'options': 'imoinuUmbra_offerHelpDoneCheck2:Continue',
        },
        {
            'id': 'imoinuUmbraOfferHelpDoneCheckC',
            'trigger': 'DialogOptionSelected',
            'conditions': (
                '$option == imoinuUmbra_offerHelpDoneCheck\n$global.askoniaStandoff'
            ),
            'script': 'SDR_CMD updateARCeffects\nFireAll PopulateOptions',
            'text': 'She nods.',
        },
        {
            'id': 'imoinuUmbraOfferHelpDoneCheckD',
            'trigger': 'DialogOptionSelected',
            'conditions': (
                '$option == imoinuUmbra_offerHelpDoneCheck\n'
                '$global.sdse_playerGaveWeaponsARC\n'
                '$global.sdse_playerGaveFuelARC\n'
                '$global.sdse_playerGaveSuppliesARC\n'
                '$global.askoniaStandoff'
            ),
            'script': 'SDR_CMD updateARCeffect',
            'text': 'Pauses self-conscious.',
            'options': 'imoinuUmbra_offerHelpDoneCheck2:Continue',
        },
        {
            'id': 'ImoinuUmbraOfferHelpDoneCheck2',
            'trigger': 'DialogOptionSelected',
            'conditions': '$option == imoinuUmbra_offerHelpDoneCheck2',
            'text': 'Invaluable help.\n\n"United Front isn\'t going to launch itself!"',
            'options': 'imoinuUmbra_offerHelpDone2:Continue',
        },
        {
            'id': 'ImoinuUmbOfferHelpDoneCheck2during',
            'trigger': 'DialogOptionSelected',
            'conditions': (
                '$option == imoinuUmbra_offerHelpDoneCheck2\n'
                '$global.sdse_hectorDeclared'
            ),
            'text': (
                'Invaluable help during.\n\n"This war from the tyrrany of Andradas."'
            ),
            'options': 'imoinuUmbra_offerHelpDone2:Continue',
        },
        {
            'id': 'imoinuUmbraOfferHelpAllDone2',
            'trigger': 'DialogOptionSelected',
            'conditions': '$option == imoinuUmbra_offerHelpDone2',
            'script': '$player.imoinuCalledComrade = true',
            'text': 'Fireworks from Kazeron.',
            'options': (
                'imoinuUmbra_offerHelpDone3a:"Watching for those fireworks."\n'
                'imoinuUmbra_offerHelpDone3b:"Death to Andrada, comrade."'
            ),
        },
        {
            'id': 'imoinuUmbraOfferHelpAllDone2during',
            'trigger': 'DialogOptionSelected',
            'conditions': (
                '$option == imoinuUmbra_offerHelpDone2\n$global.askoniaStandoff'
            ),
            'script': '$player.imoinuCalledComrade = true',
            'text': 'Fireworks from Kazeron during.',
            'options': (
                'imoinuUmbra_offerHelpDone3a:"Watching for those fireworks."\n'
                'imoinuUmbra_offerHelpDone3b:"Death to Andradas, comrade."'
            ),
        },
        {
            'id': 'imoinuUmbraOfferHelpAllDone3a',
            'trigger': 'DialogOptionSelected',
            'conditions': '$option == imoinuUmbra_offerHelpDone3a',
            'script': 'AdjustRepActivePerson FRIENDLY 1',
            'text': '"Until then."',
            'options': 'cutCommLink:Cut the comm link',
        },
        {
            'id': 'imoinuUmbraOfferHelpAllDone3b',
            'trigger': 'DialogOptionSelected',
            'conditions': '$option == imoinuUmbra_offerHelpDone3b',
            'script': 'AdjustRepActivePerson FRIENDLY 3',
            'text': '"Death to Andradas!"',
            'options': 'cutCommLink:Cut the comm link',
        },
    ]

    cand_rows = deepcopy(rc9_rows)
    for r in cand_rows:
        if r['id'] == 'ImoinuGreetDefaultAgain':
            r['text'] = '"又回来了。"\nOR\n"刚通讯过？"'
        elif r['id'] == 'ImoinuGreetDefaultAgainNice':
            r['text'] = '"又回来了友好。"\nOR\n"有话直说。"'

    _write_rules_csv(repo / 'original/data/campaign/rules.csv', rc8_rows)
    _write_rules_csv(repo / 'localization/data/campaign/rules.csv', loc_rows)
    _write_rules_csv(core / 'data/campaign/rules.csv', rc9_rows)
    _write_rules_csv(candidate / 'overlay/data/campaign/rules.csv', cand_rows)

    pt_entries = [
        {
            'key': f'rules.csv#{rid}$script',
            'original': src,
            'translation': src,
            'stage': 5,
            'context': '版本：0.98-RC8 词条格式：v2\n文件：rules.csv\n行：00001',
        }
        for rid, src in OLD_CONTROL_SOURCES.items()
    ]
    pt_entries.extend(
        [
            {
                'key': f'rules.csv#{rid}${col}',
                'original': orig,
                'translation': zh,
                'stage': 1,
                'context': '版本：0.98-RC8',
            }
            for rid, col, orig, zh in (
                (
                    'ImoinuKatoSDcomConfront2',
                    'text',
                    'Old SDcom text.',
                    '旧 SDcom 译文。',
                ),
                (
                    'ImoinuKatoUmbraSupported',
                    'options',
                    'imoinuUmbra_offerHelp:"Old offer help."',
                    'imoinuUmbra_offerHelp:"旧支持选项。"',
                ),
                (
                    'ImoinuKatoUmbraAskWhat',
                    'options',
                    'imoinuKato_askWhatUmbra:"What doing on Umbra?"',
                    'imoinuKato_askWhatUmbra:"在 Umbra 做什么？"',
                ),
                (
                    'ImoinuKatoUmbraOptThrowAwaySel',
                    'text',
                    '"Nothing to talk about."',
                    '"没什么可谈的。"',
                ),
                (
                    'ImoinuKantoUmbraSaluteLiar',
                    'text',
                    'Pathetic attempt to ingratiate yourself.',
                    '可悲的讨好尝试。',
                ),
                (
                    'ImoinuKantoUmbraSaluteLiar',
                    'options',
                    (
                        'imoinuKato_sayMother:"No idea."\n'
                        'imoinuKato_sayMotherB:"Paid for this?"'
                    ),
                    'imoinuKato_sayMother:"不知道。"\nimoinuKato_sayMotherB:"还有报酬？"',
                ),
                ('ImoinuKantoUmbraMother1', 'text', 'Mother reply.', '祖母答复。'),
                (
                    'ImoinuKantoUmbraMother1b',
                    'text',
                    'Mother B reply.',
                    '祖母 B 答复。',
                ),
                ('imoinuUmbraGoBackB', 'text', 'She nods.', '她点了点头。'),
                (
                    'imoinuUmbraOfferHelpTooSoon',
                    'text',
                    'Old too soon text.',
                    '旧过早提示。',
                ),
                (
                    'imoinuUmbraOfferHelp',
                    'text',
                    'Old offer help body.',
                    '旧协助正文。',
                ),
                (
                    'imoinuUmbraOfferHelp',
                    'script',
                    'SetTooltip imoinuUmbra_offerHelpWeapons "10"',
                    'SetTooltip imoinuUmbra_offerHelpWeapons "10 单位"',
                ),
                (
                    'imoinuUmbraOfferHelpSupplies',
                    'text',
                    'Old supplies text.',
                    '旧补给感谢。',
                ),
                (
                    'imoinuUmbraOfferHelpWeapons',
                    'text',
                    'Old weapons text.',
                    '旧武器感谢。',
                ),
            )
        ]
    )
    pt_path = repo / 'para_tranz/output/data/campaign/rules.json'
    pt_path.parent.mkdir(parents=True, exist_ok=True)
    pt_path.write_text(
        json.dumps(pt_entries, ensure_ascii=False, indent=2), encoding='utf-8'
    )

    vm = [
        ['csv', 'data/campaign/rules.csv', key, 'verified_write']
        for key in sorted(ALREADY_COVERED_KEYS)
    ]
    (candidate / 'verified-mapped.json').write_text(
        json.dumps(vm, ensure_ascii=False, indent=2), encoding='utf-8'
    )

    audit.mkdir(parents=True, exist_ok=True)
    (audit / 'summary.json').write_text(
        json.dumps({'dispositions': {'verified_write': 2, 'pending': 4}}),
        encoding='utf-8',
    )
    disps = [
        {
            'key': k,
            'status': 'changed_source',
            'resolution': {'status': 'pending'},
        }
        for k in (
            'rules.csv#ImoinuKatoSDcomConfront2$text',
            'rules.csv#ImoinuKatoUmbraSupported$options',
            'rules.csv#imoinuUmbraOfferHelpSupplies$text',
            'rules.csv#imoinuUmbraOfferHelpWeapons$text',
        )
    ]
    (audit / 'mapped-dispositions.json').write_text(
        json.dumps(disps, ensure_ascii=False, indent=2), encoding='utf-8'
    )
    return repo, core, candidate, audit


class TestImoinuNewTermsExport(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.repo, self.core, self.candidate, self.audit = _build_fixture(self.root)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _fresh_out(self) -> Path:
        out = Path(tempfile.gettempdir()) / f'imoinu-unit-{uuid.uuid4().hex[:8]}'
        self.addCleanup(shutil.rmtree, out, ignore_errors=True)
        return out

    def _run_export(self, out: Path) -> dict[str, object]:
        return export_imoinu_terms(
            self.core,
            self.candidate,
            self.audit,
            out,
            repo_root=self.repo,
            expected_total_rules=None,
        )

    def test_english_originals_and_stage0_export(self) -> None:
        out = self._fresh_out()
        try:
            res = self._run_export(out)
            self.assertEqual(res['exported'], 57)
            self.assertEqual(res['reusable_count'], 11)
            draft_items = json.loads(
                Path(str(res['draft'])).read_text(encoding='utf-8')
            )
            self.assertEqual(len(draft_items), 57)
            self.assertTrue(all(item['stage'] == 0 for item in draft_items))
            self.assertTrue(all(item['translation'] == '' for item in draft_items))
            self.assertTrue(
                all(
                    item['context'].startswith('版本：0.98.5a-RC9')
                    for item in draft_items
                )
            )
            keys = {item['key'] for item in draft_items}
            self.assertEqual(sum(k.endswith('$text') for k in keys), 28)
            self.assertEqual(sum(k.endswith('$options') for k in keys), 15)
            self.assertEqual(sum(k.endswith('$script') for k in keys), 14)

            # Reject non-English / empty original or broken highlight target.
            for rid, col, bad in (
                ('ImoinuGreetPostSDR', 'text', '全是中文没有英文'),
                ('ImoinuGreetPostSDR', 'text', '   '),
                (
                    'imoinuUmbraOfferHelpTooSoonSDR',
                    'text',
                    'Delay without target keyword.',
                ),
                (
                    'ARCduringStandoffUnrest',
                    'script',
                    'SDR_CMD addSDInsurgentActivity 1 "全中文"',
                ),
            ):
                with self.subTest(rid=rid, col=col, bad=bad):
                    for path in (
                        self.core / 'data/campaign/rules.csv',
                        self.candidate / 'overlay/data/campaign/rules.csv',
                    ):
                        rows = _read_csv_list(path)
                        for r in rows:
                            if r['id'] == rid:
                                r[col] = bad
                        _write_rules_csv(path, rows)
                    bad_out = self._fresh_out()
                    with self.assertRaises(ExportRejected):
                        self._run_export(bad_out)
                    self.repo, self.core, self.candidate, self.audit = _build_fixture(
                        self.root / f'reset-{abs(hash((rid, col, bad)))}'
                    )
        finally:
            if out.exists():
                import shutil

                shutil.rmtree(out, ignore_errors=True)

    def test_control_dispatch_shadowing_and_dev_guards(self) -> None:
        cases = [
            ('ImoinuGreetDefaultNice', 'conditions', '$player.helpedUmbraARC score:20'),
            (
                'ImoinuUmbraGreeting',
                'script',
                'ShowPersonVisual\nFireBest ImoinuGreeting\nFireAll PopulateOptions',
            ),
            (
                'DEVimoinuARCoffersReset',
                'conditions',
                '$id == imoinu_kato\n!$player.imoinuCalledComrade',
            ),
            (
                'ImoinuKatoUmbraSupportedCheckC',
                'script',
                'SetTooltip imoinuUmbra_offerHelp "Sneaky display"',
            ),
            ('imoinuUmbraOfferHelpB', 'script', '$expressedSupport = true'),
            ('imoinuARCofferFuel', 'options', 'wrong_option_id:Give 250 fuel'),
        ]
        for rid, col, bad in cases:
            with self.subTest(rid=rid, col=col):
                sub_root = self.root / f'ctrl-{rid}-{col}'
                repo, core, cand, audit = _build_fixture(sub_root)
                for path in (
                    core / 'data/campaign/rules.csv',
                    cand / 'overlay/data/campaign/rules.csv',
                ):
                    rows = _read_csv_list(path)
                    for r in rows:
                        if r['id'] == rid:
                            r[col] = bad
                    _write_rules_csv(path, rows)
                out = self._fresh_out()
                with self.assertRaises(ExportRejected):
                    export_imoinu_terms(
                        core,
                        cand,
                        audit,
                        out,
                        repo_root=repo,
                        expected_total_rules=None,
                    )

        # Ensure non-display, DEV, shadowed, and already-covered keys stay out.
        excluded = (
            set(NON_DISPLAY_CONTROL_KEYS)
            | set(DEV_DISPLAY_KEYS)
            | {s.key for s in SHADOWED_GREETING_SPECS}
            | set(ALREADY_COVERED_KEYS)
        )
        self.assertEqual(excluded & {s.key for s in NEW_VISIBLE_SPECS}, set())

    def test_duplicate_and_reusable_legacy_guards(self) -> None:
        # 1. Zero overlap with export_rc9_new_rule_terms keyset.
        target_keys = {s.key for s in NEW_VISIBLE_SPECS}
        base_keys = _existing_base_export_keys() | {
            f'rules.csv#{rid}${col}'
            for rid, cols in BASE_FIELDS.items()
            for col in cols
        }
        self.assertEqual(target_keys & base_keys, set())

        # 2. Verify merge compatibility with export_rc9_new_rule_terms output.
        from para_tranz.csv_loader.csv_file import CsvFile
        from para_tranz.utils.util import String

        out = self._fresh_out()
        res = self._run_export(out)
        imoinu_strings = CsvFile.read_json_strings(Path(str(res['draft'])))
        base_sample = [
            String(
                key='rules.csv#ArroyoAskAboutInesis$options',
                original='arroyo_askAboutInesis1:"Ask about Inesis."',
                translation='',
                stage=0,
                context='版本：0.98.5a-RC9 词条格式：v2\n文件：rules.csv\n行：00001',
            )
        ]
        merged = {s.key: s for s in base_sample + imoinu_strings}
        self.assertEqual(len(merged), len(imoinu_strings) + len(base_sample))
        self.assertEqual(
            [s.key for s in sorted(merged.values(), key=lambda e: e.key)][0],
            'rules.csv#ARCduringStandoffUnrest$script',
        )

        # 3. Reject if a new target key already exists in para_tranz/output.
        sub1 = self.root / 'dup-pt'
        repo, core, cand, audit = _build_fixture(sub1)
        pt_path = repo / 'para_tranz/output/data/campaign/rules.json'
        pt = json.loads(pt_path.read_text(encoding='utf-8'))
        pt.append(
            {
                'key': 'rules.csv#ImoinuGreetPostSDR$text',
                'original': '"Yeah, what is it?',
                'translation': '',
                'stage': 0,
                'context': '版本：0.98.5a-RC9',
            }
        )
        pt_path.write_text(json.dumps(pt, ensure_ascii=False), encoding='utf-8')
        with self.assertRaises(ExportRejected):
            export_imoinu_terms(
                core,
                cand,
                audit,
                self._fresh_out(),
                repo_root=repo,
                expected_total_rules=None,
            )

        # 3. Reject if stage:5 control script has a non-control translation in PT.
        sub2 = self.root / 'dup-ctrl-pt'
        repo2, core2, cand2, audit2 = _build_fixture(sub2)
        pt_path2 = repo2 / 'para_tranz/output/data/campaign/rules.json'
        pt2 = json.loads(pt_path2.read_text(encoding='utf-8'))
        for item in pt2:
            if item['key'] == 'rules.csv#imoinuUmbraOfferHelpTooSoon$script':
                item['stage'] = 1
        pt_path2.write_text(json.dumps(pt2, ensure_ascii=False), encoding='utf-8')
        with self.assertRaises(ExportRejected):
            export_imoinu_terms(
                core2,
                cand2,
                audit2,
                self._fresh_out(),
                repo_root=repo2,
                expected_total_rules=None,
            )

        # 4. Reject if a reusable RC8 source loses its RC8 translation.
        sub3 = self.root / 'missing-reuse'
        repo3, core3, cand3, audit3 = _build_fixture(sub3)
        loc_path3 = repo3 / 'localization/data/campaign/rules.csv'
        rows3 = _read_csv_list(loc_path3)
        for r in rows3:
            if r['id'] == 'imoinuUmbraGoBackB':
                r['text'] = 'She nods.'
        _write_rules_csv(loc_path3, rows3)
        with self.assertRaises(ExportRejected):
            export_imoinu_terms(
                core3,
                cand3,
                audit3,
                self._fresh_out(),
                repo_root=repo3,
                expected_total_rules=None,
            )
        self.assertEqual(len(REUSABLE_LEGACY_SPECS), 11)

    def test_mixed_lines_or_options_and_scripts(self) -> None:
        # 1. Mixed OR branch: one branch matches RC8 text -> rejected.
        sub1 = self.root / 'mixed-or'
        repo, core, cand, audit = _build_fixture(sub1)
        for path in (
            core / 'data/campaign/rules.csv',
            cand / 'overlay/data/campaign/rules.csv',
        ):
            rows = _read_csv_list(path)
            for r in rows:
                if r['id'] == 'ImoinuGreetDefaultLiar':
                    r['text'] = 'She nods.\nOR\n"The liar returns."'
            _write_rules_csv(path, rows)
        with self.assertRaises(ExportRejected):
            export_imoinu_terms(
                core,
                cand,
                audit,
                self._fresh_out(),
                repo_root=repo,
                expected_total_rules=None,
            )

        # 2. Mixed options: one option line matches RC8 Continue -> rejected.
        sub2 = self.root / 'mixed-opt'
        repo2, core2, cand2, audit2 = _build_fixture(sub2)
        for path in (
            core2 / 'data/campaign/rules.csv',
            cand2 / 'overlay/data/campaign/rules.csv',
        ):
            rows = _read_csv_list(path)
            for r in rows:
                if r['id'] == 'imoinuUmbraOfferHelpAllDone2':
                    r['options'] = (
                        'imoinuUmbra_offerHelpDone3a:Continue\n'
                        'imoinuUmbra_offerHelpDone3b:"Death to Andrada, comrade."'
                    )
            _write_rules_csv(path, rows)
        with self.assertRaises(ExportRejected):
            export_imoinu_terms(
                core2,
                cand2,
                audit2,
                self._fresh_out(),
                repo_root=repo2,
                expected_total_rules=None,
            )

        # 3. Mixed script: SetTooltip without SetEnabled false -> rejected.
        sub3 = self.root / 'mixed-script'
        repo3, core3, cand3, audit3 = _build_fixture(sub3)
        for path in (
            core3 / 'data/campaign/rules.csv',
            cand3 / 'overlay/data/campaign/rules.csv',
        ):
            rows = _read_csv_list(path)
            for r in rows:
                if r['id'] == 'ImoinuKatoUmbraSupportedCheckA':
                    r['script'] = (
                        'SetTooltip imoinuUmbra_offerHelp '
                        '"Wait a month for ARC support."'
                    )
            _write_rules_csv(path, rows)
        with self.assertRaises(ExportRejected):
            export_imoinu_terms(
                core3,
                cand3,
                audit3,
                self._fresh_out(),
                repo_root=repo3,
                expected_total_rules=None,
            )

    def test_reused_target_needs_matching_receipt(self) -> None:
        csv_path = self.candidate / 'overlay/data/campaign/rules.csv'
        rows = _read_csv_list(csv_path)
        name = 'imoinuUmbraOfferHelpDoneCheckA'
        row = next(r for r in rows if r['id'] == name)
        loc = _read_rules_dict(self.repo / 'localization/data/campaign/rules.csv')
        row['text'] = loc['imoinuUmbraGoBackB']['text']
        _write_rules_csv(csv_path, rows)
        with self.assertRaises(ExportRejected):
            self._run_export(self._fresh_out())
        path = self.candidate / 'verified-mapped.json'
        receipts = json.loads(path.read_text(encoding='utf-8'))
        receipts.append(
            [
                'csv',
                'data/campaign/rules.csv',
                f'rules.csv#{name}$text',
                'verified_write',
            ]
        )
        path.write_text(json.dumps(receipts), encoding='utf-8')
        self.assertEqual(self._run_export(self._fresh_out())['reusable_count'], 10)
        row['text'] += '!'
        _write_rules_csv(csv_path, rows)
        with self.assertRaises(ExportRejected):
            self._run_export(self._fresh_out())

    def test_successor_baseline_acceptance_and_rejection(self) -> None:
        # Positive successor baseline: unrelated pending Imoinu items translated.
        cand_csv = self.candidate / 'overlay/data/campaign/rules.csv'
        rows = _read_csv_list(cand_csv)
        for r in rows:
            if r['id'] == 'ImoinuKatoSDcomConfront2':
                r['text'] = '辛达强权走狗译文。'
            elif r['id'] == 'ImoinuKatoUmbraSupported':
                r['options'] = 'imoinuUmbra_offerHelp:"我想协助你们的事业。"'
            elif r['id'] == 'imoinuUmbraOfferHelpSupplies':
                r['text'] = '感谢你的补给，已交予抵抗军。'
        _write_rules_csv(cand_csv, rows)
        vm_path = self.candidate / 'verified-mapped.json'
        vm = json.loads(vm_path.read_text(encoding='utf-8'))
        vm.extend(
            [
                [
                    'csv',
                    'data/campaign/rules.csv',
                    'rules.csv#ImoinuKatoSDcomConfront2$text',
                    'verified_write',
                ],
                [
                    'csv',
                    'data/campaign/rules.csv',
                    'rules.csv#ImoinuKatoUmbraSupported$options',
                    'verified_write',
                ],
                [
                    'csv',
                    'data/campaign/rules.csv',
                    'rules.csv#imoinuUmbraOfferHelpSupplies$text',
                    'verified_write',
                ],
            ]
        )
        vm_path.write_text(
            json.dumps(vm, ensure_ascii=False, indent=2), encoding='utf-8'
        )

        out = self._fresh_out()
        try:
            res = self._run_export(out)
            self.assertEqual(res['exported'], 57)
        finally:
            if out.exists():
                import shutil

                shutil.rmtree(out, ignore_errors=True)

        # Negative successor baseline 1: target field modified in successor layer.
        rows = _read_csv_list(cand_csv)
        for r in rows:
            if r['id'] == 'imoinuUmbraOfferHelpFuel2':
                r['text'] = '燃料感谢译文。'
        _write_rules_csv(cand_csv, rows)
        with self.assertRaises(ExportRejected):
            self._run_export(self._fresh_out())

        # Negative successor baseline 2: target key already in verified-mapped.json.
        sub2 = self.root / 'succ-vm'
        repo2, core2, cand2, audit2 = _build_fixture(sub2)
        vm2 = json.loads((cand2 / 'verified-mapped.json').read_text(encoding='utf-8'))
        vm2.append(
            [
                'csv',
                'data/campaign/rules.csv',
                'rules.csv#imoinuARCofferFuel$options',
                'verified_write',
            ]
        )
        (cand2 / 'verified-mapped.json').write_text(json.dumps(vm2), encoding='utf-8')
        with self.assertRaises(ExportRejected):
            export_imoinu_terms(
                core2,
                cand2,
                audit2,
                self._fresh_out(),
                repo_root=repo2,
                expected_total_rules=None,
            )


if __name__ == '__main__':
    unittest.main()
