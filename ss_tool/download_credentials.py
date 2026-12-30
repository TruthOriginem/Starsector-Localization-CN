"""仅供 ParaTranz 导出下载使用，单条维护凭据不从文件读取。"""

import os
from pathlib import Path


def load_download_credentials(env_file: Path) -> tuple[int, str]:
    project, key = 'PARATRANZ_PROJECT_ID', 'PARATRANZ_API_KEY'
    defaults = {}
    if env_file.exists():
        with env_file.open(encoding='utf-8') as stream:
            for line in stream:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    name, _, value = line.partition('=')
                    if name.strip() in (project, key):
                        defaults.setdefault(name.strip(), value.strip())
    return (
        int(os.environ.get(project, defaults.get(project, '')) or '0'),
        os.environ.get(key, defaults.get(key, '')),
    )
