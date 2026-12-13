"""Keep physical CSV fields intact when only some translation cells change."""

import csv
import io
import os
import shutil
import stat
import tempfile
from pathlib import Path

from para_tranz.utils.util import replace_weird_chars


def projected_rows(source: bytes, *, missing: str | None = '') -> csv.DictReader:
    # 词条使用统一换行和历史转义；此视图不可作为未修改字段的写入来源。
    text = replace_weird_chars(source.decode('utf-8', 'surrogateescape'))
    return csv.DictReader(
        io.StringIO(text.replace('\\n', '^n'), newline=None), restval=missing
    )


def _record(raw: str, fields: list[str], edits: dict[int, str]) -> str:
    # reader 已解码该记录。按实际外引号恢复字段边界，逐段核实后只替换目标。
    parts = []
    start = 0
    for index, value in enumerate(fields):
        token = (
            '"' + value.replace('"', '""') + '"'
            if raw.startswith('"', start)
            else value
        )
        if not raw.startswith(token, start):
            raise ValueError('CSV 字段边界与解析值不一致')
        start += len(token)
        if index in edits:
            translated = edits[index].replace('^n', '\\n').replace('\n', '\r\n')
            # 只允许原文件中保留非法字节，不能从译文注入这些字节。
            translated.encode('utf-8')
            if any(c in translated for c in '",\r\n') or (
                not translated and len(fields) == 1
            ):
                translated = '"' + translated.replace('"', '""') + '"'
            token = translated
        parts.append(token)
        if index + 1 < len(fields):
            if not raw.startswith(',', start):
                raise ValueError('无法确认 CSV 字段分隔符')
            start += 1
    if raw[start:] not in ('', '\n', '\r', '\r\n'):
        raise ValueError('CSV 记录尾部异常')
    return ','.join(parts) + raw[start:]


def render(
    source: bytes,
    rows: list[dict],
    indexed: dict[tuple, dict],
    ids: list[str],
    writable: set[str],
) -> bytes:
    # 保持兼容：旧表可被宽松读取但未必能严格解析，无变更时无需重写。
    if list(projected_rows(source)) == rows:
        return source
    before = projected_rows(source)
    text = source.decode('utf-8', 'surrogateescape')
    stream = io.StringIO(text, newline='')
    physical = csv.reader(stream, strict=True)
    header = next(physical)
    if header != before.fieldnames or any(header.count(k) != 1 for k in ids):
        raise ValueError('CSV 表头不一致')
    output = []
    cursor = 0
    for prior, current in zip(before, rows, strict=True):
        start = stream.tell()
        fields = next(physical, None)
        while fields == []:  # DictReader 会跳过物理空记录。
            start = stream.tell()
            fields = next(physical, None)
        if fields is None or physical.line_num != before.line_num:
            raise ValueError('CSV 物理记录与词条行错位')
        if prior == current:
            continue
        if prior.keys() != current.keys():
            raise ValueError('CSV 字段集合改变')
        row_id = tuple(prior[k] for k in ids)
        if indexed.get(row_id) is not current or current[header[0]].startswith('#'):
            raise ValueError(f'CSV 更改未通过有效行索引校验：{row_id}')
        edits = {}
        for name, value in current.items():
            if prior[name] == value:
                continue
            if (
                not name
                or name in ids
                or name not in writable
                or header.count(name) != 1
            ):
                raise ValueError(f'CSV 列不允许写入或不唯一：{name}')
            index = header.index(name)
            if index >= len(fields):
                raise ValueError(f'CSV 行缺少目标列：{name}')
            edits[index] = value
        output.append(text[cursor:start])
        cursor = stream.tell()
        output.append(_record(text[start:cursor], fields, edits))
    if any(physical):
        raise ValueError('CSV 有未核对的记录')
    output.append(text[cursor:])
    result = ''.join(output).encode('utf-8', 'surrogateescape')
    if list(projected_rows(result)) != rows:
        raise ValueError('CSV 保存前回读与预期不一致')
    return result


def save(path: Path, source: bytes, result: bytes) -> None:
    if path.read_bytes() != source:
        raise ValueError(f'加载后 CSV 已改变：{path}')
    if source == result:
        return
    info = path.stat()
    if path.is_symlink() or info.st_nlink != 1:
        raise ValueError(f'不替换链接文件：{path}')
    if not info.st_mode & stat.S_IWUSR:
        raise PermissionError(f'不替换只读文件：{path}')
    # 同目录暂存；编码、校验、写入或替换异常都不得截断译文文件。
    stream = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    tmp = Path(stream.name)
    try:
        with stream:
            stream.write(result)
        shutil.copymode(path, tmp)
        if path.read_bytes() != source:
            raise ValueError(f'加载后 CSV 已改变：{path}')
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)
