"""Prepare the three verified RC8 default font descriptors in a temporary area."""

import hashlib
import re
import subprocess
import tempfile
from pathlib import Path

from para_tranz.config import PROJECT_DIRECTORY
from para_tranz.temporary_scripts.audit_rc8_shadow_origins import read_json, require

_FACES = {
    'lantinghei': 'insignia15LTaa.fnt(h+1,y+1)+方正兰亭中粗黑@15x8(h+2,hint:light)',
    'simsong': '宋体',
    'zongyi': '方正综艺',
}
_FILE = 'graphics/fonts/insignia15LTaa.fnt'


def _check_font(data: bytes, face: str) -> None:
    lines = data.decode('utf-8').splitlines()
    infos = [line for line in lines if line.startswith('info ')]
    require(len(infos) == 1, 'Expected exactly one font info line')
    match = re.search(r'(?:^|\s)face="([^"]*)"(?:\s|$)', infos[0])
    require(match is not None and match.group(1) == face, 'Unexpected font face')
    glyphs: dict[int, dict[str, str]] = {}
    for line in lines:
        if not line.startswith('char '):
            continue
        fields: dict[str, str] = {}
        for token in line.split()[1:]:
            key, sep, value = token.partition('=')
            require(bool(sep) and key not in fields, 'Invalid glyph field')
            fields[key] = value
        if fields.get('id') in ('32', '123', '125'):
            glyph_id = int(fields['id'])
            require(glyph_id not in glyphs, 'Duplicate required glyph')
            glyphs[glyph_id] = fields
    require(set(glyphs) == {32, 123, 125}, 'Missing required glyph')
    require(glyphs[32].get('xadvance') == '4', 'Invalid space advance')
    for glyph_id in (123, 125):
        require(
            all(
                glyphs[glyph_id].get(key) == '0'
                for key in ('width', 'height', 'xadvance')
            ),
            'Invalid brace dimensions or advance',
        )


def prepare_fonts(manifest: Path, area: Path) -> dict[str, Path]:
    """Verify M1 and copy descriptors from its pinned commits to an empty temp area."""
    require(
        area.is_dir() and not area.is_symlink(), 'Area must be an existing directory'
    )
    area = area.resolve(strict=True)
    temp = Path(tempfile.gettempdir()).resolve(strict=True)
    require(area != temp and area.is_relative_to(temp), 'Area must be inside TEMP')
    require(not any(area.iterdir()), 'Area must be empty')
    data = read_json(manifest)
    require(isinstance(data, dict), 'Invalid manifest')
    require(data.get('mode') == 'baseline-preview-only', 'Invalid mode')
    require(data.get('target') == '0.98a-RC8/windows/x86_64', 'Invalid target')
    require(type(data.get('schema')) is int and data['schema'] == 1, 'Invalid schema')
    require(data.get('complete') is True, 'Incomplete manifest')
    require(data.get('release_ready') is False, 'Invalid release status')
    audit = data.get('audit')
    require(isinstance(audit, dict), 'Invalid audit')
    commits = audit.get('commits')
    profiles = data.get('profiles')
    require(
        isinstance(commits, dict) and set(commits) == set(_FACES), 'Invalid commits'
    )
    require(
        isinstance(profiles, dict) and set(profiles) == set(_FACES), 'Invalid profiles'
    )
    blobs: dict[str, bytes] = {}
    for profile, face in _FACES.items():
        commit = commits[profile]
        require(
            isinstance(commit, str)
            and re.fullmatch(r'[0-9a-f]{40}', commit) is not None,
            'Invalid commit SHA',
        )
        files = profiles[profile]
        require(isinstance(files, dict), 'Invalid profile')
        entry = files.get(_FILE)
        require(
            isinstance(entry, dict) and entry.get('owner') == 'font-profile',
            'Invalid font owner',
        )
        digest = entry.get('sha256')
        require(
            isinstance(digest, str)
            and re.fullmatch(r'[0-9a-f]{64}', digest) is not None,
            'Invalid font SHA256',
        )
        kind = subprocess.run(
            ['git', '--no-replace-objects', 'cat-file', '-t', commit],
            cwd=PROJECT_DIRECTORY,
            check=True,
            stdout=subprocess.PIPE,
        ).stdout
        require(kind.strip() == b'commit', 'Object is not a commit')
        blob = subprocess.run(
            [
                'git',
                '--no-replace-objects',
                'cat-file',
                'blob',
                f'{commit}:localization/{_FILE}',
            ],
            cwd=PROJECT_DIRECTORY,
            check=True,
            stdout=subprocess.PIPE,
        ).stdout
        require(hashlib.sha256(blob).hexdigest() == digest, 'Font SHA256 mismatch')
        _check_font(blob, face)
        blobs[profile] = blob
    result = {}
    for profile, blob in blobs.items():
        folder = area / profile
        folder.mkdir()
        path = folder / 'insignia15LTaa.fnt'
        with path.open('xb') as output:
            output.write(blob)
        result[profile] = path
    return result
