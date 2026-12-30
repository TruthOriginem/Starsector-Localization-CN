"""只依赖词条自身的质量检查，在草稿回退之前执行。"""

import logging
import unicodedata

from para_tranz.csv_loader.csv_util import rules_csv_find_missing_csv_tokens
from para_tranz.utils.util import String
from para_tranz.values import has_translation

_LOG = logging.getLogger(__name__)


def check_entry(row: String, *, check_active_tokens: bool = True) -> None:
    original, text = row.original, row.translation
    if not text and not has_translation(text, row.stage):
        return
    draft = row.stage == 0
    label = '草稿（状态 0，转正前请核对）' if draft else '译文'

    if row.key.startswith('hull_mods.csv#'):
        expected, actual = original.count('%s'), text.count('%s')
        if expected != actual:
            message = (
                f'{row.key}：%s 占位符数量不一致，'
                f'原文 {expected} 个，{label} {actual} 个'
            )
            if not draft:
                raise ValueError(message)
            _LOG.warning(message)

    if (draft or check_active_tokens) and row.key.startswith(
        ('rules.csv#', 'askoniaCrisis2.csv#')
    ):
        missing = rules_csv_find_missing_csv_tokens(original, text)
        if missing:
            _LOG.warning(
                '%s：%s缺少变量 %s', row.key, label, '、'.join(sorted(missing))
            )

    # 只报告相对原文新增的格式字符。按码点汇总，避免打印不可见字符本身。
    invisible = []
    for char in sorted({c for c in text if unicodedata.category(c) == 'Cf'}):
        extra = text.count(char) - original.count(char)
        if extra > 0:
            invisible.append(f'U+{ord(char):04X} × {extra}')
    if invisible:
        message = f'{row.key}：{label}新增不可见字符 {"、".join(invisible)}'
        if not draft:
            raise ValueError(message)
        _LOG.warning(message)
