"""RC10 情报标签：仅补齐原本以 ID 作默认显示名的标签。"""

from pathlib import Path

from para_tranz.json_loader.alexson.parser import AlexsonParser
from para_tranz.json_loader.alexson.syntax_tree import Root
from para_tranz.json_loader.json_file import JsonFile

PATH = 'data/config/tag_data.json'
TAGS = (
    'Bounties',
    'Gates',
    'Local',
    'Missions',
    'Agreements',
    'Comm sniffers',
    'Contacts',
    'Decivilized',
    'Fleet departures',
    'Marker',
    'Military',
    'Production',
    'Salvage',
    'Smuggling',
    'Sons of Andrada',
    'Trade',
    'Warning beacons',
)


class IntelTagFile(JsonFile):
    def _parse_file(self, path: Path) -> Root:
        source = path.read_text(encoding='utf-8')
        if path == self.original_path:
            # 提取和渲染各自解析一棵树，避免更新译文时连带修改原文。
            if not source.lstrip().startswith('{'):
                raise ValueError(f'{PATH} 原版顶层应为对象')
            names = ''.join(f'\n\t"{tag}":{{"name":"{tag}"}},' for tag in TAGS)
            source = source.replace('{', '{' + names, 1)
        # 严格解析，原版日后若启用同名项，禁止用补项静默遮盖。
        try:
            root = AlexsonParser(source).parse()
            data = root.to_dict_or_array()
        except Exception as exc:
            raise ValueError(f'{PATH} 解析失败：{exc}') from exc
        for tag in TAGS:
            item = data.get(tag) if isinstance(data, dict) else None
            if (
                not isinstance(item, dict)
                or item.keys() != {'name'}
                or not isinstance(item['name'], str)
            ):
                raise ValueError(f'{PATH} 的 {tag} 必须且只能包含字符串 name')
        return root
