"""离线词条上下文、项目和字段契约。"""

import re

from para_tranz.version import GAME_VERSION

DEFAULT_PROJECT = 3489
PROJECTS = (DEFAULT_PROJECT, 21794)
CONTEXT_HEADER = f'版本：{GAME_VERSION}/v3'
EXPORTED_STRING_CONTEXT_PREFIX = CONTEXT_HEADER + '\n'
IGNORE_CONTEXT_PREFIX_MISMATCH_STRINGS = True
MAX_STRING_KEY_LENGTH = 256
UPDATE_STRING_ALLOW_EMPTY_TRANSLATION = True
REMOVE_TRANSLATION_WHEN_ORIGINAL_IS_EMPTY = True

_VERSION_LINE = re.compile(
    r'版本：[0-9]+(?:\.[0-9]+)+[a-z]?(?:-RC[0-9]+)?(?: 词条格式：v2|/v3)'
)


def text_context(context: str) -> str:
    """只更新有效非 Jar 词条的版本行，保留来源、换行和人工附注。"""
    first, _, _ = context.partition('\n')
    header = first.removesuffix('\r')
    if _VERSION_LINE.fullmatch(header):
        return CONTEXT_HEADER + context[len(header) :]
    return CONTEXT_HEADER + ('\n' + context if context else '')
