import dataclasses
import hashlib
import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List

PROJECT_DIRECTORY = Path(__file__).resolve().parents[2]
make_logger = logging.getLogger


def relative_path(path: Path) -> Path:
    try:
        return path.relative_to(PROJECT_DIRECTORY)
    except Exception as _:
        return path


@dataclass
class String:
    key: str
    original: str
    translation: str
    # 翻译状态：0未翻译，1已翻译，2有疑问，3已校对，5已审核（二校），
    # 9已锁定，-1已隐藏。
    stage: int = 0
    context: str = ''  # 词条的备注信息

    def __post_init__(self) -> None:
        # 如果从 ParaTranz 输出的 json 导入，则需要将\\n替换回\n
        # 本程序输出的 json 不应包含 \\n，原文中的\\n使用^n替代
        self.original = self.original.replace('\\n', '\n')
        self.translation = self.translation.replace('\\n', '\n')

    def as_dict(self) -> Dict:
        return dataclasses.asdict(self)


def should_write_translation(string: String, allow_empty: bool = False) -> bool:
    return string.stage > 0 and (bool(string.translation) or allow_empty)


class DataFile:
    """路径由调用者明确传入，读取时不依赖仓库工作区。"""

    def __init__(
        self, path: str | Path, type: str, original_path: Path, translation_path: Path
    ) -> None:
        self.path = Path(path)
        self.type = type
        self.original_path = Path(original_path)
        self.translation_path = Path(translation_path)

    def get_strings(self) -> List[String]:
        raise NotImplementedError

    def update_strings(self, strings: List[String]) -> None:
        raise NotImplementedError

    def save_file(self) -> None:
        raise NotImplementedError

    def load_from_file(self) -> None:
        raise NotImplementedError

    @staticmethod
    def write_json_strings(
        path: Path,
        strings: List[String],
        ensure_ascii: bool = False,
        indent: int = 4,
        sort: bool = True,
    ) -> None:
        if sort:
            strings = sorted(strings, key=lambda s: s.key)

        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            data = []
            for string in strings:
                data.append(string.as_dict())
            json.dump(data, f, ensure_ascii=ensure_ascii, indent=indent)


# https://segmentfault.com/a/1190000017940752
# 判断是否包含中文字符
def contains_chinese(s: str) -> bool:
    for _char in s:
        if '\u4e00' <= _char <= '\u9fa5':
            return True
    return False


def contains_english(s: str) -> bool:
    for _char in s:
        if 'a' <= _char <= 'z' or 'A' <= _char <= 'Z':
            return True
    return False


# From processWithWiredChars.py
# 转换游戏原文中可能存在的Windows-1252字符（如前后双引号）。
def replace_weird_chars(s: str) -> str:
    return (
        s.replace('\udc94', '""')
        .replace('\udc93', '""')
        .replace('\udc92', "'")
        .replace('\udc91', "'")
        .replace('\udc96', '-')
        .replace('\udc85', '...')
    )


def hash_string(s: str, length: int = 4) -> str:
    """
    生成字符串的hash值

    Args:
        s (str): 要hash的字符串
        length (int, optional): hash值的长度，生成的hash值长度为length*2。默认为4。

    Returns:
        str: hash值字符串
    """
    return hashlib.shake_128(s.encode()).hexdigest(length)
