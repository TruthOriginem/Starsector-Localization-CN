"""比较 RC8 Jar 的条目与解压内容。"""

import struct
import zipfile
import zlib
from pathlib import Path
from typing import IO

_CHUNK_SIZE = 1024 * 1024
_ARCHIVE_ERRORS = (
    OSError,
    EOFError,
    zipfile.BadZipFile,
    RuntimeError,
    NotImplementedError,
    ValueError,
    zlib.error,
    struct.error,
    UnicodeError,
)


def _entries(archive: zipfile.ZipFile, path: Path) -> dict:
    entries = {}
    for entry in archive.infolist():
        if entry.filename in entries:
            raise ValueError(f'Jar 包含重复条目：{path}：{entry.filename}')
        entries[entry.filename] = entry
    if not entries:
        raise ValueError(f'Jar 为空：{path}')
    return entries


def _same_bytes(a: IO[bytes], b: IO[bytes]) -> bool:
    while True:
        left, right = a.read(_CHUNK_SIZE), b.read(_CHUNK_SIZE)
        if left != right:
            return False
        if not left:
            return True


def compare_jar(reference: Path, rebuilt: Path) -> dict:
    """比较所有条目（包括目录）的解压内容，返回可 JSON 序列化的摘要。"""
    reference, rebuilt = Path(reference), Path(rebuilt)
    try:
        with zipfile.ZipFile(reference) as left, zipfile.ZipFile(rebuilt) as right:
            left_entries = _entries(left, reference)
            right_entries = _entries(right, rebuilt)
            missing = left_entries.keys() - right_entries.keys()
            added = right_entries.keys() - left_entries.keys()
            if missing or added:
                raise ValueError(
                    f'Jar 条目不一致：{reference} / {rebuilt}；'
                    f'缺失：{sorted(missing)[:5]}；新增：{sorted(added)[:5]}'
                )

            compression_changes = 0
            for name, left_info in left_entries.items():
                right_info = right_entries[name]
                compression_changes += (
                    left_info.compress_type,
                    left_info.compress_size,
                ) != (right_info.compress_type, right_info.compress_size)
                try:
                    with left.open(left_info) as a, right.open(right_info) as b:
                        if not _same_bytes(a, b):
                            raise ValueError('解压内容不同')
                except _ARCHIVE_ERRORS as exc:
                    raise ValueError(
                        f'Jar 条目失败：{name}（{reference} / {rebuilt}）：{exc}'
                    ) from exc

            with reference.open('rb') as a, rebuilt.open('rb') as b:
                byte_identical = _same_bytes(a, b)
            return {
                'entries': len(left_entries),
                'byte_identical': byte_identical,
                'compression_changes': compression_changes,
                'order_changed': list(left_entries) != list(right_entries),
            }
    except _ARCHIVE_ERRORS as exc:
        raise ValueError(f'比较 Jar 失败：{reference} / {rebuilt}：{exc}') from exc
