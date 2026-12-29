"""词条上下文及只读下载配置。日常写操作使用独立凭据。"""

import os
import re
from pathlib import Path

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


# [ParaTranz 平台配置]
# 从 .env 文件中读取，详见 .env.example
def __getattr__(name: str):
    # 只有平台 API 读取凭据时才加载 .env，本地操作无需凭据。
    if name not in ('PARATRANZ_PROJECT_ID', 'PARATRANZ_API_KEY'):
        raise AttributeError(name)
    defaults = {}
    _env_path = Path(__file__).parent.parent / '.env'
    if _env_path.exists():
        with _env_path.open(encoding='utf-8') as stream:
            for line in stream:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, _, value = line.partition('=')
                    if key.strip() == name:
                        defaults.setdefault(name, value.strip())
    value = os.environ.get(name, defaults.get(name, ''))
    return int(value or '0') if name == 'PARATRANZ_PROJECT_ID' else value
